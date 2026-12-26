# Elutorium benchmarks
 
## 1.2.0 · Drift diagnostics

On Fedora x86_64, use the existing SDK. Run from the source directory.

```bash
bash package.sh x86_64 rpm
python3 auto-bench.py --diagnostics
```

Share the matching **elutorium-bench-*.csv** and **.json** files from the project root. The test extracts the RPM into a disposable directory and instruments copies of both browsers. It uses local provider responses. The standard run includes five page snapshots and a pinned uBlock Origin download, cached in build/bench-cache. Use --refresh to replace them.

- `python3 auto-bench.py --quick` runs the cold search comparison only.
- `python3 auto-bench.py --quick --diagnostics` adds the diagnostic checkpoints to the cold pass.
- `ELUTORIUM_PYTHON_MALLOC=1 python3 auto-bench.py --quick --diagnostics` repeats that pass with the malloc experiment in the Elutorium worker.

The JSON also records parent heap, JS GC heap, SQLite and image counters when available before the query, at load, 900 ms later and after the results sample. Diagnostic runs hold the results page for samples starting roughly 5, 15 and 30 seconds after loading. The full pass also samples after closing the background tabs. JSON groups anonymized explicit Gecko byte reports by parent and children using first-match path rules. Extension memory may fall under JS or DOM when the report lacks an extension label. Missing groups are unclassified or unreported. The heap field is parent allocated bytes and overhead uses Gecko percentage units (100 = 1%). Incomplete reports are marked. These values overlap PSS and must not be added to it.

File groups count metadata changes between markers, including SQLite sidecars and preference files. They cannot detect every transient file or measure physical storage wear. Inspect write_bytes alongside process exits. Diagnostics add overhead and change timing. Compare like modes. The earlier numbers below belong to development builds.


## 1.1.8 · Feather vs Firefox 162.0.2

**Five loaded tabs with uBlock Origin 1.78.2 used 387.8 MiB less PSS in Elutorium.** After unloading the same four tabs in both browsers, the difference was 467.0 MiB.

