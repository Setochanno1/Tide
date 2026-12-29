import sys,time
from pathlib import Path
from PySide6.QtCore import QProcess,QTimer,Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton
from kone_rgb import encode

class Live(QWidget):
    def __init__(self,panel):
        super().__init__()
        self.panel=panel
        self.proc=QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.output)
        self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.error)
        self.timer=QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.running=False
        self.stopping=False
        self.message=''
        self.active=None
        self.confirmed=False
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        row=QHBoxLayout()
        layout.addLayout(row)
        self.apply=QPushButton('Übernehmen')
        self.apply.setStyleSheet('QPushButton{background:#60e5ca;color:#0c2926;border:none;font-weight:bold;padding:11px} QPushButton:hover{background:#8ff6df}')
        self.apply.setToolTip('Auf der Maus aktivieren, solange Tide läuft')
        self.end=QPushButton('Tide-Licht stoppen')
        self.end.setToolTip("Zur Gerätebeleuchtung zurückkehren")
        self.end.setEnabled(False)
        row.addWidget(self.apply)
        row.addWidget(self.end)
        self.note=QLabel('Vorschau · Übernehmen aktiviert das Licht.')
        self.note.setObjectName('muted')
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.note)
        self.apply.clicked.connect(self.begin)
        self.end.clicked.connect(self.stop)

    def controls(self,busy):
        p=self.panel
        p.tools.setEnabled(not busy)
        p.host.read_profile.setEnabled(not busy)
        self.end.setEnabled(busy)
        self.apply.setEnabled(True)

    def begin(self):
        if self.stopping:
            return
        if self.panel.host.reader.state()!=QProcess.ProcessState.NotRunning:
            self.note.setText('Mausprofil wird gelesen. Bitte kurz warten.')
            return
        self.active=self.panel.snapshot()
        self.epoch=time.monotonic()
        self.last_write=self.epoch
        self.panel.epoch=self.epoch
        if self.running:
            self.describe()
            return
        self.message=''
        self.confirmed=False
        self.running=True
        self.controls(True)
        self.describe()
        self.proc.start(sys.executable,['-B','-u',str(Path(__file__).with_name('live_rgb.py')),'--tide'])
        self.tick()
        if self.running and not self.stopping:
            self.timer.start(100)

    def describe(self):
        if self.running and not self.stopping:
            changed=self.active!=self.panel.snapshot()
            self.note.setText(('Aktiv · ' if self.confirmed else 'Verbinde · ')+self.panel.host.slots.currentText()+
                (' · Änderungen offen' if changed else ''))

    def tick(self):
        if self.running and not self.stopping and self.proc.bytesToWrite():
            if time.monotonic()-self.last_write>2:
                self.message='USB-Ausgabe verzögert'
                self.stop()
            return
        if self.running and not self.stopping:
            self.last_write=time.monotonic()
            frame=encode(self.panel.render_at(self.active,time.monotonic()-self.epoch))
            if self.proc.write(frame)!=len(frame):
                self.message='Übertragung unterbrochen'
                self.stop()

    def output(self):
        while self.proc.canReadLine():
            line=bytes(self.proc.readLine()).decode(errors='replace').strip()
            if line=='ACTIVE':
                self.confirmed=True
                self.describe()
            elif line!='END':
                self.message=line

    def stop(self):
        if self.running and not self.stopping:
            self.stopping=True
            self.timer.stop()
            self.apply.setEnabled(False)
            self.end.setEnabled(False)
            self.note.setText('Gerätebeleuchtung wird angefordert …')
            self.proc.closeWriteChannel()

    def error(self,err):
        if err==QProcess.ProcessError.FailedToStart:
            self.message=self.proc.errorString()
            self.finished(1,None)

    def finished(self,code,status):
        self.output()
        self.timer.stop()
        self.running=self.stopping=False
        self.controls(False)
        self.note.setText('RGB gestoppt · '+(self.message or ('Abschluss prüfen' if code else 'Gerätemodus angefordert')))

    def shutdown(self):
        self.stop()
        return not self.running or self.proc.waitForFinished(4500)
