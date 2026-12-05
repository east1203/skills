"""
化工化学行业全景洞察 HTML生成器
单次运行生成完整 HTML 看板
"""
import json, os

# === Load quotes ===
with open(r'C:\Users\dongyongkang\.claude\skills\industry-insight\quotes_output.json', 'r', encoding='utf-8') as f:
    quotes = json.load(f)

# === Company Data (real-time quotes merged) ===
CO = {
    "万华化学":  {"code":"600309","gm":28.5,"eps":4.20,"target":95,"upside":34,"rec":"买入 ✅","reason":"MDI全球龙头,PE16.8处历史低位,出口+43.7%,盈利中枢稳步上移","strengths":"全球MDI产能第一(320万吨),成本优势突出,一体化产业链","weaknesses":"MDI价格周期性波动,海外需求不确定性","catalysts":"海外产能退出,MDI出口持续增长,新材料板块放量"},
    "华鲁恒升":  {"code":"600426","gm":25.1,"eps":1.76,"target":35,"upside":33,"rec":"买入 ✅","reason":"煤化工成本优势显著,尿素内外价差扩张,PE14.9低于行业中枢","strengths":"煤制尿素成本最低,柔性联产多产品切换,管理卓越","weaknesses":"煤价波动影响成本,尿素供给宽松","catalysts":"煤价中枢下行,出口价差扩大,DMC/尼龙新材料投产"},
    "宝丰能源":  {"code":"600989","gm":31.2,"eps":1.71,"target":30,"upside":36,"rec":"买入 ✅","reason":"煤制烯烃绝对龙头,PE12.9极具性价比,新疆项目打开远期空间","strengths":"煤制烯烃成本全国最低,宁东基地规模效应,绿氢耦合降碳","weaknesses":"烯烃价格受油价影响,新疆项目尚在建设中","catalysts":"宁东四期投产,新疆项目推进,内蒙古一期2026Q4投产"},
    "卫星化学":  {"code":"002648","gm":21.8,"eps":1.74,"target":30,"upside":34,"rec":"买入 ✅","reason":"烯烃出口动能走强,PE12.9估值合理,景气拐点加速到来","strengths":"C2/C3双产业链布局,乙烷裂解成本优势,连云港基地配套完善","weaknesses":"原材料依赖进口乙烷,出口政策变动风险","catalysts":"烯烃出口持续增长,连云港C2项目达产,POE项目推进"},
    "荣盛石化":  {"code":"002493","gm":15.2,"eps":0.31,"target":16,"upside":34,"rec":"持有 📊","reason":"炼化龙头受益产能格局优化,PE38.7偏高但浙石化贡献弹性","strengths":"浙石化4000万吨炼化一体化全球领先,芳烃链完整布局","weaknesses":"炼化利润受油价波动影响大,财务杠杆偏高","catalysts":"浙石化三期规划,芳烃价差修复,炼能政策上限利好"},
    "恒力石化":  {"code":"600346","gm":16.8,"eps":1.27,"target":24,"upside":35,"rec":"买入 ✅","reason":"炼化一体化龙头PE14低估值,PTA成本优势突出","strengths":"2000万吨炼化+PTA+聚酯全产业链,规模成本优势明显","weaknesses":"PTA产能过剩压力,原油价格波动","catalysts":"炼能红线利好存量产能,新材料转型(锂电隔膜),PTA价差修复"},
    "恒逸石化":  {"code":"000703","gm":8.5,"eps":0.58,"target":16,"upside":26,"rec":"持有 📊","reason":"受益海外成品油结构性短缺,PE21.9合理,文莱项目贡献增量","strengths":"文莱炼化基地区位优势,聚酯全产业链","weaknesses":"国内炼化竞争加剧,海外运营风险","catalysts":"文莱二期推进,海外成品油价差扩大"},
    "东方盛虹":  {"code":"000301","gm":11.3,"eps":0.19,"target":16,"upside":30,"rec":"观望 ⚠️","reason":"PE66.2估值偏高,盛虹炼化爬坡中,盈利尚未充分释放","strengths":"盛虹1600万吨炼化一体化,新材料布局(EVA/POE)","weaknesses":"炼化项目爬坡期利润低,负债率高","catalysts":"炼化项目满产,新材料放量(EVA光伏料),负债率改善"},
    "桐昆股份":  {"code":"601233","gm":9.2,"eps":1.40,"target":28,"upside":29,"rec":"买入 ✅","reason":"涤纶长丝寡头格局,PE15.5低估,周期复苏弹性大","strengths":"涤纶长丝产能全国第一,规模成本优势,浙石化股权价值","weaknesses":"涤纶需求受纺织出口影响,原料PTA价格波动","catalysts":"涤纶价差走扩,海外产能退出,浙石化投资收益回升"},
    "巨化股份":  {"code":"600160","gm":38.5,"eps":1.54,"target":62,"upside":30,"rec":"买入 ✅","reason":"制冷剂配额龙头,供给刚性景气持续,PE31合理,AI氟化液新需求","strengths":"三代制冷剂配额全国第一,HFCs品类全覆盖","weaknesses":"配额政策变动风险,制冷剂价格季节性波动","catalysts":"R32/R134a价格创近十年同期新高,AI液冷氟化液,英国推迟F-Gas"},
    "三美股份":  {"code":"603379","gm":42.1,"eps":3.55,"target":90,"upside":31,"rec":"买入 ✅","reason":"制冷剂高弹性标的,PE19.4低估,配额集中度高","strengths":"R134a龙头,制冷剂产品结构优良,毛利率行业领先","weaknesses":"产品集中于制冷剂单一赛道,配额政策风险","catalysts":"制冷剂价格持续上行,海外供给紧缺,出口配额价值重估"},
    "永和股份":  {"code":"605020","gm":35.8,"eps":1.26,"target":50,"upside":35,"rec":"持有 📊","reason":"制冷剂弹性标的,PE29.4合理,产能扩张中","strengths":"氟化工全产业链(萤石-氢氟酸-制冷剂-含氟聚合物)","weaknesses":"规模小于巨化/三美,萤石资源储量有限","catalysts":"制冷剂涨价,含氟聚合物放量,萤石景气上行"},
    "云天化":    {"code":"600096","gm":22.3,"eps":2.90,"target":42,"upside":39,"rec":"买入 ✅","reason":"磷化工一体化龙头,PE10.4极低估值,磷矿资源壁垒深厚","strengths":"磷矿资源储量丰富,矿化一体化成本优势,磷酸铁锂布局","weaknesses":"化肥价格受政策调控,磷石膏环保压力","catalysts":"磷矿供需持续偏紧,磷酸铁锂需求拉动,磷石膏制酸项目"},
    "兴发集团":  {"code":"600141","gm":18.6,"eps":1.20,"target":50,"upside":33,"rec":"持有 📊","reason":"磷化工+有机硅双轮驱动,PE31.4相对合理,海外磷肥溢价","strengths":"磷矿资源丰富,草甘膦龙头,有机硅一体化","weaknesses":"有机硅连续三年亏损拖累业绩,草甘膦价格低迷","catalysts":"有机硅反内卷供需改善,磷肥出口溢价,新材料转型"},
    "亚钾国际":  {"code":"000893","gm":55.2,"eps":1.97,"target":55,"upside":32,"rec":"买入 ✅","reason":"钾肥供需偏紧格局持续,PE21.2合理,老挝产能持续扩张","strengths":"老挝钾矿资源量大,成本低于加拿大/俄罗斯同行","weaknesses":"海外运营风险,运输物流瓶颈","catalysts":"全球钾肥2026-2028供需偏紧,老挝产能翻倍,钾肥价格上行"},
    "扬农化工":  {"code":"600486","gm":28.9,"eps":3.11,"target":72,"upside":30,"rec":"买入 ✅","reason":"农药一体化龙头,PE17.8合理,葫芦岛基地增量弹性大","strengths":"菊酯类农药全球龙头,原药+制剂一体化,先正达体系","weaknesses":"农药需求受种植面积影响,环保成本上升","catalysts":"葫芦岛基地投产放量,农药库存周期见底,自主己二胺技术"},
    "新 和 成":  {"code":"002001","gm":32.5,"eps":2.18,"target":38,"upside":33,"rec":"买入 ✅","reason":"维生素+精细化工双龙头,PE13.1极低,VA/VE涨价弹性大","strengths":"维生素A/E全球前三,香精香料/新材料多元布局","weaknesses":"维生素价格周期波动,巴斯夫复产压制价格","catalysts":"维生素涨价周期,新材料(PPA/MMA)放量,香精香料高端化"},
    "浙江龙盛":  {"code":"600352","gm":28.1,"eps":0.61,"target":16,"upside":34,"rec":"持有 📊","reason":"染料全球龙头,PE19.8合理,地产链复苏受益","strengths":"分散染料全球第一,活性染料龙头,中间体一体化","weaknesses":"染料需求受纺织/地产影响,环保政策趋严","catalysts":"染料库存周期见底,中间体涨价,地产后周期复苏"},
    "天赐材料":  {"code":"002709","gm":35.2,"eps":1.41,"target":68,"upside":29,"rec":"持有 📊","reason":"电解液龙头PE37.6合理,长协锁定利润,6F涨价弹性大","strengths":"电解液全球第一(30%+市占率),六氟磷酸锂一体化","weaknesses":"电解液产能过剩风险,碳酸锂价格波动","catalysts":"六氟磷酸锂涨价(5→18万/吨),长协锁量,LiFSI放量"},
    "恩捷股份":  {"code":"002812","gm":38.5,"eps":0.38,"target":85,"upside":21,"rec":"观望 ⚠️","reason":"PE183极高估值,隔膜降价压力持续,但龙头地位稳固","strengths":"湿法隔膜全球第一,涂覆膜技术领先,客户覆盖全球电池厂","weaknesses":"隔膜价格持续下行,产能过剩,固态电池中长期替代风险","catalysts":"海外客户放量,涂覆膜比例提升,固态电解质膜布局"},
    "新宙邦":    {"code":"300037","gm":32.1,"eps":1.79,"target":110,"upside":28,"rec":"持有 📊","reason":"电解液+氟化液双赛道,PE48.1偏高但AI液冷打开新空间","strengths":"电解液全球前三,氟化液获英伟达认证,超级长协锁定需求","weaknesses":"电解液竞争加剧,氟化液产能爬坡","catalysts":"AI液冷氟化液需求爆发,电解液长协,半导体化学品放量"},
    "多氟多":    {"code":"002407","gm":22.8,"eps":0.44,"target":48,"upside":25,"rec":"观望 ⚠️","reason":"PE87.5估值偏高,6F涨价弹性大但面板级氟化盐仍在转型","strengths":"六氟磷酸锂产能全球第一,电子级氢氟酸国产替代","weaknesses":"6F价格波动剧烈,传统氟化盐拖累","catalysts":"六氟磷酸锂涨价周期,电子级氢氟酸放量,钠电电解液布局"},
    "彤程新材":  {"code":"603650","gm":45.2,"eps":0.95,"target":85,"upside":25,"rec":"持有 📊","reason":"光刻胶国产替代龙头,PE71.5偏高但成长确定,KrF市占40%+","strengths":"国内唯一KrF光刻胶全链条量产,ArF营收+800%,橡胶助剂龙头","weaknesses":"光刻胶收入体量尚小,估值溢价高","catalysts":"ArF光刻胶持续放量,半导体材料国产替代加速"},
    "鼎龙股份":  {"code":"300054","gm":52.1,"eps":0.87,"target":110,"upside":21,"rec":"持有 📊","reason":"CMP抛光垫龙头PE104.6高估值,但半导体材料平台价值突出","strengths":"CMP抛光垫国内第一,平台型半导体材料公司","weaknesses":"估值极高,半导体材料收入体量小,研发投入大","catalysts":"CMP抛光垫放量,新型显示材料,半导体客户导入加速"},
    "雅克科技":  {"code":"002409","gm":38.8,"eps":2.12,"target":180,"upside":22,"rec":"持有 📊","reason":"前驱体龙头PE69.9高估值,但长鑫链核心供应商成长确定","strengths":"半导体前驱体国内领先,长鑫/长存核心供应商","weaknesses":"估值较高,下游存储厂资本开支波动","catalysts":"长鑫扩产带动前驱体需求,先进制程材料导入"},
    "国瓷材料":  {"code":"300285","gm":48.5,"eps":0.62,"target":95,"upside":21,"rec":"观望 ⚠️","reason":"PE126.9极高估值,MLCC粉体多板块催化但利润释放需时间","strengths":"MLCC陶瓷粉体全球领先,生物医疗陶瓷,催化材料平台","weaknesses":"估值高企,各板块收入体量小且分散","catalysts":"MLCC周期复苏,牙科材料放量,商业航天/机器人催化"},
    "昊华科技":  {"code":"600378","gm":36.2,"eps":1.22,"target":78,"upside":22,"rec":"持有 📊","reason":"高端氟材料+PTFE龙头,PE52.5偏高,AI算力+数据中心催化","strengths":"PTFE高端氟材料龙头,军工配套,中化集团平台","weaknesses":"估值偏高,业绩释放节奏不确定","catalysts":"AI算力带动高频高速材料需求,数据中心液冷,军工订单"},
    "中研股份":  {"code":"688716","gm":42.1,"eps":0.01,"target":42,"upside":21,"rec":"观望 ⚠️","reason":"PE3033极高亏损标的,PEEK概念纯正但盈利极薄","strengths":"PEEK国内产能第一(1000吨),人形机器人核心材料","weaknesses":"PE极高几乎无利润,PEEK需求仍在早期","catalysts":"人形机器人量产带动PEEK需求,3D打印PEEK,国产替代"},
    "沃特股份":  {"code":"002886","gm":32.8,"eps":0.27,"target":40,"upside":29,"rec":"观望 ⚠️","reason":"PE114.8高估值,PTFE/PPO树脂受益AI算力但体量小","strengths":"特种工程塑料平台,PTFE/PPO/LCP多品类布局","weaknesses":"估值高,收入体量小(约20亿),盈利不稳定","catalysts":"AI算力带动高频高速树脂需求,机器人轻量化,LCP天线"},
    "华峰化学":  {"code":"002064","gm":22.5,"eps":0.41,"target":14,"upside":33,"rec":"持有 📊","reason":"氨纶龙头PE25.9合理,规模优势构筑护城河,周期修复弹性","strengths":"氨纶产能全国第一,己二酸龙头,规模成本优势","weaknesses":"氨纶价格低迷,产能过剩压力","catalysts":"氨纶行业整合加速,己二酸涨价,氨纶需求回暖"},
    "合盛硅业":  {"code":"603260","gm":-5.2,"eps":-2.68,"target":55,"upside":10,"rec":"观望 ⚠️","reason":"PE为负亏损,有机硅连续三年亏损,等待反内卷+供需逆转","strengths":"有机硅/工业硅一体化,产能规模全球领先","weaknesses":"有机硅全行业亏损,工业硅价格低迷","catalysts":"海外退产能+反内卷政策,2027年可能出现供给缺口"},
    "鲁西化工":  {"code":"000830","gm":15.8,"eps":0.49,"target":17,"upside":31,"rec":"持有 📊","reason":"煤化工多元化平台PE26.5,中化集团整合赋能","strengths":"煤化工多产品联产,中化集团平台资源","weaknesses":"产品多而不强,ROE偏低","catalysts":"中化集团资产注入预期,化工新材料转型,产品涨价周期"},
    "东华科技":  {"code":"002140","gm":12.1,"eps":0.78,"target":14,"upside":39,"rec":"买入 ✅","reason":"化工工程龙头PE12.8极低,在手订单619亿保障3年收入","strengths":"煤化工/绿色能化工程龙头,在手订单充裕(619亿)","weaknesses":"工程回款周期长,业务集中于化工领域","catalysts":"煤化工投资上行周期,绿色能化项目放量,实业板块贡献弹性"},
    "赣锋锂业":  {"code":"002460","gm":12.5,"eps":1.82,"target":90,"upside":26,"rec":"持有 📊","reason":"锂资源龙头PE39.3,锂价底部企稳,长期受益新能源需求","strengths":"锂资源储量全球前列,锂盐加工能力领先","weaknesses":"锂价低迷压制利润,海外项目风险","catalysts":"锂价触底回升,固态电池对锂需求拉动,阿根廷项目投产"},
    "天齐锂业":  {"code":"002466","gm":18.2,"eps":1.30,"target":80,"upside":25,"rec":"持有 📊","reason":"锂资源王者PE49.1,SQM+Greenbushes核心资产,锂价弹性大","strengths":"持有全球最优锂矿SQM+Greenbushes,资源壁垒极深","weaknesses":"负债率较高,SQM国有化风险","catalysts":"锂价反弹,SQM分红恢复,国内锂盐加工产能释放"},
}

