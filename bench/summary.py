"""Aggregate offline idle.py samples for two runs with equal duration."""
import csv
import json
import sys


def series(path):
    with open(path) as log:
        data = [json.loads(line) for line in log]
    begin, = [e[0] for e in data if e[1] == "idle"]
    end, = [e[0] for e in data if e[1] == "stop"]
    rows = [[0, 0] for _ in range(round(end - begin))]
    for t, event, *args in data:
        if event == 'overflow':
            raise RuntimeError('inotify overflow')
        if event == "io" and 0 <= t - begin < len(rows):
            row = rows[int(t - begin)]
            row[0] += args[2]
            row[1] += args[3]
    return rows


if __name__ == "__main__":
    writer = csv.writer(sys.stdout)
    writer.writerow(["second_start", "disk_cache_write_bytes", "tmpfs_cache_write_bytes",
                     "disk_cache_wchar", "tmpfs_cache_wchar"])
    for i, (a, b) in enumerate(zip(series(sys.argv[1]), series(sys.argv[2]), strict=True)):
        writer.writerow([i, a[0], b[0], a[1], b[1]])
