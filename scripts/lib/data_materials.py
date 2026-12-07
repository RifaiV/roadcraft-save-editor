import json
import re
import zipfile
from datetime import date
from pathlib import Path

from common import GameDataPaks, resource_pak_paths

def _get_materials_json(output_dir):
    return Path(output_dir) / 'game_data.json'


def _layer0_tint_rgba(block_lines):
    in_layer0 = False
    depth = 0
    in_value = False
    value_depth = 0
    color = {}
    for line in block_lines:
        stripped = line.strip()
        if not in_layer0:
            if re.match(r'layer0\s*=\s*\{', stripped):
                in_layer0 = True
                depth = 1
            continue
        depth += stripped.count('{') - stripped.count('}')
        if depth <= 0:
            break
        if re.match(r'value\s*=\s*\{', stripped):
            in_value = True
            value_depth = 1
            color = {}
            continue
        if in_value:
            value_depth += stripped.count('{') - stripped.count('}')
            color_match = re.match(r'(a|r|g|b)\s*=\s*(\d+)', stripped)
            if color_match:
                color[color_match.group(1)] = int(color_match.group(2))
            if value_depth <= 0 and color:
                break
    if not color:
        return None
    return color.get('r', 0), color.get('g', 0), color.get('b', 0), color.get('a', 255)


def _parse_sso_materials(text):
    lines = text.split('\n')
    materials = []
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        match = re.match(r'^(customization_material_\w+)\s*=\s*\{', line)
        if not match:
            index += 1
            continue
        current = {'key': match.group(1)}
        block_lines = [lines[index]]
        brace_count = 1
        next_index = index + 1
        while next_index < len(lines) and brace_count > 0:
            block_line = lines[next_index].strip()
            block_lines.append(lines[next_index])
            brace_count += block_line.count('{') - block_line.count('}')
            field = re.match(r'(\w+)\s*=\s*"([^"]+)"', block_line)
            if field:
                current[field.group(1)] = field.group(2)
            flag = re.match(r'(\w+)\s*=\s*(true|false)', block_line, re.IGNORECASE)
            if flag:
                current[flag.group(1)] = flag.group(2).lower() == 'true'
            next_index += 1
        rgba = _layer0_tint_rgba(block_lines)
        if rgba:
            current['color_r'], current['color_g'], current['color_b'], current['color_a'] = rgba
        materials.append(current)
        index = next_index
    return materials


def _parse_graffiti(text):
    lines = text.split('\n')
    layers = {}
    current_layer = None
    current_item = None
    for line in lines:
        stripped = line.strip()
        layer_match = re.match(r'(LAYER_\d+)\s*=\s*\{', stripped)
        if layer_match:
            current_layer = layer_match.group(1)
            layers[current_layer] = {'regionName': '', 'items': []}
            continue
        if not current_layer:
            continue
        region = re.match(r'regionName\s*=\s*"([^"]+)"', stripped)
        if region:
            layers[current_layer]['regionName'] = region.group(1)
            continue
        item_match = re.match(r'(\w+)\s*=\s*\{', stripped)
        if item_match and item_match.group(1) != '__type':
            current_item = {'key': item_match.group(1)}
            continue
        if not current_item:
            continue
        if stripped == '}':
            layers[current_layer]['items'].append(current_item)
            current_item = None
            continue
        field = re.match(r'(\w+)\s*=\s*"([^"]+)"', stripped)
        if field:
            current_item[field.group(1)] = field.group(2)
    return layers


def _build_json_output(all_materials, graffiti_layers, customization_tex):
    for material in all_materials:
        if material.get('isLivery'):
            material['display_type'] = 'livery'
        elif material.get('isLogo'):
            material['display_type'] = 'logo_color'
        else:
            material['display_type'] = 'base_color'

    output = {
        'version': 1,
        'last_updated': date.today().isoformat(),
        'default_preset': {
            'truckMaterialName': 'customization_material_26',
            'graffitiBackgound': 'empty',
            'graffitiLogotype': 'empty',
            'BackgoundMaterialName': 'customization_material_00',
            'LogotypeMaterialName': 'customization_material_00',
            'BackgoundRegionName': 'logo_base',
            'LogotypeRegionName': 'logo',
        },
        'random_materials': [
            'customization_material_24',
            'customization_material_21',
            'customization_material_17',
            'customization_material_11',
            'customization_material_06',
            'customization_material_03',
        ],
        'material_name_order': [material['key'] for material in all_materials],
        'materials': {},
        'graffiti_layers': {},
        'texture_assets': customization_tex,
    }
    for idx, material in enumerate(all_materials):
        red = material.get('color_r', 0)
        green = material.get('color_g', 0)
        blue = material.get('color_b', 0)
        alpha = material.get('color_a', 255)
        output['materials'][material['key']] = {
            'index': idx,
            'key': material['key'],
            'materialName': material.get('materialName', ''),
            'type': material['display_type'],
            'isLivery': bool(material.get('isLivery')),
            'isLogo': bool(material.get('isLogo')),
            'isBlockedByPROS': bool(material.get('isBlockedByPROS')),
            'uiLiveryIconKey': material.get('uiLiveryIconKey', ''),
            'color': {
                'r': red, 'g': green, 'b': blue, 'a': alpha,
                'hex': f'#{red:02x}{green:02x}{blue:02x}',
            },
        }
    for layer_name, layer_data in graffiti_layers.items():
        layer_idx = int(layer_name.split('_')[1])
        output['graffiti_layers'][layer_name] = {
            'index': layer_idx,
            'regionName': layer_data['regionName'],
            'items': [{
                'save_key': item['key'],
                'uiIcon': item.get('uiIcon', ''),
                'textureName': item.get('textureName', ''),
            } for item in layer_data['items']],
        }
    return output


def run(game_root, output_dir):
    resource_paks = resource_pak_paths(game_root)
    if not resource_paks:
        raise FileNotFoundError('Missing: paks/client/resources.pak')

    with GameDataPaks(game_root) as paks:
        raw_materials = paks.read('ssl/autogen_designer_wizard/materials/auto_materials_library.sso').decode('utf-8')
        raw_graffiti = paks.read('ssl/game/graffiti_material_library.sso').decode('utf-8')

    all_materials = _parse_sso_materials(raw_materials)
    all_materials.sort(key=lambda item: item['key'])
    graffiti_layers = _parse_graffiti(raw_graffiti)

    customization_tex = set()
    for pak in resource_paks:
        try:
            with zipfile.ZipFile(pak) as handle:
                customization_tex.update(
                    name.split('/')[-1].replace('.pct.resource', '')
                    for name in handle.namelist()
                    if '.pct.resource' in name and 'customization' in name.lower() and 'ui' in name.lower()
                )
        except (zipfile.BadZipFile, OSError):
            continue
    customization_tex = sorted(customization_tex)

    output = _build_json_output(all_materials, graffiti_layers, customization_tex)
    # Keep the update-check watermark so a manual extraction run does not force a re-run.
    try:
        materials_json = _get_materials_json(output_dir)
        previous = json.loads(materials_json.read_text(encoding='utf-8'))
        if 'last_pak_mtime' in previous:
            output['last_pak_mtime'] = previous['last_pak_mtime']
    except (OSError, ValueError):
        pass

    materials_json = _get_materials_json(output_dir)
    materials_json.parent.mkdir(parents=True, exist_ok=True)
    materials_json.write_text(
        json.dumps(output, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
    )

    print(f'Materials exported: {len(all_materials)}')
    print(f'Graffiti layers: {list(graffiti_layers.keys())}')
    print(f'Saved: {materials_json.name}')
    return len(all_materials)
