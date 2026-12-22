"""Motion check: one strip of pictures per shot from a joined film. usage: motion.py <film.mp4> <out dir> [pictures per shot]"""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
film, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 10
os.makedirs(out, exist_ok=True)
src = re.search(r"^DUR = dict\((.*)\)$", open("blender/under_the_bed.py").read(), re.M).group(1)
jobs, t = [], 0.0
for i, (k, d) in enumerate(re.findall(r"(\w+)=([\d.]+)", src)):
    jobs.append((i, k, t, float(d))); t += float(d)
def strip(j):
    i, k, a, d = j
    f = f"{out}/{i:02d}_{k}.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-ss", f"{a + .02:.3f}", "-t", f"{d - .04:.3f}", "-i", film, "-vf", f"fps={n / d:.4f},scale=240:-2,tile={n}x1", "-frames:v", "1", "-q:v", "3", f], check=True)
    return f
with ThreadPoolExecutor(3) as p: print("\n".join(p.map(strip, jobs)))
