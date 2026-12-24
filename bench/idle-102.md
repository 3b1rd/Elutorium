# Parent startup experiment

Linux x86_64, ESR 153.9.0, fresh profiles, headless Marionette at 640 × 480, one home tab, uBlock off. Each run used three offline searches with 15 merged results, then returned home for 21 seconds before sampling idle PSS for three seconds. The worker restarted successfully. This was one run per version on the same Gecko binary. The C++ changes were not included.

| MiB PSS | 1.0.1 | 1.0.2 startup JS |
| --- | ---: | ---: |
| Warm home, whole tree | 430.2 | 418.4 |
| Search, mean of three windows | 429.9 | 416.7 |
| Idle, whole tree | 328.9 | 316.3 |
| Parent at idle, single snapshot | 209.4 | 204.2 |
| Parent anonymous PSS | 130.4 | 127.5 |

File-backed PSS depends on sharing with other processes. The entire difference cannot be attributed to heap savings. Both runs logged a ServiceRequest policy error at startup. Real network traffic, ARM64 and the custom SDK build were not measured.
