"""Refresh artwork on the staged copy only, preserving SDK snapshots."""
import compact
import json
import shutil
import sys
import zipfile
from pathlib import Path
import parent
from overlay import UI, archive, COMMANDS, THEME, transform

def refresh(tree):
    browser = tree/'browser'
    path = browser/'omni.ja'
    if path.is_symlink() or path.stat().st_nlink != 1:
        raise ValueError('Expected an independent staged browser archive')
    icons = {f.stem:f.read_bytes() for f in (UI/'icons').glob('*.png')}
    assets = {'icon'+k+'.png':v for k,v in icons.items()}
    assets['about-logo.svg'] = (UI/'mark.svg').read_bytes()
    for name in ('about-logo', 'about-logo-private', 'about'):
        assets[name+'.png'] = icons['128']
        assets[name+'@2x.png'] = icons['256']
    assets['about-logo-private.svg'] = (UI/'veil.svg').read_bytes()
    for suffix, size in (('', '128'), ('@2x', '256')):
        assets['about-logo-private'+suffix+'.png'] = (UI/'private'/(size+'.png')).read_bytes()
    wordmark = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 64"><text x="2" y="52" font-family="Roboto, sans-serif" font-size="56" fill="#c6b5ff" textLength="250" lengthAdjust="spacingAndGlyphs">Elutorium</text></svg>'
    assets['about-wordmark.svg'] = assets['firefox-wordmark.svg'] = wordmark
    temp = path.with_suffix('.branding')
    with archive(path) as old, zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as new:
        if not {COMMANDS, THEME}.issubset(old.namelist()):
            raise ValueError("Missing browser toolbar resources")
        if 'chrome/browser/content/branding/about-logo.svg' not in old.namelist():
            raise ValueError('Unexpected branding layout')
        veil = "modules/ElutoriumVeil.sys.mjs"
        new.writestr(veil, (UI/"ElutoriumVeil.sys.mjs").read_bytes())
        guard = "modules/ElutoriumGuardChild.sys.mjs"
        new.writestr(guard, (UI/"ElutoriumGuardChild.sys.mjs").read_bytes())
        for entry in old.infolist():
            if entry.filename in (veil,guard):
                continue
            name = entry.filename
            data = assets.get(name.split('/')[-1]) if '/content/branding/' in name else None
            if name == 'chrome/browser/content/browser/built_in_addons.json':
                manifest = json.loads(old.read(entry))
                unused = {'newtab@mozilla.org', 'addons-search-detection@mozilla.com', 'formautofill@mozilla.org', 'ipp-activator@mozilla.com'}
                manifest['builtins'] = [item for item in manifest['builtins']
                                        if item['addon_id'] not in unused]
                data = json.dumps(manifest).encode()
            if name in (parent.GLUE, parent.WINDOW):
                data = parent.transform(name, old.read(entry))
            if name in (COMMANDS, THEME):
                data = transform(name, old.read(entry))
            if data is not None:
                new.writestr(name,data)
            else:
                with old.open(entry) as src, new.open(name,'w') as dest:
                    shutil.copyfileobj(src,dest,262144)
    temp.replace(path)
    compact.compress_core(tree/'omni.ja', archive)
    for f in (browser/'chrome/icons/default').glob('default*.png'):
        if f.is_symlink():
            f.unlink()
        f.write_bytes(icons[f.stem[7:]])

if __name__ == '__main__':
    refresh(Path(sys.argv[1]))
