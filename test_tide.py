import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
temp = tempfile.TemporaryDirectory()
os.environ.update(QT_QPA_PLATFORM='offscreen',XDG_CONFIG_HOME=temp.name)
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
import tide
import devices

app = tide.create()

class Tests(unittest.TestCase):
    def setUp(self):
        self.w = tide.Tide()
        self.w.show()
        app.processEvents()

    def tearDown(self):
        self.w.close()

    def test_inventory(self):
        root = Path(temp.name)
        for i,pid in enumerate(['5008','501C','225E']):
            dev = root/f'hidraw{i}'/'device'
            dev.mkdir(parents=True,exist_ok=True)
            (dev/'uevent').write_text('HID_ID=0003:000010F5:0000'+pid)
            (dev/'report_descriptor').write_bytes(b'abc')
        self.assertEqual(devices.inventory(root),{'10f5:5008':{'hidraw0':'61 62 63'},'10f5:501c':{'hidraw1':'61 62 63'}})

    def test_profiles(self):
        w = self.w
        w.fields['dpi'][0].setValue(1600)
        w.slots.setCurrentIndex(1)
        w.fields['dpi'][0].setValue(400)
        other = tide.Tide()
        self.assertEqual(other.fields['dpi'][0].value(),1600)
        other.close()

    def test_pad(self):
        self.w.nav[1].click()
        pad = self.w.pad
        QTest.mouseClick(pad,Qt.MouseButton.LeftButton)
        self.assertEqual(pad.count,1)
        QTest.keyClick(pad,Qt.Key.Key_A)
        self.assertIn('Gehalten',pad.text())

    def test_dpi(self):
        r,w = os.pipe()
        os.set_blocking(r,False)
        with patch('tide.mouse_node',return_value=Path('/dev/input/event11')),patch('tide.os.open',return_value=r):
            self.w.toggle()
        os.write(w,devices.EVENT.pack(0,0,2,0,-3150)+devices.EVENT.pack(0,0,1,1,1))
        app.processEvents()
        self.w.finish()
        os.close(w)
        self.assertIn('800 DPI',self.w.result.text())

    @patch('devices.mouse_node',return_value=Path('/dev/input/event11'))
    @patch('devices.subprocess.run')
    def test_kwin(self,run,node):
        def reply(*args,**kwargs):
            return devices.subprocess.CompletedProcess([],0,next(outputs))
        run.side_effect = reply
        outputs = iter(['u 4341','u 20488','','d 0.3'])
        self.assertEqual(devices.kwin_speed(.3),.3)
        outputs = iter(['u 1'])
        with self.assertRaises(RuntimeError):
            devices.kwin_speed(.1)
        self.assertEqual(run.call_count,5)

    @patch('tide.kwin_speed', return_value=0.25)
    def test_read_only_button(self, speed):
        buttons = self.w.findChildren(tide.QPushButton)
        next(b for b in buttons if b.text() == 'KDE lesen').click()
        speed.assert_called_once_with(None)

    def test_registry(self):
        from models import registry, KONE, Model
        with self.assertRaises(ValueError):
            registry(KONE, KONE)
        other = Model('Demo', 0xabcd, KONE.product, 'Test')
        with tempfile.TemporaryDirectory() as folder, patch.dict(
                devices.MODELS, registry(KONE, other), clear=True):
            root = Path(folder)
            for i, bus in enumerate(['0003', '0005']):
                dev = root/f'hidraw{i}'/'device'
                dev.mkdir(parents=True)
                (dev/'uevent').write_text(f'HID_ID={bus}:0000ABCD:00005008')
            self.assertEqual(devices.inventory(root), {
                '10f5:5008': {}, 'abcd:5008': {'hidraw0': None}})

    def test_export(self):
        path = Path(temp.name)/'report.json'
        with patch('tide.QFileDialog.getSaveFileName', return_value=(str(path), '')):
            self.w.export()
        self.assertEqual(set(tide.json.loads(path.read_text())), set(devices.MODELS))

    def test_kone_editor(self):
        from PySide6.QtGui import QKeySequence
        w = self.w
        p = w.panel
        w.slots.setCurrentIndex(3)
        p.rename('Spiel')
        p.key.setKeySequence(QKeySequence('Ctrl+A'))
        p.add()
        p.effect.setCurrentIndex(1)
        p.bindings[0].setCurrentIndex(2)
        p.trigger_action(0)
        self.assertEqual(p.level.currentIndex(),5)
        p.play()
        self.assertTrue(p.delay.isActive())
        w.slots.setCurrentIndex(4)
        self.assertFalse(p.delay.isActive())
        self.assertEqual(p.steps,[])
        other = tide.Tide()
        other.slots.setCurrentIndex(3)
        self.assertEqual(other.panel.steps,[['Ctrl+A',150]])
        self.assertEqual(other.panel.effect.currentIndex(),1)
        self.assertEqual(other.panel.level.currentIndex(),5)
        self.assertEqual(other.panel.name.text(),'Spiel')
        other.close()

    @patch('tide.kwin_speed',side_effect=[-.2,.35,-.2])
    def test_speed_restore(self,speed):
        w = self.w
        w.speed.setValue(35)
        w.slots.setCurrentIndex(2)
        w.slots.setCurrentIndex(0)
        speed.assert_not_called()
        w.apply_speed()
        w.undo.click()
        self.assertEqual([c.args for c in speed.call_args_list],[(None,),(.35,),(-.2,)])
        self.assertFalse(w.undo.isEnabled())

    def test_status(self):
        import kone_status
        r,w = os.pipe()
        os.set_blocking(r,False)
        with patch('kone_status.open_status',return_value=r):
            self.w.listen.click()
        for packet in ('0100b00200000000','0300b00200000000','0300b00100000000'):
            os.write(w,bytes.fromhex(packet))
            app.processEvents()
        self.assertEqual(self.w.history,['02','01'])
        os.close(w)
        app.processEvents()
        self.assertIsNone(self.w.status_fd)
        self.assertIsNone(kone_status.status_code(b'\x03'))

    def test_live_sequence(self):
        w = self.w
        r,writer = os.pipe()
        os.set_blocking(r, False)
        info = {'10f5:5008':{'hidraw1':None},'10f5:501c':{}}
        with patch('tide.inventory',return_value=info), patch('kone_status.open_status',return_value=r):
            w.refresh()
            self.assertIsNone(w.stage)
            original = w.panel.level.currentIndex()
            for code in (2,3,4,3,2,1,2,1,99):
                os.write(writer,bytes([3,0,176,code,0,0,0,0]))
                app.processEvents()
                self.assertEqual(w.stage,code if code<=4 else None)
                self.assertEqual(w.panel.level.currentIndex(),original)
            w.listen.click()
            self.assertIsNone(w.status_fd)
            self.assertFalse(w.live_enabled)
        os.close(writer)

    def test_feature(self):
        import kone_profile
        data = bytearray(69)
        data[:2] = bytes([6,69])
        data[7:9] = bytes([62,1])
        for index in (0,1,0):
            data[6] = index
            data[-2:] = sum(data[:-2]).to_bytes(2,'little')
            stage,rows = kone_profile.decode(data)
            self.assertEqual(stage,index+1)
            self.assertEqual(rows[0][0],318)
        data[20] ^= 1
        with self.assertRaises(ValueError):
            kone_profile.decode(data)
        with self.assertRaises(ValueError):
            kone_profile.decode(data[:20])

    def test_auto_read(self):
        w = self.w
        r,writer = os.pipe()
        with patch('kone_status.open_status',return_value=r), patch.object(w.reader,'start') as start:
            w.start_status()
            start.assert_called_once()
            answer = b'{"stage":4,"tables":[[35],[35]]}'
            with patch.object(w.reader,'readAllStandardOutput',return_value=answer):
                w.profile_done(0,None)
                self.assertEqual(w.stage,4)
                w.profile_start()
                os.write(writer,bytes.fromhex('0300b00300000000'))
                w.read_status()
                w.profile_done(0,None)
                self.assertEqual(w.stage,3)
            w.stop_status()
            self.assertIsNone(w.stage)
        os.close(writer)

    def test_local_estimates(self):
        from calibration import estimates, stage_label
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'sample.json'
            tables = [[1,2,3,4,5]]*2
            self.assertEqual(estimates(tables,p),())
            p.write_text(tide.json.dumps(dict(tables=tables,measured_dpi=[100,200,300,400])))
            self.assertIn('300 DPI',stage_label(3,estimates(tables,p)))
            self.assertEqual(estimates([tables[0],[1,2,3,4,6]],p),())
            p.write_text('broken')
            self.assertEqual(estimates(tables,p),())

    def test_six_levels(self):
        w = self.w
        w.radios[5].click()
        w.fields['dpi6'][0].setValue(1234)
        w.slots.setCurrentIndex(1)
        w.slots.setCurrentIndex(0)
        self.assertTrue(w.radios[5].isChecked())
        self.assertEqual(w.fields['dpi6'][0].value(),1234)
        w.panel.cycle()
        self.assertTrue(w.radios[0].isChecked())
        w.stage,w.estimates,w.status_fd = 1,(1532,5343,8865,15155),999
        try:
            self.assertEqual(w.scaling.selection()[2][5],1234)
            with patch('dpi_panel.os.access',return_value=False):
                w.scaling.start(15)
                self.assertIn('uinput',w.scaling.note.text())
        finally:
            w.status_fd=None

    def test_scale(self):
        from software_dpi import Scale
        for base,target in [(1532,800),(15155,50),(1532,26000)]:
            s = Scale(base,target)
            self.assertEqual(sum(s.move(0,1) for _ in range(base)),target)
            self.assertEqual(sum(s.move(1,-1) for _ in range(base)),-target)

    def test_virtual_mouse(self):
        import software_dpi as sw
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock,call
        dev,ui=MagicMock(),MagicMock()
        dev.fd=7
        dev.info=NS(bustype=3,vendor=0x10f5,product=0x5008)
        dev.capabilities.return_value={1:list(range(272,277)),2:[0,1,6,8,11,12]}
        dev.active_keys.return_value=[]
        dev.read_one.return_value=None
        dev.read.return_value=[NS(type=t,code=c,value=v) for t,c,v in
            [(2,0,10),(1,272,1),(2,8,1),(1,272,0),(0,0,0)]]
        fake=NS(InputDevice=lambda path:dev,UInput=lambda *a,**kw:ui)
        with patch.dict('sys.modules',{'evdev':fake}),patch('software_dpi.mouse_node',return_value='mouse'),patch('software_dpi.time.sleep'),patch('software_dpi.select.select',side_effect=[([0,7],[],[]),([0],[],[])]),patch('software_dpi.os.read',side_effect=[b'6',b'x']):
            sw.run(1000,15,0,800,400,1600,3200,6400,2000)
        self.assertEqual(ui.write.call_args_list,[call(2,0,20),call(1,272,1),call(2,8,1),call(1,272,0)])
        dev.ungrab.assert_called_once()
        ui.close.assert_called_once()

    def test_hardware_rebase(self):
        import software_dpi as sw
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock,call
        dev,ui=MagicMock(),MagicMock()
        dev.fd=7
        dev.info=NS(bustype=3,vendor=0x10f5,product=0x5008)
        dev.capabilities.return_value={1:list(range(272,277)),2:[0,1,6,8,11,12]}
        dev.active_keys.return_value=[]
        dev.read_one.return_value=None
        dev.read.return_value=[NS(type=t,code=c,value=v) for t,c,v in
            [(2,0,10),(1,272,1),(2,8,1),(1,272,0),(0,0,0)]]
        fake=NS(InputDevice=lambda path:dev,UInput=lambda *a,**kw:ui)
        with patch.dict('sys.modules',{'evdev':fake}),patch('software_dpi.mouse_node',return_value='mouse'),patch('software_dpi.time.sleep'),patch('software_dpi.select.select',side_effect=[([0,7],[],[]),([0],[],[])]),patch('software_dpi.os.read',side_effect=[b'6'+bytes([129]),b'x']):
            sw.run(1000,15,0,800,400,1600,3200,6400,2000,bases=(1000,4000))
        self.assertEqual(ui.write.call_args_list,[call(2,0,5),call(1,272,1),call(2,8,1),call(1,272,0)])
        dev.ungrab.assert_called_once()
        ui.close.assert_called_once()

    def test_hardware_live(self):
        panel = self.w.scaling
        panel.current = (1,1000,(800,)*6)
        panel.config = '{}'
        panel.bases = (1000,4000,8000,16000)
        panel.timer.start(500)
        with patch.object(panel.worker,'write',return_value=1) as send, patch.object(panel,'stop') as stop:
            panel.hardware_changed(2)
            panel.hardware_changed(2)
            send.assert_called_once_with(bytes([129]))
            self.assertEqual(panel.current[:2],(2,4000))
            stop.assert_not_called()
            panel.hardware_changed(None)
            stop.assert_called_once()
        panel.timer.stop()

    def test_actions(self):
        from actions import compile_actions, Playback, chord
        from unittest.mock import Mock, call
        with self.assertRaises(ValueError):
            chord('Ctrl+A, Ctrl+B')
        with self.assertRaises(ValueError):
            compile_actions([3,0,0],[])
        self.assertEqual(chord('Ctrl+Z'),[29,21])
        player = Playback(compile_actions([1,2,3],[['Ctrl+A',150],['B',0]]))
        ui, notify = Mock(),Mock()
        self.assertFalse(player.button(272,1,1,notify))
        for code in (275,276,274):
            for value in (1,2,0):
                self.assertTrue(player.button(code,value,1,notify))
        self.assertEqual(notify.call_args_list,[call('next'),call('prev')])
        player.tick(1,ui)
        player.button(274,0,1.1,notify)
        player.tick(1.1,ui)
        self.assertEqual(ui.write.call_args_list,[call(1,29,1),call(1,30,1),call(1,30,0),call(1,29,0)])
        player.tick(1.2,ui)
        self.assertEqual(ui.write.call_count,6)
        self.assertFalse(player.pending)

    def test_remap_stop(self):
        import software_dpi as sw
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock
        from actions import compile_actions
        dev,ui,kbd=MagicMock(),MagicMock(),MagicMock()
        dev.fd=7
        dev.info=NS(bustype=3,vendor=0x10f5,product=0x5008)
        dev.capabilities.return_value={1:list(range(272,277)),2:[0,1,6,8,11,12]}
        dev.active_keys.return_value=[]
        dev.read_one.return_value=None
        dev.read.return_value=[NS(type=1,code=274,value=v) for v in (1,0)]
        fake=NS(InputDevice=lambda path:dev,UInput=MagicMock(side_effect=[ui,kbd]))
        cfg=compile_actions([0,0,3],[['A',150],['B',0]])
        with patch.dict('sys.modules',{'evdev':fake}),patch('software_dpi.mouse_node',return_value='mouse'),patch('software_dpi.time.sleep'),patch('software_dpi.select.select',side_effect=[([7],[],[]),([0],[],[])]),patch('software_dpi.os.read',return_value=b'x'):
            sw.run(1000,15,0,800,400,1600,3200,6400,2000,actions=cfg)
        ui.write.assert_not_called()
        self.assertEqual(kbd.write.call_count,2)
        kbd.close.assert_called_once()
        dev.ungrab.assert_called_once()

    def test_remap_activation(self):
        w = self.w
        self.assertFalse(w.scaling.remap.isChecked())
        w.panel.bindings[0].setCurrentIndex(5)
        w.scaling.remap.setChecked(True)
        w.slots.setCurrentIndex(3)
        w.slots.setCurrentIndex(0)
        self.assertFalse(w.scaling.remap.isChecked())
        self.assertEqual(w.panel.bindings[0].currentText(),'Ctrl+C')

    def test_thumb_switch_worker(self):
        import software_dpi as sw
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock,call
        dev,ui=MagicMock(),MagicMock()
        dev.fd=7
        dev.info=NS(bustype=3,vendor=0x10f5,product=0x5008)
        dev.capabilities.return_value={1:list(range(272,277)),2:[0,1,6,8,11,12]}
        dev.active_keys.return_value=[]
        dev.read_one.return_value=None
        dev.read.return_value=[NS(type=t,code=c,value=v) for c in (275,276,276)
                               for t,c,v in [(1,c,1),(1,c,0),(2,0,10)]]
        fake=NS(InputDevice=lambda path:dev,UInput=lambda *a,**kw:ui)
        with patch.dict('sys.modules',{'evdev':fake}),patch('software_dpi.mouse_node',return_value='mouse'),patch('software_dpi.time.sleep'),patch('software_dpi.select.select',side_effect=[([7],[],[]),([0],[],[])]),patch('software_dpi.os.read',return_value=b'x'),patch('builtins.print') as output:
            sw.run(1000,15,0,800,400,1600,3200,6400,2000,actions={'275':'prev','276':'next'})
        self.assertEqual(ui.write.call_args_list,[call(2,0,20),call(2,0,8),call(2,0,4)])
        self.assertEqual([x.args[0] for x in output.call_args_list],['ready','level 5 275','level 0 276','level 1 276'])

    def test_shift_release_order(self):
        import software_dpi as sw
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock,call
        dev,ui=MagicMock(),MagicMock()
        dev.fd=7
        dev.info=NS(bustype=3,vendor=0x10f5,product=0x5008)
        dev.capabilities.return_value={1:list(range(272,277)),2:[0,1,6,8,11,12]}
        dev.active_keys.return_value=[]
        dev.read_one.return_value=None
        thumb=MagicMock()
        thumb.fd=8
        thumb.active_keys.return_value=[]
        thumb.read_one.return_value=None
        def event(code,value,stamp):
            return NS(type=1,code=code,value=value,sec=0,usec=stamp)
        thumb.read.return_value=[event(18,1,1),event(18,2,3),event(18,0,4)]
        dev.read.return_value=[event(275,1,2),event(275,0,5),event(275,1,6),event(275,0,7)]
        fake=NS(InputDevice=lambda path:dev,UInput=lambda *a,**kw:ui)
        with patch.object(sw,"open_thumb",return_value=thumb),patch.dict('sys.modules',{'evdev':fake}),patch('software_dpi.mouse_node',return_value='mouse'),patch('software_dpi.time.sleep'),patch('software_dpi.select.select',side_effect=[([7,8],[],[]),([0],[],[])]),patch('software_dpi.os.read',return_value=b'x'),patch('builtins.print') as output:
            sw.run(1000,15,0,800,400,1600,3200,6400,2000,actions={'275':'prev','1275':'next','18':'layer'})
        ui.write.assert_not_called()
        thumb.ungrab.assert_called_once()
        self.assertEqual([x.args[0] for x in output.call_args_list],['ready','shift-on','shift-off','shift-click','level 1 275','level 0 275'])

    def test_toggle_worker(self):
        import software_dpi as sw
        from types import SimpleNamespace as NS
        from unittest.mock import MagicMock,call
        dev,ui=MagicMock(),MagicMock()
        dev.fd=7
        dev.info=NS(bustype=3,vendor=0x10f5,product=0x5008)
        dev.capabilities.return_value={1:list(range(272,277)),2:[0,1,6,8,11,12]}
        dev.active_keys.return_value=[]
        dev.read_one.return_value=None
        thumb=MagicMock()
        thumb.fd=8
        thumb.active_keys.return_value=[]
        thumb.read_one.return_value=None
        def event(code,value,stamp):
            return NS(type=1,code=code,value=value,sec=0,usec=stamp)
        thumb.read.return_value=[event(18,1,1),event(18,2,3),event(18,0,4),event(18,1,8),event(18,0,9)]
        dev.read.return_value=[event(275,1,5),event(275,0,6),event(275,1,10),event(275,0,11)]
        fake=NS(InputDevice=lambda path:dev,UInput=lambda *a,**kw:ui)
        with patch.object(sw,"open_thumb",return_value=thumb),patch.dict('sys.modules',{'evdev':fake}),patch('software_dpi.mouse_node',return_value='mouse'),patch('software_dpi.time.sleep'),patch('software_dpi.select.select',side_effect=[([7,8],[],[]),([0],[],[])]),patch('software_dpi.os.read',return_value=b'x'),patch('builtins.print') as output:
            sw.run(1000,15,0,800,400,1600,3200,6400,2000,actions={'275':'prev','1275':'next','18':'toggle'})
        ui.write.assert_not_called()
        thumb.ungrab.assert_called_once()
        self.assertEqual([x.args[0] for x in output.call_args_list],['ready','toggle-on','shift-click','level 1 275','toggle-off','level 0 275'])

    def test_toggle_preset(self):
        w=self.w
        panel=w.panel
        before=[b.currentIndex() for b in panel.bindings]
        try:
            panel.preset.click()
            w.load(w.slot)
            self.assertEqual(panel.thumb.currentText(),'Easy-Shift umschalten')
            self.assertTrue(panel.bindings[4].isEnabled())
            self.assertEqual([b.currentIndex() for b in panel.bindings],[0,0,before[2],panel.thumb.count()-1,2,1,before[6]])
        finally:
            for menu,value in zip(panel.bindings,before):
                menu.setCurrentIndex(value)

    def test_shift_profile(self):
        w=self.w
        w.panel.thumb.setCurrentText('Easy-Shift halten')
        w.panel.bindings[4].setCurrentIndex(2)
        w.load(1)
        w.load(0)
        self.assertTrue(w.panel.bindings[4].isEnabled())
        self.assertEqual(w.panel.bindings[4].currentIndex(),2)
        w.panel.thumb.setCurrentIndex(0)
        self.assertFalse(w.panel.bindings[4].isEnabled())

    def test_shift_summary(self):
        w = self.w
        panel = w.panel
        panel.thumb.setCurrentText('Easy-Shift halten')
        w.stage,w.estimates,w.status_fd = 1,(1532,5343,8865,15155),999
        process = w.scaling.worker
        start = process.start
        script = """import json,sys
assert json.loads(sys.stdin.readline())['18']=='layer'
for msg in ('ready','shift-on','shift-click','shift-off','tested'):
    print(msg,flush=True)
"""
        try:
            with patch('dpi_panel.os.access',return_value=True),patch.object(process,'start',side_effect=lambda *a:start(tide.sys.executable,['-c',script])):
                panel.try_live.click()
                for _ in range(100):
                    QTest.qWait(20)
                    if not w.scaling.timer.isActive():
                        break
                self.assertIn('Daumen 1',panel.live_note.text())
                self.assertIn('Shift-Klicks 1',panel.live_note.text())
                self.assertIn('Test beendet',panel.live_note.text())
                self.assertEqual(w.scaling.tested,w.scaling.signature)
        finally:
            w.status_fd=None
            panel.thumb.setCurrentIndex(0)

    def test_live_controls(self):
        w = self.w
        panel = w.panel
        panel.thumb.setCurrentIndex(0)
        panel.level.setCurrentIndex(0)
        panel.bindings[0].setCurrentIndex(2)
        panel.bindings[1].setCurrentIndex(1)
        panel.bindings[2].setCurrentIndex(0)
        w.stage,w.estimates,w.status_fd = 1,(1532,5343,8865,15155),999
        process = w.scaling.worker
        start = process.start
        script = """import json,sys,time
assert json.loads(sys.stdin.readline()) == {'275':'prev','276':'next'}
print('ready',flush=True)
print('level 5 275',flush=True)
time.sleep(2)
"""
        try:
            with patch('dpi_panel.os.access',return_value=True),patch.object(process,'start',side_effect=lambda *a:start(tide.sys.executable,['-c',script])):
                panel.try_live.click()
                for _ in range(100):
                    QTest.qWait(20)
                    if panel.level.currentIndex()==5:
                        break
                self.assertTrue(w.radios[5].isChecked())
                self.assertIn('Zurück',panel.live_note.text())
                self.assertIn('Software-Stufe 6',panel.live_note.text())
                self.assertTrue(w.scaling.remap.isChecked())
                self.assertTrue(w.scaling.timer.isActive())
                panel.bindings[0].setCurrentIndex(0)
                self.assertFalse(w.scaling.timer.isActive())
        finally:
            w.status_fd=None
            process.kill()
            process.waitForFinished(1000)

    def test_led_inventory(self):
        from kone_leds import inspect_leds
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            port = root/'bus/usb/devices/1-1'
            port.mkdir(parents=True)
            (port/'idVendor').write_text('10f5')
            (port/'idProduct').write_text('5008')
            leds = root/'class/leds'
            leds.mkdir(parents=True)
            for name,parent in [('other',root),('mouse',port)]:
                led = parent/name
                led.mkdir()
                (led/'multi_index').write_text('blue red green')
                (led/'multi_intensity').write_text('3 1 2')
                (led/'max_brightness').write_text('255')
                (leds/name).symlink_to(led)
                if name == 'other':
                    self.assertIn('kein Linux',inspect_leds(root))
            self.assertIn('RGB 1/2/3',inspect_leds(root))
            self.assertEqual((led/'multi_intensity').read_text(),'3 1 2')

    def test_palette_speed(self):
        from PySide6.QtGui import QColor
        w=self.w
        w.slots.setCurrentIndex(3)
        l=w.lighting
        l.effects[0].setCurrentIndex(3)
        l.brightness.setValue(100)
        l.speeds[0].setValue(200)
        w.paint_color(l.palette[1],QColor('#123456'))
        l.copy_first()
        w.slots.setCurrentIndex(2)
        w.slots.setCurrentIndex(3)
        self.assertEqual([x.value() for x in l.speeds],[200]*3)
        with patch('lighting.time.monotonic',return_value=l.epoch+1.6):
            self.assertEqual(l.preview(2).name(),'#123456')

    def test_rgb(self):
        w = self.w
        w.tabs.setCurrentWidget(w.lighting)
        w.slots.setCurrentIndex(4)
        w.lighting.brightness.setValue(39)
        w.lighting.effects[0].setCurrentIndex(1)
        w.lighting.copy_first()
        w.lighting.effects[2].setCurrentIndex(2)
        w.fields['brightness2'][0].setValue(12)
        w.slots.setCurrentIndex(1)
        w.slots.setCurrentIndex(4)
        self.assertEqual(w.fields['brightness2'][0].value(),12)
        self.assertEqual(w.lighting.brightness.value(),39)
        self.assertEqual([e.currentIndex() for e in w.lighting.effects],[1,1,2])

    def test_compare_colors(self):
        import kone_profile
        data=bytearray(69)
        data[:2]=bytes([6,69])
        for pos in (38,43,48):
            data[pos:pos+3]=bytes.fromhex('43 a3 ec')
        data[-2:]=sum(data[:-2]).to_bytes(2,'little')
        colors=kone_profile.inspect_report(data)['colors']
        self.assertEqual(colors,['#43a3ec']*3)
        view=self.w.lighting
        with patch.object(self.w,'profile_start'):
            view.mark.click()
            view.complete(data.hex())
            view.compare.click()
            view.complete(data.hex())
            self.assertIn('identisch',view.comparison.text())
            view.compare.click()
            data[43:46]=bytes.fromhex('aa 00 ff')
            data[-2:]=sum(data[:-2]).to_bytes(2,'little')
            view.complete(data.hex())
            self.assertIn('Farbfelder 2',view.comparison.text())

    def test_cycle(self):
        from lighting import cycle_color
        self.assertEqual([cycle_color(n).name() for n in range(0,241,40)],
                         ['#1335b5','#a243ec','#ff2020','#ffdf00','#17d75a','#43a3ec','#1335b5'])
        w=self.w
        w.tabs.setCurrentWidget(w.lighting)
        w.lighting.effects[0].setCurrentIndex(3)
        w.lighting.copy_first()
        w.panel.update_preview()
        self.assertEqual(w.panel.effect.currentIndex(),3)

    def test_full_report(self):
        from lighting import compare_reports
        a=bytearray(69)
        a[:2]=bytes([6,69])
        a[-2:]=sum(a[:-2]).to_bytes(2,'little')
        for i in range(2,67):
            b=a.copy()
            b[i]=1
            b[-2:]=sum(b[:-2]).to_bytes(2,'little')
            text=compare_reports(a,b)
            self.assertIn('Prüfsumme geändert',text)
            if i==6:
                self.assertIn('DPI-Stufe',text)
            elif any(offset<=i<offset+3 for offset in (38,43,48)):
                self.assertIn('Farbfelder',text)
            else:
                self.assertIn(f'(ab 0) {i}',text)

    def test_stage_colors(self):
        from lighting import stage_colors
        data = bytearray(69)
        data[:2] = bytes([6,69])
        data[5] = 15
        data[52:64] = bytes.fromhex('ff0000 00ff00 00ffff 0000ff')
        data[-2:] = sum(data[:-2]).to_bytes(2,'little')
        view = self.w.lighting
        view.palette_data = stage_colors(data.hex())
        self.assertEqual(view.palette_data,('#ff0000','#00ff00','#00ffff','#0000ff'))
        view.highlight(3)
        self.assertIn('● 3 · Hellblau',view.indicators[2].text())
        view.show_samples(None)
        self.assertIn('unbekannt',view.indicators[2].text())
        data[52] = 0
        self.assertFalse(stage_colors(data.hex()))
        data[-2:] = sum(data[:-2]).to_bytes(2,'little')
        self.assertFalse(stage_colors(data.hex()))
