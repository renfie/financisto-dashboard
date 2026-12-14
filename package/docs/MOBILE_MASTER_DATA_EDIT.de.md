# Mobile-API: Stammdaten bearbeiten und löschen

**Ab Dashboard v1.9.65**. Basis `/api/mobile/v1`. Bestehende GET-Listen für `accounts`, `categories` und `payees` liefern zusätzlich die 32-stellige Hex-Revisionskennung `revision`. Alle übrigen Felder bleiben unverändert. `GET /capabilities` meldet `features.master_data_edit_delete: true`, zusätzlich zu den bisherigen Features.

| Methode | Pfad | Berechtigung |
| --- | --- | --- |
| PUT | `/accounts/{id}` | Administrator |
| DELETE | `/accounts/{id}` | Administrator |
| PUT | `/categories/{id}` | Administrator / Editor |
| DELETE | `/categories/{id}` | Administrator / Editor |
| PUT | `/payees/{id}` | Administrator / Editor |
| DELETE | `/payees/{id}` | Administrator / Editor |

Alle Schreiboperationen erfordern `Authorization: Bearer <API-Schlüssel>` (Write-Key), aktiven Benutzer mit aktivierter 2FA, Finanzmodus `web`, `Idempotency-Key: <UUID>` und `If-Match: <revision aus GET>`.

## Beispielanfragen und Antworten

`PUT /accounts/12`: `{"title":"Neues Sparkonto"}`. Optional sind `currency_code` (nur dieselbe Währung), `active` und `included_in_total` als Boolean erlaubt. Bestehende Kontostände bleiben unverändert.

`PUT /categories/12`: `{"title":"Lebensmittel und Haushalt"}`. Optional angegebene `kind` und `parent_id` müssen den bisherigen Werten entsprechen. Kategorieart und Hierarchie werden nicht automatisch verändert.

`PUT /payees/12`: `{"title":"REWE Markt"}`.

Erfolg HTTP 200: `{"success":true,"saved":true,"id":12,"name":"REWE Markt","revision":"<neue-32-stellige-Revision>"}`.

`DELETE /payees/12`: leerer Body (oder `{"confirm":true}`). Erfolg HTTP 200: `{"success":true,"deleted":true,"id":12,"name":"REWE Markt"}`. Andere DELETE-Endpunkte verhalten sich entsprechend.

**Löschschutz:** Konten mit Restguthaben, unbekanntem Saldo, Transaktionen, Wiederholungsregeln oder Standardkontozuordnung sind geschützt. Kategorien mit Unterkategorien, vorhandenen Buchungen, Wiederholungsregeln, Standardzuordnung oder besonderer Finanzfunktion dürfen nicht gelöscht werden. Empfänger mit Buchungen oder Wiederholungsregeln sind geschützt. Es gibt keine kaskadierenden Löschungen und keine Änderungen an bestehenden Finanzbuchungen oder Kontoständen.

## Fehlerbehandlung

- **400:** ungültiger JSON-Body, nicht erlaubte Felder, UUID oder Name.
- **401:** ungültiger API-Schlüssel, fehlende Schreibberechtigung oder 2FA.
- **403:** Editor möchte ein Konto ändern oder löschen.
- **404:** Datensatz nicht vorhanden.
- **409:** veraltete Revision, wiederverwendeter UUID-Schlüssel mit anderen Daten, vorhandene Referenzen, geschützte Systemdaten oder Finanzmodus ungleich `web`.
- **428:** `If-Match` fehlt oder ist ungültig.
- **500:** unerwarteter Datenbankfehler; sämtliche Teiländerungen werden zurückgerollt.

Die aktuelle Revision wird unter einer SQLite-Schreibsperre geprüft. Änderung, Audit-Ereignis und Idempotenzquittung werden atomar gespeichert. Nach unklarer Antwort **nur mit derselben UUID, unverändertem Body und ursprünglicher If-Match-Revision** wiederholen. Danach die betreffende GET-Liste neu laden. Keine Migration von Datenbankschema oder Sicherungsformat.
