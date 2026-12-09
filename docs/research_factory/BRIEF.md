# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**538** 项 | 最新已收割波次：**w20** | 分布：A:109 / B:48 / C:119 / D:114 / E:148
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：2/3 | 最近突破：w18）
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
| C | `2026-12-09_rf_w19_c6_w18c9_cash1m` | 🔬 PLATEAU_PENDING | +12.51% | -7.45% | 1.681 | 1.560 | +86.9% | +53.8% | 0.552 | +0.1503 |
| C | `2026-12-09_rf_w18_c9_c10_park_dyn_bond_ablation` | 🔬 PLATEAU_PENDING | +12.60% | -7.64% | 1.648 | 1.559 | +85.3% | +56.2% | 0.557 | +0.1485 |
| C | `2026-12-09_rf_w20_c7_w19c2_exact_t2_iso_odd` | 🔬 PLATEAU_PENDING | +12.54% | -8.95% | 1.401 | 1.557 | +77.3% | +62.5% | 0.530 | +0.1597 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w18_d13_w17d12_st2018` | 🔬 PLATEAU_PENDING | +7.34% | -2.32% | 3.166 | 2.330 | +34.3% | +30.9% | 0.650 | +0.1482 |

## 最新已收割波次 `w20` 摘要（共 44 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w20_e6_v11_rt_iso_odd` | E | 🔬 PLATEAU_PENDING | +8.69% | -4.30% | 2.020 | 2.115 | +41.2% | +0.1541 |
| `2026-12-09_rf_w20_e11_gen2_hyst_plus_d9_core` | E | 🔬 PLATEAU_PENDING | +9.10% | -4.18% | 2.176 | 2.100 | +40.5% | +0.1612 |
| `2026-12-09_rf_w20_e10_gen2_hyst_w18c9_pct90` | E | 🔬 PLATEAU_PENDING | +9.44% | -4.54% | 2.081 | 2.089 | +43.7% | +0.1610 |
| `2026-12-09_rf_w20_e7_v11_rt_weekly_hyst` | E | 🔬 PLATEAU_PENDING | +8.49% | -4.21% | 2.016 | 2.085 | +39.9% | +0.1507 |
| `2026-12-09_rf_w20_a6_w19a8_st2016` | A | 🔬 PLATEAU_PENDING | +6.59% | -4.01% | 1.642 | 1.750 | +26.9% | +0.1719 |
| `2026-12-09_rf_w20_a1_w19a8_arhardthresh0p68_crowdingpctthre` | A | 🔬 PLATEAU_PENDING | +6.24% | -4.00% | 1.561 | 1.696 | +27.4% | +0.1772 |
| `2026-12-09_rf_w20_a3_w19a8_arhardthresh0p76_crowdingpctthre` | A | 🔬 PLATEAU_PENDING | +6.24% | -4.00% | 1.561 | 1.696 | +27.4% | +0.1772 |
| `2026-12-09_rf_w20_a2_w19a8_arhardthresh0p68_crowdingpctthre` | A | 🔬 PLATEAU_PENDING | +6.14% | -3.97% | 1.546 | 1.689 | +27.3% | +0.1759 |
| `2026-12-09_rf_w20_c7_w19c2_exact_t2_iso_odd` | C | 🔬 PLATEAU_PENDING | +12.54% | -8.95% | 1.401 | 1.557 | +62.5% | +0.1597 |
| `2026-12-09_rf_w20_c4_w19c2_cash1m` | C | 🔬 PLATEAU_PENDING | +12.18% | -6.76% | 1.802 | 1.518 | +50.4% | +0.1389 |
| `2026-12-09_rf_w20_c5_w19c2_st2016` | C | 🔬 PLATEAU_PENDING | +12.04% | -6.76% | 1.781 | 1.490 | +52.7% | +0.1383 |
| `2026-12-09_rf_w20_c3_w19c2_cash100k` | C | 🔬 PLATEAU_PENDING | +11.96% | -6.78% | 1.764 | 1.483 | +50.1% | +0.1280 |
| `2026-12-09_rf_w20_d8_core_reit_ladder_crowding90` | D | 🔬 PLATEAU_PENDING | +6.84% | -2.45% | 2.795 | 2.255 | +25.2% | +0.1452 |
| `2026-12-09_rf_w20_d4_w19d9_cash1m` | D | 🔬 PLATEAU_PENDING | +7.48% | -2.72% | 2.748 | 2.249 | +27.2% | +0.1471 |
| `2026-12-09_rf_w20_d3_w19d9_cash100k` | D | 🔬 PLATEAU_PENDING | +7.17% | -2.39% | 2.996 | 2.223 | +25.1% | +0.1421 |
| `2026-12-09_rf_w20_d6_core_reit_ulcer_bondladder` | D | 🔬 PLATEAU_PENDING | +6.95% | -2.64% | 2.637 | 2.209 | +24.5% | +0.1398 |
> _已折叠其余 28 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（88 项）
- `2026-12-09_rf_w19_d6_w17d10_cvartiltalpha0p55` (D): +7.86% / -2.86% / Shp 2.276 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w19_d5_w17d10_cvartiltalpha0p35` (D): +7.99% / -2.98% / Shp 2.274 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w19_d10_core_reit_ulcer_cap25` (D): +7.39% / -2.64% / Shp 2.255 (`track_d_core_next_v18.py`)
- `2026-12-09_rf_w20_d8_core_reit_ladder_crowding90` (D): +6.84% / -2.45% / Shp 2.255 (`track_d_core_next_v19.py`)
- `2026-12-09_rf_w19_d9_core_reit_ulcer_bondbear_cap28` (D): +7.40% / -2.64% / Shp 2.251 (`track_d_core_next_v18.py`)
- `2026-12-09_rf_w20_d4_w19d9_cash1m` (D): +7.48% / -2.72% / Shp 2.249 (`track_d_core_next_v18.py`)
- `2026-12-09_rf_w19_d8_core_ulcer_bondbear_cap28` (D): +7.63% / -2.64% / Shp 2.224 (`track_d_core_next_v18.py`)
- `2026-12-09_rf_w20_d3_w19d9_cash100k` (D): +7.17% / -2.39% / Shp 2.223 (`track_d_core_next_v18.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
