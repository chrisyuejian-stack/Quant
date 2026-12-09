# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**821** 项 | 最新已收割波次：**w26** | 分布：A:153 / B:48 / C:192 / D:165 / E:263
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w26）
> **硬红线**：① Track B 已永久冻结；② 日常任务强制 `end_date <= 2025-12-31`（严禁借 2026 盲测调参）；③ 严禁改动冻结基准 `BENCHMARK_V2`（9年 `+9.24% / -6.22% / Shp 1.597`）；④ 每波 12~60 项，50%+ 算力用于二维高原/2x-3x成本/多资金/多起点打假压测与 Phase 3 新资产。

## 各活跃赛道现役 Top 3 Champion（Track B 已冻结）
| 赛道 | Run ID | 结论 | 年化 | MaxDD | Calmar | Sharpe | 探索 | 验证 | 相关(v2) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E | `2026-12-09_rf_w25_e7_w24e15_cash1m` | 🔬 PLATEAU_PENDING | +9.07% | -4.31% | 2.107 | 2.196 | +57.7% | +38.0% | 0.688 | +0.1670 |
| E | `2026-12-09_rf_w26_e7_w25e15_cash1m` | 🔬 PLATEAU_PENDING | +9.05% | -4.31% | 2.102 | 2.196 | +57.7% | +37.8% | 0.688 | +0.1666 |
| E | `2026-12-09_rf_w26_e12_w25e22_cash1m` | 🔬 PLATEAU_PENDING | +9.37% | -4.51% | 2.079 | 2.193 | +59.5% | +39.9% | 0.689 | +0.1709 |
| A | `2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.06% | -2.76% | 2.197 | 1.954 | +57.3% | +21.2% | 0.368 | +0.1906 |
| A | `2026-12-08_rf_w07_a3_cta_credit_duration_expand` | 🔬 PLATEAU_PENDING | +6.66% | -3.84% | 1.736 | 1.891 | +61.5% | +25.5% | 0.390 | +0.1831 |
| A | `2026-12-08_rf_w09_a1_a3_dual_speed_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +6.04% | -3.27% | 1.847 | 1.842 | +56.0% | +21.9% | 0.361 | +0.1717 |
| C | `2026-12-09_rf_w25_c5_w24c11_st2018` | 🔬 PLATEAU_PENDING | +13.61% | -6.08% | 2.237 | 1.742 | +63.8% | +68.5% | 0.503 | +0.2040 |
| C | `2026-12-09_rf_w26_c3_w25c9_cash1m` | 🔬 PLATEAU_PENDING | +13.17% | -6.57% | 2.006 | 1.739 | +86.6% | +62.3% | 0.450 | +0.2364 |
| C | `2026-12-09_rf_w24_c6_w23c8_st2018` | 🔬 PLATEAU_PENDING | +13.58% | -6.73% | 2.020 | 1.733 | +63.5% | +68.5% | 0.503 | +0.2021 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-09_rf_w24_d3_w23d7_cash1m` | 🔬 PLATEAU_PENDING | +6.97% | -2.64% | 2.645 | 2.366 | +66.2% | +25.9% | 0.640 | +0.1538 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |

## 最新已收割波次 `w26` 摘要（共 49 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w26_e7_w25e15_cash1m` | E | 🔬 PLATEAU_PENDING | +9.05% | -4.31% | 2.102 | 2.196 | +37.8% | +0.1666 |
| `2026-12-09_rf_w26_e12_w25e22_cash1m` | E | 🔬 PLATEAU_PENDING | +9.37% | -4.51% | 2.079 | 2.193 | +39.9% | +0.1709 |
| `2026-12-09_rf_w26_e21_w25e15_plat_sectorholdbonus0p35_sector` | E | 🔬 PLATEAU_PENDING | +8.95% | -4.53% | 1.976 | 2.192 | +37.6% | +0.1666 |
| `2026-12-09_rf_w26_e3_w25e13_cash1m` | E | 🔬 PLATEAU_PENDING | +9.96% | -4.74% | 2.098 | 2.169 | +45.3% | +0.1767 |
| `2026-12-09_rf_w26_a3_a7_crowd_linear_cost1p0x` | A | 🔬 PLATEAU_PENDING | +6.10% | -4.01% | 1.523 | 1.653 | +24.6% | +0.1779 |
| `2026-12-09_rf_w26_a4_a7_crowd_linear_cost2p0x` | A | 🔬 PLATEAU_PENDING | +5.70% | -4.07% | 1.401 | 1.543 | +23.3% | +0.1608 |
| `2026-12-09_rf_w26_a1_a7_em_energy_cost1p0x` | A | 🔬 PLATEAU_PENDING | +5.73% | -3.24% | 1.768 | 1.527 | +25.5% | +0.1521 |
| `2026-12-09_rf_w26_a2_a7_em_energy_cost2p0x` | A | 🔬 PLATEAU_PENDING | +5.32% | -3.31% | 1.609 | 1.420 | +24.1% | +0.1363 |
| `2026-12-09_rf_w26_c3_w25c9_cash1m` | C | 🔬 PLATEAU_PENDING | +13.17% | -6.57% | 2.006 | 1.739 | +62.3% | +0.2364 |
| `2026-12-09_rf_w26_c2_w25c9_cash100k` | C | 🔬 PLATEAU_PENDING | +13.26% | -6.54% | 2.027 | 1.725 | +62.4% | +0.2369 |
| `2026-12-09_rf_w26_c4_w25c9_st2018` | C | 🔬 PLATEAU_PENDING | +13.03% | -6.37% | 2.046 | 1.719 | +60.4% | +0.2178 |
| `2026-12-09_rf_w26_c6_w25c11_cash100k` | C | 🔬 PLATEAU_PENDING | +12.97% | -6.60% | 1.966 | 1.695 | +58.4% | +0.2276 |
| `2026-12-09_rf_w26_d1_d7_riskon_gate25_cost1p0x` | D | 🔬 PLATEAU_PENDING | +6.54% | -2.83% | 2.316 | 2.117 | +25.8% | +0.1300 |
| `2026-12-09_rf_w26_d2_d7_riskon_gate25_cost2p0x` | D | 🔬 PLATEAU_PENDING | +6.41% | -2.84% | 2.259 | 2.077 | +25.4% | +0.1257 |
| `2026-12-09_rf_w26_d3_d7_riskon_cdb_cost1p0x` | D | 🔬 PLATEAU_PENDING | +6.06% | -2.83% | 2.146 | 2.042 | +21.2% | +0.1130 |
| `2026-12-09_rf_w26_d5_d7_riskon_p3ortho_cost1p0x` | D | ⚖️ HOLD | +6.26% | -2.83% | 2.214 | 2.024 | +22.1% | +0.1293 |
> _已折叠其余 33 项压测/变体（本波总计失败/淘汰 0 项；如需单个明细请用 `rg <run_id> docs/research_factory/registry.csv`）。_