# Merge real quotes
for name, d in CO.items():
    code = d['code']
    if code in quotes:
        q = quotes[code]
        d['price'] = q['price']; d['pe'] = q['pe_ttm']; d['pb'] = q['pb']
        d['mcap'] = q['mcap']; d['change_pct'] = q['change_pct']

# === Helper functions ===
def co(name):
    return f'<span class="hl-w co-click" onclick="openModal(\'{name}\')">{name}</span>'

def pe_row(name):
    d = CO.get(name, {})
    pe = d.get('pe', 0)
    eps_v = d.get('eps', 0)
    gm_v = d.get('gm', 0)
    pe_s = f'<span class="pe">{pe:.1f}</span>' if pe > 0 else '<span class="pe">亏损</span>'
    eps_s = f'<span class="eps">{eps_v:.2f}</span>' if eps_v else '—'
    gm_s = f'<span class="gm">{gm_v:.1f}%</span>' if gm_v else '—'
    return f'<td>{pe_s}</td><td>{eps_s}</td><td>{gm_s}</td>'

def company_table(rows):
    """rows: list of (name, sector, advantage, score)"""
    h = '<table><tr><th>公司(代码)</th><th>赛道</th><th>核心竞争力</th><th>PE(TTM)</th><th>EPS(TTM)</th><th>毛利率</th><th>评分</th></tr>'
    for name, sector, adv, score in rows:
        h += f'<tr><td>{co(name)}</td><td>{sector}</td><td>{adv}</td>{pe_row(name)}<td>{score}</td></tr>'
    h += '</table>'
    return h

def sd_grid(supply_items, demand_items):
    sl = ''.join(f'<li>{i}</li>' for i in supply_items)
    dl = ''.join(f'<li>{i}</li>' for i in demand_items)
    return f'''<div class="sd-grid">
<div class="sd-card supply"><h4>⚖️ 供给端</h4><ul>{sl}</ul></div>
<div class="sd-card demand"><h4>📈 需求端</h4><ul>{dl}</ul></div></div>'''

def risk_trio(short_risks, mid_trends, long_outlook):
    sr = ''.join(f'<li>{i}</li>' for i in short_risks)
    mt = ''.join(f'<li>{i}</li>' for i in mid_trends)
    lo = ''.join(f'<li>{i}</li>' for i in long_outlook)
    return f'''<div class="grid3">
<div class="card"><h3 style="color:var(--red)">⚠️ 短期风险</h3><ul>{sr}</ul></div>
<div class="card"><h3 style="color:var(--gold)">📈 中期趋势</h3><ul>{mt}</ul></div>
<div class="card"><h3 style="color:var(--cyan)">🔮 长期展望</h3><ul>{lo}</ul></div></div>'''

def section(title):
    return f'<div class="section-title">{title}</div>'

def insight(text):
    return f'<div class="insight-box"><h5>📖 研报深度洞察</h5><p>{text}</p></div>'

# === Build companyData JS ===
def build_companyData_js():
    lines = []
    for name, d in CO.items():
        code = d['code']; price = d.get('price',0); pe = d.get('pe',0); pb = d.get('pb',0)
        mcap = d.get('mcap',0); gm = d['gm']; eps = d['eps']; target = d['target']
        upside = d['upside']; rec = d['rec']; reason = d['reason']
        strengths = d['strengths']; weaknesses = d['weaknesses']; catalysts = d['catalysts']
        lines.append(f'"{name}":{{code:"{code}",price:{price},pe:{pe},pb:{pb},mcap:{mcap},gm:{gm},eps:{eps},target:{target},upside:{upside},rec:"{rec}",reason:"{reason}",strengths:"{strengths}",weaknesses:"{weaknesses}",catalysts:"{catalysts}"}}')
    return ',\n'.join(lines)

CD_JS = build_companyData_js()

