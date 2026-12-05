# -*- coding: utf-8 -*-
import sys, traceback
sys.stdout.reconfigure(encoding="utf-8")
import holdings_guide as hg
pool_zt, tc = hg._fetch_pool("ZT", "2026-12-03")
pool_zb, _ = hg._fetch_pool("ZB", "2026-12-03")
pool_dt, _ = hg._fetch_pool("DT", "2026-12-03")
print("ZT", tc, len(pool_zt))
try:
    lad = hg.build_pm_ladder("2026-12-03", pool_zt, pool_zb, pool_dt)
    print("ladder ok", lad.get("n_zt"), lad.get("max_lb"), lad.get("dist_ind")[:3])
except Exception:
    traceback.print_exc()
# inspect weird rows
for x in pool_zt:
    for k in ("lbc", "zttj", "fund", "amount", "p", "fbt", "zbc", "hs"):
        if isinstance(x.get(k), (list, dict)) and k != "zttj":
            print("weird", x.get("n"), k, type(x.get(k)), x.get(k))
