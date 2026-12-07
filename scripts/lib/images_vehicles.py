import re
import zipfile
from pathlib import Path

from PIL import Image
import texture2ddecoder

from common import pct_pak_paths, resource_pak_paths

TRUCK_PKG = 'textures/ui/packages/package_ui_vehicles_icons'
MAP_PKG = 'textures/ui/packages/package_ui_hub_menu/minimaps'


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


def _decode_texture(header, mips, pct_path, default_dir):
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


def _extract_texture(resources_pak, default_dir, name, package):
    if not isinstance(resources_pak, (list, tuple)):
        resources_pak = [resources_pak]
    asset_path = f'{package}/{name}.asset/{name}.texture.asset'
    for pak in resources_pak:
        with zipfile.ZipFile(str(pak)) as handle:
            try:
                asset_text = handle.read(asset_path).decode()
            except KeyError:
                continue
            pct_match = re.search(r'linkPct:\s*res://(\S+)', asset_text)
            if not pct_match:
                return None
            pct_path = pct_match.group(1)
            try:
                meta_text = handle.read(pct_path).decode()
            except KeyError:
                return None
        header, mips = _parse_meta(meta_text)
        return _decode_texture(header, mips, pct_path, default_dir)
    return None


def _extract_folder(game_root, title, package, folder, output_dir):
    resources_paks = resource_pak_paths(game_root)
    default_dir = game_root / 'paks' / 'client' / 'default'
    output_folder = Path(output_dir) / folder
    output_folder.mkdir(parents=True, exist_ok=True)

    assets = set()
    for pak in resources_paks:
        try:
            with zipfile.ZipFile(str(pak)) as handle:
                assets.update(
                    name.split('/')[-2].replace('.asset', '')
                    for name in handle.namelist()
                    if name.startswith(f'{package}/') and name.endswith('.texture.asset')
                )
        except (zipfile.BadZipFile, OSError):
            continue
    assets = sorted(assets)

    print(f'{title}: {len(assets)} found -> {output_folder}/')
    saved = 0
    for asset_name in assets:
        output_path = output_folder / f'{asset_name}.png'
        if output_path.exists():
            continue
        image = _extract_texture(resources_paks, default_dir, asset_name, package)
        if image:
            bbox = image.getbbox()
            if bbox:
                image = image.crop(bbox)
            image.save(output_path, 'PNG')
            print(f'  {asset_name}')
            saved += 1
        else:
            print(f'  FAIL {asset_name}')
    return saved


def run(game_root, output_dir):
    trucks = _extract_folder(game_root, 'Trucks', TRUCK_PKG, 'trucks', output_dir)
    maps = _extract_folder(game_root, 'Maps', MAP_PKG, 'maps', output_dir)
    return trucks + maps
