"""German ISO keyboard. Only focused Qt events, no system input device."""
from PySide6.QtCore import Qt,QEvent,QRectF
from PySide6.QtWidgets import QWidget,QApplication
from PySide6.QtGui import QPainter,QColor,QPen,QFont

def layout():
    keys={}
    def row(y,x,numbers,names,widths=None):
        for code,name in zip(numbers,names.split(),strict=True):
            w=(widths or {}).get(code,1)
            keys[code]=(x,y,w,2 if code in (28,78,96) else 1,name)
            x+=w
    row(0,0,[1],'Esc')
    for i in range(3):
        row(0,2+4.5*i,([*range(59,69),87,88])[4*i:4*i+4],' '.join(f'F{4*i+j}' for j in range(1,5)))
    row(0,15.4,[99,70,119],'Druck Roll Pause')
    row(1.35,0,[41,*range(2,15)],'^ 1 2 3 4 5 6 7 8 9 0 ß ´ ⌫',{14:2})
    row(2.35,0,[*range(15,28),28],'Tab Q W E R T Z U I O P Ü + ↵',{15:1.75,28:1.25})
    row(3.35,0,[58,*range(30,41),43],'Caps A S D F G H J K L Ö Ä #',{58:1.75})
    row(4.35,0,[42,86,*range(44,55)],'Shift < Y X C V B N M , . - Shift',{42:1.25,54:2.75})
    row(5.35,0,[29,125,56,57,100,126,127,97],'Strg Meta Alt Leertaste AltGr Meta Menü Strg',{k:6.25 if k==57 else 1.25 for k in [29,125,56,57,100,126,127,97]})
    row(1.35,15.4,[110,102,104],'Einfg Pos1 Bild↑')
    row(2.35,15.4,[111,107,109],'Entf Ende Bild↓')
    row(4.35,16.4,[103],'↑')
    row(5.35,15.4,[105,108,106],'← ↓ →')
    row(1.35,18.8,[69,98,55,74],'Num / * −')
    row(2.35,18.8,[71,72,73,78],'7 8 9 +')
    row(3.35,18.8,[75,76,77],'4 5 6')
    row(4.35,18.8,[79,80,81,96],'1 2 3 ↵')
    row(5.35,18.8,[82,83],'0 ,',{82:2})
    return keys

KEYS=layout()

class Board(QWidget):
    def __init__(self):
        super().__init__()
        self.down=set()
        self.seen=set()
        self.tint=None
        self.setMinimumSize(680,218)
        self.setAccessibleName('Vulcan II Max · deutsche ISO-Tastatur')

    def reset(self):
        self.down.clear()
        self.seen.clear()
        self.update()

    def feed(self,event):
        if event.isAutoRepeat():return
        code=event.nativeScanCode()
        if code and QApplication.platformName() in ('wayland','xcb','wayland-egl'):
            code-=8
        if not code:
            code=next((k for k,v in KEYS.items() if len(v[-1])==1 and ord(v[-1])==event.key()),0)
        if code not in KEYS:return
        if event.type()==QEvent.Type.KeyPress:
            self.down.add(code)
            self.seen.add(code)
        else:self.down.discard(code)
        self.update()

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        u=min((self.width()-24)/22.8,(self.height()-28)/6.35)
        p.translate((self.width()-22.8*u)/2,(self.height()-6.35*u)/2)
        p.setBrush(QColor('#0a1019'))
        p.setPen(QColor('#30465c'))
        p.drawRoundedRect(QRectF(-10,-11,22.8*u+20,6.35*u+22),14,14)
        for k,(x,y,w,h,name) in KEYS.items():
            r=QRectF(x*u+2,y*u+2,w*u-4,h*u-4)
            held=k in self.down
            border=self.tint or QColor('#65e4cc' if k in self.seen else '#354b64')
            p.setPen(QPen(border,1.3))
            p.setBrush(QColor('#65e4cc' if held else '#174843' if k in self.seen else '#1c293a'))
            p.drawRoundedRect(r,5,5)
            f=QFont('Sans Serif')
            f.setPixelSize(int(min(u*.36,(r.width()-3)/(.67*len(name)))))
            p.setFont(f)
            p.setPen(self.tint or QColor('#0b2228' if held else '#e4effa'))
            p.drawText(r,Qt.AlignmentFlag.AlignCenter,name)
        p.end()
