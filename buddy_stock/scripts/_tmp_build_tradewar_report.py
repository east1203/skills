# -*- coding: utf-8 -*-
"""生成《贸易战与出口管制：A股受益地图与20万配置》专题 HTML"""
import json, os, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

OUT = r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\分析报告\专题研究\贸易战与出口管制_受益板块与20万配置_2026-12-02.html"

CSS = r"""
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#f5f2ea;--bg2:#efece2;--card:#fffdf8;--card2:#faf7ee;--bd:#e6dfd1;--bd2:#cfc7b6;--t:#26241e;--t2:#5c574c;--tm:#8b8476;--accent:#2b786e;--accent2:#6255a5;--up:#b23f32;--down:#2f7a3a;--gold:#9a6d12;--gold2:#c08a2e;--nav:rgba(250,248,242,.94);--overlay:rgba(40,35,25,.45);--shadow:0 1px 3px rgba(60,50,30,.06);--serif:"Songti SC","STSong","Noto Serif SC","SimSun",serif}
html.dark{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card2:#22221d;--bd:#2a2a25;--bd2:#3d3d35;--t:#d4cfc4;--t2:#9e9e90;--tm:#737368;--accent:#5eaaa0;--accent2:#9b8ec4;--up:#d4756b;--down:#6b9e6b;--gold:#d4a853;--gold2:#e0b86a;--nav:rgba(15,15,13,.94);--overlay:rgba(0,0,0,.72);--shadow:none}
body{background:var(--bg);color:var(--t);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.7;-webkit-font-smoothing:antialiased}
body::before{content:"";position:fixed;inset:0;pointer-events:none;background:radial-gradient(900px 500px at 8% -6%,rgba(154,109,18,.09),transparent 60%),radial-gradient(820px 520px at 96% 2%,rgba(43,120,110,.08),transparent 62%);z-index:-1}
html.dark body::before{background:radial-gradient(900px 500px at 8% -6%,rgba(212,168,83,.06),transparent 60%),radial-gradient(820px 520px at 96% 2%,rgba(94,170,160,.06),transparent 62%)}
a{color:var(--accent);text-decoration:none}
.nav{position:sticky;top:0;z-index:50;background:var(--nav);backdrop-filter:blur(12px);border-bottom:1px solid var(--bd)}
.nav-inner{max-width:1280px;margin:0 auto;display:flex;align-items:center;gap:18px;padding:10px 22px}
.brand{display:flex;align-items:center;gap:10px;white-space:nowrap}
.brand-mark{width:34px;height:34px;border-radius:9px;background:linear-gradient(135deg,var(--gold),var(--accent));color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:15px}
.brand b{display:block;font-size:14px;letter-spacing:.5px}
.brand small{display:block;font-size:10px;color:var(--tm);letter-spacing:.5px}
.tabs{display:flex;gap:4px;overflow-x:auto;flex:1;scrollbar-width:none}
.tabs::-webkit-scrollbar{display:none}
.tab{border:0;background:transparent;color:var(--t2);font-size:13px;padding:8px 10px;border-radius:8px;cursor:pointer;white-space:nowrap;font-family:inherit}
.tab:hover{background:var(--card2);color:var(--t)}
.tab.active{background:var(--t);color:var(--bg);font-weight:600}
.theme-btn{border:1px solid var(--bd2);background:var(--card);color:var(--t2);border-radius:9px;padding:7px 10px;font-size:12px;cursor:pointer;white-space:nowrap}
main{max-width:1280px;margin:0 auto;padding:26px 22px 60px}
.panel{display:none}
.panel.active{display:block;animation:fade .35s ease}
@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.hero{display:grid;grid-template-columns:1.35fr .9fr;gap:26px;align-items:stretch;padding:18px 0 24px}
.eyebrow{font-size:11px;letter-spacing:2.2px;color:var(--gold);font-weight:700;margin-bottom:12px}
h1{font-family:var(--serif);font-size:clamp(30px,4.2vw,50px);line-height:1.18;letter-spacing:-1px;font-weight:700}
.grad{background:linear-gradient(100deg,var(--gold),var(--accent));-webkit-background-clip:text;background-clip:text;color:transparent}
.lede{color:var(--t2);font-size:15px;margin-top:16px;max-width:720px}
.hero-tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
.tag{font-size:11px;padding:5px 9px;border:1px solid var(--bd2);border-radius:999px;color:var(--t2);background:var(--card)}
.hero-stats{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.stat{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:14px 14px 12px;box-shadow:var(--shadow)}
.stat .sv{font-family:var(--serif);font-size:24px;font-weight:700;line-height:1.1}
.stat .sl{font-size:11px;color:var(--t2);margin-top:5px}
.stat .ss{font-size:10px;color:var(--tm);margin-top:2px}
.stat.gold .sv{color:var(--gold)}.stat.accent .sv{color:var(--accent)}.stat.up .sv{color:var(--up)}.stat.down .sv{color:var(--down)}
.card{background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:20px;box-shadow:var(--shadow);margin-bottom:18px}
.card h2{font-family:var(--serif);font-size:20px;margin-bottom:8px;letter-spacing:-.3px}
.card h3{font-size:15px;margin:16px 0 8px}
.card p{color:var(--t2);font-size:13.5px}
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.grid-3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.grid-4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.callout{border-left:3px solid var(--gold);background:linear-gradient(90deg,rgba(154,109,18,.07),transparent);padding:14px 16px;border-radius:0 10px 10px 0;margin:14px 0;font-size:13.5px;color:var(--t2)}
.callout b{color:var(--t)}
.callout.ok{border-color:var(--accent);background:linear-gradient(90deg,rgba(43,120,110,.07),transparent)}
.callout.risk{border-color:var(--up);background:linear-gradient(90deg,rgba(178,63,50,.07),transparent)}
.tbl{width:100%;border-collapse:collapse;font-size:12.5px;background:var(--card);border-radius:12px;overflow:hidden}
.tbl th{background:var(--card2);color:var(--t2);font-weight:600;text-align:left;padding:10px 10px;border-bottom:1px solid var(--bd2);white-space:nowrap;font-size:11.5px}
.tbl td{padding:9px 10px;border-bottom:1px solid var(--bd);vertical-align:top}
.tbl tr:last-child td{border-bottom:0}
.tbl tr:hover td{background:var(--card2)}
.tbl .num{font-variant-numeric:tabular-nums;white-space:nowrap}
.up{color:var(--up);font-weight:600}.down{color:var(--down);font-weight:600}.muted{color:var(--tm);font-size:11.5px}
.pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap}
.b-core{background:rgba(43,120,110,.13);color:var(--accent)}
.b-flex{background:rgba(154,109,18,.13);color:var(--gold)}
.b-theme{background:rgba(98,85,165,.14);color:var(--accent2)}
.b-avoid{background:rgba(139,132,118,.15);color:var(--tm)}
.b-up{background:rgba(178,63,50,.12);color:var(--up)}
.b-down{background:rgba(47,122,58,.12);color:var(--down)}
.co{cursor:pointer;color:var(--t);font-weight:600;border-bottom:1px dashed var(--bd2)}
.co:hover{color:var(--accent)}
.co em{font-style:normal;color:var(--tm);font-weight:400;font-size:10.5px;margin-left:4px}
.timeline{position:relative;margin:10px 0 0 6px;padding-left:20px;border-left:1px solid var(--bd2)}
.tl-item{position:relative;padding:0 0 16px 8px}
.tl-item::before{content:"";position:absolute;left:-25px;top:6px;width:9px;height:9px;border-radius:50%;background:var(--gold);border:2px solid var(--bg)}
.tl-date{font-size:11px;color:var(--gold);font-weight:700;letter-spacing:.5px}
.tl-body{font-size:13px;color:var(--t2);margin-top:2px}
.chart{width:100%;height:420px;background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:6px}
.chart-fallback{display:flex;align-items:center;justify-content:center;height:100%;color:var(--tm);font-size:13px}
.kpi{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}
.kpi .stat{flex:1;min-width:150px}
.mini{font-size:11.5px;color:var(--tm)}
.hl{color:var(--gold);font-weight:600}.warn{color:var(--up);font-weight:600}.ok{color:var(--accent);font-weight:600}
.modal{position:fixed;inset:0;background:var(--overlay);display:none;align-items:center;justify-content:center;z-index:100;padding:20px}
.modal.show{display:flex}
.modal-card{background:var(--card);border:1px solid var(--bd2);border-radius:18px;max-width:760px;width:100%;max-height:88vh;overflow:auto;padding:24px;position:relative;box-shadow:0 20px 60px rgba(0,0,0,.25)}
.modal-close{position:absolute;right:14px;top:12px;border:0;background:var(--card2);color:var(--t2);width:30px;height:30px;border-radius:50%;font-size:18px;cursor:pointer}
.m-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.m-head h3{font-family:var(--serif);font-size:24px;margin:0}
.m-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:12px 0}
.m-item{background:var(--card2);border:1px solid var(--bd);border-radius:10px;padding:9px 10px}
.m-item .k{font-size:10px;color:var(--tm)}
.m-item .v{font-size:14px;font-weight:700;margin-top:2px}
.m-advice{background:linear-gradient(90deg,rgba(154,109,18,.1),rgba(43,120,110,.08));border:1px solid var(--bd2);border-radius:12px;padding:12px 14px;font-size:13px;margin:10px 0}
.m-cols{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-top:10px}
.m-cols h4{font-size:12px;margin-bottom:6px;color:var(--t2)}
.m-cols ul{padding-left:16px;font-size:12px;color:var(--t2)}
.m-cols li{margin-bottom:4px}
.src{font-size:11.5px;color:var(--tm);line-height:1.9;word-break:break-all}
.src a{color:var(--accent)}
footer{max-width:1280px;margin:0 auto;padding:20px 22px 50px;color:var(--tm);font-size:11px;border-top:1px solid var(--bd)}
@media(max-width:980px){.hero{grid-template-columns:1fr}.grid-3,.grid-4{grid-template-columns:1fr 1fr}.nav-inner{flex-wrap:wrap}.tabs{order:3;flex-basis:100%}.m-grid{grid-template-columns:1fr 1fr}.m-cols{grid-template-columns:1fr}}
@media(max-width:620px){.grid-2,.grid-3,.grid-4,.hero-stats{grid-template-columns:1fr}.tbl{font-size:11px}.tbl th,.tbl td{padding:7px 6px}main{padding:16px 12px 40px}}
"""

def table(headers, rows, cls="tbl"):
    th = "".join(f"<th>{h}</th>" for h in headers)
    trs = []
    for row in rows:
        tds = []
        for cell in row:
            if isinstance(cell, tuple):
                tds.append(f'<td class="{cell[1]}">{cell[0]}</td>')
            else:
                tds.append(f"<td>{cell}</td>")
        trs.append("<tr>" + "".join(tds) + "</tr>")
    return f'<div style="overflow-x:auto"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'

def co(name, code):
    return f'<a class="co" onclick="openModal(\'{code}\')">{name}<em>{code}</em></a>'

def pill(t, c="b-core"):
    return f'<span class="pill {c}">{t}</span>'

