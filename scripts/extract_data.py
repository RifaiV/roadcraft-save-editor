import sys
import os
from pathlib import Path

_LIB = Path(__file__).resolve().parent / 'lib'
sys.path.insert(0, str(_LIB))

from common import game_root_help, resolve_game_root, get_writable_data_dir
from data_maps import run as extract_maps
from data_materials import run as extract_materials
from data_resources import run as extract_resources
from data_trucks import run as extract_trucks
from data_buildings import run as extract_buildings
from data_objectives import run as extract_objectives


def main():
    # Check for game root from environment (when run from EXE)
    game_root = None
    env_game_root = os.environ.get('ROADCRAFT_ROOT') or os.environ.get('ROADCRAFT_GAME_ROOT')
    if env_game_root:
        game_root = Path(env_game_root)
    else:
        game_root = resolve_game_root(pick_folder=True)
    
    if not game_root:
        print(game_root_help())
        sys.exit(1)

    # Check for metadata path from environment (when run from EXE)
    metadata_path = os.environ.get('ROADCRAFT_METADATA_PATH')
    if metadata_path:
        output_dir = Path(metadata_path).parent
    else:
        output_dir = get_writable_data_dir()
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f'Game root: {game_root}')
    print(f'Output dir: {output_dir}\n')

    print('--- Trucks ---')
    extract_trucks(game_root, output_dir)
    print()

    print('--- Maps ---')
    extract_maps(game_root, output_dir)
    print()

    print('--- FOB resources ---')
    extract_resources(game_root, output_dir)
    print()

    print('--- Buildings ---')
    extract_buildings(game_root, output_dir)
    print()

    print('--- Objectives ---')
    extract_objectives(game_root, output_dir)
    print()

    print('--- Profile (materials / logos) ---')
    extract_materials(game_root, output_dir)
    print()

    print(f'Done. JSON saved under {output_dir}')


if __name__ == '__main__':
    main()
