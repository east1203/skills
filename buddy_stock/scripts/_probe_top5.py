# -*- coding: utf-8 -*-
"""Probe full-market turnover sources for TOP5% concentration."""
import json
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = True
S.headers.update({"User-Agent": UA})


def sina_page(page=1, num=100, sort="amount"):
    url = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
    p = {"page": page, "num": num, "sort": sort, "asc": "0", "node": "hs_a", "symbol": "", "_s_r_a": "page"}
    try:
        r = S.get(url, params=p, headers={"Referer": "https://finance.sina.com.cn/"}, timeout=15)
        txt = r.text.strip()
        # sina returns JS-ish json; may be valid json
        data = json.loads(txt.replace("'", '"')) if txt.startswith("[") else None
        return r.status_code, txt[:300], data
    except Exception as e:
        return "ERR", f"{type(e).__name__}:{str(e)[:80]}", None


def em_clist():
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    p = {"pn": "1", "pz": "10", "po": "1", "np": "1", "fltt": "2", "invt": "2", "fid": "f6",
         "fs": "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23", "fields": "f12,f14,f6"}
    try:
        r = S.get(url, params=p, headers={"Referer": "https://quote.eastmoney.com/"}, timeout=15)
        return r.status_code, r.text[:200]
    except Exception as e:
        return "ERR", f"{type(e).__name__}:{str(e)[:80]}"


def tx_batch_kline():
    # test multi-symbol kline
    for param in ["sh600000,day,,,3", "sh600000,day,,,3|sz000001,day,,,3",
                  "sh600000,day,,,3&param=sz000001,day,,,3"]:
        try:
            r = S.get("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
                      params={"param": param}, timeout=15)
            d = r.json()
            keys = list((d.get("data") or {}).keys())
            print(f"  param={param[:40]} -> data keys {keys}")
        except Exception as e:
            print(f"  param={param[:40]} ERR {type(e).__name__}")


def tx_qt_batch(n=60):
    # batch snapshot with many codes
    codes = ",".join(["sh600000", "sz000001"] * (n // 2))
    try:
        r = S.get("https://qt.gtimg.cn/q=" + codes, timeout=15)
        txt = r.content.decode("gbk", "ignore")
        return r.status_code, len(txt), txt.count("~")
    except Exception as e:
        return "ERR", str(e)[:80], 0


if __name__ == "__main__":
    st, head, data = sina_page()
    print("SINA hs_a:", st, "items", (len(data) if data else None))
    if data:
        print("  sample:", {k: data[0].get(k) for k in ("symbol", "name", "trade", "amount", "volume")})
    else:
        print("  head:", head)
    st, txt = em_clist()
    print("EM clist:", st, txt)
    print("TX multi-kline:")
    tx_batch_kline()
    st, ln, cnt = tx_qt_batch(60)
    print("TX qt batch60:", st, "len", ln, "codes~", cnt // 80 if cnt else 0)
