import io
import json
import os
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio import Desk


def reply(text):
    return io.BytesIO(json.dumps({"choices":[{"message":{"content":text}}]}).encode())


@patch.dict(os.environ, dict(PINGUARD_PROVIDER="qwen", PINGUARD_MODEL="qwen4-max",
                            PINGUARD_FREE_CONFIRMED="qwen4-max", DASHSCOPE_API_KEY="stub"), clear=True)
class AgentTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.desk = Desk(Path(tmp.name))
        mock = patch("studio.urlopen")
        self.send = mock.start()
        self.addCleanup(mock.stop)

    def ask(self, case="mixed", net="IRQ", cloud=True):
        state = self.desk.call(dict(op="scan", case=case))
        self.assertTrue(state["agent"])
        original = deepcopy(self.desk.snapshot)
        try:
            return self.desk.call(dict(op="ask", version=state["version"], agent=True,
                                       cloud=cloud, net=net, question=net+" 能上拉到 5 V 吗？"))
        finally:
            self.assertEqual(original, self.desk.snapshot)
            self.assertFalse(list(self.desk.out.iterdir()))

    def test_compare(self):
        self.send.side_effect = [reply('{"tool":"compare"}'), reply("改用 3.3 V")]
        r = self.ask()
        self.assertEqual(r["reply"], "改用 3.3 V")
        self.assertIn("149.125 ns", str(r["trace"]))
        self.assertIn("5 V > 3.6 V", str(r["trace"]))
        self.assertEqual(r["calls"], self.send.call_count)
        self.assertEqual(r["calls"], 2)
        for call in self.send.call_args_list:
            self.assertNotIn("UART", call.args[0].data.decode())
        self.assertIn("149.125", self.send.call_args.args[0].data.decode())

    def test_guard_model_rounding(self):
        for text in ("允许范围969~4425Ω（向内取整）", "970 Ω 至 4426 Ω", "0.969–4.425 kΩ"):
            self.send.side_effect = [reply('{"tool":"compare"}'), reply(text)]
            r = self.ask()
            self.assertNotIn(text, r["reply"])
            self.assertIn("970–4425 Ω", r["reply"])
            self.assertIn("4700 Ω", r["reply"])
            self.assertIn("318.585 ns", r["reply"])

    def test_inspect(self):
        self.send.side_effect = [reply('{"tool":"inspect"}'), reply("过压")]
        r = self.ask(net="UART")
        self.assertFalse(r["plan"])
        self.assertIn("OVER", str(r["trace"]))
        self.assertNotIn("U1.5", self.send.call_args.args[0].data.decode())

    def test_preflight(self):
        for case, net in [("unknown","UART"), ("mixed","CLK")]:
            self.assertEqual(self.ask(case,net)["calls"], 0)
        with self.assertRaises(ValueError):
            self.ask(cloud=False)
        self.send.assert_not_called()

    def test_untrusted_response(self):
        for text in ['{"tool":"apply"}','{"tool":"compare","net":"UART"}','[]','bad']:
            self.send.reset_mock()
            self.send.return_value = reply(text)
            with self.assertRaisesRegex(ValueError, "工具选择"):
                self.ask()
            self.send.assert_called_once()

    def test_keep_evidence(self):
        self.send.side_effect = [reply('{"tool":"compare"}'), TimeoutError()]
        r = self.ask("slow","SDA")
        self.assertIn("152.514", str(r["trace"]))
        self.assertIn("未完成", r["reply"])
        self.assertEqual(self.send.call_count, 2)
