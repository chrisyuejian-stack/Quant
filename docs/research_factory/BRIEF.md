# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**724** 项 | 最新已收割波次：**w24** | 分布：A:141 / B:48 / C:168 / D:153 / E:214
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：1/3 | 最近突破：w23）
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-09_rf_w24_e3_w23e10_cash1m` | 🔬 PLATEAU_PENDING | +8.95% | -4.42% | 2.025 | 2.185 | +57.2% | +37.1% | 0.686 | +0.1649 |
| E | `2026-12-08_rf_w09_e1_trileg_d2_a3_c4_35_45_20` | 🔬 PLATEAU_PENDING | +8.33% | -4.57% | 1.822 | 2.185 | +48.0% | +38.4% | 0.725 | +0.1467 |
| E | `2026-12-09_rf_w24_e15_e7_sec_ar_softtaper` | 🔬 PLATEAU_PENDING | +8.96% | -4.38% | 2.045 | 2.181 | +56.7% | +37.6% | 0.687 | +0.1643 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w24_c6_w23c8_st2018` | 🔬 PLATEAU_PENDING | +13.58% | -6.73% | 2.020 | 1.733 | +63.5% | +68.5% | 0.503 | +0.2021 |
| C | `2026-12-09_rf_w24_c14_w23c10_st2018` | 🔬 PLATEAU_PENDING | +13.63% | -7.17% | 1.901 | 1.733 | +61.5% | +71.1% | 0.510 | +0.1993 |
| C | `2026-12-09_rf_w24_c10_w23c8_plat_holdbonus0p45_rebalband0p14` | 🔬 PLATEAU_PENDING | +13.31% | -7.92% | 1.681 | 1.716 | +82.8% | +67.5% | 0.507 | +0.2100 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-09_rf_w24_d3_w23d7_cash1m` | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +66.2% | +25.9% | 0.640 | +0.1538 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |

## 最新已收割波次 `w24` 摘要（共 49 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w24_e3_w23e10_cash1m` | E | 🔬 PLATEAU_PENDING | +8.95% | -4.42% | 2.025 | 2.185 | +37.1% | +0.1649 |
| `2026-12-09_rf_w24_e15_e7_sec_ar_softtaper` | E | 🔬 PLATEAU_PENDING | +8.96% | -4.38% | 2.045 | 2.181 | +37.6% | +0.1643 |
| `2026-12-09_rf_w24_e7_e10a6_c8_hb0p35_band0p12` | E | 🔬 PLATEAU_PENDING | +8.92% | -4.38% | 2.038 | 2.168 | +37.6% | +0.1625 |
| `2026-12-09_rf_w24_e5_e10_c8_hb0p35_band0p12` | E | 🔬 PLATEAU_PENDING | +9.82% | -4.72% | 2.079 | 2.146 | +45.1% | +0.1727 |
| `2026-12-09_rf_w24_a5_w22a6_plat_rebalband0p08` | A | 🔬 PLATEAU_PENDING | +6.01% | -4.43% | 1.356 | 1.632 | +20.3% | +0.1730 |
| `2026-12-09_rf_w24_a7_a6_riskon_softtaper_cal` | A | 🔬 PLATEAU_PENDING | +6.02% | -4.00% | 1.505 | 1.627 | +24.7% | +0.1724 |
| `2026-12-09_rf_w24_a6_comm17_em_split` | A | 🔬 PLATEAU_PENDING | +6.03% | -4.00% | 1.508 | 1.620 | +24.7% | +0.1716 |
| `2026-12-09_rf_w24_a4_w22a6_plat_rebalband0p05` | A | 🔬 PLATEAU_PENDING | +6.00% | -4.79% | 1.253 | 1.617 | +23.4% | +0.1672 |
| `2026-12-09_rf_w24_c6_w23c8_st2018` | C | 🔬 PLATEAU_PENDING | +13.58% | -6.73% | 2.020 | 1.733 | +68.5% | +0.2021 |
| `2026-12-09_rf_w24_c14_w23c10_st2018` | C | 🔬 PLATEAU_PENDING | +13.63% | -7.17% | 1.901 | 1.733 | +71.1% | +0.1993 |
| `2026-12-09_rf_w24_c10_w23c8_plat_holdbonus0p45_rebalband0p14` | C | 🔬 PLATEAU_PENDING | +13.31% | -7.92% | 1.681 | 1.716 | +67.5% | +0.2100 |
| `2026-12-09_rf_w24_c11_c8_ar_softtaper` | C | 🔬 PLATEAU_PENDING | +13.20% | -6.57% | 2.011 | 1.700 | +67.9% | +0.2051 |
| `2026-12-09_rf_w24_d3_w23d7_cash1m` | D | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +25.9% | +0.1538 |
| `2026-12-09_rf_w24_d2_w23d7_cash100k` | D | 🔬 PLATEAU_PENDING | +6.63% | -2.28% | 2.904 | 2.341 | +25.6% | +0.1499 |
| `2026-12-09_rf_w24_d6_w22d6_st2018` | D | 🔬 PLATEAU_PENDING | +6.80% | -2.17% | 3.137 | 2.334 | +25.5% | +0.1457 |
| `2026-12-09_rf_w24_d5_w23d7_st2018` | D | 🔬 PLATEAU_PENDING | +6.58% | -2.58% | 2.551 | 2.296 | +25.1% | +0.1406 |
> _已折叠其余 33 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（95 项）
- `2026-12-09_rf_w24_d3_w23d7_cash1m` (D): +6.97% / -2.64% / Shp 2.366 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d2_w23d7_cash100k` (D): +6.63% / -2.28% / Shp 2.341 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d6_w22d6_st2018` (D): +6.80% / -2.17% / Shp 2.334 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w23_d4_w22d6_cash1m` (D): +6.96% / -2.64% / Shp 2.333 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w23_d7_d6_rateladder_emclean_synth` (D): +6.78% / -2.59% / Shp 2.322 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d5_w23d7_st2018` (D): +6.58% / -2.58% / Shp 2.296 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w23_d3_w22d6_cash100k` (D): +6.51% / -2.28% / Shp 2.280 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w23_d8_d7_rateladder_emclean_cost2x` (D): +6.59% / -2.64% / Shp 2.264 (`track_d_core_next_v21.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
