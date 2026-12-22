#!/bin/bash
# Start a cloud job of the Three.js version (nothing is rendered on the Mac).
# usage: cloud/pg.sh "<args, see workflow.yml>"  → run id        fetch (public repo, any account): gh run download <id> -R $REPO -D out/under-the-bed-three/<name>
set -euo pipefail
# Two GitHub accounts live in gh on this Mac: oskar14156 (active, keeps everything important) and Haraldfriedrich119 (only runs the render jobs).
# The second one is used per command through its token from the keychain; the active account is never switched and no token is written to a file.
cd "$(dirname "$0")/../../../.."; python3 -c "import ast;[ast.parse(open(f'src/videos/under-the-bed-three/cloud/{f}.py').read()) for f in ('people_export','people','polyhaven')]" && node --check src/videos/under-the-bed-three/cloud/render.mjs; REPO=${REPO:-Haraldfriedrich119/Playground}; B=motionshorts-three; ARGS=$1; W=out/under-the-bed-three/pg/$REPO
GH_TOKEN=$(gh auth token --hostname github.com --user "${REPO%%/*}" 2>/dev/null) || { echo "gh does not know the account ${REPO%%/*} yet: gh auth login" >&2; exit 2; }; export GH_TOKEN
[ -d "$W/.git" ] || { mkdir -p "$W"; git init -q "$W"; }
rsync -a --delete --exclude .git --exclude node_modules --relative package.json package-lock.json tsconfig.json src/index.under-the-bed-three.tsx src/videos/under-the-bed-three public/under-the-bed-three public/under-the-bed/words.json "$W/"
mkdir -p "$W/.github/workflows"; cp src/videos/under-the-bed-three/cloud/workflow.yml "$W/.github/workflows/motionshorts-voice.yml"; N=$(git config user.name); cd "$W"
git add -Af; git -c user.name="$N" -c user.email=oskar14156@users.noreply.github.com commit -qm "three: $ARGS" --allow-empty
git -c credential.helper= -c credential.helper='!gh auth git-credential' push -q --force "https://github.com/$REPO.git" "HEAD:refs/heads/$B" >../push.log 2>&1 || { cat ../push.log >&2; exit 1; }
H=$(git rev-parse HEAD); gh workflow run motionshorts-voice.yml -R "$REPO" --ref "$B" -f slug=under-the-bed-three -f args="$ARGS" >/dev/null
for _ in 1 2 3 4 5 6; do sleep 4; I=$(gh run list -R "$REPO" -b "$B" -c "$H" -L 1 --json databaseId -q '.[0].databaseId'); [ -n "$I" ] && break; done; echo "$I"
