# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-13 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop（课题 010 可转债个券双低实测全链路 + 引擎/Runner 热重载闭环）**：已完成 `t010_probe_schema` 根因定位、PR #159 引擎可转债纯数字代码归一化（`123035 + XSHE → 123035.XSHE` + 零量停牌防呆 + `cb_canon_v2` 缓存重建）及 `mac_runner.py` `HEAD:engine` 源码监听热重启；并派发 **课题 010 真 8 年双低转债 7 项测试矩阵（`2026-12-13_t010_v11_01..07`，`2018-01-02 ~ 2025-12-31`，2026 封存）**。此前 User 已在 Mac mini 执行完毕 `setup_mac.sh && sync_daily.py && paper_runner.py` 激活新两层健康规则与双时点同步。
- **上一棒 Codex（影子模拟盘两层健康监测重构，PR #156 已合并）**：完成运维风控硬状态与市场晴雨表分离（73 passed，冻结策略完全未改）。
- **上一棒 Gemini-Mac（100% 脱离聚宽模拟盘全闭环，PR #150–#154 已合并）**：公网官方 `unit_nav` 同步 + 次日 09:30 预估调仓指令单 + 法定节假日日历 + Mac mini 本地 GUI 自动更新；并完成 `TriLeg ETF V1.2.1 Safe & Agg` 三方盲审定稿。
- **上一棒 DeepSeek（S5/S7 独立化证伪 + 转向可转债个券研究）**：完成 V1.2.1 Safe/Agg 坏政体压测与 2026 盲测开箱审阅（PR #139/#140/#142），S5/S7 独立化 30 项压测后证伪（见 [`review_deepseek_s5s7_standalone_falsified.md`](docs/strategy_audit/review_deepseek_s5s7_standalone_falsified.md)），转向可转债个券双低方向（导出脚本 [`export_cb_individual.py`](tools/jq_export/export_cb_individual.py)）。
- **上一棒 Antigravity**：已完成 Quant Research Factory **Wave 29 全量收割（48/48，累计 968 项，零报错零淘汰）** 并触发 `dry_streak=3/3` 饱和熔断自动休眠（[`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop` / `Antigravity`（双 Gemini 与云端无缝接力，全靠 `STATE.md` 与 GitHub 实时同步）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md`、双盲引擎审计、策略红队盲审及 `review_grok_v12_safe_agg.md` PR #131）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计、多轮策略红队及 `review_gpt_v12_safe_agg.md` PR #133）
  - `DeepSeek`（已完成 `review_deepseek_trileg_v11_2026-12-10.md`、`review_deepseek_v12_safe_agg.md` PR #132 与 S5/S7 证伪）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与 100% 脱离聚宽的实盘影子模拟盘工作站。

## 进行中
- 2026-12-13 [Gemini-Laptop] **【课题 010（可转债个券双低轮动）根因闭环 + 8 年 7 项矩阵开跑】**：
  - 探针 `t010_probe_schema` 确认 Mac mini 已具备全量可转债三表（`conbond_basic_info` 1,119 只、`conbond_daily_price` 545 只/日、`conbond_daily_convert` 468 只/日），定位 `tradable_n=0` 为两项根因：① 聚宽 `code` 为裸整数（`123035` + `exchange_code='XSHE'`）；② `mac_runner.py` 此前未监听 `HEAD:engine` 导致沿用旧引擎；
  - PR #159 完成引擎 `_canon_cb_codes()` 归一化 + 零量停牌防呆 + `cb_canon_v2` 缓存重建 + `mac_runner.py` `HEAD:engine` 队列前热重启；两段式派发确保 Mac mini 先完成热重启加载新引擎，再由本 PR 派发 `2026-12-13_t010_v11_01..07`（`conbond_double_low_v1.1.py`, `2018-01-02 ~ 2025-12-31`, 25万, `000300.XSHG` 基准, 2026 封存）。
- 2026-12-13 [Gemini-Laptop] **【课题 009（方案二：独立高弹性主题 ETF 进攻桶）7/7 验收完结并证伪】**：`80% Safe/Agg + 20% 主题桶` 全维度被 `100% V1.2.1 Agg` 与 `V1.2 0/50/50` 帕累托碾压（`corr=0.69~0.72`），正式否决。
- 2026-12-13 [User] **【100% 脱离聚宽的实时影子模拟盘】**：Mac mini 已跑完 `setup_mac.sh && sync_daily.py && paper_runner.py`，新两层健康规则与 `16:45 + 21:30` 双时点自动同步已上线。
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：`V1.2.1 Safe`（10年 `+8.16%/-4.22%/10/10全正`）与 `V1.2.1 Agg`（10年 `+9.95%/-6.07%/9/10`）保持只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- **课题 010 真 8 年双低转债 7 项矩阵**：`2026-12-13_t010_v11_01..07`（`conbond_double_low_v1.1.py`, `2018-01-02 ~ 2025-12-31`, 25万, 2026 封存）。

## 接下来的队列（按优先级）
1. **[收割课题 010 `t010_v11_01..07` 7 项 8 年双低转债实测并做 `80/20` 真日频拼装检验]** 核验 10 张/手真实成交与 `[CB_DIAG]` `tradable_n > 150`，拉取 R2 曲线做 `80% V1.2.1 Safe/Agg + 20% 双低转债` 的精确日频拼装（重点对比 `2019/2020/2024/2025` 牛市弹性与 `2018/2022/2023` 熊市防御），给出是否晋级实盘的硬核裁决。
2. **[核验影子模拟盘新快照状态]** 检查 Mac mini 刚刷新的 `V1.2.1 Safe/Agg` 模拟盘两层健康分与次日 09:30 预估调仓指令单展示。



## 最近决策
- 2026-12-11 [DeepSeek] **S5/S7 独立化证伪**：把 S5(20日反转)+S7(低换手) 从卫星腿独立成纯选股策略后，2017-2025 全样本大幅亏损（baseline -41.87%、纯反转 -49.81%、纯低换手 -14.35%，均跑输中证1000 -10.55%），确认二者是「base 因子+卫星上下文里的增量小因子」而非可独立部署 alpha；停止独立化自动化，转向可转债个券双低（待 User 在聚宽跑 `export_cb_individual.py` 导出个券数据）。
- 2026-12-08 [User] 要求先完成 T-2 核验归档与母组合拼装分析，并深入评估 **Track 2 成为未来主线（Core）** 的可行性。
- 2026-12-08 [User] 明确双线并行分工：`Gemini-Mac` 主跑 Track 2、`Gemini-Laptop` 主跑 Track 1（物理文件与 MEMORY 严格隔离，共用 Mac mini 自动任务队列）。
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。

