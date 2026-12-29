"""Local drafts and explicit one-shot USB test."""
from presets import PRESETS,ZONES,pulse,compare_tempo
from color_widget import Trial
from models.kone_ii import RGB_ZONES
from PySide6.QtWidgets import QSlider
from PySide6.QtCore import Qt, QSignalBlocker
import math
import time
from kone_leds import inspect_leds
from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
                               QComboBox,QSpinBox,QScrollArea)


PALETTE = ('#1335b5','#a243ec','#ff2020','#ffdf00','#17d75a','#43a3ec')
CYCLE = len(PALETTE)*40


def cycle_color(phase, palette=PALETTE):
    n,f = divmod(phase % CYCLE,40)
    a = QColor(palette[int(n)]).getRgb()
    b = QColor(palette[int(n+1)%len(palette)]).getRgb()
    return QColor(*(round(a[i]+(b[i]-a[i])*f/40) for i in range(3)))


def stage_colors(report):
    """Treat the observed sequence as a hypothesis for this layout only."""
    from kone_profile import decode
    try:
        data = bytes.fromhex(report)
        decode(data)
    except (TypeError, ValueError):
        return ()
    if data[5] != 15 or data[52:64].hex() != 'ff000000ff0000ffff0000ff':
        return ()
    return tuple('#'+data[i:i+3].hex() for i in (52,55,58,61))