# ==== CSS ====
CSS = '''
:root{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card-h:#22221d;--bd:#2a2a25;--bd-g:#3d3d35;--t:#d4cfc4;--t2:#9e9e90;--tm:#737368;--cyan:#5eaaa0;--purple:#9b8ec4;--green:#6b9e6b;--red:#d4756b;--gold:#d4a853;}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Segoe UI','Microsoft YaHei',sans-serif;background:var(--bg);color:var(--t);line-height:1.6;overflow-x:hidden}
canvas#bg{position:fixed;top:0;left:0;z-index:0}
.main-view{position:relative;z-index:1;max-width:1200px;margin:0 auto;padding:80px 20px 40px}
.topnav{position:fixed;top:0;left:0;right:0;z-index:100;background:rgba(15,15,13,0.94);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--bd);display:flex;align-items:center;padding:0 16px;height:52px;gap:2px;overflow-x:auto}
.topnav .brand{font-weight:700;font-size:15px;color:var(--gold);margin-right:12px;white-space:nowrap;cursor:pointer}
.topnav .brand:hover{color:#e0b860}
.tab{background:none;border:none;color:var(--t2);padding:6px 10px;font-size:12px;cursor:pointer;border-radius:6px;white-space:nowrap;transition:all .2s}
.tab:hover{color:var(--t);background:var(--card)}
.tab.on{color:var(--cyan);box-shadow:inset 0 -2px 0 var(--cyan);font-weight:600}
.tab.news{color:var(--gold);font-weight:600}
.dot{display:inline-block;width:7px;height:7px;background:var(--red);border-radius:50%;margin-right:4px;animation:pulse 1.5s infinite;vertical-align:middle}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:0.3}}
.panel{display:none;animation:fadeIn .25s}
.panel.on{display:block}
@keyframes fadeIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}

.hero{text-align:center;padding:40px 20px}
.hero h1{font-size:36px;color:var(--gold);margin-bottom:12px}
.hero .sub{color:var(--t2);font-size:16px;margin-bottom:8px}
.hero .date-badge{display:inline-block;background:var(--card);border:1px solid var(--bd);border-radius:20px;padding:4px 16px;font-size:13px;color:var(--tm);margin-bottom:20px}
.kpi-row{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;margin:24px 0}
.kpi-card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:16px 20px;min-width:130px;text-align:center}
.kpi-card .num{font-size:26px;font-weight:700;color:var(--gold)}
.kpi-card .lbl{font-size:12px;color:var(--tm);margin-top:4px}

.section-title{font-size:18px;color:var(--cyan);margin:24px 0 12px;padding-bottom:7px;border-bottom:1px solid var(--bd)}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:18px;margin-bottom:14px}
.card h3{font-size:15px;color:var(--gold);margin-bottom:8px}
.card p,.card li{font-size:13px;color:var(--t2);margin-bottom:5px;line-height:1.7}
.card ul{padding-left:18px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}
.grid4{display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:14px}
@media(max-width:768px){.grid2,.grid3,.grid4{grid-template-columns:1fr}}

table{width:100%;border-collapse:collapse;margin:10px 0;font-size:12px}
th{background:var(--card-h);color:var(--gold);padding:9px 7px;text-align:left;font-weight:600;border-bottom:2px solid var(--bd-g)}
td{padding:7px;border-bottom:1px solid var(--bd);color:var(--t2)}
tr:hover td{background:rgba(212,168,83,0.04)}
.pe{color:#f87171;font-weight:600}
.eps{color:#4ade80;font-weight:600}
.gm{color:var(--gold);font-weight:600}

.co-click{color:var(--gold);cursor:pointer;text-decoration:underline dotted;text-underline-offset:3px;transition:color .2s}
.co-click:hover{color:#e0b860}
.hl-w{background:rgba(212,168,83,0.12);padding:2px 6px;border-radius:3px}

.modal-overlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;z-index:200;background:rgba(0,0,0,0.7);backdrop-filter:blur(4px);justify-content:center;align-items:center}
.modal-overlay.show{display:flex}
.modal-box{background:var(--bg2);border:1px solid var(--bd-g);border-radius:16px;padding:26px;max-width:700px;width:90%;max-height:85vh;overflow-y:auto;position:relative}
.modal-box h2{font-size:21px;color:var(--gold);margin-bottom:4px}
.modal-box .subtitle{color:var(--tm);font-size:12px;margin-bottom:14px}
.modal-box .close{position:absolute;top:10px;right:14px;background:none;border:none;color:var(--t2);font-size:24px;cursor:pointer}
.modal-box .close:hover{color:var(--red)}
.modal-box .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:14px}
.modal-box .m{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:10px;text-align:center}
.modal-box .m .v{font-size:18px;font-weight:700}
.modal-box .m .l{font-size:10px;color:var(--tm);margin-top:2px}
.modal-box .section{margin-top:14px}
.modal-box .section h4{font-size:14px;color:var(--cyan);margin-bottom:6px}
.modal-box .section ul{list-style:none;padding:0}
.modal-box .section ul li{font-size:12px;color:var(--t2);padding:3px 0;padding-left:14px;position:relative}
.modal-box .section ul li::before{content:'·';position:absolute;left:0;color:var(--gold)}

.stat-row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:18px}
.stat-card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px;text-align:center}
.stat-card .sv{font-size:24px;font-weight:700;color:var(--gold)}
.stat-card .sl{font-size:11px;color:var(--tm);margin-top:3px}

.ov-card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:12px 16px;margin-bottom:8px;cursor:pointer;transition:all .2s;display:flex;align-items:center;gap:12px}
.ov-card:hover{border-color:var(--gold);transform:translateX(4px)}
.ov-card .ov-icon{font-size:26px;min-width:36px;text-align:center}
.ov-card .ov-body{flex:1}
.ov-card .ov-body strong{color:var(--t);font-size:13px}
.ov-card .ov-body .ov-desc{color:var(--t2);font-size:11px;margin-top:2px}
.ov-card .ov-num{font-size:16px;font-weight:700;color:var(--gold);white-space:nowrap}

.filter-row{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.fc{background:var(--card);border:1px solid var(--bd);color:var(--t2);padding:5px 12px;border-radius:16px;font-size:11px;cursor:pointer;transition:all .2s}
.fc:hover{color:var(--gold);border-color:var(--gold)}
.fc.on{background:rgba(212,168,83,0.15);color:var(--gold);border-color:var(--gold)}
.ni{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:12px 14px;margin-bottom:6px;cursor:pointer;transition:all .2s}
.ni:hover{border-color:var(--cyan)}
.ni.w{border-left:3px solid var(--gold)}
.ni.b{border-left:3px solid var(--red)}
.ni .nt{font-size:13px;color:var(--t);margin-bottom:3px}
.ni .ns{font-size:10px;color:var(--tm)}
.ni .tag{display:inline-block;padding:2px 7px;border-radius:10px;font-size:9px;margin-left:5px}
.ni .tag.watch{background:rgba(212,168,83,0.15);color:var(--gold)}
.ni .tag.breaking{background:rgba(212,75,107,0.15);color:var(--red)}

.sd-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:14px 0}
.sd-card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px}
.sd-card h4{font-size:14px;margin-bottom:8px}
.sd-card.supply h4{color:var(--cyan)}
.sd-card.demand h4{color:var(--gold)}
.sd-card li{font-size:12px;color:var(--t2);margin-bottom:3px;padding-left:2px}

.insight-box{background:rgba(212,168,83,0.06);border:1px solid rgba(212,168,83,0.2);border-radius:10px;padding:12px 16px;margin:12px 0}
.insight-box h5{color:var(--gold);font-size:13px;margin-bottom:4px}
.insight-box p{font-size:12px;color:var(--t2)}

.footer{text-align:center;color:var(--tm);font-size:11px;padding:36px 0 20px;border-top:1px solid var(--bd);margin-top:36px}
'''

# ===== BUILD HTML PANELS =====

# --- Overview ---
ov_cards_data = [
    ("🛢️","石油化工/炼化","炼化一体化+聚酯产业链,产能逼近上限,格局优化","PE 14-39","panel-petrochem"),
    ("⛏️","煤化工/基础化工","煤制烯烃/尿素/己内酰胺,煤价下行成本优势扩大","PE 13-27","panel-coalchem"),
    ("🧪","聚氨酯/化纤","MDI全球定价权+氨纶/涤纶寡头格局,出口强劲","万华PE 16.8","panel-polychem"),
    ("❄️","氟化工/制冷剂","配额供给刚性+R32/R134a价格新高,AI氟化液新需求","PE 19-31","panel-fluorochem"),
    ("🌾","农化/磷钾肥","磷矿供需偏紧+钾肥全球紧缺,资源壁垒深厚","云天化PE 10.4","panel-agrichem"),
    ("🔋","新能源化工材料","电解液/隔膜/6F涨价,锂电产业链回暖进行中","PE 38-183","panel-newenergy"),
    ("💻","电子化学品","光刻胶/CMP/前驱体国产替代加速,历史性战略窗口","PE 52-127","panel-electronic"),
    ("🔬","高性能新材料","PEEK/PTFE/高性能树脂,AI算力+机器人双重催化","PE 52-3033","panel-newmat"),
]

ov_cards_html = ''.join(
    f'<div class="ov-card" onclick="showPanel(\'{pid}\')"><div class="ov-icon">{i}</div><div class="ov-body"><strong>{t}</strong><div class="ov-desc">{d}</div></div><div class="ov-num">{s}</div></div>'
    for i,t,d,s,pid in ov_cards_data
)

OVERVIEW = f'''
<div class="panel" id="panel-overview">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">📋 化工行业全景总览</h2>
<div class="stat-row">
<div class="stat-card"><div class="sv" style="color:var(--red)">38个月</div><div class="sl">化工PPI连续负增长</div></div>
<div class="stat-card"><div class="sv" style="color:var(--green)">+48%</div><div class="sl">2026Q1归母净利同比</div></div>
<div class="stat-card"><div class="sv">-12.3%</div><div class="sl">资本开支10季连降</div></div>
<div class="stat-card"><div class="sv">70/111</div><div class="sl">价格分位<30%品种</div></div>
</div>
{section("🔥 一、产业景气度·供需·估值总结")}
<div class="grid2">
<div class="card"><h3>🔥 景气度历史位置</h3><p>化工PPI已连续<b style="color:var(--red)">38个月负增长</b>,为历史第二长下行周期(仅次于2012-16年54个月)。跟踪111个品种中70个价格分位&lt;30%,行业处于周期绝对底部区域。与历史泡沫不同,本轮驱动来自供给侧真实去产能。</p></div>
<div class="card"><h3>⚖️ 供需格局判断</h3><p>整体处于<b>"持续偏紧→趋于平衡"</b>过渡期。氟化工/钾肥/磷化工<b style="color:var(--green)">极度紧缺</b>,纯碱/尿素/有机硅<b style="color:var(--red)">供过于求</b>。资本开支高峰已过(10季连降),在建工程5季负增长,扩产周期接近尾声。</p></div>
<div class="card"><h3>💰 估值水位</h3><p>行业PE中枢<b>15-25x</b>,万华化学PE16.8处于<b>历史30%分位</b>,云天化PE10.4极低。DCF显示当前EV/EBITDA已低于重置成本。周期品PE偏高(盈利底部)反而可能是买入信号。</p></div>
<div class="card"><h3>🔄 周期位置(三周期嵌套)</h3><p><b>长周期:</b>资本开支见顶回落→产能收缩初期<br><b>中周期:</b>PPI负增长38月→去库存尾声<br><b>短周期:</b>2026Q1利润+48%→盈利拐点确认<br>三周期嵌套指向<b style="color:var(--gold)">2026H2-2027上行通道</b></p></div>
</div>
{section("🏭 二、细分赛道概览")}
{ov_cards_html}
{section("⚠️ 三、核心风险矩阵")}
{risk_trio(
    ["原油价格大幅波动(布伦特50-80区间)","反内卷政策执行不及预期","海外贸易摩擦升级","部分子行业(PVC/纯碱)产能过剩持续"],
    ["海外产能退出趋势不可逆","中国化工全球市占率持续提升","AI+化工研发范式革命","绿色化/低碳化转型加速"],
    ["2030年中国化工产值目标25万亿+","新材料占比从15%提升至30%","AI算力/机器人/商业航天新需求","碳中和倒逼技术路线重构(2030降碳30%)"]
)}
</div>
'''

