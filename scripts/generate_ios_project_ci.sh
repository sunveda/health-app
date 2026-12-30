#!/usr/bin/env bash
# Run from apps/ios. Avoid a Homebrew source build on the Intel retry runner.
set -euo pipefail
version=2.49.1
asset_id=862487951
sha256=85a9fc411a8d0c1679093b9cd56f6cc4d6b360758eb8a0819cc730e10730f63b
work="$(mktemp -d "${RUNNER_TEMP:?}/xcodegen.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
(
  cd "$work"
  download=(curl --disable --proto '=https' --proto-redir '=https' --fail --silent --show-error
    --location --connect-timeout 15 --max-time 90 --output xcodegen.zip)
  "${download[@]}" --retry 2 \
    "https://github.com/yonaskolb/XcodeGen/releases/download/$version/xcodegen.zip" || {
    status=$?
    if [[ "$status" != 28 ]]; then exit "$status"; fi
    # Try the same release asset once via GitHub's API after a timeout.
    # Neither a bad checksum nor an HTTP error can trigger this fallback.
    rm -f xcodegen.zip
    echo "XcodeGen download timed out. Trying the pinned GitHub release asset." >&2
    "${download[@]}" --header 'Accept: application/octet-stream' \
      "https://api.github.com/repos/yonaskolb/XcodeGen/releases/assets/$asset_id"
  }
  echo "$sha256  xcodegen.zip" | shasum -a 256 -c -
  unzip -q xcodegen.zip
)
"$work/xcodegen/bin/xcodegen" generate --spec project.yml
