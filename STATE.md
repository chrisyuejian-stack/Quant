# STATE — 当前进度与交接入口

> 任何 AI 接手时先读这里。接管：`git fetch origin '+refs/heads/*:refs/remotes/origin/*' && git pull` → 读本文件 → 把“当前主导”改成自己 → 提交 → 继续。
> 更新规则见 `AGENTS.md` 第 3 节。最后更新：2026-12-08 [Gemini-Laptop]

## 当前主导
- **Gemini-Laptop**（2026-12-08 接管推进 **Mac mini `2018+` 全景离线数据湖、四门对账自动追更体系与金融工程配置算子库**：统一聚宽 `2014/2017~最新` 全字段 `high/low` + ETF 净值折溢价 + 多指数成分/申万行业 + 基本面红利现金流导出器、`DataStore` Parquet/DuckDB/mmap 三层底座与 T+0 规则完善、本地每日自动增量四门对账同步器 `tools/data_sync/`、以及纯向量化金融工程算子库 `models/allocation/` 与 `engine/vector_lab.py`）。上一任：Gemini-Mac。
- **协作者配置**：
  - `Gemini-Mac` / `Gemini-Laptop`（双 Gemini 账号交替办公，靠 GitHub + `STATE.md` 零失忆接力）
  - `Grok (Cursor)`（已完成 `docs/web_gui/review_grok_v1.md` 与双盲引擎审计 `docs/engine_audit/review_grok_engine.md`）
  - `GPT (Codex)`（已完成 M1 `worker/`、双盲引擎审计 `review_gpt_engine.md` 及 A~F 汇合修复 PR #25）
  - `Claude`（额度恢复后可随时接回）

## 一句话目标
在 Mac mini 无 AI 自主回测执行器基础上，建设面向**个人资金中低频金融工程与大类资产配置（Allocation-First）**的 Cloudflare 线上量化研究平台 + Mac mini `2018+` 全景离线数据仓与金融工程研究工作站。

## 进行中
- 2026-12-08 [Gemini-Laptop] **落地 Mac mini `2018+` 完整离线数据湖、四门对账每日自动追更与金融工程模型库（见 `docs/local_backtest/OFFLINE_WAREHOUSE_GUIDE.md`）**：
  - **工程包 1（聚宽 `2018+` 全景一步到位导出器 `tools/jq_export/export_warehouse_2018.py`）**：动态对齐至运行当日最新收盘日；Batch A（`2014~最新` ~70+ 只七大象限配置 ETF + 12 个核心/代理指数，一步合并 `high/low` + 真实 `factor` + ETF `unit_nav/acc_nav/溢价率` + 5 大指数历史成分压缩区间 + 申万一级行业历史归属 + ST + 宏观转债）；Batch B（`2017~最新` 全市场 A 股含 `high/low` + 真实 `factor`）；Batch C（`2017~最新` 17 列 PIT 基本面含近 12 月股息率 `dividend_ratio`/现金流/成长增速/负债率）+ `warehouse_manifest.json` SHA256 认证与 20MB 自动分卷。
  - **工程包 2（Parquet/DuckDB 数据湖与四门对账追更 `engine/data_store.py`、`engine/warehouse.py`、`tools/data_sync/sync_daily.py`）**：`DataStore` 升级 Schema v3（支持 `high/low` 前后复权、Parquet/CSV 透明读取、多指数成分区间与申万行业、`get_extras` 净值/溢价率、完整交易所 T+0 品种识别）；`WarehouseDB` 提供零运维 `DuckDB/SQLite` SQL 分析与 `2018+` 子腿生命周期/指数扣费代理矩阵；`sync_daily.py`（已接入 `setup_mac.sh` 每日 `16:45` `launchd`）执行 30 日重叠原价核对、复权因子链式锚定、跨时区 `available_at_cst` 与宏观 `release_date` 防未来函数四门校验并生成 `data_health.json`。
  - **工程包 3（纯向量化金融工程配置算子与双速实验室 `models/allocation/` + `engine/vector_lab.py`）**：内置 Ledoit-Wolf 收缩协方差、EWMA 协方差、Spinu 精确 ERC 风险平价、López de Prado 分层风险平价（HRP）、无杠杆目标波动率缩放、ERP 股债逆周期倾斜、双重动量、偏离带低换手缓冲（含现金流入免卖再平衡）、QDII 高溢价熔断器，以及秒级 2D 高原扫描、Walk-Forward 滚动样本外验证与循环区块自助法尾部压力测试（55 项 Python 测试全绿）。
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 3（P2-1 全景场内配置数据底座 + 宏观定价锚 + 首个 Track 2 全天候策略，PR #32 已合入）**。
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 2（P2-4 防过拟合 1D/2D 参数高原扫描，PR #31 已合入部署）**。
- 2026-12-08 [Gemini-Mac] **落地 Phase 2 Slice 1（P2-2 组合风险工程与持有体感 + P2-3 多策略组合拼装器，PR #30 已合入部署）**。
- 2026-12-08 [Gemini-Mac] **Mac mini 真实复权因子全样本校准验收完成**：`2026-12-08_001_v219_full_factor_reconcile`（14.76s，`factor_overlay="full"`）总收益 `+86.11%` vs 聚宽官方 `+85.74%`（`+0.37pp`）、6 路信号 `176/176` 全零误差、日收益相关 `0.9915`，已记入 `track1_live/MEMORY.md`。
- 2026-12-07 [Gemini-Laptop] **落地 Phase 1 平台解耦与通用化底座（PR #27 已合入，`docs/platform_roadmap.md` Phase 1 全部交付）**。