# --- Panel: Petrochemical ---
PETROCHEM = f'''
<div class="panel" id="panel-petrochem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">🛢️ 石油化工 / 炼化一体化</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>石油化工是化工行业<b>基石板块</b>,产值占全行业约35%。中国炼化行业正经历"分散小炼油"→"大型一体化炼化基地"结构性升级,产能逼近政策上限(<b>10亿吨/年</b>),存量优质炼能稀缺性日益凸显。2026Q1石油化工板块归母净利同比<b style="color:var(--green)">+77.6%</b>。</p>
<p style="margin-top:6px"><strong>核心驱动:</strong> 原油→炼化→PX→PTA→聚酯→纺织服装 + 乙烯→PE/EVA/苯乙烯化工品。海外炼厂永久关停(2022-25累计300+万桶/日),中国正向<b>全球定价者</b>转变。</p>
{insight("中银国际2026策略:全球炼化格局重塑,海外退产不可逆,国内炼能红线锁定存量格局,优质炼能享受稀缺溢价。中信建投:炼化向化工品转型(减油增化),新材料EVA/POE打开成长空间。(来源:中银国际/中信建投 2026中期策略)")}
</div>
{section("🔵 二、市场体量与价格趋势")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>中国炼油总产能</td><td>约9.5亿吨/年</td><td>国家统计局 2025</td></tr>
<tr><td>政策产能上限</td><td>10亿吨/年(碳达峰考核)</td><td>国务院 2024</td></tr>
<tr><td>PX产能/自给率</td><td>4,400万吨 / 85%+</td><td>隆众资讯 2025</td></tr>
<tr><td>PTA产能</td><td>约8,200万吨(开工率70%)</td><td>CCF 2025</td></tr>
<tr><td>涤纶长丝产能</td><td>约5,500万吨(CR5>60%)</td><td>CCF 2025</td></tr>
<tr><td>2026Q1板块利润增速</td><td>同比+77.6%</td><td>Wind 2026Q1</td></tr>
</table></div>
{section("🔵 三、产品价格趋势")}
<div class="card"><table>
<tr><th>产品</th><th>单位</th><th>2025均价</th><th>2026Q1</th><th>同比</th><th>趋势</th></tr>
<tr><td>布伦特原油</td><td>美元/桶</td><td>69</td><td>81</td><td>+17%</td><td>50-70中枢,短期地缘扰动</td></tr>
<tr><td>PX</td><td>元/吨</td><td>7,200</td><td>7,800</td><td>+8%</td><td>供给偏紧,价差修复</td></tr>
<tr><td>PTA</td><td>元/吨</td><td>5,500</td><td>5,200</td><td>-5%</td><td>产能过剩压力持续</td></tr>
<tr><td>涤纶POY</td><td>元/吨</td><td>7,500</td><td>8,100</td><td>+8%</td><td>温和复苏,价差走扩</td></tr>
<tr><td>EVA(光伏级)</td><td>元/吨</td><td>13,000</td><td>15,500</td><td>+19%</td><td>光伏拉动,供给偏紧</td></tr>
</table></div>
{section("🔵 四、技术路线与竞争格局")}
<div class="card"><table>
<tr><th>技术路线</th><th>代表企业</th><th>加工量(万吨/年)</th><th>优势</th><th>劣势</th></tr>
<tr><td>炼化一体化</td><td>荣盛(浙石化)</td><td>4,000</td><td>产品灵活切换,附加值高</td><td>投资大,负债率高</td></tr>
<tr><td>全产业链(炼化+PTA+聚酯)</td><td>恒力石化</td><td>2,000</td><td>全链协同,成本最优</td><td>PTA产能过剩</td></tr>
<tr><td>海外炼化基地</td><td>恒逸(文莱)</td><td>800+1,400(二期)</td><td>避开产能红线,区位优势</td><td>海外运营风险</td></tr>
<tr><td>涤纶长丝寡头</td><td>桐昆/新凤鸣</td><td>—</td><td>规模成本优势突出</td><td>原料受制于PTA</td></tr>
</table>
<p style="font-size:12px;color:var(--t2);margin-top:8px"><b>竞争格局:</b> CR3(荣盛+恒力+恒逸)炼能约6,800万吨,炼能上限锁定存量格局,新进入者门槛极高。涤纶长丝CR5&gt;60%寡头格局,有序扩产。</p></div>
{sd_grid(
    ["产能逼近10亿吨上限,新批项目极少","海外炼厂加速退出(2025年关停100+万桶/日)","PTA产能过剩,开工率70%低位","涤纶长丝寡头有序扩产","反内卷推进老旧装置淘汰"],
    ["纺织服装出口温和复苏(+5-8%)","新能源汽车轻量化拉动聚烯烃/工程塑料","光伏EVA需求高增(+25% 2026)","POE光伏胶膜需求爆发","成品油需求近峰值,化工品转型关键"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("荣盛石化","炼化一体化","浙石化4000万吨全球领先",8.2),
    ("恒力石化","炼化+PTA+聚酯","全产业链成本优势突出",8.5),
    ("恒逸石化","海外炼化","文莱基地区位优势",7.5),
    ("东方盛虹","炼化+新材料","盛虹炼化+EVA/POE布局",6.8),
    ("桐昆股份","涤纶长丝","产能全国第一+浙石化股权",8.0),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["油价地缘冲高(>90美元压制利润)","PTA产能过剩价差收窄","中东局势引发原料供应中断","成品油消费税改革不确定性"],
    ["炼能红线利好存量产能估值重估","减油增化转型(化工占比→60%+)","海外成品油市场结构性短缺持续","2027-2028炼化景气周期上行"],
    ["2028年炼能达峰10亿吨后存量博弈","废塑料化学回收成炼化新赛道","碳关税推动低碳化改造(2030降碳30%)","POE/EVA/COC等高端材料国产化"]
)}
</div>
'''

# --- Panel: Coal Chemical ---
COALCHEM = f'''
<div class="panel" id="panel-coalchem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">⛏️ 煤化工 / 基础化工</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>中国<b>"富煤贫油少气"</b>资源禀赋决定煤化工的战略地位。煤制烯烃(CTO)、煤制乙二醇、煤制尿素、煤制甲醇等路线保障基础化工品供应安全。2026年煤价中枢下行(704→600-650元/吨)+油价回升,<b>煤化工成本优势显著扩大</b>(vs油制烯烃低800-1,200元/吨)。</p>
{insight("中信建投2026中期策略:宝丰能源煤制烯烃成本全国最低,预计2026年净利润160亿元。华鲁恒升尿素内外价差显著扩张(国内1,800 vs 国际CFR320美元),西北低成本产能持续释放。新疆/内蒙古成煤化工新增长极。(来源:中信建投 2026.06.17)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>煤制烯烃产能</td><td>约1,700万吨/年</td><td>隆众资讯 2025</td></tr>
<tr><td>煤制乙二醇产能</td><td>约1,100万吨/年</td><td>CCF 2025</td></tr>
<tr><td>煤制尿素产能(占全国)</td><td>约3,500万吨(>60%)</td><td>氮肥协会 2025</td></tr>
<tr><td>原料煤(5500大卡)</td><td>704元/吨(2025均,同比-19%)</td><td>煤炭资源网 2025</td></tr>
<tr><td>2026Q1板块利润增速</td><td>同比+36.8%</td><td>Wind 2026Q1</td></tr>
</table></div>
{section("🔵 三、产品价格与成本趋势")}
<div class="card"><table>
<tr><th>产品</th><th>煤制成本(元/吨)</th><th>2026Q1均价</th><th>价差</th><th>趋势</th></tr>
<tr><td>尿素</td><td>1,200-1,400</td><td>1,800-2,000</td><td>400-600</td><td>出口价差扩张</td></tr>
<tr><td>聚烯烃(PE/PP)</td><td>5,500-6,500</td><td>7,500-8,500</td><td>1,500-2,000</td><td>成本优势扩大</td></tr>
<tr><td>甲醇</td><td>1,200-1,500</td><td>2,200-2,500</td><td>700-1,000</td><td>震荡偏强</td></tr>
<tr><td>乙二醇</td><td>3,500-4,000</td><td>4,500-5,000</td><td>500-1,000</td><td>过剩但边际改善</td></tr>
<tr><td>己内酰胺</td><td>9,000-10,000</td><td>12,500-13,500</td><td>2,500-3,500</td><td>需求拉动上行</td></tr>
</table></div>
{section("🔵 四、技术路线与竞争格局")}
<div class="card"><table>
<tr><th>路线</th><th>代表企业</th><th>产能</th><th>优势</th></tr>
<tr><td>DMTO(煤制烯烃)</td><td>宝丰能源</td><td>400万吨+在建</td><td>成本全国最低,绿氢耦合</td></tr>
<tr><td>煤制尿素+柔性联产</td><td>华鲁恒升</td><td>450万吨+</td><td>成本最低,产品灵活切换</td></tr>
<tr><td>C2/C3乙烷裂解</td><td>卫星化学</td><td>烯烃250万吨+</td><td>乙烷裂解成本优势突出</td></tr>
<tr><td>煤化工多产品</td><td>鲁西化工</td><td>多元联产</td><td>中化集团平台赋能</td></tr>
<tr><td>煤化工工程</td><td>东华科技</td><td>在手619亿</td><td>订单充裕保障3年收入</td></tr>
</table></div>
{sd_grid(
    ["煤制烯烃新批减少,产能增速放缓(+5%→+2%)","尿素新增产能集中于西北低成本区","碳达峰考核限制高能耗项目审批","山东/河南等传统产能面临淘汰","煤价中枢下行利好成本端"],
    ["农业尿素需求刚性(年增1-2%)","聚烯烃下游汽车/家电/包装温和增长","己内酰胺→尼龙6需求景气(国产替代)","DMC锂电池溶剂需求高增","出口窗口打开(欧美化肥涨价)"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("宝丰能源","煤制烯烃","成本全国最低+绿氢耦合",9.0),
    ("华鲁恒升","煤化工多联产","柔性联产+管理卓越",8.8),
    ("卫星化学","C2/C3烯烃","乙烷裂解成本优势",8.5),
    ("鲁西化工","煤化工多元","中化集团平台赋能",7.0),
    ("东华科技","化工工程","在手订单619亿",8.3),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["煤价反弹压缩成本优势","尿素供给宽松价格承压","碳达峰考核加速小产能淘汰","乙二醇产能过剩持续"],
    ["西北低成本产能替代东部高成本","绿氢+煤化工耦合降碳","产品高端化(DMC/尼龙6/POE)","出口竞争力持续增强"],
    ["2030年煤化工碳排放需达峰","CCUS商业化决定远期空间","新疆/内蒙古成新增长极","煤化工向新材料平台转型"]
)}
</div>
'''

# --- Panel: Polyurethane & Chemical Fiber ---
POLYCHEM = f'''
<div class="panel" id="panel-polychem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">🧪 聚氨酯 / 化纤</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>聚氨酯(MDI/TDI)是化工行业<b>技术壁垒最高、竞争格局最优</b>的细分赛道。万华化学全球MDI产能320万吨(全球第一,占比28%),掌握全球定价权。中国化纤产能占全球60%+。2026年MDI出口同比<b style="color:var(--green)">+43.7%</b>,海外产能退出加速中国龙头全球化。</p>
{insight("万华化学MDI全球市占率持续提升,欧洲TDI产能加速退出(巴斯夫关停),全球聚氨酯供给格局进一步向中国集中。氨纶行业经历3年低迷,华峰化学规模优势构筑护城河,2026年有望迎来盈利修复。(来源:中信建投/中银国际 2026.06)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>全球MDI产能</td><td>约1,100万吨/年(CR5>85%)</td><td>万华化学 2025</td></tr>
<tr><td>万华MDI产能/市占率</td><td>320万吨 / ~28%</td><td>万华化学 2025</td></tr>
<tr><td>MDI出口增速</td><td>同比+43.7%</td><td>海关总署 2026Q1</td></tr>
<tr><td>中国氨纶产能</td><td>约120万吨</td><td>CCF 2025</td></tr>
<tr><td>聚合MDI价格</td><td>约17,200元/吨(+11% YoY)</td><td>天天化工 2026.06</td></tr>
</table></div>
{section("🔵 三、产品价格趋势")}
<div class="card"><table>
<tr><th>产品</th><th>2025均价</th><th>2026Q1</th><th>同比</th><th>趋势</th></tr>
<tr><td>聚合MDI</td><td>15,500</td><td>17,200</td><td>+11%</td><td>出口拉动+供给收缩</td></tr>
<tr><td>纯MDI</td><td>18,000</td><td>20,500</td><td>+14%</td><td>氨纶/TPU需求回暖</td></tr>
<tr><td>氨纶40D</td><td>27,000</td><td>29,000</td><td>+7%</td><td>底部企稳回升</td></tr>
<tr><td>己二酸</td><td>8,500</td><td>9,800</td><td>+15%</td><td>需求回暖+供给有序</td></tr>
</table></div>
{section("🔵 四、技术路线与竞争格局")}
<div class="card"><table>
<tr><th>领域</th><th>技术路线</th><th>代表</th><th>全球格局</th></tr>
<tr><td>MDI</td><td>光气化法(苯胺→MDI)</td><td>万华化学</td><td>全球CR5>85%,寡头垄断</td></tr>
<tr><td>TDI</td><td>光气化法(TDA→TDI)</td><td>万华/沧州大化</td><td>CR3>65%,欧洲退出加速</td></tr>
<tr><td>氨纶</td><td>干法纺丝</td><td>华峰化学</td><td>CR5>55%,华峰第一</td></tr>
<tr><td>涤纶长丝</td><td>熔体直纺</td><td>桐昆/新凤鸣</td><td>CR5>60%寡头格局</td></tr>
</table></div>
{sd_grid(
    ["MDI全球2027年前无大型新增产能","TDI欧洲产能加速退出","氨纶成本曲线分化(华峰最低)","万华福建/宁夏技改扩能(增量可控)"],
    ["MDI出口+43.7%(海外供给缺口)","建筑保温(聚氨酯硬泡)需求稳健","氨纶运动服饰+医疗需求增长","TPU/水性聚氨酯新材料需求高增"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("万华化学","MDI全球龙头","全球产能第一+成本优势",9.5),
    ("华峰化学","氨纶+己二酸","氨纶产能全国第一",7.8),
    ("桐昆股份","涤纶长丝","产能全国第一+浙石化股权",8.0),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["MDI价格季节性波动","氨纶产能过剩压制价格","纺织出口受贸易摩擦影响","原材料纯苯/煤炭价格上涨"],
    ["万华MDI全球市占率→30%+","氨纶行业整合加速","TPU/水性聚氨酯成增长极","海外MDI产能持续退出"],
    ["2028年万华MDI产能400万吨(35%+)","生物基聚氨酯/可降解材料","风电/汽车轻量化放量","化学法回收2030年商业化"]
)}
</div>
'''