def stat(v, l, s="", c=""):
    return f'<div class="stat {c}"><div class="sv">{v}</div><div class="sl">{l}</div><div class="ss">{s}</div></div>'

def phead(kicker, title, sub):
    return f'<div class="eyebrow">{kicker}</div><h2 style="font-family:var(--serif);font-size:27px;margin-bottom:6px;letter-spacing:-.5px">{title}</h2><p class="muted" style="margin-bottom:16px">{sub}</p>'

# ---------------- 数据 ----------------
HOME_STATS = [
 ("28.5万吨","2026稀土开采配额","同比+5%；中重稀土仅+2.6%","gold"),
 ("73.0万元/吨","氧化镨钕（11/30）","同比+30.8%；1-11月均价同比+53.2%","up"),
 ("39.5万元/吨","65%黑钨精矿（11/27）","近30日+12.95%；对日出口归零","up"),
 ("26%","半导体设备国产化率（2026E）","2024年16% → 2028E 43%","accent"),
 ("3,667.76","上证指数（12/2收盘）","YTD -7.6%；距5月高点-13.9%",""),
 ("20万元","本次计划参与金额","55%个股 / 33%ETF / 12%现金","gold"),
]

SCENARIOS = [
 ("基准：休战再延3个月","45%","12/14-15 G20达成延长；稀土政策延续","稀土、钨、半导体设备","农业、黄金","按计划分批，战略金属为主"),
 ("升级：谈崩/关税升至40%","35%","1/10前未延长；美方加税；中方管制扩围","稀土、钨、锑、军工","航运、消费电子、美链","第二批只加战略金属；半导体减半"),
 ("缓和：全面协议/管制放松","20%","大幅降税+许可放松","半导体、航运、消费","稀土、钨（政策溢价回吐）","第二批转向半导体；稀土ETF减半"),
]

RANK = [
 ("1","稀土永磁","中国掌握冶炼分离与配额；中重稀土近乎零增长，海外补库","配额28.5万吨(+5%)；镨钕同比+31%；Q3北方稀土+161%","北方稀土贴MA60，稀土ETF距高点-37%","🟢 核心"),
 ("2","钨","价格创历史高位，股票深度回撤；对日出口归零放大海外缺口","钨精矿39.5万，30日+13%；厦钨PE 13x，Q3+27%","厦钨距高点-62%，中钨-66%","🟢 核心"),
 ("3","半导体设备/材料","美国管制越严，国产替代越确定；订单强于收入","国产化率26%；Q3设备材料净利+81%；中微Q3+159%","20日+16~48%，短线超买","🟡 弹性"),
 ("4","锑/锗/镓","供给刚性+军工/半导体需求；但纯正标的估值极高","锑价9.31万，半月+7%；云南锗业PE 148x","云南锗业24个涨停，情绪高位","🔴 主题"),
 ("5","军工","地缘对冲；估值/仓位双底；订单是变量","PE 46.7x，2.23%分位；Q3沈飞+137%","沈飞贴MA20/60，航展催化","🔴 主题"),
 ("6","航运","关税缓和/抢出口受益；升级则受损","中远海控PE 8x，Q3+81%","接近120日高，MACD零上金叉","⚪ 情景"),
 ("7","农业","大豆/粮食反制题材；基本面弱","北大荒9M亏2.3亿；苏垦-22%","农业ETF低于MA60","⛔ 回避"),
 ("8","黄金","避险对冲；当前金价调整","山金Q3亏3.6亿","黄金ETF RSI 34，低于MA20/60","⚪ 定投"),
]

METALS = [
 (co("北方稀土","600111"),"35.72","29.6","24.1x",("+161.1%","up"),("+136.6%","up"),"配额66.2%，轻稀土龙头",pill("核心/买入","b-core"),"站上MA60，等回踩34.0-35.0"),
 (co("中国稀土","000831"),"44.95","122.8","97.7x",("+461.7%","up"),("+112.4%","up"),"中重稀土95%配额，纯度高",pill("主题/观察","b-theme"),"J>100，PE 98x，不追"),
 (co("盛和资源","600392"),"16.33","24.3","—",("-41.8%","down"),("+42.9%","up"),"海外矿+冶炼，Q3走弱",pill("观察","b-avoid"),"放量滞涨，等回踩14.7"),
 (co("金力永磁","300748"),"25.30","36.8","30.9x",("+41.6%","up"),("+47.5%","up"),"磁材+机器人，出口许可",pill("弹性/增持","b-flex"),"等回踩23.1-24.0"),
 (co("厦门钨业","600549"),"36.19","15.3","13.0x",("+27.4%","up"),("+81.9%","up"),"钨全产业链，估值最低",pill("核心/买入","b-core"),"距高点-62%，等回踩34.0-35.2"),
 (co("中钨高新","000657"),"39.23","26.7","21.3x",("+148.8%","up"),("+227.9%","up"),"硬质合金+PCB钻针",pill("弹性/增持","b-flex"),"距MA60 -15%，等突破43.2"),
 (co("华锡有色","600301"),"44.67","23.9","≈21x",("+202.1%","up"),("+76.7%","up"),"锡/锑/铟，Q3爆发",pill("弹性备选","b-flex"),"MA5/10/20粘合，等突破46.3"),
 (co("云南锗业","002428"),"75.55","277.2","148x",("扭亏","up"),("+869.8%","up"),"锗/磷化铟，24个涨停",pill("主题/回避","b-avoid"),"PE 148x，纯情绪"),
 (co("湖南黄金","002155"),"17.75","17.1","17.8x",("-45.4%","down"),("+12.9%","up"),"金/锑，Q3失速",pill("回避","b-avoid"),"低于MA20/60"),
]

SEMI = [
 (co("北方华创","002371"),"566.40","71.3","56.6x",("+1.3%","down"),("+5.2%","up"),"在手订单约850亿（未披露）；Q3交付受限",pill("观察/等回踩","b-avoid"),"MA60下方2.9%，等540-552"),
 (co("中微公司","688012"),"279.88","53.2","53.5x",("+17.2%","up"),("+159.0%","up"),"刻蚀龙头，订单排至2027H1",pill("弹性/增持","b-flex"),"等回踩255-265或突破286"),
 (co("拓荆科技","688072"),"592.97","61.9","62.4x",("+1.8%","down"),("+135.4%","up"),"薄膜沉积/混合键合",pill("观察/等回踩","b-avoid"),"距MA20 14%，不追"),
 (co("中科飞测","688361"),"293.36","亏损","587x",("+34.7%","up"),("+783.7%","up"),"检量测，盈利拐点",pill("主题/回避","b-avoid"),"PE 587x，纯主题"),
 (co("安集科技","688019"),"240.10","35.4","33.1x",("+38.4%","up"),("+261.9%","up"),"CMP抛光液，扣非+60%",pill("弹性/增持","b-flex"),"多头排列，等回踩216-224"),
 (co("江丰电子","300666"),"228.55","69.3","—",("+44.4%","up"),("+83.2%","up"),"靶材/零部件",pill("弹性/观察","b-flex"),"PE 69x，等回踩205"),
]

HEDGE = [
 ("国防军工",co("中航沈飞","600760")+" / 军工ETF","PE 46.7x，2014年来2.23%分位；主动基金低配；沈飞Q3+137%","沈飞贴MA20/60；ETF J>100",pill("主题小仓","b-theme"),"航展12/7-13；突破46.5加"),
 ("农业",co("北大荒","600598")+" / 苏垦 / 农业ETF","北大荒9M亏2.3亿；苏垦9M -22.2%","农业ETF低于MA60，RSI 42",pill("回避","b-avoid"),"只作事件对冲，不配置"),
 ("航运",co("中远海控","601919"),"PE 8x，Q3净利+80.7%；但EPS27预期下降","接近120日高，MACD零上金叉",pill("情景交易","b-avoid"),"缓和/抢出口受益，升级受损"),
 ("黄金",co("山东黄金","600547")+" / 黄金ETF","山金Q3亏3.6亿；金价调整","ETF低于MA20/60，RSI 34",pill("定投","b-avoid"),"等站上7.75或周定投"),
 ("信创",co("中国软件","600536")+" / 达梦","中国软件PE 967x；达梦37x","中国软件+3.2%，主题脉冲",pill("回避","b-avoid"),"估值极端，不推荐"),
]

THEME_STATS = [
 ("北方稀土",("-22.5%","down"),"2026-03-02","63.57",("-43.8%","down"),"15.9%","3"),
 ("中国稀土",("-3.2%","down"),"2026-06-22","66.88",("-32.8%","down"),"29.9%","4"),
 ("盛和资源",("-24.2%","down"),"2026-06-22","34.60",("-52.8%","down"),"17.3%","6"),
 ("金力永磁",("-25.8%","down"),"2026-01-29","44.10",("-42.6%","down"),"21.7%","0"),
 ("厦门钨业",("-11.9%","down"),"2026-06-23","96.85",("-62.6%","down"),"9.3%","7"),
 ("中钨高新",("+41.6%","up"),"2026-06-23","113.99",("-65.6%","down"),"13.5%","14"),
 ("华锡有色",("+16.4%","up"),"2026-03-03","77.77",("-42.6%","down"),"21.9%","9"),
 ("云南锗业",("+138.0%","up"),"2026-06-25","132.88",("-43.1%","down"),"44.0%","24"),
 ("北方华创",("+23.4%","up"),"2026-07-01","968.00",("-41.5%","down"),"26.4%","4"),
 ("中微公司",("+2.6%","up"),"2026-05-21","533.33",("-47.5%","down"),"23.9%","1"),
 ("拓荆科技",("+79.7%","up"),"2026-07-14","945.00",("-37.3%","down"),"44.1%","3"),
 ("中科飞测",("+91.8%","up"),"2026-07-01","458.98",("-36.1%","down"),"46.7%","3"),
 ("安集科技",("+10.2%","up"),"2026-07-01","366.00",("-34.4%","down"),"39.5%","1"),
 ("江丰电子",("+148.4%","up"),"2026-07-01","418.99",("-45.5%","down"),"41.6%","3"),
 ("中航沈飞",("-18.6%","down"),"2026-01-09","65.45",("-30.1%","down"),"28.2%","0"),
 ("中远海控",("+18.6%","up"),"2026-11-02","18.20",("-1.1%","down"),"96.1%","1"),
 ("稀土ETF嘉实",("-23.0%","down"),"2026-03-02","2.32",("-39.4%","down"),"17.6%","0"),
 ("有色金属ETF",("-30.8%","down"),"2026-01-29","2.67",("-50.1%","down"),"8.2%","0"),
 ("军工ETF",("-28.3%","down"),"2026-01-12","1.68",("-41.5%","down"),"13.6%","0"),
 ("上证指数",("-7.6%","down"),"2026-05-14","4,258.86",("-13.9%","down"),"26.5%","0"),
]

