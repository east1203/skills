
const companyData = {};
companyData["600111"] = {"name": "北方稀土", "code": "600111", "price": "35.72", "chg": "-0.31%", "pe": "29.6", "pe26": "24.1x", "pb": "4.64", "mcap": "1,291亿", "q3": "+161.1%", "eps": "1.48", "target": "42", "upside": "+17.6%", "rating": "买入", "advice": "政策+配额双龙头，Q3利润翻倍；技术面刚站上MA60，等回踩或放量突破确认。", "pros": ["2026配额18.87万吨，占全国66.2%", "Q3归母15.9亿，同比+161%", "高盛上调2027全球镨钕缺口至6900吨"], "cons": ["PE(TTM)29.6x，不便宜", "12/2放量滞涨，短线获利盘", "稀土价格若回落，业绩弹性逆转"], "cats": ["12/14-15 G20", "2027/1/10管制暂停到期", "2027Q1配额与价格"]};
companyData["600549"] = {"name": "厦门钨业", "code": "600549", "price": "36.19", "chg": "-3.67%", "pe": "15.3", "pe26": "13.0x", "pb": "3.02", "mcap": "575亿", "q3": "+27.4%", "eps": "2.79", "target": "44", "upside": "+21.6%", "rating": "买入", "advice": "钨价历史高位、估值板块最低；股价距6月高点-62%，是“价格在高位、股价在低位”的最大预期差。等回踩MA20。", "pros": ["钨精矿39.5万/吨，30日+13%", "9M归母+81.9%，Q3+27.4%", "PE 13x，钨板块最低"], "cons": ["股价距6月高点-62.6%", "Q3环比走弱、计提减值", "钨价高位波动"], "cats": ["钨出口管制/对日零出口", "2027钨配额", "Q4业绩与价格"]};
companyData["000657"] = {"name": "中钨高新", "code": "000657", "price": "39.23", "chg": "-3.52%", "pe": "26.7", "pe26": "21.3x", "pb": "7.29", "mcap": "894亿", "q3": "+148.8%", "eps": "1.84", "target": "46", "upside": "+17.3%", "rating": "增持", "advice": "硬质合金全球第一+PCB钻针AI需求，Q3利润+149%；但距MA60 -15%，趋势未修复，等突破43.2确认。", "pros": ["Q3归母9.0亿，同比+149%", "硬质合金产量全球第一", "PCB钻针受益AI服务器"], "cons": ["距MA60 -15.2%，趋势未修复", "2026年14个涨停，波动极大", "PB 7.3x，估值不低"], "cats": ["PCB钻针扩产", "钨价与矿山注入", "Q4业绩"]};
companyData["300748"] = {"name": "金力永磁", "code": "300748", "price": "25.30", "chg": "-3.44%", "pe": "36.8", "pe26": "30.9x", "pb": "4.78", "mcap": "349亿", "q3": "+41.6%", "eps": "0.82", "target": "31", "upside": "+22.5%", "rating": "增持", "advice": "磁材龙头+机器人期权，Q3+42%；今日放量下跌3.4%，等回踩MA20/MA60再买。", "pros": ["Q3归母3.0亿，同比+42%", "人形机器人磁材送样/小批量", "出口许可与海外布局"], "cons": ["今日放量下跌3.4%", "机器人收入占比仍低", "稀土价格传导滞后"], "cats": ["人形机器人放量", "稀土价格", "海外客户订单"]};
companyData["688012"] = {"name": "中微公司", "code": "688012", "price": "279.88", "chg": "+1.43%", "pe": "53.2", "pe26": "53.5x", "pb": "8.54", "mcap": "2,681亿", "q3": "+159.0%", "eps": "5.23", "target": "330", "upside": "+17.9%", "rating": "增持", "advice": "刻蚀龙头，订单排至2027H1，Q3净利+159%；短期+36%超买，等回踩255-265或突破286.3。", "pros": ["Q3归母13.1亿，同比+159%", "订单能见度超80周", "平台化：刻蚀+薄膜+CMP"], "cons": ["PE 53x，估值高", "股价距高点-47%", "20日+36%，短线超买"], "cats": ["新签订单", "90:1刻蚀入市", "国产化率提升"]};
companyData["688019"] = {"name": "安集科技", "code": "688019", "price": "240.10", "chg": "+1.09%", "pe": "35.4", "pe26": "33.1x", "pb": "9.50", "mcap": "548亿", "q3": "+261.9%", "eps": "7.25", "target": "270", "upside": "+12.5%", "rating": "增持", "advice": "CMP抛光液龙头，3+1平台放量，Q3扣非+60%；趋势最强但BOLL 95%分位，等回踩216-224。", "pros": ["Q3扣非+60%，主业扎实", "CMP抛光液市占率提升", "功能性湿电子化学品放量"], "cons": ["归母含非经常性收益", "BOLL 95%分位，超买", "PE 33x，空间有限"], "cats": ["先进制程放量", "湿电子化学品", "国产替代"]};
companyData["600760"] = {"name": "中航沈飞", "code": "600760", "price": "45.73", "chg": "-0.85%", "pe": "41.0", "pe26": "—", "pb": "5.41", "mcap": "1,296亿", "q3": "+137.4%", "eps": "—", "target": "52", "upside": "+13.7%", "rating": "增持", "advice": "军工底部期权：估值分位低、机构低配，Q3净利+137%；航展12/7-13是近期催化，等放量突破46.5。", "pros": ["Q3归母5.3亿，同比+137%", "歼-35/军贸期权", "军工PE 2.23%历史分位"], "cons": ["9M归母-26%", "订单恢复待验证", "航展利好兑现风险"], "cats": ["珠海航展12/7-13", "十五五首批订单", "2027建军百年"]};
companyData["000831"] = {"name": "中国稀土", "code": "000831", "price": "44.95", "chg": "+3.36%", "pe": "122.8", "pe26": "97.7x", "pb": "9.17", "mcap": "477亿", "q3": "+461.7%", "eps": "0.46", "target": "50", "upside": "+11.2%", "rating": "观察", "advice": "中重稀土纯度最高、政策弹性最大，但PE 98x，只做主题，不进入20万核心。", "pros": ["中重稀土配额占全国95%以上", "Q3归母+462%", "出口管制弹性最大"], "cons": ["2026E PE 97.7x", "市值小、波动大", "J>100，短线超买"], "cats": ["稀土新政", "G20会晤", "2027配额"]};
companyData["600392"] = {"name": "盛和资源", "code": "600392", "price": "16.33", "chg": "+5.29%", "pe": "24.3", "pe26": "—", "pb": "2.24", "mcap": "286亿", "q3": "-41.8%", "eps": "—", "target": "18", "upside": "+10.2%", "rating": "观察", "advice": "Q3利润环比走弱，股价靠主题拉动；等Q4价格传导确认，不追放量滞涨。", "pros": ["海外矿+冶炼一体化", "9M归母+42.9%", "PE 24x"], "cons": ["Q3归母-41.8%", "12/2放量滞涨", "海外矿政策风险"], "cats": ["稀土价格", "缅甸矿", "出口许可"]};
companyData["600301"] = {"name": "华锡有色", "code": "600301", "price": "44.67", "chg": "-0.49%", "pe": "23.9", "pe26": "≈21x", "pb": "5.20", "mcap": "283亿", "q3": "+202.1%", "eps": "—", "target": "52", "upside": "+16.4%", "rating": "增持", "advice": "锡/锑/铟Q3爆发，MA5/10/20粘合，等突破46.3放量再买；不提前埋伏。", "pros": ["Q3归母+202%", "锑价反弹、锡价探底回升", "小市值弹性"], "cons": ["均线粘合方向不确定", "锑价同比仍低", "流动性一般"], "cats": ["锑出口", "锡价", "三季报"]};
companyData["002428"] = {"name": "云南锗业", "code": "002428", "price": "75.55", "chg": "+2.90%", "pe": "277.2", "pe26": "148x", "pb": "30.27", "mcap": "493亿", "q3": "扭亏", "eps": "0.51", "target": "80", "upside": "+5.9%", "rating": "回避", "advice": "锗/磷化铟逻辑真实，但PE 148x、24个涨停，纯情绪，不配置。", "pros": ["锗产销量全国第一", "磷化铟受益AI光模块", "Q3营收+135%"], "cons": ["PE 148x、PB 30x", "24个涨停后波动极大", "业绩基数低"], "cats": ["锗出口管制", "磷化铟", "光模块"]};
companyData["002155"] = {"name": "湖南黄金", "code": "002155", "price": "17.75", "chg": "0.00%", "pe": "17.1", "pe26": "17.8x", "pb": "3.15", "mcap": "277亿", "q3": "-45.4%", "eps": "1.00", "target": "19", "upside": "+7.0%", "rating": "回避", "advice": "Q3金/锑价格与产量双弱，等锑价与金价共振，暂不配置。", "pros": ["金锑双资源", "PE 17x", "万古矿区资产注入"], "cons": ["Q3归母-45%", "金价调整", "低于MA20/60"], "cats": ["锑价", "金价", "资产注入"]};
companyData["002371"] = {"name": "北方华创", "code": "002371", "price": "566.40", "chg": "+0.41%", "pe": "71.3", "pe26": "56.6x", "pb": "9.64", "mcap": "4,123亿", "q3": "+5.2%", "eps": "10.00", "target": "620", "upside": "+9.5%", "rating": "增持", "advice": "平台化龙头，在手订单约850亿但Q3交付受限；等回踩540-552，不追高。", "pros": ["在手订单约850亿（未披露）", "七大类设备平台", "国产化率提升"], "cons": ["Q3营收仅+1.3%", "PE 56x", "实体清单/维保限制风险"], "cats": ["订单交付", "芯源微整合", "国产化"]};
companyData["688072"] = {"name": "拓荆科技", "code": "688072", "price": "592.97", "chg": "+0.95%", "pe": "61.9", "pe26": "62.4x", "pb": "12.54", "mcap": "1,732亿", "q3": "+135.4%", "eps": "9.50", "target": "650", "upside": "+9.6%", "rating": "增持", "advice": "薄膜沉积/混合键合，Q3利润+135%，但距MA20 14%，等回踩再买。", "pros": ["混合键合新品通过验证", "Q3归母+135%", "先进制程放量"], "cons": ["Q3营收仅+1.8%", "PE 62x", "短期超买"], "cats": ["混合键合", "先进封装", "新签订单"]};
companyData["688361"] = {"name": "中科飞测", "code": "688361", "price": "293.36", "chg": "+5.15%", "pe": "亏损", "pe26": "587x", "pb": "20.15", "mcap": "1,033亿", "q3": "+783.7%", "eps": "0.50", "target": "300", "upside": "+2.3%", "rating": "回避", "advice": "检量测国产化逻辑好，但PE 587x、盈利刚拐点，纯主题，不配置。", "pros": ["明暗场设备批量销售", "Q3扭亏", "国产检量测稀缺"], "cons": ["PE 587x", "盈利薄", "波动大"], "cats": ["先进制程", "海外布局", "订单"]};
companyData["300666"] = {"name": "江丰电子", "code": "300666", "price": "228.55", "chg": "+1.83%", "pe": "69.3", "pe26": "—", "pb": "8.32", "mcap": "631亿", "q3": "+83.2%", "eps": "—", "target": "245", "upside": "+7.2%", "rating": "观察", "advice": "靶材/零部件，Q3+83%，但PE 69x，等回踩205再考虑。", "pros": ["Q3归母+83%", "靶材国产化", "零部件平台"], "cons": ["PE 69x", "20日+48%", "客户集中"], "cats": ["靶材", "零部件", "半导体资本开支"]};
companyData["600536"] = {"name": "中国软件", "code": "600536", "price": "29.85", "chg": "+3.18%", "pe": "966.9", "pe26": "—", "pb": "7.81", "mcap": "279亿", "q3": "—", "eps": "—", "target": "30", "upside": "+0.5%", "rating": "回避", "advice": "信创主题，PE 967x，估值极端，不配置；只做情绪观察。", "pros": ["信创龙头", "政策催化", "今日+3.2%"], "cons": ["PE 967x", "盈利薄弱", "主题脉冲"], "cats": ["信创", "国产OS", "政策"]};
companyData["600547"] = {"name": "山东黄金", "code": "600547", "price": "24.10", "chg": "-1.23%", "pe": "28.0", "pe26": "—", "pb": "3.47", "mcap": "1,111亿", "q3": "-131.6%", "eps": "—", "target": "25", "upside": "+3.7%", "rating": "回避", "advice": "Q3亏损3.6亿，金价调整，等金价企稳；暂不配置。", "pros": ["黄金龙头", "资源量", "避险属性"], "cons": ["Q3亏损", "金价调整", "低于MA20/60"], "cats": ["金价", "美联储", "地缘"]};
companyData["600598"] = {"name": "北大荒", "code": "600598", "price": "13.00", "chg": "-0.23%", "pe": "-55.1", "pe26": "—", "pb": "3.40", "mcap": "231亿", "q3": "-17.4%", "eps": "—", "target": "13", "upside": "0.0%", "rating": "回避", "advice": "9M亏损2.3亿，农业题材只做事件，不配置。", "pros": ["土地资源", "粮食安全", "政策题材"], "cons": ["9M亏损2.3亿", "Q3-17.4%", "无趋势"], "cats": ["大豆/粮食", "土地", "政策"]};
companyData["601919"] = {"name": "中远海控", "code": "601919", "price": "18.00", "chg": "+1.35%", "pe": "8.0", "pe26": "6.6x", "pb": "1.13", "mcap": "2,739亿", "q3": "+80.7%", "eps": "2.72", "target": "20", "upside": "+11.1%", "rating": "观察", "advice": "PE 8x、Q3+81%，但EPS27预期下降、贸易战升级受损；只做缓和/抢出口情景。", "pros": ["PE 8x", "Q3归母+81%", "高分红"], "cons": ["周期顶", "EPS27预期下降", "贸易战风险"], "cats": ["关税缓和", "运价", "分红"]};
const SCATTER = [["北方稀土", 0.2, -12.1, "metal"], ["中国稀土", -8.7, -28.4, "metal"], ["厦门钨业", 5.9, -32.4, "metal"], ["中钨高新", 10.0, -40.4, "metal"], ["金力永磁", 8.4, -5.3, "metal"], ["中微公司", 36.0, -22.7, "semi"], ["安集科技", 31.9, 0.5, "semi"], ["拓荆科技", 45.9, -12.5, "semi"], ["中航沈飞", -7.6, -2.5, "mil"], ["中远海控", 1.1, 8.6, "ship"], ["上证指数", 1.6, -8.0, "idx"]];
const DRAWDOWN = [["中钨高新", -65.6, "metal"], ["厦门钨业", -62.5, "metal"], ["盛和资源", -52.3, "metal"], ["中微公司", -44.0, "semi"], ["北方华创", -41.4, "semi"], ["北方稀土", -34.0, "metal"], ["安集科技", -34.4, "semi"], ["中航沈飞", -8.2, "mil"], ["中远海控", -1.1, "ship"]];
const ALLOC = [["战略金属", 9.0, "metal"], ["半导体", 5.4, "semi"], ["军工", 2.2, "mil"], ["黄金", 1.0, "gold"], ["现金", 2.4, "cash"]];
const COLOR_MAP = {metal:'--gold', semi:'--accent', mil:'--accent2', ship:'--down', idx:'--tm', gold:'--gold', cash:'--bd2'};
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
      label:{formatter:'{b}\n{d}%',color:cvar('--t2'),fontSize:11},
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
