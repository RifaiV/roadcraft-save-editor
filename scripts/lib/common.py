import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GAME_ROOT_ENV = 'ROADCRAFT_ROOT'


def get_writable_data_dir():
    """Return the writable directory for game data (AppData when frozen, project root when dev)."""
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller executable - use AppData
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
        return base / 'RoadCraftSaveEditor' / 'game_data'
    return ROOT / 'game_data'


def get_writable_images_dir():
    """Return the writable directory for images (AppData when frozen, project root when dev)."""
    if getattr(sys, 'frozen', False):
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
        return base / 'RoadCraftSaveEditor' / 'game_data' / 'images'
    return ROOT / 'game_data' / 'images'


# Backward compatibility - these resolve to the original locations at import time
GAME_DATA = ROOT / 'game_data'
IMAGES = ROOT / 'game_data' / 'images'


def normalize_game_root(path):
    """Return the game root (folder containing paks/client) for ``path`` or its 'root' subfolder."""
    base = Path(path)
    for candidate in (base, base / 'root'):
        try:
            if (candidate / 'paks' / 'client').is_dir():
                return candidate.resolve()
        except OSError:
            continue
    return None


def _steam_dirs():
    dirs = []
    if sys.platform == 'win32':
        try:
            import winreg
        except ImportError:
            winreg = None
        if winreg is not None:
            for hive, key, value in (
                (winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath'),
                (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath'),
                (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Valve\Steam', 'InstallPath'),
            ):
                try:
                    with winreg.OpenKey(hive, key) as handle:
                        dirs.append(Path(winreg.QueryValueEx(handle, value)[0]))
                except OSError:
                    pass
    for env_key in ('ProgramFiles(x86)', 'ProgramFiles'):
        base = os.environ.get(env_key)
        if base:
            dirs.append(Path(base) / 'Steam')
    return dirs


def _steam_install_roots():
    """RoadCraft folders in every Steam library known to the Steam client."""
    roots = []
    for steam in _steam_dirs():
        roots.append(steam / 'steamapps' / 'common' / 'RoadCraft')
        try:
            text = (steam / 'steamapps' / 'libraryfolders.vdf').read_text('utf-8', errors='replace')
        except OSError:
            continue
        for match in re.finditer(r'"path"\s*"([^"]+)"', text):
            library = Path(match.group(1).replace('\\\\', '\\'))
            roots.append(library / 'steamapps' / 'common' / 'RoadCraft')
    return roots


def _epic_install_roots():
    """RoadCraft folders listed in Epic Games Launcher install manifests."""
    manifests = Path(os.environ.get('ProgramData', r'C:\ProgramData')) / 'Epic' / 'EpicGamesLauncher' / 'Data' / 'Manifests'
    roots = []
    if not manifests.is_dir():
        return roots
    for item in sorted(manifests.glob('*.item')):
        try:
            info = json.loads(item.read_text('utf-8', errors='replace'))
        except (OSError, ValueError):
            continue
        if not isinstance(info, dict):
            continue
        name = f"{info.get('DisplayName', '')} {info.get('AppName', '')}".lower()
        location = info.get('InstallLocation')
        if 'roadcraft' in name and isinstance(location, str) and location:
            roots.append(Path(location))
    return roots


def find_game_root():
    """Auto-detect the game root from ROADCRAFT_ROOT, ROADCRAFT_GAME_ROOT, Steam libraries and Epic manifests.

    No drive letters or folder names are guessed; returns None when nothing is found.
    """
    candidates = []
    # Check both env vars (ROADCRAFT_GAME_ROOT is set by the EXE)
    for env_var in ('ROADCRAFT_ROOT', 'ROADCRAFT_GAME_ROOT'):
        env_root = os.environ.get(env_var, '').strip()
        if env_root:
            candidates.append(Path(env_root))
    candidates.extend(_steam_install_roots())
    candidates.extend(_epic_install_roots())
    seen = set()
    for path in candidates:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        root = normalize_game_root(path)
        if root:
            return root
    return None


def resolve_game_root(*, pick_folder=False):
    if len(sys.argv) > 1:
        path = normalize_game_root(sys.argv[1])
        if not path:
            print(f'Invalid game root (missing paks/client/): {Path(sys.argv[1]).resolve()}')
            sys.exit(1)
        return path

    root = find_game_root()
    if root:
        return root
    if not pick_folder:
        return None

    import tkinter as tk
    import tkinter.filedialog as fd

    dialog = tk.Tk()
    dialog.withdraw()
    print('RoadCraft not found automatically.')
    print(f'Set {GAME_ROOT_ENV}, pass the game root as an argument, or choose the folder below.')
    print('Select RoadCraft root folder (must contain paks/client/)...')
    while True:
        chosen = fd.askdirectory(title='Select the folder where RoadCraft is installed')
        if not chosen:
            print('No folder selected.')
            sys.exit(1)
        path = normalize_game_root(chosen)
        if path:
            dialog.destroy()
            return path
        print('Wrong folder — select the RoadCraft folder (or its root subfolder); it must contain paks/client/')


def game_root_help():
    return (
        f'RoadCraft not found.\n'
        f'  1. Pass game root: python scripts/extract_data.py "C:\\\\path\\\\to\\\\RoadCraft\\\\root"\n'
        f'  2. Or set env var: {GAME_ROOT_ENV}=C:\\\\path\\\\to\\\\RoadCraft\\\\root\n'
        f'  3. Or install via Steam / Epic (auto-detected when possible)'
    )


def load_strings(game_root, *, uid_only=False):
    pak = game_root / 'paks' / 'client' / 'default' / 'default.pak'
    text = zipfile.ZipFile(pak).read('texts/strings_english.str').decode('utf-16-le')
    pattern = r'(UID_[A-Z0-9_]+)\s+"((?:[^"\\]|\\.)*)"' if uid_only else r'((?:UID|UI)_[A-Z0-9_]+)\s+"((?:[^"\\]|\\.)*)"'
    strings = {}
    for match in re.finditer(pattern, text):
        strings[match.group(1)] = match.group(2).replace('\\"', '"')
    return strings


def block_bounds(text, start):
    depth = 0
    for index in range(start, len(text)):
        if text[index] == '{':
            depth += 1
        elif text[index] == '}':
            depth -= 1
            if depth == 0:
                return start, index + 1
    return start, len(text)


def all_game_paks(game_root):
    """Every PAK file under ``paks/client`` (recursive), sorted."""
    client = Path(game_root) / 'paks' / 'client'
    if not client.is_dir():
        return []
    return sorted(client.rglob('*.pak'))


def latest_game_mtime(game_root):
    """Newest modification time across every game PAK (0.0 when none are present)."""
    latest = 0.0
    for pak in all_game_paks(game_root):
        try:
            latest = max(latest, pak.stat().st_mtime)
        except OSError:
            continue
    return latest


def pct_pak_paths(default_dir):
    """Texture (``*.pct``) PAK files to search.

    Base pack indices keep their historical order; any extra/DLC texture packs
    (higher indices or other folders) are appended so new content is picked up
    without touching the extractor.
    """
    default_dir = Path(default_dir)
    # Accept either the game root or the .../paks/client/default folder.
    nested = default_dir / 'paks' / 'client' / 'default'
    if nested.is_dir():
        default_dir = nested
    client = default_dir.parent
    paths = []
    for index in range(64):
        candidate = default_dir / f'default_pct_{index}.pak'
        if candidate.is_file():
            paths.append(candidate)
    if client.is_dir():
        for pak in sorted(client.rglob('*.pak')):
            if pak in paths:
                continue
            if 'pct' in pak.name.lower():
                paths.append(pak)
    return paths


_DLC_HINTS = ('dlc', 'expansion', 'foundation')


def _is_dlc_pak(pak):
    """True when a PAK lives in / is named like a DLC or expansion pack."""
    haystack = ' '.join(part.lower() for part in Path(pak).parts)
    return any(hint in haystack for hint in _DLC_HINTS)


def resource_pak_paths(game_root):
    """PAK files that carry UI texture resources (base first, then DLC/extras).

    Only the main ``resources.pak`` and DLC-named packs are considered: the
    non-retail/editor packs intentionally stay out of the retail asset set.
    """
    client = Path(game_root) / 'paks' / 'client'
    paths = []
    base = client / 'resources.pak'
    if base.is_file():
        paths.append(base)
    if client.is_dir():
        for pak in sorted(client.rglob('*.pak')):
            if pak in paths or 'editor' in pak.parts:
                continue
            if _is_dlc_pak(pak):
                paths.append(pak)
    return paths


def data_pak_paths(game_root):
    """PAK files that can carry data SSO (base data first, then DLC/extras)."""
    client = Path(game_root) / 'paks' / 'client'
    default_dir = client / 'default'
    paths = []
    base = default_dir / 'default_other.pak'
    if base.is_file():
        paths.append(base)
    if client.is_dir():
        for pak in sorted(client.rglob('*.pak')):
            if pak in paths or 'editor' in pak.parts:
                continue
            if pak.name.lower().endswith('_other.pak') or _is_dlc_pak(pak):
                paths.append(pak)
    return paths


class GameDataPaks:
    """Sequential reader for data SSO entries across the base data PAK and DLC PAKs.

    The base ``default_other.pak`` is searched first, so behaviour is unchanged
    for the current game; extra/DLC packs are only consulted for entries the
    base pack does not contain.
    """

    def __init__(self, game_root):
        self.paths = data_pak_paths(game_root)
        self._handles = []
        self._names = []

    def __enter__(self):
        for path in self.paths:
            try:
                handle = zipfile.ZipFile(path)
            except (zipfile.BadZipFile, OSError):
                continue
            self._handles.append(handle)
            self._names.append(set(handle.namelist()))
        return self

    def __exit__(self, *_exc):
        for handle in self._handles:
            try:
                handle.close()
            except OSError:
                pass
        self._handles = []
        self._names = []

    def read(self, name):
        for handle, names in zip(self._handles, self._names):
            if name in names:
                return handle.read(name)
        raise KeyError(name)

    def contains(self, name):
        return any(name in names for names in self._names)


def read_data_entry(game_root, name):
    """Read a single data entry, falling back to DLC PAKs when the base pack lacks it."""
    with GameDataPaks(game_root) as paks:
        return paks.read(name)


def read_data_text(game_root, name, encoding='utf-8', errors='ignore'):
    return read_data_entry(game_root, name).decode(encoding, errors)
