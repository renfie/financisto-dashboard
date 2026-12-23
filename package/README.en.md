# Financisto Dashboard — Installation and Operations (English)

## Requirements

A Linux host with Python 3, Docker Engine and Docker Compose; a normal Linux account that owns the project directory and may access the Docker daemon. Do not run install or update scripts with `sudo` or as root.

The application uses Docker containers for the dashboard, a background worker, notifications, and Caddy (HTTPS). Account data, configuration, and secrets are persisted via bind mounts on the host, not in disposable containers.

## New installation

Extract the release ZIP into its own directory. From inside the release's `package` directory:

```bash
cd package
./install.sh
```

The setup wizard configures the project as the current user and checks the required environment and secrets. For interrupted initial setup:

```bash
./install.sh --resume
```

Verify an existing configuration:

```bash
./install.sh --verify
```

Do not install over an existing project directory or copy the release's `package/` tree directly onto production data.

## Update an existing installation

Extract a newer release into **a different directory** from the production installation. Run the updater as the normal user who owns the existing project:

```bash
/path/to/financisto-release-1.9.70/update.sh /path/to/existing/financisto-dashboard
```

Existing installations can be updated with the current release archive without reinstalling the dashboard. The updater checks the directory structure, Docker access, file ownership and Python syntax before making changes. It backs up the prior source and uses SQLite's online backup API to create a consistent database snapshot. Configuration is preserved in the host's `.env` and secrets remain on the host.

The user-facing `.env` values such as `SITE_HOST`, `SITE_ADDRESSES`, `APP_TITLE`, `APP_SUBTITLE` and `APP_FOOTER` are retained when updating. Repository example hostnames (`finance.example.org`) are placeholders only and must be replaced for a **new installation**.

**Never use `docker compose down -v` on an existing installation**: removing volumes may remove information needed to restore the service.

## Caddy and HTTPS

Caddy is bundled with the Docker Compose application and is responsible for internal HTTPS and reverse-proxy access to the dashboard. It uses `tls internal`, so its local CA must be explicitly trusted for direct browser access. When using an upstream Nginx Proxy Manager, terminate public TLS there with a publicly trusted certificate and correctly configure proxy trust. Persistent `caddy/data/` and `caddy/config/` survive updates.

Read the full [Caddy and HTTPS guide](docs/CADDY.en.md) or the [German version](docs/CADDY.de.md).

## Data management

- **Manual import:** Financisto Android `.backup` archives can be imported explicitly using the web interface.
- **Automatic import:** Optional SFTP/FolderSync import can be enabled or disabled in the administrative interface.
- **Source-of-truth modes:** Financisto can remain the authoritative source, or the web application may become authoritative after an explicit switch. Import controls prevent unapproved overwrites of web changes.
- **Export:** Import/return-export compatibility has caveats; some operations involving Android restores remain experimental. Test round trips on nonproduction data.
- **Accounts and transactions:** Use the web interface to manage transactions and transfers where allowed by the active source-of-truth mode and assigned user role.
- **Recurring transactions:** Can be set to paused, manual, or automatic execution by authorized users; the background worker checks eligible schedules periodically.
- **Notifications:** Gotify, Telegram and Web Push support configuration per their respective administrative settings.

## Backups and recovery

The application's SQLite backups are **not** Android Financisto `.backup` archives. The background backup worker creates consistency-checked database snapshots. Store an additional encrypted copy away from the Docker host.

When restoring, preserve the original application secret: TOTP and other encrypted information cannot necessarily be recovered with a newly generated secret. The existing `restore.sh` includes verification and interactive confirmation.

See [Backup & Restore](docs/BACKUP_RESTORE.md) (German). Test a recovery in a separate installation before depending on it for production.

## Access control and security

The dashboard supports administrator, editor and read-only roles, login, and two-factor authentication. The dashboard can be served over HTTPS via Caddy. Only enable optional public access after TLS, user accounts and two-factor enrollment are complete.

Never publish or commit real `.env` files, SQLite databases, user backups, personal bank data, login tokens, keys, or material in the bind-mounted `data/`, `secrets/` or `caddy/` folders.

