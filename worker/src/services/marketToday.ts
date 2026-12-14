import { type Row, now } from "../types";
import { paperRecord, type PaperPortfolioRecord, type PaperHolding, type PaperTrade } from "./paper";

export type MarketPhase =
  | "pre_open"
  | "auction"
  | "trading"
  | "lunch"
  | "closed"
  | "non_trading_day";

export type HoldingIntradayStatus =
  | "normal"
  | "halted_or_no_trade"
  | "stale"
  | "missing";

export interface IndexCatalogItem {
  key: string;
  code: string;
  tc: string;
  name: string;
  group: "equity" | "bond" | "commodity" | "qdii";
  default_visible?: boolean;
}

export const TODAY_INDEX_CATALOG: IndexCatalogItem[] = [
  { key: "CSI300", code: "000300.XSHG", tc: "sh000300", name: "沪深300", group: "equity", default_visible: true },
  { key: "CSI1000", code: "000852.XSHG", tc: "sh000852", name: "中证1000", group: "equity", default_visible: true },
  { key: "CSI500", code: "000905.XSHG", tc: "sh000905", name: "中证500", group: "equity" },
  { key: "SSE", code: "000001.XSHG", tc: "sh000001", name: "上证指数", group: "equity" },
  { key: "CHINEXT", code: "399006.XSHE", tc: "sz399006", name: "创业板指", group: "equity" },
  { key: "STAR50", code: "000688.XSHG", tc: "sh000688", name: "科创50", group: "equity" },
  { key: "GOLD", code: "518880.XSHG", tc: "sh518880", name: "黄金ETF", group: "commodity" },
  { key: "BOND10Y", code: "511260.XSHG", tc: "sh511260", name: "十年国债", group: "bond" },
  { key: "BOND30Y", code: "511090.XSHG", tc: "sh511090", name: "30年国债", group: "bond" },
  { key: "NASDAQ", code: "513100.XSHG", tc: "sh513100", name: "纳指100", group: "qdii" },
  { key: "HSI", code: "159920.XSHE", tc: "sz159920", name: "恒生ETF", group: "qdii" },
];

export const SECTOR_PULSE_CATALOG: Array<{ code: string; tc: string; name: string }> = [
  { code: "512480.XSHG", tc: "sh512480", name: "半导体" },
  { code: "515880.XSHG", tc: "sh515880", name: "通信AI" },
  { code: "510880.XSHG", tc: "sh510880", name: "红利" },
  { code: "512800.XSHG", tc: "sh512800", name: "银行" },
  { code: "512880.XSHG", tc: "sh512880", name: "券商" },
  { code: "512400.XSHG", tc: "sh512400", name: "有色" },
  { code: "512010.XSHG", tc: "sh512010", name: "医药" },
  { code: "512660.XSHG", tc: "sh512660", name: "军工" },
  { code: "515030.XSHG", tc: "sh515030", name: "新能车" },
  { code: "159928.XSHE", tc: "sz159928", name: "消费" },
];

export interface ParsedMinuteSeries {
  code: string;
  tc: string;
  date: string; // YYYY-MM-DD
  prev_close: number;
  prices: Array<number | null>; // length 242 aligned to STANDARD_MINUTES
  last_price: number | null;
  last_minute: string | null;
  cum_vol: number;
  halted_or_no_trade: boolean;
  source: "tencent" | "sina" | "snapshot";
}

export interface SnapshotQuote {
  tc: string;
  name: string;
  price: number;
  prev_close: number;
  open: number;
  chg_pct: number;
  amount_yi: number;
  quote_time: string;
}

export interface TodayIndexPoint {
  key: string;
  code: string;
  name: string;
  group: "equity" | "bond" | "commodity" | "qdii";
  default_visible: boolean;
  prev_close: number;
  last: number;
  chg_pct: number;
  amount_yi: number | null;
  last_minute: string | null;
  pct: Array<number | null>;
  spark: number[];
}

export interface TodayHoldingItem {
  code: string;
  name: string;
  bucket: string;
  is_qdii: boolean;
  shares_sod: number;
  prev_close: number;
  last: number;
  chg_pct: number;
  weight_pct: number;
  contrib_pp: number;
  contrib_yuan: number;
  pnl_pct: number | null;
  status: HoldingIntradayStatus;
  last_minute: string | null;
  spark: number[];
}

export interface TodayBucketContrib {
  bucket: string;
  weight_pct: number;
  contrib_pp: number;
  contrib_yuan: number;
}

export interface TodayPortfolioSeries {
  portfolio_id: string;
  name: string;
  strategy: string;
  strategy_version: string;
  benchmark: string;
  basis: {
    holdings_as_of: string | null;
    mode: "prev_close_holdings" | "preview_adjusted" | "reconstructed_from_trades";
    rebalance_today: boolean;
    cash_prev: number;
    cash_now: number;
    prev_value: number;
    settled_daily_return_pct: number | null;
    eod_reconcile_diff_pp: number | null;
    weighted_premium_pct: number | null;
    next_preview_order_count: number;
    next_preview_date: string | null;
    next_preview_stage: string | null;
  };
  pct: Array<number | null>;
  pct_pre_rebalance?: Array<number | null>;
  last_pct: number;
  last_value: number;
  intraday_pnl: number;
  high_pct: number | null;
  high_minute: string | null;
  low_pct: number | null;
  low_minute: string | null;
  coverage_pct: number;
  holdings: TodayHoldingItem[];
  bucket_contribs: TodayBucketContrib[];
  rebalance_orders_today: Array<{ side: "buy" | "sell"; code: string; name: string; shares: number }>;
  warnings: string[];
}

export interface SectorPulseItem {
  code: string;
  name: string;
  price: number;
  prev_close: number;
  chg_pct: number;
  amount_yi: number;
  held_by: string[];
}

export interface TodayMarketResponse {
  server_time: string;
  bjt_time: string;
  session_date: string;
  phase: MarketPhase;
  source: {
    primary: "tencent" | "sina" | "mixed";
    degraded: boolean;
    errors: string[];
  };
  minutes: string[];
  indices: TodayIndexPoint[];
  sectors: SectorPulseItem[];
  portfolios: TodayPortfolioSeries[];
  extra_series: Record<
    string,
    {
      code: string;
      name: string;
      prev_close: number;
      last: number;
      chg_pct: number;
      pct: Array<number | null>;
    }
  >;
  stale: boolean;
  notes: string[];
}

