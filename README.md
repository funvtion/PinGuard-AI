# PinGuard AI · 引脚电气兼容性审查助手

#嘉立创EDA AI生态热身赛

**AI Agent 赛道 · 嘉立创 EDA 专业版**　[演示视频](docs/video.md) · [目标验收表](docs/acceptance.md) · [模型验证记录](docs/agent.md) · [赛事官网](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)

一条 UART 线的逻辑高电平裕量可以为正，同时接收端已经过压。PinGuard 让 Codex 沿实际网络核对端点，分别检查逻辑门限、耐压、掉电、驱动和开漏上拉。模型选择检查、试算或副本修改工具，Python 返回可复算的证据。资料不足时标为待核实。

## 参赛实录

[72 秒字幕版](docs/competition-agent.mp4) · [直接下载 MP4](https://raw.githubusercontent.com/funvtion/PinGuard-AI/main/docs/competition-agent.mp4) · [千问原始工作台录屏](docs/qwen-dispatch.mp4) · [实测报告](evidence/qwen-dispatch/report.html) · [调度记录](evidence/qwen-dispatch/dispatch.json)

Qwen4-Max 用一次请求选择三个候选，PinGuard 在本机执行比较。用 `python tools/verify_dispatch.py evidence/qwen-dispatch` 复核本轮记录，无需密钥。视频后半段的 X86 教学改值由独立的离线工具执行。

## 千问自动验证与录屏

[启动千问工作台](启动千问工作台.cmd)，核实权益后选择“验证 STM32 全工程并录屏”。最多一次公开案例请求，工作台会分别记录模型选择、本地执行和回退情况。录屏依赖及本地核验见[一键验证说明](docs/studio.md#一键验证千问调度)。无需 Key 时可直接观看下方本地实录。

## 一句话审查工程

选择“STM32 · NUCLEO-F103RB 外接故障”，输入“帮我检查整块板的过压和上拉风险”。所有已声明信号先由本地规则审查，工具模式可将候选的匿名序号和告警码交给千问选择试算对象。缺档案的网络另列。点击“导出报告”保留带证据的 HTML。

[操作录屏](docs/nucleo.mp4) · [故障报告](evidence/nucleo.html) · [修正对照](evidence/nucleo-fixed.html) · [反向应答](evidence/nucleo-ack.html) · [参数来源与限制](docs/nucleo.md)

```sh
python pinguard.py examples/nucleo.net examples/nucleo.json --project
python tools/check_nucleo.py
```

## 评审快速入口

- 下载并解压后双击 [打开演示.html](打开演示.html)，可离线观看[72 秒字幕短片](docs/competition-agent.mp4)和[90 秒编辑器联动全程](docs/lab-reopen.mp4)。
- 安装 Python 3.11 后运行 `python tools/verify_irq.py` 或双击“复验IRQ副本.cmd”。无需模型密钥，核对原网、候选、网表副本、阻值及剩余告警。
- [千问试用与人工复核](docs/agent.md)记录了真实回答中的取整错误。Agent 只选检查工具，副本写入由用户确认。另有[隔离样例试验](docs/editor.md)在嘉立创 EDA 中修改 YR54，关闭副本再打开，核对 Source、导出网表和全部连接。

## 从手册补充参数，生成上拉网表草案

[31 秒操作录像](docs/datasheet.mp4) · [实测参数及复现步骤](docs/datasheet.md)

运行 `python -m pip install -r requirements-pdf.txt` 安装可选依赖。选择“缺少参数 · UART”后，可从本地 PDF 提取输入门限、推荐上限、绝对最大值与电流候选。逐项核对后另存档案复查。选择“多故障”中的 IRQ，可试算电源并生成带新增电阻的独立评审网表。

## 直接连接嘉立创 EDA

[编辑器联调录屏](docs/live.mp4) · [操作方法与隔离改值试验](docs/editor.md) · [实测结果](evidence/editor.json)

在嘉立创 EDA 专业版激活原理图页，在工作台选择“连接嘉立创 EDA 当前原理图”，选窗口和 JSON 档案，点击“重新检查”。选择对照板可以核对整板网络。点击“定位”可直接选中当前页器件，并读取编辑器真实画布。工作台的实时连接不写入原工程。

![在 X86 测试副本上选中 YR54 并回显真实画布](docs/live.png)

## 打开可视化工作台

Windows 双击 **启动工作台.cmd**，或在仓库根目录运行 `python studio.py`。选择多故障案例，提问“IRQ 可以上拉到 5 V 吗？”，再切换到 SDA 案例查看修复前后的连接及重新计算的上升时间。

[千问工作台（默认 Qwen4-Max）](docs/studio.md#千问-ai-平台北京) · [67 秒工作台实操录屏](docs/workbench.mp4) · [使用指南、文件联动与可选模型](docs/studio.md)

![PinGuard 工作台副本复验](docs/workbench.png)

## 快速运行

需要 Python 3.10+ 和 Git。检查工具只用标准库，Windows 可将 python 换成 py -3。所有命令在仓库根目录运行。

```sh
git clone https://github.com/funvtion/PinGuard-AI.git
cd PinGuard-AI
python -m unittest discover -s tests
python pinguard.py examples/mixed.net examples/mixed.json --html review.html
```

浏览器打开 review.html，可按网络、位号或告警码搜索。输出文件必须使用新名称。JSON 中 total_networks 为读到的网络总数，reviewed 为实际检查数。空 findings 只表示在声明条件内未触发当前规则。

### 以 Agent 模式工作

在 Codex 打开仓库，将下面的任务发给宿主。开发者也可把 skills/pinguard 复制到自己的 Skills 目录，仍在仓库根目录运行。使用模型须具备相应宿主访问权限。涉及私有工程时先确认允许向宿主提供哪些数据。

> 请读取 skills/pinguard/SKILL.md。检查 examples/mixed.net 与 examples/mixed.json，解释 UART 的电气风险，比较 IRQ 上拉的电源选择。再检查 examples/v3 与 examples/slow.json。仅允许修改新建的 out/fixed 教学副本，重新打开验证并说明尚未覆盖的风险。

[本次由 OpenAI GPT-6 通过 Codex 调用的运行记录](docs/agent.md)。以下命令可以跳过自然语言交互，逐步复核计算。

## 四个可运行案例

```sh
python pinguard.py examples/clean.net examples/clean.json
python pinguard.py examples/mixed.net examples/mixed.json
python pinguard.py examples/mixed.net examples/mixed.json --net IRQ --plan
python pinguard.py examples/mixed.net examples/mixed.json --net UART --plan
python pinguard.py examples/unknown.net examples/unknown.json
python pinguard.py examples/v3 --net SDA --parts
python pinguard.py examples/v3 examples/slow.json
python pinguard.py examples/v3 examples/slow.json --net SDA --apply-copy out/fixed
python pinguard.py out/fixed/project out/fixed/profile.json
```

| 案例 | 预期结果 |
|---|---|
| clean | UART 高、低裕量分别为 0.6、0.4 V，无告警 |
| mixed | OVER、BACKFEED、CONFLICT、DRIVE、FLOAT、NO_PULL。IRQ 试算保留 3.3 V 和 2.2 kΩ，拒绝 5 V。UART 给出待核对的方向控制转换器 |
| unknown | U2.2 缺少资料，标记 UNKNOWN，不自动修复 |
| slow | SDA 上升时间 847.3 ns，大于 300 ns。R1 由 10 kΩ 改为 1.8 kΩ 后读回 152.514 ns |

[输入生成脚本](examples/build.py)使用教学假设。v3 是精简的 V3 记录片段，用于文件级回归，不是完整可打开的桌面工程。再次执行修改请同时更换最后两行的输出目录。原件不会被覆盖。

## 用真实工程复验

从 [嘉立创官方查看器仓库](https://github.com/easyeda/easyeda-viewer/tree/f7d4487768be0a56b4746c58dae6e3b0e3e2089a/samples/X86-PC-eprj3) 获取固定版本示例，源码仓库不再分发该板。

```sh
git clone --filter=blob:none --sparse https://github.com/easyeda/easyeda-viewer.git ../viewer_ref
git -C ../viewer_ref sparse-checkout set samples/X86-PC-eprj3
git -C ../viewer_ref checkout f7d4487768be0a56b4746c58dae6e3b0e3e2089a
python board.py ../viewer_ref/samples/X86-PC-eprj3
python pinguard.py ../viewer_ref/samples/X86-PC-eprj3 --net SMB_DATA_RESUME --parts
python pinguard.py ../viewer_ref/samples/X86-PC-eprj3 examples/x86.json
```

预期读到 1,103 个网络、5,736 个已连接端点。选查的 SMB_DATA_RESUME 包含 PCH2.AE54、Q50.3、YR54.2，YR54 继承 2.2 kΩ。未给出 PCH 与 MOS 管工况，两个端点均待核实。只读验证不改官方工程。

### 接入自己的设计

1. 保存并同步原理图到 PCB，关闭编辑器后使用离线备份。输入可以是 .eprj3 入口文件、含 pcb 子目录的项目目录、单个 .epcb2 或 UTF-8 Protel2 括号分组网表。多板时直接传具体 .epcb2，只读审查。连接依据 PCB PAD_NET 或网表，不从线段推断，未同步的原理图变化不会反映在 PCB。
2. 执行 `python pinguard.py BOARD` 列出网络。V3 项目可用 `--net 网络名 --parts` 追踪器件。按 [档案示例](examples/slow.json) 为目标网络声明参数。连接来自工程，电气规格来自用户核对的数据手册，不能用示例值替代。
3. 执行 `python pinguard.py BOARD PROFILE --html result.html`。对单网络追加 `--net NAME --plan` 可代替 --html 进行内存试算。仅将当前网络的合格候选交给设计者复核。
4. 已确认的单个上拉电阻才可用 --apply-copy。仅支持独立 V3 目录中具有唯一显式 Value、阻值与档案一致的电阻。复制前确保目录只含该工程。输出包括 project 和 profile.json。工作台可为缺上拉的 .net 生成独立网表草案。不会在画布自动放置、移动电源或布线。修改后必须核对器件型号、BOM、PCB、容差、同步状态与实测波形。

### 档案和计算约定

- signals 以网络名为键，pins 以 位号.引脚 为键。source 记录数据手册版本、页码、温度、供电与负载条件，缺失信息用空对象。rails 为实际电源网络名到电压的映射。
- out 推挽输出声明 voh、vol、peak、ioh、iol。od 开漏声明 vol、iol、abs。in 输入声明 vih、vil、abs、load，可选 operating_max 表示推荐工作上限。电压单位 V，电流用 mA 正数，load 取高低状态最坏输入电流绝对值。off 表示审查掉电情形，ioff_safe 仅在已验证时设为 true。pull 指定另一端 other 和 ohm。开漏网络另填 pf 和 rise_ns。
- 高、低裕量分别取 VOH(min) − VIH(min)、VIL(max) − VOL(max)。peak 与 abs 独立比较。并联上拉按等效电阻处理，使用 30% 到 70% 的理想 RC 上升时间 0.8473 × R × C。阻值下限考虑灌电流余量，上限同时考虑上升时间及负载压降。候选从区间内的 E12 标称值选取。
- 限于共地、非负电压的静态单端数字接口。未覆盖传输线、负瞬态、动态复用、传播延时、复杂双向总线、元件容差及热效应。推挽并联、掉电提示需要结合实际使能时序复核。报告不能替代硬件签核。

参考：[V3 文件格式](https://github.com/easyeda/easyeda-client-cli/blob/main/easyeda-format.md) · [网表导出](https://prodocs.lceda.cn/cn/schematic/export-netlist/) · [TI 上拉计算 SLVA689](https://www.ti.com/lit/an/slva689/slva689.pdf) · [SN74LVC1T45](https://www.ti.com/product/SN74LVC1T45) · [PCA9306](https://www.ti.com/product/PCA9306)

源代码采用 [MIT 许可](LICENSE)。外部工程及数据手册遵循各自权利声明。
