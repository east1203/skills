# 微博接口与采集

## 核心结论（2026-11 实测）

- 直接用 curl/requests 调 `m.weibo.cn` API → **HTTP 432**（访客挑战）。
- 用 Playwright 打开 `https://m.weibo.cn/` 后，在页面上下文 `fetch` → `200 / ok:1`。
- **匿名只返回最近 12 条**；`page=2` / `since_id` 返回 `ok:-100`（登录墙），页面滚动也会触发登录墙。
- 昵称搜索匿名可用。
- 图片带 `Referer: https://weibo.com/` 才返回 200。

## 端点

| 用途 | URL |
|---|---|
| 用户时间线第 1 页 | `https://m.weibo.cn/api/container/getIndex?type=uid&value={uid}&containerid=107603{uid}` |
| 翻页（需登录） | 追加 `&page=N` 或 `&since_id={sid}` |
| 昵称搜索 | `...getIndex?containerid=100103type%3D3%26q%3D{urlencode(昵称)}&page_type=searchall` |
| 长文 | `https://m.weibo.cn/statuses/extend?id={mid}` → `data.longTextContent` |
| 详情 | `https://m.weibo.cn/api/statuses/show?id={mid}` |
| 热搜 | `https://weibo.com/ajax/side/hotSearch`（requests 可用） |

## 页面内 fetch

```js
async (u) => {
  const r = await fetch(u, {credentials:'include',
    headers:{'X-Requested-With':'XMLHttpRequest','Mweibo-Pwa':'1'}});
  return {status:r.status, text:await r.text()};
}
```

处理：
- `ok === 1` → 正常。
- `ok === -100` → `LoginRequired`（匿名只能第一页）。
- `ok === 0` 且 msg 含“没有内容” → `EmptyTimeline`（账号对匿名无可见内容）。
- 432/403/空 → 重新打开 `m.weibo.cn` 刷新访客状态，重试。

## 字段（mblog）

- `id` 数字字符串（主键）、`mblogid`/`bid`、`created_at`（`Sun Nov 29 22:04:00 +0800 2026`）
- `text`（HTML，可能二次转义）、`textLength`、`isLongText`
- `pics[].large.url`；新结构 `mix_media_info.items[].data.large.url`
- `reposts_count` / `comments_count` / `attitudes_count`
- `user.screen_name`、`retweeted_status`
- 置顶卡可能出现在第一页最前，按 `created_at` 排序即可。

## 限流与礼貌

- 页间 1.2–1.8s 抖动；长文补全同样间隔。
- 每博主每天 ≤30 页（`meta:pages:{uid}:{date}`）。
- 432 退避 60s → 300s，连续失败标记异常，不发弹窗。
- 不采集评论/转发/粉丝，不模拟互动。

## 登录

- `WeiboBrowser(headless=False)` → 打开 `https://weibo.com/`，用户扫码。
- 检测 `SUB`/`SUBP` Cookie；再访问 `m.weibo.cn` 用 `page=2` 验证。
- Profile：`%LOCALAPPDATA%\WeiboRadar\edge_profile`（**不进 OneDrive**）。
- 登录态失效（`ok:-100`）时，监控仍可跑第一页；报告标注覆盖范围。

## 已知脆弱点

- 微博改版可能改字段名/卡片结构；`fetch.normalize_mblog` 是唯一规范化入口，补兼容即可。
- 访客挑战升级时先试 reload，再试新 context；仍失败则降级 `msedge --dump-dom` 首屏（无结构化翻页）。
- 公司网络若拦截 Playwright，可改走 Edge CDP（见 `ops.md`）。
