#!/usr/bin/env bash
# Bundles everything needed to deploy the NetOps Portal Dashboard Manager
# into a single tarball, so it can be handed to someone (or downloaded) as
# one file with nothing missing.
#
# Usage:
#   ./package.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VERSION="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unversioned")"
OUT_DIR="${SCRIPT_DIR}/dist"
OUT_FILE="${OUT_DIR}/portal-dash-mgr-${VERSION}.tar.gz"

# Everything needed to build and run the app -- app code, container
# definition, and the deployment script. Keep this list in sync with what a
# fresh deployment actually needs; it's an explicit include list (not
# "whatever git tracks") so stray dev-tooling files never end up in a
# package by accident. CHANGELOG.md, USER_GUIDE.md, TECHNICAL.md, and the
# install PDF are deliberately excluded -- reference/dev docs, not deployment
# requirements.
FILES=(
  app.py
  requirements.txt
  Dockerfile
  docker-compose.yml
  deploy.sh
  templates/index.html
  templates/url.html
  templates/database.html
  README.md
)

for f in "${FILES[@]}"; do
  if [ ! -e "$f" ]; then
    echo "Missing expected file: $f" >&2
    exit 1
  fi
done

mkdir -p "$OUT_DIR"
tar -czf "$OUT_FILE" --transform 's,^,portal-dash-mgr/,' "${FILES[@]}"

echo "Created ${OUT_FILE}"
echo
echo "Contents:"
tar -tzf "$OUT_FILE"
