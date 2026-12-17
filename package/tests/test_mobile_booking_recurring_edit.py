# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""Transactional regression tests for editing an individual recurring-linked Mobile API booking.

Uses the production booking and balance helpers from app.py (without starting Flask)
and the real recurring schema/scheduler. No production data is loaded.
"""
import ast
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
import time
import types
import unittest
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))
# Recurring is exercised with notifications disabled in this isolated test DB.
sys.modules.setdefault('notifications', types.SimpleNamespace(queue_booking=lambda *a, **k: None))
import recurring


REQUIRED = {
    '_mobile_edit_booking', 'mobile_api_update_booking', 'mobile_api_delete_booking',
    '_mobile_book_query', '_mobile_book_hash', '_mobile_payload',
    '_mobile_body_and_request_id', '_mobile_receipt', '_mobile_save_receipt',
    'apply_balance_delta', 'existing_account', 'entry_payee',
}


def production_booking_functions():
    source = BASE / 'src' / 'app.py'
    module = ast.parse(source.read_text(encoding='utf-8'), filename=str(source))
    nodes = []
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name in REQUIRED:
            node.decorator_list = []
            nodes.append(node)
    assert {node.name for node in nodes} == REQUIRED, 'Mobile booking API contract changed'
    scope = {
        'sqlite3': sqlite3, 'hashlib': hashlib, 're': re, 'time': time,
        '_mobile_json': json, '_MobileUUID': uuid.UUID, 'date': date,
    }
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(source), 'exec'), scope)
    return scope


class RecurringLinkedBookingEditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'bookings.sqlite3'
        with self.db() as db:
            db.executescript("""
                CREATE TABLE currencies(id INTEGER PRIMARY KEY, code TEXT, decimals INTEGER);
                CREATE TABLE accounts(id INTEGER PRIMARY KEY, title TEXT, currency_id INTEGER);
                CREATE TABLE account_snapshots(account_id INTEGER PRIMARY KEY,
                    balance_minor INTEGER, is_active INTEGER, include_in_totals INTEGER);
                CREATE TABLE categories(id INTEGER PRIMARY KEY, title TEXT, kind INTEGER);
                CREATE TABLE payees(id INTEGER PRIMARY KEY, title TEXT);
                CREATE TABLE transactions(id INTEGER PRIMARY KEY, day TEXT, account_id INTEGER,
                    to_account_id INTEGER, category_id INTEGER, payee_id INTEGER, amount INTEGER,
                    note TEXT, is_template INTEGER, origin TEXT);
                CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE audit_events(actor_id INTEGER, event TEXT, detail TEXT, client_ip TEXT);
                CREATE TABLE mobile_api_receipts(key_id INTEGER, request_id TEXT, operation TEXT,
                    fingerprint TEXT, response_json TEXT, created_on INTEGER,
                    UNIQUE(key_id, request_id));
                INSERT INTO currencies VALUES (1,'EUR',2);
                INSERT INTO accounts VALUES (1,'Giro',1),(2,'Sparen',1),(3,'Haushalt',1);
                INSERT INTO account_snapshots VALUES
                    (1,100000,1,1),(2,20000,1,1),(3,30000,1,1);
                INSERT INTO categories VALUES (1,'Rechnungen',0),(2,'Sonstiges',0);
                INSERT INTO payees VALUES (1,'Anbieter'),(2,'Vermieter');
                INSERT INTO transactions VALUES
                    (1,'2026-11-15',1,0,1,1,-10000,'Regelbuchung',0,'web'),
                    (2,'2026-11-20',1,0,1,2,-5000,'Zugeordnet',0,'financisto'),
                    (3,'2026-11-22',1,0,1,1,-1200,'Frei',0,'web');
                INSERT INTO meta VALUES ('finance_mode','web'),('ledger_web_writes','0');
            """)
            recurring.ensure_schema(db)
            db.executescript("""
                INSERT INTO recurring_rules
                    (id,title,kind,account_id,to_account_id,category_id,payee_id,
                     amount_minor,note,frequency,interval_count,day_of_month,start_on,
                     run_at,next_on,active,auto_post)
                VALUES
                    (1,'Internet','expense',1,0,1,1,-10000,'Regelbeschreibung',
                     'monthly',1,15,'2026-11-15','00:00','2026-12-15',1,1),
                    (2,'Haus','expense',1,0,1,2,-5000,'Regelbeschreibung 2',
                     'monthly',1,20,'2026-11-20','00:00','2026-12-20',1,0);
                INSERT INTO recurring_runs(rule_id,due_on,booking_id) VALUES
                    (1,'2026-11-15',1),(2,'2026-11-20',2);
                INSERT INTO audit_events(actor_id,event,detail,client_ip)
                    VALUES (NULL,'recurring_posted_auto','1:2026-11-15:1','system'),
                           (NULL,'recurring_existing_booking','2:2026-11-20:2','system');
            """)
        self.ctx = production_booking_functions()
        self.payload = {}
        self.request = SimpleNamespace(
            headers={}, get_json=lambda silent=True: self.payload)
        self.role = 'admin'
        self.access = 'write'
        self.ctx.update(
            request=self.request, get_db=self.db,
            _mobile_require=self.authorize,
            _mobile_json_response=lambda data, status=200: dict(data, status=status),
            _mobile_denied=lambda status, message: {'status': status, 'error': message},
            audit=lambda db, event, detail, actor_id=None:
                db.execute('INSERT INTO audit_events(actor_id,event,detail,client_ip) '
                           'VALUES(?,?,?,?)', (actor_id, event, detail, 'test')),
        )

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def authorize(self, write=False):
        if self.access == 'invalid' or (write and (
                self.access != 'write' or self.role not in ('admin','editor'))):
            return None, {'status': 401, 'error': 'Unauthorized'}
        if write:
            with self.db() as db:
                mode = db.execute("SELECT value FROM meta WHERE key='finance_mode'").fetchone()[0]
            if mode != 'web':
                return None, {'status': 409, 'error': 'Web mode required'}
        return {'key_id': 3, 'user_id': 7, 'role': self.role, 'access': self.access}, None

    def current(self, booking_id):
        with self.db() as db:
            return dict(db.execute(self.ctx['_mobile_book_query']() +
                                   ' WHERE t.id=? AND t.is_template=0',
                                   (booking_id,)).fetchone())

    def revision(self, booking_id):
        return self.ctx['_mobile_book_hash'](self.current(booking_id))

    def balances(self):
        with self.db() as db:
            return {r['account_id']: r['balance_minor'] for r in
                    db.execute('SELECT account_id,balance_minor FROM account_snapshots')}

    def rules(self):
        with self.db() as db:
            return [dict(row) for row in db.execute('SELECT * FROM recurring_rules ORDER BY id')]

    def runs(self):
        with self.db() as db:
            return [dict(row) for row in db.execute('SELECT * FROM recurring_runs ORDER BY id')]

    def body(self, **fields):
        data = dict(kind='expense', date='2026-11-18', account_id=1,
                    to_account_id=0, category_id=1, payee_id=1,
                    amount_minor=14000, note='Einmalig korrigiert')
        data.update(fields)
        return data

    def call(self, booking_id, data=None, expected=None, key=None, delete=False):
        self.payload = self.body() if data is None else data
        self.request.headers = {
            'If-Match': expected if expected is not None else self.revision(booking_id),
            'Idempotency-Key': key or str(uuid.uuid4()),
        }
        method = 'mobile_api_delete_booking' if delete else 'mobile_api_update_booking'
        return self.ctx[method](booking_id)

    def test_auto_posted_entry_only_updates_booking_and_balances(self):
        before_rules, before_runs = self.rules(), self.runs()
        old_revision = self.revision(1)
        result = self.call(1, self.body(account_id=2, amount_minor=24000,
                                        note='Manuell angepasst'))
        self.assertEqual(result['status'], 200, result)
        self.assertTrue(result['saved'])
        self.assertEqual(self.balances(), {1:110000, 2:-4000, 3:30000})
        booking = self.current(1)
        self.assertEqual((booking['account_id'], booking['amount'], booking['note']),
                         (2, -24000, 'Manuell angepasst'))
        self.assertEqual(booking['origin'], 'web')
        self.assertEqual(booking['is_recurring'], 1)
        self.assertEqual(booking['is_rule_matched'], 0)
        self.assertNotEqual(self.revision(1), old_revision)
        self.assertEqual(self.rules(), before_rules)
        self.assertEqual(self.runs(), before_runs)

    def test_matched_imported_entry_retains_link_and_origin_semantics(self):
        rules, runs = self.rules(), self.runs()
        # Turn an already matched expense into a transfer between two accounts.
        result = self.call(2, self.body(kind='transfer', account_id=1,
                                        to_account_id=3, amount_minor=15000,
                                        note='Korrigierte Einzelbuchung'))
        self.assertEqual(result['status'], 200, result)
        self.assertEqual(self.balances(), {1:90000, 2:20000, 3:45000})
        entry = self.current(2)
        self.assertEqual((entry['to_account_id'], entry['category_id'], entry['amount']),
                         (3, 0, -15000))
        self.assertEqual(entry['origin'], 'financisto_edited')
        self.assertEqual(entry['is_recurring'], 0)
        self.assertEqual(entry['is_rule_matched'], 1)
        self.assertEqual(self.rules(), rules)
        self.assertEqual(self.runs(), runs)

    def test_revisions_if_match_permissions_and_mode(self):
        original_balances = self.balances()
        self.request.headers = {'Idempotency-Key': str(uuid.uuid4())}
        self.payload = self.body()
        self.assertEqual(self.ctx['mobile_api_update_booking'](1)['status'], 428)
        self.role = 'viewer'
        self.assertEqual(self.call(1)['status'], 401)
        self.role = 'admin'
        self.access = 'read'
        self.assertEqual(self.call(1)['status'], 401)
        self.access = 'write'
        with self.db() as db:
            db.execute("UPDATE meta SET value='import' WHERE key='finance_mode'")
        self.assertEqual(self.call(1)['status'], 409)
        with self.db() as db:
            db.execute("UPDATE meta SET value='web' WHERE key='finance_mode'")
        self.assertEqual(self.call(1, expected='a'*32)['status'], 409)
        self.assertEqual(self.balances(), original_balances)
        self.assertEqual(self.call(1)['status'], 200)
        # New idempotency key with stale revision MUST not alter the saved entry.
        self.assertEqual(self.call(1, expected='b'*32)['status'], 409)

    def test_idempotent_replay_and_conflicting_reuse(self):
        rev, key = self.revision(1), str(uuid.uuid4())
        body = self.body(amount_minor=16000)
        first = self.call(1, body, expected=rev, key=key)
        self.assertEqual(first['status'], 200)
        balances = self.balances()
        runs, rules = self.runs(), self.rules()
        self.assertEqual(self.call(1, body, expected=rev, key=key), first)
        self.assertEqual(self.balances(), balances)
        self.assertEqual(self.runs(), runs)
        self.assertEqual(self.rules(), rules)
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM mobile_api_receipts").fetchone()[0], 1)
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event='mobile_booking_updated'"
            ).fetchone()[0], 1)
        self.assertEqual(self.call(1, self.body(amount_minor=17000),
                                   expected=rev, key=key)['status'], 409)
        self.assertEqual(self.balances(), balances)

    def test_linked_delete_stays_forbidden_unlinked_delete_works(self):
        rules, runs, balances = self.rules(), self.runs(), self.balances()
        for booking_id in (1, 2):
            self.assertEqual(self.call(booking_id, {}, delete=True)['status'], 409)
        self.assertEqual(self.rules(), rules)
        self.assertEqual(self.runs(), runs)
        self.assertEqual(self.balances(), balances)
        self.assertEqual(self.call(3, {}, delete=True)['status'], 200)
        self.assertEqual(self.balances(), {1:101200, 2:20000, 3:30000})

    def test_next_automatic_occurrence_still_uses_original_rule(self):
        rules = self.rules()
        self.assertEqual(self.call(1, self.body(date='2026-11-19',
                                                 amount_minor=43000,
                                                 account_id=2))['status'], 200)
        self.assertEqual(self.rules(), rules)
        self.assertEqual(self.runs()[0]['due_on'], '2026-11-15')
        before_balances = self.balances()
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            new_id = recurring.post_one(db, 1, minimum=date(2026, 12, 15), automatic=True)
        self.assertGreater(new_id, 3)
        new_booking = self.current(new_id)
        self.assertEqual((new_booking['day'], new_booking['account_id'],
                          new_booking['amount'], new_booking['origin']),
                         ('2026-12-15', 1, -10000, 'web'))
        with self.db() as db:
            due = db.execute('SELECT due_on,booking_id FROM recurring_runs '
                             'WHERE rule_id=1 ORDER BY due_on DESC LIMIT 1').fetchone()
            nxt = db.execute('SELECT next_on FROM recurring_rules WHERE id=1').fetchone()[0]
        self.assertEqual(tuple(due), ('2026-12-15', new_id))
        self.assertEqual(nxt, '2027-01-15')
        self.assertEqual(self.balances()[1], before_balances[1] - 10000)
        self.assertEqual(self.balances()[2], before_balances[2])

    def test_failed_balance_change_rolls_back_booking_and_links(self):
        current, rules, runs = self.current(1), self.rules(), self.runs()
        with self.db() as db:
            db.execute('UPDATE account_snapshots SET balance_minor=NULL WHERE account_id=3')
        balances = self.balances()
        result = self.call(1, self.body(account_id=3))
        self.assertEqual(result['status'], 409)
        self.assertEqual(self.current(1), current)
        self.assertEqual(self.rules(), rules)
        self.assertEqual(self.runs(), runs)
        self.assertEqual(self.balances(), balances)


if __name__ == '__main__':
    unittest.main()
