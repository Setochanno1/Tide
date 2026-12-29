"""Optional KDE notification-area controls. Closing still quits."""
from PySide6.QtWidgets import QSystemTrayIcon,QMenu,QPushButton,QStyle
from PySide6.QtGui import QIcon

def install(w,top):
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return
    icon=QIcon.fromTheme('input-mouse',w.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
    w.setWindowIcon(icon)
    w.tray=QSystemTrayIcon(icon,w)
    menu=QMenu(w)
    def show():
        w.showNormal()
        w.raise_()
        w.activateWindow()
    menu.addAction('Tide öffnen',show)
    profiles=menu.addMenu('Profil wechseln · stoppt Tastenbelegung und Software-DPI')
    def populate():
        profiles.clear()
        for i in range(w.slots.count()):
            a=profiles.addAction(w.slots.itemText(i).replace('&','&&'))
            a.setCheckable(True)
            a.setChecked(w.slot==i)
            a.triggered.connect(lambda checked=False,index=i:w.slots.setCurrentIndex(index))
    profiles.aboutToShow.connect(populate)
    menu.addAction('Gerätebeleuchtung wiederherstellen',w.lighting.live.stop)
    menu.addAction('Belegungen und Software-DPI stoppen',lambda:w.scaling.stop(reason='Gestoppt'))
    menu.addSeparator()
    menu.addAction('Tide beenden',w.close)
    w.tray.setContextMenu(menu)
    w.tray.setToolTip('Tide · Kone II')
    w.tray.activated.connect(lambda why:show() if why==QSystemTrayIcon.ActivationReason.Trigger else None)
    w.tray.show()
    hide=QPushButton('In den Tray')
    hide.clicked.connect(w.hide)
    top.addWidget(hide)
