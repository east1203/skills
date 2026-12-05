#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
大宗商品价格走势图生成器 V2.0
数据源：新浪期货API（期货合约）+ 当前报价（现货品种）
输出：1年走势总览图 + 各商品1月走势详情图

用法：py chart_commodities.py [--output-dir <路径>]
"""

import requests, json, re, sys, os
from datetime import datetime, timedelta
from pathlib import Path

# ========== 配置 ==========
SINA_URL = "https://stock.finance.sina.com.cn/futures/api/jsonp.php/var%20_{code}=/InnerFuturesNewService.getDailyKLine?symbol={code}"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
COMMODITY_FILE = Path(__file__).parent / "references/commodity-list.json"
OUTPUT_DIR = Path(os.environ.get("USERPROFILE", "C:/Users/Public")) / "OneDrive/2. 学习/5. 投资/大宗商品追踪"

# ========== 现货价格快照（通过WebSearch定期更新） ==========
SPOT_PRICES = {
    'MO_SPOT': {'price': 5135, 'unit': '元/吨度', 'desc': '钼精矿 Mo40%', 'source': '同花顺iFind 2026-07-02'},
    'CO_SPOT': {'price': 38.5, 'unit': '万元/吨', 'desc': '电解钴 ≥99.8%', 'source': '华通有色 2026-07-02'},
    'SB_SPOT': {'price': 11.5, 'unit': '万元/吨', 'desc': '锑锭 1# 99.85%', 'source': '生意社 2026-07-02'},
    'W_SPOT':  {'price': 47.0, 'unit': '万元/吨', 'desc': '黑钨精矿 ≥65%', 'source': '中钨在线 2026-07-02'},
}

# ========== 现货品种历史月线数据（通过WebSearch定期更新，每1-2月补充一次） ==========
# 格式: {code: [(date, price), ...]}
SPOT_HISTORY = {
    'MO_SPOT': [  # 钼精矿 Mo40% 元/吨度
        ('2025-12-15', 3800), ('2026-01-15', 4012), ('2026-02-15', 4135),
        ('2026-03-15', 4400), ('2026-04-15', 4800), ('2026-05-15', 5235),
        ('2026-05-25', 5150), ('2026-06-15', 5140), ('2026-07-02', 5135),
    ],
    'CO_SPOT': [  # 电解钴 万元/吨
        ('2026-01-05', 49.3), ('2026-01-20', 45.0), ('2026-01-31', 43.7),
        ('2026-02-10', 42.5), ('2026-02-28', 44.0),
        ('2026-03-05', 43.7), ('2026-03-15', 41.5), ('2026-03-31', 41.0),
        ('2026-04-15', 42.0), ('2026-04-30', 42.2),
        ('2026-05-15', 42.5), ('2026-05-31', 42.7),
        ('2026-06-10', 40.0), ('2026-06-20', 38.5), ('2026-06-30', 38.0),
        ('2026-07-02', 38.5),
    ],
    'SB_SPOT': [  # 锑锭 1# 万元/吨
        ('2026-01-15', 16.2), ('2026-01-31', 16.4),
        ('2026-02-15', 16.2),
        ('2026-03-10', 17.0), ('2026-03-18', 17.2), ('2026-03-31', 16.8),
        ('2026-04-15', 16.7), ('2026-04-30', 16.5),
        ('2026-05-10', 16.0), ('2026-05-20', 15.0), ('2026-05-31', 14.5),
        ('2026-06-05', 13.5), ('2026-06-15', 12.5), ('2026-06-25', 11.8), ('2026-06-30', 11.7),
        ('2026-07-02', 11.5),
    ],
    'W_SPOT': [  # 黑钨精矿 65% 万元/吨
        ('2026-01-10', 48.0), ('2026-01-20', 50.0), ('2026-01-31', 51.1),
        ('2026-02-10', 60.0), ('2026-02-20', 68.0), ('2026-02-28', 68.5),
        ('2026-03-05', 80.0), ('2026-03-10', 92.0), ('2026-03-15', 100.0),
        ('2026-03-18', 102.0), ('2026-03-25', 95.0), ('2026-03-31', 88.7),
        ('2026-04-15', 80.0), ('2026-04-30', 72.0),
        ('2026-05-10', 60.0), ('2026-05-15', 50.0), ('2026-05-20', 42.0), ('2026-05-31', 51.3),
        ('2026-06-10', 52.0), ('2026-06-20', 50.0), ('2026-06-30', 50.2),
        ('2026-07-02', 47.0),
    ],
}

def get_spot_history(code):
    """将现货历史数据转换为与期货数据同格式的列表"""
    raw = SPOT_HISTORY.get(code, [])
    result = []
    for date_str, price in raw:
        try:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            result.append({
                'date': dt, 'open': price, 'close': price,
                'high': price, 'low': price, 'volume': 0
            })
        except:
            pass
    result.sort(key=lambda x: x['date'])
    return result

# ========== 颜色方案 ==========
COLORS = {
    'AU0': '#D4AF37', 'AG0': '#A8A8A8', 'CU0': '#B87333', 'AL0': '#C0C0C0',
    'PB0': '#4A4A4A', 'ZN0': '#8B9DC3', 'NI0': '#5D8C6B', 'SN0': '#7B8FA1',
    'RB0': '#E74C3C', 'HC0': '#E67E22', 'I0': '#8E44AD', 'JM0': '#2C3E50',
    'J0': '#1A252F', 'SC0': '#F39C12', 'MA0': '#3498DB', 'LC0': '#1ABC9C',
    'SI0': '#9B59B6',
}
CATEGORY_COLORS = {
    '贵金属': '#D4AF37', '工业金属': '#B87333', '能源': '#F39C12',
    '新能源金属': '#1ABC9C', '小金属（现货）': '#9B59B6',
}

# ========== 数据获取 ==========
def fetch_futures_data(code):
    """获取期货连续合约日K线数据"""
    url = SINA_URL.format(code=code)
    try:
        r = requests.get(url, headers={'User-Agent': UA}, timeout=15,
                         proxies={'http': None, 'https': None})
        match = re.search(r'\((\[.*\])\)', r.text, re.DOTALL)
        if not match:
            return []
        data = json.loads(match.group(1))
        return data
    except Exception as e:
        print(f"  [ERROR] {code}: {e}")
        return []

def filter_last_year(data):
    """筛选最近1年的数据"""
    cutoff = datetime.now() - timedelta(days=365)
    result = []
    for d in data:
        try:
            dt = datetime.strptime(d['d'], '%Y-%m-%d')
            if dt >= cutoff:
                result.append({
                    'date': dt, 'open': float(d['o']), 'close': float(d['c']),
                    'high': float(d['h']), 'low': float(d['l']), 'volume': int(d.get('v', 0))
                })
        except:
            pass
    return result

def filter_last_month(data):
    """筛选最近1个月的数据"""
    cutoff = datetime.now() - timedelta(days=35)
    return [d for d in data if d['date'] >= cutoff]

# ========== 现货报价卡片（HTML/Markdown输出） ==========
def spot_price_text(code):
    s = SPOT_PRICES.get(code, {'price': 'N/A', 'unit': '', 'desc': '', 'source': ''})
    return f"{s['desc']}: {s['price']} {s['unit']}  ({s['source']})"

# ========== 绘图 ==========
def create_charts(all_items, futures_data, spot_codes, output_dir):
    """生成走势图"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import numpy as np
    from matplotlib.patches import FancyBboxPatch

    # ---- 中文字体设置 ----
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['figure.dpi'] = 150

    today_str = datetime.now().strftime("%Y-%m-%d")
    n_futures = len(futures_data)

    # ====== 图1: 1年走势总览 ======
    # 布局：期货用折线图 + 现货用卡片
    n_plots = n_futures
    if n_plots == 0:
        print("  No futures data to plot.")
        return

    cols = 2
    rows = (n_plots + cols - 1) // cols
    # 需要额外一行放现货报价
    spot_rows = 1 if spot_codes else 0
    total_rows = rows + spot_rows

    fig = plt.figure(figsize=(20, 5*total_rows + 2*spot_rows))

    # ---- 网格布局：上面是期货折线，下面是现货卡片 ----
    gs = fig.add_gridspec(total_rows, cols, hspace=0.30, wspace=0.15)

    fig.suptitle(f'大宗商品价格走势总览（1年） — {today_str}',
                 fontsize=18, fontweight='bold', y=0.98)

    # 绘制期货折线图
    for i, (code, item) in enumerate(futures_data):
        row_idx = i // cols
        col_idx = i % cols
        ax = fig.add_subplot(gs[row_idx, col_idx])

        name = item['name']
        unit = item['unit']
        klines = item['data_1y']
        color = COLORS.get(code, '#3498DB')

        if not klines or len(klines) < 5:
            ax.text(0.5, 0.5, f'{name}\n数据不足', ha='center', va='center', fontsize=12,
                    transform=ax.transAxes)
            ax.set_title(f'{name} [{unit}]', fontsize=11, fontweight='bold')
            continue

        dates = [k['date'] for k in klines]
        closes = [k['close'] for k in klines]

        base = closes[0] if closes else 1
        pct_chg = [(c / base - 1) * 100 for c in closes]

        # 收盘价线
        ax2 = ax.twinx()
        line1, = ax.plot(dates, closes, color=color, linewidth=2.2, alpha=0.85, label='收盘价')
        ax2.plot(dates, pct_chg, color='#95A5A6', linewidth=1.0, alpha=0.4, linestyle='--', label='涨跌幅%')

        # 当前价格标注
        latest_close = closes[-1]
        latest_date = dates[-1]
        prev_close = closes[-2] if len(closes) > 1 else latest_close
        chg = latest_close - prev_close
        chg_pct = (chg / prev_close) * 100
        label_color = '#E74C3C' if chg >= 0 else '#2ECC71'
        arrow = '↑' if chg >= 0 else '↓'
        ax.annotate(f'{latest_close:,.0f} {arrow} {chg_pct:+.1f}%',
                    xy=(latest_date, latest_close),
                    xytext=(10, -15), textcoords='offset points',
                    fontsize=11, fontweight='bold', color=label_color,
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='#FFFFF0',
                              edgecolor=label_color, alpha=0.9))

        # 高低点
        max_idx = closes.index(max(closes))
        min_idx = closes.index(min(closes))
        ax.annotate(f'H:{closes[max_idx]:,.0f}', xy=(dates[max_idx], closes[max_idx]),
                    xytext=(5, 5), textcoords='offset points', fontsize=7.5,
                    color='#E74C3C', alpha=0.6)
        ax.annotate(f'L:{closes[min_idx]:,.0f}', xy=(dates[min_idx], closes[min_idx]),
                    xytext=(5, -10), textcoords='offset points', fontsize=7.5,
                    color='#27AE60', alpha=0.6)

        ax.set_title(f'{code} — {name} [{unit}]', fontsize=11, fontweight='bold', color='#2C3E50')
        ax.set_ylabel(unit, color=color, fontsize=9)
        ax2.set_ylabel('涨跌幅%', color='#95A5A6', fontsize=9)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m月'))
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
        ax.tick_params(axis='x', rotation=0, labelsize=8)
        ax.grid(True, alpha=0.15, linestyle='--')
        ax.legend([line1], [f'{name}'], loc='upper left', fontsize=8)

        # 统计
        avg_c = sum(closes)/len(closes)
        ax.text(0.01, 0.95, f'H:{max(closes):,.0f}  L:{min(closes):,.0f}  Avg:{avg_c:,.0f}',
                transform=ax.transAxes, fontsize=6.5, color='#7F8C8D', va='top',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.7))

    # 填充剩余空白子图位置
    for i in range(n_plots, rows * cols):
        row_idx = i // cols
        col_idx = i % cols
        if row_idx < rows:
            ax = fig.add_subplot(gs[row_idx, col_idx])
            ax.set_visible(False)

    # ---- 现货报价行 ----
    if spot_codes:
        spot_row = rows  # 现货行在最后
        for j, code in enumerate(spot_codes):
            if j >= cols:
                break
            ax = fig.add_subplot(gs[spot_row, j])
            ax.axis('off')
            s = SPOT_PRICES.get(code, {})
            name = ''
            price = 'N/A'
            unit_s = ''
            desc = ''
            source_s = ''
            # 从 all_items 找名称
            for cat in all_items:
                for item in cat['items']:
                    if item['code'] == code:
                        name = item['name']
                        unit_s = item['unit']
                        break
            if s:
                price = s.get('price', 'N/A')
                desc = s.get('desc', '')
                source_s = s.get('source', '')

            # 画卡片背景
            card_color = '#2C2C28'
            rect = FancyBboxPatch((0.05, 0.05), 0.9, 0.9,
                                   boxstyle="round,pad=0.1",
                                   facecolor=card_color, edgecolor=CATEGORY_COLORS.get('小金属（现货）', '#9B59B6'),
                                   linewidth=2, transform=ax.transAxes)
            ax.add_patch(rect)

            # 大号价格
            price_str = f'{price}' if isinstance(price, str) else f'{price:,.0f}' if isinstance(price, (int, float)) and price > 100 else f'{price}'
            ax.text(0.5, 0.65, f'{name}', ha='center', va='center', fontsize=14,
                    fontweight='bold', color='#D4CFC4', transform=ax.transAxes)
            ax.text(0.5, 0.40, f'{price_str} {unit_s}', ha='center', va='center', fontsize=18,
                    fontweight='bold', color='#E74C3C', transform=ax.transAxes)
            ax.text(0.5, 0.18, desc, ha='center', va='center', fontsize=9,
                    color='#9E9E90', transform=ax.transAxes)
            ax.text(0.5, 0.05, source_s, ha='center', va='bottom', fontsize=7,
                    color='#737368', fontstyle='italic', transform=ax.transAxes)

    plt.savefig(output_dir / f'大宗商品1年走势_{datetime.now().strftime("%Y%m%d")}.png',
                bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"  [SAVED] 1年走势总览")

    # ====== 图2: 各商品1月走势详情（仅期货） ======
    month_dir = output_dir / '月度详情'
    month_dir.mkdir(exist_ok=True)

    for code, item in futures_data:
        name = item['name']
        unit = item['unit']
        klines_1m = item['data_1m']
        klines_1y = item['data_1y']
        color = COLORS.get(code, '#3498DB')

        if not klines_1m or len(klines_1m) < 3:
            continue

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8),
                                         gridspec_kw={'height_ratios': [3, 1]})
        fig.suptitle(f'{name}（{code}）— 近1月走势  [{unit}]  截止{today_str}',
                     fontsize=16, fontweight='bold')

        dates_1m = [k['date'] for k in klines_1m]
        closes_1m = [k['close'] for k in klines_1m]
        highs_1m = [k['high'] for k in klines_1m]
        lows_1m = [k['low'] for k in klines_1m]
        volumes_1m = [k['volume'] / 10000 for k in klines_1m]

        # 上子图
        ax1.fill_between(dates_1m, lows_1m, highs_1m, alpha=0.12, color=color)
        ax1.plot(dates_1m, closes_1m, color=color, linewidth=2.5,
                 marker='o', markersize=4, label='收盘价')
        ax1.plot(dates_1m, highs_1m, color=color, linewidth=0.8, alpha=0.35, linestyle=':')
        ax1.plot(dates_1m, lows_1m, color=color, linewidth=0.8, alpha=0.35, linestyle=':')

        # 每日涨跌标注
        for j in range(1, len(dates_1m)):
            chg_d = closes_1m[j] - closes_1m[j-1]
            color_bar = '#E74C3C' if chg_d >= 0 else '#2ECC71'
            ax1.annotate(f'{closes_1m[j]:,.0f}',
                        xy=(dates_1m[j], closes_1m[j]),
                        fontsize=6, ha='center',
                        va='bottom' if chg_d >= 0 else 'top',
                        color=color_bar, fontweight='bold')

        # 关键位
        max_1m = max(closes_1m)
        min_1m = min(closes_1m)
        ax1.axhline(y=max_1m, color='#E74C3C', linestyle='--', alpha=0.3, linewidth=0.8)
        ax1.axhline(y=min_1m, color='#27AE60', linestyle='--', alpha=0.3, linewidth=0.8)
        ax1.text(dates_1m[-1], max_1m, f'  H:{max_1m:,.0f}', fontsize=9,
                 color='#E74C3C', fontweight='bold')
        ax1.text(dates_1m[-1], min_1m, f'  L:{min_1m:,.0f}', fontsize=9,
                 color='#27AE60', fontweight='bold')

        # MA5
        if len(closes_1m) >= 5:
            ma5 = [None]*4 + [sum(closes_1m[j-4:j+1])/5 for j in range(4, len(closes_1m))]
            ax1.plot(dates_1m, ma5, color='#F39C12', linewidth=1.2, alpha=0.6,
                     linestyle='--', label='MA5')

        ax1.set_ylabel(f'价格 ({unit})', fontsize=11)
        ax1.grid(True, alpha=0.2)
        ax1.legend(loc='upper left', fontsize=9)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
        ax1.tick_params(axis='x', rotation=30)

        # 下子图：成交量
        bar_colors = ['#3498DB']
        for j in range(1, len(closes_1m)):
            bar_colors.append('#E74C3C' if closes_1m[j] >= closes_1m[j-1] else '#2ECC71')
        ax2.bar(dates_1m, volumes_1m, color=bar_colors, alpha=0.6, width=0.6)
        ax2.set_ylabel('成交量 (万手)', fontsize=10)
        ax2.grid(True, alpha=0.2)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
        ax2.tick_params(axis='x', rotation=30)

        # 统计面板
        pct_range = (max_1m-min_1m)/min_1m*100
        total_chg = closes_1m[-1]-closes_1m[0]
        total_pct = (closes_1m[-1]/closes_1m[0]-1)*100
        stats = (f"开盘:{closes_1m[0]:,.0f}  收盘:{closes_1m[-1]:,.0f}  "
                 f"最高:{max_1m:,.0f}  最低:{min_1m:,.0f}  "
                 f"振幅:{pct_range:.1f}%  "
                 f"涨幅:{total_chg:+,.0f} ({total_pct:+.1f}%)")
        fig.text(0.5, 0.01, stats, ha='center', fontsize=9,
                 bbox=dict(boxstyle='round', facecolor='#F8F9FA', edgecolor='#DEE2E6'))

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        safe_name = name.replace('/', '_').replace('\\', '_')
        fig.savefig(month_dir / f'{code}_{safe_name}_近1月走势_{datetime.now().strftime("%Y%m%d")}.png',
                    bbox_inches='tight', facecolor='white')
        plt.close(fig)
        print(f"  [SAVED] {name} 1月走势")

    print(f"\n[DONE] 全部图表已保存至: {output_dir}")

