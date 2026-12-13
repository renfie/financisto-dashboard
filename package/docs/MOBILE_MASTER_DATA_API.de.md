# Mobile-API: Stammdatenverwaltung (ab 1.9.62-dev.5)

Die Android-App FieLanzen Offline ab 0.2.5 benötigt diese optionale Erweiterung, um im **Dashboard-Servermodus** Konten, Kategorien und Empfänger unabhängig von Buchungen neu anzulegen.

## Capabilities und Berechtigung

`GET /api/mobile/v1/capabilities` meldet `features.master_data_write: true`, wenn die drei serverseitigen POST-Endpunkte unterstützt werden. Ältere Server melden dieses Flag nicht; die Android-App darf dann keine Stammdatenänderungen anbieten.

Alle Anfragen verwenden den bestehenden **Bearer-API-Schlüssel**. POST-Anfragen verlangen die vorhandene **Write-Berechtigung**, einen aktiven Benutzer mit 2FA und den führenden Finanzmodus `web`. **Konten anlegen: nur Administrator**; Kategorien und Empfänger: Administratoren und Editoren. Weder Browser-Cookies noch CSRF-Ausnahmen werden benötigt.

Jede POST-Anfrage verlangt `Content-Type: application/json` sowie eine einzigartige `Idempotency-Key`-UUID. Derselbe Schlüssel und Inhalt liefern bei einer Wiederholung dieselbe Antwort zurück; ein anderer Inhalt mit demselben Schlüssel erzeugt einen Konflikt. Schreiben, Audit und Receipt erfolgen innerhalb einer SQLite-Transaktion.

## Endpunkte

| Methode | Pfad | JSON-Körper | Hinweis |
|---|---|---|---|
| GET | `/api/mobile/v1/currencies` | – | Listet bereits auf dem Server vorhandene ISO-Währungen mit Symbol und Nachkommastellen. |
| GET | `/api/mobile/v1/accounts` | – | Bestehende Konten; unverändert. |
| POST | `/api/mobile/v1/accounts` | `{"title":"Neues Konto","currency_code":"EUR"}` | Neues aktives Konto mit **0 Anfangssaldo** und Aufnahme in die Gesamtsumme. Einen tatsächlichen Kontostand später über den gesicherten Abgleich setzen. Keine Währung automatisch anlegen. |
| GET | `/api/mobile/v1/categories` | – | Ergänzt `parent_id` (Zahl oder null) für die bisherige Kategorienliste. |
| POST | `/api/mobile/v1/categories` | `{"title":"Lebensmittel","kind":"expense","parent_id":12}` | `kind` = `expense` oder `income`; `parent_id` optional. Unterkategorie muss dieselbe Art wie die Oberkategorie besitzen. |
| GET | `/api/mobile/v1/payees` | – | Bestehende Empfänger; unverändert. |
| POST | `/api/mobile/v1/payees` | `{"title":"Neuer Empfänger"}` | Empfänger unabhängig von einer Buchung anlegen. |

Erfolgreiches POST: HTTP **201**, JSON `{"id":123,"saved":true,"name":"..." }`. Es werden ausschließlich neue Stammdaten angelegt, keine bestehenden Stammdaten bearbeitet oder gelöscht.

Ungültige Parameter: HTTP 400; bereits vorhandene Namen, veraltete Daten oder UUID-Konflikte: HTTP 409; fehlender/ungültiger Schlüssel: HTTP 401; Nicht-Administrator beim Anlegen von Konten: HTTP 403. Jeder API-Response ist mit `Cache-Control: private, no-store` versehen.

## Datenintegrität

- Transaktionen, Buchungsrevisionen, Salden bestehender Konten, Wiederholungsregeln, Kontostandskorrekturen und die lokale Android-SQLite-Datenbank werden **nicht verändert**.
- Kategorien erhalten gültige Nested-Set-Grenzen (`lft/rgt`) und die vorhandene Unterkategorien-Struktur bleibt erhalten.
- Doppelte Namen werden nach den Regeln der bisherigen Webverwaltung unterbunden.
- Wenn ein Netzwerkfehler nach dem Senden auftritt, darf Android **keinen neuen Schreibauftrag** erzeugen. Der ursprünglich verschlüsselt gespeicherte Auftrag mit derselben UUID muss zuerst geklärt werden.

## Bereitstellung

Die App kann diese Funktionen erst verwenden, nachdem **dieser Backend-Stand tatsächlich auf finance.fieler.de installiert** und die Capability `master_data_write` vorhanden ist. Das Update des Android-Repositories allein installiert keine Serveränderung.

Keine Änderung des SQLite-Schemas, der .env, der API-Schlüssel oder des Backupformats.
