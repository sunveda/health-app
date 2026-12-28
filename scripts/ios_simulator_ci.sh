#!/usr/bin/env bash
# Run from apps/ios in both steps so Xcode looks up the same test products.
set -euo pipefail
shared=(
  -project HealthApp.xcodeproj -scheme HealthApp
  -configuration Debug -sdk iphonesimulator
  -derivedDataPath "${RUNNER_TEMP:?}/HealthApp-derived"
  -destination "${IOS_DESTINATION:?}"
  CODE_SIGNING_ALLOWED=NO
)
case "${1:-}" in
  build-for-testing)
    exec xcodebuild "${shared[@]}" build-for-testing
    ;;
  test-without-building)
    exec xcodebuild "${shared[@]}" -resultBundlePath "$RUNNER_TEMP/HealthApp.xcresult" test-without-building
    ;;
  *)
    echo "Expected build-for-testing or test-without-building" >&2
    exit 2
    ;;
esac
