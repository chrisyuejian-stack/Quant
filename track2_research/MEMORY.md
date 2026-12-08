# 主线二记忆：新想法与新策略研究

## 当前状态
- 进行中课题：`001_all_weather_risk_parity`（全天候风险平价多资产配置 v1，已具备 `.meta.json` 并在平台 Phase 2 双主线工作区自动发现，可直接回测并与 Track 1 V2.19 做组合拼装及参数高原扫描）。

## 想法索引
| ID | 名称 | 状态 | 负责 | 目录 |
|---|---|---|---|---|
| 001 | 全天候风险平价多资产配置 v1 | 回测中 | Gemini-Mac | `ideas/001_all_weather_risk_parity/` |

## 关键结论
（跨想法通用的经验，例如“某类因子在小盘股中失效”）

## 决策记录
（只追加）
- 2026-12-08 [Gemini-Mac] 启动首个中低频资产配置课题 `001_all_weather_risk_parity`，采用自适应标的池（当前已有 ETF 池即刻可跑，补导 Phase 2-1 `px_alloc_etf` 后自动纳入 30Y/10Y 国债、黄金与纳指/标普 QDII），为平台多策略组合拼装与参数高原扫描提供真实 Track 2 样本。

## 待办
- [ ] 在 Mac mini 上运行 `001_all_weather_risk_parity/all_weather_rp_v1.py` 并与 Track 1 V2.19 在「组合拼装器」内测试母组合回撤压缩效果
- [ ] 在聚宽研究环境运行 `tools/jq_export/export_allocation_universe.py` 补齐 35 只国债/黄金/QDII/Smart Beta ETF 与中债 10Y 宏观定价锚，重跑全天候跨资产配置回测

## 开放问题
（暂无）

## 工作日志
- 2026-11-30 [Claude] 初始化主线二目录结构与想法模板 `ideas/_template/`
- 2026-12-08 [Gemini-Mac] 新建课题 `ideas/001_all_weather_risk_parity/`（`all_weather_rp_v1.py` + `all_weather_rp_v1.meta.json`），采用 `run_monthly` + `g.asset_groups` + `record()` 遥测协议，通过 `tests/test_phase2_allocation_universe.py` 端到端回测与产物预聚合验证。

