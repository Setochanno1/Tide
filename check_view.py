from contextlib import ExitStack,closing
from math import atan2,pi
from time import monotonic
from PySide6.QtWidgets import QWidget,QHBoxLayout,QVBoxLayout,QLabel,QPushButton
from PySide6.QtCore import QTimer,Qt,QRectF
from PySide6.QtGui import QColor,QPen
from mouse_view import MouseView
from devices import mouse_node
from thumb import open_thumb
from studio import STYLE,label

POINTS={272:(-48,108,'Links'),273:(48,108,'Rechts'),274:(0,98,'Rad'),
        275:(-98,222,'Zurück'),276:(-98,183,'Vor'),18:(-100,272,'Daumen'),
        1:(0,146,'+'),-1:(0,175,'−')}

class Check(QWidget):
    def __init__(self,h):
        super().__init__()
        self.h=h
        self.setStyleSheet(STYLE)
        row=QHBoxLayout(self)
        self.mouse=MouseView()
        self.mouse.overlay=self.draw
        self.mouse.setCursor(Qt.CursorShape.ArrowCursor)
        self.mouse.setAccessibleName('Gedrückte Tasten der Kone II')
        self.mouse.colors=['#37516b']*3
        row.addWidget(self.mouse,1)
        col=QVBoxLayout()
        row.addLayout(col,1)
        col.addStretch()
        self.note=label('Kone II','title')
        self.note.setWordWrap(True)
        col.addWidget(self.note)
        self.arrow=QLabel()
        self.arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.arrow.setStyleSheet('font-size:76px;color:#62e7ce;background:#182636;border-radius:20px')
        self.arrow.setFixedHeight(135)
        col.addWidget(self.arrow)
        self.result=QLabel()
        self.result.setWordWrap(True)
        col.addWidget(self.result)
        self.status=label('','muted')
        self.status.setWordWrap(True)
        col.addWidget(self.status)
        b=QPushButton('Neu starten')
        b.clicked.connect(self.begin)
        col.addWidget(b)
        col.addStretch()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.stack=ExitStack()
        self.down=set()
        self.flash={}
        self.seen=set()

    def draw(self,p):
        for k,(x,y,name) in POINTS.items():
            active=k in self.down or self.flash.get(k,0)>monotonic()
            width=max(26,p.fontMetrics().horizontalAdvance(name)+12)
            rect=QRectF(x-width/2,y-12,width,24)
            hue='#62e7ce' if active else '#328377' if k in self.seen else '#394d66'
            p.setBrush(QColor(hue))
            p.setPen(QPen(QColor('#82dccf' if active else '#7892ac'),1))
            p.drawRoundedRect(rect,8,8)
            p.setPen(QColor('#101824' if active else '#ffffff'))
            p.drawText(rect,Qt.AlignmentFlag.AlignCenter,name)

    def hideEvent(self,e):
        self.timer.stop()
        self.stack.close()

    def showEvent(self,e):
        self.begin()

    def begin(self):
        self.timer.stop()
        self.stack.close()
        self.down.clear()
        self.flash.clear()
        self.seen.clear()
        self.mouse.update()
        self.arrow.setText('·')
        self.note.setText('Kone II')
        self.result.setText('Maus bewegen, klicken oder scrollen')
        self.last=0
        self.stage=self.h.stage
        self.sources=[]
        path=mouse_node()
        if not path:
            self.status.setText('Keine Kone II mit Kabel gefunden.')
            return
        try:
            from evdev import InputDevice
            d=self.stack.enter_context(closing(InputDevice(str(path))))
            if (d.info.vendor,d.info.product)!=(0x10f5,0x5008):raise ValueError()
            self.sources=[d]
            self.status.setText('Live · Türkis zeigt den Tastendruck, Grün die erkannten Tasten.')
            try:self.sources.append(open_thumb(self.stack,d,InputDevice))
            except (ValueError,OSError,StopIteration):
                self.status.setText('Live · Daumentaste nicht verfügbar')
            self.timer.start(20)
        except (ImportError,OSError,ValueError):
            self.stack.close()
            self.status.setText('Lesen fehlgeschlagen. Prüfe python-evdev und die Zugriffsrechte.')

    def hit(self,k):
        self.flash[k]=monotonic()+.2
        self.seen.add(k)
        self.note.setText('Kone II   ·   '+POINTS[k][2])
        self.result.setText('Erkannt   ·   '+'  ·  '.join(v[2] for key,v in POINTS.items() if key in self.seen))

    def poll(self):
        x=y=0
        try:
            for n,d in enumerate(self.sources):
                try:
                    for e in d.read():
                        k=e.code
                        if e.type==1 and (k==18 if n else 272<=k<=276):
                            if e.value==1:
                                self.down.add(k)
                                self.hit(k)
                            elif not e.value:self.down.discard(k)
                        elif not n and e.type==2:
                            if k==0:x+=e.value
                            if k==1:y+=e.value
                            if k in (8,11) and e.value:
                                self.flash[274]=monotonic()+.2
                                self.note.setText('Scrollen   '+('↑' if e.value>0 else '↓'))
                except BlockingIOError:pass
        except OSError:
            self.stack.close()
            self.timer.stop()
            self.down.clear()
            self.flash.clear()
            self.mouse.update()
            self.arrow.setText('·')
            self.status.setText('Verbindung getrennt')
            return
        if x or y:
            self.arrow.setText('→↘↓↙←↖↑↗'[round(4*atan2(y,x)/pi)%8])
            self.last=monotonic()
        elif monotonic()-self.last>.35:self.arrow.setText('·')
        if self.h.stage!=self.stage:
            if self.h.stage and self.stage:
                self.hit(1 if self.h.stage>self.stage else -1)
                self.note.setText(f'Hardwarestufe {self.h.stage}')
            self.stage=self.h.stage
        self.mouse.update()
