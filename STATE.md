# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-11 [Codex]

## 当前主导
- **Codex（影子模拟盘两层健康监测重构）**：已在 `refactor/paper-health-two-layer-monitor` 完成运维风控硬状态与市场晴雨表分离；仅报错/回撤红黄线/数据异常/预演失败/主动目标超顶改变灯色和分数，负短期夏普与被动漂移只提示。版本先验显式配置，新增因果DR/60日波动比/有效期内溢价/自身成交额倍率及先验CUSUM，前端六卡与双状态独立显示，兼容旧字段；冻结策略完全未改。指定四组验收 **73 passed**，Web `tsc --noEmit && vite build` 通过。典型Safe `+4.27% / DD -3.62% / 60D Shp -0.6` 验收为绿色100分；旧持久化快照需重算后呈现新规则。未经外部交叉代码复核；下一步合并后由Mac重算模拟盘快照并核对实盘数据覆盖提示。
- **Gemini-Mac（100% 脱离聚宽模拟盘全闭环：公网官方 `unit_nav` 同步 + 下个交易日 09:30 调仓指令单 + Mac mini 本地 GUI 自动更新）**：
  - **PR #150（已合并 `d6b3042`）**：修复 `runner/paper_runner.py` 默认数据目录（`~/jqsim/data/jq` → `~/jqsim/data`）并增加 `resolve_data_dir()` 防呆，Mac mini 10万模拟盘已全量验证通过（`factor_overlay=full`，截至 `2026-12-11`：`V1.2.1 Agg` `¥106,050.16 / +6.05% / DD -5.71% / 健康 100 / 拥挤 32.2%`；`V1.2.1 Safe` `¥104,265.67 / +4.27% / DD -3.62% / 警戒 88 / 拥挤 36.5%`）。
  - **PR #151（已合并 `cf49083`）**：彻底根治 Mac mini 本地 GUI（`http://127.0.0.1:8787`）不自动更新问题（独立 `LocalHubSelfUpdater` 15 秒轮询 + 跨进程 `web_build.lock` + 补齐 Homebrew/nvm/conda/volta `PATH` + 守护 `mac_runner.py` 重启前等待前端构建完成），并完整补齐本地 `/api/paper/*` 代理与 30ms 腾讯盘中直连行情。
  - **PR #152（已合并 `75e5074`）**：公网免费 ETF/QDII 官方净值同步 + 下个交易日 09:30 预估调仓指令单 + 每日 16:45/21:30 双时点自动刷新。
  - **PR #153（Grok 红队独立审计 `b43d5d4`）**：[`review_grok_pr152_jq_independent.md`](docs/strategy_audit/review_grok_pr152_jq_independent.md) 精准抓出 2 项 P0（法定节假日次日日历、T 日涨跌停/停牌/跳空状态沿用）、7 项 P1（周期桶退化、空净值静默、QDII 滞后掩盖、无重叠放行/日期错位、复权软容差无告警、并发 `.npy` 无锁读写、前端过期/拒单防呆）与 7 项 P2。
  - **PR #154（本轮全闭环修复，全部 P0 + P1 + P2）**：
    1. **P0-1 & P1-1**：新增 [`engine/cn_calendar.py`](engine/cn_calendar.py) 内置上交所/国务院 **2025–2027 官方法定节假日表** + 完整周/月交易日桶，超期自动标记 `calendar_verified=False` 并拦截周期误触发与复制；
    2. **P0-2 & P2-2/P2-3/P2-6**：`preview_close` 按 T 日收盘价重算次日理论涨跌停价与 `day_open`（杜绝 T 日涨跌停误杀次日委托），记录被拒委托（`rejected_orders`）与单券 `t_day_paused/limit_up/limit_down/odd_lot` 警示，明确区分成交后权重与策略理论目标权重、精确显示零股手数；
    3. **P1-2 ~ P1-6 & P2-4/P2-5/P2-7**：`sync_daily.py` 补全东财分页、AkShare 严格列名、`acc_nav=NaN`、零重叠标记 `unverified`、未来日/倒退/1 日错位检测、空净值强制降级隔离、境内/QDII 净值日期分列与 `16:45 初稿 / 21:30 终稿` 区分、`6e-4..1.5e-3` 复权软容差告警，并将 `etf_nav_auto_daily` 加入 `WarehouseDB.SINGLE_TABLES`；`DataStore` 缓存改为 `tmp+os.replace` 原子写，全链路接入跨进程 `fcntl.flock` 消除 21:30 与 `mac_runner` 并发竞态；
    4. **P1-7 & P2-1**：前端 [`PaperView.tsx`](web/src/components/PaperView.tsx) 对过期/未校验日历/数据源降级自动禁用一键复制，有委托被拒时绝不显示绿色 `HOLD`，且预演异常自动降级健康分。
  - **前期里程碑**：PR #136（根治 Worker GitHub API 限流）、PR #137/#138（实时影子模拟盘 V2：10万本金 + 严格因果健康度/拥挤度监测 + 完整增删改）、PR #134/#135（三方盲审全闭环定稿 `TriLeg ETF V1.2.1 Safe & Agg`）。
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
- 2026-12-13 [Gemini-Laptop] **【双新正交进攻课题并行启动：课题 009（方案二高弹性主题/成长 ETF 进攻桶）+ 课题 010（双低可转债个券轮动）+ 引擎原生可转债撮合补齐】**：
  - **引擎补齐（零回归）**：`engine/data_store.py` 在存在 `conbond_daily_price` 时自动并入交易行情面板并建 O(1) 按日索引；`engine/jq_compat.py` 新增 A 股可转债个券（`110/111/113/118/123/127/128`）原生 **10 张/手、T+0、零印花税** 撮合与 O(1) 单日查询加速（股票/ETF 100 股规则零改动）；
  - **课题 009（方案二）**：新建 `track2_research/ideas/009_theme_growth_etf_sleeve/theme_growth_etf_v1.py`（纯 A 股主流行业+成长宽基 ETF、零个股零 REITs、`stagger_50_50` 消相位运气、闲置仅泊短融 `511360`/货币 `511880`），已派发 7 项弹性前沿/5万小桶/2x成本回测（`2017~2025`, 2026 封存）；
  - **课题 010（双低转债）**：新建 `track2_research/ideas/010_conbond_double_low/conbond_double_low_v1.py`（到期/强赎/违约防雷、排名缓冲控换手、自动检测缺表降级提示），已派发 7 项单变量消融回测（`2018~2025`, 2026 封存；若 Mac mini 尚未上传 `jq_export_cb/` 会清晰输出 `[CB_DATA_MISSING]` 提示）。
