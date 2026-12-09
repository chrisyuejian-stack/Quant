# -*- coding: utf-8 -*-
"""
Quant Research Factory — Track E: 全 ETF 三腿正交母组合 v28（对称双腿因果 5% 左尾 CVaR 风险倾斜 + 洁净能源轮动池）
=============================================================================================================================
经济学假设（Economic Hypothesis）：
  Wave 28 确立两条清晰的进化主轴，同时验证了行业腿左尾倾斜的有效性：
    - **`w28_e9`（Sharpe `2.221`, `-4.43%`）**与 **`w28_e13`（`comm19_em_split_energy`, Cal `2.174 / -4.14% / uw=163`）**、
      **`w28_e15`（`e22 + dual_id_tilt`, `+10.19% / -4.92% / val +47.63% / Shp 2.183`）** 全部获得 `🟢 GREEN` 健康认证；
    - **`w28_c10/c11`（Track C `hrp_cvar_tilt`）**：在不新增任何窗口/阈值超参的前提下，通过因果 5% 左尾 Expected Shortfall 倾斜
      将 2023–2025 验证期提升至 `+58.98%`、收窄回撤至 `-6.40%` 并在 `2x` 成本下超越 `w27_c5`（`1.580 vs 1.572`）。
  `v28` 严格遵守奥卡姆剃刀零参数膨胀原则（默认向后兼容 `v27`），将这一参数零膨胀的因果左尾风险纪律对称接入 Track E 两条主动进攻腿：
    1. **`sector_alloc_mode = 'hrp_cvar_tilt'`**：在行业腿内部按 `0.65 * HRP + 0.35 * inv_CVaR95` 温和压缩高波主题跳空风险；
    2. **`tsmom_risk_mode = 'hrp_cvar_tilt'`**：在 TSMOM `hrp_budget` 内部对 `comm19_em_split_energy` 施加同样的因果 5% 左尾倾斜，
       保护全球能源/白银/印度等高凸性品种在突发宏观冲击下的尾部回撤而不压抑温和顺趋势；
    3. **`sector_pool_mode = 'base19_div_reit_em_split_energy'`**：同步开放不含 A 股高 Beta 噪音的洁净 EM 拆桶+全球原油白银池。

严格防未来函数设计：
  - 所有子腿信号、成交额拥挤度、吸收率守卫与 5% CVaR 均严格基于 `context.previous_date` 前 T-1 截断数据；
  - 跨时区 QDII 与商品 LOF 溢价严格基于 `get_trade_days(end_date=context.previous_date, count=2)[0]` 精确 T-2 滞后保护。
"""
import builtins as _builtins
import datetime
import numpy as np
import pandas as pd

try:
    from jqdata import *  # noqa: F401,F403
except ImportError:
    pass

sum = _builtins.sum
min = _builtins.min
max = _builtins.max
abs = _builtins.abs
round = _builtins.round

from engine.crowding_monitor import compute_cross_asset_absorption, compute_turnover_crowding_pct
from models.allocation import (
    apply_no_trade_band,
    apply_qdii_premium_guard,
    ewma_cov,
    hierarchical_risk_parity_hrp,
    ledoit_wolf_cov,
    risk_parity_erc,
)


__QUANT_META__ = {
    'name': 'Track E: 全 ETF 三腿正交母组合 v28 (对称双腿CVaR95倾斜 + 洁净能源轮动池)',
    'category': 'factory_track_e',
    'description': 'Track E v28：新增sector_alloc_mode/tsmom_risk_mode=hrp_cvar_tilt与sector_pool_mode=base19_div_reit_em_split_energy',
    'benchmark': '000300.XSHG',
    'price_mode': 'open',
}

LOT_BUFFER = 1.02
RATE_BOND_CODES = {
    '511260.XSHG', '511010.XSHG', '511090.XSHG', '511130.XSHG',
    '511520.XSHG', '511270.XSHG', '511060.XSHG', '511020.XSHG',
    '159649.XSHE', '511580.XSHG', '511380.XSHG', '511180.XSHG',
}
CREDIT_BOND_CODES = {'511220.XSHG', '511030.XSHG'}
LONG_BOND_CODES = RATE_BOND_CODES | CREDIT_BOND_CODES
SHIELD_CANDIDATES = ['511360.XSHG', '511880.XSHG']
COMMODITY_EXTRA_CODES = {'159985.XSHE', '159980.XSHE', '159981.XSHE', '161226.XSHE', '501018.XSHG', '159518.XSHE'}
GOLD_CODE = '518880.XSHG'
DEFENSIVE_KEEP_CODES = LONG_BOND_CODES | {GOLD_CODE, '159934.XSHE'} | set(SHIELD_CANDIDATES)
TREASURY_CODE = '511260.XSHG'
LONG30_CODE = '511090.XSHG'
BOND_PARK_EXT = ['511260.XSHG', '511010.XSHG', '511220.XSHG', '511090.XSHG', '511130.XSHG', '511030.XSHG', '511270.XSHG']
CASH_PROXY = '511880.XSHG'
CN_EQUITY_CODES = {'510300.XSHG', '510500.XSHG', '159915.XSHE', '510880.XSHG', '515080.XSHG', '515100.XSHG', '159201.XSHE', '512890.XSHG'}
BOND_CANDIDATES_CLEAN4 = ['511090.XSHG', '511260.XSHG', '511220.XSHG', '511010.XSHG']
BOND_CANDIDATES_LADDER8 = ['511090.XSHG', '511130.XSHG', '511260.XSHG', '511220.XSHG', '511010.XSHG', '511030.XSHG', '511520.XSHG', '511270.XSHG']
BOND_CANDIDATES = BOND_CANDIDATES_LADDER8
BOND_CODE_SET = set(BOND_CANDIDATES)
SAFE_HAVEN_AR_EXCL = BOND_CODE_SET | {GOLD_CODE, '159934.XSHE', '159649.XSHE', '511580.XSHG', '511060.XSHG'}
COMM_GOLD_CODES = {GOLD_CODE, '159985.XSHE', '159980.XSHE', '159981.XSHE', '161226.XSHE', '501018.XSHG', '159518.XSHE'}
FX_QDII_CODES = {
    '513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG', '513080.XSHG',
    '513530.XSHG', '159920.XSHE', '513050.XSHG', '513180.XSHG',
    '164824.XSHE', '513730.XSHG', '520830.XSHG', '513690.XSHG', '513880.XSHG',
}
REIT_CODES = {'508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE', '180801.XSHE', '508006.XSHG'}
CROSS_TZ_QDII_PREFIXES = (
    '513', '159920', '159941', '159605', '159632', '159509', '159501',
    '164824', '161226', '501018', '160723', '161129', '520830', '159518',
)
PREMIUM_GUARD_CODES = {
    '513500.XSHG', '513100.XSHG', '513520.XSHG', '513030.XSHG', '513080.XSHG',
    '513530.XSHG', '159920.XSHE', GOLD_CODE, '159934.XSHE', '159985.XSHE',
    '159980.XSHE', '159981.XSHE', '164824.XSHE', '161226.XSHE', '501018.XSHG',
    '520830.XSHG', '159518.XSHE', '513690.XSHG', '513180.XSHG', '513050.XSHG',
    '513880.XSHG', '159509.XSHE', '513730.XSHG', '161129.XSHE',
}

CORE_QUADRANTS = [
    ('A股宽基', 2, ['510300.XSHG', '510500.XSHG', '512100.XSHG', '159915.XSHE']),
    ('红利价值', 1, ['510880.XSHG', '515080.XSHG', '512890.XSHG']),
    ('利率国债', 1, ['511260.XSHG', '511010.XSHG', '511090.XSHG', '511380.XSHG']),
    ('黄金商品', 1, [GOLD_CODE]),
    ('海外QDII', 2, ['513500.XSHG', '513100.XSHG']),
]

TSMOM_BUCKETS_NON_BOND = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('黄金避险', [GOLD_CODE]),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]

TSMOM_BUCKETS_REIT_INDIA_CLEAN = TSMOM_BUCKETS_NON_BOND + [
    ('新兴印度', ['164824.XSHE']),
    ('港股红利', ['513690.XSHG', '513530.XSHG']),
    ('公募REITs产权', ['508056.XSHG', '508000.XSHG', '180101.XSHE']),
    ('公募REITs特许', ['180201.XSHE', '508006.XSHG', '180801.XSHE']),
    ('A股自由现金流', ['159201.XSHE', '515100.XSHG']),
]

TSMOM_BUCKETS_PHASE3_CLEAN = TSMOM_BUCKETS_REIT_INDIA_CLEAN + [
    ('标普油气', ['159518.XSHE']),
    ('东盟沙特', ['513730.XSHG', '520830.XSHG']),
    ('亚太日经', ['513880.XSHG']),
]

TSMOM_BUCKETS_PHASE3_EM_SPLIT = TSMOM_BUCKETS_REIT_INDIA_CLEAN + [
    ('标普油气', ['159518.XSHE']),
    ('东盟科技', ['513730.XSHG']),
    ('沙特QDII', ['520830.XSHG']),
    ('亚太日经', ['513880.XSHG']),
]

TSMOM_BUCKETS_PHASE3_EM_ENERGY = TSMOM_BUCKETS_PHASE3_CLEAN + [
    ('全球原油', ['501018.XSHG', '161129.XSHE']),
    ('商品白银', ['161226.XSHE']),
]

TSMOM_BUCKETS_PHASE3_EM_SPLIT_ENERGY = TSMOM_BUCKETS_PHASE3_EM_SPLIT + [
    ('全球原油', ['501018.XSHG', '161129.XSHE']),
    ('商品白银', ['161226.XSHE']),
]

TSMOM_BUCKETS_SPLIT_CB = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('可转债凸', ['511380.XSHG']),
    ('黄金避险', [GOLD_CODE]),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('商品白银', ['161226.XSHE']),
    ('全球原油', ['501018.XSHG']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('欧洲德国', ['513030.XSHG']),
    ('亚太日经', ['513520.XSHG']),
    ('新兴印度', ['164824.XSHE']),
]

TSMOM_BUCKETS_WAREHOUSE_GLOBAL = TSMOM_BUCKETS_SPLIT_CB + [
    ('欧洲法国', ['513080.XSHG']),
    ('港股红利', ['513530.XSHG', '513690.XSHG', '159920.XSHE']),
    ('中概港科', ['513050.XSHG', '513180.XSHG']),
    ('A股自由现金流', ['159201.XSHE', '515100.XSHG']),
    ('公募REITs产权', ['508056.XSHG', '508000.XSHG', '180101.XSHE']),
    ('公募REITs特许', ['180201.XSHE', '508006.XSHG', '180801.XSHE']),
    ('标普油气', ['159518.XSHE']),
    ('东盟沙特', ['513730.XSHG', '520830.XSHG']),
]

TSMOM_BUCKETS_PHASE3_REIT = TSMOM_BUCKETS_SPLIT_CB + [
    ('A股自由现金流', ['159201.XSHE', '515100.XSHG']),
    ('公募REITs产权', ['508056.XSHG', '508000.XSHG', '180101.XSHE']),
    ('公募REITs特许', ['180201.XSHE', '508006.XSHG', '180801.XSHE']),
    ('标普油气', ['159518.XSHE']),
    ('东盟沙特', ['513730.XSHG', '520830.XSHG']),
    ('港股红利', ['513690.XSHG']),
]

TSMOM_BUCKETS_COMM9 = [
    ('A股大盘', ['510300.XSHG']),
    ('A股中小', ['510500.XSHG', '159915.XSHE']),
    ('红利价值', ['510880.XSHG', '515080.XSHG']),
    ('利率国债', ['511260.XSHG', '511010.XSHG', '511380.XSHG']),
    ('黄金避险', [GOLD_CODE]),
    ('商品豆粕', ['159985.XSHE']),
    ('商品有色', ['159980.XSHE']),
    ('商品能化', ['159981.XSHE']),
    ('美股标普', ['513500.XSHG']),
    ('美股纳指', ['513100.XSHG']),
    ('亚欧QDII', ['513520.XSHG', '513030.XSHG']),
]

TSMOM_BUCKETS_CREDIT = TSMOM_BUCKETS_COMM9 + [
    ('信用城投', ['511220.XSHG']),
    ('超长国债', ['511090.XSHG']),
]

SECTOR_POOL_BASE = [
    '512800.XSHG', '159928.XSHE', '512480.XSHG', '159995.XSHE', '515880.XSHG',
    '159992.XSHE', '512010.XSHG', '512170.XSHG', '512660.XSHG', '515790.XSHG',
    '515030.XSHG', '512400.XSHG', '515220.XSHG', '159611.XSHE', '512880.XSHG',
    '512980.XSHG', '512690.XSHG', '512200.XSHG', '510880.XSHG',
]
SECTOR_POOL_DIV_REIT_CLEAN = ['512890.XSHG', '513530.XSHG', '561580.XSHG', '513690.XSHG', '515100.XSHG', '159201.XSHE', '508056.XSHG', '180101.XSHE']
SECTOR_POOL_ORTHO_HK = ['512890.XSHG', '513530.XSHG', '561580.XSHG', '513180.XSHG', '513050.XSHG']
SECTOR_POOL_PANORAMIC_EXTRA = ['512890.XSHG', '588000.XSHG', '513530.XSHG', '562500.XSHG']
SECTOR_POOL_PHASE3_EXTRA = ['515100.XSHG', '159201.XSHE', '159819.XSHE', '513690.XSHG', '517520.XSHG', '508056.XSHG', '180101.XSHE']
SECTOR_POOL_EM_CLEAN = ['164824.XSHE', '513880.XSHG', '159509.XSHE', '159518.XSHE']
SECTOR_POOL_EM_SPLIT = SECTOR_POOL_EM_CLEAN + ['513730.XSHG', '520830.XSHG']
SECTOR_POOL_EM_SPLIT_ENERGY = SECTOR_POOL_EM_SPLIT + ['161226.XSHE', '501018.XSHG']
SECTOR_POOL_EM_PHASE3 = SECTOR_POOL_EM_CLEAN + ['513730.XSHG', '520830.XSHG', '517520.XSHG', '515180.XSHG', '159819.XSHE']
SECTOR_POOL_EM_ENERGY = SECTOR_POOL_EM_CLEAN + ['161226.XSHE', '501018.XSHG']


