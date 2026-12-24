"""Use only the locally built Elutorium engine."""
import os
from pathlib import Path


def prepare(root, notify):
    engine = Path(__file__).resolve().parents[1] / 'engine'
    binary = engine / 'firefox'
    if not binary.is_file() or not os.access(binary, os.X_OK) or not (engine/'libxul.so').is_file():
        raise RuntimeError('Local Gecko is missing. Build Gecko or reinstall Elutorium.')
    return binary
