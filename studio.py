"""Local, token-protected PinGuard review desk. Run python studio.py."""
import argparse
import json
import os
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from model_api import advise, model_name, urlopen
from datasheet import scan as scan_pdf, confirmed
from copy import deepcopy

import editor
from project_review import project
from review_agent import review as agent_review
from board import read_board
from plan import propose
from pullup import add_pull
from repair import repair, resistor
from report import render
from rules import check
from schematic import inspect_parts

ROOT = Path(__file__).resolve().parent
EX = ROOT / "examples"
CASES = {c: (EX / ("v3" if c == "slow" else c+".net"), EX / (c+".json"))
         for c in ("slow","mixed","unknown","clean","nucleo","nucleo-fixed")}
CASES["nucleo-ack"] = (EX/"nucleo-fixed.net", EX/"nucleo-ack.json")
CASES["x86"] = (ROOT.parent/"viewer_ref/samples/X86-PC-eprj3", EX/"x86.json")


def read(src, profile):
    return review(read_board(src),profile,src)


def review(board,profile,src=None,live_parts=None):
    data = json.loads(profile.read_text(encoding="utf-8-sig"))
    rows = check(board, data)
    v3 = src is not None and (src.is_dir() or src.suffix == ".eprj3")
    refs = {pin.rsplit(".",1)[0] for row in rows.values() for pin in row["pins"]}
    parts = inspect_parts(src, refs) if v3 else {}
    if src is not None and src.suffix.lower()==".net":
        parts=editor.component_values(src.read_text(encoding="utf-8-sig"))
    if live_parts is not None:
        parts={r:live_parts[r] for r in refs if r in live_parts}
    for name,row in rows.items():
        spec = data["signals"][name]
        row["unprofiled"] = [pin for pin in row["pins"] if not spec["pins"].get(pin)]
        row["references"] = {pin:a["source"] for pin,a in spec["pins"].items()
                             if a.get("source") and ("operating_max" in a or profile.stem in ("nucleo","nucleo-fixed","nucleo-ack"))}
        row["limit"] = spec.get("rise_ns")
        row["pf"] = spec.get("pf")
        row["pulls"] = []
        for pin in row["pins"]:
            a = spec["pins"].get(pin,{})
            if a.get("role") != "pull":
                continue
            ref = pin.rsplit(".",1)[0]
            part = parts.get(ref,[])
            value = part[0].get("value") if len(part)==1 else None
            rail = next((n for n,p in board.items() if a.get("other") in p),None)
            row["pulls"].append(dict(ref=ref, rail=rail, ohm=a.get("ohm"), value=value))
            if v3 or live_parts is not None or ref in parts:
                try:
                    same = resistor(value) == a.get("ohm")
                except ValueError:
                    same = False
                if not same:
                    row["findings"].append(dict(code="VALUE",evidence=f"{ref} 工程阻值 {value} 与档案无法匹配",action="先核对工程与档案"))
                if not same or part[0].get("inherited"):
                    row.pop("candidate",None)
        if not v3:
            row.pop("candidate",None)
    return board,data,dict(total_networks=len(board), reviewed=len(set(board)&set(rows)), results=rows,parts=parts)


def explain(name, row, plan, question, cloud):
    facts = [f'{f["evidence"]}。{f["action"]}。' for f in row["findings"]]
    if "range_ohm" in row:
        lo,hi = row["range_ohm"]
        facts.append(f"上拉范围 {lo}–{hi} Ω。")
    if "candidate" in row:
        facts.append(f'建议在副本试用 {row["candidate"]["ohm"]} Ω，再读回校验。')
    for t in plan.get("trials",[]):
        if t["accepted"] and t["ohm"]==row.get("candidate",{}).get("ohm"):
            continue
        facts.append(f'{t["rail"]} 可试用 {t["ohm"]} Ω。' if t["accepted"] else
                     f'{t["rail"]} 未通过：'+"、".join(dict.fromkeys(i["evidence"] for i in (t["reasons"] if "reasons" in t else t["verified"]["findings"])))+"。")
    facts.extend(plan.get("translator_review",[]))
    if not cloud:
        return " ".join(facts) or "当前声明工况下未发现异常。请核对未建模的时序与实际波形。"
    return advise(name,row,plan,question,send=urlopen)["reply"]


def modification_state(src, profile):
    root = src.parent if src.is_file() and src.suffix == ".eprj3" else src
    files = [profile]
    if root.is_dir():
        files.extend(root.glob("pcb/**/*.epcb2"))
        files.extend(root.glob("sch/**/*.esch2"))
    else:
        files.append(src)
    return sorted((str(f),f.stat().st_mtime_ns,f.stat().st_size) for f in files)


