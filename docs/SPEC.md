# 壁画控制台操作协议

| 命令 | 请求字段 | 可读结果 |
|---|---|---|
| install | `examples/layout.json` | 固定相机网格、输出网格和首次接线 |
| inspect-capture、projection | `blocks` | 运输计数、有效样本或当前投影 |
| compile | `blocks` | 常规逻辑图幅与证据指纹 |
| import-frame | `evidence, levels` | 登记外部审定图幅，逻辑数组按行展开 |
| scan-wires | `examples/harness-scan.json` | 核对期号后登记换线，两个柜的地址各自保持原集合 |
| light | `frame, attempt` | 写入控制器地址，存实际看到的亮度与完整回执 |
| send-addresses | `frame, attempt, epoch, writes` | 按维护台核验的当期地址点亮同一逻辑图幅 |
| readback | 空对象 | 当前线束下读回双柜地址和物理亮度 |
| audit | `attempt` | 按回执当时的接线复核实亮图以及与目标的逐格差异 |
| preview-writes、cabinet-image | `frame` | 换线后地址预览或两柜预期亮度 |
| frames | `after, limit` | 按库内序号列图幅 |
| ledger、integrity | 空对象 | 实际写入次数或最近一次地址缓冲校验 |

每个相机样本含 `valid, x, y, revision, level`。`valid: false` 是传输填充。一个微批由样本组成，`blocks` 容纳任意数量的微批。

`frame` 是逻辑图幅的摘要。`light` 与 `send-addresses` 共用尝试标识空间。完全相同的请求按原标识返回首次回执，换图或变更提交方式后应使用新的标识。
