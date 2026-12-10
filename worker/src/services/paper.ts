import { type Row, now } from "../types";

export interface PaperHolding {
  code: string;
  name: string;
  shares: number;
  closeable_shares: number;
  avg_cost: number;
  last_price: number;
  market_value: number;
  weight_pct: number;
  pnl: number;
  pnl_pct: number;
  exempt?: boolean;
  over_cap?: boolean;
}

export interface PaperTrade {
  date: string;
  time?: string;
  code: string;
  name?: string;
  side: "buy" | "sell";
  shares: number;
  price: number;
  amount: number;
  fee: number;
}

export interface PaperPortfolioRecord {
  portfolio_id: string;
  name: string;
  strategy: string;
  strategy_version: string;
  benchmark: string;
  start_date: string;
  initial_cash: number;
  params: Record<string, unknown>;
  enabled: boolean;
  status: "active" | "paused";
  last_trade_date: string | null;
  total_value: number | null;
  cash: number | null;
  total_return_pct: number | null;
  benchmark_return_pct: number | null;
  excess_return_pct: number | null;
  daily_return_pct: number | null;
  max_drawdown_pct: number | null;
  sharpe_rf0: number | null;
  sharpe_rf04: number | null;
  max_single_wt_pct: number | null;
  trade_count: number;
  holdings: PaperHolding[];
  recent_trades: PaperTrade[];
  curve: Array<[string, number, number, number, number]>; // [date, total_value, strat_ret_pct, bench_ret_pct, dd_pct]
  meta: Record<string, unknown>;
  updated_at: string;
  created_at: string;
}

function safeParse<T>(raw: unknown, fallback: T): T {
  if (typeof raw !== "string" || !raw) return fallback;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function paperRecord(
  r: Row | null,
  includeCurve = true,
): PaperPortfolioRecord | null {
  if (!r) return null;
  return {
    portfolio_id: String(r.portfolio_id),
    name: String(r.name),
    strategy: String(r.strategy),
    strategy_version: String(r.strategy_version || ""),
    benchmark: String(r.benchmark || "000300.XSHG"),
    start_date: String(r.start_date),
    initial_cash: Number(r.initial_cash ?? 250000),
    params: safeParse<Record<string, unknown>>(r.params_json, {}),
    enabled: !!r.enabled,
    status: r.status === "paused" ? "paused" : "active",
    last_trade_date: r.last_trade_date ? String(r.last_trade_date) : null,
    total_value: r.total_value != null ? Number(r.total_value) : null,
    cash: r.cash != null ? Number(r.cash) : null,
    total_return_pct:
      r.total_return_pct != null ? Number(r.total_return_pct) : null,
    benchmark_return_pct:
      r.benchmark_return_pct != null ? Number(r.benchmark_return_pct) : null,
    excess_return_pct:
      r.excess_return_pct != null ? Number(r.excess_return_pct) : null,
    daily_return_pct:
      r.daily_return_pct != null ? Number(r.daily_return_pct) : null,
    max_drawdown_pct:
      r.max_drawdown_pct != null ? Number(r.max_drawdown_pct) : null,
    sharpe_rf0: r.sharpe_rf0 != null ? Number(r.sharpe_rf0) : null,
    sharpe_rf04: r.sharpe_rf04 != null ? Number(r.sharpe_rf04) : null,
    max_single_wt_pct:
      r.max_single_wt_pct != null ? Number(r.max_single_wt_pct) : null,
    trade_count: Number(r.trade_count ?? 0),
    holdings: safeParse<PaperHolding[]>(r.holdings_json, []),
    recent_trades: safeParse<PaperTrade[]>(r.recent_trades_json, []),
    curve: includeCurve
      ? safeParse<Array<[string, number, number, number, number]>>(
          r.curve_json,
          [],
        )
      : [],
    meta: safeParse<Record<string, unknown>>(r.meta_json, {}),
    updated_at: String(r.updated_at || now()),
    created_at: String(r.created_at || now()),
  };
}

export interface LiveQuote {
  code: string;
  name: string;
  price: number;
  prev_close: number;
  change_pct: number;
  quote_time: string;
}

const quoteCache = new Map<string, { expires: number; data: LiveQuote }>();

function jqCodeToTencent(code: string): string | null {
  const m = code.trim().match(/^(\d{6})\.(XSHG|XSHE)$/i);
  if (!m) return null;
  const prefix = m[2].toUpperCase() === "XSHG" ? "sh" : "sz";
  return `${prefix}${m[1]}`;
}

export async function fetchLiveEtfQuotes(
  codes: string[],
): Promise<{ quotes: Record<string, LiveQuote>; fetched_at: string }> {
  const fetched_at = now();
  const unique = Array.from(
    new Set(codes.map((c) => c.trim().toUpperCase()).filter(Boolean)),
  ).slice(0, 40);
  const out: Record<string, LiveQuote> = {};
  const toFetch: Array<{ jq: string; tc: string }> = [];
  const tNow = Date.now();

  for (const jq of unique) {
    const cached = quoteCache.get(jq);
    if (cached && cached.expires > tNow) {
      out[jq] = cached.data;
      continue;
    }
    const tc = jqCodeToTencent(jq);
    if (tc) toFetch.push({ jq, tc });
  }

  if (toFetch.length > 0) {
    const tcToJq = new Map(toFetch.map((x) => [x.tc, x.jq]));
    const query = toFetch.map((x) => x.tc).join(",");
    try {
      const resp = await fetch(`https://qt.gtimg.cn/q=${query}`, {
        headers: { "User-Agent": "Mozilla/5.0" },
        signal: AbortSignal.timeout(6000),
      });
      if (resp.ok) {
        // Tencent quote API encodes Chinese names in GBK/GB18030; fall back gracefully to utf-8.
        const buf = await resp.arrayBuffer();
        let text: string;
        try {
          text = new TextDecoder("gb18030").decode(buf);
        } catch {
          text = new TextDecoder("utf-8").decode(buf);
        }
        for (const line of text.split(";")) {
          const m = line.match(/v_((?:sh|sz)\d{6})="([^"]+)"/i);
          if (!m) continue;
          const tc = m[1].toLowerCase();
          const jq = tcToJq.get(tc);
          if (!jq) continue;
          const parts = m[2].split("~");
          if (parts.length < 33) continue;
          const name = parts[1] || jq;
          const price = Number(parts[3]);
          const prevClose = Number(parts[4]);
          const changePct =
            Number.isFinite(Number(parts[32])) && parts[32] !== ""
              ? Number(parts[32])
              : prevClose > 0 && Number.isFinite(price)
                ? ((price - prevClose) / prevClose) * 100
                : 0;
          const quoteTime = parts[30] || "";
          if (Number.isFinite(price) && price > 0) {
            const q: LiveQuote = {
              code: jq,
              name,
              price,
              prev_close: Number.isFinite(prevClose) && prevClose > 0 ? prevClose : price,
              change_pct: Number(changePct.toFixed(2)),
              quote_time: quoteTime,
            };
            out[jq] = q;
            quoteCache.set(jq, { expires: tNow + 15000, data: q });
          }
        }
      }
    } catch {
      // Graceful degradation: return whatever cached/available quotes exist
    }
  }
  return { quotes: out, fetched_at };
}
