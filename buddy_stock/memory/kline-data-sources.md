---
name: kline-data-sources
description: 历史日K数据源与腾讯WAF限流应对——A股/ETF/北交所走新浪(不复权)，港股/汇率/指数走腾讯kline/kline；fqkline高频请求会被腾讯WAF临时封IP
metadata: 
  node_type: memory
  type: reference
  originSessionId: 33e021bd-aee1-4ce8-ac6b-9633c8ab748e
---

抓取历史日K（2026-11-20 实测，`stock_platform/build_trade_analytics.py` 使用）：

- **A股/ETF/北交所（6位代码）→ 新浪**：`https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=sz000063&scale=240&ma=no&datalen=520`，返回 JSON 数组（day/open/high/low/close/volume），**不复权**，`sz/sh/bj` 前缀均支持（含 `sh000001` 指数），520 条约覆盖 2 年，速度 0.06–1s/只。
- **港股（5位代码）/港币汇率 → 腾讯**：`https://proxy.finance.qq.com/ifzqgtimg/appstock/app/kline/kline?param=hk01810,day,2025-12-01,2026-11-20,640`（不复权）；前复权用 `/appstock/app/fqkline/get?param=...,640,qfq`；汇率用 `whHKDCNY`。备用域名 `https://web.ifzq.gtimg.cn` 同路径。
- **腾讯 WAF 限流（重要）**：`fqkline/get` 连续请求约 50–100 次后，`web.ifzq` 与 `proxy.finance.qq.com` 都会返回 **HTTP 501 Tencent WAF 挑战页**（`waf.tencent.com/501page.html`，非 JSON，无 WTKkN 类可解 Cookie），IP 级临时封禁，约 1–2 分钟后自动恢复。故批量抓取必须：A股走新浪、腾讯只留港股/汇率/指数；每只 `time.sleep(0.03)`；每次抓取前判断响应是否 JSON，非 JSON 立即切域名。
- **不复权 vs 前复权**：按交割单实际股数 × 不复权收盘价 = 当日真实市值（送转时股数也同步变化，两者仍一致）；个股买卖点图也必须用不复权价才能与成交价对齐。只有当期间发生送转且股数未记录时才需要用前复权。
- 港股通交割单里的成交价/金额是**人民币**，画港股K线时需按成交日 `whHKDCNY` 历史汇率折算回港币（`px = price_cny / fx_on(date)`），否则买卖点会偏离K线。

相关：[[tencent-api-market-cap-field]]、[[etf-share-data-sources]]、[[buddy-stock-trading-platform]]。
