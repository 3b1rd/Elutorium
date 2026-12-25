# Runtime and development

## Search

The Rust launcher locks the profile and serves pages on loopback. Plain web addresses redirect directly. Normal browsing starts without Python. Typing in the address bar or on the home page can trigger a warmup with no query. An unused warm worker times out after eight seconds. After a search, the normal worker stays available for 20 seconds. Local processes can reach the home server.

A bounded queue serializes queries. Private windows share a dedicated search worker that stops after 10 idle seconds or when the last Veil window closes. Switching between normal and private queries replaces the worker immediately. Private temporary files live in `/dev/shm`. A socket pair carries length-prefixed UTF-8 data. The worker calls the SearXNG core directly and escapes results from DuckDuckGo and Google CSE. It runs with the user's permissions. See [Veil](CONTROLS.md#veil).

## Storage and memory

The data root is `${XDG_DATA_HOME:-$HOME/.local/share}/elutorium`.

| Location | Purpose |
| --- | --- |
| `profile/places.sqlite` | Persistent history, including searches |
| `profile/user.js` | Project preferences and the current home URL |
| `frontend-port`, `lock` | Preferred home port and single-instance lock |

Avoid publishing the data directory. Updating the UI can leave older runtime directories in place. The launcher does not delete old profiles. New history databases use 4 KiB pages. Existing databases retain their original page size.

The launcher disables the HTTP disk cache and process prelaunch, limits the HTTP memory cache to 4 MiB and sets a five-minute session-store interval. These values do not cap total browser memory. Gecko refreshes its startup caches on the first launch after a toolbar revision change. Otherwise Gecko uses its normal cache location. Swap can still cause storage writes.

On a single local home or results tab, Elutorium schedules one startup heap cleanup after four quiet seconds. After a search, returning home can trigger another cleanup after 16 quiet seconds. Keyboard or pointer input cancels the pending request. A 90-second cooldown limits repeated post-search cleanups. No tabs are discarded by this feature. The cleanup can briefly pause the browser. The decoded image cache ceiling is 16 MiB. Smaller caches can require extra decoding or network requests on repeat visits.

The packaging step skips the Firefox IP Protection activator and form autofill built-ins. An application-scope add-on scan picks up the revised list on existing profiles. WebCompat and profile extensions remain available. On Linux the launcher sets mozjemalloc's dirty-page allowance to half the default unless MALLOC_OPTIONS is already set. See the [short memory comparison](../bench/idle-101.md).

The native build disables Gecko's startup cache and separately patches [ScriptPreloader](../tools/preloader.py) to reuse warm script caches. Cold starts still populate them. Reuse trades adaptation to changing startup scripts for fewer writes.


## Development

| File | Responsibility |
| --- | --- |
| [launcher.rs](../launcher.rs) | Process lifetime, local HTTP routes and history initialization |
| [tools/worker.py](../tools/worker.py), [core_patch.py](../tools/core_patch.py) | Search API and staged SearXNG changes |
| [ui/navigation.js](../ui/navigation.js) | Privileged address bar and navigation events |
| [ui/reel.js](../ui/reel.js) | Selection, tab creation, close and discard |
| [ui/chrome.css](../ui/chrome.css) | Browser toolbar and responsive controls |
| [ui/page.html](../ui/page.html), [theme.css](../ui/theme.css) | Local search and results pages |
| [tools/overlay.py](../tools/overlay.py) | Shared edits to browser resources and the private ESR archive |

Run the launcher routing checks without a browser download.

```bash
mkdir -p build
rustc --edition=2021 --test launcher.rs -o build/routes && build/routes
```

For manual UI checks, open two pages, browse without activating the other page, unload the background tab, then select it. Check the URL, history and back button after restoration. Repeat on a narrow display. The optional [benchmark tools](../bench/) are separate from builds and normal startup.

If search fails, start `elutorium` in a terminal to see worker errors. Reinstall the matching package if the private runtime is missing. The first query after idle includes worker startup. Search providers may block requests from shared VPN addresses. A stale historical URL may point to a previous loopback port. Return home and repeat the query.

Run `node tests/idle.js` for the cleanup timer. On the target CPU run `python3 tests/search_lifetime.py /path/to/usr/lib/elutorium` against an unpacked package. The test substitutes provider responses, uses a disposable profile and checks worker reuse and teardown.

## Maintenance and license

Firefox automatic updates are disabled. The maintainer must update the ESR source digest, local builds and resource transforms together. Review upstream security updates before deployment. UI restrictions do not provide kiosk isolation.

Author **3b1rd** · [Mozilla Public License 2.0](../LICENSE). Firefox and SearXNG are upstream projects with their own licenses. Elutorium is independently maintained.

Packages include the modified SearXNG core, license and author credits under `/usr/lib/elutorium/sx/` or `/app/lib/elutorium/sx/` in Flatpak. SearXNG is distributed under AGPL-3.0-or-later.

The bundled Python runtime includes its license under `runtime/lib/python3.12/LICENSE.txt`. Third-party Python packages retain their distribution metadata in `runtime/deps/`.

## Native memory changes inherited from 1.0.3

[The ESR source patch](../tools/parent.py) removes startup tasks for usage and search telemetry, page metadata, Sync, promotional UI and thumbnails. Saved logins load on demand. Packaging also applies the JavaScript changes to the staged browser archive, leaving the SDK untouched.

See the build guide for native rebuilds. Reuse the existing build directory at its original path for incremental builds. Only the native patch changes SpiderMonkey scheduling. In the parent it reduces the allocation and malloc thresholds from 27 to 20 MiB and 38 to 28 MiB, and the empty chunk reserve from one to zero. Explicit overrides and child processes retain their settings. More frequent collections may increase CPU use. These are thresholds, not memory caps.

The parent nursery can grow to 16 MiB under the standard settings, down from a 64 MiB ceiling. This is a maximum, not a reservation. After the startup cache writer finishes, ScriptPreloader releases references to decoded run-once scripts and scripts backed by mapped bytecode. The backing ranges remain valid for later decoding. These changes require a native rebuild. Sandbox and site isolation settings are unchanged.

The worker defers the DuckDuckGo bang dictionary until needed and avoids loading CLI and code-highlighting modules for web searches.

Run `python3 -B tests/parent.py build/firefox-153.9.0` to check the source edits. See [measurements and limitations](../bench/idle-103.md).
