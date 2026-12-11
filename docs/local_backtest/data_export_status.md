# 离线数据库更新记录（2026-12-11 DeepSeek）

> 记录本轮「丰富数据库」的导出进度、新增脚本与待办，供后续 AI 接手时核对。

## 一、本轮新增导出脚本（`tools/jq_export/`）

| 脚本 | 产出 | 用途 | 状态 |
|---|---|---|---|
| `export_cb_individual.py` | `conbond_basic_info.csv.gz` / `conbond_daily_convert.csv.gz` / `conbond_daily_price.csv.gz` | 可转债**个券**（双低轮动） | ⏳ User 已跑，待上传 Mac mini |
| `export_supplementary.py` | 申万行业指数 / 国债期货 / 商品期货 | 行业因子 / 久期择时 | ⚠️ 申万指数与期货在此聚宽版本不可用/需逐日，已搁置 |
| `export_enrichment.py` | 个股两融 / 股东户数 / 月度宏观 / 风格指数 | 截面因子 / 政体 / 风格 | ⚠️ 仅风格指数成功；其余三项目前聚宽版本无对应表 |

## 二、数据可用性结论（重要）

经实测，**当前聚宽研究环境**的表能力如下：

- ✅ **可用**：`finance.STK_MT_TOTAL`（两融汇总）、`macro.MAC_LEND_RATE`（逆回购）、`macro.MAC_BOND_YIELD_CURVE`（中债收益率曲线）、`bond.CONBOND_BASIC_INFO` / `CONBOND_DAILY_CONVERT` / `CONBOND_DAILY_PRICE`（可转债）、全市场 A 股日线 + PIT 基本面、申万行业归属映射、风格指数（`get_price`）。
- ❌ **不可用**：个股两融 `finance.STK_MT`、股东户数（`get_extras` 不支持）、宏观 `macro.MAC_CPI/PPI/PMI/SOCIAL_FINANCING/MONEY_SUPPLY`、申万行业指数（`get_all_securities(['index'])` 无 801xxx）、国债/商品期货主力连续（`get_dominant_future` 仅返回当日单合约，需逐日循环）。

## 三、待办（User 回 Mac mini 后）

1. 把 `jq_export_cb/` 的 3 个可转债 csv.gz 上传到 `~/jqsim/data/`；
2. 把 `jq_export_enrich/style_index_daily.csv.gz`（风格指数）上传到 `~/jqsim/data/`；
3. 上传后引擎通过 `_find_file` 自动加载可转债三张表；风格指数与两融/宏观的引擎加载逻辑待用到时补。

## 四、当前数据库全景（已有 + 本轮新增）

- Batch A：70+ 配置 ETF + 12 指数 + ETF 净值/溢价 + 成分股 + 申万行业映射 + ST + SHIBOR/两融汇总/转债中位数/中债10Y
- Batch B：全市场 A 股日线（2017+，真实复权）
- Batch C：全市场 A 股 PIT 基本面（16 字段）
- Phase 3：REITs / 全球 QDII / 细分债梯 / 中债 1Y-30Y 收益率曲线
- 本轮：可转债个券三张表 + 风格指数
