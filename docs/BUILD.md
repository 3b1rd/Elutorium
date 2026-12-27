# Build Elutorium

## Rebuild both engines on Fedora

Run `bash rebuild-gecko.sh` as a regular user on a Fedora x86_64 Gecko build host with Rustup stable, Clang, LLD, clang-devel, pkg-config, make and the existing Mozilla build dependencies. DNF installs missing apt, dpkg and python3-devel packages. The build normalizes escaped UTF-8 paths from pkg-config and checks GLib headers for both targets before compilation. APT downloads Bookworm packages from deb.debian.org with isolated state under build. dpkg-deb extracts each target without running Debian package scripts. No container or system APT configuration is required. The bundled public archive keyring contains the Debian 12 automatic, security and stable keys from debian-archive-keyring. Source and object files stay in build/. Use a path without spaces and allow space for two complete builds. Set ELUTORIUM_JOBS to control parallelism (default 4). Run again to resume. See build/bookworm.log.

The dual build downloads WASI SDK 27.0 for the x86_64 host, verifies SHA-256 and checks C and C++ linking before either target. For an existing compatible WASI sysroot, set ELUTORIUM_WASI_SYSROOT to its absolute path. Both process sandboxing and Wasm library isolation are checked before compilation. A missing toolchain stops configuration.

Both builds must pass version, architecture and symbol checks before SDK activation. Existing snapshots remain on disk. The previous link targets are recorded in previous-x86_64 and previous-aarch64 inside the new snapshot directory. No separate export command is needed. The legacy native and cross scripts have different targets and can overwrite these links if exported again.

## Package existing SDK engines

With both Bookworm-compatible Gecko 153.9.0 exports in the SDK, run this from the extracted source directory as your normal user.

```bash
bash package.sh all
```

