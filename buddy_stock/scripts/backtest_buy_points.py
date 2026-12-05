# -*- coding: utf-8 -*-
"""买点信号历史回测 — 10只A股 2020-2026 日线(qfq)

候选买点（含已有2个）：
  S1 突破回踩确认 / S2 强势浅回调(MA10/20) / S3 双底颈线突破 / S4 MACD零上回踩金叉
  S5 均线粘合放量突破 / S6 MA60首次回踩 / S7 20日新高放量 / S8 假跌破收回(Spring)
  S9 黄金坑(已有) / S10 二波买点(已有)
输出：每个信号的信号数、5/10/20/60日胜率与平均收益、20日平均最大回撤、40日平均最大涨幅
"""
import urllib.request, json, sys, io, time
from statistics import median
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

STOCKS = [
    ('sh600519', '贵州茅台'), ('sz000858', '五粮液'), ('sz300750', '宁德时代'),
    ('sh600309', '万华化学'), ('sz002594', '比亚迪'), ('sz300308', '中际旭创'),
    ('sh601012', '隆基绿能'), ('sh600276', '恒瑞医药'), ('sh601318', '中国平安'),
    ('sz000001', '平安银行'),
]
WINDOWS = [('2020-01-01', '2021-08-31'), ('2021-09-01', '2023-04-30'),
           ('2023-05-01', '2024-12-31'), ('2025-01-01', '2026-11-19')]
HOR = [5, 10, 20, 60]


def fetch(code):
    rows = {}
    for s, e in WINDOWS:
        url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={code},day,{s},{e},640,qfq'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=20).read().decode('utf-8'))
        except Exception as ex:
            print('  fetch err', code, s, ex)
            continue
        kl = d.get('data', {}).get(code, {})
        kl = kl.get('qfqday') or kl.get('day') or []
        for k in kl:
            try:
                rows[k[0]] = (float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]))
            except Exception:
                pass
        time.sleep(0.15)
    ds = sorted(rows)
    o = [rows[d][0] for d in ds]
    c = [rows[d][1] for d in ds]
    h = [rows[d][2] for d in ds]
    l = [rows[d][3] for d in ds]
    v = [rows[d][4] for d in ds]
    return ds, o, c, h, l, v