# ========== 主函数 ==========
def main():
    import argparse
    parser = argparse.ArgumentParser(description='大宗商品价格走势图生成器')
    parser.add_argument('--output-dir', type=str, default=str(OUTPUT_DIR))
    parser.add_argument('--codes', type=str, nargs='+', default=None,
                        help='指定商品代码，默认全部')
    args = parser.parse_args()

    if not COMMODITY_FILE.exists():
        print(f"[ERROR] 找不到商品列表: {COMMODITY_FILE}")
        sys.exit(1)

    with open(COMMODITY_FILE, 'r', encoding='utf-8') as f:
        commodity_list = json.load(f)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"========== 大宗商品价格走势图 V2.0 ==========")
    print(f"输出目录: {output_dir}")
    print(f"数据源: 新浪期货API + 现货报价")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")

    # 展开所有商品
    all_items = commodity_list['categories']
    futures_items = []  # 有期货合约的
    spot_items = []     # 仅现货报价的

    for cat in all_items:
        for item in cat['items']:
            if args.codes and item['code'] not in args.codes:
                continue
            if item['type'] == 'futures':
                futures_items.append(item)
            else:
                spot_items.append(item)

    # 获取期货数据
    futures_data = []
    for item in futures_items:
        code = item['code']
        name = item['name']
        print(f"[FETCH] {code} {name}...", end=' ')
        raw = fetch_futures_data(code)
        if not raw:
            print("FAILED")
            continue
        data_1y = filter_last_year(raw)
        data_1m = filter_last_month(data_1y)
        if not data_1y:
            print("no data")
            continue
        last = data_1y[-1]
        print(f"OK ({len(data_1y)}条/1y, {len(data_1m)}条/1m) [{last['date'].strftime('%m-%d')}] {last['close']:,.0f}")
        futures_data.append((code, {
            'name': name, 'unit': item['unit'],
            'data_1y': data_1y, 'data_1m': data_1m,
            'note': item.get('note', '')
        }))

    # 现货品种：用历史数据进行图（有月线数据的画走势图，没有的仅显示报价卡片）
    spot_data = []
    spot_card_only = []
    for item in spot_items:
        code = item['code']
        name = item['name']
        unit = item['unit']
        hist = get_spot_history(code)
        if hist and len(hist) >= 3:
            data_1y = hist  # 全部作为1年数据
            data_1m = filter_last_month(data_1y)
            last = data_1y[-1]
            print(f"  {name}: {len(hist)}条月线数据 [{last['date'].strftime('%m-%d')}] {last['close']}")
            futures_data.append((code, {
                'name': name, 'unit': unit,
                'data_1y': data_1y, 'data_1m': data_1m,
                'note': 'spot'
            }))
        else:
            spot_card_only.append(code)
            desc = SPOT_PRICES.get(code, {})
            p = desc.get('price', 'N/A')
            print(f"  {name}: {p} {unit} (仅快照)")

    # 生成图表
    spot_card_codes = spot_card_only
    if futures_data:
        print(f"\n[PLOT] 生成图表 ({len([x for x in futures_data if x[1].get('note')!='spot'])}个期货+{len([x for x in futures_data if x[1].get('note')=='spot'])}个现货走势+{len(spot_card_codes)}个快照)...")
        create_charts(all_items, futures_data, spot_card_codes, output_dir)

        # 输出价格摘要
        print(f"\n========== 当前价格一览 ==========")
        for code, item in futures_data:
            last = item['data_1y'][-1]
            is_spot = item.get('note') == 'spot'
            print(f"  {item['name']:<22s} {last['close']:>10,.0f} {item['unit']:<10s}{'(现货走势图)' if is_spot else ''}")
        for code in spot_card_codes:
            s = SPOT_PRICES.get(code, {})
            p = s.get('price', 'N/A')
            for cat in all_items:
                for it in cat['items']:
                    if it['code'] == code:
                        print(f"  {it['name']:<22s} {str(p):>10s} {it['unit']:<10s}(仅快照)")
                        break

        print(f"\n[OUTPUT] 图表路径: {output_dir}")
        print(f"[OUTPUT] HTML看板: {output_dir / 'index.html'}")
    else:
        print("[ERROR] 没有获取到任何数据")

if __name__ == '__main__':
    main()
