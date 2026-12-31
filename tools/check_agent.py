"""Edge integration test with simulated model responses and real local checks."""
import io
import json
import os
from pathlib import Path
import sys
import threading
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import serve


def response(text):
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": text}}]}).encode())


def run():
    with TemporaryDirectory() as tmp, patch.dict(os.environ, PINGUARD_PROVIDER="qwen",
            PINGUARD_MODEL="qwen4-max", PINGUARD_FREE_CONFIRMED="qwen4-max",
            DASHSCOPE_API_KEY="offline-test"), patch("studio.urlopen") as send, sync_playwright() as pw:
        send.side_effect = [response('{"tool":"compare"}'), response("允许范围969~4425Ω（向内取整）")]
        server, url = serve(Path(tmp))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel="msedge")
        try:
            page = browser.new_page(viewport={"width":1440,"height":900})
            page.set_default_timeout(6000)
            page.goto(url)
            page.locator("#case").select_option("mixed")
            page.locator("nav button").filter(has_text="IRQ").click()
            expect(page.locator("#agentbox")).to_be_hidden()
            page.check("#cloud")
            page.check("#agent")
            page.get_by_text("比较上拉方案", exact=True).click()
            expect(page.locator("#messages")).to_contain_text("149.125 ns")
            expect(page.locator("#messages")).to_contain_text("5 V > 3.6 V")
            expect(page.locator("#content")).to_contain_text("整欧范围 970–4425 Ω")
            expect(page.locator("#content")).to_contain_text("试算 4700 Ω")
            expect(page.locator("#messages")).not_to_contain_text("969~4425")
            with page.expect_download() as download:
                page.get_by_text("下载本轮记录").click()
            record = json.loads(download.value.path().read_text(encoding="utf8"))
            assert record["calls"] == 2 and record["net"] == "IRQ"
            assert "offline-test" not in str(record)
            page.locator("#case").select_option("unknown")
            expect(page.locator("#cloud")).not_to_be_checked()
            page.check("#cloud")
            page.check("#agent")
            page.get_by_text("解释当前告警", exact=True).click()
            expect(page.locator("#messages")).to_contain_text("未发送数据")
            assert send.call_count == 2
            print("PASS: compare, local verification, download, opt-in reset, missing data")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    run()
