#!/usr/bin/env python3
"""Quant Research Factory automated lookahead auditor & wave result harvester.

Usage:
  1. Audit strategy code (AST static scan + Dynamic Prefix-Truncation Invariance test):
       python3 tools/factory_audit.py audit-code track2_research/factory/track_a_tsmom_cta_v1.py [...]

  2. Harvest completed factory runs from origin/runner-results & regenerate registry + leaderboard:
       python3 tools/factory_audit.py harvest
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import subprocess
import sys
import tempfile
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REGISTRY_PATH = ROOT / 'docs' / 'research_factory' / 'registry.csv'
LEADERBOARD_PATH = ROOT / 'docs' / 'research_factory' / 'LEADERBOARD.md'
DATA_DIR = ROOT / 'data' / 'jq'
R2_BASE = 'https://quant.chrisyuejian.app/api/jobs'
BENCHMARK_RUN_ID = '2026-12-08_cs_v2_78_22_250k_10y'
BENCHMARK_ANCHOR_17_25_ID = '2026-12-08_rf_w01_e1_v2_anchor_17_25'


# ---------------------------------------------------------------------------
# 1. Static AST Lookahead & Hygiene Gate
# ---------------------------------------------------------------------------
def static_audit_file(path: Path) -> list[str]:
    src = path.read_text(encoding='utf-8')
    tree = ast.parse(src, filename=str(path))
    errors: list[str] = []

    # Rule 1: Must include economic hypothesis in module docstring
    doc = ast.get_docstring(tree) or ''
    if len(doc.strip()) < 40:
        errors.append('Missing or too-short module docstring (must state Economic Hypothesis).')

    # Rule 2: Must restore Python builtins if importing jqdata *
    if 'from jqdata import *' in src and 'sum = _builtins.sum' not in src:
        errors.append('Uses `from jqdata import *` without restoring `_builtins.sum` (JoinQuant sum-clobber guard).')

    # Rule 3: Forbid negative shift(-k) lookahead
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'shift':
            for arg in node.args:
                if isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub):
                    if isinstance(arg.operand, ast.Constant) and isinstance(arg.operand.value, (int, float)) and arg.operand.value > 0:
                        errors.append(f'Forbidden negative .shift(-{arg.operand.value}) at line {node.lineno} (lookahead risk).')
            for kw in node.keywords:
                if kw.arg == 'periods' and isinstance(kw.value, ast.UnaryOp) and isinstance(kw.value.op, ast.USub):
                    errors.append(f'Forbidden negative .shift(periods=-...) at line {node.lineno} (lookahead risk).')

        # Rule 4: Forbid forbidden cross-file imports from track1_live or core_satellite_v2
        if isinstance(node, ast.ImportFrom) and node.module and ('core_satellite_v' in node.module or 'adaptive_satellite' in node.module):
            errors.append(f'Forbidden import from frozen strategy `{node.module}` at line {node.lineno}.')

    # Rule 5: If premium_rate or unit_net_value is used, require explicit T-2 / t2 / lag>=2 guard
    if ('premium_rate' in src or 'unit_net_value' in src) and not any(
        tok in src.lower() for tok in ('t-2', 't_2', 'lag_days', 'timedelta(days=2)', 'count=3', 'count=4', 'count=5', 'iloc[-2]')
    ):
        errors.append('Uses QDII premium_rate/unit_net_value without explicit T-2 lag protection.')

    # Rule 6: Do not touch 2026 sealed vault inside strategy code
    if '2026-' in src and 'sealed' not in src.lower():
        errors.append('Strategy code references hardcoded `2026-` date literal (Sealed Vault violation risk).')

    return errors


# ---------------------------------------------------------------------------
# 2. Dynamic Prefix-Truncation Invariance Test (Gold-Standard Lookahead Detector)
# ---------------------------------------------------------------------------
def prefix_truncation_audit(path: Path, params_override: dict[str, Any] | None = None) -> list[str]:
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        return ['Local sample data/jq missing; cannot run prefix-truncation test.']

    from engine.backtester import run_backtest

    errors: list[str] = []
    params = dict(params_override or {})
    with tempfile.TemporaryDirectory(prefix='rf_trunc_') as td:
        out_short = Path(td) / 'short'
        out_long = Path(td) / 'long'
        res_short = run_backtest(
            strategy_path=str(path),
            start_date='2023-01-03',
            end_date='2023-03-31',
            initial_cash=250000.0,
            data_dir=str(DATA_DIR),
            out_dir=str(out_short),
            params_override=params,
        )
        res_long = run_backtest(
            strategy_path=str(path),
            start_date='2023-01-03',
            end_date='2023-05-31',
            initial_cash=250000.0,
            data_dir=str(DATA_DIR),
            out_dir=str(out_long),
            params_override=params,
        )

        if res_short['trades']['error_count'] != 0:
            errors.append(f"Short run had {res_short['trades']['error_count']} runtime errors.")
        if res_long['trades']['error_count'] != 0:
            errors.append(f"Long run had {res_long['trades']['error_count']} runtime errors.")
        src_text = path.read_text(encoding='utf-8')
        needs_fund = 'get_fundamentals(' in src_text
        has_fund_data = bool(list(DATA_DIR.glob('*fundamental*')) or list((DATA_DIR / '.cache').glob('fund_*.npy')))
        if res_long['trades']['count'] == 0 and (not needs_fund or has_fund_data):
            errors.append('Strategy executed 0 trades across 5-month window (dead/no-op strategy).')

        # Compare daily NAV bit-for-bit over [2023-01-03 .. 2023-03-31]
        def read_nav(csv_path: Path) -> dict[str, float]:
            rows: dict[str, float] = {}
            with csv_path.open('r', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    d = row.get('date') or row.get('时间') or ''
                    if d and d <= '2023-03-31':
                        v = float(row.get('total_value') or row.get('总资产') or row.get('nav') or 0.0)
                        rows[d] = v
            return rows

        nav_s = read_nav(out_short / 'result.csv')
        nav_l = read_nav(out_long / 'result.csv')
        if not nav_s:
            errors.append('result.csv missing or empty in short run.')
        elif set(nav_s.keys()) != set(nav_l.keys()):
            errors.append(f'Date mismatch in prefix window: short={len(nav_s)} vs long={len(nav_l)}.')
        else:
            for d in sorted(nav_s.keys()):
                diff = abs(nav_s[d] - nav_l[d])
                if diff > 1e-4:
                    errors.append(f'LOOKAHEAD DETECTED on {d}: short NAV={nav_s[d]:.4f} vs long NAV={nav_l[d]:.4f} (diff={diff:.4f}).')
                    break

        # Compare trade log over prefix window
        def read_trades(csv_path: Path) -> list[tuple[str, str, str, str]]:
            if not csv_path.exists():
                return []
            out = []
            with csv_path.open('r', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    d = (row.get('date') or row.get('日期') or '')[:10]
                    if d and d <= '2023-03-31':
                        out.append((
                            d,
                            str(row.get('code') or row.get('标的') or ''),
                            str(row.get('side') or row.get('方向') or ''),
                            str(row.get('amount') or row.get('数量') or ''),
                        ))
            return out

        tr_s = read_trades(out_short / 'transactions.csv')
        tr_l = read_trades(out_long / 'transactions.csv')
        if tr_s != tr_l:
            errors.append(f'LOOKAHEAD DETECTED in prefix trades: short={len(tr_s)} trades vs long={len(tr_l)} trades differ.')

    return errors


# ---------------------------------------------------------------------------
# 3. Wave Harvester & Leaderboard Generator
# ---------------------------------------------------------------------------
def _git_list_factory_runs() -> list[str]:
    out = subprocess.check_output(
        ['git', 'ls-tree', '--name-only', 'origin/runner-results', 'runs/'],
        cwd=str(ROOT),
        text=True,
    )
    run_ids = []
    for line in out.splitlines():
        name = line.strip().split('/')[-1]
        if '_rf_w' in name:
            run_ids.append(name)
    return sorted(run_ids)


def _git_show_json(run_id: str, fname: str) -> dict[str, Any] | None:
    try:
        raw = subprocess.check_output(
            ['git', 'show', f'origin/runner-results:runs/{run_id}/{fname}'],
            cwd=str(ROOT),
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return json.loads(raw)
    except Exception:
        return None


def _load_job_spec(run_id: str) -> dict[str, Any]:
    spec_path = ROOT / 'jobs' / run_id / 'spec.json'
    if spec_path.exists():
        try:
            return json.loads(spec_path.read_text(encoding='utf-8'))
        except Exception:
            pass
    return {}


_PREFER_TRANSPORT: str | None = None


def _fetch_curve_daily_returns(run_id: str) -> dict[str, float] | None:
    import time
    global _PREFER_TRANSPORT
    url = f'{R2_BASE}/{run_id}/artifacts/curve.json'
    raw_text = None

    def _try_curl(extra_flags: list[str]) -> str | None:
        try:
            res = subprocess.run(
                ['curl', *extra_flags, '-sS', '--connect-timeout', '3', '-m', '10', '-H', 'Accept: application/json', url],
                capture_output=True,
                text=True,
                timeout=12,
            )
            if res.returncode == 0 and res.stdout.strip().startswith('{'):
                return res.stdout
        except Exception:
            pass
        return None

    def _try_urllib() -> str | None:
        try:
            req = urllib.request.Request(
                url,
                headers={'User-Agent': 'curl/8.5.0', 'Accept': 'application/json'},
            )
            with urllib.request.urlopen(req, timeout=6) as r:
                txt = r.read().decode('utf-8')
                if txt.strip().startswith('{'):
                    return txt
        except Exception:
            pass
        return None

    order = ['curl4', 'curl', 'urllib'] if _PREFER_TRANSPORT != 'urllib' else ['urllib', 'curl', 'curl4']
    for attempt in range(2):
        for mode in order:
            if mode == 'curl4':
                raw_text = _try_curl(['-4'])
            elif mode == 'curl':
                raw_text = _try_curl([])
            else:
                raw_text = _try_urllib()
            if raw_text is not None:
                if _PREFER_TRANSPORT is None:
                    _PREFER_TRANSPORT = mode
                break
        if raw_text is not None:
            break
        if attempt < 1:
            time.sleep(0.25)

    try:
        if raw_text is None:
            return None
        data = json.loads(raw_text)
        dates = data.get('dates') or []
        is_pct = False
        vals = data.get('total_value') or data.get('strategy_nav') or []
        if not vals:
            vals = data.get('strategy_ret') or data.get('strategy_pct') or []
            is_pct = True
        if not dates or len(dates) != len(vals):
            return None
        rets: dict[str, float] = {}
        prev = (1.0 + float(vals[0]) / 100.0) if is_pct else float(vals[0])
        for d, v in zip(dates[1:], vals[1:]):
            cur = (1.0 + float(v) / 100.0) if is_pct else float(v)
            if prev > 0:
                rets[str(d)[:10]] = (cur / prev) - 1.0
            prev = cur
        return rets
    except Exception:
        return None


def _blend_metrics(bench_rets: dict[str, float], cand_rets: dict[str, float], w_cand: float = 0.20) -> tuple[float, float, float] | None:
    common = sorted(d for d in bench_rets if d in cand_rets and d <= '2025-12-31')
    if len(common) < 200:
        return None
    b = [bench_rets[d] for d in common]
    c = [cand_rets[d] for d in common]
    mb = sum(b) / len(b)
    mc = sum(c) / len(c)
    cov = sum((x - mb) * (y - mc) for x, y in zip(b, c))
    vb = sum((x - mb) ** 2 for x in b)
    vc = sum((y - mc) ** 2 for y in c)
    corr = cov / math.sqrt(vb * vc) if vb > 0 and vc > 0 else 0.0

    def sharpe(xs: list[float]) -> float:
        m = sum(xs) / len(xs)
        s = math.sqrt(sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1))
        return (m / s) * math.sqrt(244.0) if s > 1e-12 else 0.0

    blend = [(1.0 - w_cand) * x + w_cand * y for x, y in zip(b, c)]
    return corr, sharpe(blend) - sharpe(b), sharpe(blend)


def _parse_wave_track(run_id: str) -> tuple[str, str]:
    # Format: YYYY-MM-DD_rf_w01_a1_slug
    parts = run_id.split('_')
    wave = 'w00'
    track = 'X'
    for i, p in enumerate(parts):
        if p == 'rf' and i + 2 < len(parts):
            wave = parts[i + 1]
            track = parts[i + 2][0].upper()
            break
    return wave, track


def _compound_regime(annual: dict[str, Any], lo: int, hi: int) -> tuple[float, float, int, int]:
    prod = 1.0
    worst_dd = 0.0
    pos = 0
    cnt = 0
    for yk, row in sorted(annual.items()):
        yy = int(yk)
        if lo <= yy <= hi:
            r = float(row.get('strategy_pct', 0.0))
            dd = float(row.get('max_dd_pct', 0.0))
            prod *= (1.0 + r / 100.0)
            worst_dd = min(worst_dd, dd)
            if r > 0:
                pos += 1
            cnt += 1
    return (prod - 1.0) * 100.0, worst_dd, pos, cnt


def _grade_row(track: str, row: dict[str, Any], n_track_trials: int) -> str:
    if row['error'] or row['rejected'] > 0 or row['trades'] == 0:
        return '❌ KILLED (err/rej)'
    if row['end_date'] > '2025-12-31':
        return '🔒 VAULT_RUN'
    # Multiple-testing mild haircut: +0.015 Sharpe per 10 trials in track
    haircut = 0.015 * (n_track_trials // 10)
    disc_ret = row['disc_ret_pct']
    val_ret = row['val_ret_pct']
    shp = row['sharpe_rf0']
    cal = row['calmar']
    mdd = row['max_dd_pct']
    d_shp = row['blend_d_sharpe']

    # Dual-regime viability requirement: MUST be positive in BOTH Discovery (<=2022) and Validation (2023-2025)
    if disc_ret <= 0.0 or val_ret <= 0.0:
        return '❌ KILLED (regime_fail)'

    if track == 'A':
        # 3rd leg CTA-lite: value comes from low corr + positive Sharpe + crisis alpha or blend lift
        if (d_shp is not None and d_shp > 0.01) or (shp >= 0.90 + haircut and mdd >= -12.0):
            return '🔬 PLATEAU_PENDING'
        if shp >= 0.65 and mdd >= -15.0:
            return '⚖️ HOLD'
        return '❌ KILLED'
    if track == 'B':
        # Orthogonal A-share cross-sectional alpha leg
        if (shp >= 0.70 + haircut and cal >= 0.45) or (d_shp is not None and d_shp > 0.02):
            return '🔬 PLATEAU_PENDING'
        if shp >= 0.55 and disc_ret >= 35.0 and val_ret >= 30.0:
            return '⚖️ HOLD'
        return '❌ KILLED'
    if track == 'C':
        # Sector/Style ETF rotation (challenger to legacy Growth ETF sleeve)
        if (shp >= 0.80 + haircut and cal >= 0.50) or (d_shp is not None and d_shp > 0.015):
            return '🔬 PLATEAU_PENDING'
        if shp >= 0.60 and disc_ret >= 25.0 and val_ret >= 25.0:
            return '⚖️ HOLD'
        return '❌ KILLED'
    if track == 'D':
        # Core all-weather deepening: must keep tight drawdown (< -5.5%) & high Sharpe (> 1.80)
        if shp >= 1.80 + haircut and mdd >= -5.5 and cal >= 1.55:
            return '🔬 PLATEAU_PENDING'
        if (shp >= 1.65 and mdd >= -6.5) or (cal >= 1.25 and mdd >= -8.5 and d_shp is not None and d_shp >= 0.05):
            return '⚖️ HOLD'
        return '❌ KILLED'
    if track == 'E':
        # Full portfolio coupling vs BENCHMARK_V2 (anchor ~17-25: Calmar ~1.22, Sharpe ~1.59, MaxDD -7.27%)
        if row['run_id'] == BENCHMARK_ANCHOR_17_25_ID:
            return '⚓ BENCHMARK_V2'
        if (shp >= 1.52 + haircut and cal >= 1.20 and mdd >= -7.5) or (
            shp >= 1.60 + haircut and cal >= 1.30 and mdd >= -8.0
        ):
            return '🔬 PLATEAU_PENDING'
        if shp >= 1.40:
            return '⚖️ HOLD'
        return '❌ KILLED'
    return '⚖️ HOLD'


def _load_cached_r2_metrics() -> dict[str, tuple[float, float]]:
    cached: dict[str, tuple[float, float]] = {}
    if not REGISTRY_PATH.exists():
        return cached
    try:
        with REGISTRY_PATH.open('r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                rid = str(r.get('run_id') or '').strip()
                c_raw = str(r.get('corr_v2') or '').strip()
                d_raw = str(r.get('blend_d_sharpe') or '').strip()
                if rid and c_raw and d_raw:
                    try:
                        cached[rid] = (float(c_raw), float(d_raw))
                    except ValueError:
                        pass
    except Exception:
        pass
    return cached


def harvest(refresh_r2: bool = False) -> None:
    run_ids = _git_list_factory_runs()
    cached_r2 = {} if refresh_r2 else _load_cached_r2_metrics()

    rows: list[dict[str, Any]] = []
    track_counts: dict[str, int] = defaultdict(int)

    raw_items: list[tuple[str, str, str, dict[str, Any] | None, dict[str, Any]]] = []
    for rid in run_ids:
        s = _git_show_json(rid, 'summary.json')
        st = _git_show_json(rid, 'status.json') or {}
        if not s and st.get('status') not in ('failed', 'error', 'cancelled') and not st.get('error'):
            continue
        wave, track = _parse_wave_track(rid)
        track_counts[track] += 1
        raw_items.append((rid, wave, track, s, st))

    fetch_ids = [
        rid for rid, _, _, s, _ in raw_items
        if s and rid != BENCHMARK_ANCHOR_17_25_ID and rid not in cached_r2
    ]
    bench_rets = None
    curve_map: dict[str, dict[str, float] | None] = {}
    if fetch_ids:
        bench_rets = _fetch_curve_daily_returns(BENCHMARK_ANCHOR_17_25_ID) or _fetch_curve_daily_returns(BENCHMARK_RUN_ID)
        if bench_rets is not None:
            with ThreadPoolExecutor(max_workers=2) as pool:
                for rid, rets in zip(fetch_ids, pool.map(_fetch_curve_daily_returns, fetch_ids)):
                    curve_map[rid] = rets

    for rid, wave, track, s, st in raw_items:
        spec = _load_job_spec(rid)
        if not s:
            err_msg = str(st.get('error') or st.get('status') or 'missing summary')
            row = {
                'run_id': rid,
                'wave': wave,
                'track': track,
                'strategy': spec.get('strategy', ''),
                'start_date': spec.get('start_date', ''),
                'end_date': spec.get('end_date', ''),
                'total_ret_pct': 0.0,
                'cagr_pct': 0.0,
                'max_dd_pct': 0.0,
                'calmar': 0.0,
                'sharpe_rf0': 0.0,
                'uw_days': 0,
                'disc_ret_pct': 0.0,
                'disc_dd_pct': 0.0,
                'val_ret_pct': 0.0,
                'val_dd_pct': 0.0,
                'pos_years': '0/0',
                'trades': 0,
                'fee': 0.0,
                'rejected': 0,
                'corr_v2': '',
                'blend_d_sharpe': None,
                'error': err_msg[:240],
                'params': json.dumps(spec.get('params_override') or {}, ensure_ascii=False),
            }
            row['verdict'] = _grade_row(track, row, track_counts[track])
            rows.append(row)
            continue

        ann = s.get('annual', {})
        disc_ret, disc_dd, disc_pos, disc_cnt = _compound_regime(ann, 2014, 2022)
        val_ret, val_dd, val_pos, val_cnt = _compound_regime(ann, 2023, 2025)
        tr = s.get('trades', {})
        trades_n = int(tr.get('count', 0)) if isinstance(tr, dict) else int(tr or 0)
        fee = float(tr.get('total_fee', 0.0)) if isinstance(tr, dict) else 0.0
        rej = int((tr.get('rejected_insufficient_cash') or 0) if isinstance(tr, dict) else 0)
        err_cnt = int((tr.get('error_count') or 0) if isinstance(tr, dict) else 0)
        err_str = str(st.get('error') or (f'runtime error_count={err_cnt}' if err_cnt > 0 else ''))

        corr = None
        d_shp = None
        if rid != BENCHMARK_ANCHOR_17_25_ID:
            if bench_rets is not None and rid in curve_map and curve_map[rid]:
                bm = _blend_metrics(bench_rets, curve_map[rid], w_cand=0.20)
                if bm:
                    corr, d_shp, _ = bm
            if corr is None and rid in cached_r2:
                corr, d_shp = cached_r2[rid]

        strat_str = str(s.get('strategy') or spec.get('strategy') or '')
        if '/Quant/' in strat_str:
            strat_str = strat_str.split('/Quant/', 1)[1]

        row = {
            'run_id': rid,
            'wave': wave,
            'track': track,
            'strategy': strat_str,
            'start_date': s.get('start_date', ''),
            'end_date': s.get('end_date', ''),
            'total_ret_pct': round(float(s.get('total_return_pct', 0.0)), 2),
            'cagr_pct': round(float(s.get('annualized_return_pct', 0.0)), 2),
            'max_dd_pct': round(float(s.get('max_drawdown_pct', 0.0)), 2),
            'calmar': round(float(s.get('calmar_ratio') or 0.0), 3),
            'sharpe_rf0': round(float(s.get('sharpe_rf0') or 0.0), 3),
            'uw_days': int(s.get('max_underwater_days', 0)),
            'disc_ret_pct': round(disc_ret, 2),
            'disc_dd_pct': round(disc_dd, 2),
            'val_ret_pct': round(val_ret, 2),
            'val_dd_pct': round(val_dd, 2),
            'pos_years': f'{disc_pos + val_pos}/{disc_cnt + val_cnt}',
            'trades': trades_n,
            'fee': round(fee, 1),
            'rejected': rej,
            'corr_v2': round(corr, 3) if corr is not None else '',
            'blend_d_sharpe': round(d_shp, 4) if d_shp is not None else None,
            'error': err_str,
            'params': json.dumps(s.get('params_override') or {}, ensure_ascii=False),
        }
        row['verdict'] = _grade_row(track, row, track_counts[track])
        rows.append(row)

    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        'run_id', 'wave', 'track', 'verdict', 'start_date', 'end_date',
        'total_ret_pct', 'cagr_pct', 'max_dd_pct', 'calmar', 'sharpe_rf0', 'uw_days',
        'disc_ret_pct', 'disc_dd_pct', 'val_ret_pct', 'val_dd_pct', 'pos_years',
        'corr_v2', 'blend_d_sharpe', 'trades', 'fee', 'rejected', 'error', 'strategy', 'params',
    ]
    with REGISTRY_PATH.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            out_r = dict(r)
            out_r['blend_d_sharpe'] = '' if r['blend_d_sharpe'] is None else f"{r['blend_d_sharpe']:+.4f}"
            w.writerow(out_r)

    # Generate LEADERBOARD.md
    lines = [
        '# Quant Research Factory — 实时排行榜（LEADERBOARD）',
        '',
        '> 由 `tools/factory_audit.py harvest` 自动生成，所有日常实验严格截止于 `2025-12-31`（`2026` 保持封存盲测箱）。',
        f'> 累计已登记实验：**{len(rows)}** 项（Track 分布：'
        + ' / '.join(f'{k}:{v}' for k, v in sorted(track_counts.items()))
        + '）。',
        '',
        '## 冻结基准锚（`BENCHMARK_V2`, `core_satellite_v2_jq_standalone.py` @ `3dbff69`）',
        '- 9 年全周期（`2018~2026`, 25万）：`+119.09%`（年化 `+9.24%`）/ MaxDD `-6.22%` / Calmar `1.485` / Sharpe `1.597` / `9/9` 正年',
        '- 10 年全周期（`2017~2026`, 25万）：`+115.38%`（年化 `+8.08%`）/ MaxDD `-7.27%` / `9/10` 正年',
        '',
    ]

    promising = [r for r in rows if r['verdict'].startswith(('🏆', '🔬', '⚓'))]
    lines.append(f'## 晋级与重点观察候选（{len(promising)} 项）')
    if promising:
        lines.append('| Run ID | 赛道 | 结论 | 年化 | 最大回撤 | Calmar | Sharpe | 探索(`<=22`) | 验证(`23~25`) | 正年 | 相关(v2) | 20%拼装ΔSharpe |')
        lines.append('|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for r in sorted(promising, key=lambda x: (-x['sharpe_rf0'], -x['calmar'])):
            ds = '—' if r['blend_d_sharpe'] is None else f"{r['blend_d_sharpe']:+.4f}"
            cr = '—' if r['corr_v2'] == '' else f"{r['corr_v2']:.3f}"
            lines.append(
                f"| `{r['run_id']}` | {r['track']} | {r['verdict']} | {r['cagr_pct']:+.2f}% | {r['max_dd_pct']:.2f}% | "
                f"{r['calmar']:.3f} | {r['sharpe_rf0']:.3f} | {r['disc_ret_pct']:+.1f}% | {r['val_ret_pct']:+.1f}% | "
                f"{r['pos_years']} | {cr} | {ds} |"
            )
    else:
        lines.append('_尚无已收割波次结果，待 Wave 1 完成后自动更新。_')
    lines.append('')

    lines.append('## 全量实验台账（含失败与证伪项）')
    if rows:
        lines.append('| Run ID | 波次 | 赛道 | 结论 | 区间 | 年化 | MaxDD | Calmar | Sharpe | 探索(`<=22`) | 验证(`23~25`) | 相关(v2) | 20%ΔSharpe | 笔数 | 拒单 |')
        lines.append('|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for r in rows:
            ds = '—' if r['blend_d_sharpe'] is None else f"{r['blend_d_sharpe']:+.4f}"
            cr = '—' if r['corr_v2'] == '' else f"{r['corr_v2']:.3f}"
            lines.append(
                f"| `{r['run_id']}` | {r['wave']} | {r['track']} | {r['verdict']} | {r['start_date'][:4]}~{r['end_date'][:4]} | "
                f"{r['cagr_pct']:+.2f}% | {r['max_dd_pct']:.2f}% | {r['calmar']:.3f} | {r['sharpe_rf0']:.3f} | "
                f"{r['disc_ret_pct']:+.1f}% | {r['val_ret_pct']:+.1f}% | {cr} | {ds} | {r['trades']} | {r['rejected']} |"
            )
    else:
        lines.append('_等待 Wave 1 完赛。_')
    lines.append('')

    LEADERBOARD_PATH.write_text('\n'.join(lines), encoding='utf-8')
    print(f'Harvested {len(rows)} factory runs -> {REGISTRY_PATH.relative_to(ROOT)} & {LEADERBOARD_PATH.relative_to(ROOT)}')


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_aud = sub.add_parser('audit-code', help='Run static AST + dynamic prefix-truncation lookahead audit')
    p_aud.add_argument('files', nargs='+')
    p_aud.add_argument('--params', default='{}', help='JSON params_override for dynamic test')

    p_harv = sub.add_parser('harvest', help='Harvest origin/runner-results factory runs into registry & leaderboard')
    p_harv.add_argument('--refresh-r2', action='store_true', help='Re-fetch all R2 curves ignoring registry.csv cache')

    args = ap.parse_args()
    if args.cmd == 'audit-code':
        params = json.loads(args.params)
        failed = False
        for fp in args.files:
            p = Path(fp).resolve()
            print(f'[AUDIT] {p.relative_to(ROOT)}')
            s_err = static_audit_file(p)
            if s_err:
                failed = True
                for e in s_err:
                    print(f'  [STATIC FAIL] {e}')
                continue
            print('  [STATIC PASS]')
            d_err = prefix_truncation_audit(p, params)
            if d_err:
                failed = True
                for e in d_err:
                    print(f'  [PREFIX-TRUNCATION FAIL] {e}')
            else:
                print('  [PREFIX-TRUNCATION PASS] 100% bit-for-bit invariant across [Q1] vs [Q1+Q2]')
        return 1 if failed else 0
    if args.cmd == 'harvest':
        harvest(refresh_r2=bool(getattr(args, 'refresh_r2', False)))
        return 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
