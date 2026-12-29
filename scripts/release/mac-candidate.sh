#!/usr/bin/env bash
# macOS arm64 unsigned release candidate for SliceApp (right-git release-candidate lane, runs on the mac runner).
#   build  swift build -c release, assemble dist/mac/SliceApp.app (no signing), zip it. The signed DMG is made later (finalize.mjs)
#   check  unzip, check the app bundle structure, Mach-O arch, Info.plist identity, and that nothing is signed
# Nothing here signs or notarizes. Developer ID signing and notarization belong to the macos-sign job (protected `release`
# environment secrets), which is not provisioned yet.
set -euo pipefail
action="${1:-}"
repo="$(cd "$(dirname "$0")/../.." && pwd)"
app_dir="$repo/examples/SliceApp"
out_root="${RIGHT_GIT_ARTIFACT_ROOT:?RIGHT_GIT_ARTIFACT_ROOT is not set}"
dest="$out_root/sliceapp/macos/arm64"
zip="SliceApp_0.1.0_arm64-unsigned.app.zip"
app="$app_dir/dist/mac/SliceApp.app"

case "$action" in
  build)
    cd "$app_dir"
    xcodebuild -version || true
    swift --version
    sh scripts/prepackage-mac.sh
    mkdir -p "$dest"
    ditto -c -k --keepParent "$app" "$dest/$zip"
    swift_version="$(swift --version 2>&1 | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read().strip()))')"
    cat > "$dest/build-identity.json" <<JSON
{
  "schema": 1,
  "sourceRevision": "${RIGHT_GIT_SOURCE_REVISION:-}",
  "platform": "macos", "architecture": "arm64", "signed": false,
  "swiftVersion": $swift_version,
  "appZipSha256": "$(shasum -a 256 "$dest/$zip" | cut -d' ' -f1)",
  "appZipBytes": $(stat -f %z "$dest/$zip"),
  "executableSha256": "$(shasum -a 256 "$app/Contents/MacOS/SliceApp" | cut -d' ' -f1)"
}
JSON
    cat "$dest/build-identity.json"
    ;;
  check)
    cand="$dest/$zip"
    [[ -f "$cand" ]] || { echo "::error::candidate app archive missing: $cand"; exit 1; }
    expected="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["appZipSha256"])' "$dest/build-identity.json")"
    actual="$(shasum -a 256 "$cand" | cut -d' ' -f1)"
    [[ "$expected" == "$actual" ]] || { echo "::error::archive sha256 $actual differs from build identity $expected"; exit 1; }
    open="$(mktemp -d "${RUNNER_TEMP:-/tmp}/sliceapp-check-XXXXXX")"
    ditto -x -k "$cand" "$open"
    mapp="$open/SliceApp.app"
    for f in Contents/Info.plist Contents/MacOS/SliceApp; do [[ -e "$mapp/$f" ]] || { echo "::error::candidate app lacks $f"; exit 1; }; done
    plutil -lint "$mapp/Contents/Info.plist"
    [[ "$(plutil -extract CFBundleIdentifier raw "$mapp/Contents/Info.plist")" == "dev.orthic.sliceapp" ]] || { echo "::error::wrong CFBundleIdentifier"; exit 1; }
    [[ "$(plutil -extract CFBundleShortVersionString raw "$mapp/Contents/Info.plist")" == "0.1.0" ]] || { echo "::error::wrong version"; exit 1; }
    arch="$(lipo -archs "$mapp/Contents/MacOS/SliceApp")"
    [[ "$arch" == "arm64" ]] || { echo "::error::executable architecture is '$arch', expected arm64"; exit 1; }
    sig="$(codesign -dv --verbose=2 "$mapp" 2>&1 || true)"
    echo "$sig"
    if grep -q "Authority=" <<<"$sig"; then echo "::error::the candidate app carries a signing authority; this lane must be unsigned"; exit 1; fi
    if grep -q "TeamIdentifier=[A-Z0-9]" <<<"$sig"; then echo "::error::the candidate app carries a team identifier"; exit 1; fi
    echo "unsigned app candidate ok: sha256 $actual, arm64, dev.orthic.sliceapp 0.1.0"
    ;;
  *) echo "usage: mac-candidate.sh build|check" >&2; exit 2 ;;
esac
