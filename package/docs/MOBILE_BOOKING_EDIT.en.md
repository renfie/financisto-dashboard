# Mobile API: Editing individual bookings (Dashboard 1.9.69+)

Base path: `/api/mobile/v1`. The dashboard owns the server ledger; this endpoint does not modify the Android app.

## Authorization and optimistic concurrency

- `GET /bookings` returns the signed `amount_minor`, a 32-character `revision`, plus `is_recurring` and `is_rule_matched`.
- `PUT /bookings/{id}` requires an authorized admin/editor Bearer write key, authoritative Web finance mode, `If-Match: <revision>` and `Idempotency-Key: <UUID>`.
- Fetch the new revision after a successful update. A stale revision yields `409 Conflict`; a missing/malformed revision yields `428`. Replaying an identical request with the same UUID returns its stored receipt without applying the balance delta twice.

## Already posted or matched recurring entries

**New:** PUT is allowed for both actual automatic/manual occurrences (`is_recurring=true`) and existing bookings linked to a recurring rule (`is_rule_matched=true`).

Only `transactions.id={id}` is changed. `recurring_runs`, the `recurring_rules` row, the due-date link and all future rule execution settings stay untouched. This holds even when editing date, amount, payee, category or account. The update transaction reverses the old balance effects and applies the new ones, including both sides of transfers.

The `origin` field follows the existing Web edit semantics: `web` remains `web`, while a non-Web origin becomes `financisto_edited`. Recurring badges are derived from unchanged recurring-run and audit data.

**Unchanged:** `DELETE /bookings/{id}` still returns `409` for linked recurring occurrences. Editing an individual historical entry does not edit or pause the recurring rule.

## Example request

```http
PUT /api/mobile/v1/bookings/123
Authorization: Bearer <API_TOKEN>
Content-Type: application/json
If-Match: <revision-from-GET>
Idempotency-Key: <new-UUID>

{
  "kind": "expense",
  "date": "2026-12-15",
  "account_id": 1,
  "to_account_id": 0,
  "category_id": 2,
  "payee_id": 5,
  "amount_minor": 1299,
  "note": "Correct this occurrence only"
}
```

The **write JSON** `amount_minor` must be positive; `kind` determines the stored sign. A successful PUT returns `{"id":123,"deleted":false,"saved":true}`. Obtain the updated revision and recurring flags through `GET /bookings`.

No database migration or new API endpoint is required.
