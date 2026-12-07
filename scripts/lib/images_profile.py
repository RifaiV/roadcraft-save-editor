import json
import re
import shutil
import struct
import zipfile
from pathlib import Path

from PIL import Image
import texture2ddecoder

from common import pct_pak_paths, resource_pak_paths

PKG = 'textures/ui/packages/package_ui_customization'
BSVG_CMD = {0: ('M', 2), 1: ('L', 2), 2: ('C', 6), 3: ('S', 1), 4: ('Z', 0), 7: ('E', 0), 8: ('F', 0)}


def _parse_bsvg(data):
    vw = struct.unpack('<f', data[4:8])[0]
    vh = struct.unpack('<f', data[8:12])[0]
    offset = 12
    subpaths = []
    current_path = []
    in_path = False
    while offset < len(data):
        cmd = data[offset]
        offset += 1
        if cmd > 15:
            continue
        name, arity = BSVG_CMD.get(cmd, ('?', 0))
        ops = []
        for _ in range(arity):
            if offset + 4 <= len(data):
                ops.append(struct.unpack('<f', data[offset:offset + 4])[0])
                offset += 4
        if name == 'M':
            if in_path:
                subpaths.append(' '.join(current_path))
                current_path = []
            if len(ops) >= 2:
                current_path.append(f'M {ops[0]:.2f} {ops[1]:.2f}')
                in_path = True
        elif name == 'L' and len(ops) >= 2:
            current_path.append(f'L {ops[0]:.2f} {ops[1]:.2f}')
        elif name == 'C' and len(ops) >= 6:
            current_path.append(
                f'C {ops[0]:.2f} {ops[1]:.2f} {ops[2]:.2f} {ops[3]:.2f} {ops[4]:.2f} {ops[5]:.2f}'
            )
        elif name == 'Z':
            current_path.append('Z')
        elif name == 'E':
            if current_path:
                subpaths.append(' '.join(current_path))
                current_path = []
            in_path = False
    if current_path:
        subpaths.append(' '.join(current_path))
    return subpaths, vw, vh


def _bsvg_to_image(data, size=512):
    subpaths, vw, vh = _parse_bsvg(data)
    if not subpaths or vw <= 0 or vh <= 0:
        return None
    svg_paths = '\n'.join(f'<path d="{path}" fill="#FFFFFF"/>' for path in subpaths)
    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw:.0f} {vh:.0f}">\n'
        f'{svg_paths}\n</svg>'
    )
    try:
        import io
        import sys

        from PyQt6.QtCore import QByteArray, QBuffer, QIODevice, QRectF
        from PyQt6.QtGui import QImage, QPainter, QColor
        from PyQt6.QtSvg import QSvgRenderer
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is None:
            app = QApplication(sys.argv)
        renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))
        if not renderer.isValid():
            return None
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(QColor(0, 0, 0, 0))
        painter = QPainter(image)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, 'PNG')
        return Image.open(io.BytesIO(bytes(buffer.data()))).convert('RGBA')
    except Exception:
        return None


def _parse_meta(text):
    header, mips, in_header = {}, [], False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped == 'header:':
            in_header = True
            continue
        if in_header and not line.startswith('  ') and not line.startswith('-'):
            in_header = False
        if line.startswith('- ') and not in_header:
            mips.append(stripped[2:])
            continue
        match = re.match(r'(?: {2})?(\w+):\s*(.*)', stripped)
        if match and match.group(1) in ('sx', 'sy', 'format', 'nMipMap', 'faceSize', 'sign'):
            value = match.group(2)
            header[match.group(1)] = int(value) if value.lstrip('-').isdigit() else value
    return header, mips


def _find_pct(default_dir, path):
    for pak_path in pct_pak_paths(default_dir):
        try:
            with zipfile.ZipFile(str(pak_path)) as handle:
                return handle.read(path)
        except Exception:
            continue
    return None


