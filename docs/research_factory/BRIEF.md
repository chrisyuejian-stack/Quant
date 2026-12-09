# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**450** 项 | 最新已收割波次：**w18** | 分布：A:92 / B:48 / C:97 / D:95 / E:118
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w18）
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
| C | `2026-12-09_rf_w18_c9_c10_park_dyn_bond_ablation` | 🔬 PLATEAU_PENDING | +12.60% | -7.64% | 1.648 | 1.559 | +85.3% | +56.2% | 0.557 | +0.1485 |
| C | `2026-12-09_rf_w17_c2_w16c1_crowdingpctthres88p0` | 🔬 PLATEAU_PENDING | +12.80% | -9.23% | 1.387 | 1.515 | +61.7% | +82.0% | 0.604 | +0.1193 |
| C | `2026-12-09_rf_w17_c6_w16c1_cash1m` | 🔬 PLATEAU_PENDING | +12.64% | -10.13% | 1.248 | 1.502 | +62.2% | +79.1% | 0.603 | +0.1159 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w18_d13_w17d12_st2018` | 🔬 PLATEAU_PENDING | +7.34% | -2.32% | 3.166 | 2.330 | +34.3% | +30.9% | 0.650 | +0.1482 |

## 最新已收割波次 `w18` 摘要（共 46 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w18_e12_gen2_lean_d12_c10_or_ar` | E | 🔬 PLATEAU_PENDING | +7.67% | -3.92% | 1.957 | 2.091 | +30.4% | +0.1547 |
| `2026-12-09_rf_w18_e7_gen2_lean_plus_c10_sector` | E | 🔬 PLATEAU_PENDING | +8.18% | -4.36% | 1.876 | 2.088 | +33.8% | +0.1530 |
| `2026-12-09_rf_w18_e11_gen2_lean_d12_c10_fusion` | E | 🔬 PLATEAU_PENDING | +7.63% | -4.00% | 1.908 | 2.079 | +30.4% | +0.1525 |
| `2026-12-09_rf_w18_e10_gen2_lean_d11_c10_fusion` | E | 🔬 PLATEAU_PENDING | +8.14% | -4.36% | 1.867 | 2.070 | +32.7% | — |
| `2026-12-09_rf_w18_a4_w17a9_st2018` | A | 🔬 PLATEAU_PENDING | +6.34% | -4.03% | 1.574 | 1.762 | +26.3% | +0.1482 |
| `2026-12-09_rf_w18_a1_w17a8_cost2p0x` | A | 🔬 PLATEAU_PENDING | +5.90% | -4.33% | 1.363 | 1.614 | +30.2% | +0.1681 |
| `2026-12-09_rf_w18_a3_w17a9_cost2p0x` | A | 🔬 PLATEAU_PENDING | +5.66% | -4.06% | 1.396 | 1.555 | +24.8% | +0.1535 |
| `2026-12-09_rf_w18_a2_w17a8_cost3p0x` | A | 🔬 PLATEAU_PENDING | +5.47% | -4.35% | 1.258 | 1.500 | +28.4% | +0.1518 |
| `2026-12-09_rf_w18_c9_c10_park_dyn_bond_ablation` | C | 🔬 PLATEAU_PENDING | +12.60% | -7.64% | 1.648 | 1.559 | +56.2% | +0.1485 |
| `2026-12-09_rf_w18_c6_w17c10_cash1m` | C | 🔬 PLATEAU_PENDING | +12.04% | -7.46% | 1.614 | 1.499 | +53.2% | +0.1315 |
| `2026-12-09_rf_w18_c8_c10_no_crowding_ablation` | C | 🔬 PLATEAU_PENDING | +12.31% | -7.04% | 1.748 | 1.462 | +53.0% | +0.1238 |
| `2026-12-09_rf_w18_c5_w17c10_cash100k` | C | 🔬 PLATEAU_PENDING | +11.71% | -7.63% | 1.534 | 1.452 | +51.4% | +0.1174 |
| `2026-12-09_rf_w18_d13_w17d12_st2018` | D | 🔬 PLATEAU_PENDING | +7.34% | -2.32% | 3.166 | 2.330 | +30.9% | +0.1482 |
| `2026-12-09_rf_w18_d9_w17d11_st2018` | D | 🔬 PLATEAU_PENDING | +7.70% | -2.34% | 3.294 | 2.311 | +27.3% | +0.1554 |
| `2026-12-09_rf_w18_d4_w17d10_cash1m` | D | 🔬 PLATEAU_PENDING | +8.05% | -2.98% | 2.704 | 2.295 | +33.4% | +0.1552 |
| `2026-12-09_rf_w18_d5_w17d10_st2018` | D | 🔬 PLATEAU_PENDING | +8.06% | -2.63% | 3.062 | 2.284 | +32.9% | +0.1471 |
> _已折叠其余 30 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（92 项）
- `2026-12-09_rf_w18_d13_w17d12_st2018` (D): +7.34% / -2.32% / Shp 2.330 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w18_d9_w17d11_st2018` (D): +7.70% / -2.34% / Shp 2.311 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d12_core_bond_ladder_or_ar` (D): +7.41% / -2.93% / Shp 2.302 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w18_d4_w17d10_cash1m` (D): +8.05% / -2.98% / Shp 2.295 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d11_core_reit_or_ar` (D): +7.63% / -2.87% / Shp 2.286 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w18_d5_w17d10_st2018` (D): +8.06% / -2.63% / Shp 2.284 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d10_core_ulcer_or_ar` (D): +7.88% / -2.85% / Shp 2.267 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d1_w16d9_arsoftfloor0p7_arzthresh1p15` (D): +7.71% / -2.88% / Shp 2.264 (`track_d_core_next_v16.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
