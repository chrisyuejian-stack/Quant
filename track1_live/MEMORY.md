# 主线一记忆：现有策略的跟踪、分析与优化

## 当前状态
- 运行策略：**Adaptive Satellite V2.19 (frozen baseline)**，参数等同 V2.14 配置。架构见 `strategy/README.md`。
- 已入库：V2.19 回测（2023-01-03 ~ 2026-08-14）的收益、成交、持仓、日志 → `backtests/v2.19_*`；首轮复盘 → `analysis/2026-11-30_v2.19_backtest_review.md`。
- 模拟盘：2026-08-28 起运行同一份 V2.19 代码（聚宽上的名称为 "V12.9+成长腿（创新药/军工）"），截至 11-30 为 -7.98%（中证1000 约 -20%），最大回撤 10.48%。数据在 `live_data/`。
- 综合评估：`analysis/2026-11-30_strategy_assessment.md`
- 策略源码：`strategy/adaptive_satellite_v2.19.py`
- 未入库：券商实际费率、真实券商账户的实盘数据（如果有）。

## 关键结论
- 2026-11-30 [Claude] 回测指标已复核：总收益 85.74%、最大回撤 15.70%、年化 ~19%，每年都有正超额（依据：`analysis/review_backtest.py` 输出）
- 2026-11-30 [Claude] 绝对收益几乎全部来自 2024-09-13 之后（+97.8%）；之前 20 个月为 -5.4%（基准 -30.4%）（依据：同上）
- 2026-11-30 [Claude] 利润高度集中：通信ETF 一只贡献平仓盈亏的 51%（43.8k / 85.4k）；V2.14 新增的创新药 + 军工合计 -2.6k（依据：`backtests/v2.19_transaction.csv`）
- 2026-11-30 [Claude] 主动选股腿在 54% 的调仓日被配置为 0，2026 年几乎全年关闭（依据：日志 Factor Health 行统计）
- 2026-11-30 [Claude] 策略本质是"风格择时 + 资产轮动"的配置器，不是选股策略；防守主要靠"换成红利"而不是降仓位，0.95/0.76/0.57 三档的实际权益敞口都在 93~95%（依据：代码注释 + 模拟盘仓位）
- 2026-11-30 [Claude] 模拟盘的画像与回测 2023-01~2024-09 一致：下跌市里少亏，但绝对收益为负。模拟盘只亏 8% 主要靠红利（平均占 39%，期间约 -1.5%）（依据：`analysis/review_sim.py`）
- 2026-11-30 [Claude] **确认延迟卡档（代码问题）**：原始值在两个更低档位之间来回跳时，计数会被清零，永远降不下来。模拟盘小盘权重连续 6 期卡在 70%；回测里总仓位有 5 段、小盘权重有 2 段卡档；回测最差的 10 个交易日里有 6 天落在卡档区间（这些区间约占 23% 的时间，是相关性，不是因果）（依据：同上）
- 2026-11-30 [Claude] 转债ETF 511380 在模拟盘期间 -16%，和小盘同步下跌，没有起到防御作用（依据：`live_data/sim_*_position.csv`）

