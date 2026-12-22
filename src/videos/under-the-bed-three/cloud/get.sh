#!/bin/bash
# Wait for a cloud run, then fetch its pictures and logs. usage: cloud/get.sh <run id> <name>   → out/under-the-bed-three/<name>/
set -uo pipefail
cd "$(dirname "$0")/../../../.."; R=${REPO:-Haraldfriedrich119/Playground}; D=out/under-the-bed-three/$2; mkdir -p "$D"; export GH_TOKEN=$(gh auth token --user "${R%%/*}")
until [ "$(gh run view "$1" -R "$R" --json status -q .status 2>/dev/null)" = completed ]; do sleep 8; done
gh run view "$1" -R "$R" --json jobs -q '.jobs[]|[.name,.conclusion,.startedAt,.completedAt]|@tsv'
gh run download "$1" -R "$R" -D "$D" 2>&1 | head -3
gh run view "$1" -R "$R" --log 2>/dev/null | grep -E "FRAME|ERROR|FAILED|RETRY|PART |ASSET|rror:|exit code|MB new" | cut -f1,3- | cut -c1-600 | grep -v "TARGET_DOWNLOAD" > "$D/log.txt"; head -c 7000 "$D/log.txt"; find "$D" -name "*.png" | head -40
