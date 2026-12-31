"""Record a real CLI-backed workbench run against a disposable sample."""
import json
import re
import subprocess
import threading
import imageio_ffmpeg
from playwright.sync_api import sync_playwright, expect
from eda_lab import ROOT, sample_lab, serve


def record():
    output = ROOT/"out"
    output.mkdir(exist_ok=True)
    with sample_lab() as lab, sync_playwright() as pw:
        server, url = serve(output, desk=lab)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel="msedge")
        size = dict(width=1536, height=960)
        context = browser.new_context(viewport=size, record_video_dir=output, record_video_size=size)
        page = context.new_page()
        page.set_default_timeout(120000)
        def click(target):
            target.hover()
            page.wait_for_timeout(650)
            target.click()
        try:
            page.goto(url)
            expect(page.locator("#status")).to_contain_text(re.compile("已从画布读取|操作未完成"),timeout=90000)
            expect(page.locator("#content")).to_contain_text("335.531")
            print("Original read",flush=True)
            page.wait_for_timeout(2700)
            click(page.get_by_text("定位 YR54",exact=True))
            expect(page.locator("#preview img")).to_be_visible(timeout=60000)
            page.wait_for_timeout(3500)
            click(page.get_by_text("比较上拉方案",exact=True))
            expect(page.locator("#messages")).to_contain_text("1500")
            page.wait_for_timeout(3100)
            click(page.locator("#apply"))
            page.wait_for_timeout(2600)
            click(page.locator("#confirm"))
            print("Write requested",flush=True)
            expect(page.locator("#status")).to_contain_text(re.compile("已关闭并重开|操作未完成"),timeout=240000)
            print(page.locator("#status").inner_text(),flush=True)
            expect(page.locator("#content")).to_contain_text("228.771")
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(5200)
            page.screenshot(path=output/"lab-reopen.png")
            click(page.get_by_text("定位 YR54",exact=True))
            expect(page.locator("#preview img")).to_be_visible(timeout=60000)
            page.wait_for_timeout(3500)
            video = page.video
            result = lab.record
        except Exception:
            print(page.locator("#status").inner_text(),flush=True)
            raise
        finally:
            context.close()
            browser.close()
            server.shutdown()
            server.server_close()
            with lab.lock:
                pass
        source = video.path()
    print("Closed temporary sessions",flush=True)
    (output/"lab-reopen.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-i",str(source),
                    "-c:v","libx264","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",
                    str(output/"lab-reopen.mp4")],check=True)
    print("Video ready",flush=True)


if __name__=="__main__":
    record()
