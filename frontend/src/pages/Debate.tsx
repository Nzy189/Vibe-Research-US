import { useEffect, useRef, useState } from "react";
import {
  Swords, Play, Square, Save, CheckCircle2, Circle, AlertTriangle,
  History, Loader2, Trash2, Eye,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { PageHeader } from "@/components/ui/PageHeader";
import { GlassCard } from "@/components/ui/GlassCard";
import { Disclaimer } from "@/components/ui/Disclaimer";
import { debateStream, type DebateStage } from "@/lib/agents";
import { addNote } from "@/lib/notes";
import { useI18n, type Locale } from "@/lib/i18n";
import { api, ApiError, type DebateSummary, type DebateRecord } from "@/lib/api";
import { cn } from "@/lib/utils";

interface StageBox {
  stage: DebateStage;
  label: string;
  content: string;
  done: boolean;
}

// 多方用品牌橙、空方用蓝灰、主持用中性——刻意不用红绿，
// 免得和「绿涨红跌」撞车被读成涨跌信号。
const STAGE_TONE: Record<DebateStage, string> = {
  bull: "border-primary/50 bg-primary/[0.06]",
  bull_rebut: "border-primary/30 bg-primary/[0.03]",
  bear: "border-sky-500/40 bg-sky-500/[0.06]",
  bear_rebut: "border-sky-500/25 bg-sky-500/[0.03]",
  referee: "border-border bg-background/40",
};

const fmtTs = (ts: number, locale: Locale) =>
  new Date(ts).toLocaleString(locale === "zh" ? "zh-CN" : "en-US",
    { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });

/** 历史记录面板：筛选（代码 + 日期区间）+ 列表 + 回看详情。
 *
 * 筛选放在前端做而不是加后端查询参数：辩论记录量级是几十到几百条，
 * 一次性拉全量摘要（不含正文）比设计一套后端筛选协议要简单得多，YAGNI。 */
function DebateHistoryPanel() {
  const { t, locale } = useI18n();
  const [items, setItems] = useState<DebateSummary[] | null>(null);
  const [loadErr, setLoadErr] = useState(false);
  const [symbolFilter, setSymbolFilter] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [selected, setSelected] = useState<DebateRecord | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailErr, setDetailErr] = useState("");

  const load = () => {
    setLoadErr(false);
    api.debates().then(setItems).catch(() => setLoadErr(true));
  };
  useEffect(load, []);

  const filtered = (items ?? []).filter((it) => {
    if (symbolFilter && !it.code.toUpperCase().includes(symbolFilter.toUpperCase())) return false;
    // 日期输入是 <input type=date> 的 YYYY-MM-DD，按当地时区取当天的起止边界。
    if (fromDate && it.ts < new Date(`${fromDate}T00:00:00`).getTime()) return false;
    if (toDate && it.ts > new Date(`${toDate}T23:59:59`).getTime()) return false;
    return true;
  });
  const hasFilter = !!(symbolFilter || fromDate || toDate);

  const openRecord = (id: string) => {
    setDetailErr(""); setDetailLoading(true); setSelected(null);
    api.debate(id).then(setSelected).catch((e) => setDetailErr(e instanceof ApiError ? e.message : t("debate.loadFailed")))
      .finally(() => setDetailLoading(false));
  };

  const remove = async (id: string) => {
    if (!window.confirm(locale === "zh" ? "确定删除这条记录？不可恢复。" : "Delete this record? Cannot be undone.")) return;
    await api.deleteDebate(id).catch(() => {});
    setItems((prev) => (prev ?? []).filter((x) => x.id !== id));
    if (selected?.id === id) setSelected(null);
  };

  if (selected) {
    return (
      <div>
        <button onClick={() => setSelected(null)}
          className="mb-4 text-sm text-muted-foreground hover:text-primary">
          {t("debate.backToList")}
        </button>
        <GlassCard className="mb-4">
          <div className="flex items-center gap-3">
            <span className="font-mono text-lg font-bold">{selected.code}</span>
            <span className="text-xs text-muted-foreground">{fmtTs(selected.ts, locale)}</span>
            <span className="rounded bg-muted/40 px-1.5 py-0.5 text-[11px] text-muted-foreground">
              {selected.rounds >= 2 ? t("debate.rounds2") : t("debate.rounds1")}
            </span>
          </div>
        </GlassCard>
        <div className="space-y-4">
          {selected.stages.map((s, i) => (
            <div key={`${s.stage}-${i}`}
              className={cn("rounded-xl border p-4", STAGE_TONE[s.stage as DebateStage] ?? "border-border bg-background/40")}>
              <div className="mb-2 flex items-center gap-2">
                <Swords className="h-4 w-4 text-muted-foreground" />
                <span className="text-sm font-semibold">{s.label}</span>
              </div>
              <div className="prose prose-sm dark:prose-invert max-w-none text-foreground prose-table:text-sm">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{s.content}</ReactMarkdown>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div>
      <GlassCard className="mb-4">
        <p className="mb-3 text-[11px] text-muted-foreground/70">{t("debate.autoSavedHint")}</p>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">{t("debate.filterSymbol")}</label>
            <input
              value={symbolFilter}
              onChange={(e) => setSymbolFilter(e.target.value.replace(/[^A-Za-z0-9.-]/g, "").toUpperCase().slice(0, 8))}
              placeholder={t("debate.filterSymbolPh")}
              className="w-36 rounded-lg border border-border/60 bg-background/60 px-3 py-2 font-mono text-sm outline-none focus:border-primary/60"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">{t("debate.filterFrom")}</label>
            <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)}
              className="rounded-lg border border-border/60 bg-background/60 px-3 py-2 text-sm outline-none focus:border-primary/60" />
          </div>
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">{t("debate.filterTo")}</label>
            <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)}
              className="rounded-lg border border-border/60 bg-background/60 px-3 py-2 text-sm outline-none focus:border-primary/60" />
          </div>
          {hasFilter && (
            <button onClick={() => { setSymbolFilter(""); setFromDate(""); setToDate(""); }}
              className="text-xs text-muted-foreground hover:text-primary">
              {t("debate.filterClear")}
            </button>
          )}
          <span className="ml-auto text-xs text-muted-foreground/60">
            {filtered.length} {t("debate.historyCount")}
          </span>
        </div>
      </GlassCard>

      {items === null && !loadErr ? (
        <GlassCard><div className="flex items-center justify-center gap-2 py-10 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" /> {t("common.loading")}
        </div></GlassCard>
      ) : loadErr ? (
        <GlassCard><p className="py-10 text-center text-sm text-muted-foreground/60">{t("common.noData")}</p></GlassCard>
      ) : filtered.length === 0 ? (
        <GlassCard>
          <div className="flex flex-col items-center gap-2 py-10 text-center text-sm text-muted-foreground">
            <History className="h-8 w-8 text-muted-foreground/40" />
            {hasFilter ? t("debate.historyEmptyFiltered") : t("debate.historyEmpty")}
          </div>
        </GlassCard>
      ) : (
        <div className="space-y-2">
          {filtered.map((it) => (
            <GlassCard key={it.id} className="flex items-center gap-3 py-3">
              <span className="font-mono text-sm font-bold">{it.code}</span>
              <span className="text-xs text-muted-foreground">{fmtTs(it.ts, locale)}</span>
              <span className="rounded bg-muted/40 px-1.5 py-0.5 text-[11px] text-muted-foreground">
                {it.rounds >= 2 ? t("debate.rounds2") : t("debate.rounds1")}
              </span>
              <div className="ml-auto flex items-center gap-3">
                <button onClick={() => openRecord(it.id)}
                  className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-primary">
                  <Eye className="h-3.5 w-3.5" /> {t("debate.viewRecord")}
                </button>
                <button onClick={() => remove(it.id)}
                  className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-destructive">
                  <Trash2 className="h-3.5 w-3.5" /> {t("debate.deleteRecord")}
                </button>
              </div>
            </GlassCard>
          ))}
        </div>
      )}

      {detailLoading && (
        <p className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
          <Loader2 className="h-3.5 w-3.5 animate-spin" /> {t("common.loading")}
        </p>
      )}
      {detailErr && (
        <p className="mt-3 flex items-center gap-1.5 text-xs text-destructive">
          <AlertTriangle className="h-3.5 w-3.5" /> {detailErr}
        </p>
      )}
    </div>
  );
}

