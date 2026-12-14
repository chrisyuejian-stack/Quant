import { describe, expect, it } from "vitest";
import {
  STANDARD_MINUTES,
  detectMarketPhase,
  parseSinaMinuteJson,
  parseTencentDayQuery,
  synthesizePortfolioToday,
  type ParsedMinuteSeries,
} from "../src/services/marketToday";
import type { PaperPortfolioRecord } from "../src/services/paper";

describe("marketToday minute grid & parsing", () => {
  it("builds standard 242-minute A-share grid (09:30..11:30 + 13:00..15:00)", () => {
    expect(STANDARD_MINUTES.length).toBe(242);
    expect(STANDARD_MINUTES[0]).toBe("0930");
    expect(STANDARD_MINUTES[120]).toBe("1130");
    expect(STANDARD_MINUTES[121]).toBe("1300");
    expect(STANDARD_MINUTES[241]).toBe("1500");
  });

  it("truncates ETF post-close 15:05..15:30 fixed-price bars (267 -> 242)", () => {
    const rawLines: string[] = [];
    for (const m of STANDARD_MINUTES) {
      rawLines.push(`${m} 1.020 1000 102000`);
    }
    // Append post-close 15:05..15:30 bars with distorted price 1.099
    for (let mm = 5; mm <= 30; mm++) {
      rawLines.push(`15${String(mm).padStart(2, "0")} 1.099 1200 130000`);
    }
    const payload = {
      data: {
        sh510300: {
          data: [{ date: "20261214", prec: "1.000", data: rawLines }],
        },
      },
    };
    const parsed = parseTencentDayQuery(payload, "sh510300", "510300.XSHG");
    expect(parsed).not.toBeNull();
    expect(parsed!.prices.length).toBe(242);
    expect(parsed!.last_minute).toBe("1500");
    expect(parsed!.last_price).toBeCloseTo(1.02, 4);
    expect(parsed!.halted_or_no_trade).toBe(false);
  });

  it("handles QDII morning halt (09:30..10:30 vol=0, price=prev_close) without open backfill", () => {
    const lines: string[] = [];
    // 09:30..10:30 halted at prev_close 2.055 with 0 volume
    for (let i = 0; i <= 60; i++) {
      lines.push(`${STANDARD_MINUTES[i]} 2.055 0 0`);
    }
    // 10:31 resumes at 2.081 with real volume
    lines.push("1031 2.081 5000 1040500");
    const payload = {
      data: {
        sh513100: {
          data: [{ date: "20261214", prec: "2.055", data: lines }],
        },
      },
    };
    const parsed = parseTencentDayQuery(payload, "sh513100", "513100.XSHG");
    expect(parsed).not.toBeNull();
    expect(parsed!.prices[0]).toBeCloseTo(2.055, 4);
    expect(parsed!.prices[60]).toBeCloseTo(2.055, 4);
    expect(parsed!.prices[61]).toBeCloseTo(2.081, 4);
    expect(parsed!.prices[62]).toBeNull(); // Never future-fills
    expect(parsed!.halted_or_no_trade).toBe(false);
  });

  it("marks full-day zero-volume flat ETF as halted_or_no_trade", () => {
    const payload = {
      data: {
        sh513100: {
          data: [
            {
              date: "20261214",
              prec: "2.055",
              data: ["0930 2.055 0 0", "0931 2.055 0 0", "0932 2.055 0 0"],
            },
          ],
        },
      },
    };
    const parsed = parseTencentDayQuery(payload, "sh513100", "513100.XSHG");
    expect(parsed?.halted_or_no_trade).toBe(true);
  });

  it("parses Sina 1-min K-line fallback accurately", () => {
    const sinaPayload = [
      { day: "2026-12-11 15:00:00", open: "3.99", high: "4.01", low: "3.98", close: "4.00", volume: "1000" },
      { day: "2026-12-14 09:30:00", open: "4.02", high: "4.04", low: "4.01", close: "4.04", volume: "500" },
      { day: "2026-12-14 09:31:00", open: "4.04", high: "4.06", low: "4.03", close: "4.08", volume: "600" },
    ];
    const parsed = parseSinaMinuteJson(sinaPayload, "sh510300", "510300.XSHG", null);
    expect(parsed).not.toBeNull();
    expect(parsed!.source).toBe("sina");
    expect(parsed!.date).toBe("2026-12-14");
    expect(parsed!.prev_close).toBeCloseTo(4.0, 4);
    expect(parsed!.prices[0]).toBeCloseTo(4.04, 4);
    expect(parsed!.prices[1]).toBeCloseTo(4.08, 4);
    expect(parsed!.prices[2]).toBeNull();
  });
});

