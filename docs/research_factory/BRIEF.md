# Quant Research Factory — 极简启动简报（BRIEF）

> 由 `tools/factory_audit.py harvest` 自动生成（严控 < 8 KB，Automation 开局只读本文件 + `STATE.md`，**禁止全量读取** 140+ KB `registry.csv` 或 70+ KB `LEADERBOARD.md`）。
> 累计已收割：**313** 项 | 最新已收割波次：**w15** | 分布：A:68 / B:48 / C:66 / D:56 / E:75
> **饱和熔断仪**：🟢 活跃推进中（连续无突破干波：0/3 | 最近突破：w15）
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
| C | `2026-12-09_rf_w15_c8_sector_base19_turnover_taper` | 🔬 PLATEAU_PENDING | +12.64% | -9.42% | 1.342 | 1.499 | +62.7% | +78.5% | 0.606 | +0.1138 |
| C | `2026-12-09_rf_w13_c3_sector_vol_spike_crisis_shield` | 🔬 PLATEAU_PENDING | +13.13% | -10.08% | 1.304 | 1.476 | +62.7% | +85.7% | 0.610 | +0.1079 |
| C | `2026-12-08_rf_w12_c4_sector_downside_semicov_hrp` | 🔬 PLATEAU_PENDING | +13.13% | -10.15% | 1.293 | 1.472 | +62.8% | +85.5% | 0.611 | +0.1061 |
| D | `2026-12-08_rf_w10_d2_w09d3_credit_quad_plat_hi_cost2x` | 🔬 PLATEAU_PENDING | +4.54% | -2.20% | 2.068 | 2.444 | +39.3% | +16.8% | 0.539 | +0.1177 |
| D | `2026-12-08_rf_w09_d3_core_credit_511220_quad` | 🔬 PLATEAU_PENDING | +5.01% | -2.57% | 1.949 | 2.345 | +41.8% | +20.6% | 0.653 | +0.1169 |
| D | `2026-12-08_rf_w10_d1_w09d3_credit_quad_plat_lo_cost2x` | 🔬 PLATEAU_PENDING | +5.42% | -2.76% | 1.961 | 2.190 | +43.7% | +24.1% | 0.714 | +0.1159 |

