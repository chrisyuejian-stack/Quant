# Quant Research Factory Charter（量化自动化研究工厂宪章）

> 本文件是所有 AI（`Gemini-Laptop` / `Gemini-Mac` / `Grok` / `GPT` / `Claude`）运行高频率、多方向自主量化实验的**最高安全与学术准则**。
> 经 User 于 `2026-12-08` 正式授权启动：赛道 A~E 全开、高频率波次自动推进，每 3 波汇报阶段性总结。

## 1. 冻结基准锚（不可篡改）
- **实盘定稿基准 `BENCHMARK_V2`**：`track2_research/ideas/004_core_satellite_live/core_satellite_v2_jq_standalone.py`（`main` @ `3dbff69`）
  - 9 年对标（`2018-01-02 ~ 2026-12-07`, 25万）：`+119.09%`（年化 `+9.24%`）、MaxDD `-6.22%`、Calmar `1.485`、Sharpe(0) `1.597`、`9/9` 全自然年正收益、0 报错 0 拒单；
  - 10 年全周期（`2017-01-03 ~ 2026-12-07`, 25万）：`+115.38%`（年化 `+8.08%`）、MaxDD `-7.27%`、`9/10` 正年；
  - 23~26 聚宽对账窗（`2023-01-03 ~ 2026-08-14`, 25万）：`+62.27%`（年化 `+14.44%`）、MaxDD `-4.36%`、700 笔。
- **沙盒物理隔离**：所有工厂探索代码一律存放在 `track2_research/factory/` 下，**严禁修改** `core_satellite_v2_jq_standalone.py`、`core_satellite_v1_jq_standalone.py` 或 `track1_live/strategy/adaptive_satellite_v2.19.py`。

## 2. 四道不可绕过的铁闸（Iron Gates）

### 铁闸 1：未来函数双保险（`tools/factory_audit.py audit-code`）
任何新建或修改的工厂策略在派发至 Mac mini 前，**必须 100% 通过**：
1. **AST 静态扫描**：
   - 严禁负向 `.shift(-k)`；
   - 严禁未恢复内置 `sum/min/max/abs/round` 的 `from jqdata import *`；
   - 使用 QDII 溢价率必须具备 T-2 滞后保护；
   - 严禁事后硬编码特定牛股代码或特定择时日期表。
2. **动态前缀截断不变性测试（Prefix-Truncation Invariance）**：
   - 本地引擎分别运行 `[2023-01-03 ~ 2023-03-31]` 与 `[2023-01-03 ~ 2023-05-31]`（25万）；
   - 断言在 `2023-03-31` 及之前**每一交易日的净值（误差 `< 1e-6`）与每一笔成交（日期/代码/方向/数量/价格）100% 逐比特一致**，且 `error_count == 0`。

### 铁闸 2：防数据挖掘三段隔离（2026 封存盲测箱）
- **所有日常工厂波次回测强制截止于 `2025-12-31`**（即 `2017-01-03 ~ 2025-12-31` 或 ETF 专属 `2015-01-05 ~ 2025-12-31`）：
  - **探索政体（Discovery）**：`<= 2022-12-31`（涵盖 2015 股灾、2016–17 债熊、2018 熊市、2019–21 结构牛、2022 滞胀股债双杀）；
  - **验证政体（Validation）**：`2023-01-01 ~ 2025-12-31`（涵盖 2023 AI/微盘、2024 微盘踩踏+924、2025 科技牛+低利率）。
- **终极封存盲测箱（Sealed Vault）**：`2026-01-05 ~ 2026-12-07`。日常自动迭代**严禁触碰或按 2026 挑参**！仅当某候选策略通过全部晋级条件并由 User 审阅批准后，方可一次性开箱检验。

### 铁闸 3：经济学假设先行 + 多重检验惩罚 + 三重稳健复核
- 每个策略顶部 docstring 必须写明**经济学假设**（为何该收益来源可持续），拒绝无逻辑盲搜；
- 所有实验（包括失败与证伪项）全量记入 `docs/research_factory/registry.csv`，永不删除；
- 任何初步跑出的 `🔬 PLATEAU_PENDING` 候选，下一波**必须**接受：
  1. `±20%` 参数高原扰动测试；
  2. 更高换手成本/执行带宽测试；
  3. 与 `BENCHMARK_V2` 的日收益相关性 + 拼装边际 Calmar/Sharpe 贡献检验（通过 R2 `curve.json` 自动复算）。

