# Mobile API – Übersicht / Overview (v1.9.70)

**Basis / Base:** `/api/mobile/v1`. Die serverseitige API ist versioniert; bestehende URLs bleiben stabil. Diese Seite ist der zentrale Einstiegspunkt für FieLanzen und externe Clients. / This page is the central index for the versioned Mobile API.

## Persönliche Geräte-API-Schlüssel / Personal device credentials

Angemeldete Benutzer können unter **Meine Geräte** (`GET /settings/mobile-keys`) eigene Schlüssel erstellen, sperren und löschen. Viewer dürfen nur Leseschlüssel erstellen; Editor/Admin dürfen auch Schreibschlüssel erstellen. Die Administrator-Übersicht unter `/settings` bleibt erhalten. Der vollständige Schlüssel wird nur bei Erstellung gezeigt. / Signed-in users can manage their own device keys under **My devices**; viewers can issue read-only keys, editors/admins can also issue write keys. The full token is shown only once. Existing Android app 0.2.13 clients and Bearer tokens remain compatible.

## Authentifizierung / Authentication

All protected operations require `Authorization: Bearer <API_TOKEN>`. Keys are issued and revoked by an authorized user in the dashboard settings, and permissions depend on the linked user's role and the key's read/write scope. Never commit tokens. For write operations, 2FA and the active web finance mode are required where documented. Prefer `GET /capabilities` to detect supported features.

```bash
curl -H "Authorization: Bearer $FIELANZEN_API_TOKEN" \
  "https://example.org/api/mobile/v1/accounts"
```

## Endpoint-Übersicht / Endpoint index

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/`, `/status`, `/capabilities` | Server status and feature flags |
| GET | `/session` | Authorized user/session |
| GET | `/accounts`, `/categories`, `/payees`, `/currencies` | Master data |
| POST | `/accounts`, `/categories`, `/payees` | Create master data |
| PUT, DELETE | `/accounts/{id}`, `/categories/{id}`, `/payees/{id}` | Edit/delete master data |
| POST | `/accounts/{id}/reconcile` | Reconcile account balance |
| GET, POST | `/bookings` | List/create bookings |
| PUT, DELETE | `/bookings/{id}` | Edit individual booking (including recurring-linked occurrences); linked DELETE remains protected |
| GET, POST | `/recurring` | List/create recurring rules |
| PUT, DELETE | `/recurring/{id}` | Edit/delete recurring rule |
| PUT | `/recurring/{id}/mode` | Change recurring mode |
| POST | `/recurring/{id}/post` | Post recurring rule |
| GET | `/reports/monthly` | Monthly reports |

All paths in this table are relative to the base path. Query parameters, request fields and response contracts are documented in the feature-specific guides. Do not assume that all API keys have write access.

## Detaildokumentation / Detailed references

- [Master data creation – Deutsch](MOBILE_MASTER_DATA.de.md) · [English](MOBILE_MASTER_DATA.en.md)
- [Master data editing/deletion – Deutsch](MOBILE_MASTER_DATA_EDIT.de.md) · [English](MOBILE_MASTER_DATA_EDIT.en.md)
- [Monthly reports – Deutsch](MOBILE_MONTHLY_REPORTS.de.md) · [English](MOBILE_MONTHLY_REPORTS.en.md)
- [Individual booking edits – Deutsch](MOBILE_BOOKING_EDIT.de.md) · [English](MOBILE_BOOKING_EDIT.en.md)
- [Recurring rules – Deutsch](MOBILE_RECURRING_API.de.md) · [English](MOBILE_RECURRING_API.en.md)
- [Account reconciliation – Deutsch](MOBILE_RECONCILIATION.de.md) · [English](MOBILE_RECONCILIATION.en.md)

## Stammdaten sicher ändern / Safe master-data updates

`GET /accounts`, `GET /categories` and `GET /payees` provide a `revision` per item. For PUT/DELETE provide the matching `If-Match` revision, a unique UUID in `Idempotency-Key`, a write-enabled bearer key and the permissions required by the endpoint. Accounts are admin-only; categories and payees also allow editors where authorized. Used or linked records cannot be deleted with cascading side effects.

```bash
curl -X PUT "https://example.org/api/mobile/v1/payees/12" \
  -H "Authorization: Bearer $FIELANZEN_API_TOKEN" \
  -H "Content-Type: application/json" \
  -H "If-Match: <revision-from-GET>" \
  -H "Idempotency-Key: <fresh-UUID>" \
  -d '{"title":"New payee name"}'
```

HTTP `401` denotes missing/insufficient API authentication, `403` role restrictions, `409` conflicts (including linked entries or stale revisions), and `428` a missing/invalid precondition for applicable master-data mutations. Refer to the detailed specifications for operation-specific errors.

**Scope:** This is a practical API index, not a complete OpenAPI 3.0 machine-readable schema. Any unspecified endpoint details should be verified against the corresponding implementation and its dedicated reference before integration.
