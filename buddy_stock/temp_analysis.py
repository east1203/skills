import urllib.request, json, sys, io, math
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

code = '601958'
prefix = 'sh'
url_kline = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={prefix}{code},day,,,60,qfq'
req = urllib.request.Request(url_kline, headers={'User-Agent': 'Mozilla/5.0'})
r = urllib.request.urlopen(req, timeout=15)
d = json.loads(r.read().decode('utf-8'))
data = d.get('data', {}).get(f'{prefix}{code}', {})
klines_raw = data.get('qfqday', data.get('day', []))

klines = []
for k in klines_raw:
    if len(k) >= 6 and isinstance(k[0], str):
        try:
            klines.append([k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])])
        except: pass

dates = [k[0] for k in klines]
opens = [k[1] for k in klines]
closes = [k[2] for k in klines]
highs = [k[3] for k in klines]
lows = [k[4] for k in klines]
volumes = [k[5] for k in klines]
N = len(klines)

# ============================================================
# 方法1: 量价关系分析
# ============================================================
print('='*60)
print('方法1: 量价关系分析')
print('='*60)

def vol_ratio(volumes, period=5):
    ratios = [1.0] * len(volumes)
    for i in range(period, len(volumes)):
        avg = sum(volumes[i-period:i]) / period
        ratios[i] = volumes[i] / avg if avg > 0 else 1.0
    return ratios

ratios = vol_ratio(volumes)

sorted_klines = sorted(klines, key=lambda k: k[2])
n3 = len(sorted_klines) // 3
low_zone = sorted_klines[:n3]
high_zone = sorted_klines[-n3:]
avg_v_low = sum(k[5] for k in low_zone) / n3
avg_v_high = sum(k[5] for k in high_zone) / n3

print(f'\n--- 量价分区 ---')
print(f'低价1/3区均量: {avg_v_low:,.0f}')
print(f'高价1/3区均量: {avg_v_high:,.0f}')
v_zone_ratio = avg_v_low / avg_v_high
if v_zone_ratio > 1.1:
    print(f'>>> 低位放量(vs高位 {v_zone_ratio:.2f}x) - 主力吸筹特征 <<<')
elif v_zone_ratio < 0.9:
    print(f'>>> 高位放量(vs低位 {1/v_zone_ratio:.2f}x) - 追涨/出货特征 <<<')
else:
    print(f'>>> 量价均衡(ratio={v_zone_ratio:.2f}x)')

avg_v_10d = sum(volumes[-10:]) / 10
avg_v_20d = sum(volumes[-20:]) / 10
avg_v_30d = sum(volumes[-30:]) / 30
print(f'\n--- 成交量趋势 ---')
print(f'近10日均量: {avg_v_10d:,.0f}')
print(f'前10日均量(11-20): {avg_v_20d:,.0f}')
print(f'全期30日均量: {avg_v_30d:,.0f}')
print(f'近10日/前10日量比: {avg_v_10d/avg_v_20d:.2f}x')
if avg_v_10d > avg_v_20d * 1.3:
    print('>>> 近期明显放量 - 资金活跃度提升 <<<')
elif avg_v_10d < avg_v_20d * 0.7:
    print('>>> 近期明显缩量 - 交投清淡 <<<')

print(f'\n--- 近15日逐日量价信号 ---')
for i in range(max(N-15, 1), N):
    k_t, k_y = klines[i], klines[i-1]
    vol_chg = k_t[5] / k_y[5] if k_y[5] > 0 else 1.0
    pct_chg = (k_t[2] - k_y[2]) / k_y[2] * 100
    signal = ''
    if vol_chg > 2.0 and pct_chg > 4: signal = 'FIRE 巨量突破'
    elif vol_chg > 1.5 and pct_chg > 2: signal = 'BULL 放量上涨'
    elif vol_chg > 1.5 and pct_chg < -2: signal = 'BEAR 放量下跌'
    elif vol_chg > 1.3 and abs(pct_chg) < 2: signal = 'WARN 放量滞涨'
    elif vol_chg < 0.6 and pct_chg > 0: signal = 'BULL 缩量上涨'
    elif vol_chg < 0.6 and pct_chg < -1: signal = 'NEUT 缩量下跌'
    else: signal = 'NEUT 正常'
    upper_s = (k_t[3] - max(k_t[1], k_t[2])) / max(k_t[1], k_t[2]) * 100
    lower_s = (min(k_t[1], k_t[2]) - k_t[4]) / min(k_t[1], k_t[2]) * 100
    extra = ''
    if lower_s > 3: extra += ' |长下影'
    if upper_s > 4: extra += ' |长上影'
    print(f'{k_t[0]}: V-ratio={vol_chg:.2f}x P={pct_chg:+.2f}% [{signal}{extra}]')

