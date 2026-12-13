# Mobile API: read and create master data

**Dashboard v1.9.64 and later** · Base: `/api/mobile/v1` · server-side data only

The existing Mobile API is extended with account, category, subcategory and payee creation. It does not synchronize locally stored Android records or modify existing transactions, balances, recurring rules or backup formats.

## Endpoints and authorization

| Method | Path | Authorization |
| --- | --- | --- |
| GET | `/capabilities` | Existing public feature discovery |
| GET | `/currencies` | Authenticated read/write key |
| GET | `/accounts` | Existing authenticated read/write key |
| GET | `/categories` | Authenticated read/write key; now includes `parent_id` |
| GET | `/payees` | Existing authenticated read/write key |
| POST | `/accounts` | Write key, active administrator, enabled 2FA, `finance_mode=web` |
| POST | `/categories` | Write key, active administrator or editor, enabled 2FA, `finance_mode=web` |
| POST | `/payees` | Write key, active administrator or editor, enabled 2FA, `finance_mode=web` |

Authenticate with `Authorization: Bearer <Mobile-API-Key>`. Existing key revocation, user version and 2FA requirements remain in effect. `GET /capabilities` advertises `features.master_data_write: true`, preserving all existing capabilities.

## Requests and responses

Every POST requires JSON and `Idempotency-Key: <UUID>`. Always reuse the original UUID when retrying the same request after a timeout; never retry an uncertain create with a fresh UUID.

**Account**: `POST /accounts`
```json
{"title":"Savings","currency_code":"EUR"}
```
201 response:
```json
{"id":42,"name":"Savings","title":"Savings","currency":"EUR","currency_code":"EUR","symbol":"€","decimals":2,"balance_minor":0,"active":true,"included_in_total":true,"saved":true}
```
New accounts are active `CASH` accounts with zero opening balance and included in totals. Only existing server-side currency codes are accepted.

**Category**: `POST /categories`
```json
{"title":"Groceries","kind":"expense"}
```
**Subcategory**, same endpoint:
```json
{"title":"Fruit","kind":"expense","parent_id":12}
```
201 response:
```json
{"id":43,"name":"Fruit","title":"Fruit","kind":"expense","parent_id":12,"saved":true}
```
`kind` must be `income` or `expense`. Parents must exist and match the category kind. The existing nested-set `lft/rgt` hierarchy is maintained. Duplicate names under the same parent and kind are rejected.

**Payee**: `POST /payees`
```json
{"title":"REWE"}
```
201 response:
```json
{"id":44,"name":"REWE","title":"REWE","saved":true}
```

**Currencies**: `GET /currencies`
```json
{"items":[{"code":"EUR","symbol":"€","decimals":2}]}
```
The actual response lists all currencies configured on the server.

**Categories**: `GET /categories` retains existing `id`, `name`, `kind` fields and adds `parent_id` (`null` for top-level categories). Other GET responses remain backward-compatible.

## Validation, failures and replay

- **400** invalid JSON, fields, UUID, category kind, unknown currency/parent, blank names or names exceeding 100 characters (accounts/categories) or 120 (payees).
- **401** invalid or read-only key, inactive or non-2FA user, insufficient base write privileges.
- **403** an editor trying to create an account.
- **409** duplicate name, reused UUID with a different payload, or `finance_mode` other than `web`.
- **500** unexpected database error; the transaction is rolled back.

Create and receipt persist atomically in the existing SQLite transaction and `mobile_api_receipts` table. Replaying a successful request returns the same 201 body with no new row or audit event. Android should refresh the relevant GET list after a successful creation and should never treat a timeout as a reason to use a new key.
