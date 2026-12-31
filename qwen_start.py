"""One public case, then an optional local PinGuard session."""
import os
import threading
import webbrowser
from queue import Queue

from model_api import QWEN_DEFAULT, advise, qwen_text_id, set_qwen_key
from studio import CASES, ROOT, propose, read, serve


def demo(send=None):
    board, data, report = read(*CASES["mixed"])
    plan = propose(board, data, "IRQ")
    for trial in plan["trials"]:
        trial["volts"] = data["rails"][trial["rail"]]
    return advise("IRQ", report["results"]["IRQ"], plan,
                  "IRQ 可以上拉到 5 V 吗？请给出符合要求的替代方案。", send=send)


def main():
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("PinGuard · STM32 全工程验证（千问北京）")
    box = ttk.Frame(root, padding=22)
    box.pack(fill="both", expand=True)
    box.columnconfigure(0, weight=1)
    ttk.Label(box, text="STM32 全工程调度验证", font=("Microsoft YaHei", 14)).grid(sticky="w")
    ttk.Button(box, text="在浏览器查看免费额度与用尽即停设置", command=lambda:
               webbrowser.open("https://platform.qianwenai.com/home/benefits")).grid(sticky="w", pady=10)
    ttk.Label(box, text="有剩余额度的千问文本模型 ID（与权益页完全一致，含版本号）").grid(sticky="w")
    model = ttk.Entry(box, width=64)
    model.insert(0, QWEN_DEFAULT)
    model.grid(sticky="ew", pady=6)
    ttk.Label(box, text="北京地域 API Key（仅本次运行使用，不写入文件）").grid(sticky="w")
    key = ttk.Entry(box, show="*")
    key.grid(sticky="ew", pady=6)
    key.insert(0, os.getenv("DASHSCOPE_API_KEY", ""))
    confirm = tk.BooleanVar()
    for entry in (model, key):
        entry.bind("<KeyRelease>", lambda event: confirm.set(False))
    check = ttk.Checkbutton(box, variable=confirm, text="我已确认此账号和模型有有效免费额度，且已在平台开启免费额度用尽即停")
    check.grid(sticky="w", pady=6)
    status = tk.StringVar(value="程序无法读取账号权益。未开启平台保护可能产生费用。")
    results = Queue()
    server = None

    def run(project_test):
        try:
            if project_test:
                from tools.qwen_run import run as verify
                results.put(verify(ROOT / "out"))
            else:
                results.put(demo())
        except ValueError as exc:
            results.put(str(exc))
        except Exception:
            results.put("测试未完成，请检查本机网络和案例文件。")

    def poll():
        if results.empty():
            root.after(150, poll)
            return
        result = results.get()
        if isinstance(result, str):
            status.set(result)
            for widget in (model, key, check, test, direct, audit):
                widget.configure(state="normal")
            confirm.set(False)
            return
        if "folder" in result:
            status.set(result["message"])
            folder.configure(state="normal",command=lambda: webbrowser.open(result["folder"].as_uri()))
            launch.configure(state="normal")
            return
        usage = result.get("usage") or {}
        status.set(f"已收到回复  ·  {result['model']}  ·  Token 合计 {usage.get('total_tokens', '未报告')}\n"
                   + result["reply"] + "\n\n工作台运行时请保留本窗口。关闭窗口可结束服务。")
        launch.configure(state="normal")

    def start(test_first=True, project_test=False):
        name = model.get().strip()
        if not qwen_text_id(name):
            status.set("请选千问文本对话模型。Audio / TTS 语音合成模型不能用于审查问答。")
            return
        if not key.get().strip() or not confirm.get():
            status.set("请填写准确的千问文本模型 ID 和密钥，核对权益后勾选确认。")
            return
        os.environ.update(PINGUARD_PROVIDER="qwen", PINGUARD_MODEL=name,
                          PINGUARD_FREE_CONFIRMED=name)
        set_qwen_key(key.get().strip())
        for widget in (model, key, check, test, direct, audit):
            widget.configure(state="disabled")
        if not test_first:
            status.set("已跳过公开案例。请在工作台勾选模型及 Agent。运行时请保留本窗口。")
            launch.configure(state="normal")
            open_desk()
            return
        status.set("正在向千问北京接口发送一次公开 IRQ 案例…")
        if project_test:
            status.set("正在验证公开 STM32 案例。最多一次请求，完成前请保留窗口。")
        threading.Thread(target=run,args=(project_test,),daemon=True).start()
        root.after(150, poll)

    def open_desk():
        nonlocal server
        if not server:
            server, url = serve(ROOT / "out")
            threading.Thread(target=server.serve_forever, daemon=True).start()
            launch.configure(command=lambda: webbrowser.open(url))
            webbrowser.open(url)

    ttk.Label(box, text="仅发送公开问题、匿名序号和告警码。只录工作台网页，录制不可用时仍执行验证。",wraplength=500).grid(sticky="w")
    audit = ttk.Button(box, text="验证 STM32 全工程并录屏（1 次请求）",command=lambda:start(project_test=True))
    audit.grid(sticky="ew",pady=8)
    direct = ttk.Button(box, text="直接打开工作台（不发送测试请求）", command=lambda: start(False))
    direct.grid(sticky="ew", pady=6)
    test = ttk.Button(box, text="仅测试 IRQ 问答（1 次请求）", command=start)
    test.grid(sticky="ew", pady=6)
    ttk.Label(box, textvariable=status, wraplength=500, justify="left").grid(sticky="w", pady=10)
    launch = ttk.Button(box, text="打开 PinGuard 工作台", state="disabled", command=open_desk)
    launch.grid(sticky="ew")
    folder=ttk.Button(box,text="打开本轮验证目录",state="disabled")
    folder.grid(sticky="ew",pady=5)
    root.mainloop()
    if server:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
