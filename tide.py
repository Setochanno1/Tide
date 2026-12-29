#!/usr/bin/env python3
import json
import kone_status
from dpi_panel import DpiPanel
from lighting import Lighting, stage_colors
from PySide6.QtWidgets import QGridLayout,QRadioButton
from calibration import estimates, stage_label
from PySide6.QtCore import QProcess
from kone_panel import KonePanel
import os
import subprocess
import sys
import time
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSettings, QSocketNotifier
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,
    QHBoxLayout,QFormLayout,QTabWidget,QComboBox,QSpinBox,QColorDialog,QMessageBox,
    QFileDialog,QFrame,QDoubleSpinBox,QPlainTextEdit)
from devices import MODELS, inventory, mouse_node, movement, dpi, EVENT, kwin_speed


def button(title, fn):
    b = QPushButton(title)
    b.clicked.connect(lambda:fn())
    return b


def spin(lo,hi,suffix=''):
    w = QSpinBox()
    w.setRange(lo,hi)
    w.setSuffix(suffix)
    return w


from keyboard_view import Board,KEYS
from PySide6.QtCore import QEvent

class Pad(QLabel):
    def event(self,e):
        if e.type()==QEvent.Type.ShortcutOverride and self.hasFocus():
            e.accept()
            return True
        if e.type() in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease) and self.hasFocus():
            self.board.feed(e)
            self.stats.setText(f'{len(self.board.seen)} von {len(KEYS)} erkannt   ·   {len(self.board.down)} gedrückt')
            if e.type()==QEvent.Type.KeyPress:self.keyPressEvent(e)
            else:self.keyReleaseEvent(e)
            return True
        return super().event(e)

    def focusOutEvent(self,e):
        self.key=None
        self.board.down.clear()
        self.board.update()
        self.stats.setText(f'{len(self.board.seen)} von {len(KEYS)} erkannt')
        self.setText('Hier klicken, um weiterzutesten')
        super().focusOutEvent(e)

    def reset(self):
        self.board.reset()
        self.key=self.previous=None
        self.count=0
        self.stats.setText(f'0 von {len(KEYS)} erkannt')
        self.setText('Jetzt Tasten drücken')
        self.setFocus()


    def __init__(self):
        super().__init__('Hier klicken und anschließend eine Taste gedrückt halten')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(48)
        self.setObjectName('pad')
        self.previous = None
        self.count = 0
        self.key = None

    def mousePressEvent(self,e):
        self.setFocus()
        now = time.monotonic()
        gap = '–'
        if self.previous and self.previous[0] == e.button():
            gap = f'{(now-self.previous[1])*1000:.0f} ms'
        self.previous = e.button(),now
        self.count += 1
        self.setText(f'{e.button().name}   ·   {self.count} Klicks   ·   Abstand {gap}')

    def mouseDoubleClickEvent(self,e):
        self.mousePressEvent(e)
        self.setText(self.text()+'   ·   Doppelklick')

    def keyPressEvent(self,e):
        now = time.monotonic()
        if not e.isAutoRepeat():
            self.key = e.key(),now
            self.setText('Taste gedrückt …')
        elif self.key and self.key[0] == e.key():
            self.setText(f'Erste Wiederholung nach {(now-self.key[1])*1000:.0f} ms')
            self.key = None

    def keyReleaseEvent(self,e):
        if not e.isAutoRepeat() and self.key and self.key[0] == e.key():
            self.setText(f'Gehalten für {(time.monotonic()-self.key[1])*1000:.0f} ms')
            self.key = None


