# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（2026-12-08 完成真实复权因子全样本校准验收 `86.11% vs 85.74%` + 6 路信号 `176/176` 全零误差，并**全部交付 `docs/platform_roadmap.md` Phase 2 四大支柱**：Slice 1 [P2-2 风险工程与持有体感 + P2-3 多策略组合拼装器，PR #30]、Slice 2 [P2-4 防过拟合 1D/2D 参数高原扫描，PR #31]、Slice 3 [P2-1 全景场内配置数据底座 + 宏观 ERP 锚 + 首个 Track 2 全天候风险平价策略]）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台（极客深色终端 PWA、实时遥测/图表/国内外参考指数对比/双主线研究/风险工程/组合拼装/参数高原），现已具备完整 Phase 1 + Phase 2 底座，全面转入 Track 1 V2.19 优化与 Track 2 多资产配置实战研究。

## 进行中
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 3（P2-1 全景场内配置数据底座 + 宏观定价锚 + 首个 Track 2 全天候策略）**：
  - `tools/jq_export/export_allocation_universe.py`：面向聚宽研究环境的一键补充导出脚本，覆盖 7 大资产类别 35 只补充核心 ETF（与 V2.19 现有 11 只零重叠，合计 46 只全景场内配置池，含 30Y/10Y/5Y 国债、政金债、黄金/豆粕/有色商品、纳指/标普/日经/恒科/德法 QDII、红利低波及货币 ETF）+ 真实复权因子 + 中债 10Y 宏观锚。
  - `engine/data_store.py`：无损叠加发现并缓存 `px_alloc_etf`、`px_alloc_etf_factor` 与 `macro_erp_valuation`（提供 `get_macro_erp()`）。
  - `track2_research/ideas/001_all_weather_risk_parity/`：新增首个开箱即用的 Track 2 策略 `all_weather_rp_v1.py` + `.meta.json`（等波风险平价 + 趋势过滤，自适应兼容现有数据与全景配置底座，支持 `record()`、`g.asset_groups`、组合拼装与 2D 参数高原扫描）；新增 `tests/test_phase2_allocation_universe.py`（53 项 Python 测试全绿）。
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 2（P2-4 防过拟合 1D/2D 参数高原扫描，PR #31 已合入部署）**。
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 1（P2-2 组合风险工程与持有体感 + P2-3 多策略组合拼装器，PR #30 已合入部署）**。
- 2026-12-08 [Gemini-Mac] **Mac mini 真实复权因子全样本校准验收完成**：`2026-12-08_001_v219_full_factor_reconcile`（14.76s，`factor_overlay="full"`）总收益 `+86.11%` vs 聚宽官方 `+85.74%`（`+0.37pp`）、6 路信号 `176/176` 全零误差、日收益相关 `0.9915`，已记入 `track1_live/MEMORY.md`。
- 2026-12-07 [Gemini-Laptop] **落地 Phase 1 平台解耦与通用化底座（PR #27 已合入，`docs/platform_roadmap.md` Phase 1 全部交付）**。

## 进行中的运行（runs）
- 真实复权因子全样本校准基线：`2026-12-08_001_v219_full_factor_reconcile`（`done`，`+86.11%`，`max_dd -18.36%`，`factor_overlay="full"`，已推至 `origin/runner-results`）。

## 接下来的队列（按优先级）
1. **[可选：User 在聚宽补充导出全景 35 只配置 ETF 底座]** 在聚宽研究环境运行 `tools/jq_export/export_allocation_universe.py`，打包下载至 Mac mini `~/Documents/jq_upload/` 并跑 `prepare_data.py --require-factors`，即可在本地解锁 30Y/10Y 国债、黄金、纳指/标普/恒科/日经 QDII 全景回测。
2. **[Track 1 V2.19 单变量 A/B 优化 & 2D 参数高原扫描]** 依托已上线的一键 1D/2D 参数高原扫描与风险工程面板，系统检验 V2.19 四大痛点（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛）。
3. **[Track 2 多资产配置实战]** 在线上运行 `001_all_weather_risk_parity/all_weather_rp_v1.py`，并在「组合拼装器」测试 V2.19 + 全天候风险平价母组合的危机回撤压缩与相关性分散效果。

## 最近决策
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