def initialize(context):
    set_benchmark('000300.XSHG')
    set_option('use_real_price', True)
    set_option('avoid_future_data', True)
    log.set_level('order', 'error')

    g.w_core = 0.35
    g.w_tsmom = 0.45
    g.w_sector = 0.20

    # Core leg defaults (Lean Gen-2: V1.1 clean 24-param skeleton; surgical overrides only)
    g.core_max_long_bond = 0.30
    g.core_max_credit_bond = 0.16
    g.core_max_total_bond = 0.38
    g.core_excess_reinvest_frac = 0.0
    g.core_cov_window = 60
    g.core_abs_band = 0.05
    g.core_rel_band = 0.15
    g.core_ewma_weight = 0.50
    g.core_ewma_halflife = 30.0
    g.core_alloc_mode = 'hrp'                 # 'hrp' | 'hrp_cvar_tilt' | 'hrp_cvar_ulcer_tilt'
    g.core_cvar_tilt_alpha = 0.45
    g.core_bond_bear_mode = 'none'
    g.core_bond_switch_ma = 120
    g.core_bond_bear_r60_thresh = -0.005
    g.core_bond_bear_rate_cap = 0.16
    g.core_bond_bear_total_cap = 0.28
    g.core_equity_only_corr_guard = True
    g.core_corr_guard_mode = 'downside_days'  # 'downside_days' | 'downside_or_ar_soft'
    g.core_corr_exclude_commodities = True
    g.core_corr_thresh = 0.30
    g.core_corr_trim = 0.30
    g.core_ar_corr_win = 60
    g.core_ar_z_win = 252
    g.core_ar_z_thresh = 1.35
    g.core_ar_soft_floor = 0.74
    g.core_ar_hard_floor = 0.85
    g.core_include_commodity_quad = True
    g.core_include_credit_quad = True
    g.core_include_global_polar_quad = False
    g.core_include_reit_quad = False
    g.core_include_em_energy_quad = False
    g.core_include_em_clean_quad = False
    g.core_include_bond_ladder_quad = False
    g.core_include_rate_ladder_only = False
    g.core_include_cdb_ladder_quad = False
    g.core_include_phase3_ortho_quad = False
    g.core_ar_full_history = False
    g.core_ar_corr_gate = 0.0
    g.core_ar_subset = 'all'                  # 'all' | 'risk_on'
    g.core_crowding_guard = False
    g.core_crowding_hist_win = 252
    g.core_crowding_min_periods = 60
    g.core_crowding_pct_thresh = 90.0
    g.core_crowding_mult = 0.80

    # TSMOM leg defaults (V1.1 lean)
    g.tsmom_bond_pool_mode = 'v11_clean4'     # 'v11_clean4' | 'ladder8'
    g.tsmom_universe_mode = 'comm11_credit'   # 'comm11_credit' | 'comm13_split_cb' | 'comm14_reit_india_clean' | 'comm16_phase3_clean' | 'comm17_phase3_em_split' | 'comm17_phase3_em_energy' | 'comm16_warehouse_global' | 'comm16_phase3_reit'
    g.tsmom_bond_bucket_mode = 'best_bond_single'
    g.tsmom_bond_hurdle_mode = 'excess_short_bond'
    g.tsmom_bond_hurdle_win = 60
    g.tsmom_trend_excess_mode = 'raw'
    g.tsmom_trend_windows = '24,60,120,240'
    g.tsmom_vol_window = 60
    g.tsmom_select_top_k = 5
    g.tsmom_max_bond_slots = 0
    g.tsmom_max_cn_slots = 0
    g.tsmom_max_comm_slots = 0
    g.tsmom_max_fx_slots = 0
    g.tsmom_max_reit_slots = 0
    g.tsmom_concentrate_alpha = 0.50
    g.tsmom_target_vol = 0.075
    g.tsmom_ortho_cn_tilt = 0.35
    g.tsmom_max_single_weight = 0.26
    g.tsmom_trend_mode = 'dual_speed_agree'
    g.tsmom_vol_mode = 'ewma30'
    g.tsmom_risk_mode = 'erc_ortho'           # 'erc_ortho' | 'hrp_budget' | 'hrp_cvar_tilt'
    g.tsmom_trend_quality_mode = 'none'       # 'none' | 'id_tilt'
    g.tsmom_crowding_mode = 'none'            # 'none' | 'turnover_taper' | 'linear_taper'
    g.tsmom_crowding_hist_win = 252
    g.tsmom_crowding_pct_thresh = 90.0
    g.tsmom_crowding_penalty = 0.60
    g.tsmom_absorption_guard = False
    g.tsmom_absorption_mode = 'hard_step'     # 'hard_step' | 'soft_taper'
    g.tsmom_ar_subset = 'all'                 # 'all' | 'risk_on'
    g.tsmom_ar_soft_lo = 0.46
    g.tsmom_ar_z_thresh = 1.50
    g.tsmom_ar_hard_thresh = 0.65
    g.tsmom_ar_vol_scale = 0.78

    # Sector leg defaults (V1.1 lean)
    g.sector_pool_mode = 'base19'             # 'base19' | 'base19_div_reit_clean' | 'base19_div_reit_em_clean' | 'base19_div_reit_em_split' | 'base19_div_reit_em_split_energy' | 'base19_div_reit_em_phase3' | 'base19_div_reit_em_energy' | 'base19_ortho_hk' | 'panoramic23' | 'panoramic_phase3'
    g.sector_lookback = 60
    g.sector_lookback2 = 120
    g.sector_abs_ma_window = 72
    g.sector_fast_exit_ma = 0
    g.sector_top_k = 3
    g.sector_alloc_mode = 'hrp'               # 'hrp' | 'hrp_cvar_tilt' | 'inv_vol'
    g.sector_hrp_cov_mode = 'lw_ewma20'
    g.sector_vol_shock_mode = 'none'
    g.sector_vol_shock_thresh = 1.20
    g.sector_vol_shock_floor = 0.45
    g.sector_trend_quality_mode = 'none'      # 'none' | 'id_tilt'
    g.sector_crowding_mode = 'none'           # 'none' | 'turnover_taper' | 'linear_taper'
    g.sector_crowding_hist_win = 252
    g.sector_crowding_min_periods = 60
    g.sector_crowding_pct_thresh = 85.0
    g.sector_crowding_mult = 0.65
    g.sector_absorption_guard = False
    g.sector_absorption_mode = 'soft_taper'
    g.sector_ar_corr_win = 60
    g.sector_ar_z_win = 252
    g.sector_ar_corr_lo = 0.58
    g.sector_ar_corr_thresh = 0.72
    g.sector_ar_level_lo = 0.72
    g.sector_ar_level_thresh = 0.82
    g.sector_ar_z_thresh = 1.50
    g.sector_ar_cap_mult = 0.75
    g.sector_breadth_mode = 'none'
    g.sector_shield_park_mode = 'allweather_dyn_bond' # 'allweather_dyn_bond' | 'allweather_dyn_credit'
    g.sector_park_bond_mode = 'dyn2'          # 'dyn2' (511260/511090) | 'dyn3_cdb' | 'dyn4' | 'credit7'
    g.sector_decorr_penalty = 0.20
    g.sector_vol_cap = 0.16
    g.sector_port_vol_cap = 0.08
    g.sector_cov_mode = 'ewma20'
    g.sector_mkt_ma_window = 120
    g.sector_mkt_bear_cap = 0.50

    # Master-level controls (CHARTER Section 7 red-team compliance)
    g.leg_tilt_mode = 'none'                  # 'none' | 'inv_corr_ar_tilt' | 'ar_defensive_shift' | 'inv_corr_ar_combo'
    g.leg_tilt_strength = 0.35
    g.leg_tilt_max_shift = 0.10
    g.leg_absorption_guard = False
    g.leg_ar_mode = 'step'                    # 'step' | 'soft_taper'
    g.leg_ar_corr_win = 60
    g.leg_ar_z_win = 252
    g.leg_corr_thresh = 0.65
    g.leg_ar_z_thresh = 1.20
    g.leg_ar_soft_lo = 0.76
    g.leg_ar_level_thresh = 0.85
    g.leg_ar_trim = 0.20
    g.portfolio_max_single_etf = 0.28         # Portfolio-level hard cap on any non-shield/non-cash ETF (<=0 disables)
    g.sector_rebal_schedule = 'iso_even'      # 'iso_even' | 'iso_odd' | 'tick' | 'weekly_hysteresis'
    g.sector_hold_bonus = 0.15
    g.sector_rebal_band = 0.0                 # Sector-leg per-ETF no-trade band (0.0 disables, 0.08 matches w21_c4)
    g.use_iso_biweekly = True                 # Backward-compatible toggle

    g.qdii_soft_cap = 3.0
    g.qdii_hard_halt = 6.0
    g.cost_stress_mult = 1.0

    g.core_targets = {}
    g.tsmom_targets = {}
    g.sector_targets = {}
    g._core_inited = False
    g._sector_inited = False
    g._week_tick = 0
    g._last_leg_track_date = None
    g._leg_ret_records = []

    g.asset_groups = {
        'Core全天候': ['510300.XSHG', '510500.XSHG', '510880.XSHG', '511260.XSHG', '511010.XSHG', '511270.XSHG', '159649.XSHE', '511580.XSHG', '511020.XSHG', GOLD_CODE, '513500.XSHG', '513100.XSHG', '513030.XSHG', '159201.XSHE', '513730.XSHG', '520830.XSHG'],
        'TSMOM信用商品': ['511220.XSHG', '511030.XSHG', '511090.XSHG', '159985.XSHE', '159980.XSHE', '159981.XSHE', '513520.XSHG', '513030.XSHG', '513080.XSHG', '513530.XSHG', '161226.XSHE', '501018.XSHG', '161129.XSHE', '164824.XSHE', '508056.XSHG', '180101.XSHE'],
        '行业HRP轮动': list(dict.fromkeys(SECTOR_POOL_BASE + SECTOR_POOL_DIV_REIT_CLEAN + SECTOR_POOL_ORTHO_HK + SECTOR_POOL_PANORAMIC_EXTRA + SECTOR_POOL_PHASE3_EXTRA + SECTOR_POOL_EM_PHASE3 + SECTOR_POOL_EM_ENERGY)),
        '短融现金池': ['511360.XSHG', '511880.XSHG'],
    }

    _apply_cost_settings()
    run_monthly(on_monthly, monthday=1, time='open')
    run_weekly(on_weekly, weekday=1, time='open')


def process_initialize(context):
    _apply_cost_settings()


def _apply_cost_settings():
    mult = float(getattr(g, 'cost_stress_mult', 1.0))
    if abs(mult - 1.0) < 1e-9 and hasattr(g, 'cost_mult'):
        mult = float(getattr(g, 'cost_mult', 1.0))
    mult = max(0.1, mult)
    set_slippage(PriceRelatedSlippage(0.001 * mult), type='fund')
    set_order_cost(
        OrderCost(
            open_tax=0,
            close_tax=0,
            open_commission=0.0001 * mult,
            close_commission=0.0001 * mult,
            min_commission=0.1 * mult,
        ),
        type='fund',
    )


def _is_tradable(cur, code):
    try:
        u = cur[code]
        return (not u.paused) and bool(u.last_price) and np.isfinite(u.last_price) and float(u.last_price) > 0
    except Exception:
        return False


def _resolve_t2_trade_date(prev_date):
    try:
        tds = list(get_trade_days(end_date=prev_date, count=2))
        if len(tds) >= 2:
            return tds[0]
    except Exception:
        pass
    return prev_date - datetime.timedelta(days=3)


def _get_t2_premium_map(context, codes):
    """Exact T-2 trading-day premium lookup for cross-tz QDII (and T-1 for domestic), unified across local & JQ cloud."""
    out = {}
    t2_date = None
    for c in codes:
        if c not in PREMIUM_GUARD_CODES:
            continue
        is_tz = c.startswith(CROSS_TZ_QDII_PREFIXES)
        if is_tz and t2_date is None:
            t2_date = _resolve_t2_trade_date(context.previous_date)
        query_end = t2_date if is_tz else context.previous_date
        try:
            df = get_extras('premium_rate', [c], end_date=query_end, count=3, df=True)
            if df is not None and not df.empty and c in df.columns:
                ser = df[c].dropna()
                if len(ser) >= 1:
                    out[c] = float(ser.iloc[-1])
                    continue
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] get_extras(premium_rate) failed for {c}: {e}')
            except Exception:
                pass
        # Unified fallback via unit_net_value / close (both cross-tz T-2 and domestic T-1)
        try:
            nav = get_extras('unit_net_value', [c], end_date=query_end, count=5, df=True)
            if nav is not None and not nav.empty and c in nav.columns:
                sn = nav[c].dropna()
                if len(sn) > 0:
                    px = get_price(c, end_date=sn.index[-1], count=1, fields=['close'], fq=None)
                    if px is not None and not px.empty:
                        cv = float(px['close'].iloc[-1])
                        nv = float(sn.iloc[-1])
                        if nv > 0 and np.isfinite(cv):
                            out[c] = (cv / nv - 1.0) * 100.0
        except Exception as e:
            try:
                log.warn(f'[PREMIUM_GUARD] unit_net_value fallback failed for {c}: {e}')
            except Exception:
                pass
    return out


def _pick_shield(cur):
    for sc in SHIELD_CANDIDATES:
        if _is_tradable(cur, sc):
            return sc
    return None


def _is_above_ma60(code):
    df = attribute_history(code, 65, '1d', ['close'], skip_paused=True, df=True)
    if df is not None and len(df) >= 60:
        c = df['close'].dropna().astype(float)
        if len(c) >= 60:
            return bool(float(c.iloc[-1]) > float(c.iloc[-60:].mean()))
    return False


def _pick_bond_park_from_series(bond_series_map):
    best_code = None
    best_sh = -1e9
    for code, closes in bond_series_map.items():
        if len(closes) < 62:
            continue
        if float(closes.iloc[-1]) <= float(closes.iloc[-60:].mean()):
            continue
        r60 = float(closes.iloc[-1] / closes.iloc[-61] - 1.0)
        rets = closes.pct_change().dropna().iloc[-60:]
        vol = max(float(rets.std() * np.sqrt(252.0)), 0.015) if len(rets) >= 20 else 0.05
        sh = r60 / vol
        if sh > best_sh:
            best_sh = sh
            best_code = code
    return best_code


