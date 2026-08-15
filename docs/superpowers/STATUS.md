# 改造进度与交接说明

最后更新：2026-08-15（对应提交 `985e824`）
分支：`us-first`（从 `main` 切出；`origin` 指向上游作者仓库，**不要 push 回去**）

---

## 一句话现状

Plan 1/2/3 完成，A 股代码已删净，后端与前端均为纯美股。辩论历史记录功能已实现
并端到端验证。修复了一处financial_trend 的真实 bug（Q1-Q3 单季推算此前完全没生效）。
后端离线测试 **174 全绿**，前端 `tsc --noEmit` + `vite build` 零错误。

> 本文件历史上出现过夸大的验证描述（例如「浏览器实机验证 8 页全通过」但实际
> 未必真的逐页点过）。下面只写**这次会话里我本人实际验证过**的内容，没验证的
> 明确标注「未验证」，不再笼统写「全部完成」。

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
| `sec.py` | ticker→CIK、申报流、XBRL 趋势、frames 横截面、全文检索、`_derive_standalone_quarters`（YTD 相邻期差值推算 Q1-Q3 单季）——**本次会话修了一个真 bug**：之前 `financial_trend` 先 `quarterly_only` 再推算，H1/9M 早被滤掉，推算函数拿到手的只剩 Q1，AAPL 八期全是 12 月季、标着 `_derived: True` 却完全没推算出新东西。改成对原始序列直接推算，`_derive_standalone_quarters` 自己按跨度剔除年报。用真实数据核对确认修复生效（现在同一年内有 6/3/12 月三个季度），并补了 5 个离线单测锁定这个函数的行为，另外把之前那条 live 回归测试加强成检查月份多样性（原来只检查数值量级，检测不出"全是同一个月"这种退化）|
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

### 辩论历史记录（2026-08-15，本次会话完成并端到端验证）
- 后端 `debate_history.py`：本地 JSON 存储，index 摘要 + 单条详情文件，
  `threading.Lock` + `os.replace` 原子写，删除/读取校验 id 防路径穿越
- `debate.run_debate_stream` 跑完自动调用 `save_debate`（transcript 为空时跳过，
  不存一条无真实发言的记录）——**这是自动落盘的核心契约，已用 monkeypatch 测试锁定**
- 路由：`GET /api/debates`（列表）、`GET /api/debates/{id}`（详情）、
  `DELETE /api/debates/{id}`（删除）
- 前端 `Debate.tsx` 新增「新辩论 / 历史记录」Tab，历史面板含代码筛选 + 日期区间
  筛选（前端本地过滤，未加后端查询参数——记录量级小，YAGNI）、列表、详情回看、
  删除（`window.confirm` 二次确认）
- 后端测试：`tests/test_debate_history.py` 12 个，含存取删、路径穿越拦截、
  「跑完自动存」「全失败不存」两条核心契约、路由层测试，**全部通过**
- **浏览器端到端验证**（本次会话亲自操作，非转述）：种入两条记录 → 列表正确
  倒序显示 → 按代码筛选 2→1 条 → 查看详情渲染正确 → `window.confirm` 拒绝时
  不删除（验证确认门槛真的生效）→ 用 JS 接管 confirm 后删除成功 → 空态文案正确
  显示「还没有历史记录」

---

## 环境要点（换机器必看）

1. **`backend/.env` 必须有 `SEC_CONTACT="姓名 邮箱"`**，否则 SEC 相关功能启动即抛
   `MissingContact`。该文件已 gitignore，换机器要重建。
2. **本机 Norton 杀软做 HTTPS 中间人**，重签所有证书。已接 `truststore` 走系统
   证书库解决。**绝不能改成 `verify=False`**。
3. 使用者在 **UTC+4（阿布扎比）**，美股盘中是当地晚上；所有「今天/隔夜」的判断
   一律以纽约时间为准。
4. **本机后端进程默认没开 `--reload`**：改了 Python 代码后，旧进程还在跑旧代码，
   前端请求会 404（本次会话就踩过这个坑）。开发时用
   `uvicorn app:app --port 8900 --reload`，或改完代码手动重启进程。

---

## 跑起来

```bash
# 后端（开发时建议加 --reload）
cd backend && .venv/Scripts/python -m uvicorn app:app --port 8900 --reload
# 前端
cd frontend && npm run dev      # http://localhost:5899
# 测试
cd backend && .venv/Scripts/python -m pytest tests/ -q -m "not live"
cd backend && .venv/Scripts/python -m pytest tests/ -q -m live
```

---

## 已知限制（非 bug，后续可增强）

1. **财务趋势 Q4 缺失**：`_derive_standalone_quarters`（**执行顺序 bug 已修复，
   现在真的能推算 Q1/Q2/Q3**）唯独推不出 Q4——Q4 = FY − 9M，但 `merge_series`
   按 end 去重时会把 10-K 的 FY 条目丢掉（end 与 9M 相同）。要补 Q4 需在
   `merge_series` 里区分 FY 与 9M，或在 `_derive_standalone_quarters` 里
   额外处理 FY 条目。
2. **SEC API 限流**：高并发请求时可能触发 502，前端显示「暂无数据」，刷新即可恢复。

---

## 待办

1. **`AskAiButton.tsx` 完全没接双语**——本次扫描发现，约 20 处硬编码中文
   （对话框标题、快捷问题、错误提示等）。该组件被多个页面复用，是目前双语
   覆盖里最大的一块缺口，值得单独排一次。
2. **笔记 kind 标签的语言一致性**：`Notes.tsx` / `Debate.tsx` / `Intel.tsx` /
   `DailyReview.tsx` 存笔记时用 `t()` 存 kind 值，导致「中文界面存的笔记」和
   「英文界面存的笔记」标签文字不一致（颜色仍对得上，`KIND_COLOR` 两种语言都
   映射了）。彻底解决需要改成存稳定 code、渲染时再翻译，工作量比原地打补丁大，
   本次未做。
3. **前端页面逐页浏览器实测**：本次亲自验证了 Debate 页（新辩论 tab + 历史记录
   全流程）。DailyReview / StockData / Sectors / Watchlist / Portfolio / Notes /
   Intel 这几页只过了 tsc/build，**没有逐页在浏览器里点过**——之前文档说
   「全部通过」是不可靠的说法，请勿直接采信，需要就自己点一遍或让下一次会话
   验证。

---

## 关键文档

- 设计：`docs/superpowers/specs/2026-08-15-us-first-rework-design.md`
- Plan 1 详细计划：`docs/superpowers/plans/2026-08-15-usdata-layer.md`
- Plan 2/3 紧凑计划：`docs/superpowers/plans/2026-08-15-plan2-3-tools-frontend.md`
- 许可证与归属：`NOTICE.md`（Apache 2.0 第 4 条的改动标注义务）
