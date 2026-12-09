# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**772** 项 | 最新已收割波次：**w25** | 分布：A:149 / B:48 / C:180 / D:159 / E:236
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w25）
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-09_rf_w25_e7_w24e15_cash1m` | 🔬 PLATEAU_PENDING | +9.07% | -4.31% | 2.107 | 2.196 | +57.7% | +38.0% | 0.688 | +0.1670 |
| E | `2026-12-09_rf_w24_e3_w23e10_cash1m` | 🔬 PLATEAU_PENDING | +8.95% | -4.42% | 2.025 | 2.185 | +57.2% | +37.1% | 0.686 | +0.1649 |
| E | `2026-12-08_rf_w09_e1_trileg_d2_a3_c4_35_45_20` | 🔬 PLATEAU_PENDING | +8.33% | -4.57% | 1.822 | 2.185 | +48.0% | +38.4% | 0.725 | +0.1467 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w25_c5_w24c11_st2018` | 🔬 PLATEAU_PENDING | +13.61% | -6.08% | 2.237 | 1.742 | +63.8% | +68.5% | 0.503 | +0.2040 |
| C | `2026-12-09_rf_w24_c6_w23c8_st2018` | 🔬 PLATEAU_PENDING | +13.58% | -6.73% | 2.020 | 1.733 | +63.5% | +68.5% | 0.503 | +0.2021 |
| C | `2026-12-09_rf_w24_c14_w23c10_st2018` | 🔬 PLATEAU_PENDING | +13.63% | -7.17% | 1.901 | 1.733 | +61.5% | +71.1% | 0.510 | +0.1993 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-09_rf_w24_d3_w23d7_cash1m` | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +66.2% | +25.9% | 0.640 | +0.1538 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |

## 最新已收割波次 `w25` 摘要（共 48 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w25_e7_w24e15_cash1m` | E | 🔬 PLATEAU_PENDING | +9.07% | -4.31% | 2.107 | 2.196 | +38.0% | +0.1670 |
| `2026-12-09_rf_w25_e15_v24_e15_plus_a7_emsplit` | E | 🔬 PLATEAU_PENDING | +8.94% | -4.38% | 2.042 | 2.183 | +37.4% | +0.1642 |
| `2026-12-09_rf_w25_e22_e15_leg_inv_corr_tilt` | E | 🔬 PLATEAU_PENDING | +9.23% | -4.60% | 2.008 | 2.175 | +39.5% | +0.1675 |
| `2026-12-09_rf_w25_e21_e15_w35_35_30` | E | 🔬 PLATEAU_PENDING | +9.25% | -4.62% | 2.003 | 2.165 | +39.9% | +0.1650 |
| `2026-12-09_rf_w25_a5_w24a7_st2018` | A | 🔬 PLATEAU_PENDING | +6.36% | -4.03% | 1.577 | 1.753 | +24.6% | +0.1535 |
| `2026-12-09_rf_w25_a3_w24a7_cash1m` | A | 🔬 PLATEAU_PENDING | +6.07% | -4.02% | 1.511 | 1.635 | +25.1% | +0.1734 |
| `2026-12-09_rf_w25_a4_w24a7_st2016` | A | 🔬 PLATEAU_PENDING | +6.12% | -4.04% | 1.515 | 1.624 | +24.8% | +0.1695 |
| `2026-12-09_rf_w25_a6_w24a7_plat_rebalband0p04` | A | 🔬 PLATEAU_PENDING | +5.96% | -4.78% | 1.246 | 1.615 | +23.9% | +0.1653 |
| `2026-12-09_rf_w25_c5_w24c11_st2018` | C | 🔬 PLATEAU_PENDING | +13.61% | -6.08% | 2.237 | 1.742 | +68.5% | +0.2040 |
| `2026-12-09_rf_w25_c3_w24c11_cash100k` | C | 🔬 PLATEAU_PENDING | +13.27% | -6.66% | 1.993 | 1.709 | +66.4% | +0.2061 |
| `2026-12-09_rf_w25_c4_w24c11_cash1m` | C | 🔬 PLATEAU_PENDING | +12.90% | -8.57% | 1.505 | 1.673 | +67.2% | +0.1982 |
| `2026-12-09_rf_w25_c8_w23c10_cash1m` | C | 🔬 PLATEAU_PENDING | +12.86% | -7.42% | 1.735 | 1.660 | +65.4% | +0.1938 |
| `2026-12-09_rf_w25_d6_d7_ar_z175_gate30_plat` | D | ⚖️ HOLD | +6.51% | -6.08% | 1.071 | 1.924 | +26.1% | +0.1038 |
| `2026-12-09_rf_w25_d1_d7_ar_corrgate35` | D | ⚖️ HOLD | +6.46% | -6.07% | 1.065 | 1.907 | +26.1% | +0.1039 |
| `2026-12-09_rf_w25_d2_d7_ar_corrgate35_cost2x` | D | ⚖️ HOLD | +6.36% | -6.10% | 1.044 | 1.880 | +25.9% | +0.1010 |
| `2026-12-09_rf_w25_d4_d7_corrgate_cdb_ladder` | D | ⚖️ HOLD | +6.10% | -6.02% | 1.014 | 1.839 | +22.5% | +0.0905 |
> _已折叠其余 32 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（91 项）
- `2026-12-09_rf_w24_d3_w23d7_cash1m` (D): +6.97% / -2.64% / Shp 2.366 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d2_w23d7_cash100k` (D): +6.63% / -2.28% / Shp 2.341 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d6_w22d6_st2018` (D): +6.80% / -2.17% / Shp 2.334 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w24_d5_w23d7_st2018` (D): +6.58% / -2.58% / Shp 2.296 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d4_w23d7_st2016` (D): +6.30% / -2.54% / Shp 2.227 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w24_d1_w23d7_cost3p0x` (D): +6.39% / -2.66% / Shp 2.202 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w25_e7_w24e15_cash1m` (E): +9.07% / -4.31% / Shp 2.196 (`track_e_trileg_portfolio_v23.py`)
- `2026-12-09_rf_w24_e3_w23e10_cash1m` (E): +8.95% / -4.42% / Shp 2.185 (`track_e_trileg_portfolio_v22.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
