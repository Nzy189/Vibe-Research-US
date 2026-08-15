# 出处与许可证声明 / Attribution & Licensing

本仓库是 **fork 后的改造版本**，非原创作品。以下声明用于满足上游许可证的归属与
改动标注义务（MIT 第 1 段、Apache License 2.0 第 4 条）。

---

## 上游作品 / Upstream

| 作品 | 作者 | 许可证 | 地址 |
|---|---|---|---|
| Vibe-Research | simonlin1212 | MIT | https://github.com/simonlin1212/Vibe-Research |
| global-stock-data | simonlin1212 | Apache 2.0 | https://github.com/simonlin1212/global-stock-data |
| a-stock-data | simonlin1212 | Apache 2.0 | https://github.com/simonlin1212/a-stock-data |

原始许可证文本保留在 `LICENSE`、`global-stock-data/LICENSE`、`a-stock-data/LICENSE`，
未作任何修改。

---

## 本 fork 的改动 / Modifications in this fork

依 Apache License 2.0 第 4(b) 条，须显著标注对被许可作品所做的改动。本 fork 的
改动如下：

### 新增

- **`backend/usdata/`** —— 全新的美股数据层（报价 / K线 / 技术指标 / 基本面 /
  SEC EDGAR / 宏观 / 估值分位）。

  该目录为**独立实现**，但其数据源选型与若干接入细节（Yahoo 的 cookie-crumb 换取
  流程、美国财政部收益率曲线 CSV 端点、CFTC Socrata 查询参数、SEC EDGAR 的
  submissions / companyconcept / frames / 全文检索路径）**参考自 Apache 2.0 授权的
  `global-stock-data/SKILL.md`**，故本目录整体视为该作品的衍生，同样受 Apache 2.0 约束。

- **`frontend/src/lib/i18n.tsx`** —— 中英双语支持（上游为纯中文界面）。

### 修改

- `backend/usdata/http.py` 引入 `truststore`，令 TLS 校验改走操作系统证书库
  （上游默认使用 certifi）。
- `backend/requirements.txt` 增加 `truststore` 依赖。
- `backend/conftest.py` 增加 `.env` 加载。
- `frontend/src/components/layout/Layout.tsx` 与
  `frontend/src/pages/DailyReview.tsx` 接入双语。

### 移除

- A 股相关的数据层、接口路由与页面（本 fork 只做美股）。移除范围以各次提交为准。

---

## 数据条款 / Data terms

**本仓库只分发代码，不分发、不转售任何市场数据。** 数据由使用者自行按各数据源的
条款获取。各源的合规分级见 `global-stock-data/README_zh.md`，摘要：

| 级别 | 商用 | 再分发 | 数据源 |
|---|---|---|---|
| S | 允许 | 允许 | SEC EDGAR、美国财政部、CFTC |
| B | 需自行核实 | 不允许 | FINRA |
| C | 需授权 | 不允许 | CBOE、Nasdaq、Yahoo、东方财富、新浪、腾讯 |
| 排除 | — | — | 港交所（其条款禁止任何自动化抓取） |

**「官方」不等于「可自由使用」。** 使用者须自行确认其用途符合所用数据源的条款。
本仓库默认面向个人研究用途；若用于商业场景，C 级数据源需要另行取得授权。

---

## 免责 / Disclaimer

本项目只做客观数据整理与多视角分析，不推荐标的、不预测价格、不构成投资建议。
投资有风险，决策与风险由使用者自行承担。