def _resolve_sector_park(rem, park_mode, treasury_ok, gold_ok):
    pmode = str(park_mode).lower()
    t_share = 0.0
    g_share = 0.0
    if rem <= 0.10:
        return 0.0, 0.0, rem
    if pmode == 'treasury_blend':
        if treasury_ok:
            t_share = rem * 0.50
    elif pmode in ('allweather_blend', 'allweather_dyn_bond', 'allweather_dyn_credit'):
        if treasury_ok:
            t_share = rem * 0.40
        if gold_ok:
            g_share = rem * 0.20
    return t_share, g_share, max(0.0, rem - t_share - g_share)


def _calc_fast_exit_mult(closes, fast_ma_win=0):
    fw = int(fast_ma_win or 0)
    if fw <= 0 or closes is None or len(closes) < fw:
        return 1.0
    return 0.50 if float(closes.iloc[-1]) < float(closes.iloc[-fw:].mean()) else 1.0


def _calc_vol_shock_mult(mkt_closes, mode='none', thresh=1.20, floor=0.45):
    m = str(mode).lower()
    if m == 'none' or mkt_closes is None or len(mkt_closes) < 122:
        return 1.0
    rets = mkt_closes.pct_change().dropna()
    if len(rets) < 120:
        return 1.0
    v120 = max(float(rets.iloc[-120:].std() * np.sqrt(252.0)), 0.08)
    if m == 'downside_vol_ratio':
        neg20 = np.minimum(rets.iloc[-20:].values, 0.0)
        v20 = float(np.sqrt(2.0 * np.mean(neg20 ** 2) * 252.0))
    else:
        v20 = float(rets.iloc[-20:].std() * np.sqrt(252.0))
    ratio = v20 / v120
    if ratio <= float(thresh):
        return 1.0
    return float(max(float(floor), min(1.0, float(thresh) / ratio)))