def _decode_texture_data(header, mips, pct_path, default_dir):
    if 'sx' not in header:
        return None
    width, height, fmt = header['sx'], header['sy'], header['format']
    mip_dir = '/'.join(pct_path.replace('.pct.resource', '').split('/')[:-1])
    raw = b''.join(
        chunk for chunk in (_find_pct(default_dir, f'{mip_dir}/{name}') for name in mips) if chunk
    )
    if not raw:
        return None
    if fmt == 0:
        return Image.frombytes('RGBA', (width, height), raw[:width * height * 4], 'raw', 'BGRA')
    decoder = {
        52: texture2ddecoder.decode_bc7,
        50: texture2ddecoder.decode_bc3,
        49: texture2ddecoder.decode_bc1,
        12: texture2ddecoder.decode_bc1,
    }.get(fmt)
    if not decoder:
        return None
    block_size = (width + 3) // 4 * (height + 3) // 4 * 16
    return Image.frombytes('RGBA', (width, height), decoder(raw[:block_size], width, height), 'raw', 'BGRA')


def _read_resource(resources_paks, path, decode=True):
    if not isinstance(resources_paks, (list, tuple)):
        resources_paks = [resources_paks]
    for pak in resources_paks:
        try:
            with zipfile.ZipFile(str(pak)) as handle:
                if path in handle.namelist():
                    data = handle.read(path)
                    return data.decode() if decode else data
        except (zipfile.BadZipFile, OSError, KeyError):
            continue
    return None


def _extract_pct(resources_pak, default_dir, pct_path):
    meta_text = _read_resource(resources_pak, pct_path)
    if meta_text is None:
        return None
    header, mips = _parse_meta(meta_text)
    return _decode_texture_data(header, mips, pct_path, default_dir)


def _extract_texture(resources_pak, default_dir, name, package):
    asset_text = _read_resource(resources_pak, f'{package}/{name}.asset/{name}.texture.asset')
    if asset_text is None:
        return None
    pct_match = re.search(r'linkPct:\s*res://(\S+)', asset_text)
    if not pct_match:
        return None
    pct_path = pct_match.group(1)
    meta_text = _read_resource(resources_pak, pct_path)
    if meta_text is None:
        return None
    header, mips = _parse_meta(meta_text)
    return _decode_texture_data(header, mips, pct_path, default_dir)


def _extract_logo_bg_svg(resources_pak, other_pak, ui_icon):
    if not ui_icon or not ui_icon.startswith('logo_bg_'):
        return None
    name = f'ui_customization_logo_bg_{ui_icon[8:]}'
    asset_path = f'svg/package_ui_customization_menu/logo_bg/{name}.svg.asset'
    with zipfile.ZipFile(str(resources_pak)) as handle:
        try:
            text = handle.read(asset_path).decode('utf-8', errors='replace')
        except KeyError:
            return None
    embedded = re.search(r'<svg[^>]*>.*?</svg>', text, re.DOTALL)
    if embedded:
        try:
            import io
            import sys

            from PyQt6.QtCore import QByteArray, QBuffer, QIODevice, QRectF
            from PyQt6.QtGui import QImage, QPainter, QColor
            from PyQt6.QtSvg import QSvgRenderer
            from PyQt6.QtWidgets import QApplication

            app = QApplication.instance()
            if app is None:
                app = QApplication(sys.argv)
            renderer = QSvgRenderer(QByteArray(embedded.group().encode('utf-8')))
            if not renderer.isValid():
                return None
            image = QImage(512, 512, QImage.Format.Format_ARGB32)
            image.fill(QColor(0, 0, 0, 0))
            painter = QPainter(image)
            renderer.render(painter, QRectF(0, 0, 512, 512))
            painter.end()
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            image.save(buffer, 'PNG')
            return Image.open(io.BytesIO(bytes(buffer.data()))).convert('RGBA')
        except Exception:
            return None
    blob_match = re.search(r'bytecodeBlob:\s*(\S+)', text)
    if not blob_match or not other_pak.exists():
        return None
    bsvg_path = f'svg/package_ui_customization_menu/logo_bg/{blob_match.group(1)}'
    with zipfile.ZipFile(str(other_pak)) as handle:
        if bsvg_path not in handle.namelist():
            return None
        return _bsvg_to_image(handle.read(bsvg_path))


def _save_png(image, path, force=False):
    if path.exists():
        return True
    if image and (force or not path.exists()):
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, 'PNG')
        return True
    return False


