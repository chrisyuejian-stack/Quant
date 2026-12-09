# 任务书：优势模型独立红队盲审（Grok / Cursor）

- **发起方**：User / Gemini-Mac（2026-12-09）
- **审阅人**：**Grok（Cursor）**
- **核心目标**：以**零先验、红队对抗（Red-Team）**视角，对仓库当前表现最优的 5 个主力/冠军策略模型及其共用拥挤度模块，进行**逻辑严密性、未来函数/信息泄露、策略真实有效性（抗过拟合与实盘可落地性）**三大维度的独立盲测审计。

---

## 1. 严格盲审铁律（防止确认偏误 / 互相锚定）

1. **先代码、后文档（严禁被历史战报带节奏）**：
   - 在完成独立代码审阅和定量核验之前，**禁止先阅读** `docs/research_factory/reports/*.md`、`docs/research_factory/BRIEF.md`、`STATE.md` 中的赞美性结论与归因叙述。
   - 请直接假设：**“这些策略看起来过分漂亮的年化、低回撤和高夏普，极可能藏着未来函数、幸存者偏差、静默 Bug 或多重检验过拟合——我的任务是把它们全部揪出来。”**
2. **分支与只读边界**：
   - 请从最新 `origin/main` 切出独立分支 `grok/champion-blind-audit`；
   - 本轮**不要修改**任何策略源码、`engine/` 或 `jobs/`；可以运行只读 Python 审计脚本、`pytest` 或 `git show origin/runner-results:...` 核验真实回测摘要；
   - 将完整审计报告**仅写入** `docs/strategy_audit/review_grok_champions.md`，提交推送并提 PR 到 `main`。

---

## 2. 审计对象清单（共 8 个核心文件 + 对应 `spec.json`）

| 优先级 | 模型代号 / 定位 | 策略源码 | 对应配置 (`spec.json`) |
|---|---|---|---|
| **★ P0 实盘现役** | **TriLeg ETF V1.1**（已上线聚宽模拟盘，对应 `w11_e4`） | [`track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py`](../../track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.1_jq_standalone.py)（1,368 行） | [`jobs/2026-12-08_rf_w11_e4_trileg_d3_a104_c104_35_45_20/spec.json`](../../jobs/2026-12-08_rf_w11_e4_trileg_d3_a104_c104_35_45_20/spec.json) |
| **★ P0 候选总冠** | **Track E `w14_e8`**（三腿耦合主力候选） | [`track2_research/factory/track_e_trileg_portfolio_v13.py`](../../track2_research/factory/track_e_trileg_portfolio_v13.py)（1,099 行） | [`jobs/2026-12-09_rf_w14_e8_trileg_d131_a123_c124_35_40_25/spec.json`](../../jobs/2026-12-09_rf_w14_e8_trileg_d131_a123_c124_35_40_25/spec.json) |
| **★ P0 最新三腿** | **Track E `w16_e10`**（接入行业拥挤度与跨腿风控） | [`track2_research/factory/track_e_trileg_portfolio_v15.py`](../../track2_research/factory/track_e_trileg_portfolio_v15.py)（1,643 行） | [`jobs/2026-12-09_rf_w16_e10_trileg_w14e8_sector_crowding/spec.json`](../../jobs/2026-12-09_rf_w16_e10_trileg_w14e8_sector_crowding/spec.json) |
| **★ P0 单腿新纪录** | **Track D `w16_d9`**（11 年 MaxDD `-2.87%` / Calmar `2.707`，重点怀疑对象！） | [`track2_research/factory/track_d_core_next_v16.py`](../../track2_research/factory/track_d_core_next_v16.py)（602 行） | [`jobs/2026-12-09_rf_w16_d9_core_or_ar_soft_guard/spec.json`](../../jobs/2026-12-09_rf_w16_d9_core_or_ar_soft_guard/spec.json) |
| **P1 进攻腿冠军** | **Track C `w16_c1` / `w15_c8`**（行业轮动 + 成交额拥挤度） | [`track2_research/factory/track_c_sector_etf_v15.py`](../../track2_research/factory/track_c_sector_etf_v15.py)（609 行） | [`jobs/2026-12-09_rf_w16_c1_w15c8_crowdingpctthres85p0/spec.json`](../../jobs/2026-12-09_rf_w16_c1_w15c8_crowdingpctthres85p0/spec.json) |
| **P1 趋势腿冠军** | **Track A `w08_a1` & `w16_a9`**（多资产 TSMOM / CTA） | [`track2_research/factory/track_a_tsmom_cta_v8.py`](../../track2_research/factory/track_a_tsmom_cta_v8.py)（463 行）& [`track_a_tsmom_cta_v16.py`](../../track2_research/factory/track_a_tsmom_cta_v16.py)（796 行） | [`jobs/2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x/spec.json`](../../jobs/2026-12-08_rf_w08_a1_credit_expand_plat_lo_cost2x/spec.json) |
| **共用底层模块** | **因果拥挤度与吸收率监控器** | [`engine/crowding_monitor.py`](../../engine/crowding_monitor.py)（328 行） | 同步核查调用链与 [`engine/jq_compat.py`](../../engine/jq_compat.py) 的时点边界 |

