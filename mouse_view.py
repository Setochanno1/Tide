"""Scalable schematic of the wired Kone II, with the three observed light areas."""
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import (QColor,QPainter,QPainterPath,QPen,QBrush,QLinearGradient,
                            QRadialGradient,QFont)
from PySide6.QtWidgets import QWidget

def gradient(x,y,X,Y,*colors):
    g=QLinearGradient(x,y,X,Y)
    for i,c in enumerate(colors):
        g.setColorAt(i/(len(colors)-1),QColor(c))
    return QBrush(g)

class MouseView(QWidget):
    selected=Signal(int)
    def __init__(self):
        super().__init__()
        self.setMinimumSize(265,325)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName('Kone II · Lichtzone auswählen')
        self.colors=['#65e4cc']*3
        self.zone=-1

    def scale(self):
        return min(self.width()/360,self.height()/412)

    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton:
            return
        pos=(event.position()-QPointF(self.width()/2,self.height()/2))/self.scale()
        x,y=pos.x(),pos.y()+206
        if abs(x)<25 and 58<y<150 or x>40 and 72<y<124:
            self.selected.emit(2)
        elif abs(x)>33 and 136<y<218:
            self.selected.emit(1)
        elif abs(x)>35 and 218<=y<308:
            self.selected.emit(0)
        else:
            self.selected.emit(-1)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width()/2,self.height()/2)
        p.scale(self.scale(),self.scale())
        p.translate(0,-206)
        none=Qt.PenStyle.NoPen
        def rounded(x,y,w,h,r,fill,edge=None):
            p.setPen(QPen(QColor(edge),1) if edge else none)
            p.setBrush(QColor(fill) if isinstance(fill,str) else fill)
            p.drawRoundedRect(QRectF(x,y,w,h),r,r)
        def line(x,y,X,Y,color,width=1):
            p.setPen(QPen(QColor(color),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(x,y),QPointF(X,Y))
        def glow(x,y,r,color,alpha):
            g=QRadialGradient(x,y,r)
            c=QColor(color)
            c.setAlpha(alpha)
            g.setColorAt(0,c)
            c.setAlpha(0)
            g.setColorAt(1,c)
            p.setPen(none)
            p.setBrush(g)
            p.drawEllipse(QPointF(x,y),r,r)
        back,front,wheel=self.colors
        glow(0,200,180,front,38)
        glow(0,292,130,back,40)
        glow(0,260,134,'#000000',240)
        rounded(-5,-5,10,57,4,'#080e15')
        rounded(-9,24,18,24,4,'#232e3c')
        shell=QPainterPath(QPointF(-5,39))
        shell.cubicTo(-78,33,-94,60,-91,142)
        shell.cubicTo(-89,198,-80,211,-107,264)
        shell.cubicTo(-129,307,-72,368,6,368)
        shell.cubicTo(88,367,110,320,99,235)
        shell.cubicTo(93,201,88,169,91,130)
        shell.cubicTo(97,51,70,37,-5,39)
        p.setPen(QPen(QColor('#536173'),1.3))
        p.setBrush(gradient(-106,180,99,170,'#171f2d','#354153','#202a37','#303a49','#111923'))
        p.drawPath(shell)
        p.save()
        p.setClipPath(shell)
        for side in (-1,1):
            p.save()
            p.scale(side,1)
            key=QPainterPath(QPointF(2,34))
            key.lineTo(3,170)
            key.lineTo(68,165)
            key.lineTo(95,124)
            key.lineTo(95,30)
            key.closeSubpath()
            p.setBrush(gradient(0,30,62,171,'#556172','#343e4f','#232c3a'))
            p.setPen(QPen(QColor('#0b111c'),2))
            p.drawPath(key)
            line(14,172,64,168,'#455263')
            for n in range(8):
                line(85,189+6*n,97,195+6*n,'#121b27',2)
            p.restore()
        p.restore()
        rounded(-98,159,9,38,4,'#222b39','#556277')
        rounded(-99,201,10,30,4,'#17202b','#465365')
        rounded(-18,60,36,136,16,'#0a111a','#4d5967')
        glow(0,99,50,wheel,85)
        rounded(-13,70,26,54,10,wheel)
        rounded(-9,70,18,54,7,gradient(-9,85,9,85,'#0b111b','#465064','#101827'))
        for y in range(76,122,5):
            line(-7,y,7,y,'#111a28',2)
        for y in (133,162):
            rounded(-11,y,22,25,6,gradient(-10,y,10,y+20,'#445166','#1b2432'),'#0b111a')
            line(-4,y+12,4,y+12,'#8a98ab')
        line(0,141,0,149,'#8a98ab')
        for side in (-1,1):
            p.save()
            p.scale(side,1)
            strip=QPainterPath(QPointF(83,141))
            strip.cubicTo(62,171,56,222,70,282)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for width,alpha in ((26,22),(17,48),(10,240),(5,255)):
                c,d=QColor(front),QColor(back)
                c.setAlpha(alpha)
                d.setAlpha(alpha)
                p.setPen(QPen(gradient(0,161,0,266,c,d),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
                p.drawPath(strip)
            p.restore()
        for i in range(3):
            y=284+i*8
            line(-14+i*4,y,0,y+7,'#66768b',2)
            line(0,y+7,14-i*4,y,'#66768b',2)
        if hasattr(self,"overlay"):
            self.overlay(p)
            p.end()
            return
        for zone,name,x,y,lx,ly in [(2,'Mausrad',13,99,114,80),(1,'Vorne',-68,180,-121,164),(0,'Hinten',67,259,119,284)]:
            edge='#6af1d6' if self.zone==zone else '#8294ab'
            line(x,y,lx,ly,edge,1.3)
            rounded(x-4,y-4,8,8,4,'#121f2b',edge)
            rounded(lx-39,ly-14,78,28,12,'#11453f' if self.zone==zone else '#1b2939',edge)
            p.setFont(QFont('Sans Serif',10,QFont.Weight.DemiBold))
            p.setPen(QColor('#f2f7ff'))
            p.drawText(QRectF(lx-39,ly-14,78,28),Qt.AlignmentFlag.AlignCenter,name)
        p.end()
