"""
下载钠电池和贝特瑞最近研报PDF
用法: py download_na_btr_reports.py
"""
import requests
import re
import sys
import time
import os
from datetime import datetime, timedelta
from pathlib import Path

# Windows GBK 编码兼容
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
REPORT_API = "https://reportapi.eastmoney.com/report/list"
PDF_TPL = "https://pdf.dfcfw.com/pdf/H3_{info_code}_1.pdf"

# 输出目录
OUT_DIR = Path("C:/Users/dongyongkang/Downloads/yanbao/钠电池_贝特瑞")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def search_reports_by_topic(keywords, begin="2024-01-01", end="2026-06-13", min_pages=0):
    """全量拉取东财研报 + 本地关键词过滤"""
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})

    all_records = []
    for qt in ["0", "1", "2"]:  # 个股/行业/策略
        for page in range(1, 200):
            params = {
                "industryCode": "*", "pageSize": "100", "industry": "*",
                "rating": "*", "ratingChange": "*",
                "beginTime": begin, "endTime": end,
                "pageNo": str(page), "fields": "", "qType": qt,
                "orgCode": "", "code": "", "rcode": "",
                "p": str(page), "pageNum": str(page), "pageNumber": str(page),
            }
            r = session.get(REPORT_API, params=params, timeout=30)
            try:
                d = r.json()
            except Exception:
                continue
            data = d.get("data") or []
            if not data:
                break

            for rec in data:
                title = rec.get("title", "")
                if any(kw.lower() in title.lower() for kw in keywords):
                    pg = int(rec.get("attachPages", 0))
                    if pg >= min_pages:
                        all_records.append({
                            "title": title,
                            "publishDate": (rec.get("publishDate") or "")[:10],
                            "orgSName": rec.get("orgSName", ""),
                            "infoCode": rec.get("infoCode", ""),
                            "attachPages": pg,
                            "qType": qt,
                            "emRatingName": rec.get("emRatingName", ""),
                        })
            time.sleep(0.15)
            if len(data) < 100:
                break

    # 去重 + 排序
    seen = set()
    unique = []
    for r in sorted(all_records, key=lambda x: x["attachPages"], reverse=True):
        ic = r["infoCode"]
        if ic and ic not in seen:
            seen.add(ic)
            unique.append(r)
    return unique

def search_reports_by_stock(code, begin="2024-01-01", end="2026-06-13"):
    """按股票代码搜索研报"""
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})

    all_records = []
    for page in range(1, 10):
        params = {
            "industryCode": "*", "pageSize": "100", "industry": "*",
            "rating": "*", "ratingChange": "*",
            "beginTime": begin, "endTime": end,
            "pageNo": str(page), "fields": "", "qType": "0",
            "orgCode": "", "code": code, "rcode": "",
            "p": str(page), "pageNum": str(page), "pageNumber": str(page),
        }
        r = session.get(REPORT_API, params=params, timeout=30)
        try:
            d = r.json()
        except Exception:
            continue
        data = d.get("data") or []
        if not data:
            break

        for rec in data:
            all_records.append({
                "title": rec.get("title", ""),
                "publishDate": (rec.get("publishDate") or "")[:10],
                "orgSName": rec.get("orgSName", ""),
                "infoCode": rec.get("infoCode", ""),
                "attachPages": int(rec.get("attachPages", 0)),
                "emRatingName": rec.get("emRatingName", ""),
                "predictThisYearEps": rec.get("predictThisYearEps"),
                "predictNextYearEps": rec.get("predictNextYearEps"),
            })
        time.sleep(0.3)
        if len(data) < 100:
            break

    return sorted(all_records, key=lambda x: x["publishDate"], reverse=True)

def download_pdf(info_code, date, org, title, target_dir):
    """下载单篇研报PDF"""
    safe_title = re.sub(r'[\\/:*?"<>|]', "_", title)[:60]
    safe_org = re.sub(r'[\\/:*?"<>|]', "_", org)[:20]
    fname = f"{date}_{safe_org}_{safe_title}.pdf"
    target = Path(target_dir) / fname

    if target.exists():
        return f"[已存在] {fname}"

    url = PDF_TPL.format(info_code=info_code)
    session = requests.Session()
    session.cookies.set("__tst_status", "3600805288#;")
    session.cookies.set("EO_Bot_Ssid", "2545221632;")

    try:
        r = session.get(url, headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"}, timeout=60)
        if r.status_code == 200 and len(r.content) >= 2048 and r.content[:4] == b"%PDF":
            target.write_bytes(r.content)
            size_kb = len(r.content) / 1024
            return f"[OK {size_kb:.0f}KB] {fname}"
        else:
            return f"[FAIL] {fname} (status={r.status_code}, size={len(r.content)}, pdf_magic={r.content[:4]==b'%PDF'})"
    except Exception as e:
        return f"[ERROR] {fname}: {e}"

# ============ MAIN ============
print("=" * 60)
print("Step 1: 搜索钠电池相关研报")
print("=" * 60)

na_keywords = ["钠电池", "钠离子电池", "钠电", "sodium battery", "钠离子"]
na_reports = search_reports_by_topic(na_keywords, begin="2025-06-01", end="2026-06-13")
print(f"找到 {len(na_reports)} 篇钠电池研报（去重后）")

# 打印前20篇
print("\n--- 钠电池研报 Top 20（按页数排序）---")
for i, r in enumerate(na_reports[:20]):
    print(f"  {i+1}. [{r['publishDate']}] {r['orgSName']} | {r['attachPages']}p | {r['title'][:60]}")
    if r.get('emRatingName'):
        print(f"      评级: {r['emRatingName']}")

print("\n" + "=" * 60)
print("Step 2: 搜索贝特瑞(835185)研报")
print("=" * 60)

btr_reports = search_reports_by_stock("835185", begin="2025-06-01", end="2026-06-13")
print(f"找到 {len(btr_reports)} 篇贝特瑞研报")

print("\n--- 贝特瑞研报 Top 20（按日期排序）---")
for i, r in enumerate(btr_reports[:20]):
    print(f"  {i+1}. [{r['publishDate']}] {r['orgSName']} | {r['attachPages']}p | {r['emRatingName']} | {r['title'][:60]}")

print("\n" + "=" * 60)
print("Step 3: 下载研报PDF")
print("=" * 60)

# 优先下载页数多的（通常质量更高），各取前10篇
to_download = []

# 钠电池：取前8篇（页数最多 + 券商优先）
na_download = [r for r in na_reports if r['attachPages'] >= 3][:8]
to_download.extend(na_download)

# 贝特瑞：取前8篇
btr_download = btr_reports[:8]
to_download.extend(btr_download)

print(f"准备下载 {len(to_download)} 篇研报\n")

for i, r in enumerate(to_download):
    print(f"[{i+1}/{len(to_download)}] 下载中... ", end="", flush=True)
    result = download_pdf(
        r["infoCode"], r["publishDate"], r["orgSName"], r["title"], OUT_DIR
    )
    print(result)
    time.sleep(0.8)  # 串行下载，避免封IP

print(f"\n完成！PDF存放目录: {OUT_DIR}")
