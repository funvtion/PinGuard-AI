import json
import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from datasheet import extract,confirmed
from rules import check
from studio import Desk
from model_api import complete,ARK_URL

PAGES=["""1.1 Absolute Maximum Ratings
VI Input voltage range -0.3 6 V""",
"""1.2 Recommended Operating Conditions
VIH
VCC = 2V to 2.5V 1.6
VCC = 3V to 3.6V 2
VCC = 4V to 5V 0.7 × VCC
VIL
VCC = 2V to 2.5V 0.6
VCC = 3V to 3.6V 0.8
VCC = 4V to 5V 0.3 × VCC
VI Input voltage 0 5.5 V""",
"""1.3 Electrical Characteristics
II digital input test ±6 μA"""]


def sample(volts=3.3):
    return dict(extract(PAGES,volts),file="fixture.pdf")


class SheetTest(unittest.TestCase):
    def test_supply(self):
        self.assertEqual(confirmed(sample(2.4))["vih"],1.6)
        self.assertEqual(confirmed(sample())["vil"],0.8)
        self.assertEqual(confirmed(sample(5))["vih"],3.5)
        self.assertEqual(confirmed(sample())["load"],0.006)
        self.assertEqual(sample()["evidence"]["abs"][0]["page"],1)

    def test_missing_and_conflict(self):
        with self.assertRaises(ValueError):
            confirmed(sample(2.8))
        rows=extract(PAGES+[PAGES[1].replace("3.6V 2","3.6V 2.3")],3.3)
        self.assertIn("vih",rows["unresolved"])
        self.assertNotIn("vih",rows["values"])
        with self.assertRaises(ValueError):
            extract(PAGES,float("nan"))

    def test_operating_vs_absolute(self):
        driver=dict(role="out",voh=3,vol=0.2,peak=5.6,iol=2,ioh=2,source="fixture")
        data={"signals":{"A":{"pins":{"U1.1":driver,"U2.1":confirmed(sample())}}}}
        def codes():
            return [i["code"] for i in check({"A":["U1.1","U2.1"]},data)["A"]["findings"]]
        self.assertEqual(codes(),["OPERATING"])
        driver["peak"]=6.1
        self.assertEqual(codes(),["OVER"])

    @patch("studio.scan_pdf",return_value=sample())
    def test_confirmation(self,scan):
        with tempfile.TemporaryDirectory() as tmp:
            desk=Desk(Path(tmp))
            version=desk.call(dict(op="scan",case="unknown"))["version"]
            args=dict(version=version,pin="U2.2",net="UART")
            desk.call(dict(args,op="datasheet",vcc=3.3,file="demo.pdf"))
            with self.assertRaises(ValueError):
                desk.call(dict(args,op="confirm_sheet",confirm=False))
            self.assertFalse(list(Path(tmp).iterdir()))
            req=dict(args,op="confirm_sheet",confirm=True)
            result=desk.call(req)
            self.assertFalse(result["result"]["findings"])
            self.assertTrue(Path(result["path"]).is_file())
            with self.assertRaises(ValueError):
                desk.call(req)

    @patch.dict(os.environ,{"PINGUARD_PROVIDER":"ark","ARK_API_KEY":"test-only","PINGUARD_CHAT_URL":"https://invalid.example"})
    def test_ark_isolation(self):
        def send(req,timeout):
            self.assertEqual(req.full_url,ARK_URL)
            self.assertNotIn(b"test-only",req.data)
            import io
            return io.BytesIO(json.dumps({"choices":[{"message":{"content":"ok"}}]}).encode())
        self.assertEqual(complete("test",{},send)["reply"],"ok")

    @patch.dict(os.environ,{"PINGUARD_PROVIDER":"","PINGUARD_CHAT_URL":"http://localhost:88@invalid.example","PINGUARD_MODEL":"demo"})
    def test_no_credential_redirect(self):
        with self.assertRaises(ValueError):
            complete("test",{},lambda *a,**k:self.fail())

