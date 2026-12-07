"""Extract specific BSVG icons as SVG files."""
import math
import struct
from pathlib import Path

from common import GameDataPaks

# Byte sizes for each BSVG command opcode (total argument bytes after the opcode byte).
_BSVG_CMD_BYTES = {0: 8, 1: 8, 2: 24, 3: 4, 4: 0, 5: 8, 6: 24, 7: 0, 8: 0, 9: 8}
_BSVG_CMD_SVG = {0: 'M', 1: 'L', 2: 'C', 4: 'Z', 5: 'l', 6: 'c'}
_BSVG_THEME_GOLD = (240, 184, 0, 255)

_BSVG_EXPORT = [
    ('svg/package_ui_main_menu/ui_main_menu_currency_icon.bsvg', 'ui_main_menu_currency_icon.svg'),
    ('svg/package_ui_objectives/ui_objectives_secondary_minimap_icon.bsvg', 'ui_objectives_secondary_minimap_icon.svg'),
    ('svg/package_ui_objectives/ui_objectives_primary_sq.bsvg', 'ui_objectives_primary_sq.svg'),
    ('svg/package_ui_objectives/ui_objectives_secondary_sq.bsvg', 'ui_objectives_secondary_sq.svg'),
    ('svg/package_ui_building_menu/ui_building_menu_truck_icon.bsvg', 'ui_building_menu_truck_icon.svg'),
    ('svg/package_ui_customization_menu/logo_main/ui_customization_lock.bsvg', 'ui_customization_lock.svg'),
    ('svg/package_ui_maplayers_icons/ui_icon_maplayers_quarry.bsvg', 'ui_icon_maplayers_quarry.svg'),
    ('svg/package_ui_maplayers_icons/ui_maplayers_bridge_straight_icon.bsvg', 'ui_maplayers_bridge_straight_icon.svg'),
    ('svg/package_ui_maplayers_icons/ui_maplayers_infrastructure_icon.bsvg', 'ui_maplayers_infrastructure_icon.svg'),
    ('svg/package_ui_markers/ui_markers_building.bsvg', 'ui_markers_building.svg'),
    ('svg/package_ui_hud/ui_fuel_cost_icon.bsvg', 'ui_fuel_cost_icon.svg'),
    ('svg/package_ui_hud/ui_fuel_station.bsvg', 'ui_fuel_station.svg'),
    ('svg/package_ui_hud/ui_convoy_icon.bsvg', 'ui_convoy_icon.svg'),
    ('svg/package_ui_hud/ui_point_on_map_icon.bsvg', 'ui_point_on_map_icon.svg'),
    ('svg/package_ui_hud/ui_vehicle_cost_icon.bsvg', 'ui_vehicle_cost_icon.svg'),
    ('svg/package_ui_recovery/ui_recovery_coin_icon.bsvg', 'ui_recovery_coin_icon.svg'),
    ('svg/package_ui_multiplayer/ui_multiplayer_empty_member_icon.bsvg', 'ui_multiplayer_empty_member_icon.svg'),
    # Garage truck stat icons
    ('svg/package_ui_garage/ui_garage_traction.bsvg', 'ui_garage_traction.svg'),
    ('svg/package_ui_garage/ui_garage_fuel_consumption.bsvg', 'ui_garage_fuel_consumption.svg'),
    ('svg/package_ui_garage/ui_garage_utility.bsvg', 'ui_garage_utility.svg'),
    ('svg/package_ui_garage/ui_garage_fuel.bsvg', 'ui_garage_fuel.svg'),
    # HUD drive control icons (AWD, Diff Lock, Low Gear)
    ('svg/package_ui_hud/ui_hud_drive_control_icons/ui_hud_drive_control_awd_icon.bsvg', 'ui_hud_drive_control_awd_icon.svg'),
    ('svg/package_ui_hud/ui_hud_drive_control_icons/ui_hud_drive_control_differential_icon.bsvg', 'ui_hud_drive_control_differential_icon.svg'),
    ('svg/package_ui_hud/ui_hud_drive_control_icons/ui_hud_drive_control_reduced_gear_icon.bsvg', 'ui_hud_drive_control_reduced_gear_icon.svg'),
    # Truck filter / module icons (capability types)
    ('svg/package_ui_garage/modules/ui_veh_modules_scout.bsvg', 'ui_veh_modules_scout.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_cargo_bed.bsvg', 'ui_veh_modules_cargo_bed.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_dump_tipper.bsvg', 'ui_veh_modules_dump_tipper.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_crane.bsvg', 'ui_veh_modules_crane.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_grader.bsvg', 'ui_veh_modules_grader.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_asphalt_paver.bsvg', 'ui_veh_modules_asphalt_paver.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_roller.bsvg', 'ui_veh_modules_roller.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_bridge_layer.bsvg', 'ui_veh_modules_bridge_layer.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_cable_layer.bsvg', 'ui_veh_modules_cable_layer.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_grabber.bsvg', 'ui_veh_modules_grabber.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_quarry.bsvg', 'ui_veh_modules_quarry.svg'),
    ('svg/package_ui_hud/ui_truck_filter_harvesters_icon.bsvg', 'ui_truck_filter_harvesters_icon.svg'),
    ('svg/package_ui_hud/ui_truck_filter_rescue_icon.bsvg', 'ui_truck_filter_rescue_icon.svg'),
    ('svg/package_ui_hud/ui_truck_filter_tools_icon.bsvg', 'ui_truck_filter_tools_icon.svg'),
    ('svg/package_ui_hud/ui_recovery_icon.bsvg', 'ui_recovery_icon.svg'),
    ('svg/package_ui_building_icons/ui_building_storage_icon.bsvg', 'ui_building_storage_icon.svg'),
    ('svg/package_ui_maplayers_icons/ui_request_all_icon.bsvg', 'ui_request_all_icon.svg'),
    ('svg/package_ui_hud/ui_truck_filter_rusty_icon.bsvg', 'ui_truck_filter_rusty_icon.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_harvester.bsvg', 'ui_veh_modules_harvester.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_mulcher.bsvg', 'ui_veh_modules_mulcher.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_resource.bsvg', 'ui_veh_modules_resource.svg'),
    ('svg/package_ui_garage/modules/ui_veh_modules_transporter.bsvg', 'ui_veh_modules_transporter.svg'),
]


