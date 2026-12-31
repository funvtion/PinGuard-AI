import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.eda_lab import Lab, NET, PAGE


class LabTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.lab = Lab(root, root/"x86"/"demo.eprj3", "test")
        self.lab.sid = "owned"
        self.board = {NET:["PCH2.AE54", "Q50.3", "YR54.2"], "+3V3_DUAL":["YR54.1"]}
        self.req = dict(op="apply", net=NET, confirm=True)

    def test_reject_foreign_session(self):
        for origin, hidden, path in [("user", True, self.lab.entry), ("cli", False, self.lab.entry),
                                     ("cli", True, self.lab.entry.parent/"other.eprj3")]:
            session = dict(sessionId="owned", origin=origin, headless=hidden, path=str(path))
            with patch("tools.eda_lab.call", return_value=[session]), self.assertRaises(ValueError):
                self.lab.verify()

    def test_gate(self):
        self.lab.snapshot = ("board", "profile", "report")
        self.lab.version = "v"
        for change in [dict(confirm=False), dict(net="other"), dict(version="old"), dict(rail="USB"),
                       dict(op="browse"), dict(op="ask", cloud=True)]:
            with self.assertRaises(ValueError):
                self.lab.call({**self.req, "version":"v", **change})

    def capture(self, value, board=None):
        return board or self.board, dict(page=PAGE, project="test", tab="T",
                                         parts={"YR54":[dict(value=value)]})

    def exercise(self, changed=False):
        lab = self.lab
        after = dict(self.board, EXTRA=["X.1"]) if changed else self.board
        with patch.object(lab,"verify"), patch.object(lab,"close") as close, patch.object(lab,"open") as reopen, \
             patch("tools.eda_lab.capture",side_effect=[self.capture("2200"), self.capture("2200"),
                                                       self.capture("1500",after)]), \
             patch("tools.eda_lab.invoke",side_effect=["2200","2200","1500","1500"]):
            scan = lab.call(dict(op="scan"))
            self.assertEqual(scan["report"]["results"][NET]["candidate"]["ohm"],1500)
            result = lab.call(dict(self.req, version=scan["version"]))
            close.assert_called_once()
            reopen.assert_called_once()
            self.assertEqual(result["after"]["results"][NET]["rise_ns"],228.771)
            with self.assertRaises(ValueError):
                lab.call(dict(self.req, version=result["version"]))

    def test_reopen(self):
        self.exercise()

    def test_unrelated_change(self):
        with self.assertRaisesRegex(ValueError,"网表连接"):
            self.exercise(True)
        self.assertIsNone(self.lab.record)
        with self.assertRaises(ValueError):
            self.lab.call(dict(op="scan"))
