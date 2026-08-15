import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, Loader2, FileText, LineChart, Building2, Users } from "lucide-react";
import { PageHeader } from "@/components/ui/PageHeader";
import { GlassCard } from "@/components/ui/GlassCard";
import { AskAiButton } from "@/components/ui/AskAiButton";
import { Disclaimer } from "@/components/ui/Disclaimer";
import { EarningsSnapshot } from "@/components/ui/EarningsSnapshot";
import {
  api,
  type Quote, type Valuation, type ValPercentile, type Analyst, type Profile,
  type Financials, type Filing, type Technicals, type NewsItem, type XbrlPoint,
} from "@/lib/api";
import { useI18n, type Locale, type MessageKey } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// 美股惯例：绿涨红跌。
const pctColor = (p: number | null) =>
  p == null ? "text-muted-foreground" : p > 0 ? "text-success" : p < 0 ? "text-danger" : "text-muted-foreground";

const fmt = (v: number, locale: Locale, digits = 2) =>
  v.toLocaleString(locale === "zh" ? "zh-CN" : "en-US", { maximumFractionDigits: digits });

// 大额金额。中文「亿」是 10^8，英文用 B(10^9)，除数不同——不能直译单位。
const money = (v: number | null | undefined, locale: Locale) => {
  if (v == null) return "—";
  return locale === "zh" ? `${fmt(v / 1e8, locale)} 亿` : `${fmt(v / 1e9, locale)}B`;
};

function Metric({ k, v, sub }: { k: string; v: string; sub?: string }) {
  return (
    <div className="rounded-lg bg-muted/25 p-3">
      <p className="truncate text-[11px] text-muted-foreground" title={k}>{k}</p>
      <p className="mt-1 font-mono text-lg font-bold">{v}</p>
      {sub && <p className="mt-0.5 truncate text-[10px] text-muted-foreground/60">{sub}</p>}
    </div>
  );
}

// 财务趋势的六行。EPS 是每股金额，不能按「亿/B」缩放，单独处理。
const TREND_ROWS: { key: keyof Financials; label: MessageKey; perShare?: boolean }[] = [
  { key: "revenue", label: "stock.metricRevenue" },
  { key: "net_income", label: "stock.metricNetIncome" },
  { key: "eps_diluted", label: "stock.metricEps", perShare: true },
  { key: "operating_cash_flow", label: "stock.metricOcf" },
  { key: "assets", label: "stock.metricAssets" },
  { key: "liabilities", label: "stock.metricLiabilities" },
];

