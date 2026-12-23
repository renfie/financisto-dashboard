FieLanzen Dashboard 1.9.70 – Mobile-API-Stammdatenbearbeitung und sicheres Löschen mit Revisionskontrolle und UUID-Idempotenz.
Weitere Funktionen: CSV-Export und sortierbare Buchungslisten; farbige Kennzeichnung von Buchungsarten,
Wiederholungen und Regelzuordnungen; heutige Kontostände mit Prognose für künftige Buchungen;
tägliche SQLite- und Financisto-Sicherung einschließlich kompatibler Wiederholungsvorlagen;
versionierte Mobile-API mit dauerhaften, widerrufbaren Geräteschlüsseln und Wiederholungskennzeichen.
Vollständige Änderungen: CHANGELOG.md und CHANGELOG.en.md. Weitergabe nach GNU GPL v2, siehe LICENSE und NOTICE.md.
 
Update als Projektbesitzer ohne sudo aus /home/pi/docker-files:
  unzip -o financisto-dashboard-v1.9.70.zip && \
  ./financisto-release-1.9.70/update.sh /home/pi/docker-files/financisto-dashboard

Direkter Wechsel von älteren Releases/Entwicklungsständen ohne Zwischenversion möglich.
Bestehende Finanzdaten, Bind-Mounts, Einstellungen und Secrets bleiben erhalten.

Die SQLite-Sicherung ist das vollständige Web-Wiederherstellungsformat.
Financisto-.backup-Rückimporte zuerst in einer isolierten Android-Testinstallation prüfen.
Geräte-API-Schlüssel werden durch angemeldete Administratoren unter Einstellungen verwaltet;
die Android-App selbst wird getrennt vom Dashboard entwickelt.

1.9.66: Kompakte Stammdatenverwaltung mit Symbolbuttons; zentrale Mobile-API-Dokumentation unter package/docs/MOBILE_API.md.
1.9.67: Sofortsuche auf Dashboard und Buchungsseite, A5-Monatszettel kompakter und angepasste Druckskalierung; Sprunglink im Ausdruck ausgeblendet.
1.9.68: Dashboard-Suche ohne Neuladen und Fokusverlust; serverweite Ergebnisse erscheinen im Hintergrund.
1.9.70: PUT für einzelne verknüpfte Wiederholungsbuchungen; Regel, Termine und DELETE-Sperre bleiben unverändert. Siehe package/docs/MOBILE_BOOKING_EDIT.de.md.
1.9.70: Persönliche Geräte-API-Schlüssel für alle Benutzer, Eigentumsprüfung und bestehende Administratorverwaltung.
