import hashlib
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

import PyInstaller.__main__

APP_NAME = 'RoadCraft SaveEditor'
ROOT = Path(__file__).resolve().parent.parent
MAIN_SCRIPT = ROOT / 'main.py'
ICON_PATH = ROOT / 'assets' / 'ui' / 'icon.ico'
DIST_DIR = ROOT / 'dist'
BUILD_DIR = ROOT / 'build'
STAGING_DIST_DIR = DIST_DIR / '_build_staging'
STAGING_WORK_DIR = BUILD_DIR / '_pyinstaller_staging'
STAGING_SCRIPTS_DIR = BUILD_DIR / '_scripts_staging'
STAGING_ASSETS_DIR = BUILD_DIR / '_assets_staging'
FINAL_DIR = DIST_DIR / APP_NAME
FINAL_EXE = FINAL_DIR / f'{APP_NAME}.exe'
FINAL_ZIP = DIST_DIR / f'{APP_NAME}.zip'
STAGED_DIR = STAGING_DIST_DIR / APP_NAME
STAGED_EXE = STAGED_DIR / f'{APP_NAME}.exe'

REQUIRED_PATHS = [
    ROOT / 'main.py',
    ROOT / 'assets' / 'ui' / 'logo.png',
    ROOT / 'assets' / 'ui' / 'arrow_up.svg',
    ROOT / 'assets' / 'ui' / 'arrow_down.svg',
]

HIDDEN_IMPORTS = [
    'PIL',
    'PIL.Image',
    'PIL.ImageFile',
    'PIL.PngImagePlugin',
    'PIL.JpegImagePlugin',
    'PyQt6.QtSvg',
    'lz4',
    'lz4.block',
    'lz4.frame',
    'texture2ddecoder',
]

EXCLUDED_MODULES = [
    'tkinter',
    '_tkinter',
    'unittest',
    'pytest',
    'PyQt6.QtWebEngine',
    'PyQt6.QtWebEngineCore',
    'PyQt6.QtWebEngineWidgets',
    'PyQt6.QtMultimedia',
    'PyQt6.QtMultimediaWidgets',
    'PyQt6.QtQml',
    'PyQt6.QtQuick',
    'PyQt6.Qt3DCore',
    'PyQt6.Qt3DRender',
]


def _preflight_check():
    missing = [p for p in REQUIRED_PATHS if not p.exists()]
    if missing:
        lines = '\n'.join(f'  - {p.relative_to(ROOT)}' for p in missing)
        raise FileNotFoundError(f'Missing required app files before build:\n{lines}')


def _stage_clean_scripts() -> Path:
    """Copy only runtime extraction scripts (no __pycache__ or build_exe.py)."""
    if STAGING_SCRIPTS_DIR.exists():
        shutil.rmtree(STAGING_SCRIPTS_DIR)
    STAGING_SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    for name in ('extract_data.py', 'extract_images.py'):
        src = ROOT / 'scripts' / name
        if src.is_file():
            shutil.copy2(src, STAGING_SCRIPTS_DIR / name)
    lib_src = ROOT / 'scripts' / 'lib'
    if lib_src.is_dir():
        shutil.copytree(
            lib_src,
            STAGING_SCRIPTS_DIR / 'lib',
            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'),
        )
    return STAGING_SCRIPTS_DIR


# The download carries no game art or game data: the app reads them from the player's own game on first start.
def _stage_assets() -> Path:
    if STAGING_ASSETS_DIR.exists():
        shutil.rmtree(STAGING_ASSETS_DIR)
    shutil.copytree(ROOT / 'assets' / 'ui', STAGING_ASSETS_DIR, ignore=shutil.ignore_patterns('background.jpg'))
    return STAGING_ASSETS_DIR


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


# Mod sites reject an archive inside the upload, and Python imports from a folder of the same name just as well.
def _unpack_base_library(app_dir: Path):
    archive = app_dir / '_internal' / 'base_library.zip'
    if not archive.is_file():
        return
    packed = archive.with_suffix('.tmp')
    archive.replace(packed)
    with zipfile.ZipFile(packed) as z:
        z.extractall(archive)
    packed.unlink()


def main():
    t0 = time.perf_counter()
    _preflight_check()

    icon_path = ICON_PATH if ICON_PATH.exists() else None
    if icon_path is None:
        print(f'WARNING: Icon not found at: {ICON_PATH} — continuing without icon.')

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    for d in (STAGING_DIST_DIR, STAGING_WORK_DIR):
        if d.exists():
            shutil.rmtree(d)

    clean_scripts = _stage_clean_scripts()
    clean_assets = _stage_assets()

    args = [
        str(MAIN_SCRIPT),
        f'--name={APP_NAME}',
        '--onedir',
        '--windowed',
        '--noupx',  # Avoids UPX antivirus false positives and speeds up startup
        '--clean',
        '--noconfirm',
        f'--add-data={clean_assets}{os.pathsep}assets/ui',
        f'--add-data={clean_scripts}{os.pathsep}scripts',
        f'--distpath={STAGING_DIST_DIR}',
        f'--workpath={STAGING_WORK_DIR}',
        f'--specpath={BUILD_DIR}',
    ]
    for mod in HIDDEN_IMPORTS:
        args.append(f'--hidden-import={mod}')
    for mod in EXCLUDED_MODULES:
        args.append(f'--exclude-module={mod}')
    if icon_path:
        args.append(f'--icon={icon_path}')

    print(f'Building {APP_NAME}.exe ...')
    os.chdir(ROOT)
    PyInstaller.__main__.run(args)

    if not STAGED_EXE.exists():
        raise FileNotFoundError(f'Expected built executable was not produced: {STAGED_EXE}')

    _unpack_base_library(STAGED_DIR)
    try:
        if FINAL_DIR.exists():
            shutil.rmtree(FINAL_DIR)
        os.replace(STAGED_DIR, FINAL_DIR)
    except PermissionError:
        raise PermissionError(f'Close the running app, then build again: {FINAL_DIR}')

    shutil.rmtree(STAGING_DIST_DIR, ignore_errors=True)
    shutil.rmtree(STAGING_SCRIPTS_DIR, ignore_errors=True)
    shutil.rmtree(STAGING_ASSETS_DIR, ignore_errors=True)
    shutil.make_archive(str(DIST_DIR / APP_NAME), 'zip', root_dir=DIST_DIR, base_dir=APP_NAME)

    size_mb = FINAL_ZIP.stat().st_size / (1024 * 1024)
    elapsed = time.perf_counter() - t0
    print(f'\nBuild complete in {elapsed:.1f}s')
    print(f'  App    : {FINAL_EXE}')
    print(f'  Upload : {FINAL_ZIP}')
    print(f'  Size   : {size_mb:.2f} MB')
    print(f'  SHA256 : {_sha256(FINAL_ZIP)}')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'BUILD FAILED: {exc}', file=sys.stderr)
        sys.exit(1)
