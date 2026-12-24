# Historical search worker comparison

One short Linux x86_64 run per backend using SearXNG revision `83df62b08fba75f8bc54de31e44a105291cbd125`. Both variants used the same installed Python packages, tmpfs cache, disabled metrics and the upstream demo_offline engine. Each of 12 sequential queries returned four records. No browser, package installation or container runtime was included. The previous server was run directly with one Granian WSGI worker and two blocking threads. Podman was unavailable.

| Search process tree | Granian | Private worker |
| --- | ---: | ---: |
| Processes | 2 | 1 |
| PSS after 2 seconds idle | 79.84 MiB | 59.89 MiB |
| PSS immediately after 12 queries | 82.78 MiB | 62.23 MiB |
| CPU during 2 seconds idle | 0.16 s | 0.07 s |
| CPU during queries | 0.09 s | 0.10 s |
| Elapsed time for 12 queries | 78 ms | 122 ms |
| Write counter through startup | 0 KiB | 4 KiB |
| Additional writes during idle and queries | 0 KiB | 0 KiB |
| Time until ready | 11.92 s | 12.45 s |

PSS snapshots distribute shared pages and do not capture peak RAM. CPU values are differences of rounded cumulative process times. Short idle samples include startup activity. Both variants encountered about nine seconds of tracker rule fetch timeouts during initialization. Queries used local data, so timings cannot predict online latency. The Granian client and launcher are excluded. Write counters come from Linux write_bytes and omit process exit, installation and physical flash effects.

The observed reduction was 19.95 MiB at idle and 20.55 MiB after queries. There is no demonstrated CPU or storage saving across a session. The new launcher skips worker startup until a search is submitted. Visiting only the home page or entering recognized URLs starts no search process.