TECH = [
 (co("北方稀土","600111"),"12/1涨停放量，12/2量比2.96滞涨","站上MA20/MA60，尚未多头排列","零下金叉，DIF -0.57","BOLL 68.7%，RSI 57，J 107","疑似SOS，等LPS；买点未触发","等回踩34.0-35.0或突破37.4"),
 (co("厦门钨业","600549"),"量比2.44下跌，短线出货","MA20上方，MA60下方9.3%","零下金叉，DIF -0.92","BOLL 69%，RSI 53，J 104","深度markdown，等SOS","等回踩34.0-35.2或站上39.9"),
 (co("中钨高新","000657"),"20日+10%，量比1.7","MA20上方5.5%，MA60下方15.2%","零下金叉","BOLL 67%，J 94","反弹中继，等突破43.2","突破43.2放量再买"),
 (co("金力永磁","300748"),"今日-3.4%，量比3.32，放量下跌","多头排列，站上MA60","零下金叉","BOLL 83.6%，J 100","强势股首阴，等回踩MA20","等23.1-24.0"),
 (co("中微公司","688012"),"20日+36%，缩量上涨","多头排列，逼近MA60 286","零上金叉，DIF 0.96","BOLL 93%，RSI 57，J 86","Phase D→E，等突破286","等255-265或突破286"),
 (co("安集科技","688019"),"20日+32%，量能平稳","完整多头排列","零上金叉","BOLL 95%，RSI 61，J 98","趋势最强，但超买","等回踩216-224"),
 (co("中航沈飞","600760"),"缩量横盘，20日-7.6%","贴MA20/60，方向未明","零下将金叉","BOLL 47%，RSI 50，J 105","横盘吸筹，航展催化","44.5-45.5首笔，突破46.5加"),
]

ADVICE = [
 ("🟢 核心",co("厦门钨业","600549"),"36.19","34.0-35.2","回踩缩量 / 站上39.9","32.5","42 / 46","2.5万","12.5%"),
 ("🟢 核心",co("北方稀土","600111"),"35.72","34.0-35.0","回踩缩量 / 突破37.4","32.3","39.8 / 43","2.5万","12.5%"),
 ("🟡 弹性",co("中钨高新","000657"),"39.23","37.0-38.3","突破43.2放量","35.6","43.2 / 46.3","1.5万","7.5%"),
 ("🟡 弹性",co("中微公司","688012"),"279.88","255-265","突破286.3放量","245","295 / 330","2.2万","11%"),
 ("🟡 弹性",co("安集科技","688019"),"240.10","216-224","回踩缩量","205","243 / 270","1.2万","6%"),
 ("🔴 主题",co("中航沈飞","600760"),"45.73","44.5-45.5","航展放量突破46.5","42.8","49.3 / 52","1.2万","6%"),
 ("⚪ 备选",co("华锡有色","600301"),"44.67","43.5-44.5","突破46.3放量","41.0","50 / 52","0（备选）","—"),
 ("⚪ 备选",co("中国稀土","000831"),"44.95","42.0-43.5","回踩MA20","40.5","50 / 53","0（备选）","—"),
]

ETFS = [
 ("516150","稀土ETF嘉实","中证稀土产业","50亿","0.60%","1.406","1.36-1.39","1.30","1.50 / 1.65","2.5万","12.5%"),
 ("159516","半导体设备ETF国泰","中证半导体材料设备","298亿","0.60%","0.59","0.55-0.57","0.51","0.62 / 0.68","2.0万","10%"),
 ("512660","军工ETF国泰","中证军工","75亿","0.60%","0.985","0.95-0.97","0.90","1.05 / 1.10","1.0万","5%"),
 ("518880","黄金ETF华安","黄金9999","833亿","0.60%","7.35","仅站上7.75或定投","7.00","8.20","1.0万","5%"),
 ("512400","有色金属ETF南方","中证有色金属","149亿","0.60%","1.33","1.30-1.34","1.22","1.53","0（备选）","—"),
]

BATCH = [
 ("厦门钨业",("1.2","2.5"),"1.2","0.8","0.5"),
 ("北方稀土",("1.2","2.5"),"1.2","0.8","0.5"),
 ("中钨高新",("0.6","1.5"),"0.6","0.5","0.4"),
 ("稀土ETF 516150",("1.2","2.5"),"1.2","0.8","0.5"),
 ("中微公司",("1.0","2.2"),"1.0","0.7","0.5"),
 ("安集科技",("0.5","1.2"),"0.5","0.4","0.3"),
 ("半导体设备ETF 159516",("0.8","2.0"),"0.8","0.7","0.5"),
 ("中航沈飞",("0.6","1.2"),"0.6","0.35","0.25"),
 ("军工ETF 512660",("0.4","1.0"),"0.4","0.35","0.25"),
 ("黄金ETF 518880",("0.5","1.0"),"0.5","0.3","0.2"),
 ("现金/预备",("0","2.4"),"0","1.3","1.1"),
]

HOLDINGS = [
 ("算力/服务器","26.37%",("+4.97%","up"),"紫光股份、浪潮信息","BIS远程算力规则：短期扰动，国产算力替代逻辑强化","持有；关注1/19意见截止"),
 ("半导体","17.26%",("+1.22%","up"),"君正、澜起、圣邦、星宸","国产替代受益，但已重仓","持有，不追高"),
 ("ETF-半导体","6.08%",("+2.49%","up"),"芯片ETF、科创半导体ETF","同上","持有；可选减2万调结构"),
 ("国防军工","11.30%",("-1.04%","down"),"中国船舶","地缘风险+军贸+航展","持有；不追加"),
 ("智能硬件","9.81%",("-1.53%","down"),"海康威视、小米","实体清单/关税风险","持有；关注"),
 ("汽车零部件","9.22%",("+1.46%","up"),"中鼎股份、均胜电子","关税/转口风险；机器人期权","持有"),
 ("工业软件","6.30%",("+1.42%","up"),"鼎捷数智","信创受益","持有"),
 ("光模块/光通信","5.11%",("+0.26%","up"),"中际旭创、新易盛","AI需求 vs 芯片管制","持有"),
 ("激光设备","2.74%",("+4.21%","up"),"大族激光","PCB/半导体资本开支受益","持有"),
 ("传媒/银行/其他","2.63%","—","横店影视、建设银行、纳微科技","无直接关系","持有"),
]

EVENTS = [
 ("12/07-13","珠海航展","军工 / 沈飞 / 军工ETF","放量突破46.5→首批；利好兑现回落→不追"),
 ("12/09","FOMC 利率决议","高PE成长 / 黄金","若加息→半导体加仓推迟；黄金定投"),
 ("12/10-11","中央经济工作会议","全市场","政策超预期→提升风险偏好；低于预期→留现金"),
 ("12/11","美国联邦拨款截止","全球风险资产","政府停摆风险→减高beta"),
 ("12/14-15","G20迈阿密 · 中美元首会晤","全组合","会前不追高；会后按三情景执行"),
 ("12/31","年末排名 / 风格漂移考核","主题小票、高位股","警惕兑现；不追妖股"),
 ("01/10","中美休战到期；稀土6项公告暂停到期","稀土 / 半导体 / 全市场","延长→基准；不延长→升级情景"),
 ("01/19","BIS远程算力规则意见截止","算力 / 半导体","关注修订；短期扰动"),
 ("01/25","美对14经济体加税听证","出口链 / 航运","升级风险"),
 ("01/27","对美Ga/Ge/Sb禁令暂停到期","战略金属","恢复→利好；再延→中性"),
 ("01/31","A股业绩预告截止","全A","排雷；亏损/失速股回避"),
 ("02/17","BIS境外数据中心90天过渡截止","算力","关注执行"),
 ("03月","两会 / 十五五细则 / 国防预算","军工 / 半导体","中期催化"),
 ("08/01","建军百年","军工","长期锚"),
]

RISKS = [
 ("政策缓和","全面协议、出口管制放松","稀土/钨政策溢价回吐","稀土ETF止损1.30；厦钨止损32.5"),
 ("价格反转","镨钕/钨价回落","业绩弹性逆转","跟踪周度价格；破MA60减半"),
 ("估值","半导体50-60x；中科飞测587x","流动性收紧时杀估值","只买回调，不追高"),
 ("交易拥挤","半导体设备ETF两连板/溢价波动","短期回撤","等回踩，买前查IOPV"),
 ("业绩","北方华创Q3+1.3%；盛和Q3-42%","预期下修","回避Q3失速标的"),
 ("解禁/减持","12月A股解禁4,825亿","个股冲击","逐只查公告"),
 ("宏观","12/9加息、12/11拨款、年末流动性","风险偏好下降","保留12%现金"),
 ("执行","追涨、不设止损","亏损扩大","单票-8%、组合-8%、时间止损"),
]

