import json
import os
import sys
from pathlib import Path


def display_path(path):
    if not path:
        return path
    normalized = os.path.normpath(path)
    parts = normalized.split(os.sep)
    for i, part in enumerate(parts):
        if part.lower() == 'appdata':
            return os.path.join(*parts[i:])
    return normalized


def _get_writable_base_dir():
    """Get the base writable directory (AppData when frozen, project root when dev)."""
    if getattr(sys, 'frozen', False):
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
        return base / 'RoadCraftSaveEditor'
    return Path(os.path.dirname(os.path.abspath(__file__)))


def _get_bundled_base_dir():
    """Get the bundled resource base directory (_MEIPASS when frozen, project root when dev)."""
    base_path = getattr(sys, '_MEIPASS', None)
    if base_path:
        return Path(base_path)
    return Path(os.path.dirname(os.path.abspath(__file__)))


def resource_dirs(relative_path):
    """Return existing candidate directories in priority order (writable AppData first, then bundled)."""
    candidates = []
    seen = set()
    for base in (_get_writable_base_dir(), _get_bundled_base_dir()):
        candidate = base / relative_path
        norm = os.path.normcase(os.path.abspath(str(candidate)))
        if norm in seen:
            continue
        seen.add(norm)
        if candidate.is_dir():
            candidates.append(str(candidate))
    return candidates


def resource_path(relative_path):
    """
    Resolve a resource path, checking writable AppData first (for extracted data),
    then _MEIPASS (for bundled resources), then project root.
    """
    writable_path = _get_writable_base_dir() / relative_path
    if writable_path.is_file():
        return str(writable_path)
    if writable_path.is_dir():
        try:
            if any(writable_path.iterdir()):
                return str(writable_path)
        except OSError:
            pass

    bundled_path = _get_bundled_base_dir() / relative_path
    return str(bundled_path)


def load_json(relative_path):
    with open(resource_path(relative_path), encoding='utf-8') as handle:
        return json.load(handle)