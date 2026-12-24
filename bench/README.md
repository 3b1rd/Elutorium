# Elutorium 0.3–0.4 benchmarks

See [Idle writes](idle-report.md) for the later 0.5.0 experiment.

## Running the benchmark

Install psutil in the test environment. The launcher itself does not need it. Run from the project root with space for a temporary profile. Use a dedicated test instance of SearXNG. The driver issues real searches.

For an existing Granian instance, pass the modified Firefox executable, loopback URL and Granian parent PID. The driver needs access to the processes under `/proc`. Inspect the `missing` field before interpreting zeros.

```bash
python3 bench/measure.py "$engine" http://127.0.0.1:18317 "$pid" results.json
```

To test sleep and restart, set the PID argument to 0 and set `SX_START` to an absolute executable script path. Set `SX_SOURCE` and `SEARXNG_SETTINGS_PATH` before launch. Enable JSON output in SearXNG. The script must replace itself with Granian on the same port.

```bash
#!/bin/bash
cd "$SX_SOURCE" || exit 1
exec .venv/bin/granian --interface wsgi --host 127.0.0.1 --port 18317 --workers 1 --blocking-threads 2 searx.webapp:app
```

Version 0.4.0 enabled DuckDuckGo and Google CSE and disabled metrics. Version 0.3.0 used the default engines and four threads. Both used a system proxy and an eight-second timeout for this network. Proxy settings are excluded from the package.

## Method

The host ran Linux x86_64 on a virtual ext4 disk. Tests used headless Firefox ESR 153.9.0 with Marionette, a 640 × 480 window and SearXNG revision `83df62b08fba75f8bc54de31e44a105291cbd125`. Granian ran directly with one WSGI worker. The measurements exclude Podman, SELinux integration, desktop rendering, ARM hardware and microSD controllers.

1. Create a fresh profile, open home, wait 12 seconds and sample idle activity for 20 seconds. Downloads and startup fall outside this interval. First-run work may still be active.
2. Search for Linux, Python and Fedora Linux in sequence. Count rendered article elements and include response time in navigation latency.
3. Return home and measure 15 seconds. In 0.4.0 stop SearXNG after 60 seconds without a request, measure another 15 seconds and search for Linux kernel. The resume interval includes restarting Granian and waiting for readiness.

Each JSON sample contains seconds since phase start and per-PID values for process group, PSS and RSS in KiB, cumulative CPU seconds and write_bytes. Summary memory values are MiB. Each sample takes additional time beyond the 250 ms delay. Counter deltas can miss brief processes and activity before the first sample. Only the test processes are counted.

PSS divides shared pages between processes. Summed RSS double-counts them. PSS excludes unmapped tmpfs contents and some kernel caches. CPU usage of 100% corresponds to one logical core. Linux write_bytes cannot establish physical NAND writes or card wear.

## Results

| Run | Results per query | Writes for three searches | CPU time | Wall time |
| --- | --- | ---: | ---: | ---: |
| 0.3.0 | 29, 26, 28 | 1,388 KiB | 3.00 s | 6.23 s |
| 0.4.0 pilot | 29, 26, 28 | 208 KiB | 1.84 s | 6.67 s |

Both runs kept the temporary search database on disk. The pilot included Gecko and history changes before the additional UserMessaging policy. Resuming took 20.26 s and 3,520 KiB, including tracker data downloads and timeouts.

The final 0.4.0 run reused a tmpfs TMPDIR within the login session. Google CSE timed out, so the three searches returned 10, 10 and 11 results with 56 KiB written per query. Smaller SQLite pages apply only to new profiles. Remote Settings logged proxy errors. Navigation, rendering and history checks passed.

The first 15 seconds back home saw 2,368 KiB of writes. After search shutdown the next 15-second sample saw 4,672 KiB in three browser bursts between 13.26 and 13.85 seconds. Corresponding pilot values were 20 and 296 KiB. These counters alone cannot identify files.

After shutdown mean PSS was 371.77 MiB. Resuming returned 25 results in 8.77 seconds with 3.97 CPU seconds and 64 KiB written. TMPDIR occupied 364 KiB at the end. Network conditions and result counts varied. These short intervals exclude installation, gaps between phases, shutdown, video and heavy applications. They cannot establish whole-session savings or a daily write rate.
