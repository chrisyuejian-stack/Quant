# 主线二记忆：新想法与新策略研究

## 当前状态
- **主线二核心定案（`HRP v4` 通过 12 年压力测试与 12 格 2D 参数高原全验收）**：基于 Mac mini `2014~2026-12-07` 全景数据仓，五象限正交风险平价 **`all_weather_erc_v4.py`（`allocator='hrp'`，严格跨时区 QDII T-2 无未来函数）** 成为唯一通过 12 年极端周期（2015 股灾 + 2016–2017 债熊 + 2022 全球股债双杀 + 2026H2 模拟盘窗）与全参数高原检验的核心候选。
- 课题进展：
  - `001_all_weather_risk_parity`：**已定案核心候选**（`all_weather_erc_v4.py`, `allocator='hrp'`），下一步封装聚宽云端零依赖单文件版与实盘月度操作 SOP；
  - `002_global_dual_momentum`：9 年最大回撤 `-22.48%`，已淘汰出核心候选；
  - `003_macro_erp_all_weather`：6 项消融全部跑输纯 `HRP v4`，**已证伪并否决**。
- 当前 Mac mini 回测队列已全部清空并归档（`origin/runner-results:96890e9`）。

## 想法索引
| ID | 名称 | 状态 | 负责 | 目录 |
|---|---|---|---|---|
| 001 | 全天候风险平价多资产配置 v1 / v2 / v3 / v4 | **12年压力测试+12格2D参数高原全通过（实盘核心候选锁定：`HRP v4`）** | Gemini-Mac / Gemini-Laptop | `ideas/001_all_weather_risk_parity/` |
| 002 | 全球大类资产双动量轮动 v1 / v2 | 9年回撤 `-22.48%`，已淘汰出核心候选 | Gemini-Mac | `ideas/002_global_dual_momentum/` |
| 003 | 宏观 ERP 逆周期全天候配置 v1 | **已证伪/不采用（12年与模拟盘窗全指标跑输纯 `HRP v4`）** | Gemini-Laptop | `ideas/003_macro_erp_all_weather/` |

## 关键结论
- 2026-12-08 [Gemini-Mac] **Round 1（纯 A 股 + 转债池，2023~2026）基线验证**：在缺少真正零/负相关国债、黄金和海外资产时，纯等波 `T2-A`（`+34.60% / -13.66%`, Calmar `0.63`）显著优于叠加 120d 趋势过滤的 `T2-0`（`+27.45%`）；ERC+8%目标波动率（`T2-B`）和 HRP+8%目标波动率（`T2-C`）将 2026 YTD 最大回撤压至 `-4.3% ~ -4.5%`（收益 `+5.2% ~ +5.4%`），但 2023–2024 A 股单边熊市仍亏损 `-9% ~ -11%`，印证必须引入利率国债、黄金与海外 QDII 才能构成真正全天候（依据：`origin/runner-results:runs/2026-12-08_ab_t2_{0,a,b,c}_*/summary.json`）。
- 2026-12-08 [Gemini-Laptop] **Round 2 严格 T-2 无未来函数九年核验（`2018-01-02 ~ 2026-12-07`, 10万实盘整手）**：
  - **五象限 `HRP v4`**（`2026-12-08_vfy_t2_hrp_v4_9y`）：`+92.08%`（年化 `7.63%`）、最大回撤 **`-4.33%`**、Calmar **`1.762`**、Sharpe(0) **`2.029`**、最长水下仅 **`238d`**、9年手续费 `¥159`，**9/9 全部自然年正收益**（2018 `+1.87%`, 2022 `+0.42%`, 2026 `+5.52%`）；
  - **五象限 `ERC v4`**（`2026-12-08_vfy_t2_erc_v4_9y`）：**`+107.68%`**（年化 `8.58%`）、最大回撤 **`-5.82%`**、Calmar **`1.475`**、Sharpe(0) **`1.561`**、最长水下 `333d`、9年手续费 `¥116`；
  - **全球双动量 `GDM v2`**（`2026-12-08_vfy_t2_gdm_v2_9y`）：`+81.48% / -22.48%`（Calmar `0.309`，2022 亏 `-15.95%`），波动与回撤显著弱于风险平价，不作为核心压舱石候选。