def _bsvg_cmd3_color(raw, current=_BSVG_THEME_GOLD):
    if len(raw) < 4:
        return current
    b2, g2, r2, a2 = raw[0], raw[1], raw[2], raw[3]
    if a2 == 0 or raw == b'\xff\xff\xff\xff':
        return current
    return (r2, g2, b2, a2)


def _color_to_hex(r, g, b, a):
    if a < 255:
        return 'rgba({},{},{},{:.3f})'.format(r, g, b, a / 255.0)
    return '#{:02X}{:02X}{:02X}'.format(r, g, b)


def bsvg_to_svg(data, fill_override=None):
    """Convert a BSVG binary blob to an SVG string."""
    if data[:4] != b'BSVG':
        return None

    w = struct.unpack('<f', data[4:8])[0]
    h = struct.unpack('<f', data[8:12])[0]
    if not (math.isfinite(w) and math.isfinite(h) and w > 0 and h > 0):
        return None

    shape_color = _BSVG_THEME_GOLD
    parts = []
    has_m = False
    shapes = []
    cur_x = 0.0
    cur_y = 0.0

    def _flush_shape():
        nonlocal parts, has_m
        if not parts:
            return
        shapes.append((' '.join(parts), shape_color))
        parts = []
        has_m = False

    i = 12
    _META_END = b'\x00\x00\x00\x00\x00\x00\x08'
    _needs_header_skip = (
        (i < len(data) and data[i] == 0x04)
        or (i + 1 < len(data) and data[i] == 0x08 and data[i + 1] == 0x04)
    )
    if _needs_header_skip:
        pat = data.find(_META_END, 12)
        if pat < 0:
            return None
        i = pat + 6

    while i < len(data):
        cmd = data[i]
        if cmd > 9:
            _flush_shape()
            pat = data.find(_META_END, i + 1)
            if pat >= 0 and pat - i <= 300:
                i = pat + 6
            else:
                i += 1
            continue

        arg_bytes = _BSVG_CMD_BYTES.get(cmd, 0)
        svg_cmd = _BSVG_CMD_SVG.get(cmd)
        cmd_start = i
        i += 1

        if arg_bytes == 0:
            if cmd == 4:
                if has_m:
                    parts.append('Z')
            elif cmd in (7, 8):
                _flush_shape()
            continue

        arg_end = i + arg_bytes
        if arg_end > len(data):
            break

        if cmd == 3 and arg_bytes == 4:
            shape_color = _bsvg_cmd3_color(data[cmd_start + 1:cmd_start + 5], shape_color)
            i = arg_end
            continue

        if cmd == 9 and arg_bytes == 8:
            if i + 8 <= len(data):
                cur_x = struct.unpack('<f', data[i:i + 4])[0]
                cur_y = struct.unpack('<f', data[i + 4:i + 8])[0]
            i = arg_end
            continue

        vals = []
        j = i
        nan_found = False
        while j + 4 <= arg_end:
            v = struct.unpack('<f', data[j:j + 4])[0]
            j += 4
            if not math.isfinite(v):
                nan_found = True
                if not vals:
                    pass
                else:
                    vals = None
                break
            if abs(v) > 1_000_000:
                vals = None
                break
            vals.append(v)
        i = arg_end
        if vals is None or not vals:
            if cmd == 2 and nan_found and not vals:
                i = cmd_start + 1
            continue

        if svg_cmd == 'M' and len(vals) >= 2:
            cur_x, cur_y = vals[0], vals[1]
            parts.append('M {:.4f} {:.4f}'.format(vals[0], vals[1]))
            has_m = True
        elif svg_cmd == 'L' and len(vals) >= 2:
            cur_x, cur_y = vals[0], vals[1]
            op = 'M' if not has_m else 'L'
            parts.append('{} {:.4f} {:.4f}'.format(op, vals[0], vals[1]))
            has_m = True
        elif svg_cmd == 'l' and len(vals) >= 2:
            dx, dy = vals[0], vals[1]
            if not has_m:
                parts.append('M {:.4f} {:.4f}'.format(cur_x, cur_y))
                has_m = True
            parts.append('l {:.4f} {:.4f}'.format(dx, dy))
            cur_x += dx; cur_y += dy
        elif svg_cmd == 'C' and len(vals) >= 6:
            ex, ey = vals[0], vals[1]
            cur_x, cur_y = ex, ey
            if not has_m:
                parts.append('M {:.4f} {:.4f}'.format(ex, ey))
                has_m = True
            parts.append(
                'C {:.4f} {:.4f} {:.4f} {:.4f} {:.4f} {:.4f}'.format(
                    vals[2], vals[3], vals[4], vals[5], ex, ey)
            )
        elif svg_cmd == 'c' and len(vals) >= 6:
            dx, dy = vals[0], vals[1]
            if not has_m:
                parts.append('M {:.4f} {:.4f}'.format(cur_x, cur_y))
                has_m = True
            parts.append(
                'c {:.4f} {:.4f} {:.4f} {:.4f} {:.4f} {:.4f}'.format(
                    vals[2], vals[3], vals[4], vals[5], dx, dy)
            )
            cur_x += dx; cur_y += dy
        elif svg_cmd == 'Q' and len(vals) >= 4:
            cur_x, cur_y = vals[2], vals[3]
            if not has_m:
                parts.append('M {:.4f} {:.4f}'.format(vals[2], vals[3]))
                has_m = True
            parts.append('Q {:.4f} {:.4f} {:.4f} {:.4f}'.format(*vals[:4]))

    _flush_shape()
    if not shapes:
        return None

    path_elements = []
    for path_str, color in shapes:
        r, g, b, a = color
        if fill_override:
            fill = fill_override
        elif a == 0:
            fill = '#F0B800'
        else:
            fill = _color_to_hex(r, g, b, a)
        path_elements.append(
            '<path d="{d}" fill="{fill}" fill-rule="evenodd"/>'.format(d=path_str, fill=fill)
        )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 {w:.4f} {h:.4f}">{paths}</svg>'
    ).format(w=w, h=h, paths=''.join(path_elements))


def run(game_root, output_dir):
    out_dir = Path(output_dir) / 'ui'
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = 0
    with GameDataPaks(game_root) as paks:
        for entry, out_name in _BSVG_EXPORT:
            out = out_dir / out_name
            if out.exists():
                continue
            try:
                data = paks.read(entry)
                svg = bsvg_to_svg(data)
                if svg:
                    out.write_text(svg, encoding='utf-8')
                    print('  {}'.format(out_name))
                    saved += 1
                else:
                    print('  FAIL {}'.format(out_name))
            except Exception as e:
                print('  ERROR {}: {}'.format(out_name, e))
    return saved