class Desk:
    def __init__(self, out):
        self.out = out
        self.snapshot = None
        self.live = None
        self.pending = None
        self.version = None
        self.lock = threading.Lock()

    def call(self, req):
        op = req["op"]
        if op == "browse":
            import tkinter as tk
            from tkinter import filedialog
            win = tk.Tk()
            win.withdraw()
            win.attributes("-topmost",True)
            try:
                types = "*.json" if req["field"]=="profile" else "*.eprj3 *.epcb2 *.net"
                if req["field"]=="datasheet":
                    types="*.pdf"
                return dict(path=filedialog.askopenfilename(parent=win,filetypes=[("PinGuard",types)]))
            finally:
                win.destroy()
        if op=="sessions":
            return dict(windows=editor.sessions())
        if op=="scan" and req["case"]=="live":
            session=req.get("session")
            if not session or session not in {s["id"] for s in editor.sessions()}:
                raise ValueError("请刷新窗口列表并选择已打开的 EDA 窗口")
            profile=Path(req["profile"]).resolve()
            if profile.suffix.lower()!=".json" or not profile.is_file():
                raise ValueError("请选择对应的 JSON 引脚档案")
            pins,context=editor.capture(session)
            state=review(pins,profile,live_parts=context.pop("parts"))
            if req.get("compare"):
                pcb=Path(req["compare"]).resolve()
                if not pcb.is_dir() and pcb.suffix.lower() not in (".epcb2",".eprj3"):
                    raise ValueError("请选择 PCB 或 V3 工程")
                delta=editor.compare(pins,read_board(pcb))
                for side in ("schematic_only","pcb_only"):
                    delta[side]=[dict(net=r["net"],count=len(r["pins"]),sample=r["pins"][:6]) for r in delta[side]]
                state[2]["comparison"]=delta
            self.version=secrets.token_hex(12)
            self.live=(session,context)
            self.src,self.profile,self.snapshot=None,profile,state
            return dict(version=self.version,report=state[2],source="编辑器 · "+context["page"],
                        live=True,model=model_name(),agent=os.getenv("PINGUARD_PROVIDER")=="qwen")
        if op == "scan":
            if req["case"] == "custom":
                if not req.get("source") or not req.get("profile"):
                    raise ValueError("请选择工程和 JSON 档案")
                source,profile = Path(req["source"]).resolve(), Path(req["profile"]).resolve()
                if profile.suffix.lower() != ".json":
                    raise ValueError("档案须为 JSON")
            else:
                source,profile = CASES[req["case"]]
            if not source.exists():
                raise ValueError("未找到工程，请按 README 下载官方示例或导入本地文件")
            stamp=modification_state(source,profile)
            state = read(source,profile)
            if modification_state(source,profile)!=stamp:
                raise ValueError("工程正在写入，请保存完成后重试")
            self.live=None
            self.stamp=stamp
            self.src,self.profile,self.snapshot = source,profile,state
            self.version = secrets.token_hex(12)
            return dict(version=self.version,report=state[2],source=source.name,can_add=source.suffix.lower()==".net",
                        model=model_name(),agent=os.getenv("PINGUARD_PROVIDER")=="qwen")
        if self.snapshot is None or req.get("version")!=self.version:
            raise ValueError("审查快照已失效，请重新检查")
        board,data,report = self.snapshot
        if self.live and op in ("apply","changed"):
            raise ValueError("编辑器连接仅用于检查和定位，请重新读取")
        if op=="changed":
            return dict(changed=self.stamp!=modification_state(self.src,self.profile))
        if op=="export":
            overview=getattr(self,"project_snapshot",None)
            if overview and overview[0]==self.version:
                return dict(html=render(dict(report,overview=overview[1])))
            return dict(html=render(report))
        if op=="project":
            question=req.get("question","")
            if not isinstance(question,str) or len(question)>1200:
                raise ValueError("工程问题请限制在 1200 字以内")
            if not self.live and self.stamp!=modification_state(self.src,self.profile):
                raise ValueError("工程或档案已变化，请重新检查")
            if self.live:
                pins,context=editor.capture(self.live[0])
                parts=context.pop("parts")
                if (context!=self.live[1] or pins!=board or
                        review(pins,self.profile,live_parts=parts)!=self.snapshot):
                    raise ValueError("编辑器或档案已变化，请重新检查")
            result=project(board,data,report,question,req.get("project_cloud") is True,send=urlopen)
            self.project_snapshot=(self.version,result)
            return result
        net = req["net"]
        row = report["results"][net]
        if op=="datasheet":
            if self.live or self.src is None:
                raise ValueError("请在文件模式中提取参数")
            pin=req["pin"]
            attrs=data["signals"][net]["pins"].get(pin,{})
            if pin not in row["pins"] or attrs:
                raise ValueError("仅允许为没有档案的端点补充输入参数")
            self.pending=None
            result=scan_pdf(req["file"],float(req["vcc"]))
            self.pending=(self.version,net,pin,result)
            return result
        if op=="confirm_sheet":
            pin=req["pin"]
            if not self.pending or self.pending[:3]!=(self.version,net,pin) or req.get("confirm") is not True:
                raise ValueError("请重新提取并确认当前引脚")
            if not self.live and self.stamp!=modification_state(self.src,self.profile):
                raise ValueError("文件已改变，请重新检查")
            if self.live:
                raise ValueError("请在文件模式中生成新档案")
            profile=deepcopy(data)
            profile["signals"][net]["pins"][pin]=confirmed(self.pending[3])
            checked=check(board,profile)
            self.out.mkdir(exist_ok=True,parents=True)
            target=self.out/("profile-"+secrets.token_hex(6)+".json")
            with target.open("x",encoding="utf8") as stream:
                json.dump(profile,stream,ensure_ascii=False,indent=2,allow_nan=False)
            self.pending=None
            return dict(path=str(target),source=str(self.src),result=checked[net])
        if op=="locate" and self.live:
            ref=req["ref"]
            if ref not in {p.rsplit(".",1)[0] for p in row["pins"]}:
                raise ValueError("器件不属于当前网络")
            focus=editor.locate(*self.live,ref)
            try:
                focus["image"]=editor.preview(*self.live)
            except (ValueError,OSError):
                focus["image"]=None
            return focus
        if op=="ask":
            q = req["question"].strip()
            if not q or len(q)>1200:
                raise ValueError("请输入 1 至 1200 字的问题")
            if req.get("agent") is True:
                if req.get("cloud") is not True:
                    raise ValueError("请先确认允许向千问发送数据")
                if not self.live and self.stamp!=modification_state(self.src,self.profile):
                    raise ValueError("文件已变化，请重新检查")
                return agent_review(board,data,net,row,q,send=urlopen)
            hits = [n for n in report["results"] if n.casefold() in q.casefold()]
            if hits:
                net = max(hits,key=len)
                row = report["results"][net]
            plan = {} if any(f["code"]=="VALUE" for f in row["findings"]) else propose(board,data,net)
            for t in plan.get("trials",[]):
                t["volts"]=data["rails"][t["rail"]]
            return dict(net=net,plan=plan,reply=explain(net,row,plan,q,req.get("cloud")))
        if op=="add_pull" and req.get("confirm") is True and not self.live:
            if self.stamp!=modification_state(self.src,self.profile) or read(self.src,self.profile)!=self.snapshot:
                raise ValueError("工程或档案已变化，请重新检查")
            dest=self.out/("pull-"+secrets.token_hex(5))
            change=add_pull(self.src,data,net,req["rail"],dest,expected=board)
            self.src,self.profile=dest/"review.net",dest/"profile.json"
            self.snapshot=read(self.src,self.profile)
            self.stamp=modification_state(self.src,self.profile)
            self.version=secrets.token_hex(12)
            return dict(version=self.version,path=str(dest),after=self.snapshot[2],warning=change["warning"])
        if op=="apply" and req.get("confirm") is True and row.get("candidate"):
            if read(self.src,self.profile)!=self.snapshot:
                raise ValueError("工程或参数已变化，请重新检查")
            dest=self.out/("review-"+secrets.token_hex(5))
            change=repair(self.src,data,net,dest)
            after=read(dest/"project",dest/"profile.json")[2]
            if after["results"][net]["findings"]:
                raise ValueError("副本读回未通过，请检查 "+str(dest))
            self.version=secrets.token_hex(12)
            self.snapshot=read(dest/"project",dest/"profile.json")
            self.src,self.profile=dest/"project",dest/"profile.json"
            self.stamp=modification_state(self.src,self.profile)
            return dict(after=after,version=self.version,warning=change["warning"],path=str(dest))
        raise ValueError("该操作不可用，请核对候选和确认状态")


