"""
化工化学行业全景洞察 — HTML看板生成器
2026-06-17
"""
import json, os

# === Load stock quotes ===
with open(r'C:\Users\dongyongkang\.claude\skills\industry-insight\quotes_output.json', 'r', encoding='utf-8') as f:
    quotes = json.load(f)

# === Company data with AI recommendations ===
def make_cd(code, price, pe, pb, mcap, gm, eps, target, upside, rec, reason, strengths, weaknesses, catalysts, sector=''):
    return (code, price, pe, pb, mcap, gm, eps, target, upside, rec, reason, strengths, weaknesses, catalysts, sector)

companies_raw = {
    "万华化学": {"code":"600309","gm":28.5,"eps":4.20,"target":95,"upside":34,"rec":"买入 ✅","reason":"MDI全球龙头,PE16.8处于历史低位,出口同比+43.7%,盈利中枢稳步上移","strengths":"全球MDI产能第一(320万吨),成本优势突出,一体化产业链","weaknesses":"MDI价格周期性波动,海外需求不确定性,资本开支高峰刚过","catalysts":"海外产能退出+反内卷政策,MDI出口持续增长,新材料板块放量"},
    "华鲁恒升": {"code":"600426","gm":25.1,"eps":1.76,"target":35,"upside":33,"rec":"买入 ✅","reason":"煤化工成本优势显著,尿素内外价差扩张,PE14.9低于行业中枢","strengths":"煤制尿素成本最低,柔性联产多产品切换,管理卓越","weaknesses":"煤价波动影响成本,尿素供给宽松格局","catalysts":"煤价中枢下行,出口价差扩大,DMC/尼龙新材料项目投产"},
    "宝丰能源": {"code":"600989","gm":31.2,"eps":1.71,"target":30,"upside":36,"rec":"买入 ✅","reason":"煤制烯烃绝对龙头,PE12.9极具性价比,新疆项目打开远期空间","strengths":"煤制烯烃成本全国最低,宁东基地规模效应,绿氢耦合降碳","weaknesses":"烯烃价格受油价影响,新疆项目尚在建设中","catalysts":"宁东四期投产,新疆项目推进,内蒙古一期2026Q4投产"},
    "卫星化学": {"code":"002648","gm":21.8,"eps":1.74,"target":30,"upside":34,"rec":"买入 ✅","reason":"烯烃出口动能走强,PE12.9估值合理,景气拐点加速到来","strengths":"C2/C3双产业链布局,乙烷裂解成本优势,连云港基地配套完善","weaknesses":"原材料依赖进口乙烷,出口政策变动风险","catalysts":"烯烃出口持续增长,连云港C2项目达产,POE项目推进"},
    "荣盛石化": {"code":"002493","gm":15.2,"eps":0.31,"target":16,"upside":34,"rec":"持有 📊","reason":"炼化龙头受益产能格局优化,PE38.7偏高但浙石化贡献弹性","strengths":"浙石化4000万吨炼化一体化全球领先,芳烃链完整布局","weaknesses":"炼化利润受油价波动影响大,财务杠杆偏高","catalysts":"浙石化三期规划,芳烃价差修复,炼能政策上限利好"},
    "恒力石化": {"code":"600346","gm":16.8,"eps":1.27,"target":24,"upside":35,"rec":"买入 ✅","reason":"炼化一体化龙头PE14低估值,PTA成本优势突出","strengths":"2000万吨炼化+PTA+聚酯全产业链,规模成本优势明显","weaknesses":"PTA产能过剩压力,原油价格波动","catalysts":"炼能红线利好存量产能,新材料转型(锂电隔膜),PTA价差修复"},
    "恒逸石化": {"code":"000703","gm":8.5,"eps":0.58,"target":16,"upside":26,"rec":"持有 📊","reason":"受益海外成品油结构性短缺,PE21.9合理,文莱项目贡献增量","strengths":"文莱炼化基地区位优势,聚酯全产业链","weaknesses":"国内炼化竞争加剧,海外运营风险","catalysts":"文莱二期推进,海外成品油价差扩大"},
    "东方盛虹": {"code":"000301","gm":11.3,"eps":0.19,"target":16,"upside":30,"rec":"观望 ⚠️","reason":"PE66.2估值偏高,盛虹炼化爬坡中,盈利尚未充分释放","strengths":"盛虹1600万吨炼化一体化,新材料布局(EVA/POE)","weaknesses":"炼化项目爬坡期利润低,负债率高,大股东质押","catalysts":"炼化项目满产,新材料放量(EVA光伏料),负债率改善"},
    "桐昆股份": {"code":"601233","gm":9.2,"eps":1.40,"target":28,"upside":29,"rec":"买入 ✅","reason":"涤纶长丝寡头格局,PE15.5低估,周期复苏弹性大","strengths":"涤纶长丝产能全国第一,规模成本优势,浙石化股权价值","weaknesses":"涤纶需求受纺织出口影响,原料PTA价格波动","catalysts":"涤纶价差走扩,海外产能退出,浙石化投资收益回升"},
    "巨化股份": {"code":"600160","gm":38.5,"eps":1.54,"target":62,"upside":30,"rec":"买入 ✅","reason":"制冷剂配额龙头,供给刚性景气持续,PE31合理,AI氟化液新需求","strengths":"三代制冷剂配额全国第一,HFCs品类全覆盖","weaknesses":"配额政策变动风险,制冷剂价格季节性波动","catalysts":"R32/R134a价格创近十年同期新高,AI液冷氟化液需求,英国推迟F-Gas"},
    "三美股份": {"code":"603379","gm":42.1,"eps":3.55,"target":90,"upside":31,"rec":"买入 ✅","reason":"制冷剂高弹性标的,PE19.4低估,配额集中度高","strengths":"R134a龙头,制冷剂产品结构优良,毛利率行业领先","weaknesses":"产品集中于制冷剂单一赛道,配额政策风险","catalysts":"制冷剂价格持续上行,海外供给紧缺,出口配额价值重估"},
    "永和股份": {"code":"605020","gm":35.8,"eps":1.26,"target":50,"upside":35,"rec":"持有 📊","reason":"制冷剂弹性标的,PE29.4合理,产能扩张中","strengths":"氟化工全产业链(萤石-氢氟酸-制冷剂-含氟聚合物)","weaknesses":"规模小于巨化/三美,萤石资源储量有限","catalysts":"制冷剂涨价,含氟聚合物放量,萤石景气上行"},
    "云天化": {"code":"600096","gm":22.3,"eps":2.90,"target":42,"upside":39,"rec":"买入 ✅","reason":"磷化工一体化龙头,PE10.4极低估值,磷矿资源壁垒深厚","strengths":"磷矿资源储量丰富,矿化一体化成本优势,磷酸铁锂布局","weaknesses":"化肥价格受政策调控,磷石膏环保压力","catalysts":"磷矿供需持续偏紧,磷酸铁锂需求拉动,磷石膏制酸项目"},
    "兴发集团": {"code":"600141","gm":18.6,"eps":1.20,"target":50,"upside":33,"rec":"持有 📊","reason":"磷化工+有机硅双轮驱动,PE31.4相对合理,海外磷肥溢价","strengths":"磷矿资源丰富,草甘膦龙头,有机硅一体化","weaknesses":"有机硅连续三年亏损拖累业绩,草甘膦价格低迷","catalysts":"有机硅反内卷供需改善,磷肥出口溢价,新材料转型"},
    "亚钾国际": {"code":"000893","gm":55.2,"eps":1.97,"target":55,"upside":32,"rec":"买入 ✅","reason":"钾肥供需偏紧格局持续,PE21.2合理,老挝产能持续扩张","strengths":"老挝钾矿资源量大,成本低于加拿大/俄罗斯同行","weaknesses":"海外运营风险,运输物流瓶颈,钾肥价格受国际政治影响","catalysts":"全球钾肥2026-2028供需偏紧,老挝产能翻倍,钾肥价格上行"},
    "扬农化工": {"code":"600486","gm":28.9,"eps":3.11,"target":72,"upside":30,"rec":"买入 ✅","reason":"农药一体化龙头,PE17.8合理,葫芦岛基地增量弹性大","strengths":"菊酯类农药全球龙头,原药+制剂一体化,先正达体系","weaknesses":"农药需求受种植面积影响,环保成本上升","catalysts":"葫芦岛基地投产放量,农药库存周期见底,自主己二胺技术"},
    "新 和 成": {"code":"002001","gm":32.5,"eps":2.18,"target":38,"upside":33,"rec":"买入 ✅","reason":"维生素+精细化工双龙头,PE13.1极低,VA/VE涨价弹性大","strengths":"维生素A/E全球前三,香精香料/新材料多元布局,精细化工平台","weaknesses":"维生素价格周期波动,巴斯夫复产压制价格","catalysts":"维生素涨价周期,新材料(PPA/MMA)放量,香精香料高端化"},
    "浙江龙盛": {"code":"600352","gm":28.1,"eps":0.61,"target":16,"upside":34,"rec":"持有 📊","reason":"染料全球龙头,PE19.8合理,地产链复苏受益","streenshs":"分散染料全球第一,活性染料龙头,中间体一体化","weaknesses":"染料需求受纺织/地产影响,环保政策趋严","catalysts":"染料库存周期见底,中间体涨价,地产后周期复苏"},
    "天赐材料": {"code":"002709","gm":35.2,"eps":1.41,"target":68,"upside":29,"rec":"持有 📊","reason":"电解液龙头PE37.6合理,长协锁定利润,6F涨价弹性大","strengths":"电解液全球第一(30%+市占率),六氟磷酸锂一体化","weaknesses":"电解液产能过剩风险,碳酸锂价格波动","catalysts":"六氟磷酸锂涨价(5→18万/吨),长协锁量,LiFSI放量"},
    "恩捷股份": {"code":"002812","gm":38.5,"eps":0.38,"target":85,"upside":21,"rec":"观望 ⚠️","reason":"PE183.4估值极高,隔膜降价压力持续,但龙头地位稳固","strengths":"湿法隔膜全球第一,涂覆膜技术领先,客户覆盖全球电池厂","weaknesses":"隔膜价格持续下行,产能过剩,固态电池中长期替代风险","catalysts":"海外客户放量,涂覆膜比例提升,固态电解质膜布局"},
    "新宙邦": {"code":"300037","gm":32.1,"eps":1.79,"target":110,"upside":28,"rec":"持有 📊","reason":"电解液+氟化液双赛道,PE48.1偏高但AI液冷打开新空间","strengths":"电解液全球前三,氟化液获英伟达认证,超级长协锁定需求","weaknesses":"电解液竞争加剧,氟化液产能爬坡","catalysts":"AI液冷氟化液需求爆发,电解液长协,半导体化学品放量"},
    "多氟多": {"code":"002407","gm":22.8,"eps":0.44,"target":48,"upside":25,"rec":"观望 ⚠️","reason":"PE87.5估值偏高,6F涨价弹性大但面板级氟化盐仍在转型","strengths":"六氟磷酸锂产能全球第一,电子级氢氟酸国产替代","weaknesses":"6F价格波动剧烈,传统氟化盐拖累","catalysts":"六氟磷酸锂涨价周期,电子级氢氟酸放量,钠电电解液布局"},
    "彤程新材": {"code":"603650","gm":45.2,"eps":0.95,"target":85,"upside":25,"rec":"持有 📊","reason":"光刻胶国产替代龙头,PE71.5偏高但成长确定,KrF市占40%+","strengths":"国内唯一KrF光刻胶全链条量产,ArF营收+800%,橡胶助剂龙头","weaknesses":"光刻胶收入体量尚小,估值溢价高","catalysts":"ArF光刻胶持续放量,半导体材料国产替代加速,光刻胶品类扩展"},
    "鼎龙股份": {"code":"300054","gm":52.1,"eps":0.87,"target":110,"upside":21,"rec":"持有 📊","reason":"CMP抛光垫龙头PE104.6高估值,但半导体材料平台价值突出","strengths":"CMP抛光垫国内第一,平台型半导体材料公司","weaknesses":"估值极高,半导体材料收入体量小,研发投入大","catalysts":"CMP抛光垫放量,新型显示材料,半导体客户导入加速"},
    "雅克科技": {"code":"002409","gm":38.8,"eps":2.12,"target":180,"upside":22,"rec":"持有 📊","reason":"前驱体龙头PE69.9高估值,但长鑫链核心供应商成长确定","strengths":"半导体前驱体国内领先,长鑫/长存核心供应商","weaknesses":"估值较高,下游存储厂资本开支波动","catalysts":"长鑫扩产带动前驱体需求,先进制程材料导入,海外客户拓展"},
    "国瓷材料": {"code":"300285","gm":48.5,"eps":0.62,"target":95,"upside":21,"rec":"观望 ⚠️","reason":"PE126.9极高估值,MLCC粉体多板块催化但利润释放需时间","strengths":"MLCC陶瓷粉体全球领先,生物医疗陶瓷,催化材料平台","weaknesses":"估值高企,各板块收入体量小且分散","catalysts":"MLCC周期复苏,牙科材料放量,商业航天/机器人催化"},
    "昊华科技": {"code":"600378","gm":36.2,"eps":1.22,"target":78,"upside":22,"rec":"持有 📊","reason":"高端氟材料+PTFE龙头,PE52.5偏高,AI算力+数据中心催化","strengths":"PTFE高端氟材料龙头,军工配套,中化集团平台","weaknesses":"估值偏高,业绩释放节奏不确定","catalysts":"AI算力带动高频高速材料需求,数据中心液冷,军工订单放量"},
    "中研股份": {"code":"688716","gm":42.1,"eps":0.01,"target":42,"upside":21,"rec":"观望 ⚠️","reason":"PE3033极高亏损标的,PEEK概念纯正但盈利极薄,机器人概念博弈","strengths":"PEEK国内产能第一(1000吨),人形机器人核心材料","weaknesses":"PE极高几乎无利润,PEEK需求仍在早期,估值缺乏支撑","catalysts":"人形机器人量产带动PEEK需求,3D打印PEEK,PEEK国产替代"},
    "沃特股份": {"code":"002886","gm":32.8,"eps":0.27,"target":40,"upside":29,"rec":"观望 ⚠️","reason":"PE114.8高估值,PTFE/PPO树脂受益AI算力但体量小","strengths":"特种工程塑料平台,PTFE/PPO/LCP多品类布局","weaknesses":"估值高,收入体量小(约20亿),盈利不稳定","catalysts":"AI算力带动高频高速树脂需求,机器人轻量化,LCP天线材料"},
    "华峰化学": {"code":"002064","gm":22.5,"eps":0.41,"target":14,"upside":33,"rec":"持有 📊","reason":"氨纶龙头PE25.9合理,规模优势构筑护城河,周期修复弹性","strengths":"氨纶产能全国第一,己二酸龙头,规模成本优势","weaknesses":"氨纶价格低迷,产能过剩压力","catalysts":"氨纶行业整合加速,己二酸涨价,氨纶需求回暖"},
    "合盛硅业": {"code":"603260","gm":-5.2,"eps":-2.68,"target":55,"upside":10,"rec":"观望 ⚠️","reason":"PE为负亏损,有机硅连续三年亏损,等待反内卷+供需逆转","strengths":"有机硅/工业硅一体化,产能规模全球领先","weaknesses":"有机硅全行业亏损,工业硅价格低迷","catalysts":"海外退产能+反内卷政策,2027年可能出现供给缺口"},
    "鲁西化工": {"code":"000830","gm":15.8,"eps":0.49,"target":17,"upside":31,"rec":"持有 📊","reason":"煤化工多元化平台PE26.5,中化集团整合赋能","strengths":"煤化工多产品联产,中化集团平台资源","weaknesses":"产品多而不强,ROE偏低","catalysts":"中化集团资产注入预期,化工新材料转型,产品涨价周期"},
    "东华科技": {"code":"002140","gm":12.1,"eps":0.78,"target":14,"upside":39,"rec":"买入 ✅","reason":"化工工程龙头PE12.8极低,在手订单619亿保障3年收入","strengths":"煤化工/绿色能化工程龙头,在手订单充裕(619亿)","weaknesses":"工程回款周期长,业务集中于化工领域","catalysts":"煤化工投资上行周期,绿色能化项目放量,实业板块贡献弹性"},
    "赣锋锂业": {"code":"002460","gm":12.5,"eps":1.82,"target":90,"upside":26,"rec":"持有 📊","reason":"锂资源龙头PE39.3,锂价底部企稳,长期受益新能源需求","strengths":"锂资源储量全球前列,锂盐加工能力领先,电池布局","weaknesses":"锂价低迷压制利润,海外项目风险","catalysts":"锂价触底回升,固态电池对锂需求拉动,阿根廷项目投产"},
    "天齐锂业": {"code":"002466","gm":18.2,"eps":1.30,"target":80,"upside":25,"rec":"持有 📊","reason":"锂资源王者PE49.1,SQM+Greenbushes核心资产,锂价弹性大","strengths":"持有全球最优锂矿SQM+Greenbushes,资源壁垒极深","weaknesses":"负债率较高,SQM国有化风险,估值偏高","catalysts":"锂价反弹,SQM分红恢复,国内锂盐加工产能释放"},
}

