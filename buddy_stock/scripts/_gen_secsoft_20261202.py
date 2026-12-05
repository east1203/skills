# -*- coding: utf-8 -*-
"""生成《数据安全/软件/IT：下一个题材研判》专题HTML"""
import json, os

BASE = r"C:/Users/dongyongkang/OneDrive/2. 学习/ai_agent/stock_platform/报告"
PROBE = BASE + r"/分析报告/专题研究/_probe_secsoft_20261202.json"
MP = BASE + r"/市场主线/latest.json"
SNAP = BASE + r"/持仓追踪/持仓快照_latest.json"
OUT = BASE + r"/分析报告/专题研究/数据安全与软件IT_下一个题材研判_2026-12-02.html"

probe = json.load(open(PROBE, encoding="utf-8"))
mp = json.load(open(MP, encoding="utf-8"))
snap = json.load(open(SNAP, encoding="utf-8"))

def dash(d):
    return d[:4] + "-" + d[4:6] + "-" + d[6:]

# ---------- 板块归一化 ----------
idx_map = {x["d"]: x["c"] for x in mp["indexes"]["上证指数"]["series"]}
common = [x["d"] for x in probe["boards"]["IT服务"]["series60"] if dash(x["d"]) in idx_map][-60:]
series = {"上证指数": [idx_map[dash(d)] for d in common]}
for name in ["IT服务", "软件开发", "计算机设备", "半导体"]:
    m = {x["d"]: x["c"] for x in probe["boards"][name]["series60"]}
    series[name] = [m[d] for d in common]
board_data = {"dates": [dash(d) for d in common],
              "series": {k: [round(v / vs[0] * 100, 2) for v in vs] for k, vs in series.items()}}

# ---------- 概念归一化 ----------
c_names = ["网络安全", "数据安全", "华为欧拉", "华为鲲鹏"]
s0 = probe["concepts"]["网络安全"]["series"]
c_dates = [x["d"] for x in s0 if dash(x["d"]) in idx_map][-60:]
concept_data = {"dates": [dash(d) for d in c_dates], "series": {}}
for n in c_names:
    m = {x["d"]: x["c"] for x in probe["concepts"][n]["series"]}
    vs = [m[d] for d in c_dates]
    concept_data["series"][n] = [round(v / vs[0] * 100, 2) for v in vs]

# ---------- 今日涨跌榜 ----------
today = [
    ("绿盟科技", 15.82, "网安"), ("数字认证", 11.89, "网安"), ("奇安信", 10.26, "网安"),
    ("格尔软件", 10.03, "网安"), ("启明星辰", 10.02, "网安"), ("深信服", 7.55, "网安"),
    ("天融信", 6.92, "网安"), ("三未信安", 6.67, "网安"), ("电科网安", 5.25, "网安"),
    ("润和软件", 13.25, "信创/华为链"), ("常山北明", 10.01, "信创/华为链"), ("拓维信息", 10.00, "信创/华为链"),
    ("神州数码", 10.00, "信创/华为链"), ("软通动力", 8.30, "信创/华为链"), ("华胜天成", 7.02, "信创/华为链"),
    ("中科曙光", 4.58, "信创/华为链"), ("紫光股份", 4.52, "信创/华为链"), ("中国长城", 4.13, "信创/华为链"),
    ("鼎捷数智", 3.52, "软件"), ("用友网络", 3.26, "软件"), ("恒生电子", 2.46, "软件"),
    ("科大讯飞", 2.14, "软件"), ("达梦数据", 1.76, "软件"), ("金山办公", 0.62, "软件"), ("同花顺", -0.52, "软件"),
]

# ---------- 情绪 ----------
sent = mp["sentiment"][-14:]
sent_data = {"dates": [x["date"][5:] for x in sent], "zt": [x["zt"] for x in sent],
             "dt": [x["dt"] for x in sent], "zb_rate": [x["zb_rate"] for x in sent]}

# ---------- 持仓行 ----------
name_by_code = {h["code"]: h for h in snap["holdings"]}
hold_codes = [("000938", "算力/服务器"), ("000977", "算力/服务器"), ("300378", "工业软件"),
              ("002415", "智能硬件"), ("159819", "ETF-人工智能"), ("159995", "ETF-半导体"),
              ("588170", "ETF-半导体"), ("300502", "光模块/光通信"), ("300308", "光模块/光通信")]
hold_rows = ""
for code, th in hold_codes:
    h = name_by_code.get(code)
    if not h:
        continue
    cls = "up" if h["chg"] > 0 else ("dn" if h["chg"] < 0 else "")
    hold_rows += (f'<tr><td>{h["name"]}</td><td>{h["theme"]}</td><td class="num">{h["weight"]:.2f}%</td>'
                  f'<td class="num {cls}">{h["chg"]:+.2f}%</td><td class="num">{h["price"]}'
                  f'{" HKD" if h["is_hk"] else ""}</td><td class="num {"up" if h["pnl_pct"]>0 else "dn"}">{h["pnl_pct"]:+.2f}%</td></tr>')

computer_w = sum(h["weight"] for h in snap["holdings"] if h["code"] in ("000938", "000977", "300378", "002415")) + \
             next((h["weight"] for h in snap["holdings"] if h["code"] == "159819"), 0)

BOARD = json.dumps(board_data, ensure_ascii=False)
CONCEPT = json.dumps(concept_data, ensure_ascii=False)
TODAY = json.dumps(today, ensure_ascii=False)
SENT = json.dumps(sent_data, ensure_ascii=False)

html = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>数据安全 / 软件 / IT：下一个题材研判 · 2026-12-02</title>
<script src="echarts.min.js"></script>
<script>
(function(){try{var t=localStorage.getItem('theme');if(t==='dark'){document.documentElement.classList.add('boot-dark');document.addEventListener('DOMContentLoaded',function(){document.body.classList.add('dark');});}}catch(e){}})();
</script>
<style>
:root{--bg:#f5f2ea;--bg2:#efece2;--card:#fffdf8;--card-h:#faf7ee;--bd:#e6dfd1;--bd-g:#cfc7b6;--t:#26241e;--t2:#5c574c;--tm:#8b8476;--cyan:#2b786e;--purple:#6255a5;--green:#2f7a3a;--red:#b23f32;--gold:#9a6d12;--navbg:rgba(250,248,242,.94);--shadow:0 1px 3px rgba(60,50,30,.06);--rad:14px}
body.dark{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card-h:#22221d;--bd:#2a2a25;--bd-g:#3d3d35;--t:#d4cfc4;--t2:#9e9e90;--tm:#737368;--cyan:#5eaaa0;--purple:#9b8ec4;--green:#6b9e6b;--red:#d4756b;--gold:#d4a853;--navbg:rgba(15,15,13,.94);--shadow:none}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--t);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.65;font-size:15px}
a{color:var(--cyan);text-decoration:none}a:hover{text-decoration:underline}
.nav{position:sticky;top:0;z-index:50;background:var(--navbg);backdrop-filter:blur(10px);border-bottom:1px solid var(--bd);padding:10px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.nav .brand{font-weight:800;font-size:15px;letter-spacing:.5px;color:var(--t)}
.nav .links{display:flex;gap:14px;flex-wrap:wrap;font-size:13px}
.nav .links a{color:var(--t2)}
.nav .links a:hover{color:var(--cyan);text-decoration:none}
.nav .sp{flex:1}
.tbtn{cursor:pointer;border:1px solid var(--bd-g);background:var(--card);color:var(--t);border-radius:999px;padding:5px 13px;font-size:13px}
.wrap{max-width:1180px;margin:0 auto;padding:26px 20px 60px}
.hero{padding:34px 30px;border-radius:var(--rad);background:linear-gradient(135deg,var(--card) 0%,var(--card-h) 100%);border:1px solid var(--bd);box-shadow:var(--shadow);margin-bottom:20px}
.hero .tag{display:inline-block;font-size:12px;letter-spacing:1px;color:var(--purple);border:1px solid var(--purple);border-radius:999px;padding:2px 12px;margin-bottom:12px}
.hero h1{font-size:31px;line-height:1.3;letter-spacing:.5px}
.hero .sub{color:var(--t2);margin-top:10px;font-size:14px}
.hero .stamp{color:var(--tm);font-size:12.5px;margin-top:6px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:22px}
.kpi{background:var(--bg2);border:1px solid var(--bd);border-radius:12px;padding:14px 16px}
.kpi .v{font-size:24px;font-weight:800;color:var(--t)}
.kpi .v.red{color:var(--red)}.kpi .v.green{color:var(--green)}.kpi .v.gold{color:var(--gold)}
.kpi .l{font-size:12.5px;color:var(--t2);margin-top:3px}
section{margin:34px 0}
h2{font-size:22px;margin-bottom:6px;letter-spacing:.3px}
h2 .no{color:var(--tm);font-weight:600;margin-right:8px}
.sec-lead{color:var(--t2);font-size:13.5px;margin-bottom:16px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:var(--rad);padding:20px;box-shadow:var(--shadow)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.chart{width:100%;height:360px}
.chart.sm{height:300px}
.note{font-size:12px;color:var(--tm);margin-top:8px}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:left;font-weight:600;color:var(--t2);border-bottom:1px solid var(--bd-g);padding:9px 8px;white-space:nowrap}
td{border-bottom:1px solid var(--bd);padding:9px 8px;vertical-align:top}
tr:hover td{background:var(--card-h)}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.up{color:var(--red)}.dn{color:var(--green)}
.tag{display:inline-block;font-size:11.5px;border-radius:999px;padding:1px 9px;border:1px solid;white-space:nowrap}
.t-core{color:#2f7a3a;border-color:#2f7a3a;background:rgba(47,122,58,.07)}
.t-flex{color:#9a6d12;border-color:#9a6d12;background:rgba(154,109,18,.07)}
.t-theme{color:#b23f32;border-color:#b23f32;background:rgba(178,63,50,.07)}
.t-avoid{color:#8b8476;border-color:#8b8476;background:rgba(139,132,118,.08)}
.t-etf{color:#2b786e;border-color:#2b786e;background:rgba(43,120,110,.07)}
.concl{border-left:4px solid var(--gold);background:linear-gradient(90deg,rgba(154,109,18,.06),transparent);border-radius:0 12px 12px 0;padding:18px 20px;margin:16px 0}
.concl b{color:var(--t)}
.concl ol{padding-left:20px}.concl li{margin:7px 0}
.timeline{position:relative;padding-left:22px}
.timeline:before{content:"";position:absolute;left:6px;top:6px;bottom:6px;width:2px;background:var(--bd-g)}
.tl{position:relative;margin-bottom:16px}
.tl:before{content:"";position:absolute;left:-22px;top:7px;width:10px;height:10px;border-radius:50%;background:var(--gold);border:2px solid var(--card)}
.tl .d{font-size:12px;color:var(--gold);font-weight:700;letter-spacing:.5px}
.tl .h{font-weight:700;margin:1px 0 2px}
.tl .p{color:var(--t2);font-size:13px}
.score td,.score th{font-size:13px}
.bar{height:8px;border-radius:99px;background:var(--bd);overflow:hidden;min-width:90px}
.bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,var(--cyan),var(--purple))}
.check{font-size:13.5px}.check li{margin:6px 0}
.good{color:var(--green)}.bad{color:var(--red)}
.chip{display:inline-block;background:var(--bg2);border:1px solid var(--bd);border-radius:8px;padding:2px 8px;margin:2px 4px 2px 0;font-size:12px;color:var(--t2)}
.foot{color:var(--tm);font-size:12px;border-top:1px solid var(--bd);margin-top:34px;padding-top:18px}
.srcs a{display:block;margin:3px 0;font-size:12.5px;color:var(--t2)}
@media(max-width:900px){.kpis{grid-template-columns:repeat(2,1fr)}.grid2,.grid3{grid-template-columns:1fr}.hero h1{font-size:24px}}
</style>
</head>
<body>
<div class="nav">
  <div class="brand">🛡️ 数据安全 · 软件 · IT 题材研判</div>
  <div class="links">
    <a href="#trend">走势</a><a href="#catalyst">催化剂</a><a href="#sectors">三赛道</a>
    <a href="#judge">题材推演</a><a href="#panel-advice">投资建议</a><a href="#holdings">持仓影响</a>
  </div>
  <div class="sp"></div>
  <button class="tbtn" id="themeBtn" onclick="toggleTheme()">🌙 夜间</button>
</div>

<div class="wrap">
<div class="hero">
  <div class="tag">题材投资研判 · 盘中版</div>
  <h1>数据安全 / 软件 / IT：是下一个题材吗？</h1>
  <div class="sub">从「AI+安全」新催化、信创 2027 硬约束与资金高低切换，推演科技软应用的题材成立度与交易路径</div>
  <div class="stamp">行情截至 2026-12-02 12:40（盘中）｜板块/概念日线截至 2026-12-01 收盘｜数据：同花顺板块、腾讯/新浪行情</div>
  <div class="kpis">
    <div class="kpi"><div class="v red">+18.2%</div><div class="l">信息安全指数自 11-26 低点 1267 反弹（12-02 盘中 1497）</div></div>
    <div class="kpi"><div class="v gold">-12% ~ -17%</div><div class="l">软件/IT/计算机设备离 60 日高点距离（深度调整）</div></div>
    <div class="kpi"><div class="v">+1.4% vs +12.5%</div><div class="l">IT 服务 20 日涨幅 vs 半导体（补涨起点）</div></div>
    <div class="kpi"><div class="v">≤15%</div><div class="l">建议题材总仓上限（ETF 为主，个股不追涨停）</div></div>
  </div>
</div>

<div class="concl">
  <b>结论先行</b>
  <ol>
    <li><b>定性：是「科技主线内部的第二梯队题材」，不是替代半导体的新主线。</b>硬件（半导体/AI算力）仍是第一梯队；软件/IT/数据安全是资金由硬到软的轮动补涨，12-02 数据安全涨停潮是题材发酵的<b>第 1 天</b>。</li>
    <li><b>有真催化、真政策、真低位，但业绩最弱。</b>AI+安全（GPT-6.2 Cyber、后量子密码）、信创 2027 硬约束、数据要素招标是中期逻辑；但网安普遍亏损、软件收入增速仅 8.8%，决定这是<b>题材波段</b>而非业绩趋势。</li>
    <li><b>参与方式：ETF 为主、个股等回踩、总量受控。</b>软件ETF（159852）为核心工具；个股只在回踩确认时买，不追涨停；题材总仓 ≤15%，2–3 日内按「升级/证伪清单」验证，证伪即撤。</li>
  </ol>
</div>

<section id="trend">
  <h2><span class="no">01</span>最近走势：低位补涨的第 1–2 天</h2>
  <div class="sec-lead">三个板块 60 日全部深度回调（离高点 -12% ~ -17%），12-02 在 AI+安全催化下爆发；与半导体（20 日 +12.5%、位置 81%）相比，软件/IT 属于明显的低位补涨方向。</div>
  <div class="grid2">
    <div class="card"><div style="font-weight:700;margin-bottom:8px">板块 60 日归一化走势（起点=100）</div><div id="chartBoard" class="chart"></div>
      <div class="note">上证指数与三大板块对比；数据截至 12-01 收盘。可见 11 月中旬板块跌幅远大于大盘，11-27 起同步反弹。</div></div>
    <div class="card"><div style="font-weight:700;margin-bottom:8px">核心概念 60 日归一化走势（起点=100）</div><div id="chartConcept" class="chart"></div>
      <div class="note">网络安全/数据安全/华为欧拉/华为鲲鹏；概念日线截至 12-01，12-02 盘中进一步加速（信息安全指数盘中 +3.96%）。</div></div>
  </div>
  <div class="card" style="margin-top:16px">
    <div style="font-weight:700;margin-bottom:10px">板块关键指标一览（12-01 收盘）</div>
    <table>
      <tr><th>板块 / 指数</th><th class="num">5日</th><th class="num">10日</th><th class="num">20日</th><th class="num">60日</th><th class="num">离60日高</th><th class="num">20日位置</th><th class="num">量能 5/20</th></tr>
      <tr><td><b>IT服务</b></td><td class="num up">+9.10%</td><td class="num up">+2.81%</td><td class="num up">+1.35%</td><td class="num dn">-10.52%</td><td class="num dn">-12.0%</td><td class="num">68.6%</td><td class="num">1.26</td></tr>
      <tr><td><b>软件开发</b></td><td class="num up">+8.42%</td><td class="num up">+1.74%</td><td class="num dn">-1.64%</td><td class="num dn">-11.96%</td><td class="num dn">-13.5%</td><td class="num">62.6%</td><td class="num">1.17</td></tr>
      <tr><td><b>计算机设备</b></td><td class="num up">+7.40%</td><td class="num up">+1.19%</td><td class="num dn">-0.81%</td><td class="num dn">-16.07%</td><td class="num dn">-16.7%</td><td class="num">60.4%</td><td class="num">1.31</td></tr>
      <tr><td><b>网络安全（概念）</b></td><td class="num up">+10.61%</td><td class="num up">+3.82%</td><td class="num up">+2.70%</td><td class="num dn">-10.69%</td><td class="num dn">-12.4%</td><td class="num">75.4%</td><td class="num">1.25</td></tr>
      <tr><td><b>数据安全（概念）</b></td><td class="num up">+9.99%</td><td class="num up">+3.03%</td><td class="num up">+0.41%</td><td class="num dn">-10.69%</td><td class="num dn">-12.6%</td><td class="num">67.7%</td><td class="num">1.12</td></tr>
      <tr><td><b>半导体（主线参照）</b></td><td class="num up">+10.31%</td><td class="num up">+6.49%</td><td class="num up">+12.46%</td><td class="num dn">-22.50%</td><td class="num dn">-25.3%</td><td class="num">81.3%</td><td class="num">1.14</td></tr>
      <tr><td>上证指数</td><td class="num up">+2.95%</td><td class="num up">+1.91%</td><td class="num up">+1.25%</td><td class="num dn">-8.36%</td><td class="num dn">-9.3%</td><td class="num">82.8%</td><td class="num">—</td></tr>
    </table>
    <div class="note">量能 5/20 >1 表示近 5 日温和放量；相较 11-27（涨停 417 家）的全面反弹，本轮软件放量温和，尚未出现天量分歧。</div>
  </div>
  <div class="card" style="margin-top:16px">
    <div style="font-weight:700;margin-bottom:10px">12-02 盘中涨幅榜：数据安全/网安涨停潮 + 华为链连板</div>
    <div id="chartToday" class="chart" style="height:460px"></div>
    <div class="note">盘中 12:34–12:40 快照，按 11-27 至 12-02 早盘的信息汇总：绿盟曾 20cm 涨停、数字认证/奇安信/启明星辰/格尔软件/天融信/三未信安等封板或涨超 10%；常山北明、拓维信息 5 连板，神州数码 4 天 3 板。</div>
  </div>
</section>

<section id="catalyst">
  <h2><span class="no">02</span>12-02 发生了什么：四重催化共振</h2>
  <div class="sec-lead">本轮不是单纯超跌反弹，而是「AI 安全 + 后量子密码 + 国产算力 + 美股映射」四重催化的叠加，其中 GPT-6.2 Cyber 与后量子密码是全新的题材增量。</div>
  <div class="grid2">
    <div class="card">
      <div class="timeline">
        <div class="tl"><div class="d">11-30</div><div class="h">Anthropic 后量子密码论文 + CIRG 初步评估</div><div class="p">称未公开 Claude 模型发现量子准多项式算法，可攻击部分 Ring-LWE/Module-LWE（ML-KEM/ML-DSA 的数学基础）。CIRG 认为现实威胁有限，但建议「不要停止向后量子密码迁移」——密码体系升级的时间表可能提前。</div></div>
        <div class="tl"><div class="d">11-30（美股）</div><div class="h">美股网安集体大涨</div><div class="p">Cloudflare +11.8%、Palo Alto +10.1%、Zscaler +8.8%、CrowdStrike +8.3%，A 股 12-02 承接映射。</div></div>
        <div class="tl"><div class="d">12-01</div><div class="h">OpenAI 发布 GPT-6.2 Cyber</div><div class="p">宣称具备前所未有的网络安全能力、词元效率更高——「AI 攻防」叙事直接点燃网安板块。</div></div>
        <div class="tl"><div class="d">12-01</div><div class="h">DeepSeek 开源生产级昇腾推理代码</div><div class="p">国产模型 × 国产芯片推理闭环加速成型，华为昇腾/鲲鹏链爆发（常山北明、拓维信息 5 连板）。</div></div>
        <div class="tl"><div class="d">持续</div><div class="h">政策硬约束：2027 信创收官</div><div class="p">国资委 79 号文要求 2027 年底央国企信创替代收官，由「鼓励试点」转向「按期考核」，2026 年成为招标/交付高峰；国务院 834 号令将供应链安全升级为法定责任。</div></div>
        <div class="tl"><div class="d">持续</div><div class="h">数据要素/数据安全订单落地</div><div class="p">《能源行业数据安全管理办法（试行）》2026-07-01 施行；12 月电信上海「数据要素安全能力建设」228 万元、江苏 IDCISP 337 万元等项目招标，政务/能源/运营商采购密集。</div></div>
      </div>
    </div>
    <div class="card">
      <div style="font-weight:700;margin-bottom:8px">情绪与资金：反弹第 4 天，已进入分歧窗口</div>
      <div id="chartSent" class="chart sm"></div>
      <div class="note">11-27 涨停 417 家、跌停 0 家（情绪高潮）；12-01 涨停回落至 65 家、跌停 16 家、炸板率 36.9%——按量价研究规则，炸板率 ≥35% 触发风险闸门，题材参与需控仓位、等分歧，不宜在情绪高点追涨。</div>
      <div style="margin-top:14px">
        <span class="chip">12-01 两市成交 ~2.35 万亿（连续放量）</span><span class="chip">12-01 涨停 65 家</span><span class="chip">炸板率 36.9%</span><span class="chip">连板高度 5 板</span><span class="chip">机构：中金/中信建投/山西/招商/华龙 12 月共振</span>
      </div>
    </div>
  </div>
</section>

<section id="sectors">
  <h2><span class="no">03</span>三条线的成色：数据安全｜软件｜IT/信创</h2>
  <div class="sec-lead">三条线弹性和基本面完全不同：数据安全弹性最大但业绩最差；软件估值与基本面最均衡；IT/信创中期最确定但短期被妖股主导。</div>
  <div class="grid3">
    <div class="card">
      <div style="font-weight:800;color:var(--red);margin-bottom:6px">① 数据安全 / 网安 <span class="tag t-theme">弹性最大 · 业绩最弱</span></div>
      <div style="font-size:13px;color:var(--t2)">
        <p><b>催化：</b>GPT-6.2 Cyber、后量子密码迁移、美股网安映射、中金/中信建投「AI+安全景气加速」。</p>
        <p style="margin-top:6px"><b>基本面：</b>Q3 深信服、启明星辰、绿盟收入同比转正，深信服/启明星辰/迪普利润改善；但启明星辰、奇安信、绿盟、天融信、数字认证仍亏损，PE 为负或极高（三未信安 PE 超 5000 倍）。</p>
        <p style="margin-top:6px"><b>结论：</b>纯题材属性，适合小仓位短波段；只买龙头（深信服）与回踩确认的信号，不追首日涨停。</p>
        <p style="margin-top:6px"><b>代表：</b>深信服、启明星辰、奇安信、绿盟科技、天融信、三未信安、数字认证、电科网安。</p>
      </div>
    </div>
    <div class="card">
      <div style="font-weight:800;color:var(--cyan);margin-bottom:6px">② 软件（办公/工业/AI应用） <span class="tag t-core">配置价值最均衡</span></div>
      <div style="font-size:13px;color:var(--t2)">
        <p><b>催化：</b>云厂商 AI 资本开支、AI 订阅付费、DeepSeek 昇腾生态、板块深度回调后的修复。</p>
        <p style="margin-top:6px"><b>基本面：</b>2026 年 1–8 月软件业务收入增速回落至 8.8%、利润下滑（AI 投入拖累）；但龙头估值已到历史低位区：金山办公 PE 32、达梦数据 37、恒生电子 28，行业从「讲故事」回到「看估值」。</p>
        <p style="margin-top:6px"><b>结论：</b>配置仓优先放在软件龙头（办公、数据库、工业软件），节奏慢于网安但回撤更可控。</p>
        <p style="margin-top:6px"><b>代表：</b>金山办公、达梦数据、恒生电子、广联达、鼎捷数智（持仓）、用友网络（弱）。</p>
      </div>
    </div>
    <div class="card">
      <div style="font-weight:800;color:var(--purple);margin-bottom:6px">③ IT服务 / 信创 <span class="tag t-flex">中期最确定 · 短期妖股化</span></div>
      <div style="font-size:13px;color:var(--t2)">
        <p><b>催化：</b>2027 信创收官（79 号文）、834 号令、DeepSeek 昇腾、Q4 政企招标高峰。</p>
        <p style="margin-top:6px"><b>基本面：</b>IT 服务近两周涨停 86 次、38 只个股、最高 5 板，活跃度全市场第 3；但妖股化严重——华胜天成 20 日 +111%、常山北明/拓维信息 5 连板，业绩普遍亏损（PE 数百至负）。</p>
        <p style="margin-top:6px"><b>结论：</b>信创是中期最确定方向，短期参与优质龙头（紫光、神州数码、中科曙光）或 ETF，不碰纯妖。</p>
        <p style="margin-top:6px"><b>代表：</b>紫光股份（持仓）、神州数码、中科曙光、软通动力、润和软件、中国长城、中国软件。</p>
      </div>
    </div>
  </div>
</section>

<section id="judge">
  <h2><span class="no">04</span>会不会成为下一个题材：五维打分与三情景</h2>
  <div class="sec-lead">用题材成立度的五个维度打分：催化、产业逻辑、筹码位置、资金情绪、业绩兑现。当前得分 17/25（68 分，B+），具备「阶段性强势题材」条件，但尚不具备「主升主线」条件。</div>
  <div class="grid2">
    <div class="card">
      <div style="font-weight:700;margin-bottom:10px">题材成立度打分</div>
      <table class="score">
        <tr><th>维度</th><th style="width:130px">评分</th><th>依据</th></tr>
        <tr><td>催化新颖度</td><td><div class="bar"><i style="width:80%"></i></div>4 / 5</td><td>GPT-6.2 Cyber（12-01）、后量子密码（11-30）为全新增量</td></tr>
        <tr><td>产业逻辑</td><td><div class="bar"><i style="width:80%"></i></div>4 / 5</td><td>AI 安全预算 + 信创 2027 硬约束 + 数据要素订单，非纯概念</td></tr>
        <tr><td>筹码/位置</td><td><div class="bar"><i style="width:90%"></i></div>4.5 / 5</td><td>离 60 日高 -12%~-17%、年初至今负收益、机构低配，筹码轻</td></tr>
        <tr><td>资金/情绪</td><td><div class="bar"><i style="width:60%"></i></div>3 / 5</td><td>首日涨停潮 + 信息安全量比 5.22；但 12-01 炸板率 36.9% 触发风险闸门</td></tr>
        <tr><td>业绩兑现</td><td><div class="bar"><i style="width:30%"></i></div>1.5 / 5</td><td>网安普遍亏损、软件收入增速 8.8%，年报预告要等 1 月底</td></tr>
        <tr><td><b>合计</b></td><td><b>17 / 25（68 分）</b></td><td><b>B+：阶段性题材，波段操作</b></td></tr>
      </table>
    </div>
    <div class="card">
      <div style="font-weight:700;margin-bottom:10px">三情景概率（未来 1 个月）</div>
      <table>
        <tr><th>情景</th><th class="num">概率</th><th>触发条件与路径</th></tr>
        <tr><td><b class="good">升级为 12 月强势题材</b></td><td class="num">40%</td><td>3 个交易日内数据安全出现 3 板以上新龙头（非仅华为链存量妖股）；板块放量突破 11 月高点；中央经济工作会议提数据要素/信创；量能维持 1.5 万亿+。</td></tr>
        <tr><td><b>震荡轮动</b></td><td class="num">40%</td><td>网安/信创/软件内部轮动，指数震荡，个股分化；半导体虹吸资金时软件回落，但低位承接强。</td></tr>
        <tr><td><b class="bad">一日游/快速退潮</b></td><td class="num">20%</td><td>涨停家数 3 日内萎缩至 &lt;10、炸板率 &gt;45%、首日涨停股次日平均溢价为负、板块回吐首日涨幅一半以上。</td></tr>
      </table>
      <div style="margin-top:14px;font-weight:700">未来 3 个交易日判别清单</div>
      <ul class="check">
        <li class="good">✅ 升级信号：① 数据安全出现 3 板新龙头；② 板块成交额较前 5 日均值放大 30%+；③ 网络安全/数据安全指数站稳 20 日线；④ 信创招标/数据要素政策落地；⑤ 研报密集上调。</li>
        <li class="bad">❌ 证伪信号：① 涨停家数 &lt;10；② 炸板率 &gt;45%；③ 首日涨停股次日平均溢价 &lt;0；④ 板块回吐首日涨幅一半；⑤ 半导体重新虹吸资金。</li>
      </ul>
    </div>
  </div>
  <div class="concl">
    <b>要点：</b>当前处于「题材启动第 1 天」，历史上这类位置最容易出现两种错误——<b>把单日涨停潮当主线追高</b>，或<b>等确认后已错过第一波</b>。正确姿势是：用 ETF 参与第一波、个股等首次分歧、以 3 日判别清单决定去留。
  </div>
</section>

<section id="panel-advice">
  <h2><span class="no">05</span>题材投资建议：ETF 为主，个股等回踩</h2>
  <div class="sec-lead">总原则：题材总仓 ≤15%（ETF 6–8% + 个股 5–7%），科技总仓不增加、只做结构再平衡（高位半导体 → 低位软件）；单票 ≤3–4%；按 1/3–1/3–1/3 分三批。</div>

  <div class="card">
    <div style="font-weight:800;margin-bottom:8px">A. ETF 配置（核心工具，规避迷你 ETF）</div>
    <table>
      <tr><th>档位</th><th>代码 / 名称</th><th>跟踪指数</th><th class="num">规模</th><th class="num">日成交</th><th class="num">费率(约)</th><th>买入区间</th><th class="num">止损</th><th class="num">目标</th><th class="num">建议仓位</th></tr>
      <tr><td><span class="tag t-core">核心</span></td><td><b>159852</b> 软件ETF嘉实</td><td>中证全指软件</td><td class="num">86.4 亿</td><td class="num">3.83 亿</td><td class="num">0.5%+0.1%</td><td>0.60–0.62（回踩 MA20/MA60）</td><td class="num">0.575</td><td class="num">0.695 / 0.747</td><td class="num">4–6%</td></tr>
      <tr><td><span class="tag t-flex">弹性</span></td><td><b>516510</b> 云计算ETF易方达</td><td>中证云计算与大数据</td><td class="num">25.2 亿</td><td class="num">0.96 亿</td><td class="num">0.5%+0.1%</td><td>1.38–1.42（MA20 上方）</td><td class="num">1.33</td><td class="num">1.55 / 1.70</td><td class="num">2–3%</td></tr>
      <tr><td><span class="tag t-flex">数据暴露</span></td><td><b>515400</b> 大数据ETF富国</td><td>中证大数据产业</td><td class="num">11.6 亿</td><td class="num">0.67 亿</td><td class="num">0.5%+0.1%</td><td>0.73–0.75</td><td class="num">0.70</td><td class="num">0.82 / 0.886</td><td class="num">2%</td></tr>
      <tr><td><span class="tag t-etf">防御替代</span></td><td><b>510300</b> 沪深300ETF</td><td>沪深300</td><td class="num">千亿级</td><td class="num">数十亿</td><td class="num">0.15%+0.05%</td><td>4.05–4.12（MA20）</td><td class="num">3.96</td><td class="num">4.30（MA60）</td><td class="num">0–3%</td></tr>
    </table>
    <div class="note">⚠️ 不推荐：信息安全ETF嘉实（159613，规模 0.95 亿）、信创ETF汇添富（560850，0.87 亿）、信创ETF华宝（562030，0.61 亿）——规模/成交不足，易出现流动性折价；信息安全暴露用 515400 大数据ETF 替代。费率为常见合同口径，以基金公告/天天基金为准。</div>
    <div class="note">配置比例建议：个股 : ETF = 4 : 6（没时间盯盘/资金量小 → 100% ETF；能盯盘 → 个股不超过 40%）。</div>
  </div>

  <div class="card" style="margin-top:16px">
    <div style="font-weight:800;margin-bottom:8px">B. 个股四档（现价为 12-02 盘中 12:34 快照；技术位基于 12-01 收盘）</div>
    <table>
      <tr><th>档位</th><th>标的（代码）</th><th class="num">现价</th><th class="num">PE</th><th class="num">PB</th><th>买入区间</th><th>确认信号 / 触发</th><th class="num">目标 1 / 2</th><th class="num">止损</th><th class="num">单票上限</th><th>逻辑与周期</th></tr>
      <tr><td><span class="tag t-core">核心</span></td><td><b>深信服</b>（300454）</td><td class="num">135.34</td><td class="num">55.7</td><td class="num">5.03</td><td>128–132</td><td>回踩 MA60（128）/前高 127.9 不破</td><td class="num">148–151 / 160</td><td class="num">119.5</td><td class="num">4%</td><td>网安龙头、Q3 收入利润双正；中线波段</td></tr>
      <tr><td><span class="tag t-core">核心</span></td><td><b>金山办公</b>（688111）</td><td class="num">227.90</td><td class="num">32.1</td><td class="num">6.98</td><td>215–222</td><td>站稳 MA20 223 / MA60 228</td><td class="num">237 / 252</td><td class="num">207</td><td class="num">4%</td><td>办公软件+AI 订阅，估值历史低位；配置型</td></tr>
      <tr><td><span class="tag t-core">核心</span></td><td><b>达梦数据</b>（688692）</td><td class="num">173.50</td><td class="num">37.0</td><td class="num">4.97</td><td>155–168（左）/ 站上 175（右）</td><td>站上 MA20 174 并放量</td><td class="num">190 / 213</td><td class="num">150</td><td class="num">3%</td><td>国产数据库龙头，信创招标直接受益；左侧布局</td></tr>
      <tr><td><span class="tag t-flex">弹性</span></td><td><b>启明星辰</b>（002439）</td><td class="num">14.71</td><td class="num">-56</td><td class="num">1.64</td><td>13.8–14.2</td><td>回踩 MA60 13.83 / 前高 14.62 不破</td><td class="num">15.10 / 16.5</td><td class="num">12.90</td><td class="num">3%</td><td>中移动控股、网安综合；涨停不追，等回踩</td></tr>
      <tr><td><span class="tag t-flex">弹性</span></td><td><b>神州数码</b>（000034）</td><td class="num">26.17</td><td class="num">42.0</td><td class="num">2.27</td><td>24.8–25.4</td><td>突破 60 日高 24.15 后回踩不破</td><td class="num">29.6 / 33</td><td class="num">23.30</td><td class="num">3%</td><td>昇腾服务器 + 信创分销；4 天 3 板，等突破回踩</td></tr>
      <tr><td><span class="tag t-flex">弹性</span></td><td><b>润和软件</b>（300339）</td><td class="num">44.97</td><td class="num">376</td><td class="num">9.36</td><td>41.0–42.5</td><td>回踩 120 日高 42.03 附近企稳</td><td class="num">48 / 50</td><td class="num">39.50</td><td class="num">2%</td><td>鸿蒙/欧拉生态，高弹性高估值；短线</td></tr>
      <tr><td><span class="tag t-flex">持仓加仓</span></td><td><b>鼎捷数智</b>（300378）</td><td class="num">35.60</td><td class="num">31.1</td><td class="num">3.95</td><td>34.2–34.9</td><td>回踩 MA20 34.85 缩量</td><td class="num">38.5 / 40.2</td><td class="num">32.70</td><td class="num">+1%</td><td>工业软件、Q3 营收 +20%；持仓 6.4%，回踩小幅加</td></tr>
      <tr><td><span class="tag t-theme">主题小仓</span></td><td><b>绿盟科技</b>（300369）</td><td class="num">14.13</td><td class="num">-362</td><td class="num">4.55</td><td>12.2–12.8（等回踩）</td><td>首次分歧缩量、不破前高</td><td class="num">15.5 / 16</td><td class="num">11.50</td><td class="num">1.5%</td><td>5 日 +39% 已过热，只做回踩；不追</td></tr>
      <tr><td><span class="tag t-theme">主题小仓</span></td><td><b>奇安信</b>（688561）</td><td class="num">27.95</td><td class="num">-10.4</td><td class="num">3.04</td><td>26.3–27.2</td><td>站稳 MA60 26.71</td><td class="num">30 / 31.06</td><td class="num">24.60</td><td class="num">2%</td><td>网安龙头之一，仍亏损；跟随为主</td></tr>
      <tr><td><span class="tag t-theme">主题小仓</span></td><td><b>数字认证</b>（300579）</td><td class="num">26.35</td><td class="num">-159</td><td class="num">9.65</td><td>23.5–24.5</td><td>回踩 20 日高 23.55 企稳</td><td class="num">27.16 / 29</td><td class="num">22.30</td><td class="num">1%</td><td>电子认证/密码，纯题材；≤1%</td></tr>
      <tr><td><span class="tag t-theme">主题小仓</span></td><td><b>三未信安</b>（688489）</td><td class="num">33.92</td><td class="num">5519</td><td class="num">3.19</td><td>等回踩 28–30</td><td>分歧后缩量、不破 5 日线</td><td class="num">前高上方</td><td class="num">-10% 纪律</td><td class="num">1%</td><td>密码小盘妖股，r5 +56%；只做情绪</td></tr>
      <tr><td><span class="tag t-avoid">回避</span></td><td colspan="10">用友网络（亏损、20 日 -8%）、广联达（-10.3%）、恒生电子（-7.8%，无催化）、中国软件（PE 970）、华胜天成（20 日 +111%，妖）、常山北明/拓维信息（5 连板，不追）、天融信（未站上 MA60）、ST信安、浪潮信息（走势最弱，持有不加）</td></tr>
    </table>
    <div class="note">四档含义：核心配置 50–60%（业绩已兑现、估值可接受）｜弹性进攻 25–30%（订单/量产/连板催化）｜主题小仓 5–10%（事件驱动、高 PE/亏损）｜回避清单为同板块但走势/基本面被淘汰的标的，避免「买错补涨」。</div>
  </div>

  <div class="card" style="margin-top:16px">
    <div style="font-weight:800;margin-bottom:8px">C. 分批与条件化指令</div>
    <ul class="check">
      <li><b>第 1 批（现在，≤1/3）：只买 ETF。</b>159852 于 0.60–0.62、516510 于 1.38–1.42；<b>不买任何涨停个股</b>。</li>
      <li><b>第 2 批（首次分歧）：</b>板块回踩 5 日线且成交额较首日缩 30%+ → 买 ETF 1/3 + 核心股回踩区间（深信服 128–132、金山 215–222、达梦 155–168）。</li>
      <li><b>第 3 批（二波确认）：</b>放量突破 12-02 高点 + 数据安全出现 3 板新龙头 → 加最后 1/3（弹性档为主）。</li>
      <li><b>止损：</b>ETF 破买入价 -6%；个股收盘破止损价两日确认；题材仓整体回撤 -8% → 降半仓。</li>
      <li><b>证伪撤退：</b>若 3 个交易日内出现 ≥3 个证伪信号（见第 04 节），全部撤出，等 1 月二次探底（上证 3300–3450）后的中期建仓。</li>
      <li><b>结构再平衡：</b>当前科技持仓约 76%，不新增总量；可在半导体 ETF（芯片ETF/科创半导体 ETF 合计 6.05%）高位减 2–3%，换 159852，保持科技总仓不变。</li>
    </ul>
  </div>

  <div class="card" style="margin-top:16px">
    <div style="font-weight:800;margin-bottom:8px">D. 事件日历（未来 1–6 个月）</div>
    <table>
      <tr><th>日期</th><th>事件</th><th>影响标的 / 方向</th></tr>
      <tr><td>12-09</td><td>美联储 FOMC</td><td>风险偏好；成长/软件估值分母端</td></tr>
      <tr><td>12-10 ~ 12-11</td><td>中央经济工作会议</td><td>若提「数据要素/数字中国/信创」→ 题材升级；否则回踩</td></tr>
      <tr><td>12 月中旬</td><td>政企信创招标/中标密集期（Q4 采购旺季）</td><td>神州数码、达梦、紫光、太极股份、中国软件</td></tr>
      <tr><td>12-11</td><td>美国临时拨款截止</td><td>外围风险，影响风险偏好</td></tr>
      <tr><td>2027-01 下旬</td><td>年报业绩预告</td><td>网安亏损是否收窄、软件 AI 收入兑现 → 题材成色验证</td></tr>
      <tr><td>2026-07-01</td><td>《能源行业数据安全管理办法（试行）》施行</td><td>数据安全/密码/零信任订单</td></tr>
      <tr><td>2027 年底</td><td>央国企信创替代收官（79 号文）</td><td>信创中期主逻辑，2026 招标交付高峰</td></tr>
    </table>
  </div>
</section>

<section id="holdings">
  <h2><span class="no">06</span>📌 持仓影响：你的 41.8% 已在计算机链上</h2>
  <div class="sec-lead">按申万计算机口径，组合中紫光 + 浪潮 + 鼎捷 + 海康 + AI ETF ≈ __COMPW__%，是本次题材的「已经在场」仓位；缺的是纯数据安全/软件应用暴露。策略是「持有硬件 IT、用 ETF 补软件、不追妖股」。</div>
  <div class="card">
    <table>
      <tr><th>持仓</th><th>主题</th><th class="num">权重</th><th class="num">今日(12-02)</th><th class="num">现价</th><th class="num">浮盈</th><th>本次题材含义与动作</th></tr>
      __HOLD_ROWS__
      <tr><td colspan="7" style="color:var(--t2)">组合合计：市值 __TOTALMV__ 万元，今日加权 <b class="up">+__TODAYCHG__%</b>（12:34）。</td></tr>
    </table>
    <div style="margin-top:14px" class="grid2">
      <div>
        <div style="font-weight:700;margin-bottom:6px">逐只动作</div>
        <ul class="check">
          <li><b>紫光股份（15.1%）：持有。</b>信创+算力+IT 基础设施三重受益，PE 24.7 不贵；但权重过高，反弹至 28.1（MA60）–29.5 先减 1/3，跌破 22.9（MA20）减仓；回踩 24.5–25.2 可小幅加 ≤1%。</li>
          <li><b>浪潮信息（11.0%）：持有不加。</b>服务器逻辑但本轮最弱（离 60 日高 -43.7%），反弹 56.5–57（20 日高）减 1/3；PE 15 是安全垫，但不构成加仓理由。</li>
          <li><b>鼎捷数智（6.4%）：持有，回踩加。</b>工业软件直接受益软件修复，Q3 营收 +20%；34.2–34.9 回踩可加 ≤1%，止损 32.7。</li>
          <li><b>海康威视（6.0%）：持有。</b>安防+AI 安全沾边，主逻辑仍是智能物联；跟随，不加。</li>
          <li><b>芯片ETF + 科创半导体ETF（6.05%）：高位减 2–3% 换 159852</b>，科技总仓不变，降低硬件集中度。</li>
          <li><b>人工智能ETF（3.2%）：持有。</b>含软件/AI 应用成分，间接受益。</li>
        </ul>
      </div>
      <div>
        <div style="font-weight:700;margin-bottom:6px">组合视角结论</div>
        <div class="concl" style="margin-top:4px">
          <b>你不需要「上车」，你需要「换座位」。</b>组合已是科技重仓（≈76%），其中计算机口径 41.8%，但集中在硬件/服务器（紫光+浪潮 26%），纯软件仅鼎捷 6.4%、数据安全为 0。<br><br>
          本次题材若成立，最大受益者是「软件/网安」而非「服务器」——因此：<b>不加总仓、以半导体 ETF 高位减仓换软件 ETF、个股只做回踩</b>，既参与题材又不放大科技 β。若题材证伪，损失控制在 2–3% 的组合层面。
        </div>
      </div>
    </div>
  </div>
</section>

<section id="risk">
  <h2><span class="no">07</span>风险与免责</h2>
  <div class="grid3">
    <div class="card"><div style="font-weight:700;color:var(--red)">短期风险</div>
      <ul class="check" style="margin-top:6px">
        <li>题材一日游：2–3 日涨停萎缩、炸板率飙升即证伪</li>
        <li>12-01 炸板率 36.9% 已触发风险闸门，情绪高点买入回撤大</li>
        <li>妖股监管风险：常山北明/拓维信息 5 连板，波动剧烈</li>
        <li>迷你 ETF 流动性风险（信息安全ETF 0.95 亿，已回避）</li>
      </ul></div>
    <div class="card"><div style="font-weight:700;color:var(--gold)">中期风险</div>
      <ul class="check" style="margin-top:6px">
        <li>大盘 12 月仍在磨底期，1 月上旬–2 月中可能二次探底（3300–3450）</li>
        <li>网安/软件 Q4 业绩不及预期（预告 1 月底）</li>
        <li>信创招标验收慢于考核节点、AI 订阅付费转化不及预期</li>
        <li>半导体硬件重新虹吸资金，软件补涨结束</li>
      </ul></div>
    <div class="card"><div style="font-weight:700;color:var(--cyan)">数据与口径说明</div>
      <ul class="check" style="margin-top:6px">
        <li>盘中数据为 12-02 12:34–12:40 快照，收盘后可能变化</li>
        <li>板块/概念日线截至 12-01；PE/PB 为腾讯 TTM 口径</li>
        <li>ETF 规模/成交为盘中快照，费率以基金公告为准</li>
        <li>本报告为研究参考，不构成投资建议</li>
      </ul></div>
  </div>
  <div class="foot">
    <div><b>数据来源：</b>同花顺板块/概念日线（经由 market_pulse 同源接口）、腾讯财经实时行情、新浪财经日K、市场主线复盘 latest.json（12-02 12:31）、持仓快照（12-02 12:34）。</div>
    <div class="srcs" style="margin-top:10px">
      <a href="https://cj.sina.com.cn/articles/view/5182171545/134e1a99902002lw50">新浪财经：网络安全概念飙升，绿盟科技、格尔软件涨停！AI+安全景气度加速上行（2026-12-02）</a>
      <a href="https://wallstreetcn.com/livenews/3209050">华尔街见闻：网络安全概念持续拉升，山石网科、绿盟科技 20cm 涨停（2026-12-02）</a>
      <a href="https://stock.10jqka.com.cn/20261202/c682444425.shtml">同花顺：算力需求兑现利润翻倍，安全预算提升或成信创下一主线（2026-12-02）</a>
      <a href="http://field.10jqka.com.cn/20261202/c682442509.shtml">同花顺：人工智能核心产业规模破 1.2 万亿元，推动数据安全需求释放（2026-12-02）</a>
      <a href="https://finance.sina.com.cn/money/fund/jjh/2026-12-02/doc-inkatexm2630778.shtml">新浪：DeepSeek 验证昇腾推理能力，自主可控逻辑强化（2026-12-02）</a>
      <a href="https://fund.10jqka.com.cn/20261202/c682445341.shtml">同花顺：DeepSeek 开源昇腾推理代码叠加 AI 安全发酵，软件指数盘中涨近 3%（2026-12-02）</a>
      <a href="https://vipwt1.cfi.cn/p20261201000195.html">中财网：量能配合核心方向凝聚（12-01 复盘，第二梯队含 IT 服务/软件开发）</a>
      <a href="https://fund.eastmoney.com/a/202612023945206793.html">东方财富：常山北明 5 连板，引爆涨停潮（2026-12-02）</a>
      <a href="https://market.jfinfo.com/news/4083899">金融界：启明星辰涨停解读（2026-12-02）</a>
    </div>
  </div>
</section>
</div>

<script>
const BOARD = __BOARD__;
const CONCEPT = __CONCEPT__;
const TODAY = __TODAY__;
const SENT = __SENT__;

function tc(){const dark=document.body.classList.contains('dark');
  return {text:dark?'#d4cfc4':'#26241e',muted:dark?'#737368':'#8b8476',grid:dark?'#2a2a25':'#e6dfd1',card:dark?'#1c1c18':'#fffdf8'};}
let charts=[];
function mk(id,opt){const el=document.getElementById(id);if(!el||!window.echarts)return;const c=echarts.init(el);c.setOption(opt);charts.push(c);}
const PALETTE=['#8b8476','#2b786e','#6255a5','#b23f32','#2c6fbb','#9a6d12'];
function axisBase(){const k=tc();return {axisLine:{lineStyle:{color:k.grid}},axisLabel:{color:k.muted},splitLine:{lineStyle:{color:k.grid,type:'dashed'}},axisPointer:{label:{backgroundColor:k.text}}};}
function render(){
  charts.forEach(c=>c.dispose());charts=[];
  const k=tc();
  // board chart
  mk('chartBoard',{color:PALETTE,backgroundColor:'transparent',tooltip:{trigger:'axis',valueFormatter:v=>v.toFixed(1)},
    legend:{top:0,textStyle:{color:k.muted},itemWidth:12,itemHeight:8},
    grid:{left:42,right:14,top:34,bottom:26},
    xAxis:{type:'category',data:BOARD.dates,boundaryGap:false,...axisBase(),axisLabel:{color:k.muted,interval:9,fontSize:10}},
    yAxis:{type:'value',scale:true,...axisBase()},
    series:Object.entries(BOARD.series).map(([n,vs],i)=>({name:n,type:'line',data:vs,smooth:true,symbol:'none',lineStyle:{width:n==='半导体'?2.5:(n==='上证指数'?1.6:2),type:n==='上证指数'?'dashed':'solid'}}))});
  // concept chart
  mk('chartConcept',{color:['#b23f32','#9a6d12','#6255a5','#2b786e'],backgroundColor:'transparent',tooltip:{trigger:'axis',valueFormatter:v=>v.toFixed(1)},
    legend:{top:0,textStyle:{color:k.muted},itemWidth:12,itemHeight:8},
    grid:{left:42,right:14,top:34,bottom:26},
    xAxis:{type:'category',data:CONCEPT.dates,boundaryGap:false,...axisBase(),axisLabel:{color:k.muted,interval:9,fontSize:10}},
    yAxis:{type:'value',scale:true,...axisBase()},
    series:Object.entries(CONCEPT.series).map(([n,vs])=>({name:n,type:'line',data:vs,smooth:true,symbol:'none',lineStyle:{width:2}}))});
  // today bars
  const grpColor={'网安':'#b23f32','信创/华为链':'#6255a5','软件':'#2b786e'};
  const sorted=[...TODAY].sort((a,b)=>a[1]-b[1]);
  mk('chartToday',{backgroundColor:'transparent',tooltip:{trigger:'axis',axisPointer:{type:'shadow'},valueFormatter:v=>v+'%'},
    grid:{left:80,right:56,top:14,bottom:24},
    xAxis:{type:'value',...axisBase()},
    yAxis:{type:'category',data:sorted.map(x=>x[0]),...axisBase(),axisLabel:{color:k.text,fontSize:11}},
    series:[{type:'bar',data:sorted.map(x=>({value:x[1],itemStyle:{color:grpColor[x[2]]||'#8b8476',borderRadius:[0,4,4,0]}})),
      label:{show:true,position:'right',color:k.muted,fontSize:10,formatter:p=>p.value+'%'},barWidth:'62%'}]});
  // sentiment
  mk('chartSent',{backgroundColor:'transparent',tooltip:{trigger:'axis'},legend:{top:0,textStyle:{color:k.muted},itemWidth:12,itemHeight:8},
    grid:{left:40,right:44,top:32,bottom:24},
    xAxis:{type:'category',data:SENT.dates,...axisBase(),axisLabel:{color:k.muted,fontSize:10,interval:2}},
    yAxis:[{type:'value',...axisBase()},{type:'value',max:100,...axisBase(),axisLabel:{color:k.muted,fontSize:10,formatter:'{value}%'}}],
    series:[
      {name:'涨停',type:'bar',data:SENT.zt,itemStyle:{color:'#b23f32',borderRadius:[2,2,0,0]},barMaxWidth:12},
      {name:'跌停',type:'bar',data:SENT.dt,itemStyle:{color:'#2f7a3a',borderRadius:[2,2,0,0]},barMaxWidth:12},
      {name:'炸板率',type:'line',yAxisIndex:1,data:SENT.zb_rate,smooth:true,symbol:'circle',symbolSize:4,lineStyle:{color:'#9a6d12',width:2},itemStyle:{color:'#9a6d12'}}
    ]});
}
function toggleTheme(){
  document.body.classList.toggle('dark');
  try{localStorage.setItem('theme',document.body.classList.contains('dark')?'dark':'light');}catch(e){}
  document.getElementById('themeBtn').textContent=document.body.classList.contains('dark')?'☀️ 白天':'🌙 夜间';
  if(window.echarts){render();}
}
document.addEventListener('DOMContentLoaded',function(){
  const dark=document.body.classList.contains('dark');
  document.getElementById('themeBtn').textContent=dark?'☀️ 白天':'🌙 夜间';
  if(window.echarts){render();window.addEventListener('resize',()=>charts.forEach(c=>c.resize()));}
  else{document.querySelectorAll('.chart').forEach(el=>el.innerHTML='<div style="color:#8b8476;padding:40px;text-align:center">图表库未加载：请确认同目录存在 echarts.min.js</div>');}
});
</script>
</body>
</html>'''

html = (html.replace("__BOARD__", BOARD).replace("__CONCEPT__", CONCEPT)
            .replace("__TODAY__", TODAY).replace("__SENT__", SENT)
            .replace("__HOLD_ROWS__", hold_rows)
            .replace("__COMPW__", f"{computer_w:.1f}")
            .replace("__TOTALMV__", f"{snap['total_mv_cny']/10000:.2f}")
            .replace("__TODAYCHG__", f"{snap['today_chg_w']:.2f}"))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write(html)
print("WROTE", OUT, len(html), "chars")
print("computer weight", round(computer_w, 2), "| today", snap["today_chg_w"])
