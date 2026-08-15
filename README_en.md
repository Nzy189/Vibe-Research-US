<p align="center"><a href="README.md">简体中文</a> | <b>English</b></p>

<h1 align="center">Vibe-Research US · Personal AI Research Dashboard for US Equities</h1>

<p align="center">
  <a href="https://github.com/simonlin1212/Vibe-Research">Forked from simonlin1212/Vibe-Research</a> ·
  Rebuilt for US equities · Chinese/English UI toggle
</p>

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Bilingual UI](https://img.shields.io/badge/UI-中文%2FEnglish-1F6FEB?style=flat)](#bilingual-ui)
[![📖 中文 README](https://img.shields.io/badge/📖_中文-README-F35D2B?style=flat)](README.md)

<p align="center">
  <a href="#what-is-this">What Is This</a> ·
  <a href="#what-changed-from-upstream">What Changed</a> ·
  <a href="#features">Features</a> ·
  <a href="#data-sources">Data Sources</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#connect-ai">Connect AI</a> ·
  <a href="#compliance">Compliance</a>
</p>

---

## What Is This

This repository is **forked from [simonlin1212/Vibe-Research](https://github.com/simonlin1212/Vibe-Research)**
(MIT License) — a neutral personal AI research dashboard: it wires up quotes, financials,
valuations, filings, and news into one clean interface, then hands the analysis off to **your
own AI**. The dashboard itself never recommends, never forecasts, never gives a buy/sell call —
direction comes entirely from the model you configure.

The upstream project is **A-share-first**: US/HK support was an afterthought — just quotes and
six financial metrics, nowhere near enough depth for real use. This fork **rebuilds it as a
US-equities-only tool**: all A-share functionality removed, a full US data layer built from
scratch (Yahoo Finance / SEC EDGAR / U.S. Treasury / CFTC), and the entire UI made **bilingual**.

## What Changed From Upstream

| | Upstream | This Fork |
|---|---|---|
| Primary market | China A-shares (US/HK secondary) | **US equities only** |
| US data depth | Quote + 6 financial metrics | Quote / K-line / technicals / valuation / analyst estimates / **SEC 3-statement financials** / **SEC filings stream** / **SEC full-text search** / macro |
| Valuation percentile | Relied on an A-share-only endpoint | **Self-computed**: historical daily close ÷ aligned TTM EPS, day by day (no ready-made endpoint exists for US stocks) |
| Sectors | A-share concept/industry chain | **11 GICS sector ETFs**, live relative performance |
| Homepage design | Short-term sentiment (limit-ups, streaks, turnover leaderboard), 3-second intraday polling | **Long-term-holding oriented**: portfolio fundamentals / earnings calendar / valuation percentile / Treasury rate environment — no intraday polling |
| Debate dossier | 13 A-share data points (fund flow, margin trading, etc.) | 13 US data points (valuation percentile / XBRL trend / SEC filings / analyst estimates / macro position), fetched in parallel — **dossier time dropped from 35s to 4s** |
| Debate history | None | **Auto-saved** after every run, filterable by ticker/date, replayable |
| UI language | Chinese only | **One-click Chinese/English toggle**, preference remembered locally |
| Up/down color | A-share convention (red up, green down) | US convention (green up, red down) |

Full change log and licensing attribution are in **[NOTICE.md](NOTICE.md)** (this fork's
`global-stock-data` source selection references another Apache 2.0 project by the same
upstream author, attributed there per license terms).

## Bilingual UI

One button at the bottom of the sidebar switches the whole app between Chinese and English;
the choice is remembered locally. Switching affects: navigation, page copy, the AI recap prompt
(the prompt itself switches language too, so the model doesn't answer in a mismatched
language), and date/currency formatting (English shows `$1.2B`, Chinese shows `12 亿` — not a
simple unit swap, the divisor changes too).

<p align="center">⚠️ A few secondary UI pieces (like the "Ask AI" side panel) aren't fully
translated yet — see <a href="#known-limitations">Known Limitations</a>.</p>

## Features

| Page | Modules / Capabilities |
|---|---|
| 📊&nbsp;**Daily Review** | Major US indices (S&P 500 / Nasdaq / Dow / Russell 2000 / VIX) + current session (pre/open/after, New York time) · Watchlist live quotes · **11 GICS sector ETF performance + market breadth** · **Earnings calendar** (watchlist highlighted) · **Treasury yield curve** (with 10Y-2Y spread and inversion flag) · AI daily recap |
| 📡&nbsp;**News Radar** | 12 tech/market tracks, 108 public RSS sources (CNBC / FT / WSJ / SEC press releases / Fed / Reuters, etc.) · One-click AI digest of "today's key points" · SEC filings & news aggregated for your watchlist |
| 🔍&nbsp;**Stock Data** | Valuation (PE-TTM / forward PE / PB / PS / PEG / EV-EBITDA) · **5-year valuation percentile** (self-computed) · **Earnings snapshot** (revenue/net-income YoY, cash quality, debt ratio — mechanical banding, no ratings) · **SEC XBRL financial trend** (six metrics, multi-period, flow items normalized to single-quarter) · **SEC filings stream** (10-K/10-Q/8-K, links to source) · Analyst consensus (target price/rating/coverage) · Technicals (MA/MACD/RSI/KDJ/Bollinger) · News · Company profile |
| ⚔️&nbsp;**Bull vs Bear** | Backend fetches an objective fact dossier in parallel first (13 US data points, **done in 4 seconds**), then a **bull researcher / bear researcher** argue from the same data (optional rebuttal round), and a **neutral moderator** summarizes "shared consensus / real disagreements / verification checklist / data gaps" — **deliberately produces no trade recommendation**. **Every completed debate is auto-recorded**; the history tab lets you filter by ticker/date, replay, and delete |
| ⭐&nbsp;**Watchlist** | Bulk-paste US tickers (space/comma/newline all work) · One-screen table · Live-quote toggle (off by default, refreshes every 3s during market hours, auto-pauses off-hours) · Local storage only |
| 🧩&nbsp;**Sectors** | **11 SPDR GICS sector ETFs** (XLK/XLF/XLV/XLY/XLP/XLE/XLI/XLB/XLU/XLRE/XLC) live performance, click through to the stock page for detail |
| 💼&nbsp;**Portfolio** | Enter a holding, get live P&L · Closed-position history · Local storage only |
| 📄&nbsp;**My Research** | Drag-and-drop upload your own research (PDF/Word/etc.) · Auto-filed by filename · Local deployment directory only |
| 📝&nbsp;**Research Log** | Recaps/digests/Ask-AI answers/debate outputs saved locally · **Reflect & Audit**: have the AI re-examine its own prior analysis and flag claims that sound plausible but aren't actually backed by data |
| 🔌&nbsp;**Connect AI** | Subscription login (local CLI, no API key) · Multi-provider API (baseURL auto-filled) · MCP (plug into Claude Code or other agents) |

> **Analysis framework**: when asked to analyze a stock, the AI is prompted to organize its answer
> around five dimensions — valuation percentile / earnings quality / balance sheet / filings &
> events / macro relative position. The framework only shapes *how* to read the data; it never
> dictates a buy/sell call, and the direction still comes from your own model. Replies follow the
> language you asked in.

## Data Sources

All public, zero API key required (SEC does require a real contact string in the User-Agent —
see Quick Start below):

| Layer | Source | Coverage |
|---|---|---|
| Quotes / K-line | Yahoo Finance | Real-time quotes, historical K-line (back to 1984), batch queries |
| Technicals | Computed locally | MA / EMA / MACD / RSI / KDJ / Bollinger Bands |
| Fundamentals | Yahoo Finance | Valuation multiples, analyst consensus, company profile |
| **Financials & Filings** | **SEC EDGAR** | ticker→CIK mapping, 10-K/10-Q/8-K filing stream, **structured XBRL financials** (503 GAAP metrics), market-wide cross-sectional screening, full-text search of filings (2001–present) |
| Macro | U.S. Treasury / CFTC / Nasdaq | Treasury yield curve, CFTC Commitment of Traders, earnings calendar |
| News | 108 public RSS feeds | 12 tracks spanning tech/markets/macro, including CNBC / FT / WSJ / Reuters / Fed press releases |

SEC EDGAR is the **only source in this stack that's both commercially usable and
redistributable** (compliance tier S); Yahoo is personal-research-use only (tier C, not
redistributable). Full compliance grading is in
[`global-stock-data/README_zh.md`](global-stock-data/README_zh.md).

> **This repository distributes code only — it does not distribute or resell any market data.**
> Users obtain data themselves under each source's own terms.

## Architecture

```
Vibe-Research-US/
├── backend/
│   ├── usdata/           US data layer (new in this fork)
│   │   ├── http.py         Shared HTTP: SEC rate limiting, auth, Yahoo cookie-crumb, truststore
│   │   ├── quote.py        Real-time quotes, indices
│   │   ├── kline.py        Historical K-line
│   │   ├── indicators.py   Technical indicators (pure computation)
│   │   ├── fundamentals.py Valuation, analyst estimates, company profile
│   │   ├── sec.py          SEC EDGAR: filings / XBRL / frames / full-text search
│   │   ├── macro.py        Treasury curve / CFTC / earnings calendar
│   │   ├── news.py         Stock news
│   │   └── percentile.py   Valuation percentile (self-computed)
│   ├── market.py          Market overview (indices + GICS sector ETFs)
│   ├── tools.py           AI tool layer (17 data tools, shared by chat / MCP / debate)
│   ├── chat.py             System AI (function-calling)
│   ├── debate.py           Bull-vs-bear debate orchestration
│   ├── debate_history.py   Debate history storage
│   ├── portfolio.py        Holdings
│   ├── reflection.py       Reflect & Audit
│   └── mcp_server.py       MCP server
└── frontend/              Vite + React 19 + TS + Tailwind, bilingual UI (:5899)
```

## Quick Start

```bash
# Backend (:8900)
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# SEC EDGAR requires a real contact string in the User-Agent, or it returns 403.
cp .env.example .env
# Edit .env: SEC_CONTACT=Your Name your@email.com

.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8900 --reload

# Frontend (:5899)
cd frontend && npm install && npm run dev
# open http://localhost:5899
```

Windows note: if your machine runs HTTPS-inspecting antivirus (Norton / Kaspersky / Zscaler,
etc.), it re-signs every TLS certificate, which can make every data source fail with
`CERTIFICATE_VERIFY_FAILED`. `requirements.txt` already includes `truststore` to route
certificate validation through the OS trust store instead — validation stays on, this isn't a
bypass.

## Connect AI

Configure once on the "Connect AI" page and every "Ask AI / Recap / Digest" across the app uses
your own model. **All analysis comes from your model — this product doesn't calibrate or endorse
it.** Three ways:

1. **Subscription login** (no API key): calls an already-logged-in local Claude Code / Codex /
   Qwen / DeepSeek CLI, using your own subscription quota. Backend must run locally; the CLI
   command must be on `PATH`.
2. **API key**: DeepSeek / Doubao / MiniMax / OpenAI / OpenRouter / Groq / Together / MiMo / any
   OpenAI-compatible endpoint built in, baseURL auto-filled, supports function-calling. The key
   stays in your browser — never uploaded, never committed.
3. **MCP**: expose the backend as an MCP server for Claude Code or other agents — see
   [`backend/README.md`](backend/README.md).

## How the Debate Is Designed

Most multi-agent finance frameworks end with a trader role that outputs "buy/sell/how much."
**This project deliberately skips that layer** — the endpoint of the multi-agent flow is
**disagreement**, not a conclusion:

```
① Fact dossier   Backend fetches 13 objective US data points in parallel (no LLM, ~4s)
                  ↓  Both sides argue from the same data — no one wins by making numbers up
② Bull researcher  Builds a thesis from the dossier: core claim + supporting evidence + assumptions
③ Bear researcher  Builds a challenge from the dossier: core objection + risk evidence + assumptions
   (optional)     Rebuttal round: each side responds point by point, concedes what it must
④ Moderator       Shared consensus / real disagreements / verification checklist / data gaps
```

Every completed run is saved automatically (`~/.vibe-research/debates/`); the History tab lets
you filter by ticker or date, replay any past run, and delete it.

One round (statements only) takes ~100s and 3 model calls; two rounds (with rebuttal) take
~3 minutes and 5 calls. The dossier fetch itself is only ~4s and costs no tokens. To save on
model spend, use the local-CLI subscription path — you don't need an expensive model, since the
data is already assembled and the model is just organizing and expressing it.

## Testing

```bash
cd backend && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -m "not live"   # offline unit + API tests (fast, deterministic)
.venv/bin/pytest -m live          # live checks against real data sources
```

## Compliance

- Presents objective data only: **no stock picks, no price forecasts, no timing calls, no return
  promises, no subjective scoring.** Neutral, no bias.
- All analysis direction comes from your own configured AI, unaffiliated with this product.
  Valuation percentile marks position only — it never draws a buy/sell line.
- **Holdings / watchlist / uploaded research / API keys stay local only** — never uploaded, never
  committed. Default location is `~/.vibe-research/` (override with `VR_DATA_DIR`).
- This repository distributes code only, never market data itself; source-by-source compliance
  tiers are in NOTICE.md.

## Known Limitations

- A few secondary UI components (like the "Ask AI" side panel) aren't fully bilingual yet — still
  Chinese-only there.
- Most SEC 10-Qs only disclose fiscal-year-to-date cumulative figures (Q1/H1/9M); standalone Q4
  values can't currently be derived (Q1-Q3 are supported).
- Some pages have passed type-checking and build but haven't been manually clicked through in a
  browser yet — issues welcome if you spot one.

## Attribution & Thanks

This project is a derivative of [simonlin1212/Vibe-Research](https://github.com/simonlin1212/Vibe-Research)
(MIT License) — thanks to the original author, Simon, for the open-source groundwork. The data
layer design references the same author's
[global-stock-data](https://github.com/simonlin1212/global-stock-data) (Apache 2.0). Full
attribution, the change list, and licensing obligations are in [NOTICE.md](NOTICE.md).

UI design language credit: [HKUDS/Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) (visual
style reference only — the implementation underneath is entirely new).

## Disclaimer

This project is for learning and research only and **does not constitute investment advice**.
The dashboard only organizes and presents objective data — it does not recommend stocks, forecast
prices, suggest timing, or promise returns; all analysis direction comes from the AI you configure
yourself and is unaffiliated with this product. The stock market carries risk — make your own
independent decisions, verify independently, and bear your own risk.

## License

MIT (inherited from upstream). Bundled third-party data toolkits retain their own original
licenses — see [NOTICE.md](NOTICE.md).
