import io, sys

P = "/opt/magpie/plugins/raccoon/index.mjs"
s = io.open(P, encoding="utf-8").read()
if "only the current format is loaded" in s:
    print("already patched")
    sys.exit(0)

OLD = '''const __loadUsage = () => {
  try {
    const raw = JSON.parse(readFileSync(__usageFile(), "utf8"))
    for (const k of Object.keys(raw)) {
      const v = raw[k]
      if (v && typeof v.at === "number" && v.value) __usageCache.set(k, v)
    }
  } catch {}
}'''

NEW = '''const __loadUsage = () => {
  try {
    const raw = JSON.parse(readFileSync(__usageFile(), "utf8"))
    for (const k of Object.keys(raw)) {
      const v = raw[k]
      // Local patch (2026-11-28): only the current format is loaded: a
      // canonical account id (Raccoon-pu-...) and a reading with windows.
      // An older build wrote 33 entries keyed lower-case with at 0 and the
      // card's own shape; they were loaded and saved back forever, and one
      // read as "always expired" would ask the vendor on every look. They
      // are dropped here, and the next save leaves them out.
      if (!v || typeof v.at !== "number" || !v.at || !v.value) continue
      if (!k.startsWith("Raccoon-")) continue
      if (!Array.isArray(v.value.windows)) continue
      __usageCache.set(k, v)
    }
  } catch {}
}'''

if OLD not in s:
    print("anchor missing: __loadUsage")
    sys.exit(1)
s = s.replace(OLD, NEW, 1)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched: loadUsage accepts only the current format")
