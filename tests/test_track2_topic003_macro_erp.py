"""Unit & smoke tests for Track 2 Topic 003 Macro ERP Counter-Cyclical All-Weather."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from engine.backtester import run_backtest

ROOT = Path(__file__).resolve().parents[1]
ERP_STRAT_PATH = ROOT / 'track2_research' / 'ideas' / '003_macro_erp_all_weather' / 'macro_erp_all_weather_v1.py'
DATA_DIR = ROOT / 'data' / 'jq'


def _load_erp_module():
    spec = importlib.util.spec_from_file_location('macro_erp_v1_unit', str(ERP_STRAT_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_macro_erp_tilt_conserves_weights_and_tilts_directionally():
    mod = _load_erp_module()
    picked = {
        'A股宽基': ['510300.XSHG', '510500.XSHG'],
        '红利价值': ['510880.XSHG'],
        '利率国债': ['511260.XSHG'],
        '黄金商品': ['518880.XSHG'],
        '海外QDII': ['513500.XSHG', '513100.XSHG'],
    }
    base = {
        '510300.XSHG': 0.06,
        '510500.XSHG': 0.06,
        '510880.XSHG': 0.08,
        '511260.XSHG': 0.56,
        '518880.XSHG': 0.12,
        '513500.XSHG': 0.06,
        '513100.XSHG': 0.06,
    }
    # Cheap equities (erp_pctl = 0.90) -> shifts weight FROM bonds TO equities, leaves gold/QDII untouched
    cheap_w, shift_pos = mod._apply_macro_erp_tilt(base, picked, erp_pctl=0.90, tilt_strength=0.25)
    assert shift_pos > 0
    assert sum(cheap_w.values()) == pytest.approx(1.0, abs=1e-9)
    assert cheap_w['511260.XSHG'] < base['511260.XSHG']
    assert (cheap_w['510300.XSHG'] + cheap_w['510500.XSHG'] + cheap_w['510880.XSHG']) > 0.20
    assert cheap_w['518880.XSHG'] == pytest.approx(base['518880.XSHG'])
    assert cheap_w['513500.XSHG'] == pytest.approx(base['513500.XSHG'])

    # Expensive equities (erp_pctl = 0.10) -> trims equities INTO bonds
    exp_w, shift_neg = mod._apply_macro_erp_tilt(base, picked, erp_pctl=0.10, tilt_strength=0.25)
    assert shift_neg < 0
    assert sum(exp_w.values()) == pytest.approx(1.0, abs=1e-9)
    assert exp_w['511260.XSHG'] > base['511260.XSHG']
    assert (exp_w['510300.XSHG'] + exp_w['510500.XSHG'] + exp_w['510880.XSHG']) < 0.20

    # Neutral (erp_pctl = 0.50) or disabled (strength=0.0) -> exact no-op
    neu_w, shift_zero = mod._apply_macro_erp_tilt(base, picked, erp_pctl=0.50, tilt_strength=0.25)
    assert shift_zero == pytest.approx(0.0)
    assert neu_w == base


def test_macro_erp_v1_smoke_runs_cleanly_on_sample_data(tmp_path):
    if not (DATA_DIR / 'trade_days.csv').exists() and not (DATA_DIR / 'trade_days.csv.gz').exists():
        pytest.skip('repo sample data/jq not present')

    summary = run_backtest(
        strategy_path=str(ERP_STRAT_PATH),
        start_date='2023-06-01',
        end_date='2023-12-29',
        initial_cash=100000.0,
        data_dir=str(DATA_DIR),
        out_dir=str(tmp_path / 'erp_v1_smoke'),
        params_override={'allocator': 'hrp_erc_blend', 'erp_tilt_strength': 0.25},
    )
    assert np.isfinite(summary['total_return_pct'])
    assert summary['trades']['error_count'] == 0
    assert 'asset_groups' in summary