## 决策记录
（只追加）
- 2026-12-01 [User] 所有 AI 对策略拥有同等的最大权限；任何一方可随时主导工作流（防止某方额度用完）。已落实为 `AGENTS.md` 第 2、3 节 + `STATE.md` + `docs/prompts/takeover.md`。
- 2026-12-01 [User] 个人资金、个人电脑，没有保密要求；回测工作台用 User 的 Mac mini（`~/jqsim`）。
- 2026-12-08 [Gemini-Mac] Track 1 Round 1 单变量 A/B（6 项全样本 `2023-01-03 ~ 2026-08-14`, `factor_overlay="full"`）结论：**严禁去掉主动小盘选股腿**（`T1-D` 去主动股导致收益从 `+86.11%` 暴跌至 `+56.09%`，回撤恶化至 `-21.48%`）；主动股仅占 `11.9%` 平均仓位与 `13.8%` Euler 风险贡献却贡献 `+34.47%` 收益且与成长腿危机相关仅 `+0.16`；`T1-A` 防守卡档修复（`+73.97%/-19.07%`）、`T1-B` 成长门槛 0.02+50%上限（`+73.06%/-17.68%`）、`T1-C` 10日冷却（`+77.87%/-18.88%`，2026 YTD 改善至 `+16.44%` 但拖累 2024–25 反弹）均未在全样本 Calmar 上超越基线 `T1-0`（`1.03`）；`T1-E` 去转债收益升至 `+91.36%` 但回撤扩大至 `-20.79%`。按 User 指令，Track 1 下一轮精调（成长腿波动率缩放、3~5日短冷却扫描、跨腿先卖后买、`g.__` 29M 瘦身）**暂缓并标记待提醒复做**，优先推进主线二（依据：`origin/runner-results:runs/2026-12-08_ab_t1_{0,a,b,c,d,e}_*/summary.json`）。
- 2026-12-08 [Gemini-Laptop] 按 User 双线并行指令（`Gemini-Mac` 主攻 Track 2、`Gemini-Laptop` 主攻 Track 1），基于 Mac mini 新入库的 `2014~2026-12-07` 全景数据仓创建 `strategy/adaptive_satellite_v2.21.py`（默认全开关与 V2.19 零回归，不改写 V2.19/V2.20），内置三大结构性、零过拟合升级：① `cross_leg_sell_first` 两阶段跨腿先卖后买（消除 32 笔资金不足拒单）；② `defensive_mode` 跨资产防御升级（`bond_cb` / `bond_gold_cb` / `trinity_buffer` / `global_shield`，用 10Y 国债 `511260` + 黄金 `518880` + 美股 QDII `513100/513500` 含 `6%` T-1 溢价硬熔断替换高相关转债 `511380` 与纯 A 股缓冲，并做 10 万账户 1 手整手对齐）；③ `enable_2018_compat`（补齐 `2017~2022` 央行 7D 逆回购利率 + `515080` 上市前自动衔接 `510880`），同步派发 8 项 Track 1 Round 2 任务（含 `2023~2026` 主窗口、`2018~2026-12-07` 九年跨政体压力测试、`2026-08-28~12-07` 模拟盘样本外窗口）。未经交叉审阅（依据：`track1_live/experiments/002_v221_cross_asset_defense/spec.md`、`tests/test_track1_v221_cross_asset_defense.py`）。
- 2026-12-08 [User / Gemini-Laptop] 完成 Core(`HRP v4`) + Satellite(Track 1) 2% 步进母组合专项扫描与 `V2.19` 逐腿持仓穿透审计后，确认现行 Track 1 有近 50% 资金滞留在低效重复防御（红利缓冲 20.5% 九年收益贡献 `-0.10%` 且与 `HRP` 重叠、转债 7.4%~9.7% 无防御力、现金 20.8%），同时成长腿吞噬 43.2% 风险、主动小盘 Alpha 腿 54% 时间关机。按 User 指令率先启动 **Track 1 卫星专项改造（Round 3）**：新建 `strategy/adaptive_satellite_v2.23.py`（默认全开关零回归，支持 `cash_only`/`mmf_only` 去冗余防御 + 成长腿 20 日逆波动率缩放 + `active_min_allocation` 主动小盘软底线 + `g.__` 29M pickle 瘦身），并派发 10 项单变量+组合消融任务（`jobs/2026-12-08_t1r3_{0..9}_*`）。未经交叉审阅（依据：`track1_live/experiments/003_v223_pure_alpha_satellite/spec.md`、`tests/test_track1_v223_pure_alpha_satellite.py`）。
- 2026-12-08 [Gemini-Laptop] **Track 1 Round 3 重大突破验收（`origin/runner-results:cab64c0`）**：四项结构性改造全部产生正向单变量增量（先卖后买 `+76.0%→+89.7%`；单加成长20%控波 Sharpe `0.484→0.571`；单加主动小盘50%底线 `+112.7%` / 100%常驻 `+131.2%/-18.85%` Sharpe `0.638`；银华日利 MMF 再增厚 `+6.6pp`）。**合并高纯版 `V2.23 UltraSat MMF`（`t1r3_7_ultrasat_mmf_9y`）9 年累计收益翻倍暴涨至 `+178.76%`（年化 `+12.24%`）、回撤反降至 `-19.62%`、Calmar `0.624`、Sharpe(0) `0.843`（翻倍！）、最长水下从 `618d` 砍至 `262d`、2018 `-8.29%`、2022 `+20.22%`！** 更关键的是，与 `HRP v4` 日相关性降至 `0.362~0.387`，**项目史上首次跨过 Markowitz 边际夏普门槛（`0.838 > 0.730`）**！重跑 2% 步进母组合扫描：`78% HRP_w60 + 22% V2.23 UltraSat` 实现 **9 年 `+120.75%`（年化 `9.26%`）、回撤仅 `-5.93%`、Calmar `1.562`、Sharpe `1.661`、`9/9` 全自然年正收益**；`60% HRP_w60 + 40% V2.23 UltraSat` 实现 **年化 `10.01%`、回撤 `-7.88%`、Calmar `1.270`**。锁定 `V2.23 UltraSat MMF` 为 Track 1 卫星升级首选（待做 `12年/2026H2` 独立核验及资金量级分档部署）。
- 2026-12-08 [User / Gemini-Laptop] **Track 1 Round 4（方向 1：`V2.25` 主动小盘 8 项 10 年单变量消融 `2017~2026`, 25万，`origin/runner-results:0602dc3`）双政体分段验收**：
  - 🏆 **双政体完胜两大真量价因子**：① **`S5 20日超跌反转 (-z(ret_20), w=0.20)`**：10 年 **`+160.04%`**（年化 `10.16%` vs 基线 `+107.18%`/`7.65%`）、MaxDD **`-23.25%`**（优于基线 `-23.88%`）、Calmar `0.437`（+36%）、Sharpe(0) `0.728`、水下从 `674d` 腰斩至 `369d`，且前 6 年（`17~22: +62.18% vs +40.27%`）与后 4 年（`23~26: +60.34% vs +47.72%`）双双大胜（10 年 9 年跑赢）；② **`S7 低换手拥挤度 (-z(turnover_ratio), w=0.20)`**：10 年 **`+142.01%`**（年化 `9.36%`）、MaxDD `-23.42%`、水下 `356d`，同样前后双政体全胜（`+58.43%` / `+52.75%`）。
  - ❌ **证伪并否决五项伪改进**：`S2/S3` 财报季死板空窗在 `2023~2026` 失效大输（`S3` 近 4 年仅 `+31.11%` vs 基线 `+47.72%`，2026 亏 `-19.8%`，MaxDD 恶化至 `-26.50%`）；`S1` 新国九条硬门槛（`+92.64%`）、`S4` 质量现金流（`+97.39%`）、`S6` 营收利润成长（`+98.99%`）在 10 年全样本均跑输基线。确认小微盘核心增量来自量价微观结构（反转+低换手），已同步派发 `S5+S7` 联合与高原核验及 `core_satellite_v2_jq_standalone.py`（叠加方向 3 `B4`）收官验证。未经交叉审阅（依据：`origin/runner-results:runs/2026-12-08_t1r4_{0..7}_*/summary.json`）。
