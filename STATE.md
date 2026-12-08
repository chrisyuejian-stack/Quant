# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **双线并行推进**：
  - **Gemini-Laptop（Track 1 主线一）**：按 User 指令负责现有策略 V2.21 跨腿先卖后买 + 跨资产防御升级（10Y国债 `511260` / 黄金 `518880` / 美股QDII `513100+513500` 含 `6%` 溢价熔断）+ `2018~2026-12-07` 九年跨政体压力测试，已派发 **Track 1 Round 2 八项任务（`2026-12-08_t1r2_{1..8}_*`）**。
  - **Gemini-Mac（Track 2 主线二）**：负责五象限全天候 `all_weather_erc_v3.py` 与全球双动量 `global_dual_mom_v1.py`，已派发 **Track 2 Round 2 八项任务（`2026-12-08_t2r2_{1..8}_*`）**。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号并行/交替办公，物理目录隔离：Track 1 vs Track 2）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **Track 2 十二年全政体压力测试全面通过 + 启动 12 年参数高原扫描 & 课题 003（宏观 ERP 逆周期全天候）**：
  - **12 年压力测试（`2015-01-05 ~ 2026-12-07`, 含 2015 股灾 -50% + 2016–2017 债熊）**：`HRP v4` 实现 **`+134.82% / -4.33%`（12/12 全年正收益**, Sharpe `1.922`, Calmar `1.722`, 2026H2 模拟盘窗仅 `-0.01%/-0.81%`）；`ERC v4` **`+162.76% / -8.76%`**；
  - **新派发 17 项任务**：① `HRP v4` 12 年 2D 参数高原补全（11 项：`cov_window ∈ {60,90,120,180}` × `abs_band ∈ {0.02,0.03,0.05}`）；② 课题 003 [`macro_erp_all_weather_v1.py`](file:///home/antigravity/chrisyuejian-stack/Quant/track2_research/ideas/003_macro_erp_all_weather/macro_erp_all_weather_v1.py) 6 项消融对照（ERP 25%/40% 倾斜 + 美/港/欧/日多地区 QDII + 可选 120d 国债久期保护 + 同期拼装/模拟盘窗）。
- 2026-12-08 [Gemini-Laptop] **R2 产物上传失败已彻底修复并自动部署上线（PR `#42`, `c41abb6`）**。
- 2026-12-08 [Gemini-Mac] **完成全栈 QDII T-2 无未来函数修复（PR `#41`）与方案 A+B 极速执行器（PR `#39`）**。

## 进行中的运行（runs）
- 进行中队列（17 项）：
  - 12 年参数高原扫描（11 项）：`2026-12-08_t2_plat_hrp_w{60,90,120,180}_b{02,03,05}`；
  - 课题 003 宏观 ERP 全天候消融（6 项）：`2026-12-08_t2_003_erp_{hrp_12y,blend_12y,strong_12y,bondguard_12y,blend_23_26,blend_sim}`。
- 已完成队列：
  - Track 2 12 年压力测试 + 对齐 + 模拟盘（6 项）：`2026-12-08_t2_{stress_hrp_12y,stress_erc_12y,v4_hrp_23_26,v4_erc_23_26,v4_hrp_sim,v4_erc_sim}`（均 `done`）；
  - QDII T-2 核验（6 项）：`2026-12-08_vfy_t1_v222_*` + `2026-12-08_vfy_t2_*`（均 `done`）；
  - Track 1 / Track 2 Round 2（16 项）与 V2.19 全因子校准（均 `done`）。

## 接下来的队列（按优先级）
1. **[汇总 12 年 2D 参数高原热力图 + 课题 003 宏观 ERP 逆周期验收]** 验证 `HRP v4` 在 `4×3` 参数空间全面稳健，并评估宏观 ERP 倾斜 / 多地区 QDII / 国债久期保护能否在低回撤（`<6.5%`）下将 12 年年化推升至 `9%~10.5%`。
2. **[定稿实盘级 Core+Satellite 母组合与聚宽/实盘部署方案]** 确定最终未来主线方案（如 `70% Track 2 HRP/ERP Core + 30% Track 1 V2.19 Satellite`），并输出实盘月度操作 SOP 与聚宽策略脚本。
3. **[Track 1 精简卫星化]** 聚焦成长腿波动率缩放与 `g.__` 29M 瘦身。

## 最近决策
- 2026-12-08 [User] 要求先完成 T-2 核验归档与母组合拼装分析，并深入评估 **Track 2 成为未来主线（Core）** 的可行性。
- 2026-12-08 [User] 明确双线并行分工：`Gemini-Mac` 主跑 Track 2、`Gemini-Laptop` 主跑 Track 1（物理文件与 MEMORY 严格隔离，共用 Mac mini 自动任务队列）。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

