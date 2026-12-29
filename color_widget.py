import sys
from pathlib import Path
from PySide6.QtWidgets import (QWidget,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,
                               QColorDialog,QDialog,QPlainTextEdit)
from PySide6.QtGui import QColor
from PySide6.QtCore import QProcess

class Trial(QDialog):
    def __init__(self,parent,color):
        super().__init__(parent)
        self.setWindowTitle('Kone II · USB-Farbtest')
        self.resize(550,360)
        layout=QVBoxLayout(self)
        self.color=color
        caption='Animation · bis zu 50 Farbpakete' if ';' in color else color.replace(',', ' / ')
        from presets import isolate, compare_tempo
        if ';' not in color and ',' in color:
            from models.kone_ii import RGB_ZONES
            caption=' · '.join(f'{name} {code}' for name,code in zip(RGB_ZONES,color.split(',')))
        if color==compare_tempo():
            caption="Grün · 1× langsam, dann 2× schnell · alle Zonen"
        if color==isolate():
            caption="Weiß · Hinten → Vorne → Mausrad · jeweils etwa 1,7 s"
        self.note=QLabel(f'{caption} · 5 s USB-Ausgabe. Animationen sind experimentell. '
                         'Die Rückkehr zum Farbverlauf ist nicht garantiert. Andere RGB-Programme vorher schließen.')
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.log=QPlainTextEdit(readOnly=True)
        layout.addWidget(self.log)
        self.go=QPushButton('Jetzt 5 s auf der Maus testen')
        self.back=QPushButton('Abbrechen')
        self.back.setDefault(True)
        for button in (self.go,self.back):
            layout.addWidget(button)
        self.go.clicked.connect(self.launch)
        self.back.clicked.connect(self.reject)
        self.proc=QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.output)
        self.proc.finished.connect(self.process_finished)
        self.proc.errorOccurred.connect(self.error)

    def output(self):
        data=bytes(self.proc.readAllStandardOutput()).decode(errors='replace').strip()
        if data:
            self.log.appendPlainText(data)

    def launch(self):
        self.go.setEnabled(False)
        self.back.setText('Test stoppen')
        self.proc.start(sys.executable,['-B','-u',str(Path(__file__).with_name('color_test.py')),'--test5',self.color])

    def error(self,err):
        self.log.appendPlainText(self.proc.errorString())
        if err==QProcess.ProcessError.FailedToStart:
            self.back.setText('Schließen')

    def reject(self):
        if self.proc.state()!=QProcess.ProcessState.NotRunning:
            self.proc.terminate()
            self.back.setEnabled(False)
            self.note.setText('Stopp angefordert · Abschluss abwarten')
            return
        super().reject()

    def process_finished(self,code,status):
        self.output()
        ok=code==0 and status==QProcess.ExitStatus.NormalExit
        self.note.setText('Rücklesewerte stimmen. Ist der Farbverlauf zurück?' if ok
                          else 'Test gestoppt · Meldungen prüfen. Bei Abweichung nicht wiederholen.')
        self.back.setEnabled(True)
        self.back.setText('Schließen')

class ColorTest(QWidget):
    def __init__(self):
        super().__init__()
        row=QHBoxLayout(self)
        self.pick=QPushButton()
        self.test=QPushButton('Alle Zonen · 5 s auf Maus testen …')
        row.addWidget(self.pick)
        row.addWidget(self.test)
        self.apply(QColor('#ff0000'))
        self.pick.clicked.connect(self.choose)
        self.test.clicked.connect(lambda:Trial(self,self.color).exec())

    def apply(self,c):
        if c.isValid():
            self.color=c.name()
            ink='black' if c.lightness()>145 or c.green()>160 else 'white'
            self.pick.setText('Testfarbe wählen · '+self.color)
            self.pick.setStyleSheet(f'background:{self.color};color:{ink}')

    def choose(self):
        self.apply(QColorDialog.getColor(QColor(self.color),self,'Testfarbe für alle Zonen'))
