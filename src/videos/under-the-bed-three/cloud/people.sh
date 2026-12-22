#!/bin/bash
# people: Blender + MPFB (only used to pose CC0 bodies, nothing is rendered here) → public/under-the-bed-three/people
set -euo pipefail
W=$PWD/pp; D0=$PWD/dl; mkdir -p $W/app $D0
get() { [ -s "$D0/$1" ] || { curl -fL --retry 5 --retry-all-errors -sS -o "$D0/$1.part" "$2" && mv "$D0/$1.part" "$D0/$1"; }; }   # dl/ is kept in the Actions cache
get b.tar.xz https://download.blender.org/release/Blender5.2/blender-5.2.3-linux-x64.tar.xz;
get mpfb.zip https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip
get sys.zip https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip || get sys.zip https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip
sha256sum -c - <<S
c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad  $D0/mpfb.zip
b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107  $D0/sys.zip
S
[ "${1:-}" = fetch ] && exit 0
tar xJf $D0/b.tar.xz -C $W/app --strip-components 1
export BLENDER_USER_RESOURCES=$W/user; mkdir -p "$W/user"; sudo apt-get update -qq >/dev/null; sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6 libice6 python3-pil python3-numpy >/dev/null
$W/app/blender --command extension install-file -r user_default -e $D0/mpfb.zip; D=$W/user/extensions/.user/user_default/mpfb/data; mkdir -p "$D"; unzip -qo $D0/sys.zip -d "$D"
O=$PWD/public/under-the-bed-three/people; mkdir -p "$O"
$W/app/blender -b --python-exit-code 7 -P src/videos/under-the-bed-three/cloud/people_export.py -- "$O" ${1:-} > people.log 2>&1 || { tail -60 people.log; exit 1; }
grep -E "^(PART|ASSET)|Error|part failed" people.log
python3 - "$O/tex" <<'P'
import glob, os, sys
import numpy as np
from PIL import Image
for f in glob.glob(sys.argv[1] + "/*.png"):
    im = Image.open(f); n = os.path.basename(f); srgb = not ("normal" in n or "_ao" in n)
    if n == "female_casualsuit01_diffuse.png":   # plain blue-grey shirt instead of the printed one: keep only its shading
        a = np.asarray(im.convert("RGB")).astype(np.float32); ao = np.asarray(Image.open(f.replace("diffuse", "ao")).convert("L").resize(im.size)).astype(np.float32) / 255 if os.path.exists(f.replace("diffuse", "ao")) else 1
        H, W = a.shape[:2]; y, x = np.mgrid[0:H, 0:W]; m = (y < .43 * H) | ((x > .757 * W) & (y > .55 * H)); r = np.random.default_rng(1).normal(0, 3, (H, W)); c = np.array([78, 96, 104], np.float32)[None, None] * (.55 + .45 * np.asarray(ao))[..., None] + r[..., None]; a[m] = c[m]; im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im = im.convert("RGBA" if srgb and im.mode in ("RGBA", "LA", "P") else "RGB")
    if max(im.size) > 2048: im.thumbnail((2048, 2048), Image.LANCZOS)
    im.save(f[:-4] + (".webp" if srgb else ".jpg"), quality=92); os.remove(f)
P
rm -rf "$W"; ls -la "$O" "$O/tex"
