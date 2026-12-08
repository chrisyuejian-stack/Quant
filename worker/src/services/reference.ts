import { fail } from "../validation";

export type ReferenceGroup = "CN" | "GLOBAL";

export interface ReferenceIndexMeta {
  code: string;
  name: string;
  ticker: string;
  group: ReferenceGroup;
}

interface ReferenceIndexConfig extends ReferenceIndexMeta {
  provider: "tencent" | "yahoo";
  symbol: string;
  fallbackYahoo?: string;
  fallbackTencent?: string;
}

export interface ReferenceSeriesResponse extends ReferenceIndexMeta {
  points: [string, number][];
}

const CONFIGS: ReferenceIndexConfig[] = [
  // 国内核心指数 (A-Share, Tencent primary + Yahoo ETF/Index adjclose fallback)
  { code: "CSI300", name: "沪深300", ticker: "000300.SH", group: "CN", provider: "tencent", symbol: "sh000300", fallbackYahoo: "510300.SS" },
  { code: "CSI500", name: "中证500", ticker: "000905.SH", group: "CN", provider: "tencent", symbol: "sh000905", fallbackYahoo: "510500.SS" },
  { code: "CSI1000", name: "中证1000", ticker: "000852.SH", group: "CN", provider: "tencent", symbol: "sh000852", fallbackYahoo: "512100.SS" },
  { code: "SSE50", name: "上证50", ticker: "000016.SH", group: "CN", provider: "tencent", symbol: "sh000016", fallbackYahoo: "510050.SS" },
  { code: "SSEC", name: "上证综指", ticker: "000001.SH", group: "CN", provider: "tencent", symbol: "sh000001", fallbackYahoo: "000001.SS" },
  { code: "CHINEXT", name: "创业板指", ticker: "399006.SZ", group: "CN", provider: "tencent", symbol: "sz399006", fallbackYahoo: "159915.SZ" },
  { code: "STAR50", name: "科创50", ticker: "000688.SH", group: "CN", provider: "tencent", symbol: "sh000688", fallbackYahoo: "588000.SS" },
  // 国际与港股核心指数 (Global & HK)
  { code: "SPX", name: "标普500", ticker: "S&P 500", group: "GLOBAL", provider: "yahoo", symbol: "^GSPC" },
  { code: "NDX", name: "纳斯达克100", ticker: "NASDAQ 100", group: "GLOBAL", provider: "yahoo", symbol: "^NDX" },
  { code: "IXIC", name: "纳斯达克综指", ticker: "NASDAQ Comp", group: "GLOBAL", provider: "yahoo", symbol: "^IXIC" },
  { code: "DJI", name: "道琼斯工业", ticker: "Dow Jones", group: "GLOBAL", provider: "yahoo", symbol: "^DJI" },
  { code: "HSI", name: "恒生指数", ticker: "Hang Seng", group: "GLOBAL", provider: "yahoo", symbol: "^HSI", fallbackTencent: "hkHSI" },
  { code: "N225", name: "日经225", ticker: "Nikkei 225", group: "GLOBAL", provider: "yahoo", symbol: "^N225" },
  { code: "STOXX50E", name: "欧洲斯托克50", ticker: "Euro Stoxx 50", group: "GLOBAL", provider: "yahoo", symbol: "^STOXX50E" },
];

const BY_CODE = new Map(CONFIGS.map((c) => [c.code, c]));

export const REFERENCE_CATALOG: ReferenceIndexMeta[] = CONFIGS.map(({ code, name, ticker, group }) => ({
  code,
  name,
  ticker,
  group,
}));

const memCache = new Map<string, { expires: number; data: ReferenceSeriesResponse }>();
const CACHE_TTL_MS = 3600_000;

export function resetReferenceCache() {
  memCache.clear();
}

function normalizePoints(raw: [string, number][]): [string, number][] {
  const byDate = new Map<string, number>();
  for (const [d, v] of raw) {
    if (/^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(v) && v > 0) {
      byDate.set(d, Number(v.toFixed(4)));
    }
  }
  return Array.from(byDate.entries()).sort((a, b) => a[0].localeCompare(b[0]));
}

async function fetchTencentWindow(symbol: string, start: string, end: string): Promise<[string, number][]> {
  const isHk = symbol.startsWith("hk");
  // 注意：腾讯日线接口单次最大条数上限为 2000（传 >2000 会返回 msg="param error"）
  const endpoint = isHk
    ? `https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get?param=${symbol},day,${start},${end},1800,qfq`
    : `https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param=${symbol},day,${start},${end},1800`;
  const resp = await fetch(endpoint, {
    headers: { "User-Agent": "Mozilla/5.0 QuantLab/1.0" },
    cf: { cacheTtl: 3600 },
  } as RequestInit);
  if (!resp.ok) {
    throw new Error(`Tencent kline HTTP ${resp.status}`);
  }
  const payload = (await resp.json()) as {
    data?: Record<string, { day?: unknown[][]; qfqday?: unknown[][] }>;
  };
  const node = payload?.data?.[symbol];
  const rows = node?.day ?? node?.qfqday ?? [];
  const out: [string, number][] = [];
  for (const row of rows) {
    if (Array.isArray(row) && row.length >= 3) {
      const d = String(row[0]).slice(0, 10);
      const close = Number(row[2]);
      if (Number.isFinite(close) && close > 0) {
        out.push([d, close]);
      }
    }
  }
  return out;
}

