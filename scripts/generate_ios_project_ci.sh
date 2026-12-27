#!/usr/bin/env bash
# Run from apps/ios. Avoid a Homebrew source build on the Intel retry runner.
set -euo pipefail
version=2.49.1
sha256=85a9fc411a8d0c1679093b9cd56f6cc4d6b360758eb8a0819cc730e10730f63b
work="$(mktemp -d "${RUNNER_TEMP:?}/xcodegen.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
(
  cd "$work"
  curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
    --retry 2 --connect-timeout 15 --max-time 90 --output xcodegen.zip \
    "https://github.com/yonaskolb/XcodeGen/releases/download/$version/xcodegen.zip"
  echo "$sha256  xcodegen.zip" | shasum -a 256 -c -
  unzip -q xcodegen.zip
)
"$work/xcodegen/bin/xcodegen" generate --spec project.yml
