import json
import zipfile
from pathlib import Path

from common import resource_pak_paths
from data_buildings import FALLBACK_BUILDING_TEXTURE
from images_vehicles import _extract_texture

BUILDING_PKG = 'textures/ui/packages/package_ui_building_icons/building_3d_icons'


def _get_building_icons_json(output_dir):
    parent_path = Path(output_dir).parent / 'building_icons.json'
    return parent_path if parent_path.is_file() else Path(output_dir) / 'building_icons.json'


def _get_buildings_json(output_dir):
    parent_path = Path(output_dir).parent / 'buildings.json'
    return parent_path if parent_path.is_file() else Path(output_dir) / 'buildings.json'


def _texture_names(output_dir):
    names = set()
    icons_json = _get_building_icons_json(output_dir)
    if icons_json.is_file():
        data = json.loads(icons_json.read_text(encoding='utf-8'))
        names.update(data.get('lib_icons', {}).values())
        names.update(data.get('enum_icons', {}).values())
        names.add(data.get('fallback') or FALLBACK_BUILDING_TEXTURE)
    buildings_json = _get_buildings_json(output_dir)
    if buildings_json.is_file():
        data = json.loads(buildings_json.read_text(encoding='utf-8'))
        for buildings in (data.get('levels') or {}).values():
            for item in buildings:
                texture = item.get('texture')
                if texture:
                    names.add(texture)
    names.discard('')
    if not names:
        names.add(FALLBACK_BUILDING_TEXTURE)
    return sorted(names)


def run(game_root, output_dir):
    resources_pak = resource_pak_paths(game_root)
    default_dir = game_root / 'paks' / 'client' / 'default'
    output_folder = Path(output_dir) / 'buildings'
    output_folder.mkdir(parents=True, exist_ok=True)
    names = _texture_names(output_dir)
    print(f'Buildings: {len(names)} icons -> {output_folder}/')
    saved = 0
    for asset_name in names:
        output_path = output_folder / f'{asset_name}.png'
        if output_path.exists():
            continue
        image = _extract_texture(resources_pak, default_dir, asset_name, BUILDING_PKG)
        if not image:
            # Try alternate subfolders
            for alt_pkg in [
                'textures/ui/packages/package_ui_building_icons',
                'textures/ui/packages/package_ui_building_icons/building_3d_icons',
                'textures/ui/packages/package_ui_building_icons/map',
                'textures/ui/packages',
            ]:
                image = _extract_texture(resources_pak, default_dir, asset_name, alt_pkg)
                if image:
                    break
            
        # Try variations of the asset name
        if not image:
            variations = []
            # Remove _mini suffix
            if '_mini_' in asset_name:
                variations.append(asset_name.replace('_mini_', '_'))
            # Try without size suffix
            if '_108x108' in asset_name:
                variations.append(asset_name.replace('_108x108', ''))
                variations.append(asset_name.replace('_mini_108x108', ''))
            if '_248x248' in asset_name:
                variations.append(asset_name.replace('_248x248', ''))
                variations.append(asset_name.replace('_mini_248x248', ''))
            # Swap size suffixes
            if '_108x108' in asset_name:
                variations.append(asset_name.replace('_108x108', '_248x248'))
            if '_248x248' in asset_name:
                variations.append(asset_name.replace('_248x248', '_108x108'))
            # Try ui_building_ prefix instead of ui_
            if asset_name.startswith('ui_') and not asset_name.startswith('ui_building_'):
                variations.append('ui_building_' + asset_name[3:])
            
            for var_name in variations:
                for alt_pkg in [
                    'textures/ui/packages/package_ui_building_icons',
                    'textures/ui/packages/package_ui_building_icons/building_3d_icons',
                    'textures/ui/packages/package_ui_building_icons/map',
                    'textures/ui/packages',
                ]:
                    image = _extract_texture(resources_pak, default_dir, var_name, alt_pkg)
                    if image:
                        asset_name = var_name  # Use the found name
                        break
                if image:
                    break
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
