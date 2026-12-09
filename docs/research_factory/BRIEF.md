# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**675** 项 | 最新已收割波次：**w23** | 分布：A:133 / B:48 / C:154 / D:144 / E:196
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w23）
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
| C | `2026-12-09_rf_w23_c8_w22c9_plat_holdbonus0p35_rebalband0p12` | 🔬 PLATEAU_PENDING | +13.40% | -6.57% | 2.041 | 1.714 | +84.1% | +67.6% | 0.504 | +0.2106 |
| C | `2026-12-09_rf_w23_c7_w22c9_plat_holdbonus0p35_rebalband0p1` | 🔬 PLATEAU_PENDING | +13.23% | -7.71% | 1.715 | 1.689 | +88.1% | +61.7% | 0.514 | +0.1999 |
| C | `2026-12-09_rf_w23_c10_w22c9_plat_holdbonus0p45_rebalband0p12` | 🔬 PLATEAU_PENDING | +13.19% | -6.36% | 2.076 | 1.684 | +80.9% | +67.8% | 0.513 | +0.1988 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w23_d4_w22d6_cash1m` | 🔬 PLATEAU_PENDING | +6.96% | -2.64% | 2.641 | 2.333 | +65.9% | +26.0% | 0.629 | +0.1531 |

## 最新已收割波次 `w23` 摘要（共 46 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w23_e10_e10_a6_tsmom_phase3_fx3` | E | 🔬 PLATEAU_PENDING | +8.82% | -4.41% | 2.001 | 2.165 | +36.7% | +0.1614 |
| `2026-12-09_rf_w23_e3_w22e10_cash1m` | E | 🔬 PLATEAU_PENDING | +9.86% | -4.86% | 2.028 | 2.157 | +44.6% | +0.1750 |
| `2026-12-09_rf_w23_e7_w22e15_cash1m` | E | 🔬 PLATEAU_PENDING | +9.34% | -4.34% | 2.151 | 2.138 | +39.1% | +0.1709 |
| `2026-12-09_rf_w23_e14_e10_leg_ar_softtaper` | E | 🔬 PLATEAU_PENDING | +9.53% | -4.83% | 1.973 | 2.118 | +43.3% | +0.1669 |
| `2026-12-09_rf_w23_a8_a7_riskon_st2018` | A | 🔬 PLATEAU_PENDING | +6.41% | -4.03% | 1.588 | 1.740 | +24.8% | +0.1529 |
| `2026-12-09_rf_w23_a3_w22a6_cash1m` | A | 🔬 PLATEAU_PENDING | +6.09% | -4.02% | 1.513 | 1.624 | +25.1% | +0.1720 |
| `2026-12-09_rf_w23_a7_a6_ar_riskon_softtaper` | A | 🔬 PLATEAU_PENDING | +6.04% | -4.00% | 1.511 | 1.618 | +24.8% | +0.1714 |
| `2026-12-09_rf_w23_a4_w22a6_st2016` | A | 🔬 PLATEAU_PENDING | +6.13% | -4.04% | 1.519 | 1.614 | +24.7% | +0.1683 |
| `2026-12-09_rf_w23_c8_w22c9_plat_holdbonus0p35_rebalband0p12` | C | 🔬 PLATEAU_PENDING | +13.40% | -6.57% | 2.041 | 1.714 | +67.6% | +0.2106 |
| `2026-12-09_rf_w23_c7_w22c9_plat_holdbonus0p35_rebalband0p1` | C | 🔬 PLATEAU_PENDING | +13.23% | -7.71% | 1.715 | 1.689 | +61.7% | +0.1999 |
| `2026-12-09_rf_w23_c10_w22c9_plat_holdbonus0p45_rebalband0p12` | C | 🔬 PLATEAU_PENDING | +13.19% | -6.36% | 2.076 | 1.684 | +67.8% | +0.1988 |
| `2026-12-09_rf_w23_c13_c9_ar_softtaper` | C | 🔬 PLATEAU_PENDING | +12.62% | -6.56% | 1.923 | 1.646 | +63.5% | +0.1841 |
| `2026-12-09_rf_w23_d4_w22d6_cash1m` | D | 🔬 PLATEAU_PENDING | +6.96% | -2.64% | 2.641 | 2.333 | +26.0% | +0.1531 |
| `2026-12-09_rf_w23_d7_d6_rateladder_emclean_synth` | D | 🔬 PLATEAU_PENDING | +6.78% | -2.59% | 2.615 | 2.322 | +26.1% | +0.1497 |
| `2026-12-09_rf_w23_d3_w22d6_cash100k` | D | 🔬 PLATEAU_PENDING | +6.51% | -2.28% | 2.849 | 2.280 | +24.8% | +0.1417 |
| `2026-12-09_rf_w23_d8_d7_rateladder_emclean_cost2x` | D | 🔬 PLATEAU_PENDING | +6.59% | -2.64% | 2.496 | 2.264 | +25.0% | +0.1433 |
> _已折叠其余 30 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（91 项）
- `2026-12-09_rf_w23_d4_w22d6_cash1m` (D): +6.96% / -2.64% / Shp 2.333 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w22_d3_w21d9_cash1m` (D): +6.97% / -2.64% / Shp 2.330 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w23_d7_d6_rateladder_emclean_synth` (D): +6.78% / -2.59% / Shp 2.322 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w22_d6_w21d8_plat_crowdingpctthres85p0` (D): +6.85% / -2.45% / Shp 2.300 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w23_d3_w22d6_cash100k` (D): +6.51% / -2.28% / Shp 2.280 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w23_d8_d7_rateladder_emclean_cost2x` (D): +6.59% / -2.64% / Shp 2.264 (`track_d_core_next_v21.py`)
- `2026-12-09_rf_w22_d2_w21d9_cash100k` (D): +6.48% / -2.29% / Shp 2.262 (`track_d_core_next_v20.py`)
- `2026-12-09_rf_w22_d5_w21d9_st2018` (D): +6.54% / -2.58% / Shp 2.251 (`track_d_core_next_v20.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
