# NUCLEO-F103RB 外接 24LC64｜故障注入与修正对照

在工作台选择“STM32 · NUCLEO-F103RB 外接故障”，输入“帮我检查整块板的过压和上拉风险”，或点“全工程审查”。在优先项中切换 SDA、A0、SCL，查看两端和试算。然后切换到“修正对照”和“EEPROM 反向应答”，分别重新审查。三个案例均可在本机运行，无需密钥。也可运行 `python tools/check_nucleo.py` 重新计算。

这是按真实板卡排针和器件规格构建的 **外接接口子网表**。原板内部网络未导入。GEN 是设定的信号源，接线故障、负载电容及电阻均为教学条件。仅做软件演算，不应按故障图搭接硬件。修正样本是预先准备的对照组，未对实物或厂家工程改版。

## 证据和条件

- [ST UM1724 表 12，第 40 页](https://www.st.com/resource/en/user_manual/dm00105823-stm32-nucleo64-boards-mb1136-stmicroelectronics.pdf#page=40)给出 CN8.1 → A0/PA0，CN5.9 → D14/PB9，CN5.10 → D15/PB8。CN6.4 和 CN6.5 对应 3.3 V 与 5 V。端点编号是排针脚号。假定 PB8/PB9 已重映射至 I²C1，关闭内部上下拉，未接其他扩展模块。
- [ST DS5319 Rev 20](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf)覆盖 STM32F103x8/xB，包括 RB。按引脚表、表 6、9、36、37 取值。VDD 为 3.3 V，PA0 作数字输入，工作上限 3.6 V，绝对上限 4.0 V。PB8、PB9 属 FT，在这里的工作上限 5.5 V，绝对上限 VDD + 4 V。CMOS 输入采用 0.35/0.65 VDD，低态按 8 mA 时最大 0.4 V。绝对上限不能作为工作电压目标。
- [Microchip DS20001189，表 1-1、1-2、2-1](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/24AA64-24FC64-24LC64-64-Kbit-I2C-Serial-EEPROM-DS20001189.pdf)给出 24LC64 PDIP-8 的 SDA 为 5 脚、SCL 为 6 脚。供电 3.3 V，输入门限按 0.3/0.7 VCC，绝对上限 VCC + 1 V。输入漏电按 1 µA 预算。按 400 kHz 工况，上升时间上限 300 ns。
- I²C 总线的 SDA 和 SCL 分别假定 80、100 pF，按 0.8473 × R × C 估算。SDA 双向共用上拉，主机发送也用 2.1 mA 作为总线预算，来自 EEPROM 在 2.5 V 测试点的 D4，不能视为 3.3 V 下单独实测的规格。应答工况以 3 µA 作为 PB9 泄漏预算，取自 FT 在 5 V 下的条件。GEN 的电平和负载为注入条件。实际应核实容差、电容、时序、供电顺序和器件工作条件。

## 复算结论

| 网络 | 故障条件及证据 | 修正对照 |
|---|---|---|
| A0 | GEN 峰值 5 V 超过 PA0 的 4.0 V 绝对上限 | 测试信号源改为 3.3 V，实际外设需核对输出或使用电平转换 |
| SDA | 4.7 kΩ 上拉到 5 V，超出 EEPROM 的 4.3 V 上限，且约 318.585 ns | 改接 3.3 V，2.7 kΩ，约 183.017 ns |
| SCL | 3.3 V、10 kΩ 下约 847.3 ns | 1.2 kΩ 后约 101.676 ns |

主机发送检查三条信号，共六个网络，另外三个为电源和地。应答单独验证 U2.5 驱动 CN5.9，仅覆盖一条信号。即使没有告警，也不能认定整板通过。当前规则聚焦开漏上拉和静态电平，未模拟波形、时钟拉伸、总线仲裁或芯片内部保护电路。
