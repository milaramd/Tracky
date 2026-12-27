#!/usr/bin/env bash
# Compiles the Rust server for Android: build-native.sh <abi>...
set -euo pipefail
cd "$(dirname "$0")/native"
sdk="${ANDROID_HOME:?set ANDROID_HOME}"
ndk="${ANDROID_NDK_HOME:-$(ls -d "$sdk"/ndk/* | sort -V | tail -1)}"
bin="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
api=30
for abi in "$@"; do
  case "$abi" in
    arm64-v8a) target=aarch64-linux-android ;;
    x86_64) target=x86_64-linux-android ;;
    *) echo "unknown abi $abi" >&2; exit 1 ;;
  esac
  env="${target//-/_}"
  export "CC_$env=$bin/$target$api-clang" "AR_$env=$bin/llvm-ar"
  export "CARGO_TARGET_${env^^}_LINKER=$bin/$target$api-clang"
  cargo build --release --target "$target"
  install -Dm644 "target/$target/release/libe46app.so" "../app/src/main/jniLibs/$abi/libe46app.so"
done
