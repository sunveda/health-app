#!/usr/bin/env bash
# Reproduce the iOS checks from a clean local snapshot without using a personal simulator.
set -euo pipefail
umask 077
if [[ $# == 0 ]]; then
  model=iPhone-15
elif [[ $# == 1 && "$1" == --ipad ]]; then
  model=iPad-A16
else
  echo "Usage: bash scripts/verify_ios_local.sh [--ipad]" >&2
  exit 2
fi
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

build=(xcodebuild -quiet -project HealthApp.xcodeproj -scheme HealthApp CODE_SIGNING_ALLOWED=NO)
"${build[@]}" -configuration Debug -sdk iphonesimulator -derivedDataPath "$work/debug" \
  -destination "platform=iOS Simulator,id=$device" -resultBundlePath "$work/HealthApp.xcresult" test
bash ../../scripts/verify_ios_results.sh "$work/HealthApp.xcresult" "$device"
debug="$work/debug/Build/Products/Debug-iphonesimulator/HealthApp.app"
cmp ../../packages/domain/native-samples/expense-review-samples.json "$debug/expense-review-samples.json"

"${build[@]}" -configuration Release -sdk iphoneos -destination 'generic/platform=iOS' \
  -derivedDataPath "$work/release" build
release="$work/release/Build/Products/Release-iphoneos/HealthApp.app"
python3 ../../scripts/ios_release_resources.py "$release"
python3 ../../scripts/release_metadata.py ios < "$release/Info.plist"
echo "Verified iOS tests and unsigned builds at $revision"
