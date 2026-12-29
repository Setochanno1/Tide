# Ein Gerät ergänzen

Für eine Meldung reichen Modell inklusive Variante, Anschluss (Kabel, Funkempfänger, Bluetooth), USB-ID im Format VID:PID, Linux-/Desktop-Version und die gewünschte Funktion. Nur die ID des betroffenen Geräts aus lsusb übernehmen. Keine Seriennummern, Nutzerpfade, vollständigen USB-Listen, Eingabedaten oder Rohmitschnitte posten.

1. Prüfe, ob die ID das Gerät eindeutig identifiziert. Ein Funkempfänger allein belegt kein verbundenes Headset. Bei unklarer Zuordnung zuerst ein Issue eröffnen.
2. Für USB-HID eine Datei nach dem Muster von models/vulcan_ii_max.py anlegen. Die Konstante in models/__init__.py importieren und registry(...) ergänzen. Keine geratenen IDs. Bluetooth und reine USB-Audiogeräte brauchen eigene Erkennungswege.
3. In test_tide.py einen künstlichen sysfs-Baum für das Modell verwenden. Richtige und falsche IDs, fehlende Leserechte und mehrere Schnittstellen prüfen. python3 -m unittest -v ausführen.
4. README-Tabelle ergänzen. Im Pull Request simulierte Tests und Ergebnisse mit echter Hardware getrennt aufführen. Nach dem Start mit python3 tide.py Abziehen und Anstecken unter Diagnose prüfen.

Ein Model aktiviert ausschließlich die Diagnose. devices.py liest sysfs und enthält die bisherigen Kone-II-Funktionen. tide.py zeigt die Daten an. Neue Steuerfunktionen in einem eigenen Modellmodul entwickeln, Protokollberechnung getrennt vom Gerätezugriff testen. Keine automatischen Schreibversuche bei der Erkennung. Für Änderungen an Hardware zuerst eine reproduzierbare Zuordnung, Rücklesung und Wiederherstellung des Ausgangswerts dokumentieren.

## Lokale Prüfung

Im Projektordner mit installierten Abhängigkeiten ausführen.

```bash
QT_QPA_PLATFORM=offscreen python3 -m unittest -v
python3 rgb_linux_check.py
```

Der zweite Test benötigt Linux x86_64 und einen C-Compiler. Er prüft RGB-Pakete über Pipes. Keine Testdaten aus fremden Benutzerprofilen einchecken. Keine Hersteller-DLLs, Firmware, Logos oder proprietären Bilder beilegen. Änderungen an der Oberfläche mit neutralen Beispieldaten zeigen.