# --- Panel: Fluorochemicals ---
FLUOROCHEM = f'''
<div class="panel" id="panel-fluorochem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">❄️ 氟化工 / 制冷剂</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>氟化工是化工行业中<b>供给刚性最强、景气度最高</b>的赛道。基加利修正案配额管理严格限制三代制冷剂(HFCs)供给,2024年配额基线确定后<b>未来5-7年仅减不增</b>。R32/R134a价格创近十年同期新高(同比+30%+),英国推迟F-Gas削减节奏进一步加剧海外紧缺。AI液冷带动氟化液新需求。</p>
{insight("三代制冷剂配额集中在巨化/三美/永和等少数企业,CR3>60%。2026年配额使用进入第二年,供给刚性逻辑持续验证。R32价格从2024年的14,000涨至2026Q1的28,000元/吨(+100%),R134a从22,000涨至33,000元/吨。英国推迟F-Gas削减节奏,海外供给缺口扩大。(来源:中银国际/中信建投 2026.06)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>三代制冷剂总配额</td><td>约67万吨(2024基线)</td><td>生态环境部 2024</td></tr>
<tr><td>R32配额/价格</td><td>约24万吨 / 28,000元/吨</td><td>百川盈孚 2026.06</td></tr>
<tr><td>R134a配额/价格</td><td>约13万吨 / 33,000元/吨</td><td>百川盈孚 2026.06</td></tr>
<tr><td>R125配额</td><td>约15万吨</td><td>生态环境部 2024</td></tr>
<tr><td>AI氟化液市场空间</td><td>2026年约20亿→2030年200亿+</td><td>中银国际 2026</td></tr>
</table></div>
{section("🔵 三、产品价格趋势")}
<div class="card"><table>
<tr><th>产品</th><th>2024均价</th><th>2025均价</th><th>2026Q1</th><th>累计涨幅</th></tr>
<tr><td>R32</td><td>14,000</td><td>22,000</td><td>28,000</td><td>+100%</td></tr>
<tr><td>R134a</td><td>22,000</td><td>28,000</td><td>33,000</td><td>+50%</td></tr>
<tr><td>R125</td><td>18,000</td><td>25,000</td><td>30,000</td><td>+67%</td></tr>
<tr><td>萤石精粉</td><td>2,800</td><td>3,200</td><td>3,500</td><td>+25%</td></tr>
</table></div>
{section("🔵 四、竞争格局")}
<div class="card"><table>
<tr><th>企业</th><th>配额占比</th><th>核心品种</th><th>优势</th></tr>
<tr><td>巨化股份</td><td>~25%</td><td>R32/R134a/R125</td><td>全品类覆盖,配额最大</td></tr>
<tr><td>三美股份</td><td>~12%</td><td>R134a/R32</td><td>R134a龙头,毛利率行业领先</td></tr>
<tr><td>永和股份</td><td>~8%</td><td>R32/R152a</td><td>萤石-制冷剂-聚合物全产业链</td></tr>
</table>
<p style="font-size:12px;color:var(--t2);margin-top:6px"><b>CR3≈45%</b>,但细分品种集中度更高(R134a CR3>60%)。配额交易市场形成,配额价值持续升值。</p></div>
{sd_grid(
    ["配额逐年削减(2024基线→2029-10%→2034-30%)","海外产能受限(欧洲F-Gas,英国推迟但整体收紧)","新进入者不可能(无配额无法生产)","萤石资源管控趋严","配额向龙头集中趋势明确"],
    ["空调/汽车空调制冷需求刚性增长","AI液冷氟化液需求从0→200亿+","海外售后市场(OEM→维修)需求增长","发展中国家(印度/东南亚)制冷需求爆发","四代制冷剂昂贵,三代过渡期延长"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("巨化股份","制冷剂配额龙头","配额全国第一+AI氟化液",9.0),
    ("三美股份","R134a龙头","毛利率行业领先",8.8),
    ("永和股份","氟化工全链","萤石-制冷剂一体化",7.8),
    ("昊华科技","高端氟材料","PTFE+军工+AI催化",7.5),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["配额政策超预期调整","制冷剂价格季节性回落","空调排产低于预期","四代制冷剂技术突破加速替代"],
    ["配额削减路径明确,价格中枢持续上移","AI液冷打开氟化液第二赛道(200亿+)","配额交易市场活跃度提升","海外供给缺口扩大利好出口"],
    ["2029年配额削减10%→新一轮涨价","AI液冷氟化液2030年200亿+","含氟聚合物(PTFE/PVDF)高端化","氟化工从制冷剂向电子氟化液/医药中间体升级"]
)}
</div>
'''

# --- Panel: Agrochemicals ---
AGRICHEM = f'''
<div class="panel" id="panel-agrichem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">🌾 农化 / 化肥 / 农药</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>农化是化工行业中<b>资源属性最强、供需格局最优</b>的板块之一。磷矿战略性管控趋严(2025-2027供需持续偏紧),钾肥全球2026-2028年维持偏紧格局。磷化工新能源转型(磷酸铁锂)打开第二增长曲线,农药库存周期见底迎来顺周期弹性。</p>
{insight("云天化PE10.4为化工板块最低估值之一,磷矿资源壁垒深厚。亚钾国际老挝产能持续扩张(成本低于加拿大/俄罗斯)。扬农化工葫芦岛基地投产放量+自主己二胺技术突破。中信建投:关注化肥企业中期配置价值,硫磺涨价压制短期价差。(来源:中信建投/中银国际 2026中期策略)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>全球钾肥需求</td><td>约7,200万吨/年(2026-28年增2-3%)</td><td>Nutrien/Mosaic 2026</td></tr>
<tr><td>中国磷矿石产能</td><td>约1.1亿吨/年(增量有限)</td><td>隆众资讯 2025</td></tr>
<tr><td>磷酸铁锂需求拉动</td><td>磷矿石增量需求~500万吨/年</td><td>高工锂电 2025</td></tr>
<tr><td>全球农药市场</td><td>约800亿美元(2025)</td><td>AgbioInvestor 2025</td></tr>
<tr><td>中国尿素产能</td><td>约5,800万吨/年(西北低成本扩产中)</td><td>氮肥协会 2025</td></tr>
</table></div>
{section("🔵 三、产品价格趋势")}
<div class="card"><table>
<tr><th>产品</th><th>2025均价</th><th>2026Q1</th><th>同比</th><th>趋势判断</th></tr>
<tr><td>磷矿石(30%P₂O₅)</td><td>850</td><td>1,050</td><td>+24%</td><td>供需偏紧,维持高位</td></tr>
<tr><td>磷酸一铵(55%)</td><td>3,200</td><td>3,600</td><td>+13%</td><td>成本推动+需求拉动</td></tr>
<tr><td>氯化钾(港口)</td><td>2,600</td><td>3,200</td><td>+23%</td><td>全球紧缺,价格坚挺</td></tr>
<tr><td>尿素</td><td>2,100</td><td>1,800-2,000</td><td>-10%</td><td>供给宽松,但出口窗口开</td></tr>
<tr><td>草甘膦</td><td>28,000</td><td>25,000</td><td>-11%</td><td>底部震荡,等待反转</td></tr>
</table></div>
{section("🔵 四、竞争格局")}
<div class="card"><table>
<tr><th>细分</th><th>代表企业</th><th>核心壁垒</th><th>格局</th></tr>
<tr><td>磷化工</td><td>云天化/兴发集团</td><td>磷矿资源+矿化一体化</td><td>CR5>40%,资源集中</td></tr>
<tr><td>钾肥</td><td>亚钾国际/盐湖股份</td><td>资源禀赋+低成本</td><td>全球CR5>70%寡头</td></tr>
<tr><td>农药</td><td>扬农化工/润丰股份</td><td>原药+制剂+渠道</td><td>细分品种集中</td></tr>
</table></div>
{sd_grid(
    ["磷矿新增产能释放有限,2025-27持续偏紧","钾肥全球无大型新增产能(2026-28)","草甘膦底部震荡,中小产能持续退出","尿素西北低成本扩产→淘汰东部高成本"],
    ["磷肥出口溢价+海外需求稳健","磷酸铁锂拉动磷矿石增量需求500万吨/年","钾肥全球需求年增2-3%(粮食安全驱动)","农药库存周期见底,2026H2有望反转"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("云天化","磷化工一体化","磷矿资源+矿化一体",9.2),
    ("兴发集团","磷化工+有机硅","磷矿+草甘膦+有机硅",7.2),
    ("亚钾国际","钾肥","老挝钾矿+低成本",8.5),
    ("扬农化工","农药","菊酯龙头+葫芦岛基地",8.3),
    ("新 和 成","维生素","VA/VE全球前三",8.8),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["磷矿政策放松风险","钾肥价格受国际政治影响","草甘膦价格持续低迷","尿素供应宽松价格承压"],
    ["磷化工新能源转型(磷酸铁/磷酸铁锂)","钾肥3年供需偏紧格局确认","农药库存周期见底+顺周期弹性","磷矿资源价值重估(从化肥→新能源)"],
    ["磷酸铁锂带动磷矿石长期需求增量","全球粮食安全→化肥需求刚性增长","生物农药/RNAi农药技术突破","2030年磷矿资源自给率目标90%+"]
)}
</div>
'''

