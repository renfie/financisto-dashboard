# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""Mobile master-data edit/delete regression tests (stdlib)."""
import ast
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'src'))
import master_edit

NAMES={'mobile_api_accounts','mobile_api_categories','mobile_api_payees',
       'mobile_api_update_account','mobile_api_delete_account',
       'mobile_api_update_category','mobile_api_delete_category',
       'mobile_api_update_payee','mobile_api_delete_payee',
       '_mobile_master_modify','_mobile_body_and_request_id',
       '_mobile_receipt','_mobile_save_receipt','mark_finance_edit',
       '_master_category_parents','_master_reserved_names'}

def get_functions():
    src=BASE/'src'/'app.py'
    ast_tree=ast.parse(src.read_text(encoding='utf-8'))
    nodes=[]
    for node in ast_tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in NAMES:
            node.decorator_list=[]
            nodes.append(node)
    assert {node.name for node in nodes}==NAMES
    scope={'re':re,'sqlite3':sqlite3,'hashlib':hashlib,'time':time,
        '_MobileUUID':uuid.UUID,'_mobile_json':json,
        'MasterConflict':master_edit.MasterConflict,
        'MasterMissing':master_edit.MasterMissing,
        'master_revision':master_edit.revision,
        'update_master_record':master_edit.update,
        'delete_master_record':master_edit.delete,
        'PASS_THROUGH_CATEGORIES':{'expense':('Durchlaufender Posten (Ausgabe)',0)},
        'ADJUSTMENT_CATEGORIES':{('reconciliation','income'):('Kontostandskorrektur (Zugang)',1)}}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(src),'exec'),scope)
    return scope

class MobileMasterEditTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file=Path(tmp.name)/'finance.sqlite3'
        with self.db() as db:
            db.executescript("""
                CREATE TABLE currencies(id INTEGER PRIMARY KEY,code TEXT,symbol TEXT,decimals INT);
                CREATE TABLE accounts(id INTEGER PRIMARY KEY,title TEXT,currency_id INT,kind TEXT);
                CREATE TABLE account_snapshots(account_id INTEGER PRIMARY KEY,balance_minor INT,is_active INT,include_in_totals INT);
                CREATE TABLE categories(id INTEGER PRIMARY KEY,title TEXT,lft INT,rgt INT,kind INT);
                CREATE TABLE payees(id INTEGER PRIMARY KEY,title TEXT);
                CREATE TABLE transactions(id INTEGER PRIMARY KEY,account_id INT,to_account_id INT,category_id INT,payee_id INT,amount INT);
                CREATE TABLE recurring_rules(id INTEGER PRIMARY KEY,account_id INT,to_account_id INT,category_id INT,payee_id INT,deleted_on TEXT);
                CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);
                CREATE TABLE audit_events(actor_id INT,event TEXT,detail TEXT,client_ip TEXT);
                CREATE TABLE mobile_api_receipts(key_id INTEGER,request_id TEXT,operation TEXT,
                       fingerprint TEXT,response_json TEXT,created_on INTEGER,UNIQUE(key_id,request_id));
                INSERT INTO currencies VALUES(1,'EUR','€',2);
                INSERT INTO accounts VALUES(1,'Giro',1,'CASH'),(2,'Leer',1,'CASH'),(3,'Rest',1,'CASH');
                INSERT INTO account_snapshots VALUES(1,100000,1,1),(2,0,1,1),(3,-45,1,1);
                INSERT INTO categories VALUES(1,'Lebensmittel',1,4,0),(2,'Obst',2,3,0),(3,'Lohn',5,6,1),(4,'Freie',7,8,0);
                INSERT INTO payees VALUES(1,'Lidl'),(2,'REWE'),(3,'Frei');
                INSERT INTO transactions VALUES(1,1,0,2,1,-500);
                INSERT INTO recurring_rules VALUES(1,1,0,3,2,NULL);
                INSERT INTO meta VALUES('finance_mode','web'),('ledger_web_writes','0');
            """)
        self.ctx=get_functions()
        self.role='admin'
        self.access='write'
        self.data={}
        self.request=SimpleNamespace(headers={},get_json=lambda silent=True:self.data)
        self.ctx.update(request=self.request,get_db=self.db,
            _mobile_require=self.authorize,
            _mobile_json_response=lambda data,status=200:dict(data,status=status),
            _mobile_denied=lambda status,message:dict(status=status,error=message),
            finance_setting=lambda db,k,default='':(db.execute('SELECT value FROM meta WHERE key=?',(k,)).fetchone() or (default,))[0],
            audit=lambda db,event,detail,actor_id=None:db.execute('INSERT INTO audit_events VALUES(?,?,?,?)',(actor_id,event,detail,'test')),
            future_account_deltas=lambda db,today:{},
            datetime=SimpleNamespace(now=lambda tz:SimpleNamespace(date=lambda:SimpleNamespace(isoformat=lambda:'2026-12-14'))),
            MONTH_TZ=None)

    def db(self):
        db=sqlite3.connect(self.file)
        db.row_factory=sqlite3.Row
        return db

    def authorize(self,write=False):
        if self.access=='invalid' or (write and (self.access!='write' or self.role not in ('admin','editor'))):
            return None,dict(status=401,error='Unauthorized')
        with self.db() as db:
            if write and db.execute("SELECT value FROM meta WHERE key='finance_mode'").fetchone()[0]!='web':
                return None,dict(status=409,error='Web mode')
        return dict(role=self.role,key_id=2,user_id=7,access=self.access),None

    def rev(self,kind,id):
        with self.db() as db:return master_edit.revision(db,kind,id)

    def call(self,kind,id,method='update',data=None,rev=None,key=None):
        self.data={} if data is None else data
        self.request.headers={'If-Match':rev or self.rev(kind,id),
                              'Idempotency-Key':key or str(uuid.uuid4())}
        return self.ctx['mobile_api_'+method+'_'+kind](id)

    def test_revision_on_all_gets(self):
        for kind,name in [('account','mobile_api_accounts'),('category','mobile_api_categories'),
                          ('payee','mobile_api_payees')]:
            values=self.ctx[name]()
            self.assertEqual(values['status'],200)
            self.assertTrue(all(re.fullmatch('[0-9a-f]{32}',x['revision']) for x in values['items']))

    def test_stale_revision_replay_body_conflict_and_no_ledger_mutation(self):
        with self.db() as db:ledger=db.execute('SELECT * FROM transactions').fetchall()[0][:]
        old=self.rev('payee',3)
        key=str(uuid.uuid4())
        first=self.call('payee',3,data={'title':'Neu'},rev=old,key=key)
        self.assertEqual(first['status'],200)
        self.assertNotEqual(first['revision'],old)
        self.assertEqual(first,self.call('payee',3,data={'title':'Neu'},rev=old,key=key))
        self.assertEqual(self.call('payee',3,data={'title':'Anders'},rev=old,key=key)['status'],409)
        self.assertEqual(self.call('payee',3,data={'title':'Anders'},rev=old)['status'],409)
        with self.db() as db:
            self.assertEqual(db.execute('SELECT * FROM transactions').fetchall()[0][:],ledger)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mobile_api_receipts').fetchone()[0],1)

    def test_accounts_admin_currency_and_balances(self):
        self.role='editor'
        self.assertEqual(self.call('account',2,data={'title':'Neu'})['status'],403)
        self.role='admin'
        self.assertEqual(self.call('account',1,data={'title':'Neu','currency_code':'JPY'})['status'],409)
        self.assertEqual(self.call('account',2,data={'title':'Neu','active':1})['status'],400)
        self.assertEqual(self.call('account',1,data={'title':'Giro 2','active':False})['status'],200)
        with self.db() as db:
            self.assertEqual(db.execute('SELECT balance_minor FROM account_snapshots WHERE account_id=1').fetchone()[0],100000)
        self.assertEqual(self.call('account',1,'delete')['status'],409)
        self.assertEqual(self.call('account',3,'delete')['status'],409)
        with self.db() as db:db.execute("INSERT INTO meta VALUES('default_account_id','2')")
        self.assertEqual(self.call('account',2,'delete')['status'],409)
        with self.db() as db:db.execute("DELETE FROM meta WHERE key='default_account_id'")
        old=self.rev('account',2);key=str(uuid.uuid4())
        result=self.call('account',2,'delete',rev=old,key=key)
        self.assertEqual((result['status'],result['deleted']),(200,True))
        self.assertEqual(result,self.call('account',2,'delete',rev=old,key=key))

    def test_category_hierarchy_and_recurring_protection(self):
        for id in (1,2,3):self.assertEqual(self.call('category',id,'delete')['status'],409)
        self.assertEqual(self.call('category',2,data={'title':'Obst','parent_id':None})['status'],409)
        self.assertEqual(self.call('category',2,data={'title':'Obst','kind':'income'})['status'],409)
        self.assertEqual(self.call('category',2,data={'title':'Obst neu'})['status'],200)
        self.assertEqual(self.call('category',4,'delete')['status'],200)
        with self.db() as db:
            x=db.execute('SELECT lft,rgt FROM categories WHERE id=1').fetchone()
            self.assertEqual(tuple(x),(1,4))

    def test_payee_rules_and_booking_protect_delete(self):
        self.assertEqual(self.call('payee',1,'delete')['status'],409)
        self.assertEqual(self.call('payee',2,'delete')['status'],409)
        self.role='editor'
        self.assertEqual(self.call('payee',3,data={'title':'Unbenutzt'})['status'],200)
        self.assertEqual(self.call('payee',3,'delete')['status'],200)

    def test_read_only_web_mode_missing_if_match_and_rollback(self):
        self.request.headers={'Idempotency-Key':str(uuid.uuid4())}
        self.assertEqual(self.ctx['mobile_api_delete_payee'](3)['status'],428)
        self.assertEqual(self.call('payee',3,data={'title':'Neu'},rev='a'*32)['status'],409)
        self.access='read';self.assertEqual(self.call('payee',3,data={'title':'Neu'})['status'],401)
        self.access='write';self.role='viewer'
        self.assertEqual(self.call('payee',3,'delete')['status'],401)
        self.role='admin'
        with self.db() as db:db.execute("UPDATE meta SET value='import' WHERE key='finance_mode'")
        self.assertEqual(self.call('payee',3,'delete')['status'],409)
        with self.db() as db:db.execute("UPDATE meta SET value='web' WHERE key='finance_mode'")
        self.ctx['audit']=lambda *args,**kwargs:(_ for _ in ()).throw(sqlite3.IntegrityError('broken'))
        self.assertEqual(self.call('payee',3,data={'title':'Nicht gespeichert'})['status'],409)
        with self.db() as db:
            self.assertEqual(db.execute('SELECT title FROM payees WHERE id=3').fetchone()[0],'Frei')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mobile_api_receipts').fetchone()[0],0)

if __name__=='__main__':unittest.main()
