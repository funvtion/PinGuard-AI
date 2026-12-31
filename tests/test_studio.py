import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch

from studio import Desk, EX, read


class Studio(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name)
        self.desk=Desk(self.out)

    def scan(self,case):
        return self.desk.call(dict(op="scan",case=case))["version"]

    def test_route_ask(self):
        v=self.scan("mixed")
        r=self.desk.call(dict(op="ask",version=v,net="UART",question="IRQ 可以接 5V 吗"))
        self.assertEqual(r["net"],"IRQ")
        self.assertIn("2200",r["reply"])
        self.assertIn("5 V > 3.6 V",r["reply"])
        self.assertFalse(list(self.out.iterdir()))

    def test_no_unauthorized_mutation(self):
        v=self.scan("slow")
        with self.assertRaises(ValueError):
            self.desk.call(dict(op="apply",net="SDA",version=v))
        self.scan("mixed")
        with self.assertRaises(ValueError):
            self.desk.call(dict(op="apply",net="SDA",version=v,confirm=True))
        self.assertFalse(list(self.out.iterdir()))

    def test_confirm_once(self):
        req=dict(op="apply",net="SDA",version=self.scan("slow"),confirm=True)
        out=self.desk.call(req)
        self.assertEqual(out["after"]["results"]["SDA"]["rise_ns"],152.514)
        with self.assertRaises(ValueError):
            self.desk.call(req)

    def test_changed_value(self):
        src=self.out/"v3"
        shutil.copytree(EX/"v3",src)
        v=self.desk.call(dict(op="scan",case="custom",source=src,profile=EX/"slow.json"))["version"]
        file=src/"sch/demo.esch2"
        self.assertFalse(self.desk.call(dict(op="changed",version=v))["changed"])
        file.write_bytes(file.read_bytes().replace(b"10k",b"15k"))
        self.assertTrue(self.desk.call(dict(op="changed",version=v))["changed"])
        with self.assertRaises(ValueError):
            self.desk.call(dict(op="apply",version=v,net="SDA",confirm=True))
        row=read(src,EX/"slow.json")[2]["results"]["SDA"]
        self.assertNotIn("candidate",row)
        self.assertIn("VALUE",[f["code"] for f in row["findings"]])

    @patch.dict("os.environ",PINGUARD_MODEL="stub",PINGUARD_CHAT_URL="http://127.0.0.1:9999/chat")
    @patch("studio.urlopen")
    def test_model_opt_in(self,send):
        req=dict(op="ask",version=self.scan("mixed"),question="UART",net="UART")
        self.desk.call(req)
        send.assert_not_called()
        send.return_value.__enter__.return_value.read.return_value=b'{"choices":[{"message":{"content":"reply"}}]}'
        self.assertEqual(self.desk.call(dict(req,cloud=True))["reply"],"reply")
        payload=json.loads(send.call_args.args[0].data)
        self.assertNotIn("U1.5",str(payload))
        self.assertNotIn(str(EX),str(payload))

