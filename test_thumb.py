import os, unittest, tempfile, hashlib
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch, Mock
from types import SimpleNamespace
import thumb

class Discovery(unittest.TestCase):
    def test_input_tree(self):
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            def add(n,port,interface):
                usb=root/port/interface
                hid=usb/'0003:10F5:5008.0001'
                dev=hid/'input'/('input'+n)
                dev.mkdir(parents=True)
                (usb/'bInterfaceNumber').write_text(interface)
                (hid/'report_descriptor').write_bytes(b'known')
                node=root/('event'+n)
                node.mkdir()
                (node/'device').symlink_to(dev)
                (node/'dev').write_text('13:'+n)
                return SimpleNamespace(path='/dev/input/'+node.name,fd=int(n),
                    info=SimpleNamespace(bustype=3,vendor=0x10f5,product=0x5008),
                    capabilities=lambda:{1:[18]},close=lambda:None)
            mouse=add('1','port1','00')
            key=add('2','port1','02')
            add('3','port2','02')
            device=Mock(return_value=key)
            stack.enter_context(patch.object(thumb,'SIGNATURE',hashlib.sha256(b'known').hexdigest()))
            stack.enter_context(patch('thumb.os.fstat',side_effect=lambda n:SimpleNamespace(st_rdev=os.makedev(13,n))))
            self.assertIs(thumb.open_thumb(stack,mouse,device,root),key)
            device.assert_called_once_with(key.path)
            thumb_signature=stack.enter_context(patch.object(thumb,'SIGNATURE','wrong'))
            with self.assertRaises(ValueError):
                thumb.open_thumb(stack,mouse,device,root)
            device.assert_called_once_with(key.path)

class Startup(unittest.TestCase):
    def test_release(self):
        import software_dpi as sw
        device = Mock()
        device.active_keys.side_effect = [[18],[42],iter([])]
        with patch.object(sw.select,'select',return_value=([],[],[])), patch('builtins.print') as output:
            self.assertTrue(sw.wait_release(device))
            self.assertEqual([x.args[0] for x in output.call_args_list],['wait-e','wait-other'])
        device.grab.assert_not_called()

    def test_timeout(self):
        import software_dpi as sw
        device = Mock()
        for active,label in [([18],'Maus-E'),([42],'kein E')]:
            device.active_keys.return_value = active
            with self.assertRaisesRegex(ValueError,label):
                sw.wait_release(device,0)
        device.grab.assert_not_called()

    def test_stop(self):
        import software_dpi as sw
        device = Mock()
        device.active_keys.return_value = [18]
        with patch.object(sw.select,'select',return_value=([0],[],[])),patch.object(sw.os,'read',return_value=b'.x'):
            self.assertFalse(sw.wait_release(device))