export function StockData() {
  const { t, locale } = useI18n();
  const [params, setParams] = useSearchParams();
  const [input, setInput] = useState(params.get("symbol") || "");
  const [symbol, setSymbol] = useState(params.get("symbol") || "");
  const [loading, setLoading] = useState(false);

  const [quote, setQuote] = useState<Quote | null>(null);
  const [val, setVal] = useState<Valuation | null>(null);
  const [pctl, setPctl] = useState<ValPercentile | null>(null);
  const [analyst, setAnalyst] = useState<Analyst | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [fin, setFin] = useState<Financials | null>(null);
  const [filings, setFilings] = useState<Filing[]>([]);
  const [tech, setTech] = useState<Technicals | null>(null);
  const [news, setNews] = useState<NewsItem[]>([]);

  useEffect(() => {
    if (!symbol) return;
    setLoading(true);
    // 各块独立请求、独立降级：某一块的数据源挂了不该让整页空白。
    const done = () => setLoading(false);
    api.quote(symbol).then((m) => setQuote(m[symbol.toUpperCase()] ?? null)).catch(() => setQuote(null));
    api.valuation(symbol).then(setVal).catch(() => setVal(null));
    api.percentile(symbol).then(setPctl).catch(() => setPctl(null));
    api.analyst(symbol).then(setAnalyst).catch(() => setAnalyst(null));
    api.profile(symbol).then(setProfile).catch(() => setProfile(null));
    api.filings(symbol, "10-K,10-Q,8-K", 12).then(setFilings).catch(() => setFilings([]));
    api.technicals(symbol).then(setTech).catch(() => setTech(null));
    api.news(symbol).then(setNews).catch(() => setNews([]));
    api.financials(symbol, 8).then(setFin).catch(() => setFin(null)).finally(done);
  }, [symbol]);

  const submit = () => {
    const s = input.trim().toUpperCase();
    if (!s) return;
    setSymbol(s);
    setParams({ symbol: s });
  };

  const aiContext = symbol
    ? `${symbol}${quote?.name ? ` (${quote.name})` : ""}: ` +
      `$${quote?.price ?? "—"} ${quote?.change_pct == null ? "" : `${quote.change_pct > 0 ? "+" : ""}${quote.change_pct}%`}, ` +
      `PE(TTM) ${val?.pe_ttm ?? "—"}, ${t("snap.pePercentile")} ${pctl?.percentile ?? "—"}%`
    : "";

  // 财务趋势表的列 = 报告期，取营收序列的期数为准（六项期数一致）
  const periods: string[] = (fin?.revenue ?? []).map((p) => p.end).slice(0, 6);
  const valueAt = (series: XbrlPoint[] | undefined, end: string): number | null =>
    series?.find((p) => p.end === end)?.val ?? null;

  return (
    <div>
      <PageHeader
        title={t("stock.title")}
        subtitle={t("stock.subtitle")}
        actions={symbol ? <AskAiButton context={aiContext} label={t("common.askAi")} /> : undefined}
      />

      <GlassCard className="mb-6">
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value.replace(/[^A-Za-z0-9.\-^]/g, "").slice(0, 12))}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            placeholder={t("stock.placeholder")}
            className="w-60 rounded-lg border border-border bg-black/20 px-3 py-2 text-sm uppercase outline-none focus:border-primary/50"
          />
          <button onClick={submit}
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary/15 px-4 py-2 text-sm font-medium text-primary shadow-glow hover:bg-primary/25">
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            {t("stock.search")}
          </button>
        </div>
      </GlassCard>

      {!symbol ? (
        <GlassCard><p className="py-6 text-center text-sm text-muted-foreground/60">{t("stock.emptyHint")}</p></GlassCard>
      ) : (
        <>
          {/* 行情条 */}
          <GlassCard className="mb-6">
            <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
              <span className="text-xl font-bold">{quote?.name || symbol}</span>
              <span className="font-mono text-sm text-muted-foreground">{symbol}</span>
              <span className={cn("font-mono text-2xl font-bold", pctColor(quote?.change_pct ?? null))}>
                {quote?.price == null ? "—" : fmt(quote.price, locale)}
              </span>
              <span className={cn("font-mono text-sm", pctColor(quote?.change_pct ?? null))}>
                {quote?.change_pct == null ? "—" : `${quote.change_pct > 0 ? "+" : ""}${quote.change_pct}%`}
              </span>
              <span className="ml-auto text-xs text-muted-foreground">
                {t("common.mcap")} {money(quote?.mcap, locale)} {quote?.currency ?? ""}
              </span>
            </div>
          </GlassCard>

          <EarningsSnapshot val={val} fin={fin} pctl={pctl} />

          {/* 估值 */}
          <h3 className="mb-3 text-sm font-semibold text-muted-foreground">{t("stock.valuation")}</h3>
          <GlassCard className="mb-6">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
              <Metric k="PE (TTM)" v={val?.pe_ttm == null ? "—" : fmt(val.pe_ttm, locale)} />
              <Metric k={`PE (${t("snap.peForward")})`} v={val?.pe_forward == null ? "—" : fmt(val.pe_forward, locale)} />
              <Metric k="PB" v={val?.pb == null ? "—" : fmt(val.pb, locale)} />
              <Metric k="PS" v={val?.ps == null ? "—" : fmt(val.ps, locale)} />
              <Metric k="PEG" v={val?.peg == null ? "—" : fmt(val.peg, locale)} />
              <Metric k="EV/EBITDA" v={val?.ev_ebitda == null ? "—" : fmt(val.ev_ebitda, locale)} />
              <Metric k={t("common.mcap")} v={money(val?.market_cap, locale)} />
              <Metric
                k={t("snap.pePercentile")}
                v={pctl?.percentile == null ? "—" : `${pctl.percentile}%`}
                sub={pctl?.p50 == null ? undefined : `p20 ${pctl.p20} / p50 ${pctl.p50} / p80 ${pctl.p80}`}
              />
            </div>
          </GlassCard>

          {/* 财务趋势 */}
          <div className="mb-3 flex items-center gap-2">
            <h3 className="text-sm font-semibold text-muted-foreground">{t("stock.financials")}</h3>
            <span className="text-[11px] text-muted-foreground/50">{t("stock.financialsSub")}</span>
          </div>
          <GlassCard className="mb-6">
            {periods.length === 0 ? (
              <p className="py-4 text-center text-sm text-muted-foreground/60">{t("common.noData")}</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border/50 text-left text-xs text-muted-foreground">
                      <th className="whitespace-nowrap px-2 py-2 font-medium">{t("common.name")}</th>
                      {periods.map((p) => (
                        <th key={p} className="whitespace-nowrap px-2 py-2 text-right font-medium">{p}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {TREND_ROWS.map((row) => (
                      <tr key={row.key} className="border-b border-border/30">
                        <td className="whitespace-nowrap px-2 py-2 font-medium">{t(row.label)}</td>
                        {periods.map((p) => {
                          const v = valueAt(fin?.[row.key], p);
                          return (
                            <td key={p} className="whitespace-nowrap px-2 py-2 text-right font-mono text-muted-foreground">
                              {v == null ? "—" : row.perShare ? fmt(v, locale) : money(v, locale)}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </GlassCard>

          <div className="mb-6 grid gap-4 lg:grid-cols-2">
            {/* 分析师预期 */}
            <GlassCard>
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
                <Users className="h-4 w-4" /> {t("stock.analyst")}
              </h3>
              <div className="grid grid-cols-2 gap-2">
                <Metric k={t("stock.targetMean")} v={analyst?.target_mean == null ? "—" : `$${fmt(analyst.target_mean, locale)}`} />
                <Metric
                  k={t("stock.targetRange")}
                  v={analyst?.target_low == null || analyst?.target_high == null
                    ? "—" : `$${fmt(analyst.target_low, locale)} – $${fmt(analyst.target_high, locale)}`}
                />
                <Metric k={t("stock.rating")} v={analyst?.recommendation ?? "—"} />
                <Metric k={t("stock.coverage")} v={analyst?.analyst_count == null ? "—" : String(analyst.analyst_count)} />
              </div>
              <p className="mt-2 text-[11px] text-muted-foreground/50">{t("stock.ratingNote")}</p>
            </GlassCard>

            {/* 技术位置 */}
            <GlassCard>
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
                <LineChart className="h-4 w-4" /> {t("stock.technicals")}
                {tech?.as_of && <span className="text-[11px] font-normal text-muted-foreground/50">{tech.as_of}</span>}
              </h3>
              {!tech ? (
                <p className="py-4 text-center text-sm text-muted-foreground/60">{t("common.noData")}</p>
              ) : (
                <div className="grid grid-cols-3 gap-2">
                  <Metric k="MA5" v={tech.ma5 == null ? "—" : fmt(tech.ma5, locale)} />
                  <Metric k="MA20" v={tech.ma20 == null ? "—" : fmt(tech.ma20, locale)} />
                  <Metric k="MA60" v={tech.ma60 == null ? "—" : fmt(tech.ma60, locale)} />
                  <Metric k="RSI14" v={tech.rsi14 == null ? "—" : fmt(tech.rsi14, locale, 1)} />
                  <Metric k="MACD" v={tech.macd_hist == null ? "—" : fmt(tech.macd_hist, locale, 3)}
                    sub={tech.macd_dif == null ? undefined : `DIF ${fmt(tech.macd_dif, locale, 2)}`} />
                  <Metric k="KDJ-K" v={tech.kdj_k == null ? "—" : fmt(tech.kdj_k, locale, 1)} />
                  <Metric k="BOLL↓" v={tech.boll_lower == null ? "—" : fmt(tech.boll_lower, locale)} />
                  <Metric k="BOLL·" v={tech.boll_mid == null ? "—" : fmt(tech.boll_mid, locale)} />
                  <Metric k="BOLL↑" v={tech.boll_upper == null ? "—" : fmt(tech.boll_upper, locale)} />
                </div>
              )}
            </GlassCard>
          </div>

          {/* SEC 申报 */}
          <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
            <FileText className="h-4 w-4" /> {t("stock.filings")}
          </h3>
          <GlassCard className="mb-6">
            {filings.length === 0 ? (
              <p className="py-4 text-center text-sm text-muted-foreground/60">{t("common.noData")}</p>
            ) : (
              <div className="space-y-1.5">
                {filings.map((f) => (
                  <a key={f.accession + f.url} href={f.url} target="_blank" rel="noreferrer"
                    className="flex items-center gap-3 border-b border-border/30 pb-1.5 text-sm last:border-0 hover:text-primary">
                    <span className="w-16 shrink-0 font-mono text-xs font-bold text-primary">{f.form}</span>
                    <span className="w-24 shrink-0 text-xs text-muted-foreground">{f.filed}</span>
                    <span className="truncate">{f.title}</span>
                  </a>
                ))}
              </div>
            )}
          </GlassCard>

          {/* 新闻 */}
          <h3 className="mb-3 text-sm font-semibold text-muted-foreground">{t("daily.watched")}</h3>
          <GlassCard className="mb-6">
            {news.length === 0 ? (
              <p className="py-4 text-center text-sm text-muted-foreground/60">{t("common.noData")}</p>
            ) : (
              <div className="space-y-1.5">
                {news.slice(0, 10).map((n, i) => (
                  <a key={`${n.link}-${i}`} href={n.link ?? "#"} target="_blank" rel="noreferrer"
                    className="flex items-center gap-3 border-b border-border/30 pb-1.5 text-sm last:border-0 hover:text-primary">
                    <span className="w-28 shrink-0 text-xs text-muted-foreground">{n.time ?? "—"}</span>
                    <span className="truncate">{n.title}</span>
                    <span className="ml-auto shrink-0 text-xs text-muted-foreground/50">{n.publisher}</span>
                  </a>
                ))}
              </div>
            )}
          </GlassCard>

          {/* 公司概况 */}
          {profile?.summary && (
            <>
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
                <Building2 className="h-4 w-4" /> {t("stock.profile")}
              </h3>
              <GlassCard className="mb-6">
                <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
                  {profile.sector && <span>{t("common.sector")}: <b className="text-foreground">{profile.sector}</b></span>}
                  {profile.industry && <span>{t("common.industry")}: <b className="text-foreground">{profile.industry}</b></span>}
                  {profile.employees != null && <span>{t("stock.employees")}: <b className="text-foreground">{fmt(profile.employees, locale, 0)}</b></span>}
                  {profile.website && (
                    <a href={profile.website} target="_blank" rel="noreferrer" className="text-primary hover:underline">
                      {profile.website}
                    </a>
                  )}
                </div>
                <p className="text-sm leading-relaxed text-muted-foreground">{profile.summary}</p>
              </GlassCard>
            </>
          )}
        </>
      )}

      <Disclaimer />
    </div>
  );
}
