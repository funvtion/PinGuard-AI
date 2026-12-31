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


for a,b,label in [(0,27.56,"01    Qwen4-Max    /    STM32 接口审查 · 实际调度"),
                  (27.56,36,"02    STM32 修正对照    /    本地复算 · 预设样例"),
                  (36,72,"03    嘉立创 EDA 专业版    /    X86 隔离副本 · 本地实录 · 等待已剪短")]:
    ass += caption(a,b,"Chapter","PinGuard AI      |      "+label)
ass += caption(0,72,"Tag","#嘉立创EDA AI生态热身赛")
for a,b,text in [
 (0,3.8,"STM32 接上 EEPROM，哪条信号线会过压？"),
 (3.8,7.96,"本地规则先查端点。只把问题、序号和告警码发给千问。"),
 (7.96,12.52,"一次请求，195 Token。千问选中三条信号，PinGuard 逐条比较。"),
 (12.52,16.12,"SDA 上拉到 5 V，超过 EEPROM 的 4.3 V 极限，上升也过慢。"),
 (16.12,19.28,"A0 对应 PA0，5 V 输入超过 4.0 V 极限。"),
 (19.28,23.2,"SCL 的 10 kΩ 上拉使上升时间达到 847.3 ns，超出 300 ns。"),
 (23.2,27.56,"三条信号共四项提示。电源和地未作为信号审查。"),
 (27.56,32,"切换至修正对照。SDA 用 2.7 kΩ 上拉至 3.3 V，复算 183.017 ns。"),
 (32,36,"单独检查 EEPROM 反向应答，声明工况内未见告警。"),
 (36,41.4,"独立试验：在 X86 样例副本上给 YR54 设置 180 pF 教学负载。"),
 (41.4,46.2,"定位 YR54，查看嘉立创 EDA 返回的原理图画布。"),
 (46.2,50,"本地规则复算上升时间，建议将 2.2 kΩ 改为 1.5 kΩ。"),
 (50,53.4,"确认仅修改临时副本的 Value，料号和 PCB 保持不变。"),
 (53.4,56.5,"等待落盘和画布同步，再关闭并重开副本。等待已剪短。"),
 (56.5,63.6,"读回 1.5 kΩ。上升时间从 335.531 ns 降到 228.771 ns。"),
 (63.6,68,"重新导出网表，逐网对比，1,103 个网络的端点均未改变。"),
 (68,72,"结果仅适用于教学工况，实际选型和板上波形仍需工程确认。")]:
    ass += caption(a,b,"Caption",text)
(out/"demo.ass").write_text(ass,encoding="utf-8-sig")
cmd = [imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y"]
cmd += ["-i","docs/qwen-dispatch.mp4","-i","docs/nucleo.mp4","-i","docs/lab-reopen.mp4"]
scale = "scale=1920:914:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:68:color=0x0D263A,setsar=1,fps=25,format=yuv420p"
filters=[f"[0:v]{scale}[v0]",f"[1:v]trim=start=16.24:end=24.68,setpts=PTS-STARTPTS,{scale}[v1]"]
filters.append("[2:v]split=4[a][b][c][d]")
for i,(src,start,end) in enumerate([("a",5.8,11.2),("b",13.9,29),("c",69.9,77),("d",81.9,90.16)],2):
    filters.append(f"[{src}]trim=start={start}:end={end},setpts=PTS-STARTPTS,{scale}[v{i}]")
filters.append("".join(f"[v{i}]" for i in range(6))+"concat=n=6:v=1:a=0,ass=out/demo.ass[final]")
subprocess.run(cmd+["-filter_complex",";".join(filters),"-map","[final]","-an","-c:v","libx264",
                    "-preset","veryfast","-crf","16","-movflags","+faststart","docs/competition-agent.mp4"],cwd=root,check=True)
