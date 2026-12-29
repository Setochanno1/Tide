"""Read only KoneIIMain records. Never deserialize macros or execute profile data."""
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QPushButton,QFileDialog,QMessageBox,QHBoxLayout)
from PySide6.QtGui import QColor

MARK = 'KoneIIMain'.encode('utf-16-be')


def parse(data):
    profiles = {}
    chunks = data.split(MARK)
    if len(chunks) != 6:
        raise ValueError('Fünf KoneIIMain-Einträge erwartet.')
    for chunk in chunks[1:]:
        r = chunk[13:82]
        if (len(r)!=69 or chunk[9:13]!=bytes.fromhex('00000045') or r[:2]!=b'\x06\x45'
                or sum(r[:-2])!=int.from_bytes(r[-2:],'little') or r[2]>=5 or r[2] in profiles):
            raise ValueError('Unbekanntes Format oder fehlerhafte Profilprüfsumme.')
        profiles[r[2]] = tuple('#'+r[i:i+3].hex() for i in (38,43,48))
    return [profiles[i] for i in range(5)]


def read(path):
    with Path(path).open('rb') as src:
        data = src.read(2_000_001)
    if len(data)>2_000_000:
        raise ValueError('Profildatei zu groß.')
    return parse(data)


def apply_colors(panel, colors):
    host = panel.host
    for key,color in zip(panel.color_keys,colors):
        host.paint_color(host.fields[key][0],QColor(color))
    host.save()


def choose_profile(panel):
    path,_ = QFileDialog.getOpenFileName(panel,'Kone-II-Profildatei öffnen','','KONE_II_Profile.dat (*.dat)')
    if not path:
        return
    try:
        profiles = read(path)
    except (OSError,ValueError) as exc:
        QMessageBox.warning(panel,'Import nicht möglich',str(exc))
        return
    dialog = QDialog(panel)
    dialog.setWindowTitle('Kone II · Gespeicherte Farben')
    box = QVBoxLayout(dialog)
    box.addWidget(QLabel('Nur die drei Farbwerte ersetzen die lokalen Zonenfarben im aktuellen Tide-Profil.'))
    box.addWidget(QLabel('Effekt, Helligkeit, DPI und Makros bleiben erhalten. Keine USB-Übertragung.'))
    def accept(colors):
        apply_colors(panel,colors)
        dialog.accept()
    for i,colors in enumerate(profiles,1):
        row = QHBoxLayout()
        box.addLayout(row)
        row.addWidget(QLabel(f'Profil {i}'))
        for color in colors:
            label = QLabel()
            panel.host.paint_color(label,QColor(color))
            label.setMargin(8)
            row.addWidget(label)
        button = QPushButton('Farben übernehmen')
        button.clicked.connect(lambda checked=False,c=colors:accept(c))
        row.addWidget(button)
    cancel = QPushButton('Ohne Änderungen schließen')
    cancel.clicked.connect(dialog.reject)
    box.addWidget(cancel)
    dialog.exec()
