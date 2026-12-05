---
name: etf-share-data-sources
description: 上交所/深交所ETF每日份额接口，用于估算国家队宽基ETF净申购
metadata: 
  node_type: memory
  type: reference
  originSessionId: 74f9c780-b12a-40e1-9c3f-08830ff1141b
---

**上交所ETF规模日报**：`GET http://query.sse.com.cn/commonQuery.do`，参数 `sqlId=COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L&STAT_DATE=YYYY-MM-DD&isPagination=true&pageHelp.pageSize=2000`；返回 `result[].SEC_CODE/SEC_NAME/TOT_VOL`（万份），单日全量约920只，可回溯历史日期。

**深交所基金规模**：`GET https://fund.szse.cn/api/report/ShowReport/data?SHOWTYPE=JSON&CATALOGID=fund_jjgm&TABKEY=tab1&txtDm=159919&txtStart=2026-10-09&txtEnd=2026-11-12&PAGESIZE=20&PAGENO=1`；返回 `data[].size_date/current_size`（万份），每日一条，每页20条需翻页。深交所另有 `CATALOGID=1000_lf&selectJjlb=ETF` 基金列表（含当前规模 dqgm）。

**ETF日K**：腾讯 `https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh510300,day,,,80,qfq`（字段：日期/开/收/高/低/量）。

**估算口径**：日净申购(亿元)=Δ份额(万份)×1e4×当日收盘价/1e8；区间加总。已用媒体披露校验（510310 10/15 +187.9亿 vs 188.03亿；510300 10/16 +130.0亿 vs 130.17亿）。

**Why:** 东财 push2his 被代理拦截、天天基金无日度份额，交易所接口是唯一稳定的日度来源。

**How to apply:** 做ETF资金流/国家队追踪时直接复用；注意份额变化含全部投资者、非官方国家队数据；深交所T+1确认；排查份额拆分/折算。相关快照见 [[national-team-etf-flow-2026-11]]。
