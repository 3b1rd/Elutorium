# Parent memory smoke comparison

Linux x86_64, Firefox ESR 153.9.0, headless 800 x 600. Each variant used a fresh profile and one short run on the same stock native binary. Only the browser JavaScript changes were active. The native C++ edits passed Clang syntax checks against configured x86_64 Gecko headers. Their runtime effect is unmeasured.

| PSS in MiB | 1.1.5 | Updated startup JS |
| --- | ---: | ---: |
| Idle parent | 210.8 | 206.3 |
| Idle process tree | 335.7 | 331.1 |
| First search, sampled tree peak | 387.9 | 384.6 |
| Results, parent | 219.2 | 217.9 |
| Results, process tree | 386.4 | 384.6 |

Samples used Linux smaps_rollup approximately every 100 ms. Idle and result rows are medians. SearXNG ran with local provider fixtures yielding 15 results. Both runs logged a ServiceRequest policy error during Firefox Remote Settings startup. Network output was not evaluated. Differences this small may reflect startup variance. The total PSS targets remain unverified on rebuilt engines.

## Preview 2

The follow-up comparison omits the stock Mozilla distribution.ini from both test copies to match an unofficial distribution. Use this baseline for the follow-up only. Each run used a clean profile without user extensions. The same stock x86_64 binary and local search fixtures ran in both cases. Values are PSS in MiB.

| Sample | Previous preview | Compact final staging |
| --- | ---: | ---: |
| Idle parent | 201.9 | 191.7 |
| Idle process tree | 325.1 | 287.1 |
| First search, sampled tree peak | 378.3 | 339.9 |
| Results, process tree | 376.8 | 339.0 |

An earlier compact trial measured 285.1 MiB idle and 337.2 MiB at peak. The final staging trial reported Fission enabled and content sandbox level 6. A separate local navigation outside the search service started the extension process. This experiment measures the local home and search pages only. The first external navigation or enabling an extension can reduce the savings. Remote Settings still reported a ServiceRequest policy error in the stock test engine.

Clang accepted the patched ContentParent.cpp with configured x86_64 headers. RDD was still running during all measurements. Its individual PSS cannot be subtracted from the total to predict an untested build. Native runtime, media playback, real search providers and ARM64 were not tested.
