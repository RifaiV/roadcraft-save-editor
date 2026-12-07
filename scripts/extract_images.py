import sys
import os
from pathlib import Path

_LIB = Path(__file__).resolve().parent / 'lib'
sys.path.insert(0, str(_LIB))

from common import resolve_game_root, get_writable_images_dir
from images_profile import run as extract_profile_images
from images_resources import run as extract_resource_images
from images_buildings import run as extract_building_images
from images_vehicles import run as extract_vehicle_images
from images_ui import run as extract_ui_images
from images_bsvg import run as extract_bsvg_images


def main():
    # Check for game root from environment (when run from EXE)
    game_root = None
    env_game_root = os.environ.get('ROADCRAFT_ROOT') or os.environ.get('ROADCRAFT_GAME_ROOT')
    if env_game_root:
        game_root = Path(env_game_root)
    else:
        game_root = resolve_game_root(pick_folder=True)
    
    if not game_root:
        print('Game root not found. Set ROADCRAFT_ROOT env var or pass as argument.')
        sys.exit(1)
    
    # Check for metadata path from environment (when run from EXE)
    metadata_path = os.environ.get('ROADCRAFT_METADATA_PATH')
    if metadata_path:
        output_dir = Path(metadata_path).parent / 'images'
    else:
        output_dir = get_writable_images_dir()
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f'Game root: {game_root}')
    print(f'Output dir: {output_dir}\n')

    print('--- Trucks & maps ---')
    extract_vehicle_images(game_root, output_dir)
    print()

    print('--- FOB resource icons ---')
    extract_resource_images(game_root, output_dir)
    print()

    print('--- Building icons ---')
    extract_building_images(game_root, output_dir)
    print()

    print('--- Profile (liveries, logos) ---')
    extract_profile_images(game_root, output_dir)
    print()

    print('--- BSVG vector icons ---')
    extract_bsvg_images(game_root, output_dir)
    print()

    print('--- UI icons (hub, garage, etc.) ---')
    extract_ui_images(game_root, output_dir)
    print()

    print(f'Done. Images saved under {output_dir}')


if __name__ == '__main__':
    main()
