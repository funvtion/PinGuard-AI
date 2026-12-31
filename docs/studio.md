# PinGuard 本地工作台

## 启动

Windows 双击仓库根目录的 **启动工作台.cmd**，或在仓库运行 `python studio.py`。Python 3.10+，工作台本身只依赖标准库。默认浏览器会打开随机本机端口，终端按 Ctrl+C 退出。无自动打开需求可运行 `python studio.py --no-browser` 并打开终端打印的完整地址。请勿分享带访问令牌的地址。一次启动使用一个工作标签页。

![修复前后读回画面](workbench.png)

## 操作顺序

1. 从顶部选择教学案例、官方 X86 样例或导入本地工程。官方样例需先按 [README](../README.md) 下载到仓库旁的 viewer_ref。手动导入可填绝对路径或使用文件选择器（需 tkinter），并指定引脚 JSON 档案。目录路径也可直接粘贴。
2. 选择网络查看裕量、风险和器件来源。输入“IRQ 可以上拉到 5 V 吗？”会定位 IRQ，比较档案中实际连接的电源。在本地模式下助手按网络名匹配并返回固定规则计算的说明，未提及网络时使用当前选择。通用问答需另外配置模型。
3. 点击“导出报告”下载可搜索的 HTML。工作台只检查已声明工况，读入数不等于检查数。样例与实际设计必须使用不同的电气档案。
4. SDA 教学片段中，点击“创建修复副本”，核对阻值后确认。每次写到 out/review-随机编号，输出目录可用 `--out` 指定，必须在源工程之外。界面重新解析副本并显示局部连接示意和计算结果。重新检查返回原件。图形依据网络绘制，未复刻 EDA 页面的几何布局。
5. 当前修改范围限于单个显式上拉电阻。档案与阻值不一致、来源是继承库值、工程在审核后变化或没有安全候选时停止。请在 EDA 中人工核对工程副本、型号、BOM 和 PCB，不应直接用于生产。

## 联动 EDA

推荐使用 [直接连接编辑器](editor.md)。工作台已通过专业版 4.1.148 实测，支持读取当前原理图、定位和预览。以下为文件模式的备选方式。


- **文件监看**。导入本地工程后勾选“保存后自动检查”，工作台每 3 秒查看相关 PCB、原理图和档案的大小与修改时间。保存后会重新计算并清空旧对话。正在输入、确认改版或查看复验副本时暂不刷新。只改原理图连接时还需要同步到 PCB，或导出新的网表。检测到写入中途变化请待保存结束后重新检查。
- **当前原理图导出**。在支持扩展 API 的嘉立创 EDA 专业版中打开目标原理图，等待画布稳定。在具有 eda 上下文的扩展执行环境中运行 [导出脚本](../tools/export-active.js)，保存 PinGuard.net，在工作台导入，之后可覆盖同一份导出文件触发检查。该脚本使用官方 [getNetlistFile](https://prodocs.lceda.cn/cn/api/reference/pro-api.sch_manufacturedata.getnetlistfile.html) 与 [saveFile](https://prodocs.lceda.cn/cn/api/reference/pro-api.sys_filesystem.savefile.html)。独立导出脚本的保存对话框仅用模拟宿主测试。不读取未保存画布的实时变化。

## 输入资料与上拉网表

参见 [PDF 提取、确认与网表复验](datasheet.md)。

## 可选模型问答

在启动前配置兼容 Chat Completions 的服务，例如 PowerShell 下的本地服务。将模型名替换为已安装的真实模型。

```powershell
$env:PINGUARD_CHAT_URL = "http://127.0.0.1:8000/v1/chat/completions"
$env:PINGUARD_MODEL = "你的模型名称"
python studio.py
```

如服务需要授权，由本机环境提供 PINGUARD_KEY。请勿在源码、截图或聊天中暴露密钥。只有勾选发送选项后才会请求配置的服务。每次发送当前问题、选中网络名、该网络审查结果及试算数据，不发送完整工程或对话历史。模型只能给出文字说明，不能调用写入。界面模型适配器采用模拟响应测试，未计入厂商实测数量。原有 [Codex Skill](agent.md) 仍可独立使用。

### 火山方舟

可显式选择方舟，通过本地 ARK_API_KEY 环境变量授权。将 PINGUARD_MODEL 设为账号已经开通且支持非思考模式的文本模型 ID 或推理接入点。此设置仅对当前终端有效。

```powershell
$env:PINGUARD_PROVIDER = "ark"
$env:PINGUARD_MODEL = "已开通的模型或接入点ID"
python studio.py
```

发送前需在界面勾选模型选项。可能产生调用费用。每个问题最多发送一次，不自动重试。发送的网络证据可能包含来源文件名，请先确认有权分享。方舟密钥仅用于固定官方地址，不跟随重定向。遇到 ModelNotOpen 请核实账号权限，模型列表中的 Published 仅代表已发布。尚未获得该服务的成功推理结果，不计入赛事已验证厂商。

## 验证

```sh
python -m unittest discover -s tests
node --test tests/bridge.test.cjs
python -m pip install playwright imageio-ffmpeg
python -m playwright install ffmpeg
python tools/walkthrough.py
```

浏览器测试使用已安装的 Edge，模拟导入、改动档案、下载、提问及确认。加 --record 运行录制分支，将真实窗口画面写到 docs/workbench.mp4，替换已有视频。发布前注意检查界面中的路径。