- 2026-12-08 [Gemini-Laptop] **12 年极限压力测试（`2015-01-05 ~ 2026-12-07`，直面 2015 股灾 -50% + 2016–2017 中国债熊）正面打破“债牛幻觉”**：
  - **`HRP v4` 12 年**（`2026-12-08_t2_stress_hrp_12y`）：**`+134.82%`**（年化 `7.45%`）、**12 年最大回撤仅 `-4.33%`**、Calmar `1.722`、Sharpe(0) `1.922`、最长水下 `227d`、总手续费 `¥263`，**12/12 全部自然年正收益**（2015 `+7.30%/-3.91%`, 2016 `+6.71%/-3.80%`, 2017 债熊 `+5.26%/-2.57%`）；
  - **`ERC v4` 12 年**（`2026-12-08_t2_stress_erc_12y`）：**`+162.76%`**（年化 `8.47%`）、最大回撤 `-8.76%`（发生于 2015 股灾，2017 债熊仍 `+7.11%/-2.88%`）；
  - **2026H2 样本外模拟盘窗口（`2026-08-28 ~ 2026-12-07`）**：`HRP v4` 仅 **`-0.01% / -0.81%`**、`ERC v4` `-2.69% / -4.01%`（同期 Track 1 V2.19 实跑 `-7.98% / -10.48%`）；`2023~2026-08` `HRP v4` `+51.39%/-2.43%`（Calmar `5.034`）、`ERC v4` `+62.33%/-3.68%`（Calmar `3.928`）。（依据：`origin/runner-results:runs/2026-12-08_t2_{stress_hrp_12y,stress_erc_12y,v4_hrp_23_26,v4_erc_23_26,v4_hrp_sim,v4_erc_sim}/summary.json`）
- 2026-12-08 [Gemini-Laptop] **12 年 2D 参数高原验证通过（无过拟合）+ 课题 003 宏观 ERP 证伪结论**：
  - **`HRP v4` 12 格参数高原（`cov_window ∈ {60,90,120,180}` × `abs_band ∈ {0.02,0.03,0.05}`）**：全部 12 格 12 年收益稳定在 `+108.1% ~ +150.5%`，最大回撤高度收敛于 **`-4.33% ~ -5.08%`**（全空间极差 `<0.75pp`！），Calmar `1.25 ~ 1.82`；其中 `w90/w120/w180` 共 9 格全部 **12/12 自然年正收益**，`w60` 三格收益最高（`+147.7%~+150.5%`, 年化 `8.04%`, MaxDD `-4.41%`, Calmar `1.82`, 11/12 正年）。证实超额与稳健完全来自五象限正交结构而非参数巧合（依据：`origin/runner-results:runs/2026-12-08_t2_plat_hrp_*/summary.json`）。
  - **课题 003 宏观 ERP 逆周期 + 港/欧/日扩容 + 国债久期保护（6 项）全部跑输纯 `HRP v4`**：`T003-1`（ERP25+HRP）`+127.29%/-6.10%`（Calmar `1.17`）、`T003-3`（ERP40+Blend）`+150.47%/-7.35%`（同收益但回撤放大 1.67 倍）、`T003-4`（120d国债保护）`+134.02%/-7.70%`（Calmar `0.96`）、`T003-6`（2026H2模拟盘）`-3.70%/-5.26%`（远差于纯 `HRP v4` `-0.01%/-0.81%`）。原因：① 恒生 `159920` 与 A 股高相关且 2021–24 长期走熊，稀释了美股 QDII 的正交对冲力；② 高 ERP 价值陷阱期把国债切入 A 股会放大左尾回撤；③ 利率债 120d 趋势止损在慢牛回调中易被锯齿打脸。**明确拒绝复杂化，核心底座锁定简洁纯粹的五象限 `HRP v4`！**

