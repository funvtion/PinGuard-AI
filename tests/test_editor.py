import unittest
from unittest.mock import patch
from pathlib import Path

from board import parse_protel, group_pins
from editor import capture, component_values, compare, sessions
from studio import Desk, EX


TEXT = """PROTEL NETLIST 2.0
[
DESIGNATOR
R1
PARTTYPE
R-0402
DESCRIPTION

Value
10kΩ
]
(
SDA
R1-1 R-0402-1 Passive
U1-1 DEMO-PART-SDA Passive
U2-2 OTHER-2 Passive
)
(
VDD
R1-2 R-0402-2 Passive
J1-1 HDR-1 Passive
)
"""


class Editor(unittest.TestCase):
    def test_protel_annotations(self):
        self.assertEqual(group_pins(parse_protel(TEXT))["SDA"],["R1.1","U1.1","U2.2"])
        self.assertEqual(component_values(TEXT.replace("\n","\r\n"))["R1"][0]["value"],"10kΩ")

    def test_comparison(self):
        result=compare({"A":["U1.2","U1.1"],"B":["R1.1"],"C":["Y.1"]},
                       {"A":["U1.1","U1.2"],"renamed":["R1.1"],"C":["Y.2"]})
        self.assertEqual((result["exact"],result["renamed"]),(1,1))
        self.assertEqual(result["pcb_only"],[dict(net="C",pins=["Y.2"])])

    @patch("editor.call")
    def test_closed_session_excluded(self,run):
        run.side_effect=[dict(connected=True,versionMatch=True),[dict(status="closed")]]
        self.assertEqual(sessions(),[])

    @patch("editor.invoke",return_value=dict(text="",tab="t"))
    def test_empty_capture(self,_):
        with self.assertRaises(ValueError):
            capture("s")

    @patch("editor.sessions",return_value=[dict(id="s")])
    @patch("editor.invoke")
    def test_live_snapshot(self,run,_):
        desk=Desk(Path("out"))
        run.return_value=dict(text=TEXT,project="p",page="P1",tab="t")
        opts=dict(op="scan",case="live",profile=str(EX/"slow.json"),session="s",compare=str(EX/"v3"))
        state=desk.call(opts)
        self.assertEqual(state["report"]["comparison"]["exact"],2)
        self.assertNotIn("candidate",state["report"]["results"]["SDA"])
        args=dict(version=state["version"],net="SDA")
        with self.assertRaises(ValueError):
            desk.call(dict(args,op="apply",confirm=True))
        with self.assertRaises(ValueError):
            desk.call(dict(args,op="locate",ref="OTHER"))
        run.return_value=dict(id="e1",ref="R1",page="P1")
        self.assertEqual(desk.call(dict(args,op="locate",ref="R1"))["id"],"e1")
        run.return_value=dict(text=TEXT.replace("10kΩ","1kΩ"),project="p",page="P1",tab="t")
        results=desk.call(opts)["report"]["results"]
        self.assertIn("VALUE",[i["code"] for i in results["SDA"]["findings"]])

