# Raccoon plugin — local patches

The `raccoon` provider plugin (`@magpie-community/plugins/packages/raccoon`)
as deployed on 47.108.163.198, plus the patch scripts that made it. The
upstream package is not ours; this directory keeps the exact file the server
runs so the patches survive a reinstall, and so a later upgrade can re-apply
them.

Deployed at `/opt/magpie/plugins/raccoon/index.mjs` (backups
`*.bak-20261128`, `*.bak-20261128b`).

## Patches in index.mjs

1. **Refresh classification** — `isRefreshRefused(status)`: only 400/401/403
   mark the sign-in expired; 429/408/5xx/network stay retryable. Before this
   any 4xx (including the refresh endpoint's own 429) made magpie write a
   permanent `lapsed` mark.
2. **Quiet-hour estimate** — between 00:05 and 08:00 the usage hook serves a
   Daily pool window estimated from magpie's `usage.jsonl` (753 credits/M
   tokens, capped at 300) instead of the old cache, so an account that spends
   its 300 at night reads spent and DailyFirst moves on.
3. **Check-in quiet pass** — `__withQuiet()` lets the check-in's own calls
   through the 0–8 quiet window (the 00:05 check-in grants the day's credits).
4. **Usage cache load** — `__loadUsage()` accepts only the current format
   (`Raccoon-…`, `at > 0`, `value.windows` an array); 33 lower-case `at: 0`
   leftovers from an earlier build are dropped instead of being carried
   forever.
5. **Cross-day scope** — the TTL cache hit and the quiet-hour estimate are
   scoped to the Beijing day: a cache written before midnight is not served,
   and an old window is not merged by `max()`. Before this the card kept
   yesterday's 82% past 00:00.

## Patch scripts

| script | what it does |
|---|---|
| `patch_raccoon_quiet_estimate.py` | adds 1, 2 and 3 to `index.mjs` |
| `patch_raccoon_loadusage.py` | narrows `__loadUsage` (patch 4) |
| `patch_raccoon_dayswitch.py` | scopes the cache and quiet estimate to the day (patch 5) |
| `patch_keepalive_lapsed_selfheal.py` | adds `clear_lapsed()` to `raccoon_keepalive.py` |
| `patch_keepalive_lapsed_verify.py` | makes `clear_lapsed` verify the token with the vendor first |
| `patch_keepalive_probe.py` | adds `--probe` / `--estimate` modes to `raccoon_keepalive.py` |

Helper scripts (not patches): `racoon_balance_walk.py` (slow per-account
balance walk), `racoon_daily_probe5.py` (5-account daily-grant probe).

## Server-side companion files (not in this repo)

- `settings.json`: `checkinAt = "00:05"`.
- `providers.json`: raccoon `routing=daily-first`, `sink=on`, `affinity=session`.
- `magpie-daily.service`: `--checkin --probe --days 7` at 09:05.
- `magpie-estimate.timer`: `--estimate` hourly 00:10–08:10.