export function Debate() {
  const { t } = useI18n();
  const [tab, setTab] = useState<"new" | "history">("new");
  const [code, setCode] = useState("");
  const [rounds, setRounds] = useState(1);
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState("");
  const [progress, setProgress] = useState<{ title: string; ok: boolean }[]>([]);
  const [missing, setMissing] = useState<string[]>([]);
  const [stages, setStages] = useState<StageBox[]>([]);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const reset = () => {
    setStatus(""); setProgress([]); setMissing([]); setStages([]); setError(""); setSaved(false);
  };

  async function start() {
    const c = code.trim();
    if (!/^[A-Z]{1,5}([.-][A-Z]{1,2})?$/.test(c)) { setError(t("debate.errBadTicker")); return; }
    reset();
    setRunning(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      await debateStream(c, rounds, {
        onStatus: setStatus,
        onDossierProgress: (title, ok, loaded, total) => {
          setStatus(`${t("debate.statusFetching")} ${loaded}/${total}`);
          setProgress((p) => [...p, { title, ok }]);
        },
        onDossierReady: (_sections, miss) => { setMissing(miss); setStatus(t("debate.statusDossierReady")); },
        onStageStart: (stage, label) =>
          setStages((s) => [...s, { stage, label, content: "", done: false }]),
        onDelta: (stage, text) =>
          setStages((s) => s.map((b) => (b.stage === stage && !b.done ? { ...b, content: b.content + text } : b))),
        onStageDone: (stage, _label, content) =>
          setStages((s) => s.map((b) => (b.stage === stage && !b.done ? { ...b, content, done: true } : b))),
        onError: (message, stage) => setError(stage ? `${stage}: ${message}` : message),
      }, ctrl.signal);
      setStatus(t("debate.statusDone"));
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") setStatus(t("debate.statusAborted"));
      else setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setRunning(false);
      abortRef.current = null;
    }
  }

  function stop() {
    abortRef.current?.abort();
    setRunning(false);
  }

  function save() {
    const body = stages.map((s) => `## ${s.label}\n\n${s.content}`).join("\n\n---\n\n");
    addNote(t("nav.debate"), `${t("nav.debate")} · ${code.trim()}`, body);
    setSaved(true);
  }

  const finished = stages.length > 0 && stages.every((s) => s.done);

  return (
    <div>
      <PageHeader
        title={t("nav.debate")}
        subtitle={t("debate.subtitle")}
      />

      <div className="mb-4 flex gap-1 border-b border-border/50">
        {(["new", "history"] as const).map((tb) => (
          <button key={tb} onClick={() => setTab(tb)}
            className={cn(
              "flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm transition-colors",
              tab === tb ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground",
            )}>
            {tb === "history" && <History className="h-3.5 w-3.5" />}
            {tb === "new" ? t("debate.tabNew") : t("debate.tabHistory")}
          </button>
        ))}
      </div>

      {tab === "history" && <DebateHistoryPanel />}

      <div className={tab === "new" ? "" : "hidden"}>
      <GlassCard>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">{t("debate.tickerLabel")}</label>
            <input
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/[^A-Za-z0-9.-]/g, "").toUpperCase().slice(0, 8))}
              onKeyDown={(e) => { if (e.key === "Enter" && !running) start(); }}
              placeholder={t("debate.tickerPh")}
              disabled={running}
              className="w-44 rounded-lg border border-border/60 bg-background/60 px-3 py-2 font-mono text-sm outline-none focus:border-primary/60"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">{t("debate.depth")}</label>
            <select
              value={rounds}
              onChange={(e) => setRounds(Number(e.target.value))}
              disabled={running}
              className="rounded-lg border border-border/60 bg-background/60 px-3 py-2 text-sm outline-none focus:border-primary/60"
            >
              <option value={1}>{t("debate.round1")}</option>
              <option value={2}>{t("debate.round2")}</option>
            </select>
          </div>
          {running ? (
            <button onClick={stop}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border/60 px-4 py-2 text-sm hover:text-destructive">
              <Square className="h-4 w-4" /> {t("debate.stop")}
            </button>
          ) : (
            <button onClick={start}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary/90 px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary">
              <Play className="h-4 w-4" /> {t("debate.start")}
            </button>
          )}
          {finished && !running && (
            <button onClick={save} disabled={saved}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border/60 px-4 py-2 text-sm text-muted-foreground hover:text-foreground disabled:opacity-50">
              <Save className="h-4 w-4" /> {saved ? t("debate.saved") : t("debate.save")}
            </button>
          )}
        </div>

        {/* 开销提示：辩论比问答重得多，让用户在点下去之前就知道要花多久、调几次模型 */}
        {!running && !status && (
          <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground/70">
            ⏱ {rounds === 2 ? t("debate.cost2") : t("debate.cost1")}
            {t("debate.costTail")}
          </p>
        )}

        {status && <p className="mt-3 text-xs text-muted-foreground">{status}</p>}
        {error && (
          <p className="mt-3 flex items-start gap-1.5 text-xs text-destructive">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {error}
          </p>
        )}

        {progress.length > 0 && (
          <div className="mt-4 border-t border-border/40 pt-3">
            <p className="mb-2 text-[11px] text-muted-foreground">{t("debate.dossierHint")}</p>
            <div className="flex flex-wrap gap-x-4 gap-y-1.5">
              {progress.map((p) => (
                <span key={p.title} className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
                  {p.ok
                    ? <CheckCircle2 className="h-3 w-3 text-primary/70" />
                    : <Circle className="h-3 w-3 text-muted-foreground/40" />}
                  {p.title}
                </span>
              ))}
            </div>
            {missing.length > 0 && (
              <p className="mt-2 text-[11px] text-warning">
                {t("debate.missing")}：{missing.join(", ")}（{t("debate.missingHint")}）
              </p>
            )}
          </div>
        )}
      </GlassCard>

      <div className="mt-4 space-y-4">
        {stages.map((s) => (
          <div key={s.stage} className={`rounded-xl border p-4 ${STAGE_TONE[s.stage]}`}>
            <div className="mb-2 flex items-center gap-2">
              <Swords className="h-4 w-4 text-muted-foreground" />
              <span className="text-sm font-semibold">{s.label}</span>
              {!s.done && <span className="animate-pulse text-[11px] text-muted-foreground">{t("debate.generating")}</span>}
            </div>
            <div className="prose prose-sm dark:prose-invert max-w-none text-foreground prose-table:text-sm">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{s.content || "…"}</ReactMarkdown>
            </div>
          </div>
        ))}
      </div>

      {stages.length === 0 && !running && (
        <GlassCard className="mt-4">
          <div className="flex flex-col items-center gap-2 py-10 text-center text-sm text-muted-foreground">
            <Swords className="h-8 w-8 text-muted-foreground/40" />
            {t("debate.emptyHint")}
            <span className="text-xs">{t("debate.emptySuffix")}</span>
          </div>
        </GlassCard>
      )}
      </div>

      <Disclaimer />
    </div>
  );
}
