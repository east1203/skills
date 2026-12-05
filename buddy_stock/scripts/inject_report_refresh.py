#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""给 buddy_stock 公司深度/产业洞察 HTML 报告注入「刷新」控件。

控件点击后会调用本地交易工作台（stock_platform/server.py）的
/api/reports/refresh，重新执行对应 skill 生成更新版新报告（不覆盖旧文件）。

用法：
  py inject_report_refresh.py --scan --dry      # 预览将注入哪些报告
  py inject_report_refresh.py --scan            # 批量注入（自动备份到 .refresh_backup）
  py inject_report_refresh.py --file <html>     # 注入单份（--no-backup 跳过备份）
"""
import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SKILL_DIR = Path(__file__).resolve().parent.parent
WIDGET = SKILL_DIR / "assets" / "report-refresh-widget.html"
AI_ROOT = Path.home() / "OneDrive" / "2. 学习" / "ai_agent"
REPORT_ROOT = AI_ROOT / "stock_platform" / "报告"
TARGET_DIRS = {
    "analysis_company": REPORT_ROOT / "分析报告" / "公司深度",
    "analysis_industry": REPORT_ROOT / "分析报告" / "产业洞察",
}
BACKUP_ROOT = REPORT_ROOT / "分析报告" / ".refresh_backup"
MARKER = "BuddyStock Report Refresh Widget"
PLACEHOLDER = "__BUDDY_REFRESH_META__"
DATE_SUFFIX_RE = re.compile(r"[_\- ]?\d{4}[-_]?\d{2}[-_]?\d{2}(_r\d+)?$")
WIDGET_BLOCK_RE = re.compile(
    r"<!-- ==== BuddyStock Report Refresh Widget.*?/BuddyStock Report Refresh Widget ==== -->\s*", re.S)


def strip_date_suffix(stem):
    return DATE_SUFFIX_RE.sub("", stem).strip(" _-") or stem


def guess_name(cat, file):
    """从文件名推测标的名称（与 server.py refresh_guess_name 保持一致）。"""
    s = strip_date_suffix(Path(file).stem)
    if cat == "analysis_industry":
        m = re.split(r"_.*?深度洞察|_洞察与", s)[0]
        return (m or s).strip("_ ") or s
    parts = [p for p in s.split("_") if p]
    if any("vs" in p.lower() for p in parts):
        idx = next(i for i, p in enumerate(parts) if "vs" in p.lower())
        a = "_".join(parts[:idx]) or parts[0]
        b_parts = parts[idx + 1:]
        while b_parts and b_parts[-1] in ("深度对比", "对比分析", "对比", "研究报告", "深度研究"):
            b_parts.pop()
        b = "_".join(b_parts)
        return f"{a} vs {b}" if b else a
    return parts[0] if parts else s


def build_meta(cat, path):
    return {"cat": cat, "file": path.name, "name": guess_name(cat, path.name)}


def inject_one(path, cat, widget, dry=False, backup_root=None, force=False):
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        if not force:
            return "skip", "已注入过（--force 可更新到最新控件）"
        text = WIDGET_BLOCK_RE.sub("", text)
    meta = build_meta(cat, path)
    block = widget.replace(PLACEHOLDER, json.dumps(meta, ensure_ascii=False))
    idx = text.rfind("</body>")
    if idx >= 0:
        new = text[:idx] + block + "\n" + text[idx:]
    else:
        new = text.rstrip("\n") + "\n" + block + "\n"
    if dry:
        return "dry", json.dumps(meta, ensure_ascii=False)
    if backup_root:
        dest = backup_root / cat / path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
    path.write_text(new, encoding="utf-8")
    return "ok", json.dumps(meta, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser(description="给分析报告注入「刷新」控件")
    ap.add_argument("--scan", action="store_true", help="扫描公司深度 + 产业洞察两个目录")
    ap.add_argument("--file", help="注入单份 HTML 报告（需在目标目录内）")
    ap.add_argument("--dry", action="store_true", help="只预览，不写文件")
    ap.add_argument("--no-backup", action="store_true", help="不备份原文件（默认备份到 .refresh_backup）")
    ap.add_argument("--force", action="store_true", help="已注入过的报告移除旧控件后重新注入最新版")
    args = ap.parse_args()

    if not WIDGET.exists():
        sys.exit(f"控件片段不存在：{WIDGET}")
    widget = WIDGET.read_text(encoding="utf-8")
    if PLACEHOLDER not in widget:
        sys.exit(f"控件片段缺少占位符 {PLACEHOLDER}")

    targets = []
    if args.scan:
        for cat, d in TARGET_DIRS.items():
            if not d.exists():
                print(f"[warn] 目录不存在：{d}")
                continue
            for p in sorted(d.glob("*.html")):
                targets.append((cat, p))
    elif args.file:
        p = Path(args.file).resolve()
        cat = None
        for c, d in TARGET_DIRS.items():
            if p.parent == d.resolve():
                cat = c
        if not cat:
            sys.exit("--file 必须是「分析报告/公司深度」或「分析报告/产业洞察」目录下的报告")
        if not p.exists():
            sys.exit(f"文件不存在：{p}")
        targets.append((cat, p))
    else:
        ap.print_help()
        sys.exit(0)

    backup_root = None
    if not args.dry and not args.no_backup:
        backup_root = BACKUP_ROOT / datetime.now().strftime("%Y%m%d_%H%M%S")

    stats = {"ok": 0, "skip": 0, "dry": 0, "err": 0}
    label = {"ok": "✅", "skip": "⏭", "dry": "👀", "err": "❌"}
    for cat, p in targets:
        try:
            status, info = inject_one(p, cat, widget, dry=args.dry, backup_root=backup_root,
                                      force=args.force)
        except Exception as e:
            status, info = "err", str(e)
        stats[status] += 1
        print(f"{label[status]} [{cat}] {p.name}  {info}")
    print(f"\n完成：注入 {stats['ok']} · 跳过 {stats['skip']} · 预览 {stats['dry']} · 失败 {stats['err']}")
    if backup_root and stats["ok"]:
        print(f"备份：{backup_root}")
    if stats["err"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
