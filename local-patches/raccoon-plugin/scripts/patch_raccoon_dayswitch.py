import io, sys

P = "/opt/magpie/plugins/raccoon/index.mjs"
s = io.open(P, encoding="utf-8").read()
if "__hitToday" in s:
    print("already patched")
    sys.exit(0)

# 1) the TTL hit must be today's reading, or yesterday's 82% is served past midnight
OLD1 = '''          if (__hit && Date.now() - __hit.at < __ttl) {
            return { ...__hit.value, cached: true }
          }'''
NEW1 = '''          if (__hit && Date.now() - __hit.at < __ttl && beijingTodayKey(__hit.at) === beijingTodayKey()) {
            // Local patch (2026-11-29): a cache written before the day turned
            // is not served - it is yesterday's Daily pool (82% at 23:37
            // stayed on the card past midnight).
            return { ...__hit.value, cached: true }
          }'''
if OLD1 not in s:
    print("anchor missing: ttl hit")
    sys.exit(1)
s = s.replace(OLD1, NEW1, 1)

# 2) the quiet estimate merges only today's cached window
OLD2 = '''            const __est = Math.min(300, loggedSpend(usageAccount(a), beijingTodayKey()))
            if (__hit) {'''
NEW2 = '''            const __today = beijingTodayKey()
            const __est = Math.min(300, loggedSpend(usageAccount(a), __today))
            // Local patch (2026-11-29): only today's cached window is merged;
            // max() with yesterday's kept yesterday's 82% on the card.
            const __hitToday = __hit && __hit.at && beijingTodayKey(__hit.at) === __today
            if (__hitToday) {'''
if OLD2 not in s:
    print("anchor missing: quiet estimate")
    sys.exit(1)
s = s.replace(OLD2, NEW2, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched: cache and quiet estimate are scoped to the Beijing day")