def _ewma_cov_ann(mat, halflife=20.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    mu = np.sum(mat * w[:, None], axis=0, keepdims=True)
    xc = mat - mu
    cov = (xc * w[:, None]).T @ xc
    return cov * 244.0


def _downside_ewma_cov_ann(mat, halflife=20.0):
    t, _ = mat.shape
    alpha = 1.0 - np.exp(-np.log(2.0) / max(1.0, float(halflife)))
    w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
    w /= w.sum()
    neg = np.minimum(mat, 0.0)
    cov_dn = 2.0 * ((neg * w[:, None]).T @ neg) * 244.0
    cov_sym = _ewma_cov_ann(mat, halflife=halflife)
    cov = 0.75 * cov_dn + 0.25 * cov_sym
    cov = 0.5 * (cov + cov.T)
    vals, vecs = np.linalg.eigh(cov)
    vals = np.maximum(vals, 1e-6)
    return (vecs * vals) @ vecs.T


def _calc_vol_ann(rets, vol_win, vol_mode):
    tail = rets.iloc[-vol_win:].values
    mode = str(vol_mode).lower()
    if mode in ('ewma30', 'downside_ewma30'):
        t = len(tail)
        alpha = 1.0 - np.exp(-np.log(2.0) / 30.0)
        w = (1.0 - alpha) ** np.arange(t - 1, -1, -1, dtype=float)
        w /= w.sum()
        if mode == 'downside_ewma30':
            neg = np.minimum(tail, 0.0)
            var = 2.0 * float(np.sum(w * (neg ** 2)))
            mu = float(np.sum(w * tail))
            sym_var = float(np.sum(w * (tail - mu) ** 2))
            var = max(var, 0.30 * sym_var)
        else:
            mu = float(np.sum(w * tail))
            var = float(np.sum(w * (tail - mu) ** 2))
        return max(float(np.sqrt(max(var, 0.0) * 252.0)), 0.025)
    return max(float(np.std(tail, ddof=1) * np.sqrt(252.0)), 0.025)


def _calc_info_discreteness_mult(rets, win=60, strength=0.35):
    r = rets.iloc[-max(20, int(win)):]
    if len(r) < 20:
        return 1.0
    arr = r.values
    cum_ret = float(np.prod(1.0 + arr) - 1.0)
    sgn = 1.0 if cum_ret > 0.0 else (-1.0 if cum_ret < 0.0 else 0.0)
    if sgn == 0.0:
        return 1.0
    frac_neg = float(np.mean(arr < 0.0))
    frac_pos = float(np.mean(arr > 0.0))
    id_val = sgn * (frac_neg - frac_pos)
    return float(np.clip(1.0 - float(strength) * id_val, 0.65, 1.35))


def _calc_trend_score(closes, windows, vol_ann, trend_mode, cash_closes=None, trend_excess_mode='raw'):
    use_ex_cash = str(trend_excess_mode).lower() == 'excess_cash'
    sig_vals = []
    pos_flags = []
    sh_vals = []
    for w in windows:
        if len(closes) > w and closes.iloc[-1 - w] > 0:
            r_w = float(closes.iloc[-1] / closes.iloc[-1 - w] - 1.0)
            if use_ex_cash and cash_closes is not None and len(cash_closes) > w and cash_closes.iloc[-1 - w] > 0:
                rf_w = float(cash_closes.iloc[-1] / cash_closes.iloc[-1 - w] - 1.0)
                r_w -= rf_w
            z_w = r_w / max(vol_ann * np.sqrt(w / 252.0), 0.02)
            s_w = float(np.clip(z_w / 1.5, 0.0, 1.0)) if r_w > 0.0 else 0.0
            sig_vals.append(s_w)
            pos_flags.append(1.0 if r_w > 0.0 else 0.0)
            sh_vals.append(z_w)
    if not sig_vals:
        return 0.0, 0.0
    base = float(np.mean(sig_vals))
    if str(trend_mode).lower() == 'dual_speed_agree':
        agree = float(np.mean(pos_flags))
        if agree >= 0.99:
            score = min(1.0, base * 1.15)
        elif agree < 0.75:
            score = base * max(0.35, agree)
        else:
            score = base
    else:
        score = base
    return score, float(np.mean(sh_vals))


def _passes_bond_cash_hurdle(bond_closes, cash_closes, hurdle_win=48):
    hw = max(20, int(hurdle_win))
    if cash_closes is None or len(cash_closes) <= hw or cash_closes.iloc[-1 - hw] <= 0:
        return True
    if bond_closes is None or len(bond_closes) <= hw or bond_closes.iloc[-1 - hw] <= 0:
        return False
    cash_r = float(cash_closes.iloc[-1] / cash_closes.iloc[-1 - hw] - 1.0)
    bond_r = float(bond_closes.iloc[-1] / bond_closes.iloc[-1 - hw] - 1.0)
    return bond_r > cash_r + 0.001


def _select_best_bond_from_series(
    series_map,
    windows,
    vol_win,
    vol_mode,
    trend_mode,
    cash_closes=None,
    hurdle_mode='none',
    hurdle_win=48,
    trend_excess_mode='raw',
):
    use_hurdle = str(hurdle_mode).lower() == 'excess_short_bond'
    best_code = None
    best_sh = -1e9
    for code, closes in series_map.items():
        rets = closes.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        if use_hurdle and not _passes_bond_cash_hurdle(closes, cash_closes, hurdle_win=hurdle_win):
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        sc, raw_sh = _calc_trend_score(
            closes,
            windows,
            vol_ann,
            trend_mode,
            cash_closes=cash_closes,
            trend_excess_mode=trend_excess_mode,
        )
        if use_hurdle and sc <= 0.0:
            continue
        if raw_sh > best_sh:
            best_sh = raw_sh
            best_code = code
    return best_code


def _asset_cluster(code):
    if code in BOND_CODE_SET:
        return 'bond'
    if code in CN_EQUITY_CODES:
        return 'cn'
    if code in COMM_GOLD_CODES:
        return 'comm'
    if code in FX_QDII_CODES:
        return 'fx'
    if code in REIT_CODES:
        return 'reit'
    return 'other'


def _pick_top_k_with_cluster_caps(
    pos_cands,
    sharpe_ranks,
    top_k,
    max_bond_slots=0,
    max_cn_slots=0,
    max_comm_slots=0,
    max_fx_slots=0,
    max_reit_slots=0,
):
    ordered = sorted(pos_cands, key=lambda c: sharpe_ranks.get(c, 0.0), reverse=True)
    if top_k <= 0:
        return set(ordered)
    caps = {
        'bond': int(max_bond_slots or 0),
        'cn': int(max_cn_slots or 0),
        'comm': int(max_comm_slots or 0),
        'fx': int(max_fx_slots or 0),
        'reit': int(max_reit_slots or 0),
    }
    if all(v <= 0 for v in caps.values()):
        return set(ordered[:top_k])
    picked = []
    counts = {'bond': 0, 'cn': 0, 'comm': 0, 'fx': 0, 'reit': 0, 'other': 0}
    for c in ordered:
        if len(picked) >= top_k:
            break
        cl = _asset_cluster(c)
        cap_c = caps.get(cl, 0)
        if cap_c > 0 and counts.get(cl, 0) >= cap_c:
            continue
        counts[cl] = counts.get(cl, 0) + 1
        picked.append(c)
    return set(picked)


def _calc_ulcer_vec(rets_df):
    ulcer_vals = []
    for c in rets_df.columns:
        r = rets_df[c].values
        nav = np.cumprod(1.0 + r)
        peaks = np.maximum.accumulate(nav)
        dd = (nav / peaks) - 1.0
        ui = max(0.002, float(np.sqrt(np.mean(dd * dd))))
        ulcer_vals.append(ui)
    return np.asarray(ulcer_vals, dtype=float)


def _solve_core_hrp_from_rets(rets_df, ewma_weight=0.60, ewma_halflife=36.0, alloc_mode='hrp_cvar_tilt', cvar_tilt_alpha=0.45):
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    w_ew = float(np.clip(float(ewma_weight), 0.0, 1.0))
    if w_ew > 0.0:
        cov_ew = ewma_cov(rets_df.values, halflife=float(ewma_halflife), annualize=244.0)
        cov_mat = (1.0 - w_ew) * cov_lw + w_ew * cov_ew
    else:
        cov_mat = cov_lw
    w_hrp = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    am = str(alloc_mode).lower()
    if am in ('hrp_cvar_tilt', 'hrp_cvar_ulcer_tilt') and len(rets_df) >= 20:
        alpha = float(np.clip(float(cvar_tilt_alpha), 0.0, 0.8))
        cvar_vals = []
        for c in rets_df.columns:
            arr = np.sort(rets_df[c].values)
            k = max(2, int(np.ceil(0.05 * len(arr))))
            cvar_vals.append(max(0.0015, float(-np.mean(arr[:k]))))
        inv_cvar = 1.0 / np.clip(np.asarray(cvar_vals, dtype=float), 0.0015, None)
        rel_safety = inv_cvar / np.mean(inv_cvar)
        if am == 'hrp_cvar_ulcer_tilt':
            ulcer_v = _calc_ulcer_vec(rets_df)
            inv_ulc = 1.0 / np.clip(ulcer_v, 0.002, None)
            rel_ulc = inv_ulc / np.mean(inv_ulc)
            rel_safety = 0.60 * rel_safety + 0.40 * rel_ulc
        w_tail = w_hrp * np.clip(rel_safety, 0.55, 1.45)
        if np.sum(w_tail) > 0:
            w_tail /= np.sum(w_tail)
            w_hrp = (1.0 - alpha) * w_hrp + alpha * w_tail
            w_hrp /= np.sum(w_hrp)
    return w_hrp


def _compute_core_soft_absorption_trim(
    rets_full,
    corr_win=60,
    z_win=252,
    z_thresh=1.35,
    soft_floor=0.74,
    hard_floor=0.85,
    exclude_commodities=True,
    corr_gate=0.0,
    ar_subset='all',
):
    if rets_full is None or rets_full.empty:
        return 0.0, 0.0, 0.0
    sub = rets_full
    keep_cols = list(rets_full.columns)
    if str(ar_subset).lower() == 'risk_on':
        keep_cols = [c for c in keep_cols if c not in DEFENSIVE_KEEP_CODES]
    if exclude_commodities:
        keep_cols = [c for c in keep_cols if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
    if len(keep_cols) >= 3:
        sub = rets_full[keep_cols]
    if sub.shape[1] < 3 or len(sub) < int(corr_win) + 5:
        return 0.0, 0.0, 0.0
    ab = compute_cross_asset_absorption(
        sub.iloc[-(int(z_win) + int(corr_win) + 5):],
        corr_win=int(corr_win),
        z_win=int(z_win),
        min_assets=3,
    )
    if ab is None or ab.empty:
        return 0.0, 0.0, 0.0
    ar_v = ab['absorption_ratio'].iloc[-1]
    z_v = ab['absorption_zscore'].iloc[-1]
    c_v = ab['mean_pairwise_corr'].iloc[-1]
    ar_f = float(ar_v) if np.isfinite(ar_v) else 0.0
    z_f = float(z_v) if np.isfinite(z_v) else 0.0
    c_f = float(c_v) if np.isfinite(c_v) else 0.0
    trim = 0.0
    if np.isfinite(ar_v) and ar_f >= float(soft_floor):
        span = max(0.02, float(hard_floor) - float(soft_floor))
        sev = float(np.clip((ar_f - float(soft_floor)) / span, 0.0, 1.0))
        trim = max(trim, 0.15 + 0.20 * sev)
    corr_ok = (float(corr_gate) <= 0.0) or (np.isfinite(c_v) and c_f >= float(corr_gate))
    if corr_ok and np.isfinite(z_v) and z_f >= float(z_thresh):
        trim = max(trim, 0.25)
    return trim, ar_f, z_f


def _calc_cvar95_matrix(mat):
    cvar_vals = []
    for j in range(mat.shape[1]):
        arr = np.sort(mat[:, j])
        k = max(2, int(np.ceil(0.05 * len(arr))))
        es = float(np.mean(arr[:k])) if len(arr) > 0 else 0.0
        cvar_vals.append(max(0.002, abs(min(0.0, es))))
    return np.asarray(cvar_vals, dtype=float)


def _solve_sector_hrp_weights(rets_df, hrp_cov_mode='lw_downside20', alloc_mode='hrp'):
    cols = list(rets_df.columns)
    if not cols:
        return {}
    if len(cols) == 1:
        return {cols[0]: 1.0}
    cov_lw = ledoit_wolf_cov(rets_df.values, annualize=244.0)
    hmode = str(hrp_cov_mode).lower()
    if hmode == 'lw_downside20' and len(rets_df) >= 12:
        cov_dn = _downside_ewma_cov_ann(rets_df.values, halflife=20.0)
        cov_mat = 0.5 * cov_lw + 0.5 * cov_dn
    elif hmode == 'lw_ewma20' and len(rets_df) >= 12:
        cov_ew = _ewma_cov_ann(rets_df.values, halflife=20.0)
        cov_mat = 0.5 * cov_lw + 0.5 * cov_ew
    else:
        cov_mat = cov_lw
    w_arr = hierarchical_risk_parity_hrp(cov_mat, is_cov=True)
    if str(alloc_mode).lower() == 'hrp_cvar_tilt' and len(rets_df) >= 20:
        cvar_v = _calc_cvar95_matrix(rets_df.values)
        inv_cvar = 1.0 / np.clip(cvar_v, 0.002, None)
        rel_safety = inv_cvar / np.mean(inv_cvar)
        w_tail = w_arr * np.clip(rel_safety, 0.55, 1.45)
        if np.sum(w_tail) > 0:
            w_tail /= np.sum(w_tail)
            w_arr = 0.65 * w_arr + 0.35 * w_tail
            w_arr /= np.sum(w_arr)
    return {c: float(w) for c, w in zip(cols, w_arr)}


def _solve_tsmom_erc_weights(rets_map, scores, cn_tilt, max_single):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}
    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    budgets = []
    for c in act_codes:
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        budgets.append(max(1e-4, float(scores[c]) * mult))
    w_erc = risk_parity_erc(cov_ann, risk_budget=budgets)
    return {c: min(max_single, float(w)) for c, w in zip(act_codes, w_erc)}


def _solve_tsmom_hrp_weights(rets_map, scores, cn_tilt, max_single, cvar_tilt=False):
    act_codes = [c for c, sc in scores.items() if sc > 0.0 and c in rets_map]
    if not act_codes:
        return {}
    if len(act_codes) == 1:
        c0 = act_codes[0]
        return {c0: min(max_single, float(scores[c0]))}
    mat = np.column_stack([rets_map[c] for c in act_codes])
    cov_ann = ledoit_wolf_cov(mat, annualize=244.0)
    w_hrp = hierarchical_risk_parity_hrp(cov_ann, is_cov=True)
    if cvar_tilt and len(mat) >= 20:
        cvar_v = _calc_cvar95_matrix(mat)
        inv_cvar = 1.0 / np.clip(cvar_v, 0.002, None)
        rel_safety = inv_cvar / np.mean(inv_cvar)
        w_tail = w_hrp * np.clip(rel_safety, 0.55, 1.45)
        if np.sum(w_tail) > 0:
            w_tail /= np.sum(w_tail)
            w_hrp = 0.65 * w_hrp + 0.35 * w_tail
            w_hrp /= np.sum(w_hrp)
    tilted = []
    for c, wh in zip(act_codes, w_hrp):
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        tilted.append(max(1e-6, float(wh) * float(scores[c]) * mult))
    tot = sum(tilted)
    if tot <= 0:
        return {}
    return {c: min(max_single, float(t / tot)) for c, t in zip(act_codes, tilted)}


def _cap_core_bonds(tgt, max_rate=0.29, max_credit=0.16, max_total=0.38):
    excess = 0.0
    rate_sum = sum(tgt.get(c, 0.0) for c in RATE_BOND_CODES)
    if rate_sum > max_rate and rate_sum > 1e-9:
        sc = max_rate / rate_sum
        excess += (rate_sum - max_rate)
        for c in list(tgt.keys()):
            if c in RATE_BOND_CODES:
                tgt[c] *= sc
    cred_sum = sum(tgt.get(c, 0.0) for c in CREDIT_BOND_CODES)
    if cred_sum > max_credit and cred_sum > 1e-9:
        sc = max_credit / cred_sum
        excess += (cred_sum - max_credit)
        for c in list(tgt.keys()):
            if c in CREDIT_BOND_CODES:
                tgt[c] *= sc
    tot_b = sum(tgt.get(c, 0.0) for c in LONG_BOND_CODES)
    if tot_b > max_total and tot_b > 1e-9:
        sc = max_total / tot_b
        excess += (tot_b - max_total)
        for c in list(tgt.keys()):
            if c in LONG_BOND_CODES:
                tgt[c] *= sc
    return excess


def _reinvest_core_excess(tgt, excess_b, reinvest_frac, prem_map=None, soft_cap=3.0, corr_triggered=False):
    if excess_b <= 1e-9:
        return 0.0
    if corr_triggered or reinvest_frac <= 1e-9:
        return excess_b
    pm = prem_map or {}
    elig = [
        c for c, w in tgt.items()
        if w > 1e-6
        and c not in LONG_BOND_CODES
        and c not in SHIELD_CANDIDATES
        and float(pm.get(c, 0.0)) < float(soft_cap)
    ]
    elig_sum = sum(tgt[c] for c in elig)
    if elig_sum <= 1e-9:
        return excess_b
    reinv = float(excess_b) * float(np.clip(reinvest_frac, 0.0, 1.0))
    for c in elig:
        tgt[c] += reinv * (tgt[c] / elig_sum)
    return max(0.0, float(excess_b) - reinv)


def _is_confirmed_bond_bear(rate_closes, switch_ma=120, r60_thresh=-0.005):
    ma_n = int(switch_ma)
    if rate_closes is None or len(rate_closes) < max(ma_n, 62):
        return False
    below_ma = float(rate_closes.iloc[-1]) <= float(rate_closes.iloc[-ma_n:].mean())
    r60 = float(rate_closes.iloc[-1] / rate_closes.iloc[-61] - 1.0)
    return bool(below_ma and r60 < float(r60_thresh))


def _update_realized_leg_history(context):
    need_track = bool(getattr(g, 'leg_absorption_guard', False)) or (str(getattr(g, 'leg_tilt_mode', 'none')).lower() != 'none')
    if not need_track:
        return
    prev_dt = context.previous_date
    if prev_dt is None:
        return
    last_dt = getattr(g, '_last_leg_track_date', None)
    if last_dt is None:
        g._last_leg_track_date = prev_dt
        return
    if last_dt >= prev_dt:
        return

    all_codes = sorted(set(g.core_targets.keys()) | set(g.tsmom_targets.keys()) | set(g.sector_targets.keys()))
    if not all_codes:
        g._last_leg_track_date = prev_dt
        return

    delta_days = max(20, (prev_dt - last_dt).days + 12)
    px_map = {}
    for c in all_codes:
        df = attribute_history(c, delta_days, '1d', ['close'], skip_paused=True, df=True)
        if df is not None and len(df) >= 2:
            s = df['close'].dropna().astype(float)
            if len(s) >= 2:
                px_map[c] = s

    if not px_map:
        g._last_leg_track_date = prev_dt
        return

    px_df = pd.DataFrame(px_map).sort_index()
    rets_df = px_df.pct_change().fillna(0.0)
    mask = (rets_df.index > pd.Timestamp(last_dt)) & (rets_df.index <= pd.Timestamp(prev_dt))
    sub = rets_df.loc[mask]
    for dt_idx, row in sub.iterrows():
        rc = sum(float(w) * float(row.get(c, 0.0)) for c, w in g.core_targets.items())
        rt = sum(float(w) * float(row.get(c, 0.0)) for c, w in g.tsmom_targets.items())
        rs = sum(float(w) * float(row.get(c, 0.0)) for c, w in g.sector_targets.items())
        g._leg_ret_records.append((dt_idx, rc, rt, rs))

    if len(g._leg_ret_records) > 360:
        g._leg_ret_records = g._leg_ret_records[-360:]
    g._last_leg_track_date = prev_dt


def _compute_core_targets(context, cur):
    w_core = float(getattr(g, 'w_core', 0.35))
    if w_core <= 1e-6:
        g.core_targets = {}
        return

    switch_ma = max(60, int(getattr(g, 'core_bond_switch_ma', 120)))
    guard_mode = str(getattr(g, 'core_corr_guard_mode', 'downside_or_ar_soft')).lower()
    ar_corr_win = int(getattr(g, 'core_ar_corr_win', 60))
    ar_z_win = int(getattr(g, 'core_ar_z_win', 252))
    cov_win = int(getattr(g, 'core_cov_window', 86))
    fetch_bars = max(cov_win + 10, switch_ma + 10, 130)
    core_crowd_guard = bool(getattr(g, 'core_crowding_guard', False))
    core_crowd_hw = int(getattr(g, 'core_crowding_hist_win', 252))
    if guard_mode == 'downside_or_ar_soft':
        fetch_bars = max(fetch_bars, ar_corr_win + ar_z_win + 10)
    if core_crowd_guard:
        fetch_bars = max(fetch_bars, core_crowd_hw + 25)

    quad_cfg = list(CORE_QUADRANTS)
    if bool(getattr(g, 'core_include_commodity_quad', True)):
        quad_cfg.append(('抗通胀商品', 1, ['159985.XSHE', '159980.XSHE', '159981.XSHE']))
    include_cred = bool(getattr(g, 'core_include_credit_quad', True))
    if include_cred:
        quad_cfg.append(('信用城投', 1, ['511220.XSHG', '511030.XSHG']))

    opt_quads = []
    if bool(getattr(g, 'core_include_rate_ladder_only', False)):
        opt_quads.append(('纯利率久期阶梯', 2, ['511010.XSHG', '511270.XSHG', '511130.XSHG', '511060.XSHG']))
    elif bool(getattr(g, 'core_include_bond_ladder_quad', False)):
        opt_quads.append(('久期信用阶梯', 2, ['511010.XSHG', '511270.XSHG', '511030.XSHG', '511130.XSHG']))
    if bool(getattr(g, 'core_include_cdb_ladder_quad', False)):
        opt_quads.append(('国开政金债梯', 2, ['159649.XSHE', '511580.XSHG', '511020.XSHG']))
    if bool(getattr(g, 'core_include_global_polar_quad', False)):
        opt_quads.append(('欧亚港QDII', 2, ['513030.XSHG', '513520.XSHG', '513080.XSHG', '513530.XSHG', '159920.XSHE']))
    if bool(getattr(g, 'core_include_reit_quad', False)):
        opt_quads.append(('公募REITs', 1, ['508056.XSHG', '508000.XSHG', '180101.XSHE', '180201.XSHE', '180801.XSHE']))
    if bool(getattr(g, 'core_include_em_clean_quad', False)):
        opt_quads.append(('新兴印度日经', 1, ['164824.XSHE', '513880.XSHG']))
        opt_quads.append(('标普油气', 1, ['159518.XSHE']))
    elif bool(getattr(g, 'core_include_em_energy_quad', False)):
        opt_quads.append(('新兴能源', 1, ['164824.XSHE', '501018.XSHG', '161226.XSHE']))
    if bool(getattr(g, 'core_include_phase3_ortho_quad', False)):
        opt_quads.append(('自由现金流', 1, ['159201.XSHE']))
        opt_quads.append(('东盟科技', 1, ['513730.XSHG']))
        opt_quads.append(('沙特QDII', 1, ['520830.XSHG']))

    series_map = {}
    money_map = {}
    valid_codes = []
    bond_fallback = None
    flds_core = ['close', 'money'] if core_crowd_guard else ['close']
    for qname, max_picks, cands in quad_cfg:
        picked = 0
        for c in cands:
            if picked >= max_picks:
                break
            if not _is_tradable(cur, c):
                continue
            df = attribute_history(c, fetch_bars, '1d', flds_core, skip_paused=True, df=True)
            if df is None or len(df) < min(40, cov_win):
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < min(40, cov_win) or s.iloc[-1] <= 0:
                continue
            series_map[c] = s
            if core_crowd_guard and 'money' in df.columns:
                money_map[c] = df['money'].astype(float)
            valid_codes.append(c)
            if qname == '利率国债' and bond_fallback is None:
                bond_fallback = c
            picked += 1

    for _, max_picks, cands in opt_quads:
        picked = 0
        for c in cands:
            if picked >= max_picks:
                break
            if not _is_tradable(cur, c) or c in series_map:
                continue
            df = attribute_history(c, fetch_bars, '1d', flds_core, skip_paused=True, df=True)
            if df is None or len(df) < cov_win + 2:
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < cov_win + 2 or s.iloc[-1] <= 0:
                continue
            test_map = dict(series_map)
            test_map[c] = s
            if len(pd.DataFrame(test_map).dropna()) >= cov_win + 2:
                series_map[c] = s
                if core_crowd_guard and 'money' in df.columns:
                    money_map[c] = df['money'].astype(float)
                valid_codes.append(c)
                picked += 1

    if len(valid_codes) < 2:
        return

    px_df = pd.DataFrame(series_map).dropna()
    rets_full = px_df.pct_change().dropna()
    rets_df = rets_full.iloc[-cov_win:]
    rets_ar = pd.DataFrame(series_map).sort_index().pct_change(fill_method=None) if bool(getattr(g, 'core_ar_full_history', False)) else rets_full
    if len(rets_df) < 20:
        return

    w_arr = _solve_core_hrp_from_rets(
        rets_df,
        ewma_weight=getattr(g, 'core_ewma_weight', 0.60),
        ewma_halflife=getattr(g, 'core_ewma_halflife', 36.0),
        alloc_mode=getattr(g, 'core_alloc_mode', 'hrp_cvar_tilt'),
        cvar_tilt_alpha=getattr(g, 'core_cvar_tilt_alpha', 0.45),
    )
    tgt = {c: float(w) * 0.98 for c, w in zip(rets_df.columns, w_arr)}

    shield = _pick_shield(cur)
    soft_cap = float(getattr(g, 'qdii_soft_cap', 3.0))
    prem_map = _get_t2_premium_map(context, list(tgt.keys()))
    if prem_map:
        tgt = apply_qdii_premium_guard(
            tgt,
            prem_map,
            soft_cap_pct=soft_cap,
            hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
            fallback_key=bond_fallback or shield or 'CASH',
        )
        tgt.pop('CASH', None)

    excl_comm = bool(getattr(g, 'core_corr_exclude_commodities', True))
    corr_triggered = False
    if bool(getattr(g, 'core_equity_only_corr_guard', True)):
        sub_df = rets_df
        if excl_comm:
            keep_cols = [c for c in rets_df.columns if c not in COMMODITY_EXTRA_CODES and c not in CREDIT_BOND_CODES]
            if len(keep_cols) >= 3:
                sub_df = rets_df[keep_cols]
        if guard_mode in ('downside_days', 'downside_or_ar_soft'):
            eq_cols = [c for c in sub_df.columns if c not in DEFENSIVE_KEEP_CODES]
            if eq_cols:
                dn = sub_df.loc[sub_df[eq_cols].mean(axis=1) < 0.0]
                if len(dn) >= 15:
                    sub_df = dn
        avg_corr = 0.0
        corr_m = sub_df.corr().values
        n_c = corr_m.shape[0]
        if n_c >= 3:
            off_diag = [corr_m[i, j] for i in range(n_c) for j in range(i + 1, n_c) if np.isfinite(corr_m[i, j])]
            avg_corr = float(np.mean(off_diag)) if off_diag else 0.0
        base_trim = float(getattr(g, 'core_corr_trim', 0.35)) if avg_corr >= float(getattr(g, 'core_corr_thresh', 0.27)) else 0.0
        ar_trim = 0.0
        if guard_mode == 'downside_or_ar_soft':
            ar_trim, _, _ = _compute_core_soft_absorption_trim(
                rets_ar,
                corr_win=ar_corr_win,
                z_win=ar_z_win,
                z_thresh=float(getattr(g, 'core_ar_z_thresh', 1.35)),
                soft_floor=float(getattr(g, 'core_ar_soft_floor', 0.74)),
                hard_floor=float(getattr(g, 'core_ar_hard_floor', 0.85)),
                exclude_commodities=excl_comm,
                corr_gate=float(getattr(g, 'core_ar_corr_gate', 0.0)),
                ar_subset=getattr(g, 'core_ar_subset', 'all'),
            )
        eff_trim = max(base_trim, ar_trim)
        if eff_trim > 0.0:
            corr_triggered = True
            freed = 0.0
            for c in list(tgt.keys()):
                if c not in DEFENSIVE_KEEP_CODES:
                    cut = tgt[c] * eff_trim
                    tgt[c] -= cut
                    freed += cut
            if shield and freed > 0.0:
                tgt[shield] = tgt.get(shield, 0.0) + freed

    max_rate = float(getattr(g, 'core_max_long_bond', 0.29))
    max_cred = float(getattr(g, 'core_max_credit_bond', 0.16))
    max_tot = float(getattr(g, 'core_max_total_bond', 0.38))
    if include_cred:
        excess = _cap_core_bonds(tgt, max_rate=max_rate, max_credit=max_cred, max_total=max_tot)
    else:
        excess = _cap_core_bonds(tgt, max_rate=max_rate, max_credit=0.0, max_total=max_rate)

    to_shield_b = _reinvest_core_excess(
        tgt,
        excess,
        reinvest_frac=float(getattr(g, 'core_excess_reinvest_frac', 0.58)),
        prem_map=prem_map,
        soft_cap=soft_cap,
        corr_triggered=corr_triggered,
    )

    taper_excess = 0.0
    if str(getattr(g, 'core_bond_bear_mode', 'none')).lower() == 'confirmed_ma120':
        rate_s = series_map.get('511260.XSHG')
        if rate_s is None and bond_fallback:
            rate_s = series_map.get(bond_fallback)
        if _is_confirmed_bond_bear(
            rate_s,
            switch_ma=switch_ma,
            r60_thresh=float(getattr(g, 'core_bond_bear_r60_thresh', -0.005)),
        ):
            taper_excess = _cap_core_bonds(
                tgt,
                max_rate=float(getattr(g, 'core_bond_bear_rate_cap', 0.16)),
                max_credit=max_cred if include_cred else 0.0,
                max_total=float(getattr(g, 'core_bond_bear_total_cap', 0.28)),
            )

    crowd_excess = 0.0
    if core_crowd_guard and len(money_map) >= 2:
        mdf_c = pd.DataFrame(money_map).sort_index().iloc[-(core_crowd_hw + 25):]
        pct_df = compute_turnover_crowding_pct(
            mdf_c,
            short_win=20,
            hist_win=core_crowd_hw,
            min_periods=int(getattr(g, 'core_crowding_min_periods', 60)),
        )
        if pct_df is not None and not pct_df.empty:
            pth = float(getattr(g, 'core_crowding_pct_thresh', 90.0))
            cmult = float(np.clip(float(getattr(g, 'core_crowding_mult', 0.80)), 0.25, 1.0))
            last_p = pct_df.iloc[-1]
            exempt_crowd = LONG_BOND_CODES | set(SHIELD_CANDIDATES) | {CASH_PROXY}
            for c in list(tgt.keys()):
                if c in exempt_crowd:
                    continue
                pv = last_p.get(c, np.nan)
                if np.isfinite(pv) and float(pv) >= pth:
                    cut = tgt[c] * (1.0 - cmult)
                    tgt[c] -= cut
                    crowd_excess += cut

    if shield and (to_shield_b + taper_excess + crowd_excess) > 0.0:
        tgt[shield] = tgt.get(shield, 0.0) + to_shield_b + taper_excess + crowd_excess

    rem_c = max(0.0, 0.98 - sum(tgt.values()))
    if shield and rem_c > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem_c

    if g._core_inited and g.core_targets:
        cur_c = dict(g.core_targets)
        cur_c['CASH'] = max(0.0, 1.0 - sum(cur_c.values()))
        tgt_c = dict(tgt)
        tgt_c['CASH'] = max(0.0, 1.0 - sum(tgt_c.values()))
        banded = apply_no_trade_band(
            cur_c,
            tgt_c,
            abs_band=float(getattr(g, 'core_abs_band', 0.06)),
            rel_band=float(getattr(g, 'core_rel_band', 0.18)),
        )
        g.core_targets = {k: v for k, v in banded.items() if k != 'CASH'}
    else:
        g.core_targets = tgt
    g._core_inited = True


def _compute_tsmom_targets(context, cur):
    w_tsmom = float(getattr(g, 'w_tsmom', 0.40))
    if w_tsmom <= 1e-6:
        g.tsmom_targets = {}
        return

    u_mode = str(getattr(g, 'tsmom_universe_mode', 'comm11_credit')).lower()
    b_mode = str(getattr(g, 'tsmom_bond_bucket_mode', 'best_bond_single')).lower()
    hurdle_mode = str(getattr(g, 'tsmom_bond_hurdle_mode', 'excess_short_bond')).lower()
    hurdle_win = max(20, int(getattr(g, 'tsmom_bond_hurdle_win', 48)))
    trend_ex_mode = str(getattr(g, 'tsmom_trend_excess_mode', 'raw')).lower()
    windows = [int(x.strip()) for x in str(getattr(g, 'tsmom_trend_windows', '24,60,120,240')).split(',') if x.strip()]
    max_win = max(windows) if windows else 240
    vol_win = max(30, int(getattr(g, 'tsmom_vol_window', 60)))
    crowd_mode = str(getattr(g, 'tsmom_crowding_mode', 'none')).lower()
    crowd_hw = int(getattr(g, 'tsmom_crowding_hist_win', 252))
    ab_guard = bool(getattr(g, 'tsmom_absorption_guard', False))
    need_bars = max(max_win + 5, vol_win + 5, hurdle_win + 10, 75)
    if crowd_mode != 'none':
        need_bars = max(need_bars, crowd_hw + 25)
    if ab_guard:
        need_bars = max(need_bars, 320)

    vol_mode = str(getattr(g, 'tsmom_vol_mode', 'downside_ewma30')).lower()
    trend_mode = str(getattr(g, 'tsmom_trend_mode', 'dual_speed_agree')).lower()
    risk_mode = str(getattr(g, 'tsmom_risk_mode', 'erc_ortho')).lower()
    cn_tilt = float(getattr(g, 'tsmom_ortho_cn_tilt', 0.20))
    max_single = float(getattr(g, 'tsmom_max_single_weight', 0.26))

    cash_closes = None
    if (hurdle_mode == 'excess_short_bond' or trend_ex_mode == 'excess_cash') and _is_tradable(cur, CASH_PROXY):
        cdf = attribute_history(CASH_PROXY, max(need_bars, hurdle_win + 10), '1d', ['close'], skip_paused=True, df=True)
        if cdf is not None and len(cdf) >= hurdle_win + 2:
            cash_closes = cdf['close'].dropna().astype(float)

    active = []
    hist_map = {}
    money_map = {}

    if b_mode == 'best_bond_single':
        if u_mode == 'comm16_warehouse_global':
            buckets = TSMOM_BUCKETS_WAREHOUSE_GLOBAL
        elif u_mode == 'comm16_phase3_reit':
            buckets = TSMOM_BUCKETS_PHASE3_REIT
        elif u_mode == 'comm19_em_split_energy':
            buckets = TSMOM_BUCKETS_PHASE3_EM_SPLIT_ENERGY
        elif u_mode == 'comm17_phase3_em_energy':
            buckets = TSMOM_BUCKETS_PHASE3_EM_ENERGY
        elif u_mode == 'comm17_phase3_em_split':
            buckets = TSMOM_BUCKETS_PHASE3_EM_SPLIT
        elif u_mode == 'comm16_phase3_clean':
            buckets = TSMOM_BUCKETS_PHASE3_CLEAN
        elif u_mode == 'comm14_reit_india_clean':
            buckets = TSMOM_BUCKETS_REIT_INDIA_CLEAN
        elif u_mode == 'comm13_split_cb':
            buckets = TSMOM_BUCKETS_SPLIT_CB
        else:
            buckets = TSMOM_BUCKETS_NON_BOND

        bond_series = {}
        bond_money = {}
        b_pool = BOND_CANDIDATES_LADDER8 if str(getattr(g, 'tsmom_bond_pool_mode', 'v11_clean4')).lower() == 'ladder8' else BOND_CANDIDATES_CLEAN4
        for bc in b_pool:
            if not _is_tradable(cur, bc):
                continue
            df = attribute_history(bc, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 5, 65):
                continue
            s = df['close'].dropna().astype(float)
            if len(s) >= max(vol_win + 5, 65) and s.iloc[-1] > 0:
                bond_series[bc] = s
                if 'money' in df.columns:
                    bond_money[bc] = df['money'].astype(float)
        best_b = _select_best_bond_from_series(
            bond_series,
            windows,
            vol_win,
            vol_mode,
            trend_mode,
            cash_closes=cash_closes,
            hurdle_mode=hurdle_mode,
            hurdle_win=hurdle_win,
            trend_excess_mode=trend_ex_mode,
        )
        if best_b:
            active.append(best_b)
            hist_map[best_b] = bond_series[best_b]
            if best_b in bond_money:
                money_map[best_b] = bond_money[best_b]
    else:
        if u_mode == 'comm16_warehouse_global':
            buckets = TSMOM_BUCKETS_WAREHOUSE_GLOBAL + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm16_phase3_reit':
            buckets = TSMOM_BUCKETS_PHASE3_REIT + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm19_em_split_energy':
            buckets = TSMOM_BUCKETS_PHASE3_EM_SPLIT_ENERGY + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm17_phase3_em_energy':
            buckets = TSMOM_BUCKETS_PHASE3_EM_ENERGY + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm17_phase3_em_split':
            buckets = TSMOM_BUCKETS_PHASE3_EM_SPLIT + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm16_phase3_clean':
            buckets = TSMOM_BUCKETS_PHASE3_CLEAN + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm14_reit_india_clean':
            buckets = TSMOM_BUCKETS_REIT_INDIA_CLEAN + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG', '511130.XSHG'])]
        elif u_mode == 'comm13_split_cb':
            buckets = TSMOM_BUCKETS_SPLIT_CB + [('利率国债', ['511260.XSHG', '511010.XSHG']), ('信用城投', ['511220.XSHG']), ('超长国债', ['511090.XSHG'])]
        elif u_mode == 'comm11_credit':
            buckets = TSMOM_BUCKETS_CREDIT
        else:
            buckets = TSMOM_BUCKETS_COMM9

    for _, cands in buckets:
        for c in cands:
            if not _is_tradable(cur, c) or c in hist_map:
                continue
            df = attribute_history(c, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)
            if df is None or len(df) < max(vol_win + 5, 65):
                continue
            s = df['close'].dropna().astype(float)
            if len(s) < max(vol_win + 5, 65) or s.iloc[-1] <= 0:
                continue
            active.append(c)
            hist_map[c] = s
            if 'money' in df.columns:
                money_map[c] = df['money'].astype(float)
            break

    if not active:
        return

    crowd_mults = {}
    if crowd_mode != 'none' and len(money_map) >= 2:
        mdf_c = pd.DataFrame(money_map).sort_index().iloc[-(crowd_hw + 25):]
        pct_df = compute_turnover_crowding_pct(mdf_c, short_win=20, hist_win=crowd_hw, min_periods=60)
        if pct_df is not None and not pct_df.empty:
            pth = float(getattr(g, 'tsmom_crowding_pct_thresh', 90.0))
            pen = float(np.clip(float(getattr(g, 'tsmom_crowding_penalty', 0.60)), 0.20, 1.0))
            for c, val in pct_df.iloc[-1].items():
                if not np.isfinite(val):
                    crowd_mults[str(c)] = 1.0
                elif crowd_mode == 'linear_taper':
                    fv = float(val)
                    crowd_mults[str(c)] = 1.0 if fv <= 80.0 else float(1.0 - np.clip((fv - 80.0) / 20.0, 0.0, 1.0) * (1.0 - pen))
                else:
                    crowd_mults[str(c)] = pen if float(val) >= pth else 1.0

    inv_vols = {}
    scores = {}
    sharpe_ranks = {}
    rets_map = {}
    prem_map = _get_t2_premium_map(context, active)
    for c in active:
        s = hist_map[c]
        rets = s.pct_change().dropna()
        if len(rets) < vol_win:
            continue
        vol_ann = _calc_vol_ann(rets, vol_win, vol_mode)
        mult = cn_tilt if c in CN_EQUITY_CODES else 1.0
        inv_vols[c] = (1.0 / vol_ann) * mult
        rets_map[c] = rets.iloc[-vol_win:].values

        sc, raw_sh = _calc_trend_score(
            s,
            windows,
            vol_ann,
            trend_mode,
            cash_closes=cash_closes,
            trend_excess_mode=trend_ex_mode,
        )
        if hurdle_mode == 'excess_short_bond' and c in BOND_CODE_SET:
            if not _passes_bond_cash_hurdle(s, cash_closes, hurdle_win=hurdle_win):
                sc = 0.0
        cm = crowd_mults.get(c, 1.0)
        qm = _calc_info_discreteness_mult(rets, win=vol_win, strength=0.35) if str(getattr(g, 'tsmom_trend_quality_mode', 'none')).lower() == 'id_tilt' else 1.0
        sc = float(np.clip(sc * cm * qm, 0.0, 1.0))
        sharpe_ranks[c] = raw_sh * mult * cm * (qm if raw_sh > 0.0 else 1.0)
        pr = prem_map.get(c, 0.0)
        if pr >= float(getattr(g, 'qdii_hard_halt', 6.0)):
            sc = 0.0
        elif pr >= 3.0:
            sc *= 0.5
        scores[c] = sc

    if not inv_vols:
        return

    top_k = int(getattr(g, 'tsmom_select_top_k', 5) or 0)
    if top_k > 0:
        pos_cands = [c for c in inv_vols if scores.get(c, 0.0) > 0.0]
        keep_set = _pick_top_k_with_cluster_caps(
            pos_cands,
            sharpe_ranks,
            top_k,
            max_bond_slots=int(getattr(g, 'tsmom_max_bond_slots', 0) or 0),
            max_cn_slots=int(getattr(g, 'tsmom_max_cn_slots', 0) or 0),
            max_comm_slots=int(getattr(g, 'tsmom_max_comm_slots', 0) or 0),
            max_fx_slots=int(getattr(g, 'tsmom_max_fx_slots', 0) or 0),
            max_reit_slots=int(getattr(g, 'tsmom_max_reit_slots', 0) or 0),
        )
        for c in list(scores.keys()):
            if c not in keep_set:
                scores[c] = 0.0

    tot_iv = sum(inv_vols.values())
    alpha = float(np.clip(float(getattr(g, 'tsmom_concentrate_alpha', 0.50)), 0.0, 1.0))

    w_base = {c: min((inv_vols[c] / tot_iv) * scores.get(c, 0.0), max_single) for c in inv_vols}
    if risk_mode in ('hrp_budget', 'hrp_cvar_tilt'):
        w_conc = _solve_tsmom_hrp_weights(rets_map, scores, cn_tilt, max_single, cvar_tilt=(risk_mode == 'hrp_cvar_tilt'))
        act_frac = float(np.mean([1.0 if scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
        if len(w_conc) > 0 and act_frac < 0.35:
            scale_c = max(0.50, act_frac / 0.35)
            w_conc = {k: v * scale_c for k, v in w_conc.items()}
    elif risk_mode == 'erc_ortho':
        w_conc = _solve_tsmom_erc_weights(rets_map, scores, cn_tilt, max_single)
        act_frac = float(np.mean([1.0 if scores.get(c, 0.0) > 0.0 else 0.0 for c in inv_vols]))
        if len(w_conc) > 0 and act_frac < 0.35:
            scale_c = max(0.50, act_frac / 0.35)
            w_conc = {k: v * scale_c for k, v in w_conc.items()}
    else:
        act = {c: inv_vols[c] * scores.get(c, 0.0) for c in inv_vols if scores.get(c, 0.0) > 0.0}
        act_sum = sum(act.values())
        w_conc = {c: min(act.get(c, 0.0) / act_sum, max_single) for c in inv_vols} if act_sum > 0 else {c: 0.0 for c in inv_vols}

    tgt = {}
    for c in inv_vols:
        w = (1.0 - alpha) * w_base.get(c, 0.0) + alpha * w_conc.get(c, 0.0)
        if w > 0.01:
            tgt[c] = w

    tv_ann = float(getattr(g, 'tsmom_target_vol', 0.075) or 0.0)
    if ab_guard and len(hist_map) >= 3:
        ab_scale, _, _ = _compute_tsmom_causal_absorption_scale(
            hist_map,
            corr_win=60,
            z_win=252,
            z_thresh=float(getattr(g, 'tsmom_ar_z_thresh', 1.50)),
            hard_ar=float(getattr(g, 'tsmom_ar_hard_thresh', 0.65)),
            vol_scale=float(getattr(g, 'tsmom_ar_vol_scale', 0.78)),
            mode=getattr(g, 'tsmom_absorption_mode', 'hard_step'),
            ar_soft_lo=float(getattr(g, 'tsmom_ar_soft_lo', 0.46)),
            ar_subset=getattr(g, 'tsmom_ar_subset', 'all'),
        )
        tv_ann *= ab_scale

    if tv_ann > 0.0 and tgt:
        codes = list(tgt.keys())
        mat = np.column_stack([rets_map[c] for c in codes])
        cov_ann = np.cov(mat, rowvar=False) * 252.0
        wv = np.array([tgt[c] for c in codes], dtype=float)
        pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
        pvol = float(np.sqrt(max(pvar, 1e-10)))
        if pvol > tv_ann:
            sc_v = tv_ann / pvol
            tgt = {c: v * sc_v for c, v in tgt.items()}

    tot_r = sum(tgt.values())
    if tot_r > 0.98:
        sc = 0.98 / tot_r
        tgt = {c: v * sc for c, v in tgt.items()}

    rem = max(0.0, 0.98 - sum(tgt.values()))
    shield = _pick_shield(cur)
    if shield and rem > 0.01:
        tgt[shield] = tgt.get(shield, 0.0) + rem
    g.tsmom_targets = tgt


def _compute_tsmom_causal_absorption_scale(
    hist_map,
    corr_win=60,
    z_win=252,
    z_thresh=1.50,
    hard_ar=0.65,
    vol_scale=0.78,
    mode='hard_step',
    ar_soft_lo=0.46,
    ar_subset='all',
):
    sub_map = hist_map
    if str(ar_subset).lower() == 'risk_on':
        sub_map = {k: v for k, v in hist_map.items() if k not in SAFE_HAVEN_AR_EXCL}
    if len(sub_map) < 3:
        sub_map = hist_map
    if len(sub_map) < 3:
        return 1.0, 0.0, 0.0
    px_df = pd.DataFrame(sub_map).sort_index()
    ret_df = px_df.pct_change(fill_method=None).iloc[-(int(z_win) + int(corr_win) + 5):]
    ab_df = compute_cross_asset_absorption(ret_df, corr_win=int(corr_win), z_win=int(z_win), min_assets=3)
    if ab_df is None or ab_df.empty:
        return 1.0, 0.0, 0.0
    last_ar = ab_df['absorption_ratio'].iloc[-1]
    last_z = ab_df['absorption_zscore'].iloc[-1]
    ar_val = float(last_ar) if np.isfinite(last_ar) else 0.0
    z_val = float(last_z) if np.isfinite(last_z) else 0.0
    vs = float(np.clip(float(vol_scale), 0.30, 1.0))
    if str(mode).lower() == 'soft_taper':
        sc_ar = 1.0
        if np.isfinite(last_ar) and ar_val > float(ar_soft_lo):
            span = max(0.02, float(hard_ar) - float(ar_soft_lo))
            frac = float(np.clip((ar_val - float(ar_soft_lo)) / span, 0.0, 1.0))
            sc_ar = 1.0 - frac * (1.0 - vs)
        sc_z = 1.0
        z_lo = float(z_thresh) - 0.35
        if np.isfinite(last_z) and z_val > z_lo:
            frac_z = float(np.clip((z_val - z_lo) / 0.85, 0.0, 1.0))
            sc_z = 1.0 - frac_z * (1.0 - vs)
        return float(min(sc_ar, sc_z)), ar_val, z_val
    trig = (np.isfinite(last_z) and z_val >= float(z_thresh)) or (np.isfinite(last_ar) and ar_val >= float(hard_ar))
    return (vs if trig else 1.0), ar_val, z_val


def _calc_sector_absorption_mult(
    closes_map,
    corr_win=60,
    z_win=252,
    z_thresh=1.50,
    level_thresh=0.82,
    corr_thresh=0.72,
    cap_mult=0.75,
    mode='soft_taper',
    level_lo=0.72,
    corr_lo=0.58,
):
    if len(closes_map) < 3:
        return 1.0
    px_df = pd.DataFrame(closes_map).sort_index()
    ret_df = px_df.pct_change(fill_method=None).iloc[-(int(z_win) + int(corr_win) + 5):]
    ab_df = compute_cross_asset_absorption(ret_df, corr_win=int(corr_win), z_win=int(z_win), min_assets=3)
    if ab_df is None or ab_df.empty:
        return 1.0
    last_c = ab_df['mean_pairwise_corr'].iloc[-1]
    last_z = ab_df['absorption_zscore'].iloc[-1]
    last_ar = ab_df['absorption_ratio'].iloc[-1]
    cm = float(np.clip(float(cap_mult), 0.30, 1.0))
    if str(mode).lower() == 'soft_taper':
        if not np.isfinite(last_c) or float(last_c) <= float(corr_lo):
            return 1.0
        c_frac = float(np.clip((float(last_c) - float(corr_lo)) / max(0.02, float(corr_thresh) - float(corr_lo)), 0.0, 1.0))
        z_lo = float(z_thresh) - 0.50
        z_frac = float(np.clip((float(last_z) - z_lo) / max(0.20, float(z_thresh) - z_lo), 0.0, 1.0)) if np.isfinite(last_z) else 0.0
        ar_frac = float(np.clip((float(last_ar) - float(level_lo)) / max(0.02, float(level_thresh) - float(level_lo)), 0.0, 1.0)) if np.isfinite(last_ar) else 0.0
        sev = c_frac * max(z_frac, ar_frac)
        return float(1.0 - sev * (1.0 - cm))
    corr_ok = np.isfinite(last_c) and float(last_c) >= float(corr_thresh)
    z_trig = np.isfinite(last_z) and float(last_z) >= float(z_thresh)
    ar_trig = np.isfinite(last_ar) and float(last_ar) >= float(level_thresh)
    if corr_ok and (z_trig or ar_trig):
        return cm
    return 1.0


def _compute_sector_targets(context, cur):
    w_sec = float(getattr(g, 'w_sector', 0.25))
    if w_sec <= 1e-6:
        g.sector_targets = {}
        g._sector_inited = True
        return

    pool_mode = str(getattr(g, 'sector_pool_mode', 'base19')).lower()
    pool_codes = list(SECTOR_POOL_BASE)
    if pool_mode == 'base19_div_reit_clean':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN)
    elif pool_mode in ('base19_ortho_hk', 'ortho_phase3'):
        pool_codes = pool_codes + list(SECTOR_POOL_ORTHO_HK)
    elif pool_mode == 'base19_div_reit_em_clean':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_CLEAN)
    elif pool_mode == 'base19_div_reit_em_split':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_SPLIT)
    elif pool_mode == 'base19_div_reit_em_split_energy':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_SPLIT_ENERGY)
    elif pool_mode == 'base19_div_reit_em_phase3':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_PHASE3)
    elif pool_mode == 'base19_div_reit_em_energy':
        pool_codes = pool_codes + list(SECTOR_POOL_DIV_REIT_CLEAN) + list(SECTOR_POOL_EM_ENERGY)
    elif pool_mode in ('panoramic23', 'panoramic_phase3'):
        pool_codes = pool_codes + list(SECTOR_POOL_PANORAMIC_EXTRA)
    if pool_mode in ('ortho_phase3', 'panoramic_phase3'):
        pool_codes = pool_codes + list(SECTOR_POOL_PHASE3_EXTRA)
    pool_codes = list(dict.fromkeys(pool_codes))

    lb1 = max(20, int(getattr(g, 'sector_lookback', 60)))
    lb2 = int(getattr(g, 'sector_lookback2', 120) or 0)
    ma_win = max(20, int(getattr(g, 'sector_abs_ma_window', 72)))
    fast_exit_ma = int(getattr(g, 'sector_fast_exit_ma', 30) or 0)
    mkt_ma = int(getattr(g, 'sector_mkt_ma_window', 120))
    alloc_mode = str(getattr(g, 'sector_alloc_mode', 'hrp')).lower()
    hrp_cov_mode = str(getattr(g, 'sector_hrp_cov_mode', 'lw_downside20')).lower()
    vol_shock_mode = str(getattr(g, 'sector_vol_shock_mode', 'downside_vol_ratio')).lower()
    vol_shock_thresh = float(getattr(g, 'sector_vol_shock_thresh', 1.20))
    vol_shock_floor = float(getattr(g, 'sector_vol_shock_floor', 0.45))
    crowd_mode = str(getattr(g, 'sector_crowding_mode', 'turnover_taper')).lower()
    crowd_hw = int(getattr(g, 'sector_crowding_hist_win', 252))
    breadth_mode = str(getattr(g, 'sector_breadth_mode', 'none')).lower()
    park_mode = str(getattr(g, 'sector_shield_park_mode', 'allweather_dyn_bond')).lower()
    decorr_pen = float(getattr(g, 'sector_decorr_penalty', 0.20) or 0.0)

    regime_cap = 1.0
    mkt_ret_lb1 = 0.0
    mkt_ret_lb2 = 0.0
    mdf = attribute_history('000300.XSHG', max(mkt_ma + 5, lb1 + 10, lb2 + 10, 130), '1d', ['close'], skip_paused=True, df=True)
    if mdf is not None and not mdf.empty:
        mc = mdf['close'].dropna().astype(float)
        if len(mc) > lb1 and mc.iloc[-1 - lb1] > 0:
            mkt_ret_lb1 = float(mc.iloc[-1] / mc.iloc[-1 - lb1] - 1.0)
        if lb2 > 0 and len(mc) > lb2 and mc.iloc[-1 - lb2] > 0:
            mkt_ret_lb2 = float(mc.iloc[-1] / mc.iloc[-1 - lb2] - 1.0)
        if mkt_ma > 0 and len(mc) >= mkt_ma and float(mc.iloc[-1]) < float(mc.iloc[-mkt_ma:].mean()):
            regime_cap = float(getattr(g, 'sector_mkt_bear_cap', 0.50))
        shock_mult = _calc_vol_shock_mult(mc, mode=vol_shock_mode, thresh=vol_shock_thresh, floor=vol_shock_floor)
        regime_cap = max(0.30, regime_cap * shock_mult)

    sec_ab_guard = bool(getattr(g, 'sector_absorption_guard', False))
    sec_ar_cw = int(getattr(g, 'sector_ar_corr_win', 60))
    sec_ar_zw = int(getattr(g, 'sector_ar_z_win', 252))
    rows = []
    rets_40_map = {}
    rets_60_map = {}
    closes_map = {}
    money_map = {}
    need_bars = max(lb1 + 10, lb2 + 10, ma_win + 10, fast_exit_ma + 10, 80)
    if crowd_mode != 'none':
        need_bars = max(need_bars, crowd_hw + 25)
    if sec_ab_guard:
        need_bars = max(need_bars, sec_ar_cw + sec_ar_zw + 10)
    for c in pool_codes:
        if not _is_tradable(cur, c):
            continue
        df = attribute_history(c, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)
        if df is None or len(df) < max(lb1 + 2, ma_win + 2):
            continue
        s = df['close'].dropna().astype(float)
        if len(s) < max(lb1 + 2, ma_win + 2) or s.iloc[-1] <= 0:
            continue
        rets = s.pct_change().dropna()
        vlb1 = max(float(rets.iloc[-lb1:].std() * np.sqrt(252.0)), 0.05)
        v20 = max(float(rets.iloc[-20:].std() * np.sqrt(252.0)), 0.05)
        rlb1 = float(s.iloc[-1] / s.iloc[-1 - lb1] - 1.0)
        ex1 = (rlb1 - 0.5 * mkt_ret_lb1) / vlb1
        if lb2 > 0 and len(s) > lb2 and s.iloc[-1 - lb2] > 0:
            vlb2 = max(float(rets.iloc[-lb2:].std() * np.sqrt(252.0)), 0.05)
            rlb2 = float(s.iloc[-1] / s.iloc[-1 - lb2] - 1.0)
            ex2 = (rlb2 - 0.5 * mkt_ret_lb2) / vlb2
            ex_sh = 0.5 * (ex1 + ex2)
        else:
            ex_sh = ex1
        if ex_sh > 0.0 and str(getattr(g, 'sector_trend_quality_mode', 'none')).lower() == 'id_tilt':
            ex_sh *= _calc_info_discreteness_mult(rets, win=lb1, strength=0.35)
        above_ma = bool(s.iloc[-1] > float(s.iloc[-ma_win:].mean()))
        fmult = _calc_fast_exit_mult(s, fast_ma_win=fast_exit_ma)
        if 'money' in df.columns:
            money_map[c] = df['money'].astype(float)
        if sec_ab_guard:
            closes_map[c] = s
        rets_40_map[c] = rets.iloc[-40:]
        rets_60_map[c] = rets.iloc[-60:]
        rows.append({'code': c, 'excess_sharpe': ex_sh, 'vol_20': v20, 'above_ma': above_ma, 'fast_mult': fmult})

    if sec_ab_guard and len(closes_map) >= 3:
        sec_ab_mult = _calc_sector_absorption_mult(
            closes_map,
            corr_win=sec_ar_cw,
            z_win=sec_ar_zw,
            z_thresh=float(getattr(g, 'sector_ar_z_thresh', 1.50)),
            level_thresh=float(getattr(g, 'sector_ar_level_thresh', 0.82)),
            corr_thresh=float(getattr(g, 'sector_ar_corr_thresh', 0.72)),
            cap_mult=float(getattr(g, 'sector_ar_cap_mult', 0.75)),
            mode=getattr(g, 'sector_absorption_mode', 'soft_taper'),
            level_lo=float(getattr(g, 'sector_ar_level_lo', 0.72)),
            corr_lo=float(getattr(g, 'sector_ar_corr_lo', 0.58)),
        )
        regime_cap = max(0.30, regime_cap * sec_ab_mult)

    crowd_wt_map = {}
    if crowd_mode != 'none' and len(money_map) >= 2:
        mdf_c = pd.DataFrame(money_map).sort_index().iloc[-(crowd_hw + 25):]
        pct_df = compute_turnover_crowding_pct(
            mdf_c,
            short_win=20,
            hist_win=crowd_hw,
            min_periods=int(getattr(g, 'sector_crowding_min_periods', 60)),
        )
        if pct_df is not None and not pct_df.empty:
            pct_th = float(getattr(g, 'sector_crowding_pct_thresh', 90.0))
            cmult = float(getattr(g, 'sector_crowding_mult', 0.65))
            last_p = pct_df.iloc[-1]
            for r in rows:
                pv = last_p.get(r['code'], np.nan)
                if not np.isfinite(pv):
                    crowd_wt_map[r['code']] = 1.0
                    continue
                fp = float(pv)
                if crowd_mode == 'linear_taper':
                    if fp <= 80.0:
                        mval = 1.0
                    else:
                        frac = float(np.clip((fp - 80.0) / 20.0, 0.0, 1.0))
                        mval = float(1.0 - frac * (1.0 - cmult))
                else:
                    mval = cmult if fp >= pct_th else 1.0
                r['excess_sharpe'] *= mval
                crowd_wt_map[r['code']] = mval

    tgt = {}
    if rows:
        fdf = pd.DataFrame(rows).set_index('code')
        sched = str(getattr(g, 'sector_rebal_schedule', 'iso_even')).lower()
        hold_bonus = float(getattr(g, 'sector_hold_bonus', 0.15) or 0.0)
        if sched == 'weekly_hysteresis' and hold_bonus > 0.0:
            exempt_sec = set(BOND_CODE_SET) | set(SHIELD_CANDIDATES) | {GOLD_CODE, CASH_PROXY}
            held_sec = (
                {c for c, wt in getattr(g, 'sector_targets', {}).items() if wt > 0.01}
                | {c for c, pos in context.portfolio.positions.items() if pos.total_amount > 0}
            ) - exempt_sec
            for c in fdf.index:
                if c in held_sec and bool(fdf.loc[c, 'above_ma']) and float(fdf.loc[c, 'excess_sharpe']) > 0.0:
                    fdf.loc[c, 'excess_sharpe'] = float(fdf.loc[c, 'excess_sharpe']) + hold_bonus
        top_k = max(1, int(getattr(g, 'sector_top_k', 3)))
        pool = fdf[(fdf['above_ma']) & (fdf['excess_sharpe'] > 0.0)].sort_values('excess_sharpe', ascending=False)
        if decorr_pen > 0.0 and len(pool) > 1:
            r60_df = pd.DataFrame({c: rets_60_map[c] for c in pool.index if c in rets_60_map}).dropna()
            corr_df = r60_df.corr() if len(r60_df) >= 20 else pd.DataFrame()
            picked = []
            rem_codes = list(pool.index)
            while rem_codes and len(picked) < top_k:
                if not picked or corr_df.empty:
                    best = rem_codes[0]
                else:
                    best = None
                    best_val = -1e9
                    for c in rem_codes:
                        base_sc = float(pool.loc[c, 'excess_sharpe'])
                        if c in corr_df.index:
                            max_c = max(float(corr_df.loc[c, p]) for p in picked if p in corr_df.columns) if any(p in corr_df.columns for p in picked) else 0.0
                        else:
                            max_c = 0.0
                        adj = base_sc - decorr_pen * max(0.0, max_c)
                        if adj > best_val:
                            best_val = adj
                            best = c
                picked.append(best)
                rem_codes.remove(best)
            cands = pool.loc[picked]
        else:
            cands = pool.head(top_k)

        breadth_mult = 1.0
        if breadth_mode == 'sqrt_slot':
            breadth_mult = float(np.sqrt(min(1.0, len(cands) / float(top_k))))

        vol_cap = float(getattr(g, 'sector_vol_cap', 0.16))
        if not cands.empty:
            if alloc_mode in ('hrp', 'hrp_cvar_tilt') and len(cands) >= 2:
                r60_sub = pd.DataFrame({c: rets_60_map[c] for c in cands.index if c in rets_60_map}).dropna()
                if len(r60_sub) >= 20:
                    bw = pd.Series(_solve_sector_hrp_weights(r60_sub, hrp_cov_mode=hrp_cov_mode, alloc_mode=alloc_mode))
                else:
                    iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                    bw = iv / iv.sum()
            else:
                iv = 1.0 / cands['vol_20'].clip(lower=0.08)
                bw = iv / iv.sum()

            for c, b in bw.items():
                sc = min(1.0, vol_cap / float(cands.loc[c, 'vol_20'])) if vol_cap > 0 else 1.0
                fm = float(cands.loc[c, 'fast_mult'])
                cm = crowd_wt_map.get(c, 1.0)
                tgt[c] = float(b) * sc * regime_cap * breadth_mult * fm * cm

    port_vol_cap = float(getattr(g, 'sector_port_vol_cap', 0.08) or 0.0)
    cov_mode = str(getattr(g, 'sector_cov_mode', 'ewma20')).lower()
    if port_vol_cap > 0.0 and tgt:
        pick_codes = [c for c in tgt if c in rets_40_map]
        if pick_codes:
            rmat = pd.DataFrame({c: rets_40_map[c] for c in pick_codes}).dropna()
            if cov_mode != 'ewma20':
                rmat = rmat.iloc[-20:]
            if len(rmat) >= 12:
                wv = np.array([tgt[c] for c in pick_codes], dtype=float)
                if cov_mode == 'ewma20':
                    cov_ann = _ewma_cov_ann(rmat.values, halflife=20.0)
                else:
                    cov_ann = np.cov(rmat.values, rowvar=False) * 244.0
                pvar = float(wv @ cov_ann @ wv) if cov_ann.ndim == 2 else float(cov_ann) * float(wv[0] ** 2)
                pvol = float(np.sqrt(max(pvar, 1e-10)))
                if pvol > port_vol_cap:
                    sc = port_vol_cap / pvol
                    tgt = {c: v * sc for c, v in tgt.items()}

    if tgt:
        prem_sec = _get_t2_premium_map(context, list(tgt.keys()))
        if prem_sec:
            tgt = apply_qdii_premium_guard(
                tgt,
                prem_sec,
                soft_cap_pct=float(getattr(g, 'qdii_soft_cap', 3.0)),
                hard_halt_pct=float(getattr(g, 'qdii_hard_halt', 6.0)),
                fallback_key='CASH',
            )
            tgt.pop('CASH', None)

    rem = max(0.0, 0.98 - sum(tgt.values()))
    shield = _pick_shield(cur)
    if rem > 0.01:
        bond_park_code = TREASURY_CODE
        if park_mode in ('allweather_dyn_bond', 'allweather_dyn_credit'):
            pb_mode = str(getattr(g, 'sector_park_bond_mode', 'dyn2')).lower()
            if park_mode == 'allweather_dyn_credit' or pb_mode == 'credit7':
                bcands = BOND_PARK_EXT
            elif pb_mode == 'dyn3_cdb':
                bcands = (TREASURY_CODE, LONG30_CODE, '511580.XSHG', '159649.XSHE')
            elif pb_mode == 'dyn4':
                bcands = (TREASURY_CODE, LONG30_CODE, '511010.XSHG', '511220.XSHG')
            else:
                bcands = (TREASURY_CODE, LONG30_CODE)
            bmap = {}
            for bc in bcands:
                if _is_tradable(cur, bc):
                    bdf = attribute_history(bc, 65, '1d', ['close'], skip_paused=True, df=True)
                    if bdf is not None and len(bdf) >= 62:
                        bc_s = bdf['close'].dropna().astype(float)
                        if len(bc_s) >= 62:
                            bmap[bc] = bc_s
            picked_b = _pick_bond_park_from_series(bmap)
            t_ok = picked_b is not None
            if picked_b:
                bond_park_code = picked_b
        elif park_mode in ('treasury_blend', 'allweather_blend'):
            t_ok = _is_tradable(cur, TREASURY_CODE) and _is_above_ma60(TREASURY_CODE)
        else:
            t_ok = False

        g_ok = _is_tradable(cur, GOLD_CODE) and _is_above_ma60(GOLD_CODE) if park_mode in ('allweather_blend', 'allweather_dyn_bond', 'allweather_dyn_credit') else False
        t_share, g_share, s_share = _resolve_sector_park(rem, park_mode, t_ok, g_ok)
        if t_share > 0.01:
            target_b = tgt.get(bond_park_code, 0.0) + t_share
            tgt[bond_park_code] = target_b
        if g_share > 0.01:
            tgt[GOLD_CODE] = tgt.get(GOLD_CODE, 0.0) + g_share
        if shield and s_share > 0.01:
            tgt[shield] = tgt.get(shield, 0.0) + s_share
    sec_band = float(getattr(g, 'sector_rebal_band', 0.0) or 0.0)
    if sec_band > 0.0 and getattr(g, '_sector_inited', False) and getattr(g, 'sector_targets', None):
        tgt = _apply_sector_rebal_band(g.sector_targets, tgt, band=sec_band)
    g.sector_targets = tgt
    g._sector_inited = True


