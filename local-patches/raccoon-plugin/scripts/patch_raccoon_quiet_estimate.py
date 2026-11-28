import io, sys

P = "/opt/magpie/plugins/raccoon/index.mjs"
s = io.open(P, encoding="utf-8").read()
if "__withQuiet" in s and "loggedSpend(usageAccount(a)" in s:
    print("already patched")
    sys.exit(0)

# 1) quiet pass helper, before __quietNow
a1 = "const __quietNow = () => {"
helper = '''// Local patch (2026-11-28): a check-in must reach the vendor even in quiet
// hours (00:05 grants the day's credits). Requests made inside __withQuiet
// pass the quiet-hour block; everything else still waits for 08:00.
let __quietPass = 0
const __withQuiet = async (fn) => { __quietPass++; try { return await fn() } finally { __quietPass-- } }

const __quietNow = () => {'''
if a1 not in s:
    print("anchor1 missing")
    sys.exit(1)
s = s.replace(a1, helper, 1)

# 2) fetch wrapper quiet branch: let a check-in's own calls through
a2 = '''    // Quiet hours: no automatic call reaches the vendor at all (quota reads,
    // check-ins, token refresh). Chat still goes through, and a reading already
    // cached keeps being served.
    if (__quietNow()) {'''
b2 = '''    // Quiet hours: no automatic call reaches the vendor at all (quota reads,
    // check-ins, token refresh). Chat still goes through, and a reading already
    // cached keeps being served. A check-in's own calls pass (__withQuiet).
    if (__quietNow() && __quietPass === 0) {'''
if a2 not in s:
    print("anchor2 missing")
    sys.exit(1)
s = s.replace(a2, b2, 1)

# 3) checkin hook: run performCheckIn inside the quiet pass
n = s.count("return await performCheckIn(a, saveAuth)")
if n < 1:
    print("anchor3 missing")
    sys.exit(1)
s = s.replace("return await performCheckIn(a, saveAuth)",
              "return await __withQuiet(() => performCheckIn(a, saveAuth))")

# 4) usage quiet branch: serve the local estimate so routing moves at night
a4 = '''          if (__quietNow()) {
            return __hit ? { ...__hit.value, cached: true } : {}
          }'''
b4 = '''          if (__quietNow()) {
            // Local patch (2026-11-28): between 00:05 and 08:00 the vendor is
            // not asked, so the day's spend is counted from magpie's own
            // usage.jsonl (tokens * 753/M, capped at 300). That keeps the
            // Daily pool window moving while tasks run at night: once the
            // estimate reaches 300 the account reads spent and routing moves
            // on to the next daily pool.
            const __est = Math.min(300, loggedSpend(usageAccount(a), beijingTodayKey()))
            if (__hit) {
              const v = { ...__hit.value }
              v.windows = (v.windows || []).map((w) =>
                w.name === "Daily pool"
                  ? { ...w,
                      used: Math.max(Number(w.used) || 0, (100 * __est) / 300),
                      amount: Math.max(Number(w.amount) || 0, __est),
                      display: `${Math.round(Math.max(Number(w.amount) || 0, __est))} / 300` }
                  : w)
              return { ...v, cached: true }
            }
            return {
              windows: [{
                name: "Daily pool",
                used: (100 * __est) / 300,
                display: `${Math.round(__est)} / 300`,
                amount: __est,
                limit: 300,
                unit: "credits",
              }],
              user: a.cardName || a.accountId || a.uid,
              cached: true,
            }
          }'''
if a4 not in s:
    print("anchor4 missing")
    sys.exit(1)
s = s.replace(a4, b4, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched: quiet-hour estimate + check-in quiet pass")
