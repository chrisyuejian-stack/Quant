# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**358** 项 | 最新已收割波次：**w16** | 分布：A:78 / B:48 / C:77 / D:66 / E:89
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w16）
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
| C | `2026-12-09_rf_w16_c1_w15c8_crowdingpctthres85p0` | 🔬 PLATEAU_PENDING | +12.65% | -10.20% | 1.241 | 1.502 | +61.7% | +79.8% | 0.604 | +0.1158 |
| C | `2026-12-09_rf_w15_c8_sector_base19_turnover_taper` | 🔬 PLATEAU_PENDING | +12.64% | -9.42% | 1.342 | 1.499 | +62.7% | +78.5% | 0.606 | +0.1138 |
| C | `2026-12-09_rf_w16_c2_w15c8_cost2p0x` | 🔬 PLATEAU_PENDING | +12.64% | -9.42% | 1.342 | 1.499 | +62.7% | +78.5% | 0.606 | +0.1138 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-09_rf_w16_d9_core_or_ar_soft_guard` | 🔬 PLATEAU_PENDING | +7.78% | -2.87% | 2.707 | 2.242 | +70.9% | +33.0% | 0.694 | +0.1481 |

## 最新已收割波次 `w16` 摘要（45 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w16_d8_core_global_polar_cb_quads` | D | ❌ KILLED | +5.36% | -9.40% | 0.571 | 1.410 | +18.6% | +0.0399 |
| `2026-12-09_rf_w16_e10_trileg_w14e8_sector_crowding` | E | 🔬 PLATEAU_PENDING | +9.96% | -4.58% | 2.173 | 2.120 | +51.0% | — |
| `2026-12-09_rf_w16_e8_w15e13_cost2p0x` | E | 🔬 PLATEAU_PENDING | +10.01% | -4.56% | 2.196 | 2.101 | +52.3% | +0.1609 |
| `2026-12-09_rf_w16_e12_trileg_w15_d4_a3_c8_comm11` | E | 🔬 PLATEAU_PENDING | +9.63% | -4.73% | 2.033 | 2.096 | +48.2% | +0.1566 |
| `2026-12-09_rf_w16_e9_w15e13_cash100k` | E | 🔬 PLATEAU_PENDING | +9.64% | -4.49% | 2.144 | 2.052 | +50.7% | +0.1516 |
| `2026-12-09_rf_w16_a7_w15a10_st2018` | A | 🔬 PLATEAU_PENDING | +6.32% | -4.78% | 1.322 | 1.508 | +29.7% | +0.1224 |
| `2026-12-09_rf_w16_a6_w15a10_cash1m` | A | 🔬 PLATEAU_PENDING | +6.13% | -4.75% | 1.289 | 1.481 | +29.9% | +0.1515 |
| `2026-12-09_rf_w16_a1_w15a10_targetvolann0p085` | A | 🔬 PLATEAU_PENDING | +6.05% | -4.78% | 1.264 | 1.465 | +29.6% | +0.1488 |
| `2026-12-09_rf_w16_a3_w15a10_cost2p0x` | A | 🔬 PLATEAU_PENDING | +6.03% | -4.78% | 1.261 | 1.462 | +29.6% | +0.1484 |
| `2026-12-09_rf_w16_c1_w15c8_crowdingpctthres85p0` | C | 🔬 PLATEAU_PENDING | +12.65% | -10.20% | 1.241 | 1.502 | +79.8% | +0.1158 |
| `2026-12-09_rf_w16_c2_w15c8_cost2p0x` | C | 🔬 PLATEAU_PENDING | +12.64% | -9.42% | 1.342 | 1.499 | +78.5% | +0.1138 |
| `2026-12-09_rf_w16_c3_w15c8_cost3p0x` | C | 🔬 PLATEAU_PENDING | +12.64% | -9.42% | 1.342 | 1.499 | +78.5% | +0.1138 |
| `2026-12-09_rf_w16_c10_sector_ortho_hk_denoised` | C | 🔬 PLATEAU_PENDING | +12.65% | -10.58% | 1.195 | 1.499 | +80.0% | +0.1171 |
| `2026-12-09_rf_w16_d9_core_or_ar_soft_guard` | D | 🔬 PLATEAU_PENDING | +7.78% | -2.87% | 2.707 | 2.242 | +33.0% | +0.1481 |
| `2026-12-09_rf_w16_d7_w15d4_st2018` | D | 🔬 PLATEAU_PENDING | +8.03% | -4.43% | 1.813 | 2.058 | +34.3% | +0.1157 |
| `2026-12-09_rf_w16_d6_w15d4_cash1m` | D | 🔬 PLATEAU_PENDING | +7.91% | -4.51% | 1.755 | 2.013 | +34.7% | +0.1229 |
| `2026-12-09_rf_w16_d3_w15d4_cost2p0x` | D | 🔬 PLATEAU_PENDING | +7.81% | -4.44% | 1.759 | 2.011 | +34.3% | +0.1224 |
| `2026-12-09_rf_w16_e13_trileg_inv_corr_or_ar_guard` | E | 🔬 PLATEAU_PENDING | +9.93% | -4.68% | 2.122 | 2.034 | +52.9% | +0.1504 |
| `2026-12-09_rf_w16_e6_w15e12_cash1m` | E | 🔬 PLATEAU_PENDING | +9.35% | -4.40% | 2.126 | 2.029 | +48.8% | +0.1438 |
| `2026-12-09_rf_w16_e2_w15e12_wcore0p4` | E | 🔬 PLATEAU_PENDING | +9.15% | -4.30% | 2.127 | 2.026 | +47.5% | +0.1395 |
> 其余 25 项均为 `🔬 PLATEAU_PENDING`，精准检索：`rg "w16_" docs/research_factory/registry.csv`

## 近两波待压测闭环候选（90 项）
- `2026-12-09_rf_w16_d9_core_or_ar_soft_guard` (D): +7.78% / -2.87% / Shp 2.242 (`track_d_core_next_v16.py`)
- `2026-12-09_rf_w15_e3_w14e8_wcore0p4_wsector0p2` (E): +9.84% / -4.40% / Shp 2.137 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_e8_w14e8_cash1m` (E): +10.29% / -4.58% / Shp 2.134 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_d9_w14d3_st2018` (D): +8.44% / -4.54% / Shp 2.126 (`track_d_core_next_v14.py`)
- `2026-12-09_rf_w15_e4_w14e8_wcore0p4_wsector0p28` (E): +10.13% / -4.59% / Shp 2.123 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w16_e10_trileg_w14e8_sector_crowding` (E): +9.96% / -4.58% / Shp 2.120 (`track_e_trileg_portfolio_v15.py`)
- `2026-12-09_rf_w15_e1_w14e8_wcore0p3_wsector0p2` (E): +10.03% / -4.45% / Shp 2.115 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_e12_trileg_w14_champions_35_40_25` (E): +9.64% / -4.11% / Shp 2.103 (`track_e_trileg_portfolio_v14.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
