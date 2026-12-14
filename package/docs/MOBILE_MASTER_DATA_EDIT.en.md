# Mobile API: edit and delete master data

**Dashboard v1.9.65 or later.** Base `/api/mobile/v1`. The existing account, category and payee GET list items gain a 32-character hexadecimal `revision`; previous fields are unchanged. `GET /capabilities` advertises `features.master_data_edit_delete: true` without removing previous features.

| Method | Path | Authorization |
| --- | --- | --- |
| PUT/DELETE | `/accounts/{id}` | Administrator only |
| PUT/DELETE | `/categories/{id}` | Administrator or editor |
| PUT/DELETE | `/payees/{id}` | Administrator or editor |

Every mutation requires `Authorization: Bearer <write API key>`, an active 2FA-enabled user, `finance_mode=web`, `Idempotency-Key: <UUID>` and the current `If-Match: <revision from GET>`.

PUT account: `{"title":"New Savings"}`; optional `currency_code` must match the existing currency; `active` and `included_in_total` are optional booleans. Balances are never modified.

PUT category: `{"title":"Groceries"}`; optional `kind` and `parent_id` must equal the existing values. Category hierarchy and kind are not implicitly migrated.

PUT payee: `{"title":"REWE"}`.

PUT success HTTP 200: `{"success":true,"saved":true,"id":12,"name":"REWE","revision":"<new-32-character-revision>"}`.

DELETE accepts no body or `{"confirm":true}`. Success HTTP 200: `{"success":true,"deleted":true,"id":12,"name":"REWE"}`.

Deletion is blocked for accounts with nonzero/unknown balances, transactions, recurring rules or default account references; categories with children, linked transactions, recurring rules, default settings or special accounting purposes; and payees referenced by bookings or recurring rules. No cascading deletions, currency conversion, category reparenting, balance edits, database migrations or backup-format changes.

Errors: 400 invalid JSON, names, UUID or fields; 401 unauthorized/read-only/non-2FA key; 403 editor changing accounts; 404 missing record; 409 stale revision, conflicting UUID, linked/locked record or non-web finance mode; 428 missing/invalid `If-Match`; 500 unexpected database error and full rollback.

A SQLite `BEGIN IMMEDIATE` transaction protects the revision check, write, audit and idempotency receipt. After a timeout, retry only with the same UUID, original `If-Match` and unchanged body, then refresh the relevant GET list.
