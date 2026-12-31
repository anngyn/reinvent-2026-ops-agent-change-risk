#!/usr/bin/env bash
# Build ./repo: a git repository with the orders-api service on main and one
# branch per change in ./changes. Run it once before the hands-on parts.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf repo && mkdir repo && cp -R base/. repo/
cd repo
git init -q -b main
git add -A && git commit -qm "orders-api: create and get orders"
for patch in ../changes/*.diff; do
  name=$(basename "$patch" .diff)
  git checkout -q -b "change/$name" main
  git apply "$patch"
  git add -A && git commit -qm "$(sed -n 1p "../changes/$name.msg")"
done
git checkout -q main
git branch
