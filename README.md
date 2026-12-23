# Financisto Dashboard (FieLanzen)

**Language / Sprache:** **English** | [Deutsch](README.de.md)

<p align="center">
  <img src="package/static/sea-wolves-logo.webp" alt="Sea Wolves dashboard logo" width="260">
</p>


**An independent, self-hosted personal-finance dashboard for Docker**, featuring transaction management, financial reporting, recurring transactions, an installable PWA, and import/export compatibility with [Financisto](https://github.com/dsolonenko/financisto) backups.

**Official release v1.9.70:** [Download ZIP and checksum](https://github.com/renfie/financisto-dashboard/releases/latest) · [Release history](https://github.com/renfie/financisto-dashboard/releases).


## Release 1.9.70

**Self-service Android device keys:** Every signed-in user now has a **My devices** page to create, revoke and permanently delete their own device API keys. Admins/editors can request read/write access; viewers can request read-only access. Other users' credentials are inaccessible; admins retain cross-user management. Existing Android tokens and Mobile API endpoints remain compatible.

Full secrets are shown only on creation. Device name, permission, issue time and status are shown; last-use timestamps are not yet recorded. The Android app 0.2.13 is unchanged.

## Release 1.9.69

**Edit one recurring-linked transaction through the Mobile API:** `PUT /api/mobile/v1/bookings/{id}` now accepts a previously posted or rule-matched occurrence. Only that booking and its account balances are updated; recurring rules and future due dates are not affected. Provenance and run links, DELETE protection, permissions, `If-Match` and UUID idempotency remain intact.

Includes transaction-focused regression tests and an [individual booking edit API guide](package/docs/MOBILE_BOOKING_EDIT.en.md). **The Android app is unchanged.**

## Release 1.9.68

**Uninterrupted dashboard quick search:** Displayed bookings filter immediately as you type. All matching transactions within the selected period are retrieved in the background without reloading the page. Keyboard focus and caret stay in the search box; counts, pagination, sorting and CSV export are updated. Enter, Search and Reset also avoid full-page navigation.

The existing booking-entry, master-data management and A5 monthly-sheet features remain unchanged.

## Release 1.9.67

**Instant search:** Dashboard entries are filtered locally as you type; the server-wide query across the selected period follows after a 250 ms typing pause. **Enter bookings** now offers immediate filtering of the latest 100 web bookings in both desktop tables and mobile cards, with a match count and reset action.

**A5 monthly sheet:** Tighter print spacing and a dynamic print scale help the complete sheet fit on one page. The “Skip to content” link is excluded from printing. In Chrome, select **A5 portrait, 100% scale**, and disable extra browser headers and footers. Exceptionally long records may exceed the physical limits of A5; records are never intentionally cropped.

The existing, explicitly labeled older sample images remain in the README. Generated designs that do not faithfully match the app have **not** been committed.

## Release 1.9.66

Account, payee and category management is more compact and responsive. Accessible icon buttons are used to save, delete, activate/deactivate and clear searches. Existing search and editing workflows, transactions and balances remain unchanged.

The central [Mobile API index](package/docs/MOBILE_API.md) brings together authentication, endpoint summaries and links to the existing detailed references. API contracts and financial data remain unchanged.

## Release 1.9.65

The Mobile API now supports revision-safe editing and deletion of accounts, categories and payees, with UUID idempotency, 2FA authorization and protection for balances, nested categories and referenced transactions. Existing GET lists add `revision`. See [the Mobile master-data editing reference](package/docs/MOBILE_MASTER_DATA_EDIT.en.md).

## Release 1.9.64

FieLanzen-compatible Mobile API master-data creation: existing currencies can be listed, administrators can create zero-balance accounts, and administrators/editors can create categories (including nested subcategories) and payees. All mutations require existing 2FA-protected API write credentials, the authoritative web finance mode, and an idempotency UUID. `GET /categories` now adds `parent_id` without changing the existing fields; `features.master_data_write` is enabled. Data, balances, previous endpoints, and backups are unchanged. See [Mobile master-data API](package/docs/MOBILE_MASTER_DATA.en.md).

## Release 1.9.63

Both mobile booking lists now show instantly recognizable income (green), expense (red), recurring (gold), and neutral transaction-type badges in collapsed cards. Existing desktop booking-type indicators remain available, with matching recurring colors. Special transactions are not mislabeled as ordinary income/expenses; notes and transaction amounts remain visible. Accounting data and APIs remain unchanged.

## Release 1.9.62

Both compact mobile transaction lists now show booking notes directly in the collapsed rows. Short notes are fully visible; long notes are clamped to two lines and remain available in expanded transaction details. Desktop tables and accounting data are unchanged.

## Release 1.9.61

The current dashboard development is now on `main`, with server-side recurring rules, complete Mobile API monthly/history reports, secure account reconciliation and consistent desktop/mobile transaction views. Accounting data and backups remain unchanged. See [release notes](CHANGELOG.en.md).

## Features

- Manage accounts, transactions, transfers, payees, and categories with user roles and two-factor authentication
- Monthly reports, household spending summaries, account balances, historical comparisons, and printable reports
- **Manual `.backup` import remains available**; optional SFTP/FolderSync auto-import can be enabled and disabled in the web interface
- Choose **Financisto or the web dashboard as the source of truth**, with safeguards against accidentally overwriting web-created transactions
- Recurring transactions and transfers with optional end date or maximum number of runs; Web Push, Gotify and Telegram notifications
- Future-dated transactions remain visible in yellow; today's displayed balances exclude their impact while future-inclusive projections remain available (stored ledger entries are not deferred)
- Responsive layouts for desktop, tablet and smartphone, plus an installable Progressive Web App (PWA)
- Combined daily and manual SQLite and Financisto-backup snapshots, with explicit export status and recurring-rule compatibility checks
- Versioned bearer-token Mobile API for accounts and bookings; device keys are non-expiring, revocable and deletable by administrators
- Docker Compose deployment, local HTTPS, backup/update scripts, and persistent bind-mounted data

## Guided introduction

New users receive a **role-aware, bilingual introduction** after setting up their account. The tour explains reports, filters, balances, future-dated transactions, bookings, recurring limits, imports and the language selector. Existing users are not forced to repeat it; anyone can restart it from **Help / introduction**. See [English](package/docs/ONBOARDING.en.md) or [Deutsch](package/docs/ONBOARDING.de.md).

## Relationship to Financisto

This project is a **standalone web application**. It is **not an official release, fork, or continuation** of the Financisto Android app. It supports the backup data format used by Financisto and an Android fork but does not claim affiliation with their authors.

- **Original Financisto project:** [dsolonenko/financisto](https://github.com/dsolonenko/financisto), by Denis Solonenko and contributors
- **Compatible Android fork:** [Financisto Holo (tiberiusteng/financisto1-holo)](https://github.com/tiberiusteng/financisto1-holo)

All rights in third-party projects and names remain with their respective owners.

## Example screenshots

The three sample images below use anonymized demonstration data and are shared by the English and German READMEs. **Note:** They were captured with v1.9.17. They are illustrative only and do not show every change introduced in v1.9.66. New authentic screenshots require a current test installation.

### Desktop dashboard (earlier example)

![Desktop finance dashboard with anonymized demonstration data; screenshot from v1.9.17](docs/screenshots/dashboard-desktop-demo.png)

### Mobile dashboard (earlier example)

<img src="docs/screenshots/dashboard-mobil-demo.png" alt="Mobile finance overview with anonymized sample data; earlier screenshot from v1.9.17" width="340">

### Entering a transaction (earlier example)

![Transaction entry with anonymized example account; screenshot from v1.9.17](docs/screenshots/buchung-erfassen-demo.png)

## Languages: English and German

The web interface supports **German (DE) and English (EN)**. Use the **DE / EN switch** on the sign-in screen, mobile header or desktop sidebar. Switching applies immediately after reloading the current page and **does not require a new login**. The selection is stored in the browser's protected application session, not in financial database tables or in permanent user profile records; it resets to the installation default after logout or session expiry.

The **first-time installer is bilingual**: its first prompt asks for **Deutsch / English**, and subsequent setup prompts are displayed in the chosen language. This choice sets `DEFAULT_LANGUAGE=de` or `DEFAULT_LANGUAGE=en` in the newly created `.env`. On an existing installation, `DEFAULT_LANGUAGE` is optional and defaults to German; every user can still switch in the web UI.

Translations are bundled locally; no third-party translation service receives financial data. A few specialized or legacy diagnostic messages may still be shown in German. See [language configuration (English)](package/docs/LANGUAGE.en.md) or [Deutsch](package/docs/LANGUAGE.de.md).

## Built-in Caddy HTTPS reverse proxy

Caddy is **included as a separate Docker Compose service**, handling internal HTTPS and proxying authorized requests to the dashboard. It uses an **internal Caddy CA** (`tls internal`) for LAN and upstream TLS; publicly trusted certificates must be configured separately at an optional Nginx Proxy Manager. Caddy's CA keys, certificates and configuration are persistent bind-mounted data, retained when updating.

**Full guide:** [Caddy / HTTPS / Nginx Proxy Manager (English)](package/docs/CADDY.en.md) · [Deutsch](package/docs/CADDY.de.md).

## Repository layout

| Location | Purpose |
| --- | --- |
| `package/` | Application sources, Docker Compose files, `install.sh`, templates, assets and product documentation |
| `update.sh` | Update an existing installation, including backup and validation |
| `setup_financisto_sftp.sh` | Optional setup of a dedicated SFTP import account |
| `README.txt` | Brief release notes in German |
| `package/CHANGELOG.md` | Detailed German version history |
| `package/CHANGELOG.en.md` | English release notes for recent versions |
| `package/README.md` | Detailed setup and operation guide (German) |
| `package/README.en.md` | English setup and operation guide |
| `package/docs/` | Additional technical guides (currently primarily in German) |

## Installation

Clone the repository or download its source ZIP. From the checkout root, run the installation script as the regular Linux project user, **not as root**:

```bash
cd package
./install.sh
```

The script guides you through initial configuration. See the [English installation and operations guide](package/README.en.md) or the [German original](package/README.md). Do **not** run the installer over an existing deployment.

## Updating an existing installation

Check out the new version **in a separate directory**. Run the update script as the Linux account that owns the existing installation:

```bash
./update.sh /path/to/existing/financisto-dashboard
```

Updates can be applied **directly to v1.9.60**, including from earlier development versions; intermediate installation steps are not necessary. The update script validates the layout and access rights and backs up the existing database and program files. It preserves configured domains in `.env`, existing secrets, and bind-mounted financial data. Do not copy release files indiscriminately over the production data directories.

For additional details see the [English operations guide](package/README.en.md) and [backup/restore documentation](package/docs/BACKUP_RESTORE.md) (German).

## Privacy and security

**Never commit or publish** production SQLite databases, `.backup` files containing financial information, filled-in `.env` configurations, passwords, keys, tokens or other runtime secrets. The repository [`.gitignore`](.gitignore) excludes typical sensitive files, but every public release still requires an explicit privacy check. Example domains and IP addresses use documentation-only placeholders rather than private deployment details.

## Changelog / development history

All German and English release histories are available in [German](CHANGELOG.md) and [English](CHANGELOG.en.md), and inside the app under **Changelog**. The **License & legal** menu item explains rights and duties with the original GPLv2 text. Both views follow the DE/EN setting.

## License

Own dashboard components are distributed under the **GNU General Public License version 2 (GPL-2.0-only)**; see [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). Recipients may modify and redistribute their own copies subject to the GPL, but this **does not grant write permission** to this repository. The original Financisto Android app is also licensed under GPL v2; compatibility does not imply endorsement or transfer of third-party branding rights.

## Downloads and versioned releases

[**Download the latest release**](https://github.com/renfie/financisto-dashboard/releases/latest) or browse the [release history](https://github.com/renfie/financisto-dashboard/releases). Each release includes a complete Docker installation/update ZIP archive and its SHA256 checksum.


The repository and downloadable releases are public. Only authorized collaborators can modify the official repository.


## Copyright and redistribution

Copyright © 2026 René Fieler (RenFie). First-party source files are licensed under **GNU GPL v2 only (GPL-2.0-only)**. Keep existing copyright, license and warranty notices when distributing copies. Clearly mark modified files and change dates, include the complete GPLv2 license, and provide corresponding source code or another GPLv2 §3-compliant option with distributed executables. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). Third-party rights remain with their owners.

## Mobile API: recurring rules (development)

The authenticated `/api/mobile/v1/recurring` interface exposes server-managed recurring rules to FieLanzen Android. Rules remain **on the dashboard server only**; there is no synchronization with the Android app's local recurring rules. `GET /api/mobile/v1/capabilities` advertises `features.recurring_rules: true` when available.

Use the existing Bearer API key. Read-only keys can list rules; mutations require a write key, an administrator/editor account and `finance_mode=web`. New and edited rules are paused until activated explicitly; only administrators can enable automatic execution. Booking execution uses the existing dashboard recurring worker and transactional ledger logic.

Endpoints: `GET/POST /api/mobile/v1/recurring`, `PUT/DELETE /api/mobile/v1/recurring/{id}`, `PUT /api/mobile/v1/recurring/{id}/mode`, and `POST /api/mobile/v1/recurring/{id}/post`. All mutations require a UUID `Idempotency-Key`; operations on existing rules also require the current 32-character `If-Match` revision. Manual posting requires `{"confirm":"BUCHEN"}`; archival requires the exact rule title. Never retry a timed-out posting with a new idempotency key.

The original recurring dates, execution history, past postings, balances, exported backup formats and API key format are retained. Further details: [Mobile recurring API](package/docs/MOBILE_RECURRING_API.en.md).

## Complete monthly Mobile API reports (development)

`GET /api/mobile/v1/reports/monthly` calculates up to 36 months of complete server-side ledger history; the default is 12 months including the current month. Filter by currency, account and category hierarchy. Transfers are reported separately; pass-through/balance adjustments are excluded, and future-dated bookings never silently become realized income or expense. Dashboard comparison, historical timeline and API share one aggregation function. Existing read-only API credentials suffice. **Capability: `features.monthly_reports=true` (development).** Details: [Monthly reports API](package/docs/MOBILE_MONTHLY_REPORTS.en.md).

**Historical highlights (development extension):** The monthly API also supplies `highlights.largest_expense` and `highlights.largest_income` with date, positive minor-unit amount, payee and full category path; `null` when no qualifying entry exists. The web historical panels reuse the exact same query helper. Optional `q` filters both monthly values and highlights. The optional capability `history_highlights: true` accompanies unchanged `monthly_reports`. Read-only.

## Mobile API account reconciliation

`POST /api/mobile/v1/accounts/{account_id}/reconcile` reuses the same transactional reconciliation helper as the web UI. Requires Bearer write key, admin/editor role, authoritative `finance_mode=web` and UUID `Idempotency-Key`. Request fields are signed integer `actual_balance_minor`, `expected_balance_minor` and `note` (up to 500 characters). Stale balances return `409 Conflict` without posting; zero changes create no booking. Special adjustment categories remain excluded from regular income/expense reports. Capability: `account_reconciliation: true`. On an uncertain reply, retry only with the same idempotency key and payload. [API reference](package/docs/MOBILE_RECONCILIATION.en.md).
