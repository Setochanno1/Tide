from math import log
from stages import next_slot
from PySide6.QtWidgets import QSpinBox
from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QPainter,QColor,QPen
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLabel
from studio import STYLE


class Rail(QWidget):
    def __init__(self,h):
        super().__init__()
        self.h=h
        self.setMinimumSize(520,115)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.drag=None

    def x(self,v):
        return 34+(self.width()-68)*log(v/50)/log(520)

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h=self.h
        a=h.index
        mint=QColor('#62e7ce')
        muted=QColor('#475b70')
        p.setPen(QPen(muted,5))
        p.drawLine(34,49,self.width()-34,49)
        for v in [50,200,800,3200,12800,26000]:
            x=self.x(v)
            p.setPen(QColor('#a5bace'))
            p.drawLine(QPointF(x,73),QPointF(x,79))
            p.drawText(QRectF(x-34,83,68,24),Qt.AlignmentFlag.AlignCenter,str(v))
        for i in sorted(range(6),key=lambda j:j==a):
            x=self.x(h.values[i].value())
            p.setPen(QPen(mint if i==a else muted,2))
            p.setBrush(mint if i==a else QColor('#263749'))
            p.drawEllipse(QPointF(x,49),15,15)
            p.setPen(QColor('#0d2232' if i==a else '#ffffff' if h.mask>>i&1 else '#8194a7'))
            p.drawText(QRectF(x-15,34,30,30),Qt.AlignmentFlag.AlignCenter,str(i+1) if h.mask>>i&1 else '+')
        p.end()

    def move_to(self,x):
        v=50*520**max(0,min(1,(x-34)/(self.width()-68)))
        self.h.values[self.drag].setValue(max(50,round(v/50)*50))

    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton:return
        x=e.position().x()
        h=self.h
        distances=[abs(self.x(v.value())-x) for v in h.values]
        near=min(distances)<=16
        self.drag=distances.index(min(distances)) if near else next((i for i in range(6) if not h.mask>>i&1),h.index)
        h.select(self.drag)
        if not near:self.move_to(x)

    def mouseMoveEvent(self,e):
        if self.drag is not None:self.move_to(e.position().x())

    def mouseReleaseEvent(self,e):
        self.drag=None

class Deck(QWidget):
    def __init__(self,h):
        super().__init__()
        self.h=h
        self.setStyleSheet(STYLE)
        box=QVBoxLayout(self)
        self.title=QLabel()
        self.title.setObjectName('title')
        box.addWidget(self.title)
        box.addWidget(QLabel('Marker verschieben oder einen genauen Wert eingeben.'))
        self.values=[]
        self.dirty=False
        self.rail=Rail(self)
        box.addWidget(self.rail)
        row=QHBoxLayout()
        box.addLayout(row)
        self.cards=[]
        self.toggles=[]
        for i,k in enumerate(h.scaling.keys):
            col=QVBoxLayout()
            row.addLayout(col,1)
            b=QPushButton()
            b.setCheckable(True)
            b.clicked.connect(lambda _,j=i:self.select(j))
            col.addWidget(b)
            self.cards.append(b)
            w=QSpinBox()
            self.values.append(w)
            w.setRange(50,26000)
            w.setSuffix(' DPI')
            w.valueChanged.connect(self.changed)
            w.setKeyboardTracking(False)
            w.setSingleStep(50)
            col.addWidget(w)
            t=QPushButton()
            t.clicked.connect(lambda _,j=i:self.toggle(j))
            self.toggles.append(t)
            col.addWidget(t)
        box.addWidget(QLabel('DPI + / − folgen der Nummerierung. Ausgeschaltete Stufen werden übersprungen.'))
        box.addSpacing(15)
        self.use=QPushButton('Übernehmen')
        self.use.setStyleSheet('background:#62e7ce;color:#102433;font-weight:bold')
        self.use.clicked.connect(self.apply)
        self.cancel=QPushButton('Verwerfen')
        self.cancel.clicked.connect(self.reset)
        actions=QHBoxLayout()
        actions.addWidget(self.use)
        actions.addWidget(self.cancel)
        box.addLayout(actions)
        box.addWidget(h.scaling)

    def reset(self):
        h=self.h
        self.mask=h.mask
        self.index=h.panel.level.currentIndex()
        for v,k in zip(self.values,h.scaling.keys):
            with QSignalBlocker(v):
                v.setValue(h.fields[k][0].value())
        self.dirty=False
        self.render()

    def sync(self):
        for i in range(6):
            self.h.panel.level.model().item(i).setEnabled(bool(self.h.mask>>i&1))
        if not self.dirty:self.reset()

    def select(self,i):
        self.mask|=1<<i
        self.index=i
        self.changed()

    def toggle(self,i):
        if self.mask==1<<i:return
        self.mask^=1<<i
        if not self.mask>>self.index&1:self.index=next_slot(self.index,1,self.mask)
        self.changed()

    def changed(self):
        self.dirty=True
        self.render()

    def apply(self):
        h=self.h
        keep_bindings=h.scaling.running and h.scaling.remap.isChecked()
        if not h.scaling.release_worker():return
        h.scaling.remap.setChecked(keep_bindings)
        h.mask=self.mask
        for v,k in zip(self.values,h.scaling.keys):
            with QSignalBlocker(h.fields[k][0]):
                h.fields[k][0].setValue(v.value())
        with QSignalBlocker(h.panel.level):
            h.panel.level.setCurrentIndex(self.index)
        h.radios[self.index].setChecked(True)
        h.panel.update_preview()
        self.dirty=False
        h.save()
        h.scaling.start(0)

    def render(self):
        a=self.index
        self.cancel.setEnabled(self.dirty)
        self.title.setText(f'Stufe {a+1}   ·   {self.values[a].value()} DPI'+('   ·   Entwurf' if self.dirty else ''))
        for i,b in enumerate(self.cards):
            on=self.mask>>i&1
            b.setChecked(i==a)
            b.setText(('✓ ' if i==a else '')+f'Stufe {i+1}')
            self.toggles[i].setText('An' if on else 'Aus')
            self.toggles[i].setStyleSheet('color:#62e7ce' if on else 'color:#94a1b5')
            self.toggles[i].setEnabled(self.mask!=1<<i)
        self.rail.update()
