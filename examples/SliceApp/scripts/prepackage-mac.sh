#!/bin/sh
# Builds the executable and assembles the UNSIGNED dist/mac/SliceApp.app. right-package signs, notarizes and packs it
# (scripts/release/finalize.mjs); nothing is signed here.
set -eu
cd "$(dirname "$0")/.."
swift build -c release
app=dist/mac/SliceApp.app
rm -rf dist/mac/SliceApp.app
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp .build/release/SliceApp "$app/Contents/MacOS/SliceApp"
cp Mac/Info.plist "$app/Contents/Info.plist"
printf 'APPL????' > "$app/Contents/PkgInfo"
