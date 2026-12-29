"""Separate profiles with optional USB color test."""
import json
import re
import sys
from pathlib import Path
from PySide6.QtCore import QSettings
import tide


def prepare():
    dest = QSettings('TideLinux','TideRGB016')
    if dest.contains('initialized'):
        return dest
    path=Path(__file__).with_name('colors.local.json')
    colors=json.loads((path if path.exists() else path.with_name('colors.example.json')).read_text())
    if not (isinstance(colors,list) and len(colors)==5 and all(
            isinstance(row,list) and len(row)==3 and all(isinstance(c,str) and
            re.fullmatch('#[a-fA-F0-9]{6}',c) for c in row) for row in colors)):
        raise ValueError('Ungültige Farbvorlage')
    source = QSettings('TideLinux','Tide')
    for key in source.allKeys():
        dest.setValue(key,source.value(key))
    for i,row in enumerate(colors):
        for j,color in enumerate(row):
            dest.setValue(f'{i}/'+('mouse','zone2','zone3')[j],color)
            dest.setValue(f'{i}/'+('effect','effect2','effect3')[j],0)
            dest.setValue(f'{i}/'+('ml','brightness2','brightness3')[j],100)
    dest.setValue('initialized',True)
    dest.sync()
    if dest.status()!=QSettings.Status.NoError:
        raise OSError('RGB-Profile konnten nicht gespeichert werden')
    return dest


def window():
    w=tide.Tide(settings=prepare())
    w.setWindowTitle('Tide · RGB · Vorschau und USB-Test')
    w.tabs.setCurrentWidget(w.lighting)
    return w


if __name__=='__main__':
    app=tide.create()
    w=window()
    w.show()
    sys.exit(app.exec())
