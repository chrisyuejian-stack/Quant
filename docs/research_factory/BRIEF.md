# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**404** 项 | 最新已收割波次：**w17** | 分布：A:88 / B:48 / C:87 / D:78 / E:103
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w17）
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
| C | `2026-12-09_rf_w17_c2_w16c1_crowdingpctthres88p0` | 🔬 PLATEAU_PENDING | +12.80% | -9.23% | 1.387 | 1.515 | +61.7% | +82.0% | 0.604 | +0.1193 |
| C | `2026-12-09_rf_w17_c6_w16c1_cash1m` | 🔬 PLATEAU_PENDING | +12.64% | -10.13% | 1.248 | 1.502 | +62.2% | +79.1% | 0.603 | +0.1159 |
| C | `2026-12-09_rf_w16_c1_w15c8_crowdingpctthres85p0` | 🔬 PLATEAU_PENDING | +12.65% | -10.20% | 1.241 | 1.502 | +61.7% | +79.8% | 0.604 | +0.1158 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w17_d12_core_bond_ladder_or_ar` | 🔬 PLATEAU_PENDING | +7.41% | -2.93% | 2.533 | 2.302 | +67.3% | +30.9% | 0.654 | +0.1541 |

## 最新已收割波次 `w17` 摘要（共 46 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w17_e4_w16e10_cash1m` | E | 🔬 PLATEAU_PENDING | +10.09% | -4.61% | 2.188 | 2.130 | +51.3% | +0.1654 |
| `2026-12-09_rf_w17_e8_trileg_e10_plus_d9_core` | E | 🔬 PLATEAU_PENDING | +9.55% | -4.25% | 2.248 | 2.109 | +47.9% | +0.1591 |
| `2026-12-09_rf_w17_e10_trileg_e9_c1_thresh85` | E | 🔬 PLATEAU_PENDING | +9.48% | -4.32% | 2.194 | 2.109 | +48.3% | — |
| `2026-12-09_rf_w17_e3_w16e10_cash100k` | E | 🔬 PLATEAU_PENDING | +9.78% | -4.45% | 2.195 | 2.108 | +49.8% | +0.1601 |
| `2026-12-09_rf_w17_a8_cta_comm11_clean_guard` | A | 🔬 PLATEAU_PENDING | +6.32% | -4.26% | 1.483 | 1.725 | +32.0% | +0.1853 |
| `2026-12-09_rf_w17_a9_cta_phase3_reit_india_clean` | A | 🔬 PLATEAU_PENDING | +6.07% | -4.00% | 1.518 | 1.661 | +26.4% | — |
| `2026-12-09_rf_w17_a7_w16a9_st2018` | A | 🔬 PLATEAU_PENDING | +4.73% | -3.55% | 1.332 | 1.486 | +18.0% | +0.0975 |
| `2026-12-09_rf_w17_a2_w15a10_targetvolann0p08_r2` | A | 🔬 PLATEAU_PENDING | +6.04% | -4.78% | 1.264 | 1.465 | +29.6% | +0.1489 |
| `2026-12-09_rf_w17_c2_w16c1_crowdingpctthres88p0` | C | 🔬 PLATEAU_PENDING | +12.80% | -9.23% | 1.387 | 1.515 | +82.0% | +0.1193 |
| `2026-12-09_rf_w17_c6_w16c1_cash1m` | C | 🔬 PLATEAU_PENDING | +12.64% | -10.13% | 1.248 | 1.502 | +79.1% | +0.1159 |
| `2026-12-09_rf_w17_c10_sector_div_reit_clean` | C | 🔬 PLATEAU_PENDING | +11.85% | -7.64% | 1.551 | 1.474 | +52.8% | +0.1237 |
| `2026-12-09_rf_w17_c5_w16c1_cash100k` | C | 🔬 PLATEAU_PENDING | +12.39% | -10.18% | 1.218 | 1.470 | +78.5% | +0.1063 |
| `2026-12-09_rf_w17_d12_core_bond_ladder_or_ar` | D | 🔬 PLATEAU_PENDING | +7.41% | -2.93% | 2.533 | 2.302 | +30.9% | +0.1541 |
| `2026-12-09_rf_w17_d11_core_reit_or_ar` | D | 🔬 PLATEAU_PENDING | +7.63% | -2.87% | 2.654 | 2.286 | +27.6% | +0.1584 |
| `2026-12-09_rf_w17_d10_core_ulcer_or_ar` | D | 🔬 PLATEAU_PENDING | +7.88% | -2.85% | 2.764 | 2.267 | +32.8% | +0.1511 |
| `2026-12-09_rf_w17_d1_w16d9_arsoftfloor0p7_arzthresh1p15` | D | 🔬 PLATEAU_PENDING | +7.71% | -2.88% | 2.678 | 2.264 | +33.0% | +0.1535 |
> _已折叠其余 30 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（90 项）
- `2026-12-09_rf_w17_d12_core_bond_ladder_or_ar` (D): +7.41% / -2.93% / Shp 2.302 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d11_core_reit_or_ar` (D): +7.63% / -2.87% / Shp 2.286 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d10_core_ulcer_or_ar` (D): +7.88% / -2.85% / Shp 2.267 (`track_d_core_next_v17.py`)
- `2026-12-09_rf_w17_d1_w16d9_arsoftfloor0p7_arzthresh1p15` (D): +7.71% / -2.88% / Shp 2.264 (`track_d_core_next_v16.py`)
- `2026-12-09_rf_w17_d3_w16d9_arsoftfloor0p78_arzthresh1p15` (D): +7.71% / -2.88% / Shp 2.264 (`track_d_core_next_v16.py`)
- `2026-12-09_rf_w17_d8_w16d9_cash1m` (D): +7.93% / -2.99% / Shp 2.260 (`track_d_core_next_v16.py`)
- `2026-12-09_rf_w17_d9_w16d9_st2018` (D): +7.96% / -2.60% / Shp 2.257 (`track_d_core_next_v16.py`)
- `2026-12-09_rf_w16_d9_core_or_ar_soft_guard` (D): +7.78% / -2.87% / Shp 2.242 (`track_d_core_next_v16.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
