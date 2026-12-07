"""Read/write career statistics and per-map fog/buildings from SslValue."""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

from constants import BUILDING_LIB_ICONS, BUILDING_ICON_FALLBACK
from lib.map_objectives import _parse_smbh_blocks, _load_block_json, _write_block_json
from lib.save_codec import SaveCodec

_BUILDING_TEMPLATES = None


def _building_templates():
    global _BUILDING_TEMPLATES
    if _BUILDING_TEMPLATES is None:
        from utils import resource_path
        path = Path(resource_path(os.path.join('game_data', 'buildings.json')))
        if not path.exists():
            path = Path(__file__).resolve().parent.parent / 'game_data' / 'buildings.json'
        if path.exists():
            data = json.loads(path.read_text(encoding='utf-8'))
            _BUILDING_TEMPLATES = data.get('levels') or {}
        else:
            _BUILDING_TEMPLATES = {}
    return _BUILDING_TEMPLATES


def _texture_for_building(building):
    texture = building.get('texture')
    if texture:
        return texture
    lib = building.get('libName') or ''
    return BUILDING_LIB_ICONS.get(lib) or BUILDING_ICON_FALLBACK


def _clone_building(item):
    out = dict(item)
    if not out.get('texture'):
        out['texture'] = _texture_for_building(out)
    return out

ROOT_INT_STATS = (
    ('gameTime', 'Time'),
    ('completedSideObjectivesCount', 'Side Objectives'),
    ('roadPlanBuiltRoads', 'Built Roads'),
)

ROOT_FLOAT_STATS = (
    ('totalDistance', 'Dist'),
    ('asphaltPaved', 'Asphalt Paved'),
    ('sandMound', 'Sand'),
)

PROFILE_INT_STATS = (
    ('vehiclesReachedRouteEnd', 'Routes Completed'),
    ('vehiclesRecovered', 'Vehicles Recovered'),
    ('resourcesRecycled', 'Resource Recycled'),
    ('resourcesPurchased', 'Buy'),
    ('bridgesBuilt', 'Bridges Built'),
    ('totalMoneyEarned', 'Total Earned'),
    ('totalSunkenTruck', 'Sunken Trucks'),
)


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def ssl_list(value):
    return list(value) if value else []


def ssl_dict(value):
    return dict(value) if isinstance(value, dict) else {}


def merge_ssl_dict(original, updates):
    if not updates:
        return original
    merged = ssl_dict(original)
    merged.update(updates)
    return merged if merged else (None if original is None else {})


def merge_ssl_level_ids(original, known_ids, edited_ids):
    non_known = set(ssl_list(original)) - known_ids
    final = sorted(non_known | set(edited_ids))
    if not final:
        return None if original is None else []
    return final


def preserve_ssl_list(original, value):
    if value:
        return value
    return None if original is None else []


def preserve_ssl_dict(original, value):
    if value:
        return value
    return None if original is None else {}


def game_time_unit(seconds):
    """Unit used by the game profile UI for gameTime."""
    t = _as_int(seconds)
    if t // 60 == 0:
        return 'sec'
    if t // 3600 == 0:
        return 'min'
    return 'hr'


def game_time_to_display(seconds):
    """Convert stored gameTime seconds to the integer shown in-game."""
    t = _as_int(seconds)
    unit = game_time_unit(t)
    if unit == 'sec':
        return t
    if unit == 'min':
        return t // 60
    return t // 3600


def game_time_from_display(value, unit):
    """Convert displayed gameTime back to stored seconds."""
    v = _as_int(value)
    if unit == 'sec':
        return v
    if unit == 'min':
        return v * 60
    return v * 3600


def game_time_field_label(seconds):
    labels = {'sec': 'Time (sec)', 'min': 'Time (min)', 'hr': 'Time (hr)'}
    return labels[game_time_unit(seconds)]


