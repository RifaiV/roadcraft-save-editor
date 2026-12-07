"""Extract per-map building templates from game objectives + scene data."""

import json
import re
import zipfile
from datetime import date
from pathlib import Path

from common import block_bounds, GameDataPaks, read_data_text

OBJECTIVES_SSO = 'ssl/game/saves/level_objectives_storage_for_corrupted_save.sso'
BUILDING_LIBRARY_SSO = 'ssl/autogen_designer_wizard/buildings/auto_building_library.sso'
BUILDING_ICON_SWITCHER_SSO = 'ssl/ui/common/switcher/ui_common_switcher_building_icons_view.sso'
BUILDING_ICON_SWITCHER_248_SSO = 'ssl/ui/common/switcher/ui_common_switcher_building_icons_248x248view.sso'
FALLBACK_BUILDING_TEXTURE = 'ui_building_ghost_108x108'


def path_to_save_name(path):
    path = path.strip('/')
    if path.startswith('roadbuilder_scene_settings_prefab/'):
        path = 'scene_setttings/' + path
    return '|x|' + path.replace('/', '__')


def strip_prefab_suffix(segment):
    return re.sub(r'_(plan_)?prefab(?:_\d+)?$', '', segment, flags=re.I)


def prefab_path_filter(path):
    leaf = path.rsplit('/', 1)[-1].lower()
    if not re.search(r'_(plan_)?prefab(?:_\d+)?$', leaf):
        return False
    low = path.lower()
    if 'domain_' in low or 'trigger_zone' in leaf:
        return False
    if re.search(r'map_\d+_building', low):
        return True
    if 'building' in low:
        return True
    return False


def infer_lib_name(path, map_num, lib_lookup=None):
    lib_lookup = lib_lookup or {}
    leaf = path.rsplit('/', 1)[-1]
    base = strip_prefab_suffix(leaf)
    if leaf in lib_lookup:
        return lib_lookup[leaf]
    if re.match(rf'map_{map_num}_building', base, re.I):
        return base
    if base.startswith('building_'):
        return base
    match = re.search(rf'(map_{map_num}_building[a-z0-9_]*)', path, re.I)
    if match:
        return match.group(1)
    return base


def _level_block(text, level_id):
    match = re.search(rf'^\s{{3}}{re.escape(level_id)}\s*=\s*\{{', text, re.M)
    if not match:
        return ''
    start, end = block_bounds(text, match.start())
    return text[start:end]


def _extract_objective_paths(objectives_text, level_id):
    block = _level_block(objectives_text, level_id)
    if not block:
        return set()
    paths = set()
    for key in ('actor', 'zone', 'building', 'target'):
        for match in re.finditer(rf'{key}\s*=\s*"([^"]+)"', block):
            value = match.group(1)
            if prefab_path_filter(value):
                paths.add(value)
    return paths


def _build_lib_lookup(class_list_text, map_num):
    lookup = {}
    for prefab in set(re.findall(rf'(map_{map_num}_building[a-z0-9_]+_prefab(?:_\d+)?)', class_list_text, re.I)):
        lib = strip_prefab_suffix(prefab)
        if re.match(rf'map_{map_num}_building', lib, re.I):
            lookup[prefab] = lib
    return lookup


def _extract_class_list_paths(class_list_text, level_id):
    paths = set()
    data = class_list_text.encode('utf-8', errors='ignore')

    for match in re.finditer(
        rf'{re.escape(level_id)}__building_wooden_road_prefab(?:_\d+)?__x__actor[a-z0-9]*'.encode(),
        data,
    ):
        slug = match.group(0).decode('ascii', errors='ignore')
        slug = slug.split(f'{level_id}__', 1)[1].split('__x__actor', 1)[0]
        paths.add(f'scene_art/{slug}')

    for match in re.finditer(
        rf'{re.escape(level_id)}__building_quarry_prefab(?:_\d+)?__x__actor[a-z0-9]*'.encode(),
        data,
    ):
        slug = match.group(0).decode('ascii', errors='ignore')
        slug = slug.split(f'{level_id}__', 1)[1].split('__x__actor', 1)[0]
        paths.add(f'scene_design/{slug}')

    for match in re.finditer(
        rf'{re.escape(level_id)}__(scene_setttings__[^__]+(?:__[^__]+)*?)__x__actor[a-z0-9]*'.encode(),
        data,
    ):
        segment = match.group(1).decode('ascii', errors='ignore').replace('__', '/')
        if prefab_path_filter(segment):
            paths.add(segment)

    return paths