CO = {
"600111":{"name":"北方稀土","code":"600111","price":"35.72","chg":"-0.31%","pe":"29.6","pe26":"24.1x","pb":"4.64","mcap":"1,291亿","q3":"+161.1%","eps":"1.48","target":"42","upside":"+17.6%","rating":"买入","advice":"政策+配额双龙头，Q3利润翻倍；技术面刚站上MA60，等回踩或放量突破确认。","pros":["2026配额18.87万吨，占全国66.2%","Q3归母15.9亿，同比+161%","高盛上调2027全球镨钕缺口至6900吨"],"cons":["PE(TTM)29.6x，不便宜","12/2放量滞涨，短线获利盘","稀土价格若回落，业绩弹性逆转"],"cats":["12/14-15 G20","2027/1/10管制暂停到期","2027Q1配额与价格"]},
"600549":{"name":"厦门钨业","code":"600549","price":"36.19","chg":"-3.67%","pe":"15.3","pe26":"13.0x","pb":"3.02","mcap":"575亿","q3":"+27.4%","eps":"2.79","target":"44","upside":"+21.6%","rating":"买入","advice":"钨价历史高位、估值板块最低；股价距6月高点-62%，是“价格在高位、股价在低位”的最大预期差。等回踩MA20。","pros":["钨精矿39.5万/吨，30日+13%","9M归母+81.9%，Q3+27.4%","PE 13x，钨板块最低"],"cons":["股价距6月高点-62.6%","Q3环比走弱、计提减值","钨价高位波动"],"cats":["钨出口管制/对日零出口","2027钨配额","Q4业绩与价格"]},
"000657":{"name":"中钨高新","code":"000657","price":"39.23","chg":"-3.52%","pe":"26.7","pe26":"21.3x","pb":"7.29","mcap":"894亿","q3":"+148.8%","eps":"1.84","target":"46","upside":"+17.3%","rating":"增持","advice":"硬质合金全球第一+PCB钻针AI需求，Q3利润+149%；但距MA60 -15%，趋势未修复，等突破43.2确认。","pros":["Q3归母9.0亿，同比+149%","硬质合金产量全球第一","PCB钻针受益AI服务器"],"cons":["距MA60 -15.2%，趋势未修复","2026年14个涨停，波动极大","PB 7.3x，估值不低"],"cats":["PCB钻针扩产","钨价与矿山注入","Q4业绩"]},
"300748":{"name":"金力永磁","code":"300748","price":"25.30","chg":"-3.44%","pe":"36.8","pe26":"30.9x","pb":"4.78","mcap":"349亿","q3":"+41.6%","eps":"0.82","target":"31","upside":"+22.5%","rating":"增持","advice":"磁材龙头+机器人期权，Q3+42%；今日放量下跌3.4%，等回踩MA20/MA60再买。","pros":["Q3归母3.0亿，同比+42%","人形机器人磁材送样/小批量","出口许可与海外布局"],"cons":["今日放量下跌3.4%","机器人收入占比仍低","稀土价格传导滞后"],"cats":["人形机器人放量","稀土价格","海外客户订单"]},
"688012":{"name":"中微公司","code":"688012","price":"279.88","chg":"+1.43%","pe":"53.2","pe26":"53.5x","pb":"8.54","mcap":"2,681亿","q3":"+159.0%","eps":"5.23","target":"330","upside":"+17.9%","rating":"增持","advice":"刻蚀龙头，订单排至2027H1，Q3净利+159%；短期+36%超买，等回踩255-265或突破286.3。","pros":["Q3归母13.1亿，同比+159%","订单能见度超80周","平台化：刻蚀+薄膜+CMP"],"cons":["PE 53x，估值高","股价距高点-47%","20日+36%，短线超买"],"cats":["新签订单","90:1刻蚀入市","国产化率提升"]},
"688019":{"name":"安集科技","code":"688019","price":"240.10","chg":"+1.09%","pe":"35.4","pe26":"33.1x","pb":"9.50","mcap":"548亿","q3":"+261.9%","eps":"7.25","target":"270","upside":"+12.5%","rating":"增持","advice":"CMP抛光液龙头，3+1平台放量，Q3扣非+60%；趋势最强但BOLL 95%分位，等回踩216-224。","pros":["Q3扣非+60%，主业扎实","CMP抛光液市占率提升","功能性湿电子化学品放量"],"cons":["归母含非经常性收益","BOLL 95%分位，超买","PE 33x，空间有限"],"cats":["先进制程放量","湿电子化学品","国产替代"]},
"600760":{"name":"中航沈飞","code":"600760","price":"45.73","chg":"-0.85%","pe":"41.0","pe26":"—","pb":"5.41","mcap":"1,296亿","q3":"+137.4%","eps":"—","target":"52","upside":"+13.7%","rating":"增持","advice":"军工底部期权：估值分位低、机构低配，Q3净利+137%；航展12/7-13是近期催化，等放量突破46.5。","pros":["Q3归母5.3亿，同比+137%","歼-35/军贸期权","军工PE 2.23%历史分位"],"cons":["9M归母-26%","订单恢复待验证","航展利好兑现风险"],"cats":["珠海航展12/7-13","十五五首批订单","2027建军百年"]},
"000831":{"name":"中国稀土","code":"000831","price":"44.95","chg":"+3.36%","pe":"122.8","pe26":"97.7x","pb":"9.17","mcap":"477亿","q3":"+461.7%","eps":"0.46","target":"50","upside":"+11.2%","rating":"观察","advice":"中重稀土纯度最高、政策弹性最大，但PE 98x，只做主题，不进入20万核心。","pros":["中重稀土配额占全国95%以上","Q3归母+462%","出口管制弹性最大"],"cons":["2026E PE 97.7x","市值小、波动大","J>100，短线超买"],"cats":["稀土新政","G20会晤","2027配额"]},
"600392":{"name":"盛和资源","code":"600392","price":"16.33","chg":"+5.29%","pe":"24.3","pe26":"—","pb":"2.24","mcap":"286亿","q3":"-41.8%","eps":"—","target":"18","upside":"+10.2%","rating":"观察","advice":"Q3利润环比走弱，股价靠主题拉动；等Q4价格传导确认，不追放量滞涨。","pros":["海外矿+冶炼一体化","9M归母+42.9%","PE 24x"],"cons":["Q3归母-41.8%","12/2放量滞涨","海外矿政策风险"],"cats":["稀土价格","缅甸矿","出口许可"]},
"600301":{"name":"华锡有色","code":"600301","price":"44.67","chg":"-0.49%","pe":"23.9","pe26":"≈21x","pb":"5.20","mcap":"283亿","q3":"+202.1%","eps":"—","target":"52","upside":"+16.4%","rating":"增持","advice":"锡/锑/铟Q3爆发，MA5/10/20粘合，等突破46.3放量再买；不提前埋伏。","pros":["Q3归母+202%","锑价反弹、锡价探底回升","小市值弹性"],"cons":["均线粘合方向不确定","锑价同比仍低","流动性一般"],"cats":["锑出口","锡价","三季报"]},
"002428":{"name":"云南锗业","code":"002428","price":"75.55","chg":"+2.90%","pe":"277.2","pe26":"148x","pb":"30.27","mcap":"493亿","q3":"扭亏","eps":"0.51","target":"80","upside":"+5.9%","rating":"回避","advice":"锗/磷化铟逻辑真实，但PE 148x、24个涨停，纯情绪，不配置。","pros":["锗产销量全国第一","磷化铟受益AI光模块","Q3营收+135%"],"cons":["PE 148x、PB 30x","24个涨停后波动极大","业绩基数低"],"cats":["锗出口管制","磷化铟","光模块"]},
"002155":{"name":"湖南黄金","code":"002155","price":"17.75","chg":"0.00%","pe":"17.1","pe26":"17.8x","pb":"3.15","mcap":"277亿","q3":"-45.4%","eps":"1.00","target":"19","upside":"+7.0%","rating":"回避","advice":"Q3金/锑价格与产量双弱，等锑价与金价共振，暂不配置。","pros":["金锑双资源","PE 17x","万古矿区资产注入"],"cons":["Q3归母-45%","金价调整","低于MA20/60"],"cats":["锑价","金价","资产注入"]},
"002371":{"name":"北方华创","code":"002371","price":"566.40","chg":"+0.41%","pe":"71.3","pe26":"56.6x","pb":"9.64","mcap":"4,123亿","q3":"+5.2%","eps":"10.00","target":"620","upside":"+9.5%","rating":"观察","advice":"平台化龙头，在手订单约850亿但Q3交付受限；等回踩540-552，暂不占20万额度。","pros":["在手订单约850亿（未披露）","七大类设备平台","国产化率提升"],"cons":["Q3营收仅+1.3%","PE 56x","实体清单/维保限制风险"],"cats":["订单交付","芯源微整合","国产化"]},
"688072":{"name":"拓荆科技","code":"688072","price":"592.97","chg":"+0.95%","pe":"61.9","pe26":"62.4x","pb":"12.54","mcap":"1,732亿","q3":"+135.4%","eps":"9.50","target":"650","upside":"+9.6%","rating":"观察","advice":"薄膜沉积/混合键合，Q3利润+135%，但距MA20 14%，等回踩再买，暂不占20万额度。","pros":["混合键合新品通过验证","Q3归母+135%","先进制程放量"],"cons":["Q3营收仅+1.8%","PE 62x","短期超买"],"cats":["混合键合","先进封装","新签订单"]},
"688361":{"name":"中科飞测","code":"688361","price":"293.36","chg":"+5.15%","pe":"亏损","pe26":"587x","pb":"20.15","mcap":"1,033亿","q3":"+783.7%","eps":"0.50","target":"300","upside":"+2.3%","rating":"回避","advice":"检量测国产化逻辑好，但PE 587x、盈利刚拐点，纯主题，不配置。","pros":["明暗场设备批量销售","Q3扭亏","国产检量测稀缺"],"cons":["PE 587x","盈利薄","波动大"],"cats":["先进制程","海外布局","订单"]},
"300666":{"name":"江丰电子","code":"300666","price":"228.55","chg":"+1.83%","pe":"69.3","pe26":"—","pb":"8.32","mcap":"631亿","q3":"+83.2%","eps":"—","target":"245","upside":"+7.2%","rating":"观察","advice":"靶材/零部件，Q3+83%，但PE 69x，等回踩205再考虑。","pros":["Q3归母+83%","靶材国产化","零部件平台"],"cons":["PE 69x","20日+48%","客户集中"],"cats":["靶材","零部件","半导体资本开支"]},
"600536":{"name":"中国软件","code":"600536","price":"29.85","chg":"+3.18%","pe":"966.9","pe26":"—","pb":"7.81","mcap":"279亿","q3":"—","eps":"—","target":"30","upside":"+0.5%","rating":"回避","advice":"信创主题，PE 967x，估值极端，不配置；只做情绪观察。","pros":["信创龙头","政策催化","今日+3.2%"],"cons":["PE 967x","盈利薄弱","主题脉冲"],"cats":["信创","国产OS","政策"]},
"600547":{"name":"山东黄金","code":"600547","price":"24.10","chg":"-1.23%","pe":"28.0","pe26":"—","pb":"3.47","mcap":"1,111亿","q3":"-131.6%","eps":"—","target":"25","upside":"+3.7%","rating":"回避","advice":"Q3亏损3.6亿，金价调整，等金价企稳；暂不配置。","pros":["黄金龙头","资源量","避险属性"],"cons":["Q3亏损","金价调整","低于MA20/60"],"cats":["金价","美联储","地缘"]},
"600598":{"name":"北大荒","code":"600598","price":"13.00","chg":"-0.23%","pe":"-55.1","pe26":"—","pb":"3.40","mcap":"231亿","q3":"-17.4%","eps":"—","target":"13","upside":"0.0%","rating":"回避","advice":"9M亏损2.3亿，农业题材只做事件，不配置。","pros":["土地资源","粮食安全","政策题材"],"cons":["9M亏损2.3亿","Q3-17.4%","无趋势"],"cats":["大豆/粮食","土地","政策"]},
"601919":{"name":"中远海控","code":"601919","price":"18.00","chg":"+1.35%","pe":"8.0","pe26":"6.6x","pb":"1.13","mcap":"2,739亿","q3":"+80.7%","eps":"2.72","target":"20","upside":"+11.1%","rating":"观察","advice":"PE 8x、Q3+81%，但EPS27预期下降、贸易战升级受损；只做缓和/抢出口情景。","pros":["PE 8x","Q3归母+81%","高分红"],"cons":["周期顶","EPS27预期下降","贸易战风险"],"cats":["关税缓和","运价","分红"]},
}

SCATTER = [["北方稀土",0.2,-12.1,"metal"],["中国稀土",-8.7,-28.4,"metal"],["厦门钨业",5.9,-32.4,"metal"],["中钨高新",10.0,-40.4,"metal"],["金力永磁",8.4,-5.3,"metal"],["中微公司",36.0,-22.7,"semi"],["安集科技",31.9,0.5,"semi"],["拓荆科技",45.9,-12.5,"semi"],["中航沈飞",-7.6,-2.5,"mil"],["中远海控",1.1,8.6,"ship"],["上证指数",1.6,-8.0,"idx"]]
DRAWDOWN = [["中钨高新",-65.6,"metal"],["厦门钨业",-62.5,"metal"],["盛和资源",-52.3,"metal"],["中微公司",-44.0,"semi"],["北方华创",-41.4,"semi"],["北方稀土",-34.0,"metal"],["安集科技",-34.4,"semi"],["中航沈飞",-8.2,"mil"],["中远海控",-1.1,"ship"]]
ALLOC = [["战略金属",9.0,"metal"],["半导体",5.4,"semi"],["军工",2.2,"mil"],["黄金",1.0,"gold"],["现金",2.4,"cash"]]

