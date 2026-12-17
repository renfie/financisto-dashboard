# Mobile-API: Einzelne Buchungen bearbeiten (ab Dashboard 1.9.69)

Basis: `/api/mobile/v1`. Das Dashboard verwaltet die Buchungen; die Android-App wird über diesen Endpunkt nicht verändert.

## Berechtigungen und Versionsschutz

- `GET /bookings` liefert die signierte Buchungssumme in `amount_minor`, die 32-stellige Buchungs-`revision` sowie `is_recurring` und `is_rule_matched`.
- `PUT /bookings/{id}` verlangt einen gültigen Bearer-API-Schreibschlüssel (Administrator oder Editor), aktiven Web-Finanzmodus, `If-Match: <revision>` und `Idempotency-Key: <UUID>`.
- Nach erfolgreicher Änderung ist die Revision neu vom Server abzurufen. Eine veraltete Revision ergibt `409 Conflict`; ohne korrekte Revision `428`. Ein unverändert wiederholter Request mit derselben UUID und identischen Daten gibt die gespeicherte Antwort zurück, ohne erneut einen Saldo zu verändern.

## Wiederkehrende Buchungen

**Neu:** PUT darf sowohl tatsächlich automatisch/manuell erzeugte Buchungen (`is_recurring=true`) als auch einer Regel zugeordnete bereits vorhandene Buchungen (`is_rule_matched=true`) verändern.

Geändert wird **nur** `transactions.id={id}`. Die Datensätze in `recurring_runs`, die Regel in `recurring_rules`, die ursprüngliche Zuordnung einschließlich `due_on` und künftige Ausführungen bleiben unverändert. Das gilt auch bei Änderungen an Datum, Betrag, Empfänger, Kategorie oder Konto. Der Kontostand wird transaktionssicher durch Rücknahme der alten und Verbuchung der neuen Buchung korrigiert, bei Umbuchungen für beide Konten.

Die Herkunftsspalte `origin` folgt der bestehenden Web-Bearbeitungslogik: `web` bleibt `web`; andere Herkunftsarten werden bei Bearbeitung als `financisto_edited` gekennzeichnet. Die Wiederholungskennzeichnung stammt weiterhin aus `recurring_runs` und Audit-Daten und bleibt erhalten.

**Unverändert:** `DELETE /bookings/{id}` bleibt für mit `recurring_runs` verknüpfte Buchungen gesperrt (`409`). Das Bearbeiten einer historischen Buchung bearbeitet oder pausiert niemals die Wiederholungsregel.

## Beispiel

```http
PUT /api/mobile/v1/bookings/123
Authorization: Bearer <API_TOKEN>
Content-Type: application/json
If-Match: <revision-aus-GET>
Idempotency-Key: <neue-UUID>

{
  "kind": "expense",
  "date": "2026-12-15",
  "account_id": 1,
  "to_account_id": 0,
  "category_id": 2,
  "payee_id": 5,
  "amount_minor": 1299,
  "note": "Nur diese Ausführung korrigiert"
}
```

Der `amount_minor` im **Schreib-JSON** ist immer positiv; die Buchungsart bestimmt das Vorzeichen. Erfolgreiches PUT gibt `{"id":123,"deleted":false,"saved":true}` zurück. Das neue `revision` und die Buchungskennzeichen danach über `GET /bookings` abrufen.

Es werden keine Datenbankmigration und keine neuen API-Endpunkte benötigt.
