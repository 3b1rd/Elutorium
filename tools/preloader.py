"""Preserve an already useful Gecko startup stencil cache across launches."""
from pathlib import Path
import sys


def apply(tree):
    if (tree / 'browser/config/version.txt').read_text().strip() != '153.9.0':
        raise ValueError('Expected ESR 153.9.0')
    source = tree / 'js/xpconnect/loader/ScriptPreloader.cpp'
    text = source.read_text()
    point = '  JS::FrontendContext* fc = JS::NewFrontendContext();'
    start = text.index('void ScriptPreloader::PrepareCacheWriteInternal()')
    end = text.index('void ScriptPreloader::PrepareCacheWrite()', start)
    body = text[start:end]
    if body.count(point) != 1 or 'Elutorium' in body:
        raise ValueError('Unexpected ScriptPreloader source')
    insert = """  // Elutorium: retain a warm cache if a saved script was loaded from it.
  // OpenCache falls back to -current.bin. Invalidation clears mScripts.
  for (auto& script : IterHash(mScripts, Match<ScriptStatus::Saved>())) {
    if (!script->mOriginalProcessTypes.isEmpty()) {
      mSaveComplete = true;
      return;
    }
  }

"""
    source.write_text(text[:start] + body.replace(point, insert + point) + text[end:])


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