def extract_buildings_for_level(game_root, level_id, objectives_text=None):
    map_match = re.search(r'rb_map_(\d+)_', level_id)
    if not map_match:
        return []
    map_num = map_match.group(1)

    if objectives_text is None:
        objectives_text = read_data_text(game_root, OBJECTIVES_SSO)

    paths = set(_extract_objective_paths(objectives_text, level_id))

    scene_pak = game_root / 'paks' / 'client' / 'default' / 'scenes' / f'{level_id}.pak'
    class_list_text = ''
    if scene_pak.exists():
        with zipfile.ZipFile(scene_pak) as handle:
            class_list_text = handle.read(
                f'scenes/{level_id}.scn/{level_id}.class_list'
            ).decode('utf-8', errors='ignore')
        paths.update(_extract_class_list_paths(class_list_text, level_id))

    lib_lookup = _build_lib_lookup(class_list_text, map_num) if class_list_text else {}

    buildings = []
    seen_names = set()
    for path in sorted(paths):
        name = path_to_save_name(path)
        if name in seen_names:
            continue
        seen_names.add(name)
        lib_name = infer_lib_name(path, map_num, lib_lookup)
        buildings.append({
            'name': name,
            'libName': lib_name,
            'isDone': False,
            'isDiscovered': True,
            'isPlayerBase': 'fob' in lib_name.lower(),
            'position': {'x': 0, 'y': 0, 'z': 0},
            'itemsToBuild': [],
        })
    return buildings


def _parse_enum_icon_map(sso_text):
    mapping = {}
    for match in re.finditer(
        r'(\w+)\s*=\s*\{\s*iconName\s*=\s*"[^"]+/([^/]+)\.texture\.asset"',
        sso_text,
    ):
        mapping[match.group(1).upper()] = match.group(2)
    return mapping


def _parse_lib_icon_map(library_text):
    lib_icons = {}
    for match in re.finditer(r'^\s+([a-z0-9_]+)\s*=\s*\{', library_text, re.M):
        key = match.group(1)
        if not key.startswith(('building_', 'map_', 'fbt_', 'construction_')):
            continue
        chunk = library_text[match.start():match.start() + 5000]
        icon_match = re.search(r'uiIconSmall\s*=\s*"([^"]+)"', chunk)
        if icon_match:
            lib_icons[key] = icon_match.group(1).upper()
    return lib_icons


def _get_buildings_json(output_dir):
    return Path(output_dir) / 'buildings.json'


def _get_building_icons_json(output_dir):
    return Path(output_dir) / 'building_icons.json'


def _get_maps_json(output_dir):
    return Path(output_dir) / 'maps.json'


def load_building_icon_maps(game_root=None, output_dir=None):
    if game_root is None:
        icons_json = _get_building_icons_json(output_dir) if output_dir else Path('building_icons.json')
        if not icons_json.exists():
            return {}, {}, FALLBACK_BUILDING_TEXTURE
        data = json.loads(icons_json.read_text(encoding='utf-8'))
        return (
            data.get('lib_icons') or {},
            data.get('enum_icons') or {},
            data.get('fallback') or FALLBACK_BUILDING_TEXTURE,
        )

    with GameDataPaks(game_root) as paks:
        library_text = paks.read(BUILDING_LIBRARY_SSO).decode('utf-8', errors='ignore')
        switcher_text = paks.read(BUILDING_ICON_SWITCHER_SSO).decode('utf-8', errors='ignore')
        switcher_248_text = paks.read(BUILDING_ICON_SWITCHER_248_SSO).decode('utf-8', errors='ignore')

    lib_to_enum = _parse_lib_icon_map(library_text)
    enum_icons = _parse_enum_icon_map(switcher_text)
    enum_icons.update(_parse_enum_icon_map(switcher_248_text))

    lib_icons = {}
    for lib_name, enum_name in lib_to_enum.items():
        texture = enum_icons.get(enum_name)
        if texture:
            lib_icons[lib_name] = texture
    return lib_icons, enum_icons, FALLBACK_BUILDING_TEXTURE


