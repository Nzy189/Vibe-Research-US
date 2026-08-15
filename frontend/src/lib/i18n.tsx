/**
 * 中英双语。
 *
 * 为什么用 Context 而不是像 useDarkMode 那样只用 hook：暗色模式的副作用是给
 * <html> 加类名，全局生效，各组件各存一份 state 也无所谓。语言不同——切换时
 * 每个用到文案的组件都必须重渲染，各存各的会导致点了切换只有按钮所在的组件变了。
 *
 * 字典用扁平 key + as const，让 t() 的参数类型收敛成字面量联合：写错 key 是编译
 * 期报错，而不是运行时显示成一串 key 名。
 *
 * 注意：带 `sh.` 前缀的是 A 股专用文案。本 fork 最终会删掉 A 股页面，届时这些
 * 字典行一并删除即可（见 NOTICE.md 的改动说明）。
 */
import {
  createContext, useCallback, useContext, useEffect, useMemo, useState,
  type ReactNode,
} from "react";

import { storageGet, storageSet } from "@/lib/storage";

export type Locale = "zh" | "en";

const DICT = {
  // —— 品牌与外壳 ——
  // tagline 暂不写死市场：A 股移除尚未完成，写「美股」会与当前实际显示的内容不符。
  "app.tagline": { zh: "个人 AI 投研系统", en: "Personal AI Research" },
  "app.docTitle": {
    zh: "Vibe-Research · 个人 AI 投研系统",
    en: "Vibe-Research · Personal AI Research Dashboard",
  },
  "app.disclaimerShort": { zh: "不荐股 · 不预测 · 无倾向", en: "No picks · No forecasts · No bias" },

  // —— 导航 ——
  "nav.dailyReview": { zh: "每日复盘", en: "Daily Review" },
  "nav.intel": { zh: "资讯雷达", en: "News Radar" },
  "nav.sectors": { zh: "板块中心", en: "Sectors" },
  "nav.stockData": { zh: "个股数据", en: "Stock Data" },
  "nav.debate": { zh: "多空辩论", en: "Bull vs Bear" },
  "nav.watchlist": { zh: "自选股", en: "Watchlist" },
  "nav.portfolio": { zh: "我的持仓", en: "Portfolio" },
  "nav.myReports": { zh: "我的研报", en: "My Research" },
  "nav.notes": { zh: "研究记录", en: "Research Log" },
  "nav.settings": { zh: "接入 AI", en: "Connect AI" },

  // —— 板块快捷入口 ——
  "sector.humanoid": { zh: "人形机器人", en: "Humanoid Robotics" },
  "sector.aiComputing": { zh: "AI 算力", en: "AI Compute" },
  "sector.hbm": { zh: "HBM", en: "HBM" },
  "sector.cpo": { zh: "光互联", en: "Optical Interconnect" },
  "sector.space": { zh: "商业航天", en: "Commercial Space" },
  "sector.pharma": { zh: "生物医药", en: "Biopharma" },

  // —— 页脚 ——
  "footer.light": { zh: "亮色", en: "Light" },
  "footer.dark": { zh: "暗色", en: "Dark" },
  "footer.expand": { zh: "展开", en: "Expand" },
  "footer.collapse": { zh: "收起", en: "Collapse" },
  "footer.contact": { zh: "联系作者", en: "Contact" },
  "footer.language": { zh: "English", en: "中文" },
  "footer.languageTitle": { zh: "Switch to English", en: "切换为中文" },

  // —— 通用 ——
  "common.loading": { zh: "加载中…", en: "Loading…" },
  "common.refresh": { zh: "刷新", en: "Refresh" },
  "common.refreshPrice": { zh: "刷新价格", en: "Refresh prices" },
  "common.add": { zh: "增加", en: "Add" },
  "common.remove": { zh: "移除", en: "Remove" },
  "common.askAi": { zh: "问 AI", en: "Ask AI" },
  "common.name": { zh: "名称", en: "Name" },
  "common.price": { zh: "现价", en: "Price" },
  "common.changePct": { zh: "涨跌%", en: "Chg %" },
  "common.turnover": { zh: "成交额", en: "Turnover" },
  "common.mcap": { zh: "总市值", en: "Market Cap" },
  "common.floatMcap": { zh: "流通市值", en: "Float Cap" },
  "common.industry": { zh: "行业", en: "Industry" },
  "common.concept": { zh: "概念", en: "Theme" },
  "common.count": { zh: "家数", en: "Count" },
  "common.inflow": { zh: "流入", en: "Inflow" },
  "common.outflow": { zh: "流出", en: "Outflow" },
  "common.noQuote": { zh: "行情未接通", en: "Quotes unavailable" },
  "common.noData": {
    zh: "暂无数据：可能是非交易时段或数据源暂时不可用，可点「大盘指数」旁的刷新重试",
    en: "No data: markets may be closed or the source is temporarily unavailable. Try the refresh next to Indices.",
  },
  "common.disclaimer": {
    zh: "只做客观陈述与多视角分析，不预测涨跌、不推荐任何标的、不构成投资建议。",
    en: "Objective data and multi-perspective analysis only. No price forecasts, no recommendations, not investment advice.",
  },
  "disclaimer.compact": {
    zh: "Vibe-Research 只客观呈现公开数据与榜单，不推荐个股、不预测涨跌、不构成投资建议。",
    en: "Vibe-Research presents public data and rankings objectively. No stock recommendations, no price forecasts, not investment advice.",
  },
  "disclaimer.intro": {
    zh: "Vibe-Research 是一个中立的信息整理与 AI 接入工具。榜单均为",
    en: "Vibe-Research is a neutral data-aggregation and AI-integration tool. All rankings are ",
  },
  "disclaimer.objectiveData": { zh: "客观公开数据", en: "objective public data" },
  "disclaimer.middle": { zh: "；本产品", en: "; this product " },
  "disclaimer.factsOnly": {
    zh: "只呈现事实，不推荐个股、不预测涨跌、不给买卖时机、不构成投资建议",
    en: "presents facts only — no stock recommendations, no price forecasts, no timing calls, not investment advice",
  },
  "disclaimer.tail": {
    zh: "；看板内所有分析方向均由你自己配置的 AI 给出，与本产品无关。请自行核实并独立决策，风险自担。",
    en: ". All analysis in this dashboard comes from the AI you configure yourself and is unaffiliated with this product. Verify independently, decide for yourself, and assume your own risk.",
  },
  "common.objectiveList": {
    zh: "客观公开榜单，非推荐 / 非预测 / 不构成投资建议",
    en: "Public objective rankings — not recommendations, not forecasts, not investment advice",
  },

  // —— 首页 ——
  "daily.title": { zh: "每日复盘", en: "Daily Review" },
  "daily.subtitle": {
    zh: "大盘 / 情绪 / 板块资金一屏看全，交给你的 AI 做复盘",
    en: "Indices, sentiment and sector flows on one screen — your AI writes the recap",
  },
  "daily.noteKind": { zh: "复盘", en: "Recap" },
  "daily.aiPromptPrefix": {
    zh: "以下是今天大盘的客观数据：",
    en: "Here is today's objective market data:",
  },
  "daily.dataSummaryLabel": { zh: "今日大盘数据", en: "Today's market data" },
  "common.rank": { zh: "#", en: "#" },
  "common.firms": { zh: "家", en: "firms" },
  "sh.boardsUnit": { zh: "板", en: "d" },
  "daily.indices": { zh: "大盘指数", en: "Market Indices" },
  "daily.indicesMissing": { zh: "（指数数据未取到）", en: "(index data unavailable)" },
  "daily.global": { zh: "全球市场", en: "Global Markets" },
  "daily.globalSub": {
    zh: "隔夜外围 · A 股常看美股 / 港股脸色",
    en: "Overnight global markets",
  },
  "daily.watched": { zh: "关注股票", en: "Watchlist" },
  "daily.watchedEmpty": {
    zh: "加上你关注的股票，随时看它们的实时价格与涨跌。数据存本地，不上传。",
    en: "Add the tickers you follow to see live prices and changes. Stored locally, never uploaded.",
  },
  "daily.watchedAddPlaceholder": {
    zh: "加自选：可批量，如 AAPL MSFT",
    en: "Add tickers (space-separated), e.g. AAPL MSFT",
  },
  "daily.aiRecap": { zh: "AI 当日复盘", en: "AI Daily Recap" },
  "daily.aiRecapRun": { zh: "让 AI 复盘今天", en: "Run today's recap" },
  "daily.aiRecapRerun": { zh: "重新复盘", en: "Re-run recap" },
  "daily.aiRecapFailed": { zh: "复盘失败", en: "Recap failed" },
  "daily.aiRecapHint": {
    zh: "点上方按钮，系统把当天客观数据打包给你的 AI，由它生成复盘。",
    en: "Press the button above — the app packages today's objective data and your AI writes the recap.",
  },
  "daily.aiRecapNote": {
    zh: "分析是它给的，我们只负责喂数据。",
    en: "The analysis is your model's; we only supply the data.",
  },
  "daily.aiNotConnected": { zh: "还没接入 AI。", en: "No AI connected yet." },
  "daily.aiConnectFirst": { zh: "先去接入你的 AI", en: "Connect your AI first" },
  "daily.aiConnectSuffix": { zh: "，之后一键出复盘。", en: " — then recaps are one click away." },
  "daily.aiPrompt": {
    zh: "请用中文做一段当天大盘复盘：整体涨跌、主要指数表现、盘面值得注意的点。",
    en: "Write a recap of today's US market: overall direction, major index performance, and what stood out.",
  },
  "daily.qToday": { zh: "今天大盘怎么走", en: "How did the market move today?" },
  "daily.qLeaders": { zh: "哪些指数领涨领跌", en: "Which indices led and lagged?" },
  "daily.qNotable": { zh: "盘面有什么值得注意", en: "What is worth noting today?" },
  "daily.breadth": { zh: "大盘宽度", en: "Market Breadth" },
  "daily.advancers": { zh: "上涨家数", en: "Advancers" },
  "daily.decliners": { zh: "下跌家数", en: "Decliners" },
  "daily.unchanged": { zh: "平盘", en: "Unchanged" },
  "daily.sentiment": { zh: "市场情绪", en: "Market Sentiment" },
  "daily.turnoverTop": { zh: "全市场成交额 TOP20", en: "Top 20 by Turnover" },
  "daily.sectorFlow": { zh: "板块资金趋势榜", en: "Sector Fund Flows" },
  "daily.sectorFlowSub": { zh: "板块级净流入 / 流出", en: "Net inflow / outflow by sector" },
  "daily.sectorFlowSort": { zh: "行业 · 按今日净流入排序", en: "By today's net inflow" },
  "daily.rotation": { zh: "资金轮动", en: "Fund Rotation" },
  "daily.netInflowToday": { zh: "今日净流入", en: "Net inflow today" },
  "daily.inflowTop": { zh: "流入 Top", en: "Top inflows" },
  "daily.outflowTop": { zh: "流出 Top", en: "Top outflows" },

  // —— 美股首页（长期持有导向）——
  "daily.session.pre": { zh: "盘前", en: "Pre-market" },
  "daily.session.open": { zh: "盘中", en: "Market open" },
  "daily.session.after": { zh: "盘后", en: "After hours" },
  "daily.session.closed": { zh: "休市", en: "Closed" },
  "daily.nyTime": { zh: "纽约时间", en: "New York time" },
  "daily.sectorPerf": { zh: "板块表现", en: "Sector Performance" },
  "daily.sectorPerfSub": {
    zh: "11 只 GICS 板块 ETF · 按涨跌幅排序",
    en: "11 GICS sector ETFs, ranked by change",
  },
  "daily.breadthSub": { zh: "板块上涨 / 下跌家数", en: "Sectors advancing / declining" },
  "daily.earnings": { zh: "财报日历", en: "Earnings Calendar" },
  "daily.earningsSub": {
    zh: "今日公布财报的公司 · 自选股高亮",
    en: "Reporting today — your watchlist is highlighted",
  },
  "daily.earningsEmpty": { zh: "今日无公司公布财报", en: "No earnings scheduled today" },
  "daily.epsForecast": { zh: "EPS 预期", en: "EPS forecast" },
  "daily.macro": { zh: "利率环境", en: "Rate Environment" },
  "daily.macroSub": {
    zh: "美债收益率曲线 · 10Y-2Y 利差为负即倒挂",
    en: "Treasury curve — a negative 10Y-2Y spread means inversion",
  },
  "daily.spread": { zh: "10Y-2Y 利差", en: "10Y-2Y spread" },
  "daily.inverted": { zh: "倒挂", en: "Inverted" },
  "daily.normal": { zh: "正常", en: "Normal" },
  "common.symbol": { zh: "代码", en: "Symbol" },
  "common.sector": { zh: "板块", en: "Sector" },
  "common.volume": { zh: "成交量", en: "Volume" },

  "sectors.etfNote": {
    zh: "以 SPDR 的 11 只 GICS 板块 ETF 代表各板块 · 点击进入个股页查看该 ETF 详情",
    en: "Sectors represented by the 11 SPDR GICS sector ETFs — click through for ETF details",
  },

  // —— 财报速览 ——
  "snap.title": { zh: "财报速览", en: "Earnings Snapshot" },
  "snap.note": {
    zh: "客观指标机械分档，不评级、不预测",
    en: "Mechanical banding of objective metrics — no ratings, no forecasts",
  },
  "snap.revenueYoy": { zh: "营收同比", en: "Revenue YoY" },
  "snap.netIncomeYoy": { zh: "净利同比", en: "Net income YoY" },
  "snap.yoyNote": { zh: "对比去年同季", en: "vs. same quarter last year" },
  "snap.cashQuality": { zh: "利润含金量", en: "Cash quality" },
  "snap.cashQualitySub": { zh: "经营现金流 / 净利", en: "Op. cash flow / net income" },
  "snap.debtRatio": { zh: "资产负债率", en: "Debt ratio" },
  "snap.debtRatioSub": { zh: "总负债 / 总资产", en: "Liabilities / assets" },
  "snap.peTtm": { zh: "PE (TTM)", en: "P/E (TTM)" },
  "snap.peForward": { zh: "前瞻", en: "Fwd" },
  "snap.pePercentile": { zh: "估值分位", en: "Valuation percentile" },
  "snap.bandHigh": { zh: "位于近五年 80 分位以上", en: "Above the 5-yr 80th percentile" },
  "snap.bandUpper": { zh: "位于 50-80 分位", en: "Between the 50th and 80th" },
  "snap.bandLower": { zh: "位于 20-50 分位", en: "Between the 20th and 50th" },
  "snap.bandLow": { zh: "位于 20 分位以下", en: "Below the 20th percentile" },
  "snap.samples": { zh: "分位样本数", en: "Percentile samples" },

  // —— 个股页 ——
  "stock.title": { zh: "个股数据", en: "Stock Data" },
  "stock.subtitle": {
    zh: "输入美股代码，一屏看全估值、财报、申报与技术位置",
    en: "Enter a US ticker for valuation, financials, filings and technicals on one screen",
  },
  "stock.placeholder": { zh: "美股代码，如 AAPL", en: "US ticker, e.g. AAPL" },
  "stock.search": { zh: "查询", en: "Search" },
  "stock.emptyHint": {
    zh: "输入一个美股代码开始，例如 AAPL、MSFT、NVDA。",
    en: "Enter a US ticker to begin — for example AAPL, MSFT or NVDA.",
  },
  "stock.valuation": { zh: "估值", en: "Valuation" },
  "stock.analyst": { zh: "分析师预期", en: "Analyst Estimates" },
  "stock.targetMean": { zh: "目标价均值", en: "Mean target" },
  "stock.targetRange": { zh: "目标价区间", en: "Target range" },
  "stock.rating": { zh: "评级", en: "Rating" },
  "stock.coverage": { zh: "覆盖机构", en: "Analysts" },
  "stock.ratingNote": {
    zh: "以上为第三方分析师观点，非本产品意见",
    en: "Third-party analyst views — not this product's opinion",
  },
  "stock.financials": { zh: "财务趋势", en: "Financial Trend" },
  "stock.financialsSub": {
    zh: "SEC XBRL · 流量项为单季口径",
    en: "SEC XBRL — flow items are single-quarter",
  },
  "stock.filings": { zh: "SEC 申报", en: "SEC Filings" },
  "stock.technicals": { zh: "技术位置", en: "Technical Position" },
  "stock.profile": { zh: "公司概况", en: "Company Profile" },
  "stock.employees": { zh: "员工数", en: "Employees" },
  "stock.metricRevenue": { zh: "营收", en: "Revenue" },
  "stock.metricNetIncome": { zh: "净利", en: "Net income" },
  "stock.metricEps": { zh: "稀释 EPS", en: "Diluted EPS" },
  "stock.metricAssets": { zh: "总资产", en: "Assets" },
  "stock.metricLiabilities": { zh: "总负债", en: "Liabilities" },
  "stock.metricOcf": { zh: "经营现金流", en: "Operating cash flow" },

  // —— 持仓 ——
  "pf.subtitle": { zh: "自己录、存在本地，实时看浮动盈亏", en: "Enter locally, stored on-device, see unrealized P&L in real time" },
  "pf.askAi": { zh: "让 AI 看我的持仓", en: "Let AI review my portfolio" },
  "pf.aiSug1": { zh: "我的持仓集中在哪些方向", en: "What themes are my positions concentrated in" },
  "pf.aiSug2": { zh: "结构上有什么风险", en: "What structural risks do I have" },
  "pf.aiSug3": { zh: "帮我梳理一下", en: "Walk me through my portfolio" },
  "pf.localOnly": {
    zh: "持仓只存在你本地，不上传、不进仓库。行情每半小时自动刷新，也可手动刷新。本产品不提供标的、不给建议，只帮你把自己的账理清楚。",
    en: "Holdings are stored locally only — never uploaded. Quotes auto-refresh every 30 min, or manually. This product provides no recommendations — it just helps you track your positions.",
  },
  "pf.totalValue": { zh: "总市值", en: "Total value" },
  "pf.totalCost": { zh: "总成本", en: "Total cost" },
  "pf.unrealizedPnl": { zh: "浮动盈亏", en: "Unrealized P&L" },
  "pf.pnlRatio": { zh: "盈亏比例", en: "P&L ratio" },
  "pf.addHolding": { zh: "添加持仓", en: "Add holding" },
  "pf.tickerLabel": { zh: "股票代码", en: "Ticker" },
  "pf.tickerPh": { zh: "如 AAPL", en: "e.g. AAPL" },
  "pf.sharesLabel": { zh: "数量（股）", en: "Shares" },
  "pf.sharesPh": { zh: "如 100", en: "e.g. 100" },
  "pf.costLabel": { zh: "成本价", en: "Cost price" },
  "pf.costPh": { zh: "如 185.5，可负", en: "e.g. 185.5, can be negative" },
  "pf.weightedAvgNote": { zh: "同一代码再次添加会按加权平均成本合并（加仓）。", en: "Adding the same ticker again merges at weighted-average cost." },
  "pf.holdingsDetail": { zh: "持仓明细", en: "Holdings detail" },
  "pf.updatedAt": { zh: "更新于", en: "Updated" },
  "pf.emptyHint": { zh: "还没有持仓记录，用上面的表单添加一笔。", en: "No holdings yet — add one using the form above." },
  "pf.colQty": { zh: "数量", en: "Qty" },
  "pf.colCost": { zh: "成本", en: "Cost" },
  "pf.colMktValue": { zh: "市值", en: "Mkt value" },
  "pf.colFloatPnl": { zh: "浮动盈亏", en: "Float P&L" },
  "pf.colPnlPct": { zh: "盈亏%", en: "P&L %" },
  "pf.addClose": { zh: "添加清仓记录", en: "Add closed position" },
  "pf.closeDate": { zh: "清仓日期", en: "Close date" },
  "pf.closePrice": { zh: "清仓价", en: "Close price" },
  "pf.closePricePh": { zh: "卖出价", en: "Sell price" },
  "pf.closeShares": { zh: "股数", en: "Shares" },
  "pf.closeCost": { zh: "买入成本", en: "Buy cost" },
  "pf.closeCostPh": { zh: "成本价，可负", en: "Cost, can be negative" },
  "pf.record": { zh: "记录", en: "Record" },
  "pf.closedTitle": { zh: "已清仓", en: "Closed positions" },
  "pf.realizedTotal": { zh: "已实现盈亏合计", en: "Total realized P&L" },
  "pf.closedEmpty": { zh: "还没有清仓记录。卖出后在上面记一笔，作为已实现盈亏的历史。", en: "No closed positions yet. Record one after selling to keep a history of realized P&L." },
  "pf.errBadTicker": { zh: "请输入美股代码，如 AAPL", en: "Enter a US ticker, e.g. AAPL" },
  "pf.errSharesCost": { zh: "数量须大于 0，成本价请填数字（可为负）", en: "Shares must be > 0; enter a number for cost (can be negative)" },
  "pf.errAddFail": { zh: "添加失败", en: "Failed to add" },
  "pf.errLoadFail": { zh: "加载失败", en: "Failed to load" },
  "pf.errCloseTicker": { zh: "清仓记录：请输入美股代码", en: "Close record: enter a US ticker" },
  "pf.errCloseDate": { zh: "请选清仓日期", en: "Select a close date" },
  "pf.errCloseNumbers": { zh: "清仓价 / 股数须大于 0，成本请填数字（可为负）", en: "Close price / shares must be > 0; enter a number for cost" },
  "pf.errCloseFail": { zh: "添加清仓记录失败", en: "Failed to add close record" },
  "pf.aiContextEmpty": { zh: "我的持仓：暂无记录。", en: "Portfolio: no records." },

  // —— 研究记录 ——
  "notes.kindReflection": { zh: "反思审计", en: "Reflect & Audit" },
  "intel.kindDigest": { zh: "今日要点", en: "Today's Key Points" },
  "notes.subtitle": { zh: "把 AI 复盘 / 要点 / 问答沉淀在本地，随时回看。数据只存本地、不上传。", en: "Save AI recaps, key points and Q&A locally for review anytime. Stored on-device, never uploaded." },
  "notes.clear": { zh: "清空", en: "Clear all" },
  "notes.confirmClear": { zh: "清空所有研究记录？", en: "Clear all research notes?" },
  "notes.emptyIcon": { zh: "还没有记录。", en: "No notes yet." },
  "notes.emptyHint": { zh: "在「每日复盘」「资讯雷达」或「问 AI」里点", en: "In Daily Review, News Radar or Ask AI, click" },
  "notes.saveBtn": { zh: "「存入沉淀」", en: "\"Save note\"" },
  "notes.emptySuffix": { zh: "保存分析结果。", en: "to save analysis results." },
  "notes.reflecting": { zh: "审计中…", en: "Auditing…" },
  "notes.reflect": { zh: "反思审计", en: "Reflect & audit" },
  "notes.reflectHint": { zh: "让 AI 回头审这段推理：哪些有数据撑着、哪些是脑补、最脆弱的一环在哪", en: "Let AI audit this reasoning: what's data-backed, what's speculation, where's the weakest link" },
  "notes.savedAsNew": { zh: "已存为新记录", en: "Saved as new note" },
  "notes.saveAsNew": { zh: "把审计结果存为新记录", en: "Save audit as new note" },

  // —— 多空辩论 ——
  "debate.subtitle": {
    zh: "同一份客观数据，多方与空方各自立论、互相质疑，最后由中立主持归纳分歧点与验证清单——不给买卖结论，判断留给你自己。",
    en: "Same objective data — bulls and bears argue, cross-examine, then a neutral host summarizes the disagreements and a verification checklist. No trade conclusions; the judgment is yours.",
  },
  "debate.tickerLabel": { zh: "股票代码", en: "Ticker" },
  "debate.tickerPh": { zh: "美股代码，如 AAPL", en: "US ticker, e.g. AAPL" },
  "debate.errBadTicker": { zh: "请输入美股代码，如 AAPL", en: "Enter a US ticker, e.g. AAPL" },
  "debate.depth": { zh: "辩论深度", en: "Depth" },
  "debate.round1": { zh: "一轮 · 各自陈述", en: "1 round · statements only" },
  "debate.round2": { zh: "两轮 · 加交叉反驳", en: "2 rounds · with rebuttals" },
  "debate.start": { zh: "开始辩论", en: "Start debate" },
  "debate.stop": { zh: "中止", en: "Stop" },
  "debate.saved": { zh: "已存入沉淀", en: "Saved to notes" },
  "debate.save": { zh: "存入沉淀", en: "Save to notes" },
  "debate.dossierHint": { zh: "多空双方拿到的是同一份接口实时拉取的数据，谁也不能靠编数字赢。", en: "Both sides get the same real-time data from APIs — no one can win by making up numbers." },
  "debate.missing": { zh: "未取到", en: "Unavailable" },
  "debate.missingHint": { zh: "双方立论时不得臆测这部分", en: "Neither side may speculate on these" },
  "debate.generating": { zh: "生成中…", en: "Generating…" },
  "debate.emptyHint": { zh: "输入一个代码开始。后端会先拉一份客观事实底稿，再让多方 / 空方基于同一份数据互相质疑。", en: "Enter a ticker to begin. The backend builds an objective dossier first, then bulls / bears argue from the same data." },
  "debate.emptySuffix": { zh: "产出的是「分歧点 + 验证清单」，不是买卖建议。", en: "Output is disagreements + a verification checklist — not trade advice." },
  "debate.cost1": { zh: "一轮约 100 秒 · 3 次模型调用 · 约 3.5 万字进上下文", en: "~100s · 3 model calls · ~35k tokens in context" },
  "debate.cost2": { zh: "两轮约 3 分钟 · 5 次模型调用 · 约 6 万字进上下文", en: "~3 min · 5 model calls · ~60k tokens in context" },
  "debate.costTail": { zh: "（每个角色都会带上完整底稿）。其中拉底稿约 35 秒、走公开数据接口，不消耗 token。省额度可用「订阅接入」的本机 CLI，或选中档模型——数据已备齐，模型只做组织和表达。", en: "(Every role gets the full dossier.) Dossier fetch takes ~35s via public APIs, no token cost. Use a CLI subscription or a mid-tier model to save — data is ready, the model just organizes and expresses." },
  "debate.statusFetching": { zh: "正在拉取客观事实底稿…", en: "Fetching objective dossier…" },
  "debate.statusDossierReady": { zh: "底稿就绪，辩论开始", en: "Dossier ready — debate starting" },
  "debate.statusDone": { zh: "辩论完成", en: "Debate complete" },
  "debate.statusAborted": { zh: "已中止", en: "Aborted" },

  // —— 辩论历史 ——
  "debate.tabNew": { zh: "新辩论", en: "New" },
  "debate.tabHistory": { zh: "历史记录", en: "History" },
  "debate.autoSavedHint": {
    zh: "每场辩论完成后自动记录，无需手动保存",
    en: "Every completed debate is recorded automatically — no manual save needed",
  },
  "debate.filterSymbol": { zh: "按代码筛选", en: "Filter by ticker" },
  "debate.filterSymbolPh": { zh: "如 AAPL", en: "e.g. AAPL" },
  "debate.filterFrom": { zh: "起始日期", en: "From" },
  "debate.filterTo": { zh: "结束日期", en: "To" },
  "debate.filterClear": { zh: "清除筛选", en: "Clear filters" },
  "debate.historyEmpty": { zh: "还没有历史记录", en: "No history yet" },
  "debate.historyEmptyFiltered": { zh: "没有匹配筛选条件的记录", en: "No records match the filters" },
  "debate.historyCount": { zh: "条记录", en: "records" },
  "debate.rounds1": { zh: "一轮", en: "1 round" },
  "debate.rounds2": { zh: "两轮", en: "2 rounds" },
  "debate.viewRecord": { zh: "查看", en: "View" },
  "debate.deleteRecord": { zh: "删除", en: "Delete" },
  "debate.backToList": { zh: "← 返回列表", en: "← Back to list" },
  "debate.loadFailed": { zh: "加载失败", en: "Failed to load" },

  // —— 自选股 ——
  "watch.subtitle": { zh: "批量添加、一屏总览你关注的标的。数据只存本地、不上传。", en: "Bulk-add and view all your watchlist tickers on one screen. Stored locally, never uploaded." },
  "watch.liveOff": { zh: "开启实时行情（交易时段每 3 秒自动刷新）", en: "Enable live quotes (auto-refresh every 3s during trading hours)" },
  "watch.liveOn": { zh: "关闭实时行情", en: "Disable live quotes" },
  "watch.live": { zh: "实时行情", en: "Live quotes" },
  "watch.askAi": { zh: "让 AI 读自选", en: "Let AI read watchlist" },
  "watch.aiSug1": { zh: "这几只里哪些估值偏高", en: "Which of these are overvalued" },
  "watch.aiSug2": { zh: "帮我按赛道分组看看", en: "Group them by sector" },
  "watch.aiSug3": { zh: "各自最大的风险点是什么", en: "What's the biggest risk for each" },
  "watch.batchHint": { zh: "批量添加 —— 粘贴一串代码即可（逗号 / 空格 / 换行都行，自动识别美股 ticker）", en: "Bulk-add — paste a list of tickers (comma / space / newline separated, auto-detects US tickers)" },
  "watch.ph": { zh: "如：AAPL MSFT NVDA", en: "e.g.: AAPL MSFT NVDA" },
  "watch.added": { zh: "已添加", en: "Added" },
  "watch.firms": { zh: "只", en: "" },
  "watch.noNew": { zh: "没识别到新的美股代码（可能已在自选里）", en: "No new US tickers found (may already be in watchlist)" },
  "watch.overview": { zh: "自选总览", en: "Watchlist overview" },
  "watch.pausedInactive": { zh: "已暂停（页面未激活）", en: "Paused (page not active)" },
  "watch.pausedClosed": { zh: "非交易时段 · 已暂停", en: "Market closed · paused" },
  "watch.liveEvery3s": { zh: "实时 · 每 3 秒", en: "Live · every 3s" },
  "watch.immediateRefresh": { zh: "立即刷新", en: "Refresh now" },
  "watch.emptyHint": { zh: "还没有自选股，用上面的框粘贴一串代码批量添加。", en: "No watchlist tickers — paste a list of tickers above to bulk-add." },
  "watch.colOpen": { zh: "开盘", en: "Open" },
  "watch.colHigh": { zh: "最高", en: "High" },
  "watch.colLow": { zh: "最低", en: "Low" },
  "watch.aiEmpty": { zh: "还没有自选股。", en: "No watchlist tickers yet." },

  // —— 资讯雷达 ——
  "intel.subtitle": { zh: "多来源资讯中心：AI 帮你跨源捞资讯、提炼要点", en: "Multi-source news hub: AI helps you gather news across sources and extract key points" },
  "intel.tabEvents": { zh: "事件概率", en: "Event Probabilities" },
  "intel.tabEventsDesc": { zh: "全球宏观预期概率（公开数据、免登录只读），后续接入", en: "Global macro implied probabilities (public data, read-only), coming soon" },
  "intel.tabFilings": { zh: "SEC 申报", en: "SEC Filings" },
  "intel.tabFilingsDesc": { zh: "汇总关注列表里各个股的近期 SEC 申报（10-K / 10-Q / 8-K）", en: "Recent SEC filings (10-K / 10-Q / 8-K) for your watchlist" },
  "intel.tabNews": { zh: "公开新闻", en: "Public News" },
  "intel.tabNewsDesc": { zh: "汇总关注列表里各个股的近期新闻（公开源）", en: "Recent public news for your watchlist" },
  "intel.tabInvNews": { zh: "Investment News", en: "Investment News" },
  "intel.tabInvNewsDesc": { zh: "12 赛道全球公开 RSS 资讯（集成自 investment-news 仓库）", en: "12-track global public RSS news (integrated from investment-news repo)" },
  "intel.integrated": { zh: "集成", en: "Integrated" },
  "intel.sourceStats": { zh: "个公开源 · 近", en: "public sources · last" },
  "intel.sourceDays": { zh: "天 · 更新于", en: "days · updated at" },
  "intel.trackCount": { zh: "12 赛道 · 108 个公开源", en: "12 tracks · 108 public sources" },
  "intel.extractAll": { zh: "一键提炼全部要点", en: "Extract all key points" },
  "intel.extracting": { zh: "提炼中", en: "Extracting" },
  "intel.refreshing": { zh: "抓取中…", en: "Fetching…" },
  "intel.todayKey": { zh: "今日要点", en: "Today's Key Points" },
  "intel.reExtract": { zh: "重新提炼", en: "Re-extract" },
  "intel.aiReading": { zh: "AI 正在读这个赛道的资讯…", en: "AI is reading this track's news…" },
  "intel.noAiHint": { zh: "还没接入 AI。", en: "No AI connected." },
  "intel.connectAiPrefix": { zh: "先接入你的 AI", en: "Connect your AI first" },
  "intel.connectAiSuffix": { zh: "，即可一键提炼本赛道今日要点。", en: " to enable one-click key-point extraction." },
  "intel.extractOne": { zh: "让 AI 提炼今日要点", en: "Let AI extract today's key points" },
  "intel.noTrackUpdate": { zh: "该赛道暂无更新", en: "No updates for this track" },
  "intel.noDataHint": { zh: "还没有抓取资讯，点上方", en: "No news fetched yet. Click" },
  "intel.noDataBold": { zh: "「刷新」", en: "\"Refresh\"" },
  "intel.noDataSuffix": { zh: "拉取（约 20-40 秒）。", en: "above to fetch (~20-40s)." },
  "intel.feedWatching": { zh: "关注", en: "Watching" },
  "intel.feedFilings": { zh: "申报", en: "filings" },
  "intel.feedNews": { zh: "新闻", en: "news" },
  "intel.feedUnits": { zh: "条", en: "" },
  "intel.feedRecent": { zh: "（近期）", en: "(recent)" },
  "intel.fetching": { zh: "拉取中…", en: "Fetching…" },
  "intel.noWatchHint": { zh: "还没有关注股票。到", en: "No watchlist tickers. Go to" },
  "intel.goToDaily": { zh: "「每日复盘」", en: "\"Daily Review\"" },
  "intel.noWatchSuffix": { zh: "加自选（美股代码），这里会汇总它们的", en: " to add tickers — their" },
  "intel.noWatchTail": { zh: "。", en: " will be aggregated here." },
  "intel.noFilings": { zh: "关注列表里的个股近期暂无申报。", en: "No recent filings for watchlist tickers." },
  "intel.noNews": { zh: "关注列表里的个股近期暂无新闻。", en: "No recent news for watchlist tickers." },
  "intel.summarizingFilings": { zh: "正在汇总关注股的申报…", en: "Summarizing watchlist filings…" },
  "intel.summarizingNews": { zh: "正在汇总关注股的新闻…", en: "Summarizing watchlist news…" },
  "intel.depNoteTail": { zh: "（安装后新闻即可用）", en: "(news will work after installation)" },
  "intel.comingSoon": { zh: "该数据源规划中——可先用右侧「Investment News」看 12 赛道公开资讯，或用「A 股公告 / 公开新闻」看关注股动态。", en: "This data source is planned — use Investment News for 12-track public news, or SEC Filings / Public News for watchlist updates." },
  "intel.footerHint": {
    zh: "只做公开信息聚合、不做推荐、不预测涨跌。公告 / 新闻均来自你关注列表里个股的公开披露与公开源；赛道资讯已按合规词表过滤。今日要点由你自己配置的 AI 提炼。",
    en: "Public information aggregation only — no recommendations, no price forecasts. Filings / news come from public disclosures and sources for your watchlist tickers; track news is filtered by a compliance glossary. Key points are extracted by the AI you configure yourself.",
  },
  "intel.errLoadFail": { zh: "加载失败", en: "Failed to load" },
  "intel.errRefreshFail": { zh: "刷新失败", en: "Failed to refresh" },
  "intel.errExtractFail": { zh: "生成失败", en: "Failed to extract" },

  // —— A 股专用（本 fork 移除 A 股时连同这些字典行一起删）——
  "sh.shortTermMood": { zh: "短线情绪", en: "Short-term Sentiment" },
  "sh.shortTermMoodSub": {
    zh: "连板股 · 打板情绪 · 客观公开榜单",
    en: "Consecutive limit-ups — objective public rankings",
  },
  "sh.limitUp": { zh: "涨停", en: "Limit up" },
  "sh.limitDown": { zh: "跌停", en: "Limit down" },
  "sh.limitUpPct": { zh: "涨停%", en: "Limit up %" },
  "sh.realLimitUp": { zh: "真实涨停", en: "True limit-ups" },
  "sh.realLimitDown": { zh: "真实跌停", en: "True limit-downs" },
  "sh.streak": { zh: "连板", en: "Streak" },
  "sh.streak2plus": { zh: "连板（2板+）", en: "Streak (2+ days)" },
  "sh.streakNone": { zh: "今日无 2 板以上个股", en: "No 2+ day streaks today" },
  "sh.streakSub": {
    zh: "连板股（2 板以上连续涨停）· 客观公开榜单，非推荐 / 非预测",
    en: "Stocks with 2+ consecutive limit-ups — objective public rankings, not recommendations",
  },
  "sh.maxStreak": { zh: "最高连板", en: "Longest streak" },
  "sh.sealRate": { zh: "封板率", en: "Seal rate" },
  "sh.sealRateSub": { zh: "封住 / 尝试涨停", en: "Sealed / attempted" },
  "sh.brokenRate": { zh: "炸板率", en: "Break rate" },
  "sh.brokenRateSub": { zh: "炸板 / 尝试涨停", en: "Broken / attempted" },
  "sh.promoteRate": { zh: "晋级率", en: "Promotion rate" },
  "sh.promoteRateSub": { zh: "昨涨停今又停", en: "Yesterday's limit-ups repeating" },
  "sh.activity": { zh: "活跃度", en: "Activity" },
  "sh.activityScale": { zh: "冰点 / 普通 / 活跃 / 亢奋", en: "Frozen / Normal / Active / Frenzied" },
  "sh.speculation": { zh: "题材投机", en: "Theme speculation" },
  "sh.speculationScale": {
    zh: "冰点 / 偏弱 / 中性 / 偏强 / 普涨",
    en: "Frozen / Weak / Neutral / Strong / Broad rally",
  },
} as const;