class Lighting(QWidget):
    def __init__(self,host):
        super().__init__()
        self.host = host
        self.phase = 0
        self.cards = []
        self.swatches = []
        self.effects = []
        self.color_keys = ['mouse','zone2','zone3']
        self.level_keys = ['ml','brightness2','brightness3']
        self.speeds = []
        self.palette = []
        self.epoch = time.monotonic()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget(self)
        body.hide()
        layout = QVBoxLayout(body)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        QVBoxLayout(self).addWidget(scroll)
        layout.addWidget(QLabel('<h2>Kone II · Beleuchtung</h2>'))
        from live_panel import Live
        self.live=Live(self)
        layout.addWidget(self.live)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.presets=QComboBox()
        self.presets.addItems(list(PRESETS))
        row.addWidget(self.presets)
        self.use=QPushButton('Vorlage laden')
        self.use.clicked.connect(self.apply_preset)
        row.addWidget(self.use)
        self.try_profile=QPushButton('Profil 5 s testen …')
        self.try_profile.clicked.connect(self.test_profile)

        tempo=QHBoxLayout()
        layout.addLayout(tempo)
        tempo.addWidget(QLabel("Effekttempo · alle"))
        self.tempo=QSlider(Qt.Orientation.Horizontal)
        self.tempo.setRange(10,400)
        self.tempo.setPageStep(25)
        self.tempo.setAccessibleName("Effekttempo für alle Zonen in Prozent")
        self.tempo.valueChanged.connect(self.set_tempo)
        tempo.addWidget(self.tempo,1)
        self.tempo_text=QLabel()
        tempo.addWidget(self.tempo_text)
        self.normal=QPushButton("100 %")
        self.normal.clicked.connect(lambda:self.set_tempo(100))
        tempo.addWidget(self.normal)
        self.periods=[]
        columns = QHBoxLayout()
        layout.addLayout(columns)
        for i in range(3):
            col = QVBoxLayout()
            columns.addLayout(col)
            col.addWidget(QLabel(f'<b>{i+1} · {RGB_ZONES[i]}</b>'))
            swatch = QLabel()
            swatch.setMinimumHeight(65)
            self.swatches.append(swatch)
            col.addWidget(swatch)
            color = QPushButton()
            col.addWidget(color)
            self.cards.append(color)
            if i:
                host.fields[self.color_keys[i]] = color,'#65e4cc'
            color.clicked.connect(lambda checked=False,j=i:self.choose(j))
            brightness = QSpinBox()
            brightness.setRange(0,100)
            brightness.setPrefix('Helligkeit  ')
            brightness.setSuffix(' %')
            col.addWidget(brightness)
            effect = QComboBox()
            effect.addItems(['Statisch','Atmen','Aus','Farbwechsel','Welle'])
            col.addWidget(effect)
            self.effects.append(effect)
            speed = QSpinBox()
            speed.setRange(10,400)
            speed.setPrefix('Tempo  ')
            speed.setSuffix(' %')
            speed.setSingleStep(10)
            host.fields[f'rgbTempo{i}'] = speed,100
            speed.valueChanged.connect(host.save)
            self.speeds.append(speed)
            col.addWidget(speed)
            duration=QLabel()
            self.periods.append(duration)
            col.addWidget(duration)
            if i:
                host.fields[self.level_keys[i]] = brightness,70
                brightness.valueChanged.connect(host.save)
                effect.currentIndexChanged.connect(host.save)
            else:
                self.brightness = brightness
                brightness.valueChanged.connect(host.fields['ml'][0].setValue)
                effect.currentIndexChanged.connect(host.panel.effect.setCurrentIndex)
        copy = QPushButton('Einstellungen von hinten auf alle Zonen kopieren')
        copy.clicked.connect(self.copy_first)
        layout.addWidget(copy)
        layout.addWidget(QLabel('Farbwechsel · Reihenfolge für alle drei Vorschauzonen im Profil'))
        strip = QHBoxLayout()
        for i,default in enumerate(PALETTE):
            button = QPushButton()
            self.palette.append(button)
            host.fields[f'rgbPalette{i}'] = button,default
            button.clicked.connect(lambda checked=False,b=button:host.choose(b))
            strip.addWidget(button)
        layout.addLayout(strip)
        self.toggle_tools=QPushButton('Kurztests und Diagnose anzeigen')
        self.toggle_tools.setCheckable(True)
        layout.addWidget(self.toggle_tools)
        self.tools=QWidget()
        layout.addWidget(self.tools)
        self.tools.hide()
        self.toggle_tools.toggled.connect(self.tools.setVisible)
        self.toggle_tools.toggled.connect(lambda on:self.toggle_tools.setText('Kurztests und Diagnose ausblenden' if on else 'Kurztests und Diagnose anzeigen'))
        layout=QVBoxLayout(self.tools)
        from color_widget import ColorTest
        self.usb_test=ColorTest()
        layout.addWidget(self.usb_test)
        layout.addWidget(self.try_profile)
        self.compare_speed=QPushButton('Tempovergleich · 1× langsam, dann 2× schnell · 5 s …')
        self.compare_speed.clicked.connect(lambda:Trial(self,compare_tempo()).exec())
        layout.addWidget(self.compare_speed)
        self.mapping=QPushButton('Zonentest · Hinten Rot   /   Vorne Grün   /   Mausrad Blau · 5 s …')
        self.mapping.clicked.connect(lambda:Trial(self,','.join(ZONES)).exec())
        layout.addWidget(self.mapping)
        from presets import isolate
        self.isolation=QPushButton("Zonen einzeln · Weiß hinten → vorne → Mausrad · 5 s …")
        self.isolation.clicked.connect(lambda:Trial(self,isolate()).exec())
        layout.addWidget(self.isolation)
        probe = QPushButton('Linux-RGB-Regler prüfen · nur lesen')
        self.led_status = QLabel('Prüft die LED-Schnittstelle der Kone II ohne Änderung der Maus.')
        self.led_status.setWordWrap(True)
        probe.clicked.connect(self.check_leds)
        layout.addWidget(probe)
        layout.addWidget(self.led_status)
        from swarm_colors import choose_profile
        browse = QPushButton("Swarm-II-Farben ansehen · KONE_II_Profile.dat")
        browse.clicked.connect(lambda: choose_profile(self))
        layout.addWidget(browse)
        layout.addStretch()
        layout.addWidget(QLabel('<b>Hardware-DPI · beobachtete Farben</b> · Zuordnung im Report noch unbestätigt'))
        strip = QHBoxLayout()
        layout.addLayout(strip)
        self.indicators = [QLabel() for _ in range(4)]
        for label in self.indicators:
            strip.addWidget(label)
        self.palette_data = ()
        self.highlight(None)
        layout.addWidget(QLabel('<b>Letzte Profilabfrage · mögliche Farben aus Report 06</b>'))
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.samples = [QLabel() for _ in range(3)]
        for label in self.samples:
            row.addWidget(label)
        self.reference = None
        self.current = None
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.mark = QPushButton('A · Jetzt lesen')
        self.compare = QPushButton('B · Beim Farbwechsel lesen')
        controls.addWidget(self.mark)
        controls.addWidget(self.compare)
        self.mark.clicked.connect(lambda:self.capture('A'))
        self.compare.clicked.connect(lambda:self.capture('B'))
        self.compare.setEnabled(False)
        self.comparison = QLabel('Zwei Momentaufnahmen vergleichen. Die Abfrage stoppt aktive Software-DPI und Belegungen.')
        self.comparison.setWordWrap(True)
        layout.addWidget(self.comparison)
        self.show_samples(None)
        from studio import Studio
        self.studio=Studio(self)
        scroll.setWidget(self.studio)
        self.toggle_tools.setText("Weitere Optionen")
        self.toggle_tools.toggled.connect(lambda on:self.toggle_tools.setText("Optionen schließen" if on else "Weitere Optionen"))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(80)

    def check_leds(self):
        try:
            self.led_status.setText(inspect_leds())
        except OSError:
            self.led_status.setText('Linux-LED-Schnittstelle nicht lesbar')

    def apply_preset(self):
        colors,effect,level,speed=PRESETS[self.presets.currentText()]
        h=self.host
        if isinstance(colors,str):
            colors=[colors]*3
        if len(colors)==6:
            for b,c in zip(self.palette,colors):
                h.paint_color(b,QColor(c))
        for i in range(3):
            h.paint_color(h.fields[self.color_keys[i]][0],QColor(colors[i]))
            for widget,value,setter in (
                (h.fields[self.level_keys[i]][0],level,'setValue'),
                (self.speeds[i],speed,'setValue'),
                (self.effects[i] if i else h.panel.effect,effect,'setCurrentIndex')):
                old=widget.blockSignals(True)
                getattr(widget,setter)(value)
                widget.blockSignals(old)
        self.epoch=time.monotonic()
        h.save()

    def frames(self):
        count=50 if any(e.currentIndex() in (1,3,4) for e in self.effects) else 1
        snapshot=self.snapshot()
        return ';'.join(','.join(self.render_at(snapshot,t/10)) for t in range(count))

    def test_profile(self):
        self.epoch=time.monotonic()
        Trial(self,self.frames()).exec()

    def snapshot(self):
        return (tuple(b.text() for b in self.palette),tuple(
            (self.effects[i].currentIndex(),self.speeds[i].value(),
             self.host.fields[self.level_keys[i]][0].value(),self.cards[i].text()) for i in range(3)))

    @staticmethod
    def render_at(snapshot,elapsed):
        palette,zones=snapshot
        result=[]
        for i,(effect,speed,level,color) in enumerate(zones):
            phase=elapsed/.08*speed/100
            factor=level/100*(1,pulse(phase),0,1,1)[effect]
            source=cycle_color(phase+(i*CYCLE/3 if effect==4 else 0),palette) if effect in (3,4) else QColor(color)
            result.append(QColor(*(round(c*factor) for c in source.getRgb()[:3])).name())
        return result

    def preview(self,i,elapsed=None):
        return QColor(self.render_at(self.snapshot(),time.monotonic()-self.epoch if elapsed is None else elapsed)[i])

    def choose(self,i):
        self.host.choose(self.host.fields[self.color_keys[i]][0])
        self.sync()

    def set_tempo(self,value):
        for speed in self.speeds:
            with QSignalBlocker(speed):
                speed.setValue(value)
        self.epoch=time.monotonic()
        self.host.save()

    def update_tempo(self):
        active=[]
        for speed,fx,label in zip(self.speeds,self.effects,self.periods):
            index=fx.currentIndex()
            moving=index in (1,3,4)
            speed.setEnabled(moving)
            if moving:
                active.append(speed.value())
                seconds=(320 if index==1 else 1920)/speed.value()
                label.setText(f'{seconds:.2f} s pro Zyklus'.replace('.',','))
            else:
                label.setText('Kein zeitlicher Effekt')
        self.tempo.setEnabled(bool(active))
        self.normal.setEnabled(bool(active))
        with QSignalBlocker(self.tempo):
            self.tempo.setValue(active[0] if active else 100)
        self.tempo_text.setText('Inaktiv' if not active else
            f'{active[0]} %' if len(set(active))==1 else 'Individuell')

    def sync(self):
        h = self.host
        h.paint_color(self.cards[0],QColor(h.fields['mouse'][0].text()))
        for control,value,fn in [(self.brightness,h.fields['ml'][0].value(),self.brightness.setValue),
                                 (self.effects[0],h.panel.effect.currentIndex(),self.effects[0].setCurrentIndex)]:
            control.blockSignals(True)
            fn(value)
            control.blockSignals(False)
        self.studio.sync()
        self.live.describe()
        self.update_tempo()
        self.animate()

    def copy_first(self):
        for i in (1,2):
            self.host.paint_color(self.cards[i],QColor(self.cards[0].text()))
            self.host.fields[self.level_keys[i]][0].setValue(self.brightness.value())
            self.speeds[i].setValue(self.speeds[0].value())
            self.effects[i].setCurrentIndex(self.effects[0].currentIndex())
        self.host.save()
        self.animate()

    def animate(self):
        if not self.isVisible():
            return
        colors=self.render_at(self.snapshot(),time.monotonic()-self.epoch)
        if self.studio.mouse.colors!=colors:
            self.studio.mouse.colors=colors
            self.studio.mouse.update()

    def highlight(self,stage):
        names = ('Rot','Grün','Hellblau','Dunkelblau')
        for i,label in enumerate(self.indicators,1):
            label.setStyleSheet('')
            if not self.palette_data:
                label.setText(f'{i} · unbekannt')
                continue
            color = self.palette_data[i-1]
            ink = '#fff' if i == 4 else '#000'
            border = '#fff' if stage == i else 'transparent'
            marker = '● ' if stage == i else ''
            label.setText(f'{marker}{i} · {names[i-1]}')
            label.setStyleSheet(f'background:{color};color:{ink};padding:6px;border:2px solid {border};border-radius:6px')

    def show_samples(self,colors):
        if not colors:
            self.palette_data = ()
            self.highlight(None)
        self.info.setText('RGB-Annahme für drei Datenblöcke. Die Zuordnung dieser gespeicherten Werte zu den LEDs ist offen.'
                          if colors else 'Keine gültige Momentaufnahme. Unter Kone II „Mausprofil lesen“ wählen.')
        for i,label in enumerate(self.samples):
            label.setStyleSheet('')
            label.clear()
            if colors:
                color = QColor(colors[i])
                ink = '#111822' if color.lightness() > 130 else 'white'
                label.setText(f'Block {i+1}    {color.name().upper()}')
                label.setStyleSheet(f'background:{color.name()};color:{ink};padding:10px;border-radius:6px')

    def capture(self,mode):
        if not self.host.read_profile.isEnabled():
            self.comparison.setText('Abfrage läuft noch. Bitte kurz warten.')
            return
        self.current = mode
        if mode == 'A':
            self.reference = None
            self.compare.setEnabled(False)
        self.comparison.setText(f'{mode} · Lese …')
        self.host.profile_start()

    def complete(self,report=None):
        mode,self.current = self.current,None
        if not mode:
            return
        from kone_profile import decode
        try:
            data = bytes.fromhex(report)
            decode(data)
        except (ValueError,TypeError):
            self.comparison.setText('Keine gültige Abfrage. Bitte erneut lesen.')
            return
        if mode == 'A':
            self.reference = data
            self.compare.setEnabled(True)
            self.comparison.setText('A · 69 Bytes gespeichert. DPI gleich lassen und bei anderer Farbe B drücken.')
        elif self.reference:
            self.comparison.setText(compare_reports(self.reference,data))


def compare_reports(a,b):
    if a == b:
        return 'A und B identisch · Alle 69 Bytes von Report 06 sind gleich.'
    changes = []
    if a[6] != b[6]:
        changes.append(f'DPI-Stufe {a[6]+1} → {b[6]+1}')
    blocks = [str(n) for n,i in enumerate((38,43,48),1) if a[i:i+3] != b[i:i+3]]
    if blocks:
        changes.append('Mögliche Farbfelder '+', '.join(blocks))
    positions = [str(i) for i in range(67) if a[i]!=b[i] and i!=6
                 and not any(j<=i<j+3 for j in (38,43,48))]
    if positions:
        changes.append('Weitere Bytepositionen (ab 0) '+', '.join(positions))
    if a[67:] != b[67:]:
        changes.append('Prüfsumme geändert')
    return ' · '.join(changes)
