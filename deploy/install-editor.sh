#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p admin/vendor
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
npm pack monaco-editor@0.52.2 --pack-destination "$TMP"
tar -xzf "$TMP/monaco-editor-0.52.2.tgz" -C "$TMP"
cp -a "$TMP/package/min/vs" admin/vendor/
cp "$TMP/package/LICENSE" admin/vendor/MONACO-LICENSE
