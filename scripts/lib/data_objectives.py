"""Extract per-map objective display names from game objectives SSO + strings."""

import json
import re
from datetime import date
from pathlib import Path

from common import block_bounds, load_strings, read_data_text

OBJECTIVES_SSO = 'ssl/game/saves/level_objectives_storage_for_corrupted_save.sso'

_ENTRY_RE = re.compile(r'(\w+)\s*=\s*\{', re.M)
_UI_NAME_RE = re.compile(r'name\s*=\s*"(UI_[^"]+)"')
_UI_DESC_RE = re.compile(r'description\s*=\s*"(UI_[^"]+)"')


def _entry_block(text, match):
    start, end = block_bounds(text, match.start())
    return text[start:end]


def _resolve_ui(block, strings):
    name_m = _UI_NAME_RE.search(block)
    desc_m = _UI_DESC_RE.search(block)
    ui_name = name_m.group(1) if name_m else ''
    ui_desc = desc_m.group(1) if desc_m else ''
    return {
        'title': strings.get(ui_name, '') or ui_name,
        'description': strings.get(ui_desc, '') or ui_desc,
        'ui_name': ui_name,
        'ui_description': ui_desc,
    }


def extract_objectives_for_level(block, strings):
    entries = {}
    for match in _ENTRY_RE.finditer(block):
        key = match.group(1)
        if key in entries or key in {'objectives', 'steps', 'tasks', 'reward', 'states'}:
            continue
        chunk = _entry_block(block, match)
        info = _resolve_ui(chunk, strings)
        ui_name = info.get('ui_name') or ''
        if not ui_name.startswith('UI_OBJECTIVE') and not info.get('title'):
            continue
        if info.get('title') or ui_name:
            entries[key] = info
    return entries


def _get_objectives_json(output_dir):
    return Path(output_dir) / 'objectives.json'


def run(game_root, output_dir):
    sso_text = read_data_text(game_root, OBJECTIVES_SSO)
    strings = load_strings(game_root)

    levels = {}
    for match in re.finditer(r'(rb_map_\w+)\s*=\s*\{', sso_text):
        level_id = match.group(1)
        start, end = block_bounds(sso_text, match.start())
        entries = extract_objectives_for_level(sso_text[start:end], strings)
        levels[level_id] = entries
        print(f'  {level_id}: {len(entries)} named objectives')

    payload = {
        'generated': date.today().isoformat(),
        'levels': levels,
    }
    objectives_json = _get_objectives_json(output_dir)
    objectives_json.parent.mkdir(parents=True, exist_ok=True)
    objectives_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
    )
    print(f'Saved {objectives_json.name}')
