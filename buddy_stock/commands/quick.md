# /quick <公司名> — 快速估值快照

## 参数

- `$ARGUMENTS`：公司名称或 6 位股票代码

## 执行

1. 确认代码（如传入名称则先解析代码）
2. 串行获取，合并到一个 Python 脚本（来自 references/data-implementations.md）：
   - `realtime_quote` → PE(TTM) / PB / 市值 / 涨跌幅 / 换手率
   - `eps_forecast` → 今年/明年一致预期 EPS + 机构覆盖数
   - `financial_snapshot` → ROE / EPS / 净利 / 营收
3. 计算估值指标：
   - 前向PE = 当前股价 / 今年一致预期EPS
   - PEG = 前向PE / (EPS增速 × 100)
   - PE消化年数 = log(前向PE/30) / log(1+EPS增速)
4. 输出一句话格式：

```
{公司名}({代码}) | {当前价}元 | {涨跌幅}%
PE(TTM): {pe} | PB: {pb} | 市值: {mcap}亿
一致预期EPS: {eps_cur}(今年) / {eps_next}(明年) | 覆盖: {n}家机构
前向PE: {pe_fwd}x | PEG: {peg} | PE消化至30x需: {digest}年
```

5. 不写报告，不保存文件。纯终端输出。