The script checks the selected build tools and runs a single DNF install transaction with automatic confirmation for missing packages on Fedora. Only DNF uses sudo. Set ELUTORIUM_AUTO_INSTALL=0 to disable this. The SDK check command never installs packages. Initial packaging requires network access for SearXNG and Python dependencies. The source archive excludes the Gecko binaries. See [Rebuild both engines](#rebuild-both-engines-on-fedora) for first-time setup.

## DEB, RPM and Flatpak packages

Use rustup with stable Rust 1.89 or newer, Python 3.12+, uv, Bash and the relevant packaging tool (dpkg-deb or rpmbuild). The tested builder used uv 0.13.15. Install llvm-strip to reduce native wheel size. Packaging installs the Rust musl target for each CPU and compiles the launcher with rust-lld. Repackaging applies the startup JavaScript changes. Older SDK engines remain compatible but omit the new native parent optimizations. Rebuild both engines before measuring those changes. The build downloads CPython and binary wheels for each explicit target. The target interpreter never runs on the build host during cross-packaging.

```bash
cd Elutorium-1.2.1
# Reuse the exported engines on subsequent package builds
bash package.sh all check
bash package.sh all
# Single targets
bash package.sh all flatpak
bash package.sh all both  # DEB and RPM only
bash package.sh amd64 deb
bash package.sh arm64 rpm
```

The SDK lives in ~/.local/share/elutorium-sdk/gecko/153.9.0/ and respects XDG_DATA_HOME. Set ELUTORIUM_SDK to an absolute SDK root to override this location. Use rebuild-gecko.sh for the Bookworm release workflow. The separate export-gecko.sh script is for legacy native builds only.

Packaging checks SHA-256 and ELF architecture before building. It requires no Firefox source tree. Re-export after changes to compiled code or embedded browser resources. Keep source and build records for maintenance and distribution. The first run needs network access for SearXNG, CPython and wheels. Verify shared library compatibility on target systems.

Both architectures use org.gnome.Platform 50 and org.gnome.Sdk 50. The bundle points directly to Flathub. Building from a ZIP requires no published repository descriptor. Use `bash package.sh all flatpak` for both Flatpaks or `bash package.sh all` for all six packages. Verify the Fedora-built Gecko library requirements and launch on each target before publication. If the host Flatpak rejects a foreign architecture, run the matching target on a native builder with the exported SDK copied there. Flatpak bundles go to Elutorium-1.2.1/build/FLATPAKS/.

Outputs go to `Elutorium-1.2.1/build/DEBS/` and `Elutorium-1.2.1/build/RPMS/<arch>/`. Run targets sequentially in one checkout. [offline.py](../tools/offline.py) assembles the standalone interpreter and [locked libraries](../packaging/search.lock), checks the ELF architecture of the executable and native modules, and excludes pip and ensurepip. [vendor.py](../tools/vendor.py) verifies the upstream SearXNG runtime tree at revision `83df62b08fba75f8bc54de31e44a105291cbd125`. [stage.sh](../tools/stage.sh) installs the same payload for DEB and RPM under `/usr/lib/elutorium`. The interpreter and libraries are private to the application. Updating them requires rebuilding the package.

For a short offline check on a matching CPU, unpack the DEB and run the regular processors with offline responses. This checks Python imports and a local result without launching Gecko. Network namespaces must be enabled.

```bash
dpkg-deb -x elutorium_1.2.1-1_$(dpkg --print-architecture).deb unpacked
unshare -Urn env PATH=/nonexistent unpacked/usr/lib/elutorium/runtime/bin/python3.12 -ISB tests/offline_search.py unpacked/usr/lib/elutorium
```

## Native Gecko

```bash
# First build on a development host. Mozilla bootstrap may install packages.
bash tools/native.sh --bootstrap

# Subsequent builds, or a host with an existing Mozilla toolchain
ELUTORIUM_JOBS=2 bash tools/native.sh

```

[Source preparation](../tools/source.sh) verifies the upstream tarball before extraction. For offline source preparation, place `firefox-153.9.0esr.source.tar.xz` under `build/` first. The compiler toolchain and search worker have their own dependencies. [native.sh](../tools/native.sh) locks the build, syncs the UI and writes the log to `build/native.log`. Use `tail -f build/native.log` to watch progress. The script links `engine` to the completed `obj-elutorium/dist/bin` tree. Set `ELUTORIUM_PACKAGE=1` to run Mozilla's packaging step as well.

The [mozconfig](../packaging/mozconfig) targets size with `-Os` and disables WebRTC, Web Speech, system printing, the crash reporter, background tasks, WebDriver and the application updater. EME is disabled on x86_64. Video calls, speech APIs, DRM playback and printing can be unavailable. [lean.py](../tools/lean.py) selects server-only DevTools and removes several Firefox-specific configure defaults. Some related JS modules remain. [check_build.py](../tools/check_build.py) checks generated configuration values including sandbox and Places support.

The native build is experimental. A successful configure or a compiled object does not establish that the full browser links or runs. Keep a separate development checkout for testing with `ELUTORIUM_TEST_DRIVER=1`. Recreate the upstream tree when changing the pinned release or source transforms. Repeated builds sync the UI but do not reset arbitrary local source edits.

## Legacy single-target build

For Debian-compatible release builds run `bash rebuild-gecko.sh` instead. Do not run the legacy export after it.

### Fedora ARM64 cross-build
Run from the source root with a prepared Gecko tree.

    ELUTORIUM_JOBS=8 bash cross-arm64.sh

Requires the patched Firefox 153.9.0 tree, clang++, lld, libclang, rustup stable with aarch64-unknown-linux-gnu, and a Fedora ARM64 development sysroot in build/sysroot-arm64. Override the latter with ELUTORIUM_SYSROOT. Use --configure-only to stop before compilation. ELUTORIUM_NO_WASM_SANDBOX=1 disables Wasm library isolation for local development if WASI headers are unavailable.

The first link probe uses the original sysroot. A failed probe triggers a private library view under build/elutorium-arm64-view. Missing runtime files require installing ARM64 glibc packages. A view cannot supply missing binaries.

The cross-build leaves engine and obj-elutorium alone. Find the Gecko archive under build/firefox-153.9.0/obj-elutorium-aarch64/dist. Run bash export-gecko.sh arm64 and then bash package.sh arm64 to build all three packages.


## Search bytecode

Packaging uses a host-native CPython 3.12.16 managed by uv to precompile selected modules in the staged payload for both architectures. Override the host interpreter with ELUTORIUM_BUILD_PYTHON if needed. The generated bytecode assumes immutable, versioned package contents. Rebuild packages after source changes. The worker keeps runtime bytecode writes disabled.

The packaging overlay installs the shared Veil module into the staged browser archive. Launch the packaged browser to test Veil.

## Release signatures

If signing timed out or you built unsigned, keep the full build directory. From the project root run the following with your own primary fingerprint.

```bash
export ELUTORIUM_SIGN_KEY="YOUR_FULL_PRIMARY_FINGERPRINT"
bash package.sh sign
```

This command uses the existing six packages and checks them against the original full-build manifest in `build/SHA256SUMS`. It skips dependency setup, SDK checks and compilation. A missing or changed package stops signing. On success, upload the nine files in `build/release/`. Only sign builds you produced and trust.


Build with Cargo and the committed lockfile. Set `ELUTORIUM_SIGN_KEY` to the full fingerprint of the maintainer's GPG signing key and run `bash package.sh all`. Upload all nine files from `build/release/` together. This includes six packages, `SHA256SUMS`, `SHA256SUMS.asc` and the exported public certificate `Elutorium-release-key.asc`. Each successful full build replaces this folder. Partial builds leave it untouched. Without the variable the build produces seven files for local testing (packages and unsigned checksums). The full build rechecks the signature with the exported certificate in an isolated directory using gpgv or a fresh GnuPG home. Publish the public key fingerprint independently. Keep the private key off the repository and CI runners.

Import the maintainer's public key after checking its fingerprint. In a directory containing the downloaded package and both checksum files run

```bash
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check --ignore-missing SHA256SUMS
```

Check the signing fingerprint and require an OK line for the exact package before installing. The signature covers the manifest for all formats. It does not embed native package signatures.

The scheduled ESR job compares Mozilla's release feed with tools/sdk.sh daily. A mismatch requires maintainer review of the upstream source signature, new source digest, version guards and patches, then rebuilding and testing both SDKs. The release smoke workflow exercises the DEB launcher with a simulated browser and offline providers on each native architecture.