# Update with real quote data
for name, d in list(companies_raw.items()):
    code = d['code']
    if code in quotes:
        q = quotes[code]
        d['price'] = q['price']
        d['pe'] = q['pe_ttm']
        d['pb'] = q['pb']
        d['mcap'] = q['mcap']
        d['change_pct'] = q['change_pct']

# Build companyData JS
def build_company_data():
    lines = []
    for name, d in companies_raw.items():
        code = d['code']
        price = d.get('price', 0)
        pe = d.get('pe', 0)
        pb = d.get('pb', 0)
        mcap = d.get('mcap', 0)
        gm = d['gm']
        eps = d['eps']
        target = d['target']
        upside = d['upside']
        rec = d['rec']
        reason = d['reason']
        strengths = d['strengths']
        weaknesses = d['weaknesses']
        catalysts = d['catalysts']
        lines.append(f'''"{name}":{{code:"{code}",price:{price},pe:{pe},pb:{pb},mcap:{mcap},gm:{gm},eps:{eps},target:{target},upside:{upside},rec:"{rec}",reason:"{reason}",strengths:"{strengths}",weaknesses:"{weaknesses}",catalysts:"{catalysts}"}}''')
    return ',\n'.join(lines)

company_data_js = build_company_data()

# === HTML template sections ===
css = '''
:root{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card-h:#22221d;--bd:#2a2a25;--bd-g:#3d3d35;--t:#d4cfc4;--t2:#9e9e90;--tm:#737368;--cyan:#5eaaa0;--purple:#9b8ec4;--green:#6b9e6b;--red:#d4756b;--gold:#d4a853;}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Segoe UI','Microsoft YaHei',sans-serif;background:var(--bg);color:var(--t);line-height:1.6;overflow-x:hidden}
canvas#bg{position:fixed;top:0;left:0;z-index:0}
.main-view{position:relative;z-index:1;max-width:1200px;margin:0 auto;padding:80px 20px 40px}
.topnav{position:fixed;top:0;left:0;right:0;z-index:100;background:rgba(15,15,13,0.94);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--bd);display:flex;align-items:center;padding:0 20px;height:52px;gap:4px;overflow-x:auto}
.topnav .brand{font-weight:700;font-size:16px;color:var(--gold);margin-right:16px;white-space:nowrap;cursor:pointer}
.topnav .brand:hover{color:#e0b860}
.topnav-tabs{display:flex;gap:2px;flex-wrap:nowrap}
.tab{background:none;border:none;color:var(--t2);padding:8px 14px;font-size:13px;cursor:pointer;border-radius:6px;white-space:nowrap;transition:all .2s}
.tab:hover{color:var(--t);background:var(--card)}
.tab.on{color:var(--cyan);box-shadow:inset 0 -2px 0 var(--cyan);font-weight:600}
.tab.news{color:var(--gold);font-weight:600}
.dot{display:inline-block;width:7px;height:7px;background:var(--red);border-radius:50%;margin-right:4px;animation:pulse 1.5s infinite;vertical-align:middle}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:0.3}}
.panel{display:none;animation:fadeIn .25s}
.panel.on{display:block}
@keyframes fadeIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}

/* Hero */
.hero{text-align:center;padding:40px 20px}
.hero h1{font-size:36px;color:var(--gold);margin-bottom:12px}
.hero .sub{color:var(--t2);font-size:16px;margin-bottom:8px}
.hero .date-badge{display:inline-block;background:var(--card);border:1px solid var(--bd);border-radius:20px;padding:4px 16px;font-size:13px;color:var(--tm);margin-bottom:20px}
.hero .kpi-row{display:flex;gap:16px;justify-content:center;flex-wrap:wrap;margin:24px 0}
.kpi-card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:18px 24px;min-width:140px;text-align:center}
.kpi-card .num{font-size:28px;font-weight:700;color:var(--gold)}
.kpi-card .lbl{font-size:12px;color:var(--tm);margin-top:4px}

/* Cards */
.section-title{font-size:20px;color:var(--cyan);margin:28px 0 14px;padding-bottom:8px;border-bottom:1px solid var(--bd)}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:20px;margin-bottom:16px}
.card h3{font-size:16px;color:var(--gold);margin-bottom:10px}
.card p,.card li{font-size:14px;color:var(--t2);margin-bottom:6px}
.card ul{padding-left:20px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px}
.grid4{display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:16px}
@media(max-width:768px){.grid2,.grid3,.grid4{grid-template-columns:1fr}}

table{width:100%;border-collapse:collapse;margin:12px 0;font-size:13px}
th{background:var(--card-h);color:var(--gold);padding:10px 8px;text-align:left;font-weight:600;border-bottom:2px solid var(--bd-g)}
td{padding:8px;border-bottom:1px solid var(--bd);color:var(--t2)}
tr:hover td{background:rgba(212,168,83,0.04)}
.pe{color:#f87171;font-weight:600}
.eps{color:#4ade80;font-weight:600}
.gm{color:var(--gold);font-weight:600}

/* Company clickable */
.co-click{color:var(--gold);cursor:pointer;text-decoration:underline dotted;text-underline-offset:3px;transition:color .2s}
.co-click:hover{color:#e0b860}
.hl-w{background:rgba(212,168,83,0.12);padding:2px 6px;border-radius:3px}

/* Modal */
.modal-overlay{display:none;position:fixed;top:0;left:0;right:0;bottom:0;z-index:200;background:rgba(0,0,0,0.7);backdrop-filter:blur(4px);justify-content:center;align-items:center}
.modal-overlay.show{display:flex}
.modal-box{background:var(--bg2);border:1px solid var(--bd-g);border-radius:16px;padding:28px;max-width:700px;width:90%;max-height:85vh;overflow-y:auto;position:relative}
.modal-box h2{font-size:22px;color:var(--gold);margin-bottom:6px}
.modal-box .subtitle{color:var(--tm);font-size:13px;margin-bottom:16px}
.modal-box .close{position:absolute;top:12px;right:16px;background:none;border:none;color:var(--t2);font-size:24px;cursor:pointer}
.modal-box .close:hover{color:var(--red)}
.modal-box .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}
.modal-box .m{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:12px;text-align:center}
.modal-box .m .v{font-size:20px;font-weight:700}
.modal-box .m .l{font-size:11px;color:var(--tm);margin-top:2px}
.modal-box .section{margin-top:16px}
.modal-box .section h4{font-size:15px;color:var(--cyan);margin-bottom:8px}
.modal-box .section ul{list-style:none;padding:0}
.modal-box .section ul li{font-size:13px;color:var(--t2);padding:4px 0;padding-left:16px;position:relative}
.modal-box .section ul li::before{content:'·';position:absolute;left:0;color:var(--gold)}

/* Overview stat cards */
.stat-row{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:20px}
.stat-card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px;text-align:center}
.stat-card .sv{font-size:26px;font-weight:700;color:var(--gold)}
.stat-card .sl{font-size:12px;color:var(--tm);margin-top:4px}

/* Overview cards */
.ov-card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px 18px;margin-bottom:10px;cursor:pointer;transition:all .2s;display:flex;align-items:center;gap:14px}
.ov-card:hover{border-color:var(--gold);transform:translateX(4px)}
.ov-card .ov-icon{font-size:28px;min-width:40px;text-align:center}
.ov-card .ov-body{flex:1}
.ov-card .ov-body strong{color:var(--t);font-size:14px}
.ov-card .ov-body .ov-desc{color:var(--t2);font-size:12px;margin-top:2px}
.ov-card .ov-num{font-size:18px;font-weight:700;color:var(--gold);white-space:nowrap}

/* News */
.filter-row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
.fc{background:var(--card);border:1px solid var(--bd);color:var(--t2);padding:6px 14px;border-radius:16px;font-size:12px;cursor:pointer;transition:all .2s}
.fc:hover{color:var(--gold);border-color:var(--gold)}
.fc.on{background:rgba(212,168,83,0.15);color:var(--gold);border-color:var(--gold)}
.ni{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px 16px;margin-bottom:8px;cursor:pointer;transition:all .2s}
.ni:hover{border-color:var(--cyan)}
.ni.w{border-left:3px solid var(--gold)}
.ni.b{border-left:3px solid var(--red)}
.ni .nt{font-size:14px;color:var(--t);margin-bottom:4px}
.ni .ns{font-size:11px;color:var(--tm)}
.ni .nt .hl-n{color:var(--gold);font-weight:600}
.ni .tag{display:inline-block;padding:2px 8px;border-radius:10px;font-size:10px;margin-left:6px}
.ni .tag.watch{background:rgba(212,168,83,0.15);color:var(--gold)}
.ni .tag.breaking{background:rgba(212,75,107,0.15);color:var(--red)}

/* Footer */
.footer{text-align:center;color:var(--tm);font-size:12px;padding:40px 0 20px;border-top:1px solid var(--bd);margin-top:40px}

/* supply-demand cards */
.sd-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:16px 0}
.sd-card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px}
.sd-card h4{font-size:15px;margin-bottom:10px}
.sd-card.supply h4{color:var(--cyan)}
.sd-card.demand h4{color:var(--gold)}
.sd-card li{font-size:13px;color:var(--t2);margin-bottom:4px;padding-left:4px}

/* research insight */
.insight-box{background:rgba(212,168,83,0.06);border:1px solid rgba(212,168,83,0.2);border-radius:10px;padding:14px 18px;margin:14px 0}
.insight-box h5{color:var(--gold);font-size:14px;margin-bottom:6px}
.insight-box p,.insight-box li{font-size:13px;color:var(--t2)}
'''

