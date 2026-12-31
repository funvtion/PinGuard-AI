"""Isolated desktop lab for the official X86 sample. No arbitrary write target."""
import json
import secrets
import shutil
import sys
import tempfile
import webbrowser
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.eda_trial import PAGE, PREPARE, NET, READ, WRITE, training_profile
from editor import call, invoke, capture
from repair import resistor
from rules import check
from studio import Desk, review, serve


class Lab(Desk):
    def __init__(self, out, entry, version):
        super().__init__(out)
        self.entry = entry
        self.client = version
        self.sid = None
        self.attempted = False
        self.confirmed = False
        self.record = None

    def close(self):
        if self.sid is not None:
            call("session", "close", "--session", self.sid, "--destroy")
            self.sid = None

    def verify(self):
        sessions = call("session", "list")
        if not any(s["sessionId"] == self.sid and s["origin"] == "cli" and s["headless"]
                   and Path(s["path"]).resolve() == self.entry.resolve() for s in sessions):
            raise ValueError("会话与临时样例不符，停止操作")

    def open(self):
        self.sid = call("open", "--path", self.entry.as_posix(), "--headless", "--mode", "offline")["sessionId"]
        self.verify()
        if invoke(self.sid, PREPARE, page=PAGE) != PAGE:
            raise ValueError("无法加载测试图页")

    def read_state(self, expected):
        self.verify()
        board, ctx = capture(self.sid)
        parts = ctx.pop("parts")
        value = invoke(self.sid, READ+"return current.properties.Value;", **ctx)
        if (resistor(value) != expected or len(parts.get("YR54", [])) != 1
                or resistor(parts["YR54"][0]["value"]) != expected
                or sorted(board[NET]) != ["PCH2.AE54","Q50.3","YR54.2"]
                or "YR54.1" not in board["+3V3_DUAL"]):
            raise ValueError("器件、端点或网表阻值与预期不符")
        profile = self.entry.parent.parent / ("test-"+str(expected)+".json")
        profile.write_text(json.dumps(training_profile(value)), encoding="utf8")
        state = review(board, profile, live_parts=parts)
        row = state[2]["results"][NET]
        if expected == 2200:
            # The normal live desk strips write suggestions. Only this isolated
            # lab may expose the locally recalculated candidate.
            row["candidate"] = check(board, state[1])[NET].get("candidate") or {}
            if {f["code"] for f in row["findings"]} != {"SLOW"} or row.get("candidate", {}).get("ohm") != 1500:
                raise ValueError("教学工况不匹配，拒绝改值")
        elif row["findings"]:
            raise ValueError("副本读回有告警")
        return state, ctx, value

    def accept(self, result):
        self.snapshot, ctx, self.value = result
        self.live = (self.sid, ctx)
        self.version = secrets.token_hex(12)

    def call(self, req):
        op = req["op"]
        if self.attempted and not self.confirmed:
            raise ValueError("本次试验已中止，请退出后重新启动")
        if op == "scan":
            self.accept(self.read_state(1500 if self.confirmed else 2200))
            return dict(version=self.version, report=self.snapshot[2], lab=True, live=True,
                        source=f"X86 · {PAGE} · {self.value} · 仅限教学")
        if op in ("locate", "export", "ask") and not req.get("cloud") and not req.get("agent"):
            return super().call(req)
        if (op != "apply" or self.attempted or not self.snapshot or req.get("version") != self.version
                or req.get("net") != NET or req.get("confirm") is not True or req.get("rail") is not None):
            raise ValueError("仅允许确认一次当前教学副本中的 YR54 改值")
        self.attempted = True
        state, ctx, old = self.read_state(2200)
        if state != self.snapshot or self.live != (self.sid, ctx) or old != self.value:
            raise ValueError("写入前发现工程已变化")
        self.verify()
        changed = invoke(self.sid, WRITE, previous=old, next="1500", **ctx)
        if changed != "1500":
            raise ValueError("Source 未确认新值")
        self.close()
        self.open()
        reopened = self.read_state(1500)
        if reopened[0][0] != state[0]:
            raise ValueError("重开后网表连接发生变化")
        self.accept(reopened)
        self.confirmed = True
        after = self.snapshot[2]
        note = "教学副本 · 重开后 Source 与网表均为 1500 Ω。未更换料号，禁止用于生产。"
        self.record = dict(client=self.client, page=PAGE, net=NET, ref="YR54",
                           before=state[2]["results"][NET], after=after["results"][NET],
                           unchanged_networks=len(state[0]), reopened=True, warning=note)
        return dict(version=self.version, after=after, count=len(state[0]),
                    warning=note, path="隔离临时目录，退出时清理")


@contextmanager
def sample_lab():
    sample = ROOT.parent / "viewer_ref/samples/X86-PC-eprj3"
    if not sample.is_dir() or sample.is_symlink() or any(x.is_symlink() for x in sample.rglob("*")):
        raise ValueError("请先准备官方 X86 样例目录")
    health = call("doctor")
    if not health["connected"] or not health["versionMatch"]:
        raise ValueError("EDA 未连接或版本不匹配")
    bare = call("open", "--headless")["sessionId"]
    try:
        roots = invoke(bare, "return await eda.sys_FileSystem.getProjectsPaths()")
    finally:
        call("session", "close", "--session", bare, "--destroy")
    with tempfile.TemporaryDirectory(prefix="PinGuard-Lab-", dir=roots[0]) as tmp:
        dest = Path(tmp) / sample.name
        shutil.copytree(sample, dest, ignore=shutil.ignore_patterns("*.zip", "*.md"))
        lab = Lab(ROOT/"out", dest/"X86-PC-eprj3.eprj3", health["bridgeVersion"])
        try:
            lab.open()
            yield lab
        finally:
            lab.close()


if __name__ == "__main__":
    with sample_lab() as lab:
        server, url = serve(lab.out, desk=lab)
        print("关闭试验请在此按 Ctrl+C。", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
            with lab.lock:
                if lab.record:
                    lab.out.mkdir(exist_ok=True)
                    (lab.out/("lab-"+secrets.token_hex(5)+".json")).write_text(
                        json.dumps(lab.record, ensure_ascii=False, indent=2), encoding="utf8")
