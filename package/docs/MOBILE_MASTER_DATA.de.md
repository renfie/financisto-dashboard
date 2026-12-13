# Mobile-API: Stammdaten lesen und anlegen

**Dashboard ab v1.9.64** · Basis: `/api/mobile/v1` · nur Server-Stammdaten

Die API ergänzt die vorhandenen lesenden Endpunkte um die Anlage von Konten, Kategorien, Unterkategorien und Empfängern. Lokal auf Android angelegte Daten werden nicht synchronisiert. Die bestehende Datensicherung und die Finanzbuchungen bleiben unverändert.

## Endpunkte und Berechtigungen

| Methode | Pfad | Berechtigung |
| --- | --- | --- |
| GET | `/capabilities` | wie bisher öffentliches Feature-Signal |
| GET | `/currencies` | authentifizierter Read- oder Write-Key |
| GET | `/accounts` | authentifizierter Read- oder Write-Key, unverändert |
| GET | `/categories` | authentifizierter Read- oder Write-Key |
| GET | `/payees` | authentifizierter Read- oder Write-Key, unverändert |
| POST | `/accounts` | Write-Key, aktiver Administrator mit eingerichteter 2FA, Finanzmodus `web` |
| POST | `/categories` | Write-Key, aktiver Administrator oder Editor mit eingerichteter 2FA, Finanzmodus `web` |
| POST | `/payees` | Write-Key, aktiver Administrator oder Editor mit eingerichteter 2FA, Finanzmodus `web` |

Sämtliche GET-Lesezugriffe außer Capabilities benötigen den vorhandenen Header `Authorization: Bearer <Mobile-API-Key>`. Schlüssel, die widerrufen oder wegen eines geänderten Benutzerstands ungültig sind, werden abgewiesen.

Der Capability-Endpunkt liefert auf der obersten JSON-Ebene im Objekt `features` das zusätzliche Feld `"master_data_write": true`. Bestehende Feature-Felder einschließlich `recurring_rules`, `monthly_reports`, `history_highlights` und `account_reconciliation` bleiben erhalten.

## Anfragen und Antworten

Alle POST-Aufrufe verlangen `Content-Type: application/json` sowie `Idempotency-Key: <UUID>`. Jede UUID nur für **einen** konkreten Auftrag verwenden. Bei einer Netzwerkunterbrechung denselben Request mit derselben UUID wiederholen; niemals unkontrolliert eine neue UUID verwenden.

**Konto**: `POST /accounts`
```json
{"title":"Sparkonto","currency_code":"EUR"}
```
Erfolg (HTTP 201):
```json
{"id":42,"name":"Sparkonto","title":"Sparkonto","currency":"EUR","currency_code":"EUR","symbol":"€","decimals":2,"balance_minor":0,"active":true,"included_in_total":true,"saved":true}
```
Konten werden als aktive `CASH`-Konten mit Anfangssaldo 0 und aktivierter Berücksichtigung in Gesamtsummen angelegt. Zulässig sind nur bereits auf dem Server vorhandene Währungen.

**Kategorie**: `POST /categories`
```json
{"title":"Lebensmittel","kind":"expense"}
```
**Unterkategorie**: gleicher Endpunkt mit `parent_id`:
```json
{"title":"Obst","kind":"expense","parent_id":12}
```
Erfolg (HTTP 201):
```json
{"id":43,"name":"Obst","title":"Obst","kind":"expense","parent_id":12,"saved":true}
```
`kind` ist `income` oder `expense`. Die Oberkategorie muss existieren und dieselbe Art haben. Geschachtelte Kategorien werden mit der bisherigen `lft/rgt`-Hierarchie angelegt. Gleichnamige Kategorien derselben Art und Ebene werden nicht doppelt erstellt.

**Empfänger**: `POST /payees`
```json
{"title":"REWE"}
```
Erfolg (HTTP 201):
```json
{"id":44,"name":"REWE","title":"REWE","saved":true}
```

**Währungen**: `GET /currencies`
```json
{"items":[{"code":"EUR","symbol":"€","decimals":2}]}
```
Die tatsächliche Antwort enthält alle in der Datenbank angelegten Währungen.

**Kategorien**: `GET /categories` enthält weiterhin die bisherigen Felder `id`, `name`, `kind` und zusätzlich `parent_id` (bei Wurzelkategorien `null`). Die anderen GET-Verträge bleiben unverändert.

## Fehler und Idempotenz

- **400:** fehlerhaftes JSON, falsche Felder, ungültige UUID, leere oder überlange Namen (Konten/Kategorien maximal 100, Empfänger maximal 120 Zeichen), ungültige Kategorieart oder Währung bzw. ungültige Elternkategorie.
- **401:** ungültiger, deaktivierter, nicht schreibberechtigter oder nicht durch 2FA abgesicherter API-Zugang.
- **403:** Kontoanlage durch einen Editor statt Administrator.
- **409:** bereits vorhandener gleichnamiger Datensatz; anderslautender Request mit derselben Idempotency-Key-UUID; Finanzmodus ungleich `web`.
- **500:** unerwarteter Datenbankfehler; sämtliche unvollständigen Änderungen werden zurückgerollt.

Eine erfolgreich gespeicherte Antwort wird zusammen mit der Stammdatenänderung innerhalb derselben SQLite-Transaktion persistiert. Eine identische Wiederholung liefert dieselbe Antwort (HTTP 201), ohne einen neuen Eintrag oder eine neue Audit-Aktion zu erzeugen. Das bestehende `mobile_api_receipts`-Schema wird unverändert weitergenutzt.

Nach erfolgreicher Anlage sollte die Android-App die passenden Stammdaten über `GET /accounts`, `GET /categories`, `GET /payees` beziehungsweise `GET /currencies` neu abrufen. Bereits angelegte Buchungen und Kontostände bleiben unverändert.
