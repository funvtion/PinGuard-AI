# 模型验证记录

2026-12-31，OpenAI，GPT-6，Codex 宿主，Windows / Python 3.11.9。宿主未提供更细的模型快照编号。使用当前会话读取工作区中的 [Skill](../skills/pinguard/SKILL.md) 并调用 CLI。该项覆盖宿主自主调用工具。另有千问 API 的单网络问答验证，范围见下文。

## 任务与实际选择

以下为执行摘要。原始工具输出保存在 evidence，命令见 README。复现时在仓库内把以下任务发给 Codex。

> 请按 skills/pinguard/SKILL.md 审查 examples/clean.net、mixed.net、unknown.net 和对应同名 JSON。说明哪些问题需要先查规格。对 IRQ 比较可用上拉电源，对 UART 给出候选方案。检查 examples/v3 与 examples/slow.json 的 SDA，允许仅在新的 out/fixed 副本修改上拉阻值，重新读回复验，保留原件。

| 观察 | 本次模型选择 | 运行证据 |
|---|---|---|
| clean 的两个裕量为正 | 仅报告已声明工况，不改板 | [clean](../evidence/clean.json) |
| mixed 的 UART 同时过压、掉电 | 核对掉电隔离和方向控制，保留 SN74LVC1T45 作为待核型号，不直接插入 | [UART](../evidence/uart.json) |
| IRQ 缺少上拉 | 执行 --plan。3.3 V 加 2.2 kΩ 的上升时间为 149.125 ns，5 V 超过两端 3.6 V 上限，排除 USB | [IRQ](../evidence/plan.json) |
| unknown 未声明 U2.2 | 需要具体器件型号、引脚方向、输入门限、耐压及负载，不执行修改 | [unknown](../evidence/unknown.json) |
| SDA 超出时间限制 | 核对 R1.1、U1.1、U2.2 后选取 1.8 kΩ，在 out/verified 生成教学副本，独立读回得 152.514 ns | [变更](../evidence/change.json) · [复验](../evidence/after.json) |

复核模型时比较工具选择、告警码、数值和拒绝条件，无需逐字匹配回复。模型组织审查与解释，计算和写入权限由本地工具控制。单独执行 Python 命令只会复现工具层。

## 千问 Qwen4-Max 单网络问答

用户提供的北京地域启动窗口截图显示，`qwen4-max` 返回了公开 mixed 案例的 IRQ 回复，合计 590 Token。原始请求和密钥未归档。复现方法见[工作台指南](studio.md)。本次由 Python 选取网络并计算候选，模型负责解释结果，未验证千问自主选择工具或修改工程。

| 核对项 | 截图中的回复 | [本地规则试算](../evidence/plan.json) |
|---|---|---|
| 5 V 上拉 | 两端超限 | U1.5 和 U2.5 上限均为 3.6 V |
| 备选方案 | VDD 3.3 V、2.2 kΩ | IRQ 接电阻一端，另一端接 VDD |
| 高、低电平裕量 | 0.978 V、0.4 V | 0.978 V、0.4 V |
| 上升时间 | 149 ns | 149.125 ns，要求不超过 300 ns |
| 理论阻值范围 | 970 至 4426 Ω | 969.9 至 4425.823 Ω，取整到范围内为 970 至 4425 Ω |

原回复的上界向上舍入，且“已验证通过”仅表示规则试算。后续提示已要求写清两端网络和试算性质，阻值界限保留原值或向内取整。后续 Agent 试用见下文。上述参数仅适用于教学档案。

## 千问工具选择的独立验证

[工具模式](studio.md#千问-agent-工具模式)新增只读调度。执行 `python tools/check_agent.py` 时，模型两次回复均由测试替身提供，本地规则计算、工作台操作和记录下载使用实际代码。该测试不计入线上模型实测。

### IRQ 线上试用与区间复核

[用户提供的原始工作台截图](../evidence/irq-agent-session.png)显示，用户已勾选千问 Agent，工作台同时显示候选、排除原因和审查说明。按当前程序流程，这与 compare 分支完成相符。截图没有显示完整工具记录、请求次数和具体模型版本，未取得该轮 JSON，不将其作为独立请求日志。

- 原网仍缺上拉。VDD 3.3 V 经 2200 Ω 接 IRQ 的内存试算得到 149.125 ns。高、低电平裕量分别为 0.978 V 和 0.4 V。
- USB 5 V 超过两端 3.6 V 上限。318.58 ns 来自 4700 Ω 试探电阻与 80 pF 负载，不能归因于 5 V 电压本身。
- 原回答将下界误写成 969 Ω。根据教学档案，最小值为 (3.3 − 0.4) × 1000 / (3 − 0.01) ≈ 969.8997 Ω，最大值为 300 × 1000 / (0.8473 × 80) ≈ 4425.823 Ω。区间内的整数为 **970–4425 Ω**。实际选型还需计入元件容差。
- 新版直接根据未舍入的上下界生成整欧范围。存在通过的候选且识别到常见数字区间写法时，界面和本轮导出使用本地摘要。该识别不能覆盖所有自然语言表述。修正后仅做离线回放，未新增线上调用。

### 用户确认后的 IRQ 网表副本复验

[工作台截图](../evidence/irq-readback/workbench.png) · [副本网表](../evidence/irq-readback/review.net) · [副本档案](../evidence/irq-readback/profile.json) · [原始变更记录](../evidence/irq-readback/change.json) · [新版规则读回](../evidence/irq-readback/verification.json)

将网表与 examples/mixed.net 对比，副本仅新增 R1（2200 Ω），R1.1 接 IRQ，R1.2 接 3.3 V VDD。重新解析后 IRQ 的 NO_PULL 消失，上升时间为 149.125 ns，距离 300 ns 上限还有 150.875 ns。其余三条已审查信号的检查结果未变，仍有六项提示。截图右栏保留的是修改前的模型回答，整数范围以重新计算的 970–4425 Ω 为准。副本未指定封装，仅用于网表评审。

在工作台选择「导入本地工程」，依次选择上面的 review.net 和 profile.json，重新检查并选中 IRQ 即可复核，无需调用模型。

### STM32 全工程调度验收

[工作台实录](qwen-dispatch.mp4) · [画面](../evidence/qwen-dispatch/overview.png) · [调度数据](../evidence/qwen-dispatch/dispatch.json) · [报告](../evidence/qwen-dispatch/report.html)

2026-12-31 的用户实测记录显示，qwen4-max 一次请求输入 185 Token、输出 10 Token，共 195 Token。模型返回 0、1、2，对应 SDA、A0、SCL。调度状态为 selected。PinGuard 执行三次 compare，未触发回退。共检查六个网络中的三条信号，另外三条为电源与地。此次三个候选均符合问题指定的 OVER 或 SLOW 条件。该结果只验证本题，不证明模型能在所有复杂工程中正确取舍。

运行 `python tools/verify_dispatch.py evidence/qwen-dispatch` 可复查映射与试算结果。该命令核对本地数据，无法核实平台账单。


[验证入口](studio.md#一键验证千问调度)只运行公开问题一次。验收时检查回传的候选序号、实际调用的网络、剩余风险和 Token 统计。原始模型回复不写盘，只保存通过字段校验的选择和用量。离线测试覆盖模型响应有效、返回非法序号、只选部分候选、请求超时、录制中断、重复提交、被更改的试算计划等情况。模拟响应录屏仅用于功能验证，不作为线上案例发布。