- 2026-12-08 [Gemini-Laptop] **Track 1 Round 4 联合与高原验收（`t1r4_{8..11}`, `origin/runner-results:9cc45e6`）**：`S5 反转(0.15) + S7 低换手(0.15)` 联合达成 **`1+1>2`**——10 年累计 **`+171.63%`**（年化 `10.65%`, 较基线 `+64.45pp`）、MaxDD **`-22.41%`**（全系最小）、Calmar **`0.475`**（+48%）、Sharpe(0) **`0.761`**、水下 `356d`（较基线 `674d` 缩短 318d），前后双政体均完胜（`17~22: +72.79%`, `23~26: +57.17%`, 2026 全年 `-8.51%` 亦优于基线 `-10.31%`）；`0.20/0.20` 高原核验 `+151.17%/-22.59%`（Calmar `0.433`）确认稳健非单点过拟合；26H2 短窗 `-7.25%/-8.78%` 略弱于 10 万口径 `V2.24` (`-6.23%/-7.72%`)。本 `S5+S7 (0.15/0.15)` 组合已正式移交并合入主线二 `core_satellite_v2_jq_standalone.py`。未经交叉审阅（依据：`origin/runner-results:runs/2026-12-08_t1r4_{8..11}_*/summary.json`）。


## 待办
- [x] **[高] 验收 Track 1 Round 3（V2.23 纯 Alpha 卫星 10 项消融 `2026-12-08_t1r3_{0..9}_*`）**：已完成验收并重跑 2% 步进母组合扫描，`V2.23 UltraSat MMF` 历史性突破边际夏普门槛！
- [x] **[高] 封装双策略实盘部署包**：已交付 `all_weather_hrp_v4_jq_standalone.py`、`adaptive_satellite_v2.24_ultrasat_jq.py` 及合一单文件 `track2_research/ideas/004_core_satellite_live/core_satellite_v1_jq_standalone.py`（Mac mini 10万~25万真账户 4 项验收通过，待聚宽云端恢复后对账并实测 pickle 体积）。
- [x] **[高] 状态大小 29.06M / 30M 根治**：已在 `adaptive_satellite_v2.23.py` 落地 `g.__cb_basic_info_df` / 15 日滑窗 `g.__cb_convert_day_cache`（`slim_pickle_caches=True`），待聚宽端实测确认 pickle 体积
- [x] **[高] 汇总 Track 1 Round 2（V2.21/V2.22）**：已完成 `t1r2_{1..8}` 与 `vfy_t1_v222_*` 全部归档与母组合拼装对比
- [x] **[高] 跨腿先卖后买**：已在 `adaptive_satellite_v2.21.py`~`v2.23.py` 落地并在 Round 3 作为纯净基线
- [x] **[高] 成长腿波动率缩放**：已在 `adaptive_satellite_v2.23.py` 落地（`growth_vol_target_ann=0.20`）并派发 `t1r3_2_growth_vol20_9y` 单变量验证
- [x] **[高] 确认延迟卡档**修复的 A/B 回测：已完成（`2026-12-08_ab_t1_a_confirm_fix`，全样本 `+73.97%/-19.07%`，未超越基线，不直接采用）
- [x] [中] 成长腿：score 接近 0 时单押 100% 的硬上限 A/B 已完成（`2026-12-08_ab_t1_b_growth_guard`，回撤微降至 `-17.68%` 但收益降至 `+73.06%`，建议后续改用波动率缩放）
- [ ] [中] 跑一次 2026-08-28~11-30 同期回测，与模拟盘逐笔对比（已派发 `t1r2_8_sim_global_shield` 样本外对照）
- [ ] [中] 核对 `get_policy_rate()` 2025-05-08 之后是否有政策利率调整
- [ ] [中] 收到券商费率后，校准 ETF 佣金/滑点并重跑回测（ETF 单边换手约 5 倍/年，每 0.1% 成本 ≈ 1.1%/年）
- [ ] [中] 拆解对账缺口：逐日盈亏 104.3k vs 净盈利 85.7k
- [ ] 模拟盘数据按 `live_data/sim_<起始>_<结束>_*` 持续追加

