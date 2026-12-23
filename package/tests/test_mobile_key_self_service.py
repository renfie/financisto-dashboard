# SPDX-License-Identifier: GPL-2.0-only
"""Personal device credential management security regressions.

Exercise production Flask view functions against an isolated SQLite database.
No Android repository or production credentials are used.
"""
import ast
import hashlib
import re
import secrets
import sqlite3
import tempfile
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[1]
FUNCTIONS={'mobile_key_settings','_mobile_key_management_target','mobile_key_create',
           'mobile_key_revoke','mobile_key_delete','_mobile_authorize','_mobile_require'}

def load_functions():
    path=BASE/'src'/'app.py'
    module=ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
    nodes=[]
    for node in module.body:
        if isinstance(node,ast.FunctionDef) and node.name in FUNCTIONS:
            node.decorator_list=[]
            nodes.append(node)
    assert {node.name for node in nodes}==FUNCTIONS
    scope={'hashlib':hashlib,'re':re,'secrets':secrets,'time':time}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(path),'exec'),scope)
    return scope

class HttpError(Exception):
    def __init__(self,status):
        self.status=status

class PersonalMobileKeyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'keys.sqlite3'
        with self.db() as db:
            db.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT,role TEXT,version INTEGER,
                is_active INTEGER,totp_enabled INTEGER);
            CREATE TABLE mobile_api_keys(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,
                user_version INTEGER,label TEXT,key_hash TEXT UNIQUE,access TEXT,
                issued_on INTEGER,expires_on INTEGER,revoked_on INTEGER);
            CREATE TABLE mobile_api_receipts(key_id INTEGER,request_id TEXT,operation TEXT,
                fingerprint TEXT,response_json TEXT,created_on INTEGER);
            CREATE TABLE meta(key TEXT,value TEXT);
            INSERT INTO users VALUES
                (1,'admin','admin',1,1,1),
                (2,'editor','editor',1,1,1),
                (3,'viewer','viewer',1,1,1),
                (4,'other','editor',1,1,1);
            INSERT INTO meta VALUES('finance_mode','web');
            """)
        self.ctx=load_functions()
        self.actor_id=2
        self.form={}
        self.headers={}
        self.audit_events=[]
        self.ctx.update(
            get_db=self.db,current_user=self.actor,csrf_ok=lambda:True,
            request=SimpleNamespace(form=self.form,headers=self.headers),
            abort=lambda code: (_ for _ in ()).throw(HttpError(code)),
            flash=lambda *args:None,
            redirect=lambda url:url,
            url_for=lambda endpoint,**kw:'/'+endpoint,
            render_template=lambda template,**kwargs:dict(template=template,**kwargs),
            finance_setting=lambda db,key,default:db.execute(
                'SELECT value FROM meta WHERE key=?',(key,)).fetchone()[0],
            audit=lambda db,event,detail,actor_id=None:
                self.audit_events.append((event,detail,actor_id)),
            _mobile_denied=lambda status=401,message='Unauthorized':{'status':status},
            _mobile_json_response=lambda data,status=200:dict(data,status=status),
        )

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path)
        db.row_factory=sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def actor(self):
        with self.db() as db:
            row=db.execute('SELECT * FROM users WHERE id=?',(self.actor_id,)).fetchone()
            return dict(row) if row and row['is_active'] else None

    def create(self,label='Android',access='read'):
        self.form.clear()
        self.form.update(label=label,access=access)
        return self.ctx['mobile_key_create']()

    def keys(self):
        with self.db() as db:
            return [dict(row) for row in db.execute('SELECT * FROM mobile_api_keys ORDER BY id')]

    def test_editor_can_create_multiple_named_read_and_write_keys(self):
        first=self.create('Tablet','read')
        second=self.create('Telefon','write')
        self.assertEqual(first['template'],'mobile_key_created.html')
        self.assertEqual(second['template'],'mobile_key_created.html')
        self.assertTrue(first['secret'].startswith('fm1_'))
        self.assertNotEqual(first['secret'],second['secret'])
        rows=self.keys()
        self.assertEqual([(r['user_id'],r['label'],r['access']) for r in rows],
                         [(2,'Tablet','read'),(2,'Telefon','write')])
        self.assertTrue(all('fm1_' not in r['key_hash'] for r in rows))
        self.assertEqual(len(self.audit_events),2)

    def test_viewer_may_create_read_but_not_write(self):
        self.actor_id=3
        self.assertEqual(self.create('Lesegerät','read')['access'],'read')
        self.assertIn('mobile_key_settings',self.create('Nicht erlaubt','write'))
        self.assertEqual(len(self.keys()),1)

    def test_personal_list_is_scoped_and_admin_can_still_manage_all(self):
        self.create('Eigen')
        self.actor_id=4
        self.create('Fremd')
        self.actor_id=2
        result=self.ctx['mobile_key_settings']()
        self.assertEqual([r['label'] for r in result['mobile_keys']],['Eigen'])
        self.actor_id=1
        self.assertEqual(self.ctx['mobile_key_settings']()['mobile_keys'],[])

    def test_foreign_key_id_cannot_be_revoked_or_deleted(self):
        self.create('Eigener')
        self.actor_id=4
        self.create('Fremder')
        self.actor_id=2
        self.form.clear()
        self.form['confirm_delete']='1'
        for method in ('mobile_key_revoke','mobile_key_delete'):
            with self.assertRaises(HttpError) as caught:
                self.ctx[method](2)
            self.assertEqual(caught.exception.status,404)
        self.assertEqual(len(self.keys()),2)
        self.assertIsNone(self.keys()[1]['revoked_on'])

    def test_own_revoke_and_permanent_delete_clear_receipts(self):
        self.create()
        with self.db() as db:
            db.execute("INSERT INTO mobile_api_receipts VALUES(1,'id','PUT','hash','{}',0)")
        self.ctx['mobile_key_revoke'](1)
        self.assertIsNotNone(self.keys()[0]['revoked_on'])
        self.form['confirm_delete']='1'
        self.ctx['mobile_key_delete'](1)
        self.assertEqual(self.keys(),[])
        with self.db() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mobile_api_receipts').fetchone()[0],0)
        self.assertEqual([e[0] for e in self.audit_events],
                         ['mobile_key_created','mobile_key_revoked','mobile_key_deleted'])

    def test_admin_can_revoke_and_delete_other_users_key(self):
        self.actor_id=2
        self.create()
        self.actor_id=1
        self.ctx['mobile_key_revoke'](1)
        self.assertIsNotNone(self.keys()[0]['revoked_on'])
        self.form['confirm_delete']='1'
        self.ctx['mobile_key_delete'](1)
        self.assertEqual(self.keys(),[])

    def test_csrf_and_delete_confirmation(self):
        self.create()
        self.ctx['csrf_ok']=lambda:False
        with self.assertRaises(HttpError) as caught:
            self.ctx['mobile_key_revoke'](1)
        self.assertEqual(caught.exception.status,400)
        self.ctx['csrf_ok']=lambda:True
        with self.assertRaises(HttpError) as caught:
            self.ctx['mobile_key_delete'](1)
        self.assertEqual(caught.exception.status,400)
        self.assertEqual(len(self.keys()),1)

    def test_existing_tokens_and_live_permissions(self):
        self.actor_id=2
        created=self.create('Bestehend','write')
        token=created['secret']
        self.headers['Authorization']='Bearer '+token
        self.assertEqual(self.ctx['_mobile_authorize'](write=True)['role'],'editor')
        with self.db() as db:
            db.execute("UPDATE users SET role='viewer' WHERE id=2")
        self.assertIsNotNone(self.ctx['_mobile_authorize'](write=False))
        self.assertIsNone(self.ctx['_mobile_authorize'](write=True))
        with self.db() as db:
            db.execute("UPDATE users SET is_active=0 WHERE id=2")
        self.assertIsNone(self.ctx['_mobile_authorize'](write=False))
        with self.db() as db:
            db.execute("UPDATE users SET is_active=1,role='editor',version=version+1 WHERE id=2")
        self.assertIsNone(self.ctx['_mobile_authorize'](write=False))

    def test_legacy_token_hash_and_android_bearer_contract(self):
        self.actor_id=1
        token='fm1_'+secrets.token_urlsafe(32)
        digest=hashlib.sha256(('FieLanzen-Mobile-Key-v1:'+token).encode()).hexdigest()
        with self.db() as db:
            db.execute('INSERT INTO mobile_api_keys(user_id,user_version,label,key_hash,access,issued_on,expires_on) '
                       'VALUES(?,?,?,?,?,?,?)',(1,1,'Vorhandenes Gerät',digest,'write',int(time.time()),0))
        self.headers['Authorization']='Bearer '+token
        self.assertEqual(self.ctx['_mobile_authorize'](write=True)['user_id'],1)
        self.assertEqual(self.ctx['_mobile_require'](write=True)[1],None)

if __name__=='__main__':
    unittest.main()
