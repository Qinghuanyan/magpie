#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Walk every available raccoon account's balance, slowly, and report the
pools: available / daily_points / monthly / reward / topup.

Read-only. Skips lapsed accounts. Sleeps 3.5s between accounts so the vendor
sees no burst (the same reason the plugin staggers its reads).
"""
import json
import time
import urllib.error
import urllib.request

BASE = "https://xiaohuanxiong.com"
AUTH = "/opt/magpie/data/plugin-auth.json"
LOGINS = "/opt/magpie/data/logins.json"
GAP = 3.5

auth = json.load(open(AUTH, encoding="utf-8"))
logins = json.load(open(LOGINS, encoding="utf-8"))
lapsed = set(l.get("home") for l in logins if l.get("agent") == "plugin:raccoon" and l.get("lapsed"))
now = time.time() * 1000
cands = [(k, v) for k, v in auth.items()
         if k.startswith("raccoon") and k not in lapsed and (v.get("expires") or 0) > now]
print("available accounts:", len(cands), "| lapsed skipped:", len(lapsed))

rows = []
for i, (key, v) in enumerate(cands):
    name = str(v.get("cardName") or v.get("phone") or key)
    req = urllib.request.Request(
        BASE + "/api/web/points/v1/balance",
        headers={"Authorization": "Bearer " + v["access"], "Accept": "application/json",
                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        d = json.loads(r.read().decode("utf-8", "replace") or "{}")
        data = d.get("data") or {}
        row = (name[-4:], r.getcode(), data.get("available_points"), data.get("daily_points"),
               data.get("monthly_points"), data.get("reward_points"), data.get("topup_points"))
    except urllib.error.HTTPError as e:
        row = (name[-4:], e.code, None, None, None, None, None)
    except Exception as e:
        row = (name[-4:], "ERR", str(e)[:40], None, None, None, None)
    rows.append(row)
    print("%-6s http=%-4s avail=%-8s daily=%-6s monthly=%-6s reward=%-6s topup=%s"
          % (row[0], row[1], row[2], row[3], row[4], row[5], row[6]))
    if i + 1 < len(cands):
        time.sleep(GAP)

ok = [r for r in rows if r[1] == 200]
print("---")
print("200:", len(ok), "/", len(rows))
print("daily>0:", sum(1 for r in ok if isinstance(r[3], (int, float)) and r[3] > 0))
print("daily sum:", sum(r[3] for r in ok if isinstance(r[3], (int, float))))
print("reward sum:", sum(r[5] for r in ok if isinstance(r[5], (int, float))))
print("avail sum:", sum(r[2] for r in ok if isinstance(r[2], (int, float))))
