"""Source-only switches for the Linux ESR 153.9.0 browser target."""
from pathlib import Path
import sys

def apply(tree):
    config=tree/'browser/moz.configure'
    if (tree/'browser/config/version.txt').read_text().strip()!='153.9.0':
        raise ValueError('Expected ESR 153.9.0')
    source=config.read_text()
    for flag in ['MOZ_SERVICES_HEALTHREPORT','MOZ_NORMANDY','MOZ_PROFILE_MIGRATOR']:
        option=f'imply_option("{flag}", True)'
        if source.count(option)!=1:
            raise ValueError('Unexpected source: '+flag)
        source=source.replace(option,'')
    before='imply_option("MOZ_DEVTOOLS", "all")'
    if source.count(before)!=1:
        raise ValueError('Unexpected DevTools option')
    source=source.replace('# Include the DevTools client, not just the server (which is the default)\n','')
    config.write_text(source.replace(before,'imply_option("MOZ_DEVTOOLS", "server")'))

if __name__=="__main__":
    apply(Path(sys.argv[1]))
