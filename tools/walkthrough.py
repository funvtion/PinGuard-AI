"""Browser smoke test and optional real-time, silent recording of the running application."""
import sys
import threading
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio import ROOT, serve

record = "--record" in sys.argv
output = ROOT/"out"
output.mkdir(exist_ok=True)
server, url = serve(output)
threading.Thread(target=server.serve_forever,daemon=True).start()
errors=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge")
    size=dict(width=1440,height=900)
    context=browser.new_context(viewport=size, **(dict(record_video_dir=output,record_video_size=size) if record else {}))
    page=context.new_page()
    page.set_default_timeout(12000)
    page.on("pageerror",lambda exc:errors.append(str(exc)))
    page.goto(url)
    def pause(ms=2500):
        if record:
            page.wait_for_timeout(ms)
    def click(selector):
        page.locator(selector).hover()
        if record:
            page.locator(selector).focus()
        pause(600)
        page.locator(selector).click()
    def choose(value):
        page.select_option("#case",value)
        expect(page.locator("#status")).to_contain_text("已从磁盘读取")
    def ask(text,answer):
        page.locator("#ask").press_sequentially(text,delay=130 if record else 0)
        pause(900)
        click("form button")
        expect(page.locator(".msg").last).to_contain_text(answer)
        pause(5000)
    expect(page.locator("#apply")).to_be_visible()
    page.screenshot(path=output/"ui.png")
    if "--session" in sys.argv:
        session=sys.argv[sys.argv.index("--session")+1]
        page.set_default_timeout(150000)
        page.select_option("#case","live")
        page.select_option("#windows",session)
        page.fill("#profile","examples/x86.json")
        page.fill("#compare","../viewer_ref/samples/X86-PC-eprj3")
        pause(1800)
        click("#scan")
        expect(page.locator("#status")).to_contain_text("已从画布读取",timeout=150000)
        expect(page.locator("#content")).to_contain_text("完全一致 847")
        pause(3500)
        click("#targets button:has-text('YR54')")
        expect(page.locator("#status")).to_contain_text("已选中 YR54",timeout=150000)
        expect(page.locator('#preview img')).to_be_visible()
        pause(3500)
        page.screenshot(path=output/"live.png")
        click("#content details:first-of-type summary")
        pause(4500)
        choose("slow")
        page.set_default_timeout(12000)
    pause(3500)
    if (ROOT.parent/"viewer_ref/samples/X86-PC-eprj3").exists():
        choose("x86")
        expect(page.locator("#content")).to_contain_text("2.2kΩ")
        pause(6000)
    choose("mixed")
    pause(3500)
    ask("UART 接收端为什么有风险？","5 V")
    click("nav button:has-text('CLK')")
    pause(3000)
    ask("IRQ 可以上拉到 5 V 吗？","2200")
    expect(page.locator("h2").first).to_have_text("IRQ")
    page.screenshot(path=output/"compare-rails.png")
    with page.expect_download() as download:
        click("#export")
    assert "NO_PULL" in Path(download.value.path()).read_text(encoding="utf8")
    pause(1200)
    choose("unknown")
    expect(page.locator("#content")).to_contain_text("UNKNOWN")
    expect(page.locator("#apply")).to_have_count(0)
    pause(4500)
    choose("slow")
    ask("SDA 上升太慢，应该怎么调整？","1800")
    click("#apply")
    pause(3500)
    click("#confirm")
    expect(page.locator("#status")).to_contain_text("已完成副本复验")
    expect(page.locator("#content")).to_contain_text("152.514")
    expect(page.locator("#content")).to_contain_text("847.3")
    page.screenshot(path=output/"after.png")
    pause(6500)
    click("#scan")
    expect(page.locator("#content")).to_contain_text("10000")
    pause(2500)
    if not record:
        page.select_option("#case","custom")
        page.fill("#source","examples/clean.net")
        import json
        temp = output/"live.json"
        settings=json.loads((ROOT/"examples/clean.json").read_text(encoding="utf8"))
        temp.write_text(json.dumps(settings))
        page.fill("#profile",str(temp))
        page.check("#watch")
        click("#scan")
        expect(page.locator("#content")).to_contain_text("0.6 V")
        settings["signals"]["UART"]["pins"]["U1.1"]["voh"]=2.5
        temp.write_text(json.dumps(settings))
        expect(page.locator("#content")).to_contain_text("0.2 V",timeout=9000)
        page.set_viewport_size(dict(width=390,height=844))
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
    video=page.video
    context.close()
    browser.close()
    assert not errors,errors
    if record:
        import imageio_ffmpeg
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-i",str(video.path()),
                        "-c:v","libx264","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",
                        str(ROOT/"docs"/("live.mp4" if "--session" in sys.argv else "workbench.mp4"))],check=True)
server.shutdown()
print("browser checks passed")