def texture_for_lib(lib_name, lib_icons=None, fallback=None):
    lib_icons = lib_icons or {}
    fallback = fallback or FALLBACK_BUILDING_TEXTURE
    if lib_name in lib_icons:
        return lib_icons[lib_name]
    low = lib_name.lower()
    heuristics = (
        ('fob', 'building_fob'),
        ('recycling', 'building_factory_recycling'),
        ('concrete', 'building_factory_concrete'),
        ('warehouse', 'building_broken_warehouse_01'),
        ('power', 'building_electric_pole'),
        ('substation', 'building_electric_pole'),
        ('pole', 'building_electric_pole'),
        ('quarry', 'building_quarry'),
        ('wooden_road', 'building_wooden_road'),
        ('drill', 'building_drilling_rig_01'),
        ('garage', 'building_fob_2'),
        ('store', 'building_broken_warehouse_01'),
        ('dam', 'map_05_building_dam_old'),
        ('abandoned', 'building_ghost'),
        ('administration', 'building_administration'),
        ('air_terminal', 'building_air_terminal'),
        ('archeological', 'building_archeological_site'),
        ('bunker', 'building_bunker'),
        ('camping', 'building_camping'),
        ('castle', 'building_castle'),
        ('centre_spacestudies', 'building_space_studies'),
        ('concrete_plant', 'building_factory_concrete'),
        ('concrete_pumper', 'building_concrete_pumper'),
        ('construction_depot', 'building_construction_depot'),
        ('demolition', 'building_demolition'),
        ('drainage', 'building_drainage'),
        ('drilling_rig', 'building_drilling_rig_01'),
        ('farm', 'building_farm'),
        ('fisherman', 'building_fisherman_island'),
        ('gas_station', 'building_gas_station'),
        ('gasgolder', 'building_gasgolder'),
        ('geyser', 'building_geyser_research'),
        ('ghost', 'building_ghost'),
        ('lighthouse', 'building_lighthouse'),
        ('machine_yard', 'building_machine_yard'),
        ('medical', 'building_medical'),
        ('metal', 'building_metal'),
        ('military', 'building_military'),
        ('mining', 'building_mining'),
        ('office', 'building_office'),
        ('oil', 'building_oil'),
        ('power_plant', 'building_power_plant'),
        ('pumping', 'building_pumping_station'),
        ('radio', 'building_radio'),
        ('radar', 'building_radar'),
        ('refinery', 'building_refinery'),
        ('research', 'building_research'),
        ('rocket', 'building_rocket'),
        ('satellite', 'building_satellite'),
        ('science', 'building_science'),
        ('seismic', 'building_seismic'),
        ('silo', 'building_silo'),
        ('solar', 'building_solar'),
        ('space', 'building_space'),
        ('storage', 'building_storage'),
        ('substation', 'building_substation'),
        ('tower', 'building_tower'),
        ('water', 'building_water'),
        ('wind', 'building_wind'),
        ('workshop', 'building_workshop'),
    )
    for needle, key in heuristics:
        if needle in low and key in lib_icons:
            return lib_icons[key]
    return fallback


def run(game_root, output_dir):
    maps_json = _get_maps_json(output_dir)
    maps = json.loads(maps_json.read_text(encoding='utf-8')).get('maps') or []
    objectives_text = read_data_text(game_root, OBJECTIVES_SSO)
    lib_icons, enum_icons, fallback = load_building_icon_maps(game_root, output_dir)

    out = {'generated': date.today().isoformat(), 'levels': {}}
    for item in maps:
        level_id = item['id']
        buildings = extract_buildings_for_level(game_root, level_id, objectives_text)
        for building in buildings:
            building['texture'] = texture_for_lib(building['libName'], lib_icons, fallback)
        out['levels'][level_id] = buildings
        print(f'  {item.get("display_name", level_id)}: {len(buildings)} buildings')

    buildings_json = _get_buildings_json(output_dir)
    icons_json = _get_building_icons_json(output_dir)
    buildings_json.write_text(json.dumps(out, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    icons_payload = {
        'generated': date.today().isoformat(),
        'fallback': fallback,
        'lib_icons': lib_icons,
        'enum_icons': enum_icons,
    }
    icons_json.write_text(json.dumps(icons_payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Saved {buildings_json.name}')
    print(f'Saved {icons_json.name} ({len(lib_icons)} lib icons)')