- 2026-12-11 [User / Gemini-Mac] **【100% 脱离聚宽的实时影子模拟盘】**：PR #152–#156 已合并，待 Mac mini 跑一次 `setup_mac.sh && sync_daily.py && paper_runner.py` 生效新两层健康规则与 `16:45 + 21:30` 双时点自动同步。
- 2026-12-09 [User / Gemini-Mac] **【三方盲审全闭环最终定稿 `V1.2.1` 三档实盘直贴版】**：`V1.2.1 Safe`（10年 `+8.16%/-4.22%/10/10全正`）与 `V1.2.1 Agg`（10年 `+9.95%/-6.07%/9/10`）保持只读冻结。
- 2026-12-09 [Antigravity] **Quant Research Factory Wave 29 饱和休眠（968 项，`FACTORY_PAUSED`）** 保持休眠（详见 [`saturation_pause_w29.md`](docs/research_factory/reports/saturation_pause_w29.md)）。

## 进行中的运行（runs）
- **课题 009（方案二高弹性主题/成长 ETF 进攻桶，`2017~2025`，2026 封存，Mac mini 执行中）**：`2026-12-13_t009_01..07`（7 项：均衡22%控波 / Top2不封波 / 18%控波 / 周频滞回 / 纯19行业 / 5万小桶 / 2x成本）。
- **课题 010（双低可转债个券轮动，`2018~2025`，2026 封存，Mac mini 执行中）**：`2026-12-13_t010_01..07`（7 项：经典Top15 / 集中Top10 / 偏股低溢价 / 偏债低价 / 周频缓冲 / ≤10亿小盘 / 40bp 2x成本）。

## 接下来的队列（按优先级）
1. **[验收课题 009 与课题 010 全部 14 项结果]** 实算课题 009 与 `V1.2.1 Safe/Agg` 做 **80/20 拼装**后的牛市弹性提升与熊市回撤边界；验收课题 010 双低可转债结果（若 Mac mini 尚未上传 `jq_export_cb/` 则提示 User 上传后秒重跑）。
2. **[Mac mini 激活 16:45 + 21:30 双时点独立同步与新健康规则快照]** 在 Mac mini 上执行 `setup_mac.sh` 并跑一遍 `sync_daily.py && paper_runner.py`。
3. **[按需专项重启（唤醒工厂条件）]** 自动化工厂继续保持 `FACTORY_PAUSED` 休眠，待新课题定向验证后再定夺。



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