### 铁闸 4：硬性交易约束
- 初始资金：`250,000` RMB；
- 纯多头、无杠杆、无做空、无期权/期货保证金；
- 调仓频率：周频 / 双周 / 月频（严禁日内/高频）；
- 标的池：100% 仅使用 Mac mini 现有离线全景数据仓已有标的与 PIT 字段；
- 代码风格：零外部黑盒依赖，可直接迁移至聚宽云端运行。

## 3. 五大探索赛道（全开）
| 赛道 | 目录/前缀 | 目标定位 |
|---|---|---|
| **Track A** | `rf_wXX_a*` (`track_a_*`) | 独立第三条腿：跨资产时序动量（CTA-Lite / TSMOM），寻求危机 Alpha 与低相关对冲 |
| **Track B** | `rf_wXX_b*` (`track_b_*`) | 正交 A 股截面 Alpha：中盘现金流质量、PIT 财报超预期漂移、低特质波动率（IVOL/BAB）、低波现金牛 |
| **Track C** | `rf_wXX_c*` (`track_c_*`) | 行业/风格 ETF 系统轮动：重构并挑战现有卫星“成长 ETF 腿” |
| **Track D** | `rf_wXX_d*` (`track_d_*`) | Core 压舱石深化：`B4+B6` 商品抗通胀融合、CVaR 风险平价、跨资产相关性飙升防御 |
| **Track E** | `rf_wXX_e*` (`track_e_*`) | 母组合动态耦合与压力实验室：Core/Sat 比例、动态波动率耦合、三腿拼装、费率与起点敏感度 |

## 4. 自动化波次运作 SOP（升级为“低频高质发波 + 重型抗过拟合压测矩阵”）
1. 每波派发 **12~60 个**任务（命名 `YYYY-MM-DD_rf_w{wave:02d}_{track}{idx}_{slug}`），全部截止 `2025-12-31`：
   - **严禁盲目刷大量微调参数变体**：每波聚焦 **2~4 个有清晰经济学假设的新变体**，把 Mac mini 空闲算力（单任务 ~4 秒）重点投入 **50%+ 抗过拟合打假压测**（3×3 二维参数高原、1x/2x/3x 成本弹性、10万/25万/100万多资金尺度、2015/2017/2018/2020/2022 多起点建仓与合成债熊/滞胀压力）；
2. 定时触发器每 **1~2 小时** 自动唤醒：
   - `git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull --ff-only`；
   - 检查上一波任务是否全部出现在 `origin/runner-results`（若仍在跑则本轮跳过等待下一轮）；
   - 运行 `python3 tools/factory_audit.py harvest` 更新 `registry.csv` 与 `LEADERBOARD.md`；
   - 淘汰死路、深化优胜分支（高原扰动/正交新假设/拼装测试），生成下一波任务并跑通 `factory_audit.py audit-code` + `pytest`（CI 已升级增量动态门禁）；
   - 提交 PR（CI 自动合并进 `main` → Mac mini 30 秒内自动拉起下一波，并按 20 项/批合并 `runner-results` 提交推送）；
3. **汇报节奏**：非汇报波次输出精简 5 行心跳状态；**每满 3 波（Wave 3 / 6 / 9 / 12 / 15 ...）** 输出一份结构化《阶段性量化研究工厂战报》（Top 晋级候选 + 证伪清单 + 经济学复盘 + 下一阶段建议）。

## 5. 演进治理：Track B 冻结、Phase 3 新大类扩容与 `2026` 盲测后的信息防火墙（2026-12-09 生效）
1. **Track B 正式冻结（Wave 13 起生效）**：
   - 经 Wave 1–12 累计 48 项实证及 Wave 12 `w12_b3/b4` 去债金伪装消融终裁（真实权益 MaxDD `-17.28%/-16.85%`、`20% ΔSharpe -0.1234/-0.1273`），A 股主动选股腿未能在个人资金中低频约束下提供正交增厚；自 Wave 13 起冻结 Track B，将算力全面倾斜至 **Track A / C / D / E**（每波 `12~60` 项）。
