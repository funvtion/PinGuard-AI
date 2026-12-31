# PinGuard AI｜用实际网络验证接口电气兼容性

#嘉立创EDA AI生态热身赛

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
