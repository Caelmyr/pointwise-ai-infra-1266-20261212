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

## 面积图幅：`compose`

`compose` 接收 `edition` 和任意个微批 `blocks`（CLI 也接受 `--capture` 样本文件与 `--width`）。
相机与灯格铺满配置中的同一矩形，每个灯格的目标亮度是与它相交的全部源像素按相交面积
加权的均值；非整倍数网格与末端块只影响各自的权重，不做四舍五入。`valid` 运输掩码与
以 `(x,y)` 为身份的最高修订规则与采集层一致：重传同修订同值计一次，同位置同修订不同值
报错，源格缺像素则不出图幅。切分、尾块、重排和重复传输不改变逻辑结果与证据指纹。

`compose` 返回：

| 字段 | 含义 |
|---|---|
| `ideal` | 每格精确面积均值（分数串） |
| `rule` | 实际兑现的整幅规则 |
| `target_total` | 理想总亮度的最近整数（恰在半档时取上档） |
| `actual_total`、`total_error` | 已写亮度之和及其与目标的差 |
| `cells` | 每格的索引、坐标、理想值、写入档位、误差与所属柜 |
| `seams` | 每个接缝行的两格理想是否相等、实际档位与差值 |
| `cabinet_flux` | 两柜各自的亮度之和 |

每格写入值一定是该格理想均值的最近整数 PWM 档，恰在半档时两侧都可选。两条整幅规则：

* `seam`（优先）：理想亮度原本相等的接缝相邻格写入相同档位，全幅亮度之和与
  `target_total` 相差不超过一单位。
* `total`：全幅已写亮度之和恰等于 `target_total`。

规则选择只取决于理想均值，与微批切法无关，因此同一 `edition` 在任何切分下得到同一图幅。
`compose` 不需要操作员开关：优先保住接缝，接缝无法兑现时退回精确总亮度；两条都无法兑现
时明确拒绝，且不写图幅、不动现场缓冲。登记时记录所采用的策略，`audit` 与 `readback`
沿用既有 `light` 真实点亮路径。

`edition` 绑定内容：相同标识与相同内容重放已存图幅与报告，相同标识绑定不同内容返回
`409`。`shifted.jsonl` 与 `corrected.jsonl` 的源像素直方图与总亮度相同而面积均值不同，
因此得到不同图幅，不会复用。

## 备稿后换线

`light` 在提交事务内读取当期扫描，按此刻的线序把每个逻辑格写到当期地址，两个柜在同一
事务中一起生效。备稿后、首次点亮前发生的 `scan-wires` 因此只会改变地址，不改变逻辑
亮度。回执同时保存备稿代与点亮代；`audit` 按回执点亮当时的扫描复核，不会用最新线序
解释旧回执。重启后等价的 `edition` 与等价点亮尝试分别复用图幅与原回执，重试不会重写
现场缓冲；标识绑定不同内容会被拒绝。

旧 `compile` 路径保留，新图幅仍可直接 `light`。