/** Generate standard A-share 242-minute category grid: 0930..1130 + 1300..1500 */
export function buildStandardMinutes(): string[] {
  const out: string[] = [];
  for (let m = 9 * 60 + 30; m <= 11 * 60 + 30; m++) {
    const hh = String(Math.floor(m / 60)).padStart(2, "0");
    const mm = String(m % 60).padStart(2, "0");
    out.push(`${hh}${mm}`);
  }
  for (let m = 13 * 60; m <= 15 * 60; m++) {
    const hh = String(Math.floor(m / 60)).padStart(2, "0");
    const mm = String(m % 60).padStart(2, "0");
    out.push(`${hh}${mm}`);
  }
  return out;
}

export const STANDARD_MINUTES = buildStandardMinutes();
const MINUTE_INDEX = new Map(STANDARD_MINUTES.map((m, idx) => [m, idx]));

export function jqCodeToTc(code: string): string | null {
  const trimmed = code.trim();
  if (/^(sh|sz)\d{6}$/i.test(trimmed)) return trimmed.toLowerCase();
  const m = trimmed.match(/^(\d{6})\.(XSHG|XSHE)$/i);
  if (!m) return null;
  return `${m[2].toUpperCase() === "XSHG" ? "sh" : "sz"}${m[1]}`;
}

export function classifyAssetBucket(code: string, name = ""): { bucket: string; isQdii: boolean } {
  const c = code.trim().toUpperCase();
  const n = name || "";
  if (
    /^(511880|511990|511360|511010|511090|511260|511220|511520|511380|511180)\./.test(c) ||
    /国债|短融|货币|银华日利|城投债|政金债|信用债|公司债|可转债/.test(n)
  ) {
    return { bucket: "债券/现金", isQdii: false };
  }
  if (
    /^(518880|159934|518800|159985|159980|159981|501018|161226)\./.test(c) ||
    /黄金|豆粕|有色期货|能化|原油|白银|商品/.test(n)
  ) {
    return { bucket: "黄金/商品", isQdii: false };
  }
  if (
    /^(513\d{3}|159920|159941|164824|159509|159518)\./.test(c) ||
    /纳指|标普|恒生|日经|德国|法国|印度|海外|QDII|中概|沙特|东盟/i.test(n)
  ) {
    return { bucket: "海外QDII", isQdii: true };
  }
  if (/^(510300|159919|510050|510500|512100|159915|159949|588000|563300|512050|510880|515080|512890)\./.test(c)) {
    return { bucket: "A股宽基", isQdii: false };
  }
  return { bucket: "A股行业", isQdii: false };
}

export function getBeijingTimeParts(dateObj = new Date()): {
  date: string;
  hhmm: string;
  hms: string;
  weekday: number; // 0=Sun..6=Sat
} {
  const fmt = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    weekday: "short",
    hour12: false,
  });
  const parts = fmt.formatToParts(dateObj);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  const year = get("year");
  const month = get("month");
  const day = get("day");
  const rawHour = get("hour");
  const hour = rawHour === "24" ? "00" : rawHour;
  const minute = get("minute");
  const second = get("second");
  const wdMap: Record<string, number> = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };
  const weekday = wdMap[get("weekday")] ?? 1;
  return {
    date: `${year}-${month}-${day}`,
    hhmm: `${hour}${minute}`,
    hms: `${hour}:${minute}:${second}`,
    weekday,
  };
}

/**
 * Determine A-share market phase strictly in Asia/Shanghai time,
 * cross-checked against upstream sessionDate to detect statutory holidays.
 */
export function detectMarketPhase(
  bjt: { date: string; hhmm: string; weekday: number },
  sessionDate: string | null,
): MarketPhase {
  if (bjt.weekday === 0 || bjt.weekday === 6) return "non_trading_day";
  const hm = Number(bjt.hhmm);
  if (hm < 915) return "pre_open";
  if (hm < 930) return "auction";

  // Weekday >= 09:30: if upstream latest session date is strictly earlier than today, it's a statutory holiday
  if (sessionDate && sessionDate < bjt.date) {
    return "non_trading_day";
  }
  if (hm <= 1130) return "trading";
  if (hm < 1300) return "lunch";
  if (hm <= 1500) return "trading";
  return "closed";
}