# ============================================================
# 方法2: 均线系统
# ============================================================
print(f'\n{"="*60}')
print('方法2: 均线系统')
print('='*60)

def calc_ma(data, period):
    result = [None] * len(data)
    for i in range(period-1, len(data)):
        result[i] = sum(data[i-period+1:i+1]) / period
    return result

ma5 = calc_ma(closes, 5)
ma10 = calc_ma(closes, 10)
ma20 = calc_ma(closes, 20)
ma30 = calc_ma(closes, 30)

idx = -1
print(f'\n--- 均线数值(最新日 {dates[idx]}) ---')
for name, ma in [('MA5', ma5), ('MA10', ma10), ('MA20', ma20), ('MA30', ma30)]:
    if ma[idx] is not None:
        pos = '站上 BULL' if closes[idx] > ma[idx] else '压制 BEAR'
        diff = (closes[idx] - ma[idx]) / ma[idx] * 100
        print(f'{name}: {ma[idx]:.2f}  现价{closes[idx]:.2f} (距{diff:+.2f}%)  {pos}')

ma_vals = [ma5[idx], ma10[idx], ma20[idx], ma30[idx]]
valid_mas = [m for m in ma_vals if m is not None]
if len(valid_mas) >= 4:
    bullish = all(valid_mas[i] >= valid_mas[i+1] for i in range(len(valid_mas)-1))
    bearish = all(valid_mas[i] <= valid_mas[i+1] for i in range(len(valid_mas)-1))
    if bullish:
        print('\n>>> 多头排列(MA5>MA10>MA20>MA30) - 上升趋势 <<<')
    elif bearish:
        print('\n>>> 空头排列(MA5<MA10<MA20<MA30) - 下降趋势 <<<')
    else:
        print('\n>>> 均线缠绕 - 震荡整理 <<<')

print(f'\n--- 金叉/死叉检测(近10日) ---')
for fast, slow, fname, sname in [(ma5, ma10, 'MA5','MA10'), (ma5, ma20, 'MA5','MA20'), (ma10, ma20, 'MA10','MA20')]:
    found = False
    for j in range(len(fast)-1, max(len(fast)-10, 1), -1):
        if fast[j] is None or slow[j] is None or fast[j-1] is None or slow[j-1] is None:
            continue
        if fast[j-1] <= slow[j-1] and fast[j] > slow[j]:
            print(f'GOLDEN_CROSS: {dates[j]} {fname}上穿{sname}')
            found = True; break
        if fast[j-1] >= slow[j-1] and fast[j] < slow[j]:
            print(f'DEATH_CROSS: {dates[j]} {fname}下穿{sname}')
            found = True; break
    if not found:
        print(f'{fname}/{sname}: 近10日无金叉/死叉')

if ma5[idx] and ma20[idx]:
    spread = (ma5[idx] - ma20[idx]) / ma20[idx] * 100
    print(f'\n--- 均线离散度 ---')
    print(f'MA5-MA20乖离率: {spread:.2f}%')
    if abs(spread) < 2:
        print('>>> 均线粘合 - 变盘前兆 <<<')
    elif abs(spread) > 10:
        print('>>> 均线大幅发散 - 趋势极端 <<<')
    else:
        print(f'>>> 均线离散度正常 ({spread:+.2f}%)')

# ============================================================
# 方法3: MACD
# ============================================================
print(f'\n{"="*60}')
print('方法3: MACD指标')
print('='*60)

