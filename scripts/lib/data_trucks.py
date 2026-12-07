import json
import re
import zipfile
from datetime import date
from pathlib import Path

from common import block_bounds, load_strings, GameDataPaks, resource_pak_paths

TRUCK_SSO = 'ssl/autogen_designer_wizard/trucks/auto_truck_library.sso'
ICON_PKG = 'textures/ui/packages/package_ui_vehicles_icons'

SKIP_ID_PREFIXES = ('qa_', 'base_qa_')
SKIP_IDS = {'scout_pz14_prot', 'menzi_a91_stump_mulcher'}
EXTRA_UI_TRUCK_GAME_IDS = {
    'vehicle_choose_widget_btn_bg': 'ui_vehicle_choose_widget_btn_bg',
    'vehicle_rotation_marker_bg': 'ui_vehicle_rotation_marker_bg',
    'vehicles_card_bg': 'ui_vehicles_card_bg',
}
ICON_OVERRIDES = {
    'don_72malamute_scout_trailer_new': 'ui_veh_icon_don_72_malamute_scout_w_trailer',
    'wayfarer_st7050_cargo_main': 'ui_veh_wayfarer_st7050',
    'wayfarer_st7050_trailer_fuel_new': 'ui_veh_wayfarer_st7050_veh_trailer_gas',
    'armiger_thunder_civilian_new': 'ui_veh_icon_armiger__thunder_civil_suv',
    'n_and_s_700r_tower_crane_railed': 'ui_veh_newton_and_steig_700_r_tower_crane_railed',
    'vostok_tk53krot_cable_layer_res': 'ui_veh_icon_vostok_tk_53_krot_trenck_digger',
    'zikz_605e_mobile_scalper_res': 'ui_veh_icon_zikz_605_e_mobile_scalper',
    'base_zikz_605e_mobile_scalper_res': 'ui_veh_icon_zikz_605_e_mobile_scalper',
}


def _load_icon_assets(game_root):
    assets = set()
    for pak in resource_pak_paths(game_root):
        try:
            with zipfile.ZipFile(pak) as handle:
                assets.update(
                    name.split('/')[-2].replace('.asset', '')
                    for name in handle.namelist()
                    if name.startswith(f'{ICON_PKG}/') and name.endswith('.texture.asset')
                )
        except (zipfile.BadZipFile, OSError):
            continue
    return sorted(assets)


def _parse_value(value_text):
    value_text = value_text.strip().rstrip(',')
    if value_text.startswith('"') and value_text.endswith('"'):
        return value_text[1:-1]
    if value_text in ('True', 'true'):
        return True
    if value_text in ('False', 'false'):
        return False
    try:
        return int(value_text)
    except ValueError:
        try:
            return float(value_text)
        except ValueError:
            return value_text


def _parse_sub_block(text):
    result = {}
    # Determine indent from first non-empty line (skip brace lines)
    lines = [l for l in text.split('\n') if l.strip() and l.strip() not in ('{', '}')]
    indent = 0
    for line in lines:
        stripped = line.lstrip('\t ')
        ws = len(line) - len(stripped)
        if ws > 0:
            indent = ws
            break
    if indent == 0:
        indent = 9
    pattern = r'^\s{' + str(indent) + r'}(\w+)\s*=\s*(.+?)$'
    for m in re.finditer(pattern, text, re.M):
        key = m.group(1)
        val = m.group(2).strip()
        if val.startswith('{'):
            depth = 0
            start_pos = text.find('{', m.start())
            for i in range(start_pos, len(text)):
                if text[i] == '{': depth += 1
                elif text[i] == '}':
                    depth -= 1
                    if depth == 0:
                        result[key] = _parse_sub_block(text[start_pos:i+1])
                        break
        else:
            result[key] = _parse_value(val)
    return result