describe("marketToday Beijing timezone phase detection", () => {
  it("detects trading, lunch, closed, pre_open, auction, and statutory holiday", () => {
    expect(detectMarketPhase({ date: "2026-12-14", hhmm: "0850", weekday: 1 }, "2026-12-11")).toBe("pre_open");
    expect(detectMarketPhase({ date: "2026-12-14", hhmm: "0920", weekday: 1 }, "2026-12-11")).toBe("auction");
    expect(detectMarketPhase({ date: "2026-12-14", hhmm: "1015", weekday: 1 }, "2026-12-14")).toBe("trading");
    expect(detectMarketPhase({ date: "2026-12-14", hhmm: "1210", weekday: 1 }, "2026-12-14")).toBe("lunch");
    expect(detectMarketPhase({ date: "2026-12-14", hhmm: "1530", weekday: 1 }, "2026-12-14")).toBe("closed");
    // Statutory holiday: Monday 10:15 CST but upstream latest session is Friday 12-11
    expect(detectMarketPhase({ date: "2026-12-14", hhmm: "1015", weekday: 1 }, "2026-12-11")).toBe("non_trading_day");
    // Weekend
    expect(detectMarketPhase({ date: "2026-12-13", hhmm: "1015", weekday: 0 }, "2026-12-11")).toBe("non_trading_day");
  });
});

