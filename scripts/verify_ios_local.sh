#!/usr/bin/env bash
# Reproduce the iOS checks from a clean local snapshot without using a personal simulator.
set -euo pipefail
umask 077
model=""
largest=false
pinned=false
build_only=false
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
    --build-only) build_only=true ;;
    --pinned-generator) pinned=true ;;
    *) echo "Usage: bash scripts/verify_ios_local.sh [--ipad | --compact | --duo] [--largest-text] [--build-only] [--pinned-generator]" >&2; exit 2 ;;
  esac
done
if $build_only && { [[ -n "$model" ]] || $largest; }; then
  echo "Choose --build-only separately from device and text size options." >&2
  exit 2
fi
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

if $build_only; then
  echo "Checking iOS packages at $revision without running simulator tests"
else
  echo "Checking committed iOS sources at $revision on $model"
fi
# BSD tar can finish before Git writes the trailing padding, causing SIGPIPE
# under pipefail. Finish the archive first so actual Git failures still stop us.
git -C "$root" archive "$revision" apps/ios packages/domain/native-samples scripts > "$work/source.tar"
tar -xf "$work/source.tar" -C "$work"
cd "$work/apps/ios"
if $pinned; then
  RUNNER_TEMP="$work" bash ../../scripts/generate_ios_project_ci.sh
elif command -v xcodegen >/dev/null 2>&1; then
  xcodegen generate --spec project.yml
else
  echo "Install XcodeGen or add --pinned-generator to download the verified CI version for this run." >&2
  exit 127
fi
build=(xcodebuild -quiet -project HealthApp.xcodeproj -scheme HealthApp CODE_SIGNING_ALLOWED=NO)
if $build_only; then
  "${build[@]}" -configuration Debug -sdk iphonesimulator -derivedDataPath "$work/debug" \
    -destination 'generic/platform=iOS Simulator' build-for-testing
  products="$work/debug/Build/Products/Debug-iphonesimulator"
  for bundle in HealthApp.app/PlugIns/HealthAppTests.xctest HealthAppUITests-Runner.app/PlugIns/HealthAppUITests.xctest; do
    binary="${bundle##*/}"
    executable="$products/$bundle/${binary%.xctest}"
    if [[ ! -f "$executable" || ! -s "$executable" || ! -x "$executable" ]]; then
      echo "Missing or invalid test executable in $bundle" >&2
      exit 1
    fi
  done
else
  created="$(xcrun simctl create "HealthApp verification $$" "com.apple.CoreSimulator.SimDeviceType.$model")"
  if [[ ! "$created" =~ ^[[:xdigit:]]{8}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{12}$ ]]; then
    echo "Expected the identifier of a new simulator" >&2
    exit 1
  fi
  device="$created"
  PYTHONPATH=../../scripts python3 - "$device" <<'PY'
import sys
from ios_simulator_destination import boot_simulator
try:
    boot_simulator(sys.argv[1])
except ValueError as error:
    sys.exit(str(error))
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

  "${build[@]}" -configuration Debug -sdk iphonesimulator -derivedDataPath "$work/debug" \
    -destination "platform=iOS Simulator,id=$device" -resultBundlePath "$work/HealthApp.xcresult" test || {
    status=$?
    # A cancelled run can leave a partial bundle. Keep the original exit code.
    python3 ../../scripts/ios_failed_run.py "$work/HealthApp.xcresult" || true
    exit "$status"
  }
  if $largest; then check_text_size; fi
  bash ../../scripts/verify_ios_results.sh "$work/HealthApp.xcresult" "$device"
fi
debug="$work/debug/Build/Products/Debug-iphonesimulator/HealthApp.app"
cmp ../../packages/domain/native-samples/expense-review-samples.json "$debug/expense-review-samples.json"
python3 ../../scripts/release_metadata.py ios-simulator < "$debug/Info.plist"

"${build[@]}" -configuration Release -sdk iphoneos -destination 'generic/platform=iOS' \
  -derivedDataPath "$work/release" build
release="$work/release/Build/Products/Release-iphoneos/HealthApp.app"
python3 ../../scripts/ios_release_resources.py "$release"
python3 ../../scripts/release_metadata.py ios < "$release/Info.plist"
if $build_only; then
  echo "Verified unsigned iOS builds and test bundles at $revision. Simulator tests were not run."
else
  echo "Verified iOS tests and unsigned builds at $revision"
fi