async function fetchTencentDaily(symbol: string): Promise<[string, number][]> {
  // 分两段并行拉取（2014~2019 + 2020~2030，每段约 1500 条 < 2000 上限），覆盖 10~12 年长回测起点；
  // 较晚发布的指数（如 2020 年才有的科创 50）前段允许为空，自动无缝衔接。
  const [early, recent] = await Promise.all([
    fetchTencentWindow(symbol, "2014-01-01", "2019-12-31").catch(() => [] as [string, number][]),
    fetchTencentWindow(symbol, "2020-01-01", "2030-12-31"),
  ]);
  const clean = normalizePoints([...early, ...recent]);
  if (clean.length < 5) {
    throw new Error(`Insufficient Tencent kline bars (${clean.length}) for ${symbol}`);
  }
  return clean;
}

async function fetchYahooDaily(symbol: string): Promise<[string, number][]> {
  let lastErr: unknown = null;
  for (const host of ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]) {
    try {
      const url = `https://${host}/v8/finance/chart/${encodeURIComponent(symbol)}?interval=1d&range=15y`;
      const resp = await fetch(url, {
        headers: { "User-Agent": "Mozilla/5.0 QuantLab/1.0" },
        cf: { cacheTtl: 3600 },
      } as RequestInit);
      if (!resp.ok) {
        throw new Error(`Yahoo HTTP ${resp.status}`);
      }
      const payload = (await resp.json()) as {
        chart?: {
          result?: Array<{
            meta?: { gmtoffset?: number };
            timestamp?: number[];
            indicators?: {
              quote?: Array<{ close?: Array<number | null> }>;
              adjclose?: Array<{ adjclose?: Array<number | null> }>;
            };
          }>;
        };
      };
      const result = payload?.chart?.result?.[0];
      const ts = result?.timestamp ?? [];
      const adjCloses = result?.indicators?.adjclose?.[0]?.adjclose;
      const rawCloses = result?.indicators?.quote?.[0]?.close ?? [];
      const closes = adjCloses && adjCloses.length === ts.length ? adjCloses : rawCloses;
      const gmtOffset = Number(result?.meta?.gmtoffset ?? 0);
      const out: [string, number][] = [];
      for (let i = 0; i < ts.length; i++) {
        const t = ts[i];
        const c = closes[i];
        if (typeof t === "number" && typeof c === "number" && Number.isFinite(c) && c > 0) {
          const localDate = new Date((t + gmtOffset) * 1000).toISOString().slice(0, 10);
          out.push([localDate, c]);
        }
      }
      const clean = normalizePoints(out);
      if (clean.length < 5) {
        throw new Error(`Insufficient Yahoo chart bars (${clean.length}) for ${symbol}`);
      }
      return clean;
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr instanceof Error ? lastErr : new Error("Yahoo upstream failed");
}

export async function getReferenceSeries(rawCode: string): Promise<ReferenceSeriesResponse> {
  const code = rawCode.trim().toUpperCase();
  const cfg = BY_CODE.get(code);
  if (!cfg) {
    fail(400, "INVALID_REFERENCE", `Unsupported reference index code: ${rawCode}`);
  }
  const nowMs = Date.now();
  const hit = memCache.get(code);
  if (hit && hit.expires > nowMs) {
    return hit.data;
  }

  let points: [string, number][] | null = null;
  let primaryErr: unknown = null;

  try {
    points =
      cfg.provider === "tencent"
        ? await fetchTencentDaily(cfg.symbol)
        : await fetchYahooDaily(cfg.symbol);
  } catch (err) {
    primaryErr = err;
  }

  if (!points && cfg.fallbackYahoo) {
    try {
      points = await fetchYahooDaily(cfg.fallbackYahoo);
    } catch {
      // keep primaryErr
    }
  }
  if (!points && cfg.fallbackTencent) {
    try {
      points = await fetchTencentDaily(cfg.fallbackTencent);
    } catch {
      // keep primaryErr
    }
  }

  if (!points) {
    fail(
      502,
      "REFERENCE_UPSTREAM_FAILED",
      `Failed to load reference index ${cfg.code}: ${primaryErr instanceof Error ? primaryErr.message : "upstream error"}`,
    );
  }

  const data: ReferenceSeriesResponse = {
    code: cfg.code,
    name: cfg.name,
    ticker: cfg.ticker,
    group: cfg.group,
    points,
  };
  memCache.set(code, { expires: nowMs + CACHE_TTL_MS, data });
  return data;
}
