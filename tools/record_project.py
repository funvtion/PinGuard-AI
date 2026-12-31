"""Exercise project triage in isolated Edge. No model or editor access."""
import os
import sys
import threading
import subprocess
import json
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import expect, sync_playwright
import imageio_ffmpeg

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio import serve


def run():
    out=ROOT/"out"
    out.mkdir(exist_ok=True)
    server,url=serve(out)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge")
        size=dict(width=1536,height=1000)
        ctx=browser.new_context(viewport=size,record_video_dir=out,record_video_size=size)
        page=ctx.new_page()
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.set_default_timeout(6000)
        try:
            page.goto(url)
            page.select_option("#case","nucleo")
            page.wait_for_timeout(1700)
            page.fill("#ask","帮我检查整块板的过压和上拉风险")
            page.wait_for_timeout(1200)
            page.keyboard.press("Enter")
            expect(page.locator("#overview")).to_contain_text("4 条提示")
            expect(page.locator("#content")).to_contain_text("5 V > 4.3 V")
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(3700)
            page.screenshot(path=out/"nucleo.png")
            page.locator(".trial").first.scroll_into_view_if_needed()
            page.mouse.wheel(0,340)
            page.wait_for_timeout(3500)
            page.evaluate("window.scrollTo(0,0)")
            for net,expected in [("A0","5 V > 4 V"),("SCL","847.3")]:
                page.locator("#priorities button").filter(has_text=net).click()
                expect(page.locator("#content")).to_contain_text(expected)
                page.wait_for_timeout(3200)
            with page.expect_download() as dl:
                page.click("#saveProject")
            result=json.loads(dl.value.path().read_text(encoding="utf8"))
            assert result["alerts"]==4 and result["attempts"]==0
            page.select_option("#case","nucleo-fixed")
            page.wait_for_timeout(1100)
            page.click("#project")
            expect(page.locator("#overview")).to_contain_text("0 条提示")
            page.locator("nav button").filter(has_text="SDA").click()
            expect(page.locator("#content")).to_contain_text("183.017")
            page.wait_for_timeout(3500)
            page.select_option("#case","nucleo-ack")
            page.click("#project")
            expect(page.locator("#overview")).to_contain_text("1 / 6")
            page.wait_for_timeout(2900)
            video=page.video
            assert not errors,errors
        finally:
            ctx.close()
            browser.close()
            server.shutdown()
            server.server_close()
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-y","-i",str(video.path()),
                        "-c:v","libx264","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",
                        str(out/"nucleo.mp4")],check=True)
        print("PASS: project, evidence, fault and reference, ACK, download")


if __name__=="__main__":
    with patch.dict(os.environ,PINGUARD_PROVIDER="",PINGUARD_CHAT_URL=""):
        run()