[Raw CSV](bench/linux-118.csv) · [Run the comparison on Fedora](#run-the-comparison-on-fedora)

| Scenario | Elutorium (MiB) | Firefox (MiB) | Lower PSS |
| --- | ---: | ---: | ---: |
| Idle | 300.6 | 604.4 | 50.3% |
| Search peak | 385.2 | 640.1 | 39.8% |
| Results | 421.0 | 699.9 | 39.9% |
| Back home | 308.4 | 650.1 | 52.6% |
| Idle with uBlock | 385.5 | 890.0 | 56.7% |
| Five loaded tabs | 541.0 | 928.8 | 41.8% |
| Same pause, different tab states | 398.1 | 877.6 | 54.6% |
| Four tabs unloaded in both | 397.7 | 864.7 | 54.0% |

One x86_64 run with Gecko 153.9.0 and Firefox 162.0.2. Values are median process-tree PSS except for the sampled search peak. Site isolation was enabled and the sandbox level was 6 throughout. The cold pass used one Elutorium tab and two Firefox tabs. Elutorium queried SearXNG fixtures while Firefox displayed prepared HTML. The warm pass used uBlock in both browsers. The harness shortened Hibernate to six seconds. At the same pause only Elutorium had unloaded tabs. Firefox then unloaded the same four manually.

Compared with the 1.1.7 run, Elutorium used 65.4 MiB less after returning home, but 16.9 MiB more during search and 34.6 MiB more on results. Snapshot hashes differed between runs. Repeated trials would be needed to attribute these changes to Feather.

At the final cold sample, live processes reported 51.53 MiB of cumulative write_bytes for Elutorium and 106.18 MiB for Firefox. The warm pass ended at 19.65 and 56.08 MiB respectively. Exited processes are excluded. These counters cannot establish physical flash wear.

## 1.1.7 · Pulse vs Firefox 162.0.2

**Five loaded tabs used 362.1 MiB less memory with Elutorium in this run.** Both browsers had uBlock Origin 1.78.2 enabled. With four tabs unloaded in each browser, the gap grew to 447.0 MiB.

[Raw CSV](bench/linux-117.csv) · [Run the comparison](#run-the-comparison-on-fedora) · [Controls](docs/CONTROLS.md)

One Fedora x86_64 run on December 26, 2026. Elutorium used Gecko 153.9.0. Both browsers reported Fission enabled and content sandbox level 6. Figures show process-tree PSS in MiB, including the launcher and search worker where applicable. Each row uses the median of 10–12 samples except the search peak. Differences use unrounded values relative to Firefox.

| With uBlock Origin | Elutorium | Firefox | Lower PSS |
| --- | ---: | ---: | ---: |
| Idle with uBlock | 389.5 | 884.1 | 55.9% |
| Five loaded tabs | 545.9 | 908.0 | 39.9% |
| After the same pause | 401.3 | 855.3 | 53.1% |
| Four unloaded in both | 401.0 | 848.0 | 52.7% |

**Hibernate.** Both browsers started with the same five local snapshots. The test copy used a six-second delay. Elutorium unloaded tabs 1–4 automatically and dropped from 545.9 to 401.3 MiB, a reduction of **144.6 MiB (26.5%)**. Firefox still had five loaded tabs at that point. The final row follows a manual unload of those same four tabs in Firefox. The different engine versions and single run limit how far these figures generalize.

### Cold start and search

| Without uBlock | Elutorium | Firefox | Lower PSS |
| --- | ---: | ---: | ---: |
| Idle | 301.1 | 613.6 | 50.9% |
| Search (sampled peak) | 368.3 | 672.5 | 45.2% |
| Results | 386.4 | 720.9 | 46.4% |
| Back home | 373.8 | 649.2 | 42.4% |

Firefox opened two tabs and Elutorium opened one throughout the cold pass. Treat these rows as observations with different workloads. Elutorium queried local provider fixtures through SearXNG. Firefox rendered prepared HTML. The search peak covers the query phase only. Memory continued to rise while results were displayed. The SearXNG process reached 40.5 MiB and was gone in every back-home sample. The test bypasses typing, so it does not measure focus-triggered warmup.

### Write counters

At the last cold sample, live processes reported 51.21 MiB of cumulative Linux write_bytes for Elutorium and 108.30 MiB for Firefox. The separate warm run ended at 19.74 and 54.79 MiB respectively. All sampled counters were readable. These snapshots exclude processes that had exited, cover different durations and cannot establish a flash wear reduction.

## 1.1.7 · Storage observations

The benchmark CSV now includes Linux **write_bytes**, **cancelled_write_bytes** and **io_unreadable**. The first two counters sum /proc/PID/io over living browser processes, including workers. Compare deltas over a stable process set. A process exit can lower a total and a nonzero unreadable count indicates incomplete coverage. These are estimates of kernel write activity, not physical flash wear.

In a short x86_64 diagnostic, the process tree accounted for 13.38 MiB on a fresh profile and 12.55 MiB on the next launch during a 2.9-second sample beginning two seconds after window load. The second sample showed changes to scriptCache.bin, startupCache.8.little, urlCache.bin and a Glean database. This measures early startup on stock Firefox ESR 153.9.0 with the new overlay and a test launcher without URL parsing. The figures do not represent steady idle, a physical microSD card or the custom SDK's patched ScriptPreloader. No storage savings percentage has been established.

[Run the comparison on Fedora](#run-the-comparison-on-fedora)

## 1.1.6 · First search with Warm

With one second between focus and submission, Warm moved most of the worker startup into that interval. Median wait after submission dropped by **595 ms**. The trade-off is **37.2 MiB** of worker memory before a query, even if you never submit one.

| Three trials each | Query to HTML, median (range) | Worker PSS before | Worker PSS after |
| --- | ---: | ---: | ---: |
| Start on submit | 609.17 ms (533–733) | 0 MiB | 39.75 MiB |
| Warm 1 s earlier | 14.52 ms (10–21) | 37.19 MiB | 39.58 MiB |

[All six samples](bench/warm-116.csv)

**Method.** Linux x86_64, Rust 1.92.0, optimized standalone harness using the search loop and worker code from launcher.rs with child PID tracking. Each trial started with no worker. The harness queued either a normal query immediately or a Warm job followed by the same query after a one-second sleep. The lead time is excluded from query latency. Each run used the existing 1.1.5 Python 3.12 and SearXNG runtime with the unchanged worker script and the local provider fixture from auto-bench.py. The harness checked for 15 results for “Linux” and sampled worker PSS from /proc immediately before submission and after the reply.

**Scope.** This measures the Rust queue through receipt of HTML fragments. It excludes Gecko, HTTP, rendering and external provider latency. A query submitted sooner can still wait for startup. These figures do not measure total browser memory or live search speed. The Firefox comparison below is from 1.1.5.

## 1.1.5 · Browser memory

With **five pages loaded and uBlock Origin enabled**, Elutorium used **537.6 MiB** and Firefox used **938.0 MiB** in one Linux x86_64 run. That’s **400.4 MiB less (42.7%)** before either browser unloaded a tab.

[Run it yourself](#run-the-comparison-on-fedora) · [Raw CSV](bench/linux-115.csv) · [Hibernate controls](docs/CONTROLS.md#hibernate)

## Elutorium 1.1.5 vs Firefox 162.0.2

Process-tree PSS in MiB, using the median of each phase except the sampled search peak. Savings are relative to Firefox. Elutorium used Gecko 153.9.0. Both reported Fission enabled and sandbox level 6.

| Phase | Elutorium | Firefox | Lower PSS |
| --- | ---: | ---: | ---: |
| Idle with uBlock Origin | 380.2 | 920.4 | 58.7% |
| Five pages loaded | 537.6 | 938.0 | 42.7% |
| After the same pause | 531.2 | 927.5 | 42.7% |
| Four tabs unloaded in both | 530.3 | 875.3 | 39.4% |
| Idle | 296.8 | 594.0 | 50.0% |
| Search (sampled peak) | 381.5 | 660.4 | 42.2% |
| Results | 419.0 | 709.6 | 41.0% |
| Back home | 305.7 | 663.7 | 53.9% |

**Hibernate.** After the pause, Elutorium had unloaded tabs 1–4 while Firefox still had all five loaded. Elutorium’s own PSS fell by just 6.4 MiB (1.2%) over that interval. The script then unloaded the same four tabs in Firefox. The final gap between browsers includes differences already present before unloading.

**Cold run.** The last four rows used fresh profiles without uBlock Origin. Firefox had two tabs open throughout and Elutorium had one. Treat these rows as observations only. Elutorium ran a local SearXNG query with simulated providers. Firefox loaded the prepared results page. The search peak covers navigation and the first 900 ms after load, excluding the later results phase.

**Warm run.** The first four rows used uBlock Origin 1.78.2 and the same five local page snapshots for the multi-tab phases. These figures describe a single run on one machine.

## Earlier preview with Firefox ESR

[Earlier samples](bench/tabs-115.csv) · [Engine measurements](bench/parent-115.md)

## Five tabs, two ways to compare

| Scenario | Elutorium 1.1.5 preview | Firefox ESR 153.9.0 | Difference |
| --- | ---: | ---: | ---: |
| All five pages loaded | 494.1 MiB | 629.3 MiB | 21.5% less |
| After the same pause | 377.1 MiB | 599.8 MiB | 37.1% less |

The first row compares equal workloads. The second shows what happened when we left both browsers alone. Elutorium unloaded four pages automatically. Firefox kept all five loaded. The larger gap includes the benefit of sleeping tabs, which may need to reload when selected.

### What if Firefox unloads tabs too?

In a separate comparison, we manually unloaded Python.org and Hacker News in Firefox. An earlier Elutorium build had put those same two tabs to sleep automatically.

| Two sleeping tabs, three loaded | Memory |
| --- | ---: |
| Firefox after manual unload | 553.3 MiB |
| Elutorium before the checkbox fix | 447.2 MiB |

That left a **106.1 MiB gap** with the same pages in memory. We did not repeat the four-tab manual unload with a warmed Firefox profile.

### Why two more tabs could sleep

Wikipedia and Kernel.org use checkboxes to control navigation menus. An unchecked box can report a value of `"on"` even when its default value is empty. Hibernate interpreted that difference as an unsaved edit.

The updated guard compares checked states and recognizes standalone menu toggles. In this run, four tabs slept instead of two. The process count fell from 12 to 8, and total memory fell by **117.0 MiB (23.7%)**. Changed form controls still prevent unloading.

## Run the comparison on Fedora

From the project root, run [auto-bench.py](auto-bench.py) as your regular user after building the RPM for this machine.

```bash
python3 auto-bench.py
```

**First run from a source archive?** You need Python 3.11 or newer and a local Gecko 153.9.0 SDK for your CPU. See the [build guide](docs/BUILD.md#rebuild-both-engines-on-fedora) if you have no SDK yet. With the SDK ready, build just the native RPM and run the test.

```bash
bash package.sh "$(uname -m)" rpm && python3 auto-bench.py
```

The script unpacks the RPM from `build/RPMS/<arch>/` and checks its `libxul.so` against the active SDK using SHA-256. If they differ, rebuild the RPM with the command above. You can leave Elutorium uninstalled. The script looks for a native Firefox installation. It calls `sudo dnf install -y` for missing Firefox, rpm2cpio, cpio or curl. A Flatpak-only Firefox installation does not supply the required files.

### What happens during a run

1. Close other browser windows and heavy applications for more consistent results. The script downloads the five HTML snapshots once and checks the SHA-256 of uBlock Origin 1.78.2 from Mozilla Add-ons. Internet access is required for this step.
2. Both browsers run headlessly at 800 × 600, one at a time. The script instruments temporary copies under `build/` and uses separate disposable profiles. It configures a local proxy to reject external HTTP and HTTPS requests during measurement.
3. The first pass measures the home page and search without uBlock. Elutorium runs SearXNG with local provider responses. Firefox renders the same prepared results. This measures the cost of local search plus rendering against rendering alone.
4. The script installs uBlock, restarts each browser and checks that a control image loads while a test banner is blocked. It opens the five snapshots and shortens the test copy's Hibernate delay to six seconds. Firefox then manually discards the same tab positions that Elutorium put to sleep.

### Read the CSV

A successful run ends with `CSV:` and the path to **`elutorium-bench-YYYYMMDD-HHMMSS.csv`** in the project root. Share that one file. If the run stops with an error, discard the partial CSV.

| Phase | Measurement |
| --- | --- |
| `idle` | Each browser's own start page |
| `search` | Highest sampled PSS during the first search or results load |
| `results` | Results visible |
| `home_again` | Back on the local home page after search worker shutdown |
| `ubo_idle` | Start page after restarting with uBlock |
| `tabs_loaded` | Five loaded tabs |
| `same_pause` | Same waiting period, before any manual discard |
| `matched` | Same sleeping tab positions in both browsers |

Group by `browser` and `phase`. Use the median of `pss_MiB` except for the search peak. The parent, SearXNG and extension columns are already included in that total. The CSV records browser versions, architecture, engine and snapshot hashes, sandbox preference, Fission status and sleeping tab positions. Check these before comparing different runs. Websites and the installed Firefox version can change. The historical measurements below used a separate test harness.

## How we measured

1. **Environment.** Linux x86_64, headless Gecko ESR 153.9.0, 800 × 600. Both browsers used the same stock native engine with site isolation enabled. Elutorium used its own launcher, UI, preferences and packaged resources. The pending native C++ patches are outside these results.
2. **Extension.** We installed uBlock Origin 1.78.2, restarted with the same profiles and checked that it stayed active. The local server received control image requests and no requests for the test banner under `/ads/banners/`.
3. **Pages.** We served HTML snapshots of Wikipedia’s Linux article, Python.org, Kernel.org, Hacker News and Rust on five distinct loopback addresses. We opened them in that order, 330 ms apart. Page scripts and external assets were blocked. No search was running.
4. **Timing.** We shortened Hibernate’s five-minute delay to 5.3 seconds in the test copy. We sampled for 1.2 seconds before unloading, waited 4.2 seconds and sampled again for one second. We checked Gecko’s pending-tab flags to count sleeping tabs.
5. **Memory.** About every 100 ms, we summed proportional set size (PSS) from `/proc/<pid>/smaps_rollup` across the browser process tree, including extensions and the Elutorium launcher. PSS divides shared pages among processes. Each figure is the median of the samples in that phase. Percentages use Firefox as the baseline unless stated otherwise.

These are short, single-run measurements with local pages. Live sites, media, filter updates and hardware can change the results. The samples capture variation within each run. They do not establish repeatability across machines or predict ARM64 performance.

## What about search?

In a separate clean-profile run without uBlock, Elutorium used **287.1 MiB at idle** and peaked at **339.9 MiB during the first search**, including the SearXNG worker. Two local provider fixtures produced 15 merged results. See the [search setup and limitations](bench/parent-115.md#preview-2) for details.

## 1.1.8 · Measuring storage activity

Open Elutorium and run this from the extracted source tree in another terminal. Repeat once while searching and once while idle.

```bash
python3 tools/io-bench.py --seconds 10 > idle.csv
```

Use `--pid PID` for the launcher and `--profile PATH` if detection fails. Add `--paths` only for local inspection. Relative file names can disclose sites. The default groups changes by profile component.

The sampler reads Linux process I/O counters once a second and compares profile metadata before and after the interval. It reports write_bytes, cancelled_write_bytes and wchar separately. Short-lived or inaccessible processes and files can be missed. Changes in file metadata do not measure bytes per file or physical writes to flash. Use a disposable profile for privacy tests. 
