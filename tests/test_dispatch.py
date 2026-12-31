import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from tools.qwen_run import run, PublicDesk, QUESTION
from tools.verify_dispatch import verify


@patch.dict(os.environ,dict(PINGUARD_PROVIDER="qwen",PINGUARD_MODEL="qwen4-max",
            PINGUARD_FREE_CONFIRMED="qwen4-max",DASHSCOPE_API_KEY="private-placeholder"),clear=True)
class Dispatch(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)
        stub=patch("studio.urlopen")
        self.send=stub.start()
        self.addCleanup(stub.stop)

    def reply(self,ids):
        msg=json.dumps({"compare":ids})
        payload=dict(model="qwen4-max",usage=dict(total_tokens=203,other="secret-info"),
                     choices=[dict(message=dict(content=msg))])
        self.send.return_value=io.BytesIO(json.dumps(payload).encode())

    def test_replay(self):
        self.reply([2,0,1])
        with patch("tools.qwen_run.record_workspace",side_effect=ImportError()):
            result=run(self.path)
        self.send.assert_called_once()
        files=result["folder"]
        data=(files/"dispatch.json").read_text(encoding="utf8")
        self.assertNotIn("private-placeholder",data)
        self.assertNotIn("secret-info",data)
        record=json.loads(data)
        self.assertEqual(verify(record)["tokens"],203)
        record["plans"]["SDA"]["trials"][0]["ohm"]=999
        with self.assertRaises(ValueError):
            verify(record)

    def test_no_retry(self):
        self.send.side_effect=TimeoutError()
        def after_click(desk):
            state=desk.call(dict(op="scan",case="nucleo"))
            desk.call(dict(op="project",version=state["version"],project_cloud=True,question=QUESTION))
            raise RuntimeError("recording interrupted")
        with patch("tools.qwen_run.record_workspace",side_effect=after_click):
            result=run(self.path)
        self.send.assert_called_once()
        self.assertIn("回退",result["message"])
        with self.assertRaises(ValueError):
            verify(json.loads((result["folder"]/"dispatch.json").read_text(encoding="utf8")))

    def test_gate(self):
        self.reply([0])
        desk=PublicDesk(self.path)
        v=desk.call(dict(op="scan",case="nucleo"))["version"]
        request=dict(op="project",version=v,question=QUESTION,project_cloud=True)
        for change in [dict(question="other"),dict(op="apply"),dict(project_cloud=False)]:
            with self.assertRaises(ValueError):
                desk.call(dict(request,**change))
        self.send.assert_not_called()
        desk.call(request)
        with self.assertRaises(ValueError):
            desk.call(request)
        self.send.assert_called_once()
        with self.assertRaises(ValueError):
            verify(desk.record)
