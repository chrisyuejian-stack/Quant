# 实验 001：V2.20 单变量 A/B 摸底矩阵（Round 1）

- **日期**：2026-12-08
- **作者**：Gemini-Mac
- **对照版本**：`track1_live/strategy/adaptive_satellite_v2.20.py` 全默认参数（`2026-12-08_ab_t1_0_v220_ctrl`，逻辑 100% 等同 `adaptive_satellite_v2.19.py`）
- **引擎与数据**：Mac mini 本地回测引擎（`factor_overlay="full"`，`price_mode="open"`），区间 `2023-01-03 ~ 2026-08-14`，分段对比下跌段（2023-01~2024-09）、上涨段（2024-09~2026-08）与 2026 YTD。

## 单变量假设清单

| 编号 | Job ID | 改动变量 | 核心假设 | 风险/预期观察 |
|---|---|---|---|---|
| T1-0 | `2026-12-08_ab_t1_0_v220_ctrl` | 无（全默认） | 验证与 V2.19 校准结果 `+86.11% / -18.36%` 零差异 | 对照基线 |
| T1-A | `2026-12-08_ab_t1_a_confirm_fix` | `fix_defend_confirm_stuck: true` | 修复连续 N 期 `raw < confirmed` 却因档位交替导致的卡档（如 2026-06~07 6 期卡档） | 观察下跌段/2026-07 回撤压缩 vs 震荡市误减仓损耗 |
| T1-B | `2026-12-08_ab_t1_b_growth_guard` | `growth_min_score: 0.02, growth_single_max_share: 0.5` | 过滤噪声正动量并禁止单候选 100% 满仓单押（余量转红利缓冲） | 观察消除噪声单押对夏普/卡玛的净影响 |
| T1-C | `2026-12-08_ab_t1_c_breaker_cd10` | `growth_breaker_cooldown_days: 10` | 熔断清仓后锁定 10 交易日禁止买回，消除 2026-07 半导体/芯片 7 连熔断锯齿 | 观察 2026 回撤改善 vs 牛市假熔断踏空代价 |
| T1-D | `2026-12-08_ab_t1_d_pure_etf` | `disable_active_stocks: true` | 10 万资金下取消 1~3 只主动小盘股噪声，全转 `512100.XSHG` 1000ETF | 检验纯 ETF 化对夏普、换手与回撤的真实净值差 |
| T1-E | `2026-12-08_ab_t1_e_no_conbond` | `conbond_fixed_weight: 0.0` | 移除与小盘同跌的固定 15% 转债仓位 | 检验转债在全样本及熊市段究竟是正贡献还是拖累 |
