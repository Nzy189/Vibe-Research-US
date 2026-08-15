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
    zh: "加自选：可批量，如 600519 000858",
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
