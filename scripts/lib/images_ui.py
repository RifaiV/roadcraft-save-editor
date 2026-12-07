from PIL import Image
from pathlib import Path

from common import resource_pak_paths
from images_vehicles import _extract_texture

COMMON_PKG = 'textures/ui/packages/package_ui_common'

_UI_MAP = [
    ('ui_common_new_car_icon', COMMON_PKG, 'trucks/ui_new_car_icon'),
]

def run(game_root, output_dir):
    resources_pak = resource_pak_paths(game_root)
    default_dir = game_root / 'paks' / 'client' / 'default'
    output_folder = Path(output_dir)
    output_folder.mkdir(parents=True, exist_ok=True)

    saved = 0
    for name, pkg, rel_out in _UI_MAP:
        output_path = output_folder / f'{rel_out}.png'
        if output_path.exists():
            continue
        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            image = _extract_texture(resources_pak, default_dir, name, pkg)
        except Exception:
            continue
        if image:
            bbox = image.getbbox()
            if bbox:
                image = image.crop(bbox)
            image.save(output_path, 'PNG')
            print(f'  {rel_out}.png')
            saved += 1
        else:
            print(f'  FAIL {name}')
    return saved
