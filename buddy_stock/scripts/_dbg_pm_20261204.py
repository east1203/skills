# -*- coding: utf-8 -*-
import sys, traceback, json
sys.stdout.reconfigure(encoding="utf-8")
import holdings_guide as hg
for kind in ("ZT", "ZB", "DT"):
    pool, tc = hg._fetch_pool(kind, "2026-12-04")
    print(kind, "tc", tc, "len", len(pool), "type", type(pool).__name__)
    if pool:
        print("first item type:", type(pool[0]).__name__, str(pool[0])[:150])
pool_zt, _ = hg._fetch_pool("ZT", "2026-12-04")
pool_zb, _ = hg._fetch_pool("ZB", "2026-12-04")
pool_dt, _ = hg._fetch_pool("DT", "2026-12-04")
try:
    lad = hg.build_pm_ladder("2026-12-04", pool_zt, pool_zb, pool_dt)
    print("ladder ok", lad.get("n_zt"), lad.get("max_lb"))
except Exception:
    traceback.print_exc()