def _parse_truck_info_sso(sso_text):
    """Parse a single truck's _truck_info.sso file."""
    fields = {}
    # Parse top-level scalar fields (indent 0 or 3)
    for fm in re.finditer(r'^\s{0,3}(\w+)\s*=\s*(.+?)$', sso_text, re.M):
        key = fm.group(1)
        val = fm.group(2).strip()
        if not val.startswith('{'):
            fields[key] = _parse_value(val)
    # Parse top-level sub-objects (indent 0 or 3)
    for fm in re.finditer(r'^\s{0,3}(\w+)\s*=\s*\{', sso_text, re.M):
        key = fm.group(1)
        if key in fields:
            continue
        start_pos = fm.start() + fm.group(0).index('{')
        depth = 0
        for i in range(start_pos, len(sso_text)):
            if sso_text[i] == '{': depth += 1
            elif sso_text[i] == '}':
                depth -= 1
                if depth == 0:
                    sub_text = sso_text[start_pos:i+1]
                    fields[key] = _parse_sub_block(sub_text)
                    break
    return fields


def _get_truck_info_path(truck_id):
    """Get the path to the _truck_info.sso file for a given truck ID."""
    if truck_id.startswith('base_'):
        return f'ssl/autogen_designer_wizard/trucks/base/auto_{truck_id}/auto_{truck_id}_truck_info.sso'
    else:
        return f'ssl/autogen_designer_wizard/trucks/auto_{truck_id}/auto_{truck_id}_truck_info.sso'