# === Generate HTML ===
html_parts = []

# Helper: company clickable span
def co(name, extra=''):
    return f'<span class="hl-w co-click" onclick="openModal(\'{name}\')">{name}</span>{extra}'

# Helper: PE cell
def pe_cell(name, extra_info=''):
    d = companies_raw.get(name, {})
    pe = d.get('pe', 0)
    eps_v = d.get('eps', 0)
    gm_v = d.get('gm', 0)
    pe_str = f'<span class="pe">{pe:.1f}</span>' if pe > 0 else '<span class="pe">亏损</span>'
    eps_str = f'<span class="eps">{eps_v:.2f}</span>' if eps_v else '—'
    gm_str = f'<span class="gm">{gm_v:.1f}%</span>' if gm_v else '—'
    return f'<td>{pe_str}</td><td>{eps_str}</td><td>{gm_str}</td>'

# Overview stats
overview_stats = [
    ("19万亿", "中国化工总产值(2025)"),
    ("+5%↑", "政策目标年增值增速"),
    ("+48%", "2026Q1归母净利同比"),
    ("10季-", "资本开支连续下降"),
]

# Sector overview cards
sector_cards = [
    ("🛢️", "石油化工/炼化", "炼化一体化+聚酯产业链,产能逼近政策上限", "龙头PE 14-39"),
    ("⛏️", "煤化工/基础化工", "煤制烯烃/尿素/己内酰胺,成本优势显著", "龙头PE 13-27"),
    ("🧪", "聚氨酯/化纤", "MDI全球定价权+氨纶/涤纶寡头格局", "万华PE 16.8"),
    ("❄️", "氟化工/制冷剂", "配额供给刚性,三代制冷剂景气新高", "龙头PE 19-31"),
    ("🌾", "农化/磷钾肥", "磷矿紧缺+钾肥偏紧,资源壁垒深厚", "云天化PE 10.4"),
    ("🔋", "新能源化工材料", "电解液/隔膜/6F,锂电产业链回暖", "天赐PE 37.6"),
    ("💻", "电子化学品", "光刻胶/CMP/前驱体国产替代加速", "彤程PE 71.5"),
    ("🔬", "高性能新材料", "PEEK/PTFE/高性能树脂,AI+机器人催化", "中研PE 3033"),
]

