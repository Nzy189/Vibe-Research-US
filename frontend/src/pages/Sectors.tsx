import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, Loader2 } from "lucide-react";
import { PageHeader } from "@/components/ui/PageHeader";
import { GlassCard } from "@/components/ui/GlassCard";
import { Disclaimer } from "@/components/ui/Disclaimer";
import { AskAiButton } from "@/components/ui/AskAiButton";
import { api, type SectorEtf } from "@/lib/api";
import { useI18n, type Locale } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// 美股惯例：绿涨红跌。
const pctColor = (p: number | null) =>
  p == null ? "text-muted-foreground" : p > 0 ? "text-success" : p < 0 ? "text-danger" : "text-muted-foreground";

const fmt = (v: number, locale: Locale) =>
  v.toLocaleString(locale === "zh" ? "zh-CN" : "en-US", { maximumFractionDigits: 2 });

export function Sectors() {
  const { t, locale } = useI18n();
  const [rows, setRows] = useState<SectorEtf[]>([]);
  const [loading, setLoading] = useState(true);
  const [done, setDone] = useState(false);

  const load = () => {
    setLoading(true);
    api.sectors().then(setRows).catch(() => {}).finally(() => { setLoading(false); setDone(true); });
  };

  useEffect(load, []);

  const context = rows.length
    ? `${t("daily.sectorPerf")}: ` +
      rows.map((r) => `${locale === "zh" ? r.name : r.name_en}(${r.symbol}) ${r.change_pct ?? "—"}%`).join("; ")
    : "";

  return (
    <div>
      <PageHeader
        title={t("nav.sectors")}
        subtitle={t("daily.sectorPerfSub")}
        actions={rows.length ? <AskAiButton context={context} label={t("common.askAi")} /> : undefined}
      />

      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-muted-foreground">{t("daily.sectorPerf")}</h3>
        <button onClick={load} className="text-muted-foreground hover:text-primary" title={t("common.refresh")}>
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
        </button>
      </div>

      {rows.length === 0 ? (
        <GlassCard>
          <p className="py-6 text-center text-sm text-muted-foreground/60">
            {done ? t("common.noData") : t("common.loading")}
          </p>
        </GlassCard>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {rows.map((s) => (
            <Link key={s.symbol} to={`/stock-data?symbol=${s.symbol}`}>
              <GlassCard className="flex h-full flex-col justify-between">
                <div>
                  <div className="flex items-baseline gap-2">
                    <h3 className="text-base font-bold">{locale === "zh" ? s.name : s.name_en}</h3>
                    <span className="font-mono text-xs text-muted-foreground">{s.symbol}</span>
                  </div>
                  {locale === "zh" && <p className="text-[11px] text-muted-foreground/60">{s.name_en}</p>}
                </div>
                <div className="mt-3 flex items-end justify-between border-t border-border/50 pt-3">
                  <span className="font-mono text-lg font-bold">
                    {s.price == null ? "—" : fmt(s.price, locale)}
                  </span>
                  <span className={cn("font-mono text-lg font-bold", pctColor(s.change_pct))}>
                    {s.change_pct == null ? "—" : `${s.change_pct > 0 ? "+" : ""}${s.change_pct}%`}
                  </span>
                </div>
              </GlassCard>
            </Link>
          ))}
        </div>
      )}

      <p className="mt-4 text-center text-xs text-muted-foreground/60">{t("sectors.etfNote")}</p>
      <Disclaimer />
    </div>
  );
}
