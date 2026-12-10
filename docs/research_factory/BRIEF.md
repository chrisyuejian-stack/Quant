# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**968** 项 | 最新已收割波次：**w29** | 分布：A:179 / B:48 / C:221 / D:188 / E:332
> **饱和熔断仪**：⏸️ 已休眠（连续3波无实质净增益（w27,w28,w29，dry_streak=3/3），自动休眠等待新数据或新方向）
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-09_rf_w29_e3_w28e9_cash1m` | 🔬 PLATEAU_PENDING | +9.15% | -4.35% | 2.101 | 2.239 | +58.4% | +38.3% | 0.687 | +0.1727 |
| E | `2026-12-09_rf_w28_e8_w27e12_cash1m` | 🔬 PLATEAU_PENDING | +9.05% | -4.31% | 2.102 | 2.221 | +57.9% | +37.7% | 0.687 | +0.1694 |
| E | `2026-12-09_rf_w28_e9_e18_core_riskon_ar_cost1p0x` | 🔬 PLATEAU_PENDING | +9.01% | -4.43% | 2.033 | 2.221 | +57.1% | +37.9% | 0.685 | +0.1693 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w27_c5_w25c9_plat_holdbonus0p3_rebalband0p11` | 🔬 PLATEAU_PENDING | +13.10% | -6.49% | 2.017 | 1.759 | +90.8% | +57.9% | 0.460 | +0.2350 |
| C | `2026-12-09_rf_w25_c5_w24c11_st2018` | 🔬 PLATEAU_PENDING | +13.61% | -6.08% | 2.237 | 1.742 | +63.8% | +68.5% | 0.503 | +0.2040 |
| C | `2026-12-09_rf_w26_c3_w25c9_cash1m` | 🔬 PLATEAU_PENDING | +13.17% | -6.57% | 2.006 | 1.739 | +86.6% | +62.3% | 0.450 | +0.2364 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-09_rf_w24_d3_w23d7_cash1m` | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +66.2% | +25.9% | 0.640 | +0.1538 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |

## 最新已收割波次 `w29` 摘要（共 48 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w29_e3_w28e9_cash1m` | E | 🔬 PLATEAU_PENDING | +9.15% | -4.35% | 2.101 | 2.239 | +38.3% | +0.1727 |
| `2026-12-09_rf_w29_e21_e9_inv_corr_tilt_cost1p0x` | E | 🔬 PLATEAU_PENDING | +9.32% | -4.62% | 2.018 | 2.216 | +39.8% | +0.1732 |
| `2026-12-09_rf_w29_e17_e9_sec_cvar_tilt_cost1p0x` | E | 🔬 PLATEAU_PENDING | +8.89% | -4.53% | 1.962 | 2.201 | +37.6% | +0.1662 |
| `2026-12-09_rf_w29_e15_e15_core_riskon_ar_cost1p0x` | E | 🔬 PLATEAU_PENDING | +10.14% | -4.92% | 2.062 | 2.196 | +47.1% | +0.1826 |
| `2026-12-09_rf_w29_a1_a8_dn_cvar_cost1p0x` | A | 🔬 PLATEAU_PENDING | +5.35% | -2.94% | 1.817 | 1.580 | +21.1% | +0.1535 |
| `2026-12-09_rf_w29_a8_w27a8_plat_targetvolann0p095_rebalband` | A | 🔬 PLATEAU_PENDING | +5.72% | -3.74% | 1.526 | 1.548 | +25.5% | +0.1552 |
| `2026-12-09_rf_w29_a6_w27a8_plat_targetvolann0p075_rebalband` | A | 🔬 PLATEAU_PENDING | +5.70% | -3.75% | 1.522 | 1.547 | +25.5% | +0.1548 |
| `2026-12-09_rf_w29_a7_w27a8_plat_targetvolann0p095_rebalband` | A | 🔬 PLATEAU_PENDING | +5.76% | -3.30% | 1.746 | 1.528 | +25.0% | +0.1581 |
| `2026-12-09_rf_w29_c4_w28c10_st2018` | C | 🔬 PLATEAU_PENDING | +12.77% | -6.08% | 2.100 | 1.715 | +59.3% | +0.2089 |
| `2026-12-09_rf_w29_c2_w28c10_cash100k` | C | 🔬 PLATEAU_PENDING | +12.51% | -6.37% | 1.963 | 1.681 | +56.7% | +0.2130 |
| `2026-12-09_rf_w29_c3_w28c10_cash1m` | C | 🔬 PLATEAU_PENDING | +12.19% | -6.39% | 1.906 | 1.638 | +58.0% | +0.2027 |
| `2026-12-09_rf_w29_c5_c10_em_split_en_cost1p0x` | C | 🔬 PLATEAU_PENDING | +11.83% | -9.08% | 1.303 | 1.543 | +55.1% | +0.1904 |
| `2026-12-09_rf_w29_d4_w28d5_cash1m` | D | 🔬 PLATEAU_PENDING | +6.59% | -2.80% | 2.350 | 2.091 | +27.2% | +0.1330 |
| `2026-12-09_rf_w29_d6_w28d5_st2018` | D | 🔬 PLATEAU_PENDING | +6.42% | -2.72% | 2.360 | 2.090 | +25.1% | +0.1150 |
| `2026-12-09_rf_w29_d7_d5_crowd_lin_cost1p0x` | D | ⚖️ HOLD | +6.49% | -2.85% | 2.273 | 2.061 | +26.6% | +0.1249 |
| `2026-12-09_rf_w29_d8_d5_crowd_lin_cost2p0x` | D | ⚖️ HOLD | +6.36% | -2.87% | 2.217 | 2.022 | +26.1% | +0.1202 |
> _已折叠其余 32 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（81 项）
- `2026-12-09_rf_w29_e3_w28e9_cash1m` (E): +9.15% / -4.35% / Shp 2.239 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w28_e8_w27e12_cash1m` (E): +9.05% / -4.31% / Shp 2.221 (`track_e_trileg_portfolio_v25.py`)
- `2026-12-09_rf_w28_e9_e18_core_riskon_ar_cost1p0x` (E): +9.01% / -4.43% / Shp 2.221 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w28_e3_w27e18_cash1m` (E): +9.13% / -4.35% / Shp 2.216 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w29_e21_e9_inv_corr_tilt_cost1p0x` (E): +9.32% / -4.62% / Shp 2.216 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w29_e17_e9_sec_cvar_tilt_cost1p0x` (E): +8.89% / -4.53% / Shp 2.201 (`track_e_trileg_portfolio_v28.py`)
- `2026-12-09_rf_w29_e15_e15_core_riskon_ar_cost1p0x` (E): +10.14% / -4.92% / Shp 2.196 (`track_e_trileg_portfolio_v26.py`)
- `2026-12-09_rf_w29_e11_w28e15_cash1m` (E): +10.29% / -4.95% / Shp 2.191 (`track_e_trileg_portfolio_v26.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
