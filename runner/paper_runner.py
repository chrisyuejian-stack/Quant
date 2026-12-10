# -*- coding: utf-8 -*-
"""
Mac mini 实时影子模拟盘运行器 (Live Shadow Paper-Trading Engine)。

原理：
1. 每日 16:45 `tools/data_sync/sync_daily.py` 完成四门对账更新本地行情后，自动串行触发本脚本；
2. 也可在 Web GUI「模拟盘」页面点击「新建模拟盘」或「立即刷新」，由 `mac_runner.py` 心跳秒级响应；
3. 从 `start_date` 连续回放到本地最新可用交易日（`DataStore.px_days[-1]`），提取真实收盘净值、
   持仓明细（含 28% 单票硬顶监控）、运行参数与最近成交，推送至 Cloudflare D1 供实时看板展示。
"""
import argparse
import ast
import datetime as dt
import json
import math
import os
import re
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from runner.cf_client import CFClient

CASH_EXEMPT_CODES = {'511880.XSHG', '511990.XSHG', '511360.XSHG', '511010.XSHG'}

DEFAULT_PAPER_PORTFOLIOS: List[dict] = [
    {
        'portfolio_id': 'paper_v121_agg_250k',
        'name': 'TriLeg V1.2.1 Agg 激进实盘影子',
        'strategy': 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
        'benchmark': '000300.XSHG',
        'start_date': '2026-01-05',
        'initial_cash': 250000.0,
        'params': {},
    },
    {
        'portfolio_id': 'paper_v121_safe_250k',
        'name': 'TriLeg V1.2.1 Safe 保守实盘影子',
        'strategy': 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py',
        'benchmark': '000300.XSHG',
        'start_date': '2026-01-05',
        'initial_cash': 250000.0,
        'params': {},
    },
]


def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None:
        return default
    try:
        if isinstance(val, str):
            s = val.strip().replace('%', '').replace('股', '').replace(',', '')
            if not s:
                return default
            v = float(s)
        else:
            v = float(val)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def _parse_security_label(raw: Any) -> Tuple[str, str]:
    """Parse '黄金ETF(518880.XSHG)' -> ('518880.XSHG', '黄金ETF')."""
    s = str(raw or '').strip()
    m = re.match(r'^(.*)\((\d{6}\.(?:XSHG|XSHE))\)$', s)
    if m:
        return m.group(2), m.group(1).strip() or m.group(2)
    m2 = re.search(r'(\d{6}\.(?:XSHG|XSHE))', s)
    if m2:
        code = m2.group(1)
        return code, s.replace(f'({code})', '').strip() or code
    return s, s


