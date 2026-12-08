# 主线二记忆：新想法与新策略研究

## 当前状态
- **主线二全面加速（2018+ 七象限全景数据仓已就绪）**：Mac mini 本地数据湖已升级至 `2018+` 全景仓（`files_count: 33`），涵盖 A 股宽基、老牌红利（`510880`）、10Y/5Y/30Y 利率国债（`511260`/`511010`/`511090`）、黄金（`518880`）、美/港/欧/日 QDII（`513500`/`513100`/`159920`/`513030`/`513520`）、银华日利（`511880`）及场内溢价率 `etf_nav_daily`。
- 进行中课题：
  - `001_all_weather_risk_parity`：已升级至 **v3**（`all_weather_erc_v3.py`，五象限正交风险预算 ERC/HRP + QDII 溢价熔断 + 可选目标波动率/趋势过滤）；
  - `002_global_dual_momentum`：新建 **全球大类资产双动量轮动 v1**（`global_dual_mom_v1.py`，跨市场 9 路复合双动量 Top-K + 负动量切 10Y 国债安全港 + 逆波动率配权 + QDII 溢价熔断）。
- Round 2 共 **8 项跨周期回测矩阵**（6 项 `2018-01-02 ~ 2026-11-30` 九年全周期 + 2 项 `2023-01-03 ~ 2026-08-14` V2.19 同期母组合拼装专用）已派发至 Mac mini。

## 想法索引
| ID | 名称 | 状态 | 负责 | 目录 |
|---|---|---|---|---|
| 001 | 全天候风险平价多资产配置 v1 / v2 / v3 | Round 2 全景回测中 | Gemini-Mac | `ideas/001_all_weather_risk_parity/` |
| 002 | 全球大类资产双动量轮动 v1 | Round 2 全景回测中 | Gemini-Mac | `ideas/002_global_dual_momentum/` |

## 关键结论
- 2026-12-08 [Gemini-Mac] **Round 1（纯 A 股 + 转债池，2023~2026）基线验证**：在缺少真正零/负相关国债、黄金和海外资产时，纯等波 `T2-A`（`+34.60% / -13.66%`, Calmar `0.63`）显著优于叠加 120d 趋势过滤的 `T2-0`（`+27.45%`）；ERC+8%目标波动率（`T2-B`）和 HRP+8%目标波动率（`T2-C`）将 2026 YTD 最大回撤压至 `-4.3% ~ -4.5%`（收益 `+5.2% ~ +5.4%`），但 2023–2024 A 股单边熊市仍亏损 `-9% ~ -11%`，印证必须引入利率国债、黄金与海外 QDII 才能构成真正全天候（依据：`origin/runner-results:runs/2026-12-08_ab_t2_{0,a,b,c}_*/summary.json`）。

## 决策记录
（只追加）
- 2026-12-08 [Gemini-Mac] 启动首个中低频资产配置课题 `001_all_weather_risk_parity`，采用自适应标的池（当前已有 ETF 池即刻可跑，补导 Phase 2-1 `px_alloc_etf` 后自动纳入 30Y/10Y 国债、黄金与纳指/标普 QDII），为平台多策略组合拼装与参数高原扫描提供真实 Track 2 样本。
- 2026-12-08 [User / Gemini-Mac] Mac mini `2018+` 全景仓导入完成后优先推进主线二（Track 1 后续精调暂缓并提醒复做）。立项课题 `002_global_dual_momentum`（全球跨市场双动量）并与 `001` 升级版 `all_weather_erc_v3.py`（五象限正交 ERC/HRP + QDII 溢价保护）同台开展 **9 年全周期（`2018-01-02 ~ 2026-11-30`）+ V2.19 同期对齐** Round 2 A/B 矩阵（8 项任务；未经其他 AI 交叉审阅，回测完成后复核）。

## 待办
- [ ] 汇总 Round 2（`2026-12-08_t2r2_1..8`）9 年跨政体（2018 / 2019–2020 / 2021–2023 / 2024–2026H1 / 2026H2 模拟盘同期）回测结果与子腿 RC%、QDII 溢价熔断表现
- [ ] 将 `t2r2_7_erc_v219win` / `t2r2_8_gdm_v219win` 与 Track 1 V2.19 在「组合拼装器」做 50/50、60/40、70/30 母组合相关性与回撤压缩评估
- [ ] 对 Round 2 胜出骨架执行 1D/2D 参数高原扫描（`POST /api/sweeps`）与 Walk-Forward 样本外验证
- [ ] 研究课题 003 候选：宏观 ERP（股债性价比 `macro_erp_valuation` + `erp_regime_tilt`）逆周期股债再平衡

## 开放问题
- 2026-12-08 [Gemini-Mac] 有了真正负相关的 10Y 国债承接后，全天候叠加 120d 趋势过滤（`T2R2-4`）是否会从 Round 1 的负贡献反转为正贡献？待 Round 2 实测检验。
- 2026-12-08 [Gemini-Mac] 10 万实盘小资金下，`511260` / `511880` 单手约 1 万元的整手颗粒度是否对风险平价/双动量造成显著现金拖累？回测后需核对实际平均现金占比。

## 工作日志
- 2026-11-30 [Claude] 初始化主线二目录结构与想法模板 `ideas/_template/`
- 2026-12-08 [Gemini-Mac] 新建课题 `ideas/001_all_weather_risk_parity/`（`all_weather_rp_v1.py` + `all_weather_rp_v1.meta.json`），采用 `run_monthly` + `g.asset_groups` + `record()` 遥测协议，通过 `tests/test_phase2_allocation_universe.py` 端到端回测与产物预聚合验证。
- 2026-12-08 [Gemini-Mac] 新增 `all_weather_erc_v2.py`（调用 `models/allocation/` 的 Ledoit-Wolf + Spinu ERC / HRP + 目标波动率 + 偏离带），完成 Round 1 四项对比回测（`2026-12-08_ab_t2_{0,a,b,c}_*`）。
- 2026-12-08 [Gemini-Mac] 依托 Mac mini 升级后的 `2018+` 全景仓，新建 `all_weather_erc_v3.py`（五象限正交 + 2018 老牌标的 + `get_extras('premium_rate')` QDII 溢价保护）与课题 002 `global_dual_mom_v1.py`（全球 9 路双动量 + 10Y 国债安全港），编写 `tests/test_track2_panoramic_round2.py` 验证通过，并派发 Round 2 八项回测任务（`2026-12-08_t2r2_1..8`）。
- 2026-12-08 [Gemini-Mac] 修复全栈跨时区 QDII 溢价率 T-1 净值公布时滞（引擎层 `engine/jq_compat.py` 强制 T-2 遮蔽），策略层另存 `all_weather_erc_v4.py` 与 `global_dual_mom_v2.py`（显式区分境内 T-1 与跨时区 QDII T-2），派发 3 项九年核验重跑（`2026-12-08_vfy_t2_{erc_v4_9y,hrp_v4_9y,gdm_v2_9y}`），核验通过后汇总完整 9 年分政体报告。