export type MessageKey = keyof typeof DICT;

const STORAGE_KEY = "vr-locale";

function detectLocale(): Locale {
  const saved = storageGet(STORAGE_KEY);
  if (saved === "zh" || saved === "en") return saved;
  // 没存过就跟随浏览器：中文环境用中文，其余一律英文
  if (typeof navigator !== "undefined" && /^zh\b/i.test(navigator.language || "")) {
    return "zh";
  }
  return "en";
}

type Ctx = {
  locale: Locale;
  setLocale: (l: Locale) => void;
  toggle: () => void;
  t: (key: MessageKey) => string;
};

const LocaleContext = createContext<Ctx | null>(null);

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(detectLocale);

  useEffect(() => {
    storageSet(STORAGE_KEY, locale);
    // 让 <html lang> 跟着变：影响浏览器翻译提示、屏幕阅读器发音、CSS :lang() 选择器
    document.documentElement.lang = locale === "zh" ? "zh-CN" : "en";
    // 标签页标题在 index.html 里是写死的中文，这里接管，否则切了英文标签still是中文
    document.title = DICT["app.docTitle"][locale];
  }, [locale]);

  const t = useCallback(
    (key: MessageKey) => DICT[key]?.[locale] ?? key,
    [locale],
  );

  const value = useMemo<Ctx>(
    () => ({ locale, setLocale, toggle: () => setLocale((l) => (l === "zh" ? "en" : "zh")), t }),
    [locale, t],
  );

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useI18n(): Ctx {
  const ctx = useContext(LocaleContext);
  if (!ctx) {
    // 漏挂 Provider 时给出可定位的报错，而不是让 t() 到处返回 undefined
    throw new Error("useI18n 必须在 <LocaleProvider> 内使用（见 main.tsx）");
  }
  return ctx;
}
