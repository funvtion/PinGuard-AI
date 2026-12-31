"""Re-run real CLI commands and render an annotated, silent demo on Windows."""
import sys
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

board = sys.argv[1]
slides = []


def run(args):
    result = subprocess.check_output([sys.executable, "pinguard.py", *args])
    return json.loads(result)


def slide(title, caption, command, lines, note):
    slides.append((title, caption, command, lines, note))


def findings(row):
    return [i["code"]+"   "+i["evidence"] for i in row["findings"]]


x = run([board, "--net","SMB_DATA_RESUME","--parts"])
a = run([board,"examples/x86.json"])
r = x["parts"]["YR54"][0]
slide("这条总线，能直接放行吗？","硬件评审  /  嘉立创官方 X86 示例工程","$ python pinguard.py X86-PC-eprj3 --net SMB_DATA_RESUME --parts",
      ["SMB_DATA_RESUME", "     ".join(x["pins"]),f"YR54    {r['device']}    {r['value']}",r["sheet"]],
      "从 PCB 连接追到原理图。YR54 的阻值来自器件库。")
slide("资料不足，保留待核实项","Agent 决策  /  只报告能够核实的结论","$ python pinguard.py X86-PC-eprj3 examples/x86.json",
      [f"发现 {a['total_networks']} 个网络，选查 {a['reviewed']} 个",*findings(a["results"][x["net"]])],
      "还需核对 PCH 和 MOS 管的工作条件，不能据此判定整板通过。")
a = run(["examples/mixed.net","examples/mixed.json"])
slide("高电平裕量够，也可能过压","教学案例  /  把发送端切换到 5 V，接收端掉电","$ python pinguard.py examples/mixed.net examples/mixed.json",
      [*findings(a["results"]["UART"]),*findings(a["results"]["CLK"])[:2],*findings(a["results"]["IRQ"])],
      "检查电源时序、隔离和驱动方式。推挽冲突需要核对实际使能关系。")
trial = run(["examples/mixed.net","examples/mixed.json","--net","IRQ","--plan"])
ok, reject = trial["trials"]
slide("缺了上拉，应该接哪路电源？","Codex 调用试算工具  /  只在内存中修改网络拓扑","$ python pinguard.py examples/mixed.net examples/mixed.json --net IRQ --plan",
      ["IRQ    NO_PULL",f"VDD    3.3 V    {ok['ohm']} Ω    {ok['verified']['rise_ns']} ns",
       "USB    "+reject["reasons"][0]["evidence"],"保留 VDD 候选，排除 USB"],
      "模型根据告警选择试算，程序逐个验证候选。添加器件和布线仍需人工操作。")
s = run(["examples/v3","examples/slow.json"])["results"]["SDA"]
slide("为什么 SDA 上升太慢？","教学案例  /  开漏输出，3.3 V，10 kΩ，100 pF","$ python pinguard.py examples/v3 examples/slow.json",
      [*findings(s),"tr ≈ 0.8473 × R × C",f"允许范围    {s['range_ohm'][0]} – {s['range_ohm'][1]} Ω",f"候选    R1  →  {s['candidate']['ohm']} Ω"],
      "同时检查灌电流下限与上升时间上限。仅在确认后创建副本。")
with tempfile.TemporaryDirectory() as t:
    out = Path(t)/"fixed"
    c = run(["examples/v3","examples/slow.json","--net","SDA","--apply-copy",str(out)])
    v = run([str(out/"project"),str(out/"profile.json")])["results"]["SDA"]
    slide("写入副本，再从磁盘读回","教学案例  /  修改原理图 Value，重新检查网络","$ python pinguard.py examples/v3 examples/slow.json --net SDA --apply-copy fixed",
          [f"R1    10000 Ω  →  {c['change']['ohm']} Ω",f"上升时间    {s['rise_ns']} ns  →  {v['rise_ns']} ns",f"复验剩余提示    {len(v['findings'])}","原始工程保留    fixed/project + fixed/profile.json"],
          "计算值满足 300 ns 约束。料号、BOM、PCB 同步和实板波形仍需人工复核。")
slide("在 Codex 中复现","AI Agent 赛道  /  #嘉立创EDA AI生态热身赛","$ python -m unittest discover -s tests",
      ["打开 github.com/funvtion/PinGuard-AI","让 Codex 读取 skills/pinguard/SKILL.md","检查 examples/v3 和 examples/slow.json","复验命令    python pinguard.py fixed/project fixed/profile.json"],
      "仅按声明的工况审查。自动修改限于单个显式上拉阻值。")

def font(size,bold=False,mono=False):
    file = "consola.ttf" if mono else "msyhbd.ttc" if bold else "msyh.ttc"
    return ImageFont.truetype("C:/Windows/Fonts/"+file,size)


fps = 8
pipe = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1280x720","-r",str(fps),"-i","-","-c:v","libx264","-preset","fast","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart","docs/demo.mp4"], stdin=subprocess.PIPE)
for i,(title,caption,cmd,rows,note) in enumerate(slides):
    im=Image.new("RGB",(1280,720),"#0a192b")
    d=ImageDraw.Draw(im)
    def label(x,y,s,size=26,color="#edf6ff",bold=False,mono=False):
        f=font(size,bold,mono)
        assert d.textlength(s,font=f)<1225-x, s
        d.text((x,y),s,font=f,fill=color)
    mint="#5aebc4"
    label(65,35,"PIN GUARD   /   AI",24,mint,True)
    label(1080,35,f"0{i+1}   /   07",23)
    label(65,99,title,48,bold=True)
    label(68,177,caption,25,"#adbed3")
    d.rounded_rectangle((62,244,1218,574),22,"#122c44")
    label(94,272,cmd,22,mint,mono=True)
    d.line((94,318,1180,318),fill="#335369")
    label(65,620,note,24)
    for j in range(9*fps):
        frame=im.copy()
        d=ImageDraw.Draw(frame)
        for k,line in enumerate(rows):
            if j>=5+4*k:
                label(96,339+44*k,line,24,"#ffbd85" if line.startswith(("OVER","UNKNOWN","SLOW","BACK","CONFLICT","DRIVE","NO_PULL")) else "#edf6ff")
        d.rectangle((0,713,int(1280*(i+j/(9*fps))/len(slides)),719),fill=mint)
        pipe.stdin.write(frame.tobytes())
pipe.stdin.close()
assert pipe.wait()==0

