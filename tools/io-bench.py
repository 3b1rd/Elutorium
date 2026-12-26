"""Sample a local Elutorium process tree and profile metadata on Linux."""
import argparse
import csv
import os
from pathlib import Path
import sys
import time

def tree(pid):
    pending, seen = [pid], set()
    while pending:
        n = pending.pop()
        if n in seen:
            continue
        seen.add(n)
        proc = Path('/proc', str(n))
        try:
            for task in (proc/'task').iterdir():
                try:
                    pending.extend(map(int, (task/'children').read_text().split()))
                except OSError:
                    pass
            start = (proc/'stat').read_text().rsplit(')', 1)[1].split()[19]
            io = {k.rstrip(':'): int(v) for k,v in
                  (s.split() for s in (proc/'io').read_text().splitlines())}
            yield (n,start), (io['write_bytes'],io['cancelled_write_bytes'],io['wchar'])
        except OSError:
            continue

def files(root):
    result = {}
    for folder,dirs,names in os.walk(root):
        for name in names:
            path = Path(folder,name)
            try:
                st = path.lstat()
                result[str(path.relative_to(root))] = (st.st_mtime_ns,st.st_size,st.st_ino)
            except OSError:
                continue
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pid',type=int,help='launcher PID')
    parser.add_argument('--seconds',type=int,default=10)
    parser.add_argument('--profile',type=Path)
    parser.add_argument('--paths',action='store_true',help='include potentially sensitive relative paths')
    args=parser.parse_args()
    if args.seconds<1:
        parser.error('Choose at least one second')
    if not args.pid:
        matches=[]
        for path in Path('/proc').glob('[0-9]*/exe'):
            try:
                if path.readlink().as_posix().endswith('/elutorium/launcher'):
                    matches.append(int(path.parent.name))
            except OSError:
                pass
        if len(matches)!=1:
            parser.error('Specify --pid for the running launcher')
        args.pid=matches[0]
    root=args.profile or Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'elutorium/profile'
    if not args.profile and Path(f'/proc/{args.pid}/root/.flatpak-info').exists():
        root=Path.home()/'.var/app/io.elutorium.Browser/data/elutorium/profile'
    if not root.is_dir():
        parser.error('Specify the active --profile directory')
    before=files(root)
    previous=dict(tree(args.pid))
    if not previous:
        parser.error('Cannot read launcher I/O counters')
    totals=[0,0,0]
    start=time.monotonic()
    for i in range(args.seconds):
        time.sleep(max(0,start+i+1-time.monotonic()))
        current=dict(tree(args.pid))
        for key,row in current.items():
            for j,value in enumerate(row):
                totals[j]+=max(0,value-previous.get(key,(0,0,0))[j])
        previous=current
    after=files(root)
    out=csv.writer(sys.stdout)
    out.writerow(['metric','value'])
    for k,v in zip(('write_bytes','cancelled_write_bytes','wchar'),totals):
        out.writerow([k,v])
    groups={}
    for path in sorted(before.keys()|after.keys()):
        if before.get(path)==after.get(path):
            continue
        name=path.split('/')[0]
        if args.paths:
            name='profile/'+path
        else:
            labels=('places.sqlite','favicons.sqlite','cookies.sqlite','sessionstore','prefs.js',
                    'storage','cache2','startupCache','permissions.sqlite','extensions','downloads.json')
            name=next((x for x in labels if name.startswith(x)),'other')
        groups[name]=groups.get(name,0)+1
    for name,count in groups.items():
        out.writerow(['changed/'+name,count])

if __name__=='__main__':
    main()