## 进行中的运行（runs）
- 真实复权因子全样本校准基线：`2026-12-08_001_v219_full_factor_reconcile`（`done`，`+86.11%`，`max_dd -18.36%`，`factor_overlay="full"`，已推至 `origin/runner-results`）。

## 接下来的队列（按优先级）
1. **[User 在聚宽运行 `export_warehouse_2018.py` 补齐 `2018+` 全景底座]** 按 `docs/local_backtest/OFFLINE_WAREHOUSE_GUIDE.md` 先跑 `export_batch_a_allocation()`（5 分钟激活 `2018~今天` 全景 ETF/宏观回测），再按年份断点跑完 `Batch B / C`，放入 Mac mini `~/Documents/jq_upload/` 执行 `bash runner/setup_mac.sh` 即可开启 Parquet 列式仓与每日 `16:45` 自动对账追更。
2. **[Track 1 V2.19 单变量 A/B 优化 & 2D 参数高原扫描]** 依托线上 1D/2D 参数高原扫描与本地 `2018+` 跨周期底座，系统检验 V2.19 四大改进项（① 确认延迟卡档修复、② 跨腿先卖后买消除 32 笔废单、③ 熔断跟踪漏洞修复、④ 成长腿弱动量门槛）。
3. **[Track 2 多资产配置与金融工程深度研究]** 基于 `models/allocation/`（HRP / ERC / ERP 逆周期倾斜 / QDII 溢价保护 / 低换手偏离带）与 `engine/vector_lab.py`（Walk-Forward 样本外检验），在 `2018~最新` 9 年多政体周期上构建与验证新一代个人资金配置策略。

## 最近决策
- 2026-12-07 [User] 明确平台战略边界：**坚决不做日内、高频及重衍生品套利**，专注个人投资者管理自有资金的**中低频金融工程与大类资产配置（Allocation）**超额；确立平台从“单策略调试器”向“通用配置研究平台”演进的 Phase 1/2 路线（见 `docs/platform_roadmap.md`）。
- 2026-12-07 [User] 要求线上终端做成全平台可安装 PWA，并全面审计与重构手机端关键功能（按钮热区、胶囊底栏、卡片流、月度热力图、券商风交割单、底部抽屉等），已通过 PR #23 上线。
- 2026-12-07 [User] 明确当前不需要 Cloudflare Access（保持 `ACCESS_ENFORCE = "0"` 免拦截直连），未来最多只需要一套内置轻量用户名/密码登录系统；UI 确立为极客科技感深色终端风格，图表支持叠加 1 个国内或国际参考指数。
- 2026-12-07 [Grok] v1 线上 GUI 审查简报见 `docs/web_gui/review_grok_v1.md`（已由 `Gemini-Laptop` 通过 PR #14~#17 全部落地）。
- 2026-12-06 [User] 定稿 Cloudflare 线上回测 GUI：域名 `quant.chrisyuejian.app`、Workers Paid $5（100% 回测算力留 Mac mini 本地）、全自动 GitHub Actions 合并与部署、开工暗号“我是陈”。

## 环境事实
- 仓库 `chrisyuejian-stack/Quant`（公开），`main` 已启用 GitHub Actions 自动合并与 Cloudflare 自动部署。
- 线上 GUI 地址：`https://quant.chrisyuejian.app`；Mac mini 工作台：`~/jqsim`（`launchd` 每 30 秒自动同步 `origin/main` 最新 `engine/` 代码并在本地运行回测）；结果分支：`runner-results`（仅 `MacRunner` 可写）。