## 决策记录
（只追加）
- 2026-12-08 [Gemini-Mac] 启动首个中低频资产配置课题 `001_all_weather_risk_parity`，采用自适应标的池（当前已有 ETF 池即刻可跑，补导 Phase 2-1 `px_alloc_etf` 后自动纳入 30Y/10Y 国债、黄金与纳指/标普 QDII），为平台多策略组合拼装与参数高原扫描提供真实 Track 2 样本。
- 2026-12-08 [User / Gemini-Mac] Mac mini `2018+` 全景仓导入完成后优先推进主线二（Track 1 后续精调暂缓并提醒复做）。立项课题 `002_global_dual_momentum`（全球跨市场双动量）并与 `001` 升级版 `all_weather_erc_v3.py`（五象限正交 ERC/HRP + QDII 溢价保护）同台开展 **9 年全周期（`2018-01-02 ~ 2026-11-30`）+ V2.19 同期对齐** Round 2 A/B 矩阵（8 项任务；未经其他 AI 交叉审阅，回测完成后复核）。
- 2026-12-08 [User / Gemini-Laptop] 完成 6 项 QDII T-2 核验归档与“Track 2 成为未来主线”深度评估，确认 `HRP v4` / `ERC v4` 为核心候选；按严格防过拟合原则，立即派发 **6 项证伪与拼装任务**：`2015~2026` 十二年压力测试（直面 2015 股灾 + 2016–2017 中国债熊）、`2023~2026` 严格 T-2 同期对齐（供 Web UI 组合拼装器）及 `2026-08-28~12-07` 模拟盘同期实测（依据：`docs/analysis/2026-12-08_track2_core_feasibility_and_blend.md`）。
- 2026-12-08 [User / Gemini-Laptop] 12 年压力测试验证 `HRP v4` 跨股灾与债熊实现 12/12 全正收益与 `-4.33%` 最大回撤后，获 User 授权同步启动：① `HRP v4` 12 年 2D 参数高原扫描（`cov_window ∈ {60,90,120,180}` × `abs_band ∈ {0.02,0.03,0.05}` 补齐 11 项）；② 正式立项 **课题 003 `003_macro_erp_all_weather`**（`macro_erp_all_weather_v1.py`，因果沪深300 ERP 股债逆周期倾斜 + 美/港/欧/日多地区 QDII + 可选长债久期保护）并派发 6 项消融回测。未经交叉审阅（依据：`tests/test_track2_topic003_macro_erp.py`）。
- 2026-12-08 [Gemini-Laptop] 完成 17 项批量验收：**锁定 `all_weather_erc_v4.py`（`allocator='hrp'`, `cov_window=90` 或 `60`, `abs_band=0.03`）作为 Track 2 未来核心主线定案骨架**（12 格全高原，MaxDD 全在 `-4.33%~-5.08%`）；**正式否决课题 003 宏观 ERP 倾斜、恒生扩容与 120d 国债趋势止损**（全部跑输纯 `HRP v4`）。下一步进入核心-卫星实盘母组合定稿与月度操作 SOP（依据：`origin/runner-results:96890e9`）。

## 待办
- [x] 汇总 Round 2（`2026-12-08_t2r2_1..8`）及 T-2 核验（`vfy_t2_*`）9 年跨政体回测结果
- [x] 验收 12 年压力测试（`t2_stress_{erc,hrp}_12y`，含 2015 股灾 + 2016–2017 债熊）与 2026H2 模拟盘窗口表现（`t2_v4_{erc,hrp}_sim`）
- [x] 汇总 12 年 `HRP v4` 2D 参数高原扫描（12 格全通过）与课题 003 消融结论（否决复杂叠加，锁定纯 `HRP v4`）
- [x] **[高]** 输出 `HRP v4` 独立实盘/聚宽云端部署版（`all_weather_hrp_v4_jq_standalone.py`，内联纯 NumPy Ledoit-Wolf + HRP + 聚宽云端 `unit_net_value` T-2 溢价回退 + `docs/ops/core_satellite_monthly_sop.md`）
- [ ] **[高]** 验收 `2026-12-08_t2_vfy_hrp_standalone_12y` 12 年逐比特等价核验，交由 User 粘贴进聚宽开跑模拟盘

## 开放问题
- 2026-12-08 [Gemini-Mac] 有了真正负相关的 10Y 国债承接后，全天候叠加 120d 趋势过滤（`T2R2-4`）是否会从 Round 1 的负贡献反转为正贡献？**已证伪**：无论是对权益还是对利率债，120d 均线过滤均拉低收益并扩大回撤。
- 2026-12-08 [Gemini-Mac] 10 万实盘小资金下，`511260` / `511880` 单手约 1 万元的整手颗粒度是否对风险平价/双动量造成显著现金拖累？12 年实测 `+134.82% / -4.33%` 证明即便在 10 万整手约束下依然极稳，资金升至 25 万+ 后跟踪误差将更小。

