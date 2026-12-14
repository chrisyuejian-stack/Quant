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
import atexit
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import re
import shutil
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
BRIEF_PATH = ROOT / 'docs' / 'research_factory' / 'BRIEF.md'
SATURATION_STATE_PATH = ROOT / 'docs' / 'research_factory' / 'saturation_state.json'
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

    # Rule 5: If QDII premium_rate or unit_net_value is used, require explicit T-2 / t2 / lag>=2 guard
    has_qdii_prem = ("'premium_rate'" in src and 'CONBOND' not in src) or ('"premium_rate"' in src and 'CONBOND' not in src) or ('unit_net_value' in src)
    if has_qdii_prem and not any(
        tok in src.lower() for tok in ('t-2', 't_2', 'lag_days', 'timedelta(days=2)', 'count=3', 'count=4', 'count=5', 'iloc[-2]')
    ):
        errors.append('Uses QDII premium_rate/unit_net_value without explicit T-2 lag protection.')

    # Rule 6: Do not touch 2026 sealed vault inside strategy code
    if '2026-' in src and 'sealed' not in src.lower():
        errors.append('Strategy code references hardcoded `2026-` date literal (Sealed Vault violation risk).')

    return errors


# ---------------------------------------------------------------------------
# 2. Dynamic Dual-Cutoff Non-Uniform Physical Perturbation Audit
#    (Closed all 3 GPT PR #101 counterexamples: intra-prefix lookahead,
#     scale-invariant return-ratio leak, .csv.gz & NaN/missing-file contract)
# ---------------------------------------------------------------------------
_PERTURBED_DATA_CACHE: dict[tuple[str, str, tuple[tuple[str, int, int], ...]], Path] = {}


def _det_unit(seed_key: str) -> float:
    """Deterministic pseudo-random float in [0.0, 1.0] keyed by (cutoff, file, date, code, col)."""
    digest = hashlib.blake2b(seed_key.encode('utf-8'), digest_size=8).digest()
    return int.from_bytes(digest, 'big') / float((1 << 64) - 1)


def _open_maybe_gz(path: Path, mode: str):
    if path.suffix == '.gz':
        return gzip.open(path, mode + 't', encoding='utf-8', newline='')
    return path.open(mode, encoding='utf-8', newline='')


