# Idle writes in Elutorium 0.5.0

One run per variant on Linux x86_64 used stock Gecko ESR 153.9.0 with the project UI, a 640 × 480 headless window and separate fresh profiles. Each browser displayed a local copy of the home page in an isolated network namespace without SearXNG or Marionette. Time zero precedes browser launch. Shutdown falls outside the measured interval. Temporary storage used /dev/shm.

The driver sampled process-tree write_bytes counters from /proc approximately every 150 ms. Each CSV row covers one second. The wchar counter includes writes to tmpfs and pipes. Sampling can miss short-lived processes. inotify correlates file changes with time intervals but cannot attribute every byte. The results exclude filesystem journaling, card-controller write amplification and possible later swap activity.

## Findings

At 124 seconds the older configuration wrote 4,580 KiB while startupCache/startupCache.8.little reached 4,673,905 bytes. A separate launch with the regular loopback home page showed the same file at 121 seconds. In startupcache/StartupCache.cpp a resettable 60-second one-shot timer and PR_TRUNCATE explain a delayed burst. This does not imply a two-minute write cycle. The earlier 0.4.0 search benchmark did not record file names, so its 4,672 KiB burst remains unattributed.

Changing only the cache location reduced writes to 12 KiB in seconds 90–150. A file of the same size appeared in tmpfs. The wchar totals were 4,572.55 and 4,572.57 KiB. The profile still showed changes to places.sqlite-wal. The cache occupied 4.46 MiB of tmpfs. Old profile files were left intact.

On first launch the separate ScriptPreloader in js/xpconnect/loader/ScriptPreloader.cpp created scriptCache.bin and scriptCache-child.bin totaling roughly 13.3 MiB. They remain available for reuse. SQLite databases and write-ahead logs also changed. The startup difference cannot be attributed entirely to cache placement.

A separate Marionette run recorded about 1.9 MiB of Glean writes. Automation sets telemetry.fog.test.localhost_port to −1 in remote/shared/RecommendedPreferences.sys.mjs. In toolkit/components/glean/src/init/mod.rs this enables local recording even with upload disabled. The observation does not establish that any data was uploaded. Without automation, prefs.js, extensions.json, session state and crash records also changed.

## Launcher results

| Seconds from launch | 0.4.0 KiB | 0.5.0 KiB |
| --- | ---: | ---: |
| 0–15 | 31,948 | 27,480 |
| 15–90 | 120 | 80 |
| 90–150 | 4,580 | 8 |
| Total | 36,648 | 27,568 |

After the first 15 seconds the counters rose by 4,700 and 88 KiB. In the final variant startupCache.8.little occupied 4,617,966 bytes in tmpfs. The last minute coincided with places.sqlite-wal activity. With Unified Telemetry disabled neither session-state.json nor aborted-session-ping appeared. Small writes to recovery.jsonlz4, prefs.js and other files continued. Real browsing workloads may differ.

## Reproduction

Use Python with psutil, util-linux, /dev/shm on tmpfs and permission to create user namespaces. Run from the project root. Supply an installed private runtime and a new output directory. Podman is not started. For the historical comparison use separate 0.4.0 and 0.5.0 checkouts with the same 0.5.0 benchmark scripts and runtime. Allow space for both profiles.

```bash
engine="${XDG_DATA_HOME:-$HOME/.local/share}/elutorium/engine-153.9.0esr-$(uname -m)-0.4.0/firefox"
bash bench/offline.sh "$engine" run05 150
python3 bench/summary.py run04/log.jsonl run05/log.jsonl > comparison.csv
```

Keep raw logs and profile directories private. The CSV contains aggregate counters only. For the placement-only control, use 0.4.0 ui/prefs.json with the 0.5.0 launcher.

## Native build checks at the time of this experiment

The x86_64 build used Clang 19 and Rust 1.92. Configuration, a separate frontend build with mach build faster, pre-export, export and startupcache/target succeeded. The isolated host blocked the multiprocessing.Manager socket, so IPDL generation ran serially. This temporary host adjustment is excluded from the Fedora project.

The generated mozilla-config.h defined MOZ_DISABLE_STARTUPCACHE. Inspection of Unified_cpp_startupcache0.o with objdump -drC confirmed that StartupCache::GetSingleton() did not call InitSingleton(). Other methods still compiled. Binary size and full native execution were not measured in this experiment.
