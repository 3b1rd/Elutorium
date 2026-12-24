# Elutorium

A compact Linux browser for small displays, hardware keyboards and microSD storage. Built by **3b1rd** with Gecko and a background SearXNG worker.

Elutorium opens on a single dark search page. A narrow toolbar handles navigation, search and tabs. There is no settings page. The interface is in English. The initial targets are Fedora and Debian on x86_64 and AArch64, including handheld Linux systems with 320-pixel-wide displays.

**Status** · Experimental 0.9.5. All packages ship the locally compiled Gecko engine and the search runtime.

## Rebuild both engines for Debian 12

Run `bash rebuild-gecko.sh` as a regular user on a Fedora x86_64 Gecko build host with Rustup stable, Clang, LLD, clang-devel, pkg-config, make and the existing Mozilla build dependencies. The script installs Podman via DNF if missing. Rootless Podman runs Debian Bookworm APT solely to download and extract the two sysroots. The application does not use containers. Source and object files stay in build/. Use a path without spaces and allow space for two complete builds. Set ELUTORIUM_JOBS to control parallelism (default 4). Run again to resume. See build/bookworm.log.

The previous Fedora workaround disables Wasm library isolation by default. Supply an absolute ELUTORIUM_WASI_SYSROOT for builds with isolation. Verify this configuration before distribution.

Both builds must pass version, architecture and symbol checks before SDK activation. Existing snapshots remain on disk. The previous link targets are recorded in previous-x86_64 and previous-aarch64 inside the new snapshot directory. No separate export command is needed. The legacy native and cross scripts have different targets and can overwrite these links if exported again.

## Package on Fedora

With both Bookworm-compatible Gecko 153.9.0 exports in the SDK, run this from the extracted source directory as your normal user.

```bash
bash package.sh all
```

