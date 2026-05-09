# finance-data-retrieval API 映射表

## 一、公司基础信息

| 分析场景 | API接口名 | 关键参数 | 关键字段 |
|---------|----------|---------|---------|
| 查询股票基本信息 | `stock_basic` | ts_code / name | ts_code, name, industry, list_date, market |
| 查询公司高管信息 | `stk_managers` | ts_code | name, title, edu, ann_date |
| 查询大股东持股 | `top10_holders` | ts_code, period | holder_name, hold_amount, hold_ratio |
| 查询十大流通股东 | `top10_floatholders` | ts_code, period | holder_name, hold_amount |
| 查询股东人数 | `stk_holdernumber` | ts_code | holder_num |
| 查询公司公告 | `anns` | ts_code, ann_type | title, pub_time, url |

## 二、财务报表数据

| 分析场景 | API接口名 | 关键参数 | 关键字段 |
|---------|----------|---------|---------|
| 利润表（年报/季报） | `income` | ts_code, start_date, end_date, period | revenue, total_cogs, operate_profit, n_income, ebitda |
| 资产负债表 | `balancesheet` | ts_code, start_date, end_date | total_assets, total_liab, total_hldr_eqy_exc_min_int, money_cap, accounts_receiv, inventories |
| 现金流量表 | `cashflow` | ts_code, start_date, end_date | n_cashflow_act, n_cashflow_inv_act, n_cashflow_fnc_act, capex |
| 财务关键指标 | `fina_indicator` | ts_code, start_date, end_date | roe, roa, grossprofit_margin, netprofit_margin, debt_to_assets, current_ratio, quick_ratio, inv_turn, ar_turn |
| 业绩快报 | `express` | ts_code, start_date, end_date | revenue, operate_profit, total_profit, n_income |
| 业绩预告 | `forecast` | ts_code, start_date, end_date | type, p_change_min, p_change_max, net_profit_min |

## 三、估值与市场数据

| 分析场景 | API接口名 | 关键参数 | 关键字段 |
|---------|----------|---------|---------|
| 每日估值指标 | `daily_basic` | ts_code, start_date, end_date | pe, pe_ttm, pb, ps, ps_ttm, dv_ratio, dv_ttm, total_mv, circ_mv |
| 日线行情 | `daily` | ts_code, start_date, end_date | open, high, low, close, vol, amount |
| 复权行情 | `pro_bar` | ts_code, adj='qfq', start_date, end_date | close（前复权） |
| 指数成分权重 | `index_weight` | index_code, start_date, end_date | con_code, weight |

## 四、行业与宏观数据

| 分析场景 | API接口名 | 关键参数 | 关键字段 |
|---------|----------|---------|---------|
| 申万行业分类 | `index_classify` | level='L1'/'L2'/'L3' | index_code, industry_name |
| 行业成分股 | `index_member` | index_code | con_code, con_name |
| GDP数据 | `cn_gdp` | start_q, end_q | gdp, gdp_yoy |
| CPI数据 | `cn_cpi` | start_m, end_m | nt_val, nt_yoy |
| PPI数据 | `cn_ppi` | start_m, end_m | ppi_yoy |
| PMI制造业 | `cn_pmi` | start_m, end_m | pmi010000 |
| 社融数据 | `sf_month` | start_m, end_m | total_add |

## 五、股权与并购数据

| 分析场景 | API接口名 | 关键参数 | 关键字段 |
|---------|----------|---------|---------|
| 大宗交易 | `block_trade` | ts_code, start_date, end_date | price, vol, buyer |
| 股权质押 | `pledge_detail` | ts_code | holder_name, pledge_amount, pledge_ratio |
| 重大合同 | `major_news` | ts_code | title, pub_time |
| IPO信息 | `new_share` | start_date, end_date | ipo_date, issue_price, amount, total_mv |

## 六、常用参数格式说明

```
ts_code:    股票代码带交易所后缀，如 "600519.SH"（上交所）、"000858.SZ"（深交所）、
            "00700.HK"（港交所）、"AAPL"（美股）
start_date: 开始日期，格式 "YYYYMMDD"，如 "20200101"
end_date:   结束日期，格式 "YYYYMMDD"，如 "20241231"
period:     报告期，格式 "YYYYMMDD"，季报为 "20240331"/"20240630"/"20240930"/"20241231"
```

## 七、5年财务数据常用查询时间范围

```
start_date: "20200101"
end_date:   "20241231"  （或当前年份末）
```

对于季度财务数据，period参数使用年报：
- 2020年报：period = "20201231"
- 2021年报：period = "20211231"
- 2022年报：period = "20221231"
- 2023年报：period = "20231231"
- 2024年报：period = "20241231"

## 八、行业竞争对手查询流程

```
Step 1: 用 stock_basic 查询目标公司的 industry 字段（行业名称）
Step 2: 用 index_classify 找到对应的申万行业代码
Step 3: 用 index_member 获取行业成分股列表
Step 4: 批量查询 daily_basic 获取市值，筛选同量级公司（目标公司市值0.3x-3x）
Step 5: 批量查询 fina_indicator 获取ROE、毛利率等核心指标进行对比
```

## 九、监管处罚查询方法

finance-data-retrieval 暂不直接提供监管处罚数据，建议：
1. 用 `neodata-financial-search` 搜索 "[公司名] 行政处罚 监管"
2. 用 `anns` 接口搜索公司公告中的风险提示类公告（ann_type = "风险提示"）
3. 补充 WebSearch 搜索 "[公司名] 证监会 行政处罚 问询函"
