import hashlib
import os
import shutil
import sys
import time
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
FINAL_EXE = DIST_DIR / f'{APP_NAME}.exe'
STAGED_EXE = STAGING_DIST_DIR / f'{APP_NAME}.exe'

REQUIRED_PATHS = [
    ROOT / 'main.py',
    ROOT / 'assets' / 'ui' / 'background.jpg',
    ROOT / 'assets' / 'ui' / 'logo.png',
    ROOT / 'assets' / 'ui' / 'arrow_up.svg',
    ROOT / 'assets' / 'ui' / 'arrow_down.svg',
]

OPTIONAL_GAME_DATA_PATHS = [
    ROOT / 'game_data' / 'game_data.json',
    ROOT / 'game_data' / 'maps.json',
    ROOT / 'game_data' / 'trucks.json',
    ROOT / 'game_data' / 'images' / 'trucks',
    ROOT / 'game_data' / 'images' / 'maps',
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
    missing_gd = [p for p in OPTIONAL_GAME_DATA_PATHS if not p.exists()]
    if missing_gd:
        lines = '\n'.join(f'  - {p.relative_to(ROOT)}' for p in missing_gd)
        print(
            f'WARNING: Some game_data files are missing (EXE will auto-extract from RoadCraft on launch):\n{lines}\n'
        )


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


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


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

    args = [
        str(MAIN_SCRIPT),
        f'--name={APP_NAME}',
        '--onefile',
        '--windowed',
        '--noupx',  # Avoids UPX antivirus false positives and speeds up startup
        '--clean',
        '--noconfirm',
        f'--add-data={ROOT / "assets" / "ui"}{os.pathsep}assets/ui',
        f'--add-data={clean_scripts}{os.pathsep}scripts',
        f'--distpath={STAGING_DIST_DIR}',
        f'--workpath={STAGING_WORK_DIR}',
        f'--specpath={BUILD_DIR}',
    ]
    if (ROOT / 'game_data').is_dir():
        args.append(f'--add-data={ROOT / "game_data"}{os.pathsep}game_data')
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

    out_exe = FINAL_EXE
    try:
        os.replace(STAGED_EXE, FINAL_EXE)
        shutil.rmtree(STAGING_DIST_DIR, ignore_errors=True)
    except PermissionError:
        out_exe = STAGED_EXE
        print(f'WARNING: Existing EXE is locked: {FINAL_EXE}')
        print(f'Close the running EXE and copy/rebuild from: {STAGED_EXE}')

    shutil.rmtree(STAGING_SCRIPTS_DIR, ignore_errors=True)

    size_mb = out_exe.stat().st_size / (1024 * 1024)
    elapsed = time.perf_counter() - t0
    print(f'\nBuild complete in {elapsed:.1f}s')
    print(f'  Output : {out_exe}')
    print(f'  Size   : {size_mb:.2f} MB')
    print(f'  SHA256 : {_sha256(out_exe)}')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'BUILD FAILED: {exc}', file=sys.stderr)
        sys.exit(1)