The script checks the selected build tools and runs a single DNF install transaction with automatic confirmation for missing packages on Fedora. Only DNF uses sudo. Set ELUTORIUM_AUTO_INSTALL=0 to disable this. The SDK check command never installs packages. Initial packaging requires network access for SearXNG and Python dependencies. The source archive excludes the Gecko binaries. See [Build from source](#build-from-source) for first-time setup.

See [release notes](RELEASE.md) for checksum verification and compatibility limits.

## Install

**Flatpak** (x86_64 or aarch64)

```bash
flatpak install --user ./elutorium-0.9.5.$(uname -m).flatpak
flatpak run io.elutorium.Browser
```

If your installer cannot resolve the runtime, download install-flatpak.sh next to the bundle and run `bash install-flatpak.sh`. This adds the Fedora user remote if needed and installs the runtime and application.

The bundle includes Gecko, Python and SearXNG. Fedora Platform f45 is a separate dependency. The Flatpak profile lives under ~/.var/app/io.elutorium.Browser/data/elutorium. No home directory access is granted.


Choose one package for your system. Local builds are unsigned. Review the source and verify the release checksums before installing.

**Debian / Ubuntu** (amd64 or arm64)

```bash
sudo apt install ./elutorium_0.9.5-1_$(dpkg --print-architecture).deb
```

**Fedora** (x86_64 or aarch64)

```bash
sudo dnf install ./elutorium-0.9.5-1.$(uname -m).rpm
```

Launch `elutorium` as a regular user. The launcher and search worker use a private CPython 3.12.16 runtime. SearXNG and all 35 Python dependencies ship in the package. Startup and first use do not run pip, uv, Git or a dependency installer. System packages listed in the DEB or RPM may still be installed by apt or dnf.

**Network boundary.** The launcher uses only the packaged engine. Normal web searches contact external engines. SearXNG can refresh tracker removal rules on startup.

For a source checkout, install Python 3.12+, Git and uv on the build host and prepare the runtime once before starting the launcher.

```bash
bash tools/native.sh
python3 tools/offline.py "$(uname -m)"
python3 launcher.py
```

The launcher requires `engine/firefox` next to the project.

## Tab reel

The notched number on the right shows the position of the active tab. Select it to turn the same toolbar into a one-line tab picker. Only one candidate title is rendered at a time. The page underneath stays active while you browse titles, so passing a sleeping tab does not wake it.

| Action | Control |
| --- | --- |
| Open or dismiss the reel | Number button or Alt+T |
| Browse titles | Left / Right, wheel on the dial or title, or horizontal drag |
| Go to the candidate | Press the title or hit Enter while it has focus |
| Cancel a selection | Esc or the leftmost × |
| Create a home tab | + in the reel or Ctrl+T |
| Unload a background tab | Select its title with the arrows, then press the crescent |
| Close the candidate | Pink × beside +, disabled for the last tab |
| Close the active tab | Ctrl+W |
| Focus the address field | Ctrl+L |
| Back, forward, home, reload | Alt+Left, Alt+Right, Alt+Home, Ctrl+R |

The reel uses a fixed set of browser-chrome controls and a reference to one candidate. It reads Gecko's visible tab list on demand. It keeps no screenshot cache, separate tab list or polling timer. Gecko still owns its underlying tab elements and browsing contexts. Hiding the native tab strip alone does not unload pages.

The crescent asks Gecko to flush session state and discard the selected background browser without forcing it. Active, pinned, busy, already unloaded, audible and sharing tabs are excluded. Gecko can also refuse the request. A moon beside the title marks a pending tab. Selecting it restores the page, which can require a network request. Save unsent work first. Page scripts and in-memory application state may be lost. There is no measured RAM reduction for the reel yet.

## Search and process lifetime

1. The launcher takes a per-profile lock and resolves the Gecko executable.
2. A small HTTP server binds to loopback for the home page and results. The launcher tries to reuse the previous port to keep history links useful.
3. Recognized web addresses redirect directly. A single Python child imports SearXNG in parallel with Gecko startup. Warmup sends no search query. SearXNG may fetch ClearURLs rules during initialization. The child uses the WSGI application directly through Werkzeug. A private socket pair carries newline-delimited JSON. The search worker opens no listening port.
4. Searches are serialized. The launcher filters URLs and escapes result fields. The worker exits after 60 seconds without a request or when the browser closes. The next query restarts it. Temporary cache data survives worker restarts within the same browser session.

The worker enables DuckDuckGo and Google CSE. Queries go to external engines and may appear in local URLs and Places. Other local processes can reach the home page. The child runs with your user permissions. Python isolated mode limits import paths but provides no OS sandbox. Upgrading leaves any previous container, images and configuration untouched.

See the [short comparison](bench/search-worker.md) for measurements and test limitations.

## Storage and memory

The data root is `${XDG_DATA_HOME:-$HOME/.local/share}/elutorium`.

| Location | Purpose |
| --- | --- |
| `profile/places.sqlite` | Persistent history, including searches |
| `profile/user.js` | Project preferences and the current home URL |
| `engine-153.9.0esr-<arch>-0.6.1/` | Legacy engine cache, ignored |
| `search-<python-tag>-<hash>/` | Legacy 0.7.0 dependency cache, ignored by 0.9.5 |
| `frontend-port`, `lock` | Preferred home port and single-instance lock |

Avoid publishing the data directory. Updating the UI can leave older runtime directories in place. The launcher does not delete old profiles. New history databases use 4 KiB pages. Existing databases retain their original page size.

The launcher disables the HTTP disk cache and process prelaunch, limits the HTTP memory cache to 8 MiB and sets a five-minute session-store interval. These values do not cap total browser memory. If the private runtime directory is on tmpfs with at least 32 MiB free, the ESR launcher redirects the startup cache there. Otherwise Gecko uses its normal cache location. Swap can still cause storage writes.

The native build disables Gecko's startup cache and separately patches [ScriptPreloader](tools/preloader.py) to reuse warm script caches. Cold starts still populate them. Reuse trades adaptation to changing startup scripts for fewer writes.

The earlier [idle measurements](bench/idle-summary.csv) compare **0.4.0 and 0.5.0**. Linux process write counters rose by 4,700 and 88 KiB respectively between seconds 15 and 150 in one offline run per version. Those figures exclude SearXNG, physical flash write amplification and the 0.6.1 tab changes. See [methodology](bench/idle-report.md) and [ScriptPreloader notes](bench/script-preloader.md) for limitations.

## Build from source

Build on an SSD on a machine matching the intended CPU architecture. The repository contains the overlay and source transforms. The upstream Firefox tree is fetched separately. Keep the checkout and object directory in place to resume an interrupted build.

### DEB, RPM and Flatpak packages

Use Python 3.12+, uv, Bash and the relevant packaging tool (dpkg-deb or rpmbuild). The tested builder used uv 0.13.15. Install llvm-strip to reduce native wheel size. The build downloads CPython and binary wheels for each explicit target. The target interpreter never runs on the build host during cross-packaging.

```bash
cd Elutorium-0.9.5
# Once per Gecko or embedded resource change on Fedora x86_64
bash rebuild-gecko.sh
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

ZIP builds use the public 3b1rd/Elutorium main branch for packaging/fedora.flatpakrepo. Publish this file before building Flatpak bundles. See [release instructions](RELEASE.md) for publishing the runtime descriptor before building. Install the flatpak CLI on the build host. The default builds all three formats. Flatpak uses a temporary repository and stages files under /app. Both architectures target org.fedoraproject.Platform on branch f45. Verify the Fedora-built Gecko library requirements and launch on each target before publication. If the host Flatpak rejects a foreign architecture, run the matching target on a native builder with the exported SDK copied there. Flatpak bundles go to Elutorium-0.9.5/build/FLATPAKS/.

Outputs go to `Elutorium-0.9.5/build/DEBS/` and `Elutorium-0.9.5/build/RPMS/<arch>/`. Run targets sequentially in one checkout. [offline.py](tools/offline.py) assembles the standalone interpreter and [locked libraries](packaging/search.lock), checks the ELF architecture of the executable and native modules, and excludes pip and ensurepip. [vendor.py](tools/vendor.py) verifies the upstream SearXNG runtime tree at revision `83df62b08fba75f8bc54de31e44a105291cbd125`. [stage.sh](tools/stage.sh) installs the same payload for DEB and RPM under `/usr/lib/elutorium`. The interpreter and libraries are private to the application. Updating them requires rebuilding the package.

For a short offline check on a matching CPU, unpack the DEB and run the local demo engine. This checks Python imports and a local result without launching Gecko. Network namespaces must be enabled.

```bash
dpkg-deb -x elutorium_0.9.5-1_$(dpkg --print-architecture).deb unpacked
unshare -Urn env PATH=/nonexistent unpacked/usr/lib/elutorium/runtime/bin/python3.12 -ISB tests/offline_search.py unpacked
```

### Native Gecko

```bash
# First build on a development host. Mozilla bootstrap may install packages.
bash tools/native.sh --bootstrap

# Subsequent builds, or a host with an existing Mozilla toolchain
ELUTORIUM_JOBS=2 bash tools/native.sh

# Run the native build after a successful link
python3 launcher.py
```

[Source preparation](tools/source.sh) verifies the upstream tarball before extraction. For offline source preparation, place `firefox-153.9.0esr.source.tar.xz` under `build/` first. The compiler toolchain and search worker have their own dependencies. [native.sh](tools/native.sh) locks the build, syncs the UI and writes the log to `build/native.log`. Use `tail -f build/native.log` to watch progress. The script links `engine` to the completed `obj-elutorium/dist/bin` tree. Set `ELUTORIUM_PACKAGE=1` to run Mozilla's packaging step as well.

The [mozconfig](packaging/mozconfig) targets size with `-Os` and disables WebRTC, Web Speech, system printing, the crash reporter, background tasks, WebDriver and the application updater. EME is disabled on x86_64. Video calls, speech APIs, DRM playback and printing can be unavailable. [lean.py](tools/lean.py) selects server-only DevTools and removes several Firefox-specific configure defaults. Some related JS modules remain. [check_build.py](tools/check_build.py) checks generated configuration values including sandbox and Places support.

The native build is experimental. A successful configure or a compiled object does not establish that the full browser links or runs. Keep a separate development checkout for testing with `ELUTORIUM_TEST_DRIVER=1`. Recreate the upstream tree when changing the pinned release or source transforms. Repeated builds sync the UI but do not reset arbitrary local source edits.

## Development

| File | Responsibility |
| --- | --- |
| [launcher.py](launcher.py) | Process lifetime, local HTTP routes, history initialization and cache placement |
| [ui/navigation.js](ui/navigation.js) | Privileged address bar and navigation events |
| [ui/reel.js](ui/reel.js) | Selection, tab creation, close and discard |
| [ui/chrome.css](ui/chrome.css) | Browser toolbar and responsive controls |
| [ui/page.html](ui/page.html), [theme.css](ui/theme.css) | Local search and results pages |
| [tools/overlay.py](tools/overlay.py) | Shared edits to browser resources and the private ESR archive |

Quick launcher checks use a mock worker and a loopback home page. They need no browser download.

```bash
PYTHONPATH=. python3 tests/test_launch.py
```

For manual UI checks, open two pages, browse without activating the other page, unload the background tab, then select it. Check the URL, history and back button after restoration. Repeat on a narrow display. The optional [benchmark tools](bench/) are separate from builds and normal startup.

If search fails, start `elutorium` in a terminal to see worker errors. Reinstall the matching package if the private runtime is missing. A slow initial response can result from tracker list refresh timeouts. A stale historical URL may point to a previous loopback port. Return home and repeat the query.

## Maintenance and license

Firefox automatic updates are disabled. The maintainer must update the ESR source digest, local builds and resource transforms together. Review upstream security updates before deployment. UI restrictions do not provide kiosk isolation.

Author **3b1rd** · [Mozilla Public License 2.0](LICENSE). Firefox and SearXNG are upstream projects with their own licenses. Elutorium is independently maintained.

All package formats include upstream SearXNG source, license and author credits under `/usr/lib/elutorium/sx/`. SearXNG is distributed under AGPL-3.0-or-later.

The bundled Python runtime includes its license under `runtime/lib/python3.12/LICENSE.txt`. Third-party Python packages retain their distribution metadata in `runtime/deps/`.