def _parse_truck_library(sso_text, paks):
    trucks = []
    for match in re.finditer(r'^\s{3}(\w+)\s*=\s*\{', sso_text, re.M):
        truck_id = match.group(1)
        if truck_id in SKIP_IDS or any(truck_id.startswith(prefix) for prefix in SKIP_ID_PREFIXES):
            continue
        start, end = block_bounds(sso_text, match.start())
        block = sso_text[start:end]
        fields = {}
        # Parse top-level scalar fields (indent 6)
        for fm in re.finditer(r'^\s{6}(\w+)\s*=\s*(.+?)$', block, re.M):
            key = fm.group(1)
            val = fm.group(2).strip()
            if not val.startswith('{'):
                fields[key] = _parse_value(val)
        # Parse top-level sub-objects (indent 6)
        for fm in re.finditer(r'^\s{6}(\w+)\s*=\s*\{', block, re.M):
            key = fm.group(1)
            if key in fields:
                continue
            start_pos = fm.start() + fm.group(0).index('{')
            depth = 0
            for i in range(start_pos, len(block)):
                if block[i] == '{': depth += 1
                elif block[i] == '}':
                    depth -= 1
                    if depth == 0:
                        sub_text = block[start_pos:i+1]
                        fields[key] = _parse_sub_block(sub_text)
                        break
        # Now load the truck's individual info file for uiIcon and other details
        info_path = _get_truck_info_path(truck_id)
        try:
            info_text = paks.read(info_path).decode('utf-8')
            info_fields = _parse_truck_info_sso(info_text)
            # Merge info_fields into fields (info_fields takes precedence for uiIcon, etc.)
            fields.update(info_fields)
        except KeyError:
            print(f'Warning: Missing info file for {truck_id}: {info_path}')
            continue
        except Exception as e:
            print(f'Warning: Failed to parse info file for {truck_id}: {e}')
            continue

        ui_icon = fields.get('uiIcon', '')
        if not isinstance(ui_icon, str) or not ui_icon.startswith('UI_VEH') and not ui_icon.startswith('UI_SHOP') and not ui_icon.startswith('UI_ALCES'):
            continue
        chassis = {}
        chassis_data = fields.get('chassisInfo', {})
        if isinstance(chassis_data, dict):
            chassis['name'] = chassis_data.get('name', '')
            chassis['uiName'] = chassis_data.get('uiName', '')
            chassis['uiType'] = chassis_data.get('uiType', '')
            chassis['uiIcon'] = chassis_data.get('uiIcon', '')
        details = fields.get('detailsInfo', {})
        if not isinstance(details, dict):
            details = {}
        caps = {}
        detail_cap_keys = {
            'cargoBedDetails': 'cargoBed', 'dumpTipperDetails': 'dumpTipper',
            'craneDetails': 'crane', 'scoutDetails': 'scout',
            'harvesterDetails': 'harvester', 'mulcherDetails': 'mulcher',
            'rollerDetails': 'roller', 'graderDetails': 'grader',
            'asphaltPaverDetails': 'asphaltPaver', 'bridgeLayerDetails': 'bridgeLayer',
            'equipmentTransporterDetails': 'equipmentTransporter',
            'cableLayerDetails': 'cableLayer', 'grabberDetails': 'grabber',
            'quarryDetails': 'quarry', 'recoveryTargetDetails': 'recoveryTarget',
            'resourceStorageAccessDetails': 'resourceStorageAccess',
            'sarTruckDetails': 'sarTruck',
            'magneticCraneDetails': 'magneticCrane',
            'concretePumperDetails': 'concretePumper',
            'concreteMixerDetails': 'concreteMixer',
            'pileDriverDetails': 'pileDriver',
        }
        for raw_key, cap_key in detail_cap_keys.items():
            detail = details.get(raw_key, {})
            if isinstance(detail, dict):
                is_enabled = detail.get('isEnabled', False)
                has_extra = any(k not in ('isEnabled', '__type') for k in detail)
                if is_enabled is True or has_extra:
                    cap_info = {}
                    for ek, ev in detail.items():
                        if ek not in ('isEnabled', '__type'):
                            cap_info[ek] = ev
                    if not cap_info:
                        cap_info = {'enabled': True}
                    caps[cap_key] = cap_info
        truck_data = {
            'id': truck_id,
            'uiIcon': fields.get('uiIcon', ''),
            'moduleUiName': fields.get('uiName', ''),
            'chassisUiName': chassis.get('uiName', ''),
            'chassisName': chassis.get('name', ''),
            'chassisUiType': chassis.get('uiType', ''),
            'chassisType': details.get('chassisType', ''),
            'tractionType': details.get('tractionType', ''),
            'awdType': details.get('awdType', ''),
            'diffLockType': details.get('diffLockType', ''),
            'lowGearType': details.get('lowGearType', ''),
            'speedType': details.get('speedType', ''),
            'handlingType': details.get('handlingType', ''),
            'weightType': details.get('weightType', ''),
            'passage': fields.get('passage', 0),
            'buyCost': fields.get('buyCost', 0),
            'sellCost': fields.get('sellCost', 0),
            'rankToUnlock': fields.get('rankToUnlock', 0),
            'sandCapacity': fields.get('sandCapacity', 0),
            'itCanBeAi': bool(fields.get('itCanBeAi', False)),
            'isBase': bool(fields.get('isBase', False)),
            'capabilities': caps,
        }
        unlock_after = fields.get('unlockAfterTruck')
        if unlock_after:
            truck_data['unlockAfterTruck'] = unlock_after
        trucks.append(truck_data)
    return trucks


def _tokens(*parts):
    out = set()
    for part in parts:
        out.update(re.findall(r'[a-z0-9]+', part.lower()))
    return out


def _score_icon_asset(truck_id, ui_icon, asset):
    score = 0
    tid = truck_id.lower()
    ui = ui_icon.lower()
    a = asset.lower()
    ui_t = _tokens(ui)
    tid_t = _tokens(tid)
    a_t = _tokens(a)
    score += 2 * len(ui_t & a_t)
    score += len(tid_t & a_t)
    if '_old' in tid:
        score += 4 if a.endswith('_old') else -3
    elif a.endswith('_old'):
        score -= 2
    if 'trailer' in tid:
        score += 6 if 'trailer' in a or 'w_trailer' in a else -2
    elif 'trailer' in a or 'w_trailer' in a:
        score -= 3
    for hint in ('fuel', 'tent', 'scalper', 'civilian', 'civil', 'crane', 'dumptruck', 'dump', 'mutt', 'vagrant', 'jollier', 'allegro'):
        if hint in tid and hint in a:
            score += 4
    if tid.endswith('_cargo_main') and a == 'ui_veh_wayfarer_st7050':
        score += 8
    if 'civilian' in tid and 'civil' in a:
        score += 6
    if 'scout' in tid and 'scout' in a and 'trailer' not in tid and 'trailer' not in a and 'w_trailer' not in a:
        score += 2
    norm_ui = re.sub(r'[^a-z0-9]', '', ui.replace('ui_veh_icon_', '').replace('ui_veh_', ''))
    norm_a = re.sub(r'[^a-z0-9]', '', a.replace('ui_veh_icon_', '').replace('ui_veh_', ''))
    if norm_ui == norm_a:
        score += 10
    elif norm_ui in norm_a or norm_a in norm_ui:
        score += 4
    return score


