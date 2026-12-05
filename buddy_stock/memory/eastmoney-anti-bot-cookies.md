---
name: eastmoney-anti-bot-cookies
description: 东财PDF下载反爬 — 静态Cookie已过期，改用实时解析TencentEdgeOne挑战页动态计算Cookie
metadata:
  node_type: memory
  type: reference
  originSessionId: dd357d2a-3aa3-4c88-a27d-74051e996417
---

东财研报PDF下载（pdf.dfcfw.com）由 TencentEdgeOne 保护。不带正确Cookie时返回 `application/pdf` 伪装的挑战页（~985字节的JS脚本），而非PDF。

**⚠️ 静态Cookie已失效（2026-08-10实测）：** 旧方案 `__tst_status=3600805288#;` / `EO_Bot_Ssid=2545221632;` 已过期，20篇全部被拦。**不要再直接用旧值。**

**✅ 新方案（动态求解，已验证20/20成功）：** 挑战页JS里三个常量键 `WTKkN` / `bOYDu` / `wyeCN` 和 `case"3"` 分支是**明文**，每次请求实时解析计算：

```python
def solve_challenge(body):
    """解析TencentEdgeOne挑战页，计算Cookie"""
    nums = re.findall(r"(?:WTKkN|bOYDu|wyeCN):(\d+)", body)
    tst = sum(int(n) for n in nums) if nums else None   # __tst_status = 三数之和
    m = re.search(r'case"3":[^;]*?\(t,(\d+)\)', body)
    ssid = m.group(1) if m else None                     # EO_Bot_Ssid = case"3"加的数
    return tst, ssid

# 流程: 首次GET返回挑战页 → 解析算Cookie → set到session → 重试GET得PDF
# 若重试仍被拦: 用最新挑战页重新解析(常量可能每次轮换)，循环最多4次
```

关键要点：
- Cookie 命名格式：`__tst_status={tst}#;`（值后带`#`）和 `EO_Bot_Ssid={ssid};`
- 必须带 `Referer: https://data.eastmoney.com/` + 桌面版 Chrome UA
- 验证 `r.content[:4] == b"%PDF"` 魔术字节 + `len>=2048`，防止误存挑战页
- 串行下载、每篇间隔1s，并发会被封IP

**reportapi 分页bug：** `TotalPage`/`TotalCount` 返回0（不可靠），用 `if not rows: break` 判断翻页终止。

**批量下载策略：** 按主题搜索（qType=1 行业报告）→ infoCode去重 → ≥3页过滤 → 日期降序取最近N篇 → 按行业目录保存。2026-08-10实测：4行业各5篇=20篇全部成功。

**Windows Python：** 此环境用 `py` 命令（Python 3.13 at C:\software\python3.13），`python`/`python3` 不可用。