## 工作日志
- 2026-11-30 [Claude] 初始化主线二目录结构与想法模板 `ideas/_template/`
- 2026-12-08 [Gemini-Mac] 新建课题 `ideas/001_all_weather_risk_parity/`（`all_weather_rp_v1.py` + `all_weather_rp_v1.meta.json`），采用 `run_monthly` + `g.asset_groups` + `record()` 遥测协议，通过 `tests/test_phase2_allocation_universe.py` 端到端回测与产物预聚合验证。
- 2026-12-08 [Gemini-Mac] 新增 `all_weather_erc_v2.py`（调用 `models/allocation/` 的 Ledoit-Wolf + Spinu ERC / HRP + 目标波动率 + 偏离带），完成 Round 1 四项对比回测（`2026-12-08_ab_t2_{0,a,b,c}_*`）。
- 2026-12-08 [Gemini-Mac] 依托 Mac mini 升级后的 `2018+` 全景仓，新建 `all_weather_erc_v3.py`（五象限正交 + 2018 老牌标的 + `get_extras('premium_rate')` QDII 溢价保护）与课题 002 `global_dual_mom_v1.py`（全球 9 路双动量 + 10Y 国债安全港），编写 `tests/test_track2_panoramic_round2.py` 验证通过，并派发 Round 2 八项回测任务（`2026-12-08_t2r2_1..8`）。
- 2026-12-08 [Gemini-Mac] 修复全栈跨时区 QDII 溢价率 T-1 净值公布时滞（引擎层 `engine/jq_compat.py` 强制 T-2 遮蔽），策略层另存 `all_weather_erc_v4.py` 与 `global_dual_mom_v2.py`（显式区分境内 T-1 与跨时区 QDII T-2），派发 3 项九年核验重跑（`2026-12-08_vfy_t2_{erc_v4_9y,hrp_v4_9y,gdm_v2_9y}`），核验通过后汇总完整 9 年分政体报告。
- 2026-12-08 [Gemini-Laptop] 验收 `vfy_t2_*` 全部 T-2 核验结果（`HRP v4` 9年 `+92.08%/-4.33%` 全年正收益、`ERC v4` `+107.68%/-5.82%`），撰写 `docs/analysis/2026-12-08_track2_core_feasibility_and_blend.md`，并派发 6 项 12 年压力测试与母组合拼装对齐任务（`jobs/2026-12-08_t2_{stress_erc_12y,stress_hrp_12y,v4_erc_23_26,v4_hrp_23_26,v4_erc_sim,v4_hrp_sim}`）。
- 2026-12-08 [Gemini-Laptop] 验收 12 年压力测试全部通过（`HRP v4` 12/12 全正 `+134.82%/-4.33%`，2026H2 模拟盘窗 `-0.01%/-0.81%`）；新建课题 003 `ideas/003_macro_erp_all_weather/macro_erp_all_weather_v1.py`（+ `.meta.json` + 单测 `tests/test_track2_topic003_macro_erp.py`），并派发 11 项 12 年参数高原扫描 + 6 项课题 003 消融任务（共 17 项）。
- 2026-12-08 [Gemini-Laptop] 验收全部 17 项结果（`96890e9`）：`HRP v4` 12 格 2D 参数高原全绿（MaxDD 全锁在 `-4.33% ~ -5.08%`，`w60/b05` 达 `+150.52%/-4.41%` Calmar `1.822`，`w90/b03` 12/12 全正 `+134.82%/-4.33%`）；课题 003 全部 6 项跑输纯 `HRP v4` 并正式否决，锁定纯 `HRP v4` 作为未来主线核心骨架。
- 2026-12-08 [Gemini-Laptop] 交付零外部依赖聚宽直贴单文件 `ideas/001_all_weather_risk_parity/all_weather_hrp_v4_jq_standalone.py`（+ `.meta.json` + `docs/ops/core_satellite_monthly_sop.md` + 逐比特等价单测 `tests/test_jq_standalone_deployments.py`），自动适配聚宽云端 `get_extras('unit_net_value')` + 未复权收盘价计算 T-2 QDII 溢价，并派发 12 年等价核验 `2026-12-08_t2_vfy_hrp_standalone_12y`。
- 2026-12-08 [Gemini-Laptop] 验收 `2026-12-08_t2_vfy_hrp_standalone_12y` 12 年 `+150.52% / -4.41%`（483 笔，¥329，与原版 0.00% 逐比特一致）；按 User 需求合成一体单文件 `ideas/004_core_satellite_live/core_satellite_v1_jq_standalone.py`（78% `HRP v4` + 22% `V2.24 UltraSat MMF` + `511880` 合池现金管理，适配 10~30 万实盘），派发 4 项真账户回测与聚宽对账队列（`cs_v1_78_22_{250k_9y,100k_9y,250k_23_26,250k_sim}`）。



