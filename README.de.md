# Tide · 0.34-alpha.1

Tide ist ein unabhängiges Linux-Projekt für Turtle-Beach-Geräte. Entwickelt für CachyOS mit KDE Plasma. Keine Verbindung zum Hersteller.

![Tastentest mit simulierten Eingaben](keyboard.png)

## Schnellstart

Unter CachyOS im entpackten Projektordner ausführen.

```bash
sudo pacman -S --needed python pyside6 python-evdev
python3 tide.py
```

Alternativ unter Linux mit Python 3.11 oder neuer in einer virtuellen Umgebung starten. Für evdev können Python-Header, Linux-Header und ein C-Compiler nötig sein.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tide.py
```

Tide selbst immer als normaler Benutzer starten. KDE-Optionen benötigen Plasma 6, kcmshell6 und für das Zeigertempo busctl. Das Programm startet auch ohne angeschlossene Geräte.

## Geräte

| Modell | Stand | Grenzen |
| --- | --- | --- |
| Kone II Kabel 10f5:5008 | Eingabetest, drei RGB-Zonen, Software-DPI, Tasten, Easy-Shift und ein Makro pro Profil | Linux-Zugriffsrechte und für DPI und Belegungen passende Messwerte erforderlich |
| Vulcan II Max 10f5:501c | USB-Erkennung, grafischer Tastentest, lokaler Farbentwurf | Keine RGB-Ausgabe oder Tastenprogrammierung |
| Atlas Air | Hinweis auf Neap | Keine direkte Steuerung |

**Tastatur** auswählen und ins Testfeld klicken. Die deutsche ISO-Ansicht zeigt 105 Standardtasten. Türkis bedeutet gehalten, Grün bereits erkannt. Der Test verarbeitet Qt-Ereignisse aller Tastaturen im fokussierten Feld. Die Anzeige lässt sich zurücksetzen. KDE kann Systemkürzel abfangen. Fn und Sonderfunktionen können unsichtbar bleiben. Es wird keine Eingabefolge gespeichert. KDE-Einstellungen wirken systemweit.

**Maus** öffnen und unter **Beleuchtung** eine Vorlage wählen. Erst **Übernehmen** startet die USB-Ausgabe. Andere RGB-Programme vorher schließen. Tide geöffnet lassen. **Tide-Licht stoppen** fordert die Gerätebeleuchtung an. Nach einem Verbindungsabbruch kann die Wiederherstellung ausbleiben. Keine Firmware-Updates oder Änderungen am Onboard-Speicher.

Unter **DPI** Marker ziehen oder Werte eingeben. **Übernehmen** speichert den Entwurf und versucht die Skalierung zu starten. **Verwerfen** verwirft Änderungen. Ein Profilwechsel beendet die Umleitung und verwirft offene DPI-Entwürfe. **Tasten & Makros** speichert Änderungen lokal. Die Daumentaste kann Easy-Shift umschalten oder halten. **Belegung übernehmen** startet die Belegung mit der gespeicherten Skalierung. Kürzel gehen an das aktive Fenster. Notstopp mit Rechts + Mitte + Zurück oder über **Mehr**.

## Rechte und Kalibrierung

Der Tastentest benötigt keinen direkten Zugriff auf die Tastatur. Für die Maus benötigt Tide je nach Funktion Zugriff auf die passenden hidraw- und event-Knoten sowie Schreibzugriff auf /dev/uinput. Bei fehlenden Rechten bleiben Funktionen inaktiv. Keine globalen Schreibrechte setzen. Prüfe Modell und Meldungen unter **Mehr → USB-Diagnose**.

Die öffentliche Alpha enthält keine persönliche Kalibrierung. Bestehende Nutzer können ihre eigene calibration.local.json neben tide.py übernehmen. Für eine neue Messung unter **Mehr → Zeiger & Sensor** das Mausprofil lesen und die vier Hardwarestufen jeweils über die gleiche reale Strecke auf dem Tisch messen. In calibration.local.json gehören unter `tables` die beiden angezeigten Rohwertreihen als zwei Listen mit je fünf ganzen Zahlen und unter `measured_dpi` die vier gemessenen DPI als Liste in Stufenreihenfolge. Tide nach dem Speichern neu starten. Abweichende Tabellen deaktivieren die Skalierung. Keine Rohwerte als DPI einsetzen.

Fünf Profile werden mit QSettings unter TideLinux/Tide lokal gespeichert. Der optionale Einstieg start_rgb.py führt getrennte RGB-Profile. Keine Profile, Diagnosedateien oder Makros hochladen.

## Mitmachen

Siehe [Beitragsleitfaden](CONTRIBUTING.md) und [Sicherheit](SECURITY.md). Die Alpha ist experimentell. USB-Erkennung allein bedeutet keine Unterstützung für Schreibbefehle.


## Lizenz

Tide steht unter der [GNU GPL Version 3](LICENSE) (GPL-3.0-only).