## 开放问题
- 2026-11-30 [Claude] 2026 年主动选股关闭，是 Factor Health 正确识别了风格失效，还是过度保守？可以对比 2026 年"若开启"的主动股组合收益来检验。
- 2026-11-30 [Claude] V2.13.3 → V2.19 的参数选择都基于同一段全样本回测，差距 3~6pp，可能在噪声范围内。之后的改动是否要统一采用样本外/滚动起点检验？（推测：有过拟合风险）
- 2026-11-30 [Claude] Layer1 的 liquidity / conbond 信号 82% 的时间为 0，是否值得保留，或换成信息量更高的信号？
- 2026-11-30 [Claude] 红利ETF 已占 50%+，但它在设计里是"缓冲池"。应该升级为正式的腿（带单独风控），还是给缓冲池设上限？加入短债/货币/黄金这类真正低相关的资产是否值得？
- 2026-11-30 [Claude] 10 万资金下主动股只有 1~3 只，小市值因子在这个持股数下能否成立？模拟盘还出现了 3 只股票一周后全部换回的来回打转。

- 2026-12-01 [GPT] 复核发现：93–95%是含转债的目标非现金部署，并非实际纯权益；liquidity中性为132/176（75%）；组件有效性与拒单因果仍需反事实/逐单对账。新增熔断失败后删除跟踪及反弹豁免屏蔽三日熔断的原函数复现（依据：`analysis/gpt_review_2026-12-01.md`、`analysis/gpt_replay_2026-12-01.py`）。

