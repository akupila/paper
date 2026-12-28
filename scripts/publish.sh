#!/usr/bin/env bash
# Builds the site and publishes it with GitHub Pages, as the only commit on the gh-pages branch: the packed cities are generated, so they stay out of main.
set -euo pipefail
cd "$(dirname "$0")/.."; root=$PWD; url=$(git remote get-url origin); name=$(git config user.name); mail=$(git log -1 --format=%ae)
for c in nyc tokyo paris dubai helsinki; do [ -f "public/world/$c/city.pak" ] && [ -f "public/world/$c/wind.pak" ] && [ -f "public/world/$c/signs.webp" ] && [ -f "public/world/$c/boats.json" ] || { echo "$c is not packed: pnpm assets:pack"; exit 1; }; done
[ -f public/world/crowd/models.pak ] || { echo "the evening crowd is not packed: node scripts/pack.mjs crowd"; exit 1; }
[ -f public/tex/detail-s.avif ] && [ -f public/world/paris/signs-s.webp ] || { echo "the pictures for phones are not packed: uv run scripts/pack_phone.py"; exit 1; }
pnpm build
dir=$(mktemp -d); trap 'rm -rf "$dir"' EXIT; cp -R "$root/dist/." "$dir"; rm -f "$dir"/menu/*.jpg; touch "$dir/.nojekyll"
cd "$dir"; git init -q -b gh-pages; git add -A; git -c user.name="$name" -c user.email="$mail" commit -q -m "Site built from $(git -C "$root" rev-parse --short HEAD)" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"; git push -f "$url" gh-pages
