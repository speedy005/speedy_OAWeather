<div align="center">

<img src="speedy_OAWeather.png" alt="speedy_OAWeather — Weather for Enigma2" width="100%">

**Your weather. Your receiver. Your way.**

![Platform](https://img.shields.io/badge/Platform-Enigma2-0b1628?style=flat-square)
![Python](https://img.shields.io/badge/Python-3-2379bc?style=flat-square)
![Languages](https://img.shields.io/badge/Languages-15-00a8a8?style=flat-square)
![Package](https://img.shields.io/badge/Package-IPK-f3ae47?style=flat-square)

[English](#english) · [Deutsch](#deutsch) · [Source code](https://github.com/speedy005/speedy_OAWeather/tree/master) · [Installer](https://github.com/speedy005/speedy_OAWeather/blob/master/installer.sh) · [Version information](https://github.com/speedy005/speedy_OAWeather/blob/master/version.json)

</div>

---

<a id="english"></a>

## English

**speedy_OAWeather** brings a detailed weather forecast directly to your Enigma2 receiver. Check current conditions, explore the coming days and switch between your favourite locations — all from the comfort of your sofa, using your remote control.

### Features

| Feature | Description |
| :--- | :--- |
| ☀️ Current weather | Temperature, feels-like temperature and weather conditions |
| 📅 Forecast | Multi-day overview and detailed day/night forecasts |
| 🌧️ Weather details | Precipitation probability, humidity, visibility, wind and UV index |
| 🌙 Sun & moon | Sunrise, sunset, moonrise and moonset when available |
| 📍 Locations | Location search and quick switching between favourites |
| 📺 TV-friendly interface | HD and Full HD layouts; display may vary with your active skin |
| 🌍 Languages | 15 language catalogues |
| 🔄 Online updates | Version check via GitHub, SHA-256 integrity verification and confirmation before installation |
| 📦 Installer | Optional shell installer for initial installation and updates (2.4.7) |
| 🛟 Backup & recovery | Create a backup and restore an earlier installation if necessary |

Weather data is provided by **MSN Weather**. Availability and detail depend on the location and the data provider.

### Moon phase in skins · 2.4.6

The source `session.speedy_OAWeather` provides the current phase in the selected language via `getMoonPhaseText()`. Labels accept both `moonphase` and `moonphasetext`. Existing XML can use either name. Keep `moonphaseicon` for the image.

```xml
<widget source="session.speedy_OAWeather" render="Label" position="20,20" size="480,40" font="Regular;24">
    <convert type="speedy_OAWeather">moonphase</convert>
</widget>
```

### Installation

**Requirements:** Enigma2 with Python 3, an internet connection and sufficient free storage for installation and backups.

#### Option A — GitHub installer (2.4.7)

Once `installer.sh` is published in the root of `master`, download it via SSH on your receiver:

```sh
wget -O /tmp/speedy_OAWeather-installer.sh https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/installer.sh
```

Check that the download succeeded and review the script before running it. Only execute code from a trusted source.

```sh
sh /tmp/speedy_OAWeather-installer.sh
```

The installer is intended to select the current IPK using `version.json`, verify the package's SHA-256 checksum, check Python and available storage, and preserve existing settings and favourites. For upgrades, retain a backup. Follow the installer messages and restart the Enigma2 GUI after a successful installation.

#### Option B — Manual IPK installation

1. Obtain the matching `.ipk` package from the project repository.
2. Transfer it to `/tmp` on your receiver.
3. Install it using your image's local IPK installer, or via SSH. For example, for version 2.4.7:

   ```sh
   opkg install /tmp/enigma2-plugin-extensions-speedy-oaweather_2.4.7-r0_all.ipk
   ```

   Use the actual filename of the package you downloaded.

4. Restart the Enigma2 GUI.
5. Open **speedy_OAWeather** from your receiver's plugin menu and configure your location.

### Remote control

| Button | Action in the weather overview |
| :--- | :--- |
| 🔴 Red | Exit |
| 🟢 Green | Select favourite |
| 🟡 Yellow | Previous favourite |
| 🔵 Blue | Next favourite |
| OK | Show details |
| MENU | Settings |

### Installation progress in 2.4.7

The update from 2.4.6 still uses the old installer window. Restart Enigma2 to load 2.4.7. On the next online update, the bar tracks the overall operation, including download, checksum verification, backup, installation and the final file check. The download uses the byte count when the server supplies a size. During installation the bar waits for opkg while the log displays its output. Use Up and Down to scroll. Do not power off the receiver.

After a verified installation, choose Yes to restart the GUI or No to restart later. No is preselected. Press OK to close the finished log. Until restart, another update is blocked. On failure, review the message, affected path or opkg output and the recovery result before retrying. Do not edit installed.json.

### Online updates

From live television, open the Enigma2 extensions menu (on some openATV configurations, **long-press Blue**), then select:

**speedy_OAWeather – Update → Check for updates**

In newer versions, the update entry is also intended to be available in the weather settings (from the 2.4.4 menu correction):

**Weather overview → MENU → Online update**

Updates use the repository's `master` branch and its `version.json` metadata. Confirm the offered update, allow installation to finish and restart the GUI when prompted. Backup and restore options are available in the update menu.

> [!IMPORTANT]
> Keep sufficient flash space for the update and backup. On multiboot receivers, other installed images may share the same partition. If an update fails, retain the current installation, check the free space with `df -h /` and consult the updater log. Never disable checksum or space checks.

Check the offered version and known issues before installing. The 2.4.7 installer and in-plugin update entry still require confirmation on the receiver. The 2.4.x update and layout changes are being tested on openATV 8.1; compatibility with every image and skin is not guaranteed.

### Support

Please include your receiver model, Enigma2 image, Python version, installed plugin version, a screenshot and the relevant error log when reporting an issue. Remove any credentials or other sensitive information first.

[Project repository](https://github.com/speedy005/speedy_OAWeather) · [Issues](https://github.com/speedy005/speedy_OAWeather/issues)

---

<a id="deutsch"></a>

## Deutsch

**speedy_OAWeather** bringt eine ausführliche Wettervorhersage direkt auf deinen Enigma2-Receiver. Prüfe das aktuelle Wetter, die Aussichten für die nächsten Tage und deine Lieblingsorte — bequem vom Sofa aus mit der Fernbedienung.

### Funktionen

| Funktion | Beschreibung |
| :--- | :--- |
| ☀️ Aktuelles Wetter | Temperatur, gefühlte Temperatur und Wetterlage |
| 📅 Vorhersage | Mehrtagesübersicht und detaillierte Tag-/Nachtvorhersagen |
| 🌧️ Wetterdetails | Niederschlagswahrscheinlichkeit, Luftfeuchtigkeit, Sichtweite, Wind und UV-Index |
| 🌙 Sonne & Mond | Sonnen- und Mondaufgang sowie Untergang, sofern verfügbar |
| 📍 Standorte | Ortssuche und schneller Wechsel zwischen Favoriten |
| 📺 TV-gerechte Oberfläche | HD- und Full-HD-Layouts; Darstellung abhängig vom aktiven Skin |
| 🌍 Sprachen | 15 Sprachkataloge |
| 🔄 Online-Updates | Versionsprüfung über GitHub, SHA-256-Integritätsprüfung und Bestätigung vor der Installation |
| 📦 Installer | Optionaler Shell-Installer für Erstinstallation und Updates (2.4.7) |
| 🛟 Sicherung & Wiederherstellung | Sicherung erstellen und bei Bedarf eine frühere Installation wiederherstellen |

Die Wetterdaten stammen von **MSN Weather**. Verfügbarkeit und Umfang hängen vom Standort und vom Datenanbieter ab.

### Mondphase im Skin · 2.4.6

Die Source `session.speedy_OAWeather` liefert über `getMoonPhaseText()` die aktuelle Phase in der eingestellten Sprache. In einem Label sind `moonphase` und `moonphasetext` gleichwertig. Vorhandene XML-Dateien können beide Schreibweisen verwenden. Für das Bild bleibt `moonphaseicon` zuständig.

```xml
<widget source="session.speedy_OAWeather" render="Label" position="20,20" size="480,40" font="Regular;24">
    <convert type="speedy_OAWeather">moonphase</convert>
</widget>
```

### Installation

**Voraussetzungen:** Enigma2 mit Python 3, Internetverbindung und ausreichend freier Speicherplatz für die Installation sowie Sicherungen.

#### Variante A — GitHub-Installer (2.4.7)

Sobald `installer.sh` im Stammverzeichnis von `master` veröffentlicht wurde, per SSH auf dem Receiver herunterladen:

```sh
wget -O /tmp/speedy_OAWeather-installer.sh https://raw.githubusercontent.com/speedy005/speedy_OAWeather/master/installer.sh
```

Prüfe, ob der Download erfolgreich war, und kontrolliere das Skript vor der Ausführung. Nur Code aus einer vertrauenswürdigen Quelle starten.

```sh
sh /tmp/speedy_OAWeather-installer.sh
```

Der Installer soll das aktuelle IPK anhand von `version.json` auswählen, die SHA-256-Prüfsumme, Python und den freien Speicher prüfen sowie bestehende Einstellungen und Favoriten erhalten. Bei Updates eine Sicherung aufbewahren. Den Installationsmeldungen folgen und nach erfolgreicher Installation die Enigma2-GUI neu starten.

#### Variante B — Manuelle IPK-Installation

1. Das passende `.ipk`-Paket aus dem Projekt-Repository herunterladen.
2. Die Datei nach `/tmp` auf dem Receiver übertragen.
3. Das Paket über die lokale IPK-Installation des Images oder per SSH installieren. Beispiel für Version 2.4.7:

   ```sh
   opkg install /tmp/enigma2-plugin-extensions-speedy-oaweather_2.4.7-r0_all.ipk
   ```

   Den tatsächlichen Namen der heruntergeladenen Datei verwenden.

4. Die Enigma2-GUI neu starten.
5. **speedy_OAWeather** im Plugin-Menü öffnen und den gewünschten Standort einstellen.

### Tastenbelegung

| Taste | Funktion in der Wetterübersicht |
| :--- | :--- |
| 🔴 Rot | Beenden |
| 🟢 Grün | Favorit wählen |
| 🟡 Gelb | Voriger Favorit |
| 🔵 Blau | Nächster Favorit |
| OK | Details anzeigen |
| MENU | Einstellungen |

### Installationsfortschritt ab 2.4.7

Beim Wechsel von 2.4.6 läuft noch das bisherige Updatefenster. Erst ein Neustart der Enigma2-Oberfläche lädt 2.4.7. Beim nächsten Online-Update zeigt der Balken den Gesamtfortschritt für Download, Prüfsummenprüfung, Sicherung, Installation und abschließende Dateiprüfung. Bei bekannter Downloadgröße zählt das Plugin die empfangenen Bytes. Während der Installation bleibt der Balken bis zur Rückmeldung von opkg stehen. Im Live-Protokoll lassen sich die Ausgaben mit ↑ und ↓ durchblättern. Den Receiver nicht ausschalten.

Nach erfolgreicher Prüfung erscheint die Frage „Installation erfolgreich. Möchtest du die GUI jetzt neu starten?“ Ja fordert den Neustart der Oberfläche an. Nein ist vorausgewählt und verschiebt ihn. Mit OK lässt sich das fertige Protokoll schließen. Bis zum Neustart bleibt ein weiteres Update gesperrt. Bei Fehlern vor einem erneuten Versuch den gemeldeten Dateipfad, die opkg-Ausgabe und das Ergebnis der Wiederherstellung prüfen. Die installed.json unverändert lassen.

### Online-Updates

Im normalen Fernsehbild das Enigma2-Erweiterungsmenü öffnen (bei manchen openATV-Tastenbelegungen **Blau lange drücken**). Anschließend:

**speedy_OAWeather – Aktualisieren → Nach Updates suchen**

In neueren Versionen ist zusätzlich ein Zugang über die Wettereinstellungen vorgesehen (ab der Menükorrektur in 2.4.4):

**Wetterübersicht → MENU → Online-Update**

Der Updater verwendet den Branch `master` und die Versionsinformationen in `version.json`. Das angebotene Update bestätigen, die Installation abwarten und die GUI nach Aufforderung neu starten. Im Update-Menü stehen auch Sicherung und Wiederherstellung zur Verfügung.

> [!IMPORTANT]
> Ausreichend freien Flash-Speicher für Update und Sicherung vorhalten. Bei Multiboot können sich mehrere Images eine Partition teilen. Wenn ein Update fehlschlägt, bestehende Installation behalten, freien Speicher mit `df -h /` prüfen und das Updateprotokoll auswerten. Prüfsummen- und Speicherplatzkontrollen nicht deaktivieren.

Vor der Installation bitte die angebotene Version und bekannte Probleme beachten. Der Installer in 2.4.7 und der Update-Menüpunkt benötigen noch eine Bestätigung auf dem Receiver. Die Update- und Layoutänderungen der 2.4.x-Reihe werden auf openATV 8.1 erprobt. Eine Kompatibilität mit jedem Image und Skin ist nicht gewährleistet.

### Support

Bei Fehlerberichten bitte Receiver-Modell, Enigma2-Image, Python-Version, installierte Plugin-Version, Screenshot und relevantes Fehlerprotokoll angeben. Zugangsdaten und andere sensible Informationen vorher entfernen.

[Projekt-Repository](https://github.com/speedy005/speedy_OAWeather) · [Fehler melden](https://github.com/speedy005/speedy_OAWeather/issues)

---

<div align="center">

**speedy_OAWeather — by speedy005**

Weather data: MSN Weather · Platform: Enigma2

</div>


---

## GitHub und Prüfsummen

Ziel ist [speedy005/speedy_OAWeather](https://github.com/speedy005/speedy_OAWeather), Branch `master`. Das GitHub-Update-ZIP auf den vollständigen Stand 2.4.6 anwenden. Für ein leeres Verzeichnis das FULL-ZIP 2.4.7 entpacken. Im zusammengeführten Verzeichnis prüft `sha256sum -c SHA256SUMS` den vollständigen Stand einschließlich der bisherigen IPKs. Die neue `version.json` zusammen mit dem Paket unter `packages/` übernehmen.

## Übersetzungen und Build

Die 15 gettext-Kataloge umfassen Arabisch, Chinesisch (vereinfacht), Deutsch, Englisch, Finnisch, Französisch, Griechisch, Italienisch, Niederländisch, Polnisch, Russisch, Slowakisch, Tschechisch, Ukrainisch und Ungarisch. Für Ukrainisch wird auch der Sprachcode `ua` akzeptiert. Nach einem Sprachwechsel die GUI neu starten, damit auch beim Start erzeugte Auswahllisten aktualisiert werden.

Für den lokalen Build werden Linux, Python ab 3.9 mit Babel, dpkg-deb, ar und sha256sum benötigt. Die Basis besteht aus `2.4.1/speedy_OAWeather-2.4.1-GitHub.zip` und allen GitHub-Update-ZIPs von 2.4.2 bis 2.4.6 in den jeweiligen Versionsverzeichnissen, zuletzt `2.4.6/speedy_OAWeather-2.4.6-GitHub-Update.zip`. Das Banner im Projektstamm und das ursprüngliche 2.4.2-IPK unter `packages/` beibehalten. Die PO-Dateien liegen unter `locale/<Sprache>/LC_MESSAGES/`, die Vorlage unter `locale/speedy_OAWeather.pot`. Nach Änderungen an den PO-Dateien zuerst `python3 tests/languages.py --compile` ausführen.

```sh
python3 tests/languages.py
python3 tests/smoke.py .
python3 tests/layout.py
python3 packaging/build.py
python3 tests/package.py
python3 tests/installer.py
python3 tests/update_ui.py
sha256sum -c SHA256SUMS.txt
```

Der Build erzeugt das Verzeichnis `2.4.7/`. Im GitHub-ZIP befindet sich das jeweils neu erzeugte Update-IPK zusammen mit der passenden Versionsdatei. Die Pakettests simulieren Enigma2 und den Download. Sie verwenden eine lokale Kopie mit angepassten Eigentümerrechten in einem isolierten dpkg-Verzeichnis. Die Live-Prüfung mit opkg, den Wetterdiensten und dem gewünschten Skin erfordert einen Receiver.

Lizenz GPL-3.0-or-later. Siehe COPYING und die Urheberhinweise im Quellcode.