def serve(out,port=0,desk=None):
    token=secrets.token_urlsafe(32)
    if desk is None:
        desk=Desk(out)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def send(self,status,body,mime="application/json"):
            raw = body if isinstance(body,bytes) else json.dumps(body,allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            types={"/":"text/html","/app.js":"text/javascript","/app.css":"text/css"}
            if self.path not in types:
                return self.send(404,{})
            self.send(200,(ROOT/"web"/("index.html" if self.path=="/" else self.path[1:])).read_bytes(),types[self.path])

        def do_POST(self):
            if (self.path!="/api" or self.headers.get("X-PinGuard")!=token or
                    self.headers.get("Origin")!=origin or self.headers.get("Host")!=origin[7:]):
                return self.send(403,{})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<32768:
                    raise ValueError("请求大小无效")
                payload=json.loads(self.rfile.read(size))
                with desk.lock:
                    answer=desk.call(payload)
                self.send(200,answer)
            except Exception as exc:
                self.send(400,dict(error=str(exc)))
    server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    origin=f"http://127.0.0.1:{server.server_port}"
    return server,origin+"/#"+token


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--out",type=Path,default=ROOT/"out")
    args=parser.parse_args()
    server,url=serve(args.out.resolve())
    print(url,flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    server.serve_forever()