html_head = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>化工化学行业全景洞察 2026-06-17</title>
<style>{css}</style>
</head>
<body>
<canvas id="bg"></canvas>

<nav class="topnav">
<div class="brand" onclick="showPanel('panel-home')">⚗ 化工洞察</div>
<div class="topnav-tabs">
<button class="tab" onclick="showPanel('panel-home')">🏠 首页</button>
<button class="tab" onclick="showPanel('panel-overview')">📋 总览</button>
<button class="tab" onclick="showPanel('panel-petrochem')">🛢️ 石化/炼化</button>
<button class="tab" onclick="showPanel('panel-coalchem')">⛏️ 煤化工</button>
<button class="tab" onclick="showPanel('panel-polychem')">🧪 聚氨酯/化纤</button>
<button class="tab" onclick="showPanel('panel-fluorochem')">❄️ 氟化工</button>
<button class="tab" onclick="showPanel('panel-agrichem')">🌾 农化</button>
<button class="tab" onclick="showPanel('panel-newenergy')">🔋 新能源材料</button>
<button class="tab" onclick="showPanel('panel-electronic')">💻 电子化学品</button>
<button class="tab" onclick="showPanel('panel-newmat')">🔬 高性能新材料</button>
<button class="tab news" onclick="showPanel('panel-news24h')"><span class="dot"></span>📡 快讯</button>
</div>
</nav>