## Branding and language

The application now supports **German and English**. Use the DE / EN control on the login screen or in the navigation to switch for the current session. The installer asks for a language at setup; its choice becomes the default and can be overridden by every user. The chosen interface language is not saved in financial data or user profiles. See [Language settings](docs/LANGUAGE.en.md).

Existing display names such as `APP_TITLE`, `APP_SUBTITLE`, and `APP_FOOTER` can be customized in `.env`. Their configured values survive normal updates.

## More detailed documentation

- [Original detailed guide (German)](README.md)
- [Backup and restore (German)](docs/BACKUP_RESTORE.md)
- [Branding (German)](docs/BRANDING.md)
- [Notifications (German)](docs/NOTIFICATIONS.md)
- [Recurring transactions (German)](docs/RECURRING.md)
- [Financisto export and limitations (German)](docs/FINANCISTO_EXPORT.md)
- [PWA and Android installation (German)](docs/PWA_ANDROID.md)
- [Telegram transactions (German)](docs/TELEGRAM_BOOKINGS.md)

## License and upstream

The independent dashboard is licensed under [GPL-2.0-only](../LICENSE). Refer to [NOTICE.md](../NOTICE.md) for attribution. The original Financisto Android project is at https://github.com/dsolonenko/financisto.


## Copyright and redistribution

Copyright © 2026 René Fieler (RenFie). First-party source files are licensed under **GNU GPL v2 only (GPL-2.0-only)**. Keep existing copyright, license and warranty notices when distributing copies. Clearly mark modified files and change dates, include the complete GPLv2 license, and provide corresponding source code or another GPLv2 §3-compliant option with distributed executables. See [LICENSE](../LICENSE) and [NOTICE.md](../NOTICE.md). Third-party rights remain with their owners.

## Mobile API: recurring rules (development)

The authenticated `/api/mobile/v1/recurring` interface exposes server-managed recurring rules to FieLanzen Android. Rules remain **on the dashboard server only**; there is no synchronization with the Android app's local recurring rules. `GET /api/mobile/v1/capabilities` advertises `features.recurring_rules: true` when available.

Use the existing Bearer API key. Read-only keys can list rules; mutations require a write key, an administrator/editor account and `finance_mode=web`. New and edited rules are paused until activated explicitly; only administrators can enable automatic execution. Booking execution uses the existing dashboard recurring worker and transactional ledger logic.

Endpoints: `GET/POST /api/mobile/v1/recurring`, `PUT/DELETE /api/mobile/v1/recurring/{id}`, `PUT /api/mobile/v1/recurring/{id}/mode`, and `POST /api/mobile/v1/recurring/{id}/post`. All mutations require a UUID `Idempotency-Key`; operations on existing rules also require the current 32-character `If-Match` revision. Manual posting requires `{"confirm":"BUCHEN"}`; archival requires the exact rule title. Never retry a timed-out posting with a new idempotency key.

The original recurring dates, execution history, past postings, balances, exported backup formats and API key format are retained. Further details: [Mobile recurring API](docs/MOBILE_RECURRING_API.en.md).

## Complete monthly Mobile API reports (development)

`GET /api/mobile/v1/reports/monthly` calculates up to 36 months of complete server-side ledger history; the default is 12 months including the current month. Filter by currency, account and category hierarchy. Transfers are reported separately; pass-through/balance adjustments are excluded, and future-dated bookings never silently become realized income or expense. Dashboard comparison, historical timeline and API share one aggregation function. Existing read-only API credentials suffice. **Capability: `features.monthly_reports=true` (development).** Details: [Monthly reports API](docs/MOBILE_MONTHLY_REPORTS.en.md).

**Historical highlights (development extension):** The monthly API also supplies `highlights.largest_expense` and `highlights.largest_income` with date, positive minor-unit amount, payee and full category path; `null` when no qualifying entry exists. The web historical panels reuse the exact same query helper. Optional `q` filters both monthly values and highlights. The optional capability `history_highlights: true` accompanies unchanged `monthly_reports`. Read-only.

## Mobile API account reconciliation

