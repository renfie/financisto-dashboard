# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""Shared transaction-scoped master-record revision, editing and deletion.
Callers must hold BEGIN IMMEDIATE. No schema, ledger or balance migrations.
"""
import hashlib
import json

class MasterMissing(LookupError):
    pass

class MasterConflict(ValueError):
    pass

TABLES={'account':'accounts','category':'categories','payee':'payees'}

def record(db,kind,ident):
    if kind not in TABLES or type(ident) is not int or ident<=0:
        raise MasterMissing('Ungültiger Stammdatensatz.')
    if kind=='account':
        row=db.execute("""SELECT a.id,a.title,a.currency_id,a.kind,c.code currency_code,
               s.balance_minor,s.is_active,s.include_in_totals
               FROM accounts a JOIN currencies c ON c.id=a.currency_id
               LEFT JOIN account_snapshots s ON s.account_id=a.id WHERE a.id=?""",(ident,)).fetchone()
    elif kind=='category':
        row=db.execute('SELECT id,title,lft,rgt,kind FROM categories WHERE id=?',(ident,)).fetchone()
    else:
        row=db.execute('SELECT id,title FROM payees WHERE id=?',(ident,)).fetchone()
    if row is None:
        raise MasterMissing('Stammdatensatz nicht gefunden.')
    return row

def _category_parent(db,row):
    parent=db.execute('''SELECT id FROM categories WHERE lft<? AND rgt>?
                         ORDER BY lft DESC LIMIT 1''',(row['lft'],row['rgt'])).fetchone()
    return parent['id'] if parent else None

def revision(db,kind,ident):
    row=record(db,kind,ident)
    values={k:row[k] for k in row.keys()}
    if kind=='category':
        values['parent_id']=_category_parent(db,row)
    return hashlib.sha256(json.dumps([kind,values],ensure_ascii=False,
             sort_keys=True,separators=(',',':')).encode()).hexdigest()[:32]

def _clean_name(value,maximum):
    if not isinstance(value,str) or not value.strip() or len(value.strip())>maximum or any(ord(x)<32 or ord(x)==127 for x in value):
        raise ValueError(f'Name muss 1 bis {maximum} Zeichen ohne Steuerzeichen enthalten.')
    return value.strip()

def update(db,kind,ident,data,reserved_names=()):
    row=record(db,kind,ident)
    if not isinstance(data,dict):
        raise ValueError('JSON-Objekt erforderlich.')
    allowed={'account':{'title','currency_code','active','included_in_total'},
             'category':{'title','kind','parent_id'},'payee':{'title'}}[kind]
    if 'title' not in data or not set(data)<=allowed:
        raise ValueError('Ungültige Stammdatenfelder; title ist erforderlich.')
    title=_clean_name(data['title'],120 if kind=='payee' else 100)
    table=TABLES[kind]
    if kind=='category':
        if row['title'].casefold() in reserved_names and title.casefold()!=row['title'].casefold():
            raise MasterConflict('Systemkategorie kann nicht umbenannt werden.')
        if 'kind' in data and data['kind']!=('income' if row['kind']==1 else 'expense'):
            raise MasterConflict('Kategorieart kann bei vorhandenen Kategorien nicht geändert werden.')
        if 'parent_id' in data and data['parent_id']!=_category_parent(db,row):
            raise MasterConflict('Kategorieverschiebungen sind zum Schutz der Hierarchie nicht zulässig.')
        for other in db.execute('SELECT id,title FROM categories WHERE kind=? AND id<>?',(row['kind'],ident)):
            sibling=record(db,'category',other['id'])
            if other['title'].casefold()==title.casefold() and _category_parent(db,sibling)==_category_parent(db,row):
                raise MasterConflict('Kategorie existiert in dieser Ebene bereits.')
    elif db.execute('SELECT 1 FROM '+table+' WHERE title=? COLLATE NOCASE AND id<>?',(title,ident)).fetchone():
        raise MasterConflict('Name ist bereits vorhanden.')
    if kind=='account':
        if 'currency_code' in data and (not isinstance(data['currency_code'],str) or data['currency_code'].upper()!=row['currency_code'].upper()):
            raise MasterConflict('Kontowährung darf nicht durch Umbenennung verändert werden.')
        for flag in ('active','included_in_total'):
            if flag in data and type(data[flag]) is not bool:
                raise ValueError(f'{flag} muss true oder false sein.')
        if 'active' in data or 'included_in_total' in data:
            if row['balance_minor'] is None:
                raise MasterConflict('Konto besitzt keinen bekannten Kontostand.')
            db.execute('''UPDATE account_snapshots SET is_active=?,include_in_totals=? WHERE account_id=?''',
                       (int(data.get('active',bool(row['is_active']))),
                        int(data.get('included_in_total',bool(row['include_in_totals']))),ident))
    db.execute('UPDATE '+table+' SET title=? WHERE id=?',(title,ident))
    return title

def delete(db,kind,ident,reserved_names=()):
    row=record(db,kind,ident)
    if kind=='category':
        if row['title'].casefold() in reserved_names:
            raise MasterConflict('Systemkategorie darf nicht gelöscht werden.')
        if row['rgt']!=row['lft']+1:
            raise MasterConflict('Kategorie besitzt Unterkategorien.')
    checks={
        'account':(('transactions','account_id'),('transactions','to_account_id'),
                   ('recurring_rules','account_id'),('recurring_rules','to_account_id')),
        'category':(('transactions','category_id'),('recurring_rules','category_id')),
        'payee':(('transactions','payee_id'),('recurring_rules','payee_id'))
    }
    for table,column in checks[kind]:
        if db.execute('SELECT 1 FROM '+table+' WHERE '+column+'=? LIMIT 1',(ident,)).fetchone():
            raise MasterConflict('Stammdatensatz ist in Buchungen oder Wiederholungsregeln verwendet.')
    meta_keys={'account':('default_account_id',),
               'category':('default_expense_category_id','default_category_id'),'payee':()}
    for key in meta_keys[kind]:
        if db.execute('SELECT 1 FROM meta WHERE key=? AND value=?',(key,str(ident))).fetchone():
            raise MasterConflict('Stammdatensatz ist als Standardwert eingestellt.')
    if kind=='account':
        if row['balance_minor'] is None or int(row['balance_minor'])!=0:
            raise MasterConflict('Konten dürfen nur mit bekanntem Saldo 0 gelöscht werden.')
        db.execute('DELETE FROM account_snapshots WHERE account_id=?',(ident,))
    if db.execute('DELETE FROM '+TABLES[kind]+' WHERE id=?',(ident,)).rowcount!=1:
        raise MasterMissing('Stammdatensatz nicht gefunden.')
    if kind=='category':
        db.execute('UPDATE categories SET lft=lft-2 WHERE lft>?',(row['rgt'],))
        db.execute('UPDATE categories SET rgt=rgt-2 WHERE rgt>?',(row['rgt'],))
    return row['title']
