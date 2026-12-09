# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**246** 项 | 最新已收割波次：**w13** | 分布：A:53 / B:48 / C:52 / D:40 / E:53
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

## 最新已收割波次 `w13` 摘要（19 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w13_a1_w12a3_plat_lo_cost2x` | A | 🔬 PLATEAU_PENDING | +7.40% | -7.37% | 1.003 | 1.554 | +35.6% | +0.1883 |
| `2026-12-09_rf_w13_a2_w12a3_plat_hi_cost2x` | A | 🔬 PLATEAU_PENDING | +9.12% | -6.94% | 1.314 | 1.518 | +46.1% | +0.1856 |
| `2026-12-09_rf_w13_a3_w12a4_cluster_plat_lo_cost2x` | A | 🔬 PLATEAU_PENDING | +6.21% | -4.53% | 1.369 | 1.681 | +24.9% | +0.1607 |
| `2026-12-09_rf_w13_a4_cta_split_eujp_convbond` | A | 🔬 PLATEAU_PENDING | +7.87% | -5.91% | 1.331 | 1.456 | +38.8% | +0.1591 |
| `2026-12-09_rf_w13_a5_cta_fast_break_guard` | A | 🔬 PLATEAU_PENDING | +8.13% | -7.16% | 1.137 | 1.480 | +41.5% | +0.1769 |
| `2026-12-09_rf_w13_c1_w12c4_downside_plat_lo_cost2x` | C | 🔬 PLATEAU_PENDING | +10.64% | -7.85% | 1.355 | 1.355 | +62.0% | +0.0645 |
| `2026-12-09_rf_w13_c2_w12c4_downside_plat_hi_cost2x` | C | 🔬 PLATEAU_PENDING | +9.57% | -13.15% | 0.728 | 1.059 | +40.0% | +0.0117 |
| `2026-12-09_rf_w13_c3_sector_vol_spike_crisis_shield` | C | 🔬 PLATEAU_PENDING | +13.13% | -10.08% | 1.304 | 1.476 | +85.7% | +0.1079 |
| `2026-12-09_rf_w13_c4_sector_excess_sortino_rank` | C | 🔬 PLATEAU_PENDING | +12.80% | -10.61% | 1.207 | 1.438 | +84.3% | +0.0947 |
| `2026-12-09_rf_w13_d1_w12d2_reinvest58_hi_clean` | D | 🔬 PLATEAU_PENDING | +7.96% | -4.67% | 1.704 | 1.948 | +39.8% | +0.1305 |
| `2026-12-09_rf_w13_d2_core_downside_semi_hrp` | D | ⚖️ HOLD | +7.12% | -6.08% | 1.171 | 1.666 | +33.8% | +0.0881 |
| `2026-12-09_rf_w13_d3_core_bond_bear_duration_taper` | D | 🔬 PLATEAU_PENDING | +7.80% | -4.67% | 1.672 | 1.896 | +40.1% | +0.1093 |
| `2026-12-09_rf_w13_d4_core_crisis_vol_midmonth_brake` | D | ⚖️ HOLD | +7.69% | -5.41% | 1.422 | 1.905 | +40.1% | +0.1159 |
| `2026-12-09_rf_w13_e1_w12e4_plat_lo_cost2x` | E | 🔬 PLATEAU_PENDING | +8.11% | -4.27% | 1.900 | 1.966 | +36.3% | +0.1213 |
| `2026-12-09_rf_w13_e2_w12e4_plat_hi_cost2x` | E | 🔬 PLATEAU_PENDING | +9.18% | -4.88% | 1.880 | 1.887 | +43.4% | +0.1304 |
| `2026-12-09_rf_w13_e3_w12e4_100k_scale` | E | 🔬 PLATEAU_PENDING | +9.45% | -4.42% | 2.138 | 2.058 | +48.8% | +0.1487 |
| `2026-12-09_rf_w13_e4_trileg_d111_a123_c124_35_45_20` | E | 🔬 PLATEAU_PENDING | +9.70% | -4.49% | 2.158 | 2.059 | +49.0% | +0.1550 |
| `2026-12-09_rf_w13_e5_trileg_d111_a123_c124_30_45_25` | E | 🔬 PLATEAU_PENDING | +10.01% | -4.63% | 2.163 | 2.053 | +51.6% | +0.1570 |
| `2026-12-09_rf_w13_e6_w12e4_start2018_sensitivity` | E | 🔬 PLATEAU_PENDING | +8.80% | -4.76% | 1.848 | 1.891 | +41.1% | +0.1153 |

## 近两波待压测闭环候选（30 项）
- `2026-12-08_rf_w12_e3_w11e4_100k_scale` (E): +8.61% / -4.11% / Shp 2.147 (`track_e_trileg_portfolio_v11.py`)
- `2026-12-08_rf_w12_e4_trileg_d111_a104_c114_35_45_20` (E): +9.81% / -4.53% / Shp 2.099 (`track_e_trileg_portfolio_v11.py`)
- `2026-12-09_rf_w13_e4_trileg_d111_a123_c124_35_45_20` (E): +9.70% / -4.49% / Shp 2.059 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-09_rf_w13_e3_w12e4_100k_scale` (E): +9.45% / -4.42% / Shp 2.058 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-09_rf_w13_e5_trileg_d111_a123_c124_30_45_25` (E): +10.01% / -4.63% / Shp 2.053 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-08_rf_w12_e1_w11e4_plat_lo_cost2x` (E): +7.25% / -4.16% / Shp 1.996 (`track_e_trileg_portfolio_v11.py`)
- `2026-12-09_rf_w13_e1_w12e4_plat_lo_cost2x` (E): +8.11% / -4.27% / Shp 1.966 (`track_e_trileg_portfolio_v12.py`)
- `2026-12-09_rf_w13_d1_w12d2_reinvest58_hi_clean` (D): +7.96% / -4.67% / Shp 1.948 (`track_d_core_next_v13.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
