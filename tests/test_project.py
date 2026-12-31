import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from studio import Desk, EX


class ProjectTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.desk=Desk(self.root)
        stub=patch("studio.urlopen")
        self.send=stub.start()
        self.addCleanup(stub.stop)

    def audit(self, case="nucleo", cloud=False, **kwargs):
        scan=self.desk.call(dict(op="scan",case=case,**kwargs))
        return self.desk.call(dict(op="project",version=scan["version"],project_cloud=cloud,
                                   cloud=True,question="检查全工程风险"))

    def test_faults(self):
        r=self.audit()
        self.send.assert_not_called()
        self.assertEqual((r["covered"],r["total"],r["alerts"]),(3,6,4))
        self.assertEqual(r["uncovered"],["GND","V3V3","V5"])
        self.assertEqual([i["net"] for i in r["items"]],["SDA","A0","SCL"])
        self.assertEqual([i["codes"] for i in r["items"]],[["OVER","SLOW"],["OVER"],["SLOW"]])
        self.assertIn("U2.5",r["items"][0]["findings"][0]["evidence"])
        self.assertIn("CN8.1",r["items"][1]["findings"][0]["evidence"])
        for net,ohm in [("SDA",2700),("SCL",1200)]:
            self.assertEqual([(t["rail"],t["ohm"]) for t in r["plans"][net]["trials"]
                              if t["accepted"]],[("V3V3",ohm)])
        self.assertFalse(list(self.root.iterdir()))

    def test_corrected_and_ack(self):
        for name in ("nucleo-fixed","nucleo-ack"):
            self.assertEqual(self.audit(name,True)["alerts"],0)
        self.send.assert_not_called()
        m=self.desk.snapshot[2]["results"]["SDA"]["margins"][0]
        self.assertEqual((m["driver"],m["receiver"]),("U2.5","CN5.9"))

    def test_export_scope(self):
        self.audit()
        def export():
            return self.desk.call(dict(op="export",version=self.desk.version))["html"]
        self.assertIn("2700 Ω",export())
        self.assertIn("未覆盖网络",export())
        self.desk.call(dict(op="scan",case="clean"))
        self.assertNotIn("2700 Ω",export())

    def test_missing_is_not_covered(self):
        p=self.root/"wrong.net"
        p.write_text((EX/"nucleo.net").read_text().replace("A0","NOT_A0"))
        r=self.audit("custom",source=str(p),profile=str(EX/"nucleo.json"))
        self.assertEqual(r["covered"],2)
        self.assertEqual(r["missing"],["A0"])
        self.assertIn("NOT_A0",r["uncovered"])

    def test_hold(self):
        self.assertEqual(self.audit("unknown",True)["items"][0]["tool"],"hold")
        self.send.assert_not_called()

    def test_mismatch(self):
        p=self.root/"bad.net"
        p.write_text((EX/"nucleo-fixed.net").read_text().replace("2700","27000"))
        r=self.audit("custom",source=str(p),profile=str(EX/"nucleo-fixed.json"))
        self.assertEqual(r["items"][0]["codes"],["VALUE"])
        self.assertNotIn("SDA",r["plans"])
        p.write_text("changed")
        with self.assertRaisesRegex(ValueError,"变化"):
            self.desk.call(dict(op="project",version=self.desk.version))

    @patch.dict(os.environ,dict(PINGUARD_PROVIDER="qwen",PINGUARD_MODEL="qwen4-max",
                    PINGUARD_FREE_CONFIRMED="qwen4-max",DASHSCOPE_API_KEY="stub"),clear=True)
    def test_route(self):
        for content in ['{"compare":[0]}','{"compare":[false]}','{"compare":[42]}','{"apply":1}']:
            self.send.reset_mock()
            self.send.return_value=io.BytesIO(json.dumps({"choices":[{"message":{"content":content}}]}).encode())
            r=self.audit(cloud=True)
            self.send.assert_called_once()
            sent=json.loads(self.send.call_args.args[0].data)["messages"][1]["content"]
            self.assertTrue(all(x not in sent for x in ["SDA","SCL","CN5","U2.","nucleo","V3V3"]))
            self.assertEqual(r["alerts"],4)
            if content=='{"compare":[0]}':
                self.assertEqual(list(r["plans"]),["SDA"])
            else:
                self.assertIn("回退",r["route"])
                self.assertEqual(r["compared"],3)
