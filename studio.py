from PySide6.QtCore import Qt,QSignalBlocker
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget,QFrame,QLabel,QHBoxLayout,QVBoxLayout,QGridLayout,
    QPushButton,QSlider,QComboBox,QColorDialog,QMenu,QSizePolicy)
from mouse_view import MouseView
from presets import PRESETS
from models.kone_ii import RGB_ZONES

STYLE="""
QFrame#card {background:#162230;border:1px solid #293a4c;border-radius:20px}
QFrame#card QLabel, QFrame#card QWidget#view {background:transparent}
QPushButton, QComboBox {border-radius:9px;padding:7px 10px;font-size:14px}
QPushButton:checked {background:#14423f;color:#78f3d9;border:1px solid #51c7b1}
QPushButton:disabled {color:#738399;background:#182331}
QLabel#title {font-size:21px;font-weight:600;color:#f2f7ff}
QLabel#muted {font-size:13px;color:#a6bacf}
QSlider::groove:horizontal {height:6px;border-radius:3px;background:#344457}
QSlider::sub-page:horizontal {background:#58dec5;border-radius:3px}
QSlider::handle:horizontal {background:#e5fff9;border:2px solid #57dac3;width:13px;margin:-6px 0;border-radius:8px}
QMenu {padding:6px;background:#192637}
QMenu::item {padding:6px 18px}
QMenu::item:selected {background:#155048}
"""
def label(text,name):
    x=QLabel(text)
    x.setObjectName(name)
    return x

