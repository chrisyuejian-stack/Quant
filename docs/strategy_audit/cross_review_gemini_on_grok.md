# Gemini × Grok 优势模型红队盲审交叉复核报告

- **复核人**：`Gemini-Mac`（2026-12-09）
- **被复核报告**：[`docs/strategy_audit/grok_redteam_audit_report.md`](./grok_redteam_audit_report.md)（Grok / Cursor，PR #92 @ `8ac0478`，基于单轮省流量档案 [`grok_compact_dossier.md`](./grok_compact_dossier.md)）
- **复核结论总览**：
  1. **Grok 提出的 3 项 P0 疑点全部经完整源码与回测引擎逐行核验，确认 0 未来函数、0 冷启动重复建仓，全部安全关闭**；
  2. **Grok 抓出的 1 项本地/云端滞后口径差（T-3 vs T-2）属实（偏保守、无泄露）**，降级为 P2 并列入下一代统一修复清单；
  3. **Grok 给出的核心战略裁决（“维持现役 `TriLeg ETF V1.1`，拒绝用 43 参 `w14_e8` 博 2024–25 局部收益”）与 3 项硬核 P1 警示（组合级单券上限、参数自由度控制、债熊+黄金同跌情景压测）完全采纳**，并正式固化写入 [`docs/research_factory/CHARTER.md`](../research_factory/CHARTER.md) 第 7 节。

---

## 一、对 Grok 5 项复核提问与 3 项 P0 的逐行源码终审

