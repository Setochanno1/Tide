import json
from actions import compile_actions
from PySide6.QtWidgets import QCheckBox
import os
import sys
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtWidgets import QLabel, QPushButton, QHBoxLayout, QWidget, QVBoxLayout


class DpiPanel(QWidget):
    def status(self, text):
        self.note.setText(text)
        self.host.panel.live_note.setText(text)

    def release_worker(self):
        if self.worker.state()!=QProcess.ProcessState.NotRunning:
            self.stop()
            if not self.worker.waitForFinished(900):
                self.status('Bisherige Belegung wird noch beendet. Bitte erneut übernehmen.')
                return False
        return True

    def apply_keys(self):
        if not self.release_worker():return
        panel=self.host.panel
        self.remap.setChecked(any(b.currentIndex() for b in panel.bindings[:4]))
        self.start(0)

    def start_mapped(self, seconds):
        self.remap.setChecked(True)
        self.start(seconds)

    def __init__(self, host):
        super().__init__()
        self.shift_mode = False
        self.reason = ''
        self.host = host
        self.worker = QProcess(self)
        self.worker.finished.connect(self.finished)
        self.worker.errorOccurred.connect(self.failed)
        self.worker.readyReadStandardOutput.connect(self.ready)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.pulse)
        self.tested = None
        self.validated = set()
        self.current = None
        layout = QVBoxLayout(self)
        self.remap = QCheckBox('Belegungen aktivieren · Kürzel und Makros gehen ans aktive Fenster')
        self.remap.toggled.connect(self.stop)
        self.remap.hide()
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.note)
        row = QHBoxLayout()
        self.legacy=QWidget(self)
        self.legacy.setLayout(row)
        self.legacy.hide()
        self.buttons = []
        for label, fn in [('15 s testen',lambda:self.start(15)),('Bis zum Stopp anwenden',lambda:self.start(0)),('Stopp',self.stop)]:
            b = QPushButton(label)
            b.clicked.connect(lambda checked=False,f=fn:f())
            self.buttons.append(b)
            row.addWidget(b)
        self.keys = ('dpi','dpi2','dpi3','dpi4','dpi5','dpi6')
        host.panel.level.currentIndexChanged.connect(self.switch)
        for key in self.keys:
            host.fields[key][0].valueChanged.connect(self.stop)
        self.feedback = False
        self.last_button = ''
        self.extra = [host.panel.try_live,host.panel.apply_live,host.panel.end_live]
        self.extra[0].clicked.connect(lambda:self.start_mapped(15))
        self.extra[1].clicked.connect(lambda:self.start_mapped(0))
        self.extra[2].clicked.connect(self.stop)
        self.finished()

    def selection(self):
        h = self.host
        if not h.stage or not h.estimates or h.status_fd is None:
            raise ValueError('Profil gespeichert · nicht aktiv. Kone II und Messwerte unter „Mehr“ prüfen.')
        return h.stage,h.estimates[h.stage-1],tuple(h.fields[k][0].value() for k in self.keys)

    def hardware_changed(self, stage):
        if not self.timer.isActive():
            return
        if not stage or stage > len(self.bases) or not 1 <= self.bases[stage-1] <= 50000:
            self.stop(reason='Hardwarestufe ohne gültigen Messwert')
            return
        if self.current[0] == stage:
            return
        if self.worker.write(bytes([127+stage])) != 1:
            self.stop(reason='Hardwarestufe konnte nicht übertragen werden')
            return
        self.current = (stage,self.bases[stage-1],self.current[2])
        self.signature = (self.current,self.config)
        if self.running:
            self.describe()

    def switch(self,index):
        if self.timer.isActive():
            if not self.feedback:
                self.worker.write(str(index+1).encode())
            if self.running:
                self.describe()

    def counts(self):
        if not self.shift_mode:
            return ''
        return f' · Daumen {self.presses} · Shift-Klicks {self.clicks}'

    def describe(self):
        stage,base,targets = self.current
        index = self.host.panel.level.currentIndex()
        target = targets[index]
        mode = '15-Sekunden-Test' if self.seconds else 'Aktiv'
        if self.config != '{}':
            if self.toggle:
                mode += ' · Easy-Shift AN' if self.latched else ' · Easy-Shift AUS'
            mode += self.counts() + ' · Belegungen aktiv' + self.last_button
        else:
            mode += ' · Belegungen aus'
        hint = ''
        if any(a >= b for a,b in zip(targets,targets[1:])):
            hint = ' · Hinweis: DPI + wählt die nächste Stufe. Werte sind nicht aufsteigend.'
        if not self.seconds:
            self.status(f'{mode} · {target} DPI')
            return
        self.status(f'{mode} · Hardware {stage} · Software-Stufe {index+1} · Ziel {target} DPI · Faktor {target/base:.3f}×{hint}')


    def start(self, seconds):
        if self.worker.state() != QProcess.ProcessState.NotRunning:
            return
        try:
            self.current = self.selection()
            panel = self.host.panel
            mapping = compile_actions([b.currentIndex() for b in panel.bindings],panel.steps) if self.remap.isChecked() else {}
            if self.remap.isChecked() and panel.thumb.currentIndex():
                mode = panel.thumb.currentText()
                if mode in ('Easy-Shift halten','Easy-Shift umschalten'):
                    mapping[18] = 'layer' if mode == 'Easy-Shift halten' else 'toggle'
                    mapping.update(compile_actions([b.currentIndex() for b in panel.bindings[4:]], panel.steps, (1275,1276,1274)))
                elif mode == 'Deaktiviert':
                    mapping[18] = 'off'
                else:
                    mapping.update(compile_actions([panel.thumb.currentIndex()],panel.steps,(18,)))
            if self.remap.isChecked() and not mapping:
                raise ValueError('Bitte zuerst eine Taste belegen.')
            self.config = json.dumps(mapping)
            self.last_button = ''
            self.signature = (self.current,self.config)
            self.completed = False
        except ValueError as exc:
            self.status(str(exc))
            return
        if self.host.fd is not None:
            self.status('Bitte Messung erst beenden.')
            return
        if not os.access('/dev/uinput',os.W_OK):
            self.status('Kein Schreibzugriff auf /dev/uinput. Software-Modus bleibt aus. Tide ohne sudo starten.')
            return
        self.shift_mode = mapping.get(18) in ('layer','toggle')
        self.toggle = mapping.get(18) == 'toggle'
        self.latched = False
        self.reason = ''
        self.presses = self.clicks = 0
        self.seconds = seconds
        self.running = False
        self.status('Bitte alle Maustasten loslassen …')
        for b in self.buttons[:2]+self.extra[:2]:
            b.setEnabled(False)
        self.extra[2].setEnabled(True)
        self.buttons[2].setEnabled(True)
        self.host.measure.setEnabled(False)
        if self.remap.isChecked():
            self.host.panel.trigger.setText('Live-Belegungen aktiv · Stopp im Reiter DPI')
            self.host.panel.trigger.setEnabled(False)
        self.bases = tuple(self.host.estimates)
        self.worker.start(sys.executable,[str(Path(__file__).with_name('software_dpi.py').resolve()),json.dumps(self.bases),str(self.host.mask),*map(str,(self.current[1],seconds,self.host.panel.level.currentIndex(),*self.current[2]))])
        self.worker.write((self.config+'\n').encode())
        self.timer.start(500)

    def ready(self):
        while self.worker.canReadLine():
            msg = bytes(self.worker.readLine()).strip()
            if not self.timer.isActive():
                continue
            if msg == b'wait-e':
                self.status('Maus-E aktiv · Daumentaste loslassen. Tide startet dann automatisch.')
            elif msg == b'wait-other':
                self.status('Andere Kone-II-Taste aktiv · Maustasten loslassen. Tide wartet bis zu 6 s.')
            elif msg == b'ready':
                self.running = True
                self.describe()
            elif msg in (b'toggle-on',b'toggle-off'):
                self.latched = msg == b'toggle-on'
                self.presses += 1
                self.last_button = ''
                self.describe()
            elif msg in (b'shift-on',b'shift-off'):
                if msg == b'shift-on':
                    self.presses += 1
                self.last_button = ' · Easy-Shift gehalten' if msg == b'shift-on' else ' · Easy-Shift losgelassen'
                self.describe()
            elif msg == b'shift-click':
                self.clicks += 1
                self.describe()
            elif msg == b'tested':
                self.completed = True
            elif msg.startswith(b'level '):
                _, index, button = msg.split()
                self.last_button = ' · ' + {b'275':'Zurück',b'276':'Vor',b'274':'Mitte',b'18':'Daumen'}[button]
                self.feedback = True
                try:
                    self.host.panel.level.setCurrentIndex(int(index))
                    self.describe()
                finally:
                    self.feedback = False
            elif msg == b'profile':
                self.host.slots.setCurrentIndex((self.host.slot+1)%5)

    def pulse(self):
        if self.worker.state() == QProcess.ProcessState.Running:
            self.worker.write(b'.')

    def stop(self,*args,reason="Stopp oder Änderung der Belegung"):
        if self.worker.state() != QProcess.ProcessState.NotRunning:
            self.reason = reason
            self.timer.stop()
            self.running = False
            self.worker.write(b'x')

    def failed(self,*args):
        self.finished()
        self.status('Software-Modus konnte nicht ausgeführt werden.')

    def finished(self,code=0,*args):
        if self.worker.isOpen() and self.timer.isActive():
            self.ready()
        self.timer.stop()
        success = not code and getattr(self,'running',False) and self.seconds and self.completed
        if not code and getattr(self,'running',False) and self.seconds and self.completed:
            self.tested = self.signature
            self.validated.add(self.signature)
        self.running = False
        for b in self.buttons[:2]+self.extra[:2]:
            b.setEnabled(True)
        self.extra[2].setEnabled(False)
        self.buttons[2].setEnabled(False)
        self.host.measure.setEnabled(True)
        self.host.panel.trigger.setEnabled(True)
        self.host.panel.trigger.setText('Hier Seitentasten oder Mausrad drücken • nur Simulation in Tide')
        error = bytes(self.worker.readAllStandardError()).decode(errors='replace').strip() if self.worker.isOpen() else ''
        message = 'Software-DPI inaktiv'
        if args:
            message = 'Aus · ' + (self.reason or 'Eingabeprozess beendet oder Sicherheitsstopp')
        if success:
            message = 'Test beendet · Für den Dauerbetrieb jetzt „Bis zum Stopp aktivieren“ wählen.'
        if success and self.shift_mode and not self.presses:
            message = 'Test beendet · Kein Daumendruck erkannt'
        self.status(error or (message + self.counts()))

    def shutdown(self):
        self.stop()
        if self.worker.state() != QProcess.ProcessState.NotRunning and not self.worker.waitForFinished(700):
            self.worker.kill()
            self.worker.waitForFinished(500)
