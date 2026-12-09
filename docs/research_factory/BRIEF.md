# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**583** 项 | 最新已收割波次：**w21** | 分布：A:117 / B:48 / C:128 / D:124 / E:166
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w21）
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
| C | `2026-12-09_rf_w21_c4_c_hyst35_band08` | 🔬 PLATEAU_PENDING | +12.41% | -7.96% | 1.558 | 1.612 | +79.3% | +59.0% | 0.525 | +0.1719 |
| C | `2026-12-09_rf_w21_c7_c_em_clean_weekly_hyst35` | 🔬 PLATEAU_PENDING | +12.16% | -8.10% | 1.501 | 1.589 | +81.3% | +54.2% | 0.488 | +0.1801 |
| C | `2026-12-09_rf_w19_c6_w18c9_cash1m` | 🔬 PLATEAU_PENDING | +12.51% | -7.45% | 1.681 | 1.560 | +86.9% | +53.8% | 0.552 | +0.1503 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w18_d13_w17d12_st2018` | 🔬 PLATEAU_PENDING | +7.34% | -2.32% | 3.166 | 2.330 | +34.3% | +30.9% | 0.650 | +0.1482 |

## 最新已收割波次 `w21` 摘要（共 45 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w21_e10_w20e10_plat_sectorholdbonus0p1_sectorc` | E | 🔬 PLATEAU_PENDING | +9.68% | -4.74% | 2.044 | 2.133 | +43.6% | +0.1701 |
| `2026-12-09_rf_w21_e8_w20e11_cash1m` | E | 🔬 PLATEAU_PENDING | +9.22% | -4.16% | 2.215 | 2.113 | +40.5% | +0.1642 |
| `2026-12-09_rf_w21_e12_w20e10_plat_sectorholdbonus0p25_sector` | E | 🔬 PLATEAU_PENDING | +9.53% | -4.77% | 1.999 | 2.101 | +41.5% | +0.1633 |
| `2026-12-09_rf_w21_e14_e11_core_ladder_crowding90` | E | 🔬 PLATEAU_PENDING | +8.93% | -4.48% | 1.994 | 2.098 | +39.4% | +0.1619 |
| `2026-12-09_rf_w21_a4_w19a8_st2018` | A | 🔬 PLATEAU_PENDING | +6.44% | -4.03% | 1.599 | 1.787 | +26.9% | +0.1522 |
| `2026-12-09_rf_w21_a3_w19a8_cash1m` | A | 🔬 PLATEAU_PENDING | +6.22% | -4.03% | 1.543 | 1.691 | +27.3% | +0.1751 |
| `2026-12-09_rf_w21_a7_w19a8_ar_soft_taper` | A | 🔬 PLATEAU_PENDING | +6.15% | -4.00% | 1.536 | 1.675 | +27.0% | +0.1734 |
| `2026-12-09_rf_w21_a2_w19a8_cash100k` | A | 🔬 PLATEAU_PENDING | +6.05% | -4.01% | 1.510 | 1.664 | +26.6% | +0.1705 |
| `2026-12-09_rf_w21_c4_c_hyst35_band08` | C | 🔬 PLATEAU_PENDING | +12.41% | -7.96% | 1.558 | 1.612 | +59.0% | +0.1719 |
| `2026-12-09_rf_w21_c7_c_em_clean_weekly_hyst35` | C | 🔬 PLATEAU_PENDING | +12.16% | -8.10% | 1.501 | 1.589 | +54.2% | +0.1801 |
| `2026-12-09_rf_w21_c8_c7_em_clean_hyst35_cost2x` | C | 🔬 PLATEAU_PENDING | +11.36% | -8.66% | 1.313 | 1.497 | +51.4% | +0.1524 |
| `2026-12-09_rf_w21_c2_c_hyst_holdbonus0p35` | C | 🔬 PLATEAU_PENDING | +11.50% | -8.10% | 1.419 | 1.473 | +54.5% | +0.1331 |
| `2026-12-09_rf_w21_d6_w20d8_st2018` | D | 🔬 PLATEAU_PENDING | +6.74% | -2.38% | 2.830 | 2.269 | +25.4% | +0.1400 |
| `2026-12-09_rf_w21_d9_core_reit_ladder_em_clean` | D | 🔬 PLATEAU_PENDING | +6.71% | -2.59% | 2.591 | 2.265 | +25.4% | +0.1423 |
| `2026-12-09_rf_w21_d4_w20d8_cash1m` | D | 🔬 PLATEAU_PENDING | +6.82% | -2.64% | 2.586 | 2.263 | +25.9% | +0.1460 |
| `2026-12-09_rf_w21_d8_core_reit_rate_ladder_only` | D | 🔬 PLATEAU_PENDING | +6.84% | -2.45% | 2.795 | 2.255 | +25.2% | +0.1452 |
> _已折叠其余 29 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（89 项）
- `2026-12-09_rf_w21_d6_w20d8_st2018` (D): +6.74% / -2.38% / Shp 2.269 (`track_d_core_next_v19.py`)
- `2026-12-09_rf_w21_d9_core_reit_ladder_em_clean` (D): +6.71% / -2.59% / Shp 2.265 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w21_d4_w20d8_cash1m` (D): +6.82% / -2.64% / Shp 2.263 (`track_d_core_next_v19.py`)
- `2026-12-09_rf_w20_d8_core_reit_ladder_crowding90` (D): +6.84% / -2.45% / Shp 2.255 (`track_d_core_next_v19.py`)
- `2026-12-09_rf_w21_d8_core_reit_rate_ladder_only` (D): +6.84% / -2.45% / Shp 2.255 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w20_d4_w19d9_cash1m` (D): +7.48% / -2.72% / Shp 2.249 (`track_d_core_next_v18.py`)
- `2026-12-09_rf_w21_d7_d8_crowding_mult0p85` (D): +6.89% / -2.48% / Shp 2.242 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w21_d3_w20d8_cash100k` (D): +6.46% / -2.36% / Shp 2.228 (`track_d_core_next_v19.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
