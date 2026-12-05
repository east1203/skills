# 安装、调度与排障

## 安装

1. 双击 `install.bat`：
   - `pip install --user playwright`（用系统 Edge，无需 `playwright install`）
   - 注册两个计划任务
   - 运行 `selftest`
2. 双击 `start_web.bat` → http://127.0.0.1:8795
3. 可选：双击 `login.bat` 扫码（历史翻页）

## 计划任务

- `WeiboRadarCheck`：每 30 分钟运行 `watch --once`（交互式、仅登录用户；活跃时段外秒退）
- `WeiboRadarDigest`：每天 21:40 生成日报
- 注册脚本：`install_tasks.ps1`（PowerShell `Register-ScheduledTask`，路径含空格/中文也安全）
- 删除：`uninstall.bat`（只删任务，不删数据）
- 修改间隔/活跃时段：工作台「设置」或 `data\config.json`

## 端口

- 工作台 8795（自动向后找 8 个空端口）
- 交易工作台 8787–8794，不冲突

## 文件

- `data\radar.db`：博主/微博/摘要/提醒/草稿/报告
- `data\config.json`：配置
- `data\persona.md`：文案人设
- `out\cards\`：配图与预览
- `out\img_cache\`：微博图片代理缓存
- `logs\radar.log`（2MB×3 轮转）、`logs\check.log`、`logs\digest.log`
- `%LOCALAPPDATA%\WeiboRadar\edge_profile`：登录 Cookie（敏感，勿同步）

## 常见问题

| 现象 | 处理 |
|---|---|
| 432 / 抓取失败 | 关闭代理；重启工作台；确认 Edge 能打开 m.weibo.cn；必要时 `login` |
| 只能抓 12 条 | 匿名限制；`login.bat` 一次即可翻页 |
| 该账号 0 条 | 账号对匿名无可见内容；登录后再试 |
| Playwright 启动失败 | 确认 Edge/Chrome 存在；`pip install --user playwright`；公司策略禁止时用 Chrome |
| 弹窗不显示 | 设置里把提醒方式改为“系统通知”；确认任务以当前用户交互式运行 |
| 端口被占用 | 工作台会自动换端口；或结束之前的 python 进程 |
| 中文乱码 | 用 `py` 而非 `python`；bat 已设置 `chcp 65001`；Python 端 `PYTHONIOENCODING=utf-8` |
| 报告图表空白 | 确认报告目录有 `echarts.min.js`；`selftest` 会检查 |
| 定时任务没跑 | 任务计划程序里查看 `WeiboRadarCheck` 的“上次运行结果”；确认用户已登录 |

## 隐私与合规

- 只读公开微博；不采集评论/粉丝；不转载。
- 登录 Cookie 仅在本地 Profile；日志不含 Cookie。
- 不做自动发布、不模拟点赞/评论/转发。
- 报告仅供个人研究，不构成投资建议。

## 降级方案

- Playwright 不可用：`msedge --headless=new --dump-dom` 解析首屏（只能最新一页）。
- 仍失败：手动复制主页链接/UID 添加博主；报告使用已缓存数据并标注覆盖。
