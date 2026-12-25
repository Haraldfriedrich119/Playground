#!/bin/bash
# Extra CC0 assets of hallway-light (Poly Haven), on top of scripts/pov_assets.sh. Cloud only.
set -euo pipefail
python3 scripts/polyhaven.py textures 2k terrazzo_tiles
python3 scripts/polyhaven.py models 1k metal_toolbox covered_car
