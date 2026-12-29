from stages import next_slot
from lighting import cycle_color, CYCLE
from actions import PRESETS, chord
"""Kone II profile editor. No global input hooks or HID output."""
import math
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QSpinBox, QKeySequenceEdit, QListWidget, QLineEdit)


def row(layout, *items):
    line = QHBoxLayout()
    for item in items:
        line.addWidget(QLabel(item) if isinstance(item, str) else item)
    layout.addLayout(line)


class Trigger(QLabel):
    def mousePressEvent(self, event):
        keys = [Qt.MouseButton.BackButton, Qt.MouseButton.ForwardButton,
                Qt.MouseButton.MiddleButton]
        if event.button() in keys:
            self.run(keys.index(event.button()))
        else:
            super().mousePressEvent(event)


class KonePanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.steps = []
        self.pending = []
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.advance)
        from studio import STYLE,label as heading
        from PySide6.QtWidgets import QGridLayout
        self.setStyleSheet(STYLE)
        main=QVBoxLayout(self)
        main.setContentsMargins(24,18,24,18)
        main.setSpacing(12)
        self.storage=QWidget(self)
        self.storage.hide()
        box=QVBoxLayout(self.storage)
        self.name = QLineEdit()
        self.name.setMaxLength(30)
        self.name.textEdited.connect(self.rename)
        row(box, 'Profilname', self.name, 'Belegung lokal gespeichert')
        self.level = QComboBox()
        self.level.addItems([str(i+1) for i in range(6)])
        self.level.currentIndexChanged.connect(self.update_preview)
        self.level.currentIndexChanged.connect(host.save)
        next_level = QPushButton('Weiter ↻')
        next_level.clicked.connect(lambda: self.cycle())
        self.effect = QComboBox()
        self.effect.addItems(['Statisch', 'Atmen', 'Aus', 'Farbwechsel', 'Welle'])
        self.effect.currentIndexChanged.connect(host.save)
        self.light = QLabel()
        self.light.setMinimumWidth(80)
        row(box, 'Zielstufe', self.level, next_level, 'Licht', self.effect, self.light)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.update_preview)
        self.phase = 0
        self.tick.start(80)
        self.bindings = []
        for label in ('Zurück', 'Vor', 'Mitte', 'Daumen', 'Z2', 'V2', 'M2'):
            menu = QComboBox()
            menu.addItems(['Standard', 'DPI +', 'DPI −', 'Makro', 'Profil +',*PRESETS])
            menu.currentIndexChanged.connect(host.save)
            menu.currentIndexChanged.connect(lambda: host.scaling.stop())
            self.bindings.append(menu)

        self.thumb = self.bindings[3]
        self.thumb.setItemText(0,'E durchlassen')
        self.thumb.addItem('Easy-Shift halten')
        self.thumb.addItem('Deaktiviert')
        self.thumb.addItem('Easy-Shift umschalten')
        main.addWidget(heading('Maustasten','title'))
        row(main,'Daumentaste',self.thumb)
        grid=QGridLayout()
        main.addLayout(grid)
        grid.addWidget(QLabel('Normal'),0,1)
        self.layer=QLabel('Mit Easy-Shift')
        grid.addWidget(self.layer,0,2)
        for i,name in enumerate(('Zurück','Vor','Radklick')):
            grid.addWidget(QLabel(name),i+1,0)
            grid.addWidget(self.bindings[i],i+1,1)
            grid.addWidget(self.bindings[i+4],i+1,2)
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(2,1)

        def update_layer():
            visible=self.thumb.currentText() in ('Easy-Shift halten','Easy-Shift umschalten')
            self.layer.setVisible(visible)
            for menu in self.bindings[4:]:
                menu.setVisible(visible)
                menu.setEnabled(self.thumb.currentText() in ('Easy-Shift halten','Easy-Shift umschalten'))
        self.update_layer = update_layer
        self.thumb.currentIndexChanged.connect(update_layer)
        update_layer()
        self.preset = QPushButton('Seitentasten auf Standard setzen · mit Easy-Shift DPI − / +')
        self.preset.setToolTip('Im aktuellen Profil speichern. Beide Mausradbelegungen bleiben erhalten.')
        def apply_preset():
            self.thumb.setCurrentText('Easy-Shift umschalten')
            for index,mode in ((0,0),(1,0),(4,2),(5,1)):
                self.bindings[index].setCurrentIndex(mode)
        self.preset.clicked.connect(apply_preset)
        self.preset.setText('Easy-Shift für DPI einrichten')
        self.preset.setToolTip('Daumentaste schaltet die Ebene um. Zurück und Vor wechseln dann die DPI.')
        self.expand=QPushButton('Makro bearbeiten')
        self.expand.setCheckable(True)
        row(main,self.preset,self.expand)
        self.editor=QWidget()
        self.editor.hide()
        self.expand.toggled.connect(self.editor.setVisible)
        main.addWidget(self.editor)
        macro=QVBoxLayout(self.editor)
        macro.setContentsMargins(0,0,0,0)
        self.try_live = QPushButton('Belegung 15 s testen')
        self.apply_live = QPushButton('Bis zum Stopp aktivieren')
        self.end_live = QPushButton('Live stoppen')
        row(box,self.try_live,self.apply_live,self.end_live)
        self.live_note = QLabel()
        self.live_note.setTextFormat(Qt.TextFormat.PlainText)
        self.live_note.setWordWrap(True)
        main.addStretch()
        main.addWidget(self.live_note)
        help_text = QLabel('Obere Tasten am Rad ändern die Hardware-DPI. Easy-Shift gilt für Seite und Radklick. Kürzel und Makros gehen ans aktive Fenster. Änderungen stoppen den Modus.')
        help_text.setWordWrap(True)
        box.addWidget(help_text)
        self.key = QKeySequenceEdit()
        if hasattr(self.key,'setMaximumSequenceLength'):
            self.key.setMaximumSequenceLength(1)
        self.pause = QSpinBox()
        self.pause.setRange(0, 5000)
        self.pause.setSuffix(' ms')
        self.pause.setValue(150)
        add = QPushButton('Hinzufügen')
        add.clicked.connect(self.add)
        remove = QPushButton('Entfernen')
        remove.clicked.connect(self.remove)
        row(macro,'Kürzel',self.key,'Pause',self.pause,add,remove)
        self.listing = QListWidget()
        self.listing.setFixedHeight(94)
        macro.addWidget(self.listing)
        up=QPushButton('↑ Nach oben')
        down=QPushButton('↓ Nach unten')
        edit=QPushButton('Schritt ersetzen')
        up.clicked.connect(lambda:self.move_step(-1))
        down.clicked.connect(lambda:self.move_step(1))
        edit.clicked.connect(self.replace_step)
        self.listing.itemDoubleClicked.connect(self.edit_step)
        row(macro,up,down,edit)
        self.trigger = Trigger('Hier Seitentasten oder Mausrad drücken • nur Simulation in Tide')
        self.trigger.setStyleSheet('background:#203748;padding:14px')
        self.trigger.run = self.trigger_action
        box.addWidget(self.trigger)
        play = QPushButton('Vorschau')
        play.clicked.connect(self.play)
        stop = QPushButton('Vorschau stoppen')
        stop.clicked.connect(self.stop)
        self.output = QLabel('Keine Tastenausgabe an andere Programme')
        self.output.setTextFormat(Qt.TextFormat.PlainText)
        row(macro,play,stop,self.output)
        self.accept=QPushButton('Belegung übernehmen')
        self.accept.setStyleSheet('background:#62e7ce;color:#102433;font-weight:bold')
        main.addWidget(self.accept)
        main.addWidget(heading('Kürzel und Makros gehen ans aktive Fenster. Änderungen werden im Profil gespeichert.','muted'))
        for menu in self.bindings:
            menu.activated.connect(lambda idx:self.expand.setChecked(True) if idx==3 else None)

    def rename(self, name):
        self.host.slots.setItemText(self.host.slot, name or f'Profil {self.host.slot+1}')
        self.host.save()

    def update_preview(self):
        h = self.host
        key = ['dpi','dpi2','dpi3','dpi4','dpi5','dpi6'][self.level.currentIndex()]
        self.level.setToolTip(f'{h.fields[key][0].value()} DPI')
        for i, field in enumerate(['dpi','dpi2','dpi3','dpi4','dpi5','dpi6']):
            text = f'{i+1} · {h.fields[field][0].value()} DPI'
            if self.level.itemText(i) != text:
                self.level.setItemText(i, text)
        if hasattr(h,'lighting'):
            self.light.setStyleSheet(f'background:{h.lighting.preview(0).name()};border-radius:8px')

    def cycle(self, delta=1):
        self.level.setCurrentIndex(next_slot(self.level.currentIndex(),delta,self.host.mask))

    def trigger_action(self, index):
        action = self.bindings[index].currentIndex()
        if action in (1, 2):
            self.cycle(1 if action == 1 else -1)
        elif action == 3:
            self.play()
        elif action == 4:
            self.host.slots.setCurrentIndex((self.host.slot+1) % 5)
        elif action >= 5:
            self.output.setText('Vorschau · '+PRESETS[action-5])
        else:
            self.output.setText('Keine Testaktion zugewiesen')

    def add(self):
        seq = self.key.keySequence()
        if seq.isEmpty() or len(self.steps) >= 32:
            self.output.setText('Kürzel erforderlich • maximal 32 Schritte')
            return
        try:
            chord(seq.toString())
        except ValueError as exc:
            self.output.setText(str(exc))
            return
        self.host.scaling.stop()
        self.steps.append([seq.toString(), self.pause.value()])
        self.key.clear()
        self.render()
        self.host.save()

    def move_step(self,delta):
        index=self.listing.currentRow()
        target=index+delta
        if index<0 or not 0<=target<len(self.steps):
            return
        self.host.scaling.stop()
        self.steps.insert(target,self.steps.pop(index))
        self.render()
        self.listing.setCurrentRow(target)
        self.host.save()

    def edit_step(self,item):
        from PySide6.QtGui import QKeySequence
        key,pause=self.steps[self.listing.row(item)]
        self.key.setKeySequence(QKeySequence(key))
        self.pause.setValue(pause)

    def replace_step(self):
        index=self.listing.currentRow()
        seq=self.key.keySequence()
        if index<0 or seq.isEmpty():
            self.output.setText('Schritt auswählen und Kürzel eingeben')
            return
        try:
            chord(seq.toString())
        except ValueError as exc:
            self.output.setText(str(exc))
            return
        self.host.scaling.stop()
        self.steps[index]=[seq.toString(),self.pause.value()]
        self.key.clear()
        self.render()
        self.listing.setCurrentRow(index)
        self.host.save()

    def remove(self):
        i = self.listing.currentRow()
        if i >= 0:
            self.host.scaling.stop()
            self.steps.pop(i)
            self.render()
            self.host.save()

    def render(self):
        self.stop()
        self.expand.setText(f'Makro bearbeiten  ·  {len(self.steps)} Schritte' if self.steps else 'Makro anlegen')
        self.listing.clear()
        for i, (key, ms) in enumerate(self.steps):
            self.listing.addItem(f'{i+1}    {key}    →    {ms} ms')
        self.update_preview()

    def stop(self):
        self.delay.stop()
        self.pending.clear()
        self.output.setText('Simulation bereit')

    def play(self):
        self.stop()
        self.pending = self.steps.copy()
        self.advance()

    def advance(self):
        if not self.pending:
            self.output.setText('Fertig' if self.steps else 'Noch keine Schritte')
            return
        key, ms = self.pending.pop(0)
        self.listing.setCurrentRow(len(self.steps)-len(self.pending)-1)
        self.output.setText(f'{key} → {ms} ms')
        self.delay.start(ms)