# --- Panel: New Energy Chemical Materials ---
NEWENERGY = f'''
<div class="panel" id="panel-newenergy">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">🔋 新能源化工材料</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>新能源化工材料(电解液/隔膜/六氟磷酸锂/溶剂)是锂电池产业链核心上游。2026年经历<b>两年产能过剩出清后,行业迎来触底反弹</b>:六氟磷酸锂价格从5万/吨飙升至18万/吨(+260%),电解液长协锁量锁价模式兴起,固态电池爆发带动新型锂盐(LiFSI)和固态电解质需求。</p>
{insight("2025年前三季度储能锂电池出货430GWh(同比近+100%),六氟磷酸锂价格暴力反弹。天赐材料签订多笔超级长协,新宙邦氟化液获英伟达认证打开AI液冷第二赛道。恩捷股份隔膜龙头地位稳固但固态电池中长期风险需关注。(来源:高工锂电/中信建投 2026)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>全球电解液需求</td><td>约180万吨(2026E,+25%)</td><td>GGII 2026</td></tr>
<tr><td>六氟磷酸锂价格</td><td>5→18万元/吨(+260%从底部)</td><td>百川盈孚 2026.06</td></tr>
<tr><td>全球隔膜需求</td><td>约320亿㎡(2026E,+20%)</td><td>GGII 2026</td></tr>
<tr><td>储能锂电池出货</td><td>430GWh(2025前三季,+100%)</td><td>高工锂电 2025</td></tr>
<tr><td>固态电池项目(2026)</td><td>超16个项目开工/投产</td><td>高工锂电 2026</td></tr>
</table></div>
{section("🔵 三、产品价格趋势")}
<div class="card"><table>
<tr><th>产品</th><th>底部价格</th><th>当前价格</th><th>涨幅</th><th>趋势</th></tr>
<tr><td>六氟磷酸锂</td><td>5万元/吨</td><td>18万元/吨</td><td>+260%</td><td>供需偏紧,继续上行</td></tr>
<tr><td>电解液(三元)</td><td>2.5万元/吨</td><td>3.8万元/吨</td><td>+52%</td><td>6F传导+长协锁价</td></tr>
<tr><td>湿法隔膜(9μm)</td><td>0.8元/㎡</td><td>0.65元/㎡</td><td>-19%</td><td>降价压力仍在</td></tr>
<tr><td>LiFSI</td><td>15万元/吨</td><td>22万元/吨</td><td>+47%</td><td>添加比例提升趋势</td></tr>
<tr><td>碳酸锂</td><td>7万元/吨</td><td>约9万元/吨</td><td>+29%</td><td>底部企稳缓慢回升</td></tr>
</table></div>
{section("🔵 四、竞争格局")}
<div class="card"><table>
<tr><th>细分</th><th>龙头</th><th>全球市占率</th><th>核心壁垒</th></tr>
<tr><td>电解液</td><td>天赐材料</td><td>~30%全球第一</td><td>6F一体化+长协锁量</td></tr>
<tr><td>湿法隔膜</td><td>恩捷股份</td><td>~25%全球第一</td><td>设备+工艺+客户认证</td></tr>
<tr><td>六氟磷酸锂</td><td>多氟多/天赐</td><td>合计>40%</td><td>氟化工技术+规模</td></tr>
<tr><td>氟化液</td><td>新宙邦</td><td>国内领先</td><td>英伟达认证+半导体客户</td></tr>
</table></div>
{sd_grid(
    ["电解液产能过剩但头部集中(CR3>60%)","六氟磷酸锂供给偏紧,新增产能需12-18月","隔膜设备瓶颈缓解,但价格下行压力大","LiFSI产能扩张快于需求,面临过剩风险"],
    ["动力电池+储能双轮驱动","固态电池/半固态加速渗透→新型锂盐需求","AI液冷氟化液需求从0→200亿","碳酸锂价格触底激发补库需求"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("天赐材料","电解液全球第一","6F一体化+长协",8.0),
    ("恩捷股份","湿法隔膜全球第一","设备+工艺+客户",7.5),
    ("新宙邦","电解液+氟化液","英伟达认证+超级长协",8.2),
    ("多氟多","六氟磷酸锂","产能全球第一+电子级HF",7.0),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["6F涨价过快吸引新增产能→2027年可能过剩","隔膜价格持续下行压缩利润","固态电池技术路线颠覆风险","碳酸锂价格二次探底"],
    ["6F供需偏紧格局维持到2027H1","电解液长协模式稳定利润率","LiFSI添加比例从3%→10%+","半固态电池2027年大规模量产"],
    ["固态电池2030年渗透率15-20%→固态电解质新赛道","钠电池电解液打开第二战场","AI液冷氟化液2030年200亿+市场","电解液回收技术2030年商业化"]
)}
</div>
'''

# --- Panel: Electronic Chemicals ---
ELECTRONIC = f'''
<div class="panel" id="panel-electronic">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">💻 电子化学品 / 半导体材料</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>电子化学品是<b>半导体产业链的"血液"</b>,处于国产替代历史性战略窗口。美国对华半导体出口管制持续升级,倒逼国内晶圆厂加速材料国产化。光刻胶(CrF/ArF/EUV)、CMP抛光液/垫、前驱体、MLCC粉体等核心材料市场规模超千亿,当前国产化率仅10-30%。彤程新材KrF光刻胶市占40%+(国内唯一全链条量产),ArF营收同比+800%+。</p>
{insight("2026下半年化工新材料投资策略:AI景气扩散,半导体材料成长缤纷绽放。彤程新材KrF光刻胶全链条自主量产,ArF光刻胶2025年营收+800%+,2026年持续放量。鼎龙股份CMP抛光垫国内第一,平台型半导体材料公司。雅克科技前驱体长鑫链核心供应商。(来源:中信建投/中银国际 2026)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>全球半导体材料市场</td><td>约700亿美元(2025)</td><td>SEMI 2025</td></tr>
<tr><td>中国半导体材料国产化率</td><td>约15-25%(不同品类差异大)</td><td>中国半导体行业协会 2025</td></tr>
<tr><td>光刻胶国产化率(KrF)</td><td>约15%(彤程占国内40%+)</td><td>彤程新材 2025年报</td></tr>
<tr><td>CMP抛光材料市场</td><td>约50亿美元(全球)</td><td>SEMI 2025</td></tr>
<tr><td>MLCC粉体市场</td><td>约80亿元(中国)</td><td>国瓷材料 2025年报</td></tr>
</table></div>
{section("🔵 三、核心材料及国产替代状态")}
<div class="card"><table>
<tr><th>材料</th><th>全球市场(亿美元)</th><th>国产化率</th><th>代表企业</th><th>替代阶段</th></tr>
<tr><td>KrF光刻胶</td><td>~20</td><td>~15%</td><td>彤程新材</td><td>放量期(市占40%+)</td></tr>
<tr><td>ArF光刻胶</td><td>~30</td><td>&lt;5%</td><td>彤程/南大光电</td><td>导入期(+800%增速)</td></tr>
<tr><td>CMP抛光垫</td><td>~10</td><td>~20%</td><td>鼎龙股份</td><td>放量期(国内第一)</td></tr>
<tr><td>前驱体(High-K/Metal)</td><td>~15</td><td>~15%</td><td>雅克科技</td><td>成长期(长鑫链)</td></tr>
<tr><td>MLCC陶瓷粉</td><td>~15</td><td>~30%</td><td>国瓷材料</td><td>全球领先水平</td></tr>
<tr><td>电子级氢氟酸</td><td>~8</td><td>~25%</td><td>多氟多/巨化</td><td>放量期</td></tr>
</table></div>
{section("🔵 四、竞争格局")}
<div class="card"><p style="margin-bottom:8px">电子化学品全球市场由日本(JSR/TOK/信越/住友)、美国(Dow/DuPont/CMC)、韩国(SK/三星SDI)主导,中国企业处于追赶期。核心壁垒:配方专利+客户认证周期(2-5年)+纯度要求(ppt级)。</p>
<p style="font-size:12px;color:var(--t2)"><b>关键判断:</b> 2025-2027年是国产替代窗口期,美国出口管制升级+国内晶圆厂扩产(中芯/长鑫/长存)双重驱动。彤程新材KrF→ArF升级路径清晰,鼎龙CMP→平台化拓展,雅克前驱体深度绑定长鑫。</p></div>
{sd_grid(
    ["日本厂商主导(光刻胶80%+份额)","配方专利壁垒高(20年+保护)","客户认证周期长(2-5年)","微米→纳米→埃米要求持续升级"],
    ["国内晶圆厂扩产加速(中芯/长鑫/长存)","美国出口管制倒逼材料国产化","AI芯片拉动先进制程材料需求","半导体材料从'能用'到'好用'跨越"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("彤程新材","光刻胶","KrF全链条量产,ArF+800%",8.8),
    ("鼎龙股份","CMP抛光垫","国内第一,平台型材料公司",8.0),
    ("雅克科技","前驱体","长鑫链核心供应商",8.3),
    ("国瓷材料","MLCC粉体","全球领先,多板块催化",7.8),
    ("昊华科技","PTFE/氟材料","AI算力+军工双催化",7.5),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["客户认证进度不及预期","日本厂商降价打压国产","下游晶圆厂资本开支波动","高端产品(ArF/EUV)技术突破难度大"],
    ["KrF→ArF→EUV升级路径加速","国产化率从15%→30%+(3年)","AI芯片拉动先进制程材料增量","半导体材料平台化巨头出现"],
    ["2030年国产化率目标50%+","中国半导体材料市场300亿美元+","EUV光刻胶+先进前驱体突破","AI+半导体材料双轮驱动万亿市场"]
)}
</div>
'''

