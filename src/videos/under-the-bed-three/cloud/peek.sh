#!/bin/bash
# Pictures and times of a run that may still be working. usage: cloud/peek.sh <run id> <name> [columns] [height]
cd "$(cd "$(dirname "$0")" && pwd)/../../../.."; R=${REPO:-Haraldfriedrich119/Playground}; export GH_TOKEN=$(gh auth token --user "${R%%/*}"); O=out/under-the-bed-three; D=$O/$2; mkdir -p "$D"; C=${3:-5}; H=${4:-640}
for n in $(gh api "repos/$R/actions/runs/$1/artifacts?per_page=100" -q '.artifacts[].name' | grep '^r-'); do [ -d "$D/$n" ] || gh run download "$1" -R "$R" -n "$n" -D "$D/$n" & done; wait
gh run view "$1" -R "$R" --json jobs -q '.jobs[]|select(.conclusion=="success" and (.name|startswith("render")))|.databaseId' | while read -r j; do gh api "repos/$R/actions/jobs/$j/logs" 2>/dev/null | grep -aE "FRAME|ERROR|FAILED|WARN.*GL|PART " | cut -c30-700 & done; wait
L=($(find "$D" -name "*.png" | awk -F/ '{print $NF" "$0}' | sort | cut -d' ' -f2)); a=(); f=""; g=""; n=${#L[@]}; for i in "${!L[@]}"; do a+=(-i "${L[$i]}"); f+="[$i]scale=-2:$H[v$i];"; g+="[v$i]"; l+="$(( i % C * H * 9 / 16 ))_$(( i / C * H ))|"; done; echo "${L[@]##*/}"
[ "$n" -gt 1 ] && ffmpeg -v error -y "${a[@]}" -filter_complex "$f${g}xstack=inputs=$n:layout=${l%|}:fill=black" -q:v 2 -frames:v 1 "$O/$2.jpg"
