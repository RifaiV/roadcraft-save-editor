import json
from datetime import date
from pathlib import Path

DEFAULT_RESOURCES = {
    'service_tokens': {
        'label': 'Service Tokens',
        'texture': 'ui_resourses_recovery_icon',
        'max': 9999,
    },
    'resources': [
        {'label': 'Logs', 'save_index': 4, 'texture': 'ui_resourses_logs_icon', 'max': 999999},
        {'label': 'Steel Beams', 'save_index': 5, 'texture': 'ui_steel_beams_s', 'max': 999999},
        {'label': 'Concrete Slabs', 'save_index': 6, 'texture': 'ui_resourses_concrete_icon', 'max': 9999},
        {'label': 'Steel Pipes', 'save_index': 7, 'texture': 'ui_resourses_pipes_icon', 'max': 999999},
    ],
}


def _get_resources_json(output_dir):
    return Path(output_dir) / 'resources.json'


def run(game_root=None, output_dir=None):
    payload = {'generated': date.today().isoformat(), **DEFAULT_RESOURCES}
    resources_json = _get_resources_json(output_dir) if output_dir else Path('resources.json')
    resources_json.parent.mkdir(parents=True, exist_ok=True)
    resources_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
    )
    print(f'Resources exported: {len(payload["resources"])} + service tokens')
    print(f'Saved: {resources_json.name}')
    return len(payload['resources'])