`POST /api/mobile/v1/accounts/{account_id}/reconcile` shares one transaction-safe helper with the Web form. Requires a Bearer write key, enabled admin/editor, `finance_mode=web` and UUID `Idempotency-Key`. The signed integer request fields are `actual_balance_minor`, `expected_balance_minor`, and `note` (up to 500 characters). Stale balances return `409 Conflict`, while zero changes create no booking. Adjustment categories stay out of normal monthly income/expense reports. Capability: `account_reconciliation: true`. [API reference](docs/MOBILE_RECONCILIATION.en.md).


## Dashboard release 1.9.61 (2026-11-26)

Includes Mobile API server recurring rules, complete monthly/history reports and secure account reconciliation. The development branch implementation is now released on `main`. Existing finance data and backup formats remain intact. [Changelog](CHANGELOG.en.md).



## Release 1.9.62 (2026-12-03)

The mobile dashboard and booking-entry history display transaction notes inside collapsed booking cards. Existing transactions, reports and API endpoints are unchanged.



## Release 1.9.63 (2026-12-12)

Mobile dashboard and booking-entry cards now display color-coded income, expense, recurring and special-transaction badges without expanding. Desktop recurring indicators use the same visual language. [Changelog](CHANGELOG.en.md).



## Release 1.9.64 (2026-12-13)

The Mobile API now supports creating accounts, categories, subcategories and payees, plus listing existing server currencies. Mutations require an authorized 2FA-enabled API write key, `finance_mode=web`, and UUID idempotency. Categories also expose `parent_id`. [API reference](docs/MOBILE_MASTER_DATA.en.md).



## Release 1.9.65 (2026-12-14)

Revision-safe Mobile API editing/deletion of accounts, categories and payees with idempotent writes and safeguards for linked finance records. [API reference](docs/MOBILE_MASTER_DATA_EDIT.en.md).

## Release 1.9.66 – Master-data UI and Mobile API

Accounts, categories and payees now use a more compact responsive layout in settings. Save, delete, activate/deactivate and clear-search actions use accessible icon buttons; the existing search and workflows remain intact.

The central [Mobile API index](docs/MOBILE_API.md) links to the existing feature references (master data, monthly reporting, recurring rules and account reconciliation). API contracts and financial data are unchanged.

## Release 1.9.67

**Instant search:** Dashboard entries are filtered locally as you type; the server-wide query across the selected period follows after a 250 ms typing pause. **Enter bookings** now offers immediate filtering of the latest 100 web bookings in both desktop tables and mobile cards, with a match count and reset action.

**A5 monthly sheet:** Tighter print spacing and a dynamic print scale help the complete sheet fit on one page. The “Skip to content” link is excluded from printing. In Chrome, select **A5 portrait, 100% scale**, and disable extra browser headers and footers. Exceptionally long records may exceed the physical limits of A5; records are never intentionally cropped.

The existing, explicitly labeled older sample images remain in the README. Generated designs that do not faithfully match the app have **not** been committed.

## Release 1.9.68

**Uninterrupted dashboard quick search:** Displayed bookings filter immediately as you type. All matching transactions within the selected period are retrieved in the background without reloading the page. Keyboard focus and caret stay in the search box; counts, pagination, sorting and CSV export are updated. Enter, Search and Reset also avoid full-page navigation.

The existing booking-entry, master-data management and A5 monthly-sheet features remain unchanged.

## Release 1.9.69

**Edit one recurring-linked transaction through the Mobile API:** `PUT /api/mobile/v1/bookings/{id}` now accepts a previously posted or rule-matched occurrence. Only that booking and its account balances are updated; recurring rules and future due dates are not affected. Provenance and run links, DELETE protection, permissions, `If-Match` and UUID idempotency remain intact.

Includes transaction-focused regression tests and an [individual booking edit API guide](docs/MOBILE_BOOKING_EDIT.en.md). **The Android app is unchanged.**

## Release 1.9.70

**Personal device keys:** Signed-in users can manage their own Android API credentials in **My devices**. Viewers are restricted to read-only keys. Admin cross-user management remains available; foreign IDs are protected. Last use is not recorded. Existing Mobile API and Android app 0.2.13 are unchanged.
