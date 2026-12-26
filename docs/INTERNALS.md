# Runtime and development

## Search

The Rust launcher locks the profile and serves pages on loopback. Plain web addresses redirect directly. Normal browsing starts without Python. Address bar focus and typing in a normal window can warm the worker without sending text. A 220 ms delay filters accidental focus. Requests are spaced at least five seconds apart. Below 512 MiB of available memory the launcher skips speculative startup. A direct address or Quiet Mode can end the eight-second warm period early. An explicit search still works. Veil skips warmup. With at least 1 GiB available, the first normal response starts a five-second idle timeout. Another normal response within 30 seconds of the previous one sets a 20-second timeout. Below 1 GiB the idle timeout is five seconds, falling to three below 512 MiB. Under 512 MiB providers run sequentially until one returns results. Normal searches can reuse up to three exact responses of at most 96 KiB each for 20 seconds within a live worker. Veil bypasses this cache. A disconnected search client can interrupt an active worker request. The worker prefers /dev/shm for scratch files. Local processes can reach the home server.

A bounded queue serializes queries. Private windows share a dedicated search worker that stops after 10 idle seconds or when the last Veil window closes. Switching between normal and private queries replaces the worker immediately. Private temporary files live in `/dev/shm`. A socket pair carries length-prefixed UTF-8 data. The worker calls the SearXNG core directly and escapes results from DuckDuckGo and Google CSE. It runs with the user's permissions. See [Veil](CONTROLS.md#veil).

## Quiet Mode

Minimization, document visibility and Gecko sleep or screen-state notifications suspend UI updates, normal Hibernate scheduling and speculative search. A queued cooldown releases the matching search process after any running query. The window resumes on visibility or wake. Linux desktops do not all signal display power changes. Media, WebRTC and transfers stay under Gecko control.

## Hibernate

The native automatic unloader is disabled to prevent a second discard path from bypassing the form and download checks. On Linux the Gecko watcher falls back to a memory-pressure notification. The reel handles low-memory and low-memory-ongoing, ignoring heap-minimize. Before a discard, a child actor checks each frame and returns only a boolean. Any frame change or query failure cancels the discard. Gecko flushes session state and retains the final veto.

## Storage and memory

The data root is `${XDG_DATA_HOME:-$HOME/.local/share}/elutorium`.

| Location | Purpose |
| --- | --- |
| `profile/places.sqlite` | Persistent history, including searches |
| `profile/user.js` | Project preferences and the current home URL |
| `frontend-port`, `lock` | Preferred home port and single-instance lock |

Avoid publishing the data directory. Updating the UI can leave older runtime directories in place. The launcher does not delete old profiles. New history databases use 4 KiB pages. Existing databases retain their original page size.

The launcher disables the HTTP disk cache and process prelaunch, limits the HTTP memory cache to 4 MiB and sets session-store intervals of ten minutes during activity and thirty minutes at idle. A crash can lose recent session state. Places interaction recording is disabled. Normal browsing history remains enabled. Visits still use native Places transactions. Site icons are disabled. The suggestion list uses a bounded read-only query without another database. The undo stack has no storage backend. These values do not cap total browser memory. Gecko refreshes its startup caches on the first launch after a toolbar revision change. Above 1 GiB available, the launcher points XDG_CACHE_HOME at a runtime directory on a detected tmpfs mount. This only redirects components that honor that variable. History stays in the profile. Swap can still cause storage writes.

On a single local home or results tab, Elutorium schedules one startup heap cleanup after four quiet seconds. After a search, returning home can trigger another cleanup after six quiet seconds. Keyboard or pointer input cancels the pending request. A 90-second cooldown limits repeated post-search cleanups. No tabs are discarded by this feature. The cleanup can briefly pause the browser. The image and HTTP cache limits in MiB are 4/1 below 512 MiB available, 8/2 below 1 GiB, 12/3 through 2 GiB and 16/4 above that. These budgets are selected at launch. Pulse and the initial uBlock state lookup wait for idle time. Filter lists stay unchanged. Smaller caches can require extra decoding or network requests on repeat visits.

The packaging step skips the Firefox IP Protection activator and form autofill built-ins. An application-scope add-on scan picks up the revised list on existing profiles. WebCompat and profile extensions remain available. On Linux the launcher sets mozjemalloc's dirty-page allowance to half the default unless MALLOC_OPTIONS is already set. See the [short memory comparison](../bench/idle-101.md).

