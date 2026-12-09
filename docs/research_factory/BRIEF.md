# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**494** 项 | 最新已收割波次：**w19** | 分布：A:100 / B:48 / C:108 / D:105 / E:133
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：1/3 | 最近突破：w18）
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
| C | `2026-12-09_rf_w19_c7_w18c9_st2016` | 🔬 PLATEAU_PENDING | +12.24% | -7.44% | 1.644 | 1.520 | +86.5% | +55.2% | 0.555 | +0.1476 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w18_d13_w17d12_st2018` | 🔬 PLATEAU_PENDING | +7.34% | -2.32% | 3.166 | 2.330 | +34.3% | +30.9% | 0.650 | +0.1482 |

## 最新已收割波次 `w19` 摘要（共 44 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w19_e6_v11_clean4_dyn2_t2_tick_cap28` | E | 🔬 PLATEAU_PENDING | +8.93% | -4.15% | 2.151 | 2.178 | +43.5% | +0.1633 |
| `2026-12-09_rf_w19_e5_v11_clean4_dyn2_t2_iso_cap28` | E | 🔬 PLATEAU_PENDING | +8.44% | -4.16% | 2.030 | 2.066 | +36.6% | +0.1548 |
| `2026-12-09_rf_w19_e3_w18e12_cash100k` | E | 🔬 PLATEAU_PENDING | +7.39% | -3.84% | 1.924 | 2.044 | +29.2% | +0.1461 |
| `2026-12-09_rf_w19_e10_w16e10_rt_w18c9_d11_reit` | E | 🔬 PLATEAU_PENDING | +8.89% | -4.22% | 2.107 | 2.025 | +34.6% | — |
| `2026-12-09_rf_w19_a6_w17a9_st2016` | A | 🔬 PLATEAU_PENDING | +6.50% | -4.01% | 1.619 | 1.730 | +26.4% | +0.1687 |
| `2026-12-09_rf_w19_a5_w17a9_cash1m` | A | 🔬 PLATEAU_PENDING | +6.14% | -4.03% | 1.524 | 1.676 | +26.7% | +0.1715 |
| `2026-12-09_rf_w19_a8_cta_reit_india_ar72_caps` | A | 🔬 PLATEAU_PENDING | +6.15% | -4.00% | 1.536 | 1.675 | +27.0% | +0.1734 |
| `2026-12-09_rf_w19_a1_w17a9_targetvolann0p075` | A | 🔬 PLATEAU_PENDING | +6.06% | -4.00% | 1.515 | 1.667 | +26.4% | +0.1703 |
| `2026-12-09_rf_w19_c6_w18c9_cash1m` | C | 🔬 PLATEAU_PENDING | +12.51% | -7.45% | 1.681 | 1.560 | +53.8% | +0.1503 |
| `2026-12-09_rf_w19_c7_w18c9_st2016` | C | 🔬 PLATEAU_PENDING | +12.24% | -7.44% | 1.644 | 1.520 | +55.2% | +0.1476 |
| `2026-12-09_rf_w19_c2_w18c9_crowdingpctthres90p0` | C | 🔬 PLATEAU_PENDING | +12.15% | -6.78% | 1.793 | 1.515 | +50.5% | +0.1396 |
| `2026-12-09_rf_w19_c5_w18c9_cash100k` | C | 🔬 PLATEAU_PENDING | +12.20% | -7.63% | 1.598 | 1.512 | +53.9% | +0.1354 |
| `2026-12-09_rf_w19_d6_w17d10_cvartiltalpha0p55` | D | 🔬 PLATEAU_PENDING | +7.86% | -2.86% | 2.743 | 2.276 | +32.3% | +0.1522 |
| `2026-12-09_rf_w19_d5_w17d10_cvartiltalpha0p35` | D | 🔬 PLATEAU_PENDING | +7.99% | -2.98% | 2.681 | 2.274 | +33.4% | +0.1517 |
| `2026-12-09_rf_w19_d10_core_reit_ulcer_cap25` | D | 🔬 PLATEAU_PENDING | +7.39% | -2.64% | 2.806 | 2.255 | +27.9% | +0.1470 |
| `2026-12-09_rf_w19_d9_core_reit_ulcer_bondbear_cap28` | D | 🔬 PLATEAU_PENDING | +7.40% | -2.64% | 2.807 | 2.251 | +27.8% | +0.1470 |
> _已折叠其余 28 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（90 项）
- `2026-12-09_rf_w18_d13_w17d12_st2018` (D): +7.34% / -2.32% / Shp 2.330 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w18_d9_w17d11_st2018` (D): +7.70% / -2.34% / Shp 2.311 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w18_d4_w17d10_cash1m` (D): +8.05% / -2.98% / Shp 2.295 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w18_d5_w17d10_st2018` (D): +8.06% / -2.63% / Shp 2.284 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w19_d6_w17d10_cvartiltalpha0p55` (D): +7.86% / -2.86% / Shp 2.276 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w19_d5_w17d10_cvartiltalpha0p35` (D): +7.99% / -2.98% / Shp 2.274 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w19_d10_core_reit_ulcer_cap25` (D): +7.39% / -2.64% / Shp 2.255 (`track_d_core_next_v18.py`)
- `2026-12-09_rf_w18_d10_w17d12_cost2p0x` (D): +7.13% / -3.01% / Shp 2.252 (`track_d_core_next_v17.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
