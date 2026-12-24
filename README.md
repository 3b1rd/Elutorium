<h1 align="center"><img src="docs/elutorium.svg" width="900" alt="Elutorium"></h1>

Elutorium is a compact Linux browser for cyberdecks and handhelds. It pairs a custom Gecko engine with local SearXNG search, a dark interface and a radial tab switcher.

## Platforms

Version 1.0.3 is a public preview. Compatibility testing is still in progress.

| Platform | Package | Architectures |
| --- | --- | --- |
| Fedora | RPM | x86_64 · aarch64 |
| Debian / Ubuntu | DEB | amd64 · arm64 |
| Linux with Flatpak | Flatpak | x86_64 · aarch64 |

## Install

Choose one package from [Releases](https://github.com/3b1rd/Elutorium/releases). Run the matching command from your download directory.

### Fedora

```bash
sudo dnf install ./elutorium-1.0.3-1.$(uname -m).rpm
```

### Debian / Ubuntu

```bash
sudo apt install ./elutorium_1.0.3-1_$(dpkg --print-architecture).deb
```

Launch either native package with `elutorium`. If your system lacks a required library version, try Flatpak.

### Flatpak

```bash
flatpak install --user ./elutorium-1.0.3.$(uname -m).flatpak
flatpak run io.elutorium.Browser
```

If your installer cannot resolve the runtime, download install-flatpak.sh next to the bundle and run `bash install-flatpak.sh`. This adds the Fedora user remote if needed and installs the runtime and application.

The bundle includes Gecko, Python and SearXNG. Fedora Platform f45 is a separate dependency. The Flatpak profile lives under ~/.var/app/io.elutorium.Browser/data/elutorium. No home directory access is granted.

### Before you browse

Gecko, Python and SearXNG ship together. No search setup is required. Search queries go to external providers. The search worker runs locally. No plugins or tracker rule downloads are used.

Packages are unsigned and updates are manual. WebRTC, printing, Web Speech and DRM playback may be unavailable.

### uBlock Origin

The shield in the top bar switches blocking on or off for the entire profile. The first click downloads the signed [uBlock Origin extension](https://addons.mozilla.org/firefox/addon/ublock-origin/) from Mozilla. It can read and modify web pages to filter requests. Green means active, gray means off and red indicates a failure. Click again to retry. Gecko remembers the extension state. Reload an open page if needed.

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

## Build from source

### Rebuild both engines on Fedora

Run `bash rebuild-gecko.sh` as a regular user on a Fedora x86_64 Gecko build host with Rustup stable, Clang, LLD, clang-devel, pkg-config, make and the existing Mozilla build dependencies. DNF installs missing apt, dpkg and python3-devel packages. The build normalizes escaped UTF-8 paths from pkg-config and checks GLib headers for both targets before compilation. APT downloads Bookworm packages from deb.debian.org with isolated state under build. dpkg-deb extracts each target without running Debian package scripts. No container or system APT configuration is required. The bundled public archive keyring contains the Debian 12 automatic, security and stable keys from debian-archive-keyring. Source and object files stay in build/. Use a path without spaces and allow space for two complete builds. Set ELUTORIUM_JOBS to control parallelism (default 4). Run again to resume. See build/bookworm.log.

The previous Fedora workaround disables Wasm library isolation by default. Supply an absolute ELUTORIUM_WASI_SYSROOT for builds with isolation. Verify this configuration before distribution.

Both builds must pass version, architecture and symbol checks before SDK activation. Existing snapshots remain on disk. The previous link targets are recorded in previous-x86_64 and previous-aarch64 inside the new snapshot directory. No separate export command is needed. The legacy native and cross scripts have different targets and can overwrite these links if exported again.

### Package existing SDK engines

With both Bookworm-compatible Gecko 153.9.0 exports in the SDK, run this from the extracted source directory as your normal user.

```bash
bash package.sh all
```

The script checks the selected build tools and runs a single DNF install transaction with automatic confirmation for missing packages on Fedora. Only DNF uses sudo. Set ELUTORIUM_AUTO_INSTALL=0 to disable this. The SDK check command never installs packages. Initial packaging requires network access for SearXNG and Python dependencies. The source archive excludes the Gecko binaries. See [Build from source](#build-from-source) for first-time setup.

### DEB, RPM and Flatpak packages

Use rustup with stable Rust 1.89 or newer, Python 3.12+, uv, Bash and the relevant packaging tool (dpkg-deb or rpmbuild). The tested builder used uv 0.13.15. Install llvm-strip to reduce native wheel size. Packaging installs the Rust musl target for each CPU and compiles the launcher with rust-lld. Repackaging applies the startup JavaScript changes. Rebuild both engines for the native parent GC changes. The build downloads CPython and binary wheels for each explicit target. The target interpreter never runs on the build host during cross-packaging.

```bash
cd Elutorium-1.0.3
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

ZIP builds use the public 3b1rd/Elutorium main branch for packaging/fedora.flatpakrepo. Publish this file before building Flatpak bundles. See [tools/runtime-repo.sh](tools/runtime-repo.sh) for the URL check. Install the flatpak CLI on the build host. The default builds all three formats. Flatpak uses a temporary repository and stages files under /app. Both architectures target org.fedoraproject.Platform on branch f45. Verify the Fedora-built Gecko library requirements and launch on each target before publication. If the host Flatpak rejects a foreign architecture, run the matching target on a native builder with the exported SDK copied there. Flatpak bundles go to Elutorium-1.0.3/build/FLATPAKS/.

Outputs go to `Elutorium-1.0.3/build/DEBS/` and `Elutorium-1.0.3/build/RPMS/<arch>/`. Run targets sequentially in one checkout. [offline.py](tools/offline.py) assembles the standalone interpreter and [locked libraries](packaging/search.lock), checks the ELF architecture of the executable and native modules, and excludes pip and ensurepip. [vendor.py](tools/vendor.py) verifies the upstream SearXNG runtime tree at revision `83df62b08fba75f8bc54de31e44a105291cbd125`. [stage.sh](tools/stage.sh) installs the same payload for DEB and RPM under `/usr/lib/elutorium`. The interpreter and libraries are private to the application. Updating them requires rebuilding the package.

For a short offline check on a matching CPU, unpack the DEB and run the regular processors with offline responses. This checks Python imports and a local result without launching Gecko. Network namespaces must be enabled.

```bash
dpkg-deb -x elutorium_1.0.3-1_$(dpkg --print-architecture).deb unpacked
unshare -Urn env PATH=/nonexistent unpacked/usr/lib/elutorium/runtime/bin/python3.12 -ISB tests/offline_search.py unpacked/usr/lib/elutorium
```

### Native Gecko

```bash
# First build on a development host. Mozilla bootstrap may install packages.
bash tools/native.sh --bootstrap

# Subsequent builds, or a host with an existing Mozilla toolchain
ELUTORIUM_JOBS=2 bash tools/native.sh

```

[Source preparation](tools/source.sh) verifies the upstream tarball before extraction. For offline source preparation, place `firefox-153.9.0esr.source.tar.xz` under `build/` first. The compiler toolchain and search worker have their own dependencies. [native.sh](tools/native.sh) locks the build, syncs the UI and writes the log to `build/native.log`. Use `tail -f build/native.log` to watch progress. The script links `engine` to the completed `obj-elutorium/dist/bin` tree. Set `ELUTORIUM_PACKAGE=1` to run Mozilla's packaging step as well.

The [mozconfig](packaging/mozconfig) targets size with `-Os` and disables WebRTC, Web Speech, system printing, the crash reporter, background tasks, WebDriver and the application updater. EME is disabled on x86_64. Video calls, speech APIs, DRM playback and printing can be unavailable. [lean.py](tools/lean.py) selects server-only DevTools and removes several Firefox-specific configure defaults. Some related JS modules remain. [check_build.py](tools/check_build.py) checks generated configuration values including sandbox and Places support.

The native build is experimental. A successful configure or a compiled object does not establish that the full browser links or runs. Keep a separate development checkout for testing with `ELUTORIUM_TEST_DRIVER=1`. Recreate the upstream tree when changing the pinned release or source transforms. Repeated builds sync the UI but do not reset arbitrary local source edits.

## Search and process lifetime

1. The launcher takes a per-profile lock and resolves the Gecko executable.
2. A small HTTP server binds to loopback for the home page and results. The launcher tries to reuse the previous port to keep history links useful.
3. The Rust launcher opens web addresses directly and starts a private Python child alongside Gecko. Warmup submits no query. A Unix socket pair carries length-prefixed UTF-8 messages.
4. The child calls SearXNG directly, filters URLs and escapes results. It stops after 20 seconds of inactivity. The next search restarts it. Search requests run one at a time. Temporary files are scoped to one worker lifetime.

The worker enables DuckDuckGo and Google CSE. Queries go to external engines and may appear in local URLs and Places. Other local processes can reach the home page. The child runs with your user permissions. Python isolated mode limits import paths but provides no OS sandbox. Upgrading leaves any previous container, images and configuration untouched.

The [previous comparison](bench/search-worker.md) covers the earlier WSGI implementation only.

## Storage and memory

The data root is `${XDG_DATA_HOME:-$HOME/.local/share}/elutorium`.

| Location | Purpose |
| --- | --- |
| `profile/places.sqlite` | Persistent history, including searches |
| `profile/user.js` | Project preferences and the current home URL |
| `engine-153.9.0esr-<arch>-0.6.1/` | Legacy engine cache, ignored |
| `search-<python-tag>-<hash>/` | Legacy 0.7.0 dependency cache, ignored by 1.0.3 |
| `frontend-port`, `lock` | Preferred home port and single-instance lock |

Avoid publishing the data directory. Updating the UI can leave older runtime directories in place. The launcher does not delete old profiles. New history databases use 4 KiB pages. Existing databases retain their original page size.

The launcher disables the HTTP disk cache and process prelaunch, limits the HTTP memory cache to 4 MiB and sets a five-minute session-store interval. These values do not cap total browser memory. Gecko refreshes its startup caches on the first launch after a toolbar revision change. Otherwise Gecko uses its normal cache location. Swap can still cause storage writes.

On a single local home or results tab, Elutorium schedules one startup heap cleanup after four quiet seconds. After a search, returning home can trigger another cleanup after 16 quiet seconds. Keyboard or pointer input cancels the pending request. A 90-second cooldown limits repeated post-search cleanups. No tabs are discarded by this feature. The cleanup can briefly pause the browser. The decoded image cache ceiling is 16 MiB. Smaller caches can require extra decoding or network requests on repeat visits.

The packaging step skips the Firefox IP Protection activator and form autofill built-ins. An application-scope add-on scan picks up the revised list on existing profiles. WebCompat and profile extensions remain available. On Linux the launcher sets mozjemalloc's dirty-page allowance to half the default unless MALLOC_OPTIONS is already set. See the [short memory comparison](bench/idle-101.md).

The native build disables Gecko's startup cache and separately patches [ScriptPreloader](tools/preloader.py) to reuse warm script caches. Cold starts still populate them. Reuse trades adaptation to changing startup scripts for fewer writes.

The earlier [idle measurements](bench/idle-summary.csv) compare **0.4.0 and 0.5.0**. Linux process write counters rose by 4,700 and 88 KiB respectively between seconds 15 and 150 in one offline run per version. Those figures exclude SearXNG, physical flash write amplification and the 0.6.1 tab changes. See [methodology](bench/idle-report.md) and [ScriptPreloader notes](bench/script-preloader.md) for limitations.

## Development

| File | Responsibility |
| --- | --- |
| [launcher.rs](launcher.rs) | Process lifetime, local HTTP routes and history initialization |
| [tools/worker.py](tools/worker.py), [core_patch.py](tools/core_patch.py) | Search API and staged SearXNG changes |
| [ui/navigation.js](ui/navigation.js) | Privileged address bar and navigation events |
| [ui/reel.js](ui/reel.js) | Selection, tab creation, close and discard |
| [ui/chrome.css](ui/chrome.css) | Browser toolbar and responsive controls |
| [ui/page.html](ui/page.html), [theme.css](ui/theme.css) | Local search and results pages |
| [tools/overlay.py](tools/overlay.py) | Shared edits to browser resources and the private ESR archive |

Run the launcher routing checks without a browser download.

```bash
mkdir -p build
rustc --edition=2021 --test launcher.rs -o build/routes && build/routes
```

For manual UI checks, open two pages, browse without activating the other page, unload the background tab, then select it. Check the URL, history and back button after restoration. Repeat on a narrow display. The optional [benchmark tools](bench/) are separate from builds and normal startup.

If search fails, start `elutorium` in a terminal to see worker errors. Reinstall the matching package if the private runtime is missing. The first query after idle includes worker startup. Search providers may block requests from shared VPN addresses. A stale historical URL may point to a previous loopback port. Return home and repeat the query.

## Maintenance and license

Firefox automatic updates are disabled. The maintainer must update the ESR source digest, local builds and resource transforms together. Review upstream security updates before deployment. UI restrictions do not provide kiosk isolation.

Author **3b1rd** · [Mozilla Public License 2.0](LICENSE). Firefox and SearXNG are upstream projects with their own licenses. Elutorium is independently maintained.

Packages include the modified SearXNG core, license and author credits under `/usr/lib/elutorium/sx/` or `/app/lib/elutorium/sx/` in Flatpak. SearXNG is distributed under AGPL-3.0-or-later.

The bundled Python runtime includes its license under `runtime/lib/python3.12/LICENSE.txt`. Third-party Python packages retain their distribution metadata in `runtime/deps/`.

## Parent memory changes in 1.0.3

[The ESR source patch](tools/parent.py) removes startup tasks for usage and search telemetry, page metadata, Sync, promotional UI and thumbnails. Saved logins load on demand. Packaging also applies the JavaScript changes to the staged browser archive, leaving the SDK untouched.

For a full upgrade run `ELUTORIUM_JOBS=8 bash rebuild-gecko.sh && bash package.sh all`. Reuse the existing build directory at its original path for incremental builds. Only the native patch changes SpiderMonkey scheduling. In the parent it reduces the allocation and malloc thresholds from 27 to 20 MiB and 38 to 28 MiB, and the empty chunk reserve from one to zero. Explicit overrides and child processes retain their settings. More frequent collections may increase CPU use. These are thresholds, not memory caps.

The parent nursery can grow to 16 MiB under the standard settings, down from a 64 MiB ceiling. This is a maximum, not a reservation. After the startup cache writer finishes, ScriptPreloader releases references to decoded run-once scripts and scripts backed by mapped bytecode. The backing ranges remain valid for later decoding. These changes require a native rebuild. Sandbox and site isolation settings are unchanged.

The worker defers the DuckDuckGo bang dictionary until needed and avoids loading CLI and code-highlighting modules for web searches.

Run `python3 -B tests/parent.py build/firefox-153.9.0` to check the source edits. See [measurements and limitations](bench/idle-103.md).