> 可选只读核验：可从 `origin/runner-results:runs/<run_id>/summary.json` 提取对应策略的逐年收益、交易次数、费用与回撤明细，以及 `docs/research_factory/registry.csv` 验证多重检验背景（累计已跑 358 项）。

---

## 3. 三大必审维度与重点排查清单

### 维度一：未来函数、信息泄露与前瞻偏差（Look-Ahead / Selection Bias）
1. **行情与净值时点对齐**：
   - 逐行检查所有 `get_price`、`history`、`attribute_history`、`get_extras`、`get_current_data` 调用：在盘中 `09:30` / `10:00` / `10:30` 调仓时，是否严格只使用截至 `previous_date`（T-1 收盘）的数据？有无任何地方意外读入当日 `close`、`high`、`low`、`volume`、`money` 或盘后才公布的净值？
   - **跨时区 QDII（美股/德股/日经/法股/印度）**：溢价率、净值与隔夜收盘价是否严格执行 T-2 遮蔽？是否存在利用美股隔夜走势提前交易的隐蔽时差套利或未来信息？
   - **动态前复权（`fq='pre'`）**：分红/拆分当日计算收益率、波动率、均线、协方差矩阵与相关性时，是否出现前后口径不一致或泄露未来复权因子？
2. **`crowding_monitor.py` 与 `w16_d9` 吸收率（AR）因果性**：
   - 重点审计 `w16_d9`（`-2.87% MaxDD / Calmar 2.707`）的 `downside_or_ar_soft` 逻辑：滚动 60 日特征值吸收率 `AR`、252 日 `AR Z-Score`、滚动成交额分位 `turnover_taper` 是否存在 `center=True`、包含当日 `T` 成交额/收益率、或全样本标准化？
   - 检查 `w16_d9` 为何比同系 `w15_d4`（`-4.43% DD`）直接把最大回撤砍掉 1.56 个百分点：是真实的风控机制生效，还是某种意外触发了“长期空仓/高比例现金/债券锁死”或数据边界巧合？
3. **资产池幸存者偏差 & 事后挑选偏差（Survivorship / Hindsight Bias）**：
   - 审视各腿硬编码的 ETF 池（如 `518880` 黄金、`513100` 纳指、`511090` 30年国债、`511220` 城投债、`515080` 中证红利、`base19` 行业 ETF、`comm11_credit` 商品/债池）：
     - 有多少标的是“事后看过去 10 年涨得最好才被放进池子”的（例如 2023 年才上市的 30 年国债 `511090`、2019 年后才上市的红利/科创/纳指科技）？
     - 在早期年份（2015~2019）大量 ETF 尚未上市时，策略实际可交易标的数是多少？是否退化成了“单押黄金 + 纳指 + 10Y 国债”？

### 维度二：代码逻辑缺陷、静默失效与实盘执行隐患（Logic & Execution Bugs）
1. **参数静默失效 / 死代码 / 命名错配**：
   - 核对每个 `spec.json` 传入的 `params` 键名与策略源码中 `PARAMS` / `g.` 读取的键名是否 **100% 逐字匹配**！是否存在拼写差异、被默认值覆盖、分支被 `if/elif` 顺序短路、导致某项风控或成本压测其实从未生效的情况？
   - 对比 `trileg_etf_v1.1_jq_standalone.py`（聚宽实盘版）与 `track_e_trileg_portfolio_v10.py`（对应 `w11_e4`），核查是否存在移植遗漏、状态机差异或实盘运行陷阱。