def _apply_sector_rebal_band(prev_targets, new_targets, band=0.0):
    b = float(band or 0.0)
    if b <= 0.0 or not prev_targets or not new_targets:
        return dict(new_targets)
    out = {}
    for c, tw in new_targets.items():
        tw_f = float(tw)
        cw = float(prev_targets.get(c, 0.0))
        if cw > 0.0 and abs(tw_f - cw) <= b:
            out[c] = cw
        else:
            out[c] = tw_f
    tot = sum(out.values())
    if tot > 0.985:
        sc = 0.985 / tot
        out = {k: v * sc for k, v in out.items()}
    return out


def _compute_dynamic_leg_weights(base_w, leg_recs, corr_win=60, mode='none', strength=0.35, max_shift=0.10):
    wc, wt, ws = base_w
    norm = max(wc + wt + ws, 1e-9)
    bw = np.array([wc / norm, wt / norm, ws / norm], dtype=float)
    m_low = str(mode).lower()
    if m_low == 'ar_defensive_shift':
        if len(leg_recs) < corr_win + 20:
            return float(bw[0]), float(bw[1]), float(bw[2])
        leg_full = pd.DataFrame(leg_recs, columns=['date', 'core', 'tsmom', 'sector']).set_index('date').sort_index()
        ab = compute_cross_asset_absorption(
            leg_full.iloc[-320:],
            corr_win=corr_win,
            z_win=int(getattr(g, 'leg_ar_z_win', 252)),
            min_assets=3,
        )
        if ab is None or ab.empty:
            return float(bw[0]), float(bw[1]), float(bw[2])
        c_v = ab['mean_pairwise_corr'].iloc[-1]
        z_v = ab['absorption_zscore'].iloc[-1]
        ar_v = ab['absorption_ratio'].iloc[-1]
        c_ok = np.isfinite(c_v) and float(c_v) >= float(getattr(g, 'leg_corr_thresh', 0.65))
        trig = c_ok and (
            (np.isfinite(z_v) and float(z_v) >= float(getattr(g, 'leg_ar_z_thresh', 1.35)))
            or (np.isfinite(ar_v) and float(ar_v) >= float(getattr(g, 'leg_ar_level_thresh', 0.85)))
        )
        if trig:
            shift = float(np.clip(float(max_shift), 0.01, max(0.01, float(bw[2]) - 0.05)))
            return float(bw[0] + shift), float(bw[1]), float(bw[2] - shift)
        return float(bw[0]), float(bw[1]), float(bw[2])
    if m_low not in ('inv_corr_ar_tilt', 'inv_corr_ar_combo') or len(leg_recs) < corr_win + 5:
        return float(bw[0]), float(bw[1]), float(bw[2])

    leg_full = pd.DataFrame(leg_recs, columns=['date', 'core', 'tsmom', 'sector']).set_index('date').sort_index()
    leg_df = leg_full.iloc[-corr_win:]
    arr = leg_df.to_numpy(dtype=float)
    if arr.shape[0] < corr_win or np.any(np.std(arr, axis=0) <= 1e-12):
        return float(bw[0]), float(bw[1]), float(bw[2])

    cmat = np.corrcoef(arr, rowvar=False)
    if not np.all(np.isfinite(cmat)):
        return float(bw[0]), float(bw[1]), float(bw[2])

    # Mean pairwise correlation of each leg vs the other two legs
    mean_c = np.array([
        0.5 * (cmat[0, 1] + cmat[0, 2]),
        0.5 * (cmat[1, 0] + cmat[1, 2]),
        0.5 * (cmat[2, 0] + cmat[2, 1]),
    ], dtype=float)
    decorr = np.clip(1.0 - np.clip(mean_c, -0.5, 0.95), 0.10, 1.50)
    w_inv = decorr / np.sum(decorr)
    st = float(np.clip(float(strength), 0.0, 0.8))
    tilted = (1.0 - st) * bw + st * w_inv
    ms = float(np.clip(float(max_shift), 0.01, 0.25))
    tilted = np.clip(tilted, np.maximum(0.05, bw - ms), bw + ms)
    tilted /= np.sum(tilted)

    if m_low == 'inv_corr_ar_combo' and len(leg_full) >= corr_win + 20:
        ab = compute_cross_asset_absorption(
            leg_full.iloc[-320:],
            corr_win=corr_win,
            z_win=int(getattr(g, 'leg_ar_z_win', 252)),
            min_assets=3,
        )
        if ab is not None and not ab.empty:
            c_v = ab['mean_pairwise_corr'].iloc[-1]
            z_v = ab['absorption_zscore'].iloc[-1]
            ar_v = ab['absorption_ratio'].iloc[-1]
            c_ok = np.isfinite(c_v) and float(c_v) >= float(getattr(g, 'leg_corr_thresh', 0.65))
            trig = c_ok and (
                (np.isfinite(z_v) and float(z_v) >= float(getattr(g, 'leg_ar_z_thresh', 1.35)))
                or (np.isfinite(ar_v) and float(ar_v) >= float(getattr(g, 'leg_ar_level_thresh', 0.85)))
            )
            if trig:
                shift = float(np.clip(ms * 0.60, 0.01, max(0.01, float(tilted[2]) - 0.05)))
                return float(tilted[0] + shift), float(tilted[1]), float(tilted[2] - shift)
    return float(tilted[0]), float(tilted[1]), float(tilted[2])


