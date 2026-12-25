"""Adapt only the staged, pinned SearXNG tree to direct, English-only queries."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
def edit(name, cuts=(), changes=()):
    path = root/name
    text = path.read_text()
    for start, end, value in cuts:
        left = text.index(start)
        right = text.index(end, left) if end else len(text)
        text = text[:left] + value + text[right:]
    for old, new in changes:
        if old not in text:
            raise ValueError(f'Unexpected upstream layout in {name}: {old}')
        text = text.replace(old, new)
    path.write_text(text)

edit('search/__init__.py', [
    ('    def search_answerers(', '    def _get_requests(', ''),
    ('        if not self.search_external_bang():', None,
     '        self.search_standard()\n        return self.result_container\n')], [
    ('"SearchWithPlugins"', '"Search"'), ('from flask import copy_current_request_context', ''),
    ('import searx.answerers', ''), ('import searx.plugins', ''),
    ('copy_current_request_context(PROCESSORS[engine_name].search)', 'PROCESSORS[engine_name].search')])
edit('extended_types.py', [('class SXNG_Request(', 'class SXNG_URL', '')], [('import flask',''),
    ('"SXNG_Request", "sxng_request", ', '')])
edit('locales.py', [('import flask_babel','from flask.ctx import has_request_context',''),
    ('# safe before monkey patching','_flask_babel_get_translations = flask_babel.get_translations',''),
    ('def localeselector()', '_TR_LOCALES:', ''),
    ('def locales_initialize()', '    LOCALE_NAMES.update', 'def locales_initialize():\n')], [
    ('from flask.ctx import has_request_context',''), ('from searx.extended_types import sxng_request',''),
    ('_flask_babel_get_translations = flask_babel.get_translations','')])
edit('result_types/answer.py',changes=[('from flask_babel import gettext','from gettext import gettext')])
edit('search/processors/online_currency.py', changes=[('import flask_babel',''),('flask_babel.get_locale() or ','')])
edit('weather.py', [('def _get_sxng_locale_tag()', 'def symbol_url', 'def _get_sxng_locale_tag():\n    return "en"\n\n')],
    [('import flask_babel',''),('from searx.extended_types import sxng_request',''),('flask_babel.get_locale()', 'babel.Locale.parse("en")')])
# Keep the upstream license, authors and the complete source of the used core.
import shutil
for unused in ('plugins','templates','static'):
    shutil.rmtree(root/unused)
    if unused != 'plugins':
        (root/unused).mkdir()  # Required by the upstream settings schema.
for unused in ('webapp.py','webutils.py','flaskfix.py','limiter.py'):
    (root/unused).unlink()

# The launcher only requests web results. Do not initialize the CLI, code
# renderer or the external bang dictionary in every new Python process.
edit('search/__init__.py', [('    def search_external_bang(', '    def _get_requests(', '')],
     [('from searx.external_bang import get_bang_url','')])
edit('enginelib/__init__.py', [('app = typer.Typer()', 'class EngineCache:', '')],
     [('import typer','')])
edit('result_types/__init__.py', changes=[('    "Code",',''),('from .code import Code',''),
                                         ('        Code = Code','')])
edit('utils.py', changes=[('from markdown_it import MarkdownIt',''),
    ('    html_str: str = (\n        MarkdownIt(', '    from markdown_it import MarkdownIt\n    html_str: str = (\n        MarkdownIt(')])
edit('engines/duckduckgo.py', changes=[
    ('from searx.external_bang import EXTERNAL_BANGS, get_node  # type: ignore',''),
    ('    _q: list[str] = []', '''    if "!" in query:
        from searx.external_bang import EXTERNAL_BANGS, get_node
    _q: list[str] = []''')])
# Keep SafeLoader semantics and use the bundled libyaml extension when available.
edit('settings_loader.py',changes=[('yaml.safe_load(settings_yaml)',
    'yaml.load(settings_yaml, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))')])

# Web engines and the offline smoke fixture need only these two processors.
edit('search/processors/__init__.py', [
    ('from .online_dictionary import', 'logger = logger.getChild', '\n'),
    ('OnlineParams | OnlineDictParams', 'OfflineParamTypes:', 'OnlineParams\n'),
    ('        OnlineDictionaryProcessor.engine_type:', '    }', '')])