2. **数学与权重边界**：
   - HRP / Ledoit-Wolf / EWMA 协方差矩阵在标的数量动态变化（早期上市标的少、停牌、全为 NaN 或常数列）时，是否可能出现奇异矩阵、负权重、权重和 `!= 1.0`、或除零？
   - 跨腿合并（`35% Core + 40% TSMOM + 25% Sector`）时，同一只 ETF（如 `518880` 黄金、`511260` 国债、`511010`/`511880` 货币短债）若同时被三条腿选中或互斥买卖，权重汇总、先卖后买顺序、再平衡阈值（`rebal_band`）是否存在逻辑冲突或来回摩擦？
3. **实盘可交易性 & 聚宽云端陷阱**：
   - `trileg_etf_v1.1_jq_standalone.py` 的 **100 股整手下单预检**（百元国债 ETF 一手 ≈ ¥10,000~¥14,000，在 10 万/25 万账户下 3% 目标权重根本买不了 1 手）、**年中任意交易日冷启动 `on_daily_first_init`**、**涨跌停/停牌无法卖出时的资金占用**、**T+1 股票 ETF vs T+0 债券/黄金/跨境 ETF 资金交收** 是否全链路严丝合缝？

### 维度三：策略真实有效性、过拟合风险与宏观政体脆弱性（Economic Validity）
1. **多重检验与自由度审计（Overfitting / Multiple Testing）**：
   - 评估 `w11_e4`、`w14_e8`、`w16_e10`、`w16_d9`、`w16_c1` 各自的**真实自由参数个数**：
     - 特别对比 `w11_e4`（相对简洁） vs `w14_e8`（`spec.json` 高达 **40+ 个超参数**！），从统计显著性与 Deflated Sharpe Ratio（DSR）角度给出冷酷评估：从 `w11_e4`（`+8.93% / -4.15% / Shp 2.178`）进化到 `w14_e8`（`+10.14% / -4.56% / Shp 2.118`），这多出来的 `+1.21%` 年化是**真实结构改进**，还是在 358 次迭代中对 `2017~2025` 噪声的**过拟合透支**？
2. **宏观顺风依赖与压力场景证伪（Regime Fragility）**：
   - `2017~2025` 恰好叠加了 **中国债券超级长牛 + 黄金史诗级大牛 + 美股科技长牛** 三重宏观顺风。
   - 请结合策略实际持仓机制拆解：如果未来 2~3 年出现 **① 利率上行债熊（类似 2016Q4~2017 或海外 2022 股债双杀）**、**② 黄金高位阴跌 -20% + 美股震荡**、**③ A 股剧烈风格电风扇（无持续趋势）**，当前这些优势模型里哪一个会最先崩盘、哪一个最抗打？
3. **三腿真实独立性评估**：
   - 从底层资产池重叠度（三条腿都含国债/黄金/红利/纳指）审视：`TriLeg` 究竟是“真三腿正交分散”，还是“换了三套公式买同一批避险资产（隐性杠杆/相关性幻觉）”？

---

## 4. 报告输出格式要求

请将独立审计报告写入 **`docs/strategy_audit/review_grok_champions.md`**，结构必须包含：

1. **执行摘要与总体评级（红/黄/绿灯）**：对 5 个核心模型逐一给出 **「可信任实盘 / 需修复后观察 / 疑似过拟合或存在致命缺陷」** 明确结论，并给出你独立排序的“最敢拿真金白银跑的 Top 2”。
2. **问题清单（按严重度分级）**：
   - `P0`：未来函数、信息泄露、致命逻辑 Bug、严重虚高业绩或会导致实盘异常交易/崩溃；
   - `P1`：参数静默失效、显著事后挑选偏差、严重过拟合迹象或宏观政体脆弱点；
   - `P2`：边界健壮性、实盘执行优化或精简参数建议。
   - 每条必须包含：**精确文件路径与行号** + **代码机制/数学证据（或只读脚本复现输出）** + **可直接落地的修复/验证方案**。
3. **对 `w11_e4 (TriLeg V1.1)` vs `w14_e8` vs `w16_d9` 的冷酷裁决**：明确回答“当前现役 `TriLeg V1.1` 模拟盘是否有足够底气继续跑？未来升级时哪些机制必须保留、哪些高危复杂度必须砍掉？”
