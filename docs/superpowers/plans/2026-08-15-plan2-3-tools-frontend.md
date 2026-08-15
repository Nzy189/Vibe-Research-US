# Plan 2 & 3：工具层 / AI 适配 / 前端改造 / A股移除

> 紧凑版计划。Plan 1（usdata 数据层）已落地，本计划是在**已知代码里做替换**，
> 且由同一会话接续执行，故不内联全部代码；任务边界、接口契约与测试策略在此固定，
> 执行时照走 TDD（先写失败测试 → 跑红 → 实现 → 跑绿 → 提交）。

**前置：** Plan 1 完成（`backend/usdata/` 八模块，184 测试全绿）。

**关键结构事实：** `chat.TOOLS = tools.TOOLS`、`chat._exec_tool = tools.exec_tool`，
`mcp_server.py` 与 `debate.py` 都经由这两个别名取用。**改 `tools.py` 一处，
对话 / MCP / 辩论三条链路自动继承**，不需要各改一遍。

---

## Plan 2 · 工具层与 AI 适配

### P2-0：补 `usdata/news.py`
个股新闻是辩论底稿的一项，Plan 1 没做。Yahoo `v1/finance/search` 返回 news 数组。
- 产出：`news(symbol, limit=15) -> list[dict]`，键 `title,publisher,time,link`
- 纯解析函数 `parse_search_news(raw, limit)` 离线可测

### P2-1：`tools.py` 换美股工具集
保留 `TOOLS` + `_HANDLERS` 两张表的结构与「失败不抛、转 `{"error":...}`」约定。

| 工具 | 后端 |
|---|---|
| `query_quote(symbols[])` | `quote.quotes` |
| `query_valuation(symbol)` | `fundamentals.valuation` |
| `query_valuation_percentile(symbol)` | `percentile.pe_percentile` |
| `query_analyst(symbol)` | `fundamentals.analyst` |
| `query_profile(symbol)` | `fundamentals.profile` |
| `query_kline(symbol,period,range)` | `kline.kline` + 区间统计 |
| `query_technicals(symbol)` | `indicators` over kline（MA/MACD/RSI/KDJ/BOLL 末值） |
| `query_financials(symbol)` | `sec.financial_trend` |
| `query_xbrl(symbol,tag)` | `sec.concept` |
| `query_filings(symbol,forms[])` | `sec.filings` |
| `query_fulltext(q,forms[])` | `sec.fulltext_search` |
| `query_screener(tag,period)` | `sec.frames`（截断 50 条） |
| `query_news(symbol)` | `news.news` |
| `query_market(scope)` | `market`（indices/overview/breadth） |
| `query_yield_curve()` | `macro.yield_curve` |
| `query_cot(market)` | `macro.cot` |
| `query_earnings_calendar(date)` | `macro.earnings_calendar` |

- schema 的 `_CODE` 描述从「6 位 A 股代码」改为「美股 ticker，如 AAPL」
- 测试：`TOOL_NAMES` 无 A 股残留；每个 handler 可被 `exec_tool` 调到且异常转 error

### P2-2：`market.py` 重写为美股大盘
- `get_overview()` → 指数 + 宽度 + 板块 ETF 表现
- `get_breadth()` → 涨跌家数（用板块 ETF 成分近似，或直接给指数涨跌数）
- 删 `get_short_term_emotion` / `get_turnover_top`（A股独有）
- 新增 `sector_etfs()` → 11 个 GICS 板块 ETF 表现

### P2-3：`chat.py` 分析框架改美股
`ANALYSIS_FRAMEWORK` 现为 A 股五维（估值/财报/资金/事件/行业）。改为长期基本面口径：
估值分位 / 盈利质量与现金流 / 资产负债 / 申报与事件 / 宏观与板块相对位置。
去掉 `import astock`、`import gstock`。

### P2-4：`debate.py` 美股事实档案
`_DOSSIER_SPEC` 13 项换成美股口径（见设计文档）。
**并行标记全部可放开**：原注释说 `astock.em_get` 靠时间戳节流、并发会击穿；
`usdata.http.RateLimiter` 用 `threading.Lock`，并发安全，故不再需要串行。
提示词里的「用简洁中文」改为跟随请求语言。

### P2-5：`app.py` 路由换美股
删 A 股专属路由（约 35 个），新增对应美股路由。保留 portfolio / myreports /
chat / debate / reflect / radar 等与市场无关的路由。

---

## Plan 3 · 前端改造与 A股移除

### P3-1：`lib/api.ts` 换端点与类型
### P3-2：首页重写为长期持有导向
四问：持仓基本面变了吗 / 下周谁财报 / 估值在什么位置 / 宏观环境如何。
移除盘中 3 秒刷新。删除涨停、连板、封板率、成交额 TOP20 等 A 股块。
### P3-3：个股页重构
估值 + XBRL 三表趋势 + SEC 申报流 + 分析师预期 + K线与技术指标。
### P3-4：板块中心 → 11 个 GICS 板块 ETF 相对表现
### P3-5：资讯雷达 → 美股/全球财经 RSS，赛道改 GICS 板块
### P3-6：集中删除
`astock.py`、`gstock.py`、`a-stock-data/`、`global-stock-data/`、A 股页面与测试。
同步删 `i18n.tsx` 里 `sh.` 前缀的字典行，并更新 `NOTICE.md` 的移除清单。

---

## 完成标准
- `pytest -m "not live"` 全绿；`pytest -m live` 全绿
- `npx tsc --noEmit` 与 `vite build` 通过
- 实际起服务点开每个页面，无报错、无残留 A 股文案
- 仓库内 `grep -ri "astock\|涨停\|连板"` 无业务代码命中
