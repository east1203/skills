# -*- coding: utf-8 -*-
import json, sys, time
sys.stdout.reconfigure(encoding="utf-8")
t0 = time.time()
import holdings_guide as hg
d = {"date": "2026-12-04", "market": {"overnight": hg.fetch_global()}}
print("global:", [(g["name"], g["pct"], g["group"]) for g in d["market"]["overnight"]])
hg.attach_premarket_digest(d, "2026-12-04", refresh=True)
pg = d["pm_digest"]
print("\n== summary ==")
print("data_date:", pg.get("data_date"))
print("hot:", len(pg.get("hot_events") or []), [x["tag"] for x in (pg.get("hot_events") or [])][:10])
ann = pg.get("announcements") or {}
print("ann abnormal/halt/unusual:", len(ann.get("abnormal") or []), len(ann.get("halt") or []), len(ann.get("unusual") or []))
print("holder:", (ann.get("holder") or {}).get("n_add"), (ann.get("holder") or {}).get("n_cut"))
lad = pg.get("ladder") or {}
print("ladder:", {k: lad.get(k) for k in ("date", "n_zt", "n_zb", "n_dt", "zb_rate", "max_lb", "first_n")})
print("tiers:", [(t["lb"], len(t["stocks"])) for t in (lad.get("tiers") or [])])
print("dist_ind top:", (lad.get("dist_ind") or [])[:5])
lhb = pg.get("lhb") or {}
print("lhb:", lhb.get("date"), "inst_buy:", len(lhb.get("inst_buy") or []), "seat_buy:", len(lhb.get("seat_buy") or []))
nh = pg.get("new_highs") or {}
print("new_highs:", nh.get("n"), (nh.get("rows") or [])[:3])
hr = pg.get("hot_rank") or {}
print("hot_rank em/ths:", len(hr.get("em") or []), len(hr.get("ths") or []), "hits:", hr.get("holdings_hits"))
print("elapsed:", round(time.time() - t0, 1), "s")
open("_test_pm_digest.json", "w", encoding="utf-8").write(json.dumps(pg, ensure_ascii=False, indent=1))
