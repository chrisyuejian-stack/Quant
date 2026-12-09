# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**920** 项 | 最新已收割波次：**w28** | 分布：A:171 / B:48 / C:213 / D:180 / E:308
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：2/3 | 最近突破：w26）
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-09_rf_w28_e8_w27e12_cash1m` | 🔬 PLATEAU_PENDING | +9.05% | -4.31% | 2.102 | 2.221 | +57.9% | +37.7% | 0.687 | +0.1694 |
| E | `2026-12-09_rf_w28_e9_e18_core_riskon_ar_cost1p0x` | 🔬 PLATEAU_PENDING | +9.01% | -4.43% | 2.033 | 2.221 | +57.1% | +37.9% | 0.685 | +0.1693 |
| E | `2026-12-09_rf_w28_e3_w27e18_cash1m` | 🔬 PLATEAU_PENDING | +9.13% | -4.35% | 2.097 | 2.216 | +58.1% | +38.4% | 0.688 | +0.1699 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w27_c5_w25c9_plat_holdbonus0p3_rebalband0p11` | 🔬 PLATEAU_PENDING | +13.10% | -6.49% | 2.017 | 1.759 | +90.8% | +57.9% | 0.460 | +0.2350 |
| C | `2026-12-09_rf_w25_c5_w24c11_st2018` | 🔬 PLATEAU_PENDING | +13.61% | -6.08% | 2.237 | 1.742 | +63.8% | +68.5% | 0.503 | +0.2040 |
| C | `2026-12-09_rf_w26_c3_w25c9_cash1m` | 🔬 PLATEAU_PENDING | +13.17% | -6.57% | 2.006 | 1.739 | +86.6% | +62.3% | 0.450 | +0.2364 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-09_rf_w24_d3_w23d7_cash1m` | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +66.2% | +25.9% | 0.640 | +0.1538 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |

## 最新已收割波次 `w28` 摘要（共 49 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w28_e8_w27e12_cash1m` | E | 🔬 PLATEAU_PENDING | +9.05% | -4.31% | 2.102 | 2.221 | +37.7% | +0.1694 |
| `2026-12-09_rf_w28_e9_e18_core_riskon_ar_cost1p0x` | E | 🔬 PLATEAU_PENDING | +9.01% | -4.43% | 2.033 | 2.221 | +37.9% | +0.1693 |
| `2026-12-09_rf_w28_e3_w27e18_cash1m` | E | 🔬 PLATEAU_PENDING | +9.13% | -4.35% | 2.097 | 2.216 | +38.4% | +0.1699 |
| `2026-12-09_rf_w28_e17_e18_band0p16_cost1p0x` | E | 🔬 PLATEAU_PENDING | +9.01% | -4.58% | 1.967 | 2.188 | +38.2% | +0.1661 |
| `2026-12-09_rf_w28_a4_w27a8_st2018` | A | 🔬 PLATEAU_PENDING | +6.34% | -3.29% | 1.930 | 1.682 | +25.9% | +0.1468 |
| `2026-12-09_rf_w28_a7_w26a3_plat_crowdinglopct70p0` | A | 🔬 PLATEAU_PENDING | +6.19% | -4.01% | 1.545 | 1.678 | +25.3% | +0.1819 |
| `2026-12-09_rf_w28_a8_w26a3_plat_crowdinglopct75p0` | A | 🔬 PLATEAU_PENDING | +6.15% | -4.00% | 1.536 | 1.659 | +25.0% | +0.1798 |
| `2026-12-09_rf_w28_a9_w26a3_plat_crowdinglopct85p0` | A | 🔬 PLATEAU_PENDING | +6.07% | -4.01% | 1.514 | 1.640 | +24.3% | +0.1754 |
| `2026-12-09_rf_w28_c6_c5_id_tilt_cost1p0x` | C | 🔬 PLATEAU_PENDING | +12.74% | -6.49% | 1.962 | 1.730 | +52.1% | +0.2269 |
| `2026-12-09_rf_w28_c3_w27c5_cash100k` | C | 🔬 PLATEAU_PENDING | +12.65% | -6.54% | 1.935 | 1.683 | +57.0% | +0.2159 |
| `2026-12-09_rf_w28_c5_w27c5_st2018` | C | 🔬 PLATEAU_PENDING | +12.61% | -6.08% | 2.073 | 1.674 | +59.8% | +0.2005 |
| `2026-12-09_rf_w28_c10_c5_hrp_cvar_tilt_cost1p0x` | C | 🔬 PLATEAU_PENDING | +12.48% | -6.40% | 1.951 | 1.670 | +59.0% | +0.2109 |
| `2026-12-09_rf_w28_d5_w26d1_plat_covwindow72_cvartiltalpha0p` | D | ⚖️ HOLD | +6.42% | -2.74% | 2.342 | 2.059 | +26.8% | +0.1275 |
| `2026-12-09_rf_w28_d4_w26d1_plat_covwindow72_cvartiltalpha0p` | D | ⚖️ HOLD | +6.45% | -2.80% | 2.309 | 2.052 | +26.8% | +0.1250 |
| `2026-12-09_rf_w28_d1_d1_rate_cdb_uni_cost1p0x` | D | ⚖️ HOLD | +6.27% | -2.83% | 2.218 | 1.990 | +22.4% | +0.1090 |
| `2026-12-09_rf_w28_d2_d1_rate_cdb_uni_cost2p0x` | D | ⚖️ HOLD | +6.14% | -2.84% | 2.163 | 1.951 | +22.1% | +0.1046 |
> _已折叠其余 33 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（87 项）
- `2026-12-09_rf_w28_e8_w27e12_cash1m` (E): +9.05% / -4.31% / Shp 2.221 (`track_e_trileg_portfolio_v25.py`)
- `2026-12-09_rf_w28_e9_e18_core_riskon_ar_cost1p0x` (E): +9.01% / -4.43% / Shp 2.221 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w28_e3_w27e18_cash1m` (E): +9.13% / -4.35% / Shp 2.216 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w27_e18_e15_dual_id_tilt_cost1p0x` (E): +9.02% / -4.43% / Shp 2.203 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w27_e7_w26e21_cash1m` (E): +9.06% / -4.45% / Shp 2.203 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w27_e12_e15_core_riskon_ar_cost1p0x` (E): +8.90% / -4.38% / Shp 2.198 (`track_e_trileg_portfolio_v25.py`)
- `2026-12-09_rf_w28_e17_e18_band0p16_cost1p0x` (E): +9.01% / -4.58% / Shp 2.188 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w28_e15_e22_dual_id_tilt_cost1p0x` (E): +10.19% / -4.92% / Shp 2.183 (`track_e_trileg_portfolio_v26.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