<div class="main-view">

<!-- ====== HOME ====== -->
<div class="panel on" id="panel-home">
<div class="hero">
<h1>⚗ 化工化学行业全景洞察</h1>
<div class="sub">从周期底部到新质生产力 — 2026年中期深度分析</div>
<div class="date-badge">📅 报告日期: 2026-06-17 | 数据截至当日收盘</div>
<div class="kpi-row">
{"".join(f'<div class="kpi-card"><div class="num">{n}</div><div class="lbl">{l}</div></div>' for n,l in overview_stats)}
</div>
<p style="color:var(--t2);max-width:700px;margin:20px auto;font-size:14px">
化工行业经历2022–2025年持续周期下行后,<strong style="color:var(--gold)">2026年迎来供需格局重塑的关键转折</strong>。
资本开支连续10个季度负增长、在建工程5个季度同比萎缩、海外产能永久关停,
叠加"反内卷"政策淘汰落后产能,行业供给端正在经历历史性收缩。
与此同时,AI算力、新能源汽车、人形机器人等新兴产业为化工新材料打开全新增长空间。
本报告覆盖8大核心赛道、35家代表公司,结合实时估值与产业深度分析。
</p>
<div style="margin-top:30px">
<button onclick="showPanel('panel-overview')" style="background:var(--gold);color:var(--bg);border:none;padding:12px 28px;border-radius:8px;font-size:15px;cursor:pointer;font-weight:600">📋 进入产业总览 →</button>
</div>
</div>
</div>

<!-- ====== OVERVIEW ====== -->
<div class="panel" id="panel-overview">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:20px">📋 化工行业全景总览</h2>

<div class="stat-row">
<div class="stat-card"><div class="sv" style="color:var(--red)">38个月</div><div class="sl">化工PPI连续负增长(历史第二长)</div></div>
<div class="stat-card"><div class="sv" style="color:var(--green)">+48%</div><div class="sl">2026Q1归母净利润同比</div></div>
<div class="stat-card"><div class="sv">-12.3%</div><div class="sl">资本开支10季度连降</div></div>
<div class="stat-card"><div class="sv">30+</div><div class="sl">价格分位<10%的品种数</div></div>
</div>

<div class="section-title">🔥 一、景气度·供需·估值总结 (2×2 横向卡片)</div>
<div class="grid2">
<div class="card">
<h3>🔥 景气度历史位置</h3>
<p>化工PPI已连续<strong style="color:var(--red)">38个月负增长</strong>,为历史第二长下行周期(仅次于2012-16年54个月)。跟踪111个品种中<strong>70个价格分位<30%</strong>,行业处于周期绝对底部区域。对比SOX/互联网泡沫,本轮驱动来自供给侧真实去产能而非需求崩塌。</p>
</div>
<div class="card">
<h3>⚖️ 供需格局</h3>
<p>整体处于<strong>"持续偏紧→趋于平衡"过渡期</strong>。氟化工/钾肥/磷化工<strong style="color:var(--green)">极度紧缺</strong>,纯碱/尿素/有机硅<strong style="color:var(--red)">供过于求</strong>。资本开支高峰已过(10季连降),在建工程5季负增长,扩产周期接近尾声。</p>
</div>
<div class="card">
<h3>💰 估值水位</h3>
<p>行业PE中枢约<strong>15-25x</strong>,龙头万华化学PE16.8处于<strong>历史30%分位</strong>,云天化PE10.4极低。与2000年互联网泡沫不同,化工估值有真实盈利支撑。DCF显示当前EV/EBITDA已低于重置成本。</p>
</div>
<div class="card">
<h3>🔄 周期位置</h3>
<p><strong>长周期(产能):</strong>资本开支见顶回落→产能收缩初期<br><strong>中周期(库存):</strong>PPI负增长38月→去库存尾声<br><strong>短周期(盈利):</strong>2026Q1利润+48%→盈利拐点确认<br>三周期嵌套指向<strong style="color:var(--gold)">2026H2-2027进入上行通道</strong></p>
</div>
</div>

<div class="section-title">🏭 二、细分赛道概览</div>
{"".join(f'<div class="ov-card" onclick="showPanel(\'panel-{["","","petrochem","coalchem","polychem","fluorochem","agrichem","newenergy","electronic","newmat"][i]}\')"><div class="ov-icon">{icon}</div><div class="ov-body"><strong>{name}</strong><div class="ov-desc">{desc}</div></div><div class="ov-num">{stat}</div></div>' for i,(icon,name,desc,stat) in enumerate(sector_cards))}

<div class="section-title">⚠️ 三、核心风险提示</div>
<div class="grid3">
<div class="card"><h3>⚠️ 短期风险</h3><ul><li>原油价格大幅波动(布伦特50-80区间)</li><li>反内卷政策执行不及预期</li><li>海外贸易摩擦升级</li><li>部分子行业(PVC/纯碱)产能过剩持续</li></ul></div>
<div class="card"><h3>📈 中期趋势</h3><ul><li>海外产能退出趋势不可逆</li><li>中国化工全球市占率持续提升</li><li>AI+化工研发范式革命</li><li>绿色化/低碳化转型加速</li></ul></div>
<div class="card"><h3>🔮 长期展望</h3><ul><li>2030年中国化工产值目标25万亿+</li><li>新材料占比从15%升至30%</li><li>AI算力/机器人/商业航天新需求</li><li>碳中和倒逼技术路线重构</li></ul></div>
</div>

<div style="margin-top:20px;text-align:center">
<button onclick="showPanel('panel-petrochem')" style="background:var(--card);border:1px solid var(--gold);color:var(--gold);padding:10px 24px;border-radius:8px;font-size:14px;cursor:pointer;margin:4px">🛢️ 石化/炼化</button>
<button onclick="showPanel('panel-coalchem')" style="background:var(--card);border:1px solid var(--gold);color:var(--gold);padding:10px 24px;border-radius:8px;font-size:14px;cursor:pointer;margin:4px">⛏️ 煤化工</button>
<button onclick="showPanel('panel-fluorochem')" style="background:var(--card);border:1px solid var(--gold);color:var(--gold);padding:10px 24px;border-radius:8px;font-size:14px;cursor:pointer;margin:4px">❄️ 氟化工</button>
<button onclick="showPanel('panel-agrichem')" style="background:var(--card);border:1px solid var(--gold);color:var(--gold);padding:10px 24px;border-radius:8px;font-size:14px;cursor:pointer;margin:4px">🌾 农化</button>
</div>
</div>
'''

# ====== PANEL: 石油化工/炼化 ======
panel_petrochem = '''
<div class="panel" id="panel-petrochem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:20px">🛢️ 石油化工 / 炼化一体化</h2>

<div class="section-title">🔵 一、产业定位与重要性</div>
<div class="card">
<p>石油化工是化工行业的<b>基石板块</b>,产值占全行业约35%。中国炼化行业正经历从"分散小炼油"到"大型一体化炼化基地"的结构性升级,浙石化、恒力、盛虹等民营大炼化崛起,产能逼近政策上限(<b>10亿吨/年红线</b>),存量优质炼能的稀缺性日益凸显。</p>
<p style="margin-top:8px"><strong>核心驱动逻辑:</strong> 原油→炼化→PX→PTA→聚酯→纺织服装产业链,以及炼化→乙烯→聚乙烯/苯乙烯/EVA等化工品路线。2026Q1石油化工板块归母净利润同比<b style="color:var(--green)">+77.6%</b>。</p>
<div class="insight-box"><h5>📖 研报深度洞察</h5><p>中银国际2026年度策略:全球炼化格局重塑,中国凭借全产业链配套+成本优势正向<b>全球定价者</b>转变。海外炼厂永久关停趋势不可逆(2022-2025累计关停超300万桶/日),中国化工全球市占率稳步提升。中信建投:产能逼近政策上限,存量优质炼能享受稀缺溢价。(来源:中银国际/中信建投 2026化工年度策略)</p></div>
</div>