# --- Panel: High-Performance New Materials ---
NEWMAT = f'''
<div class="panel" id="panel-newmat">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:18px">🔬 高性能新材料</h2>
{section("🔵 一、产业定位与重要性")}
<div class="card">
<p>高性能新材料(PEEK/PTFE/PPO/LCP/有机硅)是<b>新质生产力的材料底座</b>,受益于AI算力、人形机器人、商业航天等新兴产业爆发。PEEK作为人形机器人轻量化核心材料,单台机器人PEEK用量约3-5kg,百万台机器人对应300-500亿市场。有机硅经历三年全行业亏损后,海外退产+反内卷政策有望推动2027年供需拐点。</p>
{insight("2026下半年化工新材料投资策略:AI景气扩散,新材料成长缤纷绽放。人形机器人产业化提速→PEEK需求爆发;AI算力→高频高速树脂(PTFE/PPO/LCP);商业航天→碳纤维复材。有机硅海外退产能趋势不可逆,2027年或出现供给缺口。(来源:中信建投/中银国际 2026中期策略)")}
</div>
{section("🔵 二、市场体量")}
<div class="card"><table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>全球PEEK市场</td><td>约8亿美元(2025)→50亿美元(2030E)</td><td>Grand View Research 2025</td></tr>
<tr><td>中国有机硅产能</td><td>约350万吨(DMC当量,全球60%+)</td><td>隆众资讯 2025</td></tr>
<tr><td>PTFE市场</td><td>约30亿美元(2025)</td><td>Market Research 2025</td></tr>
<tr><td>LCP市场</td><td>约15亿美元(2025)</td><td>Global Market Insights 2025</td></tr>
<tr><td>人形机器人PEEK需求(2030E)</td><td>300-500亿元(100万台×3-5kg)</td><td>中银国际 2026</td></tr>
</table></div>
{section("🔵 三、材料对比与应用")}
<div class="card"><table>
<tr><th>材料</th><th>核心应用</th><th>价格(万元/吨)</th><th>国产化率</th><th>代表企业</th></tr>
<tr><td>PEEK</td><td>人形机器人/航空航天/医疗</td><td>40-80</td><td>~30%</td><td>中研股份</td></tr>
<tr><td>PTFE</td><td>5G高频覆铜板/半导体</td><td>5-8</td><td>~50%</td><td>昊华科技/沃特</td></tr>
<tr><td>PPO</td><td>AI服务器覆铜板</td><td>3-5</td><td>~20%</td><td>沃特股份/圣泉</td></tr>
<tr><td>LCP</td><td>5G天线/连接器</td><td>20-40</td><td>~15%</td><td>沃特/金发</td></tr>
<tr><td>有机硅(DMC)</td><td>建筑/电子/新能源</td><td>1.3-1.5</td><td>>80%</td><td>合盛硅业</td></tr>
</table></div>
{section("🔵 四、竞争格局")}
<div class="card"><table>
<tr><th>领域</th><th>全球格局</th><th>国内格局</th><th>趋势</th></tr>
<tr><td>PEEK</td><td>Victrex(英)垄断>60%</td><td>中研(1000t)/鹏孚隆</td><td>国产替代加速</td></tr>
<tr><td>有机硅</td><td>中国占全球60%+</td><td>合盛/兴发/三友</td><td>反内卷出清</td></tr>
<tr><td>PTFE</td><td>Chemours/Daikin主导</td><td>昊华/东岳</td><td>高端化替代</td></tr>
<tr><td>LCP/PPO</td><td>塞拉尼斯/宝理/SABIC</td><td>沃特/金发/圣泉</td><td>AI需求拉动</td></tr>
</table></div>
{sd_grid(
    ["有机硅全行业亏损,中小产能加速退出","海外PEEK产能扩张谨慎(Victrex为主)","PTFE高端牌号供给不足(进口依赖)","LCP/PPO日本主导,国产产能稀缺"],
    ["人形机器人→PEEK需求从0→500亿","AI服务器→高频高速树脂需求爆发","5G/6G→LCP天线材料需求增长","商业航天→碳纤维/PEEK复材需求"]
)}
{section("🔵 五、核心公司分析")}
<div class="card">
{company_table([
    ("中研股份","PEEK","国内产能第一(1000t)",6.5),
    ("沃特股份","特种工程塑料","PTFE/PPO/LCP平台",7.0),
    ("合盛硅业","有机硅","产能全球领先(亏损)",6.0),
    ("昊华科技","PTFE高端氟材料","军工+AI算力催化",7.5),
])}
</div>
{section("🔵 六、风险与展望")}
{risk_trio(
    ["PEEK需求仍在早期,放量节奏不确定","有机硅亏损持续时间超预期","高端材料客户认证周期长","中小新材料企业估值泡沫"],
    ["人形机器人2027-28年量产→PEEK需求爆发","AI算力拉动高频高速树脂持续增长","有机硅2027年或现供给缺口","国产新材料从'跟跑'到'并跑'"],
    ["PEEK 2030年全球市场规模50亿美元+","人形机器人100万台→PEEK 500亿市场","碳纤维/PEEK复材在商业航天大规模应用","特种工程塑料全面国产化"]
)}
</div>
'''

# --- Panel: 24h News ---
NEWS24H = '''
<div class="panel" id="panel-news24h">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:10px"><span class="dot"></span>📡 24h 快讯看板</h2>
<p style="color:var(--tm);font-size:13px;margin-bottom:16px">化工行业最新消息 | 更新时间: 2026-06-17</p>
<div class="filter-row">
<button class="fc on" onclick="filterNews('all',this)">全部消息</button>
<button class="fc" onclick="filterNews('watched',this)">⭐ 关注标的</button>
<button class="fc" onclick="filterNews('breaking',this)">🔴 重大消息</button>
<button class="fc" onclick="filterNews('policy',this)">📋 政策</button>
<button class="fc" onclick="filterNews('market',this)">📊 市场公司</button>
<button class="fc" onclick="filterNews('tech',this)">🔬 技术</button>
</div>

<div class="ni w" data-nt="market watched" data-url="https://wap.stockstar.com/detail/JC2026061700037624">
<div class="nt"><span class="tag watch">关注标的</span> 化工行业2026年中期策略:全球供需重塑,<span class="hl-n">中国引领上行</span></div>
<div class="ns">2026-06-17 · 证券之星 · 资本开支10季连降+海外产能退出,化工景气拐点确认</div>
</div>

<div class="ni" data-nt="market" data-url="https://finance.eastmoney.com/a/202606173774521430.html">
<div class="nt">化工ETF鹏华(159870)收涨0.23%,机构称化工景气拐点逐渐明朗</div>
<div class="ns">2026-06-17 · 东方财富 · 多家机构维持行业"强于大市"评级</div>
</div>

<div class="ni w b" data-nt="watched breaking" data-url="https://www.miit.gov.cn/jgsj/ycls/shhg/art/2025/art_7f127e56077a40f48f105217ad47f21c.html">
<div class="nt"><span class="tag watch">关注标的</span><span class="tag breaking">重大</span> 工信部:<span class="hl-n">《石化化工行业稳增长工作方案(2025-2026年)》</span>发布,增加值年均增5%以上</div>
<div class="ns">2025-09-26 · 工信部 · 七部门联合印发,精细化延伸+数字赋能+绿色转型</div>
</div>

<div class="ni w" data-nt="watched market" data-url="https://dxpress.gelonghui.com/live/2504597">
<div class="nt"><span class="tag watch">关注标的</span> 财信证券维持<span class="hl-n">宝丰能源</span>"买入"评级,煤制烯烃绝对龙头竞争壁垒稳固</div>
<div class="ns">2026-06-17 · 格隆汇 · 预计2026年净利润160亿元</div>
</div>

<div class="ni w" data-nt="watched tech" data-url="http://www.ccin.com.cn:8080/detail/4b00d8b06c43a9cc0209ccc3a3056c84/news">
<div class="nt"><span class="tag watch">关注标的</span> 实现高端尼龙关键原料自主可控 — <span class="hl-n">扬农化工</span>+厦门大学建成全球首套万吨级己二胺装置</div>
<div class="ns">2026-06 · 中国化工报 · 纯度达99.998%,绕过己二腈技术封锁</div>
</div>

<div class="ni" data-nt="policy" data-url="https://www.cnfin.com/gs-lb/detail/20250926/4310486_1.html">
<div class="nt">新华财经:七部门印发《石化化工行业稳增长工作方案(2025-2026年)》</div>
<div class="ns">2025-09-26 · 新华财经 · 提出精细化延伸+数字赋能+绿色转型三大方向</div>
</div>

<div class="ni" data-nt="tech" data-url="http://www.casip.ac.cn/xwzx/view.thtml?id=37753">
<div class="nt">长春应化所支撑全球首套5万吨级二氧化碳基聚碳酸亚丙酯(PPC)产业化装置投产</div>
<div class="ns">2026-05 · 中科院 · CO₂基可降解塑料,破解白色污染</div>
</div>

<div class="ni" data-nt="tech" data-url="https://www.stdaily.com/web/gdxw/2026-03/23/content_491216.html">
<div class="nt">我国实现碳捕集混合基质膜工业化"突围" — 天津大学攻克MOF基碳捕集膜"卡脖子"难题</div>
<div class="ns">2026-03-23 · 科技日报 · 实现幅宽1米的工业化卷对卷生产</div>
</div>

<div class="ni w" data-nt="watched market" data-url="https://www.jiemian.com/article/14603887.html">
<div class="nt"><span class="tag watch">关注标的</span> <span class="hl-n">昊华科技</span>6月17日涨停(+10%),PTFE高端氟材料+AI算力概念催化</div>
<div class="ns">2026-06-17 · 界面新闻 · 高端氟材料+数据中心液冷双逻辑</div>
</div>

<div class="ni w" data-nt="watched market" data-url="https://www.9fzt.com/common/728ee2ee564e6f97e48f9a3b7916ff96.html">
<div class="nt"><span class="tag watch">关注标的</span> 中信建投:硫磺价格上涨压制价差,关注<span class="hl-n">化肥企业</span>中期配置价值</div>
<div class="ns">2026-06-17 · 中信建投 · 磷化工/钾肥供需偏紧,资源属性凸显</div>
</div>

<div class="ni" data-nt="market" data-url="https://data.eastmoney.com/report/zw_industry.jshtml?infocode=AP202601271818453880">
<div class="nt">2026年化工行业:绿色转型步履不停,供需改善机遇渐显</div>
<div class="ns">2026-01-27 · 东方财富 · 2026Q1基础化工归母净利润同比+13.4%~+15.3%</div>
</div>

<div class="ni" data-nt="tech" data-url="https://www.stdaily.com/web/gjxw/2026-05/07/content_512864.html">
<div class="nt">"环三铝烷"展现非凡稳定性 — 铝基催化剂可替代铂/钯,价格仅两万分之一</div>
<div class="ns">2026-05-07 · 科技日报 · 伦敦国王学院,有望重塑催化化学成本结构</div>
</div>

<div class="ni" data-nt="market" data-url="https://wap.stockstar.com/detail/IG2026010900019004">
<div class="nt">化工行业的供需格局,变了 — 证券之星深度分析</div>
<div class="ns">2026-01-09 · 证券之星 · 资本开支高峰已过,在建工程5季负增长</div>
</div>

<div class="ni" data-nt="policy" data-url="https://www.miit.gov.cn/">
<div class="nt">十五五碳达峰考核办法正式落地,高能耗产品限制措施陆续推出,化工反内卷加速</div>
<div class="ns">2026-Q2 · 工信部 · 深入整治"内卷式"竞争,落后产能淘汰提速</div>
</div>

<div class="ni" data-nt="market" data-url="https://data.eastmoney.com/report/zw_industry.jshtml?infocode=AP202601281818491006">
<div class="nt">中银国际:化工行业2026年度策略 — 行业周期拐点已近,新材料蓄势腾飞</div>
<div class="ns">2026-01-28 · 中银国际 · 海外退产+反内卷,估值与盈利双底已现</div>
</div>

<div class="ni w" data-nt="watched market" data-url="https://www.9fzt.com/detail/sh_600028_10_822133042897.html">
<div class="nt"><span class="tag watch">关注标的</span> 大宗化学品正处于双周期拐点 — <span class="hl-n">万华化学/华鲁恒升</span>等受益</div>
<div class="ns">2026-06 · 券商研报 · 产能周期+库存周期双拐点确认</div>
</div>

</div>
'''