function fmtYmd(raw: string): string {
  const digits = raw.replace(/\D/g, "");
  if (digits.length === 8) return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`;
  return raw;
}

/**
 * Parse Tencent `day/query` payload into a 242-point standardized series.
 * - Truncates > 15:00 post-close fixed-price ETF points (267 -> 242).
 * - Detects halt/no-trade windows where cumVol === 0 & price === prec, never backfilling with open.
 */
export function parseTencentDayQuery(
  payload: unknown,
  tc: string,
  code: string,
  targetDate?: string,
): ParsedMinuteSeries | null {
  if (!payload || typeof payload !== "object") return null;
  const root = payload as Record<string, any>;
  const node = root?.data?.[tc];
  const days = node?.data;
  if (!Array.isArray(days) || days.length === 0) return null;

  const targetDigits = targetDate ? targetDate.replace(/\D/g, "") : "";
  const picked =
    (targetDigits
      ? days.find((d: any) => String(d?.date || "").replace(/\D/g, "") === targetDigits)
      : days[0]) ?? days[0];

  const dateStr = fmtYmd(String(picked?.date || ""));
  const prec = Number(picked?.prec);
  const rawLines: string[] = Array.isArray(picked?.data) ? picked.data : [];
  if (!dateStr || !Number.isFinite(prec) || prec <= 0 || rawLines.length === 0) return null;

  const prices: Array<number | null> = new Array(STANDARD_MINUTES.length).fill(null);
  let lastIdx = -1;
  let lastPrice: number | null = null;
  let lastMinute: string | null = null;
  let maxVol = 0;

  for (const row of rawLines) {
    if (typeof row !== "string") continue;
    const cols = row.trim().split(/\s+/);
    if (cols.length < 2) continue;
    const hhmm = cols[0];
    // Strictly truncate post-15:00 ETF fixed-price trading ticks (1505..1530)
    if (hhmm > "1500" || hhmm < "0930") continue;
    const idx = MINUTE_INDEX.get(hhmm);
    if (idx === undefined) continue;
    const px = Number(cols[1]);
    const vol = cols.length >= 3 ? Number(cols[2]) : 0;
    if (!Number.isFinite(px) || px <= 0) continue;
    prices[idx] = px;
    if (Number.isFinite(vol) && vol > maxVol) maxVol = vol;
    if (idx >= lastIdx) {
      lastIdx = idx;
      lastPrice = px;
      lastMinute = hhmm;
    }
  }

  if (lastIdx < 0) return null;

  // Forward-fill missing minute gaps strictly up to lastIdx (never future-fill beyond lastIdx)
  let prevValid = prec;
  for (let i = 0; i <= lastIdx; i++) {
    if (prices[i] === null) {
      prices[i] = prevValid;
    } else {
      prevValid = prices[i]!;
    }
  }

  const haltedOrNoTrade = maxVol <= 0 && lastPrice !== null && Math.abs(lastPrice - prec) <= 1e-6;

  return {
    code,
    tc,
    date: dateStr,
    prev_close: prec,
    prices,
    last_price: lastPrice,
    last_minute: lastMinute,
    cum_vol: maxVol,
    halted_or_no_trade: haltedOrNoTrade,
    source: "tencent",
  };
}

/**
 * Fallback parser for Sina 1-min K-line JSON array.
 */
export function parseSinaMinuteJson(
  payload: unknown,
  tc: string,
  code: string,
  prevCloseHint: number | null,
  targetDate?: string,
): ParsedMinuteSeries | null {
  if (!Array.isArray(payload) || payload.length === 0) return null;
  // Determine latest session date present in Sina bars
  const dates = Array.from(
    new Set(
      payload
        .map((r: any) => (typeof r?.day === "string" ? r.day.slice(0, 10) : ""))
        .filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)),
    ),
  ).sort();
  if (!dates.length) return null;
  const sessionDate = targetDate && dates.includes(targetDate) ? targetDate : dates[dates.length - 1];
  const dayBars = payload.filter((r: any) => typeof r?.day === "string" && r.day.startsWith(sessionDate));
  if (!dayBars.length) return null;

  // Estimate prev_close from hint or previous day's last close or first bar open
  let prec = prevCloseHint && prevCloseHint > 0 ? prevCloseHint : 0;
  if (prec <= 0) {
    const prevDate = dates.filter((d) => d < sessionDate).pop();
    if (prevDate) {
      const prevBars = payload.filter((r: any) => typeof r?.day === "string" && r.day.startsWith(prevDate));
      const lastPrev = prevBars[prevBars.length - 1];
      if (lastPrev && Number(lastPrev.close) > 0) prec = Number(lastPrev.close);
    }
  }
  if (prec <= 0) {
    const firstOpen = Number(dayBars[0]?.open || dayBars[0]?.close);
    if (Number.isFinite(firstOpen) && firstOpen > 0) prec = firstOpen;
  }
  if (prec <= 0) return null;

  const prices: Array<number | null> = new Array(STANDARD_MINUTES.length).fill(null);
  let lastIdx = -1;
  let lastPrice: number | null = null;
  let lastMinute: string | null = null;
  let totalVol = 0;

  for (const bar of dayBars) {
    const dayStr = String(bar?.day || "");
    const m = dayStr.match(/\s(\d{2}):(\d{2})/);
    if (!m) continue;
    const hhmm = `${m[1]}${m[2]}`;
    if (hhmm > "1500" || hhmm < "0930") continue;
    const idx = MINUTE_INDEX.get(hhmm);
    if (idx === undefined) continue;
    const px = Number(bar?.close);
    const vol = Number(bar?.volume || 0);
    if (!Number.isFinite(px) || px <= 0) continue;
    prices[idx] = px;
    if (Number.isFinite(vol) && vol > 0) totalVol += vol;
    if (idx >= lastIdx) {
      lastIdx = idx;
      lastPrice = px;
      lastMinute = hhmm;
    }
  }
  if (lastIdx < 0) return null;

  let prevValid = prec;
  for (let i = 0; i <= lastIdx; i++) {
    if (prices[i] === null) prices[i] = prevValid;
    else prevValid = prices[i]!;
  }

  return {
    code,
    tc,
    date: sessionDate,
    prev_close: prec,
    prices,
    last_price: lastPrice,
    last_minute: lastMinute,
    cum_vol: totalVol,
    halted_or_no_trade: totalVol <= 0 && lastPrice !== null && Math.abs(lastPrice - prec) <= 1e-6,
    source: "sina",
  };
}

/** Downsample a 242-point pct array into ~36 points for lightweight SVG sparklines */
export function buildSparkline(pcts: Array<number | null>, maxPts = 36): number[] {
  const valid: number[] = [];
  for (const v of pcts) {
    if (v !== null && Number.isFinite(v)) valid.push(v);
  }
  if (valid.length <= maxPts) return valid.map((x) => Number(x.toFixed(2)));
  const out: number[] = [];
  const step = (valid.length - 1) / (maxPts - 1);
  for (let i = 0; i < maxPts; i++) {
    const idx = Math.min(valid.length - 1, Math.round(i * step));
    out.push(Number(valid[idx].toFixed(2)));
  }
  return out;
}

const memMinuteCache = new Map<string, { expires: number; data: ParsedMinuteSeries }>();
const inflightMinute = new Map<string, Promise<ParsedMinuteSeries | null>>();

function getDefaultCache(): Cache | null {
  try {
    const c = (globalThis as any).caches?.default;
    return c && typeof c.match === "function" && typeof c.put === "function" ? c : null;
  } catch {
    return null;
  }
}

async function fetchMinuteFromUpstream(
  tc: string,
  code: string,
  prevCloseHint: number | null,
  targetDate?: string,
): Promise<ParsedMinuteSeries | null> {
  const hosts = [
    `https://proxy.finance.qq.com/ifzqgtimg/appstock/app/day/query?code=${tc}`,
    `https://web.ifzq.gtimg.cn/appstock/app/day/query?code=${tc}`,
  ];
  for (const url of hosts) {
    try {
      const resp = await fetch(url, {
        headers: {
          "User-Agent": "Mozilla/5.0",
          Referer: "https://gu.qq.com/",
        },
        signal: AbortSignal.timeout(4000),
      });
      if (!resp.ok) continue;
      const json = await resp.json();
      const parsed = parseTencentDayQuery(json, tc, code, targetDate);
      if (parsed) return parsed;
    } catch {
      // Try next host
    }
  }

  // Fallback to Sina 1-min K-line
  try {
    const sinaUrl = `https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=${tc}&scale=1&ma=no&datalen=250`;
    const resp = await fetch(sinaUrl, {
      headers: {
        "User-Agent": "Mozilla/5.0",
        Referer: "https://finance.sina.com.cn/",
      },
      signal: AbortSignal.timeout(4000),
    });
    if (resp.ok) {
      const text = await resp.text();
      const json = JSON.parse(text);
      const parsed = parseSinaMinuteJson(json, tc, code, prevCloseHint, targetDate);
      if (parsed) return parsed;
    }
  } catch {
    // Graceful degradation
  }
  return null;
}