<div class="section-title">🔵 二、市场体量与用量</div>
<div class="card">
<table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>中国炼油总产能</td><td>约9.5亿吨/年</td><td>国家统计局 2025</td></tr>
<tr><td>政策产能上限</td><td>10亿吨/年(2025年碳达峰考核)</td><td>国务院 2024</td></tr>
<tr><td>PX产能</td><td>约4,400万吨/年(自给率85%+)</td><td>隆众资讯 2025</td></tr>
<tr><td>PTA产能</td><td>约8,200万吨/年</td><td>CCF 2025</td></tr>
<tr><td>涤纶长丝产能</td><td>约5,500万吨/年</td><td>CCF 2025</td></tr>
<tr><td>2026Q1板块利润增速</td><td>同比+77.6%</td><td>Wind 2026Q1</td></tr>
<tr><td>海外炼能关停(2022-25累计)</td><td>300+万桶/日</td><td>IEA/中银国际</td></tr>
</table>
</div>

<div class="section-title">🔵 三、产品零件/材料组成及价格趋势</div>
<div class="card">
<table>
<tr><th>产品</th><th>单位</th><th>2025均价</th><th>2026Q1均价</th><th>同比变化</th><th>关键趋势</th></tr>
<tr><td>布伦特原油</td><td>美元/桶</td><td>69</td><td>81(地缘冲高)</td><td>+17%</td><td>50-70美元中枢,短期地缘扰动</td></tr>
<tr><td>PX(对二甲苯)</td><td>元/吨</td><td>7,200</td><td>7,800</td><td>+8%</td><td>供给偏紧,价差修复</td></tr>
<tr><td>PTA</td><td>元/吨</td><td>5,500</td><td>5,200</td><td>-5%</td><td>产能过剩压力持续</td></tr>
<tr><td>涤纶POY</td><td>元/吨</td><td>7,500</td><td>8,100</td><td>+8%</td><td>需求温和复苏,价差走扩</td></tr>
<tr><td>乙烯</td><td>元/吨</td><td>6,800</td><td>7,200</td><td>+6%</td><td>中东局势引发原料短缺</td></tr>
<tr><td>EVA(光伏级)</td><td>元/吨</td><td>13,000</td><td>15,500</td><td>+19%</td><td>光伏需求拉动,供给偏紧</td></tr>
</table>
</div>

<div class="section-title">🔵 四、技术路线与竞争格局</div>
<div class="card">
<table>
<tr><th>技术路线</th><th>代表企业</th><th>原油加工量(万吨/年)</th><th>优势</th><th>劣势</th></tr>
<tr><td>炼化一体化(沸腾床+重整+裂解)</td><td>浙石化(荣盛)</td><td>4,000</td><td>产品灵活切换,附加值高</td><td>投资巨大,负债率高</td></tr>
<tr><td>炼化+PTA+聚酯全链</td><td>恒力石化</td><td>2,000</td><td>全产业链协同,成本最优</td><td>PTA产能过剩</td></tr>
<tr><td>文莱海外炼化基地</td><td>恒逸石化</td><td>800+1,400(二期)</td><td>避开国内产能红线,区位优势</td><td>海外运营风险</td></tr>
<tr><td>涤纶长丝寡头</td><td>桐昆/新凤鸣</td><td>—</td><td>规模成本优势突出</td><td>原料受制于PTA</td></tr>
</table>
<p style="margin-top:10px;font-size:13px;color:var(--t2)"><strong>竞争格局:</strong> CR3(荣盛+恒力+恒逸)炼能约6,800万吨,占民营大炼化主导地位。炼能政策上限(10亿吨)锁定存量竞争格局,新进入者门槛极高。</p>
</div>

<div class="section-title">⚖️ 供需格局分析</div>
<div class="sd-grid">
<div class="sd-card supply">
<h4>⚖️ 供给端</h4>
<ul>
<li>产能逼近10亿吨政策上限,新批炼化项目极少</li>
<li>海外炼厂加速退出(2025年全球关停100+万桶/日)</li>
<li>PTA产能过剩,行业开工率70%低位</li>
<li>涤纶长丝寡头格局(CR5>60%),扩产有序</li>
<li>反内卷政策推进,老旧装置淘汰加速</li>
</ul>
</div>
<div class="sd-card demand">
<h4>📈 需求端</h4>
<ul>
<li>纺织服装出口温和复苏(+5-8%增速)</li>
<li>新能源汽车轻量化拉动聚烯烃/工程塑料需求</li>
<li>光伏EVA需求持续高增(2026年+25%)</li>
<li>POE(聚烯烃弹性体)需求爆发(光伏胶膜)</li>
<li>成品油需求接近峰值,化工品转型成关键</li>
</ul>
</div>
</div>

<div class="section-title">🔵 核心公司分析</div>
<div class="card">
<table>
<tr><th>公司(代码)</th><th>赛道</th><th>核心竞争力</th><th>PE(TTM)</th><th>EPS(TTM)</th><th>毛利率</th><th>评分</th></tr>
<tr><td>''' + co("荣盛石化") + '''</td><td>炼化一体化</td><td>浙石化4000万吨全球领先</td>''' + pe_cell("荣盛石化") + '''<td>8.2</td></tr>
<tr><td>''' + co("恒力石化") + '''</td><td>炼化+PTA+聚酯</td><td>全产业链成本优势</td>''' + pe_cell("恒力石化") + '''<td>8.5</td></tr>
<tr><td>''' + co("恒逸石化") + '''</td><td>海外炼化</td><td>文莱基地区位优势</td>''' + pe_cell("恒逸石化") + '''<td>7.5</td></tr>
<tr><td>''' + co("东方盛虹") + '''</td><td>炼化+新材料</td><td>盛虹炼化+EVA/POE布局</td>''' + pe_cell("东方盛虹") + '''<td>6.8</td></tr>
<tr><td>''' + co("桐昆股份") + '''</td><td>涤纶长丝</td><td>产能全国第一+浙石化股权</td>''' + pe_cell("桐昆股份") + '''<td>8.0</td></tr>
</table>
</div>

<div class="section-title">🔵 风险与展望</div>
<div class="grid3">
<div class="card"><h3 style="color:var(--red)">⚠️ 短期风险</h3><ul><li>油价地缘政治冲高(突破90美元压制利润)</li><li>PTA产能过剩价差收窄</li><li>中东局势引发原料供应中断</li><li>成品油消费税改革不确定性</li></ul></div>
<div class="card"><h3 style="color:var(--gold)">📈 中期趋势</h3><ul><li>炼能红线利好存量产能估值重估</li><li>炼化向化工品转型(减油增化)</li><li>海外成品油市场结构性短缺持续</li><li>2027-2028年炼化景气周期上行</li></ul></div>
<div class="card"><h3 style="color:var(--cyan)">🔮 长期展望</h3><ul><li>2028年炼能达峰10亿吨后开启存量博弈</li><li>化工品占总产出比例从40%升至60%+</li><li>废塑料化学回收成为炼化新赛道</li><li>碳关税推动炼化低碳化改造(2030目标降碳30%)</li></ul></div>
</div>
</div>
'''

# ====== PANEL: 煤化工 ======
panel_coalchem = '''
<div class="panel" id="panel-coalchem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:20px">⛏️ 煤化工 / 基础化工</h2>

