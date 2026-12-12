# E-Nav Public EV Tariff Feed

Öffentlicher, schlüsselfreier Tarif- & Ladeanbieter-Feed (`tariffs.json`) für die **E-Nav** Android-App.

- **Feed-URL (von E-Nav täglich automatisch abgerufen):**
  `https://raw.githubusercontent.com/davecarters2013/e-nav-tariffs/main/tariffs.json`
- **Inhalt:** 140 europäische Ladeverbünde & 80 Ladekarten-Tarife (u. a. angelehnt an [GoingElectric.de](https://www.goingelectric.de/stromtankstellen/anbieter/)).
- **Automatisches Update:** Ein wöchentlicher GitHub-Actions-Job (`.github/workflows/update-tariffs.yml`) prüft Änderungen und aktualisiert `tariffs.json`, ohne dass eine neue APK installiert werden muss.
- **Sicherheit:** Dieses Repository enthält ausschließlich öffentliche Stromtarif-Daten — keinerlei API-Keys, Passwörter oder Fahrzeugdaten.
