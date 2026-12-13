# Mobile API: Master Data Creation (from 1.9.62-dev.5)

FieLanzen Offline Android 0.2.5 adds server-side account, category and payee creation using optional, versioned Mobile API endpoints.

## Authorization and capability

`GET /api/mobile/v1/capabilities` reports `features.master_data_write: true` only when these endpoints are supported. Earlier servers do not advertise this flag; the app must keep creation unavailable on such installations.

POST operations require an authenticated bearer API key with **write access**, an active 2FA-enrolled user and authoritative `web` finance mode. Account creation is **administrator-only**; category and payee creation is available to administrators and editors. Cookie sessions do not authorize API operations.

Every POST request requires JSON and a unique **Idempotency-Key UUID**. Replaying the same UUID with an identical body returns the original response; changing the body produces a conflict. Database mutation, audit and idempotency receipt are committed atomically.

## Routes

| Method | Path | JSON | Behavior |
|---|---|---|---|
| GET | `/api/mobile/v1/currencies` | – | Read existing configured currencies, symbols and decimal counts. |
| POST | `/api/mobile/v1/accounts` | `{"title":"Savings","currency_code":"EUR"}` | Create an active account with a **zero** starting balance. Reconcile actual balances separately. Admin only. |
| GET | `/api/mobile/v1/categories` | – | Adds nullable `parent_id` to existing list items. |
| POST | `/api/mobile/v1/categories` | `{"title":"Food","kind":"expense","parent_id":12}` | Optional parent must have matching expense/income kind. |
| POST | `/api/mobile/v1/payees` | `{"title":"New payee"}` | Create a standalone payee without creating a booking. |

All existing GET endpoints are retained. Successful POST responses return HTTP 201 and `{"id":123,"saved":true,"name":"..."}`, with no edits or deletions of existing master data.

Invalid bodies return 400, duplicates or conflicting UUIDs return 409, missing/invalid write authorization returns 401, and non-admin account creation returns 403. Responses use `Cache-Control: private, no-store`.

## Safety and deployment

The endpoints never modify existing bookings, balances, recurring rules, local Android SQLite data, schema or backup formats. New categories use the existing nested-set insertion helper. On uncertain write outcomes, the app must preserve and reconcile the originally saved UUID rather than generating a fresh operation.

This backend version must be **installed on the running Dashboard server** before the new Android UI can create master data. Merely updating the Android app or the GitHub backend branch does not deploy the API.
