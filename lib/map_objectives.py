"""Read/write per-map objective state from slot-level binary saves.

Binary format for map saves (SSF1 / legacy_zlib):
    Decompressed data is a sequence of SMBH blocks:
        SMBH magic  (4 bytes)
        name_len    (uint32 LE) – length of the null-terminated name field
        data_size   (uint32 LE) – length of the JSON payload that follows the name
        name        (name_len bytes, null-terminated)
        json        (data_size bytes of UTF-8 JSON)

    Two blocks matter for objectives:
        "objective_system"              -> ObjectiveSaveDescCurrentStep / StepTask
        "infrastructure_request_system" -> routes (isFinished + issuedRewardCount only)

    Critical: data_size MUST be updated whenever the JSON length changes, or the
    game will read a mismatched number of bytes and crash / silently discard the data.

Catalog fallback:
    Some maps have a save file but an EMPTY objective_system block — this happens
    when the file was created by unlocking the map but the player has never entered
    it in-game.  For these maps we fall back to reading objective definitions from
    the game_data/objectives.json catalog so the editor can still display and edit
    objectives.  On save, catalog-sourced entries are INJECTED into the block.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from lib.objective_names import (
    resolve_objective_category,
    resolve_objective_names,
    _lookup_level,           
)
from lib.save_codec import SaveCodec


_OBJECTIVE_TYPES: Dict[str, str] = {
    'ObjectiveSaveDescStepTask':    'Task Step',
    'ObjectiveSaveDescCurrentStep': 'Objective Step',
    'RequestEstablishSaveDesc':     'Infrastructure Request',
    'PhantomSavablePropDesc':       'Map Prop',
}

_SMBH_MAGIC = b'SMBH'
_SMBH_HDR = 12          

_SORT_ORDER: Dict[str, int] = {
    'Main Goal':              0,
    'Main Task':              1,
    'Task Step':              2,
    'Objective Step':         3,
    'Side Objective':         4,
    'Infrastructure Request': 5,
    'Map Prop':               6,
    'Other':                  7,
}


@dataclass
class MapObjective:
    key: str
    type_name: str
    category: str
    finished: bool
    display_title: str = ''
    display_subtitle: str = ''
    from_catalog: bool = False   

    @property
    def label(self) -> str:
        return self.display_title or _display_name(self.key)

    @property
    def type_label(self) -> str:
        return _OBJECTIVE_TYPES.get(self.type_name, self.type_name)


def _display_name(key: str) -> str:
    text = key
    for prefix in (
        'Route_', 'Goal_', 'Task_', 'Side_', 'Obj_',
        'MAIN_', 'GOAL_', 'Objective_', 'Additional_Objective_',
    ):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):]
            break
    return text.replace('_', ' ').strip().title() or key



def _parse_smbh_blocks(data: bytes) -> List[Dict]:
    """Return a list of block descriptors parsed from decompressed map data."""
    blocks: List[Dict] = []
    pos = 0
    while pos < len(data):
        idx = data.find(_SMBH_MAGIC, pos)
        if idx == -1:
            break
        if idx + _SMBH_HDR > len(data):
            break
        name_len  = int.from_bytes(data[idx + 4:idx + 8],  'little')
        data_size = int.from_bytes(data[idx + 8:idx + 12], 'little')
        name_start = idx + _SMBH_HDR
        name_end   = name_start + name_len
        json_start = name_end
        json_end   = json_start + data_size
        if name_end > len(data) or json_end > len(data):
            pos = idx + 4
            continue
        raw_name = data[name_start:name_end].rstrip(b'\x00').decode('utf-8', 'replace')
        blocks.append({
            'offset':     idx,
            'name':       raw_name,
            'name_len':   name_len,
            'data_size':  data_size,
            'json_start': json_start,
            'json_end':   json_end,
        })
        pos = max(json_end, idx + 4)
    return blocks


def _find_block(blocks: List[Dict], substr: str) -> Optional[Dict]:
    for b in blocks:
        if substr in b['name']:
            return b
    return None


def _load_block_json(data: bytes, block: Dict, strict: bool = False) -> Optional[Dict]:
    """Parse a block's JSON payload.

    With ``strict=False`` (read-only display) invalid UTF-8 bytes are replaced with U+FFFD.
    Callers that write the block back MUST pass ``strict=True``: invalid UTF-8 then raises
    ValueError instead of returning lossy data that would permanently corrupt the save.
    """
    raw = data[block['json_start']:block['json_end']].rstrip(b'\x00')
    if not raw:
        return None
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        if strict:
            raise ValueError(
                f"block '{block.get('name', '?')}' contains bytes that are not valid UTF-8 "
                f"(offset {e.start}); not written to avoid corrupting the save"
            ) from e
        text = raw.decode('utf-8', 'replace')
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _write_block_json(data: bytearray, block: Dict, new_parsed: Dict) -> bytearray:
    """Serialise new_parsed, patch data_size in the SMBH header, replace the JSON slice.

    WARNING: When the JSON payload changes size the bytearray grows/shrinks, shifting
    ALL subsequent SMBH block offsets.  Callers MUST re-parse blocks (via
    _parse_smbh_blocks) after calling this before looking up any other block.
    This function updates *this* block's descriptor in-place so the caller can
    safely read it again, but other blocks' offsets become stale.
    """
    old_slice = bytes(data[block['json_start']:block['json_end']])
    # Keep the original trailing NUL terminator/padding (the reader strips it before parsing).
    nul_pad = len(old_slice) - len(old_slice.rstrip(b'\x00'))
    new_raw = json.dumps(new_parsed, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    new_raw += b'\x00' * nul_pad
    new_size = len(new_raw)
    size_off = block['offset'] + 8
    data[size_off:size_off + 4] = new_size.to_bytes(4, 'little')
    data[block['json_start']:block['json_end']] = new_raw
    block['data_size'] = new_size
    block['json_end'] = block['json_start'] + new_size
    return data



def read_catalog_objectives(level_id: str) -> List['MapObjective']:
    """Read main objectives from game_data catalog (no save file needed).

    Keys that look like level IDs or are clearly bogus (start with 'rb_map_')
    are skipped — they appear occasionally due to catalog generation quirks.
    """
    entries = _lookup_level(level_id)
    if not entries:
        return []
    items: List[MapObjective] = []
    for key in entries:
        if key.startswith('rb_map_'):
            continue
        type_name = 'ObjectiveSaveDescCurrentStep'
        title, subtitle = resolve_objective_names(level_id, key)
        category = resolve_objective_category(level_id, key, type_name)
        items.append(MapObjective(
            key=key,
            type_name=type_name,
            category=category,
            finished=False,
            display_title=title,
            display_subtitle=subtitle,
            from_catalog=True,
        ))
    items.sort(key=lambda o: (_SORT_ORDER.get(o.category, 99), o.key))
    return items



def snapshot_objectives(objectives: List[MapObjective]) -> List[Tuple[str, str, bool]]:
    return [(o.key, o.type_name, o.finished) for o in (objectives or [])]


def objectives_changed(
    objectives: List[MapObjective],
    original: Optional[List[Tuple[str, str, bool]]],
) -> bool:
    return sorted(snapshot_objectives(objectives)) != sorted(original or [])


def _objectives_by_key(objectives: List[MapObjective]) -> Dict[str, List[MapObjective]]:
    groups: Dict[str, List[MapObjective]] = {}
    for item in objectives or []:
        groups.setdefault(item.key, []).append(item)
    return groups


def _group_is_done(items: List[MapObjective]) -> bool:
    return bool(items) and all(o.finished for o in items)


def entry_matches_display_filter(item: MapObjective, filt: str) -> bool:
    if filt == 'All':
        return True
    if filt == 'Goals':
        return item.type_name == 'ObjectiveSaveDescCurrentStep' and item.category == 'Main Goal'
    if filt == 'Tasks':
        return item.type_name == 'ObjectiveSaveDescCurrentStep' and item.category == 'Main Task'
    if filt == 'Side':
        return item.type_name == 'ObjectiveSaveDescCurrentStep' and item.category == 'Side Objective'
    if filt == 'Routes':
        return item.type_name == 'RequestEstablishSaveDesc'
    if filt == 'Steps':
        return item.type_name == 'ObjectiveSaveDescStepTask'
    return False


def count_display_objectives(objectives: List[MapObjective], filt: str = 'All') -> Tuple[int, int]:
    """Return (done, total) matching game UI counts."""
    if filt == 'All':
        items = [o for o in (objectives or []) if o.type_name == 'ObjectiveSaveDescCurrentStep']
        groups = _objectives_by_key(items)
        total = len(groups)
        done  = sum(1 for grp in groups.values() if _group_is_done(grp))
        return done, total

    seen: set = set()
    total = done = 0
    groups = _objectives_by_key(objectives)
    for item in objectives or []:
        if not entry_matches_display_filter(item, filt):
            continue
        if item.key in seen:
            continue
        seen.add(item.key)
        total += 1
        if _group_is_done(groups[item.key]):
            done += 1
    return done, total


def has_catalog_objectives(objectives: List[MapObjective]) -> bool:
    """Return True if any objective was synthesised from the catalog (not from save)."""
    return any(o.from_catalog for o in (objectives or []))


def sync_objective_key_state(objectives: List[MapObjective], key: str, finished: bool) -> None:
    for item in objectives:
        if item.key == key:
            item.finished = finished


def map_save_path(slot_dir: str, level_id: str) -> str:
    return os.path.join(slot_dir, level_id)


def map_save_exists(slot_dir: Optional[str], level_id: str) -> bool:
    return bool(slot_dir and os.path.isfile(map_save_path(slot_dir, level_id)))



def read_map_objectives(slot_dir: str, level_id: str) -> List[MapObjective]:
    """Read all objectives from the per-map binary save, including routes.

    If the save file exists but has an empty objective_system block (map was
    unlocked but never entered in-game), falls back to reading objective
    definitions from the game_data catalog and marks them as from_catalog=True.

    If the save file does not exist at all, also falls back to the catalog.
    """
    path = map_save_path(slot_dir, level_id)
    if not os.path.isfile(path):
        return read_catalog_objectives(level_id)

    codec = SaveCodec()
    _, data = codec.decode_file(path)
    blocks = _parse_smbh_blocks(data)

    items: List[MapObjective] = []
    seen: set = set()

    obj_block = _find_block(blocks, 'objective_system')
    if obj_block:
        parsed = _load_block_json(data, obj_block)
        if isinstance(parsed, dict):
            state = (parsed.get('SslValue') or {}).get('state') or {}
            if not isinstance(state, dict):
                state = {}
            for key, entry in state.items():
                if not isinstance(entry, dict):
                    continue
                type_name = entry.get('$type', '')
                if type_name not in ('ObjectiveSaveDescCurrentStep', 'ObjectiveSaveDescStepTask'):
                    continue
                token = (key, type_name)
                if token in seen:
                    continue
                seen.add(token)
                title, subtitle = resolve_objective_names(level_id, key)
                items.append(MapObjective(
                    key=key,
                    type_name=type_name,
                    category=resolve_objective_category(level_id, key, type_name),
                    finished=bool(entry.get('isFinished', False)),
                    display_title=title,
                    display_subtitle=subtitle,
                    from_catalog=False,
                ))

    catalog_used = False
    catalog_items = read_catalog_objectives(level_id)
    if catalog_items:
        for o in catalog_items:
            token = (o.key, o.type_name)
            if token not in seen:
                seen.add(token)
                items.append(o)
                catalog_used = True

    infra_block = _find_block(blocks, 'infrastructure_request_system')
    if infra_block:
        parsed = _load_block_json(data, infra_block)
        if isinstance(parsed, dict):
            states = (parsed.get('SslValue') or {}).get('states') or {}
            if not isinstance(states, dict):
                states = {}
            for key, entry in states.items():
                if not isinstance(entry, dict):
                    continue
                type_name = 'RequestEstablishSaveDesc'
                token = (key, type_name)
                if token in seen:
                    continue
                seen.add(token)
                title, subtitle = resolve_objective_names(level_id, key)
                items.append(MapObjective(
                    key=key,
                    type_name=type_name,
                    category=resolve_objective_category(level_id, key, type_name),
                    finished=bool(entry.get('isFinished', False)),
                    display_title=title,
                    display_subtitle=subtitle,
                    from_catalog=False,
                ))

    items.sort(key=lambda o: (_SORT_ORDER.get(o.category, 99), o.key, o.type_name))
    return items



def _apply_finished_state(entry: Dict, type_name: str, finished: bool) -> None:
    """Mutate a raw JSON entry to reflect the desired finished state."""
    entry['isFinished'] = finished

    if type_name == 'ObjectiveSaveDescCurrentStep':
        if finished:
            entry['wasAlreadyActivated']            = True
            entry['wasCurrentStepAlreadyActivated'] = True
            if entry.get('currentStep', -1) < 1:
                entry['currentStep'] = 1
        else:
            entry['wasAlreadyActivated']            = False
            entry['wasCurrentStepAlreadyActivated'] = False
            entry['currentStep'] = -1
            entry['totalTime']   = 0.0

    elif type_name == 'ObjectiveSaveDescStepTask':
        if not finished:
            entry['totalTime'] = 0.0


def write_map_objectives(slot_dir: str, level_id: str, objectives: List[MapObjective]) -> bool:
    """Write objective finished states back to the per-map binary save.

    Returns False when the per-map file does not exist. See apply_map_objectives().
    """
    path = map_save_path(slot_dir, level_id)
    if not os.path.isfile(path):
        return False

    codec = SaveCodec()
    header, data_bytes = codec.decode_file(path)
    data, changed = apply_map_objectives(bytearray(data_bytes), objectives)
    if changed:
        codec.encode_file(header, bytes(data), path)
    return True


def apply_map_objectives(data: bytearray, objectives: List[MapObjective]):
    """Apply objective finished states to decoded per-map data. Returns (data, changed).

    Both blocks are updated.  The SMBH data_size header is patched whenever
    JSON length changes.  Catalog-sourced objectives that are not yet present in
    the save state are INJECTED as new entries. Raises ValueError when a block that
    must be rewritten is not valid UTF-8 (nothing would be safe to write).
    """
    changed = False

    blocks = _parse_smbh_blocks(bytes(data))
    obj_block = _find_block(blocks, 'objective_system')
    if obj_block:
        parsed = _load_block_json(bytes(data), obj_block, strict=True)
        if parsed is not None:
            ssl_value = parsed.get('SslValue')
            if ssl_value is None:
                parsed['SslValue'] = {}
                ssl_value = parsed['SslValue']
            state: Dict = ssl_value.get('state')
            if state is None:
                ssl_value['state'] = {}
                state = ssl_value['state']

            track_set = bool(ssl_value.get('trackedObjective'))
            block_dirty = False

            for item in objectives:
                if item.type_name not in ('ObjectiveSaveDescCurrentStep', 'ObjectiveSaveDescStepTask'):
                    continue
                entry = state.get(item.key)
                if entry is None:
                    is_optional = item.category == 'Side Objective'
                    entry = {
                        '$type': item.type_name,
                        'currentStep': -1,
                        'wasAlreadyActivated': False,
                        'wasCurrentStepAlreadyActivated': False,
                        'totalTime': 0.0,
                        'isFinished': False,
                        'isMain': False,
                        'isOptional': is_optional,
                    }
                    state[item.key] = entry
                    block_dirty = True

                old_finished = bool(entry.get('isFinished', False))
                if old_finished != item.finished:
                    _apply_finished_state(entry, item.type_name, item.finished)
                    block_dirty = True

                if (
                    not track_set
                    and item.type_name == 'ObjectiveSaveDescCurrentStep'
                    and item.category in ('Main Goal', 'Main Task')
                ):
                    ssl_value['trackedObjective'] = item.key
                    track_set = True
                    block_dirty = True

            # Only force-finish leftover save entries (not represented in the editor list)
            # when the user completed every objective passed in for this block.
            obj_items = [
                item for item in objectives
                if item.type_name in ('ObjectiveSaveDescCurrentStep', 'ObjectiveSaveDescStepTask')
            ]
            if obj_items and all(item.finished for item in obj_items):
                for key, entry in state.items():
                    if not isinstance(entry, dict):
                        continue
                    type_name = entry.get('$type', '')
                    if type_name not in ('ObjectiveSaveDescCurrentStep', 'ObjectiveSaveDescStepTask'):
                        continue
                    if not bool(entry.get('isFinished', False)):
                        _apply_finished_state(entry, type_name, True)
                        block_dirty = True

            if block_dirty:
                data = _write_block_json(data, obj_block, parsed)
                changed = True

    blocks = _parse_smbh_blocks(bytes(data))

    infra_block = _find_block(blocks, 'infrastructure_request_system')
    if infra_block:
        parsed = _load_block_json(bytes(data), infra_block, strict=True)
        if parsed is not None:
            ssl_value = parsed.get('SslValue')
            if ssl_value is None:
                parsed['SslValue'] = {}
                ssl_value = parsed['SslValue']
            states: Dict = ssl_value.get('states')
            if states is None:
                ssl_value['states'] = {}
                states = ssl_value['states']

            block_dirty = False
            for item in objectives:
                if item.type_name != 'RequestEstablishSaveDesc':
                    continue
                entry = states.get(item.key)
                if entry is None:
                    entry = {'isFinished': False, 'issuedRewardCount': 0}
                    states[item.key] = entry
                    block_dirty = True

                old_finished = bool(entry.get('isFinished', False))
                if old_finished != item.finished:
                    entry['isFinished'] = item.finished
                    entry['issuedRewardCount'] = (
                        max(entry.get('issuedRewardCount', 0), 1) if item.finished else 0
                    )
                    block_dirty = True

            route_items = [item for item in objectives if item.type_name == 'RequestEstablishSaveDesc']
            if route_items and all(item.finished for item in route_items):
                for key, entry in states.items():
                    if not isinstance(entry, dict):
                        continue
                    if not bool(entry.get('isFinished', False)):
                        entry['isFinished'] = True
                        entry['issuedRewardCount'] = (
                            max(entry.get('issuedRewardCount', 0), 1)
                        )
                        block_dirty = True

            if block_dirty:
                data = _write_block_json(data, infra_block, parsed)
                changed = True

    return data, changed
