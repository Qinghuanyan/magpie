import io, sys
P = "/opt/magpie/keepalive/raccoon_keepalive.py"
s = io.open(P, encoding="utf-8").read()
if "clear_lapsed" in s:
    print("already patched"); sys.exit(0)

anchor = 'AUTH_JSON = "/opt/magpie/data/plugin-auth.json"'
if anchor not in s: print("anchor missing: AUTH_JSON"); sys.exit(1)
s = s.replace(anchor, anchor + '\nLOGINS = "/opt/magpie/data/logins.json"', 1)

fn = '''
def clear_lapsed(now, dry):
    """Put back a raccoon account magpie marked lapsed while its token is
    still valid. magpie marks an account lapsed when a request or a refresh
    says the sign-in expired, and a lapsed account is kept out of routing and
    of magpie own keepalive for good - so one temporary 429 (the refresh
    endpoint rate limits) used to lose an account with weeks of token left.
    Only a token that is really expired stays lapsed (the password re-login
    below then renews it)."""
    try:
        ls = json.load(open(LOGINS, encoding="utf-8"))
    except Exception as e:
        print("  lapsed: cannot read logins:", e)
        return 0, 0
    auth = load_auth()
    cleared = expired = 0
    for l in ls:
        if l.get("agent") != "plugin:raccoon" or not l.get("lapsed"):
            continue
        rec = auth.get(l.get("home") or "") or {}
        exp = int(rec.get("expires") or 0)
        if exp > now:
            l["lapsed"] = ""
            cleared += 1
        else:
            expired += 1
    if cleared and not dry:
        with io.open(LOGINS, "w", encoding="utf-8") as f:
            json.dump(ls, f, ensure_ascii=False, indent=2)
    return cleared, expired

def main():
'''
if "def main():" not in s: print("anchor missing: main"); sys.exit(1)
s = s.replace("def main():", fn, 1)

if "import io" not in s:
    s = s.replace("import base64", "import base64\nimport io", 1)

call_anchor = "    now = int(time.time())\n"
if call_anchor not in s: print("anchor missing: now"); sys.exit(1)
call = call_anchor + '    cleared, expired = clear_lapsed(now, a.dry_run)\n    if cleared or expired:\n        print("  lapsed: cleared %d (token still valid), still expired %d" % (cleared, expired))\n'
s = s.replace(call_anchor, call, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched: lapsed self-heal")
