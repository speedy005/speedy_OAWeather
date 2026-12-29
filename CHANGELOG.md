# Änderungen

## 2.4.7

- Online-Installation mit Fortschrittsbalken, Prozentwert, aktuellem Arbeitsschritt und scrollbarem Live-Protokoll von opkg.
- Nach Prüfung der installierten Dateien lässt sich die Enigma2-Oberfläche mit Ja neu starten. Nein verschiebt den Neustart.
- Fehler nennen den betroffenen Schritt und die Ursache. Bei fehlgeschlagener Installation zeigt das Plugin auch das Ergebnis der Wiederherstellung.
- Neue Texte in allen 15 Sprachen. Beim Wechsel von 2.4.6 ist noch das alte Updatefenster aktiv.

## 2.4.6

- Die Source liefert mit `getMoonPhaseText()` den Namen der aktuellen Mondphase in allen 15 Sprachen.
- Die Converter-Modi `moonphase` und `moonphasetext` liefern denselben Text für alle acht Phasen. `moonphaseicon` und die vorhandenen Skins bleiben unverändert.

## 2.4.5

- Neuer eigenständiger `installer.sh` für Erstinstallation und Aktualisierung über GitHub `master`. Der Installer prüft Python, Speicherplatz, Paketadresse und SHA-256.
- Lokale Paketsicherung und Wiederherstellung mit demselben Format wie im Plugin. Bei einem fehlgeschlagenen Update versucht der Installer, die vorige Version wiederherzustellen.
- Deutsche und englische Installationsanleitungen sowie zweisprachige Installer-Protokolle. Bestehende Einstellungen und Favoriten bleiben erhalten.

## 2.4.4

- In den Wettereinstellungen ist „Online-Update“ der letzte auswählbare Eintrag. OK öffnet das vorhandene Update-Menü. Der Eintrag bleibt auch bei deaktivierter Wetteranzeige sichtbar.
- Die Beschreibung erklärt die OK-Funktion in allen 15 Sprachen. Der Zugang über Blau lang und die Favoriten auf Blau kurz bleiben erhalten.

## 2.4.3

- Testversion für das Online-Update von der korrigierten 2.4.2 über `master`. Versionsangaben, Paket und Prüfsummen wurden aktualisiert. Der Funktionsumfang bleibt unverändert.

## 2.4.2

- Die Versionsanzeige, das IPK und die Update-Metadaten verwenden die gemeinsame Datei `VERSION`.
- Die Paketverwaltung entfernt beim Wechsel veralteten Python-Bytecode des Plugins und seiner drei Komponenten. Neustart- und Integritätsprüfungen bleiben aktiv.
- Bei blockiertem Update von 2.4.1 das korrigierte IPK direkt installieren und Enigma2 neu starten.

- HD und Full HD verwenden passende Skins mit getrennten Flächen für Aktualisierungszeit, Datum und Wochentag. Die Detailzeilen und die untere Tastenleiste wurden angepasst.
- Tag und Nacht erscheinen als übersetzbare Beschriftungen in allen 15 Sprachen.
- Temperaturen werden einheitlich mit Leerzeichen und Einheit angezeigt, etwa 5 °C oder 41 °F.
- Das Update-Menü ist zusätzlich über die Wettereinstellungen erreichbar.
- Das GitHub-Update ergänzt den vollständigen Stand 2.4.1.

## 2.4.1

Updatepaket für den Branch `master` mit Versionsdatei, SHA-256-Prüfliste und vollständigem Quellprojekt. Die höhere Versionsnummer ermöglicht den Test des Updatewegs von 2.4.0.

## 2.4.0

Startpaket mit eigenen Enigma2-Komponenten, 15 Sprachen, manueller Versionsprüfung, geprüfter Paketsicherung und Wiederherstellung. Beide Versionen verwenden denselben Funktionsumfang.
