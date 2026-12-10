from pathlib import Path
import re
import subprocess
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[1]


class ServiceSnapshotTest(unittest.TestCase):
    def usable(self, content):
        watcher = (PLUGIN / "bin/watcher").read_text()
        function = re.search(r"^services_snapshot_valid\(\) \{\n.*?^\}", watcher, re.M | re.S).group()
        with tempfile.NamedTemporaryFile(mode="w") as snapshot:
            snapshot.write(content)
            snapshot.flush()
            result = subprocess.run(["sh", "-c", function + '\nservices_snapshot_valid "$1"', "sh", snapshot.name])
        return result.returncode == 0

    def test_empty_services_are_usable_without_a_phone(self):
        self.assertTrue(self.usable('{"data":[],"event":"/phoneconnectionmanager/services#test","type":"data"}'))

    def test_wired_services_are_usable_with_escaped_event(self):
        self.assertTrue(self.usable(r'''{
  "data": [{"connectionState":"disconnected","type":"baiduCarlifeWired"}],
  "event":"\/phoneconnectionmanager\/services#_rsi_1",
  "type":"data"
}'''))

    def test_ack_errors_wrong_resource_and_partial_frames_are_not_usable(self):
        for content in [
            "", "Forbidden", '{"status":"ok","type":"subscribe"}',
            '{"event":"/phoneconnectionmanager/services#test","status":"ok","type":"subscribe"}',
            '{"data":[],"event":"/phoneconnectionmanager/devices#test","type":"data"}',
            '{"data":[],"event":"/phoneconnectionmanager/services#test","type":"error","status":"Forbidden"}',
            '{"data":[],"event":"/phoneconnectionmanager/services#test"',
            '{"data":[],"event":"/phoneconnectionmanager/services#test","type":"data"',
            '{"data":[]}\n{"event":"/phoneconnectionmanager/services#test","type":"data"}',
        ]:
            with self.subTest(content=content):
                self.assertFalse(self.usable(content))

    def test_braces_in_device_names_do_not_change_frame_boundaries(self):
        self.assertTrue(self.usable(r'''{
  "data":[{"name":"Phone {name} with \\\"quotes\\\"","type":"baiduCarlifeWired"}],
  "event":"\/phoneconnectionmanager\/services#test",
  "type":"data"
}'''))