### Q1 / P0-1：引擎 `get_extras('premium_rate')` 是否已做 T-2 平移？策略 `iloc[-2]` 是否叠加成 T-3？
- **核验结论**：**✅ 零未来函数；Grok 精准抓出本地多退 1 天（T-3）的偏保守口径差（降级为 P2）**。
- **精确代码位置**：
  - 引擎侧：[`engine/jq_compat.py:619-636`](../../engine/jq_compat.py#L619-L636) 在 `avoid_future_data=True` 下，已自动把所有跨时区 QDII（`513*` 及深市美/海外 QDII）在 `index > qdii_ceiling`（即 `T-1`）的 `unit_net_value / acc_net_value / premium_rate` 全部掩码为 `np.nan`，返回序列仅含截至 `T-2` 的有效值。
  - 策略侧：[`trileg_etf_v1.1_jq_standalone.py:550-555`](../../track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py#L550-L555) 与 [`track_d_core_next_v16.py:169-174`](../../track2_research/factory/track_d_core_next_v16.py#L169-L174) 在 `df[c].dropna()` 后对 `is_tz` 再取 `ser.iloc[-2]`——在本地引擎下因 `T-1` 已被置 `NaN`，`ser` 仅剩 `[T-3, T-2]`，导致实际取到 **`T-3`**；而在聚宽云端回测中 `premium_rate` 走兜底路径 `unit_net_value(end_date=previous_date - 2天)` 取到 **`T-2`（遇周末顺延至 T-3~T-5）**。
- **影响与修复**：方向严格偏保守，**不存在任何未来函数泄露**；下一代升级（Gen-2）统一为显式 `end_date=T-2 交易日` 后取 `iloc[-1]`，消除本地与云端 1 天滞后差，并在溢价获取失败时打 warning 日志取代静默 `pass`。

### Q2 / P0-2：crowding / absorption / `series_map` 末行对应哪一天？下单在开盘还是收盘？
- **核验结论**：**✅ 100% 零未来函数**。
- **精确代码位置**：
  - Track C 的 `closes_map` 与 `money_map` 均来自 [`track_c_sector_etf_v15.py:411`](../../track2_research/factory/track_c_sector_etf_v15.py#L411) `attribute_history(c, need_bars, '1d', ['close', 'money'], skip_paused=True, df=True)`；
  - `w16_d9` 的 `series_map` 来自 [`track_d_core_next_v16.py:418,437`](../../track2_research/factory/track_d_core_next_v16.py#L418-L437) `attribute_history(c, fetch_bars, '1d', ['close'], skip_paused=True, df=True)`；
  - 引擎侧 [`engine/jq_compat.py:643-650`](../../engine/jq_compat.py#L643-L650) `_safe_date()` 与 `attribute_history` 严格以 `context.previous_date`（**T-1 收盘**）为天花板，末行绝不包含当日 `T` 数据；
  - 下单时点全部通过 `run_monthly / run_weekly(..., time='open')` 在当日开盘撮合（回测 `price_mode='open'`），且全部策略已通过 `factory_audit.py audit-code` 动态前缀截断不变性测试（误差 `< 1e-6`）。

### Q3 / P0-3：`TriLeg V1.1` 冷启动 `_core_inited` / `_sector_inited` 在哪里置位？
- **核验结论**：**✅ 已正确置位，不会每日重复建仓**（仅因压缩档案未摘录中间函数而未能看见）。
- **精确代码位置**：
  - [`trileg_etf_v1.1_jq_standalone.py:927`](../../track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py#L927)：`_compute_core_targets` 结尾置 `g._core_inited = True`；
  - [`trileg_etf_v1.1_jq_standalone.py:1251`](../../track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py#L1251)：`_compute_sector_targets` 结尾置 `g._sector_inited = True`；
  - [`trileg_etf_v1.1_jq_standalone.py:1364-1368`](../../track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py#L1364-L1368)：`on_daily_first_init` 在首日调用 `on_monthly` 建仓并置位后，后续交易日直接 O(1) `return`。

### Q4 / P1-4：回测引擎对不足 100 股的委托如何处理？
- **核验结论**：**✅ 严格 100 股向下取整，绝不允许零股，研究版与实盘版横比有效**。
- **精确代码位置**：
  - [`engine/jq_compat.py:1051`](../../engine/jq_compat.py#L1051)：`target_shares = int(target_val / cd.last_price / 100) * 100`；若 `target_shares == cur_amt` 则不下单。
  - `TriLeg V1.1` 在 [`trileg_etf_v1.1_jq_standalone.py:1321,1335`](../../track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py#L1321-L1335) 增加显式 `px * 100` 预检，唯一目的是在聚宽云端消除百元国债 ETF 不足 1 手时的红色 `ERROR` 噪音日志；且此前已在 Mac mini 验证 `v1.1` 与研究版 `w11_e4` 10 年收益/回撤/成交逐比特一致（并在聚宽云端 2023–2026 达成 `0.999261` 日频相关性）。

### Q5 / P1-8：`w16_d9` 的 6 个象限开关是否事后挑选？
- **核验结论**：**⚠️ 诚实定性为“部分经迭代筛选、需固化纪律防范”**。
  - `include_commodity_quad=True`、`include_credit_quad=True` 为 Wave 8–9 就已确立并长期固定的底座；
  - 其余 4 个开关（`global_polar` / `cb` / `reit` / `em_energy`）系 Wave 15–16 新增用于单变量消融实验（其中 `w16_d8` 开启 `global_polar+cb` 在 2020-03 回撤 `-9.40%` 被淘汰；`reit`/`em_energy` 在 Wave 16 时 Phase 3 数据尚未导入），`w16_d9` 将这 4 个置 `False` 属于纯净单变量对照。
  - **采纳 Grok 警示**：后续任何新资产池或象限开关必须先写经济先验并在未见结果前锁定，严禁事后按历史回测挑选“赢家开关组合”。

---

## 二、其余 P1 / P2 逐条处置表

| Grok 编号 | 问题描述 | 交叉复核定性 | 处置动作 |
|---|---|---|---|
| **P1-5** | 三腿合并 `combined[c] += leg_w * wt` 无全局单券上限，黄金/国债可能三腿叠加超标 | **✅ 真隐患（完全采纳）** | 写入 `CHARTER.md` 第 7 节：Wave 18+ 及 Gen-2 实盘候选**必须加入组合级单券硬上限**（如非货币/短债单一 ETF `<= 0.28~0.30`） |
| **P1-6** | `sells.sort` 把 `SHIELD_CANDIDATES` 排在最前面先卖 | **ℹ️ 设计意图正常（需补清晰注释）** | `sells` 中仅含本次已计算好**需要减仓/清仓**的标的；将 T+0 护盾短债排在待卖队列最前，是为了先释放即时可用现金再执行买单（并非误卖保留护盾）。下一版补清注释避免歧义 |
| **P1-7** | `w16_d9`（2015 起、单腿）与 `V1.1`（2017 起、三腿）窗口和暴露不对等，MaxDD 不能直比 | **✅ 完全正确（采纳）** | 禁止跨窗口/单腿 vs 组合直接吹嘘回撤纪录；`w16_d9` 的实盘价值一律以其并入 Track E 2017–2025 同口径三腿实测（`w17_e8..e14`）为准 |
| **P1-9** | 溢价获取失败 `except Exception: pass` 静默放行，且 `w16_d9` 境内无兜底 | **✅ 真改进点（采纳）** | 下一代统一改为：境内+跨时区双路径兜底、统一 T-2 口径、异常记录 `log.warn`（不静默吞掉） |
| **P2-10~13** | 自然日回退 / `skip_paused` / `102 vs 105` 缓冲不统一 / 双周相位重启错位 | **✅ 合理工程建议** | 下一代实盘版本统一整手缓冲常量，并用日历 ISO 周号 `dt.isocalendar()[1] % 2` 替代内存计数器 `_week_tick`，彻底消除进程重启双周相位漂移 |

---

## 三、采纳 Grok 核心战略裁决（固化为实盘换代铁律）

1. **维持现役 `TriLeg ETF V1.1 (w11_e4)` 模拟盘不动，不升级至 43 参 `w14_e8` 或 49 参 `w16_e10`**。
   - 补充 Grok 盲审时未见的独立实证：`TriLeg V1.1` 此前已通过 **2026 首次盲测箱**（`+4.43%` 连续 / `+3.57%` 新开，0 报错）及 **聚宽云端 2023–2026 逐日对账**（相关性 `0.999261`，云端 `+39.38% / -4.09% DD`），进一步印证 Grok “`V1.1` 更简洁、更抗过拟合”的独立判断。
2. **Gen-2 升级必须跨越的三道新红线（已同步写入 [`CHARTER.md`](../research_factory/CHARTER.md) 第 7 节）**：
   - **奥卡姆剃刀约束（反参数膨胀）**：不得靠从 24 参堆到 40+ 参去换取集中在 `2024–2025` 的局部超额；新候选必须在 **参数不膨胀（或净精简）** 的前提下，在探索期（`<= 2022`）与验证期（`2023–2025`）**双段同步改善**风险收益比；
   - **组合级集中度硬上限**：三腿合并后增设单只非现金 ETF 权重硬帽，防止多腿共振押注单一黄金/长债；
   - **逆风宏观压力测试必检**：所有拟晋级 Gen-2 候选必须显式检验 **2016Q4–2017 债熊、2022 股债滞胀双杀及合成“债熊 + 黄金回调 -20%”情景**，避免依赖 `2017–2025` 债牛+黄金牛三重顺风。