def calc_ema(data, period):
    ema = [data[0]]
    k = 2 / (period + 1)
    for i in range(1, len(data)):
        ema.append(data[i] * k + ema[-1] * (1 - k))
    return ema

ema12 = calc_ema(closes, 12)
ema26 = calc_ema(closes, 26)
dif = [e12 - e26 for e12, e26 in zip(ema12, ema26)]
dea = [dif[0]]
for i in range(1, len(dif)):
    dea.append(dif[i] * 2/10 + dea[-1] * (1 - 2/10))
bar = [(dif[i] - dea[i]) * 2 for i in range(len(dif))]

print(f'\nDIF: {dif[-1]:.3f}')
print(f'DEA: {dea[-1]:.3f}')
print(f'BAR: {bar[-1]:.3f}')
print(f'状态: {"金叉(多头)" if dif[-1] > dea[-1] else "死叉(空头)"}')

print(f'\n--- MACD金叉/死叉(近10日) ---')
found_cross = False
for j in range(len(dif)-1, max(len(dif)-10, 1), -1):
    if dif[j-1] <= dea[j-1] and dif[j] > dea[j]:
        print(f'GOLDEN_CROSS MACD: {dates[j]}')
        found_cross = True; break
    if dif[j-1] >= dea[j-1] and dif[j] < dea[j]:
        print(f'DEATH_CROSS MACD: {dates[j]}')
        found_cross = True; break
if not found_cross:
    print('近10日无MACD金叉/死叉')

print(f'\n--- 零轴位置 ---')
print(f'DIF: {"上方(多头)" if dif[-1] > 0 else "下方(空头)"}')
print(f'DEA: {"上方" if dea[-1] > 0 else "下方"}')

bar_5d = bar[-5:]
bar_trend = '持续放大' if all(bar_5d[i] >= bar_5d[i-1] for i in range(1, len(bar_5d))) else \
            '持续缩小' if all(bar_5d[i] <= bar_5d[i-1] for i in range(1, len(bar_5d))) else '震荡'
print(f'\n--- BAR动能 ---')
bar_str = ', '.join([f'{x:.3f}' for x in bar_5d])
print(f'近5日BAR: [{bar_str}]')
print(f'趋势: {bar_trend}')

# 背离
print(f'\n--- 背离检测 ---')
recent_dif = dif[-30:]
recent_c = closes[-30:]
c_near_high = closes[-1] >= max(closes[-10:]) * 0.98
dif_from_high = len(recent_dif) > 0 and dif[-1] < max(recent_dif) * 0.9
c_near_low = closes[-1] <= min(closes[-10:]) * 1.02
dif_from_low = len(recent_dif) > 0 and dif[-1] > min(recent_dif) * 1.1

if c_near_high and dif_from_high:
    print('WARN 疑似顶背离 - 价格高位但动能不足')
elif c_near_low and dif_from_low:
    print('BULL 疑似底背离 - 价格低位但动能转强')
else:
    print('近期无明显顶/底背离')

# ============================================================
# 方法4: BOLL + RSI + KDJ
# ============================================================
print(f'\n{"="*60}')
print('方法4: BOLL + RSI + KDJ 综合指标')
print('='*60)

def calc_boll(closes, period=20, std_mult=2):
    upper, mid, lower = [], [], []
    for i in range(len(closes)):
        if i < period - 1:
            upper.append(None); mid.append(None); lower.append(None)
        else:
            m = sum(closes[i-period+1:i+1]) / period
            variance = sum((c - m) ** 2 for c in closes[i-period+1:i+1]) / period
            std = variance ** 0.5
            mid.append(m)
            upper.append(m + std_mult * std)
            lower.append(m - std_mult * std)
    return upper, mid, lower

boll_upper, boll_mid, boll_lower = calc_boll(closes)

