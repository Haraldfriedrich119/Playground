#!/usr/bin/env python3
"""CC0 assets from Poly Haven for the browser → public/under-the-bed-three/ph/<name>/ (md5-checked).  polyhaven.py models|textures <res> name …"""
import concurrent.futures as cf, hashlib, json, os, sys, urllib.request
kind, res, names = sys.argv[1], sys.argv[2], sys.argv[3:]; ROOT = "public/under-the-bed-three/ph"; UA = {"User-Agent": "asset-fetch/1.0"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
jobs = []
for n in names:
    d = json.loads(get(f"https://api.polyhaven.com/files/{n}")); base = os.path.realpath(os.path.join(ROOT, n))
    if kind == "models":
        f = d["gltf"][res]["gltf"]; jobs.append((f, os.path.join(base, f"{n}.gltf")))
        for rel, x in f.get("include", {}).items(): p = os.path.realpath(os.path.join(base, rel)); assert p.startswith(base + os.sep), rel; jobs.append((x, p))
    else:
        for m, out in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")): jobs.append((d[m][res]["jpg"], os.path.join(base, f"{out}.jpg")))
def one(j):
    x, p = j
    if os.path.exists(p) and os.path.getsize(p) == x["size"]: return 0
    os.makedirs(os.path.dirname(p), exist_ok=True); b = get(x["url"])
    if hashlib.md5(b).hexdigest() != x["md5"]: raise SystemExit("md5 mismatch " + p)
    open(p, "wb").write(b); return len(b)
with cf.ThreadPoolExecutor(8) as e: r = list(e.map(one, jobs))
print(f"{len(names)} {kind}, {len(r)} files, {sum(r)/1e6:.0f} MB new")
