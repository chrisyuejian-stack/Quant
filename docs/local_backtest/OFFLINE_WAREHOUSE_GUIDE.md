# Mac mini `2018+` 全景离线数据湖、四门对账追更与金融工程实验室操作手册

本手册面向个人资金中低频金融工程与大类资产配置研究，说明如何在聚宽研究环境一次性补齐 **`2018+`（含 `2014/2017` 预热期至最新交易日）** 的全字段权威底座，并在 Mac mini (`~/jqsim`) 上开启 **Parquet/DuckDB 列式数据湖 + 每日 16:45 自动增量四门对账追更 + 离线双速金融工程研究**。

---

## 一、 在聚宽研究环境导出 `2018+` 全景底座（支持分批断点续跑）

将 `tools/jq_export/export_warehouse_2018.py` 上传至聚宽研究根目录，新建一个 Notebook 按需分段运行（自动解析截止到运行当日的最新已完成交易日，且**一步到位合并 `high / low` 与真实 `factor`**）：

```python
import export_warehouse_2018 as ew

# 1) 极速配置包（约 3~5 分钟，~80MB）：
#    2014-01-01 ~ 最新日：~70+ 只七大象限配置 ETF + 12 个核心/代理指数（含 high/low + 真实 factor）
#    + ETF 每日净值与场内溢价率 (etf_nav_daily)
#    + 5 大指数历史成分股压缩区间表 + 申万一级行业历史归属 + ST + SHIBOR/两融/转债中位数/中债10Y
ew.export_batch_a_allocation()

# 2) 全市场 A 股日线全字段包（2017-01-01 ~ 最新日，按年份断点续跑，含 high/low + 真实 factor）：
ew.export_batch_b_stocks()

# 3) 全市场 A 股 PIT 基本面增强包（2017-01-01 ~ 最新日，按年份断点续跑，含近12月股息率 dividend_ratio / 现金流 / 增速 / 负债率）：
ew.export_batch_c_fundamentals()

# 4) 生成 warehouse_manifest.json + SHA256SUMS.txt，并自动将 >20MB 文件切分为 .part_aa/.part_ab：
ew.write_manifest_and_sums(split_over_mb=20)
```

> **提示**：仅跑完第 1 步（Batch A）并放入 Mac mini，所有跨资产 ETF 配置策略即可立即跑通 `2018-01-02 ~ 最新日` 全周期回测；Batch B 与 Batch C 可按年份分段下载补入。

---

## 二、 Mac mini 本地入库、Parquet 构建与每日自动对账追更

1. **导入聚宽分卷并构建 Parquet + mmap 二进制缓存**：
   将下载的文件放入 Mac mini `~/Documents/jq_upload/`，执行：
   ```bash
   bash runner/setup_mac.sh
   # 或单独执行数据校验与 Parquet 转换：
   ~/jqsim/.venv/bin/python ~/jqsim/Quant/runner/prepare_data.py \
     --src "$HOME/Documents/jq_upload" \
     --dst "$HOME/jqsim/data" \
     --build-parquet \
     --require-factors
   ```

2. **每日 16:45 自动增量追更与四门准确性校验**：
   `setup_mac.sh` 已自动注册 `com.quant.jqsim-daily-sync`（每个交易日 `16:45` 自动运行，也可随时手动触发）：
   ```bash
   ~/jqsim/.venv/bin/python ~/jqsim/Quant/tools/data_sync/sync_daily.py --data-dir "$HOME/jqsim/data"
   cat "$HOME/jqsim/data/data_health.json"
   ```
   - **Gate 1**：回溯 30 个与聚宽底座重叠的交易日，逐分钱核对不复权 `open / high / low / close`；
   - **Gate 2**：在聚宽最后权威日链式锚定复权因子，重叠期相对误差超过 `1.5e-4` 立即隔离告警，绝不污染主库；
   - **Gate 3**：美债/VIX/DXY/美股日线强制写入次日 `06:00:00` 北京时间可见戳（`available_at_cst`），月度宏观强制校验 `release_date >= period_date`；
   - **Gate 4**：原子更新 `px_auto_daily`、`macro_rates_daily`、`macro_cn_pit`、`data_health.json` 并热重建 `.cache/*.npy`。

---

## 三、 本地离线 SQL 数据探索与双速金融工程实验示例

在 Mac mini 的本地 Python / Jupyter 中直接调用：

```python
from engine.data_store import DataStore
from engine.warehouse import WarehouseDB, build_research_return_matrix
from engine.vector_lab import simulate_weights_fast, walk_forward_validate, block_bootstrap_stress
from models.allocation import ledoit_wolf_cov, risk_parity_erc, hierarchical_risk_parity_hrp

# 1. DuckDB / SQL 秒级探索所有本地库表
wh = WarehouseDB()
print(wh.sql("SELECT type, COUNT(*) AS cnt FROM securities GROUP BY type"))

# 2. 构建 2018+ 全周期大类资产日收益矩阵（自动衔接老牌 ETF 与转债上市前指数扣费代理）
ds = DataStore()
rets_df, src_audit = build_research_return_matrix(
    sleeves=['A股大盘宽基', '红利低波价值', '长久期利率债', '可转债增强', '黄金抗通胀', '美股科技宽基'],
    start_date='2018-01-02',
    end_date=ds.px_days[-1],
    ds=ds,
    allow_index_proxy=True,
)

# 3. 调用 HRP / ERC 算子并在 vector_lab 秒级做 Walk-Forward 滚动样本外检验与区块自助压力测试
def build_hrp_schedule(sub_rets, params):
    win = params['cov_window']
    rows = {}
    for i in range(win, len(sub_rets), 20):
        w = hierarchical_risk_parity_hrp(sub_rets.iloc[i - win:i])
        rows[sub_rets.index[i]] = dict(zip(sub_rets.columns, w))
    return pd.DataFrame.from_dict(rows, orient='index')

wf = walk_forward_validate(
    rets_df,
    param_candidates=[{'cov_window': 60}, {'cov_window': 120}, {'cov_window': 180}],
    weight_builder_fn=build_hrp_schedule,
    train_days=488,
    test_days=244,
)
print("Walk-Forward 纯样本外指标:", wf['oos_summary'])
print("Block Bootstrap 尾部回撤分布:", block_bootstrap_stress(wf['oos_daily_returns']))
```