def extract_strategy_metadata(
    strategy_abs: str,
    params_override: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    """Statically parse strategy version & parameter config without executing untrusted code."""
    version = ''
    defaults: Dict[str, Any] = {}
    extra_meta: Dict[str, Any] = {}

    if os.path.isfile(strategy_abs):
        try:
            with open(strategy_abs, 'r', encoding='utf-8') as f:
                src = f.read()
            tree = ast.parse(src, filename=strategy_abs)
            for node in tree.body:
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    name = node.targets[0].id
                    if name in ('STRATEGY_VERSION', 'VERSION'):
                        try:
                            val = ast.literal_eval(node.value)
                            if isinstance(val, str):
                                version = val
                        except Exception:
                            pass
                    elif name in ('_TIER_CONFIG', 'DEFAULT_PARAMS', 'STRATEGY_PARAMS'):
                        try:
                            val = ast.literal_eval(node.value)
                            if isinstance(val, dict):
                                defaults.update(val)
                        except Exception:
                            pass
                    elif name == '__QUANT_META__':
                        try:
                            val = ast.literal_eval(node.value)
                            if isinstance(val, dict):
                                extra_meta.update(val)
                        except Exception:
                            pass
        except Exception:
            pass

        sidecar = os.path.splitext(strategy_abs)[0] + '.meta.json'
        if os.path.isfile(sidecar):
            try:
                with open(sidecar, 'r', encoding='utf-8') as f:
                    sc = json.load(f)
                if isinstance(sc, dict):
                    extra_meta.setdefault('meta_name', sc.get('name'))
                    extra_meta.setdefault('category', sc.get('category'))
                    if isinstance(sc.get('params'), list):
                        for p in sc['params']:
                            if isinstance(p, dict) and p.get('key') and 'default' in p:
                                defaults.setdefault(str(p['key']), p['default'])
            except Exception:
                pass

    if not version and isinstance(defaults.get('version'), str) and defaults['version'].strip():
        version = str(defaults['version']).strip()
    if not version:
        version = os.path.basename(strategy_abs).removesuffix('.py')

    merged = dict(defaults)
    if isinstance(params_override, dict):
        merged.update(params_override)

    # Keep only JSON-safe primitives/lists/dicts in params
    clean_params: Dict[str, Any] = {}
    for k, v in merged.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            if isinstance(v, float) and not math.isfinite(v):
                continue
            clean_params[str(k)] = v
        elif isinstance(v, (list, tuple, dict)):
            try:
                json.dumps(v, ensure_ascii=False, allow_nan=False)
                clean_params[str(k)] = v
            except Exception:
                pass

    return version, clean_params, extra_meta


def detect_latest_data_date(data_dir: str) -> str:
    """Return latest available trading date with price data in local DataStore."""
    from engine.data_store import DataStore

    ds = DataStore(data_dir=data_dir)
    try:
        if getattr(ds, 'px_days', None):
            return str(ds.px_days[-1])[:10]
        if getattr(ds, 'trade_day_strs', None):
            today = dt.date.today().strftime('%Y-%m-%d')
            valid = [d for d in ds.trade_day_strs if d <= today]
            if valid:
                return valid[-1]
    finally:
        ds.close()
    return dt.date.today().strftime('%Y-%m-%d')


def build_paper_snapshot(
    portfolio_spec: dict,
    summary: dict,
    out_dir: str,
    strategy_abs: str,
) -> dict:
    """Extract compact, GUI-ready EOD paper-trading snapshot from backtest outputs."""
    initial_cash = float(portfolio_spec.get('initial_cash') or summary.get('initial_cash') or 250000.0)
    params_override = portfolio_spec.get('params') or {}
    version, merged_params, extra_meta = extract_strategy_metadata(strategy_abs, params_override)
    raw_cap = merged_params.get('portfolio_max_single_etf', merged_params.get('single_etf_hard_cap', 0.28))
    hard_cap_pct = round(float(_safe_float(raw_cap, 0.28) or 0.28) * 100.0, 2)

    res_path = os.path.join(out_dir, 'result.csv')
    pos_path = os.path.join(out_dir, 'position.csv')
    tx_path = os.path.join(out_dir, 'transaction.csv')
    log_path = os.path.join(out_dir, 'log.txt')

    curve: List[List[Any]] = []
    last_trade_date = str(summary.get('end_date') or portfolio_spec.get('start_date') or dt.date.today().strftime('%Y-%m-%d'))[:10]
    total_value = _safe_float(summary.get('final_value'), initial_cash) or initial_cash
    total_ret_pct = _safe_float(summary.get('total_return_pct'), 0.0) or 0.0
    bench_ret_pct = _safe_float(summary.get('benchmark_return_pct'), 0.0)
    excess_ret_pct = _safe_float(summary.get('excess_return_pct'), 0.0)
    daily_ret_pct: Optional[float] = 0.0

    if os.path.isfile(res_path):
        rdf = pd.read_csv(res_path)
        if not rdf.empty and '时间' in rdf.columns:
            rdf = rdf.copy()
            rdf['date_str'] = rdf['时间'].astype(str).str.slice(0, 10)
            strat_rets = pd.to_numeric(rdf.get('策略收益', 0.0), errors='coerce').fillna(0.0).to_numpy(dtype=float)
            bench_rets = pd.to_numeric(rdf.get('基准收益', 0.0), errors='coerce').fillna(0.0).to_numpy(dtype=float)
            eq = initial_cash * (1.0 + strat_rets / 100.0)
            peaks = np.maximum.accumulate(np.maximum(eq, initial_cash))
            dds = np.where(peaks > 0, (eq / peaks - 1.0) * 100.0, 0.0)
            dates = rdf['date_str'].tolist()

            last_trade_date = str(dates[-1])
            total_value = round(float(eq[-1]), 2)
            total_ret_pct = round(float(strat_rets[-1]), 4)
            bench_ret_pct = round(float(bench_rets[-1]), 4)
            if len(eq) >= 2 and eq[-2] > 0:
                daily_ret_pct = round(float((eq[-1] / eq[-2] - 1.0) * 100.0), 4)
            elif len(eq) == 1:
                daily_ret_pct = round(float(strat_rets[-1]), 4)

            # Build full curve (downsample cleanly if > 1100 trading days, always preserving endpoints)
            n = len(dates)
            step = max(1, (n + 1099) // 1100)
            indices = list(range(0, n, step))
            if indices[-1] != n - 1:
                indices.append(n - 1)
            for idx in indices:
                curve.append([
                    str(dates[idx]),
                    round(float(eq[idx]), 2),
                    round(float(strat_rets[idx]), 3),
                    round(float(bench_rets[idx]), 3),
                    round(float(dds[idx]), 3),
                ])

    holdings: List[Dict[str, Any]] = []
    if os.path.isfile(pos_path):
        try:
            pdf = pd.read_csv(pos_path)
        except pd.errors.EmptyDataError:
            pdf = pd.DataFrame()
        if not pdf.empty and '日期' in pdf.columns:
            pdf['日期'] = pdf['日期'].astype(str).str.slice(0, 10)
            target_pos_date = last_trade_date if (pdf['日期'] == last_trade_date).any() else str(pdf['日期'].max())
            day_pos = pdf[pdf['日期'] == target_pos_date]
            if not day_pos.empty and '总资产' in day_pos.columns:
                pos_tot = _safe_float(day_pos['总资产'].iloc[0], total_value)
                if pos_tot and pos_tot > 0:
                    total_value = round(pos_tot, 2)

            for _, row in day_pos.iterrows():
                code, name = _parse_security_label(row.get('标的'))
                shares = int(round(_safe_float(row.get('数量'), 0.0) or 0.0))
                if shares <= 0:
                    continue
                closeable = int(round(_safe_float(row.get('可用数量'), float(shares)) or 0.0))
                last_price = round(float(_safe_float(row.get('收盘价/结算价'), 0.0) or 0.0), 4)
                avg_cost = round(float(_safe_float(row.get('开仓均价'), last_price) or last_price), 4)
                mv = round(float(_safe_float(row.get('市值/价值'), shares * last_price) or 0.0), 2)
                wt_pct = round((mv / total_value * 100.0) if total_value > 0 else 0.0, 2)
                pnl = round(float(_safe_float(row.get('盈亏/逐笔浮盈'), (last_price - avg_cost) * shares) or 0.0), 2)
                cost_basis = avg_cost * shares
                pnl_pct = round((pnl / cost_basis * 100.0) if cost_basis > 1e-6 else 0.0, 2)
                exempt = code in CASH_EXEMPT_CODES
                holdings.append({
                    'code': code,
                    'name': name,
                    'shares': shares,
                    'closeable_shares': closeable,
                    'avg_cost': avg_cost,
                    'last_price': last_price,
                    'market_value': mv,
                    'weight_pct': wt_pct,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'exempt': exempt,
                    'over_cap': (not exempt) and (wt_pct > hard_cap_pct + 0.05),
                })

            holdings.sort(key=lambda h: float(h['weight_pct']), reverse=True)

    invested_value = sum(float(h['market_value']) for h in holdings)
    cash = round(max(0.0, total_value - invested_value), 2)
    non_exempt_wts = [float(h['weight_pct']) for h in holdings if not h.get('exempt')]
    max_single_wt_pct = round(max(non_exempt_wts), 2) if non_exempt_wts else 0.0

    recent_trades: List[Dict[str, Any]] = []
    trade_count = int((summary.get('trades') or {}).get('count') or 0)
    if os.path.isfile(tx_path):
        try:
            tdf = pd.read_csv(tx_path)
        except pd.errors.EmptyDataError:
            tdf = pd.DataFrame()
        if not tdf.empty:
            trade_count = max(trade_count, len(tdf))
            tail = tdf.tail(60).iloc[::-1]
            for _, row in tail.iterrows():
                raw_code = str(row.get('code') or '').strip()
                parsed_code, parsed_name = _parse_security_label(row.get('标的'))
                code = raw_code or parsed_code
                name = parsed_name or code
                tx_type = str(row.get('交易类型') or '').strip()
                side = 'sell' if ('卖' in tx_type or 'sell' in tx_type.lower()) else 'buy'
                shares = abs(int(round(_safe_float(row.get('成交数量'), 0.0) or 0.0)))
                price = round(float(_safe_float(row.get('成交价'), 0.0) or 0.0), 4)
                amount = round(abs(float(_safe_float(row.get('成交额'), shares * price) or 0.0)), 2)
                fee = round(abs(float(_safe_float(row.get('手续费'), 0.0) or 0.0)), 2)
                recent_trades.append({
                    'date': str(row.get('日期') or '')[:10],
                    'time': str(row.get('委托时间') or '')[:8],
                    'code': code,
                    'name': name,
                    'side': side,
                    'shares': shares,
                    'price': price,
                    'amount': amount,
                    'fee': fee,
                })

    log_tail: List[str] = []
    if os.path.isfile(log_path):
        try:
            with open(log_path, 'r', encoding='utf-8', errors='replace') as lf:
                lines = [ln.strip() for ln in lf if ln.strip()]
            log_tail = lines[-15:]
        except Exception:
            pass

    meta_out: Dict[str, Any] = {
        'hard_cap_pct': hard_cap_pct,
        'invested_pct': round((invested_value / total_value * 100.0) if total_value > 0 else 0.0, 2),
        'cash_pct': round((cash / total_value * 100.0) if total_value > 0 else 0.0, 2),
        'trading_days': int(summary.get('trading_days') or len(curve)),
        'annualized_return_pct': _safe_float(summary.get('annualized_return_pct')),
        'calmar_ratio': _safe_float(summary.get('calmar_ratio')),
        'factor_overlay': summary.get('factor_overlay'),
        'error_count': int((summary.get('trades') or {}).get('error_count') or 0),
        'warn_count': int((summary.get('trades') or {}).get('warn_count') or 0),
        'recent_logs': log_tail,
        'refresh_requested': False,
    }
    if extra_meta.get('meta_name'):
        meta_out['strategy_name'] = extra_meta['meta_name']

    return {
        'name': str(portfolio_spec.get('name') or version),
        'strategy': str(portfolio_spec['strategy']),
        'strategy_version': version,
        'benchmark': str(portfolio_spec.get('benchmark') or summary.get('benchmark') or '000300.XSHG'),
        'start_date': str(portfolio_spec['start_date'])[:10],
        'initial_cash': initial_cash,
        'params': merged_params,
        'last_trade_date': last_trade_date,
        'total_value': total_value,
        'cash': cash,
        'total_return_pct': total_ret_pct,
        'benchmark_return_pct': bench_ret_pct,
        'excess_return_pct': excess_ret_pct,
        'daily_return_pct': daily_ret_pct,
        'max_drawdown_pct': _safe_float(summary.get('max_drawdown_pct'), 0.0),
        'sharpe_rf0': _safe_float(summary.get('sharpe_rf0')),
        'sharpe_rf04': _safe_float(summary.get('sharpe_rf04')),
        'max_single_wt_pct': max_single_wt_pct,
        'trade_count': trade_count,
        'holdings': holdings[:100],
        'recent_trades': recent_trades[:100],
        'curve': curve,
        'meta': meta_out,
    }


def run_single_paper_portfolio(
    portfolio_spec: dict,
    data_dir: str,
    latest_date: str,
    cache_root: Optional[str] = None,
) -> dict:
    from engine.backtester import run_backtest

    pid = str(portfolio_spec['portfolio_id'])
    strategy_rel = str(portfolio_spec['strategy'])
    strategy_abs = strategy_rel if os.path.isabs(strategy_rel) else os.path.join(REPO_ROOT, strategy_rel)
    if not os.path.isfile(strategy_abs):
        raise FileNotFoundError(f'Strategy file not found: {strategy_abs}')

    start_date = str(portfolio_spec['start_date'])[:10]
    end_date = max(start_date, str(latest_date)[:10])
    initial_cash = float(portfolio_spec.get('initial_cash') or 250000.0)
    benchmark = str(portfolio_spec.get('benchmark') or '000300.XSHG')
    params_override = portfolio_spec.get('params') or {}

    if cache_root:
        out_dir = os.path.join(cache_root, pid)
        os.makedirs(out_dir, exist_ok=True)
        summary = run_backtest(
            strategy_path=strategy_abs,
            start_date=start_date,
            end_date=end_date,
            initial_cash=initial_cash,
            data_dir=data_dir,
            out_dir=out_dir,
            params_override=params_override if isinstance(params_override, dict) else {},
            price_mode='open',
            benchmark_override=benchmark,
        )
        snap = build_paper_snapshot(portfolio_spec, summary, out_dir, strategy_abs)
        with open(os.path.join(out_dir, 'latest_snapshot.json'), 'w', encoding='utf-8') as f:
            json.dump(snap, f, ensure_ascii=False, indent=2)
        return snap

    with tempfile.TemporaryDirectory(prefix=f'paper_{pid}_') as tmpdir:
        summary = run_backtest(
            strategy_path=strategy_abs,
            start_date=start_date,
            end_date=end_date,
            initial_cash=initial_cash,
            data_dir=data_dir,
            out_dir=tmpdir,
            params_override=params_override if isinstance(params_override, dict) else {},
            price_mode='open',
            benchmark_override=benchmark,
        )
        return build_paper_snapshot(portfolio_spec, summary, tmpdir, strategy_abs)


def sync_paper_portfolios(
    data_dir: str,
    cf: CFClient,
    target_ids: Optional[Sequence[str]] = None,
    seed_defaults: bool = False,
    latest_date: Optional[str] = None,
    cache_root: Optional[str] = None,
) -> Dict[str, Any]:
    """Run all active (or selected) shadow paper portfolios and upload snapshots to Cloudflare D1."""
    if not cf.enabled:
        print('[PAPER] CFClient 未配置，跳过模拟盘云端同步。', flush=True)
        return {'ok': False, 'synced': [], 'failed': []}

    portfolios = cf.list_paper_portfolios()
    if portfolios is None:
        print('[PAPER WARN] 拉取模拟盘配置列表失败，本轮跳过。', flush=True)
        return {'ok': False, 'synced': [], 'failed': []}

    if not portfolios and seed_defaults:
        print('[PAPER] D1 模拟盘为空，自动初始化默认实盘影子组合 (V1.2.1 Agg + Safe)...', flush=True)
        portfolios = list(DEFAULT_PAPER_PORTFOLIOS)

    if target_ids:
        wanted = {str(x) for x in target_ids}
        portfolios = [p for p in portfolios if str(p.get('portfolio_id')) in wanted]

    if not portfolios:
        return {'ok': True, 'synced': [], 'failed': []}

    as_of = latest_date or detect_latest_data_date(data_dir)
    if cache_root is None:
        cache_root = os.path.expanduser('~/jqsim/paper_cache')

    synced: List[str] = []
    failed: List[str] = []
    for spec in portfolios:
        pid = str(spec.get('portfolio_id') or '')
        if not pid:
            continue
        try:
            print(f'[PAPER] 结算模拟盘 {pid} ({spec.get("start_date")} ~ {as_of})...', flush=True)
            snap = run_single_paper_portfolio(spec, data_dir=data_dir, latest_date=as_of, cache_root=cache_root)
            ok = cf.upload_paper_snapshot(pid, snap)
            if ok:
                synced.append(pid)
                print(
                    f'[PAPER OK] {pid}: as_of={snap["last_trade_date"]} '
                    f'equity={snap["total_value"]:,.2f} ret={snap["total_return_pct"]:+.2f}% '
                    f'dd={snap["max_drawdown_pct"]:.2f}% holdings={len(snap["holdings"])}',
                    flush=True,
                )
            else:
                failed.append(pid)
        except Exception as e:
            failed.append(pid)
            print(f'[PAPER ERR] {pid} 运行失败: {e}', flush=True)

    return {'ok': len(failed) == 0, 'as_of': as_of, 'synced': synced, 'failed': failed}


def main():
    ap = argparse.ArgumentParser(description='Mac mini Shadow Paper-Trading Runner')
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data/jq')))
    ap.add_argument('--secrets-file', default=None)
    ap.add_argument('--seed-defaults', action='store_true', help='Auto-seed V1.2.1 Agg & Safe if D1 has no portfolios')
    ap.add_argument('--only', default='', help='Comma-separated portfolio_ids to refresh')
    ap.add_argument('--as-of', default=None, help='Override end date YYYY-MM-DD (default: latest local price date)')
    args = ap.parse_args()

    cf = CFClient(secrets_path=args.secrets_file)
    targets = [x.strip() for x in args.only.split(',') if x.strip()] or None
    res = sync_paper_portfolios(
        data_dir=args.data_dir,
        cf=cf,
        target_ids=targets,
        seed_defaults=args.seed_defaults,
        latest_date=args.as_of,
    )
    print(json.dumps(res, ensure_ascii=False), flush=True)
    if not res.get('ok'):
        sys.exit(1)


if __name__ == '__main__':
    main()
