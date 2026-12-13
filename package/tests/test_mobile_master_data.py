# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""SQLite-backed Mobile API master-data security and idempotency tests."""
import ast
import hashlib
import json
import re
import sqlite3
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace

SOURCE=Path(__file__).resolve().parents[1]/'src'/'app.py'
FUNCS={'_mobile_create_master','mobile_api_create_account','mobile_api_create_category',
       'mobile_api_create_payee','mobile_api_categories','mobile_api_currencies',
       '_mobile_body_and_request_id','_mobile_receipt','_mobile_save_receipt','insert_category'}

def load_functions():
    tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
    nodes=[]
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in FUNCS:
            node.decorator_list=[]
            nodes.append(node)
    assert {node.name for node in nodes}==FUNCS
    namespace={'re':re,'sqlite3':sqlite3,'hashlib':hashlib,'time':time,
               '_MobileUUID':uuid.UUID,'_mobile_json':json}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),
                 str(SOURCE),'exec'),namespace)
    return namespace

class MobileMasterDataTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'finance.sqlite3'
        with self.db() as db:
            db.executescript("""
              CREATE TABLE currencies(id INTEGER PRIMARY KEY,code TEXT,symbol TEXT,decimals INT);
              CREATE TABLE accounts(id INTEGER PRIMARY KEY,title TEXT,currency_id INT,kind TEXT);
              CREATE TABLE account_snapshots(account_id INTEGER PRIMARY KEY,balance_minor INT,is_active INT,include_in_totals INT);
              CREATE TABLE categories(id INTEGER PRIMARY KEY,title TEXT,lft INT,rgt INT,kind INT);
              CREATE TABLE payees(id INTEGER PRIMARY KEY,title TEXT);
              CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);
              CREATE TABLE audit_events(actor_id INT,event TEXT,detail TEXT);
              CREATE TABLE mobile_api_receipts(key_id INT,request_id TEXT,operation TEXT,fingerprint TEXT,response_json TEXT,created_on INT,
                UNIQUE(key_id,request_id));
              INSERT INTO currencies VALUES(1,'EUR','€',2),(2,'JPY','¥',0);
              INSERT INTO accounts VALUES(1,'Giro',1,'CASH');
              INSERT INTO account_snapshots VALUES(1,11111,1,1);
              INSERT INTO categories VALUES(10,'Einkauf',1,4,0),(11,'Lebensmittel',2,3,0),(20,'Lohn',5,6,1);
              INSERT INTO payees VALUES(2,'Alt');
              INSERT INTO meta VALUES('finance_mode','web'),('ledger_web_writes','0');
            """)
        self.module=load_functions()
        self.role='admin'
        self.access='write'
        self.payload={}
        self.request=SimpleNamespace(headers={},get_json=lambda silent=True:self.payload)
        self.module.update(get_db=self.db,request=self.request,
            _mobile_require=self.authorize,
            _mobile_denied=lambda status=401,message='Unauthorized':dict(status=status,error=message),
            _mobile_json_response=lambda data,status=200:dict(data,status=status),
            finance_setting=lambda db,key,default='':(db.execute(
                'SELECT value FROM meta WHERE key=?',(key,)).fetchone() or (default,))[0],
            mark_finance_edit=lambda db,event,detail,actor_id=None:(
                db.execute("UPDATE meta SET value=CAST(value AS INTEGER)+1 WHERE key='ledger_web_writes'"),
                db.execute('INSERT INTO audit_events VALUES(?,?,?)',(actor_id,event,detail))))

    def db(self):
        connection=sqlite3.connect(self.path)
        connection.row_factory=sqlite3.Row
        return connection

    def authorize(self,write=False):
        if write and (self.access!='write' or self.role not in ('admin','editor')):
            return None,dict(status=401,error='read-only key')
        with self.db() as db:
            mode=db.execute("SELECT value FROM meta WHERE key='finance_mode'").fetchone()[0]
        if write and mode!='web':
            return None,dict(status=409,error='import mode')
        return dict(role=self.role,key_id=4,user_id=7),None

    def call(self,kind,payload,key=None):
        self.payload=payload
        self.request.headers={'Idempotency-Key':key or str(uuid.uuid4())}
        return self.module['mobile_api_create_'+kind]()

    def values(self,sql):
        with self.db() as db:return [tuple(row) for row in db.execute(sql).fetchall()]

    def test_create_account_zero_opening_and_currency(self):
        original=self.values('SELECT account_id,balance_minor FROM account_snapshots')
        out=self.call('account',{'title':' Sparkonto ','currency_code':'JPY'})
        self.assertEqual(out['status'],201)
        self.assertEqual(out['name'],'Sparkonto')
        self.assertEqual(self.values('SELECT title,kind,currency_id FROM accounts WHERE id=2'),
                         [('Sparkonto','CASH',2)])
        self.assertEqual(self.values('SELECT account_id,balance_minor,is_active,include_in_totals FROM account_snapshots WHERE account_id=2'),
                         [(2,0,1,1)])
        self.assertEqual(self.values('SELECT account_id,balance_minor FROM account_snapshots WHERE account_id=1'),original)
        self.assertEqual(self.call('account',{'title':'SPARKONTO','currency_code':'EUR'})['status'],409)
        self.assertEqual(self.call('account',{'title':'Nicht erlaubt','currency_code':'USD'})['status'],409)
        self.assertEqual(self.call('account',{'title':'Test','currency_code':'EUR','opening_balance_minor':999})['status'],400)

    def test_admin_only_account_creation_but_editor_can_create_payee_category(self):
        self.role='editor'
        self.assertEqual(self.call('account',{'title':'Geld','currency_code':'EUR'})['status'],403)
        self.assertEqual(self.call('payee',{'title':'Bäcker'})['status'],201)
        self.assertEqual(self.call('category',{'title':'Cafe','kind':'expense'})['status'],201)
        self.access='read'
        self.assertEqual(self.call('payee',{'title':'Verboten'})['status'],401)
        self.access='write';self.role='viewer'
        self.assertEqual(self.call('category',{'title':'Nein','kind':'expense'})['status'],401)
        self.assertEqual(len(self.values('SELECT request_id FROM mobile_api_receipts')),2)

    def test_categories_hierarchy_and_parent_kind(self):
        child=self.call('category',{'title':'Obst','kind':'expense','parent_id':10})
        self.assertEqual(child['status'],201)
        categories=self.module['mobile_api_categories']()['items']
        self.assertEqual(next(c for c in categories if c['id']==child['id'])['parent_id'],10)
        self.assertEqual(next(c for c in categories if c['id']==11)['parent_id'],10)
        self.assertEqual(self.call('category',{'title':'Obst','kind':'expense','parent_id':10})['status'],409)
        self.assertEqual(self.call('category',{'title':'Falsch','kind':'income','parent_id':10})['status'],409)
        self.assertEqual(self.call('category',{'title':'Nope','kind':'expense','parent_id':999})['status'],409)
        self.assertEqual(self.call('category',{'title':'Nein','kind':'expense','parent_id':'10'})['status'],400)
        self.assertEqual(self.call('category',{'title':'Obst','kind':'income'})['status'],201)
        self.assertEqual(self.call('category',{'title':'Ohne Parent','kind':'income'})['status'],201)

    def test_receipt_replay_and_conflicting_reuse(self):
        rid=str(uuid.uuid4())
        payee=self.call('payee',{'title':'Neue Person'},rid)
        self.assertEqual(payee,self.call('payee',{'title':'Neue Person'},rid))
        self.assertEqual(self.call('payee',{'title':'Jemand anders'},rid)['status'],409)
        self.assertEqual(self.values("SELECT title FROM payees WHERE title='Neue Person'"),[('Neue Person',)])
        self.assertEqual(len(self.values('SELECT request_id FROM mobile_api_receipts')),1)
        self.assertEqual(self.values('SELECT event FROM audit_events'),[('mobile_payees_created',)])

    def test_invalid_input_and_import_mode_cannot_write(self):
        for kind,bodies in [('payee',[{'title':' '},{'title':'A','extra':1}]),
                            ('account',[{'title':'Hi'},{'title':'Ja','currency_code':'eu'}]),
                            ('category',[{'title':'J','kind':'transfer'},{'title':'J'}])]:
            for body in bodies:self.assertEqual(self.call(kind,body)['status'],400)
        with self.db() as db:db.execute("UPDATE meta SET value='import' WHERE key='finance_mode'")
        self.assertEqual(self.call('payee',{'title':'Nicht gespeichert'})['status'],409)
        self.assertEqual(len(self.values('SELECT request_id FROM mobile_api_receipts')),0)

    def test_read_currency_and_category_no_auth_leak(self):
        currency=self.module['mobile_api_currencies']()['items']
        self.assertEqual([(c['code'],c['decimals']) for c in currency],[('EUR',2),('JPY',0)])
        self.access='read'
        self.assertEqual(len(self.module['mobile_api_categories']()['items']),3)
        self.role='viewer'
        self.access='write'
        self.assertEqual(self.call('payee',{'title':'Nein'})['status'],401)

    def test_features_are_advertised_without_overriding_existing_capabilities(self):
        source=SOURCE.read_text(encoding='utf-8')
        for feature in ["'master_data_write':True","'account_reconciliation':True",
                        "'monthly_reports':True","'history_highlights':True"]:
            self.assertIn(feature,source)

if __name__=='__main__':unittest.main()
