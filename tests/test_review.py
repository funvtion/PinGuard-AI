import json
import unittest
import tempfile
from pathlib import Path
from board import read_board
from rules import check
from repair import repair
from report import render
from schematic import inspect_parts


def load(name):
    return json.loads(Path(f"examples/{name}.json").read_text(encoding="utf8"))


def audit(name, profile=None):
    return check(read_board(f"examples/{name}.net"), profile or load(name))


def codes(rows):
    return {f["code"] for row in rows.values() for f in row["findings"]}


class Review(unittest.TestCase):
    def test_clean(self):
        r = audit("clean")
        self.assertFalse(codes(r))
        self.assertEqual(r["UART"]["margins"][0]["nmh"], 0.6)

    def test_mixed(self):
        self.assertEqual(codes(audit("mixed")), {"OVER","BACKFEED","CONFLICT","DRIVE","FLOAT","NO_PULL"})

    def test_unknown(self):
        self.assertEqual(codes(audit("unknown")), {"UNKNOWN"})

    def test_thresholds(self):
        a = load("clean")
        a["signals"]["UART"]["pins"]["U2.2"].update(vih=3.2, vil=0.25)
        self.assertEqual(codes(audit("clean",a)), {"LOW","HIGH"})

    def test_rise(self):
        a = audit("slow")["SDA"]
        self.assertEqual(a["rise_ns"], 847.3)
        self.assertAlmostEqual(a["range_ohm"][0], 2900/2.99, places=3)
        self.assertEqual(a["candidate"]["ohm"],1800)

    def test_impossible(self):
        a = load("slow")
        a["signals"]["SDA"]["pf"] = 1000
        result = audit("slow",a)
        self.assertIn("NO_RANGE", codes(result))
        self.assertNotIn("candidate", result["SDA"])

    def test_untrusted_html(self):
        r = audit("clean")
        r["<script>BAD"] = r.pop("UART")
        self.assertNotIn("<script>BAD",render(dict(results=r,reviewed=1,total_networks=1)))

    def test_invalid_number(self):
        a = load("slow")
        for bad in (0, -1, True, float("nan"),float("inf")):
            a["signals"]["SDA"]["pins"]["R1.1"]["ohm"] = bad
            with self.assertRaises(ValueError):
                audit("slow",a)

    def test_no_rail(self):
        a = load("slow")
        a["rails"] = {}
        self.assertEqual(codes(audit("slow",a)), {"UNKNOWN"})

    def test_no_net(self):
        self.assertEqual(codes(check({}, load("clean"))), {"MISSING"})

    def test_mismatch(self):
        a = load("slow")
        a["signals"]["SDA"]["pins"]["R1.1"]["ohm"] = 9900
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"copy"
            with self.assertRaises(ValueError):
                repair("examples/v3",a,"SDA",target)
            self.assertFalse(target.exists())

    def test_v3(self):
        self.assertEqual(read_board("examples/v3"), read_board("examples/slow.net"))
        self.assertEqual(inspect_parts("examples/v3",{"R1"})["R1"][0]["value"],"10k")

    def test_copy(self):
        src = Path("examples/v3")
        original = (src/"sch/demo.esch2").read_bytes()
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/"verified"
            r = repair(src,load("slow"),"SDA",dest)
            self.assertEqual(r["after"]["SDA"]["rise_ns"],152.514)
            self.assertFalse(codes(r["after"]))
            self.assertEqual(inspect_parts(dest/"project",{"R1"})["R1"][0]["value"],"1800")
            self.assertEqual((src/"sch/demo.esch2").read_bytes(),original)
            for bad in (dest,src/"child"):
                with self.assertRaises(ValueError):
                    repair(src,load("slow"),"SDA",bad)

    def test_protel_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"a.net"
            p.write_text("(\nX\nU1-1\n)\n(\nY\nU1-1\n)\n")
            with self.assertRaises(ValueError):
                read_board(p)

    def test_parallel(self):
        b = read_board("examples/slow.net")
        b["SDA"].append("R2.1")
        b["VDD"].append("R2.2")
        a = load("slow")
        pins = a["signals"]["SDA"]["pins"]
        pins["R2.1"] = dict(pins["R1.1"], other="R2.2")
        r = check(b,a)["SDA"]
        self.assertAlmostEqual(r["rise_ns"],423.65)
        self.assertNotIn("candidate",r)


    def test_trial(self):
        from plan import propose
        board = read_board("examples/mixed.net")
        a = load("mixed")
        trial = propose(board,a,"IRQ")
        self.assertEqual([t["accepted"] for t in trial["trials"]],[True,False])
        self.assertIn("NO_PULL",codes(check(board,a)))
        self.assertIn("SN74LVC1T45",propose(board,a,"UART")["translator_review"][0])

    def test_hold(self):
        from plan import propose
        b = read_board("examples/unknown.net")
        self.assertIn("hold",propose(b,load("unknown"),"UART"))
