import { Info } from "lucide-react";

import { useI18n } from "@/lib/i18n";

// 中立免责条 —— 产品定调：只客观呈现公开数据/榜单，不推荐、不预测、无倾向；方向由用户自己的 AI 给出。
export function Disclaimer({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();

  if (compact) {
    return (
      <p className="text-[11px] leading-relaxed text-muted-foreground/70">
        {t("disclaimer.compact")}
      </p>
    );
  }
  return (
    <div className="mt-8 flex items-start gap-2 rounded-lg border border-border/60 bg-muted/20 p-3 text-xs leading-relaxed text-muted-foreground">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <span>
        {t("disclaimer.intro")}
        <b className="text-foreground">{t("disclaimer.objectiveData")}</b>
        {t("disclaimer.middle")}
        <b className="text-foreground">{t("disclaimer.factsOnly")}</b>
        {t("disclaimer.tail")}
      </span>
    </div>
  );
}