## 最新已收割波次 `w15` 摘要（47 项）
| Run ID | 赛道 | 结论 | 年化 | MaxDD | Calmar | Sharpe | 验证(`23~25`) | ΔSharpe |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-09_rf_w15_e3_w14e8_wcore0p4_wsector0p2` | E | 🔬 PLATEAU_PENDING | +9.84% | -4.40% | 2.239 | 2.137 | +49.8% | +0.1638 |
| `2026-12-09_rf_w15_e8_w14e8_cash1m` | E | 🔬 PLATEAU_PENDING | +10.29% | -4.58% | 2.246 | 2.134 | +52.9% | +0.1681 |
| `2026-12-09_rf_w15_e4_w14e8_wcore0p4_wsector0p28` | E | 🔬 PLATEAU_PENDING | +10.13% | -4.59% | 2.207 | 2.123 | +52.5% | +0.1634 |
| `2026-12-09_rf_w15_e1_w14e8_wcore0p3_wsector0p2` | E | 🔬 PLATEAU_PENDING | +10.03% | -4.45% | 2.254 | 2.115 | +51.6% | +0.1667 |
| `2026-12-09_rf_w15_a5_w14a2_st2018` | A | 🔬 PLATEAU_PENDING | +8.76% | -5.70% | 1.536 | 1.672 | +42.5% | +0.1543 |
| `2026-12-09_rf_w15_a10_cta_crowding_absorption_guard` | A | 🔬 PLATEAU_PENDING | +7.06% | -4.26% | 1.655 | 1.666 | +34.3% | +0.1846 |
| `2026-12-09_rf_w15_a4_w14a2_cash1m` | A | 🔬 PLATEAU_PENDING | +8.54% | -5.73% | 1.492 | 1.664 | +42.9% | +0.1845 |
| `2026-12-09_rf_w15_a3_w14a2_cash100k` | A | 🔬 PLATEAU_PENDING | +8.36% | -5.67% | 1.476 | 1.632 | +42.9% | +0.1819 |
| `2026-12-09_rf_w15_c8_sector_base19_turnover_taper` | C | 🔬 PLATEAU_PENDING | +12.64% | -9.42% | 1.342 | 1.499 | +78.5% | +0.1138 |
| `2026-12-09_rf_w15_c4_w14c3_cash1m` | C | 🔬 PLATEAU_PENDING | +12.89% | -9.40% | 1.371 | 1.467 | +82.4% | +0.1062 |
| `2026-12-09_rf_w15_c3_w14c3_cash100k` | C | 🔬 PLATEAU_PENDING | +12.66% | -9.70% | 1.305 | 1.441 | +82.4% | +0.0976 |
| `2026-12-09_rf_w15_c10_sector_phase3_absorption_guard` | C | 🔬 PLATEAU_PENDING | +11.65% | -8.03% | 1.451 | 1.406 | +62.7% | +0.0802 |
| `2026-12-09_rf_w15_d9_w14d3_st2018` | D | 🔬 PLATEAU_PENDING | +8.44% | -4.54% | 1.858 | 2.126 | +38.6% | +0.1273 |
| `2026-12-09_rf_w15_d4_w14d3_covwindow86_cvartiltalpha0p45` | D | 🔬 PLATEAU_PENDING | +7.75% | -4.43% | 1.748 | 2.000 | +33.9% | +0.1219 |
| `2026-12-09_rf_w15_d8_w14d3_cash1m` | D | 🔬 PLATEAU_PENDING | +7.92% | -4.56% | 1.736 | 1.974 | +38.3% | +0.1331 |
| `2026-12-09_rf_w15_d3_w14d3_covwindow86_cvartiltalpha0p25` | D | 🔬 PLATEAU_PENDING | +7.64% | -4.53% | 1.687 | 1.956 | +32.1% | +0.1161 |
| `2026-12-09_rf_w15_e12_trileg_w14_champions_35_40_25` | E | 🔬 PLATEAU_PENDING | +9.64% | -4.11% | 2.343 | 2.103 | +50.5% | +0.1533 |
| `2026-12-09_rf_w15_e13_trileg_cross_leg_ar_guard` | E | 🔬 PLATEAU_PENDING | +10.01% | -4.56% | 2.195 | 2.099 | +52.0% | +0.1609 |
| `2026-12-09_rf_w15_e2_w14e8_wcore0p3_wsector0p28` | E | 🔬 PLATEAU_PENDING | +10.32% | -4.67% | 2.207 | 2.092 | +54.2% | +0.1646 |
| `2026-12-09_rf_w15_e11_w14e7_cash100k` | E | 🔬 PLATEAU_PENDING | +9.60% | -4.32% | 2.221 | 2.083 | +49.5% | +0.1599 |
> 其余 27 项均为 `🔬 PLATEAU_PENDING`，精准检索：`rg "w15_" docs/research_factory/registry.csv`

## 近两波待压测闭环候选（65 项）
- `2026-12-09_rf_w15_e3_w14e8_wcore0p4_wsector0p2` (E): +9.84% / -4.40% / Shp 2.137 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_e8_w14e8_cash1m` (E): +10.29% / -4.58% / Shp 2.134 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_d9_w14d3_st2018` (D): +8.44% / -4.54% / Shp 2.126 (`track_d_core_next_v14.py`)
- `2026-12-09_rf_w15_e4_w14e8_wcore0p4_wsector0p28` (E): +10.13% / -4.59% / Shp 2.123 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w14_e7_trileg_d131_a123_c124_35_45_20` (E): +9.92% / -4.40% / Shp 2.118 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w14_e8_trileg_d131_a123_c124_35_40_25` (E): +10.14% / -4.56% / Shp 2.118 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_e1_w14e8_wcore0p3_wsector0p2` (E): +10.03% / -4.45% / Shp 2.115 (`track_e_trileg_portfolio_v13.py`)
- `2026-12-09_rf_w15_e12_trileg_w14_champions_35_40_25` (E): +9.64% / -4.11% / Shp 2.103 (`track_e_trileg_portfolio_v14.py`)

## 省 Token 快捷指令
- 1 秒门卫检查：`python3 tools/factory_audit.py ready`
- 收割并刷新简报：`python3 tools/factory_audit.py harvest`
- 一键生成压测矩阵：`python3 tools/factory_audit.py gen-stress --wave wXX --track e --start-idx 1 --strategy ... --costs 1,2,3 --cashes 100000,250000,1000000`
- 衰减与拥挤度体检：`python3 tools/factory_audit.py health <run_id_1> [run_id_2 ...]`
- 休眠/重启工厂：`python3 tools/factory_audit.py pause|resume --reason "..."`