describe("marketToday portfolio synthesis & rebalance reconstruction", () => {
  function makeSeries(code: string, prec: number, p0: number, p1: number): ParsedMinuteSeries {
    const prices: Array<number | null> = new Array(STANDARD_MINUTES.length).fill(null);
    prices[0] = p0;
    prices[1] = p1;
    return {
      code,
      tc: "sh" + code.slice(0, 6),
      date: "2026-12-14",
      prev_close: prec,
      prices,
      last_price: p1,
      last_minute: "0931",
      cum_vol: 1000,
      halted_or_no_trade: false,
      source: "tencent",
    };
  }

  const basePortfolio: PaperPortfolioRecord = {
    portfolio_id: "paper_test",
    name: "Test Agg",
    strategy: "trileg",
    strategy_version: "v1.2.1",
    benchmark: "000300.XSHG",
    start_date: "2026-01-05",
    initial_cash: 100000,
    params: {},
    enabled: true,
    status: "active",
    last_trade_date: "2026-12-11",
    total_value: 100000,
    cash: 20000,
    total_return_pct: 0,
    benchmark_return_pct: 0,
    excess_return_pct: 0,
    daily_return_pct: 0,
    max_drawdown_pct: 0,
    sharpe_rf0: 1,
    sharpe_rf04: 1,
    max_single_wt_pct: 50,
    trade_count: 1,
    holdings: [
      {
        code: "518880.XSHG",
        name: "黄金ETF",
        shares: 10000,
        closeable_shares: 10000,
        avg_cost: 5.0,
        last_price: 5.0,
        market_value: 50000,
        weight_pct: 50,
        pnl: 0,
        pnl_pct: 0,
      },
      {
        code: "510300.XSHG",
        name: "300ETF",
        shares: 7500,
        closeable_shares: 7500,
        avg_cost: 4.0,
        last_price: 4.0,
        market_value: 30000,
        weight_pct: 30,
        pnl: 0,
        pnl_pct: 0,
      },
    ],
    recent_trades: [],
    curve: [],
    meta: {},
    updated_at: "2026-12-11T09:00:00Z",
    created_at: "2026-01-05T09:00:00Z",
  };

  it("synthesizes exact minute return and holding contribution sum identity on normal day", () => {
    const mm = new Map<string, ParsedMinuteSeries>([
      ["518880.XSHG", makeSeries("518880.XSHG", 5.0, 5.05, 5.10)], // +2% on 50k -> +1000 (+1.00pp)
      ["510300.XSHG", makeSeries("510300.XSHG", 4.0, 3.98, 3.96)], // -1% on 30k -> -300 (-0.30pp)
    ]);
    const res = synthesizePortfolioToday(basePortfolio, "2026-12-14", mm, {}, "0931");
    expect(res.basis.mode).toBe("prev_close_holdings");
    expect(res.basis.prev_value).toBeCloseTo(100000, 2);
    expect(res.last_value).toBeCloseTo(100700, 2);
    expect(res.last_pct).toBeCloseTo(0.7, 2);
    expect(res.pct[1]).toBeCloseTo(0.7, 2);
    const contribSum = res.holdings.reduce((acc, h) => acc + h.contrib_pp, 0);
    expect(contribSum).toBeCloseTo(res.last_pct, 2);
  });

  it("supports preview_adjusted rebalance day with dual curve (post & pre rebalance)", () => {
    const previewPortfolio: PaperPortfolioRecord = {
      ...basePortfolio,
      meta: {
        next_open_preview: {
          next_trade_date: "2026-12-14",
          orders: [
            { side: "sell", code: "510300.XSHG", name: "300ETF", shares: 5000, ref_price: 4.0 },
            { side: "buy", code: "518880.XSHG", name: "黄金ETF", shares: 4000, ref_price: 5.0 },
          ],
        },
      },
    };
    const mm = new Map<string, ParsedMinuteSeries>([
      ["518880.XSHG", makeSeries("518880.XSHG", 5.0, 5.0, 5.10)], // +2% after 09:30 open
      ["510300.XSHG", makeSeries("510300.XSHG", 4.0, 4.0, 3.96)], // -1% after 09:30 open
    ]);
    const res = synthesizePortfolioToday(previewPortfolio, "2026-12-14", mm, {}, "0931");
    expect(res.basis.mode).toBe("preview_adjusted");
    expect(res.basis.rebalance_today).toBe(true);
    expect(res.pct_pre_rebalance).toBeDefined();
    // Post-rebalance holds 14,000 gold (+1400) + 2,500 CSI300 (-100) = +1300 -> +1.30%
    expect(res.last_pct).toBeCloseTo(1.3, 2);
    // Pre-rebalance holds 10,000 gold (+1000) + 7,500 CSI300 (-300) = +700 -> +0.70%
    expect(res.pct_pre_rebalance![1]).toBeCloseTo(0.7, 2);
  });

  it("reconstructs pre-open V_prev after 16:45 settlement on a rebalance day", () => {
    const settledPortfolio: PaperPortfolioRecord = {
      ...basePortfolio,
      last_trade_date: "2026-12-14",
      daily_return_pct: 1.3,
      cash: 20000,
      holdings: [
        { ...basePortfolio.holdings[0], shares: 14000 },
        { ...basePortfolio.holdings[1], shares: 2500 },
      ],
      recent_trades: [
        { date: "2026-12-14", code: "510300.XSHG", name: "300ETF", side: "sell", shares: 5000, price: 4.0, amount: 20000, fee: 0 },
        { date: "2026-12-14", code: "518880.XSHG", name: "黄金ETF", side: "buy", shares: 4000, price: 5.0, amount: 20000, fee: 0 },
      ],
    };
    const mm = new Map<string, ParsedMinuteSeries>([
      ["518880.XSHG", makeSeries("518880.XSHG", 5.0, 5.0, 5.10)],
      ["510300.XSHG", makeSeries("510300.XSHG", 4.0, 4.0, 3.96)],
    ]);
    const res = synthesizePortfolioToday(settledPortfolio, "2026-12-14", mm, {}, "0931");
    expect(res.basis.mode).toBe("reconstructed_from_trades");
    expect(res.basis.prev_value).toBeCloseTo(100000, 2);
    expect(res.last_pct).toBeCloseTo(1.3, 2);
    expect(res.basis.eod_reconcile_diff_pp).toBeCloseTo(0, 2);
  });
});
