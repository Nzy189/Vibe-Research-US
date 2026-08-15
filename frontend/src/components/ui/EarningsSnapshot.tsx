// 财报速览：把最新财报 + 估值 + 估值分位，用「结论先行」的结构收拢成一张速览卡。
// 纯前端计算（数据都已在个股页 state 里）。合规：只客观机械分档陈述事实，不推荐、不预测、不评级。
// 「结论先行 + 信号标签」的排版纪律借鉴自 anthropics/financial-services 的 equity-research skill，
// 但剔除其评级/目标价，只保留客观指标。

import { ClipboardList } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { Valuation, Financials, ValPercentile, XbrlPoint } from "@/lib/api";

// 美股惯例：绿涨红跌。
const growthColor = (n: number | null) =>
  n == null ? "text-muted-foreground" : n > 0 ? "text-success" : n < 0 ? "text-danger" : "text-muted-foreground";

/** 同比增速：拿最新一期与四期前（去年同季）比。
 *  必须是「四期前」而不是「上一期」——季度数据有季节性，环比会把圣诞季当成暴涨。 */
function yoy(series: XbrlPoint[] | undefined): number | null {
  if (!series || series.length < 5) return null;
  const now = series[0]?.val;
  const back = series[4]?.val;
  if (typeof now !== "number" || typeof back !== "number" || back === 0) return null;
  return Number((((now - back) / Math.abs(back)) * 100).toFixed(1));
}

/** 经营现金流 / 净利：衡量利润的含金量。<1 说明账面利润没转化成现金。 */
function cashQuality(fin: Financials | null): number | null {
  const cf = fin?.operating_cash_flow?.[0]?.val;
  const ni = fin?.net_income?.[0]?.val;
  if (typeof cf !== "number" || typeof ni !== "number" || ni === 0) return null;
  return Number((cf / ni).toFixed(2));
}

/** 资产负债率 = 总负债 / 总资产。 */
function debtRatio(fin: Financials | null): number | null {
  const li = fin?.liabilities?.[0]?.val;
  const as = fin?.assets?.[0]?.val;
  if (typeof li !== "number" || typeof as !== "number" || as === 0) return null;
  return Number(((li / as) * 100).toFixed(1));
}

interface Props {
  val: Valuation | null;
  fin: Financials | null;
  pctl: ValPercentile | null;
}

export function EarningsSnapshot({ val, fin, pctl }: Props) {
  const { t, locale } = useI18n();

  const revYoy = yoy(fin?.revenue);
  const niYoy = yoy(fin?.net_income);
  const quality = cashQuality(fin);
  const debt = debtRatio(fin);
  const latestEnd = fin?.revenue?.[0]?.end ?? null;

  // 估值分位分档：机械按 20/50/80 分位切，只陈述「处在哪一档」，不含贵贱判断。
  const band =
    pctl?.percentile == null ? null
      : pctl.percentile >= 80 ? t("snap.bandHigh")
      : pctl.percentile >= 50 ? t("snap.bandUpper")
      : pctl.percentile >= 20 ? t("snap.bandLower")
      : t("snap.bandLow");

  const cells: { k: string; v: string; cls?: string; sub?: string }[] = [
    {
      k: t("snap.revenueYoy"),
      v: revYoy == null ? "—" : `${revYoy > 0 ? "+" : ""}${revYoy}%`,
      cls: growthColor(revYoy),
      sub: t("snap.yoyNote"),
    },
    {
      k: t("snap.netIncomeYoy"),
      v: niYoy == null ? "—" : `${niYoy > 0 ? "+" : ""}${niYoy}%`,
      cls: growthColor(niYoy),
      sub: t("snap.yoyNote"),
    },
    {
      k: t("snap.cashQuality"),
      v: quality == null ? "—" : `${quality}×`,
      cls: quality == null ? undefined : quality >= 1 ? "text-success" : "text-warning",
      sub: t("snap.cashQualitySub"),
    },
    {
      k: t("snap.debtRatio"),
      v: debt == null ? "—" : `${debt}%`,
      sub: t("snap.debtRatioSub"),
    },
    {
      k: t("snap.peTtm"),
      v: val?.pe_ttm == null ? "—" : String(Number(val.pe_ttm.toFixed(2))),
      sub: val?.pe_forward == null ? undefined : `${t("snap.peForward")} ${Number(val.pe_forward.toFixed(2))}`,
    },
    {
      k: t("snap.pePercentile"),
      v: pctl?.percentile == null ? "—" : `${pctl.percentile}%`,
      sub: band ?? undefined,
    },
  ];

  return (
    <GlassCard className="mb-6">
      <div className="mb-3 flex items-center gap-2">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold">
          <ClipboardList className="h-4 w-4 text-primary" /> {t("snap.title")}
        </h3>
        {latestEnd && <span className="text-[11px] text-muted-foreground/50">{latestEnd}</span>}
        <span className="ml-auto text-[11px] text-muted-foreground/50">{t("snap.note")}</span>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {cells.map((c) => (
          <div key={c.k} className="rounded-lg bg-muted/25 p-3">
            <p className="truncate text-[11px] text-muted-foreground" title={c.k}>{c.k}</p>
            <p className={cn("mt-1 font-mono text-lg font-bold", c.cls ?? "text-foreground")}>{c.v}</p>
            {c.sub && <p className="mt-0.5 truncate text-[10px] text-muted-foreground/60" title={c.sub}>{c.sub}</p>}
          </div>
        ))}
      </div>
      {pctl?.samples ? (
        <p className="mt-2 text-[11px] text-muted-foreground/50">
          {t("snap.samples")}: {pctl.samples.toLocaleString(locale === "zh" ? "zh-CN" : "en-US")}
        </p>
      ) : null}
    </GlassCard>
  );
}
