import io, sys

P = "/opt/magpie/keepalive/raccoon_keepalive.py"
s = io.open(P, encoding="utf-8").read()
if "def probe_all" in s:
    print("already patched")
    sys.exit(0)

# 1) a GET helper next to login()
a1 = "def jwt_exp(tok):"
helper = '''def get_json(path, tok, extra=None):
    req = urllib.request.Request(
        BASE + path,
        headers=dict({"Authorization": "Bearer " + tok, "Accept": "application/json",
                      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                     **(extra or {})))
    try:
        r = urllib.request.urlopen(req, timeout=30)
        return r.getcode(), json.loads(r.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace") or "{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return "ERR", {"error": str(e)[:120]}


def jwt_exp(tok):'''
if a1 not in s:
    print("anchor1 missing")
    sys.exit(1)
s = s.replace(a1, helper, 1)

# 2) probe_all before main()
a2 = "def main():"
probe = '''def beijing_day():
    return time.strftime("%Y-%m-%d", time.localtime(time.time() + 8 * 3600))


def probe_all(dry, gap=3.5):
    """Read every available account's balance once, slowly, and reset the
    day's local spend baseline (raccoon-daily-spend.json) so the plugin's
    quiet-hour estimate starts from the vendor's own reading at 09:00."""
    auth = load_auth()
    try:
        logins = json.load(open(LOGINS, encoding="utf-8"))
    except Exception:
        logins = []
    lapsed = set(l.get("home") for l in logins
                 if l.get("agent") == "plugin:raccoon" and l.get("lapsed"))
    now = int(time.time() * 1000)
    day = beijing_day()
    spend_path = "/opt/magpie/data/raccoon-daily-spend.json"
    try:
        spend = json.load(open(spend_path, encoding="utf-8"))
    except Exception:
        spend = {}
    ok = 0
    for i, (key, v) in enumerate(auth.items()):
        if not key.startswith("raccoon") or key in lapsed or (v.get("expires") or 0) <= now:
            continue
        if i:
            time.sleep(gap)
        code, d = get_json("/api/web/points/v1/balance", v.get("access") or "")
        data = d.get("data") or {}
        if code != 200:
            print("  probe %s: HTTP %s" % (masked(str(v.get("cardName") or key)), code))
            continue
        avail = data.get("available_points")
        daily = data.get("daily_points")
        seeded = max(0, 300 - min(int(daily or 0), 300))
        acc_id = str(v.get("accountId") or "")
        if acc_id and not dry:
            e = spend.get(acc_id) or {}
            if e.get("day") != day:
                spend[acc_id] = {"day": day, "start": avail, "seeded": seeded}
            else:
                spend[acc_id] = {"day": day, "start": e.get("start", avail),
                                 "seeded": max(int(e.get("seeded") or 0), seeded)}
        ok += 1
        print("  probe %s avail=%s daily=%s reward=%s" % (
            masked(str(v.get("cardName") or key)), avail, daily, data.get("reward_points")))
    if not dry:
        with io.open(spend_path, "w", encoding="utf-8") as f:
            json.dump(spend, f)
    print("  probe done: %d accounts, baseline day %s%s" % (ok, day, " (dry)" if dry else ""))


def main():'''
if a2 not in s:
    print("anchor2 missing")
    sys.exit(1)
s = s.replace(a2, probe, 1)

# 3) argv: --probe and --estimate
a3 = '    ap.add_argument("--checkin", action="store_true")'
b3 = '''    ap.add_argument("--checkin", action="store_true")
    ap.add_argument("--probe", action="store_true", help="read each balance once and reset the day's baseline")
    ap.add_argument("--estimate", action="store_true", help="ask magpie for the usage readings (quiet-hour estimate)")'''
if a3 not in s:
    print("anchor3 missing")
    sys.exit(1)
s = s.replace(a3, b3, 1)

# 4) run them in main after checkin block
a4 = '    accounts = json.load(open(ACCOUNTS, encoding="utf-8"))'
b4 = '''    if getattr(a, "estimate", False):
        p = subprocess.run([MAGPIE, "quota"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, env=ENV, timeout=600)
        out = (p.stdout or "") + (p.stderr or "")
        print("  estimate: magpie quota exit=%s lines=%d" % (p.returncode, len(out.splitlines())))

    if getattr(a, "probe", False):
        probe_all(a.dry_run)

    accounts = json.load(open(ACCOUNTS, encoding="utf-8"))'''
if a4 not in s:
    print("anchor4 missing")
    sys.exit(1)
s = s.replace(a4, b4, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched: probe + estimate modes")
