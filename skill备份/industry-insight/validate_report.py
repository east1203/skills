# -*- coding: utf-8 -*-
"""产业洞察报告自动校验器 — 生成后必须运行"""
import re, json, sys, io
from pathlib import Path
from collections import Counter

def validate(filepath: str) -> dict:
    """返回 {pass: bool, errors: [str], warnings: [str], stats: dict}"""
    errors = []
    warnings = []
    path = Path(filepath)
    if not path.exists():
        return {"pass": False, "errors": ["文件不存在"], "warnings": [], "stats": {}}

    html = path.read_text("utf-8")
    stats = {"size_kb": path.stat().st_size / 1024}

    # ======== 1. HTML 结构 ========
    div_open = len(re.findall(r'<div\b', html))
    div_close = len(re.findall(r'</div>', html))
    stats["div_balance"] = f"{div_open}/{div_close}"
    if div_open != div_close:
        errors.append(f"❌ <div>不平衡: open={div_open} close={div_close} 差{div_open-div_close}")

    if not html.strip().endswith("</html>"):
        errors.append("❌ 文件不以 </html> 结尾")

    # 面板检查
    panels = re.findall(r'id="(panel-[^"]+)"', html)
    stats["panels"] = len(panels)
    required_panels = ["panel-home", "panel-overview", "panel-news24h"]
    for rp in required_panels:
        if rp not in panels:
            errors.append(f"❌ 缺少必需面板: {rp}")

    # ======== 2. CSS / 样式 ========
    if ":root" not in html:
        errors.append("❌ 缺少CSS :root变量定义")
    if "backdrop-filter" not in html:
        warnings.append("⚠️ 未使用backdrop-filter(导航栏模糊效果)")
    if "@media" not in html:
        warnings.append("⚠️ 缺少响应式 @media 查询(移动端适配)")

    # ======== 3. JavaScript 语法 ========
    js_match = re.search(r"<script>(.+?)</script>", html, re.DOTALL)
    if not js_match:
        errors.append("❌ 缺少 <script> 块")
    else:
        js = js_match.group(1)
        stats["js_size"] = len(js)

        # 括号深度
        depth = 0
        for ch in js:
            if ch == "{":
                depth += 1
            if ch == "}":
                depth -= 1
        stats["js_brace_depth"] = depth
        if depth != 0:
            errors.append(f"❌ JS括号不平衡, 最终深度={depth} (应为0)")

        # 关键函数存在
        for fn in ["openModal", "showPanel", "filterNews", "closeModal"]:
            if f"function {fn}" not in js:
                errors.append(f"❌ 缺少JS函数: {fn}")

        # 关键变量定义存在
        for var in ["companyData", "var strengths", "var weaknesses", "var catalysts"]:
            if var not in js:
                if var == "var strengths":
                    errors.append(f"❌ 缺少变量定义: {var} — openModal中strengths未定义会导致ReferenceError")
                else:
                    errors.append(f"❌ 缺少变量定义: {var}")

        # 新闻点击事件存在
        if "data-url" in html:
            if "addEventListener('click'" not in js and ".addEventListener('click'" not in js:
                if "window.open" not in js:
                    errors.append("❌ 新闻卡片有data-url但无点击跳转JS")

    # ======== 4. companyData 完整性 ========
    co_match = re.search(r"const companyData = \{(.+?)\};", html, re.DOTALL)
    if co_match:
        co_block = co_match.group(1)
        co_keys = re.findall(r'"([^"]+)":\{', co_block)
        stats["companies"] = len(co_keys)

        # 检查重复字段
        for key in ["mcap", "rec", "reason"]:
            count = co_block.count(f'{key}:')
            expected = len(co_keys)
            if count > expected:
                errors.append(f"❌ companyData中'{key}'字段重复: {count}次(应为{expected}次)")

        # 检查必需字段
        first_entry = co_block.split('}",')[0] + '}'
        required_fields = ["code", "price", "pe", "pb", "mcap", "gm", "eps", "peg",
                           "target", "upside", "rec", "reason", "strengths", "weaknesses", "catalysts"]
        missing = [f for f in required_fields if f"{f}:" not in first_entry]
        if missing:
            errors.append(f"❌ 首个公司数据缺少字段: {missing}")

        # mcap必须使用Field[45]
        if "mcap:" in co_block:
            mcap_vals = re.findall(r"mcap:(\d+)", co_block)
            small_mcaps = [int(v) for v in mcap_vals if int(v) < 50]
            if small_mcaps:
                errors.append(f"❌ 存在异常低的市值({small_mcaps}亿) — 可能误用了Field[44]而非Field[45]")

        # 双逗号检查
        if ",," in co_block:
            errors.append("❌ companyData中存在双逗号(语法错误)")

    else:
        errors.append("❌ 缺少 companyData 对象")

    # ======== 5. 公司 onclick 匹配 ========
    onclick_cos = set(re.findall(r"openModal\('([^']+)'\)", html))
    stats["onclick_count"] = len(onclick_cos)
    if co_match:
        co_keys_set = set(co_keys)
        missing_in_data = onclick_cos - co_keys_set
        missing_in_onclick = co_keys_set - onclick_cos
        if missing_in_data:
            errors.append(f"❌ onclick引用但companyData中不存在: {missing_in_data}")
        if missing_in_onclick:
            warnings.append(f"⚠️ companyData存在但无onclick引用: {missing_in_onclick}")

    # ======== 6. 弹窗系统 ========
    if "modal-overlay" not in html:
        errors.append("❌ 缺少弹窗蒙层 .modal-overlay")
    if "modal-close" not in html:
        errors.append("❌ 缺少弹窗关闭按钮")

    # 检查AI建议行
    if "AI综合建议" not in html and "grid-column:1/-1" not in html:
        warnings.append("⚠️ 弹窗中未找到AI综合建议行(应为通栏高亮)")

    # ======== 7. 24h快讯面板 ========
    news_count = len(re.findall(r'class="ni\b', html))
    stats["news_items"] = news_count
    if news_count < 5:
        warnings.append(f"⚠️ 快讯条目仅{news_count}条(建议≥8条)")
    if "filterNews" in html and "data-nt" not in html:
        errors.append("❌ 快讯筛选函数存在但缺少data-nt属性")

    # ======== 8. 赛道面板内容 ========
    # Special panels that don't follow the 5-layer analysis structure
    SPECIAL_PANELS = {
        "panel-inventory": "库存全景面板(自有结构)",
        "panel-gold": "黄金面板(金融属性,非工业技术路线)",
    }
    for panel_id in panels:
        if panel_id in ("panel-home", "panel-overview", "panel-news24h"):
            continue
        if panel_id in SPECIAL_PANELS:
            continue
        # 找到该面板的HTML
        panel_start = html.find(f'id="{panel_id}"')
        next_panel_pos = 999999
        for p in panels:
            pos = html.find(f'id="{p}"', panel_start + 1)
            if pos > 0 and pos < next_panel_pos:
                next_panel_pos = pos
        panel_html = html[panel_start:next_panel_pos]

        # 检查5层分析
        checks = {
            "一、产业定位": "产业定位与重要性",
            "二、市场体量": "市场体量与用量",
            "三、技术方向": "技术方向与路线图",
            "四、核心公司": "核心公司深度分析",
            "供需格局": "供需格局分析",
            "风险与展望": "风险与展望",
        }
        for label, desc in checks.items():
            if label not in panel_html:
                errors.append(f"❌ {panel_id}: 缺少「{desc}」分析")

    # ======== 9. 库存面板（如存在） ========
    if "panel-inventory" in panels:
        inv_start = html.find('id="panel-inventory"')
        inv_end = html.find('id="panel-rareearth"', inv_start)
        if inv_end < 0:
            inv_end = html.find('id="panel-news24h"', inv_start)
        inv_html = html[inv_start:inv_end] if inv_end > 0 else ""

        if "LME" not in inv_html:
            errors.append("❌ 库存面板缺少LME库存数据")
        if "SHFE" not in inv_html and "上期所" not in inv_html:
            errors.append("❌ 库存面板缺少SHFE库存数据")
        if "社会库存" not in inv_html and "SMM" not in inv_html:
            warnings.append("⚠️ 库存面板缺少社会库存数据")

    # ======== 10. 数据源引用 ========
    sources = ["东方财富", "财联社", "Mysteel", "SMM", "LME"]
    cited = [s for s in sources if s in html]
    stats["sources_cited"] = len(cited)
    if len(cited) < 3:
        warnings.append(f"⚠️ 数据源引用不足(仅{len(cited)}个), 应至少3个来源")

    # ======== 总结 ========
    has_errors = len(errors) > 0
    return {
        "pass": not has_errors,
        "errors": errors,
        "warnings": warnings,
        "stats": stats,
    }


