import json
import zipfile
from pathlib import Path

from common import resource_pak_paths
from images_vehicles import _extract_texture

RESOURCE_PKG = 'textures/ui/packages/package_ui_resources/icons'


def _get_resources_json(output_dir):
    parent_path = Path(output_dir).parent / 'resources.json'
    return parent_path if parent_path.is_file() else Path(output_dir) / 'resources.json'


def _texture_names(output_dir):
    resources_json = _get_resources_json(output_dir)
    if resources_json.is_file():
        data = json.loads(resources_json.read_text(encoding='utf-8'))
    else:
        from data_resources import DEFAULT_RESOURCES
        data = DEFAULT_RESOURCES
    names = []
    token = data.get('service_tokens', {}).get('texture')
    if token:
        names.append(token)
    for item in data.get('resources', []):
        texture = item.get('texture')
        if texture:
            names.append(texture)
    return sorted(set(names))


def run(game_root, output_dir):
    resources_pak = resource_pak_paths(game_root)
    default_dir = game_root / 'paks' / 'client' / 'default'
    output_folder = Path(output_dir) / 'resources'
    output_folder.mkdir(parents=True, exist_ok=True)
    names = _texture_names(output_dir)
    print(f'Resources: {len(names)} icons -> {output_folder}/')
    saved = 0
    for asset_name in names:
        output_path = output_folder / f'{asset_name}.png'
        if output_path.exists():
            continue
        image = _extract_texture(resources_pak, default_dir, asset_name, RESOURCE_PKG)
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
