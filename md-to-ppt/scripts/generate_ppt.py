#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markdown研究报告转PPT — 通用脚本
从Markdown深度研究报告自动生成20页专业PPT
"""
import re
import os
import sys
import argparse
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# ============================================================
# 颜色方案
# ============================================================
DB = RGBColor(0x0D, 0x1B, 0x2A)   # 深蓝 - 背景/页脚
MB = RGBColor(0x1B, 0x3A, 0x5C)   # 中海蓝
AB = RGBColor(0x2E, 0x86, 0xC1)   # 亮蓝 - 强调色
LB = RGBColor(0xD4, 0xE6, 0xF1)   # 浅蓝 - 卡片背景
WH = RGBColor(0xFF, 0xFF, 0xFF)
DG = RGBColor(0x33, 0x33, 0x33)
MG = RGBColor(0x88, 0x88, 0x88)
GD = RGBColor(0xE8, 0xA8, 0x17)   # 金色
RD = RGBColor(0xE7, 0x4C, 0x3C)   # 红色 - 风险
GN = RGBColor(0x27, 0xAE, 0x60)   # 绿色 - 利好
OR = RGBColor(0xF3, 0x9C, 0x12)   # 橙色
TR = RGBColor(0xFA, 0xFA, 0xFA)   # 表格行1
T2 = RGBColor(0xF0, 0xF4, 0xF8)  # 表格行2
TH = RGBColor(0x1B, 0x3A, 0x5C)   # 表头

FONT = 'Microsoft YaHei'

# ============================================================
# Markdown解析器
# ============================================================
def parse_markdown(content):
    """解析Markdown内容为结构化数据"""
    sections = []
    current_h1 = None
    current_h2 = None
    current_h3 = None
    current_content = []
    current_tables = []
    current_lists = []

    def save_section():
        nonlocal current_content, current_tables, current_lists
        if current_h2 and current_content:
            sections.append({
                'h1': current_h1 or '',
                'h2': current_h2,
                'h3': current_h3 or '',
                'content': '\n'.join(current_content).strip(),
                'tables': current_tables[:],
                'lists': current_lists[:],
            })
        current_content = []
        current_tables = []
        current_lists = []

    lines = content.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]
        # H1
        m = re.match(r'^# (.+)', line)
        if m:
            save_section()
            current_h1 = m.group(1).strip()
            current_h2 = None
            current_h3 = None
            i += 1
            continue
        # H2
        m = re.match(r'^## (.+)', line)
        if m:
            save_section()
            current_h2 = m.group(1).strip()
            current_h3 = None
            i += 1
            continue
        # H3
        m = re.match(r'^### (.+)', line)
        if m:
            current_h3 = m.group(1).strip()
            i += 1
            continue
        # Table detection
        if '|' in line and i + 1 < len(lines) and re.match(r'^\s*\|?[\s\-:|]+\|', lines[i+1]):
            table_lines = [line]
            i += 1
            while i < len(lines) and '|' in lines[i]:
                table_lines.append(lines[i])
                i += 1
            table = parse_table(table_lines)
            if table:
                current_tables.append(table)
            continue
        # Blockquote
        if line.startswith('>'):
            current_content.append(line[1:].strip())
            i += 1
            continue
        # List item
        m = re.match(r'^[\s]*[-*]\s+(.+)', line)
        if m:
            current_lists.append(m.group(1).strip())
            i += 1
            continue
        # Regular content
        if line.strip():
            current_content.append(line.strip())
        i += 1

    save_section()
    return sections


def parse_table(lines):
    """解析Markdown表格"""
    rows = []
    for line in lines:
        # Skip separator lines
        if re.match(r'^\s*\|?[\s\-:|]+\|?\s*$', line):
            continue
        cells = [c.strip() for c in line.split('|')]
        # Remove empty first/last from split
        if cells and cells[0] == '':
            cells = cells[1:]
        if cells and cells[-1] == '':
            cells = cells[:-1]
        if cells:
            rows.append(cells)
    if len(rows) < 2:
        return None
    return {'headers': rows[0], 'data': rows[1:]}


# ============================================================
# PPT生成引擎
# ============================================================
class PPTGenerator:
    def __init__(self, sections, title_info, output_path):
        self.sections = sections
        self.title_info = title_info
        self.output_path = output_path
        self.prs = Presentation()
        self.prs.slide_width = Inches(13.333)
        self.prs.slide_height = Inches(7.5)

    # ---- 基础绘图函数 ----
    def _bg(self, slide, color):
        bg = slide.background; f = bg.fill; f.solid(); f.fore_color.rgb = color

    def _rect(self, slide, l, t, w, h, fc, lc=None):
        s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, h)
        s.fill.solid(); s.fill.fore_color.rgb = fc
        if lc: s.line.color.rgb = lc; s.line.width = Pt(1)
        else: s.line.fill.background()

    def _rrect(self, slide, l, t, w, h, fc, lc=None):
        s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
        s.fill.solid(); s.fill.fore_color.rgb = fc
        if lc: s.line.color.rgb = lc; s.line.width = Pt(1)
        else: s.line.fill.background()

    def _tb(self, slide, l, t, w, h, text, fs=14, bold=False, color=DG, align=PP_ALIGN.LEFT):
        tx = slide.shapes.add_textbox(l, t, w, h)
        tf = tx.text_frame; tf.word_wrap = True
        p = tf.paragraphs[0]; p.text = text; p.font.size = Pt(fs)
        p.font.bold = bold; p.font.color.rgb = color; p.font.name = FONT; p.alignment = align

    def _ml(self, slide, l, t, w, h, lines):
        """lines: list of (text, fs, bold, color, align)"""
        tx = slide.shapes.add_textbox(l, t, w, h)
        tf = tx.text_frame; tf.word_wrap = True
        for i, (txt, fs, b, c, a) in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = txt; p.font.size = Pt(fs); p.font.bold = b
            p.font.color.rgb = c; p.font.name = FONT; p.alignment = a; p.space_after = Pt(3)

    def _table(self, slide, rows, cols, l, t, w, h):
        ts = slide.shapes.add_table(rows, cols, l, t, w, h)
        return ts.table

    def _sc(self, tbl, r, c, text, fs=10, bold=False, color=DG, fill=None, align=PP_ALIGN.CENTER):
        cell = tbl.cell(r, c); cell.text = str(text)
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(fs); p.font.bold = bold; p.font.color.rgb = color
            p.font.name = FONT; p.alignment = align
        if fill: cell.fill.solid(); cell.fill.fore_color.rgb = fill
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE

    def _header(self, slide):
        self._rect(slide, Inches(0), Inches(0), self.prs.slide_width, Inches(0.06), AB)

    def _footer(self, slide, num):
        self._rect(slide, Inches(0), Inches(7.1), self.prs.slide_width, Inches(0.4), DB)
        self._tb(slide, Inches(0.5), Inches(7.12), Inches(6), Inches(0.35),
                 self.title_info, fs=9, color=WH)
        self._tb(slide, Inches(10.5), Inches(7.12), Inches(2.5), Inches(0.35),
                 f'{num} / 20', fs=9, color=WH, align=PP_ALIGN.RIGHT)

    def _stitle(self, slide, title, sub=None):
        self._header(slide)
        self._tb(slide, Inches(0.8), Inches(0.25), Inches(11), Inches(0.6),
                 title, fs=26, bold=True, color=DB)
        if sub:
            self._tb(slide, Inches(0.8), Inches(0.8), Inches(11), Inches(0.35),
                     sub, fs=13, color=MG)
        self._rect(slide, Inches(0.8), Inches(1.15), Inches(11.7), Inches(0.02), AB)

    # ---- 提取报告内容的辅助方法 ----
    def _find_section(self, keyword):
        """按关键词查找章节"""
        for s in self.sections:
            full = (s['h1'] or '') + (s['h2'] or '') + (s['h3'] or '') + s['content']
            if keyword.lower() in full.lower():
                return s
        return None

    def _find_all_sections(self, keywords):
        """按多个关键词查找所有章节"""
        results = []
        for s in self.sections:
            full = (s['h1'] or '') + (s['h2'] or '') + (s['h3'] or '')
            for kw in keywords:
                if kw.lower() in full.lower():
                    results.append(s)
                    break
        return results

    def _get_table(self, section):
        """获取章节中的第一个表格"""
        if section and section.get('tables'):
            return section['tables'][0]
        return None

    def _get_text_lines(self, section, max_lines=8):
        """获取章节文本内容的前N行"""
        if not section:
            return []
        text = section.get('content', '')
        lines = [l for l in text.split('\n') if l.strip()]
        return lines[:max_lines]

    def _get_lists(self, section, max_items=6):
        """获取章节列表"""
        if not section:
            return []
        return section.get('lists', [])[:max_items]

    # ---- 20页生成 ----
    def _slide_cover(self):
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, DB)
        self._rect(sl, Inches(0), Inches(0), Inches(0.15), self.prs.slide_height, AB)
        self._rect(sl, Inches(0), Inches(3.3), self.prs.slide_width, Inches(0.04), GD)

        # 从报告标题提取公司名
        company = self.title_info.split('(')[0].split('（')[0].strip()
        self._tb(sl, Inches(1.5), Inches(1.8), Inches(10), Inches(1),
                 company, fs=40, bold=True, color=WH)
        self._tb(sl, Inches(1.5), Inches(2.8), Inches(10), Inches(0.6),
                 '深度研究报告', fs=22, color=GD)

        # 提取执行摘要的第一行作为核心观点
        summary = self._find_section('执行摘要')
        summary_text = ''
        if summary:
            lines = self._get_text_lines(summary, 2)
            summary_text = lines[0] if lines else ''

        self._ml(sl, Inches(1.5), Inches(4.0), Inches(10), Inches(1.5), [
            (self.title_info, 14, False, LB, PP_ALIGN.LEFT),
            ('生成日期: 2026-05-08  |  分析师: AI助手', 14, False, LB, PP_ALIGN.LEFT),
            ('', 6, False, DG, PP_ALIGN.LEFT),
            ('核心观点：', 16, True, WH, PP_ALIGN.LEFT),
            (summary_text[:100] if summary_text else '详见报告正文', 14, False, LB, PP_ALIGN.LEFT),
        ])
        self._footer(sl, 1)

    def _slide_exec_summary(self):
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, WH)
        self._stitle(sl, '执行摘要', '核心投资逻辑与关键结论')

        # 尝试提取亮点和担忧
        highlights_sec = self._find_section('亮点')
        concerns_sec = self._find_section('担忧')
        summary_sec = self._find_section('执行摘要')

        # 左侧 - 亮点
        self._rrect(sl, Inches(0.6), Inches(1.4), Inches(5.8), Inches(5.5), LB, AB)
        self._tb(sl, Inches(0.8), Inches(1.5), Inches(5.4), Inches(0.5),
                 '投资亮点', fs=18, bold=True, color=DB)

        hl_items = []
        if highlights_sec:
            items = self._get_lists(highlights_sec, 8)
            for item in items:
                hl_items.append((item, 11, False, DG, PP_ALIGN.LEFT))
        elif summary_sec:
            lines = self._get_text_lines(summary_sec, 6)
            for line in lines:
                hl_items.append((line[:90], 11, False, DG, PP_ALIGN.LEFT))
        else:
            hl_items = [
                ('行业龙头地位', 12, False, DG, PP_ALIGN.LEFT),
                ('财务状况稳健', 12, False, DG, PP_ALIGN.LEFT),
                ('增长潜力可观', 12, False, DG, PP_ALIGN.LEFT),
            ]
        if not hl_items:
            hl_items = [('详见报告正文', 12, False, DG, PP_ALIGN.LEFT)]
        self._ml(sl, Inches(0.9), Inches(2.1), Inches(5.3), Inches(4.5), hl_items)

        # 右侧 - 担忧
        self._rrect(sl, Inches(6.8), Inches(1.4), Inches(5.8), Inches(5.5),
                     RGBColor(0xFD, 0xED, 0xEC), RD)
        self._tb(sl, Inches(7.0), Inches(1.5), Inches(5.4), Inches(0.5),
                 '核心担忧', fs=18, bold=True, color=RD)

        concern_items = []
        if concerns_sec:
            items = self._get_lists(concerns_sec, 8)
            for item in items:
                concern_items.append((item, 11, False, DG, PP_ALIGN.LEFT))
        else:
            # 从风险章节提取
            risk_sec = self._find_section('风险')
            if risk_sec:
                items = self._get_lists(risk_sec, 6)
                for item in items:
                    concern_items.append((item, 11, False, DG, PP_ALIGN.LEFT))
            else:
                concern_items = [
                    ('行业周期波动风险', 12, False, DG, PP_ALIGN.LEFT),
                    ('竞争加剧风险', 12, False, DG, PP_ALIGN.LEFT),
                    ('政策变化风险', 12, False, DG, PP_ALIGN.LEFT),
                ]
        if not concern_items:
            concern_items = [('详见报告正文', 12, False, DG, PP_ALIGN.LEFT)]
        self._ml(sl, Inches(7.1), Inches(2.1), Inches(5.3), Inches(4.5), concern_items)
        self._footer(sl, 2)

    def _slide_from_table_section(self, slide_num, title, sub, keywords, max_table_rows=6):
        """通用：从含表格的章节生成幻灯片"""
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, WH)
        self._stitle(sl, title, sub)

        sections = self._find_all_sections(keywords)
        if not sections:
            # 备用：搜索包含关键词的所有section
            for s in self.sections:
                full = (s['h1'] or '') + (s['h2'] or '') + (s['h3'] or '') + s['content']
                for kw in keywords:
                    if kw.lower() in full.lower():
                        sections.append(s)
                        break

        row = 1
        y_start = Inches(1.4)
        for sec in sections[:4]:  # 最多取4个section
            tbl = self._get_table(sec)
            if tbl:
                headers = tbl['headers'][:6]
                data = tbl['data'][:max_table_rows]
                nrows = min(len(data), max_table_rows)
                if nrows > 0:
                    t = self._table(sl, nrows + 1, len(headers),
                                    Inches(0.6), y_start, Inches(12.1), Inches(min(nrows * 0.4, 2.8)))
                    for j, h in enumerate(headers):
                        self._sc(t, 0, j, h, 10, True, WH, TH)
                    for i, drow in enumerate(data[:nrows]):
                        fc = TR if i % 2 == 0 else T2
                        for j, val in enumerate(drow[:len(headers)]):
                            self._sc(t, i + 1, j, val, 10, False, DG, fc)
                    y_start += Inches(min(nrows * 0.4, 2.8)) + Inches(0.2)

            # 添加section标题
            if sec['h3']:
                self._tb(sl, Inches(0.6), y_start, Inches(11), Inches(0.35),
                         sec['h3'], fs=13, bold=True, color=DB)
                y_start += Inches(0.35)

            # 添加文本
            lines = self._get_text_lines(sec, 4)
            if lines:
                ml_items = [(l[:120], 10, False, DG, PP_ALIGN.LEFT) for l in lines if l.strip()]
                if ml_items:
                    h = Inches(0.25 * len(ml_items))
                    self._ml(sl, Inches(0.6), y_start, Inches(12.1), h, ml_items)
                    y_start += h + Inches(0.15)

        self._footer(sl, slide_num)

    def _slide_text_content(self, slide_num, title, sub, keywords, max_lines=12):
        """通用：纯文本内容的幻灯片"""
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, WH)
        self._stitle(sl, title, sub)

        sections = self._find_all_sections(keywords)
        if not sections:
            for s in self.sections:
                full = (s['h1'] or '') + (s['h2'] or '') + (s['h3'] or '') + s['content']
                for kw in keywords:
                    if kw.lower() in full.lower():
                        sections.append(s)
                        break

        y = Inches(1.5)
        for sec in sections[:5]:
            if sec['h2'] or sec['h3']:
                st = sec['h3'] or sec['h2']
                self._tb(sl, Inches(0.8), y, Inches(11), Inches(0.35),
                         st, fs=14, bold=True, color=DB)
                y += Inches(0.35)

            # 文本内容
            lines = self._get_text_lines(sec, 6)
            for line in lines:
                if line.strip():
                    self._tb(sl, Inches(1.0), y, Inches(11), Inches(0.3),
                             line[:130], fs=11, color=DG)
                    y += Inches(0.28)

            # 列表
            items = self._get_lists(sec, 5)
            for item in items:
                self._tb(sl, Inches(1.0), y, Inches(11), Inches(0.3),
                         '• ' + item[:120], fs=11, color=DG)
                y += Inches(0.28)

            y += Inches(0.1)

        self._footer(sl, slide_num)

    def _slide_financials(self):
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, WH)
        self._stitle(sl, '近5年财务指标', '收入、利润、盈利能力趋势')

        # 查找财务相关章节
        fin_sections = self._find_all_sections(['财务', '收入', '利润', 'ROE', '估值', '指标'])
        # 尝试找五年数据表
        found_table = False
        y = Inches(1.4)
        for sec in fin_sections:
            for tbl in sec.get('tables', []):
                headers = tbl['headers']
                # 检查是否包含年份列
                has_years = any(re.search(r'20\d{2}', h) for h in headers)
                if has_years:
                    data = tbl['data'][:8]
                    ncols = min(len(headers), 7)
                    t = self._table(sl, len(data) + 1, ncols,
                                    Inches(0.6), y, Inches(12.1), Inches(min(len(data) * 0.4, 3.5)))
                    for j in range(ncols):
                        self._sc(t, 0, j, headers[j], 11, True, WH, TH)
                    for i, drow in enumerate(data):
                        fc = TR if i % 2 == 0 else T2
                        for j in range(ncols):
                            self._sc(t, i + 1, j, drow[j] if j < len(drow) else '', 10, False, DG, fc)
                    y += Inches(min(len(data) * 0.4, 3.5)) + Inches(0.3)
                    found_table = True
                    break

        # 补充关键观察
        obs_sections = self._find_all_sections(['关键', '观察', '现金流', '负债', '资产'])
        for sec in obs_sections[:2]:
            lines = self._get_text_lines(sec, 4)
            for line in lines:
                if line.strip():
                    self._tb(sl, Inches(0.6), y, Inches(12.1), Inches(0.3),
                             '• ' + line[:130], fs=11, color=DG)
                    y += Inches(0.28)

        self._footer(sl, 11)

    def _slide_risks(self):
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, WH)
        self._stitle(sl, '风险清单', '按严重程度分类')

        risk_sections = self._find_all_sections(['风险', '隐患', '处罚', '监管', '诉讼'])
        row_idx = 0
        max_rows = 10
        t = self._table(sl, max_rows + 1, 3, Inches(0.6), Inches(1.4), Inches(12.1), Inches(5.5))
        self._sc(t, 0, 0, '风险类别', 11, True, WH, TH)
        self._sc(t, 0, 1, '风险描述', 11, True, WH, TH)
        self._sc(t, 0, 2, '严重程度', 11, True, WH, TH)

        risk_colors_map = {'高': RD, '中': OR, '低': GN}
        risk_bg_map = {'高': RGBColor(0xFD, 0xED, 0xEC), '中': RGBColor(0xFE, 0xF9, 0xE7), '低': RGBColor(0xE8, 0xF8, 0xF5)}

        for sec in risk_sections:
            items = self._get_lists(sec, 10)
            for item in items:
                if row_idx >= max_rows:
                    break
                # 尝试解析严重程度
                severity = '中'
                if any(w in item for w in ['高', '重大', '严重']):
                    severity = '高'
                elif any(w in item for w in ['低', '轻微', '可控']):
                    severity = '低'

                # 分类
                category = '经营风险'
                for w in ['竞争', '对手', '格局']:
                    if w in item:
                        category = '竞争风险'; break
                for w in ['管理', '治理', '人事']:
                    if w in item:
                        category = '管理风险'; break
                for w in ['财务', '现金流', '减值']:
                    if w in item:
                        category = '财务风险'; break
                for w in ['政策', '监管', '处罚']:
                    if w in item:
                        category = '政策风险'; break

                fc = risk_bg_map.get(severity, TR)
                self._sc(t, row_idx + 1, 0, category, 10, False, DG, fc, PP_ALIGN.LEFT)
                self._sc(t, row_idx + 1, 1, item[:100], 10, False, DG, fc, PP_ALIGN.LEFT)
                self._sc(t, row_idx + 1, 2, severity, 10, True, risk_colors_map.get(severity, DG), fc)
                row_idx += 1

        self._footer(sl, 17)

    def _slide_final(self):
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, DB)
        self._rect(sl, Inches(0), Inches(0), Inches(0.15), self.prs.slide_height, AB)
        self._rect(sl, Inches(0), Inches(3.5), self.prs.slide_width, Inches(0.04), GD)

        self._tb(sl, Inches(0.8), Inches(0.3), Inches(11), Inches(0.6),
                 '关键催化节点与风险提示', fs=28, bold=True, color=WH)
        self._rect(sl, Inches(0.8), Inches(0.85), Inches(11.7), Inches(0.02), AB)

        # 从综合评估章节提取关键节点
        final_sec = self._find_section('综合')
        nodes = []
        if final_sec:
            items = self._get_lists(final_sec, 6)
            nodes = items
        else:
            # 从所有section提取带"关注""观察""节点"的内容
            for s in self.sections:
                text = (s['h2'] or '') + s['content']
                if any(w in text for w in ['关注', '观察', '节点', '催化', '关键']):
                    items = self._get_lists(s, 6)
                    nodes.extend(items)

        self._tb(sl, Inches(0.8), Inches(1.1), Inches(5.5), Inches(0.4),
                 '关键观察节点', fs=18, bold=True, color=GD)

        y = Inches(1.6)
        for node in nodes[:6]:
            self._tb(sl, Inches(1.0), y, Inches(5.3), Inches(0.3),
                     '> ' + node[:80], 11, True, LB)
            y += Inches(0.35)

        # 综合判断
        self._tb(sl, Inches(6.8), Inches(1.1), Inches(5.5), Inches(0.4),
                 '综合判断', fs=18, bold=True, color=GD)
        self._rrect(sl, Inches(6.8), Inches(1.6), Inches(5.5), Inches(2.5), MB)

        # 提取评估结论
        assess_lines = []
        if final_sec:
            lines = self._get_text_lines(final_sec, 5)
            assess_lines = lines
        if not assess_lines:
            assess_lines = ['详见报告综合评估章节']

        y2 = Inches(1.7)
        for line in assess_lines:
            if line.strip():
                self._tb(sl, Inches(7.0), y2, Inches(5.1), Inches(0.3),
                         line[:80], 12, False, WH)
                y2 += Inches(0.3)

        # 免责声明
        self._rrect(sl, Inches(0.8), Inches(5.5), Inches(11.7), Inches(1.3), RGBColor(0x15, 0x2A, 0x3E))
        self._ml(sl, Inches(1.0), Inches(5.6), Inches(11.3), Inches(1.1), [
            ('风险提示与免责声明', 14, True, GD, PP_ALIGN.LEFT),
            ('', 3, False, DG, PP_ALIGN.LEFT),
            ('本报告基于公开信息整理，仅供参考，不构成任何投资建议。市场有风险，投资需谨慎。', 11, False, MG, PP_ALIGN.LEFT),
            ('所有预测数据基于模型估算，实际业绩可能因市场环境变化而存在显著差异。', 11, False, MG, PP_ALIGN.LEFT),
        ])
        self._footer(sl, 20)

    def generate(self):
        """生成全部20页"""
        self._slide_cover()                                    # 1 封面
        self._slide_exec_summary()                             # 2 执行摘要
        self._slide_from_table_section(3, '行业概况与市场规模', '行业空间与增长驱动',
                                       ['行业', '市场', '空间', '规模', 'CAGR'], 6)
        self._slide_from_table_section(4, '行业竞争格局', '市场份额与进入壁垒',
                                       ['竞争', '格局', '份额', '壁垒', '集中度'], 8)
        self._slide_text_content(5, '行业周期复盘', '周期阶段与当前位置',
                                 ['周期', '景气', '阶段', '复盘'])
        self._slide_from_table_section(6, '政策环境分析', '核心政策与影响评估',
                                       ['政策', '监管', '法规'], 8)
        self._slide_text_content(7, '公司成长史', '发展历程与里程碑',
                                 ['成长', '历史', '历程', '里程碑', '沿革', '创立'])
        self._slide_from_table_section(8, '核心业务结构', '业务板块与产品分析',
                                       ['业务', '产品', '板块', '收入占比', '主营'], 6)
        self._slide_from_table_section(9, '采购与供应链', '成本结构与供应链分析',
                                       ['采购', '供应链', '成本', '原料'], 6)
        self._slide_from_table_section(10, '竞争对手分析', '竞争格局与对标',
                                       ['竞争', '对手', '对标', '格局', '竞品'], 8)
        self._slide_financials()                               # 11 财务指标
        self._slide_from_table_section(12, '最新财报解读', '同比/环比分析',
                                       ['最新', '季报', '年报', '业绩', '同比', '环比'], 6)
        self._slide_from_table_section(13, '估值分析', 'PE/PB与历史分位',
                                       ['估值', 'PE', 'PB', '分位', '市盈率'], 6)
        self._slide_from_table_section(14, '盈利预测', '多模型估值与情景定价',
                                       ['预测', '测算', '模型', '情景', '定价'], 6)
        self._slide_from_table_section(15, '资产负债与分红', '资产质量与分红历史',
                                       ['资产', '负债', '分红', '派息', '现金流'], 8)
        self._slide_text_content(16, '高管信息与治理', '管理层背景与股权结构',
                                 ['高管', '管理', '治理', '股权', '实控人', '董事'])
        self._slide_risks()                                    # 17 风险清单
        self._slide_text_content(18, '监管处罚与重大事件', '诉讼、处罚与治理事件',
                                 ['处罚', '诉讼', '监管', '问询', '立案', '事件'])
        self._slide_exec_summary_clone()                       # 19 综合评估
        self._slide_final()                                    # 20 结尾

        self.prs.save(self.output_path)
        print(f'PPT已保存到: {self.output_path}')

    def _slide_exec_summary_clone(self):
        """第19页：综合评估 - 复用执行摘要模板"""
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._bg(sl, WH)
        self._stitle(sl, '综合评估', '投资亮点 vs 核心担忧 多因素权衡')

        final_sec = self._find_section('综合')

        self._rrect(sl, Inches(0.6), Inches(1.4), Inches(5.8), Inches(5.5),
                     RGBColor(0xE8, 0xF8, 0xF5), GN)
        self._tb(sl, Inches(0.8), Inches(1.5), Inches(5.4), Inches(0.4),
                 '投资亮点', fs=18, bold=True, color=GN)

        hl_items = []
        if final_sec:
            items = self._get_lists(final_sec, 8)
            hl_items = [(item, 11, False, DG, PP_ALIGN.LEFT) for item in items if item.strip()]
        if not hl_items:
            hl_items = [('详见报告正文', 12, False, DG, PP_ALIGN.LEFT)]
        self._ml(sl, Inches(0.9), Inches(2.0), Inches(5.3), Inches(4.5), hl_items)

        self._rrect(sl, Inches(6.8), Inches(1.4), Inches(5.9), Inches(5.5),
                     RGBColor(0xFD, 0xED, 0xEC), RD)
        self._tb(sl, Inches(7.0), Inches(1.5), Inches(5.4), Inches(0.4),
                 '核心担忧', fs=18, bold=True, color=RD)

        concern_items = []
        risk_sec = self._find_section('担忧')
        if risk_sec:
            items = self._get_lists(risk_sec, 8)
            concern_items = [(item, 11, False, DG, PP_ALIGN.LEFT) for item in items if item.strip()]
        if not concern_items:
            concern_items = [('详见报告正文', 12, False, DG, PP_ALIGN.LEFT)]
        self._ml(sl, Inches(7.1), Inches(2.0), Inches(5.3), Inches(4.5), concern_items)
        self._footer(sl, 19)


# ============================================================
# 入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(description='Markdown研究报告转PPT')
    parser.add_argument('--input', required=True, help='输入Markdown报告路径')
    parser.add_argument('--output', default=None, help='输出PPT路径（默认同目录同名.pptx）')
    parser.add_argument('--pages', type=int, default=20, help='目标页数（默认20）')
    args = parser.parse_args()

    # 读取输入
    with open(args.input, 'r', encoding='utf-8') as f:
        content = f.read()

    # 解析
    sections = parse_markdown(content)
    print(f'解析到 {len(sections)} 个章节')

    # 确定输出路径
    if args.output:
        output_path = args.output
    else:
        base = os.path.splitext(args.input)[0]
        output_path = base + '.pptx'

    # 提取标题信息
    first_h1 = ''
    for s in sections:
        if s['h1']:
            first_h1 = s['h1']
            break
    title_info = first_h1 or '深度研究报告'

    # 生成
    gen = PPTGenerator(sections, title_info, output_path)
    gen.generate()


if __name__ == '__main__':
    main()
