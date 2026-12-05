# 报告刷新控件（🔄 按钮）

本 skill 有**两套**刷新控件，均调用本地交易工作台（stock_platform/server.py）：

| 场景 | 控件 | 接口 | 行为 |
|------|------|------|------|
| 公司深度 / 产业洞察（分析报告） | `assets/report-refresh-widget.html`（inject_report_refresh.py 注入） | `POST /api/reports/refresh` | 启动 Claude 完整重写，产出**新文件**，不覆盖旧报告 |
| 常驻报告：盘后简报 / 持仓操作指引 / 持仓验证复盘 / 大盘择时 | `assets/report-task-refresh-widget.html`（脚本内置） | `POST /api/jobs {task,date,refresh}` | 直接重跑对应 Python 脚本，**原地更新同一个 HTML**，完成后自动 reload（大盘择时跳最新 `大盘择时日报.html`） |

## 常驻报告任务刷新（task widget）

- 盘后简报：`task=postmarket`，`date` 留空（auto_date）→ `postmarket_report.py` 默认最近交易日 → 更新 `盘后简报.html`
- 持仓指引：`task=holdings_guide`，`date` 留空，`refresh=true` → `holdings_guide.py guide --refresh`（盘中=今日 / 收盘后=下一交易日）→ 更新 `持仓操作指引.html`
- 验证复盘：`task=holdings_verify`，`date` 留空，`refresh=true` → `holdings_guide.py verify --refresh`（默认最近交易日）→ 更新 `持仓验证复盘.html`
- 大盘择时：`task=timing`，`date` 留空，`refresh=true` → `deriv_timing.py --refresh`（强制重采最近 5 个交易日期权/IV 数据）→ 更新 `大盘择时_YYYY-MM-DD.html` 与 `大盘择时日报.html`，完成后跳最新日报；头部「🔄 刷新报告」与底部浮动控件同源
- 盘中（工作日 09:15–15:05）点击刷新会弹确认框：生成的是盘中快照，非盘后终值
- 任务互斥：server.py `TASK_RESOURCE`（holdings / postmarket）保证同一资源串行
- 控件行为：探测 8787–8794 → POST `/api/jobs` → 轮询 `/api/jobs/{id}?since=n` → success 后 `location.reload()`；409 时自动接上已有任务
- CORS：允许 `Origin: null`（file://）与 localhost；POST 必须 `Content-Type: application/json`
- 未启动服务时提示双击 `stock_platform\start.bat`；file:// 双击被 PNA 拦截时改从平台报告中心打开

## 分析报告刷新（原机制）

## 生成报告后必做（所有公司深度/产业洞察 HTML）

```bat
py C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\inject_report_refresh.py --file <html 完整路径>
```

- 脚本幂等：已含控件的报告自动跳过；`--force` 可升级到最新控件
- meta 自动从路径/文件名解析（cat/kind/name），无需手工传参
- 批量维护：`--scan` 处理两个目录；`--scan --dry` 仅预览；注入前自动备份到 `报告/分析报告/.refresh_backup/<时间戳>/`
- 控件单一来源：`assets/report-refresh-widget.html`，占位符 `__BUDDY_REFRESH_META__`

## 运行链路

1. 报告页「🔄 刷新报告」→ `POST http://127.0.0.1:8787/api/reports/refresh`（自动探测 8787-8794；平台 iframe 内同源直连）
2. server.py 校验 cat/file → 提交 `claude -p` 任务（config.json 的 refresh 段，默认 80 turns / 60 分钟）
3. claude 读取旧报告 + `memory/MEMORY.md` 快照 → 按 skill 完整框架重新采集数据 → 旧预测标注 ✅已兑现/❌已证伪 → 生成新 HTML → 运行注入脚本 → 更新 memory
4. 页面轮询 `/api/jobs/{id}?since=n` 显示进度，完成后给出「打开新报告 ↗」

## 服务端 API（server.py v1.17.0+）

| 接口 | 说明 |
|------|------|
| POST `/api/reports/refresh` | body `{cat, file, name}` 提交刷新；`dry_run:true` 只返回 prompt |
| GET `/api/reports/refresh?cat=&file=` | 查询该报告的活跃任务/历史 |
| GET `/api/jobs/{id}?since=n` | 任务状态与增量日志（现有接口） |
| POST `/api/jobs/{id}/cancel` | 取消任务（现有接口） |

- cat 仅支持 `analysis_company` / `analysis_industry`
- 同一报告任务互斥（resource lock），重复提交返回已有 job_id
- 服务只监听 127.0.0.1；POST 强制 `Content-Type: application/json`（防 CSRF）；CORS 仅放行 null origin 与 localhost

## 排障

- 面板提示「本地服务未运行」→ 双击 `stock_platform\start.bat`
- file:// 双击打开被浏览器拦截（PNA）→ 从平台报告中心打开，或先访问 `http://127.0.0.1:8787/`
- 修改 server.py 后必须重启服务才生效（新版启动会提示旧实例）
- 刷新失败看任务日志：平台首页任务面板或 `GET /api/jobs/{id}`

## 新报告命名

`{前缀}_{YYYY-MM-DD}.html`，同日重复刷新依次 `_r2`、`_r3`…；旧报告原样保留，平台报告中心按日期排序自动收录。
