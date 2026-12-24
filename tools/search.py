"""Launch an isolated Python interpreter with a private dependency directory."""
import platform
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / 'sx'
if not SOURCE.is_dir():
    SOURCE = PROJECT / 'build/sx'


RUNTIME = PROJECT / 'runtime'
if not RUNTIME.is_dir():
    RUNTIME = PROJECT / 'build' / ('runtime-' + platform.machine())
PYTHON = RUNTIME / 'bin/python3.12'


def dependencies():
    if not (SOURCE / 'searx/webapp.py').is_file() or not PYTHON.is_file() or not (RUNTIME/'deps').is_dir():
        raise RuntimeError('Search runtime missing. Build it with python3 tools/offline.py ' + platform.machine())
    return RUNTIME/'deps'


def workspace(root):
    for directory in (os.environ.get('XDG_RUNTIME_DIR'), '/dev/shm', str(root)):
        if not directory or not Path(directory).is_absolute():
            continue
        try:
            return tempfile.TemporaryDirectory(prefix='elutorium-', dir=directory)
        except OSError:
            continue
    raise RuntimeError('No private temporary directory available')


class Worker:
    def __init__(self, source, deps, folder, settings=None):
        config = Path(folder) / 'settings.yml'
        if settings is None:
            settings = """use_default_settings:
  engines:
    keep_only: [duckduckgo, google cse]
general:
  enable_metrics: false
server:
  limiter: false
  secret_key: "%s"
search:
  formats: [html, json]
""" % secrets.token_hex(32)
        if not config.exists():
            config.write_text(settings)
        env = {k:v for k,v in os.environ.items() if not k.startswith('SEARXNG_')}
        env.update(SEARXNG_SETTINGS_PATH=str(config), SEARXNG_CACHE_PATH=folder, TMPDIR=folder)
        self.channel, other = socket.socketpair()
        self.stream = self.channel.makefile('rb')
        self.process = None
        try:
            with other:
                self.process = subprocess.Popen(
                    [str(PYTHON), '-ISB', str(PROJECT/'tools/worker.py'), str(other.fileno()),
                     str(source), str(deps)], cwd=folder, env=env, pass_fds=(other.fileno(),))
            self.channel.settimeout(45)
            if self.read() != {'ready': True}:
                raise RuntimeError('Search worker failed to initialize')
            self.channel.settimeout(30)
        except BaseException:
            self.close()
            raise

    def read(self):
        line = self.stream.readline(8 * 1024 * 1024)
        if not line.endswith(b'\n'):
            raise RuntimeError('Search worker disconnected or returned too much data')
        return json.loads(line)

    def query(self, text):
        self.channel.sendall(json.dumps(text).encode() + b'\n')
        hits = self.read()
        if not isinstance(hits, list):
            raise RuntimeError('Search failed')
        return hits

    def close(self):
        self.stream.close()
        self.channel.close()
        if self.process and self.process.poll() is None:
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
