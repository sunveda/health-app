#!/usr/bin/env bash
# Reproduce the iOS checks from a clean local snapshot without using a personal simulator.
set -euo pipefail
umask 077
model=""
largest=false
for arg in "$@"; do
  case "$arg" in
    --ipad|--compact|--duo)
      if [[ -n "$model" ]]; then
        echo "Choose one simulator option: --ipad, --compact or --duo" >&2
        exit 2
      fi
      case "$arg" in
        --ipad) model=iPad-A16 ;;
        --compact) model=iPhone-SE-3rd-generation ;;
        --duo) model=iPhone-Duo ;;
      esac
      ;;
    --largest-text) largest=true ;;
    *) echo "Usage: bash scripts/verify_ios_local.sh [--ipad | --compact | --duo] [--largest-text]" >&2; exit 2 ;;
  esac
done
model="${model:-iPhone-15}"
root="$(cd "$(dirname "$0")/.." && pwd)"
revision="$(git -C "$root" rev-parse --verify HEAD)"
work="$(mktemp -d)"
device=""
cleanup() {
  if [[ -n "$device" ]]; then
    xcrun simctl shutdown "$device" >/dev/null 2>&1 || true
    xcrun simctl delete "$device" || echo "Could not remove simulator $device" >&2
  fi
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "Checking committed iOS sources at $revision on $model"
git -C "$root" archive "$revision" apps/ios packages/domain/native-samples scripts |
  tar -xf - -C "$work"
cd "$work/apps/ios"
xcodegen generate --spec project.yml
created="$(xcrun simctl create "HealthApp verification $$" "com.apple.CoreSimulator.SimDeviceType.$model")"
if [[ ! "$created" =~ ^[[:xdigit:]]{8}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{12}$ ]]; then
  echo "Expected the identifier of a new simulator" >&2
  exit 1
fi
device="$created"
PYTHONPATH=../../scripts python3 - "$device" <<'PY'
import subprocess
import sys
from ios_simulator_destination import BOOT_TIMEOUT_SECONDS
subprocess.run(["xcrun", "simctl", "bootstatus", sys.argv[1], "-b"],
               check=True, timeout=BOOT_TIMEOUT_SECONDS)
PY

check_text_size() {
  local actual
  actual="$(xcrun simctl ui "$device" content_size)"
  echo "Simulator text size $actual"
  if [[ "$actual" != "$size" ]]; then
    echo "Expected $size on the temporary simulator" >&2
    exit 1
  fi
}
if $largest; then
  size=accessibility-extra-extra-extra-large
  xcrun simctl ui "$device" content_size "$size"
  check_text_size
fi

build=(xcodebuild -quiet -project HealthApp.xcodeproj -scheme HealthApp CODE_SIGNING_ALLOWED=NO)
"${build[@]}" -configuration Debug -sdk iphonesimulator -derivedDataPath "$work/debug" \
  -destination "platform=iOS Simulator,id=$device" -resultBundlePath "$work/HealthApp.xcresult" test || {
  status=$?
  # The temporary bundle is removed on exit. Keep source locations in the log.
  if [[ -d "$work/HealthApp.xcresult" ]]; then
    xcrun xcresulttool get test-results tests --path "$work/HealthApp.xcresult" |
      PYTHONPATH=../../scripts python3 -c '
import json, sys
from ios_test_summary import report_failure_locations
report_failure_locations(json.load(sys.stdin), sys.stderr)
' || true
  fi
  exit "$status"
}
if $largest; then check_text_size; fi
bash ../../scripts/verify_ios_results.sh "$work/HealthApp.xcresult" "$device"
debug="$work/debug/Build/Products/Debug-iphonesimulator/HealthApp.app"
cmp ../../packages/domain/native-samples/expense-review-samples.json "$debug/expense-review-samples.json"

"${build[@]}" -configuration Release -sdk iphoneos -destination 'generic/platform=iOS' \
  -derivedDataPath "$work/release" build
release="$work/release/Build/Products/Release-iphoneos/HealthApp.app"
python3 ../../scripts/ios_release_resources.py "$release"
python3 ../../scripts/release_metadata.py ios < "$release/Info.plist"
echo "Verified iOS tests and unsigned builds at $revision"