def _apply_cross_leg_absorption_guard(combined, cur):
    if not bool(getattr(g, 'leg_absorption_guard', False)):
        return combined, 0.0, 0.0
    recs = getattr(g, '_leg_ret_records', [])
    corr_win = int(getattr(g, 'leg_ar_corr_win', 60))
    if len(recs) < corr_win + 10:
        return combined, 0.0, 0.0

    leg_df = pd.DataFrame(recs, columns=['date', 'core', 'tsmom', 'sector']).set_index('date').sort_index()
    ab = compute_cross_asset_absorption(
        leg_df.iloc[-320:],
        corr_win=corr_win,
        z_win=int(getattr(g, 'leg_ar_z_win', 252)),
        min_assets=3,
    )
    if ab is None or ab.empty:
        return combined, 0.0, 0.0

    c_val = ab['mean_pairwise_corr'].iloc[-1]
    z_val = ab['absorption_zscore'].iloc[-1]
    ar_val = ab['absorption_ratio'].iloc[-1]
    c_f = float(c_val) if np.isfinite(c_val) else 0.0
    z_f = float(z_val) if np.isfinite(z_val) else 0.0
    ar_f = float(ar_val) if np.isfinite(ar_val) else 0.0

    c_th = float(getattr(g, 'leg_corr_thresh', 0.62))
    z_th = float(getattr(g, 'leg_ar_z_thresh', 1.00))
    ar_th = float(getattr(g, 'leg_ar_level_thresh', 0.80))
    ar_lo = float(getattr(g, 'leg_ar_soft_lo', 0.76))
    ar_mode = str(getattr(g, 'leg_ar_mode', 'step')).lower()
    max_trim = float(np.clip(float(getattr(g, 'leg_ar_trim', 0.18)), 0.0, 0.60))

    eff_trim = 0.0
    if ar_mode == 'soft_taper':
        if np.isfinite(c_val) and c_f >= (c_th - 0.05):
            c_frac = float(np.clip((c_f - (c_th - 0.05)) / 0.15, 0.0, 1.0))
            ar_frac = float(np.clip((ar_f - ar_lo) / max(0.02, ar_th - ar_lo), 0.0, 1.0)) if np.isfinite(ar_val) else 0.0
            z_frac = float(np.clip((z_f - (z_th - 0.40)) / 0.80, 0.0, 1.0)) if np.isfinite(z_val) else 0.0
            eff_trim = max_trim * c_frac * max(ar_frac, z_frac)
    else:
        spike_trig = np.isfinite(c_val) and np.isfinite(z_val) and c_f >= c_th and z_f >= z_th
        level_trig = np.isfinite(c_val) and np.isfinite(ar_val) and c_f >= c_th and ar_f >= ar_th
        if spike_trig or level_trig:
            eff_trim = max_trim

    if eff_trim > 1e-4:
        freed = 0.0
        out = dict(combined)
        for c in list(out.keys()):
            if c not in DEFENSIVE_KEEP_CODES:
                cut = out[c] * eff_trim
                out[c] -= cut
                freed += cut
        shield = _pick_shield(cur)
        if shield and freed > 0.0:
            out[shield] = out.get(shield, 0.0) + freed
        return out, c_f, ar_f
    return combined, c_f, ar_f


