import json
import re
import zipfile
from datetime import date
from pathlib import Path

from common import block_bounds, load_strings, read_data_text, resource_pak_paths

LEVEL_LIBRARY_SSO = 'ssl/autogen_designer_wizard/levels/auto_level_library.sso'
RETAIL_LEVELS_SSO = 'ssl/autogen_designer_wizard/levels/auto_retail_levels.sso'
MINIMAP_PKG = 'textures/ui/packages/package_ui_hub_menu/minimaps'


def _load_minimap_assets(game_root):
    assets = set()
    for pak in resource_pak_paths(game_root):
        try:
            with zipfile.ZipFile(pak) as handle:
                assets.update(
                    name.split('/')[-2].replace('.asset', '')
                    for name in handle.namelist()
                    if name.startswith(f'{MINIMAP_PKG}/') and name.endswith('.texture.asset')
                )
        except (zipfile.BadZipFile, OSError):
            continue
    return sorted(assets)


def _parse_level_library(sso_text):
    levels = {}
    for match in re.finditer(r'^\s{3}(rb_map_\w+)\s*=\s*\{', sso_text, re.M):
        level_id = match.group(1)
        start, end = block_bounds(sso_text, match.start())
        block = sso_text[start:end]
        loc = re.search(r'localizedName\s*=\s*"([^"]+)"', block)
        levels[level_id] = {'localizedName': loc.group(1) if loc else ''}
    return levels


def _parse_retail_level_ids(sso_text):
    return set(re.findall(r'^\s{3}(rb_map_\w+)\s*=\s*\{', sso_text, re.M))


def _map_number(level_id):
    match = re.search(r'rb_map_(\d+)_', level_id)
    return int(match.group(1)) if match else 999


def _resolve_minimap_asset(level_id, assets):
    num = _map_number(level_id)
    if not num or num >= 999:
        return None
    matches = []
    for asset in assets:
        if asset.endswith(f'_{num}') or asset.endswith(f'_{num}_minimap'):
            matches.append(asset)
        elif f'map{num}' in asset.lower() or asset.endswith(str(num)):
            matches.append(asset)
    if len(matches) == 1:
        return matches[0]
    by_num = {
        1: 'ui_storm_preparation_minimap',
        2: 'ui_after_storm_minimap',
        3: 'ui_incommunicado_minimap',
        4: 'ui_salt_mines_minimap',
        5: 'ui_dam_break_minimap',
        6: 'ui_sinkholes_minimap',
        7: 'ui_contamination_minimap',
        8: 'ui_washout_minimap_8',
        9: 'ui_sandstorm_minimap',
        10: 'ui_geothermal_minimap',
        12: 'ui_map12_minimap',
        13: 'ui_map13_minimap',
    }
    hint = by_num.get(num)
    if hint and hint in assets:
        return hint
    return matches[0] if matches else hint


def _get_maps_json(output_dir):
    return Path(output_dir) / 'maps.json'


def run(game_root, output_dir):
    default_pak = game_root / 'paks' / 'client' / 'default' / 'default.pak'
    if not default_pak.exists():
        raise FileNotFoundError(f'Missing: {default_pak}')

    library_text = read_data_text(game_root, LEVEL_LIBRARY_SSO)
    retail_text = read_data_text(game_root, RETAIL_LEVELS_SSO)

    strings = load_strings(game_root)
    level_library = _parse_level_library(library_text)
    retail_ids = _parse_retail_level_ids(retail_text)
    minimap_assets = _load_minimap_assets(game_root)
    rows = []
    skipped = []

    for level_id in sorted(level_library, key=_map_number):
        if retail_ids and level_id not in retail_ids:
            continue
        loc_key = level_library[level_id].get('localizedName', '')
        display = strings.get(loc_key, '')
        if not display:
            skipped.append((level_id, loc_key or '(missing localizedName)'))
            continue
        rows.append({
            'id': level_id,
            'display_name': display,
            'localizedName': loc_key,
            'map_number': _map_number(level_id),
            'minimap_asset': _resolve_minimap_asset(level_id, minimap_assets),
        })

    if not rows:
        raise RuntimeError('No maps extracted — check PAK paths and string keys.')

    maps_json = _get_maps_json(output_dir)
    maps_json.parent.mkdir(parents=True, exist_ok=True)
    maps_json.write_text(
        json.dumps({'generated': date.today().isoformat(), 'maps': rows}, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
    )

    print(f'Maps exported: {len(rows)}')
    print(f'Saved: {maps_json.name}')
    if skipped:
        print(f'Skipped {len(skipped)} level(s) without English name')
    return len(rows)
