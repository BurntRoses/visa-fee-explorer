# 签证费用流向工作台

[R13 数据研究预览与审计报告](project/r13/README.md)提供在线预览及离线工作台。公开正式版本仍为 R12。

**用可追溯的数据了解签证费用在国家和地区之间的流向。**

[使用工作台](https://burntroses.github.io/visa-fee-explorer/) · [下载数据和来源](https://github.com/BurntRoses/visa-fee-explorer/releases/tag/source-archives-2026.11.18-r12) · [查看数据口径](project/docs/研究结论与模型.md)

当前数据版本为 **R12（2026-11-18）**，工作台版本为 **4.8.0**。以申请人国籍为付款方、收款政府为收款方，组织 2011–2025 年的签证费用记录，提供交互式流向分析、国家收付比较及原始资料追溯。

## 特色功能

- **费用流向**：全球、自选范围和单国视图，支持缩放及点选路线，比较费用流入、流出与差额。
- **金额与来源核对**：区分政府公开实收与模型估算，可查看估算依据、适用年份、来源及覆盖情况。
- **覆盖与口径**：每笔费用只计一次；付款国籍未知的费用单列；明确免费与缺少证据分别处理。
- **数量与金额分离**：申请、签发、入境和许可等统计口径独立保留，只有金额与数量匹配时才计算平均费用。
- **研究资料下载**：提供离线交互工作台、完整结构化数据、来源登记及原始资料归档。

## 使用与下载

| 内容 | 入口 |
| --- | --- |
| 在线工作台 | [GitHub Pages](https://burntroses.github.io/visa-fee-explorer/) |
| 离线工作台 | [下载 HTML](https://github.com/BurntRoses/visa-fee-explorer/releases/download/source-archives-2026.11.18-r12/visa-fee-workbench-4.8.0.html)，保存后用浏览器打开 |
| 完整发布数据 | [JSON 压缩包](https://github.com/BurntRoses/visa-fee-explorer/releases/download/source-archives-2026.11.18-r12/full-data-r12.json.gz)，包含 568,161 条观察、80,456 条费用分项、132 个模型和 622 条来源登记 |
| 来源和归档 | [CSV 来源登记](project/data/processed/sources.csv) · [归档清单](https://burntroses.github.io/visa-fee-explorer/source-archives.json) · [589 份来源原件及快照](https://github.com/BurntRoses/visa-fee-explorer/releases/tag/source-archives-2026.11.18-r12) |
| 前端与资料 | [源码](project/app/workbench) · [运行和重建](project/docs/运行与更新.md) · [数据规范](project/docs/数据规范.md) |

## 研究口径

各年度、国家与签证类别覆盖程度不同，已建模金额不代表全部全球签证收费。当前费用账不包括 ETA、私人签证中心服务费和保险等项目，且收付差额不代表政府利润或实际银行结算。详见 [研究方法](project/docs/研究结论与模型.md) 与 [数据规范](project/docs/数据规范.md)。

第三方资料按各来源的条款使用；[归档说明](project/docs/归档脱敏与安全.md)注明了脱敏和公开阅读副本的处理方式。
