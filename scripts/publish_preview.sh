#!/usr/bin/env bash
# Puts this branch next to the published game, at /<repository>/ios/, without touching the game itself. The cities are shared with it. Publishing the game again removes the preview.
set -euo pipefail
cd "$(dirname "$0")/.."; root=$PWD; url=$(git remote get-url origin); name=$(git config user.name); mail=$(git log -1 --format=%ae); repo=$(basename "$url" .git)
pnpm check; out=$(mktemp -d); dir=$(mktemp -d); trap 'rm -rf "$out" "$dir"' EXIT
pnpm exec vite build --base "/$repo/" --outDir "$out/dist" --emptyOutDir --config vite.preview.config.ts
git clone -q --depth 1 --branch gh-pages "$url" "$dir/site"; cd "$dir/site"
mkdir -p ios; cp "$out/dist/index.html" ios/index.html; cp -n "$out"/dist/assets/* assets/ || true
for f in "$root"/public/tex/*-s.avif; do cp "$f" tex/; done; for f in "$root"/public/world/*/signs-s.webp; do cp "$f" "world/$(basename "$(dirname "$f")")/"; done
git add -A; git -c user.name="$name" -c user.email="$mail" commit -q --amend -m "Site with a preview of $(git -C "$root" rev-parse --short HEAD) in ios/" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"; git push -f origin gh-pages
