# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**266** 项 | 最新已收割波次：**w14** | 分布：A:57 / B:48 / C:56 / D:44 / E:61
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-08_rf_w09_e1_trileg_d2_a3_c4_35_45_20` | 🔬 PLATEAU_PENDING | +8.33% | -4.57% | 1.822 | 2.185 | +48.0% | +38.4% | 0.725 | +0.1467 |
| E | `2026-12-08_rf_w10_e2_trileg_d2_a3_c4aw_35_45_20` | 🔬 PLATEAU_PENDING | +8.54% | -4.60% | 1.856 | 2.180 | +48.6% | +40.3% | 0.724 | +0.1493 |
| E | `2026-12-08_rf_w11_e4_trileg_d3_a104_c104_35_45_20` | 🔬 PLATEAU_PENDING | +8.93% | -4.15% | 2.154 | 2.178 | +49.3% | +44.1% | 0.689 | +0.1630 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w13_c3_sector_vol_spike_crisis_shield` | 🔬 PLATEAU_PENDING | +13.13% | -10.08% | 1.304 | 1.476 | +62.7% | +85.7% | 0.610 | +0.1079 |
| C | `2026-12-08_rf_w12_c4_sector_downside_semicov_hrp` | 🔬 PLATEAU_PENDING | +13.13% | -10.15% | 1.293 | 1.472 | +62.8% | +85.5% | 0.611 | +0.1061 |
| C | `2026-12-08_rf_w11_c4_sector_fast_ma30_taper_dyn_bond` | 🔬 PLATEAU_PENDING | +13.13% | -10.19% | 1.289 | 1.469 | +64.8% | +83.2% | 0.617 | +0.1028 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-08_rf_w10_d1_w09d3_credit_quad_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +5.42% | -2.76% | 1.961 | 2.190 | +43.7% | +24.1% | 0.714 | +0.1159 |

## 最新已收割波次 `w14` 摘要（20 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w14_a1_w12a4_cluster_plat_hi_cost2x` | A | 🔬 PLATEAU_PENDING | +8.04% | -7.00% | 1.148 | 1.530 | +40.6% | +0.1451 |
| `2026-12-09_rf_w14_a2_cta_split_cb_cluster_caps` | A | 🔬 PLATEAU_PENDING | +8.48% | -5.72% | 1.484 | 1.653 | +42.8% | +0.1825 |
| `2026-12-09_rf_w14_a3_cta_herp_budget_alloc` | A | 🔬 PLATEAU_PENDING | +7.48% | -4.15% | 1.803 | 1.606 | +34.6% | +0.1855 |
| `2026-12-09_rf_w14_a4_cta_moskowitz_excess_cash` | A | 🔬 PLATEAU_PENDING | +9.00% | -6.10% | 1.475 | 1.588 | +49.1% | +0.2049 |
| `2026-12-09_rf_w14_c1_w12c4_safe_hi_cost2x` | C | 🔬 PLATEAU_PENDING | +12.61% | -15.30% | 0.824 | 1.312 | +86.3% | +0.0570 |
| `2026-12-09_rf_w14_c2_sector_tight_volcap70` | C | 🔬 PLATEAU_PENDING | +10.21% | -10.83% | 0.942 | 1.290 | +67.1% | +0.0458 |
| `2026-12-09_rf_w14_c3_sector_downside_vol_brake` | C | 🔬 PLATEAU_PENDING | +12.77% | -9.45% | 1.352 | 1.455 | +81.7% | +0.1031 |
| `2026-12-09_rf_w14_c4_sector_panoramic23_expand` | C | 🔬 PLATEAU_PENDING | +11.72% | -9.41% | 1.245 | 1.336 | +64.8% | +0.0609 |
| `2026-12-09_rf_w14_d1_w13d1_plat_lo_cost2x` | D | ⚖️ HOLD | +7.32% | -4.73% | 1.548 | 1.792 | +35.9% | +0.0955 |
| `2026-12-09_rf_w14_d2_w13d1_100k_scale` | D | 🔬 PLATEAU_PENDING | +7.49% | -4.68% | 1.601 | 1.868 | +38.4% | +0.1124 |
| `2026-12-09_rf_w14_d3_core_hrp_cvar95_tilt` | D | 🔬 PLATEAU_PENDING | +7.80% | -4.52% | 1.725 | 1.963 | +37.9% | +0.1310 |
| `2026-12-09_rf_w14_d4_core_confirmed_bond_bear_taper` | D | 🔬 PLATEAU_PENDING | +7.91% | -4.68% | 1.691 | 1.915 | +40.2% | +0.1213 |
| `2026-12-09_rf_w14_e1_w13e5_plat_lo_cost2x` | E | 🔬 PLATEAU_PENDING | +8.41% | -4.57% | 1.839 | 1.918 | +39.1% | +0.1232 |
| `2026-12-09_rf_w14_e2_w13e5_plat_hi_cost2x` | E | 🔬 PLATEAU_PENDING | +9.26% | -5.09% | 1.820 | 1.844 | +41.8% | +0.1333 |
| `2026-12-09_rf_w14_e3_w13e5_100k_scale` | E | 🔬 PLATEAU_PENDING | +9.64% | -4.61% | 2.089 | 2.005 | +50.4% | +0.1480 |
| `2026-12-09_rf_w14_e4_w13e5_start2018_sensitivity` | E | 🔬 PLATEAU_PENDING | +8.80% | -4.76% | 1.846 | 1.803 | +40.3% | +0.1084 |
| `2026-12-09_rf_w14_e5_w13e4_plat_lo_cost2x` | E | 🔬 PLATEAU_PENDING | +8.44% | -4.38% | 1.927 | 1.973 | +39.1% | +0.1291 |
| `2026-12-09_rf_w14_e6_w13e4_plat_hi_cost2x` | E | 🔬 PLATEAU_PENDING | +9.05% | -5.03% | 1.800 | 1.872 | +41.4% | +0.1327 |
| `2026-12-09_rf_w14_e7_trileg_d131_a123_c124_35_45_20` | E | 🔬 PLATEAU_PENDING | +9.92% | -4.40% | 2.253 | 2.118 | +50.7% | +0.1666 |
| `2026-12-09_rf_w14_e8_trileg_d131_a123_c124_35_40_25` | E | 🔬 PLATEAU_PENDING | +10.14% | -4.56% | 2.225 | 2.118 | +52.5% | +0.1646 |

## 近两波待压测闭环候选（36 项）
- `2026-12-09_rf_w14_e7_trileg_d131_a123_c124_35_45_20` (E): +9.92% / -4.40% / Shp 2.118 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w14_e8_trileg_d131_a123_c124_35_40_25` (E): +10.14% / -4.56% / Shp 2.118 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w13_e4_trileg_d111_a123_c124_35_45_20` (E): +9.70% / -4.49% / Shp 2.059 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-09_rf_w13_e3_w12e4_100k_scale` (E): +9.45% / -4.42% / Shp 2.058 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-09_rf_w13_e5_trileg_d111_a123_c124_30_45_25` (E): +10.01% / -4.63% / Shp 2.053 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-09_rf_w14_e3_w13e5_100k_scale` (E): +9.64% / -4.61% / Shp 2.005 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w14_e5_w13e4_plat_lo_cost2x` (E): +8.44% / -4.38% / Shp 1.973 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w13_e1_w12e4_plat_lo_cost2x` (E): +8.11% / -4.27% / Shp 1.966 (`track_e_trileg_portfolio_v12.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