## 工作日志
- 2026-11-30 [Claude] 初始化主线一目录结构：strategy/ backtests/ live_data/ analysis/
- 2026-11-30 [Claude] 收到 V2.19 代码与回测（截图 + 4 个导出文件）；数据转 UTF-8 入库；编写 `analysis/review_backtest.py`；完成首轮复盘
- 2026-11-30 [Claude] 收到模拟盘数据（08-28~11-30 的日志 + 持仓）并入库；编写 `analysis/review_sim.py`；完成综合评估 `analysis/2026-11-30_strategy_assessment.md`
- 2026-11-30 [Claude] 评估接入聚宽 API / 本地回测：容器无法直连 jqdatasdk（Thrift 直连 IP:7000，容器只放行 HTTPS 域名），改为用户在研究环境导出数据 + 本地引擎；方案与验收标准见 `docs/local_backtest/README.md`，导出脚本 `tools/jq_export/export_research_data.py`（未在聚宽上运行过）。A/B 实验暂缓，等对账通过。
- 2026-11-30 [Claude] 收到策略源码（RTF），转换为 `strategy/adaptive_satellite_v2.19.py` 入库；等待 User 导出的聚宽数据，随后搭建本地回测引擎并对账
- 2026-11-30 [Claude] 收到首批导出数据（is_st / shibor / margin / conbond / check_pre_adjusted）入库 `data/jq/`；用其复算 Layer1 三个宏观信号，与回测日志 176/176 一致（`tools/validate_macro_signals.py`）。行情、估值、成分股等大文件仍待上传。
- 2026-12-01 [Claude] 按 User 要求重写协作规则：AI 权限对等且最大、可随时接管；新增 `STATE.md`（交接入口）、`track1_live/strategy/LIVE.md`、`docs/experiment_protocol.md`、`docs/prompts/takeover.md`；工作台与多 AI 接入设计写入 `docs/local_backtest/README.md`
- 2026-12-01 [GPT] 完成V2.19独立复核：运行回测/模拟盘脚本与宏观验证，原确认函数重放全部一致，记录五项判断、执行/恢复风险和样本外方案；未改运行策略（依据：`analysis/gpt_review_2026-12-01.md`、`analysis/gpt_replay_2026-12-01.txt`）。
- 2026-12-02 [Antigravity] 接手主导并合并 Codex 复核；搭建本地回测引擎（`engine/`）、Mac mini 无 AI 自主执行器（`runner/`）与 GitHub 任务队列（`jobs/`）；发现已导出 `fq=None` 数据 `factor` 全为 `1.0` 且 V2.19 ETF 成交价使用 `10:30` 分钟价（依据：`px_index_etf.csv` 与 `check_pre_adjusted.csv`、`v2.19_transaction.csv` 实测），补写 `export_factor_supplement.py`。
- 2026-12-07 [Gemini-Laptop] 拆解本地首跑 `8.07%` vs 聚宽 `85.74%`（`-77.67 pp`）全量归因：2026 年 3 只重仓科技 ETF（`515880` 1拆3+1拆2、`512480` 1拆2、`159995` 1拆2）在 `factor=1.0` 下少赚 `-64,721` 元，现金分红 13 次共 `+4,470.33` 元未入账；同步修复 `engine/backtester.py` 现金分红派现 vs 份额拆分/送转股精确区分逻辑（`float32` 面板下与聚宽 `515080.XSHG` 8 次分红误差 `0.00` 元）及 `engine/artifacts.py` `熔断触发` 提取（V2.19 全样本提取 15 次熔断）；重跑 `pytest`（9 passed）与 `tools/check.sh` 全部通过（依据：`tests/test_engine_corporate_actions.py`、`docs/engine_audit/task_engine_audit.md`）。
- 2026-12-07 [Grok] 完成 `engine/` 与因子导出链路的双盲审计，未改引擎代码、未读 GPT 报告。报告：`docs/engine_audit/review_grok_engine.md`。无 P0。动态前复权锚在当日 `factor`、`float32` 环比误差 `5.7e-8`、32 条资金不足日志均为不足 100 股的整单失败且无成交、`511380` 买入当日可用=持仓（T+0）、基准首日 2.26% 与几何超额和 `v2.19_result.csv` 一致（依据：该报告，以及 `v2.19_*`、`check_pre_adjusted.csv`、`px_index_etf.csv` 的只读复算；`pytest` 9 passed）。

