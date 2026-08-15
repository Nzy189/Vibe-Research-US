import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  Sparkles, Loader2, AlertCircle, RefreshCw, Gauge, TrendingUp,
  Plus, X, LayoutGrid, CalendarClock, Percent,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { PageHeader } from "@/components/ui/PageHeader";
import { GlassCard } from "@/components/ui/GlassCard";
import { AskAiButton } from "@/components/ui/AskAiButton";
import { Disclaimer } from "@/components/ui/Disclaimer";
import {
  api, ApiError,
  type IndexQuote, type Quote, type SectorEtf, type Breadth,
  type EarningsRow, type YieldCurve,
} from "@/lib/api";
import { hasLlm, chatStream } from "@/lib/llm";
import { SaveNoteButton } from "@/components/ui/SaveNoteButton";
import { loadWatch, saveWatch, addCodes } from "@/lib/watchlist";
import { useI18n, type Locale, type MessageKey } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// 美股惯例：绿涨红跌。与原项目的 A 股「红涨绿跌」相反——这是刻意反转的，
// 面向美股读者若沿用红涨会直接读反方向。
const pctColor = (p: number | null) =>
  p == null ? "text-muted-foreground" : p > 0 ? "text-success" : p < 0 ? "text-danger" : "text-muted-foreground";

const fmt = (v: number, locale: Locale, digits = 2) =>
  v.toLocaleString(locale === "zh" ? "zh-CN" : "en-US", { maximumFractionDigits: digits });

const pct = (p: number | null) => (p == null ? "—" : `${p > 0 ? "+" : ""}${p}%`);

const SESSION_KEY: Record<string, MessageKey> = {
  pre: "daily.session.pre",
  open: "daily.session.open",
  after: "daily.session.after",
  closed: "daily.session.closed",
};

