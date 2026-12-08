# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Mac]

## 当前主导
- **Gemini-Mac**（2026-12-08 确认 Mac mini `2018+` 七象限全景数据仓升级就绪（`files_count: 33`, `online: true`），按 User 指令**主攻 Track 2**，已创建五象限全天候 `all_weather_erc_v3.py` 与全球双动量 `global_dual_mom_v1.py`，派发 **Track 2 Round 2 八项跨周期 A/B 矩阵（`2018-01-02 ~ 2026-11-30` 九年全周期 + `2023~2026` V2.19 同期母组合拼装）**；Track 1 二轮精调暂缓，待 Track 2 定向后主动提醒 User 复做）。上一任：Gemini-Laptop。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Mac] **完成方案 A + 方案 B 全链路提速与防离线架构升级（待 Mac mini 重跑一遍 `setup_mac.sh` 生效）**：
  - **方案 A（远程 + 本机全链路提速）**：`mac_runner.py --loop 3` + `launchd KeepAlive` 常驻、独立 12s 心跳线程与 GitHub 彻底解耦（永不因 GitHub TLS 断流误判离线）、Cloudflare `/heartbeat` 返回 `pending_jobs` 快车道（<=5s 领任务）、两段式并发上传 R2（4 轻量 JSON 并发传完即 `complete_job('done')`，原始 CSV/log 后台异步补传）、Worker `detailMany()` 消除 N+1 查询 + `syncGitHub` 自动治愈卡死在 `uploading` 的任务、`App.tsx` 防重叠可见性感知轮询；
  - **方案 B（Mac mini 5ms 零延迟本地工作台）**：新增 `runner/local_hub.py`（纯标准库，监听 `:8787` 同时支持本机 `127.0.0.1:8787` 与家里 Wi-Fi 局域网直连），直托管 `web/dist` 并直连 `~/jqsim/local_queue` 与 `runs/`，`setup_mac.sh` 一键安装常驻。
- 2026-12-08 [Gemini-Mac] **派发 Track 2 Round 2 全景跨周期 A/B 矩阵（8 项，PR #38 已合入，Mac mini 正在执行）**：
  - **9 年全周期（`2018-01-02 ~ 2026-11-30`, 10万实盘整手口径）**：
    - `t2r2_1_erc_full`（五象限正交 Spinu ERC：A股宽基/老牌红利510880/10Y国债511260/黄金518880/美股QDII + 溢价熔断）
    - `t2r2_2_hrp_full`（单变量切 HRP 分层风险平价）
    - `t2r2_3_erc_vol6`（单变量启用 6% 无杠杆目标波动率 + 银华日利）
    - `t2r2_4_erc_trend120`（单变量叠加 120d 趋势过滤切 10Y 国债）
    - `t2r2_5_gdm_top3`（课题 002 全球跨市场双动量 Top3, 60/120d + 绝对动量切国债安全港）
    - `t2r2_6_gdm_top2`（全球双动量集中版 Top2, 纯 120d）
  - **V2.19 同期对齐（`2023-01-03 ~ 2026-08-14`, 组合拼装专用）**：
    - `t2r2_7_erc_v219win`（五象限 ERC 同期）、`t2r2_8_gdm_v219win`（全球双动量 Top3 同期）。
- 2026-12-08 [Gemini-Laptop] **Mac mini `2018+` 全景数据湖 + 腾讯前复权每日四门对账追更已全部落地（PR #33 / #36 / #37 已合入，`files_count: 33` 在线运行）**。
- 2026-12-08 [Gemini-Mac] **双线 Round 1（10 项全样本）与 Mac mini TLS 断连加固（PR #34 / #35）已全部跑完汇总**。

## 进行中的运行（runs）
- 进行中队列（Track 2 Round 2, 8 项）：`2026-12-08_t2r2_{1..8}_*`（预计 Mac mini ~30 秒内全部完成并推送至 `origin/runner-results`）。
- 已完成基线：
  - V2.19 真实复权因子校准：`2026-12-08_001_v219_full_factor_reconcile`（`+86.11% / -18.36%`, `factor_overlay="full"`）；
  - 双线 Round 1 十项：`2026-12-08_ab_t1_{0,a,b,c,d,e}_*` + `2026-12-08_ab_t2_{0,a,b,c}_*`（均 `done`）。

## 接下来的队列（按优先级）
1. **[汇总 Track 2 Round 2 九年跨政体结果 & 母组合拼装]** 拉取 `origin/runner-results` 汇总 2018 / 2019–2020 / 2021–2023 / 2024–2026H1 / 2026H2（含模拟盘同期）表现、子腿 Euler RC% 与 QDII 溢价熔断效果；并在组合拼装器实测 Track 2 胜出策略 × Track 1 V2.19 母组合。
2. **[Track 2 参数高原扫描 + 课题 003（宏观 ERP 股债逆周期倾斜）]** 对胜出 Track 2 骨架做 1D/2D 参数高原防过拟合检验，并用 `macro_erp_valuation` + `erp_regime_tilt` 开发课题 003。
3. **[提醒 User 回归 Track 1 二轮精调（按 User 嘱托延后）]** 待 Track 2 方向锁定后，提醒 User 启动 Track 1：成长腿波动率缩放、3~5 日短冷却高原扫描、10Y 国债替代 15% 高相关转债、跨腿先卖后买与 `g.__` 29M pickle 瘦身。

## 最近决策
- 2026-12-08 [User] 确认 Mac mini `2018+` 全景数据库已丰富完成；指令**立即专注推进 Track 2**，Track 1 后续优化待之后提醒复做。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

