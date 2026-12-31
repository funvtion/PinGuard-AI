"""Reproduce the SN74LVC1G04 review with an original, locally provided TI PDF."""
import sys
import threading
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio import ROOT, serve

file=Path(sys.argv[1])
assert file.is_file()
out=ROOT/"out"
out.mkdir(exist_ok=True)
original=(ROOT/"examples/unknown.json").read_bytes()
server,url=serve(out)
threading.Thread(target=server.serve_forever,daemon=True).start()
errors=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge")
    size=dict(width=1440,height=980)
    context=browser.new_context(viewport=size,record_video_dir=out,record_video_size=size)
    page=context.new_page()
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(url)
    expect(page.locator("#apply")).to_be_visible()
    page.select_option("#case","unknown")
    expect(page.locator("#content")).to_contain_text("UNKNOWN")
    page.wait_for_timeout(2300)
    page.fill("#pdf",str(file))
    page.fill("#vcc","3.3")
    page.wait_for_timeout(1800)
    page.click("#extract")
    expect(page.locator("#verified")).to_be_visible(timeout=20000)
    page.locator("#extract").scroll_into_view_if_needed()
    page.evaluate("document.querySelector('.sheet').scrollIntoView()")
    page.wait_for_timeout(1000)
    expect(page.locator("#evidence")).to_contain_text("0.005 mA")
    page.screenshot(path=out/"sheet-preview.png")
    page.wait_for_timeout(4000)
    page.click("#adopt")
    expect(page.locator("#status")).to_contain_text("请先核对")
    page.check("#verified")
    page.wait_for_timeout(1700)
    page.click("#adopt")
    expect(page.locator("#status")).to_contain_text("已复查新档案")
    page.evaluate("window.scrollTo(0,0)")
    expect(page.locator("#content")).to_contain_text("0.9 V")
    expect(page.locator("#content")).to_contain_text("0.4 V")
    assert original==(ROOT/"examples/unknown.json").read_bytes()
    page.screenshot(path=out/"sheet-after.png")
    page.wait_for_timeout(4200)
    page.select_option("#case","mixed")
    expect(page.locator("#content")).to_contain_text("OVER")
    page.click("nav button:has-text('IRQ')")
    page.wait_for_timeout(2000)
    page.click("button:has-text('比较上拉方案')")
    expect(page.locator("[data-add]")).to_have_count(1)
    page.wait_for_timeout(3500)
    page.click("[data-add]")
    expect(page.locator("#summary")).to_contain_text("2200")
    page.wait_for_timeout(2200)
    page.click("#confirm")
    expect(page.locator("#status")).to_contain_text("复验")
    expect(page.locator("#content")).to_contain_text("149.125")
    expect(page.locator("#content")).not_to_contain_text("undefined")
    page.wait_for_timeout(700)
    page.screenshot(path=out/"pull-after.png")
    page.wait_for_timeout(4000)
    video=page.video
    context.close()
    browser.close()
    assert not errors,errors
    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-i",str(video.path()),
                    "-c:v","libx264","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",
                    str(ROOT/"docs/datasheet.mp4")],check=True)
server.shutdown()
print("PDF flow passed")