class Tide(QWidget):
    def __init__(self, settings=None):
        super().__init__()
        self.setWindowTitle('Tide  •  Turtle Beach unter Linux')
        self.resize(1020,760)
        self.settings = settings if settings is not None else QSettings('TideLinux','Tide')
        self.fd = None
        self.fields = {}
        self.slot = 0
        main = QVBoxLayout(self)
        main.setContentsMargins(26,22,26,22)
        top = QHBoxLayout()
        main.addLayout(top)
        top.addWidget(QLabel('<b style="font-size:28px;color:#65e4cc">Tide</b>　 /　 0.34-alpha.1'))
        top.addStretch()
        self.status = QLabel()
        top.addWidget(self.status)
        self.tabs = QTabWidget()
        from PySide6.QtWidgets import QStackedWidget,QInputDialog
        self.devices=QStackedWidget()
        main.addWidget(self.devices)
        self.devices.addWidget(self.tabs)
        self.keyboard=QTabWidget()
        self.devices.addWidget(self.keyboard)
        self.audio=QTabWidget()
        self.audio.addTab(QLabel('Atlas Air   ·   Einstellungen derzeit über Neap',alignment=Qt.AlignmentFlag.AlignCenter),'Headset')
        self.devices.addWidget(self.audio)
        self.nav=[]
        for i,title in enumerate(['Maus','Tastatur','Headset']):
            b=button(title,lambda i=i:self.devices.setCurrentIndex(i))
            b.setCheckable(True)
            top.insertWidget(i+1,b)
            b.setStyleSheet('QPushButton:checked {background:#62e7ce;color:#102433;font-weight:bold}')
            self.nav.append(b)
        m = self.page('Sensor','Zeiger & Sensor')
        self.previous = None
        self.speed = spin(-100,100,' %')
        self.speed.setSpecialValueText('−100 %')
        row = QHBoxLayout()
        for w in (self.speed,button('KDE lesen',self.read_speed),button('In KDE anwenden',self.apply_speed)):
            row.addWidget(w)
        m.addLayout(row)
        self.undo = button('Vorheriges KDE-Tempo wiederherstellen',self.restore)
        self.undo.setEnabled(False)
        m.addWidget(self.undo)
        self.feedback = QLabel('KDE-Zeigergeschwindigkeit • unabhängig von der Sensor-DPI')
        self.feedback.setWordWrap(True)
        m.addWidget(self.feedback)
        m.addWidget(button('KDE-Mauseinstellungen öffnen',lambda:self.kcm('mouse')))
        m.addWidget(QLabel('<h3>DPI messen</h3>Maus auf dem Tisch bewegen. Die Strecke am Gehäuse messen, nicht am Bildschirm.'))
        self.cm = QDoubleSpinBox()
        self.cm.setRange(1,100)
        self.cm.setValue(10)
        self.cm.setSuffix(' cm')
        self.measure = button('Messung starten',self.toggle)
        row = QHBoxLayout()
        row.addWidget(self.cm)
        row.addWidget(button("Kartenlänge",lambda: self.cm.setValue(8.56) if self.fd is None else None))
        row.addWidget(self.measure)
        m.addLayout(row)
        self.result = QLabel('Nach dem Start hast du 5 Sekunden. Maus bis zum Ende ruhig halten.')
        self.result.setWordWrap(True)
        m.addWidget(self.result)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish)
        self.status_fd = None
        self.generation = 0
        self.live_enabled = True
        self.estimates = ()
        self.stage = None
        self.listen = button('Live-Anzeige starten', self.toggle_status)
        self.codes = QLabel('DPI-Stufe unbekannt · Kone II anschließen')
        line = QHBoxLayout()
        line.addWidget(self.listen)
        self.codes.setWordWrap(True)
        line.addWidget(self.codes,1)
        m.addLayout(line)
        self.reader = QProcess(self)
        self.reader.finished.connect(self.profile_done)
        self.reader.errorOccurred.connect(self.profile_error)
        self.limit = QTimer(self)
        self.limit.setSingleShot(True)
        self.limit.timeout.connect(self.reader.kill)
        self.read_profile = button('Mausprofil lesen',self.profile_start)
        self.snapshot = QLabel('Report 06 · Momentaufnahme der Kone II')
        self.snapshot.setWordWrap(True)
        profile_row = QHBoxLayout()
        profile_row.addWidget(self.read_profile)
        profile_row.addWidget(self.snapshot,1)
        m.addLayout(profile_row)
        from check_view import Check
        self.check=Check(self)
        self.tabs.addTab(self.check,'Eingabetest')
        k = self.page('Tastentest','Vulcan II Max · Deutsch ISO')
        self.keyboard.addTab(k.parentWidget(),'Tastentest')
        k.addWidget(QLabel('Testfeld anklicken. Türkis zeigt gehaltene Tasten, Grün bereits erkannte.'))
        self.pad = Pad()
        self.pad.board=Board()
        self.pad.stats=QLabel(f'0 von {len(KEYS)} erkannt')
        k.addWidget(self.pad.board)
        k.addWidget(self.pad)
        stats=QHBoxLayout()
        stats.addWidget(self.pad.stats)
        stats.addWidget(button('Neu starten',self.pad.reset))
        k.addLayout(stats)
        k.addWidget(QLabel('Wiederholung und Anschlagverzögerung gelten in KDE für alle Tastaturen.'))
        k.addWidget(button('Tastatur und Wiederholrate öffnen',lambda:self.kcm('keyboard')))
        k.addWidget(button('Zugänglichkeit für langsame und prellende Tasten öffnen',lambda:self.kcm('access')))
        p = self.page('Farben','Vulcan II Max · Lokaler Entwurf')
        self.keyboard.addTab(p.parentWidget(),'Beleuchtung')
        self.key_light=Board()
        p.addWidget(self.key_light)
        p.addWidget(QLabel('Nur Vorschau · Farbe und Helligkeit bleiben im lokalen Profil.'))
        self.slots = QComboBox()
        self.slots.addItems(['Desktop','Gaming','Arbeit','Profil 4','Profil 5'])
        top.insertWidget(4,self.slots)
        def rename():
            name,ok=QInputDialog.getText(self,'Profil','Neuer Name',text=self.slots.currentText())
            if ok and name.strip():
                self.panel.name.setText(name.strip()[:30])
                self.panel.rename(self.panel.name.text())
        edit=button('✎',rename)
        edit.setToolTip('Profil umbenennen')
        top.insertWidget(5,edit)
        def navigate(i):
            for j,b in enumerate(self.nav):b.setChecked(j==i)
            self.slots.setVisible(i!=2)
            edit.setVisible(i!=2)
        self.devices.currentChanged.connect(navigate)
        navigate(0)
        for i in range(5):
            self.slots.setItemText(i,self.settings.value(f'{i}/name',self.slots.itemText(i),type=str))
        dp = self.page('DPI','Software-DPI')
        self.mask=63
        note = QLabel('Experimentell · Linux skaliert die Bewegung der virtuellen Maus. Sensor und Onboard-Speicher bleiben unverändert. Rechts + Mitte + Zurück gleichzeitig stoppt die Skalierung.')
        note.setWordWrap(True)
        note.setText("Notstopp   ·   Rechts + Mitte + Zurück gleichzeitig drücken. Der Sensor bleibt unverändert.")
        grid = QGridLayout()
        self.hidden=QWidget(self)
        self.hidden.hide()
        self.hidden.setLayout(grid)
        self.radios = []
        form = QFormLayout()
        p.addLayout(form)
        for key,label,w,default in [
            *[(k,f'Kone II  /  Ziel-DPI {i+1}',spin(50,26000),v)
              for i,(k,v) in enumerate(zip(['dpi','dpi2','dpi3','dpi4','dpi5','dpi6'],[800,400,1600,3200,6400,12800]))],
            ('mouse','Kone II  /  Hinten · Farbe',QPushButton(),'#65e4cc'),
            ('ml','Kone II  /  Hinten · Helligkeit',spin(0,100,' %'),70),
            ('keys','Vulcan II Max  /  Farbe',QPushButton(),'#80b7ff'),
            ('kl','Vulcan II Max  /  Helligkeit',spin(0,100,' %'),80)]:
            if key.startswith('dpi'):
                i = len(self.radios)
                r = QRadioButton(f'Stufe {i+1}')
                self.radios.append(r)
                w.setSuffix(' DPI')
                grid.addWidget(r,i%3,2*(i//3))
                grid.addWidget(w,i%3,2*(i//3)+1)
            else:
                if key in ('mouse','ml'):grid.addWidget(w)
                else:form.addRow(label,w)
            self.fields[key] = w,default
            if isinstance(w,QPushButton):
                w.clicked.connect(lambda checked=False,b=w:self.choose(b))
            else:
                w.valueChanged.connect(self.save)
        self.fields['speed'] = (self.speed,0)
        self.speed.valueChanged.connect(self.save)
        self.panel = KonePanel(self)
        from PySide6.QtWidgets import QScrollArea
        editor = QScrollArea()
        editor.setWidgetResizable(True)
        editor.setWidget(self.panel)
        self.tabs.addTab(editor,'Tasten && Makros')
        self.lighting = Lighting(self)
        self.tabs.addTab(self.lighting,'Beleuchtung')
        self.tabs.setCurrentWidget(self.lighting)
        self.controls = [self.panel.level,self.panel.effect,*self.panel.bindings,*self.lighting.effects[1:]]
        for i,r in enumerate(self.radios):
            r.clicked.connect(lambda checked=False,i=i:self.panel.level.setCurrentIndex(i))
        self.panel.level.currentIndexChanged.connect(lambda i:self.radios[i].setChecked(True))

        self.scaling = DpiPanel(self)
        from rail import Deck
        self.deck=Deck(self)
        dp.addWidget(self.deck)
        dp.addWidget(note)
        self.load(0)
        self.slots.currentIndexChanged.connect(self.load)

        d = self.page('Diagnose','USB-Schnittstellen')
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        d.addWidget(self.log)
        d.addWidget(button('Gerätebericht als JSON speichern',self.export))
        from PySide6.QtWidgets import QDialog,QMenu
        self.more=QPushButton('Mehr')
        menu=QMenu(self.more)
        self.more.setMenu(menu)
        self.tabs.setCornerWidget(self.more)
        self.tools_dialog=QDialog(self)
        self.tools_dialog.setWindowTitle('Tide · Weitere Optionen')
        self.tools_dialog.resize(960,740)
        tools=QTabWidget()
        QVBoxLayout(self.tools_dialog).addWidget(tools)
        for i,(page,name) in enumerate([(m,'Zeiger & Sensor'),(d,'USB-Diagnose')]):
            widget=page.parentWidget()
            self.tabs.setTabVisible(self.tabs.indexOf(widget),False)
            self.tabs.removeTab(self.tabs.indexOf(widget))
            tools.addTab(widget,name)
            def show_tool(checked=False,index=i):
                tools.setCurrentIndex(index)
                self.tools_dialog.show()
                self.tools_dialog.raise_()
            menu.addAction(name,show_tool)
        menu.addSeparator()
        menu.addAction('Software-DPI und Belegungen ausschalten',lambda:self.scaling.stop(reason='Ausgeschaltet'))
        self.panel.accept.clicked.connect(self.scaling.apply_keys)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.refresh)
        self.poll.start(2500)
        self.info = None
        self.refresh()
        from desktop import install
        install(self,top)
        QApplication.instance().aboutToQuit.connect(self.lighting.live.shutdown)

    def page(self,title,header):
        w = QWidget()
        self.tabs.addTab(w,title)
        v = QVBoxLayout(w)
        v.setContentsMargins(20,12,20,20)
        v.setSpacing(14)
        v.setAlignment(Qt.AlignmentFlag.AlignTop)
        v.addWidget(QLabel('<h2>'+header+'</h2>'))
        return v

    def refresh(self):
        info = inventory()
        if info == self.info:
            return
        self.info = info
        if not info.get(kone_status.KONE.usb_id):
            self.lighting.live.stop()
            self.scaling.validated.clear()
            self.stop_status()
            self.codes.setText('Kone II nicht verbunden')
        elif self.live_enabled and self.status_fd is None:
            self.start_status()
        self.status.setText('  ·  '.join(m.name for k,m in MODELS.items() if info.get(k)) or 'Kein Gerät verbunden')
        self.log.setPlainText('\n\n'.join(f'{model.name} · {model.category} · {i} · {"erkannt" if info[i] else "nicht erkannt"}\n'+'\n'.join(
            f'{node}   ·   {len(desc.split())} Byte Deskriptor' if desc else node+'   ·   nicht lesbar'
            for node,desc in info[i].items()) for i,model in MODELS.items()))

    def export(self):
        path,_ = QFileDialog.getSaveFileName(self,'Gerätebericht','tide.json','JSON (*.json)')
        if path:
            try:
                Path(path).write_text(json.dumps(self.info,indent=2))
            except OSError as err:
                QMessageBox.warning(self,'Export',str(err))

    def kcm(self,name):
        try:
            subprocess.Popen(['kcmshell6','kcm_'+name])
        except OSError as err:
            QMessageBox.warning(self,'KDE',str(err))

    def read_speed(self):
        self.change_speed(None)

    def restore(self):
        if self.previous is not None and self.change_speed(self.previous):
            self.previous = None
            self.undo.setEnabled(False)

    def change_speed(self,value,backup=False):
        try:
            if backup:
                previous = kwin_speed(None)
                self.previous = previous
                self.undo.setEnabled(True)
            current = kwin_speed(value)
            self.speed.setValue(round(current*100))
            self.feedback.setText(f'KDE meldet {current:.0%} für die Kone II.')
            return True
        except (RuntimeError,OSError,ValueError,IndexError,subprocess.TimeoutExpired) as err:
            self.feedback.setText('KDE-Zugriff fehlgeschlagen. '+str(err))

    def apply_speed(self):
        self.change_speed(self.speed.value()/100,True)

    def toggle(self):
        if self.fd is not None:
            self.stop()
            self.result.setText('Messung abgebrochen.')
            return
        node = mouse_node()
        if node is None:
            self.result.setText('Kone II nicht erkannt.')
            return
        try:
            self.fd = os.open(node,os.O_RDONLY|os.O_NONBLOCK)
        except OSError as err:
            self.result.setText(f'Kein Lesezugriff auf {node}. {err.strerror}. Tide ohne sudo verwenden.')
            return
        from devices import MotionRate
        self.rate = MotionRate()
        self.x = self.y = 0
        self.watch = QSocketNotifier(self.fd,QSocketNotifier.Type.Read,self)
        self.watch.activated.connect(self.drain)
        self.measure.setText('Abbrechen')
        self.cm.setEnabled(False)
        self.timer.start(5000)
        self.result.setText('Jetzt bewegen …')

    def drain(self,*args):
        if self.fd is None:
            return
        try:
            data = os.read(self.fd,EVENT.size*256)
            if not data:
                raise OSError()
            self.rate.feed(data)
            dx,dy = movement(data)
            self.x += dx
            self.y += dy
        except BlockingIOError:
            pass
        except OSError:
            self.stop()
            self.result.setText('Gerät getrennt oder Lesefehler.')

    def stop(self):
        if self.fd is not None:
            self.timer.stop()
            self.watch.setEnabled(False)
            self.watch.deleteLater()
            os.close(self.fd)
            self.fd = None
            self.measure.setText('Messung starten')
            self.cm.setEnabled(True)

    def finish(self):
        self.drain()
        if self.fd is not None:
            self.stop()
            n = dpi(self.x,self.y,self.cm.value())
            rate=self.rate.hz()
            result=f'Etwa {n} DPI bei {self.cm.value():g} cm Weg.' if n else 'Keine Nettobewegung erkannt.'
            if rate:
                result+=f' · Linux-Bewegungsmeldungen ca. {rate} Hz (Median)'
            self.result.setText(result)

    def toggle_status(self):
        if self.status_fd is not None:
            self.live_enabled = False
            self.stop_status()
            return
        self.live_enabled = True
        self.start_status()

    def start_status(self):
        try:
            self.status_fd = kone_status.open_status()
        except (OSError,ValueError) as err:
            self.codes.setText(str(err))
            return
        self.history = []
        self.generation += 1
        self.listener = QSocketNotifier(self.status_fd,QSocketNotifier.Type.Read,self)
        self.listener.activated.connect(self.read_status)
        self.listen.setText('Live-Anzeige stoppen')
        self.codes.setText('DPI-Stufe unbekannt · wechsle bei Bedarf einmal die Stufe')
        self.profile_start()

    def read_status(self,*args):
        if self.status_fd is None:
            return
        try:
            packet = os.read(self.status_fd,128)
            if not packet:
                raise OSError('Maus getrennt')
        except BlockingIOError:
            return
        except OSError:
            self.stop_status()
            self.codes.setText('Verbindung beendet')
            return
        code = kone_status.status_code(packet)
        if code is not None:
            self.generation += 1
            self.history = (self.history + [f'{code:02X}'])[-8:]
            self.stage = code if 1 <= code <= 4 else None
            self.scaling.hardware_changed(self.stage)
            self.lighting.highlight(self.stage)
            label = stage_label(code,self.estimates) if self.stage else f'Unbekannter B0-Code {code:02X}'
            self.codes.setText(label)
            self.codes.setToolTip(' → '.join(self.history))
            if self.fd is not None:
                self.stop()
                self.result.setText('Stufenmeldung während der Messung · bitte erneut messen.')

    def stop_status(self):
        self.scaling.stop(reason="Live-Anzeige beendet")
        self.generation += 1
        self.lighting.show_samples(None)
        self.lighting.reference = None
        self.lighting.compare.setEnabled(False)
        self.lighting.complete()
        self.lighting.comparison.setText('Zum Vergleichen mit A beginnen. Lesen stoppt aktive Software-DPI und Belegungen.')
        self.snapshot.setText('Keine aktuelle Momentaufnahme')
        self.estimates = ()
        self.stage = None
        self.codes.setText('Live-Anzeige aus')
        if self.status_fd is not None:
            self.listener.setEnabled(False)
            self.listener.deleteLater()
            os.close(self.status_fd)
            self.status_fd = None
            self.listen.setText('Live-Anzeige starten')

    def profile_start(self):
        if self.lighting.live.running:
            return
        self.scaling.stop(reason="Mausprofil wird gelesen")
        if self.reader.state() != QProcess.ProcessState.NotRunning:
            return
        self.request_generation = self.generation
        self.read_profile.setEnabled(False)
        self.estimates = ()
        if self.stage:
            self.codes.setText(stage_label(self.stage, ()))
        self.lighting.show_samples(None)
        self.snapshot.setText('Lese …')
        self.limit.start(6000)
        self.reader.start(sys.executable,['-X','utf8',str(Path(__file__).with_name('kone_profile.py').resolve())])

    def profile_error(self,*args):
        self.lighting.complete()
        self.limit.stop()
        self.snapshot.setText('Lesen fehlgeschlagen oder Zeitlimit erreicht')
        self.read_profile.setEnabled(True)

    def profile_done(self,code,status):
        self.limit.stop()
        message = bytes(self.reader.readAllStandardOutput()).decode('utf8','replace').strip()
        self.read_profile.setEnabled(True)
        if self.request_generation != self.generation:
            self.lighting.complete()
            self.snapshot.setText('Status geändert · bei Bedarf erneut lesen')
            return
        try:
            result = json.loads(message if not code else '')
            if 'error' in result:
                self.lighting.complete()
                self.snapshot.setText('Lesen fehlgeschlagen · '+result['error'])
                return
            stage = result['stage']
            raw = ' / '.join(' · '.join(map(str,row)) for row in result['tables'])
        except (ValueError,TypeError,KeyError):
            self.lighting.complete()
            self.snapshot.setText('Keine gültige Antwort')
            return
        self.lighting.complete(result.get('report'))
        self.lighting.show_samples(result.get('colors'))
        self.lighting.palette_data = stage_colors(result.get('report'))
        self.lighting.highlight(stage)
        label = f'DPI-Stufe {stage}' if stage in (1,2,3,4) else 'Unbestätigter Index'
        self.snapshot.setText(f'Momentaufnahme · {label} · Prüfsumme passt · Rohwerte (keine DPI)\n{raw}')
        if self.status_fd is not None and stage in (1,2,3,4):
            self.stage = stage
            self.estimates = estimates(result['tables'])
            self.codes.setText(stage_label(stage,self.estimates))

    def closeEvent(self,event):
        if not self.lighting.live.shutdown():
            event.ignore()
            QTimer.singleShot(500,self.close)
            return
        if hasattr(self,"tray"):
            self.tray.hide()
        self.scaling.shutdown()
        if self.reader.state() != QProcess.ProcessState.NotRunning:
            self.reader.kill()
            self.reader.waitForFinished(1000)
        self.stop_status()
        self.stop()
        super().closeEvent(event)

    def paint_color(self,b,c):
        b.setText(c.name())
        ink = '#fff' if c.lightness()<125 else '#121822'
        b.setStyleSheet(f'background:{c.name()};color:{ink}')

    def choose(self,b):
        color = QColorDialog.getColor(QColor(b.text()),self)
        if color.isValid():
            self.paint_color(b,color)
            self.save()

    def load(self,index):
        self.scaling.stop(reason="Profilwechsel")
        self.scaling.remap.setChecked(False)
        self.slot = index
        self.feedback.setText('Profilwert • erst Anwenden ändert KDE. Lesen übernimmt den KDE-Wert ins Profil.')
        self.panel.name.setText(self.slots.itemText(index))
        self.panel.key.clear()
        for key,control in zip(['level','effect','back','forward','middle','thumb','shiftBack','shiftForward','shiftMiddle','effect2','effect3'],self.controls):
            control.blockSignals(True)
            control.setCurrentIndex(max(0,min(control.count()-1,self.settings.value(f'{index}/{key}',0,type=int))))
            control.blockSignals(False)
        try:
            steps = json.loads(self.settings.value(f'{index}/steps','[]',type=str))
            self.panel.steps = [[k,v] for k,v in steps[:32] if isinstance(k,str) and type(v)==int and 0<=v<=5000]
        except (TypeError,ValueError):
            self.panel.steps = []
        for key,(w,default) in self.fields.items():
            value = self.settings.value(f'{index}/{key}',default,type=type(default))
            if isinstance(w,QPushButton):
                self.paint_color(w,QColor(value))
            else:
                w.blockSignals(True)
                w.setValue(value)
                w.blockSignals(False)

        self.mask=self.settings.value(f'{index}/enabled',63,type=int)
        if not 1<=self.mask<=63:self.mask=63
        if not self.mask>>self.panel.level.currentIndex()&1:self.panel.cycle()
        self.deck.dirty=False
        self.deck.sync()
        self.radios[self.panel.level.currentIndex()].setChecked(True)
        self.preview_keys()
        self.lighting.sync()
        if self.lighting.live.running:
            self.lighting.live.begin()
        self.panel.update_layer()
        self.panel.render()

    def preview_keys(self):
        c=QColor(self.fields['keys'][0].text())
        f=self.fields['kl'][0].value()/100
        self.key_light.tint=QColor(*(round(n*f) for n in c.getRgb()[:3]))
        self.key_light.update()

    def save(self,*args):
        self.preview_keys()
        self.deck.sync()
        self.settings.setValue(f'{self.slot}/enabled',self.mask)
        for key,control in zip(['level','effect','back','forward','middle','thumb','shiftBack','shiftForward','shiftMiddle','effect2','effect3'],self.controls):
            self.settings.setValue(f'{self.slot}/{key}',control.currentIndex())
        self.settings.setValue(f'{self.slot}/name',self.slots.itemText(self.slot))
        self.settings.setValue(f'{self.slot}/steps',json.dumps(self.panel.steps))
        for key,(w,_) in self.fields.items():
            self.settings.setValue(f'{self.slot}/{key}',w.text() if isinstance(w,QPushButton) else w.value())
        self.lighting.sync()
        self.settings.sync()


def create():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet("""
    QWidget {background:#111822;color:#e3edf6;font:15px sans-serif}
    QTabWidget::pane,QFrame#pad {border:1px solid #364759;border-radius:10px}
    QTabBar::tab,QPushButton,QSpinBox,QDoubleSpinBox,QComboBox,QPlainTextEdit {
      background:#202f41;padding:10px;border:1px solid #34445a;border-radius:7px}
    QTabBar::tab:selected,QPushButton:hover {background:#174847;color:#80ffe0}
    QLabel#pad {background:#192c38;color:#74e9cf}
    QLabel#pad:focus {border:2px solid #65e4cc}
    """)
    return app


if __name__ == '__main__':
    app = create()
    window = Tide()
    window.show()
    sys.exit(app.exec())
