# 改造进度与交接说明

最后更新：2026-08-15
分支：`us-first`（从 `main` 切出；`origin` 指向上游作者仓库，**不要 push**）

---

## 一句话现状

Plan 1/2/3 **全部完成**：A 股代码已删净，后端与前端均为纯美股。
后端离线测试 157 全绿。剩余工作见「待办」。

---

## 已完成

### Plan 1 · 数据层 `backend/usdata/`
| 模块 | 内容 |
|---|---|
| `http.py` | SEC 8req/s 令牌桶、`SEC_CONTACT` 强校验、Yahoo cookie-crumb、**truststore** |
| `indicators.py` | MA/EMA/MACD/RSI/KDJ/BOLL，纯标准库 |
| `quote.py` | 标普/纳指/道指/罗素/VIX + 批量报价 |
| `kline.py` | Yahoo chart，可回溯 1984，UTC 统一 |
| `fundamentals.py` | 估值、分析师目标价、公司概况 |
| `sec.py` | ticker→CIK、申报流、XBRL 趋势、frames 横截面、全文检索 |
| `macro.py` | 美债曲线、CFTC COT、财报日历 |
| `news.py` | 个股新闻（Yahoo search） |
| `percentile.py` | 自算 PE-TTM 五年分位（美股无现成接口） |

### Plan 2 · 工具层与 AI
- `tools.py` 17 个美股工具。**`chat.TOOLS`/`chat._exec_tool` 是它的别名，
  改这一处，对话 / MCP / 辩论三条链路自动继承。**
- `market.py` 改用 11 只 SPDR GICS 板块 ETF；新增按纽约时间的盘前/盘中/盘后判断
- `chat.py` 五维分析框架改美股口径；回答语言跟随提问语言
- `debate.py` 13 项底稿换美股；并行全放开（`RateLimiter` 用 Lock，线程安全），
  底稿耗时 **35 秒 → 4 秒**
- `app.py` 15 个美股路由；`_validate_symbol` 用 ticker 白名单（值会拼进上游 URL）

### Plan 3 · 前端
- `api.ts`、首页（长期持有导向）、个股页、财报速览、板块中心全部重写
- 中英双语（`lib/i18n.tsx`），侧栏一键切换，偏好存 localStorage
- 涨跌配色由 A 股「红涨绿跌」统一反转为美股「绿涨红跌」
- 删除 `astock.py` / `gstock.py` / `a-stock-data/` / A 股页面与测试

---

## 环境要点（换机器必看）

1. **`backend/.env` 必须有 `SEC_CONTACT="姓名 邮箱"`**，否则 SEC 相关功能启动即抛
   `MissingContact`。该文件已 gitignore，换机器要重建。
2. **本机 Norton 杀软做 HTTPS 中间人**，重签所有证书。已接 `truststore` 走系统
   证书库解决。**绝不能改成 `verify=False`**。
3. 使用者在 **UTC+4（阿布扎比）**，美股盘中是当地晚上；所有「今天/隔夜」的判断
   一律以纽约时间为准。

---

## 跑起来

```bash
# 后端
cd backend && .venv/Scripts/python -m uvicorn app:app --port 8900
# 前端
cd frontend && npm run dev      # http://localhost:5899
# 测试
cd backend && .venv/Scripts/python -m pytest tests/ -q -m "not live"
cd backend && .venv/Scripts/python -m pytest tests/ -q -m live
```

---

## 待办

1. **前端页面实机验证**：类型检查与构建已过，但只在浏览器里点过首页；
   个股页 / 板块 / 辩论 / 资讯雷达尚未逐页实测。
2. **`Portfolio.tsx` 与 `Notes.tsx` 未接双语**，仍是硬编码中文。
3. **`Debate.tsx` / `Watchlist.tsx` / `Intel.tsx` / `Sectors.tsx` 未接双语**
   （文案已改成美股口径，但没走 `t()`）。
4. **财务趋势的稀疏问题**：多数公司 10-Q 只披露财年累计数，独立单季数仅 Q1 有，
   过滤后流量类序列偏稀疏（AAPL 只剩历年 12 月季）。要补齐需用 YTD 逐期相减推算，
   见 `sec.financial_trend` 的 docstring。
5. **涨跌配色**是我按美股惯例改的（绿涨红跌）。若更习惯中文的红涨，
   改各页面顶部的 `pctColor` 即可，一行。
6. **公开前**：`NOTICE.md` 的「移除」一节可再核一遍是否与实际删除范围一致。

---

## 关键文档

- 设计：`docs/superpowers/specs/2026-08-15-us-first-rework-design.md`
- Plan 1 详细计划：`docs/superpowers/plans/2026-08-15-usdata-layer.md`
- Plan 2/3 紧凑计划：`docs/superpowers/plans/2026-08-15-plan2-3-tools-frontend.md`
- 许可证与归属：`NOTICE.md`（Apache 2.0 第 4 条的改动标注义务）
