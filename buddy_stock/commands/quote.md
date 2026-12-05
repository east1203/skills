# /quote <代码> [代码2 代码3...] — 实时行情速查

## 参数

- `$ARGUMENTS`：一个或多个 6 位股票代码，空格分隔

## 执行

1. 直接执行以下 Python 代码（来自 references/data-implementations.md §1.5）：

```python
import urllib.request

def tencent_quote(codes):
    prefixed = []
    for c in codes:
        c = c.strip().upper()
        # 归一化：移除 SH/SZ/BJ 前缀和 .SH/.SZ 后缀
        c = c.replace("SH","").replace("SZ","").replace("BJ","").replace(".SH","").replace(".SZ","").replace(".BJ","")
        if c.startswith(("6", "9")): prefixed.append(f"sh{c}")
        elif c.startswith("8"): prefixed.append(f"bj{c}")
        else: prefixed.append(f"sz{c}")
    url = "https://qt.gtimg.cn/q=" + ",".join(prefixed)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0")
    resp = urllib.request.urlopen(req, timeout=10)
    data = resp.read().decode("gbk")
    # Parse and display
    for line in data.strip().split(";"):
        if not line.strip() or "=" not in line or '"' not in line: continue
        vals = line.split('"')[1].split("~")
        if len(vals) < 53: continue
        print(f"{vals[1]}: {vals[3]}元 | PE={vals[39]} | PB={vals[46]} | 市值={vals[45]}亿 | 换手={vals[38]}% | 涨跌={vals[32]}%")
```

2. 输出格式：每一行 = 一只股票的核心行情

## 字段说明

| 字段 | 腾讯索引 |
|------|---------|
| PE(TTM) | 39 |
| 总市值(亿) | 45（⚠️ A+H必须用此） |
| 流通市值(亿) | 44 |
| PB | 46 |
| 换手率% | 38 |
| 涨停价 | 47 |
| 跌停价 | 48 |