def ma(a, n):
    out = [None] * len(a)
    s = 0.0
    for i, x in enumerate(a):
        s += x
        if i >= n:
            s -= a[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(a, n):
    out = [None] * len(a)
    k = 2 / (n + 1)
    e = None
    for i, x in enumerate(a):
        e = x if e is None else x * k + e * (1 - k)
        out[i] = e
    return out


# ---------- 信号定义（全部只用 t 及之前数据，无未来函数） ----------

def sig_breakout_retest(o, c, h, l, v, vm20):
    n = len(c)
    brk = [False] * n
    lvl = [None] * n
    for i in range(60, n):
        m = max(h[i - 60:i])
        if c[i] > m and v[i] > 1.3 * vm20[i]:
            brk[i] = True
            lvl[i] = m
    sig = []
    for t in range(63, n):
        for b in range(max(t - 20, 60), t - 2):
            if brk[b]:
                L = lvl[b]
                if l[t] <= L * 1.03 and c[t] >= L * 0.97 and c[t] > o[t] and v[t] >= 0.7 * vm20[t]:
                    sig.append(t)
                    break
    return sig


def sig_shallow_pullback(o, c, h, l, v, ma5, ma10, ma20, ma60, vm20):
    n = len(c)
    sig = []
    for t in range(36, n):
        if None in (ma5[t], ma10[t], ma20[t], ma60[t], ma20[t - 5]):
            continue
        if not (ma5[t] > ma10[t] > ma20[t] and c[t] > ma60[t] and ma20[t] >= ma20[t - 5]):
            continue
        if min(l[t - 4:t + 1]) > ma10[t] * 1.02:
            continue
        hi10 = max(h[t - 9:t + 1])
        dd = (c[t] - hi10) / hi10
        if not (-0.12 <= dd <= -0.02):
            continue
        if sum(v[t - 4:t + 1]) / 5 > 0.85 * vm20[t]:
            continue
        if c[t] > o[t] and c[t] >= ma5[t]:
            sig.append(t)
    return sig


def sig_double_bottom(o, c, h, l, v, vm20):
    n = len(c)
    sig = []
    for t in range(75, n):
        seg = l[t - 45:t - 2]
        i2 = (t - 45) + seg.index(min(seg))
        st = max(i2 - 60, 0)
        seg1 = l[st:i2 - 10]
        if len(seg1) < 20:
            continue
        i1 = st + seg1.index(min(seg1))
        if abs(l[i1] - l[i2]) / l[i1] > 0.06:
            continue
        neck = max(h[i1:i2])
        if neck / l[i2] - 1 < 0.05:
            continue
        if c[t] > neck and c[t - 1] <= neck and v[t] > 1.2 * vm20[t]:
            sig.append(t)
    return sig


def sig_macd_cross(c, ma60, dif, dea):
    sig = []
    for t in range(40, len(c)):
        if ma60[t] is None:
            continue
        if dif[t - 1] <= dea[t - 1] and dif[t] > dea[t] and dif[t] > 0 and c[t] > ma60[t]:
            if dif[t - 4] < dea[t - 4]:
                sig.append(t)
    return sig


def sig_convergence(c, v, ma5, ma10, ma20, ma30, vm20):
    n = len(c)
    sig = []
    for t in range(32, n):
        vals = [ma5[t], ma10[t], ma20[t], ma30[t]]
        if None in vals:
            continue
        ok_prev = True
        for k in range(1, 6):
            vv = [ma5[t - k], ma10[t - k], ma20[t - k], ma30[t - k]]
            if None in vv or (max(vv) - min(vv)) / min(vv) > 0.025:
                ok_prev = False
                break
        if not ok_prev:
            continue
        mx = max(vals)
        if c[t] > mx and c[t - 1] <= mx * 1.01 and v[t] > 1.5 * vm20[t]:
            sig.append(t)
    return sig


def sig_ma60_retest(o, c, l, ma60, v, vm20):
    n = len(c)
    sig = []
    for t in range(90, n):
        if ma60[t] is None or ma60[t - 5] is None:
            continue
        if ma60[t] <= ma60[t - 5]:
            continue
        if not all(c[i] > ma60[i] for i in range(t - 29, t) if ma60[i] is not None):
            continue
        if any(l[i] <= ma60[i] * 1.01 for i in range(t - 29, t) if ma60[i] is not None):
            continue
        if l[t] <= ma60[t] * 1.01 and c[t] > ma60[t] and c[t] > o[t] and v[t] > 0.8 * vm20[t]:
            sig.append(t)
    return sig


def sig_donchian(c, h, l, v, vm20):
    sig = []
    for t in range(20, len(c)):
        if c[t] > max(h[t - 20:t]) and v[t] > 1.3 * vm20[t]:
            sig.append(t)
    return sig


def sig_spring(o, c, l, v, vm20):
    sig = []
    for t in range(62, len(c)):
        sup = min(l[t - 60:t])
        if l[t] < sup and c[t] > sup and c[t] > o[t] and v[t] > 1.1 * vm20[t]:
            sig.append(t)
    return sig


def sig_volume_dry(o, c, v, vm20, ma5):
    """地量后阳线收复5日线"""
    sig = []
    for t in range(25, len(c)):
        if None in (vm20[t], ma5[t]):
            continue
        if all(v[i] < 0.55 * vm20[i] for i in range(t - 2, t + 1)) and \
           c[t] > o[t] and c[t] > ma5[t] and c[t] > c[t - 1]:
            sig.append(t)
    return sig


def sig_limitup_pullback(o, c, v, ma5, vm20, lu_th=0.095):
    """涨停后3-8日缩量回踩MA5再拉阳（lu_th: 主板0.095/双创0.195）"""
    n = len(c)
    lu = [False] * n
    for i in range(1, n):
        lu[i] = c[i] / c[i - 1] - 1 >= lu_th
    sig = []
    for t in range(25, n):
        if ma5[t] is None or vm20[t] is None:
            continue
        if not any(lu[t - k] for k in range(3, 9)):
            continue
        if any(lu[t - k] for k in range(1, 3)):
            continue
        if abs(c[t] / ma5[t] - 1) <= 0.03 and c[t] > o[t] and c[t] > c[t - 1] and v[t] > 0.8 * vm20[t]:
            sig.append(t)
    return sig


def sig_yearline_break(o, c, v, ma250, vm20):
    """放量突破年线(MA250)"""
    sig = []
    for t in range(255, len(c)):
        if ma250[t] is None or ma250[t - 1] is None:
            continue
        if c[t - 1] <= ma250[t - 1] and c[t] > ma250[t] and v[t] > 1.3 * vm20[t] and c[t] > o[t]:
            sig.append(t)
    return sig


def sig_golden_pit(o, c, h, l, v, ma20, dd_th=-0.20, ret_th=-0.08, bias_th=-0.10):
    sig = []
    for t in range(65, len(c)):
        if ma20[t] is None:
            continue
        dd60 = c[t] / max(h[t - 59:t + 1]) - 1
        ret10 = c[t] / c[t - 10] - 1
        bias = c[t] / ma20[t] - 1
        hh, ll, cc, oo = h[t], l[t], c[t], o[t]
        shadow = (min(oo, cc) - ll) / (hh - ll) if hh > ll else 0
        yby = cc > oo and cc > o[t - 1] and oo <= c[t - 1] and v[t] > 1.3 * v[t - 1]
        if dd60 <= dd_th and ret10 <= ret_th and bias <= bias_th and (shadow > 0.5 or yby):
            sig.append(t)
    return sig


def sig_second_wave(c, o, h, l, v, ma5, ma20, ma60):
    n = len(c)
    sig = []
    for t in range(100, n):
        if None in (ma5[t], ma20[t], ma60[t], ma20[t - 5], ma60[t - 5]):
            continue
        seg_h = h[t - 90:t - 4]
        p = (t - 90) + seg_h.index(max(seg_h))
        st = max(p - 90, 0)
        seg_lo = l[st:p + 1]
        lo = min(seg_lo)
        lo_idx = st + seg_lo.index(lo)
        rise = (h[p] - lo) / lo
        dd = c[t] / h[p] - 1
        if rise < 0.30 or (t - p) < 20 or not (-0.35 <= dd <= -0.12):
            continue
        up_vol = sum(v[lo_idx:p + 1]) / (p + 1 - lo_idx)
        pb_vol = sum(v[p + 1:t + 1]) / (t - p)
        if up_vol <= 0 or pb_vol / up_vol >= 0.85:
            continue
        cross = (ma5[t] > ma20[t] and ma5[t - 1] <= ma20[t - 1]) or \
                (ma5[t - 1] > ma20[t - 1] and ma5[t - 2] <= ma20[t - 2])
        repair = c[t] > ma20[t] and (cross or ma20[t] >= ma20[t - 5])
        trend = c[t] > ma60[t] and ma60[t] >= ma60[t - 5]
        if repair and trend:
            sig.append(t)
    return sig


def dedupe(idxs, gap=10):
    out, last = [], -10 ** 9
    for i in idxs:
        if i - last >= gap:
            out.append(i)
            last = i
    return out


def exit_sim(items, data, stop, take, maxhold):
    """按收盘价模拟止盈止损出场"""
    rets, outcomes = [], {'止损': 0, '止盈': 0, '到期': 0}
    for si, t in items:
        cc = data[si][3]
        if t + 1 >= len(cc):
            continue
        entry = cc[t]
        end = min(t + maxhold, len(cc) - 1)
        out = None
        for k in range(t + 1, end + 1):
            r = cc[k] / entry - 1
            if r <= stop:
                out = r
                outcomes['止损'] += 1
                break
            if r >= take:
                out = r
                outcomes['止盈'] += 1
                break
        if out is None:
            out = cc[end] / entry - 1
            outcomes['到期'] += 1
        rets.append(out)
    if not rets:
        return None
    return (len(rets), sum(r > 0 for r in rets) / len(rets),
            sum(rets) / len(rets), median(rets), outcomes)


def year_of(ds, t):
    return ds[t][:4]


def main():
    import os
    cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.kl_cache.json')
    data = []
    if os.path.exists(cache):
        raw = json.load(open(cache, encoding='utf-8'))
        for name, ds, o, c, h, l, v in raw:
            data.append((name, ds, o, c, h, l, v))
        print(f'从缓存加载 {len(data)} 只股票')
    else:
        print('拉取数据...')
        for code, name in STOCKS:
            ds, o, c, h, l, v = fetch(code)
            print(f'  {name}: {len(ds)} 日线  {ds[0]} ~ {ds[-1]}')
            data.append((name, ds, o, c, h, l, v))
        json.dump(data, open(cache, 'w', encoding='utf-8'), ensure_ascii=False)

    results = {}   # name -> list[(stock_idx, t)]
    base = []      # (stock_idx, t) 全部交易日作基线

    for si, (name, ds, o, c, h, l, v) in enumerate(data):
        n = len(c)
        ma5, ma10 = ma(c, 5), ma(c, 10)
        ma20, ma30, ma60 = ma(c, 20), ma(c, 30), ma(c, 60)
        vm20 = ma(v, 20)
        e12, e26 = ema(c, 12), ema(c, 26)
        dif = [e12[i] - e26[i] for i in range(n)]
        dea = ema(dif, 9)

        sigs = {
            'S1 突破回踩确认': sig_breakout_retest(o, c, h, l, v, vm20),
            'S2 强势浅回调':   sig_shallow_pullback(o, c, h, l, v, ma5, ma10, ma20, ma60, vm20),
            'S3 双底颈线突破': sig_double_bottom(o, c, h, l, v, vm20),
            'S4 MACD零上回踩金叉': sig_macd_cross(c, ma60, dif, dea),
            'S5 均线粘合突破': sig_convergence(c, v, ma5, ma10, ma20, ma30, vm20),
            'S6 MA60首次回踩': sig_ma60_retest(o, c, l, ma60, v, vm20),
            'S7 20日新高放量': sig_donchian(c, h, l, v, vm20),
            'S8 假跌破收回':   sig_spring(o, c, l, v, vm20),
            'S9 黄金坑(已有)': sig_golden_pit(o, c, h, l, v, ma20),
            'S9b 黄金坑-严': sig_golden_pit(o, c, h, l, v, ma20, dd_th=-0.25, ret_th=-0.10, bias_th=-0.15),
            'S10 二波买点(已有)': sig_second_wave(c, o, h, l, v, ma5, ma20, ma60),
            'S11 地量地价': sig_volume_dry(o, c, v, vm20, ma5),
            'S12 涨停回踩MA5': sig_limitup_pullback(
                o, c, v, ma5, vm20,
                lu_th=0.195 if STOCKS[si][0][2:].startswith(('300', '301', '688')) else 0.095),
            'S13 放量破年线': sig_yearline_break(o, c, v, ma(c, 250), vm20),
        }
        for k, idxs in sigs.items():
            for t in dedupe(idxs, 10):
                results.setdefault(k, []).append((si, t))
        for t in range(60, n, 3):   # 基线抽样（每3天1个，防重叠）
            base.append((si, t))

    def stats(items):
        n_sig = len(items)
        row = [n_sig]
        for h in HOR:
            rets = []
            for si, t in items:
                cc = data[si][3]
                if t + h < len(cc):
                    rets.append(cc[t + h] / cc[t] - 1)
            row.append(f'{sum(r > 0 for r in rets) / len(rets) * 100:.0f}%' if rets else '-')
            row.append(f'{sum(rets) / len(rets) * 100:+.1f}%' if rets else '-')
        med20 = []
        worst20, best40 = [], []
        for si, t in items:
            cc = data[si][3]
            if t + 20 < len(cc):
                med20.append(cc[t + 20] / cc[t] - 1)
                worst20.append(min(cc[t + 1:t + 21]) / cc[t] - 1)
            if t + 40 < len(cc):
                best40.append(max(cc[t + 1:t + 41]) / cc[t] - 1)
        row.append(f'{median(med20) * 100:+.1f}%' if med20 else '-')
        row.append(f'{sum(worst20) / len(worst20) * 100:+.1f}%' if worst20 else '-')
        row.append(f'{sum(best40) / len(best40) * 100:+.1f}%' if best40 else '-')
        return row

    print('\n' + '=' * 110)
    hdr = f'{"信号":<20}{"N":>5} | ' + ' | '.join(f'{h}日胜率  平均' for h in HOR) + ' | 20日中位 | 20日最差 | 40日最强'
    print(hdr)
    print('-' * 110)
    b = stats(base)
    print(f'{"[基线] 全交易日":<20}{b[0]:>5} | ' + ' | '.join(f'{b[1 + 2 * i]:>6} {b[2 + 2 * i]:>7}' for i in range(4)) + f' | {b[9]:>7} | {b[10]:>7} | {b[11]:>7}')
    print('-' * 110)
    order = ['S1 突破回踩确认', 'S2 强势浅回调', 'S3 双底颈线突破', 'S4 MACD零上回踩金叉',
             'S5 均线粘合突破', 'S6 MA60首次回踩', 'S7 20日新高放量', 'S8 假跌破收回',
             'S9 黄金坑(已有)', 'S9b 黄金坑-严', 'S10 二波买点(已有)',
             'S11 地量地价', 'S12 涨停回踩MA5', 'S13 放量破年线']
    for k in order:
        r = stats(results.get(k, []))
        print(f'{k:<20}{r[0]:>5} | ' + ' | '.join(f'{r[1 + 2 * i]:>6} {r[2 + 2 * i]:>7}' for i in range(4)) + f' | {r[9]:>7} | {r[10]:>7} | {r[11]:>7}')
        # 逐股信号数
        by_stock = {}
        for si, t in results.get(k, []):
            by_stock[data[si][0]] = by_stock.get(data[si][0], 0) + 1
        if by_stock:
            print('      ' + ' '.join(f'{nm}{cnt}' for nm, cnt in by_stock.items()))

    # ---------- 止盈止损实战模拟 ----------
    core = ['S1 突破回踩确认', 'S2 强势浅回调', 'S4 MACD零上回踩金叉', 'S7 20日新高放量',
            'S9 黄金坑(已有)', 'S9b 黄金坑-严', 'S10 二波买点(已有)', 'S12 涨停回踩MA5']
    for label, stop, take, hold in [('紧: -5%/+8%/15日', -0.05, 0.08, 15),
                                    ('宽: -8%/+10%/20日', -0.08, 0.10, 20)]:
        print('\n' + '=' * 100)
        print(f'【止盈止损模拟 — {label}】')
        print(f'{"信号":<20}{"N":>5} | {"胜率":>6} {"平均":>8} {"中位":>8} | 止损/止盈/到期')
        for k in core:
            r = exit_sim(results.get(k, []), data, stop, take, hold)
            if r:
                n, wr, mean, med, oc = r
                print(f'{k:<20}{n:>5} | {wr * 100:>5.0f}% {mean * 100:>+7.1f}% {med * 100:>+7.1f}% | {oc["止损"]}/{oc["止盈"]}/{oc["到期"]}')
        # 基线对照
        r = exit_sim(base, data, stop, take, hold)
        n, wr, mean, med, oc = r
        print(f'{"[基线] 每3日抽样":<20}{n:>5} | {wr * 100:>5.0f}% {mean * 100:>+7.1f}% {med * 100:>+7.1f}% | {oc["止损"]}/{oc["止盈"]}/{oc["到期"]}')

    # ---------- 分年份稳定性 ----------
    print('\n' + '=' * 100)
    print('【分年份稳定性】20日平均收益（括号内为样本数）')
    years = ['2020', '2021', '2022', '2023', '2024', '2025', '2026']
    print(f'{"信号":<20}' + ''.join(f'{y:>12}' for y in years))
    for k in ['[基线]'] + ['S2 强势浅回调', 'S4 MACD零上回踩金叉', 'S7 20日新高放量',
                           'S9b 黄金坑-严', 'S10 二波买点(已有)', 'S12 涨停回踩MA5']:
        items = base if k == '[基线]' else results.get(k, [])
        line = f'{k:<20}'
        for y in years:
            arr = []
            for si, t in items:
                if year_of(data[si][1], t) == y:
                    cc = data[si][3]
                    if t + 20 < len(cc):
                        arr.append(cc[t + 20] / cc[t] - 1)
            line += f'{sum(arr) / len(arr) * 100:+.1f}%({len(arr)})'.rjust(12) if arr else '-'.rjust(12)
        print(line)


if __name__ == '__main__':
    main()