# ---------------- 面板 ----------------
hero = f"""
<section id="panel-home" class="panel active">
<div class="hero">
  <div class="hero-copy">
    <div class="eyebrow">TRADE WAR · EXPORT CONTROLS · A-SHARE</div>
    <h1>贸易战与出口管制：<br><span class="grad">谁受益，怎么买</span></h1>
    <p class="lede">如果中美再次走向贸易战与出口管制，A股不是只有“避险”一条路。中国有定价权的战略金属、越管制越强的半导体设备/材料、以及估值底部的军工，构成三类受益资产。本报告用最新收盘、2026Q3财报、政策原文与六法技术面，给出20万元的作战方案。</p>
    <div class="hero-tags"><span class="tag">数据截至 2026-12-02 收盘</span><span class="tag">2026Q3财报</span><span class="tag">六法技术面</span><span class="tag">20万配置</span><span class="tag">红涨绿跌</span></div>
  </div>
  <div class="hero-stats">{"".join(stat(*x) for x in HOME_STATS)}</div>
</div>
<div class="callout"><b>一句话结论：</b>出口管制是长期变量，不是短期事件。优先买“中国有定价权”的稀土/钨，其次买“越管制越替代”的半导体设备/材料；军工是底部期权，农业/黄金只作对冲。<b>12月不追高，分三批，单票-8%止损，组合-8%总止损。</b></div>
<div class="grid-3">
  <div class="card"><h3>🇨🇳 中国反制牌</h3><p>稀土（配额+许可）、钨（国营贸易+对日零出口）、锑/锗/镓（管制清单）、石墨/超硬材料。供给刚性 → 海外补库 → 价格上行 → 拥有配额/冶炼资产的龙头利润弹性最大。</p></div>
  <div class="card"><h3>🇺🇸 美国管制牌</h3><p>BIS远程算力规则、实体清单、16nm以下代工收紧。外部限制越严，国内晶圆厂越有动力导入国产设备/材料；国产化率26%→2028E 43%，订单强于收入。</p></div>
  <div class="card"><h3>🌍 地缘对冲牌</h3><p>军工（估值2.23%分位、机构低配、航展/十五五催化）、黄金（避险但当前调整）、航运（关税缓和/抢出口受益，升级则受损）。</p></div>
</div>
<div class="card"><h2>三情景推演：12月G20与1月10日休战悬崖</h2><p>当前市场基准假设是“休战再延”，但只延了两个月，核心分歧（芯片、稀土、台湾）未解。12/14-15 G20迈阿密会晤与2027/1/10到期日，是未来6周最大的两个变量。</p>{table(["情景","概率","触发","受益","受损","20万组合应对"],SCENARIOS)}</div>
<div class="card"><h2>受益排序：从“最直接”到“只做情景”</h2>{table(["排序","细分","核心逻辑","关键证据","技术位置","评级"],RANK)}</div>
</section>
"""

metals = f"""
<section id="panel-metals" class="panel">
{phead("01 · STRATEGIC METALS","战略金属：中国有定价权的地方","稀土/钨/锑/锗镓——出口管制最直接的受益者。2026年6-11月板块深度回撤，当前“价格在高位、股价在低位”，是12月最值得重视的背离。")}
<div class="grid-4">{stat("28.5万吨","2026稀土开采配额","同比+5%；中重稀土仅+2.6%","gold")}{stat("73.0万","氧化镨钕（元/吨）","同比+30.8%；1-11月均价+53.2%","up")}{stat("39.5万","65%黑钨精矿（元/吨）","近30日+12.95%","up")}{stat("9.31万","锑锭（元/吨，11月下）","半月+6.99%","up")}</div>
<div class="card"><h2>稀土：配额、管制、缺口三重共振</h2>
<p><b>供给：</b>2026年开采配额28.5万吨（+5%），轻稀土24.6万吨（+7.1%），中重稀土仅3.9万吨（+2.6%，近乎零增长）；冶炼分离27.5万吨与上年持平。北方稀土获配18.87万吨（66.2%），中国稀土集团6.92万吨、其中中重稀土3.7万吨（占全国95%以上）。配额当年有效、不可结转，进口矿/副产也纳入调控。</p>
<p><b>管制：</b>2025年第18号公告对钐、钆、铽、镝、镥、钪、钇7类中重稀土实施许可管理，仍有效；6项扩围公告暂停至2027-01-10；对美镓/锗/锑/超硬材料禁令暂停至2027-01-27。<b>“暂停”不等于“取消”</b>，许可、最终用户/最终用途审查仍在执行。</p>
<p><b>需求与缺口：</b>新能源车、风电、机器人、军工永磁刚需；高盛将2027年全球氧化镨钕缺口从约2,400吨上调至6,900吨，并预计2026-2030连续五年供不应求。11月氧化镨钕均价71.99万元/吨（环比-1.97%、同比+30.75%），月末回升至73.0万元/吨；氧化镝环比+6.87%、氧化铽+1.65%，重稀土更强。</p>
<div class="callout ok"><b>结论：</b>稀土是“政策底+价格底+股价低位”三者共振。优先配轻稀土龙头北方稀土（配额66%、PE 24x）与磁材金力永磁（机器人期权）；中国稀土纯度高但PE 98x，只做主题。</div>
{table(["公司","现价","PE(TTM)","2026E PE","Q3归母同比","9M归母同比","逻辑/评级","技术位"],METALS)}</div>
<div class="card"><h2>钨：价格创新高，股票在低位——最大的预期差</h2>
<p>11月27日65%黑钨精矿39.5-39.7万元/吨，近30日+12.95%；仲钨酸铵57万元/吨。美国废钨出口9月环比-98.6%，日本钨原料紧缺；中国对日两用物项管制升级，2026年2-5月钨相关品类对日出口为零，而日本占中国钨出口约29.8%。2026-2027年度仅15家企业具备钨出口资格（国营贸易），供给端高度集中。</p>
<p><b>股价与基本面背离：</b>厦门钨业9M归母32.3亿（+81.9%）、Q3+27.4%，2026E PE仅13x，但股价距6月高点-62.6%；中钨高新Q3+148.8%、2026E PE 21x，距高点-65.6%。这是“商品在高位、股票在低位”的典型组合，风险在于钨价高位波动与Q3环比走弱。</p>
<div class="callout"><b>操作：</b>厦钨作为核心，等回踩34.0-35.2（MA20）分批；中钨作为弹性，等突破43.2（20日高）放量确认。不要追单日大跌后的反抽，等缩量止跌。</div>
{table(["公司","现价","PE(TTM)","2026E PE","Q3归母同比","9M归母同比","逻辑/评级","技术位"],[METALS[4],METALS[5]])}</div>
<div class="card"><h2>锑/锗/锡：供给刚性，但估值和情绪已高</h2>
<p>锑：11月下半月锑锭9.31万元/吨（半月+6.99%），出口管制暂停期延长至2027-01-27，10月锑矿进口下降、冶炼厂挺价。华锡有色Q3归母+202%、PE约21x，是三者中基本面/估值最均衡的；湖南黄金Q3-45%，回避。</p>
<p>锗：云南锗业Q3营收+134.6%、扭亏，但PE(TTM)277x、2026E约148x，2026年24个涨停，纯情绪标的；驰宏锌锗PE 17x但锗只是小部分。镓/铟：无纯正A股龙头，有研新材PE 134x、南大光电PE 86x，只做主题扩散，不推荐。</p>
{table(["公司","现价","PE(TTM)","2026E PE","Q3归母同比","9M归母同比","逻辑/评级","技术位"],[METALS[6],METALS[7],METALS[8]])}<div class="callout risk"><b>纪律：</b>锑/锗只做“事件驱动+小仓”，不进入20万核心。云南锗业、湖南黄金列入回避清单；华锡有色只作为备选，突破46.3再考虑。</div></div>
</section>
"""

semi = f"""
<section id="panel-semi" class="panel">
{phead("02 · SEMICONDUCTOR","半导体自主可控：越管制，越替代","美国管制越严，国产替代越确定；但2026年7月以来板块经历40-70%回撤，11-12月又反弹30-48%，当前是“基本面最强、交易最拥挤”的组合。")}
<div class="grid-4">{stat("26%","半导体设备国产化率（2026E）","2024年16% → 2028E 43%（Bernstein）","accent")}{stat("+81%","2026Q3设备材料净利同比","单季95.64亿元；订单强于收入","up")}{stat("+60%","北方华创新签订单（Nomura）","在手订单约850亿（未披露）","up")}{stat("+159%","中微公司Q3归母同比","订单能见度超80周","up")}</div>
<div class="card"><h2>政策：从“卡芯片”到“卡算力、卡代工、卡维保”</h2>
<div class="timeline">
<div class="tl-item"><div class="tl-date">2025-12</div><div class="tl-body">路透：中国要求新增/扩建产能至少50%采用国产设备。</div></div>
<div class="tl-item"><div class="tl-date">2026-04</div><div class="tl-body">美商务部暂停向华虹出货部分设备（泛林/应材/科磊），限制从先进节点扩至特色工艺。</div></div>
<div class="tl-item"><div class="tl-date">2026-08-24</div><div class="tl-body">据媒体报道，实体清单新增约140家中国企业（含北方华创）、24类工具管制；MATCH法案拟限制已售设备维保，荷兰抵制。</div></div>
<div class="tl-item"><div class="tl-date">2026-11-16 / 19</div><div class="tl-body">BIS《Addressing Remote Access to Advanced Semiconductors》发布/生效：限制第三国数据中心向中国提供受控先进算力；新加坡、马来西亚、泰国、印尼、巴西列为高风险转运地；90天过渡至2027-02-17。</div></div>
<div class="tl-item"><div class="tl-date">2026-11-23</div><div class="tl-body">BIS再将7家位于新马泰的实体列入清单；台积电、三星暂停部分大陆客户16nm及以下订单/交付。</div></div>
</div>
<p><b>国产化率：</b>2024年16% → 2025年21% → 2026年26% → 2027E 34% → 2028E 43%（Bernstein）。零部件整体仅约7.1%，静电吸盘不足1%，替代空间仍大。</p>
<div class="callout"><b>订单强、收入慢：</b>前三季度北方华创/拓荆/中微新签订单同比+60%/+100%/+50%（Nomura），但Q3营收仅+1.3%/+1.8%/+28.1%——MFC、传感器、特殊钢等零部件短缺导致交付承压。收入确认滞后3-24个月，是行业常态，不是逻辑破坏。</div>
{table(["公司","现价","PE(TTM)","2026E PE","Q3营收同比","Q3归母同比","订单/逻辑","技术位"],SEMI)}</div>
<div class="card"><h2>交易面：最强的基本面，最拥挤的交易</h2>
<p>20日涨幅：拓荆+45.9%、中科飞测+42.7%、中微+36.0%、安集+32.0%、江丰+47.8%；距MA20普遍+10~16%，半导体设备ETF（159516）BOLL分位109%（价格在布林上轨之上）。12月初半导体设备ETF（561980）两连板后仍折价近6%，说明场内情绪极端、折溢价波动大。</p>
<div class="callout risk"><b>结论：</b>半导体设备/材料是“必配方向”，但不是“现在追高”的位置。20万组合只配中微（2.2万）+安集（1.2万）+半导体设备ETF（2.0万），且全部等回踩/突破确认；不配中科飞测（PE 587x）；北方华创（Q3营收+1.3%、PE 56x）与拓荆（距MA20 14%）列为观察，不占20万额度。已有半导体持仓23.3%，新增敞口严格控制在5.4万以内。</div></div>
</section>
"""