def _apply_portfolio_single_cap(combined, cur, max_single_etf):
    """
    CHARTER Section 7.2: Portfolio-level hard cap on any non-shield / non-cash ETF
    after combining all three legs, preventing multi-leg concentration resonance in gold/long-bonds.
    Excess weight is safely parked into T+0 shield short-bond (or CASH_PROXY fallback).
    """
    cap = float(max_single_etf or 0.0)
    if cap <= 0.0 or not combined:
        return combined
    exempt = set(SHIELD_CANDIDATES) | {CASH_PROXY}
    out = dict(combined)
    excess = 0.0
    for c in list(out.keys()):
        if c in exempt:
            continue
        w = float(out[c])
        if w > cap:
            excess += (w - cap)
            out[c] = cap
    if excess > 1e-9:
        park = _pick_shield(cur) or CASH_PROXY
        out[park] = out.get(park, 0.0) + excess
    return out


def _sync_master_portfolio(context, cur):
    w_c, w_t, w_s = _compute_dynamic_leg_weights(
        (float(getattr(g, 'w_core', 0.35)), float(getattr(g, 'w_tsmom', 0.45)), float(getattr(g, 'w_sector', 0.20))),
        getattr(g, '_leg_ret_records', []),
        corr_win=int(getattr(g, 'leg_ar_corr_win', 60)),
        mode=getattr(g, 'leg_tilt_mode', 'none'),
        strength=float(getattr(g, 'leg_tilt_strength', 0.35)),
        max_shift=float(getattr(g, 'leg_tilt_max_shift', 0.10)),
    )

    combined = {}
    for leg_w, leg_map in (
        (w_c, g.core_targets),
        (w_t, g.tsmom_targets),
        (w_s, g.sector_targets),
    ):
        if leg_w <= 0 or not leg_map:
            continue
        for c, wt in leg_map.items():
            combined[c] = combined.get(c, 0.0) + leg_w * float(wt)

    combined, leg_c, leg_ar = _apply_cross_leg_absorption_guard(combined, cur)
    combined = _apply_portfolio_single_cap(
        combined,
        cur,
        max_single_etf=float(getattr(g, 'portfolio_max_single_etf', 0.28)),
    )

    tot_w = sum(combined.values())
    if tot_w > 0.985:
        sc = 0.985 / tot_w
        combined = {c: v * sc for c, v in combined.items()}

    total_val = float(context.portfolio.total_value)
    if total_val <= 0:
        return
    min_diff_etf = max(1000.0, total_val * 0.008)

    cur_vals = {
        c: float(pos.value)
        for c, pos in context.portfolio.positions.items()
        if pos.total_amount > 0
    }

    used_w = sum(v for k, v in combined.items() if k != CASH_PROXY)
    mmf_w = combined.get(CASH_PROXY, 0.0) + max(0.0, 0.98 - used_w - combined.get(CASH_PROXY, 0.0))
    if _is_tradable(cur, CASH_PROXY):
        mmf_px = float(cur[CASH_PROXY].last_price)
        if total_val * mmf_w >= mmf_px * 100.0 * LOT_BUFFER:
            combined[CASH_PROXY] = mmf_w
        elif CASH_PROXY in combined:
            del combined[CASH_PROXY]

    all_codes = set(cur_vals.keys()) | set(combined.keys())
    sells = []
    buys = []
    for c in all_codes:
        tv = total_val * float(combined.get(c, 0.0))
        cv = cur_vals.get(c, 0.0)
        if tv < 500.0 and cv > 0.0:
            sells.append((c, 0.0, cv))
        elif cv - tv >= min_diff_etf:
            sells.append((c, tv, cv - tv))
        elif tv - cv >= min_diff_etf:
            buys.append((c, tv, tv - cv))

    # sells 仅包含本次需要减仓/清仓的标的；先卖 T+0 护盾短债以优先回笼可用现金供后续买单执行
    sells.sort(key=lambda x: (0 if x[0] in SHIELD_CANDIDATES else 1, -x[2]))
    for c, tv, _ in sells:
        if _is_tradable(cur, c):
            order_target_value(c, tv)

    buys.sort(key=lambda x: (1 if x[0] == CASH_PROXY else 0, -x[2]))
    for c, tv, _ in buys:
        if not _is_tradable(cur, c):
            continue
        avail = float(context.portfolio.available_cash)
        cv = float(context.portfolio.positions[c].value) if c in context.portfolio.positions else 0.0
        want = tv * 0.995
        delta = want - cv
        if delta >= min_diff_etf and avail > 1000.0:
            order_target_value(c, cv + min(delta, avail * 0.988))

    exempt_cap = set(SHIELD_CANDIDATES) | {CASH_PROXY}
    non_cash_wts = [float(v) for k, v in combined.items() if k not in exempt_cap]
    max_single_wt = max(non_cash_wts) if non_cash_wts else 0.0
    lb_wt = sum(combined.get(c, 0.0) for c in LONG_BOND_CODES)
    sh_wt = sum(combined.get(c, 0.0) for c in SHIELD_CANDIDATES)
    record(
        long_bond_wt=round(lb_wt * 100.0, 2),
        shield_wt=round(sh_wt * 100.0, 2),
        max_single_wt=round(max_single_wt * 100.0, 2),
        leg_corr=round(leg_c, 3),
        leg_ar=round(leg_ar, 3),
    )