def game_time_likely_stale(sv):
    """Heuristic: progress stats often outpace stored gameTime in real saves."""
    if not isinstance(sv, dict):
        return False
    seconds = _as_int(sv.get('gameTime', 0))
    distance = _as_float(sv.get('totalDistance', 0.0))
    routes = _as_int((sv.get('profileStatistics') or {}).get('vehiclesReachedRouteEnd', 0))
    unlocked = len(sv.get('unlockedLevels') or [])
    if seconds >= 7200:
        return False
    if distance >= 25000 and seconds < 3600:
        return True
    if routes >= 40 and seconds < 3600:
        return True
    if unlocked >= 6 and seconds < 3600:
        return True
    return False


def game_time_tooltip(seconds, sv=None):
    stored = _as_int(seconds)
    display = game_time_to_display(stored)
    unit = game_time_unit(stored)
    unit_word = {'sec': 'seconds', 'min': 'minutes', 'hr': 'hours'}[unit]
    lines = [
        f'Stored in CompleteSave as gameTime = {stored} seconds.',
        f'Game profile shows {display} {unit_word}.',
        'RoadCraft only writes gameTime when you exit a map back to the menu — not continuously like distance.',
    ]
    if sv is not None and game_time_likely_stale(sv):
        lines.append('This value looks low compared to your distance/routes — edit here if you want to fix it.')
    return '\n'.join(lines)


def _save_val(sv, key, default=0):
    val = sv.get(key, default)
    if isinstance(val, dict):
        return sum(v for v in val.values() if isinstance(v, (int, float)))
    return val

def read_career_stats(sv):
    if not isinstance(sv, dict):
        sv = {}
    profile = sv.get('profileStatistics') or {}
    if not isinstance(profile, dict):
        profile = {}
    data = {}
    for key, _label in ROOT_INT_STATS:
        data[key] = _as_int(_save_val(sv, key, 0))
    for key, _label in ROOT_FLOAT_STATS:
        data[key] = _as_float(_save_val(sv, key, 0.0))
    for key, _label in PROFILE_INT_STATS:
        data[f'profileStatistics.{key}'] = _as_int(profile.get(key, 0))
    return data


def _set_save_val(sv, key, val, converter=_as_int):
    existing = sv.get(key)
    converted = converter(val)
    if isinstance(existing, dict):
        if existing:
            first = next(iter(existing))
            for k in list(existing.keys()):
                if k == first:
                    existing[k] = converted
                elif isinstance(existing[k], (int, float)):
                    existing[k] = converter(0)
        else:
            existing['total'] = converted
    else:
        if existing is None and converted == 0:
            return
        sv[key] = converted

def write_career_stats(sv, data):
    """Write career stats back to SslValue.

    *data* should only contain the stats the user changed (see
    CustomizationPanel.get_career_stats); keys absent from *data* are left
    untouched and profileStatistics is only created when one of its fields
    is written.
    """
    if not isinstance(sv, dict) or not data:
        return
    profile = sv.get('profileStatistics')
    if not isinstance(profile, dict) and any(
        f'profileStatistics.{key}' in data for key, _label in PROFILE_INT_STATS
    ):
        profile = {}
        sv['profileStatistics'] = profile
    for key, _label in ROOT_INT_STATS:
        if key in data:
            _set_save_val(sv, key, data[key], converter=_as_int)
    for key, _label in ROOT_FLOAT_STATS:
        if key in data:
            _set_save_val(sv, key, data[key], converter=_as_float)
    for key, _label in PROFILE_INT_STATS:
        field = f'profileStatistics.{key}'
        if field in data:
            profile[key] = _as_int(data[field])


def read_level_fog(sv, level_id, default=0.0):
    fog = sv.get('fogOfWarProgress') or {}
    if not isinstance(fog, dict):
        return default
    return _as_float(fog.get(level_id, default))