def calc_rsi(closes, period=14):
    rsi = [None] * len(closes)
    if len(closes) < period + 1: return rsi
    gains, losses = [], []
    for i in range(1, period + 1):
        diff = closes[i] - closes[i-1]
        gains.append(max(diff, 0)); losses.append(max(-diff, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    rsi[period] = 100 - (100 / (1 + avg_gain / avg_loss)) if avg_loss > 0 else 100
    for i in range(period + 1, len(closes)):
        diff = closes[i] - closes[i-1]
        avg_gain = (avg_gain * (period - 1) + max(diff, 0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-diff, 0)) / period
        rsi[i] = 100 - (100 / (1 + avg_gain / avg_loss)) if avg_loss > 0 else 100
    return rsi

rsi = calc_rsi(closes)

def calc_kdj(closes, highs, lows, period=9):
    rsv = [None] * len(closes)
    for i in range(period - 1, len(closes)):
        high_n = max(highs[i-period+1:i+1])
        low_n = min(lows[i-period+1:i+1])
        rsv[i] = (closes[i] - low_n) / (high_n - low_n) * 100 if high_n > low_n else 50
    return rsv

rsv = calc_kdj(closes, highs, lows)

# BOLL
print(f'\n--- BOLL布林带(20,2) ---')
print(f'上轨: {boll_upper[-1]:.2f}')
print(f'中轨: {boll_mid[-1]:.2f}')
print(f'下轨: {boll_lower[-1]:.2f}')
band_width = (boll_upper[-1] - boll_lower[-1])
print(f'带宽: {band_width:.2f} ({band_width/boll_mid[-1]*100:.1f}%)')
bb_pos = (closes[-1] - boll_lower[-1]) / (boll_upper[-1] - boll_lower[-1]) * 100
print(f'现价BOLL位置: {bb_pos:.1f}%')
if bb_pos > 80:
    print('>>> 上轨附近 - 短期超买 <<<')
elif bb_pos < 20:
    print('>>> 下轨附近 - 短期超卖,关注支撑 <<<')
elif 40 < bb_pos < 60:
    print('>>> 中轨附近 - 震荡中性 <<<')

band_pct_val = (boll_upper[-1] - boll_lower[-1]) / boll_mid[-1] * 100
if band_pct_val < 15:
    print('>>> WARN 布林带收窄 - 变盘前兆 <<<')
elif band_pct_val > 30:
    print('>>> 布林带较宽 - 高波动运行 <<<')

# RSI
print(f'\n--- RSI(14) ---')
if rsi[-1] is not None:
    print(f'RSI: {rsi[-1]:.1f}')
    if rsi[-1] > 80: print('>>> RED 严重超买')
    elif rsi[-1] > 70: print('>>> YELLOW 超买')
    elif rsi[-1] < 20: print('>>> GREEN 严重超卖 - 强反弹需求')
    elif rsi[-1] < 30: print('>>> GREEN 超卖 - 反弹需求')
    elif rsi[-1] > 50: print('>>> 中性偏强')
    else: print('>>> 中性偏弱')
    if len(rsi) >= 6 and rsi[-1] is not None and rsi[-6] is not None:
        print(f'5日RSI变化: {rsi[-1]-rsi[-6]:+.1f}')

# KDJ
print(f'\n--- KDJ-RSV(9) ---')
if rsv[-1] is not None:
    print(f'RSV: {rsv[-1]:.1f}')
    if rsv[-1] > 80: print('>>> KDJ超买区')
    elif rsv[-1] < 20: print('>>> GREEN KDJ超卖区 - 短线反弹机会')
    else: print('>>> KDJ正常区间')

# 综合
print(f'\n--- 三指标综合 ---')
signals = []
if rsi[-1] is not None:
    if rsi[-1] < 30: signals.append(('RSI超卖','bullish',3))
    elif rsi[-1] > 70: signals.append(('RSI超买','bearish',3))
    elif rsi[-1] > 50: signals.append(('RSI偏强','bullish',1))
    else: signals.append(('RSI偏弱','bearish',1))
if rsv[-1] is not None:
    if rsv[-1] < 20: signals.append(('KDJ超卖','bullish',2))
    elif rsv[-1] > 80: signals.append(('KDJ超买','bearish',2))
if bb_pos < 20: signals.append(('BOLL低位','bullish',3))
elif bb_pos > 80: signals.append(('BOLL高位','bearish',2))
bull = sum(s[2] for s in signals if s[1]=='bullish')
bear = sum(s[2] for s in signals if s[1]=='bearish')
for s in signals: print(f'  {"BULL" if s[1]=="bullish" else "BEAR"} {s[0]}')
if bull > bear: print(f'>>> 综合偏多 (bull:{bull} bear:{bear})')
elif bear > bull: print(f'>>> 综合偏空 (bull:{bull} bear:{bear})')
else: print('>>> 中性')

# ============================================================
# 方法5: 威科夫模型
# ============================================================
print(f'\n{"="*60}')
print('方法5: 威科夫模型')
print('='*60)

def find_selling_climax(klines_v2, lookback=45):
    recent = klines_v2[-lookback:]
    max_vol_idx = max(range(len(recent)), key=lambda i: recent[i][5])
    max_vol_day = recent[max_vol_idx]
    is_low = max_vol_day[2] <= sorted([k[2] for k in recent])[len(recent)//4]
    next_day = recent[max_vol_idx + 1] if max_vol_idx + 1 < len(recent) else None
    reversal = next_day and next_day[2] > max_vol_day[2]
    return {'sc_date': max_vol_day[0], 'sc_price': max_vol_day[2],
            'sc_volume': max_vol_day[5], 'is_sc': is_low and (max_vol_day[2] > max_vol_day[1] or reversal)}

def find_sos(klines_v2, lookback=20):
    sos_days = []
    recent = klines_v2[-lookback:]
    for i in range(1, len(recent)):
        vol_chg = recent[i][5] / recent[i-1][5]
        pct_chg = (recent[i][2] - recent[i-1][2]) / recent[i-1][2] * 100
        if vol_chg > 1.5 and pct_chg > 3:
            sos_days.append({'date': recent[i][0], 'vol_ratio': vol_chg, 'pct_chg': pct_chg, 'close': recent[i][2]})
    return sos_days

def find_lps(klines_v2, sos_dates, lookback=15):
    if not sos_dates: return []
    first_sos_date = sos_dates[0]['date']
    lps_candidates = []
    recent = klines_v2[-lookback:]
    for i in range(1, len(recent)):
        if recent[i][0] <= first_sos_date: continue
        vol_chg = recent[i][5] / recent[i-1][5]
        pct_chg = (recent[i][2] - recent[i-1][2]) / recent[i-1][2] * 100
        if vol_chg < 0.7 and pct_chg < 0:
            lps_candidates.append({'date': recent[i][0], 'vol_ratio': vol_chg, 'pct_chg': pct_chg, 'price': recent[i][2], 'type': '缩量回踩=洗盘'})
    return lps_candidates

sc = find_selling_climax(klines)
sos_days = find_sos(klines)
lps_days = find_lps(klines, sos_days)

chg_5d = (closes[-1] - closes[-6]) / closes[-6] * 100 if len(closes) >= 6 else 0
chg_20d = (closes[-1] - closes[-21]) / closes[-21] * 100 if len(closes) >= 21 else 0
avg_v_5d = sum(volumes[-5:]) / 5
avg_v_20d_v2 = sum(volumes[-20:]) / 20
vol_expanding = avg_v_5d > avg_v_20d_v2 * 1.3

print(f'\n5日涨幅: {chg_5d:+.2f}%')
print(f'20日涨幅: {chg_20d:+.2f}%')
print(f'近5日均量 vs 20日均量: {avg_v_5d/avg_v_20d_v2:.2f}x')

print(f'\n--- 抛售高潮(SC) ---')
print(f'日期/价格/量: {sc["sc_date"]} / {sc["sc_price"]:.2f} / {sc["sc_volume"]:,.0f}')
print(f'是SC吗? {"是" if sc["is_sc"] else "不确定"}')

print(f'\n--- 强势信号(SOS) ---')
for s in sos_days:
    print(f'{s["date"]}: 量比{s["vol_ratio"]:.2f}x, +{s["pct_chg"]:.1f}% -> {s["close"]:.2f}')
if not sos_days: print('近20日无明显SOS')

print(f'\n--- 最后支撑点(LPS) ---')
for l in lps_days:
    print(f'{l["date"]}: {l["type"]}, 价{l["price"]:.2f}')
if not lps_days: print('近15日无明显LPS')

# 阶段
if chg_20d < -15 and sc['is_sc']:
    phase = 'MARKDOWN 下跌尾段 / 接近SC'
elif chg_20d < -10:
    phase = 'MARKDOWN 下跌中'
elif sos_days and not lps_days:
    phase = 'ACCUMULATION Phase D - SOS后等待回踩'
elif sos_days and lps_days and chg_5d > 3 and vol_expanding:
    phase = 'MARKUP 拉升初期'
elif lps_days and -2 < chg_5d < 3:
    phase = 'ACCUMULATION Phase E - LPS确认中'
elif chg_20d > 20 and vol_expanding:
    phase = 'MARKUP 拉升中'
else:
    phase = 'UNKNOWN - 无明显威科夫特征'

print(f'\n--- 阶段判断 ---')
print(f'>>> {phase} <<<')

# ============================================================
# 综合总结
# ============================================================
print(f'\n{"="*60}')
print('综合技术分析总结')
print('='*60)

bull_signals = 0
bear_signals = 0
details = []

# 量价
for i in range(max(N-5,1), N):
    vc = klines[i][5] / klines[i-1][5]
    pc = (klines[i][2] - klines[i-1][2]) / klines[i-1][2] * 100
    if vc > 1.5 and pc < -1.5:
        bear_signals += 1
        details.append(f'放量下跌({klines[i][0]})')
    elif vc < 0.7 and pc > 0:
        bull_signals += 1

# 均线
if ma5[-1] and ma10[-1] and ma20[-1]:
    if ma5[-1] < ma10[-1]:
        bear_signals += 1
        details.append('MA5<MA10(短期空头)')
    if closes[-1] < ma20[-1]:
        bear_signals += 1
        details.append(f'现价<MA20({ma20[-1]:.2f})')
    if closes[-1] < ma5[-1]:
        bear_signals += 1

# MACD
if dif[-1] < dea[-1]:
    bear_signals += 1
    details.append('MACD死叉状态')
if dif[-1] < 0:
    bear_signals += 1
    details.append('DIF零下(空头区域)')

# BOLL/RSI/KDJ
if rsi[-1] is not None and rsi[-1] < 30:
    bull_signals += 2
    details.append(f'RSI超卖({rsi[-1]:.1f})')
if rsv[-1] is not None and rsv[-1] < 20:
    bull_signals += 1
    details.append(f'KDJ超卖({rsv[-1]:.1f})')
if bb_pos < 20:
    bull_signals += 2
    details.append(f'BOLL下轨支撑({boll_lower[-1]:.2f})')

# 威科夫
if chg_20d < -10:
    bear_signals += 1
    details.append(f'20日跌幅超10%({chg_20d:+.1f}%)')

print(f'\n多头信号: {bull_signals}  空头信号: {bear_signals}')
print(f'\n关键信号明细:')
for d in details: print(f'  - {d}')

# 关键位
recent_high = max(highs[-20:])
recent_low = min(lows[-20:])
print(f'\n--- 关键技术位 ---')
print(f'20日最高: {recent_high:.2f}')
print(f'20日最低: {recent_low:.2f}')
print(f'最新收盘: {closes[-1]:.2f}')
print(f'MA20(中期): {ma20[-1]:.2f}')
print(f'BOLL下轨: {boll_lower[-1]:.2f}')
print(f'BOLL中轨: {boll_mid[-1]:.2f}')
print(f'近期强支撑: {recent_low:.2f} (20日低点)')
if closes[-1] < boll_lower[-1]:
    print(f'>>> WARN 收盘价已跌破BOLL下轨 - 极端超卖 <<<')

chg_10d = (closes[-1] - closes[-11]) / closes[-11] * 100 if len(closes) >= 11 else 0
print(f'\n--- 阶段涨跌幅 ---')
print(f'近5日: {chg_5d:+.2f}%')
print(f'近10日: {chg_10d:+.2f}%')
print(f'近20日: {chg_20d:+.2f}%')
print(f'60日最高: {max(closes):.2f}  60日最低: {min(closes):.2f}')
print(f'60日振幅: {(max(closes)-min(closes))/min(closes)*100:.1f}%')