def print_report(result: dict):
    """格式化输出验证报告"""
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8') if hasattr(sys.stdout, 'buffer') else sys.stdout

    print("=" * 60)
    status = "✅ 通过" if result["pass"] else "❌ 未通过"
    print(f"  报告校验: {status}")
    print("=" * 60)

    if result["stats"]:
        print("\n📊 统计:")
        for k, v in result["stats"].items():
            print(f"  {k}: {v}")

    if result["errors"]:
        print(f"\n❌ 错误 ({len(result['errors'])}):")
        for e in result["errors"]:
            print(f"  {e}")

    if result["warnings"]:
        print(f"\n⚠️ 警告 ({len(result['warnings'])}):")
        for w in result["warnings"]:
            print(f"  {w}")

    if result["pass"]:
        print("\n✅ 所有检查通过，报告可以发布")
    else:
        print(f"\n❌ 发现 {len(result['errors'])} 个错误，请修复后重新生成")

    print("=" * 60)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # Find latest report
        report_dir = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\产业洞察")
        reports = sorted(report_dir.glob("*.html"), key=lambda x: x.stat().st_mtime, reverse=True)
        if reports:
            filepath = str(reports[0])
        else:
            print("未找到报告文件")
            sys.exit(1)
    else:
        filepath = sys.argv[1]

    result = validate(filepath)
    print_report(result)
    sys.exit(0 if result["pass"] else 1)
