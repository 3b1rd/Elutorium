# Legacy single-target build

For Debian-compatible release builds run `bash rebuild-gecko.sh` instead. Do not run the legacy export after it.

# Fedora ARM64 cross-build
Run from the existing Elutorium 0.8.0 project root after extracting this kit there.

    ELUTORIUM_JOBS=8 bash Elutorium-0.9.5/cross-arm64.sh

Requires the patched Firefox 153.9.0 tree, clang++, lld, libclang, rustup stable with aarch64-unknown-linux-gnu, and a Fedora ARM64 development sysroot in build/sysroot-arm64. Override the latter with ELUTORIUM_SYSROOT. Use --configure-only to stop before compilation. ELUTORIUM_NO_WASM_SANDBOX=1 disables Wasm library isolation for local development if WASI headers are unavailable.

The first link probe uses the original sysroot. A failed probe triggers a private library view under build/elutorium-arm64-view. Missing runtime files require installing ARM64 glibc packages. A view cannot supply missing binaries.

The cross-build leaves engine and obj-elutorium alone. Find the Gecko archive under build/firefox-153.9.0/obj-elutorium-aarch64/dist. Run bash Elutorium-0.9.5/export-gecko.sh arm64 and then bash Elutorium-0.9.5/package.sh arm64 to build all three packages.
