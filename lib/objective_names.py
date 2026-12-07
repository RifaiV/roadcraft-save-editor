"""Resolve save objective keys to human-readable titles."""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from typing import Dict, Optional, Tuple

@lru_cache(maxsize=1)
def _load_catalog() -> Dict[str, Dict[str, dict]]:
    from utils import resource_path
    path = resource_path(os.path.join('game_data', 'objectives.json'))
    if not os.path.isfile(path):
        base = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(os.path.dirname(base), 'game_data', 'objectives.json')
    if not os.path.isfile(path):
        return {}
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    return data.get('levels') or {}


def _internal_step_label(key: str, base_key: str) -> str:
    tail = key[len(base_key):].strip('_')
    if not tail:
        return ''
    low = tail.lower()
    if 'taskwaitanotherobjectivefinished' in low:
        return 'Waiting for other objectives'
    if 'cleararea' in low:
        return 'Clear area'
    if 'bringobjecttolocation' in low:
        return 'Deliver cargo'
    if 'bringquestobject' in low:
        return 'Deliver quest item'
    if 'findobject' in low:
        return 'Find object'
    if 'reachlocation' in low or 'reach_location' in low:
        return 'Reach location'
    return 'Sub-step'


def _fallback_title(key: str) -> str:
    text = key
    for prefix in ('Route_', 'Goal_', 'Task_', 'Side_', 'Obj_'):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    text = re.sub(r'_\d+_', ' ', text)
    text = re.sub(r'_\d+$', '', text)
    return text.replace('_', ' ').strip().title() or key


def _lookup_level(level_id: str) -> Dict[str, dict]:
    catalog = _load_catalog()
    return catalog.get(level_id) or {}


def _resolve_catalog_entry(level_id: str, key: str) -> Optional[dict]:
    entries = _lookup_level(level_id)
    if key in entries:
        return entries[key]

    route = re.match(r'Route_((?:Task|Side)_\d+_[A-Za-z0-9_]+)', key)
    if route:
        sub_key = route.group(1)
        if sub_key in entries:
            return entries[sub_key]

    best_key = ''
    for candidate in entries:
        if key.startswith(candidate) and len(candidate) > len(best_key):
            best_key = candidate
    if best_key:
        return entries[best_key]

    goal = re.match(r'(Goal_\d+)', key, re.I)
    if goal and goal.group(1) in entries:
        return entries[goal.group(1)]

    return None


def resolve_objective_category(level_id: str, key: str, type_name: str) -> str:
    """Category from game objective catalog (ui_name) with safe type fallbacks."""
    if type_name == 'RequestEstablishSaveDesc':
        return 'Infrastructure Request'
    if type_name == 'PhantomSavablePropDesc':
        return 'Map Prop'

    info = _resolve_catalog_entry(level_id, key)
    if info:
        ui = (info.get('ui_name') or '').upper()
        if '_GOAL' in ui:
            return 'Main Goal'
        if '_SIDE' in ui:
            return 'Side Objective'
        if '_TASK' in ui:
            if type_name == 'ObjectiveSaveDescStepTask':
                return 'Objective Step'
            return 'Main Task'

    if type_name == 'ObjectiveSaveDescStepTask':
        if re.match(r'^side[_\d]', key, re.I):
            return 'Side Objective'
        if re.match(r'^(goal|main)_\d+', key, re.I):
            return 'Main Goal'
        if re.match(r'^task_\d+', key, re.I) or key.startswith('Task_'):
            return 'Task Step'
        return 'Task Step'

    if type_name == 'ObjectiveSaveDescCurrentStep':
        if re.match(r'^side[_\d]', key, re.I):
            return 'Side Objective'
        if re.match(r'^(goal|main)_\d+', key, re.I):
            return 'Main Goal'
        if re.match(r'^task_\d+', key, re.I) or key.startswith('Task_'):
            return 'Main Task'
        return 'Main Task'

    return 'Other'


def resolve_objective_names(level_id: str, key: str) -> Tuple[str, str]:
    """Return (title, subtitle) for a save objective key."""
    entries = _lookup_level(level_id)
    info = _resolve_catalog_entry(level_id, key)
    if info:
        title = info.get('title') or _fallback_title(key)
        step = ''
        best_key = ''
        for candidate in entries:
            if key.startswith(candidate) and len(candidate) > len(best_key):
                best_key = candidate
        if best_key and best_key != key:
            step = _internal_step_label(key, best_key)
        if step and step != info.get('description'):
            return title, step
        return title, info.get('description') or ''

    route = re.match(r'Route_((?:Task|Side)_\d+_[A-Za-z0-9_]+)', key)
    if route:
        sub_key = route.group(1)
        if sub_key in entries:
            info = entries[sub_key]
            return f"{info.get('title') or _fallback_title(sub_key)} (Route)", info.get('description') or ''
        title = _fallback_title(sub_key)
        return f'{title} (Route)', ''

    return _fallback_title(key), ''