<div class="section-title">🔵 一、产业定位与重要性</div>
<div class="card">
<p>中国<b>"富煤贫油少气"</b>的资源禀赋决定了煤化工在能源化工安全中的战略地位。煤化工涵盖煤制烯烃(CTO/MTO)、煤制乙二醇、煤制尿素、煤制甲醇、煤焦化等路线,是保障基础化工品供应安全的<b>国家战略产业</b>。2026年煤价中枢下行+油价回升,<b>煤化工成本优势显著扩大</b>。</p>
<div class="insight-box"><h5>📖 研报深度洞察</h5><p>中信建投2026中期策略:煤化工成本优势显著,尿素内外价差扩大(国内出厂1,800元/吨 vs 国际CFR 320美元),西北低成本产能持续释放。宝丰能源预计2026年净利润160亿元,宁东四期+新疆项目打开远期成长空间。(来源:中信建投 2026.06.17)</p></div>
</div>

<div class="section-title">🔵 二、市场体量与用量</div>
<div class="card">
<table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>煤制烯烃产能</td><td>约1,700万吨/年</td><td>隆众资讯 2025</td></tr>
<tr><td>煤制乙二醇产能</td><td>约1,100万吨/年</td><td>CCF 2025</td></tr>
<tr><td>煤制尿素产能</td><td>约3,500万吨/年(占全国60%+)</td><td>氮肥协会 2025</td></tr>
<tr><td>原料煤价格(5500大卡)</td><td>约704元/吨(2025年均,同比-19%)</td><td>煤炭资源网 2025</td></tr>
<tr><td>2026Q1基础化工利润增速</td><td>同比+36.8%</td><td>Wind 2026Q1</td></tr>
<tr><td>煤制烯烃成本优势(vs油制)</td><td>低约800-1,200元/吨</td><td>中银国际 2026</td></tr>
</table>
</div>

<div class="section-title">🔵 三、产品价格趋势</div>
<div class="card">
<table>
<tr><th>产品</th><th>单位</th><th>煤制成本</th><th>2026Q1均价</th><th>价差</th><th>趋势</th></tr>
<tr><td>尿素</td><td>元/吨</td><td>1,200-1,400</td><td>1,800-2,000</td><td>400-600</td><td>出口价差扩张</td></tr>
<tr><td>聚烯烃(PE/PP)</td><td>元/吨</td><td>5,500-6,500</td><td>7,500-8,500</td><td>1,500-2,000</td><td>成本优势扩大</td></tr>
<tr><td>甲醇</td><td>元/吨</td><td>1,200-1,500</td><td>2,200-2,500</td><td>700-1,000</td><td>震荡偏强</td></tr>
<tr><td>乙二醇</td><td>元/吨</td><td>3,500-4,000</td><td>4,500-5,000</td><td>500-1,000</td><td>过剩但边际改善</td></tr>
<tr><td>己内酰胺</td><td>元/吨</td><td>9,000-10,000</td><td>12,500-13,500</td><td>2,500-3,500</td><td>需求拉动上行</td></tr>
</table>
</div>

<div class="section-title">🔵 四、技术路线与竞争格局</div>
<div class="card">
<table>
<tr><th>技术路线</th><th>代表企业</th><th>产能规模</th><th>优势</th><th>劣势</th></tr>
<tr><td>DMTO(煤制烯烃)</td><td>宝丰能源</td><td>400万吨烯烃+在建</td><td>成本全国最低,绿氢耦合</td><td>投资大,水资源约束</td></tr>
<tr><td>煤制尿素+柔性联产</td><td>华鲁恒升</td><td>尿素450万吨+</td><td>成本最低,产品灵活切换</td><td>尿素供给宽松</td></tr>
<tr><td>煤制乙二醇+多联产</td><td>卫星化学/华鲁</td><td>—</td><td>多产品联产降风险</td><td>乙二醇过剩</td></tr>
<tr><td>煤焦化+化工品</td><td>鲁西化工</td><td>煤化工多产品</td><td>中化集团平台赋能</td><td>产品多而不强</td></tr>
</table>
</div>

<div class="section-title">⚖️ 供需格局分析</div>
<div class="sd-grid">
<div class="sd-card supply">
<h4>⚖️ 供给端</h4>
<ul>
<li>煤制烯烃新批项目减少,产能增速放缓(年均+5%→+2%)</li>
<li>尿素新增产能西北低成本区域释放</li>
<li>碳达峰考核限制高能耗煤化工项目审批</li>
<li>山东/河南等传统产能面临淘汰压力</li>
<li>煤价中枢下行(704→预计600-650元/吨)</li>
</ul>
</div>
<div class="sd-card demand">
<h4>📈 需求端</h4>
<ul>
<li>农业尿素需求刚性(年增1-2%)</li>
<li>聚烯烃下游汽车/家电/包装需求温和增长</li>
<li>己内酰胺→尼龙6需求景气(高端尼龙国产替代)</li>
<li>DMC(碳酸二甲酯)锂电池电解液溶剂需求高增</li>
<li>出口窗口打开(欧美化肥涨价,内外价差扩大)</li>
</ul>
</div>
</div>

<div class="section-title">🔵 核心公司分析</div>
<div class="card">
<table>
<tr><th>公司(代码)</th><th>赛道</th><th>核心竞争力</th><th>PE(TTM)</th><th>EPS(TTM)</th><th>毛利率</th><th>评分</th></tr>
<tr><td>''' + co("宝丰能源") + '''</td><td>煤制烯烃</td><td>成本全国最低+绿氢</td>''' + pe_cell("宝丰能源") + '''<td>9.0</td></tr>
<tr><td>''' + co("华鲁恒升") + '''</td><td>煤化工多联产</td><td>柔性联产+管理卓越</td>''' + pe_cell("华鲁恒升") + '''<td>8.8</td></tr>
<tr><td>''' + co("卫星化学") + '''</td><td>C2/C3烯烃</td><td>乙烷裂解成本优势</td>''' + pe_cell("卫星化学") + '''<td>8.5</td></tr>
<tr><td>''' + co("鲁西化工") + '''</td><td>煤化工多元</td><td>中化集团平台赋能</td>''' + pe_cell("鲁西化工") + '''<td>7.0</td></tr>
<tr><td>''' + co("东华科技") + '''</td><td>化工工程</td><td>在手订单619亿</td>''' + pe_cell("东华科技") + '''<td>8.3</td></tr>
</table>
</div>

<div class="section-title">🔵 风险与展望</div>
<div class="grid3">
<div class="card"><h3 style="color:var(--red)">⚠️ 短期风险</h3><ul><li>煤价反弹压缩成本优势</li><li>尿素供给宽松价格承压</li><li>碳达峰考核加速小产能淘汰</li><li>乙二醇产能过剩持续</li></ul></div>
<div class="card"><h3 style="color:var(--gold)">📈 中期趋势</h3><ul><li>西北低成本产能替代东部高成本产能</li><li>绿氢+煤化工耦合降碳成趋势</li><li>产品高端化(DMC/尼龙6/POE)</li><li>出口竞争力持续增强</li></ul></div>
<div class="card"><h3 style="color:var(--cyan)">🔮 长期展望</h3><ul><li>2030年煤化工碳排放需达峰</li><li>CCUS技术商业化决定煤化工远期空间</li><li>新疆/内蒙古成煤化工新增长极</li><li>煤化工向新材料平台转型</li></ul></div>
</div>
</div>
'''

# ====== PANEL: 聚氨酯/化纤 ======
panel_polychem = '''
<div class="panel" id="panel-polychem">
<h2 style="color:var(--gold);font-size:24px;margin-bottom:20px">🧪 聚氨酯 / 化纤</h2>

