#!/usr/bin/env python3
"""Download CC0 assets from Poly Haven into blender/assets/ph/<name>/ (md5-checked, skips what is there).
usage: polyhaven.py models 2k name name ...  |  polyhaven.py textures 2k name ...  |  polyhaven.py hdris 2k name ..."""
import concurrent.futures as cf, hashlib, json, os, sys, urllib.request
kind, res, names = sys.argv[1], sys.argv[2], sys.argv[3:]
ROOT = os.path.join(os.path.dirname(__file__), "..", "blender", "assets", "ph")
UA = {"User-Agent": "asset-fetch/1.0"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
jobs = []
for n in names:
    try: d = json.loads(get(f"https://api.polyhaven.com/files/{n}"))
    except Exception as e: print("NOT FOUND", n, e); continue
    base = os.path.realpath(os.path.join(ROOT, n))
    if kind == "hdris":
        f = d["hdri"][res]["hdr"]; jobs.append((f, os.path.join(base, f"{n}.hdr"))); continue
    if kind == "models":
        f = d["blend"][res]["blend"]
        jobs.append((f, os.path.join(base, f"{n}.blend")))
        for rel, x in f.get("include", {}).items():
            p = os.path.realpath(os.path.join(base, rel)); assert p.startswith(base + os.sep), rel
            jobs.append((x, p))
    else:
        for m, out in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("Displacement", "disp")):
            if m in d: jobs.append((d[m][res]["jpg"], os.path.join(base, f"{out}.jpg")))
def one(j):
    x, p = j
    if os.path.exists(p) and os.path.getsize(p) == x["size"]: return 0
    os.makedirs(os.path.dirname(p), exist_ok=True)
    b = get(x["url"])
    if hashlib.md5(b).hexdigest() != x["md5"]: raise SystemExit("md5 mismatch " + p)
    open(p, "wb").write(b); return len(b)
with cf.ThreadPoolExecutor(8) as e: r = list(e.map(one, jobs))
print(f"{len(names)} {kind}, {len(r)} files, {sum(r)/1e6:.0f} MB new")
