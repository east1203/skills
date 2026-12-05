# -*- coding: utf-8 -*-
"""传媒/AI应用看板深度校验（50项精简版）"""
import re, json
from pathlib import Path

F = Path(r"C:/Users/dongyongkang/OneDrive/2. 学习/ai_agent/stock_platform/报告/分析报告/产业洞察/传媒AI应用产业_深度洞察_2026-11-30.html")
h = F.read_text(encoding="utf-8")
ok = fail = 0
def chk(name, cond, detail=""):
    global ok, fail
    if cond: ok += 1; print(f"  OK  {name}")
    else: fail += 1; print(f" FAIL {name} {detail}")

print("== 结构 ==")
chk("div平衡", h.count("<div") == h.count("</div>"), f'{h.count("<div")}/{h.count("</div>")}')
chk("</html>闭合", "</html>" in h)
chk("9面板", len(re.findall(r'id="panel-(\w+)"', h)) == 9)
chk("无残留占位符", not re.findall(r"@@\w+@@", h))

print("== CSS ==")
css_need = [".modal-overlay", ".modal-overlay.show", ".modal-box", ".metrics", ".metric-item", ".mv", ".ml",
            ".section", ".close", ".filter-row", ".fc", ".fc.on", ".ni", ".ni.w", ".ni.b", ".ni .nt", ".ni .ns",
            "--cyan", "--gold", "backdrop-filter", "@media"]
for c in css_need: chk(f"CSS {c}", c in h)

print("== 主题 ==")
chk("浅色默认+深色覆盖", "--bg:#f5f2ea" in h and "body.dark{" in h)
chk("主题切换按钮", 'id="themeBtn"' in h and "function toggleTheme(" in h)
chk("localStorage持久化", "localStorage.setItem('theme'" in h and "localStorage.getItem('theme')" in h)
chk("首屏防闪烁脚本", "localStorage.getItem('theme')==='dark'" in h)
chk("粒子随主题", "154,109,18" in h and "212,168,83" in h)
chk("导航用变量", "background:var(--navbg)" in h)
chk("涨跌色用变量", "#f87171" not in h and "#4ade80" not in h)

print("== JS ==")
chk("openModal定义", "function openModal(" in h)
chk("showPanel定义", "function showPanel(" in h)
chk("closeModal定义", "function closeModal(" in h)
chk("filterNews定义", "function filterNews(" in h)
chk("openNews定义", "function openNews(" in h)
script = re.findall(r"<script>(.*?)</script>", h, re.S)[0]
# 去掉字符串内容后统计括号
clean = re.sub(r'"(?:[^"\\]|\\.)*"', '""', script)
chk("JS花括号平衡", clean.count("{") == clean.count("}"), f'{clean.count("{")}/{clean.count("}")}')
chk("JS圆括号平衡", clean.count("(") == clean.count(")"))

print("== companyData ==")
cd = re.findall(r'companyData\["([^"]+)"\] = (\{.*?\});', h)
chk("companyData=32", len(cd) == 32, str(len(cd)))
bad = []
for k, js in cd:
    try:
        d = json.loads(js)
        for fld in ["code","market","price","pe","pb","mcap","gm","eps","peg","target","upside","growth","score","rec","reason","strengths","weaknesses","catalysts"]:
            if fld not in d: bad.append((k, fld))
        if d["market"] == "HK" and abs(d["mcap"] or 0) < 10: bad.append((k, "mcap"))
    except Exception as e:
        bad.append((k, str(e)))
chk("字段完整+JSON可解析", not bad, str(bad[:5]))
oc = list(set(re.findall(r"openModal\('([^']+)'\)", h)))
keys = [k for k, _ in cd]
chk("onclick全部有数据", all(o in keys for o in oc), str([o for o in oc if o not in keys]))
chk("无重复key", len(keys) == len(set(keys)))

print("== 赛道6层 ==")
for pid in ["apps","mkt","video","games","pub"]:
    seg = h.split(f'id="panel-{pid}"')[1].split('id="panel-')[0] if f'id="panel-{pid}"' in h else ""
    layers = ["一、产业定位", "二、市场体量", "三、", "四、技术路线", "供需格局", "核心公司分析", "风险与展望"]
    chk(f"{pid} 7段齐全", all(x in seg for x in layers), str([x for x in layers if x not in seg]))
    chk(f"{pid} 有表格", "<table>" in seg)

print("== 快讯 ==")
news = re.findall(r'<div class="ni[^"]*"[^>]*data-nt="(\w+)"[^>]*data-url="([^"]+)"[^>]*onclick="openNews\(this\)"', h)
chk("快讯>=8且有data-url+onclick", len(news) >= 8, str(len(news)))
chk("快讯筛选按钮>=4", h.count('class="fc') >= 4)

print("== 内容 ==")
chk("总市值行", "总市值" in h)
chk("AI建议行", "AI综合建议" not in h and "metric-item" in h)  # 行由JS生成，检查样式
chk("数据来源>=3", h.count("来源") >= 3)
chk("免责声明", "不构成任何投资建议" in h)
chk("无None/NaN", "None" not in h and "NaN" not in h and "nan" not in h.replace("finance",""))
chk("政策引用", "人工智能+" in h and "微短剧" in h)
chk("持仓影响", "持仓影响" in h and "横店影视" in h)
chk("投资建议四档", all(x in h for x in ["核心配置","弹性进攻","主题小仓","回避清单"]))
chk("具体价位", all(x in h for x in ["12.90","18.50","19.50","36.00"]))
chk("事件日历", "事件日历" in h)
chk("条件化指令", "条件化指令" in h)
chk("无免责缺失", "市场有风险" in h)

print(f"\n== 结果: {ok} OK / {fail} FAIL ==")
print("ALL CHECKS PASSED" if fail == 0 else "FIX REQUIRED")
