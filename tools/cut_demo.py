"""Make a captioned cut of the archived session. Timecodes belong to this take."""
import subprocess
from pathlib import Path
import imageio_ffmpeg

root = Path(__file__).resolve().parents[1]
out = root/"out"
out.mkdir(exist_ok=True)
ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,Microsoft YaHei,41,&H00FEFCF2,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,2,10,10,26,1
Style: Chapter,Microsoft YaHei,31,&H00DAE663,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,48,10,15,1
Style: Tag,Microsoft YaHei,28,&H00E8D7C5,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,9,10,48,17,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


def stamp(t):
    return f"0:{int(t//60):02}:{t%60:05.2f}"


def caption(start,end,style,text):
    return f"Dialogue: 0,{stamp(start)},{stamp(end)},{style},,0,0,0,,{text}\n"


for a,b,label in [(0,5,"01    IRQ 缺少上拉    /    本地规则 · 工作台实录"),
                  (5,16,"02    千问 Agent    /    IRQ 方案比较 · 用户实测截图"),
                  (16,24,"03    网表副本    /    本地规则 · 工作台实录"),
                  (24,60,"04    嘉立创 EDA 专业版    /    X86 隔离副本 · 工作台实录 · 等待已剪短")]:
    ass += caption(a,b,"Chapter","PinGuard AI      |      "+label)
ass += caption(0,60,"Tag","#嘉立创EDA AI生态热身赛")
for a,b,text in [
 (0,5,"IRQ 缺少上拉。能直接用板上的 5 V 电源吗？"),
 (5,10,"两个端点都只能耐受 3.6 V。改用 3.3 V 和 2.2 kΩ 上拉。"),
 (10,16,"模型把下限写成了 969 Ω。按本地计算，整欧范围是 970–4425 Ω。"),
 (16,19.5,"用户确认后，副本网表新增 R1，一端接 IRQ，另一端接 VDD。"),
 (19.5,24,"读回计算为 149.125 ns，低于 300 ns。其余三条信号仍有六项告警。"),
 (24,29.4,"切换到真实编辑器。给 X86 样例施加 180 pF 教学负载，仅测试 YR54。"),
 (29.4,34.2,"定位 YR54，查看嘉立创 EDA 返回的原理图画布。"),
 (34.2,38,"本地规则复算上升时间，建议将 2.2 kΩ 改为 1.5 kΩ。"),
 (38,41.4,"确认仅修改临时副本的 Value，料号和 PCB 保持不变。"),
 (41.4,44.5,"等待落盘和画布同步，再关闭并重新打开副本。此处等待已剪短。"),
 (44.5,51.6,"重开后读到 1.5 kΩ。上升时间从 335.531 ns 降到 228.771 ns。"),
 (51.6,56,"重新导出网表，逐网对比，1,103 个网络的端点均未改变。"),
 (56,60,"结果仅适用于教学工况。实际选型、料号和板上波形仍需工程确认。")]:
    ass += caption(a,b,"Caption",text)
(out/"demo.ass").write_text(ass,encoding="utf-8-sig")
cmd = [imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y"]
cmd += ["-i","docs/datasheet.mp4","-loop","1","-framerate","25","-t","11",
        "-i","evidence/irq-agent-session.png","-i","docs/lab-reopen.mp4"]
scale = "scale=1920:914:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:68:color=0x0D263A,setsar=1,fps=25,format=yuv420p"
filters=["[0:v]split=2[irq][fix]",f"[irq]trim=start=18.16:end=23.16,setpts=PTS-STARTPTS,{scale}[v0]",
         f"[1:v]{scale}[v1]",f"[fix]trim=start=22.76:end=30.76,setpts=PTS-STARTPTS,{scale}[v2]"]
filters.append("[2:v]split=4[a][b][c][d]")
for i,(src,start,end) in enumerate([("a",5.8,11.2),("b",13.9,29),("c",69.9,77),("d",81.9,90.16)],3):
    filters.append(f"[{src}]trim=start={start}:end={end},setpts=PTS-STARTPTS,{scale}[v{i}]")
filters.append("".join(f"[v{i}]" for i in range(7))+"concat=n=7:v=1:a=0,ass=out/demo.ass[final]")
subprocess.run(cmd+["-filter_complex",";".join(filters),"-map","[final]","-an","-c:v","libx264",
                    "-preset","veryfast","-crf","16","-movflags","+faststart","docs/competition.mp4"],cwd=root,check=True)
