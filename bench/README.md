# Performance notes

## 1.1.0

The launcher starts without a Python worker. An unused warmup expires after eight seconds. After a normal search the worker expires after 20 seconds. Private windows share a dedicated search worker that stops after 10 idle seconds or when the last Veil window closes. Switching between normal and private queries replaces the worker immediately. Private temporary files live in `/dev/shm`.

Run `python3 tests/search_lifetime.py /path/to/usr/lib/elutorium` from the source directory to check the process lifecycle on a matching CPU. The test uses the real launcher and SearXNG imports with a stand-in browser and offline responses. It measures process lifetime, not memory savings.

### First normal search

Three alternating Linux x86_64 trials started a fresh worker and parsed two offline provider fixtures with 15 merged results. Median worker CPU time through the first response was 0.90 s before and 0.20 s after enabling packaged bytecode and libyaml. Median elapsed time was 0.91 s and 0.21 s respectively. Gecko, network latency and private session reuse were outside this measurement.

## Earlier experiments

- [1.0.3 · Search memory](idle-103.md)
- [1.0.2 · Parent startup](idle-102.md)
- [1.0.1 · Idle memory](idle-101.md)
- [Script cache](script-preloader.md)
- [Search worker](search-worker.md)
- [Idle writes](idle-report.md)
- [Early versions](legacy.md)

The older measurements used different configurations. They are not benchmarks of the current release.
