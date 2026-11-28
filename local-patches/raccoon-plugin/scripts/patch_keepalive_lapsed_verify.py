import io, sys
P = "/opt/magpie/keepalive/raccoon_keepalive.py"
s = io.open(P, encoding="utf-8").read()
if "verify_access" in s:
    print("already patched"); sys.exit(0)

# helper: verify the access token is accepted before clearing a lapse
helper = '''
def verify_access(tok):
    """True when the vendor still accepts this access token (user_info 200).
    A token whose exp is in the future can still be revoked - these five
    accounts answered 401 AUTH_AUTHORIZATION_VERIFY_FAILED with 28.9 days
    left - so a lapse may only be cleared on the vendor's own word."""
    if not tok:
        return False
    req = urllib.request.Request(
        BASE + "/api/web/auth/v1/user_info",
        headers={"Authorization": "Bearer " + tok, "Accept": "application/json",
                 "User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"},
    )
    try:
        r = urllib.request.urlopen(req, timeout=25)
        return r.getcode() == 200
    except Exception:
        return False

def clear_lapsed(now, dry):
'''
s = s.replace("def clear_lapsed(now, dry):\n", helper, 1)

# inside clear_lapsed: verify before clearing
old = '''        if exp > now:
            l["lapsed"] = ""
            cleared += 1
        else:
            expired += 1'''
new = '''        if exp > now and (dry or verify_access(rec.get("access"))):
            l["lapsed"] = ""
            cleared += 1
        else:
            expired += 1'''
if old not in s:
    print("anchor missing: clear body"); sys.exit(1)
s = s.replace(old, new, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched: lapse cleared only after the vendor accepts the token")