# ===== MODAL & FOOTER =====
MODAL_FOOTER = '''
</div><!-- main-view -->

<!-- Modal -->
<div class="modal-overlay" id="modal">
<div class="modal-box">
<span class="close" onclick="closeModal()">&times;</span>
<h2 id="modal-name"></h2>
<div class="subtitle" id="modal-code"></div>
<div class="metrics" id="modal-metrics"></div>
<div class="section" id="modal-ai"></div>
<div class="section"><h4>✅ 竞争优势</h4><ul id="modal-strengths"></ul></div>
<div class="section"><h4>⚠️ 风险劣势</h4><ul id="modal-weaknesses"></ul></div>
<div class="section"><h4>⚡ 核心催化剂</h4><ul id="modal-catalysts"></ul></div>
</div>
</div>

<div class="footer">
<p>⚗ 化工化学行业全景洞察 | 报告日期: 2026-06-17 | 数据截至当日收盘</p>
<p style="margin-top:6px">数据来源: 腾讯财经(qt.gtimg.cn)、东方财富、同花顺、财联社、工信部、中银国际、中信建投等</p>
<p style="margin-top:4px;color:var(--red)">⚠️ 免责声明: 本报告信息仅供参考,不构成投资建议。市场有风险,投资需谨慎。</p>
</div>

<script>
// === Company Data ===
var companyData = {
''' + CD_JS + '''
};

// === Particle Background ===
(function(){
var c=document.getElementById('bg'),ctx=c.getContext('2d'),w,h,ps=[];
function resize(){w=c.width=window.innerWidth;h=c.height=window.innerHeight}
resize();window.addEventListener('resize',resize);
for(var i=0;i<80;i++)ps.push({x:Math.random()*w,y:Math.random()*h,r:Math.random()*1.5+0.5,vx:(Math.random()-0.5)*0.5,vy:(Math.random()-0.5)*0.5,o:Math.random()*0.4+0.1});
function draw(){
ctx.clearRect(0,0,w,h);
for(var i=0;i<ps.length;i++){
var p=ps[i];
p.x+=p.vx;p.y+=p.vy;
if(p.x<0||p.x>w)p.vx*=-1;
if(p.y<0||p.y>h)p.vy*=-1;
ctx.beginPath();ctx.arc(p.x,p.y,p.r,0,Math.PI*2);
ctx.fillStyle='rgba(212,168,83,'+p.o+')';ctx.fill();
}
for(var i=0;i<ps.length;i++){
for(var j=i+1;j<ps.length;j++){
var dx=ps[i].x-ps[j].x,dy=ps[i].y-ps[j].y,dist=Math.sqrt(dx*dx+dy*dy);
if(dist<120){ctx.beginPath();ctx.moveTo(ps[i].x,ps[i].y);ctx.lineTo(ps[j].x,ps[j].y);ctx.strokeStyle='rgba(212,168,83,'+(0.04*(1-dist/120))+')';ctx.stroke();}
}
}
requestAnimationFrame(draw);
}
draw();
})();

// === Panel Switching ===
var tabs=document.querySelectorAll('.tab');
var panelNames=['panel-home','panel-overview','panel-petrochem','panel-coalchem','panel-polychem','panel-fluorochem','panel-agrichem','panel-newenergy','panel-electronic','panel-newmat','panel-news24h'];
function showPanel(id){
document.querySelectorAll('.panel').forEach(function(p){p.classList.remove('on');});
var el=document.getElementById(id);
if(el)el.classList.add('on');
tabs.forEach(function(t){t.classList.remove('on');});
var idx=panelNames.indexOf(id);
if(idx>=0&&idx<12)tabs[idx].classList.add('on');
history.replaceState(null,'','#'+id);
window.scrollTo(0,0);
}
// Hash routing
if(window.location.hash){
var hash=window.location.hash.substring(1);
if(panelNames.indexOf(hash)>=0)showPanel(hash);
}

// === Modal ===
function openModal(name){
var d=companyData[name];
if(!d)return;
var modal=document.getElementById('modal');
document.getElementById('modal-name').textContent=name;
document.getElementById('modal-code').textContent=d.code+' | PE:'+d.pe.toFixed(1)+' | PB:'+d.pb.toFixed(2)+' | 总市值:'+d.mcap.toFixed(0)+'亿';
var color='var(--gold)';
if(d.rec.indexOf('买入')>=0)color='var(--green)';
else if(d.rec.indexOf('观望')>=0)color='var(--red)';
var metrics='';
metrics+='<div class="m"><div class="v" style="color:var(--gold)">¥'+d.price.toFixed(2)+'</div><div class="l">最新价</div></div>';
metrics+='<div class="m"><div class="v" style="color:#f87171">'+d.pe.toFixed(1)+'</div><div class="l">PE(TTM)</div></div>';
metrics+='<div class="m"><div class="v">'+d.pb.toFixed(2)+'</div><div class="l">PB</div></div>';
metrics+='<div class="m"><div class="v">'+d.mcap.toFixed(0)+'亿</div><div class="l">总市值(含H股)</div></div>';
metrics+='<div class="m"><div class="v" style="color:#4ade80">¥'+d.eps.toFixed(2)+'</div><div class="l">EPS(TTM)</div></div>';
metrics+='<div class="m"><div class="v">'+d.gm.toFixed(1)+'%</div><div class="l">毛利率</div></div>';
metrics+='<div class="m"><div class="v" style="color:var(--gold)">¥'+d.target+'</div><div class="l">目标价</div></div>';
metrics+='<div class="m"><div class="v" style="color:'+color+'">+'+d.upside+'%</div><div class="l">上涨空间</div></div>';
document.getElementById('modal-metrics').innerHTML=metrics;
document.getElementById('modal-ai').innerHTML='<div class="metric-item" style="grid-column:1/-1;background:rgba(212,168,83,0.08);border:1px solid rgba(212,168,83,0.25);padding:12px;border-radius:8px;margin-top:8px"><div class="mv" style="font-size:16px;color:'+color+'">'+d.rec+'</div><div class="ml" style="font-size:12px;color:var(--t2);margin-top:4px">AI综合建议 | '+d.reason+'</div></div>';
document.getElementById('modal-strengths').innerHTML='<li>'+d.strengths.split(',').join('</li><li>')+'</li>';
document.getElementById('modal-weaknesses').innerHTML='<li>'+d.weaknesses.split(',').join('</li><li>')+'</li>';
document.getElementById('modal-catalysts').innerHTML='<li>'+d.catalysts.split(',').join('</li><li>')+'</li>';
modal.classList.add('show');
}
function closeModal(){document.getElementById('modal').classList.remove('show');}
document.getElementById('modal').addEventListener('click',function(e){if(e.target===this)closeModal();});
document.addEventListener('keydown',function(e){if(e.key==='Escape')closeModal();});

// === News Filter ===
function filterNews(tag,btn){
document.querySelectorAll('.fc').forEach(function(b){b.classList.remove('on');});
if(btn)btn.classList.add('on');
document.querySelectorAll('.ni').forEach(function(n){
if(tag==='all'){n.style.display='';return;}
var nt=n.getAttribute('data-nt')||'';
n.style.display=nt.indexOf(tag)>=0?'':'none';
});
}
function openNews(el){var url=el.getAttribute('data-url');if(url)window.open(url,'_blank');}
// Attach click to news
document.querySelectorAll('.ni').forEach(function(n){n.addEventListener('click',function(){openNews(n);});});
</script>
</body>
</html>
'''

# ==== ASSEMBLE FULL HTML ====
FULL_HTML = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>⚗ 化工化学行业全景洞察 2026-06-17</title>
<style>{CSS}</style>
</head>
<body>
<canvas id="bg"></canvas>

<nav class="topnav">
<div class="brand" onclick="showPanel('panel-home')">⚗ 化工洞察</div>
<button class="tab on" onclick="showPanel('panel-home')">🏠</button>
<button class="tab" onclick="showPanel('panel-overview')">📋总览</button>
<button class="tab" onclick="showPanel('panel-petrochem')">🛢️石化</button>
<button class="tab" onclick="showPanel('panel-coalchem')">⛏️煤化工</button>
<button class="tab" onclick="showPanel('panel-polychem')">🧪聚氨酯</button>
<button class="tab" onclick="showPanel('panel-fluorochem')">❄️氟化工</button>
<button class="tab" onclick="showPanel('panel-agrichem')">🌾农化</button>
<button class="tab" onclick="showPanel('panel-newenergy')">🔋新能源</button>
<button class="tab" onclick="showPanel('panel-electronic')">💻电子化学</button>
<button class="tab" onclick="showPanel('panel-newmat')">🔬新材料</button>
<button class="tab news" onclick="showPanel('panel-news24h')"><span class="dot"></span>📡快讯</button>
</nav>

<div class="main-view">

<!-- HOME -->
<div class="panel on" id="panel-home">
<div class="hero">
<h1>⚗ 化工化学行业全景洞察</h1>
<div class="sub">从周期底部到新质生产力 — 2026年中期深度分析</div>
<div class="date-badge">📅 报告日期: 2026-06-17 | 数据截至当日收盘 | 覆盖8大赛道·35家公司</div>
<div class="kpi-row">
<div class="kpi-card"><div class="num">19万亿</div><div class="lbl">中国化工总产值(2025)</div></div>
<div class="kpi-card"><div class="num">+5%↑</div><div class="lbl">政策目标年增值增速</div></div>
<div class="kpi-card"><div class="num">+48%</div><div class="lbl">2026Q1归母净利同比</div></div>
<div class="kpi-card"><div class="num">10季-</div><div class="lbl">资本开支连续下降</div></div>
</div>
<p style="color:var(--t2);max-width:700px;margin:20px auto;font-size:14px;line-height:1.8">
化工行业经历2022–2025年持续周期下行后,<strong style="color:var(--gold)">2026年迎来供需格局重塑的关键转折</strong>。
资本开支连续10个季度负增长、在建工程5个季度同比萎缩、海外产能永久关停,
叠加"反内卷"政策淘汰落后产能,行业供给端正在经历历史性收缩。
与此同时,<strong style="color:var(--cyan)">AI算力、新能源汽车、人形机器人</strong>等新兴产业为化工新材料打开全新增长空间。
本报告覆盖8大核心赛道、35家代表公司,结合实时估值与产业深度分析。
</p>
<div style="margin-top:30px">
<button onclick="showPanel('panel-overview')" style="background:var(--gold);color:var(--bg);border:none;padding:12px 28px;border-radius:8px;font-size:15px;cursor:pointer;font-weight:600">📋 进入产业总览 →</button>
</div>
</div>
</div>

{OVERVIEW}
{PETROCHEM}
{COALCHEM}
{POLYCHEM}
{FLUOROCHEM}
{AGRICHEM}
{NEWENERGY}
{ELECTRONIC}
{NEWMAT}
{NEWS24H}
{MODAL_FOOTER}
'''

# === Write HTML ===
OUT_DIR = r'C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\产业洞察'
os.makedirs(OUT_DIR, exist_ok=True)
OUT_PATH = os.path.join(OUT_DIR, '化工化学行业_深度洞察_2026-06-17.html')

with open(OUT_PATH, 'w', encoding='utf-8') as f:
    f.write(FULL_HTML)

print(f"HTML generated: {OUT_PATH}")
print(f"File size: {os.path.getsize(OUT_PATH):,} bytes")

# === Quick validation ===
import re
content = FULL_HTML

# 1. div balance
div_open = content.count('<div')
div_close = content.count('</div>')
print(f"1. Div平衡: {div_open}/{div_close} [{'OK' if div_open==div_close else 'FAIL'}]")

# 2. company clickable
rows = re.findall(r'<tr><td>(.*?)</td><td>', content)
missing_click = []
for r in rows:
    if re.search(r'[\(（]\d{6}[\)）]', r):
        if 'onclick=' not in r:
            missing_click.append(r[:30])
print(f"2. 缺失co-click: {missing_click if missing_click else '无'}")

# 3. companyData match
cd = re.findall(r'companyData\["([^"]+)"\]', content)
oc = re.findall(r"openModal\('([^']+)'\)", content)
oc_unique = list(set(oc))
missing_data = [o for o in oc_unique if o not in cd]
print(f"3. 缺失companyData: {missing_data if missing_data else '无'}")

# 4. panels
panels = re.findall(r'id="panel-(\w+)"', content)
print(f"4. 面板: {len(panels)}个 {panels}")

# 5. HTML close
print(f"5. </html>闭合: {'OK' if '</html>' in content else 'FAIL'}")

# 6. Modal CSS
modal_css_checks = ['.modal-overlay','.modal-box','.modal-box .metrics','.metric-item','.modal-box .section','.modal-box .close']
for c in modal_css_checks:
    if c not in content:
        print(f"6. 缺失Modal CSS: {c}")

# 7. News CSS
news_css_checks = ['.filter-row','.fc','.ni','.ni.w','.ni .nt','.ni .ns']
for c in news_css_checks:
    if c not in content:
        print(f"7. 缺失News CSS: {c}")

all_ok = div_open==div_close and not missing_click and not missing_data
print(f'\n=== {"ALL CHECKS PASSED" if all_ok else "FIX REQUIRED"} ===')