export function DailyReview() {
  const { t, locale } = useI18n();
  const [indices, setIndices] = useState<IndexQuote[]>([]);
  const [idxErr, setIdxErr] = useState(false);
  const [sectors, setSectors] = useState<SectorEtf[]>([]);
  const [breadth, setBreadth] = useState<Breadth | null>(null);
  const [session, setSession] = useState<string>("closed");
  const [earnings, setEarnings] = useState<EarningsRow[]>([]);
  const [curve, setCurve] = useState<YieldCurve | null>(null);

  const [review, setReview] = useState("");
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewErr, setReviewErr] = useState<string | null>(null);
  const [needConfig, setNeedConfig] = useState(false);

  // 自选股（存本地）
  const [watchCodes, setWatchCodes] = useState<string[]>(loadWatch);
  const [watchQuotes, setWatchQuotes] = useState<Record<string, Quote>>({});
  const [watchInput, setWatchInput] = useState("");
  const [watchLoading, setWatchLoading] = useState(false);

  // 各块请求是否已结束：区分「加载中」与「数据源暂不可用」
  const [ovDone, setOvDone] = useState(false);
  const [earnDone, setEarnDone] = useState(false);
  const [curveDone, setCurveDone] = useState(false);

  const loadAll = () => {
    api.indices().then(setIndices).catch(() => setIdxErr(true));
    api.marketOverview()
      .then((d) => { setSectors(d.sectors); setBreadth(d.breadth); setSession(d.session); })
      .catch(() => {})
      .finally(() => setOvDone(true));
    api.earningsCalendar().then(setEarnings).catch(() => {}).finally(() => setEarnDone(true));
    api.yieldCurve(5).then(setCurve).catch(() => {}).finally(() => setCurveDone(true));
  };

  const pending = (done: boolean) => (
    <p className="py-4 text-center text-sm text-muted-foreground/60">
      {done ? t("common.noData") : t("common.loading")}
    </p>
  );

  const refreshWatch = (codes: string[]) => {
    if (!codes.length) { setWatchQuotes({}); return; }
    setWatchLoading(true);
    api.quote(codes.join(",")).then(setWatchQuotes).catch(() => {}).finally(() => setWatchLoading(false));
  };

  // 长期持有场景不做盘中轮询：数据日频变化，定时刷新只是徒增请求。
  useEffect(() => {
    loadAll();
    refreshWatch(loadWatch());
  }, []);

  const addWatch = () => {
    const { next, added } = addCodes(watchCodes, watchInput);
    setWatchInput("");
    if (!added) return;
    setWatchCodes(next); saveWatch(next); refreshWatch(next);
  };

  const removeWatch = (c: string) => {
    const next = watchCodes.filter((x) => x !== c);
    setWatchCodes(next); saveWatch(next); refreshWatch(next);
  };

  const today = new Date().toLocaleDateString(locale === "zh" ? "zh-CN" : "en-US",
    { year: "numeric", month: "2-digit", day: "2-digit" });

  const dataSummary = indices.length
    ? indices.map((i) => `${i.name} ${i.price} (${pct(i.change_pct)})`).join(locale === "zh" ? "；" : "; ")
    : t("daily.indicesMissing");

  const aiContext = `${t("daily.dataSummaryLabel")}: ${dataSummary}`;

  const runReview = async () => {
    setReviewErr(null);
    setNeedConfig(false);
    if (!hasLlm()) { setNeedConfig(true); return; }
    setReviewLoading(true);
    setReview("");
    const prompt =
      `${t("daily.aiPromptPrefix")}\n${dataSummary}\n\n` +
      `${t("daily.aiPrompt")}${t("common.disclaimer")}`;
    try {
      await chatStream([{ role: "user", content: prompt }], aiContext, {
        onDelta: (d) => setReview((r) => r + d),
      });
    } catch (e) {
      setReviewErr(e instanceof ApiError ? e.message : t("daily.aiRecapFailed"));
    } finally {
      setReviewLoading(false);
    }
  };

  const watchSet = new Set(watchCodes.map((c) => c.toUpperCase()));
  const latest = curve?.rows?.[0];

  return (
    <div>
      <PageHeader
        title={t("daily.title")}
        subtitle={`${today} · ${t("daily.subtitle")}`}
        actions={
          <AskAiButton
            context={aiContext}
            label={t("common.askAi")}
            suggestions={[t("daily.qToday"), t("daily.qLeaders"), t("daily.qNotable")]}
          />
        }
      />

      {/* 1. 指数 + 当前时段 */}
      <div className="mb-3 flex items-center gap-2">
        <h3 className="text-sm font-semibold text-muted-foreground">{t("daily.indices")}</h3>
        <span className={cn(
          "rounded px-1.5 py-0.5 text-[11px]",
          session === "open" ? "bg-success/15 text-success" : "bg-muted/40 text-muted-foreground",
        )}>
          {t(SESSION_KEY[session] ?? "daily.session.closed")} · {t("daily.nyTime")}
        </span>
        <button onClick={loadAll} className="ml-auto text-muted-foreground hover:text-primary" title={t("common.refresh")}>
          <RefreshCw className="h-3.5 w-3.5" />
        </button>
      </div>
      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-5">
        {indices.length === 0
          ? [1, 2, 3, 4, 5].map((i) => (
              <GlassCard key={i} className="p-3">
                <p className="text-xs text-muted-foreground">{idxErr ? t("common.noQuote") : t("common.loading")}</p>
                <p className="mt-1 font-mono text-lg font-bold text-muted-foreground/40">—</p>
              </GlassCard>
            ))
          : indices.map((i) => (
              <GlassCard key={i.key} className="p-3">
                <p className="truncate text-xs text-muted-foreground">{i.name}</p>
                <p className={cn("mt-1 font-mono text-lg font-bold", pctColor(i.change_pct))}>
                  {i.price == null ? "—" : fmt(i.price, locale)}
                </p>
                <p className={cn("text-xs", pctColor(i.change_pct))}>{pct(i.change_pct)}</p>
              </GlassCard>
            ))}
      </div>

      {/* 2. 自选股 */}
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-muted-foreground">{t("daily.watched")}</h3>
        {watchCodes.length > 0 && (
          <button onClick={() => refreshWatch(watchCodes)} className="text-muted-foreground hover:text-primary" title={t("common.refreshPrice")}>
            {watchLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
          </button>
        )}
      </div>
      <GlassCard className="mb-6">
        <div className="mb-3 flex gap-2">
          <input
            value={watchInput}
            onChange={(e) => setWatchInput(e.target.value.replace(/[^A-Za-z0-9.\-,\s]/g, "").slice(0, 80))}
            onKeyDown={(e) => e.key === "Enter" && addWatch()}
            placeholder={t("daily.watchedAddPlaceholder")}
            className="w-72 rounded-lg border border-border bg-black/20 px-3 py-2 text-sm uppercase outline-none focus:border-primary/50"
          />
          <button onClick={addWatch}
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary/15 px-4 py-2 text-sm font-medium text-primary shadow-glow hover:bg-primary/25">
            <Plus className="h-4 w-4" /> {t("common.add")}
          </button>
        </div>
        {watchCodes.length === 0 ? (
          <p className="text-sm text-muted-foreground/60">{t("daily.watchedEmpty")}</p>
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {watchCodes.map((c) => {
              const q = watchQuotes[c.toUpperCase()];
              return (
                <div key={c} className="group relative rounded-lg bg-muted/25 p-3">
                  <button onClick={() => removeWatch(c)} title={t("common.remove")}
                    className="absolute right-1.5 top-1.5 text-muted-foreground/40 opacity-0 transition-opacity hover:text-destructive group-hover:opacity-100">
                    <X className="h-3.5 w-3.5" />
                  </button>
                  <Link to={`/stock-data?symbol=${c}`} className="block">
                    <p className="truncate text-xs text-muted-foreground">{q?.name || c}</p>
                    <p className={cn("mt-1 font-mono text-lg font-bold", q ? pctColor(q.change_pct) : "text-muted-foreground/40")}>
                      {q?.price == null ? "—" : fmt(q.price, locale)}
                    </p>
                    <p className={cn("text-xs", q ? pctColor(q.change_pct) : "text-muted-foreground/40")}>
                      {q ? pct(q.change_pct) : c}
                    </p>
                  </Link>
                </div>
              );
            })}
          </div>
        )}
      </GlassCard>

      {/* 3. AI 复盘 */}
      <GlassCard glow className="mb-6">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-1.5 font-semibold"><Sparkles className="h-4 w-4 text-primary" /> {t("daily.aiRecap")}</h3>
          <button onClick={runReview} disabled={reviewLoading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary/15 px-4 py-2 text-sm font-medium text-primary shadow-glow hover:bg-primary/25 disabled:opacity-50">
            {reviewLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {review ? t("daily.aiRecapRerun") : t("daily.aiRecapRun")}
          </button>
        </div>
        {needConfig && (
          <div className="mt-3 flex items-center gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-sm text-muted-foreground">
            <AlertCircle className="h-4 w-4 shrink-0 text-warning" />
            {t("daily.aiNotConnected")}<Link to="/settings" className="text-primary">{t("daily.aiConnectFirst")}</Link>{t("daily.aiConnectSuffix")}
          </div>
        )}
        {reviewErr && (
          <div className="mt-3 flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
            <AlertCircle className="h-4 w-4 shrink-0" /> {reviewErr}
          </div>
        )}
        {review ? (
          <>
            <div className="prose prose-sm dark:prose-invert mt-4 max-w-none text-foreground"><ReactMarkdown remarkPlugins={[remarkGfm]}>{review}</ReactMarkdown></div>
            {!reviewLoading && <div className="mt-3"><SaveNoteButton kind={t("daily.noteKind")} title={`${t("daily.title")} ${today}`} content={review} /></div>}
          </>
        ) : !needConfig && !reviewErr && !reviewLoading ? (
          <p className="mt-3 text-sm text-muted-foreground">{t("daily.aiRecapHint")}<b className="text-foreground">{t("daily.aiRecapNote")}</b></p>
        ) : null}
      </GlassCard>

      {/* 4. 板块表现 + 宽度 */}
      <div className="mb-3 flex items-center gap-2">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold text-muted-foreground"><LayoutGrid className="h-4 w-4" /> {t("daily.sectorPerf")}</h3>
        <span className="text-[11px] text-muted-foreground/50">{t("daily.sectorPerfSub")}</span>
        {breadth && breadth.total > 0 && (
          <span className="ml-auto flex items-center gap-1.5 text-[11px] text-muted-foreground/60">
            <Gauge className="h-3.5 w-3.5" />
            <span className="text-success">{breadth.up}</span>
            <span className="text-muted-foreground/40">/</span>
            <span className="text-danger">{breadth.down}</span>
            <span>{t("daily.breadthSub")}</span>
          </span>
        )}
      </div>
      <GlassCard className="mb-6">
        {sectors.length === 0 ? pending(ovDone) : (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
            {sectors.map((s) => (
              <div key={s.symbol} className="rounded-lg bg-muted/25 p-2.5">
                <p className="truncate text-[11px] text-muted-foreground" title={s.name_en}>
                  {locale === "zh" ? s.name : s.name_en}
                </p>
                <p className="font-mono text-[10px] text-muted-foreground/50">{s.symbol}</p>
                <p className={cn("mt-1 font-mono text-sm font-bold", pctColor(s.change_pct))}>{pct(s.change_pct)}</p>
              </div>
            ))}
          </div>
        )}
      </GlassCard>

      {/* 5. 财报日历 */}
      <div className="mb-3 flex items-center gap-2">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold text-muted-foreground"><CalendarClock className="h-4 w-4" /> {t("daily.earnings")}</h3>
        <span className="text-[11px] text-muted-foreground/50">{t("daily.earningsSub")}</span>
      </div>
      <GlassCard className="mb-6">
        {earnings.length === 0 ? (
          earnDone ? <p className="py-4 text-center text-sm text-muted-foreground/60">{t("daily.earningsEmpty")}</p> : pending(false)
        ) : (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
            {/* 自选股排前面——长期持有最关心的就是自己那几只什么时候出财报 */}
            {[...earnings]
              .sort((a, b) => Number(watchSet.has(b.symbol)) - Number(watchSet.has(a.symbol)))
              .slice(0, 24)
              .map((e) => {
                const mine = watchSet.has(e.symbol);
                return (
                  <Link key={e.symbol} to={`/stock-data?symbol=${e.symbol}`}
                    className={cn("rounded-lg p-2.5 transition-colors",
                      mine ? "bg-primary/15 ring-1 ring-primary/30" : "bg-muted/25 hover:bg-muted/40")}>
                    <p className={cn("font-mono text-sm font-bold", mine ? "text-primary" : "text-foreground")}>{e.symbol}</p>
                    <p className="truncate text-[11px] text-muted-foreground" title={e.name}>{e.name}</p>
                    <p className="mt-0.5 text-[10px] text-muted-foreground/60">
                      {t("daily.epsForecast")} {e.eps_forecast || "—"}
                    </p>
                  </Link>
                );
              })}
          </div>
        )}
      </GlassCard>

      {/* 6. 利率环境 */}
      <div className="mb-3 flex items-center gap-2">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold text-muted-foreground"><Percent className="h-4 w-4" /> {t("daily.macro")}</h3>
        <span className="text-[11px] text-muted-foreground/50">{t("daily.macroSub")}</span>
        {latest && <span className="ml-auto text-[11px] text-muted-foreground/50">{latest.date}</span>}
      </div>
      <div className="mb-2">
        <GlassCard>
          {!latest ? pending(curveDone) : (
            <>
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-8">
                {(["1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "30y"] as const).map((k) => (
                  <div key={k} className="rounded-lg bg-muted/25 p-2 text-center">
                    <p className="text-[11px] uppercase text-muted-foreground">{k}</p>
                    <p className="mt-0.5 font-mono text-sm font-bold">
                      {latest[k] == null ? "—" : `${latest[k]}%`}
                    </p>
                  </div>
                ))}
              </div>
              <div className="mt-3 flex items-center gap-2 rounded-lg bg-muted/20 p-3">
                <TrendingUp className="h-4 w-4 text-muted-foreground" />
                <span className="text-sm text-muted-foreground">{t("daily.spread")}</span>
                <span className={cn("font-mono text-lg font-bold",
                  latest.spread_10y_2y == null ? "text-muted-foreground"
                    : latest.spread_10y_2y < 0 ? "text-danger" : "text-success")}>
                  {latest.spread_10y_2y == null ? "—" : `${latest.spread_10y_2y > 0 ? "+" : ""}${latest.spread_10y_2y}`}
                </span>
                {latest.spread_10y_2y != null && (
                  <span className={cn("rounded px-1.5 py-0.5 text-[11px]",
                    latest.spread_10y_2y < 0 ? "bg-danger/15 text-danger" : "bg-success/15 text-success")}>
                    {latest.spread_10y_2y < 0 ? t("daily.inverted") : t("daily.normal")}
                  </span>
                )}
              </div>
            </>
          )}
        </GlassCard>
      </div>

      <Disclaimer />
    </div>
  );
}
