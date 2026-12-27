# speedy_OAWeather

Wetter für Enigma2 mit MSN, Open-Meteo und OpenWeatherMap. Version 2.4.2 enthält ein vollständiges IPK und ein GitHub-Update auf Basis von 2.4.1.

## Installation auf der Box

Das Image benötigt opkg, Enigma2 unter `/usr/lib/enigma2/python`, Python ab 3.8, Twisted, HTTPS mit gültigen Stammzertifikaten und `Tools.Weatherinfo`. Das Installationsskript prüft den Modulpfad und bei direkter Installation die Python-Importe. Vor dem Installieren den SHA-256-Wert mit der Prüfsummendatei aus dem jeweiligen Ausgabeverzeichnis vergleichen.

Das IPK nach `/tmp/` kopieren und auf dem Receiver ausführen

```sh
opkg install /tmp/enigma2-plugin-extensions-speedy-oaweather_2.4.2-r0_all.ipk
```

Danach Enigma2 neu starten. Im Plugin-Menü **speedy_OAWeather** öffnen. Über Menü den Dienst und Standort auswählen. OpenWeatherMap benötigt einen eigenen API-Schlüssel. Zusätzliche Symbole gehören nach `/usr/share/enigma2/WeatherIconSets/NAME`. Bei aktiviertem Umbra-Skin ist die Auswahl ausgeblendet.

Das IPK installiert das Plugin unter `Plugins/Extensions/speedy_OAWeather` und die drei eigenen Module unter `Components/Sources`, `Components/Converter` und `Components/Renderer`. Die Konfiguration verwendet `config.plugins.speedy_OAWeather`. Andere Wetterplugins und vorhandene Skins bleiben unberührt.

## Update, Sicherung und Wiederherstellung

In der Wetterübersicht **Menü → Online-Update → OK** wählen. Alternativ im Erweiterungsmenü **speedy_OAWeather – Aktualisieren** öffnen. Die Bezeichnung hängt von der Sprache ab.

1. **Nach Updates suchen** liest ausschließlich [version.json auf master](https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/version.json). Bei leerem Repository ist noch keine Aktualisierung möglich. Es gibt keine automatische Installation.
2. Nach Bestätigung wird das neuere IPK über HTTPS aus `packages/` auf demselben Branch geladen. Paketname, Versionsnummer, Zieladresse und SHA-256 müssen stimmen. Die Prüfsumme stammt aus demselben Repository und ist keine unabhängige Signatur.
3. Vor dem Paketwechsel prüft das Plugin die installierten Dateien und erstellt aus ihnen ein lokales IPK. Bei abweichenden Dateien bricht der Vorgang ab. Scheitert opkg, versucht das Plugin automatisch, das gesicherte Paket erneut zu installieren.
4. **Sicherung erstellen** speichert den installierten Paketstand auch ohne Update. Die letzte Sicherung liegt unter `/etc/enigma2/speedy_OAWeather-backups/`. Eine neue Sicherung ersetzt die vorherige. **Sicherung wiederherstellen** prüft die Datei gegen den SHA-256-Wert im Dateinamen und installiert sie nach Bestätigung. Anschließend Enigma2 neu starten.

Die Sicherung umfasst den Plugin-Code, die drei Komponenten, Bilder und Übersetzungen. Einstellungen, API-Schlüssel, Favoriten und Cache gehören nicht zum Paket und bleiben beim Wechsel erhalten. Diese persönlichen Daten separat sichern. Wenn das Menü nach einem Fehler nicht mehr erreichbar ist, den Hash des Sicherungs-IPK mit `sha256sum` prüfen und bei Übereinstimmung manuell wiederherstellen

```sh
opkg --force-downgrade --force-reinstall install /etc/enigma2/speedy_OAWeather-backups/backup-*.ipk
```

## Deinstallation

```sh
opkg remove enigma2-plugin-extensions-speedy-oaweather
```

Anschließend die GUI neu starten. Persönliche Daten und die letzte Sicherung bleiben erhalten.

## GitHub und Prüfsummen

Ziel ist [speedy005/speedy_OAWeather](https://github.com/speedy005/speedy_OAWeather), Branch `master`. Das Update-ZIP enthält ausschließlich neue und geänderte Dateien. Die vollständige Version 2.4.1 muss bereits im Stammverzeichnis liegen. Bei einem leeren Repository zuerst die vollständige 2.4.1 entpacken und anschließend das Update darüber entpacken. Keine vorhandenen Dateien löschen. Im zusammengeführten Verzeichnis prüft `sha256sum -c SHA256SUMS` den vollständigen Stand einschließlich beider IPKs. Die neue `version.json` zusammen mit dem Paket unter `packages/` übernehmen.

## Übersetzungen und Build

Die 15 gettext-Kataloge umfassen Arabisch, Chinesisch (vereinfacht), Deutsch, Englisch, Finnisch, Französisch, Griechisch, Italienisch, Niederländisch, Polnisch, Russisch, Slowakisch, Tschechisch, Ukrainisch und Ungarisch. Für Ukrainisch wird auch der Sprachcode `ua` akzeptiert. Nach einem Sprachwechsel die GUI neu starten, damit auch beim Start erzeugte Auswahllisten aktualisiert werden.

Für den lokalen Build werden Linux, Python ab 3.9 mit Babel, dpkg-deb, ar und sha256sum benötigt. Für den Delta-Vergleich das unveränderte vollständige ZIP unter `2.4.1/speedy_OAWeather-2.4.1-GitHub.zip` ablegen. Die PO-Dateien liegen unter `locale/<Sprache>/LC_MESSAGES/`, die Vorlage unter `locale/speedy_OAWeather.pot`. Nach Änderungen an den PO-Dateien zuerst `python3 tests/languages.py --compile` ausführen.

```sh
python3 tests/languages.py
python3 tests/smoke.py .
python3 tests/layout.py
python3 packaging/build.py
python3 tests/package.py
sha256sum -c SHA256SUMS.txt
```

Der Build erzeugt das Verzeichnis `2.4.2/`. Im GitHub-ZIP befindet sich das jeweils neu erzeugte Update-IPK zusammen mit der passenden Versionsdatei. Die Pakettests simulieren Enigma2 und den Download. Sie verwenden eine lokale Kopie mit angepassten Eigentümerrechten in einem isolierten dpkg-Verzeichnis. Die Live-Prüfung mit opkg, den Wetterdiensten und dem gewünschten Skin erfordert einen Receiver.

Lizenz GPL-3.0-or-later. Siehe COPYING und die Urheberhinweise im Quellcode.
