<p align="center"><b>简体中文</b> | <a href="README_en.md">English</a></p>

<h1 align="center">Vibe-Research US · 个人 AI 美股投研系统</h1>

<p align="center">
  <a href="https://github.com/simonlin1212/Vibe-Research">Fork 自 simonlin1212/Vibe-Research</a> ·
  改造为纯美股 · 界面中英文一键切换
</p>

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Bilingual UI](https://img.shields.io/badge/UI-中文%2FEnglish-1F6FEB?style=flat)](#双语界面)
[![📖 English README](https://img.shields.io/badge/📖_English-README-1F6FEB?style=flat)](README_en.md)

<p align="center">
  <a href="#这是什么">这是什么</a> ·
  <a href="#相比原作改了什么">相比原作改了什么</a> ·
  <a href="#功能">功能</a> ·
  <a href="#数据源">数据源</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#接入-ai">接入 AI</a> ·
  <a href="#合规">合规</a>
</p>

---

## 这是什么

这个仓库 **fork 自 [simonlin1212/Vibe-Research](https://github.com/simonlin1212/Vibe-Research)**（MIT
License）—— 一个中立的个人 AI 投研看板：把行情、财报、估值、申报、资讯配齐，放进一个干净的界面，
再接入**你自己的 AI**。看板本身不推荐、不预测、不给买卖结论，方向由你自己配置的模型给出。

原作是 **A 股优先**的设计：美股/港股只是"顺带支持"，实际只有报价和 6 项财务指标，深度远不够用。
这个 fork 把它**改造成了纯美股工具**：删掉全部 A 股功能，新建了一套完整的美股数据层
（Yahoo Finance / SEC EDGAR / 美国财政部 / CFTC），并把界面做成了**中英文双语**。

## 相比原作改了什么

| | 原作 | 本 fork |
|---|---|---|
| 主市场 | A 股（美股/港股为附属） | **纯美股** |
| 美股数据深度 | 报价 + 6 项财务指标 | 报价 / K线 / 技术指标 / 估值 / 分析师预期 / **SEC 财报三表** / **SEC 申报流** / **SEC 全文检索** / 宏观 |
| 估值历史分位 | 依赖 A 股现成接口 | **自算**：历史日线 ÷ 对齐的 TTM EPS 逐日推算（美股无现成接口） |
| 板块 | A 股概念板块产业链 | **11 只 GICS 板块 ETF** 实时相对表现 |
| 首页设计 | 短线情绪（涨停/连板/成交额榜），盘中 3 秒刷新 | **长期持有导向**：持仓基本面 / 财报日历 / 估值分位 / 美债利率环境，不做盘中轮询 |
| 多空辩论底稿 | 13 项 A 股数据（资金流/两融/龙虎榜等） | 13 项美股数据（估值分位/XBRL财务趋势/SEC申报/分析师预期/宏观位置），并行抓取，**耗时从 35 秒降到 4 秒** |
| 辩论历史 | 无 | **自动落盘**，按代码/日期筛选，随时回看 |
| 界面语言 | 仅中文 | **中英文一键切换**（侧栏按钮），偏好本地记忆 |
| 涨跌配色 | A 股红涨绿跌 | 美股绿涨红跌 |

完整改动清单、许可证归属声明见 **[NOTICE.md](NOTICE.md)**（这个 fork 用到的 `global-stock-data`
数据源选型参考自原作者另一个 Apache 2.0 项目，按许可证要求已标注）。

## 双语界面

侧栏底部一个按钮，中英文一键切换，偏好存本地浏览器、下次打开自动记住。切换会同步影响：
导航菜单、页面文案、AI 复盘提示词（界面英文时提示词也用英文，回答不会中英混杂）、日期与金额格式
（英文用 `$1.2B`，中文用 `12 亿`——不是简单替换单位，除数也跟着变）。

<p align="center">⚠️ 部分次要页面（如"问 AI"侧边栏）双语覆盖还没完全铺开，正在补，见 <a href="#已知限制">已知限制</a>。</p>

## 功能

| 页面 | 包含的模块 / 能力 |
|---|---|
| 📊&nbsp;**每日复盘** | 美股主要指数（标普/纳指/道指/罗素2000/VIX）+ 当前盘前/盘中/盘后（纽约时间） · 自选股实时行情 · **11 只 GICS 板块 ETF 表现 + 市场宽度** · **财报日历**（自选股高亮） · **美债收益率曲线**（含 10Y-2Y 利差与倒挂提示） · AI 当日复盘 |
| 📡&nbsp;**资讯雷达** | 12 条科技/市场赛道、108 个公开 RSS 源（含 CNBC / FT / WSJ / SEC 新闻稿 / 美联储 / Reuters 等） · AI 一键提炼「今日要点」· 关注股票的 SEC 申报与新闻聚合 |
| 🔍&nbsp;**个股数据** | 估值（PE-TTM / 前瞻PE / PB / PS / PEG / EV-EBITDA）· **估值五年历史分位**（自算） · **财报速览**（营收/净利同比、利润含金量、资产负债率，机械分档不评级） · **SEC XBRL 财务趋势**（六项指标多期，流量项已统一单季口径） · **SEC 申报流**（10-K/10-Q/8-K，直达原文） · 分析师一致预期（目标价/评级/覆盖机构数） · 技术指标（MA/MACD/RSI/KDJ/布林带） · 个股新闻 · 公司概况 |
| ⚔️&nbsp;**多空辩论** | 后端先并行拉一份客观事实底稿（13 项美股数据，**4 秒完成**），再让**多方研究员 / 空方研究员**基于同一份数据各自立论（可选交叉反驳），最后由**中立主持**归纳「双方共识 / 真正的分歧点 / 验证清单 / 数据缺口」——**刻意不产出买卖结论**。**辩论完成后自动记录**，历史记录页可按代码/日期筛选、回看、删除 |
| ⭐&nbsp;**自选股** | 批量粘贴美股代码即加（空格/逗号/换行都行） · 一屏表格总览 · 实时行情开关（默认关，交易时段每 3 秒刷新，非交易时段自动暂停） · 数据只存本地 |
| 🧩&nbsp;**板块中心** | **11 只 SPDR GICS 板块 ETF**（XLK/XLF/XLV/XLY/XLP/XLE/XLI/XLB/XLU/XLRE/XLC）实时涨跌，点击进个股页看详情 |
| 💼&nbsp;**我的持仓** | 录入即实时盈亏 · 已清仓记录 · 只存本地 |
| 📄&nbsp;**我的研报** | 拖拽/多选上传自己的研报 · 按文件名自动归档 · 只存本地部署目录 |
| 📝&nbsp;**研究记录** | 复盘/今日要点/问AI/辩论结果本地沉淀 · **反思审计**：让 AI 回头审自己的分析，挑出「听起来合理但没依据」的表述 |
| 🔌&nbsp;**接入 AI** | 订阅接入（本机 CLI，免 key）· API 多模型（自动填 baseURL）· MCP（挂进 Claude Code 等 agent） |

> **投研分析框架**：让 AI 分析个股时，自动按 估值分位 / 盈利质量 / 资产负债 / 事件与申报 / 宏观相对位置
> 五维组织结论——框架只规定「怎么读数据」、不规定买卖，方向仍由你自己的 AI 决定。回答语言跟随你
> 提问用的语言。

## 数据源

全部来自公开源，零 API Key（SEC 要求 User-Agent 携带真实联系方式，见下方「快速开始」）：

| 层 | 来源 | 覆盖 |
|---|---|---|
| 行情 / K线 | Yahoo Finance | 实时报价、历史 K 线（可回溯至 1984 年）、批量查询 |
| 技术指标 | 纯本地计算 | MA / EMA / MACD / RSI / KDJ / 布林带 |
| 基本面 | Yahoo Finance | 估值倍数、分析师一致预期、公司概况 |
| **财报与申报** | **SEC EDGAR** | ticker→CIK 映射、10-K/10-Q/8-K 申报流、**XBRL 结构化财报**（503 项 GAAP 指标）、全市场横截面筛选、申报正文全文检索（2001 年至今） |
| 宏观 | 美国财政部 / CFTC / Nasdaq | 美债收益率曲线、CFTC 持仓报告（COT）、财报日历 |
| 资讯 | 108 个公开 RSS | 科技/市场/宏观等 12 条赛道，含 CNBC / FT / WSJ / Reuters / 美联储新闻稿等 |

SEC EDGAR 是这套数据层里**唯一可商用可再分发**的源（S 级合规）；Yahoo 为个人研究用途（C 级，
仅供个人使用，不可再分发）。完整合规分级见 [`global-stock-data/README_zh.md`](global-stock-data/README_zh.md)。

> **本仓库只分发代码，不分发、不转售任何市场数据**——数据由使用者自己按各源条款获取。

## 架构

```
Vibe-Research-US/
├── backend/
│   ├── usdata/           美股数据层（本 fork 新建）
│   │   ├── http.py         统一 HTTP：SEC 限速、鉴权、Yahoo cookie-crumb、truststore
│   │   ├── quote.py        实时报价、指数
│   │   ├── kline.py        历史 K 线
│   │   ├── indicators.py   技术指标（纯计算）
│   │   ├── fundamentals.py 估值、分析师预期、公司概况
│   │   ├── sec.py          SEC EDGAR：申报流 / XBRL / frames / 全文检索
│   │   ├── macro.py        美债曲线 / CFTC / 财报日历
│   │   ├── news.py         个股新闻
│   │   └── percentile.py   估值历史分位（自算）
│   ├── market.py          大盘总览（指数 + GICS 板块 ETF）
│   ├── tools.py           AI 工具层（17 个数据工具，chat / MCP / debate 共用）
│   ├── chat.py             系统 AI（function-calling）
│   ├── debate.py           多空辩论编排
│   ├── debate_history.py   辩论历史记录存储
│   ├── portfolio.py        持仓
│   ├── reflection.py       反思审计
│   └── mcp_server.py       MCP server
└── frontend/              Vite + React 19 + TS + Tailwind，中英双语（:5899）
```

## 快速开始

```bash
# 后端（:8900）
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# SEC EDGAR 要求 User-Agent 携带真实联系方式，缺了直接 403
cp .env.example .env
# 编辑 .env，填入你的真实姓名与邮箱：SEC_CONTACT=Your Name your@email.com

.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8900 --reload

# 前端（:5899）
cd frontend && npm install && npm run dev
# 浏览器打开 http://localhost:5899
```

Windows 用户注意：如果本机装了做 HTTPS 检测的杀毒软件（Norton / 卡巴斯基 / Zscaler 等），
它们会重签所有 TLS 证书，可能导致所有数据源报 `CERTIFICATE_VERIFY_FAILED`——`requirements.txt`
已包含 `truststore` 处理这个问题（改走系统证书库，证书校验依然开启，不是绕过）。

## 接入 AI

在「接入 AI」页配置一次，全站的「问 AI / 复盘 / 今日要点」就都用你自己的模型。**分析都由你的
模型给出，本产品不校准、无倾向。** 三种方式：

1. **订阅接入**（免 key）：调本机已登录的 Claude Code / Codex / Qwen / DeepSeek CLI，用你自己的
   订阅额度。后端要跑在本机，命令要在 PATH 上。
2. **API 接入**（填自己的 key）：内置 DeepSeek / 豆包 / MiniMax / OpenAI / OpenRouter / Groq /
   Together / MiMo / 任意 OpenAI 兼容端点，baseURL 自动填好，支持 function-calling。key 只存本地
   浏览器，不上传、不进仓库。
3. **MCP**：把后端挂成 MCP server 给 Claude Code 等 agent 用，见 [`backend/README.md`](backend/README.md)。

## 多空辩论怎么设计的

多 agent 金融框架常见的做法是流程末端来一个 trader 角色给出「买/卖/仓位」。**本项目刻意不做那一层**——
多 agent 的终点是**分歧**，不是结论：

```
① 事实底稿   后端并行拉 13 项美股客观数据（不经 LLM，4 秒完成）
              ↓  多空双方吵的是同一份数据，谁也不能靠编数字赢
② 多方研究员  基于底稿立论：核心论点 + 支撑证据 + 逻辑成立的前提
③ 空方研究员  基于底稿质疑：核心质疑 + 风险证据 + 逻辑成立的前提
   （可选）    交叉反驳：逐条回应对方，承认的明说，能反驳的给数据
④ 中立主持    双方共识 / 真正的分歧点 / 验证清单 / 数据缺口
```

跑完自动存进历史记录（`~/.vibe-research/debates/`），历史记录 Tab 里按代码或日期筛选、随时回看、
可删除。

一轮（各自陈述）约 100 秒、3 次模型调用；两轮（加交叉反驳）约 3 分钟、5 次调用。拉底稿本身
只占约 4 秒、不消耗 token；想省额度用「订阅接入」的本机 CLI，模型不需要挑贵的——数据已经备齐，
模型只做组织和表达。

## 测试

```bash
cd backend && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -m "not live"   # 离线单测 + API 校验（快、稳，无需联网）
.venv/bin/pytest -m live          # 联网核对数据源 shape
```

## 合规

- 只做客观数据整理与呈现：**不荐股、不预测涨跌、不给买卖时机、不承诺收益、不做主观评分**；
  中立无倾向。
- 所有分析方向由你自己配置的 AI 给出，与本产品无关。估值历史分位只标位置、不划买卖线。
- **持仓 / 关注股 / 上传的研报 / API key 只存本地**，不上传、不进仓库，默认存
  `~/.vibe-research/`（可用 `VR_DATA_DIR` 换根目录）。
- 本仓库只分发代码，不分发任何市场数据；数据源合规分级见 NOTICE.md。

## 已知限制

- 部分次要 UI 组件（如「问 AI」侧边栏）双语覆盖还没完全铺开，仍是中文。
- SEC 10-Q 多数只披露财年累计数（Q1/H1/9M），第四季度单季数值目前推不出来（Q1-Q3 已支持）。
- 部分页面完成了类型检查与构建但未逐页做浏览器实测，欢迎提 Issue 报告问题。

## 出处与致谢

本项目基于 [simonlin1212/Vibe-Research](https://github.com/simonlin1212/Vibe-Research)（MIT
License）二次开发，感谢原作者 Simon 的开源工作。数据层设计参考了同作者的
[global-stock-data](https://github.com/simonlin1212/global-stock-data)（Apache 2.0）。
完整的出处声明、改动清单、许可证义务见 [NOTICE.md](NOTICE.md)。

界面设计语言致谢：[HKUDS/Vibe-Trading](https://github.com/HKUDS/Vibe-Trading)（仅借鉴 UI 风格，
底层为全新实现）。

## 免责声明

本项目仅供学习与研究，**不构成任何投资建议**。看板只做客观数据整理与呈现——不推荐个股、不预测
涨跌、不给买卖时机、不承诺收益；所有分析方向由你自己配置的 AI 给出，与本产品无关。股市有风险，
请独立决策、自行核实，风险自担。

## License

MIT（继承自原作），三方数据源工具包各自遵循其原许可证，见 [NOTICE.md](NOTICE.md)。