## 近两波待压测闭环候选（86 项）
- `2026-12-09_rf_w25_e7_w24e15_cash1m` (E): +9.07% / -4.31% / Shp 2.196 (`track_e_trileg_portfolio_v23.py`)
- `2026-12-09_rf_w26_e7_w25e15_cash1m` (E): +9.05% / -4.31% / Shp 2.196 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w26_e12_w25e22_cash1m` (E): +9.37% / -4.51% / Shp 2.193 (`track_e_trileg_portfolio_v23.py`)
- `2026-12-09_rf_w26_e21_w25e15_plat_sectorholdbonus0p35_sector` (E): +8.95% / -4.53% / Shp 2.192 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w25_e15_v24_e15_plus_a7_emsplit` (E): +8.94% / -4.38% / Shp 2.183 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w25_e22_e15_leg_inv_corr_tilt` (E): +9.23% / -4.60% / Shp 2.175 (`track_e_trileg_portfolio_v23.py`)
- `2026-12-09_rf_w26_e20_w25e15_plat_sectorholdbonus0p35_sector` (E): +8.80% / -4.41% / Shp 2.169 (`track_e_trileg_portfolio_v24.py`)
- `2026-12-09_rf_w26_e3_w25e13_cash1m` (E): +9.96% / -4.74% / Shp 2.169 (`track_e_trileg_portfolio_v23.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