def on_monthly(context):
    cur = get_current_data()
    _update_realized_leg_history(context)
    _compute_core_targets(context, cur)
    _compute_tsmom_targets(context, cur)
    if not g._sector_inited:
        _compute_sector_targets(context, cur)
    _sync_master_portfolio(context, cur)


def on_weekly(context):
    sched = str(getattr(g, 'sector_rebal_schedule', 'iso_even')).lower()
    if sched == 'weekly_hysteresis':
        pass
    elif sched == 'iso_odd':
        iso_y, iso_w, _ = context.current_dt.isocalendar()
        if (iso_y * 53 + iso_w) % 2 != 1:
            return
    elif sched == 'tick' or (not bool(getattr(g, 'use_iso_biweekly', True))):
        g._week_tick = int(getattr(g, '_week_tick', 0)) + 1
        if (g._week_tick - 1) % 2 != 0:
            return
    else:
        iso_y, iso_w, _ = context.current_dt.isocalendar()
        if (iso_y * 53 + iso_w) % 2 != 0:
            return
    cur = get_current_data()
    _update_realized_leg_history(context)
    _compute_sector_targets(context, cur)
    if not g._core_inited:
        _compute_core_targets(context, cur)
        _compute_tsmom_targets(context, cur)
    _sync_master_portfolio(context, cur)
