import unittest
from unittest.mock import patch
import devices


class UsbTest(unittest.TestCase):
    def check(self, lines, message, serial=None):
        with patch.object(devices, "run", side_effect=["List of devices attached\n"+lines, "abc"]):
            actual, text = devices.check_usb()
            self.assertEqual(actual, serial)
            self.assertIn(message, text)

    def test_empty(self):
        self.check("", "未检测到")

    def test_authorize(self):
        self.check("abc unauthorized transport_id:1", "允许")

    def test_offline(self):
        self.check("abc offline", "离线")

    def test_model(self):
        self.check("abc device product:phone model:HONOR_Test transport_id:1", "HONOR Test", "abc")

    def test_multiple(self):
        self.check("abc device\ndef device", "多个")

    def test_skip_network_and_emulator(self):
        self.check("emulator-5554 device\n192.168.0.2:5555 device\nadb-abc._adb-tls-connect._tcp device", "未检测到")

    def test_wrong_transport(self):
        self.check("xyz device", "连接方式")


if __name__ == "__main__":
    unittest.main()
