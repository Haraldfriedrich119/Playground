#!/bin/bash
# Join the parts of a film run with a fresh sound mix. usage: cloud/join.sh <run id> <name> <parts>   → out/under-the-bed-three/<name>.mp4
set -euo pipefail
cd "$(cd "$(dirname "$0")" && pwd)/../../../.."; R=${REPO:-Haraldfriedrich119/Playground}; export GH_TOKEN=$(gh auth token --user "${R%%/*}"); O=out/under-the-bed-three; D=$O/$2; mkdir -p "$D/sound"
for i in $(seq 0 $(($3 - 1))); do [ -s "$D/r-$i/part_$(printf %02d "$i").mp4" ] || gh run download "$1" -R "$R" -n "r-$i" -D "$D/r-$i" & done; wait
.venv/bin/python scripts/pov_film.py - "$D/sound" 24 >/dev/null; ls "$D/sound"
for i in $(seq 0 $(($3 - 1))); do f=$D/r-$i/part_$(printf %02d "$i").mp4; [ -s "$f" ] || { echo "part $i is missing" >&2; exit 1; }; echo "file '$PWD/$f'"; done > "$D/list.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$D/list.txt" -c copy "$D/picture.mp4"; ffmpeg -v error -y -i "$D/picture.mp4" -i "$D/sound/mix.m4a" -map 0:v -map 1:a -vf "tpad=stop_mode=add:stop_duration=1:color=black" -c:v libx264 -preset veryfast -threads 3 -crf 19 -pix_fmt yuv420p -c:a copy -movflags +faststart "$O/$2.mp4"
ffprobe -v error -show_entries stream=codec_type,width,height,nb_frames,duration -of csv=p=0 "$O/$2.mp4"