async function fetchMinuteCached(
  tc: string,
  code: string,
  ttlSeconds: number,
  prevCloseHint: number | null,
  targetDate?: string,
): Promise<ParsedMinuteSeries | null> {
  const cacheKey = `${tc}:${targetDate || "latest"}`;
  const tNow = Date.now();
  const mem = memMinuteCache.get(cacheKey);
  if (mem && mem.expires > tNow) return mem.data;

  const existing = inflightMinute.get(cacheKey);
  if (existing) return existing;

  const task = (async () => {
    const edgeCache = getDefaultCache();
    const edgeReq = new Request(`https://quant-cache.internal/market-minute/${encodeURIComponent(cacheKey)}`);
    if (edgeCache) {
      try {
        const hit = await edgeCache.match(edgeReq);
        if (hit) {
          const parsed = (await hit.json()) as ParsedMinuteSeries;
          memMinuteCache.set(cacheKey, { expires: tNow + ttlSeconds * 1000, data: parsed });
          return parsed;
        }
      } catch {
        // Ignore cache read error
      }
    }

    const fresh = await fetchMinuteFromUpstream(tc, code, prevCloseHint, targetDate);
    if (fresh) {
      memMinuteCache.set(cacheKey, { expires: Date.now() + ttlSeconds * 1000, data: fresh });
      if (edgeCache) {
        try {
          await edgeCache.put(
            edgeReq,
            new Response(JSON.stringify(fresh), {
              headers: {
                "Content-Type": "application/json",
                "Cache-Control": `public, max-age=${ttlSeconds}`,
              },
            }),
          );
        } catch {
          // Ignore cache write error
        }
      }
    }
    return fresh;
  })().finally(() => {
    inflightMinute.delete(cacheKey);
  });

  inflightMinute.set(cacheKey, task);
  return task;
}

/** Batch snapshot quotes via single `qt.gtimg.cn` HTTP request (up to 60 codes) */
export async function fetchBatchTencentSnapshots(
  tcCodes: string[],
): Promise<Record<string, SnapshotQuote>> {
  const unique = Array.from(new Set(tcCodes.map((s) => s.toLowerCase()).filter(Boolean)));
  if (!unique.length) return {};
  const out: Record<string, SnapshotQuote> = {};
  const chunkSize = 55;
  for (let i = 0; i < unique.length; i += chunkSize) {
    const chunk = unique.slice(i, i + chunkSize);
    try {
      const resp = await fetch(`https://qt.gtimg.cn/q=${chunk.join(",")}`, {
        headers: { "User-Agent": "Mozilla/5.0" },
        signal: AbortSignal.timeout(5000),
      });
      if (!resp.ok) continue;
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
        const parts = m[2].split("~");
        if (parts.length < 38) continue;
        const name = parts[1] || tc;
        const price = Number(parts[3]);
        const prevClose = Number(parts[4]);
        const open = Number(parts[5]);
        const chgPct =
          parts[32] !== "" && Number.isFinite(Number(parts[32]))
            ? Number(parts[32])
            : prevClose > 0 && Number.isFinite(price)
              ? ((price - prevClose) / prevClose) * 100
              : 0;
        // parts[37] in Tencent qt is turnover in 万元 (10k CNY) -> / 10000 = 亿元
        const amtWan = Number(parts[37]);
        const amountYi = Number.isFinite(amtWan) && amtWan >= 0 ? Number((amtWan / 10000).toFixed(2)) : 0;
        const quoteTime = parts[30] || "";
        if (Number.isFinite(price) && price > 0) {
          out[tc] = {
            tc,
            name,
            price,
            prev_close: Number.isFinite(prevClose) && prevClose > 0 ? prevClose : price,
            open: Number.isFinite(open) && open > 0 ? open : price,
            chg_pct: Number(chgPct.toFixed(2)),
            amount_yi: amountYi,
            quote_time: quoteTime,
          };
        }
      }
    } catch {
      // Graceful degradation
    }
  }
  return out;
}

async function runWithConcurrency<T, R>(
  items: T[],
  limit: number,
  worker: (item: T) => Promise<R>,
): Promise<R[]> {
  const results = new Array<R>(items.length);
  let cursor = 0;
  const runners = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (cursor < items.length) {
      const idx = cursor++;
      results[idx] = await worker(items[idx]);
    }
  });
  await Promise.all(runners);
  return results;
}

function minuteDiff(a: string | null, b: string | null): number {
  if (!a || !b) return 0;
  const ia = MINUTE_INDEX.get(a);
  const ib = MINUTE_INDEX.get(b);
  if (ia === undefined || ib === undefined) return 0;
  return ia - ib;
}

/**
 * Pure portfolio intraday synthesizer (exported for unit tests!).
 * Handles:
 * 1. Normal day (`prev_close_holdings`)
 * 2. Rebalance day intraday preview (`preview_adjusted` + `pct_pre_rebalance`)
 * 3. Post-16:45 settled rebalance day (`reconstructed_from_trades`)
 */