The native build disables Gecko's startup cache and separately patches [ScriptPreloader](../tools/preloader.py) to reuse warm script caches. Cold starts still populate them. Reuse trades adaptation to changing startup scripts for fewer writes.


## Development

| File | Responsibility |
| --- | --- |
| [launcher.rs](../launcher.rs) | Process lifetime, local HTTP routes and history initialization |
| [tools/worker.py](../tools/worker.py), [core_patch.py](../tools/core_patch.py) | Search API and staged SearXNG changes |
| [ui/navigation.js](../ui/navigation.js) | Privileged address bar and navigation events |
| [ui/reel.js](../ui/reel.js) | Selection, tab creation, close and discard |
| [ui/pulse.js](../ui/pulse.js) | Download view, local suggestions, power events, touch and undo |
| [ui/chrome.css](../ui/chrome.css) | Browser toolbar and responsive controls |
| [ui/page.html](../ui/page.html), [theme.css](../ui/theme.css) | Local search and results pages |
| [tools/overlay.py](../tools/overlay.py) | Shared edits to browser resources and the private ESR archive |

Run the launcher routing checks without a browser download.

```bash
mkdir -p build
cargo test --locked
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

## Parent memory experiment for 1.1.5

The window skips Firefox's hidden address placeholder, profile picker setup and new-tab preloading. The application skips the idle Firefox search engine check. Elutorium uses its own address field and search service. Repackaging applies these JavaScript edits to the staged copy.

Rebuild both SDK engines to include the following native changes.

- The parent uses a 135% growth factor for low-frequency JS collections when the upstream default is 150%. User overrides take priority. Additional collections can cost CPU time.
- When the content page cache optimization is off, the parent can request allocator cleanup after a full GC or cycle collection. The additional path is limited to one request every 30 seconds. It uses existing collection callbacks without a periodic timer.
- On warm starts the parent defers decoding stencils smaller than 50 KiB beyond the first 8 MiB of ordered cache data. The original decode path remains available on demand. This can shift work to first use. The child cache is unchanged.

[Short comparison](../bench/parent-115.md)

## Compact Gecko preview 2

Packaging compresses the two staged omni.ja archives with DEFLATE. The SDK stays untouched. The built-in Firefox New Tab and search detection extensions are omitted from the registration list. The Elutorium home page, tab reel and search service remain independent of those components.

Firefox WebCompat and Picture-in-Picture keep their original code and extension process. The background scripts can wake on primed events or on the first HTTP(S) document outside the local home and search service. Initial navigation does not wait for them. A site may need a reload for its first compatibility intervention. User extensions, including uBlock Origin, retain normal startup. They may keep a WebExtensions process running from launch.

ContentParent no longer launches a decoder on every new content process. Gecko still asks the RDD process manager for a sandboxed bridge when a client needs it. Codec probes can trigger early launch. The first playback may start later. The patch does not change decoder placement or isolate fewer sites.

Run the additional checks with `python3 -B tests/compact.py build/firefox-153.9.0`. Optionally append the staged engine directory as the second argument. Rebuild both SDK engines for native edits. Repackaging alone applies the JavaScript and archive changes.

### Search timing

Launch with `ELUTORIUM_SEARCH_TIMING=1 elutorium` to print normal-window timing to stderr. Startup measures process creation through readiness. Worker query includes provider waits and IPC. Search total measures submission through the worker reply, including queueing and any remaining startup. These intervals overlap. No query text is logged by these timers. Veil skips timing logs.

## Drift

A single normal query releases the worker after five idle seconds, or three under 512 MiB available. Another query within 30 seconds can extend that to 20 seconds on systems with at least 1 GiB available. Result snippets are capped at 360 characters. The optional allocator trial uses Python safe-path mode, disables site initialization and bytecode writes, and strips inherited PYTHON variables before setting PYTHONMALLOC.

For a quiet local results tab the toolbar checks worker status after 6.3 seconds (11.5 in Veil), with one later retry if still running. Once stopped it may request heap cleanup, at most once per minute for this path. Input cancels the pending timer. Returning home uses a separate six-second idle delay. Forced cleanup can cost CPU time. The diagnostics are intended to measure the tradeoff.