def apply_fog_percent_to_tiles(tile_data, percent):
    """Apply fog reveal percentage to per-map fog tile bytes (0 = cleared, 255 = fogged).

    Uses evenly-spaced distribution so cleared tiles are spread across the
    entire grid rather than clumped at the start (which produces garbage in-game
    because the byte layout is a 2D tile grid, not a linear list).
    """
    if not tile_data or len(tile_data) <= 16:
        return tile_data
    header = tile_data[:16]
    body = bytearray(tile_data[16:])
    total = len(body)
    if total == 0:
        return tile_data
    pct = max(0.0, min(100.0, float(percent)))
    if pct >= 100.0:
        body[:] = b'\x00' * total
        return header + bytes(body)
    if pct <= 0.0:
        body[:] = b'\xff' * total
        return header + bytes(body)
    clear_count = max(1, int(round(total * pct / 100.0)))
    body[:] = b'\xff' * total
    step = total / clear_count
    for i in range(clear_count):
        idx = min(int(i * step + 0.5), total - 1)
        body[idx] = 0
    return header + bytes(body)


def read_level_buildings(sv, level_id):
    buildings = sv.get('buildings') or {}
    if not isinstance(buildings, dict):
        buildings = {}
    raw = buildings.get(level_id)
    if raw is None or raw == []:
        templates = _building_templates().get(level_id) or []
        return [_clone_building(item) for item in templates if isinstance(item, dict)]
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        if isinstance(item, dict):
            out.append(_clone_building(item))
    return out


def level_has_saved_buildings(sv, level_id):
    buildings = sv.get('buildings') or {}
    if not isinstance(buildings, dict):
        return False
    raw = buildings.get(level_id)
    return isinstance(raw, list) and len(raw) > 0


def apply_building_done_state(building, is_done, original=None):
    """Sync building fields to match game save format for done vs locked states.

    In the CompleteSave `buildings` dict:
      - isDone       controls whether the building shows as ✓ or ⧖ on the minimap
      - isDiscovered matches isDone so the building shows as undiscovered when locked
      - itemsToBuild is kept in sync with the original save data when reverting
    """
    if not isinstance(building, dict):
        return building
    building['isDone'] = bool(is_done)
    building['isDiscovered'] = bool(is_done)
    if is_done:
        building['itemsToBuild'] = []
    else:
        if original is not None:
            building['itemsToBuild'] = list(original.get('itemsToBuild') or [])
        else:
            building['itemsToBuild'] = []
    return building


def snapshot_buildings(buildings):
    return [
        {k: v for k, v in item.items() if k != 'texture'}
        for item in (buildings or [])
        if isinstance(item, dict)
    ]


def sanitize_building_for_save(item):
    if not isinstance(item, dict):
        return None
    return {k: v for k, v in item.items() if k != 'texture'}


def sanitize_buildings_for_save(buildings):
    out = []
    for item in buildings or []:
        cleaned = sanitize_building_for_save(item)
        if cleaned:
            out.append(cleaned)
    return out



def _actors_find_building(actors_sv: dict, uid: str):
    """Return (page_key, page_dict, props_list) for the actor with the given uid, or None."""
    for page_key, page in actors_sv.items():
        if not isinstance(page, dict):
            continue
        if uid in page:
            return page_key, page, page[uid]
    return None


def _actors_update_building_done(props: list, is_done: bool) -> bool:
    """
    Mutate the actor's props list to reflect the new isDone state.
    Returns True if any field was changed.
    """
    changed = False
    for prop in props:
        ptype = prop.get('$type', '')
        if ptype == 'EnableDisableSavablePropDesc':
            new_val = bool(is_done)
            if prop.get('isUnlocked') != new_val:
                prop['isUnlocked'] = new_val
                changed = True
        elif ptype == 'DiscoverableSavablePropDesc':
            new_val = bool(is_done)
            if prop.get('isDiscovered') != new_val:
                prop['isDiscovered'] = new_val
                changed = True
        elif ptype == 'BuildingFuelStorageSavablePropDesc':
            new_fuel = 100.0 if is_done else 0.0
            if prop.get('fuel') != new_fuel:
                prop['fuel'] = new_fuel
                changed = True
    return changed