def _load_texture_names(output_dir):
    materials_json = _get_materials_json(output_dir)
    data = json.loads(materials_json.read_text(encoding='utf-8'))
    layers = data.get('graffiti_layers', {})
    logos = sorted({
        item['textureName']
        for item in layers.get('LAYER_1', {}).get('items', [])
        if item.get('save_key') not in ('', 'Empty') and item.get('textureName')
    })
    bg_items = [
        item for item in layers.get('LAYER_0', {}).get('items', [])
        if item.get('save_key') not in ('', 'Empty') and item.get('textureName')
    ]
    bgs = sorted({item['textureName'] for item in bg_items})
    bg_ui_icons = {item['textureName']: item.get('uiIcon', '') for item in bg_items}
    return logos, bgs, bg_ui_icons


def _cleanup_legacy_dirs(output_dir):
    legacy = Path(output_dir) / 'customization'
    if legacy.is_dir():
        for name in ('liveries', 'logos', 'logo_bg'):
            src = legacy / name
            if not src.is_dir():
                continue
            dst = Path(output_dir) / name
            dst.mkdir(parents=True, exist_ok=True)
            for child in src.iterdir():
                target = dst / child.name
                if not target.exists():
                    shutil.move(str(child), str(target))
            if src.is_dir() and not any(src.iterdir()):
                src.rmdir()
        if legacy.is_dir():
            shutil.rmtree(legacy)
    for name in ('logo_backdrop', 'backdrops'):
        folder = Path(output_dir) / name
        if folder.is_dir():
            shutil.rmtree(folder)


def _get_materials_json(output_dir):
    # When run from EXE, output_dir is images/ subfolder; game_data.json is in parent
    return Path(output_dir).parent / 'game_data.json'


def run(game_root, output_dir):
    materials_json = _get_materials_json(output_dir)
    if not materials_json.exists():
        raise FileNotFoundError(
            f'Missing {materials_json.name}. Run extract_data.py first.'
        )

    _cleanup_legacy_dirs(output_dir)
    resources_pak = resource_pak_paths(game_root)
    default_dir = game_root / 'paks' / 'client' / 'default'

    print('Liveries...')
    livery_dir = Path(output_dir) / 'liveries'
    livery_dir.mkdir(parents=True, exist_ok=True)
    assets = set()
    for pak in resources_pak:
        try:
            with zipfile.ZipFile(str(pak)) as handle:
                assets.update(
                    name.split('/')[-2].replace('.asset', '')
                    for name in handle.namelist()
                    if name.startswith(f'{PKG}/') and name.endswith('.texture.asset') and 'livery' in name.lower()
                )
        except (zipfile.BadZipFile, OSError):
            continue
    assets = sorted(assets)
    for asset_name in assets:
        path = livery_dir / f'{asset_name}.png'
        if path.exists():
            continue
        if _save_png(_extract_texture(resources_pak, default_dir, asset_name, PKG), path):
            print(f'  {asset_name}')

    logo_names, bg_names, bg_ui_icons = _load_texture_names(output_dir)

    print('\nLogos...')
    logos_dir = Path(output_dir) / 'logos'
    logos_dir.mkdir(parents=True, exist_ok=True)
    for texture_name in logo_names:
        out_path = logos_dir / f'ui_logos_{texture_name}.png'
        if out_path.exists():
            continue
        pct_path = f'pct/ui_logos_{texture_name}.pct.resource'
        if _save_png(_extract_pct(resources_pak, default_dir, pct_path), out_path):
            print(f'  ui_logos_{texture_name}.png')
        else:
            print(f'  FAIL ui_logos_{texture_name}.png')

    print('\nLogo backgrounds...')
    bg_dir = Path(output_dir) / 'logo_bg'
    bg_dir.mkdir(parents=True, exist_ok=True)
    none_path = bg_dir / 'ui_customization_logo_bg_none.png'
    if _save_png(_extract_texture(resources_pak, default_dir, 'ui_customization_logo_bg_none', PKG), none_path):
        print('  ui_customization_logo_bg_none.png')
    else:
        print('  FAIL ui_customization_logo_bg_none.png')
    for texture_name in bg_names:
        out_path = bg_dir / f'ui_logos_{texture_name}.png'
        if out_path.exists():
            continue
        pct_path = f'pct/ui_logos_{texture_name}.pct.resource'
        image = _extract_pct(resources_pak, default_dir, pct_path)
        if _save_png(image, out_path):
            print(f'  ui_logos_{texture_name}.png')
        else:
            print(f'  FAIL ui_logos_{texture_name}.png')

    print(f'\nProfile images saved under {output_dir}')
