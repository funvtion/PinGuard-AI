from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from tools.verify_irq import verify, ROOT


class Archive(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(verify()["rise_ns"],149.125)

    def test_modified_value(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"copy"
            shutil.copytree(ROOT/"evidence/irq-readback",path)
            net = path/"review.net"
            net.write_bytes(net.read_bytes().replace(b"2200",b"4700"))
            with self.assertRaisesRegex(ValueError,"网表值"):
                verify(path)
