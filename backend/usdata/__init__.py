"""美股数据层 —— 报价 / K线 / 技术指标 / 基本面 / SEC EDGAR / 宏观。

出处声明（Apache License 2.0 第 4 条）：
本包为独立实现，但数据源选型与若干接入细节参考自 Apache 2.0 授权的
`global-stock-data/SKILL.md`（作者 simonlin1212）——具体包括 Yahoo 的
cookie-crumb 换取流程、美国财政部收益率曲线 CSV 端点、CFTC Socrata 查询参数，
以及 SEC EDGAR 的 submissions / companyconcept / frames / 全文检索路径。
故本包整体视为该作品的衍生，同受 Apache 2.0 约束。改动清单见仓库根目录 NOTICE.md。

本包只实现数据获取代码，不分发、不转售任何市场数据；各数据源的合规级别与使用
限制见 NOTICE.md 的「数据条款」一节。
"""
