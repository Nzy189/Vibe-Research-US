// Vibe-Research 后端 API 客户端。/api → vite 代理到本地 FastAPI（默认 8900）。
// 后端未启动或数据源异常时抛 ApiError，页面据此优雅降级。

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

// 后端访问密钥（对应后端部署时的 VR_API_KEY，公网部署防蹭用）。只存本地浏览器。
const ACCESS_KEY = "vr-access-key";

export function loadAccessKey(): string {
  try {
    return localStorage.getItem(ACCESS_KEY) || "";
  } catch {
    return "";
  }
}

export function saveAccessKey(key: string) {
  try {
    if (key) localStorage.setItem(ACCESS_KEY, key);
    else localStorage.removeItem(ACCESS_KEY);
  } catch {
    /* 隐私模式等场景 localStorage 不可用 */
  }
}

export function authHeaders(): Record<string, string> {
  const k = loadAccessKey();
  return k ? { Authorization: `Bearer ${k}` } : {};
}

export interface MyReport {
  id: string; name: string; industry: string; size: number; ext: string; ts: number;
}

// 下载/预览研报：带鉴权头 fetch → blob → 触发浏览器下载（<a download> 无法带 Authorization，故走 blob）。
export async function downloadReport(id: string, name: string): Promise<void> {
  const resp = await fetch(`/api/myreports/file/${id}`, { headers: authHeaders() });
  if (!resp.ok) throw new ApiError(`下载失败 HTTP ${resp.status}`, resp.status);
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function request<T>(path: string, method: "GET" | "POST" | "DELETE" = "GET", body?: unknown): Promise<T> {
  let resp: Response;
  const headers: Record<string, string> = { ...authHeaders() };
  const opts: RequestInit = { method };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  if (Object.keys(headers).length > 0) opts.headers = headers;
  try {
    resp = await fetch(`/api${path}`, opts);
  } catch {
    throw new ApiError("连接不到后端，请先启动 backend（uvicorn app:app --port 8900）", 0);
  }
  let payload: any = null;
  try {
    payload = await resp.json();
  } catch {
    /* 非 JSON 响应 */
  }
  if (!resp.ok) {
    if (resp.status === 401) {
      throw new ApiError("后端开启了访问鉴权（VR_API_KEY）：请在「接入 AI」页底部填写后端访问密钥", 401);
    }
    throw new ApiError(payload?.detail || `HTTP ${resp.status}`, resp.status);
  }
  return (payload?.data ?? payload) as T;
}

const get = <T>(path: string) => request<T>(path, "GET");

export interface Quote {
  code: string; name: string;
  price: number | null; open: number | null; high: number | null; low: number | null;
  prev_close: number | null; change_pct: number | null;
  volume: number | null; mcap: number | null; currency: string | null;
}

export interface Valuation {
  pe_ttm: number | null; pe_forward: number | null; pb: number | null; ps: number | null;
  peg: number | null; ev_ebitda: number | null;
  dividend_yield: number | null; market_cap: number | null;
}

export interface Analyst {
  target_mean: number | null; target_high: number | null; target_low: number | null;
  recommendation: string | null; analyst_count: number | null;
}

export interface Profile {
  name: string; sector: string | null; industry: string | null;
  employees: number | null; country: string | null;
  website: string | null; summary: string | null;
}

// 估值分位为自算（美股无现成接口）：历史日线收盘 ÷ 对齐的 TTM EPS 逐日算 PE
export interface ValPercentile {
  current_pe: number | null; percentile: number | null;
  p20: number | null; p50: number | null; p80: number | null; samples: number;
}

export interface KlineBar {
  date: string; open: number | null; high: number | null; low: number | null;
  close: number; volume: number | null;
}

export interface Technicals {
  as_of: string; close: number;
  ma5: number | null; ma20: number | null; ma60: number | null;
  macd_dif: number | null; macd_dea: number | null; macd_hist: number | null;
  rsi14: number | null;
  kdj_k: number | null; kdj_d: number | null; kdj_j: number | null;
  boll_lower: number | null; boll_mid: number | null; boll_upper: number | null;
}

// SEC XBRL：流量项已统一单季口径，可直接同比；存量项（资产/负债）是时点值
export interface XbrlPoint { end: string; val: number; form: string | null }
export interface Financials {
  revenue: XbrlPoint[]; net_income: XbrlPoint[]; eps_diluted: XbrlPoint[];
  assets: XbrlPoint[]; liabilities: XbrlPoint[]; operating_cash_flow: XbrlPoint[];
}

export interface Filing {
  form: string; filed: string; accession: string; title: string; url: string;
}

export interface NewsItem {
  title: string; publisher: string | null; time: string | null; link: string | null;
}

export interface IndexQuote {
  key: string; name: string; price: number | null; change_pct: number | null;
}

export interface SectorEtf {
  symbol: string; name: string; name_en: string;
  price: number | null; change_pct: number | null; volume: number | null;
}

export interface Breadth { up: number; down: number; flat: number; total: number }

export interface MarketOverview {
  indices: IndexQuote[];
  sectors: SectorEtf[];
  breadth: Breadth;
  session: "pre" | "open" | "after" | "closed";
}

export interface YieldRow {
  date: string;
  "1mo"?: number | null; "3mo"?: number | null; "6mo"?: number | null;
  "1y"?: number | null; "2y"?: number | null; "5y"?: number | null;
  "10y"?: number | null; "30y"?: number | null;
  spread_10y_2y: number | null;
}
export interface YieldCurve { unit: string; note: string; rows: YieldRow[] }

export interface EarningsRow {
  symbol: string; name: string; time: string | null; eps_forecast: string | null;
}

// 辩论历史：摘要用于列表/筛选，详情才带完整发言内容（按需再拉，避免列表页把全部
// 辩论正文一次性拖下来）。
export interface DebateSummary { id: string; code: string; rounds: number; ts: number }
export interface DebateStageRecord { stage: string; label: string; content: string }
export interface DebateRecord extends DebateSummary { stages: DebateStageRecord[] }

export interface RadarItem {
  title: string; url: string; time: string; source: string; summary?: string; zh?: string;
}
export interface Industry {
  key: string; name: string; accent: string; total: number; items: RadarItem[];
}
export interface RadarData {
  generated_at: string | null; recent_days: number; industries: Industry[];
  stats: { industries: number; total_sources: number; failed_sources?: number };
}

export interface Holding {
  code: string; name: string; price: number; shares: number; cost: number;
  market_value: number; pnl: number; pnl_pct: number;
}
export interface ClosedPosition {
  code: string; name: string; date: string; price: number; shares: number; cost: number;
  pnl: number; pnl_pct: number;
}
export interface PortfolioData {
  holdings: Holding[];
  totals: { market_value: number; cost: number; pnl: number; pnl_pct: number };
  closed: ClosedPosition[];
  realized_pnl: number;
  updated: string; last_refresh: string | null;
}

const sym = (s: string) => encodeURIComponent(s.trim().toUpperCase());

export const api = {
  health: () => get<{ ok: boolean }>("/health"),

  // 市场层
  indices: () => get<IndexQuote[]>("/market/indices"),
  sectors: () => get<SectorEtf[]>("/market/sectors"),
  marketOverview: () => get<MarketOverview>("/market/overview"),

  // 个股
  quote: (symbols: string) => get<Record<string, Quote>>(`/quote?symbols=${sym(symbols)}`),
  valuation: (s: string) => get<Valuation>(`/valuation?symbol=${sym(s)}`),
  percentile: (s: string) => get<ValPercentile>(`/valuation/percentile?symbol=${sym(s)}`),
  analyst: (s: string) => get<Analyst>(`/analyst?symbol=${sym(s)}`),
  profile: (s: string) => get<Profile>(`/profile?symbol=${sym(s)}`),
  kline: (s: string, period = "1d", range = "1y") =>
    get<KlineBar[]>(`/kline?symbol=${sym(s)}&period=${period}&range=${range}`),
  technicals: (s: string) => get<Technicals>(`/technicals?symbol=${sym(s)}`),
  financials: (s: string, periods = 8) =>
    get<Financials>(`/financials?symbol=${sym(s)}&periods=${periods}`),
  filings: (s: string, forms = "", limit = 20) =>
    get<Filing[]>(`/filings?symbol=${sym(s)}&forms=${encodeURIComponent(forms)}&limit=${limit}`),
  news: (s: string) => get<NewsItem[]>(`/news?symbol=${sym(s)}`),

  // 宏观
  yieldCurve: (days = 30) => get<YieldCurve>(`/macro/yield-curve?days=${days}`),
  earningsCalendar: (date = "") =>
    get<EarningsRow[]>(`/macro/earnings-calendar?date=${encodeURIComponent(date)}`),

  // 与市场无关
  radar: () => get<RadarData>("/radar"),
  radarRefresh: () => request<RadarData>("/radar/refresh", "POST"),
  debates: () => get<DebateSummary[]>("/debates"),
  debate: (id: string) => get<DebateRecord>(`/debates/${encodeURIComponent(id)}`),
  deleteDebate: (id: string) => request<{ ok: boolean }>(`/debates/${encodeURIComponent(id)}`, "DELETE"),
  portfolio: () => get<PortfolioData>("/portfolio"),
  addHolding: (code: string, shares: number, cost: number) => request<PortfolioData>("/portfolio/holding", "POST", { code, shares, cost }),
  removeHolding: (code: string) => request<PortfolioData>(`/portfolio/holding?code=${code}`, "DELETE"),
  refreshPortfolio: () => request<PortfolioData>("/portfolio/refresh", "POST"),
  closePosition: (code: string, date: string, price: number, shares: number, cost: number) =>
    request<PortfolioData>("/portfolio/close", "POST", { code, date, price, shares, cost }),
  removeClosed: (index: number) => request<PortfolioData>(`/portfolio/close?index=${index}`, "DELETE"),
  myReports: () => get<MyReport[]>("/myreports"),
  uploadReport: (name: string, contentB64: string) =>
    request<MyReport>("/myreports", "POST", { name, content_b64: contentB64 }),
  deleteReport: (id: string) => request<{ ok: boolean }>(`/myreports/${id}`, "DELETE"),
};