export function synthesizePortfolioToday(
  portfolio: PaperPortfolioRecord,
  sessionDate: string,
  minuteMap: Map<string, ParsedMinuteSeries>,
  snapshotMap: Record<string, SnapshotQuote>,
  referenceLastMinute: string | null,
): TodayPortfolioSeries {
  const warnings: string[] = [];
  const meta = (portfolio.meta || {}) as Record<string, any>;
  const nextPreview = meta.next_open_preview as
    | {
        next_trade_date?: string;
        orders?: Array<{ side: "buy" | "sell"; code: string; name?: string; shares: number; ref_price?: number }>;
        draft_stage?: string;
      }
    | undefined;
  const healthMeta = meta.health as { weighted_premium_pct?: number } | undefined;

  const baseHoldings = new Map<string, { code: string; name: string; shares: number; last_price: number; avg_cost: number; pnl_pct: number | null }>();
  for (const h of portfolio.holdings || []) {
    if (h.shares > 0) {
      baseHoldings.set(h.code, {
        code: h.code,
        name: h.name || h.code,
        shares: h.shares,
        last_price: h.last_price,
        avg_cost: h.avg_cost,
        pnl_pct: Number.isFinite(h.pnl_pct) ? h.pnl_pct : null,
      });
    }
  }
  const baseCash = Number(portfolio.cash ?? 0);

  // Determine holding basis mode
  const todayTrades: PaperTrade[] = (portfolio.recent_trades || []).filter(
    (t) => t.date === sessionDate && t.shares > 0,
  );
  let mode: "prev_close_holdings" | "preview_adjusted" | "reconstructed_from_trades" = "prev_close_holdings";
  let rebalanceToday = false;
  const rebalanceOrdersToday: Array<{ side: "buy" | "sell"; code: string; name: string; shares: number }> = [];

  // Map of shares held BEFORE 09:30 open (for V_prev) and AFTER 09:30 open (for V(t))
  const prevHoldings = new Map(baseHoldings);
  const activeHoldings = new Map(baseHoldings);
  let cashPrev = baseCash;
  let cashNow = baseCash;

  if (portfolio.last_trade_date === sessionDate && todayTrades.length > 0) {
    // Post-16:45 settlement already reflects EOD holdings -> reconstruct pre-open holdings & cash for V_prev
    mode = "reconstructed_from_trades";
    rebalanceToday = true;
    const preMap = new Map<string, { code: string; name: string; shares: number; last_price: number; avg_cost: number; pnl_pct: number | null }>();
    for (const [k, v] of baseHoldings.entries()) preMap.set(k, { ...v });
    let preCash = baseCash;
    for (const t of todayTrades) {
      rebalanceOrdersToday.push({
        side: t.side,
        code: t.code,
        name: t.name || t.code,
        shares: t.shares,
      });
      const amt = Math.abs(t.amount || t.shares * t.price);
      const fee = Math.abs(t.fee || 0);
      const cur = preMap.get(t.code) ?? {
        code: t.code,
        name: t.name || t.code,
        shares: 0,
        last_price: t.price,
        avg_cost: t.price,
        pnl_pct: null,
      };
      if (t.side === "buy") {
        cur.shares = Math.max(0, cur.shares - t.shares);
        preCash += amt + fee;
      } else {
        cur.shares += t.shares;
        preCash -= Math.max(0, amt - fee);
      }
      if (cur.shares > 0) preMap.set(t.code, cur);
      else preMap.delete(t.code);
    }
    prevHoldings.clear();
    for (const [k, v] of preMap.entries()) prevHoldings.set(k, v);
    cashPrev = Math.max(0, preCash);
  } else if (
    portfolio.last_trade_date !== sessionDate &&
    nextPreview?.next_trade_date === sessionDate &&
    Array.isArray(nextPreview.orders) &&
    nextPreview.orders.length > 0
  ) {
    // Intraday on a scheduled rebalance day -> simulate post-09:30 holdings using preview orders
    mode = "preview_adjusted";
    rebalanceToday = true;
    const postMap = new Map<string, { code: string; name: string; shares: number; last_price: number; avg_cost: number; pnl_pct: number | null }>();
    for (const [k, v] of baseHoldings.entries()) postMap.set(k, { ...v });
    let postCash = baseCash;
    for (const o of nextPreview.orders) {
      if (!o.shares || o.shares <= 0) continue;
      rebalanceOrdersToday.push({
        side: o.side,
        code: o.code,
        name: o.name || o.code,
        shares: o.shares,
      });
      const ms = minuteMap.get(o.code);
      const openPx = ms?.prices?.[0] ?? ms?.prev_close ?? o.ref_price ?? 0;
      const cur = postMap.get(o.code) ?? {
        code: o.code,
        name: o.name || o.code,
        shares: 0,
        last_price: openPx,
        avg_cost: openPx,
        pnl_pct: null,
      };
      if (o.side === "sell") {
        const sold = Math.min(cur.shares, o.shares);
        cur.shares = Math.max(0, cur.shares - sold);
        postCash += sold * openPx;
      } else {
        cur.shares += o.shares;
        postCash = Math.max(0, postCash - o.shares * openPx);
      }
      if (cur.shares > 0) postMap.set(o.code, cur);
      else postMap.delete(o.code);
    }
    activeHoldings.clear();
    for (const [k, v] of postMap.entries()) activeHoldings.set(k, v);
    cashNow = postCash;
  }

  // Helper to resolve prev_close and minute array for a code
  const getQuoteData = (code: string, fallbackLastPrice: number) => {
    const ms = minuteMap.get(code);
    const tc = jqCodeToTc(code) || "";
    const snap = snapshotMap[tc];
    const prevClose =
      ms?.prev_close && ms.prev_close > 0
        ? ms.prev_close
        : snap?.prev_close && snap.prev_close > 0
          ? snap.prev_close
          : fallbackLastPrice > 0
            ? fallbackLastPrice
            : 1;
    const prices = ms?.prices ?? null;
    const lastPx =
      ms?.last_price && ms.last_price > 0
        ? ms.last_price
        : snap?.price && snap.price > 0
          ? snap.price
          : prevClose;
    return { ms, snap, prevClose, prices, lastPx };
  };

  // Compute V_prev from prevHoldings
  let prevValue = cashPrev;
  for (const h of prevHoldings.values()) {
    const { prevClose } = getQuoteData(h.code, h.last_price);
    prevValue += h.shares * prevClose;
  }
  if (prevValue <= 0) prevValue = Number(portfolio.total_value || portfolio.initial_cash || 100000);

  // Determine maximum available minute index across active holdings & reference
  let maxMinuteIdx = -1;
  if (referenceLastMinute) {
    const ri = MINUTE_INDEX.get(referenceLastMinute);
    if (ri !== undefined) maxMinuteIdx = ri;
  }
  for (const h of activeHoldings.values()) {
    const ms = minuteMap.get(h.code);
    if (ms?.last_minute) {
      const hi = MINUTE_INDEX.get(ms.last_minute);
      if (hi !== undefined && hi > maxMinuteIdx) maxMinuteIdx = hi;
    }
  }

  const evalCurve = (holdingsMap: Map<string, { code: string; name: string; shares: number; last_price: number }>, cashVal: number) => {
    const pctArr: Array<number | null> = new Array(STANDARD_MINUTES.length).fill(null);
    let lastVal = cashVal;
    if (maxMinuteIdx < 0) {
      for (const h of holdingsMap.values()) {
        const { lastPx } = getQuoteData(h.code, h.last_price);
        lastVal += h.shares * lastPx;
      }
      return { pctArr, lastVal };
    }
    for (let t = 0; t <= maxMinuteIdx; t++) {
      let vt = cashVal;
      for (const h of holdingsMap.values()) {
        const { prevClose, prices, lastPx } = getQuoteData(h.code, h.last_price);
        let px = prevClose;
        if (prices) {
          if (prices[t] !== null) px = prices[t]!;
          else {
            // Find latest available point <= t
            for (let k = t - 1; k >= 0; k--) {
              if (prices[k] !== null) {
                px = prices[k]!;
                break;
              }
            }
          }
        } else {
          px = lastPx;
        }
        vt += h.shares * px;
      }
      pctArr[t] = Number((((vt - prevValue) / prevValue) * 100).toFixed(3));
      if (t === maxMinuteIdx) lastVal = vt;
    }
    return { pctArr, lastVal };
  };

  const mainEval = evalCurve(activeHoldings, cashNow);
  const pct = mainEval.pctArr;
  const lastValue = mainEval.lastVal;
  const intradayPnl = lastValue - prevValue;
  const lastPct = prevValue > 0 ? Number(((intradayPnl / prevValue) * 100).toFixed(2)) : 0;

  let pctPreRebalance: Array<number | null> | undefined;
  if (mode === "preview_adjusted") {
    pctPreRebalance = evalCurve(prevHoldings, cashPrev).pctArr;
  }

  // Track intraday high / low
  let highPct: number | null = null;
  let highMinute: string | null = null;
  let lowPct: number | null = null;
  let lowMinute: string | null = null;
  for (let i = 0; i < pct.length; i++) {
    const v = pct[i];
    if (v === null) continue;
    if (highPct === null || v > highPct) {
      highPct = v;
      highMinute = STANDARD_MINUTES[i];
    }
    if (lowPct === null || v < lowPct) {
      lowPct = v;
      lowMinute = STANDARD_MINUTES[i];
    }
  }

  // Per-holding breakdown & bucket attribution
  const holdingsOut: TodayHoldingItem[] = [];
  const bucketAcc = new Map<string, { weight_pct: number; contrib_pp: number; contrib_yuan: number }>();
  let coveredWeight = cashNow;
  let missingCount = 0;
  let haltedCount = 0;

  for (const h of activeHoldings.values()) {
    const { ms, snap, prevClose, prices, lastPx } = getQuoteData(h.code, h.last_price);
    const mv = h.shares * lastPx;
    const wtPct = lastValue > 0 ? (mv / lastValue) * 100 : 0;
    const chgPct = prevClose > 0 ? ((lastPx - prevClose) / prevClose) * 100 : 0;
    const contribYuan = h.shares * (lastPx - prevClose);
    const contribPp = prevValue > 0 ? (contribYuan / prevValue) * 100 : 0;

    let status: HoldingIntradayStatus = "normal";
    if (!ms && !snap) {
      status = "missing";
      missingCount++;
    } else if (ms?.halted_or_no_trade) {
      status = "halted_or_no_trade";
      haltedCount++;
      coveredWeight += mv;
    } else if (ms && referenceLastMinute && minuteDiff(referenceLastMinute, ms.last_minute) >= 3) {
      status = "stale";
      coveredWeight += mv;
    } else {
      coveredWeight += mv;
    }

    const { bucket, isQdii } = classifyAssetBucket(h.code, h.name || snap?.name || "");
    const bCur = bucketAcc.get(bucket) ?? { weight_pct: 0, contrib_pp: 0, contrib_yuan: 0 };
    bCur.weight_pct += wtPct;
    bCur.contrib_pp += contribPp;
    bCur.contrib_yuan += contribYuan;
    bucketAcc.set(bucket, bCur);

    const hPctArr = prices
      ? prices.map((p) => (p !== null && prevClose > 0 ? Number((((p - prevClose) / prevClose) * 100).toFixed(2)) : null))
      : [];

    holdingsOut.push({
      code: h.code,
      name: h.name || snap?.name || h.code,
      bucket,
      is_qdii: isQdii,
      shares_sod: h.shares,
      prev_close: Number(prevClose.toFixed(4)),
      last: Number(lastPx.toFixed(4)),
      chg_pct: Number(chgPct.toFixed(2)),
      weight_pct: Number(wtPct.toFixed(2)),
      contrib_pp: Number(contribPp.toFixed(3)),
      contrib_yuan: Number(contribYuan.toFixed(2)),
      pnl_pct: h.pnl_pct,
      status,
      last_minute: ms?.last_minute ?? null,
      spark: buildSparkline(hPctArr, 32),
    });
  }

  // Add cash to bucket summary
  if (cashNow > 0 && lastValue > 0) {
    const bCur = bucketAcc.get("债券/现金") ?? { weight_pct: 0, contrib_pp: 0, contrib_yuan: 0 };
    bCur.weight_pct += (cashNow / lastValue) * 100;
    bucketAcc.set("债券/现金", bCur);
  }

  holdingsOut.sort((a, b) => Math.abs(b.contrib_pp) - Math.abs(a.contrib_pp));

  const bucketContribs: TodayBucketContrib[] = Array.from(bucketAcc.entries())
    .map(([bucket, v]) => ({
      bucket,
      weight_pct: Number(v.weight_pct.toFixed(1)),
      contrib_pp: Number(v.contrib_pp.toFixed(3)),
      contrib_yuan: Number(v.contrib_yuan.toFixed(2)),
    }))
    .sort((a, b) => Math.abs(b.contrib_pp) - Math.abs(a.contrib_pp));

  const coveragePct = lastValue > 0 ? Math.min(100, Number(((coveredWeight / lastValue) * 100).toFixed(1))) : 100;
  if (missingCount > 0) warnings.push(`${missingCount} 只持仓行情缺失，按昨收保守估算`);
  if (haltedCount > 0) warnings.push(`${haltedCount} 只持仓当前停牌/无成交（按昨收计价）`);

  let eodReconcileDiffPp: number | null = null;
  const settledDaily = portfolio.last_trade_date === sessionDate ? portfolio.daily_return_pct : null;
  if (settledDaily !== null && Number.isFinite(settledDaily)) {
    eodReconcileDiffPp = Number((lastPct - settledDaily).toFixed(2));
    if (Math.abs(eodReconcileDiffPp) > 0.15) {
      warnings.push(
        `分时收盘估算(${lastPct >= 0 ? "+" : ""}${lastPct.toFixed(2)}%)与收盘结算(${settledDaily >= 0 ? "+" : ""}${settledDaily.toFixed(2)}%)相差 ${eodReconcileDiffPp >= 0 ? "+" : ""}${eodReconcileDiffPp.toFixed(2)}pp`,
      );
    }
  }

  return {
    portfolio_id: portfolio.portfolio_id,
    name: portfolio.name,
    strategy: portfolio.strategy,
    strategy_version: portfolio.strategy_version,
    benchmark: portfolio.benchmark || "000300.XSHG",
    basis: {
      holdings_as_of: portfolio.last_trade_date,
      mode,
      rebalance_today: rebalanceToday,
      cash_prev: Number(cashPrev.toFixed(2)),
      cash_now: Number(cashNow.toFixed(2)),
      prev_value: Number(prevValue.toFixed(2)),
      settled_daily_return_pct: settledDaily,
      eod_reconcile_diff_pp: eodReconcileDiffPp,
      weighted_premium_pct:
        typeof healthMeta?.weighted_premium_pct === "number" ? healthMeta.weighted_premium_pct : null,
      next_preview_order_count: Array.isArray(nextPreview?.orders) ? nextPreview!.orders!.length : 0,
      next_preview_date: nextPreview?.next_trade_date ?? null,
      next_preview_stage: nextPreview?.draft_stage ?? null,
    },
    pct,
    pct_pre_rebalance: pctPreRebalance,
    last_pct: lastPct,
    last_value: Number(lastValue.toFixed(2)),
    intraday_pnl: Number(intradayPnl.toFixed(2)),
    high_pct: highPct !== null ? Number(highPct.toFixed(2)) : null,
    high_minute: highMinute,
    low_pct: lowPct !== null ? Number(lowPct.toFixed(2)) : null,
    low_minute: lowMinute,
    coverage_pct: coveragePct,
    holdings: holdingsOut,
    bucket_contribs: bucketContribs,
    rebalance_orders_today: rebalanceOrdersToday,
    warnings,
  };
}