def _perturb_table_after_cutoff(
    src_path: Path,
    dst_path: Path,
    date_col: str,
    cutoff_date: str,
    code_col: str | None = None,
    price_cols: tuple[str, ...] = (),
    vol_cols: tuple[str, ...] = (),
    factor_cols: tuple[str, ...] = (),
    add_cols: dict[str, tuple[float, float]] | None = None,
) -> None:
    """Apply deterministic non-uniform per-(date, code) perturbation strictly after `cutoff_date`.

    Unlike uniform scaling, per-(date, code) perturbation breaks return ratios, cross-sectional
    rankings, volatility ratios, and absolute thresholds simultaneously while keeping OHLC/limit
    ordering economically coherent.
    """
    add_cols = add_cols or {}
    fname = src_path.name
    with _open_maybe_gz(src_path, 'r') as fin, _open_maybe_gz(dst_path, 'w') as fout:
        reader = csv.DictReader(fin)
        if not reader.fieldnames:
            return
        writer = csv.DictWriter(fout, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in reader:
            d = (row.get(date_col) or '')[:10]
            if d and d > cutoff_date:
                code = str(row.get(code_col) or '*') if code_col else '*'
                # Non-uniform price multiplier in [0.62, 1.77] varying by (date, code)
                if price_cols:
                    u_p = _det_unit(f'{cutoff_date}|{fname}|{d}|{code}|px')
                    mult_p = 0.62 + 1.15 * u_p
                    pvals: list[float] = []
                    for col in price_cols:
                        v = row.get(col)
                        if v is not None and v != '':
                            try:
                                nv = float(v) * mult_p
                                row[col] = f'{nv:.6f}'
                                if col in ('open', 'close'):
                                    pvals.append(nv)
                            except ValueError:
                                pass
                    if pvals:
                        if 'high_limit' in row and row['high_limit'] != '':
                            row['high_limit'] = f'{max(pvals) * 1.15:.6f}'
                        if 'low_limit' in row and row['low_limit'] != '':
                            row['low_limit'] = f'{min(pvals) * 0.85:.6f}'
                for col in vol_cols:
                    v = row.get(col)
                    if v is not None and v != '':
                        try:
                            u_v = _det_unit(f'{cutoff_date}|{fname}|{d}|{code}|{col}')
                            row[col] = f'{float(v) * (0.35 + 2.75 * u_v):.6f}'
                        except ValueError:
                            pass
                for col in factor_cols:
                    v = row.get(col)
                    if v is not None and v != '':
                        try:
                            u_f = _det_unit(f'{cutoff_date}|{fname}|{d}|{code}|{col}')
                            row[col] = f'{float(v) * (0.75 + 0.70 * u_f):.6f}'
                        except ValueError:
                            pass
                for col, (lo_d, hi_d) in add_cols.items():
                    v = row.get(col)
                    if v is not None and v != '':
                        try:
                            u_a = _det_unit(f'{cutoff_date}|{fname}|{d}|{code}|{col}')
                            row[col] = f'{float(v) + lo_d + (hi_d - lo_d) * u_a:.6f}'
                        except ValueError:
                            pass
            writer.writerow(row)


def _table_perturb_spec(filename: str) -> dict[str, Any] | None:
    stem = filename[:-7] if filename.endswith('.csv.gz') else (filename[:-4] if filename.endswith('.csv') else '')
    if not stem:
        return None
    if stem in ('px_index_etf', 'px_alloc_etf', 'px_phase3_etf', 'px_auto_daily') or stem.startswith('px_stock_'):
        return {
            'date_col': 'time',
            'code_col': 'code',
            'price_cols': ('open', 'close', 'high_limit', 'low_limit'),
            'vol_cols': ('volume', 'money'),
            'factor_cols': ('factor',),
        }
    if stem.startswith('px_factor_') or stem.endswith('_factor'):
        return {'date_col': 'time', 'code_col': 'code', 'factor_cols': ('factor',)}
    if stem in ('etf_nav_daily', 'etf_phase3_nav_daily', 'etf_nav_auto_daily'):
        return {
            'date_col': 'time',
            'code_col': 'code',
            'price_cols': ('unit_nav', 'acc_nav'),
            'add_cols': {'premium_rate_pct': (-14.0, 24.0)},
        }
    if stem == 'conbond_daily_median':
        return {'date_col': 'date', 'add_cols': {'premium_median': (-12.0, 28.0), 'price_median': (-15.0, 35.0)}}
    if stem == 'shibor_1w':
        return {'date_col': 'day', 'vol_cols': ('interest_rate',)}
    if stem == 'margin_total':
        return {
            'date_col': 'date',
            'code_col': 'exchange_code',
            'vol_cols': ('fin_value', 'fin_buy_value', 'sec_volume', 'sec_value', 'sec_sell_volume', 'fin_sec_value'),
        }
    return None


def _dir_content_fingerprint(src_dir: Path) -> tuple[tuple[str, int, int], ...]:
    fp: list[tuple[str, int, int]] = []
    for item in sorted(src_dir.iterdir(), key=lambda p: p.name):
        if item.name == '.cache' or not item.is_file():
            continue
        st = item.stat()
        fp.append((item.name, st.st_size, st.st_mtime_ns))
    return tuple(fp)


def _get_physically_perturbed_data_dir(src_dir: Path, cutoff_date: str) -> Path:
    """Create (cached by directory content fingerprint + cutoff) a temp data_dir where all
    post-cutoff rows in supported .csv and .csv.gz tables are non-uniformly perturbed."""
    key = (str(src_dir.resolve()), cutoff_date, _dir_content_fingerprint(src_dir))
    cached = _PERTURBED_DATA_CACHE.get(key)
    if cached is not None and cached.exists():
        return cached

    tmp_dir = Path(tempfile.mkdtemp(prefix=f'rf_phys_{cutoff_date}_'))
    atexit.register(lambda p=tmp_dir: shutil.rmtree(p, ignore_errors=True))

    for item in src_dir.iterdir():
        if item.name == '.cache':
            continue  # force fresh DataStore cache built strictly from perturbed tables
        dst = tmp_dir / item.name
        spec = _table_perturb_spec(item.name) if item.is_file() else None
        if spec is not None:
            _perturb_table_after_cutoff(item, dst, cutoff_date=cutoff_date, **spec)
        else:
            os.symlink(item.resolve(), dst)

    _PERTURBED_DATA_CACHE[key] = tmp_dir
    return tmp_dir


def _compare_prefix_outputs(
    out_clean: Path,
    res_clean: dict[str, Any],
    out_pert: Path,
    res_pert: dict[str, Any],
    cutoff_date: str,
    label: str,
) -> list[str]:
    errs: list[str] = []
    if res_clean['trades']['error_count'] != 0:
        errs.append(f"[{label}] Clean run had {res_clean['trades']['error_count']} runtime errors.")
    if res_pert['trades']['error_count'] != 0:
        errs.append(f"[{label}] Perturbed run had {res_pert['trades']['error_count']} runtime errors.")

    def read_ret(csv_path: Path, tag: str) -> dict[str, float]:
        if not csv_path.exists():
            errs.append(f'[{label}] {tag} missing {csv_path.name}.')
            return {}
        rows: dict[str, float] = {}
        with csv_path.open('r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            fields = set(reader.fieldnames or [])
            val_col = next((c for c in ('策略收益', 'total_value', '总资产', 'nav') if c in fields), None)
            if val_col is None:
                errs.append(f'[{label}] {tag} missing return/NAV column in {csv_path.name}: {sorted(fields)}')
                return {}
            for row in reader:
                d = (row.get('date') or row.get('时间') or '')[:10]
                if d and d <= cutoff_date:
                    try:
                        val = float(row[val_col])
                    except (TypeError, ValueError):
                        errs.append(f'[{label}] {tag} non-numeric return on {d}: {row[val_col]!r}')
                        return {}
                    if not math.isfinite(val):
                        errs.append(f'[{label}] {tag} non-finite return on {d}: {val}')
                        return {}
                    rows[d] = val
        return rows

    nav_c = read_ret(out_clean / 'result.csv', 'clean')
    nav_p = read_ret(out_pert / 'result.csv', 'perturbed')
    if not errs:
        if not nav_c:
            errs.append(f'[{label}] result.csv empty in prefix <= {cutoff_date}.')
        elif set(nav_c.keys()) != set(nav_p.keys()):
            errs.append(f'[{label}] Date mismatch in prefix <= {cutoff_date}: clean={len(nav_c)} vs pert={len(nav_p)}.')
        else:
            for d in sorted(nav_c.keys()):
                diff = abs(nav_c[d] - nav_p[d])
                if not math.isfinite(diff) or diff > 1e-4:
                    errs.append(
                        f'[{label}] LOOKAHEAD DETECTED on {d}: clean ret={nav_c[d]:.4f} vs perturbed ret={nav_p[d]:.4f} (diff={diff:.4f}).'
                    )
                    break

    def read_trades(out_dir: Path, declared_count: int, tag: str) -> list[tuple[str, str, str, str, str]]:
        csv_path = out_dir / 'transaction.csv'
        if not csv_path.exists():
            csv_path = out_dir / 'transactions.csv'
        if not csv_path.exists():
            if declared_count > 0:
                errs.append(f'[{label}] {tag} declared {declared_count} trades but transaction.csv is missing.')
            return []
        all_rows = 0
        out = []
        with csv_path.open('r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                all_rows += 1
                d = (row.get('date') or row.get('日期') or '')[:10]
                if d and d <= cutoff_date:
                    out.append((
                        d,
                        str(row.get('code') or row.get('标的') or ''),
                        str(row.get('交易类型') or row.get('side') or row.get('方向') or ''),
                        str(row.get('成交数量') or row.get('amount') or row.get('数量') or ''),
                        str(row.get('成交价') or row.get('price') or ''),
                    ))
        if declared_count > 0 and all_rows == 0:
            errs.append(f'[{label}] {tag} declared {declared_count} trades but transaction.csv has 0 rows.')
        return out

    tr_c = read_trades(out_clean, int(res_clean['trades'].get('count', 0)), 'clean')
    tr_p = read_trades(out_pert, int(res_pert['trades'].get('count', 0)), 'perturbed')
    if tr_c != tr_p:
        errs.append(
            f'[{label}] LOOKAHEAD DETECTED in prefix trades <= {cutoff_date}: clean={len(tr_c)} vs perturbed={len(tr_p)} differ.'
        )
    return errs


def prefix_truncation_audit(
    path: Path,
    params_override: dict[str, Any] | None = None,
    data_dir: Path | None = None,
) -> list[str]:
    """Run dual-cutoff (2023-01-31 & 2023-03-31) non-uniform physical perturbation audit.

    Detects post-cutoff & intra-Q1 lookahead across supported .csv/.csv.gz tables under
    the specified `data_dir` (defaults to repo sample `data/jq`). Passing means no leak
    was observed on the audited data/cutoffs/counterexamples.
    """
    base_dir = Path(data_dir) if data_dir is not None else DATA_DIR
    if not (base_dir / 'trade_days.csv').exists() and not (base_dir / 'trade_days.csv.gz').exists():
        return [f'Data directory {base_dir} missing trade_days.csv[.gz]; cannot run audit.']

    from engine.backtester import run_backtest

    errors: list[str] = []
    params = dict(params_override or {})
    pert_jan = _get_physically_perturbed_data_dir(base_dir, cutoff_date='2023-01-31')
    pert_mar = _get_physically_perturbed_data_dir(base_dir, cutoff_date='2023-03-31')

    with tempfile.TemporaryDirectory(prefix='rf_trunc_') as td:
        td_p = Path(td)
        out_jan_c, out_jan_p = td_p / 'jan_c', td_p / 'jan_p'
        out_mar_c, out_mar_p = td_p / 'mar_c', td_p / 'mar_p'

        res_jan_c = run_backtest(str(path), '2023-01-03', '2023-01-31', 250000.0, str(base_dir), str(out_jan_c), params_override=params)
        res_jan_p = run_backtest(str(path), '2023-01-03', '2023-03-31', 250000.0, str(pert_jan), str(out_jan_p), params_override=params)
        res_mar_c = run_backtest(str(path), '2023-01-03', '2023-03-31', 250000.0, str(base_dir), str(out_mar_c), params_override=params)
        res_mar_p = run_backtest(str(path), '2023-01-03', '2023-05-31', 250000.0, str(pert_mar), str(out_mar_p), params_override=params)

        src_text = path.read_text(encoding='utf-8')
        needs_fund = 'get_fundamentals(' in src_text
        has_fund_data = bool(list(base_dir.glob('*fundamental*')) or list((base_dir / '.cache').glob('fund_*.npy')))
        if res_mar_p['trades']['count'] == 0 and (not needs_fund or has_fund_data):
            errors.append('Strategy executed 0 trades across 5-month window (dead/no-op strategy).')

        errors.extend(_compare_prefix_outputs(out_jan_c, res_jan_c, out_jan_p, res_jan_p, '2023-01-31', 'cutoff=2023-01-31'))
        errors.extend(_compare_prefix_outputs(out_mar_c, res_mar_c, out_mar_p, res_mar_p, '2023-03-31', 'cutoff=2023-03-31'))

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
    _write_brief(rows, track_counts)
    print(
        f'Harvested {len(rows)} factory runs -> {REGISTRY_PATH.relative_to(ROOT)}, '
        f'{LEADERBOARD_PATH.relative_to(ROOT)} & {BRIEF_PATH.relative_to(ROOT)}'
    )


def _wave_num(wave: str) -> int:
    m = re.search(r'(\d+)', str(wave or ''))
    return int(m.group(1)) if m else 0


def _load_saturation_state() -> dict[str, Any]:
    default = {
        'paused': False,
        'paused_reason': '',
        'paused_at': '',
        'unlock_after_wave': 0,
        'last_resume_reason': '',
    }
    if not SATURATION_STATE_PATH.is_file():
        return default
    try:
        raw = json.loads(SATURATION_STATE_PATH.read_text(encoding='utf-8'))
        if isinstance(raw, dict):
            default.update(raw)
    except Exception:
        pass
    return default


def _save_saturation_state(state: dict[str, Any]) -> None:
    SATURATION_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SATURATION_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def _load_registry_rows() -> list[dict[str, Any]]:
    if not REGISTRY_PATH.is_file():
        return []
    out: list[dict[str, Any]] = []
    try:
        with REGISTRY_PATH.open('r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                ds_raw = (r.get('blend_d_sharpe') or '').strip()
                out.append({
                    'run_id': (r.get('run_id') or '').strip(),
                    'wave': (r.get('wave') or '').strip(),
                    'track': (r.get('track') or '').strip().upper(),
                    'verdict': (r.get('verdict') or '').strip(),
                    'end_date': (r.get('end_date') or '').strip(),
                    'cagr_pct': float(r.get('cagr_pct') or 0.0),
                    'max_dd_pct': float(r.get('max_dd_pct') or 0.0),
                    'calmar': float(r.get('calmar') or 0.0),
                    'sharpe_rf0': float(r.get('sharpe_rf0') or 0.0),
                    'blend_d_sharpe': float(ds_raw) if ds_raw else None,
                })
    except Exception:
        return []
    return out


def evaluate_research_saturation(
    rows: list[dict[str, Any]],
    dry_streak_limit: int = 3,
    min_sharpe_gain: float = 0.03,
    min_calmar_gain: float = 0.05,
    min_cagr_gain: float = 0.40,
    min_dsharpe_gain: float = 0.010,
    state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect diminishing returns across consecutive harvested waves to prevent overfitting loops."""
    st = dict(state) if state is not None else _load_saturation_state()
    unlock_after = int(st.get('unlock_after_wave') or 0)

    by_wave: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        wn = _wave_num(r.get('wave', ''))
        if wn <= 0:
            continue
        by_wave[wn].append(r)

    wave_nums = sorted(by_wave.keys())
    latest_wave = f'w{wave_nums[-1]:02d}' if wave_nums else 'w00'

    if st.get('paused'):
        return {
            'paused': True,
            'paused_reason': str(st.get('paused_reason') or '手动/自动休眠中'),
            'saturated': False,
            'consecutive_dry_waves': 0,
            'dry_streak_limit': dry_streak_limit,
            'dry_waves': [],
            'unlock_after_wave': unlock_after,
            'latest_wave': latest_wave,
            'last_productive_wave': '',
            'last_productive_reasons': [],
        }

    # Track running all-time best per active track (A, C, D, E; Track B frozen)
    best_shp: dict[str, float] = {}
    best_cal: dict[str, float] = {}
    best_cagr: dict[str, float] = {}
    best_dshp: dict[str, float] = {}

    consecutive_dry = 0
    dry_waves: list[str] = []
    last_prod_wave = ''
    last_prod_reasons: list[str] = []

    for wn in wave_nums:
        w_label = f'w{wn:02d}'
        w_rows = by_wave[wn]
        productive_reasons: list[str] = []

        # Evaluate against strictly prior waves' bests
        for r in w_rows:
            tr = str(r.get('track') or '').upper()
            if tr not in ('A', 'C', 'D', 'E'):
                continue
            verdict = str(r.get('verdict') or '')
            if verdict.startswith('❌') or verdict == '🔒 VAULT_RUN' or str(r.get('end_date') or '') > '2025-12-31':
                continue
            shp = float(r.get('sharpe_rf0') or 0.0)
            cal = float(r.get('calmar') or 0.0)
            cagr = float(r.get('cagr_pct') or 0.0)
            dshp = r.get('blend_d_sharpe')
            dshp_f = float(dshp) if dshp is not None else None

            if tr not in best_shp:
                productive_reasons.append(f'{tr}:首建基准({shp:.2f})')
            else:
                if shp >= best_shp[tr] + min_sharpe_gain:
                    productive_reasons.append(f'{tr}:Sharpe {best_shp[tr]:.2f}->{shp:.2f}')
                elif cal >= best_cal[tr] + min_calmar_gain:
                    productive_reasons.append(f'{tr}:Calmar {best_cal[tr]:.2f}->{cal:.2f}')
                elif (
                    cagr >= best_cagr[tr] + min_cagr_gain
                    and cal >= best_cal[tr] * 0.95
                    and shp >= best_shp[tr] * 0.92
                ):
                    productive_reasons.append(f'{tr}:CAGR {best_cagr[tr]:.2f}%->{cagr:.2f}%')
                elif dshp_f is not None and tr in best_dshp and dshp_f >= best_dshp[tr] + min_dsharpe_gain:
                    productive_reasons.append(f'{tr}:ΔShp {best_dshp[tr]:+.3f}->{dshp_f:+.3f}')

        # Update running track records AFTER evaluating wave wn
        for r in w_rows:
            tr = str(r.get('track') or '').upper()
            if tr not in ('A', 'C', 'D', 'E'):
                continue
            verdict = str(r.get('verdict') or '')
            if verdict.startswith('❌') or verdict == '🔒 VAULT_RUN' or str(r.get('end_date') or '') > '2025-12-31':
                continue
            shp = float(r.get('sharpe_rf0') or 0.0)
            cal = float(r.get('calmar') or 0.0)
            cagr = float(r.get('cagr_pct') or 0.0)
            dshp = r.get('blend_d_sharpe')
            best_shp[tr] = max(best_shp.get(tr, -1e9), shp)
            best_cal[tr] = max(best_cal.get(tr, -1e9), cal)
            best_cagr[tr] = max(best_cagr.get(tr, -1e9), cagr)
            if dshp is not None:
                best_dshp[tr] = max(best_dshp.get(tr, -1e9), float(dshp))

        if wn <= unlock_after:
            continue

        if productive_reasons:
            consecutive_dry = 0
            dry_waves = []
            last_prod_wave = w_label
            last_prod_reasons = productive_reasons[:3]
        else:
            consecutive_dry += 1
            dry_waves.append(w_label)

    return {
        'paused': False,
        'paused_reason': '',
        'saturated': consecutive_dry >= dry_streak_limit,
        'consecutive_dry_waves': consecutive_dry,
        'dry_streak_limit': dry_streak_limit,
        'dry_waves': dry_waves,
        'unlock_after_wave': unlock_after,
        'latest_wave': latest_wave,
        'last_productive_wave': last_prod_wave,
        'last_productive_reasons': last_prod_reasons,
    }


def _write_brief(rows: list[dict[str, Any]], track_counts: dict[str, int]) -> None:
    """Write a compact (<8 KB) Automation startup briefing to save ~90% context tokens."""
    waves = sorted({r['wave'] for r in rows}, key=_wave_num)
    latest_wave = waves[-1] if waves else 'w00'
    latest_num = _wave_num(latest_wave)
    recent_waves = {w for w in waves if _wave_num(w) >= max(1, latest_num - 1)}
    sat = evaluate_research_saturation(rows)
    sat_badge = (
        f"⏸️ 已休眠（{sat['paused_reason']}）"
        if sat['paused']
        else (
            f"🛑 已达饱和熔断（连续 {sat['consecutive_dry_waves']}/{sat['dry_streak_limit']} 干波：{','.join(sat['dry_waves'])}）"
            if sat['saturated']
            else f"🟢 活跃推进中（连续无突破干波：{sat['consecutive_dry_waves']}/{sat['dry_streak_limit']} | 最近突破：{sat['last_productive_wave'] or '—'}）"
        )
    )

    lines = [
        '# Quant Research Factory — 极简启动简报（BRIEF）',
        '',
        '> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。',
        f'> 累计已收割：**{len(rows)}** 项 | 最新已收割波次：**{latest_wave}** | 分布：'
        + ' / '.join(f'{k}:{v}' for k, v in sorted(track_counts.items())),
        f'> **饱和熔断仪**：{sat_badge}',
        '> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。',
        '',
        '## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）',
        '| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]

    for tr in ('E', 'A', 'C', 'D'):
        cands = [
            r for r in rows
            if r['track'] == tr and not r['verdict'].startswith('❌') and r['verdict'] != '🔒 VAULT_RUN'
        ]
        cands.sort(key=lambda x: (-float(x['sharpe_rf0']), -float(x['calmar'])))
        for r in cands[:3]:
            ds = '—' if r['blend_d_sharpe'] is None else f"{r['blend_d_sharpe']:+.4f}"
            cr = '—' if r['corr_v2'] == '' else f"{float(r['corr_v2']):.3f}"
            lines.append(
                f"| {tr} | `{r['run_id']}` | {r['verdict']} | {r['cagr_pct']:+.2f}% | {r['max_dd_pct']:.2f}% | "
                f"{r['calmar']:.3f} | {r['sharpe_rf0']:.3f} | {r['disc_ret_pct']:+.1f}% | {r['val_ret_pct']:+.1f}% | {cr} | {ds} |"
            )

    lines.append('')
    latest_rows = [r for r in rows if r['wave'] == latest_wave]
    lines.append(f'## 最新已收割波次 `{latest_wave}` 摘要（共 {len(latest_rows)} 项）')
    if latest_rows:
        if len(latest_rows) <= 20:
            shown_latest = latest_rows
            omitted_n = 0
        else:
            # Keep top 4 by Sharpe per active track + any failed/killed rows (hard cap <= 20 rows)
            picked: list[dict[str, Any]] = []
            seen_ids: set[str] = set()
            for tr in ('E', 'A', 'C', 'D'):
                tr_rows = sorted(
                    [r for r in latest_rows if r['track'] == tr and not r['verdict'].startswith('❌')],
                    key=lambda x: (-float(x['sharpe_rf0']), -float(x['calmar'])),
                )
                for r in tr_rows[:4]:
                    picked.append(r)
                    seen_ids.add(r['run_id'])
            for r in latest_rows:
                if r['verdict'].startswith('❌') and r['run_id'] not in seen_ids and len(picked) < 20:
                    picked.append(r)
                    seen_ids.add(r['run_id'])
            shown_latest = picked
            omitted_n = len(latest_rows) - len(shown_latest)
        lines.append('| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |')
        lines.append('|---|---|---|---:|---:|---:|---:|---:|---:|')
        for r in shown_latest:
            ds = '—' if r['blend_d_sharpe'] is None else f"{r['blend_d_sharpe']:+.4f}"
            lines.append(
                f"| `{r['run_id']}` | {r['track']} | {r['verdict']} | {r['cagr_pct']:+.2f}% | {r['max_dd_pct']:.2f}% | "
                f"{r['calmar']:.3f} | {r['sharpe_rf0']:.3f} | {r['val_ret_pct']:+.1f}% | {ds} |"
            )
        if omitted_n > 0:
            n_fail = sum(1 for r in latest_rows if r['verdict'].startswith('❌'))
            lines.append(f'> _已折叠其余 {omitted_n} 项压测/变体（本波总计失败/淘汰 {n_fail} 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_')
    else:
        lines.append('_暂无已收割波次。_')

    pending_plateau = [
        r for r in rows
        if r['wave'] in recent_waves and r['track'] != 'B' and r['verdict'].startswith('🔬')
    ]
    lines.append('')
    lines.append(f'## 近两波待压测闭环候选（{len(pending_plateau)} 项）')
    if pending_plateau:
        for r in sorted(pending_plateau, key=lambda x: (-float(x['sharpe_rf0']), x['run_id']))[:8]:
            lines.append(
                f"- `{r['run_id']}` ({r['track']}): {r['cagr_pct']:+.2f}% / {r['max_dd_pct']:.2f}% / Shp {r['sharpe_rf0']:.3f} (`{Path(r['strategy']).name}`)"
            )
    else:
        lines.append('- _无待闭环项。_')

    lines.extend([
        '',
        '## 省 Token 快捷指令',
        '- 1 秒门卫检查：`python3 tools/factory_audit.py ready`',
        '- 收割并刷新简报：`python3 tools/factory_audit.py harvest`',
        '- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`',
        '- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`',
        '- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`',
        '',
    ])
    BRIEF_PATH.write_text('\n'.join(lines), encoding='utf-8')


# ---------------------------------------------------------------------------
# 4. 1-Second Fast-Exit Gatekeeper (`ready`) & Saturation Pause/Resume
# ---------------------------------------------------------------------------
def _list_dispatched_wave_jobs() -> dict[str, list[str]]:
    by_wave: dict[str, list[str]] = defaultdict(list)
    jobs_dir = ROOT / 'jobs'
    if not jobs_dir.is_dir():
        return {}
    for p in sorted(jobs_dir.glob('*_rf_w*/spec.json')):
        jid = p.parent.name
        wave, _ = _parse_wave_track(jid)
        if _wave_num(wave) > 0:
            by_wave[wave].append(jid)
    return dict(by_wave)


def _list_terminal_runs() -> set[str]:
    done: set[str] = set()
    # 1. origin/runner-results (fast single git ls-tree)
    try:
        out = subprocess.check_output(
            ['git', 'ls-tree', '-r', '--name-only', 'origin/runner-results', 'runs/'],
            cwd=str(ROOT),
            text=True,
            stderr=subprocess.DEVNULL,
        )
        for line in out.splitlines():
            # Format: runs/<job_id>/summary.json or runs/<job_id>/status.json
            parts = line.strip().split('/')
            if len(parts) == 3 and parts[0] == 'runs' and parts[2] == 'summary.json':
                done.add(parts[1])
    except Exception:
        pass
    # 2. Local runs/ fallback
    runs_dir = ROOT / 'runs'
    if runs_dir.is_dir():
        for p in runs_dir.glob('*/status.json'):
            try:
                st = json.loads(p.read_text(encoding='utf-8'))
                if st.get('status') in ('done', 'failed', 'cancelled'):
                    done.add(p.parent.name)
            except Exception:
                pass
    return done


def _load_registered_ids() -> set[str]:
    if not REGISTRY_PATH.exists():
        return set()
    out: set[str] = set()
    try:
        with REGISTRY_PATH.open('r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                rid = (row.get('run_id') or '').strip()
                if rid:
                    out.add(rid)
    except Exception:
        pass
    return out


def cmd_pause(reason: str) -> int:
    st = _load_saturation_state()
    st['paused'] = True
    st['paused_reason'] = reason.strip() or '研究达到边际饱和，自动休眠等待新数据或新方向'
    st['paused_at'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    _save_saturation_state(st)
    print(f"STATUS: FACTORY_PAUSED | reason={st['paused_reason']}")
    return 0


def cmd_resume(reason: str) -> int:
    rows = _load_registry_rows()
    latest_num = max((_wave_num(r.get('wave', '')) for r in rows), default=0)
    st = _load_saturation_state()
    st['paused'] = False
    st['paused_reason'] = ''
    st['paused_at'] = ''
    st['unlock_after_wave'] = latest_num
    st['last_resume_reason'] = reason.strip() or '手动重启工厂并重置干波计数'
    _save_saturation_state(st)
    print(f"STATUS: FACTORY_RESUMED | unlock_after_wave=w{latest_num:02d} | reason={st['last_resume_reason']}")
    return 0


def cmd_ready(exit_nonzero_when_waiting: bool = False) -> int:
    """Fast (<0.3s) wave readiness & research saturation gatekeeper."""
    st = _load_saturation_state()
    if st.get('paused'):
        reason = st.get('paused_reason') or '工厂已休眠'
        print(f'STATUS: FACTORY_PAUSED | reason={reason} | action=EXIT_IDLE_UNTIL_RESUME')
        return 3 if exit_nonzero_when_waiting else 0

    by_wave = _list_dispatched_wave_jobs()
    if not by_wave:
        print('STATUS: NO_ACTIVE_WAVE | action=DISPATCH_NEW_WAVE')
        return 0

    latest_wave = max(by_wave.keys(), key=_wave_num)
    wave_jobs = sorted(by_wave[latest_wave])
    terminal = _list_terminal_runs()
    registered = _load_registered_ids()

    # Check failed/cancelled jobs in origin/runner-results that have status.json but no summary.json
    pending: list[str] = []
    for jid in wave_jobs:
        if jid in terminal:
            continue
        st_j = _git_show_json(jid, 'status.json')
        if isinstance(st_j, dict) and st_j.get('status') in ('done', 'failed', 'cancelled'):
            terminal.add(jid)
        else:
            pending.append(jid)

    done_n = len(wave_jobs) - len(pending)
    total_n = len(wave_jobs)
    unharvested = [j for j in wave_jobs if j in terminal and j not in registered]

    if pending:
        preview = ', '.join(pending[:4]) + (' ...' if len(pending) > 4 else '')
        print(f'STATUS: WAITING_MAC_MINI | wave={latest_wave} | done={done_n}/{total_n} | pending={len(pending)} ({preview})')
        return 2 if exit_nonzero_when_waiting else 0

    if unharvested:
        print(f'STATUS: READY_TO_HARVEST | wave={latest_wave} | done={done_n}/{total_n} | unharvested={len(unharvested)} | next=harvest_and_check_saturation')
        return 0

    rows = _load_registry_rows()
    sat = evaluate_research_saturation(rows, state=st)
    if sat['saturated']:
        dry_str = ','.join(sat['dry_waves'])
        print(
            f"STATUS: RESEARCH_SATURATED | wave={latest_wave} | "
            f"dry_streak={sat['consecutive_dry_waves']}/{sat['dry_streak_limit']} ({dry_str}) | "
            f"last_productive={sat['last_productive_wave'] or 'none'} | "
            f"action=WRITE_CONVERGENCE_REPORT_AND_PAUSE"
        )
        return 3 if exit_nonzero_when_waiting else 0

    next_w = f'w{_wave_num(latest_wave) + 1:02d}'
    print(
        f"STATUS: READY_TO_DISPATCH | wave={latest_wave} | done={done_n}/{total_n} | unharvested=0 | "
        f"dry_streak={sat['consecutive_dry_waves']}/{sat['dry_streak_limit']} | next={next_w}"
    )
    return 0


# ---------------------------------------------------------------------------
# 5. Batch Stress-Matrix Spec Generator (`gen-stress`)
# ---------------------------------------------------------------------------
def _parse_scalar(val: str) -> Any:
    s = val.strip()
    low = s.lower()
    if low == 'true':
        return True
    if low == 'false':
        return False
    try:
        if '.' in s or 'e' in low:
            return float(s)
        return int(s)
    except ValueError:
        return s


def _slug_val(val: Any) -> str:
    s = str(val).replace('-', 'm').replace('.', 'p')
    return re.sub(r'[^a-zA-Z0-9]+', '', s)[:16] or 'v'


def _parse_grid_arg(raw: str | None) -> tuple[str, list[Any]] | None:
    if not raw:
        return None
    if '=' not in raw:
        raise ValueError(f'Invalid --grid format (expected key=v1,v2,...): {raw}')
    k, vals = raw.split('=', 1)
    parsed = [_parse_scalar(v) for v in vals.split(',') if v.strip() != '']
    if not parsed:
        raise ValueError(f'Empty values in --grid: {raw}')
    return k.strip(), parsed


def cmd_gen_stress(args: argparse.Namespace) -> int:
    if str(args.end_date) > '2025-12-31':
        print(f'[ERROR] Sealed Vault guard: end_date={args.end_date} > 2025-12-31 is forbidden.', file=sys.stderr)
        return 1

    strat_rel = str(args.strategy).strip()
    if not (ROOT / strat_rel).is_file():
        print(f'[ERROR] Strategy file not found: {strat_rel}', file=sys.stderr)
        return 1

    base_params: dict[str, Any] = json.loads(args.base_params or '{}')
    wave = str(args.wave).lower()
    if not re.fullmatch(r'w\d{2}', wave):
        print(f'[ERROR] Wave must match wXX (e.g. w14), got: {wave}', file=sys.stderr)
        return 1
    track = str(args.track).lower()
    if track not in ('a', 'c', 'd', 'e'):
        print(f'[ERROR] Track must be one of a/c/d/e (Track B is frozen), got: {track}', file=sys.stderr)
        return 1

    date_prefix = str(args.date or dt.date.today().strftime('%Y-%m-%d'))
    base_start = str(args.start_date)
    base_end = str(args.end_date)
    base_cash = float(args.initial_cash)
    bench = str(args.benchmark)
    author = str(args.author)

    # Build scenario tuples: (slug, start_date, initial_cash, params_override, note)
    scenarios: list[tuple[str, str, float, dict[str, Any], str]] = []

    g1 = _parse_grid_arg(args.grid)
    g2 = _parse_grid_arg(args.grid2)
    if g1 and g2:
        k1, vs1 = g1
        k2, vs2 = g2
        for v1 in vs1:
            for v2 in vs2:
                p = dict(base_params)
                p[k1] = v1
                p[k2] = v2
                slug = f'{args.slug_prefix}_{_slug_val(k1)}{_slug_val(v1)}_{_slug_val(k2)}{_slug_val(v2)}'
                scenarios.append((slug, base_start, base_cash, p, f'2D高原 {k1}={v1}, {k2}={v2}'))
    elif g1:
        k1, vs1 = g1
        for v1 in vs1:
            p = dict(base_params)
            p[k1] = v1
            slug = f'{args.slug_prefix}_{_slug_val(k1)}{_slug_val(v1)}'
            scenarios.append((slug, base_start, base_cash, p, f'1D高原 {k1}={v1}'))

    if args.costs:
        cost_key = str(args.cost_param)
        for c_raw in str(args.costs).split(','):
            if not c_raw.strip():
                continue
            cv = _parse_scalar(c_raw)
            p = dict(base_params)
            p[cost_key] = cv
            slug = f'{args.slug_prefix}_cost{_slug_val(cv)}x'
            scenarios.append((slug, base_start, base_cash, p, f'成本弹性 {cost_key}={cv}'))

    if args.cashes:
        for cash_raw in str(args.cashes).split(','):
            if not cash_raw.strip():
                continue
            cv = float(cash_raw.strip())
            tag = f'{int(cv // 1000)}k' if cv < 1_000_000 else f'{cv / 1_000_000:.1f}m'.replace('.0m', 'm').replace('.', 'p')
            slug = f'{args.slug_prefix}_cash{tag}'
            scenarios.append((slug, base_start, cv, dict(base_params), f'资金规模压测 {int(cv):,}'))

    if args.starts:
        for st_raw in str(args.starts).split(','):
            sd = st_raw.strip()
            if not sd:
                continue
            slug = f'{args.slug_prefix}_st{sd[:4]}'
            scenarios.append((slug, sd, base_cash, dict(base_params), f'多起点压测 start={sd}'))

    if not scenarios:
        print('[ERROR] No stress dimensions provided (specify --grid, --costs, --cashes, or --starts).', file=sys.stderr)
        return 1

    created: list[str] = []
    idx = int(args.start_idx)
    for slug, sd, cash_v, params_v, note in scenarios:
        clean_slug = re.sub(r'[^a-zA-Z0-9_]+', '_', slug).strip('_')[:38]
        job_id = f'{date_prefix}_rf_{wave}_{track}{idx}_{clean_slug}'
        spec = {
            'job_id': job_id,
            'author': author,
            'created_at': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'strategy': strat_rel,
            'start_date': sd,
            'end_date': base_end,
            'initial_cash': cash_v,
            'benchmark': bench,
            'price_mode': 'open',
            'params_override': params_v,
            'notes': f'[Factory {wave.upper()}] {args.notes_prefix} | {note}'.strip(' |'),
        }
        if args.dry_run:
            print(f'[DRY-RUN] {job_id}: start={sd} cash={int(cash_v)} params={json.dumps(params_v, ensure_ascii=False)}')
        else:
            out_dir = ROOT / 'jobs' / job_id
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / 'spec.json').write_text(json.dumps(spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        created.append(job_id)
        idx += 1

    mode_lbl = 'Previewed' if args.dry_run else 'Generated'
    print(f'{mode_lbl} {len(created)} stress-matrix job specs ({created[0]} .. {created[-1]})')
    return 0


# ---------------------------------------------------------------------------
# 6. Factor Decay, Half-Life & Crowding Health Audit (`health`)
# ---------------------------------------------------------------------------
def _load_daily_returns_any(run_id: str) -> dict[str, float] | None:
    # 1. Local runs/<run_id>/curve.json
    c_path = ROOT / 'runs' / run_id / 'curve.json'
    if c_path.is_file():
        try:
            data = json.loads(c_path.read_text(encoding='utf-8'))
            dates = data.get('dates') or []
            vals = data.get('total_value') or data.get('strategy_nav') or []
            is_pct = False
            if not vals:
                vals = data.get('strategy_ret') or data.get('strategy_pct') or []
                is_pct = True
            if dates and len(dates) == len(vals):
                rets: dict[str, float] = {}
                prev = (1.0 + float(vals[0]) / 100.0) if is_pct else float(vals[0])
                for d, v in zip(dates[1:], vals[1:]):
                    cur = (1.0 + float(v) / 100.0) if is_pct else float(v)
                    if prev > 0:
                        rets[str(d)[:10]] = (cur / prev) - 1.0
                    prev = cur
                if rets:
                    return rets
        except Exception:
            pass

    # 2. Local runs/<run_id>/result.csv
    r_path = ROOT / 'runs' / run_id / 'result.csv'
    if r_path.is_file():
        try:
            rows = []
            with r_path.open('r', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    d = (row.get('date') or row.get('时间') or '')[:10]
                    v = row.get('total_value') or row.get('总资产') or row.get('nav')
                    if d and v is not None:
                        rows.append((d, float(v)))
            if len(rows) >= 2:
                rets = {}
                for (d0, v0), (d1, v1) in zip(rows[:-1], rows[1:]):
                    if v0 > 0:
                        rets[d1] = (v1 / v0) - 1.0
                if rets:
                    return rets
        except Exception:
            pass

    # 3. Remote Cloudflare R2 curve.json
    return _fetch_curve_daily_returns(run_id)


def cmd_health(
    run_ids: list[str],
    ref_max_dd: float | None = None,
    out_path: str | None = None,
    check_legs: bool = False,
) -> int:
    import pandas as pd
    from engine.crowding_monitor import analyze_strategy_decay, compute_cross_asset_absorption

    series_map: dict[str, pd.Series] = {}
    reports: dict[str, dict[str, Any]] = {}

    for rid in run_ids:
        rets = _load_daily_returns_any(rid)
        if not rets:
            reports[rid] = {'traffic_light': '⚪ NO_CURVE', 'reasons': ['未在本地 runs/ 或 Cloudflare R2 找到 curve.json']}
            continue
        series_map[rid] = pd.Series(rets).sort_index()

    # Cross-leg correlation & Absorption Ratio when >= 2 strategies/legs are evaluated together
    corr_summary: dict[str, Any] | None = None
    latest_corr_120: float | None = None
    if len(series_map) >= 2:
        df_ret = pd.DataFrame(series_map).dropna(how='all').sort_index()
        ab_60 = compute_cross_asset_absorption(df_ret, corr_win=60, z_win=252)
        ab_120 = compute_cross_asset_absorption(df_ret, corr_win=120, z_win=252)
        fin_60 = ab_60.dropna(subset=['mean_pairwise_corr'])
        fin_120 = ab_120.dropna(subset=['mean_pairwise_corr'])
        if not fin_120.empty:
            latest_corr_120 = float(fin_120['mean_pairwise_corr'].iloc[-1])
        if not fin_60.empty or not fin_120.empty:
            corr_summary = {
                'corr_60d': round(float(fin_60['mean_pairwise_corr'].iloc[-1]), 3) if not fin_60.empty else None,
                'ar_60d': round(float(fin_60['absorption_ratio'].iloc[-1]), 3) if not fin_60.empty else None,
                'ar_z_60d': round(float(fin_60['absorption_zscore'].iloc[-1]), 2) if (not fin_60.empty and pd.notna(fin_60['absorption_zscore'].iloc[-1])) else None,
                'corr_120d': round(latest_corr_120, 3) if latest_corr_120 is not None else None,
                'corr_120d_max': round(float(fin_120['mean_pairwise_corr'].max()), 3) if not fin_120.empty else None,
            }

    for rid, ser in series_map.items():
        reports[rid] = analyze_strategy_decay(
            ser,
            ref_max_dd_pct=ref_max_dd,
            corr_warning=latest_corr_120 if check_legs else None,
        )

    lines = [
        '# 策略有效期、滚动衰减与拥挤度体检报告（Health Check）',
        '',
        '| Run ID | 状态灯 | 区间 | 全期Sharpe | 1Y滚动Shp | 2Y滚动Shp | 3Y滚动Shp | 衰减斜率/年 | 当前DD / MaxDD | CUSUM | 诊断说明 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|',
    ]
    for rid in run_ids:
        rep = reports[rid]
        if 'n_days' not in rep:
            lines.append(f"| `{rid}` | {rep['traffic_light']} | — | — | — | — | — | — | — | — | {'; '.join(rep['reasons'])} |")
            continue
        f_opt = lambda v, fmt='{:.2f}': '—' if v is None else fmt.format(v)
        lines.append(
            f"| `{rid}` | {rep['traffic_light']} | {rep['start_date'][:4]}~{rep['end_date'][:4]} ({rep['n_days']}d) | "
            f"{rep['full_sharpe']:.2f} | {f_opt(rep['rolling_1y_sharpe'])} | {f_opt(rep['rolling_2y_sharpe'])} | "
            f"{f_opt(rep['rolling_3y_sharpe'])} | {f_opt(rep['decay_slope_per_yr'], '{:+.2f}')} | "
            f"{rep['current_dd_pct']:.2f}% / {rep['full_max_dd_pct']:.2f}% | {rep['cusum_downward']:.1f} | "
            f"{'; '.join(rep['reasons'])} |"
        )

    if corr_summary:
        lines.extend([
            '',
            '## 跨腿相关性与系统性拥挤度（Absorption Ratio）',
            f"- 60 日平均成对相关性：`{corr_summary['corr_60d']}` | 60 日吸收率 AR：`{corr_summary['ar_60d']}`（252 日 Z-Score：`{corr_summary['ar_z_60d']}`）",
            f"- 120 日平均成对相关性：`{corr_summary['corr_120d']}`（历史峰值：`{corr_summary['corr_120d_max']}`，独立子腿警戒线 `> 0.55`）",
        ])

    text = '\n'.join(lines) + '\n'
    if out_path:
        Path(out_path).write_text(text, encoding='utf-8')
        print(f'Wrote health report -> {out_path}')
    print(text)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_aud = sub.add_parser('audit-code', help='Run static AST + dynamic prefix-truncation lookahead audit')
    p_aud.add_argument('files', nargs='+')
    p_aud.add_argument('--params', default='{}', help='JSON params_override for dynamic test')

    p_harv = sub.add_parser('harvest', help='Harvest origin/runner-results factory runs into registry, leaderboard & BRIEF.md')
    p_harv.add_argument('--refresh-r2', action='store_true', help='Re-fetch all R2 curves ignoring registry.csv cache')

    p_rdy = sub.add_parser('ready', help='1-second gatekeeper: check if latest wave is ready to harvest/dispatch')
    p_rdy.add_argument('--exit-nonzero-when-waiting', action='store_true')

    p_gs = sub.add_parser('gen-stress', help='Generate batch stress-matrix job specs (2D plateau/costs/cashes/starts)')
    p_gs.add_argument('--wave', required=True, help='Wave code, e.g. w14')
    p_gs.add_argument('--track', required=True, choices=['a', 'c', 'd', 'e'])
    p_gs.add_argument('--start-idx', type=int, default=1)
    p_gs.add_argument('--strategy', required=True, help='Repo-relative strategy path')
    p_gs.add_argument('--slug-prefix', default='stress')
    p_gs.add_argument('--base-params', default='{}', help='Base JSON params_override')
    p_gs.add_argument('--grid', default=None, help='1D param grid: key=v1,v2,v3')
    p_gs.add_argument('--grid2', default=None, help='Optional 2nd param grid for 2D plateau: key2=u1,u2,u3')
    p_gs.add_argument('--costs', default=None, help='Comma-separated cost multipliers, e.g. 1.0,2.0,3.0')
    p_gs.add_argument('--cost-param', default='cost_stress_mult', help='Param key name for --costs')
    p_gs.add_argument('--cashes', default=None, help='Comma-separated initial cash values, e.g. 100000,250000,1000000')
    p_gs.add_argument('--starts', default=None, help='Comma-separated start dates, e.g. 2015-01-05,2017-01-03,2018-01-02')
    p_gs.add_argument('--start-date', default='2017-01-03')
    p_gs.add_argument('--end-date', default='2025-12-31')
    p_gs.add_argument('--initial-cash', type=float, default=250000.0)
    p_gs.add_argument('--benchmark', default='000300.XSHG')
    p_gs.add_argument('--author', default='Antigravity')
    p_gs.add_argument('--date', default=None, help='Job ID date prefix YYYY-MM-DD (default today)')
    p_gs.add_argument('--notes-prefix', default='重型压测矩阵')
    p_gs.add_argument('--dry-run', action='store_true')

    p_hl = sub.add_parser('health', help='Evaluate rolling Sharpe decay, CUSUM drift & cross-asset crowding/absorption')
    p_hl.add_argument('run_ids', nargs='+')
    p_hl.add_argument('--ref-max-dd', type=float, default=None, help='Optional reference historical MaxDD pct (e.g. -4.15)')
    p_hl.add_argument('--check-legs', action='store_true', help='Treat run_ids as constituent legs and warn if 120d corr > 0.55')
    p_hl.add_argument('--out', default=None, help='Optional Markdown output path')

    p_pause = sub.add_parser('pause', help='Pause factory dispatch (auto-pause on saturation or manual sleep)')
    p_pause.add_argument('--reason', default='研究达到边际饱和，自动休眠等待新数据或新方向')

    p_res = sub.add_parser('resume', help='Resume factory dispatch and reset dry-wave saturation counter')
    p_res.add_argument('--reason', default='新数据或新研究方向已解锁，重置干波计数')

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
    if args.cmd == 'ready':
        return cmd_ready(exit_nonzero_when_waiting=bool(args.exit_nonzero_when_waiting))
    if args.cmd == 'gen-stress':
        return cmd_gen_stress(args)
    if args.cmd == 'health':
        return cmd_health(
            args.run_ids,
            ref_max_dd=args.ref_max_dd,
            out_path=args.out,
            check_legs=bool(args.check_legs),
        )
    if args.cmd == 'pause':
        return cmd_pause(args.reason)
    if args.cmd == 'resume':
        return cmd_resume(args.reason)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
