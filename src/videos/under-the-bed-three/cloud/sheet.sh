#!/bin/bash
# Fetch a run and lay its pictures side by side. usage: cloud/sheet.sh <run id> <name> [height]   → out/under-the-bed-three/<name>.jpg
H=$(cd "$(dirname "$0")" && pwd); cd "$H/../../../.."; O=out/under-the-bed-three; "$H"/get.sh "$1" "$2" 2>/dev/null | grep -vE "PART|ASSET|\.png$" | cut -c1-420
L=($(find $O/$2 -name "*.png" | awk -F/ '{print $NF" "$0}' | sort | cut -d' ' -f2)); n=${#L[@]}; [ $n -gt 0 ] || exit 1; a=(); f=""; for i in "${!L[@]}"; do a+=(-i "${L[$i]}"); f+="[$i]scale=-2:${3:-960}[v$i];"; g+="[v$i]"; echo "$i ${L[$i]##*/}"; done
[ $n -gt 1 ] && ffmpeg -v error -y "${a[@]}" -filter_complex "$f${g}hstack=inputs=$n" -q:v 2 $O/$2.jpg || ffmpeg -v error -y -i "${L[0]}" -q:v 2 $O/$2.jpg