hedge = f"""
<section id="panel-hedge" class="panel">
{phead("03 · HEDGE & EDGE","对冲与边缘：军工是期权，农业/黄金只做对冲","不是所有“贸易战受益”都能买。军工有估值/仓位双底，农业基本面弱，航运是情景交易，黄金当前在调整。")}
<div class="grid-2">
<div class="card"><h3>🛡 军工：底部期权</h3><p>国防军工PE 46.66x，处于2014年以来2.23%分位；2026Q3主动型基金军工持仓仅1.47%，低配0.36pct；9M行业营收-0.20%、归母-10.73%，订单交付延后。催化：12/7-13珠海航展、十五五首批订单、2027建军百年（国防开支约+7%）。</p><p><b>标的：</b>中航沈飞Q3归母+137%、PE 41x、贴MA20/60，是“基本面改善+技术位置低”的组合；航发动力Q3-59%，回避。军工ETF（512660）规模75亿，作分散替代。</p></div>
<div class="card"><h3>🌾 农业：只作事件对冲</h3><p>贸易战升级时，大豆/粮食反制题材会脉冲，但基本面不支持：北大荒9M亏2.3亿、Q3-17.4%；苏垦农发9M-22.2%；登海种业PE 76x。农业ETF（159825）规模14亿、低于MA60、RSI 42，无趋势。</p><p><b>结论：</b>不进入20万组合；若1/10前谈判破裂，可用不超过1万做事件交易，且必须3日内了结。</p></div>
</div>
<div class="grid-2">
<div class="card"><h3>🚢 航运：情景C（缓和）受益</h3><p>中远海控PE 8x、Q3归母+80.7%，股价接近120日高、MACD零上金叉。但EPS27一致预期1.92元低于2026年2.72元，且贸易战升级会打击全球运量。它更适合“关税缓和/抢出口”情景，不是“升级”情景。</p><p><b>结论：</b>不纳入核心；若G20达成延长且运价上行，可用1万做趋势，止损16.7（MA60）。</p></div>
<div class="card"><h3>🥇 黄金：避险，但别接飞刀</h3><p>山东黄金Q3归母-3.6亿（-131.6%），黄金ETF低于MA20（7.75）/MA60（8.33），RSI 34，仍在调整。地缘风险长期利好，但当前没有止跌信号。</p><p><b>结论：</b>只做周定投（每周2,500元×4周）或等收盘站上7.75；不一次性买。止损7.00。</p></div>
</div>
<div class="card"><h2>边缘受益/回避清单</h2>{table(["板块","代表标的","基本面","技术面","结论"],HEDGE)}</div>
</section>
"""

theme = f"""
<section id="panel-theme" class="panel">
{phead("04 · THEME CYCLE","题材复盘：2026年是一轮“管制牛”的完整周期","1-3月稀土第一波 → 4-6月钨/锗/重稀土第二波 → 7月半导体设备见顶 → 8-11月崩盘 → 11月底-12月反弹。当前稀土是“低位新题材”，半导体是“超跌反弹第20天”。")}
<div class="card"><h2>2026年行情时间线</h2>
<div class="timeline">
<div class="tl-item"><div class="tl-date">2026-01 ~ 03</div><div class="tl-body">战略金属第一波：金力永磁1/29、有色金属ETF 1/29、北方稀土/稀土ETF 3/2、华锡有色3/3见顶。</div></div>
<div class="tl-item"><div class="tl-date">2026-04 ~ 06</div><div class="tl-body">第二波扩散：中国稀土/盛和6/22、厦门钨业/中钨高新6/23、云南锗业6/25见顶；中重稀土与钨最强。</div></div>
<div class="tl-item"><div class="tl-date">2026-07</div><div class="tl-body">半导体设备见顶：北方华创/中科飞测/安集/江丰7/1、拓荆7/14；中证半导体材料设备上半年+155%。</div></div>
<div class="tl-item"><div class="tl-date">2026-08 ~ 11</div><div class="tl-body">全面崩盘：战略金属最大回撤-43%~-66%，半导体设备-34%~-48%；上证5/14见顶4,258后跌至3,667。</div></div>
<div class="tl-item"><div class="tl-date">2026-11-20 ~ 12-02</div><div class="tl-body">超跌反弹：半导体设备20日+16~48%；12/1稀土新政+高盛缺口上调，稀土涨停潮；12/2分化，半导体接棒。</div></div>
</div></div>
<div class="grid-2">
<div><div class="chart" id="chart-stage"></div><p class="mini" style="margin-top:6px">横轴：近20日涨幅；纵轴：近60日涨幅。右下=深度回撤后反弹（稀土/钨），左上=反弹但60日仍负（半导体），右上=趋势（航运）。</p></div>
<div><div class="chart" id="chart-dd"></div><p class="mini" style="margin-top:6px">2026年高点至今最大回撤：钨/稀土最深（-52%~-66%），半导体-34%~-45%，军工/航运最抗跌。</p></div>
</div>
<div class="card"><h2>个股区间统计：谁跌得深、谁涨停多</h2>{table(["标的","YTD","2026高点日","高点","当前回撤","区间分位","2026涨停数"],THEME_STATS)}<p class="mini" style="margin-top:8px">注：159516半导体设备ETF 2026年有份额折算，YTD/回撤口径不可比，故未列入；按腾讯前复权，自7月高点回撤约44%。区间分位=当前价在2026年高低点之间的位置。</p></div>
<div class="card"><h2>题材炒作规律：五条经验</h2>
<div class="grid-2">
<div class="callout ok"><b>① 政策首日涨停潮 → 次日分化。</b>2025/10/9稀土板块+7.97%、10/13再+9.49%；2026/12/1涨停潮、12/2中国稀土/盛和续强、北方稀土/金力回落。首日追高胜率低，等3-5日分化后的二波。</div>
<div class="callout ok"><b>② 看价格，不看口号。</b>2025/4-10稀土ETF+85%，背后是氧化镨钕从44万涨到56万；2026年钨股跌60%但钨价创新高，说明股票提前/过度定价，最终要向价格与业绩回归。</div>
<div class="callout risk"><b>③ 高位股反弹是逃命，不是新周期。</b>半导体设备7月见顶后跌40-70%，当前20日+30-48%是超跌反弹；只有突破前高/MA60并放量，才能确认新趋势。</div>
<div class="callout ok"><b>④ 低位+新催化=最佳赔率。</b>稀土ETF处于2026年区间17.6%分位、北方稀土15.9%分位，12/1政策是“低位新题材”，比高位半导体更适合做首笔。</div>
<div class="callout"><b>⑤ 机构低配+估值底部=军工期权。</b>军工PE 2.23%分位、主动基金低配，航展/十五五/建军百年是催化；但订单未兑现前只配小仓。</div>
<div class="callout risk"><b>⑥ 纯概念不给估值溢价。</b>云南锗业PE 148x、24个涨停，中科飞测PE 587x，中国软件PE 967x——只做情绪，不做配置。</div>
</div></div>
</section>
"""

tech = f"""
<section id="panel-tech" class="panel">
{phead("05 · TECHNICALS","技术面：六法交叉，当前几乎没有“现价买点”","量价、均线、MACD、BOLL/RSI/KDJ、威科夫、买点识别六法交叉。结论是：稀土/钨在“反弹初期”，半导体在“超买”，军工在“横盘”。纪律是等回踩，不追高。")}
<div class="card"><h2>六法信号总表</h2>{table(["标的","量价","均线","MACD","BOLL/RSI/KDJ","威科夫/买点","结论"],TECH)}</div>
<div class="card"><h2>关键买点/卖点规则（来自551笔回测）</h2>
<div class="grid-2">
<div class="callout ok"><b>🥇 买点三：20日新高放量。</b>收盘>前20日最高、量>1.3×20日均量；20日胜率55%/+3.8%、60日+10%，尾部最浅。适用于中钨突破43.2、中微突破286、北方稀土突破37.4。</div>
<div class="callout ok"><b>🥈 买点四：MACD零上回踩金叉。</b>DIF>0、先调整≥4日再金叉、股价>MA60；5日胜率61%。适用于安集（已触发但超买）、中微（等突破）。</div>
<div class="callout"><b>🥉 买点六：强势股浅回调。</b>多头排列+缩量踩MA10/MA20+阳线收复MA5；20日+3.7%、60日+8.5%，但5日胜率仅38%，给2-4周时间。</div>
<div class="callout risk"><b>卖点：</b>放量滞涨（量>1.8×20日均量且涨不动）→减半；破MA20→减半；破MA60→清仓；浮盈>10%启动8-12%移动止损。结构止损优先于均线。</div>
</div>
<p class="mini">注：以上为纯技术择时，需与基本面、估值、仓位管理综合决策；熊市/单边下跌中MACD零上金叉会失效（2021/2022/2026年均为负）。</p></div>
<div class="card"><h2>逐票技术位（2026-12-02收盘）</h2>
{table(["标的","现价","MA20","MA60","20日高","60日高","RSI","J","BOLL分位","操作"],[[TECH[0][0],"35.72","34.09","35.70","37.38","39.84","57.4","107.1","68.7%","等回踩34.0-35.0"],["厦门钨业","36.19","34.26","39.91","38.62","51.67","53.4","103.7","69.2%","等回踩34.0-35.2"],["中钨高新","39.23","37.18","46.25","43.16","63.56","51.1","93.7","67.3%","突破43.2"],["金力永磁","25.30","23.12","24.00","27.00","27.00","58.9","100.1","83.6%","等回踩23.1-24.0"],["中微公司","279.88","253.83","286.27","295.00","363.07","56.7","86.4","93.2%","等255-265/突破286"],["安集科技","240.10","216.06","208.48","249.99","249.99","61.1","97.6","94.9%","等回踩216-224"],["中航沈飞","45.73","45.97","46.08","49.33","49.80","49.8","104.9","46.7%","44.5-45.5首笔"],[TECH[7][0] if False else "中远海控","18.00","17.45","16.67","18.05","18.20","62.1","91.4","96.5%","突破18.2/不追"]])}</div>
</section>
"""