2. **Phase 3 正交新大类资产扩容（防研究见底）**：
   - Mac mini 离线数据仓导入 `jq_phase3_orthogonal.tar.gz`（由 `tools/jq_export/export_phase3_orthogonal.py` 导出，`engine/data_store.py` 自动合并 `px_phase3_etf` / `etf_phase3_nav_daily` / `securities_phase3`）后，自动解锁 **全市场公募 REITs、全球原油/白银/印度/东南亚/沙特/标普油气/港股红利 QDII、细分债梯与自由现金流/AI 等补充因子 ETF**，作为下一阶段防边际递减的核心正交矿脉。
3. **Generation-1 `2026` 盲测箱单次解封与物理隔离**：
   - 经 User 批准的盲测任务统一命名为 `YYYY-MM-DD_rf_vault_*`（不含 `_rf_wXX_`），在物理上与日常波次隔离，不进入 `registry.csv` / `LEADERBOARD.md` 排序，也不触发 `_rf_w*` 波次数量门禁。
4. **Automation 续跑铁律（严防信息泄漏）**：
   - Generation-1 盲测箱解封后，**自动化工厂可继续推进 Wave 13+**，但必须严格遵守**信息防火墙**：
     1. 所有 Wave 13+ 日常任务**依然强制 `end_date <= 2025-12-31`**（CI `test_factory_sealed_2026_vault_guard` 继续硬拦截）；
     2. **严禁**任何 AI 根据 `2026` 盲测结果去修改、拟合或反向筛选 Wave 13+ 的策略参数与因子权重；
     3. Wave 13+ 重点转向：**`w12_e4` 重型压测闭环、Phase 3 正交新大类（REITs / 全球能源白银新兴市场）、跨资产宏观政体状态机与 Black-Litterman / HERC / CVaR 高阶配置**；
     4. 经过 Generation-1 开箱之后，`2026` 对已暴露过结果的架构不再具备“纯首次盲测”效力——Generation-2 若要上线，需依托**聚宽模拟盘实时样本外跟踪（2027+）**或事前未接触 `2026` 诊断的全新正交架构，并在终审时显式标注“Generation-2（非首次开箱）”。


## 6. 省 Token 运作规范与因子有效期/拥挤度治理（2026-12-09 新增）
1. **Token 瘦身三件套（Automation 必遵）**：
   - **1 秒门卫秒退**：每轮定时会话第一条命令必须执行 `python3 tools/factory_audit.py ready`，若仍为 `WAITING_MAC_MINI` 则立即退出，零读盘零浪费；
   - **极简启动包**：每次 `harvest` 自动生成 `< 8 KB` 的 `docs/research_factory/BRIEF.md`，Automation 开局**只读 `BRIEF.md` + `STATE.md`**，严禁全量读取 `registry.csv`（140+ KB）或 `LEADERBOARD.md`（70+ KB）；
   - **脚本化重型压测生成**：优先使用 `python3 tools/factory_audit.py gen-stress` 一键生成二维参数高原、1x/2x/3x 费用、多资金尺度与多起点 `spec.json`；精简版 Automation 提示词见 `docs/research_factory/AUTOMATION_PROMPT.md`（推荐 2~3 小时节拍）。
2. **因子有效期（半衰期）与拥挤度体检（`engine/crowding_monitor.py` & `factory_audit.py health`）**：
   - 任何拟晋级 Champion 或实盘模拟盘策略，需定期运行 `python3 tools/factory_audit.py health <run_ids...> [--check-legs]` 核查 **1Y/2Y/3Y 滚动 Sharpe、年化衰减斜率、CUSUM 下行漂移、回撤余量与跨腿 Absorption Ratio**；
   - **个人资金实盘红绿灯节拍**：月度只对账不改代码；季度看红绿灯（黄灯：`1Y Sharpe < 0.30` 或回撤破历史 1.5x 或 120d 跨腿相关性 `> 0.55`；红灯：回撤破历史 2.0x 或 1Y/2Y 双失速）；6~12 个月才评估大版本换代。
   - Wave 14+ 鼓励在策略内部直接调用 `engine/crowding_monitor.py` 提供的严格因果 `compute_turnover_crowding_pct`（成交额占比拥挤分位）与 `compute_cross_asset_absorption`（跨资产吸收率守卫），作为系统性拥挤去杠杆保护。
