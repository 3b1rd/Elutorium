# Elutorium benchmarks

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
