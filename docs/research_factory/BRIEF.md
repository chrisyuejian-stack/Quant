# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**629** 项 | 最新已收割波次：**w22** | 分布：A:125 / B:48 / C:140 / D:134 / E:182
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w22）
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
| C | `2026-12-09_rf_w22_c9_w21c4_plat_holdbonus0p4_rebalband0p1` | 🔬 PLATEAU_PENDING | +12.53% | -7.71% | 1.625 | 1.618 | +74.6% | +64.9% | 0.516 | +0.1780 |
| C | `2026-12-09_rf_w21_c4_c_hyst35_band08` | 🔬 PLATEAU_PENDING | +12.41% | -7.96% | 1.558 | 1.612 | +79.3% | +59.0% | 0.525 | +0.1719 |
| C | `2026-12-09_rf_w22_c3_w21c4_cash1m` | 🔬 PLATEAU_PENDING | +12.36% | -7.57% | 1.633 | 1.604 | +80.4% | +57.5% | 0.520 | +0.1720 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w18_d13_w17d12_st2018` | 🔬 PLATEAU_PENDING | +7.34% | -2.32% | 3.166 | 2.330 | +34.3% | +30.9% | 0.650 | +0.1482 |

## 最新已收割波次 `w22` 摘要（共 46 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w22_e10_e10_c4_sectorholdbonus0p35` | E | 🔬 PLATEAU_PENDING | +9.74% | -4.84% | 2.014 | 2.148 | +44.3% | +0.1731 |
| `2026-12-09_rf_w22_e9_e10_sec_sectorrebalband0p08` | E | 🔬 PLATEAU_PENDING | +9.75% | -4.87% | 2.001 | 2.141 | +44.0% | +0.1713 |
| `2026-12-09_rf_w22_e4_w21e10_cash1m` | E | 🔬 PLATEAU_PENDING | +9.76% | -4.76% | 2.051 | 2.133 | +44.0% | +0.1702 |
| `2026-12-09_rf_w22_e15_e11_c4_sectorrebalband0p08` | E | 🔬 PLATEAU_PENDING | +9.19% | -4.32% | 2.128 | 2.115 | +38.6% | +0.1662 |
| `2026-12-09_rf_w22_a5_w21a5_st2018` | A | 🔬 PLATEAU_PENDING | +5.89% | -3.77% | 1.563 | 1.752 | +22.3% | +0.1418 |
| `2026-12-09_rf_w22_a8_a6_fx3_st2018` | A | 🔬 PLATEAU_PENDING | +6.40% | -4.03% | 1.586 | 1.738 | +24.7% | +0.1526 |
| `2026-12-09_rf_w22_a4_w21a5_st2016` | A | 🔬 PLATEAU_PENDING | +6.09% | -3.75% | 1.624 | 1.712 | +22.3% | +0.1624 |
| `2026-12-09_rf_w22_a3_w21a5_cash1m` | A | 🔬 PLATEAU_PENDING | +5.79% | -3.77% | 1.536 | 1.653 | +22.6% | +0.1647 |
| `2026-12-09_rf_w22_c9_w21c4_plat_holdbonus0p4_rebalband0p1` | C | 🔬 PLATEAU_PENDING | +12.53% | -7.71% | 1.625 | 1.618 | +64.9% | +0.1780 |
| `2026-12-09_rf_w22_c3_w21c4_cash1m` | C | 🔬 PLATEAU_PENDING | +12.36% | -7.57% | 1.633 | 1.604 | +57.5% | +0.1720 |
| `2026-12-09_rf_w22_c2_w21c4_cash100k` | C | 🔬 PLATEAU_PENDING | +12.60% | -7.53% | 1.673 | 1.592 | +54.1% | +0.1703 |
| `2026-12-09_rf_w22_c5_w21c4_st2018` | C | 🔬 PLATEAU_PENDING | +12.33% | -6.48% | 1.904 | 1.583 | +58.4% | +0.1495 |
| `2026-12-09_rf_w22_d3_w21d9_cash1m` | D | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.330 | +26.0% | +0.1501 |
| `2026-12-09_rf_w22_d6_w21d8_plat_crowdingpctthres85p0` | D | 🔬 PLATEAU_PENDING | +6.85% | -2.45% | 2.795 | 2.300 | +25.3% | +0.1497 |
| `2026-12-09_rf_w22_d2_w21d9_cash100k` | D | 🔬 PLATEAU_PENDING | +6.48% | -2.29% | 2.827 | 2.262 | +24.0% | +0.1391 |
| `2026-12-09_rf_w22_d5_w21d9_st2018` | D | 🔬 PLATEAU_PENDING | +6.54% | -2.58% | 2.541 | 2.251 | +25.2% | +0.1361 |
> _已折叠其余 30 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（91 项）
- `2026-12-09_rf_w22_d3_w21d9_cash1m` (D): +6.97% / -2.64% / Shp 2.330 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w22_d6_w21d8_plat_crowdingpctthres85p0` (D): +6.85% / -2.45% / Shp 2.300 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w21_d6_w20d8_st2018` (D): +6.74% / -2.38% / Shp 2.269 (`track_d_core_next_v19.py`)
- `2026-12-09_rf_w21_d9_core_reit_ladder_em_clean` (D): +6.71% / -2.59% / Shp 2.265 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w21_d4_w20d8_cash1m` (D): +6.82% / -2.64% / Shp 2.263 (`track_d_core_next_v19.py`)
- `2026-12-09_rf_w22_d2_w21d9_cash100k` (D): +6.48% / -2.29% / Shp 2.262 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w21_d8_core_reit_rate_ladder_only` (D): +6.84% / -2.45% / Shp 2.255 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w22_d5_w21d9_st2018` (D): +6.54% / -2.58% / Shp 2.251 (`track_d_core_next_v20.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
