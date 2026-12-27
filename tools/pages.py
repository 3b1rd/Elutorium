"""Generate constant pages, preferences and an empty Places seed at build time."""
import base64
import json
from pathlib import Path
import sqlite3
from string import Template
import sys

ui = Path(sys.argv[1])
source = (ui/'page.html').read_text()
# Results use the toolbar. Omit the redundant hidden search form.
results = source[:source.index('<form ')] + source[source.index('$content'):]
for home in (True, False):
    page = Template(source if home else results)
    mode = 'home' if home else 'results'
    text = page.substitute(favicon=base64.b64encode((ui/'icons/32.png').read_bytes()).decode(),
        mark=base64.b64encode((ui/"mark.svg").read_bytes()).decode(), title='Elutorium' if home else '@QUERY@', css=(ui/'theme.css').read_text(), mode=mode,
        heading='<header>'+(ui/'mark.svg').read_text()+'<h1>Elutorium</h1></header>' if home else '',
        focus='autofocus' if home else '', value='' if home else '@QUERY@', content='' if home else '@BODY@')
    (ui/(mode+'.html')).write_text(text)
    private = page.substitute(favicon=base64.b64encode((ui/'private/32.png').read_bytes()).decode(),
        mark=base64.b64encode((ui/"veil.svg").read_bytes()).decode(), title='Veil' if home else '@QUERY@', css=(ui/'theme.css').read_text()+(ui/'veil.css').read_text(),
        mode=mode, heading='<header>'+(ui/'veil.svg').read_text()+'<h1>Veil</h1></header>' if home else '',
        focus='autofocus' if home else '', value='' if home else '@QUERY@',
        content='' if home else '@BODY@')
    (ui/('veil-'+mode+'.html')).write_text(private.replace('action="/"','action="/veil/"'))
prefs = json.loads((ui/'prefs.json').read_text())
(ui/'defaults.js').write_text(''.join(f'user_pref("{k}", {json.dumps(v)});\n' for k,v in prefs.items()))
with sqlite3.connect(ui/'places.seed') as db:
    db.execute('PRAGMA page_size=4096')
    db.execute('VACUUM')
# The same Gecko build ID can be reused across multiple toolbar revisions.
import hashlib
digest = hashlib.sha256()
digest.update(Path(__file__).with_name("parent.py").read_bytes())
digest.update(Path(__file__).with_name("compact.py").read_bytes())
digest.update(Path(__file__).with_name("brand.py").read_bytes())
for name in ('navigation.js','pulse.js','reel.js','chrome.css','ElutoriumVeil.sys.mjs','ElutoriumGuardChild.sys.mjs'):
    digest.update((ui/name).read_bytes())
(ui/'toolbar.sha256').write_text(digest.hexdigest())
