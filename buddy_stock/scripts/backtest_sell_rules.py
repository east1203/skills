# -*- coding: utf-8 -*-
"""卖出规则回测 — 在有效买点入场后，比较不同卖出策略的实战效果

入场：买点三/四/五/六的全部信号（复用 backtest_buy_points 的实现）
出场策略（最长持有60个交易日）：
  hold20 固定持有20日 / hold60 固定持有60日
  ma20 跌破MA20离场 / ma60 跌破MA60离场
  stop8 固定止损-8% / trail8 移动止损（峰值收盘回撤8%）
  macd_dead MACD死叉离场 / profit20 止盈+20%
  p20_ma20 +20%止盈或跌破MA20（先到先出）
  vol_stall 放量滞涨离场（持有≥3日、单日涨幅<0.5%、量>1.8×20日均量）
指标：平均单笔收益、胜率、中位数、平均持有天数、平均最大回撤、离场原因分布
"""
import json, os, sys
from statistics import median

import backtest_buy_points as bbp   # 导入时完成 stdout UTF-8 包装

POLICIES = ['hold20', 'hold60', 'ma20', 'ma60', 'stop8', 'trail8',
            'macd_dead', 'profit20', 'p20_ma20', 'vol_stall']


def run_policy(t, policy, A):
    c, ma20, ma60, dif, dea, v, vm20 = A
    n = len(c)
    entry = c[t]
    end = min(t + 60, n - 1)
    if policy == 'hold20':
        return min(t + 20, n - 1), '到期'
    if policy == 'hold60':
        return end, '到期'
    peak = entry
    for k in range(t + 1, end + 1):
        peak = max(peak, c[k])
        if policy == 'ma20' and ma20[k] is not None and c[k] < ma20[k]:
            return k, '破MA20'
        if policy == 'ma60' and ma60[k] is not None and c[k] < ma60[k]:
            return k, '破MA60'
        if policy == 'stop8' and c[k] <= entry * 0.92:
            return k, '止损-8%'
        if policy == 'trail8' and c[k] <= peak * 0.92:
            return k, '移动止损'
        if policy == 'macd_dead' and dif[k - 1] >= dea[k - 1] and dif[k] < dea[k]:
            return k, 'MACD死叉'
        if policy == 'profit20' and c[k] >= entry * 1.2:
            return k, '止盈+20%'
        if policy == 'p20_ma20':
            if c[k] >= entry * 1.2:
                return k, '止盈+20%'
            if ma20[k] is not None and c[k] < ma20[k]:
                return k, '破MA20'
        if policy == 'vol_stall' and k - t >= 3 and (c[k] / c[k - 1] - 1) < 0.005 and v[k] > 1.8 * vm20[k]:
            return k, '放量滞涨'
    return end, '到期'


def main():
    cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.kl_cache.json')
    raw = json.load(open(cache, encoding='utf-8'))

    entries = []   # (si, t, sort)
    arrays = []
    for si, (name, ds, o, c, h, l, v) in enumerate(raw):
        n = len(c)
        ma5, ma10 = bbp.ma(c, 5), bbp.ma(c, 10)
        ma20, ma60 = bbp.ma(c, 20), bbp.ma(c, 60)
        vm20 = bbp.ma(v, 20)
        e12, e26 = bbp.ema(c, 12), bbp.ema(c, 26)
        dif = [e12[i] - e26[i] for i in range(n)]
        dea = bbp.ema(dif, 9)
        arrays.append((c, ma20, ma60, dif, dea, v, vm20))
        lu_th = 0.195 if bbp.STOCKS[si][0][2:].startswith(('300', '301', '688')) else 0.095
        sigs = {
            '买点三': bbp.sig_donchian(c, h, l, v, vm20),
            '买点四': bbp.sig_macd_cross(c, ma60, dif, dea),
            '买点五': bbp.sig_limitup_pullback(o, c, v, ma5, vm20, lu_th=lu_th),
            '买点六': bbp.sig_shallow_pullback(o, c, h, l, v, ma5, ma10, ma20, ma60, vm20),
        }
        for k, idxs in sigs.items():
            for t in bbp.dedupe(idxs, 10):
                if t + 20 < n:      # 至少20天未来数据，保证可比
                    entries.append((si, t, k))

    print(f'入场信号总数: {len(entries)}')
    from collections import Counter
    print('按买点:', dict(Counter(e[2] for e in entries)))

    def evaluate(policy, subset=None):
        items = subset if subset is not None else entries
        rets, holds, dds, reasons = [], [], [], Counter()
        for si, t, _ in items:
            A = arrays[si]
            c = A[0]
            x, reason = run_policy(t, policy, A)
            rets.append(c[x] / c[t] - 1)
            holds.append(x - t)
            dds.append(min(c[t + 1:x + 1]) / c[t] - 1 if x > t else 0)
            reasons[reason] += 1
        n = len(rets)
        return (n, sum(r > 0 for r in rets) / n, sum(rets) / n, median(rets),
                sum(holds) / n, sum(dds) / n, reasons)

    print('\n' + '=' * 118)
    print(f'{"策略":<14}{"N":>5} | {"胜率":>6} {"平均":>8} {"中位":>8} | {"平均持有":>8} {"平均最大回撤":>10} | 离场原因')
    print('-' * 118)
    for p in POLICIES:
        n, wr, mean, med, hold, dd, reasons = evaluate(p)
        rs = ' '.join(f'{k}{v}' for k, v in reasons.most_common(3))
        print(f'{p:<14}{n:>5} | {wr * 100:>5.0f}% {mean * 100:>+7.1f}% {med * 100:>+7.1f}% | {hold:>7.1f}日 {dd * 100:>+9.1f}% | {rs}')

    print('\n【分买点：平均单笔收益 / 胜率】')
    print(f'{"策略":<14}' + ''.join(f'{b:>18}' for b in ['买点三', '买点四', '买点五', '买点六']))
    for p in POLICIES:
        line = f'{p:<14}'
        for b in ['买点三', '买点四', '买点五', '买点六']:
            sub = [e for e in entries if e[2] == b]
            n, wr, mean, med, hold, dd, _ = evaluate(p, sub)
            line += f'{mean * 100:>+8.1f}%({wr * 100:.0f}%)'.rjust(18)
        print(line)

    print('\n注：收盘价触发、未计手续费滑点；同一买点信号10日去重；入场后至少20日未来数据。')


if __name__ == '__main__':
    main()
