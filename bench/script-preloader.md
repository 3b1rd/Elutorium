# ScriptPreloader in ESR 153.9.0

A 12-second repeat launch used a copy of the test profile with the 0.5.0 ESR runtime on headless Linux x86_64. Networking, SearXNG and Marionette were absent. This measures the baseline before the C++ patch.

| inotify event | Seconds | Bytes |
| --- | ---: | ---: |
| Rename to scriptCache-child-current.bin | 0.395 | 502,680 |
| Rename to scriptCache-current.bin | 0.398 | 13,311,264 |
| Publish new scriptCache.bin | 7.129 | 12,858,576 |
| Publish new scriptCache-child.bin | 7.132 | 502,680 |

A rename preserves the original contents without copying them. The new files total 13,361,256 bytes. At 7.166 seconds the firefox-bin write_bytes counter increased by 13,373,440 bytes. This single run cannot predict every startup.

In js/xpconnect/loader/ScriptPreloader.cpp, OpenCache falls back to -current.bin when .bin is absent. PrepareCacheWriteInternal can rewrite the cache when the process types using a script change. The counters cannot identify the exact trigger.

The transform in tools/preloader.py returns before JS::FrontendContext allocation and XDR encoding if a saved script has nonempty mOriginalProcessTypes. MakeScopeExit still processes the child cache. Cold starts, failed reads and InvalidateCache clearing the script table retain the upstream path. Format, CRC and bounds checks remain. Cache reuse can slow adaptation to new startup patterns.

Unified_cpp_js_xpconnect_loader0.o compiled with Clang 19 on x86_64. Measuring the effect requires launching the linked native browser twice on the same profile.