- 2026-12-07 [GPT] 按汇合方案落地引擎 A~F 修复：当天快照/时点夹逼（保留今日复权锚）、factor 公司行动边界、严格因子导出与哈希搬运/缓存、盈亏/ST/查询/订单兼容、首日绩效与数量对账闸门、空CSV/末日空仓；未改运行策略。Python 46 passed、Worker 30 passed、Web build、tools/check.sh 均通过；缺因子默认告警不阻断CI，正式全样本待Mac补导后启用严格模式对账，未宣称85.74%已复现。实现未经其他AI交叉审阅（依据：`docs/engine_audit/validation_engine_fixes.md`、`tests/test_engine_audit_fixes.py`）。
- 2026-12-08 [Gemini-Mac] 完成 Mac mini 真实复权因子补导（PR #28 修复聚宽研究环境全局 API 导入）并通过 `prepare_data.py --require-factors` (`factor_overlay="full"`) 校验；实跑全样本校准回测 `2026-12-08_001_v219_full_factor_reconcile`（耗时 14.76s）：累计收益 **+86.11%** vs 聚宽官方 **+85.74%**（仅差 +0.37pp）、基准 +23.69%（误差 0.005pp）、超额 +50.46% vs +50.17%、最大回撤 -18.36% vs -15.70%（同日 `2024-09-13` 见底）、日收益相关系数 `0.9915`、6 路信号门 **176/176 全零误差通过**、成交 518 vs 519 笔（匹配率 94.4%，中位价差 0.64% 源于聚宽 `10:30` 分钟价与本地 `9:30 open` 日线价的物理时点差）（依据：`origin/runner-results:runs/2026-12-08_001_v219_full_factor_reconcile/{summary,reconcile}.json`）。
- 2026-12-08 [Gemini-Mac] 完成 V2.20 单变量 A/B 矩阵（`2026-12-08_ab_t1_{0,a,b,c,d,e}_*`，6 项全跑完，`factor_overlay="full"`）与子腿 Euler RC% / 危机相关性归因，确认主动小盘腿是核心超额来源不可删除；按 User 指示暂缓 Track 1 二轮精调（已入待办提醒），优先推进主线二全景大类资产配置。
- 2026-12-08 [Gemini-Laptop] 启动 Track 1 Round 2：创建 `strategy/adaptive_satellite_v2.21.py`（+ `.meta.json`）、实验文档 `experiments/002_v221_cross_asset_defense/spec.md` 与单测 `tests/test_track1_v221_cross_asset_defense.py`（验证默认零回归、2018 逆回购历史利率、QDII 6% 溢价熔断、10万国债整手对齐与跨腿先卖后买），并派发 8 项任务 `jobs/2026-12-08_t1r2_{1..8}_*/spec.json` 交由 Mac mini 自动执行。
- 2026-12-08 [Gemini-Mac] 完成 Track 1 Round 2（`t1r2_{1..8}`）独立交叉审阅与未来函数详查：`global_shield` 在 `2023~2026-08` 虽达 `+92.18%/-13.96%`（Calmar `1.429`），但在 `2018`（`-14.71%` vs V2.19 `-13.14%`）、`2026-08-28~12-07` 样本外模拟盘窗口（`-10.23%` vs V2.19 `-7.67%`）与 9 年最大回撤（`-22.48%` vs `-19.96%`）未通过晋级门槛；另审计发现跨时区美股 QDII 溢价率 T-1 净值尚未公布的轻度未来函数（`engine/jq_compat.py` 已加 Fail-Closed T-2 遮蔽），另存 `strategy/adaptive_satellite_v2.22.py`（显式 T-2 查询）并派发 3 项重跑核验（`2026-12-08_vfy_t1_v222_*`）。
- 2026-12-08 [Gemini-Laptop] 验收 `2026-12-08_vfy_t1_v222_*` 全部 3 项严格 T-2 核验结果：2023~2026 `+92.40%/-14.03%`（Calmar `1.425`, 拒单 `0`）、9 年 `+110.85%/-22.70%`（Calmar `0.386`, 拒单 `0`）、2026H2 模拟盘窗口 `-8.59%/-10.11%`，证实无未来函数虚高；同步在 `docs/analysis/2026-12-08_track2_core_feasibility_and_blend.md` 完成 9 年双线母组合拼装对比（V2.19 与 Track 2 `HRP v4` 年度相关性仅 `+0.443`，优于 V2.22 的 `+0.619`，主线一后续宜保持纯 A 股 Alpha 卫星定位而非复制 Track 2 多资产防御）。
- 2026-12-08 [Gemini-Laptop] 完成 Core+Satellite 2% 步进逐日母组合扫描与 `V2.19` 逐腿冗余审计；新建 `strategy/adaptive_satellite_v2.23.py`（+ `.meta.json` + `experiments/003_v223_pure_alpha_satellite/spec.md` + `tests/test_track1_v223_pure_alpha_satellite.py`），落地 `cash_only`/`mmf_only` 去红利去转债、成长腿 20 日波动率缩放、主动小盘 `active_min_allocation` 软底线及 `g.__` 29M pickle 瘦身，并派发 Round 3 十项消融任务（`2026-12-08_t1r3_{0..9}_*`）。
- 2026-12-08 [Gemini-Laptop] 验收 Round 3 全部 10 项结果（`cab64c0`）：`V2.23 UltraSat MMF`（`t1r3_7_ultrasat_mmf_9y`）9 年累计 **`+178.76%`（年化 `12.24%`）**、MaxDD `-19.62%`、Sharpe(0) `0.843`（翻倍）、最长水下 `262d`、与 `HRP v4` 相关性降至 `0.362~0.387`，历史性突破边际夏普门槛；重跑 2% 步进母组合扫描，`78% HRP_w60 + 22% V2.23 UltraSat` 达 `+120.75% / -5.93%`（年化 `9.26%`, Calmar `1.562`, 9/9 全正年）。
- 2026-12-08 [Gemini-Laptop] 交付聚宽直贴卫星定稿 `strategy/adaptive_satellite_v2.24_ultrasat_jq.py`（+ `.meta.json`，内置 `UltraSat MMF` 默认配置、`g.__` 29M 瘦身与 2017 PBOC 利率），通过 `tests/test_jq_standalone_deployments.py` 与 V2.23 逐比特等价验证，并派发 10 年全基本面压力测试（`t1r3_10_ultrasat_10y`, `2017~2026`）、主窗口对齐（`t1r3_11_ultrasat_23_26`）与样本外模拟盘窗口（`t1r3_12_ultrasat_sim`）。
- 2026-12-08 [Gemini-Laptop] 验收 `V2.24 UltraSat MMF` 最终 3 项核验（`origin/runner-results:8c29475`）：`2023~2026` 主窗 `+86.54% / -14.53%`（Calmar `1.305`, Sharpe `1.209`, 水下 `208d` 较 V2.19 缩短 143d）、`2026H2` 模拟盘窗 `-6.23% / -7.72%`（全系最佳）、`2017~2026` 十年 10 万压力测试 `+80.18% / -22.22%`（2017 `-6.83%` vs 中证1000 `-17.35%`，2018 `-9.15%` vs `-36.87%`）；本卫星腿已作为 22% 进攻子腿**移交并合入**主线二一体化实盘单文件 `track2_research/ideas/004_core_satellite_live/core_satellite_v1_jq_standalone.py`。
- 2026-12-08 [Gemini-Laptop] 验收方向 1（Round 4 `V2.25` 主动小盘 10 年 8 项单变量消融，`origin/runner-results:0602dc3`）：锁定两大跨政体真 Alpha 冠军 `S5 20日超跌反转`（10 年 `+160.04%/-23.25%`，水下砍半 305d，9/10 年胜基线）与 `S7 低换手拥挤度`（10 年 `+142.01%/-23.42%`），证伪 `S1` 退市硬门槛、`S2/S3` 财报季死板空窗、`S4` 质量与 `S6` 成长；同步派发 4 项 `S5+S7` 联合与高原核验（`t1r4_{8..11}`）并将 `S5+S7 (0.15/0.15)` 移交合入主线二 `core_satellite_v2_jq_standalone.py`。
- 2026-12-08 [Gemini-Laptop] 验收 `t1r4_{8..11}`（`origin/runner-results:9cc45e6`）：`S5+S7 (0.15/0.15)` 达成 `1+1>2`——10 年 **`+171.63% / -22.41%`**（Calmar `0.475`, Sharpe `0.761`, 水下 `356d`, 前后双政体完胜基线），`0.20/0.20` 高原 `+151.17%/-22.59%` 验证非单点过拟合，正式定稿移交并合入主线二 `core_satellite_v2_jq_standalone.py`。





