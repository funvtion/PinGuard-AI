# PinGuard AI｜用实际网络验证接口电气兼容性

#嘉立创EDA AI生态热身赛

## 追加演示 · PDF 补参与新增上拉

[31 秒实操录屏](datasheet.mp4)展示如何对照 TI 文本手册确认输入参数，再为 IRQ 生成上拉网表副本并复查。[复现指南](datasheet.md)

## 真实编辑器联调

[播放工作台与编辑器联调录屏](live.mp4) · [下载 MP4](https://raw.githubusercontent.com/funvtion/PinGuard-AI/main/docs/live.mp4) · [复现步骤](editor.md)

使用 Edge 录制工作台，调用后台嘉立创 EDA 专业版，读取 1,103 个网络并定位 YR54。画布由编辑器回传。X86 测试副本已做过改值试验，原始档案与副本不一致时会产生 VALUE 提示。后半段改用本地教学数据，演示试算、缺失参数和副本修复。视频未录制外部模型对话，X86 的 Source API 写入另见 [独立脚本](../tools/eda_trial.py)。

## 初版工作台实操录屏

[查看 67 秒录屏](workbench.mp4) · [直接下载](https://raw.githubusercontent.com/funvtion/PinGuard-AI/main/docs/workbench.mp4) · [工作台使用说明](studio.md)

面向数字电路设计人员。使用 [Playwright 操作脚本](../tools/walkthrough.py) 在 Edge 中实际运行页面并连续录制，保留读盘、询问、导出和确认流程。录制使用本地规则模式，未连接外部大模型。X86 是官方工程，其余为独立教学输入。不是嘉立创桌面编辑器或硬件实测录像。

| 时间（约） | 操作 |
|---|---|
| 00:00 | 载入 V3，再打开 X86 工程定位 YR54 |
| 00:11 | 切换多故障网表，检查 UART 过压及 CLK 争用 |
| 00:26 | 询问 IRQ 上拉，比较电源和阻值，导出 HTML |
| 00:38 | 切换缺失参数案例 |
| 00:43 | 输入 SDA 问题，查看阻值方案 |
| 00:55 | 确认写入副本、回读对比并重查原件 |

## 初版 · 计算结果讲解

[播放或下载 63 秒中文无声演示](https://github.com/funvtion/PinGuard-AI/raw/refs/heads/main/docs/demo.mp4)

面向原理图审查人员。视频由 [演示脚本](../tools/demo.py) 运行工具并将真实输出排成中文字幕，展示 Codex 选择的操作。它是命令执行回放，不包含编辑器录屏或硬件实测。

| 时间 | 过程 |
|---|---|
| 00:00 | 从嘉立创官方示例工程追踪器件及阻值 |
| 00:09 | 缺少端点规格，保留待核实项 |
| 00:18 | 过压、回灌和推挽冲突 |
| 00:27 | 比较两个上拉电源 |
| 00:36 | 计算上升时间和阻值范围 |
| 00:45 | 写入副本并重新加载检查 |
| 00:54 | 复现入口及限制 |

重建视频可在有微软雅黑、Consolas 的 Windows 环境安装 Pillow 和 imageio-ffmpeg 后执行 `python tools/demo.py X86-PC-eprj3`。参数指向 README 说明的官方示例目录。该命令重新生成 docs/demo.mp4。普通审查无需视频依赖。
