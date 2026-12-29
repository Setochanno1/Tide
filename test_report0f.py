import unittest, errno
from unittest.mock import patch
import tide_kone_0f as probe

class Probe(unittest.TestCase):
    def run_probe(self,response):
        def ioctl(fd,code,buf,mutate):
            self.assertEqual((code,bytes(buf)),(0xc0064807,bytes([15,0,0,0,0,0])))
            if not response:
                raise OSError(errno.EPIPE,'stall')
            buf[:len(response)]=response
            return len(response)
        with patch.object(probe,'verified',return_value=(42,None)),patch.object(probe.fcntl,'ioctl',side_effect=ioctl) as call,patch('builtins.print') as output:
            probe.main()
            call.assert_called_once()
            return output.call_args.args[0]
    def test_normal(self):
        self.assertIn('30 · FF-Vergleich trifft nicht zu',self.run_probe(bytes.fromhex('0f0602300c30')))
    def test_ff(self):
        self.assertIn('trifft zu',self.run_probe(bytes.fromhex('0f0602ff0000')))
    def test_incomplete(self):
        self.assertIn('unexpected_response',self.run_probe(bytes([15])))
    def test_error(self):
        self.assertIn('EPIPE',self.run_probe(None))
