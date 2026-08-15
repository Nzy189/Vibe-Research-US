// 关注股票（自选股）—— 只存本地 localStorage，不上传、不进仓库。
// 行情复用 /api/quote；复盘时把关注股行情一并喂给用户自己的 AI。

const KEY = "vr-watchlist";

// 美股 ticker：1-5 位字母打头，可带 .B / -B 这类类别后缀（BRK.B、BF-B）。
// 与后端 _validate_symbol 的白名单保持一致——两边规则不一致会出现「前端存进去、
// 后端一律 400」这种查不出原因的故障。
const TICKER_RE = /^[A-Z]{1,5}([.-][A-Z]{1,2})?$/;

export function loadWatch(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(v) ? v.filter((c) => TICKER_RE.test(String(c).toUpperCase())) : [];
  } catch {
    return [];
  }
}

export function saveWatch(codes: string[]) {
  // localStorage 在隐私模式 / 嵌入式浏览器 / 配额写满时会抛异常。
  // 存不下就算了——自选丢失总好过整页崩掉（读取侧同样是 try/catch 兜底）。
  try {
    localStorage.setItem(KEY, JSON.stringify(codes));
  } catch {
    /* 存储不可用：本次会话内仍可正常使用，只是关掉页面后不保留 */
  }
}

// 从任意文本里抽取美股 ticker（逗号 / 空格 / 换行分隔都行，方便一次粘贴一串）。
// 一律转大写：用户习惯小写输入，不归一化会出现 aapl 与 AAPL 两条重复自选。
export function parseCodes(raw: string): string[] {
  const tokens = raw.toUpperCase().split(/[^A-Z.\-]+/).filter(Boolean);
  return Array.from(new Set(tokens.filter((t) => TICKER_RE.test(t))));
}

// 把用户输入的一串代码并入已有自选，返回去重后的新列表 + 实际新增数量。
export function addCodes(existing: string[], raw: string): { next: string[]; added: number } {
  const incoming = parseCodes(raw).filter((c) => !existing.includes(c));
  return { next: [...existing, ...incoming], added: incoming.length };
}
