from pathlib import Path
import tempfile
import unittest
from studio import Desk,EX
from board import read_board


class PullupTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.desk=Desk(self.root)
        self.state=self.desk.call(dict(op="scan",case="mixed"))
        self.req=dict(op="add_pull",net="IRQ",rail="VDD",version=self.state["version"],confirm=True)

    def test_preserves_source_and_other_issues(self):
        original=(EX/"mixed.net").read_bytes()
        result=self.desk.call(self.req)
        board=read_board(Path(result["path"])/"review.net")
        self.assertEqual(board["VDD"],["J1.1","R1.2"])
        self.assertEqual(board["IRQ"],["R1.1","U1.5","U2.5"])
        rows=result["after"]["results"]
        self.assertEqual(rows["IRQ"]["rise_ns"],149.125)
        self.assertFalse(rows["IRQ"]["findings"])
        for k in ("CLK","EN","UART"):
            self.assertEqual(rows[k],self.state["report"]["results"][k])
        self.assertEqual(original,(EX/"mixed.net").read_bytes())
        with self.assertRaises(ValueError):
            self.desk.call(self.req)

    def test_refusals(self):
        for req in (dict(rail="USB"),dict(net="CLK"),dict(confirm=False),dict(rail="VCC")):
            with self.assertRaises(ValueError):
                self.desk.call(dict(self.req,**req))
        self.assertFalse(list(self.root.iterdir()))

    def test_reserved_designators(self):
        src=self.root/"test.net"
        src.write_bytes(b"PROTEL NETLIST 2.0\r\n[\r\nDESIGNATOR\r\nR1\r\n]\r\n"+(EX/"mixed.net").read_bytes())
        v=self.desk.call(dict(op="scan",case="custom",source=src,profile=EX/"mixed.json"))["version"]
        result=self.desk.call(dict(self.req,version=v))
        self.assertIn("R2.1",result["after"]["results"]["IRQ"]["pins"])

