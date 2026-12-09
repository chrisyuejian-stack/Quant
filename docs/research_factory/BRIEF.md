# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**871** 项 | 最新已收割波次：**w27** | 分布：A:162 / B:48 / C:202 / D:173 / E:286
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：1/3 | 最近突破：w26）
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-09_rf_w27_e7_w26e21_cash1m` | 🔬 PLATEAU_PENDING | +9.06% | -4.45% | 2.036 | 2.203 | +57.6% | +38.0% | 0.683 | +0.1689 |
| E | `2026-12-09_rf_w27_e18_e15_dual_id_tilt_cost1p0x` | 🔬 PLATEAU_PENDING | +9.02% | -4.43% | 2.035 | 2.203 | +57.1% | +38.0% | 0.687 | +0.1672 |
| E | `2026-12-09_rf_w27_e12_e15_core_riskon_ar_cost1p0x` | 🔬 PLATEAU_PENDING | +8.90% | -4.38% | 2.033 | 2.198 | +56.5% | +37.2% | 0.686 | +0.1653 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w27_c5_w25c9_plat_holdbonus0p3_rebalband0p11` | 🔬 PLATEAU_PENDING | +13.10% | -6.49% | 2.017 | 1.759 | +90.8% | +57.9% | 0.460 | +0.2350 |
| C | `2026-12-09_rf_w25_c5_w24c11_st2018` | 🔬 PLATEAU_PENDING | +13.61% | -6.08% | 2.237 | 1.742 | +63.8% | +68.5% | 0.503 | +0.2040 |
| C | `2026-12-09_rf_w26_c3_w25c9_cash1m` | 🔬 PLATEAU_PENDING | +13.17% | -6.57% | 2.006 | 1.739 | +86.6% | +62.3% | 0.450 | +0.2364 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-09_rf_w24_d3_w23d7_cash1m` | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +66.2% | +25.9% | 0.640 | +0.1538 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |

## 最新已收割波次 `w27` 摘要（共 50 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w27_e7_w26e21_cash1m` | E | 🔬 PLATEAU_PENDING | +9.06% | -4.45% | 2.036 | 2.203 | +38.0% | +0.1689 |
| `2026-12-09_rf_w27_e18_e15_dual_id_tilt_cost1p0x` | E | 🔬 PLATEAU_PENDING | +9.02% | -4.43% | 2.035 | 2.203 | +38.0% | +0.1672 |
| `2026-12-09_rf_w27_e12_e15_core_riskon_ar_cost1p0x` | E | 🔬 PLATEAU_PENDING | +8.90% | -4.38% | 2.033 | 2.198 | +37.2% | +0.1653 |
| `2026-12-09_rf_w27_e16_e15_tsmom_crowd_lin_cost1p0x` | E | 🔬 PLATEAU_PENDING | +8.93% | -4.37% | 2.044 | 2.179 | +37.3% | +0.1635 |
| `2026-12-09_rf_w27_a5_w26a3_st2018` | A | 🔬 PLATEAU_PENDING | +6.51% | -4.04% | 1.613 | 1.792 | +24.5% | +0.1595 |
| `2026-12-09_rf_w27_a3_w26a3_cash1m` | A | 🔬 PLATEAU_PENDING | +6.16% | -4.02% | 1.532 | 1.663 | +24.9% | +0.1794 |
| `2026-12-09_rf_w27_a6_a3_id_tilt_cost1p0x` | A | 🔬 PLATEAU_PENDING | +6.20% | -4.11% | 1.508 | 1.654 | +26.1% | +0.1810 |
| `2026-12-09_rf_w27_a4_w26a3_st2016` | A | 🔬 PLATEAU_PENDING | +6.22% | -4.04% | 1.541 | 1.653 | +24.6% | +0.1743 |
| `2026-12-09_rf_w27_c5_w25c9_plat_holdbonus0p3_rebalband0p11` | C | 🔬 PLATEAU_PENDING | +13.10% | -6.49% | 2.017 | 1.759 | +57.9% | +0.2350 |
| `2026-12-09_rf_w27_c8_w25c9_plat_holdbonus0p4_rebalband0p14` | C | 🔬 PLATEAU_PENDING | +12.93% | -6.56% | 1.970 | 1.717 | +59.8% | +0.2348 |
| `2026-12-09_rf_w27_c7_w25c9_plat_holdbonus0p4_rebalband0p11` | C | 🔬 PLATEAU_PENDING | +12.68% | -6.49% | 1.954 | 1.682 | +57.2% | +0.2175 |
| `2026-12-09_rf_w27_c9_c9_id_tilt_cost1p0x` | C | 🔬 PLATEAU_PENDING | +12.54% | -6.57% | 1.910 | 1.653 | +57.8% | +0.2122 |
| `2026-12-09_rf_w27_d2_w26d1_cash100k` | D | 🔬 PLATEAU_PENDING | +6.47% | -2.83% | 2.286 | 2.182 | +26.4% | +0.1328 |
| `2026-12-09_rf_w27_d3_w26d1_cash1m` | D | 🔬 PLATEAU_PENDING | +6.79% | -2.85% | 2.384 | 2.173 | +26.5% | +0.1383 |
| `2026-12-09_rf_w27_d5_w26d1_st2018` | D | 🔬 PLATEAU_PENDING | +6.48% | -2.83% | 2.290 | 2.124 | +26.3% | +0.1242 |
| `2026-12-09_rf_w27_d6_w26d1_plat_arcorrgate0p2` | D | 🔬 PLATEAU_PENDING | +6.54% | -2.83% | 2.316 | 2.117 | +25.8% | +0.1300 |
> _已折叠其余 34 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（91 项）
- `2026-12-09_rf_w27_e18_e15_dual_id_tilt_cost1p0x` (E): +9.02% / -4.43% / Shp 2.203 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w27_e7_w26e21_cash1m` (E): +9.06% / -4.45% / Shp 2.203 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w27_e12_e15_core_riskon_ar_cost1p0x` (E): +8.90% / -4.38% / Shp 2.198 (`track_e_trileg_portfolio_v25.py`)
- `2026-12-09_rf_w26_e7_w25e15_cash1m` (E): +9.05% / -4.31% / Shp 2.196 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w26_e12_w25e22_cash1m` (E): +9.37% / -4.51% / Shp 2.193 (`track_e_trileg_portfolio_v23.py`)
- `2026-12-09_rf_w26_e21_w25e15_plat_sectorholdbonus0p35_sector` (E): +8.95% / -4.53% / Shp 2.192 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w27_d2_w26d1_cash100k` (D): +6.47% / -2.83% / Shp 2.182 (`track_d_core_next_v24.py`)
- `2026-12-09_rf_w27_e16_e15_tsmom_crowd_lin_cost1p0x` (E): +8.93% / -4.37% / Shp 2.179 (`track_e_trileg_portfolio_v26.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
