# Search memory comparison

Single short runs with Firefox ESR 153.9.0, x86_64 Linux, headless Marionette, fresh profiles, one tab and no uBlock. Includes the launcher, all browser processes and the Python worker when active. These runs exercised the staged browser JS and search code only. Neither run included the custom C++ changes.

| PSS in MiB | 1.0.2 | 1.0.3 |
| --- | ---: | ---: |
| Three warm searches, mean of three windows | 416.7 | 364.9 |
| Worker during search, last sample | 50.9 | 42.9 |
| Home after worker exit | 316.3 | 316.0 |
| First search after worker restart, two-second average | 365.1 | 358.4 |

Local fixtures exercised both provider parsers with 15 merged results per search. The warm searches began after the initial cleanup. Immediate queries can use more memory. Idle was sampled for three seconds starting 21 seconds after returning home. The idle difference is within noise. Moving collection earlier shifted work into the first home sample, where CPU rose from 2.3% to 13.1% of one core. Both runs logged a ServiceRequest policy error. This test does not measure live network performance, physical writes, ARM64 or the native patch.
