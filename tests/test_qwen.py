import io
import json
import os
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from model_api import QWEN_URL
from qwen_start import demo


@patch.dict(os.environ, dict(PINGUARD_PROVIDER="qwen", PINGUARD_MODEL="qwen-test",
                            PINGUARD_FREE_CONFIRMED="qwen-test", DASHSCOPE_API_KEY="test-only",
                            PINGUARD_CHAT_URL="https://example.org", ARK_API_KEY="ark"), clear=True)
class QwenTests(unittest.TestCase):
    def test_public_demo(self):
        send = Mock(return_value=io.BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}'))
        self.assertEqual(demo(send)["reply"], "ok")
        send.assert_called_once()
        req = send.call_args.args[0]
        self.assertEqual(req.full_url, QWEN_URL)
        self.assertEqual(req.get_header("Authorization"), "Bearer test-only")
        data = json.loads(req.data)
        self.assertEqual(data["model"], "qwen-test")
        self.assertFalse(data["enable_thinking"])
        self.assertIn("IRQ", data["messages"][1]["content"])
        self.assertNotIn(b"test-only", req.data)

    def test_default_qwen4(self):
        del os.environ["PINGUARD_MODEL"]
        send = Mock(return_value=io.BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}'))
        with self.assertRaisesRegex(ValueError, "免费额度"):
            demo(send)
        send.assert_not_called()
        os.environ["PINGUARD_FREE_CONFIRMED"] = "qwen4-max"
        demo(send)
        send.assert_called_once()
        req = send.call_args.args[0]
        payload = json.loads(req.data)
        self.assertEqual(payload["model"], "qwen4-max")
        self.assertEqual(payload["max_completion_tokens"], 350)
        self.assertNotIn("max_tokens", payload)
        self.assertFalse(payload["enable_thinking"])
        self.assertIn("本地规则试算", payload["messages"][0]["content"])
        data = json.loads(payload["messages"][1]["content"])
        trials = {t["rail"]: t for t in data["plan"]["trials"]}
        self.assertFalse(trials["USB"]["accepted"])
        self.assertEqual(trials["USB"]["volts"], 5)
        vdd = trials["VDD"]
        self.assertTrue(vdd["accepted"])
        self.assertEqual((vdd["volts"], vdd["ohm"]), (3.3, 2200))
        self.assertEqual(vdd["verified"]["rise_ns"], 149.125)
        self.assertEqual(vdd["verified"]["range_ohm"], [969.9, 4425.823])

    def test_guard(self):
        send = Mock()
        for changes in [dict(PINGUARD_FREE_CONFIRMED="qwen-other"), dict(DASHSCOPE_API_KEY=""),
                        dict(DASHSCOPE_API_KEY="sk-sp-test"), dict(PINGUARD_MODEL="qwen-audio-4-tts",
                        PINGUARD_FREE_CONFIRMED="qwen-audio-4-tts")]:
            with patch.dict(os.environ, changes), self.assertRaises(ValueError):
                demo(send)
        send.assert_not_called()

    def test_quota(self):
        body = io.BytesIO(b'{"error":{"code":"AllocationQuota.FreeTierOnly"}}')
        send = Mock(side_effect=HTTPError(QWEN_URL, 403, "", {}, body))
        with self.assertRaisesRegex(ValueError, "免费额度不可用"):
            demo(send)
        send.assert_called_once()
