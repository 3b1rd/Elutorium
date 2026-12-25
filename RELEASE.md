# Elutorium 1.1.6 — Warm

**Warm** starts local search as you focus the address bar or type on the home page. It sends no text during warmup and stays off in Veil.

- Better handling of local addresses, IPv6 and international domains.
- Connection status and site permissions in the toolbar.
- A three-second Hibernate timeout and retry handling when Veil closes.
- Right-click Home to check for updates.

With a one-second head start, median time from query to local results fell from **609 ms to 15 ms** in a [short offline benchmark](https://github.com/3b1rd/Elutorium/blob/v1.1.6/BENCHMARKS.md). The warmed worker used **37.2 MiB** before submission. Network and rendering time were excluded.

---

Made with 💜 by [3b1rd](https://github.com/3b1rd)
