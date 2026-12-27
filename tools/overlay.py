"""Apply the same UI edits to an ESR source tree or a private Linux runtime."""
import struct, zipfile, re, sys, os, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def archive(path):
    # This file is in our private temporary staging tree. Mozilla's optimized
    # JAR puts its index first. Append only the index, avoiding full RAM copies.
    with path.open('r+b') as f:
        if f.read(8)[4:] == b'PK\x01\x02':
            f.seek(-22,2)
            end=f.read(22)
            size,offset=struct.unpack_from('<II',end,12)
            if offset!=4 or end[:4]!=b'PK\x05\x06' or size>f.tell()-26:
                raise ValueError('Invalid omni.ja directory')
            f.seek(offset)
            index=f.read(size)
            f.seek(0,2)
            pos=f.tell()
            f.write(index)
            f.write(end[:16]+struct.pack('<I',pos)+end[20:])
    return zipfile.ZipFile(path)

UI=ROOT/'ui'
COMMANDS='chrome/browser/content/browser/browser-sets.js'
THEME='chrome/browser/skin/classic/browser/browser-shared.css'
BRAND='localization/en-US/branding/brand.ftl'
PATHS={COMMANDS:'base/content/browser-sets.js',THEME:'themes/shared/browser-shared.css',
       BRAND:'branding/unofficial/locales/en-US/brand.ftl'}

def transform(name, data):
    text=data.decode()
    if name==COMMANDS:
        marker='switch (event.target.id) {'
        if '// Elutorium commands' in text:
            prefix, rest = text.split('// Elutorium commands',1)
            first = rest.index(marker)
            original = rest[rest.index(marker,first+len(marker)):]
            text = prefix + original.split('// Runs in the browser document,',1)[0].rstrip() + '\n'
        if marker not in text:
            raise ValueError('Unexpected browser command set')
        text=text.replace(marker,'''// Elutorium commands
        switch (event.target.id) {
          case "cmd_find":
            document.getElementById("el-nav")?.dispatchEvent(new Event("el-find"));
            return;
          case "Browser:OpenLocation":
          case "Tools:Search":
            document.getElementById("el-nav")?.dispatchEvent(new Event("el-location"));
            document.getElementById("el-address")?.focus();
            document.getElementById("el-address")?.select();
            return;
          case "cmd_newNavigator":
          case "cmd_newNavigatorTab":
          case "cmd_newNavigatorTabNoEvent":
            document.getElementById("el-new")?.click();
            return;
          case "History:UndoCloseTab":
          case "History:RestoreLastClosedTabOrWindowOrSession":
            document.getElementById("el-nav")?.dispatchEvent(new Event("el-undo"));
            return;
          case "goHome":
            document.getElementById("el-home")?.click();
            return;
          case "Tools:PrivateBrowsing":
            document.getElementById("el-nav")?.dispatchEvent(new Event("el-private"));
            return;
          case "Tools:Addons":
          case "Tools:AIWindow":
          case "Tools:ClassicWindow":
          case "cmd_openUnifiedExtensionsPanel":
            return;
        }
        switch (event.target.id) {''',1)
        nav=(UI/'navigation.js').read_text().replace('// Pulse slot', (UI/'pulse.js').read_text())
        text=text.rstrip()+'\n\n'+nav.replace('// Elutorium reel slot', (UI/'reel.js').read_text())
    elif name==THEME:
        text=text.split('/* Elutorium window.',1)[0].rstrip()+'\n\n'+(UI/'chrome.css').read_text()
    elif name==BRAND:
        text=re.sub(r'(?m)^(-brand-[\w-]+ = ).+$',r'\g<1>Elutorium',text)
        text=re.sub(r'(?m)^trademarkInfo = .+$','trademarkInfo = { " " }',text)
    return text.encode()

def source(tree):
    from parent import apply
    apply(tree)
    browser=tree/'browser'
    if (browser/'config/version.txt').read_text().strip()!='153.9.0':
        raise ValueError('Expected ESR 153.9.0')
    for key, rel in PATHS.items():
        path=browser/rel
        before=path.read_bytes()
        after=transform(key,before)
        if before!=after:
            path.write_bytes(after)
    branding=browser/'branding/unofficial'
    cfg=branding/'configure.sh'
    if "--sync" not in sys.argv:
        cfg.write_text(cfg.read_text().replace('MOZ_APP_DISPLAYNAME=Nightly','MOZ_APP_DISPLAYNAME=Elutorium'))
    for icon in (UI/'icons').glob('*.png'):
        dest = branding/("default"+icon.name)
        if not dest.exists() or dest.read_bytes() != icon.read_bytes():
            shutil.copyfile(icon,dest)
    logo = branding/'content/about-logo.svg'
    if logo.read_bytes() != (UI/'mark.svg').read_bytes():
        shutil.copyfile(UI/'mark.svg',logo)

def runtime(tree):
    path=tree/'browser/omni.ja'
    with archive(path) as old, zipfile.ZipFile(path.with_suffix('.tmp'),'w') as new:
        if not PATHS.keys() <= set(old.namelist()):
            raise ValueError('Unexpected ESR layout')
        for name in old.namelist():
            if name in PATHS:
                data=transform(name,old.read(name))
            elif name.endswith('/branding/about-logo-private.svg'):
                data=(UI/'veil.svg').read_bytes()
            elif name.endswith(('/branding/about-logo-private.png','/branding/about-logo-private@2x.png')):
                data=(UI/'private'/('256.png' if '@2x' in name else '128.png')).read_bytes()
            elif name.endswith('/branding/about-logo.svg'):
                data=(UI/'mark.svg').read_bytes()
            elif '/branding/' in name and name.endswith('.png') and ('/icon' in name or '/about' in name):
                size=re.search(r'icon(\d+)',name)
                data=(UI/'icons'/((size[1] if size else '128')+'.png')).read_bytes()
            else:
                with old.open(name) as src,new.open(name,'w') as dst:
                    shutil.copyfileobj(src,dst,131072)
                continue
            new.writestr(name,data)
    path.with_suffix('.tmp').replace(path)
    for icon in (tree/'browser/chrome/icons/default').glob('default*.png'):
        shutil.copyfile(UI/'icons'/icon.name[7:],icon)
    (tree/'distribution').mkdir(exist_ok=True)
    shutil.copyfile(UI/'policies.json',tree/'distribution/policies.json')

if __name__=='__main__':
    source(Path(sys.argv[1]))