def _resolve_icon(truck_id, ui_icon, assets):
    if truck_id in ICON_OVERRIDES:
        return ICON_OVERRIDES[truck_id]
    asset_set = set(assets)
    direct = ui_icon.lower()
    candidates = [direct]
    if direct.startswith('ui_veh_') and not direct.startswith('ui_veh_icon_'):
        candidates.append('ui_veh_icon_' + direct[len('ui_veh_'):])
    for candidate in candidates:
        if candidate in asset_set:
            return candidate
    scored = [(_score_icon_asset(truck_id, ui_icon, asset), asset) for asset in assets]
    scored.sort(key=lambda item: (-item[0], item[1]))
    if scored and scored[0][0] >= 4:
        return scored[0][1]
    return None


def _build_display_name(truck_id, chassis_uid, module_uid, chassis_fallback, strings):
    chassis = strings.get(chassis_uid, chassis_fallback or chassis_uid)
    module = ''
    if module_uid and module_uid != chassis_uid:
        module = strings.get(module_uid, '')
    name = f'{chassis} {module}'.strip() if module else chassis
    if truck_id.startswith('base_') and not name.lower().startswith('base '):
        name = f'Base {name}'
    return name.replace('\\"', '"')


def _get_trucks_json(output_dir):
    return Path(output_dir) / 'trucks.json'


def run(game_root, output_dir):
    for path in (
        game_root / 'paks' / 'client' / 'resources.pak',
        game_root / 'paks' / 'client' / 'default' / 'default.pak',
    ):
        if not path.exists():
            raise FileNotFoundError(f'Missing: {path}')

    with GameDataPaks(game_root) as paks:
        sso_text = paks.read(TRUCK_SSO).decode('utf-8')

        strings = load_strings(game_root, uid_only=True)
        assets = _load_icon_assets(game_root)
        trucks = _parse_truck_library(sso_text, paks)
        game_map = {}
        name_map = {}
        stats_map = {}
        missing_icons = []

        for truck in trucks:
            truck_id = truck['id']
            icon = _resolve_icon(truck_id, truck['uiIcon'], assets)
            if not icon:
                missing_icons.append(truck_id)
                continue
            name_map[truck_id] = _build_display_name(
                truck_id,
                truck['chassisUiName'],
                truck['moduleUiName'],
                truck['chassisName'],
                strings,
            )
            game_map[truck_id] = icon
            stats_map[truck_id] = {k: v for k, v in truck.items() if k not in ('id', 'uiIcon', 'moduleUiName', 'chassisUiName', 'chassisName')}

        for truck_id, icon in EXTRA_UI_TRUCK_GAME_IDS.items():
            game_map[truck_id] = icon

        trucks_json = _get_trucks_json(output_dir)
        trucks_json.parent.mkdir(parents=True, exist_ok=True)
        trucks_json.write_text(
            json.dumps({
                'generated': date.today().isoformat(),
                'game_ids': dict(sorted(game_map.items())),
                'display_names': dict(sorted(name_map.items())),
                'stats': dict(sorted(stats_map.items())),
            }, indent=2, ensure_ascii=False) + '\n',
            encoding='utf-8',
        )

        print(f'Trucks exported: {len(name_map)}')
        print(f'Saved: {trucks_json.name}')
        if missing_icons:
            print(f'Warning: {len(missing_icons)} truck(s) skipped (no icon match)')
        return len(name_map)