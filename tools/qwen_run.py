"""Run one public project dispatch. The browser never sees the vendor key."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading

from model_api import model_name
from studio import Desk, serve

QUESTION = "检查整块板的过压和上拉风险，对所有存在 OVER 或 SLOW 告警的候选逐一比较方案。"


class PublicDesk(Desk):
    used = False
    record = None

    def call(self, req):
        if req.get("op")=="scan" and req.get("case") in ("slow","nucleo") and not self.used:
            self.case=req["case"]
            return super().call(req)
        if (req.get("op")!="project" or self.used or getattr(self,"case",None)!="nucleo"
                or req.get("question")!=QUESTION or req.get("project_cloud") is not True):
            raise ValueError("录制仅允许一次公开 STM32 调度")
        self.used=True
        result=super().call(req)
        self.record=dict(result,case=self.case,configured=model_name(),
                         time=datetime.now(timezone.utc).isoformat())
        (self.out/"dispatch.json").write_text(json.dumps(self.record,ensure_ascii=False,indent=2),encoding="utf8")
        html=super().call(dict(op="export",version=self.version))["html"]
        (self.out/"report.html").write_text(html,encoding="utf8")
        return result


def summary(record):
    audit=record["audit"]
    if audit["status"]!="selected":
        return record["route"]+"。未通过模型调度验证。"
    selected={e["net"] for e in audit["executed"]}
    expected={"SDA","SCL","A0"}
    passed=selected==expected and record["alerts"]==4 and record["attempts"]==1
    names="、".join(sorted(selected)) or "无"
    tokens=audit["usage"].get("total_tokens","未报告")
    return ("调度符合预期" if passed else "调度与预期不符")+" · "+names+f" · Token {tokens}"


def record_workspace(desk):
    from playwright.sync_api import sync_playwright, expect
    import imageio_ffmpeg
    server,url=serve(desk.out,desk=desk)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge")
            size=dict(width=1536,height=1000)
            ctx=browser.new_context(viewport=size,record_video_dir=desk.out,record_video_size=size)
            try:
                page=ctx.new_page()
                page.set_default_timeout(10000)
                page.goto(url)
                page.select_option("#case","nucleo")
                page.check("#projectCloud")
                page.fill("#ask",QUESTION)
                page.wait_for_timeout(2400)
                page.keyboard.press("Enter")
                expect(page.locator("#routing")).to_be_visible(timeout=65000)
                page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(4000)
                page.screenshot(path=desk.out/"overview.png")
                for net in ("SDA","A0","SCL"):
                    page.locator("#priorities button").filter(has_text=net).click()
                    page.locator(".finding").first.scroll_into_view_if_needed()
                    page.mouse.wheel(0,350)
                    page.wait_for_timeout(3300)
                    page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(2500)
                video=page.video
            finally:
                ctx.close()
                browser.close()
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-i",str(video.path()),
                            "-c:v","libx264","-pix_fmt","yuv420p","-crf","17","-movflags","+faststart",
                            str(desk.out/"workspace.mp4")],check=True,
                           creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    finally:
        server.shutdown()
        server.server_close()
        with desk.lock:
            pass


def run(root):
    out=Path(root)/("dispatch-"+datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    out.mkdir(parents=True)
    desk=PublicDesk(out)
    try:
        record_workspace(desk)
        note="已保存工作台录像。"
    except Exception:
        # Never repeat a request after an ambiguous transport or recording failure.
        if not desk.used:
            state=desk.call(dict(op="scan",case="nucleo"))
            desk.call(dict(op="project",version=state["version"],question=QUESTION,project_cloud=True))
        note="录像不可用，请检查 Edge、Playwright 及 FFmpeg。"
    if not desk.record:
        raise ValueError("未获得审查记录，未重试。")
    return dict(folder=out,message=summary(desk.record)+"\n"+note+"\n"+str(out))
