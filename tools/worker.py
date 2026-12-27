"""One private socket, one direct search at a time. No web application."""
import time
import os
from pathlib import Path
import socket
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'sx'), str(ROOT/'runtime/deps')]
OFFLINE = sys.argv[1:] == ['--offline-test']
PRIVATE = sys.argv[1:] == ['--private']
NAMES = ['offline'] if OFFLINE else ['duckduckgo', 'google cse']

LIGHT = os.environ.get("ELUTORIUM_LIGHT") == "1"
cache = {}
def provider_error(errors):
    reasons = " ".join(errors).lower()
    if "too many requests" in reasons or "429" in reasons:
        return failure("Wait a moment before retrying. If you use a VPN, another server may help.",
                       "Search rate limited")
    if any(key in reasons for key in ("access denied", "captcha", "blocked", "403")):
        return failure("A provider refused this request. If you use a VPN, try a different server.",
                       "Search request blocked")
    if "timeout" in reasons or "timed out" in reasons:
        return failure("Check your connection and try again.", "Search timed out")
    return failure("The search providers could not return results. Check your connection and try again.")


def failure(message, title="Search unavailable"):
    return ('<section class=offline><h2>'+title+'</h2><p>'+message+
            '</p><form method=get><input type=hidden name=q value="@RETRY@">'
            '<input type=hidden name=search value=1><button>Try again</button></form></section>')

def setup(folder):
    import secrets
    tempfile.tempdir = folder
    for key in list(os.environ):
        if key.startswith('SEARXNG_'):
            del os.environ[key]
    config = Path(folder)/'settings.yml'
    engines = '''[]
engines:
  - name: offline
    engine: demo_offline
    shortcut: demo
    disabled: false''' if OFFLINE else '[duckduckgo, google cse]'
    config.write_text(f"""use_default_settings:
  engines:
    keep_only: {engines}
general:
  enable_metrics: false
server:
  limiter: false
  secret_key: "{secrets.token_hex(32)}"
""")
    os.environ.update(SEARXNG_SETTINGS_PATH=str(config), SEARXNG_CACHE_PATH=folder, TMPDIR=folder)
    if PRIVATE:
        import logging
        logging.disable(logging.CRITICAL)
    from searx.search import initialize
    initialize(enable_metrics=False)
    from searx.search import PROCESSORS
    deadline = time.monotonic() + 2
    while not all(n in PROCESSORS for n in NAMES):
        if time.monotonic() >= deadline:
            raise RuntimeError("Search provider initialization failed")
        time.sleep(0.01)
    if {'flask','werkzeug','searx.plugins','searx.webapp','searx.external_bang','typer','pygments'} & sys.modules.keys():
        raise RuntimeError('Unexpected web dependency')

def query(text):
    if PRIVATE or OFFLINE:
        return run_query(text)
    now = time.monotonic()
    for key in list(cache):
        if cache[key][0] <= now:
            del cache[key]
    if text in cache:
        return cache[text][1]
    result = run_query(text)
    if result.startswith('<article>') and len(result.encode()) <= 98304:
        if len(cache) >= 3:
            del cache[next(iter(cache))]
        cache[text] = (time.monotonic()+20, result)
    return result

def run_query(text):
    import html
    from urllib.parse import urlsplit
    from searx.search import Search
    from searx.search.models import EngineRef, SearchQuery
    groups = [[n] for n in NAMES] if LIGHT else [NAMES]
    errors = []
    for group in groups:
        rc = Search(SearchQuery(text, [EngineRef(name, 'general') for name in group])).search()
        rc.close()
        errors.extend(str(getattr(issue, "error_type", "unknown")) for issue in rc.unresponsive_engines)
        if rc.get_ordered_results():
            break
    if OFFLINE:
        assert len(rc.get_ordered_results()) == 4
        return "ok"
    out = []
    results = rc.get_ordered_results()
    del rc
    for result in results:
        # Read only rendered fields from MainResult or LegacyResult.
        url = getattr(result, "url", None) or ''
        try:
            parts = urlsplit(url)
            if parts.scheme not in ('http','https') or not parts.hostname or parts.username is not None:
                continue
        except ValueError:
            continue
        fields = (parts.hostname, url, getattr(result, "title", None) or url, str(getattr(result, "content", None) or '')[:360])
        out.append('<article><small>%s</small><a href="%s">%s</a><p>%s</p></article>' %
                   tuple(html.escape(str(x)) for x in fields))
    del results
    if out:
        return ''.join(out)
    if errors:
        return provider_error(errors)
    return ('<section class="offline empty"><h2>No results found</h2>'
            '<p>Try fewer words or check the spelling.</p><a href="./">New search</a></section>')

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='elutorium-', dir=os.environ.get('ELUTORIUM_SCRATCH') or ('/dev/shm' if PRIVATE else None)) as folder:
        setup(folder)
        if OFFLINE:
            assert query('sample') == 'ok'
            print('Offline core OK')
        else:
            with socket.socket(fileno=0) as channel, channel.makefile('rb') as stream:
                channel.sendall(b'R')
                while header := stream.read(4):
                    size = int.from_bytes(header, 'big')
                    if not 0 < size <= 8192:
                        break
                    try:
                        packet = query(stream.read(size).decode()).encode()
                    except Exception:
                        packet = failure('The local search service did not respond. Try again in a moment.').encode()
                    channel.sendall(len(packet).to_bytes(4, 'big') + packet)
                    del packet