advice = f"""
<section id="panel-advice" class="panel">
{phead("06 · THE 200K PLAN","20万元作战方案：55%个股 + 33%ETF + 12%现金","总原则：战略金属为核心，半导体只做回调，军工做期权；分三批、不追高、单票-8%、组合-8%、时间止损。")}
<div class="grid-4">{stat("20万","总资金","卫星仓，约占现有组合8.8%","gold")}{stat("55%","个股","11.1万；6只","accent")}{stat("33%","ETF","6.5万；4只","up")}{stat("12%","现金","2.4万；留给1月","down")}</div>
<div class="card"><h2>四档分层：买什么、什么价、买多少</h2>{table(["档位","标的","现价","买入区","确认信号","止损","目标1/2","金额","占比"],ADVICE)}
<div class="callout"><b>仓位解释：</b>核心（厦钨+北方稀土）5.0万=25%；弹性（中钨+中微+安集）4.9万=24.5%；主题（沈飞）1.2万=6%；ETF 6.5万=32.5%；现金2.4万=12%。单票上限2.5万（12.5%），单ETF上限2.5万（12.5%）。</div></div>
<div class="card"><h2>ETF配置：至少3只，覆盖核心/弹性/防御</h2>{table(["代码","名称","跟踪指数","规模","费率","现价","买入区","止损","目标","金额","占比"],ETFS)}
<p class="mini">费率均为管理费0.50%+托管费0.10%（天天基金核对）；规模为腾讯行情总市值口径（约等于最新份额×净值）。512400作备选，不占额度；若稀土ETF溢价>1%，改用512400或等回落。</p></div>
<div class="card"><h2>三批节奏：12月不追高，1月加回来</h2>{table(["标的","首批(12/3-12/13)","二批(12/15-1/10)","三批(1/15-2/28)"],[[x[0],x[2],x[3],x[4]] for x in BATCH])}
<p class="mini">单位为万元。首批只在“买入区”触发；若12/13前未触发，资金留到二批。二批在G20后按情景执行；三批等1月市场底（上证3300-3450）与业绩预告落地。二批/三批中的“现金/预备”为情景预备金，未触发则继续留现金。</p>
<div class="callout risk"><b>总止损：</b>20万组合回撤-8%（亏1.6万）→全部降为半仓；单票-8%→无条件止损；至2027-02-28仍未创新高且破MA60→时间止损。</div></div>
<div class="card"><h2>条件化指令：把“若X则Y”写死</h2>
<div class="grid-2">
<div class="callout ok"><b>① 厦钨：</b>回踩34.0-35.2且5日量<20日均量→买1.2万；收盘破32.5→止损。站上39.9且量>1.3倍→加0.8万。</div>
<div class="callout ok"><b>② 北方稀土：</b>回踩34.0-35.0缩量→买1.2万；收盘>37.4且量>1.3倍→加0.8万；破32.3→止损。</div>
<div class="callout ok"><b>③ 中钨：</b>收盘>43.2且量>1.3倍→买0.6万；否则等回踩37.0-38.3；破35.6→止损。</div>
<div class="callout ok"><b>④ 中微：</b>回踩255-265→买1.0万；收盘>286.3且量>1.2倍→加0.7万；破245→止损。</div>
<div class="callout ok"><b>⑤ 安集：</b>回踩216-224→买0.5万；破205→止损；不追240以上。</div>
<div class="callout ok"><b>⑥ 稀土ETF：</b>回踩1.36-1.39→买1.2万；收盘>1.50且量放大→加0.8万；破1.30→止损。</div>
<div class="callout ok"><b>⑦ 半导体设备ETF：</b>回踩0.55-0.57→买0.8万；破0.51→止损；0.59以上不追。</div>
<div class="callout ok"><b>⑧ 沈飞：</b>12/7-13航展期间收盘>46.5且量>1.2倍→买0.6万；破42.8→止损。</div>
<div class="callout risk"><b>⑨ 大盘：</b>上证收盘破3,500或创业板破2,300→暂停所有加仓，仅保留首批。</div>
<div class="callout risk"><b>⑩ 情景：</b>1/10前宣布延长休战≥3个月→二批按计划；谈崩/关税升级→二批只加战略金属、半导体减半；全面缓和→半导体设备ETF加至3万、稀土ETF减半。</div>
<div class="callout risk"><b>⑪ 不追：</b>单日涨幅>8%当日不买；单日跌幅>7%且放量→持仓减半。</div>
<div class="callout risk"><b>⑫ 时间：</b>至2027-02-28，标的未创新高且破MA60→清仓该标的。</div>
</div></div>
<div class="card"><h2>情景收益测算（非承诺）</h2>
{table(["情景","概率","组合收益区间","20万盈亏","说明"],[["基准：休战延长","45%","+12%~+18%","+2.4万~+3.6万","战略金属贡献，半导体震荡"],["升级：关税/管制升级","35%","+18%~+28%","+3.6万~+5.6万","稀土/钨/军工上涨，半导体先跌后稳"],["缓和：全面协议","20%","-5%~+5%","-1.0万~+1.0万","稀土回吐，半导体/航运反弹对冲"]])}
<p class="mini">期望收益约+13%；最大计划亏损-8%（-1.6万）。不构成收益承诺，实际以市场为准。</p></div>
<div class="card"><h2>组合结构</h2><div class="chart" id="chart-alloc" style="height:340px"></div></div>
</section>
"""

holdings = f"""
<section id="panel-holdings" class="panel">
{phead("07 · YOUR PORTFOLIO","持仓影响：你已经有76%科技，缺的是战略金属","当前21只、227.2万元、今日+1.86%。半导体17.3%+ETF 6.1%=23.3%，军工11.3%，算力26.4%，但没有稀土/钨/锑/农业/黄金。20万的最大意义是“补结构”，不是再买半导体。")}
<div class="grid-4">{stat("227.2万","持仓总市值","21只；现金未计","gold")}{stat("+1.86%","今日加权涨跌","紫光+5.8%、浪潮+3.8%","up")}{stat("76%","科技/AI硬件链","含ETF 11.1%","accent")}{stat("0%","战略金属暴露","稀土/钨/锑/锗镓","down")}</div>
<div class="card"><h2>主题权重与出口管制影响</h2>{table(["主题","权重","今日","成员","出口管制影响","动作"],HOLDINGS)}</div>
<div class="card"><h2>逐类持仓的动作建议</h2>
<div class="grid-2">
<div class="callout ok"><b>中国船舶（11.3%）：</b>造船+军工，地缘风险与军贸受益；PE 17x、浮盈+0.5%。<b>持有，不追加</b>——它已经是你的军工底仓，20万里的沈飞/军工ETF只做小额增强。</div>
<div class="callout"><b>半导体集群（23.3%）：</b>国产替代长期受益，但你已经重仓；北方华创/中微/安集是“新钱”，不是“加旧仓”。<b>持有，不追高</b>；若想保持总仓位不变，可减芯片ETF 1万+科创半导体ETF 1万，转入稀土ETF。</div>
<div class="callout"><b>算力/服务器（26.4%）：</b>BIS远程算力规则短期扰动，国产算力替代逻辑强化；紫光/浪潮今日强势。<b>持有</b>；关注1/19 BIS意见截止与1/10休战。</div>
<div class="callout"><b>光模块（5.1%）：</b>AI需求强，但芯片/光模块出口管制是尾部风险；中际/新易盛浮盈17.8%。<b>持有，不加</b>；若破MA60再减。</div>
<div class="callout"><b>智能硬件（9.8%）：</b>海康实体清单风险、小米关税/消费电子风险；今日-1.5%。<b>持有，关注</b>；不加。</div>
<div class="callout"><b>汽车零部件（9.2%）：</b>中鼎/均胜浮亏-8%，关税/墨西哥转口风险+机器人期权。<b>持有</b>；等机器人订单验证。</div>
<div class="callout"><b>工业软件（6.3%）：</b>鼎捷信创受益，浮盈+1.0%。<b>持有</b>；它是“国产替代”的软方向，但不属于出口管制直接受益。</div>
<div class="callout"><b>大族激光（2.7%）：</b>PCB/半导体资本开支受益，今日+4.2%。<b>持有</b>；与半导体设备逻辑同向。</div>
</div></div>
<div class="card"><h2>“零新增资金”调结构方案（可选）</h2><p>若不想把总仓位从227万加到247万，可卖出芯片ETF（159995）1万+科创半导体ETF（588170）1万，合计2万，转入稀土ETF（516150）1.5万+厦钨0.5万。这样半导体暴露从23.3%降到22.4%，战略金属从0升到0.9%，总仓位不变。卖出的是浮盈+8.7%/+13.2%的ETF，不是割肉；属于“高切低”的结构调整。</p>
<div class="callout risk"><b>注意：</b>以上为结构调整建议，不构成卖出指令；执行前请核对你的仓位约束与税务/交易成本。任何减仓都应先设好再配置的标的与价格，避免“卖了不知道买什么”。</div></div>
</section>
"""

risk = f"""
<section id="panel-risk" class="panel">
{phead("08 · RISK & CALENDAR","风险、日历与纪律","未来6周是政策与事件密集窗口：G20、FOMC、CEWC、拨款、休战到期、BIS意见截止。任何一条都可能让主题急涨急跌，纪律比判断更重要。")}
<div class="card"><h2>事件日历（2026-12 → 2027-08）</h2>{table(["日期","事件","影响","应对"],EVENTS)}</div>
<div class="card"><h2>风险矩阵</h2>{table(["风险","触发","影响","应对"],RISKS)}</div>
<div class="card"><h2>纪律清单</h2>
<div class="grid-2">
<div class="callout ok"><b>仓位：</b>20万是卫星仓，不超过总资产10%；单票≤12.5%；单ETF≤12.5%；首批≤40%；现金≥12%。</div>
<div class="callout ok"><b>买入：</b>只在“买入区”买；回踩缩量优先，突破必须放量（>1.3×20日均量）；单日涨>8%不追。</div>
<div class="callout risk"><b>卖出：</b>单票-8%止损；破MA20减半；破MA60清仓；放量滞涨减半；浮盈>10%启动8-12%移动止损。</div>
<div class="callout risk"><b>时间：</b>持有周期1-3个月；至2027-02-28未创新高且破MA60→时间止损；事件驱动仓3日内了结。</div>
</div></div>
<div class="card"><h2>数据与来源</h2>
<p class="src">
政策：商务部/海关总署公告（2025年第18号、2026年第58/59号）、金杜律所《战略矿产出口管制》解读 <a href="https://www.kingandwood.com/cn/zh/insights/latest-thinking/from-mineral-raw-materials-to-primary-products-key-identification-issues-and-compliance-practice-in-strategic-mineral-export-controls.html" target="_blank" rel="noopener">链接</a>；华尔街见闻快讯 <a href="https://wallstreetcn.com/livenews/2908155" target="_blank" rel="noopener">链接</a>。<br>
稀土：工信部《稀土管理条例》实施细则（12月初）；2026配额28.5万吨 <a href="https://www.cbcie.com/rare-earth/news/content/2377227.html" target="_blank" rel="noopener">链接</a>；中钨在线11月价格 <a href="http://news.chinatungsten.com/cn/rare-earth-news/175864-rep-10272.html" target="_blank" rel="noopener">链接</a>；高盛缺口上调 <a href="https://fund.eastmoney.com/a/202612013944068716.html" target="_blank" rel="noopener">链接</a>；同花顺12/2稀土异动 <a href="http://stock.10jqka.com.cn/20261202/c682452306.shtml" target="_blank" rel="noopener">链接</a>。<br>
钨/锑：长江有色小金属双周谈 <a href="https://news.ccmn.cn/news/ZX018/202606/024605df7dec473d8bce6444986af703.html" target="_blank" rel="noopener">链接</a>；中信建投/华源证券价格数据（经媒体引用）。<br>
半导体：BIS远程算力规则解读 <a href="https://www.9fzt.com/industryReport/article.html?id=848766232845" target="_blank" rel="noopener">链接</a>；台积电/三星暂停16nm <a href="https://ee.ofweek.com/2026-11/ART-8480-2801-30713403.html" target="_blank" rel="noopener">链接</a>；设备订单/在手订单 <a href="https://finance.sina.com.cn/wm/2026-12-01/doc-inkaqvsk3034212.shtml" target="_blank" rel="noopener">链接</a>；Bernstein国产化率（经媒体引用）。<br>
军工：军工行业周报（2026-12-01） <a href="https://wap.stockstar.com/detail/JC2026120100031313" target="_blank" rel="noopener">链接</a>；国防与航空航天2027策略（银河/东方/开源，经媒体引用）。<br>
行情/财务/研报：腾讯财经 qt.gtimg.cn；新浪财经 quotes.sina.cn；东方财富 datacenter-web.eastmoney.com；东财研报 reportapi.eastmoney.com；ETF费率/跟踪指数 fundf10.eastmoney.com（管理费0.50%+托管0.10%）；持仓快照 2026-12-02 18:48。<br>
免责声明：本报告仅供研究参考，不构成投资建议；市场有风险，决策需独立。
</p></div>
</section>
"""