def write_building_actors(slot_dir: str, level_id: str, buildings: list) -> bool:
    """
    Update the per-map ACTORS block to match the `isDone` states in *buildings*.

    Returns True on success, False if the map file is missing/malformed.
    Invalid UTF-8 in the ACTORS block raises ValueError (see apply_building_actors).
    """
    if not slot_dir or not buildings:
        return False
    map_path = os.path.join(slot_dir, level_id)
    if not os.path.isfile(map_path):
        return False

    try:
        codec = SaveCodec()
        file_hdr, raw_bytes = codec.decode_file(map_path)
        raw_data, changed = apply_building_actors(bytearray(raw_bytes), buildings)
        if raw_data is None:
            return False
        if changed:
            codec.encode_file(file_hdr, bytes(raw_data), map_path)
        return True
    except ValueError:
        # Invalid UTF-8 in the ACTORS block: let the caller report the real reason.
        raise
    except Exception as exc:
        import sys
        print(f'[save_stats] write_building_actors({level_id}) failed: {exc}', file=sys.stderr)
        return False


def apply_building_actors(raw_data: bytearray, buildings: list):
    """Apply building `isDone` states to decoded per-map data.

    For each building whose `name` (UID) is found in the ACTORS block the
    following component props are updated:
        • EnableDisableSavablePropDesc  → isUnlocked
        • DiscoverableSavablePropDesc   → isDiscovered
        • BuildingFuelStorageSavablePropDesc → fuel (0 or 100)

    Returns (data, changed), or (None, False) when there is no usable ACTORS block.
    """
    blocks = _parse_smbh_blocks(bytes(raw_data))
    actors_block = None
    for b in blocks:
        if b['name'] == 'ACTORS':
            actors_block = b
            break
    if actors_block is None:
        return None, False

    actors_json = _load_block_json(bytes(raw_data), actors_block, strict=True)
    if not actors_json or not isinstance(actors_json.get('SslValue'), dict):
        return None, False

    actors_sv = actors_json['SslValue']
    any_changed = False
    for building in (buildings or []):
        uid = building.get('name')
        if not uid:
            continue
        result = _actors_find_building(actors_sv, uid)
        if result is None:
            continue
        _page_key, _page, props = result
        if not isinstance(props, list):
            continue
        if _actors_update_building_done(props, bool(building.get('isDone', False))):
            any_changed = True

    if not any_changed:
        return raw_data, False
    return _write_block_json(raw_data, actors_block, actors_json), True


def patch_map_file(slot_dir: str, level_id: str, objectives=None, buildings=None) -> dict:
    """Apply objectives and/or building states to one per-map file in a single pass.

    The file is decoded once, both changes are applied to the same data, and it is
    encoded once (it used to be decoded and re-encoded separately for each part).
    Returns {'objectives': result, 'buildings': result} for the parts requested, where
    result is True (ok), 'missing' (no per-map file), 'no_actors' (no usable ACTORS
    block) or an Exception instance (that part failed; the other part may still apply).
    An exception while reading or writing the file itself is raised.
    """
    from lib.map_objectives import apply_map_objectives, map_save_path

    results: dict = {}
    path = map_save_path(slot_dir, level_id)
    if not os.path.isfile(path):
        if objectives is not None:
            results['objectives'] = 'missing'
        if buildings is not None:
            results['buildings'] = 'missing'
        return results
    codec = SaveCodec()
    header, raw = codec.decode_file(path)
    data = bytearray(raw)
    changed = False
    if objectives is not None:
        try:
            data, ch = apply_map_objectives(data, objectives)
            changed |= ch
            results['objectives'] = True
        except Exception as exc:  # reported per part by the caller
            results['objectives'] = exc
    if buildings is not None:
        try:
            new_data, ch = apply_building_actors(data, buildings)
            if new_data is None:
                results['buildings'] = 'no_actors'
            else:
                data = new_data
                changed |= ch
                results['buildings'] = True
        except Exception as exc:
            results['buildings'] = exc
    if changed:
        codec.encode_file(header, bytes(data), path)
    return results



