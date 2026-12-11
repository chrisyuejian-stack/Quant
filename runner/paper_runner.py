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

CASH_EXEMPT_CODES = {'511880.XSHG', '511990.XSHG', '511360.XSHG'}
PURE_CASH_CODES = {'511880.XSHG', '511990.XSHG', '511360.XSHG'}

# Liquid multi-asset ETF reference basket for stable cross-sectional turnover share & crowding percentile
CORE_CROWDING_REF_BASKET = (
    '510300.XSHG',  # 沪深300ETF
    '510500.XSHG',  # 中证500ETF
    '159915.XSHE',  # 创业板ETF
    '510880.XSHG',  # 红利ETF
    '518880.XSHG',  # 黄金ETF
    '511010.XSHG',  # 国债ETF
    '511090.XSHG',  # 30年国债ETF
    '511260.XSHG',  # 十年国债ETF
    '513100.XSHG',  # 纳指ETF
    '513500.XSHG',  # 标普500ETF
    '513050.XSHG',  # 中概互联ETF
    '159920.XSHE',  # 恒生ETF
    '512880.XSHG',  # 证券ETF
    '512480.XSHG',  # 半导体ETF
    '512010.XSHG',  # 医药ETF
    '512660.XSHG',  # 军工ETF
    '159928.XSHE',  # 消费ETF
    '512800.XSHG',  # 银行ETF
)