body = hero + metals + semi + hedge + theme + tech + advice + holdings + risk

HEAD = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>贸易战与出口管制 · A股受益地图与20万配置 | 2026-12-02</title>
<script>try{{if(localStorage.getItem('theme')==='dark')document.documentElement.classList.add('dark');}}catch(e){{}}</script>
<style>{CSS}</style>
</head>
<body>
<header class="nav"><div class="nav-inner">
<div class="brand"><span class="brand-mark">出</span><div><b>出口管制 · 受益地图</b><small>2026-12-02 · A股专题</small></div></div>
<nav class="tabs">
<button class="tab active" data-panel="home">总览</button>
<button class="tab" data-panel="metals">战略金属</button>
<button class="tab" data-panel="semi">半导体自主</button>
<button class="tab" data-panel="hedge">对冲与边缘</button>
<button class="tab" data-panel="theme">题材复盘</button>
<button class="tab" data-panel="tech">技术面</button>
<button class="tab" data-panel="advice">20万方案</button>
<button class="tab" data-panel="holdings">持仓影响</button>
<button class="tab" data-panel="risk">风险日历</button>
</nav>
<button class="theme-btn" id="themeBtn">🌙 夜间</button>
</div></header>
<main>
"""

FOOT = f"""
</main>
<footer>贸易战与出口管制 · A股受益地图与20万配置 | 数据截至 2026-12-02 收盘 | 行情：腾讯/新浪，财务：2026Q3（东财），研报：东财reportapi，ETF费率：天天基金 | 红涨绿跌 | 仅供研究参考，不构成投资建议 | 生成时间：2026-12-02</footer>
<div id="modal" class="modal" onclick="if(event.target===this)closeModal()"><div class="modal-card"><button class="modal-close" onclick="closeModal()">×</button><div id="modalBody"></div></div></div>
"""

# JSON for JS
CO_JS = "\n".join([f'companyData["{k}"] = {json.dumps(v, ensure_ascii=False)};' for k, v in CO.items()])

JS = """
const companyData = {};
""" + CO_JS + """
const SCATTER = """ + json.dumps(SCATTER, ensure_ascii=False) + """;
const DRAWDOWN = """ + json.dumps(DRAWDOWN, ensure_ascii=False) + """;
const ALLOC = """ + json.dumps(ALLOC, ensure_ascii=False) + """;
const COLOR_MAP = {metal:'--gold', semi:'--accent', mil:'--accent2', ship:'--down', idx:'--tm', gold:'--gold2', cash:'--bd2'};
function cvar(n){return getComputedStyle(document.documentElement).getPropertyValue(n).trim();}
function colorOf(k){return cvar(COLOR_MAP[k]||'--accent');}
let charts=[];
let currentPanel='home';
function disposeCharts(){charts.forEach(c=>{try{c.dispose()}catch(e){}});charts=[];}
function ensureCharts(panel){
  if(typeof echarts==='undefined'){
    document.querySelectorAll('.chart').forEach(el=>{if(!el.dataset.fb){el.innerHTML='<div class="chart-fallback">图表库未加载（离线）</div>';el.dataset.fb='1';}});return;
  }
  disposeCharts();
  if(panel==='theme'){initStage();initDD();}
  if(panel==='advice'){initAlloc();}
}
function axisCommon(){return {axisLine:{lineStyle:{color:cvar('--bd2')}},axisLabel:{color:cvar('--tm'),fontSize:10},splitLine:{lineStyle:{color:cvar('--bd')}}};}
function initStage(){
  const el=document.getElementById('chart-stage'); if(!el)return;
  const ch=echarts.init(el); charts.push(ch);
  const data=SCATTER.map(d=>({name:d[0],value:[d[1],d[2]],itemStyle:{color:colorOf(d[3])}}));
  ch.setOption({backgroundColor:'transparent',grid:{left:58,right:28,top:26,bottom:48},
    tooltip:{formatter:p=>p.name+'<br/>近20日 '+p.value[0]+'%<br/>近60日 '+p.value[1]+'%'},
    xAxis:{name:'近20日 %',nameTextStyle:{color:cvar('--tm')},min:-15,max:55,...axisCommon()},
    yAxis:{name:'近60日 %',nameTextStyle:{color:cvar('--tm')},min:-50,max:15,...axisCommon()},
    series:[{type:'scatter',symbolSize:15,label:{show:true,formatter:p=>p.name,position:'right',fontSize:10,color:cvar('--t2')},data:data,
      markLine:{silent:true,symbol:'none',lineStyle:{color:cvar('--bd2'),type:'dashed'},data:[{xAxis:0},{yAxis:0}]}}]});
}
function initDD(){
  const el=document.getElementById('chart-dd'); if(!el)return;
  const ch=echarts.init(el); charts.push(ch);
  const rows=DRAWDOWN.slice().sort((a,b)=>a[1]-b[1]);
  ch.setOption({backgroundColor:'transparent',grid:{left:76,right:50,top:16,bottom:26},
    tooltip:{formatter:p=>p.name+'：'+p.value+'%'},
    xAxis:{type:'value',min:-70,max:0,...axisCommon()},
    yAxis:{type:'category',data:rows.map(r=>r[0]),axisLine:{lineStyle:{color:cvar('--bd2')}},axisLabel:{color:cvar('--t2'),fontSize:10}},
    series:[{type:'bar',data:rows.map(r=>({value:r[1],itemStyle:{color:colorOf(r[2]),borderRadius:[3,0,0,3]}})),barWidth:14,
      label:{show:true,position:'left',formatter:'{c}%',color:cvar('--t2'),fontSize:10}}]});
}
function initAlloc(){
  const el=document.getElementById('chart-alloc'); if(!el)return;
  const ch=echarts.init(el); charts.push(ch);
  ch.setOption({backgroundColor:'transparent',
    tooltip:{formatter:p=>p.name+'：'+p.value+'万元（'+p.percent+'%）'},
    legend:{bottom:0,textStyle:{color:cvar('--t2'),fontSize:11}},
    series:[{type:'pie',radius:['44%','68%'],center:['50%','46%'],
      data:ALLOC.map(d=>({name:d[0],value:d[1],itemStyle:{color:colorOf(d[2])}})),
      label:{formatter:'{b}\\n{d}%',color:cvar('--t2'),fontSize:11},
      itemStyle:{borderColor:cvar('--card'),borderWidth:2}}]});
}
function showPanel(id){
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('active'));
  const p=document.getElementById('panel-'+id); if(p)p.classList.add('active');
  document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.panel===id));
  currentPanel=id;
  if(location.hash!=='#'+id)history.replaceState(null,'','#'+id);
  window.scrollTo({top:0,behavior:'smooth'});
  setTimeout(()=>ensureCharts(id),50);
}
function openModal(k){
  const d=companyData[k]; if(!d)return;
  const pros=d.pros.map(x=>'<li>'+x+'</li>').join('');
  const cons=d.cons.map(x=>'<li>'+x+'</li>').join('');
  const cats=d.cats.map(x=>'<li>'+x+'</li>').join('');
  const rc=d.rating==='买入'?'b-core':(d.rating==='增持'?'b-flex':'b-theme');
  document.getElementById('modalBody').innerHTML=
   '<div class="m-head"><h3>'+d.name+'</h3><span class="muted">'+d.code+'</span><span class="pill '+rc+'">'+d.rating+'</span></div>'+
   '<div class="m-grid">'+
   '<div class="m-item"><div class="k">现价</div><div class="v">'+d.price+'</div></div>'+
   '<div class="m-item"><div class="k">今日</div><div class="v">'+d.chg+'</div></div>'+
   '<div class="m-item"><div class="k">PE(TTM)</div><div class="v">'+d.pe+'</div></div>'+
   '<div class="m-item"><div class="k">2026E PE</div><div class="v">'+d.pe26+'</div></div>'+
   '<div class="m-item"><div class="k">PB</div><div class="v">'+d.pb+'</div></div>'+
   '<div class="m-item"><div class="k">总市值</div><div class="v">'+d.mcap+'</div></div>'+
   '<div class="m-item"><div class="k">Q3归母同比</div><div class="v">'+d.q3+'</div></div>'+
   '<div class="m-item"><div class="k">2026E EPS</div><div class="v">'+d.eps+'</div></div>'+
   '<div class="m-item"><div class="k">目标价</div><div class="v">'+d.target+'</div></div>'+
   '<div class="m-item"><div class="k">上行空间</div><div class="v">'+d.upside+'</div></div>'+
   '</div>'+
   '<div class="m-advice"><b>AI 综合建议：</b>'+d.advice+'</div>'+
   '<div class="m-cols"><div><h4>✅ 优势</h4><ul>'+pros+'</ul></div><div><h4>⚠️ 劣势</h4><ul>'+cons+'</ul></div><div><h4>⚡ 催化剂</h4><ul>'+cats+'</ul></div></div>';
  document.getElementById('modal').classList.add('show');
  document.body.style.overflow='hidden';
}
function closeModal(){document.getElementById('modal').classList.remove('show');document.body.style.overflow='';}
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeModal();});
document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>showPanel(t.dataset.panel)));
document.getElementById('themeBtn').addEventListener('click',function(){
  document.documentElement.classList.toggle('dark');
  const dark=document.documentElement.classList.contains('dark');
  localStorage.setItem('theme',dark?'dark':'light');
  this.textContent=dark?'☀️ 白天':'🌙 夜间';
  setTimeout(()=>ensureCharts(currentPanel),60);
});
const initTheme=localStorage.getItem('theme');
if(initTheme==='dark'){document.documentElement.classList.add('dark');document.getElementById('themeBtn').textContent='☀️ 白天';}
const hash=location.hash.replace('#','');
if(hash&&document.getElementById('panel-'+hash))showPanel(hash);
setTimeout(()=>ensureCharts(currentPanel),80);
window.addEventListener('resize',()=>{charts.forEach(c=>{try{c.resize()}catch(e){}})});
"""

html = HEAD + body + FOOT + "<script src=\"echarts.min.js\"></script><script>" + JS + "</script></body></html>"

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write(html)
print("WROTE", OUT)
print("SIZE", len(html), "chars")
