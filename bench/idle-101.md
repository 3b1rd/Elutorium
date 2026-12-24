# Idle memory, 1.0.1 preview

One run per variant on Linux x86_64 with Firefox ESR 153.9.0 binaries, Elutorium UI and preferences, a fresh profile, 640×480 headless Marionette and uBlock Origin off. The developer's custom Gecko SDK was unavailable. The application-scope rescan preference for upgrades was added after the run. Fresh profiles already get a full scan.

| Mean process tree PSS, MiB | 1.0.0 | 1.0.1 |
| --- | ---: | ---: |
| Home with warmed worker | 439.1 | 430.2 |
| Three searches, mean of three short windows | 426.5 | 429.9 |
| Home after worker exit | 352.9 | 328.9 |

The test harness sampled Linux smaps_rollup for the Rust launcher and all descendants. Three local fixtures exercised both SearXNG parsers, merging and page rendering. Each returned 15 results. After returning home the harness waited 21 seconds and sampled for three seconds. A further query verified that the search worker restarted.

The baseline and preview each had eight processes after the worker exited. The preview kept an isolated content process and a WebExtensions process. This experiment measured memory, not sandbox enforcement. It does not predict physical storage writes, online search performance or ARM64 memory. There was no clear search-time improvement.
