# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""Contract tests for Mobile API master-data writes and Web parity."""
import ast
import hashlib
import json
import re
import sqlite3
import tempfile
import time
import unittest
import uuid
import sys
from pathlib import Path
from types import SimpleNamespace

SOURCE=Path(__file__).resolve().parents[1]/'src'/'app.py'
sys.path.insert(0,str(SOURCE.parent))
from master_edit import revision as master_revision
NAMES={
    '_master_title','_master_category_parents',
    'create_master_account','create_master_category','create_master_payee',
    'mobile_api_capabilities','mobile_api_currencies','mobile_api_categories',
    'mobile_api_accounts','mobile_api_payees','mobile_api_create_account',
    'mobile_api_create_category','mobile_api_create_payee',
    '_mobile_create_master_data','_mobile_body_and_request_id',
    '_mobile_receipt','_mobile_save_receipt','_mobile_authorize',
    'mark_finance_edit','settings_save_account','settings_save_category',
    'settings_save_payee','opening_amount'
}


def functions():
    tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
    nodes=[]
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in NAMES:
            node.decorator_list=[]
            nodes.append(node)
    assert {node.name for node in nodes}==NAMES, NAMES-{node.name for node in nodes}
    conflict=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='MasterDataConflict')
    namespace={'re':re,'sqlite3':sqlite3,'time':time,'hashlib':hashlib,
               '_MobileUUID':uuid.UUID,'_mobile_json':json}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[conflict]+nodes,type_ignores=[])),
                 str(SOURCE),'exec'),namespace)
    return namespace


class MasterDataMobileTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file=Path(temp.name)/'finance.sqlite3'
        with self.db() as db:
            db.executescript("""
                CREATE TABLE currencies(id INTEGER PRIMARY KEY,code TEXT,symbol TEXT,decimals INT);
                CREATE TABLE accounts(id INTEGER PRIMARY KEY,title TEXT,currency_id INT,kind TEXT);
                CREATE TABLE account_snapshots(account_id INTEGER PRIMARY KEY,balance_minor INT,
                    is_active INT,include_in_totals INT);
                CREATE TABLE categories(id INTEGER PRIMARY KEY,title TEXT,lft INT,rgt INT,kind INT);
                CREATE TABLE payees(id INTEGER PRIMARY KEY,title TEXT);
                CREATE TABLE transactions(id INTEGER PRIMARY KEY,amount INTEGER,note TEXT);
                CREATE TABLE recurring_runs(id INTEGER PRIMARY KEY,rule_id INTEGER);
                CREATE TABLE audit_events(actor_id INT,event TEXT,detail TEXT,client_ip TEXT);
                CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);
                CREATE TABLE mobile_api_receipts(key_id INTEGER,request_id TEXT,operation TEXT,
                    fingerprint TEXT,response_json TEXT,created_on INTEGER,
                    UNIQUE(key_id,request_id));
                CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT,role TEXT,version INT,
                    is_active INT,totp_enabled INT);
                CREATE TABLE mobile_api_keys(id INTEGER PRIMARY KEY,user_id INT,
                    user_version INT,access TEXT,expires_on INT,key_hash TEXT,revoked_on INT);
                INSERT INTO currencies VALUES(1,'EUR','€',2),(2,'JPY','¥',0),(3,'KWD','KD',3);
                INSERT INTO accounts VALUES(1,'Bestehendes Konto',1,'CASH');
                INSERT INTO account_snapshots VALUES(1,123456,1,1);
                INSERT INTO categories VALUES(1,'Einkauf',1,2,0);
                INSERT INTO payees VALUES(1,'Bereits vorhanden');
                INSERT INTO transactions VALUES(1,-1234,'Test');
                INSERT INTO recurring_runs VALUES(1,15);
                INSERT INTO meta VALUES('finance_mode','web'),('ledger_web_writes','0');
                INSERT INTO users VALUES(7,'tester','admin',1,1,1);
            """)
        self.ctx=functions()
        self.role='admin'
        self.access='write'
        self.payload={}
        self.request=SimpleNamespace(
            headers={},form={},get_json=lambda silent=True:self.payload)
        self.ctx.update(request=self.request,get_db=self.db, master_revision=master_revision,
            finance_setting=lambda db,key,default='': (
                db.execute('SELECT value FROM meta WHERE key=?',(key,)).fetchone() or (default,))[0],
            _mobile_require=self.authorize,
            _mobile_json_response=lambda data,status=200:dict(data,status=status),
            _mobile_denied=lambda status,message:dict(status=status,error=message),
            audit=lambda db,event,detail,actor_id=None:db.execute(
                'INSERT INTO audit_events VALUES(?,?,?,?)',(actor_id,event,detail,'test')),
            csrf_ok=lambda:True,flash=lambda *args:None,
            redirect=lambda url:url,url_for=lambda *args,**kw:'/settings',
            abort=lambda code:(_ for _ in ()).throw(ValueError('HTTP '+str(code))))
        self.request.headers={'Idempotency-Key':str(uuid.uuid4())}

    def db(self):
        db=sqlite3.connect(self.file)
        db.row_factory=sqlite3.Row
        return db

    def authorize(self,write=False):
        if self.access=='invalid':
            return None,dict(status=401,error='Unauthorized')
        if write and (self.access!='write' or self.role not in ('admin','editor')):
            return None,dict(status=401,error='Unauthorized')
        if write:
            with self.db() as db:
                if db.execute("SELECT value FROM meta WHERE key='finance_mode'").fetchone()[0]!='web':
                    return None,dict(status=409,error='Web mode required')
        return dict(key_id=4,user_id=7,role=self.role,access=self.access),None

    def call(self,kind,data,uuid_key=None):
        self.payload=data
        self.request.headers={'Idempotency-Key':uuid_key or str(uuid.uuid4())}
        return self.ctx['mobile_api_create_'+kind]()

    def snapshot(self):
        with self.db() as db:
            return (db.execute('SELECT balance_minor FROM account_snapshots WHERE account_id=1').fetchone()[0],
                db.execute('SELECT amount,note FROM transactions WHERE id=1').fetchone()[:],
                db.execute('SELECT COUNT(*) FROM recurring_runs').fetchone()[0])

    def test_existing_read_endpoints_currencies_categories_and_capabilities(self):
        codes=self.ctx['mobile_api_currencies']()
        self.assertEqual([(i['code'],i['symbol'],i['decimals']) for i in codes['items']],
                         [('EUR','€',2),('JPY','¥',0),('KWD','KD',3)])
        categories=self.ctx['mobile_api_categories']()
        self.assertEqual(categories['items'][0]['parent_id'],None)
        self.assertEqual(categories['items'][0]['name'],'Einkauf')
        self.assertEqual(categories['items'][0]['kind'],'expense')
        self.assertTrue(self.ctx['mobile_api_capabilities']()['features']['master_data_write'])
        self.assertTrue(self.ctx['mobile_api_capabilities']()['features']['recurring_rules'])
        self.access='read'
        self.assertEqual(self.ctx['mobile_api_currencies']()['status'],200)
        self.assertEqual(self.ctx['mobile_api_categories']()['status'],200)
        self.access='invalid'
        self.assertEqual(self.ctx['mobile_api_currencies']()['status'],401)

    def test_account_creation_replay_currency_and_permission(self):
        before=self.snapshot()
        req={'title':'Sparkonto','currency_code':'EUR'}
        key=str(uuid.uuid4())
        first=self.call('account',req,key)
        self.assertEqual(first['status'],201)
        self.assertEqual((first['balance_minor'],first['active'],first['decimals']),
                         (0,True,2))
        self.assertEqual(self.call('account',req,key),first)
        with self.db() as db:
            a=db.execute('SELECT title,kind,currency_id FROM accounts WHERE id=?',(first['id'],)).fetchone()
            snap=db.execute('SELECT balance_minor,is_active,include_in_totals FROM account_snapshots WHERE account_id=?',(first['id'],)).fetchone()
            self.assertEqual(tuple(a),('Sparkonto','CASH',1))
            self.assertEqual(tuple(snap),(0,1,1))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM accounts WHERE title=?',('Sparkonto',)).fetchone()[0],1)
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.call('account',req)['status'],409)
        self.assertEqual(self.call('account',{'title':'sparkonto','currency_code':'EUR'})['status'],409)
        self.assertEqual(self.call('account',{'title':'JPY Konto','currency_code':'JPY'})['decimals'],0)
        self.assertEqual(self.call('account',{'title':'KWD Konto','currency_code':'KWD'})['decimals'],3)
        self.role='editor'
        self.assertEqual(self.call('account',{'title':'Verboten','currency_code':'EUR'})['status'],403)
        self.access='read';self.role='admin'
        self.assertEqual(self.call('account',req)['status'],401)

    def test_category_hierarchy_kinds_duplicates_and_replay(self):
        one=self.call('category',{'title':'Obst','kind':'expense','parent_id':1})
        self.assertEqual((one['status'],one['parent_id']),(201,1))
        second=self.call('category',{'title':'Banane','kind':'expense','parent_id':one['id']})
        self.assertEqual(second['status'],201)
        root=self.call('category',{'title':'Lohn','kind':'income'})
        self.assertEqual(root['status'],201)
        child=self.call('category',{'title':'Gehalt','kind':'income','parent_id':root['id']})
        self.assertEqual(child['status'],201)
        self.assertEqual(self.call('category',{'title':'Obst','kind':'income','parent_id':1})['status'],400)
        self.assertEqual(self.call('category',{'title':'Obst','kind':'expense','parent_id':1})['status'],409)
        self.assertEqual(self.call('category',{'title':'Neues','kind':'expense','parent_id':9999})['status'],400)
        items=self.ctx['mobile_api_categories']()['items']
        by_name={r['name']:r for r in items}
        self.assertEqual(by_name['Obst']['parent_id'],1)
        self.assertEqual(by_name['Banane']['parent_id'],one['id'])
        self.assertEqual(by_name['Gehalt']['parent_id'],root['id'])
        self.assertIsNone(by_name['Lohn']['parent_id'])
        with self.db() as db:
            all_rows=db.execute('SELECT id,lft,rgt FROM categories').fetchall()
            self.assertEqual(len(set(n for r in all_rows for n in (r['lft'],r['rgt']))),len(all_rows)*2)
            self.assertTrue(all(r['lft']<r['rgt'] for r in all_rows))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM transactions').fetchone()[0],1)

    def test_payees_editor_idempotency_and_conflict(self):
        self.role='editor'
        key=str(uuid.uuid4())
        first=self.call('payee',{'title':'REWE'},key)
        self.assertEqual((first['status'],first['name']),(201,'REWE'))
        self.assertEqual(self.call('payee',{'title':'REWE'},key),first)
        self.assertEqual(self.call('payee',{'title':'rewe'})['status'],409)
        self.assertEqual(self.call('payee',{'title':'Bereits vorhanden'})['status'],409)
        self.assertEqual(self.call('payee',{'title':'Andere'},key)['status'],409)
        self.assertEqual(self.call('category',{'title':'Haushalt','kind':'expense'})['status'],201)

    def test_invalid_payloads_and_mode(self):
        for kind,bodies in {
            'account':[{'title':'','currency_code':'EUR'},
                       {'title':'x'*101,'currency_code':'EUR'},
                       {'title':'Neu','currency_code':'XYZ'},
                       {'title':'Neu','currency_code':1},
                       {'title':'Neu','currency_code':'EUR','opening_balance_minor':999}],
            'category':[{'title':'A','kind':'invalid'},
                        {'title':'A','kind':'expense','parent_id':True},
                        {'title':'A','kind':'expense','parent_id':'1'},
                        {'title':'A','kind':'expense','parent_id':-1},
                        {'title':'A'*101,'kind':'expense'}],
            'payee':[{'title':'x'*121},{'title':'  '},{'title':'A\nB'}]
        }.items():
            for payload in bodies:
                self.assertEqual(self.call(kind,payload)['status'],400,(kind,payload))
        self.assertEqual(self.call('account',{'title':'Gültig','currency_code':'EUR'},'bad')['status'],400)
        self.access='read'
        self.assertEqual(self.call('category',{'title':'A','kind':'expense'})['status'],401)
        self.access='write';self.role='viewer'
        self.assertEqual(self.call('payee',{'title':'A'})['status'],401)
        self.role='admin'
        with self.db() as db:db.execute("UPDATE meta SET value='import' WHERE key='finance_mode'")
        self.assertEqual(self.call('account',{'title':'Sperre','currency_code':'EUR'})['status'],409)
        self.assertEqual(self.call('payee',{'title':'Sperre'})['status'],409)

    def test_web_and_mobile_use_identical_creation_helpers(self):
        # The public Web paths must use the same insertion/validation functions.
        web=self.ctx
        self.request.form={'title':'Web-Sparkonto','id':'','currency_id':'1',
                           'opening_balance':'0'}
        self.assertIn('#stammdaten',web['settings_save_account']())
        api_account=self.call('account',{'title':'API-Sparkonto','currency_code':'EUR'})
        self.assertEqual(api_account['status'],201)
        with self.db() as db:
            rows=db.execute("""SELECT a.kind,a.currency_id,s.balance_minor,s.is_active,
                               s.include_in_totals FROM accounts a
                               JOIN account_snapshots s ON s.account_id=a.id
                               WHERE a.title IN ('Web-Sparkonto','API-Sparkonto')
                               ORDER BY a.title""").fetchall()
            self.assertEqual(len(rows),2)
            self.assertEqual(tuple(rows[0]),tuple(rows[1]))
        self.request.form={'title':'Web-Empfänger','id':''}
        self.assertIn('#stammdaten',web['settings_save_payee']())
        api_payee=self.call('payee',{'title':'API-Empfänger'})
        self.assertEqual(api_payee['status'],201)
        with self.db() as db:
            self.assertEqual(db.execute("""SELECT COUNT(*) FROM payees WHERE title
                         IN ('Web-Empfänger','API-Empfänger')""").fetchone()[0],2)
        self.request.form={'title':'Web-Unterkategorie','id':'','parent_id':'1'}
        self.assertIn('#stammdaten',web['settings_save_category']())
        api_category=self.call('category',{'title':'API-Unterkategorie',
                                          'kind':'expense','parent_id':1})
        self.assertEqual(api_category['status'],201)
        items={r['name']:r for r in web['mobile_api_categories']()['items']}
        self.assertEqual(items['Web-Unterkategorie']['parent_id'],1)
        self.assertEqual(items['API-Unterkategorie']['parent_id'],1)
        self.assertEqual(items['Web-Unterkategorie']['kind'],
                         items['API-Unterkategorie']['kind'])

    def test_error_rolls_back_category_and_receipt(self):
        # A failed audit rolls back the nested-set updates and newly inserted row.
        before=self.snapshot()
        real_audit=self.ctx['audit']
        self.ctx['audit']=lambda *args,**kwargs:(_ for _ in ()).throw(sqlite3.IntegrityError('broken'))
        resp=self.call('category',{'title':'Obst','kind':'expense','parent_id':1})
        self.assertEqual(resp['status'],409)
        self.ctx['audit']=real_audit
        with self.db() as db:
            self.assertEqual(db.execute('SELECT lft,rgt FROM categories WHERE id=1').fetchone()[:],(1,2))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM categories').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mobile_api_receipts').fetchone()[0],0)
        self.assertEqual(self.snapshot(),before)

    def test_actual_key_requirements_include_totp(self):
        token='fm1_'+('A'*40)
        digest=hashlib.sha256(('FieLanzen-Mobile-Key-v1:'+token).encode()).hexdigest()
        with self.db() as db:
            db.execute('INSERT INTO mobile_api_keys VALUES(4,7,1,?,0,?,NULL)',('write',digest))
        self.request.headers={'Authorization':'Bearer '+token}
        real=self.ctx['_mobile_authorize']
        user=real(write=True)
        self.assertEqual(user['role'],'admin')
        with self.db() as db:db.execute('UPDATE users SET totp_enabled=0 WHERE id=7')
        self.assertIsNone(real(write=True))
        with self.db() as db:db.execute('UPDATE users SET totp_enabled=1,role="viewer" WHERE id=7')
        self.assertIsNone(real(write=True))
        with self.db() as db:db.execute('UPDATE users SET role="admin" WHERE id=7')
        self.assertIsNotNone(real(write=True))
        with self.db() as db:db.execute('UPDATE mobile_api_keys SET revoked_on=1 WHERE id=4')
        self.assertIsNone(real(write=True))


if __name__=='__main__':
    unittest.main()