export async function buildTodayMarketResponse(
  db: D1Database,
  opts: {
    portfolioIds?: string[];
    extraCodes?: string[];
    date?: string;
  } = {},
): Promise<TodayMarketResponse> {
  const serverTime = now();
  const bjt = getBeijingTimeParts();
  const notes: string[] = [];
  const errors: string[] = [];

  // 1. Load active paper portfolios from D1
  let rows: Row[] = [];
  if (opts.portfolioIds && opts.portfolioIds.length > 0) {
    const placeholders = opts.portfolioIds.map(() => "?").join(",");
    const res = await db
      .prepare(`SELECT * FROM paper_portfolios WHERE portfolio_id IN (${placeholders}) ORDER BY created_at ASC`)
      .bind(...opts.portfolioIds)
      .all<Row>();
    rows = res.results;
  } else {
    const res = await db
      .prepare("SELECT * FROM paper_portfolios WHERE enabled=1 AND status='active' ORDER BY created_at ASC")
      .all<Row>();
    rows = res.results;
    if (rows.length === 0) {
      const allRes = await db
        .prepare("SELECT * FROM paper_portfolios ORDER BY updated_at DESC LIMIT 4")
        .all<Row>();
      rows = allRes.results;
    }
  }
  const portfolios = rows
    .map((r) => paperRecord(r, false))
    .filter((p): p is PaperPortfolioRecord => Boolean(p));

  // 2. Collect unique symbols to fetch minute lines for:
  //    - Core indices & macro anchors (11)
  //    - Active portfolio holdings & today preview orders (~10-14, mostly overlapping with macro anchors!)
  //    - Optional local real-account extra codes (capped at 12)
  const minuteTargets = new Map<string, { code: string; tc: string; fallbackPrice: number | null }>();
  for (const idx of TODAY_INDEX_CATALOG) {
    minuteTargets.set(idx.code, { code: idx.code, tc: idx.tc, fallbackPrice: null });
  }
  const heldByMap = new Map<string, Set<string>>();
  for (const p of portfolios) {
    for (const h of p.holdings || []) {
      if (h.shares <= 0) continue;
      const tc = jqCodeToTc(h.code);
      if (tc && !minuteTargets.has(h.code)) {
        minuteTargets.set(h.code, { code: h.code, tc, fallbackPrice: h.last_price || null });
      }
      if (!heldByMap.has(h.code)) heldByMap.set(h.code, new Set());
      heldByMap.get(h.code)!.add(p.name);
    }
    const preview = (p.meta as any)?.next_open_preview;
    if (Array.isArray(preview?.orders)) {
      for (const o of preview.orders) {
        if (!o?.code) continue;
        const tc = jqCodeToTc(String(o.code));
        if (tc && !minuteTargets.has(o.code)) {
          minuteTargets.set(o.code, { code: o.code, tc, fallbackPrice: Number(o.ref_price) || null });
        }
      }
    }
  }
  const extraCodeSet = new Set<string>();
  for (const rawCode of (opts.extraCodes || []).slice(0, 12)) {
    const code = rawCode.trim().toUpperCase();
    const tc = jqCodeToTc(code);
    if (!tc) continue;
    extraCodeSet.add(code);
    if (!minuteTargets.has(code)) {
      minuteTargets.set(code, { code, tc, fallbackPrice: null });
    }
  }

  // 3. Batch snapshot quotes for ALL symbols + 10 sector pulse ETFs in ONE single HTTP call
  const allSnapTc = new Set<string>();
  for (const t of minuteTargets.values()) allSnapTc.add(t.tc);
  for (const s of SECTOR_PULSE_CATALOG) allSnapTc.add(s.tc);
  const snapshots = await fetchBatchTencentSnapshots(Array.from(allSnapTc));

  // 4. Fetch minute series with bounded concurrency (6) & phase-aware TTL
  const roughPhase = detectMarketPhase(bjt, null);
  const ttlSeconds = roughPhase === "trading" ? 20 : roughPhase === "auction" ? 15 : 600;
  const targetList = Array.from(minuteTargets.values());

  const minuteResults = await runWithConcurrency(targetList, 6, async (t) => {
    const snap = snapshots[t.tc];
    const parsed = await fetchMinuteCached(
      t.tc,
      t.code,
      ttlSeconds,
      snap?.prev_close ?? t.fallbackPrice,
      opts.date,
    );
    return { code: t.code, parsed };
  });

  const minuteMap = new Map<string, ParsedMinuteSeries>();
  let tencentHits = 0;
  let sinaHits = 0;
  for (const r of minuteResults) {
    if (r.parsed) {
      minuteMap.set(r.code, r.parsed);
      if (r.parsed.source === "tencent") tencentHits++;
      else if (r.parsed.source === "sina") sinaHits++;
    } else {
      errors.push(`missing:${r.code}`);
    }
  }

  // 5. Determine authoritative sessionDate & referenceLastMinute from equity indices
  let sessionDate = "";
  let referenceLastMinute: string | null = null;
  for (const idx of TODAY_INDEX_CATALOG.filter((x) => x.group === "equity")) {
    const ms = minuteMap.get(idx.code);
    if (ms?.date && ms.date > sessionDate) sessionDate = ms.date;
    if (ms?.last_minute && (!referenceLastMinute || ms.last_minute > referenceLastMinute)) {
      referenceLastMinute = ms.last_minute;
    }
  }
  if (!sessionDate) {
    for (const ms of minuteMap.values()) {
      if (ms.date > sessionDate) sessionDate = ms.date;
    }
  }
  if (!sessionDate) sessionDate = bjt.date;

  const phase = opts.date && opts.date < bjt.date ? "closed" : detectMarketPhase(bjt, sessionDate);

  // 6. Build index & macro anchor series
  const indicesOut: TodayIndexPoint[] = TODAY_INDEX_CATALOG.map((item) => {
    const ms = minuteMap.get(item.code);
    const snap = snapshots[item.tc];
    const prevClose = ms?.prev_close ?? snap?.prev_close ?? 0;
    const last = ms?.last_price ?? snap?.price ?? prevClose;
    const chgPct =
      prevClose > 0 && last > 0
        ? Number((((last - prevClose) / prevClose) * 100).toFixed(2))
        : snap?.chg_pct ?? 0;
    const pct = ms
      ? ms.prices.map((p) =>
          p !== null && prevClose > 0 ? Number((((p - prevClose) / prevClose) * 100).toFixed(3)) : null,
        )
      : new Array<number | null>(STANDARD_MINUTES.length).fill(null);
    return {
      key: item.key,
      code: item.code,
      name: item.name,
      group: item.group,
      default_visible: Boolean(item.default_visible),
      prev_close: Number(prevClose.toFixed(4)),
      last: Number(last.toFixed(4)),
      chg_pct: chgPct,
      amount_yi: snap?.amount_yi ?? null,
      last_minute: ms?.last_minute ?? null,
      pct,
      spark: buildSparkline(pct, 32),
    };
  });

  // 7. Build 10-sector theme pulse (zero extra minute fetches; purely from batch snapshot)
  const sectorsOut: SectorPulseItem[] = SECTOR_PULSE_CATALOG.map((s) => {
    const snap = snapshots[s.tc];
    const heldBy = Array.from(heldByMap.get(s.code) ?? []);
    return {
      code: s.code,
      name: s.name,
      price: snap?.price ?? 0,
      prev_close: snap?.prev_close ?? 0,
      chg_pct: snap?.chg_pct ?? 0,
      amount_yi: snap?.amount_yi ?? 0,
      held_by: heldBy,
    };
  }).sort((a, b) => b.chg_pct - a.chg_pct);

  // 8. Synthesize each active portfolio's 242-min curve & attribution
  const portfoliosOut = portfolios.map((p) =>
    synthesizePortfolioToday(p, sessionDate, minuteMap, snapshots, referenceLastMinute),
  );

  // 9. Build extra_series for local RealAccountReconciler synthesis (also include any portfolio holdings so local real account can synthesize any held ETF cleanly)
  const extraSeriesOut: TodayMarketResponse["extra_series"] = {};
  const allClientCodes = new Set<string>(extraCodeSet);
  for (const p of portfolios) {
    for (const h of p.holdings || []) {
      if (h.shares > 0) allClientCodes.add(h.code);
    }
  }
  for (const code of allClientCodes) {
    const ms = minuteMap.get(code);
    const tc = jqCodeToTc(code) || "";
    const snap = snapshots[tc];
    const prevClose = ms?.prev_close ?? snap?.prev_close ?? 0;
    const last = ms?.last_price ?? snap?.price ?? prevClose;
    if (prevClose <= 0) continue;
    const pct = ms
      ? ms.prices.map((p) => (p !== null ? Number((((p - prevClose) / prevClose) * 100).toFixed(3)) : null))
      : new Array<number | null>(STANDARD_MINUTES.length).fill(null);
    extraSeriesOut[code] = {
      code,
      name: snap?.name || code,
      prev_close: Number(prevClose.toFixed(4)),
      last: Number(last.toFixed(4)),
      chg_pct: Number((((last - prevClose) / prevClose) * 100).toFixed(2)),
      pct,
    };
  }

  const primarySource: "tencent" | "sina" | "mixed" =
    tencentHits > 0 && sinaHits > 0 ? "mixed" : sinaHits > 0 ? "sina" : "tencent";
  const degraded = minuteMap.size === 0 || errors.length > Math.max(3, Math.floor(targetList.length * 0.3));
  if (phase === "non_trading_day") {
    notes.push(`当前为休市日，展示最近交易日 ${sessionDate} 完整 242 分钟分时复盘`);
  } else if (phase === "pre_open" || phase === "auction") {
    notes.push(`今日尚未开盘，暂展示上一交易日 ${sessionDate} 完整分时复盘`);
  }

  return {
    server_time: serverTime,
    bjt_time: `${bjt.date} ${bjt.hms}`,
    session_date: sessionDate,
    phase,
    source: {
      primary: primarySource,
      degraded,
      errors: errors.slice(0, 12),
    },
    minutes: STANDARD_MINUTES,
    indices: indicesOut,
    sectors: sectorsOut,
    portfolios: portfoliosOut,
    extra_series: extraSeriesOut,
    stale: minuteMap.size === 0,
    notes,
  };
}