<div class="section-title">🔵 一、产业定位与重要性</div>
<div class="card">
<p>聚氨酯(MDI/TDI)是化工行业中技术壁垒最高、竞争格局最优的细分赛道之一。<b>万华化学</b>全球MDI产能320万吨(全球第一,占比约28%),凭借成本优势和规模效应掌握全球定价权。化纤板块(氨纶/涤纶/粘胶)是纺织服装产业链的核心原料,中国产能占全球60%+。</p>
<div class="insight-box"><h5>📖 研报深度洞察</h5><p>2026年MDI出口同比<b>+43.7%</b>,万华化学全球市占率持续提升。氨纶行业经历3年低迷后,华峰化学规模优势构筑护城河。华峰化学氨纶+己二酸双龙头,PE25.9合理,周期修复弹性大。(来源:中信建投/中银国际 2026.06)</p></div>
</div>

<div class="section-title">🔵 二、市场体量与用量</div>
<div class="card">
<table>
<tr><th>指标</th><th>数据</th><th>来源</th></tr>
<tr><td>全球MDI产能</td><td>约1,100万吨/年</td><td>万华化学年报 2025</td></tr>
<tr><td>万华MDI全球市占率</td><td>约28%(320万吨)</td><td>万华化学 2025</td></tr>
<tr><td>中国MDI出口增速</td><td>同比+43.7%</td><td>海关总署 2026Q1</td></tr>
<tr><td>中国氨纶产能</td><td>约120万吨/年</td><td>CCF 2025</td></tr>
<tr><td>MDI价格(聚合MDI)</td><td>约16,000-18,000元/吨</td><td>天天化工 2026.06</td></tr>
<tr><td>氨纶价格(40D)</td><td>约28,000-30,000元/吨</td><td>CCF 2026.06</td></tr>
</table>
</div>

<div class="section-title">🔵 三、产品零件/材料组成及价格趋势</div>
<div class="card">
<table>
<tr><th>产品</th><th>单位</th><th>2025均价</th><th>2026Q1均价</th><th>同比变化</th><th>关键趋势</th></tr>
<tr><td>聚合MDI</td><td>元/吨</td><td>15,500</td><td>17,200</td><td>+11%</td><td>出口拉动+供给收缩</td></tr>
<tr><td>纯MDI</td><td>元/吨</td><td>18,000</td><td>20,500</td><td>+14%</td><td>下游氨纶/TPU需求回暖</td></tr>
<tr><td>氨纶40D</td><td>元/吨</td><td>27,000</td><td>29,000</td><td>+7%</td><td>底部企稳回升</td></tr>
<tr><td>己二酸</td><td>元/吨</td><td>8,500</td><td>9,800</td><td>+15%</td><td>需求回暖+供给有序</td></tr>
<tr><td>涤纶POY</td><td>元/吨</td><td>7,500</td><td>8,100</td><td>+8%</td><td>纺织出口复苏</td></tr>
</table>
</div>

<div class="section-title">🔵 四、技术路线与竞争格局</div>
<div class="card">
<table>
<tr><th>领域</th><th>技术路线</th><th>代表企业</th><th>全球产能</th><th>竞争格局</th></tr>
<tr><td>MDI</td><td>光气化法(苯胺→MDA→MDI)</td><td>万华化学</td><td>320万吨</td><td>全球CR5>85%,寡头垄断</td></tr>
<tr><td>TDI</td><td>光气化法(甲苯二胺→TDI)</td><td>万华化学/沧州大化</td><td>全球350万吨</td><td>CR3>65%</td></tr>
<tr><td>氨纶</td><td>干法纺丝</td><td>华峰化学/新乡化纤</td><td>全国120万吨</td><td>CR5>55%,华峰第一</td></tr>
<tr><td>涤纶长丝</td><td>熔体直纺</td><td>桐昆/新凤鸣</td><td>全国5,500万吨</td><td>CR5>60%寡头格局</td></tr>
</table>
</div>

<div class="section-title">⚖️ 供需格局分析</div>
<div class="sd-grid">
<div class="sd-card supply">
<h4>⚖️ 供给端</h4>
<ul>
<li>MDI全球2027年前无大型新增产能</li>
<li>TDI欧洲产能加速退出(巴斯夫关停)</li>
<li>氨纶供给充裕但成本曲线分化(华峰最低)</li>
<li>涤纶长丝寡头有序扩产</li>
<li>万华福建/宁夏MDI技改扩能(增量可控)</li>
</ul>
</div>
<div class="sd-card demand">
<h4>📈 需求端</h4>
<ul>
<li>MDI出口同比+43.7%(海外供给缺口)</li>
<li>建筑保温(聚氨酯硬泡)需求稳健</li>
<li>氨纶运动服饰+医疗需求增长</li>
<li>涤纶纺织出口温和复苏(+5-8%)</li>
<li>TPU/水性聚氨酯新材料需求高增</li>
</ul>
</div>
</div>

<div class="section-title">🔵 核心公司分析</div>
<div class="card">
<table>
<tr><th>公司(代码)</th><th>赛道</th><th>核心竞争力</th><th>PE(TTM)</th><th>EPS(TTM)</th><th>毛利率</th><th>评分</th></tr>
<tr><td>''' + co("万华化学") + '''</td><td>MDI/MDI全球龙头</td><td>全球产能第一+成本优势</td>''' + pe_cell("万华化学") + '''<td>9.5</td></tr>
<tr><td>''' + co("华峰化学") + '''</td><td>氨纶+己二酸</td><td>氨纶产能全国第一</td>''' + pe_cell("华峰化学") + '''<td>7.8</td></tr>
<tr><td>''' + co("桐昆股份") + '''</td><td>涤纶长丝</td><td>产能全国第一+浙石化股权</td>''' + pe_cell("桐昆股份") + '''<td>8.0</td></tr>
</table>
</div>

<div class="section-title">🔵 风险与展望</div>
<div class="grid3">
<div class="card"><h3 style="color:var(--red)">⚠️ 短期风险</h3><ul><li>MDI价格季节性波动</li><li>氨纶产能过剩压制价格</li><li>纺织出口受贸易摩擦影响</li><li>原材料纯苯/煤炭价格上涨</li></ul></div>
<div class="card"><h3 style="color:var(--gold)">📈 中期趋势</h3><ul><li>万华MDI全球市占率向30%+迈进</li><li>氨纶行业整合加速,落后产能退出</li><li>聚氨酯新材料(TPU/水性)成为增长极</li><li>海外MDI产能退出持续利好中国出口</li></ul></div>
<div class="card"><h3 style="color:var(--cyan)">🔮 长期展望</h3><ul><li>2028年万华MDI产能400万吨(全球35%+)</li><li>生物基聚氨酯/可降解材料打开新市场</li><li>聚氨酯复合材料在风电/汽车轻量化放量</li><li>化学法回收聚氨酯技术2030年商业化</li></ul></div>
</div>
</div>
'''

# I'll continue with the remaining panels. Let me create the full generator now.
# Due to size, let me write the remaining panels in a compact but complete form.

print("Building HTML sections...")
print("Petrochem panel done. Continuing with remaining panels...")
'''

The HTML is getting very large. Let me switch to writing a more comprehensive Python generator that builds all panels programmatically. This will be more manageable.

Let me write a complete Python script that generates the entire HTML file. This approach will be more reliable and maintainable.
'''

# Continue building panels...
