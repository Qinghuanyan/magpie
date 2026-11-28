#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe the daily 300 grant on 5 raccoon accounts: read today's income bills,
hit setting_info (the desktop client's call that hands out the day's points),
then read the bills again and report the new daily_grant.

Read-only except for setting_info, which is the official trigger: it may hand
out today's 300. Tokens are read from plugin-auth.json; lapsed accounts are
skipped.
"""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://xiaohuanxiong.com"
AUTH = "/opt/magpie/data/plugin-auth.json"
LOGINS = "/opt/magpie/data/logins.json"
CST = timezone(timedelta(hours=8))
N = 5

auth = json.load(open(AUTH, encoding="utf-8"))
logins = json.load(open(LOGINS, encoding="utf-8"))
lapsed = set(l.get("home") for l in logins if l.get("agent") == "plugin:raccoon" and l.get("lapsed"))
now = time.time() * 1000
cands = [(k, v) for k, v in auth.items()
         if k.startswith("raccoon") and k not in lapsed and (v.get("expires") or 0) > now]
print("available accounts:", len(cands), "| lapsed skipped:", len(lapsed))


def call(path, tok, headers=None):
    req = urllib.request.Request(
        BASE + path,
        headers={"Authorization": "Bearer " + tok, "Accept": "application/json",
                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        r = urllib.request.urlopen(req, timeout=30)
        return r.getcode(), json.loads(r.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8", "replace") or "{}")
        except Exception:
            body = {}
        return e.code, body
    except Exception as e:
        return "ERR", {"error": str(e)[:100]}


def bills(tok):
    code, d = call("/api/web/points/v1/bills?type=income&paging.limit=60", tok)
    items = (d.get("data") or {}).get("items") or []
    return code, items


def grant_sum(items, day):
    total = 0
    for it in items:
        pts = it.get("points") or 0
        ts = str(it.get("grant_at") or it.get("created_at") or "")
        if it.get("biz_type") == "daily_grant" and pts > 0 and ts[:10] == day:
            total += pts
    return total


day = datetime.now(CST).strftime("%Y-%m-%d")
print("beijing day:", day)
for key, v in cands[:N]:
    name = str(v.get("cardName") or v.get("phone") or key)
    tok = v["access"]
    c1, before = bills(tok)
    before_today = grant_sum(before, day)
    code, info = call("/api/web/office/v3/setting_info", tok, {
        "X-Client-Platform": "desktop-windows",
        "X-Client-Version": "v1.0.0",
        "X-Raccoon-Language": "zh",
    })
    data = info.get("data") or {}
    time.sleep(1.2)
    c2, after = bills(tok)
    after_today = grant_sum(after, day)
    print("%s | bills:%s/%s | today_before:%s | setting_info:%s daily_points:%s avail:%s | today_after:%s | new:%s"
          % (name[-4:], c1, c2, before_today, code,
             data.get("daily_points"), data.get("available_points"),
             after_today, after_today - before_today))