3. **研究边际饱和自动停机熔断（Research Saturation Circuit Breaker）**：
   - 严禁在现有资产池被榨干后继续空转微调参数（避免多重检验过拟合与 Token 浪费）；
   - `tools/factory_audit.py ready` 自动统计活跃赛道（`A/C/D/E`）的连续无实质突破波次（**干波连击 `dry_streak`**，有效突破标准：`ΔSharpe >= +0.03`、`ΔCalmar >= +0.05`、高质量 `ΔCAGR >= +0.40%` 或 `ΔBlendSharpe >= +0.010`）；
   - 当 **`dry_streak >= 3`** 时，`ready` 输出 `STATUS: RESEARCH_SATURATED`，Automation 必须停止派发新波次、出具收敛总结并执行 `python3 tools/factory_audit.py pause` 进入自动休眠；后续所有定时唤醒遇到 `FACTORY_PAUSED` 均 0.3 秒秒退；
   - 待导入 Phase 3 新资产或 User 给定新研究方向后，执行 `python3 tools/factory_audit.py resume --reason "..."` 即可一键唤醒并重置干波计数。

## 7. 红队盲审固化红线（2026-12-09 Grok × Gemini 交叉审计生效，Wave 18+ 必遵）
基于独立红队盲审（[`docs/strategy_audit/grok_redteam_audit_report.md`](../strategy_audit/grok_redteam_audit_report.md)）与交叉复核（[`docs/strategy_audit/cross_review_gemini_on_grok.md`](../strategy_audit/cross_review_gemini_on_grok.md)），以下四条正式升级为工厂与 Gen-2 实盘换代的硬性准入门槛：
1. **奥卡姆剃刀与反参数膨胀（防 358+ 次多重检验过拟合）**：
   - 严禁靠无限制堆叠超参数（如从 `V1.1` 的 24 参膨胀至 43~49 参）去博取集中在 `2024–2025` 的局部年化增益；
   - 任何拟替代现役 `TriLeg ETF V1.1`（`w11_e4`）的 Gen-2 候选，必须同时满足：**① 探索期（`<= 2022`）与验证期（`2023–2025`）双段同步改善（禁止仅靠 2024–2025 拉高总年化）；② 真实可调自由参数不得显著膨胀，优先做“去冗余、做减法”的高夏普精简架构**。
2. **三腿合并必须设置组合级单券硬上限**：
   - Wave 18+ 及所有拟上线实盘的 Track E 母组合，在 `combined[c] += leg_w * wt` 汇总后，必须施加**组合级单只非现金/短债 ETF 硬上限**（建议 `<= 0.28~0.30`），防止 Core / TSMOM / Sector 三腿共振时把单一长债或黄金仓位叠高至失控集中度。
3. **逆风宏观政体压力必检（去债牛 + 黄金牛顺风幻觉）**：
   - 严禁仅凭 `2017–2025` 债牛 + 黄金牛顺风期的总夏普批准换代；拟晋级候选必须单列核查 **2016Q4–2017 债熊、2022 股债滞胀（尤其行业腿与债金停泊双杀）及 `bond_bear_mode` / 细分久期债梯 / Phase 3 REITs 在利率上行与黄金回调下的真实防御力**。
4. **实盘执行口径零隐患（下代实盘包必改）**：
   - 统一本地引擎与聚宽云端跨时区 QDII **精确 `T-2` 溢价口径**（消除本地 `jq_compat` 掩码 + 策略 `iloc[-2]` 叠加成 `T-3` 的 1 天偏差），异常打 `log.warn` 不静默放行；
   - 统一整手缓冲常量，并用日历 ISO 周号（`dt.isocalendar()[1] % 2`）替代内存 `_week_tick`，消除模拟盘重启后的双周相位漂移；
   - 同口径对比铁律：严禁把 `2015–2025` 单腿回撤直接与 `2017–2025` 三腿组合横向对比。