class Studio(QWidget):
    def __init__(self,p):
        super().__init__()
        self.p=p
        self.setStyleSheet(STYLE)
        self.index=-1
        root=QVBoxLayout(self)
        root.setContentsMargins(2,2,2,2)
        root.setSpacing(12)
        body=QHBoxLayout()
        body.setSpacing(18)
        root.addLayout(body,1)
        card=QFrame()
        card.setObjectName('card')
        body.addWidget(card,4)
        left=QVBoxLayout(card)
        left.setContentsMargins(10,16,10,16)
        title=label('Kone II','title')
        left.addWidget(title,0,Qt.AlignmentFlag.AlignCenter)
        self.mouse=MouseView()
        self.mouse.setObjectName('view')
        self.mouse.selected.connect(self.select)
        left.addWidget(self.mouse,1)
        left.addWidget(label('Vorschau · Zone anklicken','muted'),0,Qt.AlignmentFlag.AlignCenter)
        right=QVBoxLayout()
        right.setSpacing(11)
        body.addLayout(right,6)
        top=QHBoxLayout()
        self.heading=label('Lichtstile','title')
        top.addWidget(self.heading)
        top.addStretch()
        all_styles=QPushButton(f'Alle {len(PRESETS)}')
        menu=QMenu(all_styles)
        for name in PRESETS:
            menu.addAction(name,lambda checked=False,n=name:self.load(n))
        all_styles.setMenu(menu)
        top.addWidget(all_styles)
        right.addLayout(top)
        grid=QGridLayout()
        grid.setSpacing(8)
        self.tiles={}
        for i,(name,short) in enumerate([('Nordlicht','Nordlicht'),('Sonnenuntergang','Abendrot'),
                ('Regenbogen','Regenbogen'),('Feuer und Eis','Feuer & Eis'),('Atmen · Türkis','Atmen'),('Nachtlicht','Nachtlicht')]):
            b=QPushButton(short.replace('&','&&'))
            b.setAccessibleName(name)
            b.setToolTip(name+' · ganze Maus')
            b.setFixedHeight(58)
            b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda checked=False,n=name:self.load(n))
            colors=PRESETS[name][0]
            if isinstance(colors,str):
                colors=[colors,QColor(colors).darker(270).name()]
            stops=', '.join(f'stop:{j/(len(colors)-1):.3f} {c}' for j,c in enumerate(colors))
            b.setStyleSheet('QPushButton {text-align:left;color:white;font-size:14px;font-weight:bold;padding:21px 8px 3px;border:1px solid #425065;border-radius:11px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,'+
                ', '.join(f'stop:{j/(len(colors)-1):.3f} {QColor(c).darker(265).name()}' for j,c in enumerate(colors))+');} QPushButton:hover {border:1px solid white}')
            band=QFrame(b)
            band.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            band.setFixedHeight(12)
            band.setStyleSheet('border:none;border-radius:6px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,'+stops+');')
            inner=QVBoxLayout(b)
            inner.setContentsMargins(9,8,9,0)
            inner.addWidget(band)
            inner.addStretch()
            self.tiles[name]=b
            grid.addWidget(b,i//3,i%3)
        right.addLayout(grid)
        right.addSpacing(3)
        zones=QHBoxLayout()
        self.zones=[]
        for i,name in enumerate(('Alle',*RGB_ZONES)):
            b=QPushButton(name)
            b.setCheckable(True)
            b.clicked.connect(lambda checked=False,k=i-1:self.select(k))
            self.zones.append(b)
            zones.addWidget(b,1)
        right.addLayout(zones)
        self.fx=QComboBox()
        self.fx.addItems(['Statisch','Atmen','Aus','Farbwechsel','Welle'])
        self.fx.setPlaceholderText('Verschiedene Effekte')
        self.fx.activated.connect(lambda value:self.change('effect',value))
        self.color=QPushButton('Farbe wählen')
        self.color.clicked.connect(self.pick)
        row=QHBoxLayout()
        row.addWidget(self.fx,1)
        row.addWidget(self.color,1)
        right.addLayout(row)
        self.palette=QWidget()
        strip=QHBoxLayout(self.palette)
        strip.setContentsMargins(0,0,0,0)
        self.palette_buttons=[]
        for i,b in enumerate(p.palette):
            x=QPushButton()
            x.setAccessibleName(f'Verlaufsfarbe {i+1}')
            x.setFixedHeight(26)
            x.clicked.connect(b.click)
            strip.addWidget(x,1)
            self.palette_buttons.append(x)
        right.addWidget(self.palette)
        self.adjust=[]
        for key,text,lo,hi in [('level','Helligkeit',0,100),('speed','Tempo',10,400)]:
            group=QWidget()
            row=QHBoxLayout(group)
            row.setContentsMargins(0,0,0,0)
            caption=QLabel(text)
            caption.setMinimumWidth(84)
            row.addWidget(caption)
            slider=QSlider(Qt.Orientation.Horizontal)
            slider.setAccessibleName(text)
            slider.setRange(lo,hi)
            slider.valueChanged.connect(lambda value,k=key:self.change(k,value))
            slider.sliderReleased.connect(lambda k=key,s=slider:self.change(k,s.value()))
            row.addWidget(slider,1)
            value=label('','muted')
            value.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
            value.setMinimumWidth(57)
            row.addWidget(value)
            right.addWidget(group)
            self.adjust.append((group,slider,value))
        right.addStretch()
        right.addWidget(p.live)
        foot=QHBoxLayout()
        self.undo=QPushButton('Vorlage rückgängig')
        self.undo.clicked.connect(self.restore)
        self.saved=None
        self.undo.hide()
        foot.addWidget(self.undo)
        foot.addStretch()
        foot.addWidget(p.toggle_tools)
        root.addLayout(foot)
        root.addWidget(p.tools)

    def select(self,index):
        self.index=index
        self.sync()

    def load(self,name):
        self.saved=(self.p.host.slot,self.p.snapshot())
        self.undo.show()
        self.index=-1
        self.p.presets.setCurrentText(name)
        self.p.apply_preset()

    def restore(self):
        if self.saved and self.saved[0]==self.p.host.slot:
            palette,zones=self.saved[1]
            for b,c in zip(self.p.palette,palette):
                self.p.host.paint_color(b,QColor(c))
            for i,(fx,speed,level,color) in enumerate(zones):
                for key,val in zip(('effect','speed','level','color'),(fx,speed,level,color)):
                    self.set_one(i,key,val)
            self.saved=None
            self.undo.hide()
            self.p.host.save()

    def set_one(self,i,key,val):
        p=self.p
        if key=='color':
            p.host.paint_color(p.host.fields[p.color_keys[i]][0],QColor(val))
            return
        w={'speed':p.speeds[i],'level':p.host.fields[p.level_keys[i]][0],
           'effect':p.effects[i] if i else p.host.panel.effect}[key]
        with QSignalBlocker(w):
            if key=='effect':
                w.setCurrentIndex(val)
            else:
                w.setValue(val)

    def targets(self):
        return list(range(3)) if self.index<0 else [self.index]

    def change(self,key,val):
        for i in self.targets():
            self.set_one(i,key,val)
            if key=='color' and self.p.effects[i].currentIndex()!=1:
                self.set_one(i,'effect',0)
        self.p.host.save()

    def pick(self):
        color=QColorDialog.getColor(QColor(self.p.cards[self.targets()[0]].text()),self,'Farbe wählen')
        if color.isValid():
            self.change('color',color.name())

    def sync(self):
        p=self.p
        if self.saved and self.saved[0]!=p.host.slot:
            self.saved=None
            self.undo.hide()
        for i,b in enumerate(self.zones):
            b.setChecked(i-1==self.index)
        self.mouse.zone=self.index
        self.mouse.update()
        palette,zones=p.snapshot()
        selected=[zones[i] for i in self.targets()]
        effects={z[0] for z in selected}
        self.fx.setCurrentIndex(selected[0][0] if len(effects)==1 else -1)
        dynamic=bool(effects & {1,3,4})
        multi=bool(effects & {3,4})
        self.palette.setVisible(multi)
        self.color.setVisible(not multi or len(effects)>1)
        for b,c in zip(self.palette_buttons,palette):
            b.setStyleSheet(f'background:{c};border-radius:7px;border:1px solid #53677e')
            b.setToolTip('Gemeinsame Verlaufsfarbe ändern · '+c)
        c=QColor(selected[0][3])
        mixed=len({z[3] for z in selected})>1
        self.color.setText('Farbe wählen' if not mixed else 'Gleiche Farbe')
        ink='#101926' if c.green()>154 or c.lightness()>155 else 'white'
        self.color.setStyleSheet('' if mixed else f'background:{c.name()};color:{ink};font-weight:bold')
        for (box,slider,out),idx in zip(self.adjust,(2,1)):
            values=[z[idx] for z in selected if idx==2 or z[0] in (1,3,4)]
            box.setVisible(dynamic if idx==1 else effects!={2})
            if values:
                with QSignalBlocker(slider):
                    slider.setValue(values[0])
                out.setText(f'{values[0]} %' if len(set(values))==1 else 'Mix')