DEFAULT_PAPER_PORTFOLIOS: List[dict] = [
    {
        'portfolio_id': 'paper_v121_agg_100k',
        'name': 'TriLeg V1.2.1 Agg 激进实盘影子 (10万)',
        'strategy': 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
        'benchmark': '000300.XSHG',
        'start_date': '2026-01-05',
        'initial_cash': 100000.0,
        'params': {},
    },
    {
        'portfolio_id': 'paper_v121_safe_100k',
        'name': 'TriLeg V1.2.1 Safe 保守实盘影子 (10万)',
        'strategy': 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py',
        'benchmark': '000300.XSHG',
        'start_date': '2026-01-05',
        'initial_cash': 100000.0,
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
                    for key in ('health_reference', 'ref_max_dd_pct', 'ref_ann_vol_pct', 'prior_daily_mean', 'prior_daily_vol'):
                        if key in sc:
                            extra_meta.setdefault(key, sc[key])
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


def _has_price_files(path: str) -> bool:
    if not path or not os.path.isdir(path):
        return False
    for sub in ('', os.path.join('warehouse', 'parquet')):
        folder = os.path.join(path, sub) if sub else path
        if not os.path.isdir(folder):
            continue
        try:
            for name in os.listdir(folder):
                if name.startswith(('px_', 'trade_days')):
                    return True
        except OSError:
            continue
    return False


def resolve_data_dir(raw_dir: str) -> str:
    """Resolve real Mac mini data warehouse (~/jqsim/data), guarding against accidental ~/jqsim/data/jq typo."""
    expanded = os.path.abspath(os.path.expanduser(raw_dir or ''))
    if _has_price_files(expanded):
        return expanded
    # Common typo guard: ~/jqsim/data/jq -> parent ~/jqsim/data
    parent = os.path.dirname(expanded)
    if os.path.basename(expanded) == 'jq' and _has_price_files(parent):
        print(f'[PAPER WARN] 检测到数据目录 {expanded} 无行情文件，已自动纠正为真实数据仓 {parent}', flush=True)
        return parent
    canonical = os.path.abspath(os.path.expanduser(os.environ.get('JQ_DATA_DIR', '~/jqsim/data')))
    if canonical != expanded and _has_price_files(canonical):
        print(f'[PAPER WARN] 检测到数据目录 {expanded} 无行情文件，已自动切换至 {canonical}', flush=True)
        return canonical
    return expanded


def detect_latest_data_date(data_dir: str) -> str:
    """Return latest available trading date with price data in local DataStore."""
    from engine.data_store import DataStore

    resolved = resolve_data_dir(data_dir)
    ds = DataStore(data_dir=resolved)
    try:
        latest = dt.date.today().strftime('%Y-%m-%d')
        if getattr(ds, 'px_days', None):
            latest = str(ds.px_days[-1])[:10]
        elif getattr(ds, 'trade_day_strs', None):
            today = dt.date.today().strftime('%Y-%m-%d')
            valid = [d for d in ds.trade_day_strs if d <= today]
            if valid:
                latest = valid[-1]
        print(
            f'[PAPER] 数据源就绪: dir={resolved} | factor_overlay={getattr(ds, "factor_overlay", "?")} | latest={latest}',
            flush=True,
        )
        return latest
    finally:
        ds.close()


def build_paper_snapshot(
    portfolio_spec: dict,
    summary: dict,
    out_dir: str,
    strategy_abs: str,
    data_dir: Optional[str] = None,
) -> dict:
    """Extract compact, GUI-ready EOD paper-trading snapshot from backtest outputs."""
    initial_cash = float(portfolio_spec.get('initial_cash') or summary.get('initial_cash') or 100000.0)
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
                    'over_cap': (not exempt) and (wt_pct > hard_cap_pct + 0.5),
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

    if isinstance(summary.get('next_open_preview'), dict):
        meta_out['next_open_preview'] = summary['next_open_preview']

    # Attach live public data-feed independence status from data_health.json (if available)
    if data_dir and os.path.isdir(data_dir):
        dh_path = os.path.join(data_dir, 'data_health.json')
        if os.path.isfile(dh_path):
            try:
                with open(dh_path, 'r', encoding='utf-8') as dhf:
                    dh = json.load(dhf)
                if isinstance(dh, dict):
                    meta_out['data_independence'] = {
                        'status': dh.get('status'),
                        'latest_verified_date': dh.get('latest_verified_date'),
                        'latest_nav_date': dh.get('latest_nav_date'),
                        'oldest_nav_date': dh.get('oldest_nav_date'),
                        'latest_domestic_nav_date': dh.get('latest_domestic_nav_date'),
                        'oldest_domestic_nav_date': dh.get('oldest_domestic_nav_date'),
                        'latest_qdii_nav_date': dh.get('latest_qdii_nav_date'),
                        'oldest_qdii_nav_date': dh.get('oldest_qdii_nav_date'),
                        'nav_draft_stage': dh.get('nav_draft_stage'),
                        'verified_symbol_count': dh.get('verified_symbol_count'),
                        'verified_nav_symbol_count': dh.get('verified_nav_symbol_count'),
                        'quarantined_symbol_count': dh.get('quarantined_symbol_count'),
                        'quarantined_symbols': dh.get('quarantined_symbols') or {},
                        'factor_overlay': summary.get('factor_overlay'),
                        'nav_quarantined_count': len(dh.get('nav_quarantined') or {}),
                        'nav_unverified_count': len(dh.get('nav_unverified') or {}),
                        'updated_at_utc': dh.get('updated_at_utc'),
                    }
            except Exception:
                meta_out['data_independence'] = {
                    'status': 'degraded', 'factor_overlay': summary.get('factor_overlay'),
                    'error': 'data_health.json unreadable',
                }
    health_info = compute_paper_health_and_crowding(
        curve=curve, holdings=holdings, data_dir=data_dir,
        last_trade_date=last_trade_date, strategy_rel=str(portfolio_spec.get('strategy') or ''),
        hard_cap_pct=hard_cap_pct, error_count=int(meta_out['error_count']),
        strategy_version=version, strategy_params=merged_params, strategy_meta=extra_meta,
        data_independence=meta_out.get('data_independence'),
        next_open_preview=meta_out.get('next_open_preview'),
        core_codes=(summary.get('asset_groups') or {}).get('Core全天候', []),
        target_weights=summary.get('target_weights'),
        strategy_target_weights=summary.get('strategy_target_weights'),
    )
    meta_out['health'] = health_info
    crowding_by_code = {
        str(item['code']): item['crowding_pct']
        for item in (health_info.get('holding_crowding') or [])
        if item.get('crowding_pct') is not None
    }
    for h in holdings:
        if h['code'] in crowding_by_code:
            h['crowding_pct'] = crowding_by_code[h['code']]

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


STRATEGY_HEALTH_REFERENCES = {
    'trileg_etf_v1.2.1_safe_jq_standalone.py': {
        'ref_max_dd_pct': -4.22, 'ref_ann_vol_pct': 4.6,
        'prior_daily_mean': 0.0854 / 244, 'prior_daily_vol': 0.046 / math.sqrt(244),
    },
    'trileg_etf_v1.2.1_agg_jq_standalone.py': {
        'ref_max_dd_pct': -6.07, 'ref_ann_vol_pct': 6.5,
        'prior_daily_mean': 0.1035 / 244, 'prior_daily_vol': 0.065 / math.sqrt(244),
    },
}


def _resolve_health_reference(strategy_rel, strategy_version='', params=None, meta=None):
    """Explicit version priors; metadata/parameter overrides win; all other versions use generic priors."""
    key = os.path.basename(strategy_rel or '').lower()
    if key not in STRATEGY_HEALTH_REFERENCES:
        match = re.search(r'v1\.2\.1[ _-]+(safe|agg)\b', strategy_version or '', re.I)
        if match:
            key = f'trileg_etf_v1.2.1_{match[1].lower()}_jq_standalone.py'
    if key in STRATEGY_HEALTH_REFERENCES:
        out = dict(STRATEGY_HEALTH_REFERENCES[key])
    else:
        out = {
            'ref_max_dd_pct': -10.0, 'ref_ann_vol_pct': 10.0,
            'prior_daily_mean': 0.0, 'prior_daily_vol': 0.10 / math.sqrt(244),
        }
    for source in (meta or {}, params or {}):
        nested = source.get('health_reference')
        config = {**source, **(nested if isinstance(nested, dict) else {})}
        for k in out:
            value = _safe_float(config.get(k))
            if value is not None and (k == 'prior_daily_mean' or (k == 'ref_max_dd_pct' and value < 0) or (k in ('ref_ann_vol_pct', 'prior_daily_vol') and value > 0)):
                out[k] = value
                if k == 'ref_ann_vol_pct' and 'prior_daily_vol' not in config:
                    out['prior_daily_vol'] = value / 100 / math.sqrt(244)
    return out


def _infer_ref_max_dd_pct(strategy_rel: str) -> float:
    return _resolve_health_reference(strategy_rel)['ref_max_dd_pct']


def _extract_market_crowding_and_absorption(
    holdings: List[Dict[str, Any]],
    data_dir: Optional[str],
    last_trade_date: str,
) -> Dict[str, Any]:
    """Compute strictly causal trailing 504d turnover crowding & 60d Kritzman-Li Absorption Ratio."""
    out: Dict[str, Any] = {
        'portfolio_crowding_pct': None,
        'crowding_level': 'unknown',
        'holding_crowding': [],
        'mean_pairwise_corr': None,
        'absorption_ratio': None,
        'absorption_zscore': None,
        'n_active_assets': 0,
        'corr_is_fallback': len([h for h in holdings if h.get('code') and h['code'] not in PURE_CASH_CODES]) < 2,
    }
    if not data_dir or not os.path.isdir(data_dir):
        return out
    try:
        from engine.crowding_monitor import (
            compute_cross_asset_absorption,
            compute_turnover_crowding_pct, compute_diversification_ratio,
            compute_volume_multiples, compute_premium_exposure,
        )
        from engine.data_store import DataStore
    except Exception:
        return out

    held_codes = [str(h['code']) for h in holdings if h.get('code')]
    basket_codes = list(dict.fromkeys(held_codes + list(CORE_CROWDING_REF_BASKET)))
    non_cash_held = [h for h in holdings if h.get('code') and h['code'] not in PURE_CASH_CODES]

    ds = None
    try:
        ds = DataStore(data_dir=data_dir)
        px_days = list(getattr(ds, 'px_days', []) or [])
        px_code_idx = getattr(ds, 'px_code_idx', {}) or {}
        px_panels = getattr(ds, 'px_panels', {}) or {}
        if not px_days or 'close' not in px_panels:
            return out

        # Strictly causal cutoff <= last_trade_date
        end_idx = -1
        for i in range(len(px_days) - 1, -1, -1):
            if str(px_days[i])[:10] <= last_trade_date:
                end_idx = i
                break
        if end_idx < 0:
            return out

        start_idx = max(0, end_idx - 560 + 1)
        win_days = px_days[start_idx:end_idx + 1]
        avail_codes = [c for c in basket_codes if c in px_code_idx]
        if not avail_codes:
            return out

        c_indices = [px_code_idx[c] for c in avail_codes]
        close_arr = np.asarray(px_panels['close'][start_idx:end_idx + 1, :][:, c_indices], dtype=float)
        factor_panel = px_panels.get('factor')
        if factor_panel is not None:
            fac_arr = np.asarray(factor_panel[start_idx:end_idx + 1, :][:, c_indices], dtype=float)
            adj_close = np.where(np.isfinite(fac_arr) & (fac_arr > 0), close_arr * fac_arr, np.nan)
        else:
            adj_close = np.full_like(close_arr, np.nan)

        held_weights = {str(h['code']): float(h.get('weight_pct') or 0) for h in non_cash_held}
        px_frame = pd.DataFrame(adj_close, index=win_days, columns=avail_codes)
        rets_frame = px_frame.where(px_frame > 0).pct_change(fill_method=None).iloc[1:]
        out.update(compute_diversification_ratio(rets_frame, held_weights))
        out.update(compute_premium_exposure(getattr(ds, 'etf_nav_df', pd.DataFrame()), held_weights, last_trade_date))
        volume_by_code = {}
        if px_panels.get('money') is not None:
            raw_money = np.asarray(px_panels['money'][start_idx:end_idx + 1, :][:, c_indices], dtype=float)
            volume_by_code = compute_volume_multiples(pd.DataFrame(raw_money, index=win_days, columns=avail_codes))
        valid_vol = {c: volume_by_code[c] for c in held_weights if volume_by_code.get(c) is not None and held_weights[c] > 0}
        out['portfolio_vol_multiple'] = (sum(held_weights[c] * v for c, v in valid_vol.items()) / sum(held_weights[c] for c in valid_vol)) if valid_vol else None
        out['max_vol_multiple'] = max(valid_vol.values()) if valid_vol else None
        total_held_weight = sum(w for w in held_weights.values() if w > 0)
        out['volume_coverage_pct'] = 100 * sum(held_weights[c] for c in valid_vol) / total_held_weight if total_held_weight else 0.0
        out['holding_volumes'] = [dict(code=c, vol_multiple_20d_252d=volume_by_code.get(c)) for c in held_weights]

        # 1) Turnover crowding percentile (504d causal history, 20d smooth)
        money_panel = px_panels.get('money')
        if money_panel is not None:
            money_arr = np.asarray(money_panel[start_idx:end_idx + 1, :][:, c_indices], dtype=float)
            money_df = pd.DataFrame(money_arr, index=win_days, columns=avail_codes)
            crowd_df = compute_turnover_crowding_pct(money_df, short_win=20, hist_win=504, min_periods=60)
            if not crowd_df.empty:
                last_row = crowd_df.iloc[-1]
                h_list: List[Dict[str, Any]] = []
                w_sum = 0.0
                cw_sum = 0.0
                for h in non_cash_held:
                    code = str(h['code'])
                    val = _safe_float(last_row.get(code)) if code in last_row.index else None
                    if val is None:
                        continue
                    pct = round(val, 1)
                    lvl = 'hot' if pct >= 85.0 else ('warm' if pct >= 70.0 else 'cool')
                    wt = float(h.get('weight_pct') or 0.0)
                    h_list.append({
                        'code': code,
                        'name': str(h.get('name') or code),
                        'weight_pct': round(wt, 2),
                        'crowding_pct': pct,
                        'level': lvl,
                        'vol_multiple_20d_252d': volume_by_code.get(code),
                    })
                    if wt > 0:
                        w_sum += wt
                        cw_sum += wt * pct
                h_list.sort(key=lambda x: float(x['crowding_pct']), reverse=True)
                out['holding_crowding'] = h_list
                if w_sum > 0:
                    port_c = round(cw_sum / w_sum, 1)
                    out['portfolio_crowding_pct'] = port_c
                    out['crowding_level'] = 'hot' if port_c >= 85.0 else ('warm' if port_c >= 70.0 else 'cool')

        # 2) Cross-asset Kritzman-Li Absorption Ratio & 60d mean pairwise correlation
        ret_codes = [str(h['code']) for h in non_cash_held if str(h['code']) in px_code_idx]
        if len(ret_codes) < 2:
            out['corr_is_fallback'] = True
            ret_codes = [c for c in ('510300.XSHG', '510880.XSHG', '518880.XSHG', '511010.XSHG', '513100.XSHG') if c in px_code_idx]
        if len(ret_codes) >= 2:
            sub_pos = [avail_codes.index(c) for c in ret_codes if c in avail_codes]
            if len(sub_pos) >= 2:
                px_df = pd.DataFrame(adj_close[:, sub_pos], index=win_days, columns=[avail_codes[p] for p in sub_pos])
                rets_df = px_df.pct_change(fill_method=None).iloc[1:]
                abs_df = compute_cross_asset_absorption(rets_df, corr_win=60, z_win=252, min_assets=2)
                if not abs_df.empty:
                    last_a = abs_df.iloc[-1]
                    mc = _safe_float(last_a.get('mean_pairwise_corr'))
                    ar = _safe_float(last_a.get('absorption_ratio'))
                    az = _safe_float(last_a.get('absorption_zscore'))
                    out['mean_pairwise_corr'] = round(mc, 3) if mc is not None else None
                    out['absorption_ratio'] = round(ar, 3) if ar is not None else None
                    out['absorption_zscore'] = round(az, 2) if az is not None else None
                    out['n_active_assets'] = int(last_a.get('n_active') or 0)
    except Exception:
        pass
    finally:
        if ds is not None:
            try:
                ds.close()
            except Exception:
                pass
    return out


def compute_paper_health_and_crowding(
    curve: List[List[Any]], holdings: List[Dict[str, Any]], data_dir: Optional[str],
    last_trade_date: str, strategy_rel: str, hard_cap_pct: float = 28.0, error_count: int = 0,
    *, strategy_version='', strategy_params=None, strategy_meta=None,
    data_independence=None, next_open_preview=None, target_weights=None,
    strategy_target_weights=None, core_codes=None,
) -> Dict[str, Any]:
    """Two independent layers: operational flags govern the light; market metrics never do.

    Target weight maps follow the preview API's percentage-point convention.
    Curve, prices, NAV and turnover are all truncated to the settlement date.
    """
    from engine.crowding_monitor import analyze_strategy_decay, compute_prior_cusum, compute_realized_volatility

    ref = _resolve_health_reference(strategy_rel, strategy_version, strategy_params, strategy_meta)
    ref_dd = ref['ref_max_dd_pct']
    mkt = _extract_market_crowding_and_absorption(holdings, data_dir, last_trade_date)
    points = {str(pt[0])[:10]: pt for pt in curve if len(pt) >= 2 and str(pt[0])[:10] <= last_trade_date and (_safe_float(pt[1], 0) or 0) > 0}
    curve = [points[k] for k in sorted(points)]
    daily = {}
    for i, pt in enumerate(curve):
        ret = (float(pt[1]) / float(curve[i-1][1]) - 1) if i else (_safe_float(pt[2]) / 100 if len(pt) > 2 and _safe_float(pt[2]) is not None else None)
        if ret is not None and np.isfinite(ret):
            daily[str(pt[0])[:10]] = ret
    arr = np.array(list(daily.values()), dtype=float)
    shp60 = None
    if len(arr) >= 60:
        sd = float(np.std(arr[-60:], ddof=1))
        shp60 = round(float(np.mean(arr[-60:]) / sd * math.sqrt(244)), 2) if sd > 1e-12 else 0.0
    decay = analyze_strategy_decay(daily, ref_max_dd_pct=ref_dd) if len(arr) >= 30 else {}
    cusum = compute_prior_cusum(arr, ref['prior_daily_mean'], ref['prior_daily_vol'])
    realized = compute_realized_volatility(arr)
    vol_ratio = realized / ref['ref_ann_vol_pct'] if realized is not None else None
    cur_dd = float(_safe_float(curve[-1][4], 0) or 0) if curve and len(curve[-1]) >= 5 else 0.0
    uw_days = 0
    for pt in reversed(curve):
        if len(pt) >= 5 and (_safe_float(pt[4], 0) or 0) < -1e-6:
            uw_days += 1
        else:
            break
    dd_ratio = abs(cur_dd) / abs(ref_dd)
    red, yellow, advisory, notes = [], [], [], []
    score = 100
    if error_count > 0:
        red.append(f'运行报错 {error_count} 次，请检查结算日志')
        score -= 45
    if dd_ratio >= 2.0:
        red.append(f'当前回撤 {cur_dd:.2f}% 达历史参考 {ref_dd:.2f}% 的 {dd_ratio:.2f}x 红线')
        score -= 45
    elif dd_ratio >= 1.5:
        yellow.append(f'当前回撤 {cur_dd:.2f}% 达参考最大回撤的 {dd_ratio:.2f}x 黄线')
        score -= 25
    elif dd_ratio >= 1.0:
        advisory.append('回撤接近历史参考极值，属正常观察区间')

    preview = next_open_preview or {}
    if preview.get('error'):
        yellow.append(f'次日开盘预演异常：{str(preview["error"])[:120]}')
        score -= 25
    # Prefer intended strategy weights over simulated post-fill holdings (which may drift).
    intended = strategy_target_weights if strategy_target_weights is not None else target_weights
    if intended is None:
        intended = preview.get('strategy_target_weights')
        if intended is None:
            intended = preview.get('target_weights')
    for source in (strategy_params or {}, strategy_meta or {}):
        if intended is None:
            intended = source.get('strategy_target_weights', source.get('target_weights'))
    intended = intended if isinstance(intended, dict) else {}
    active_over = [c for c, wt in intended.items() if c not in CASH_EXEMPT_CODES and (_safe_float(wt, 0) or 0) > hard_cap_pct + 0.5] if hard_cap_pct > 0 else []
    if active_over:
        yellow.append(f'主动调仓目标超 {hard_cap_pct:.1f}% 硬顶容忍带：{", ".join(active_over)}')
        score -= 22
    passive = [str(h['code']) for h in holdings if h.get('code') not in CASH_EXEMPT_CODES and (_safe_float(h.get('weight_pct'), 0) or 0) > hard_cap_pct + 0.5 and h.get('code') not in active_over] if hard_cap_pct > 0 else []
    if passive:
        advisory.append(f'被动市值漂移超顶（或未取得目标权重），仅观察：{", ".join(passive)}')

    if data_independence is not None:
        data = data_independence
        core = set(core_codes or []) | {str(h['code']) for h in holdings if h.get('code')} | set(intended)
        quarantined = data.get('quarantined_symbols') or {}
        affected = bool(data.get('affects_core_symbols')) or bool(core.intersection(quarantined))
        critical = data.get('factor_overlay') != 'full' or (int(data.get('quarantined_symbol_count') or 0) > 0 and affected)
        if critical:
            red.append('关键数据源异常：复权因子不完整或核心标的被隔离')
            score -= 45
        elif data.get('status') != 'healthy' or any(int(data.get(k) or 0) > 0 for k in ('quarantined_symbol_count', 'nav_quarantined_count', 'nav_unverified_count')) or (data.get('latest_verified_date') and last_trade_date < str(data['latest_verified_date'])[:10]):
            yellow.append('数据过期或数据源轻度降级，请复核结算与净值同步')
            score -= 22

    # Market diagnostics: no writes to score/red/yellow below this boundary.
    port_crowd = _safe_float(mkt.get('portfolio_crowding_pct'))
    dr_pct = _safe_float(mkt.get('dr_percentile'))
    premium = _safe_float(mkt.get('max_premium_pct'))
    volume = _safe_float(mkt.get('portfolio_vol_multiple'))
    max_volume = _safe_float(mkt.get('max_vol_multiple'))
    if dr_pct is not None and dr_pct <= 20:
        notes.append(f'分散度处于自身历史低分位 {dr_pct:.1f}%，复核共同风险暴露')
    if vol_ratio is not None and vol_ratio >= 1.5:
        notes.append(f'实现波动率为参考的 {vol_ratio:.2f}x' + ('，请复核仓位' if vol_ratio >= 2 else '，波动偏高'))
    if premium is not None and premium >= 3:
        code = mkt.get('max_premium_code')
        notes.append(f'场内溢价偏高：{code} {premium:.2f}%')
        if any(o.get('code') == code and o.get('side') in ('buy', '买') for o in preview.get('orders', [])):
            notes.append(f'重点复核：次日预演仍买入高溢价标的 {code}')
    if (volume is not None and volume >= 1.8) or (max_volume is not None and max_volume >= 2.5):
        notes.append(f'自身成交额升温：组合 {volume:.2f}x' if volume is not None else f'单券自身成交额过热 {max_volume:.2f}x')
    if port_crowd is not None and port_crowd >= 70:
        notes.append(f'旧篮子成交额占比分位 {port_crowd:.1f}%（70偏热/85过热，仅展示）')
    if mkt.get('corr_is_fallback', len([h for h in holdings if h.get('code') not in PURE_CASH_CODES]) < 2):
        notes.append('非现金持仓不足两只或持仓收益缺失：相关性为参考篮子回退值')
    for coverage_key, metric_name in (('premium_coverage_pct', '溢价'), ('volume_coverage_pct', '成交额倍率')):
        coverage = _safe_float(mkt.get(coverage_key))
        if coverage is not None and coverage < 99.99:
            notes.append(f'{metric_name}仅覆盖非现金持仓权重的 {coverage:.1f}%，加权值按已覆盖部分计算')
    if cusum['cusum_alert']:
        notes.append(f'CUSUM收益下行漂移提示 {cusum["cusum_downward"]}（市场诊断）')
    if shp60 is not None and shp60 < -0.5:
        notes.append(f'近60日夏普偏弱 {shp60:.2f}，仅作市场观察')
    hot = (vol_ratio is not None and vol_ratio >= 2) or (premium is not None and premium >= 5) or (volume is not None and volume >= 2.5) or (dr_pct is not None and dr_pct <= 10) or cusum['cusum_alert']
    warm = (vol_ratio is not None and vol_ratio >= 1.5) or (premium is not None and premium >= 3) or (volume is not None and volume >= 1.8) or (dr_pct is not None and dr_pct <= 20) or (port_crowd is not None and port_crowd >= 85)
    regime = 'hot' if hot else ('warm' if warm else 'calm')
    if red:
        status, label, score = 'red', '异常', max(0, min(54, score))
    elif yellow:
        status, label, score = 'yellow', '警戒', max(55, min(79, score))
    else:
        status, label, score = 'green', '健康', 100
    ops = red + yellow
    return {
        **mkt, 'status': status, 'label': label, 'score': score,
        'ops_reasons': ops, 'advisory_notes': advisory,
        'reasons': ops or advisory or ['运维与回撤预算未触发异常'],
        'regime_level': regime, 'regime_label': {'calm': '平稳', 'warm': '偏热', 'hot': '过热'}[regime], 'regime_notes': notes,
        'as_of': last_trade_date, **ref, 'current_dd_pct': round(cur_dd, 2), 'current_uw_days': uw_days,
        'dd_headroom_ratio': round(dd_ratio, 3), 'rolling_60d_sharpe': shp60,
        'rolling_1y_sharpe': decay.get('rolling_1y_sharpe'), 'decay_slope_per_yr': decay.get('decay_slope_per_yr'),
        'cusum_downward': cusum['cusum_downward'], 'cusum_alert': cusum['cusum_alert'],
        'cusum_available': cusum['available'], 'cusum_mode': cusum['mode'],
        'realized_60d_vol_pct': round(realized, 3) if realized is not None else None,
        'vol_ratio': round(vol_ratio, 3) if vol_ratio is not None else None,
        'corr_is_fallback': mkt.get('corr_is_fallback', len([h for h in holdings if h.get('code') not in PURE_CASH_CODES]) < 2),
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
    initial_cash = float(portfolio_spec.get('initial_cash') or 100000.0)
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
            preview_next_open=True,
        )
        snap = build_paper_snapshot(portfolio_spec, summary, out_dir, strategy_abs, data_dir=data_dir)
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
            preview_next_open=True,
        )
        return build_paper_snapshot(portfolio_spec, summary, tmpdir, strategy_abs, data_dir=data_dir)


def sync_paper_portfolios(
    data_dir: str,
    cf: CFClient,
    target_ids: Optional[Sequence[str]] = None,
    seed_defaults: bool = False,
    latest_date: Optional[str] = None,
    cache_root: Optional[str] = None,
    override_initial_cash: Optional[float] = None,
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
        print('[PAPER] D1 模拟盘为空，自动初始化默认 10万 实盘影子组合 (V1.2.1 Agg + Safe)...', flush=True)
        portfolios = list(DEFAULT_PAPER_PORTFOLIOS)

    if target_ids:
        wanted = {str(x) for x in target_ids}
        portfolios = [p for p in portfolios if str(p.get('portfolio_id')) in wanted]

    if not portfolios:
        return {'ok': True, 'synced': [], 'failed': []}

    data_dir = resolve_data_dir(data_dir)
    if cache_root is None:
        cache_root = os.path.expanduser('~/jqsim/paper_cache')

    from engine.data_store import data_dir_lock

    synced: List[str] = []
    failed: List[str] = []
    with data_dir_lock(data_dir, lock_name='.jqsim_paper_sync.lock', exclusive=True):
        with data_dir_lock(data_dir, lock_name='.jqsim_data.lock', exclusive=False):
            as_of = latest_date or detect_latest_data_date(data_dir)
            for raw_spec in portfolios:
                spec = dict(raw_spec)
                if override_initial_cash is not None and override_initial_cash >= 10000:
                    spec['initial_cash'] = float(override_initial_cash)
                pid = str(spec.get('portfolio_id') or '')
                if not pid:
                    continue
                try:
                    print(
                        f'[PAPER] 结算模拟盘 {pid} (资金={spec.get("initial_cash")}, {spec.get("start_date")} ~ {as_of})...',
                        flush=True,
                    )
                    snap = run_single_paper_portfolio(spec, data_dir=data_dir, latest_date=as_of, cache_root=cache_root)
                    ok = cf.upload_paper_snapshot(pid, snap)
                    if ok:
                        synced.append(pid)
                        hl = (snap.get('meta') or {}).get('health') or {}
                        print(
                            f'[PAPER OK] {pid}: as_of={snap["last_trade_date"]} '
                            f'equity={snap["total_value"]:,.2f} ret={snap["total_return_pct"]:+.2f}% '
                            f'dd={snap["max_drawdown_pct"]:.2f}% holdings={len(snap["holdings"])} '
                            f'health={hl.get("label","?")}({hl.get("score","?")}) crowd={hl.get("portfolio_crowding_pct")}%',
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
    ap.add_argument('--data-dir', default=os.environ.get('JQ_DATA_DIR', os.path.expanduser('~/jqsim/data')))
    ap.add_argument('--secrets-file', default=None)
    ap.add_argument('--seed-defaults', action='store_true', help='Auto-seed V1.2.1 Agg & Safe (100k) if D1 has no portfolios')
    ap.add_argument('--only', default='', help='Comma-separated portfolio_ids to refresh')
    ap.add_argument('--as-of', default=None, help='Override end date YYYY-MM-DD (default: latest local price date)')
    ap.add_argument('--set-cash', type=float, default=None, help='Update initial_cash for matched active portfolios and re-settle')
    args = ap.parse_args()

    cf = CFClient(secrets_path=args.secrets_file)
    targets = [x.strip() for x in args.only.split(',') if x.strip()] or None
    res = sync_paper_portfolios(
        data_dir=args.data_dir,
        cf=cf,
        target_ids=targets,
        seed_defaults=args.seed_defaults,
        latest_date=args.as_of,
        override_initial_cash=args.set_cash,
    )
    print(json.dumps(res, ensure_ascii=False), flush=True)
    if not res.get('ok'):
        sys.exit(1)


if __name__ == '__main__':
    main()


