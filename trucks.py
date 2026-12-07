import os
import json
from typing import Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPixmap, QColor

from constants import IMAGES_DIR_NAME
from utils import load_json, resource_path, resource_dirs

PLATE_COLOR = QColor(22, 22, 22, 220)
_THUMB_PAD = 0.04
_THUMB_SHADOW = 0.08
_PREVIEW_PAD = 0.015
_PREVIEW_SHADOW = 0.025


def _fit_rect(width: int, height: int, source_w: int, source_h: int, *, preview: bool = False, left_align: bool = False, y_shift: int = 0):
    if preview:
        pad = max(4, int(min(width, height) * _PREVIEW_PAD))
        pad_bottom = pad + max(2, int(height * _PREVIEW_SHADOW))
    else:
        pad = max(2, int(min(width, height) * _THUMB_PAD))
        pad_bottom = pad + max(2, int(height * _THUMB_SHADOW))
    pad_top = pad
    avail_w = max(1, width - pad * 2)
    avail_h = max(1, height - pad_top - pad_bottom)
    sw = max(1, source_w)
    sh = max(1, source_h)
    scale = min(avail_w / sw, avail_h / sh)
    dw = max(1, int(sw * scale))
    dh = max(1, int(sh * scale))
    x = pad if left_align else (width - dw) // 2
    y = pad_top + (avail_h - dh) // 2 + y_shift
    return x, y, dw, dh


def compose_icon_on_plate(
    source: QPixmap,
    width: int,
    height: int,
    *,
    preview: bool = False,
    locked: bool = False,
    lock_pixmap: Optional[QPixmap] = None,
    fill: bool = True,
    left_align: bool = False,
    y_shift: int = 0,
) -> QPixmap:
    plate = QPixmap(max(1, width), max(1, height))
    plate.fill(QColor(0, 0, 0, 0))
    painter = QPainter(plate)
    if fill:
        painter.fillRect(0, 0, width, height, PLATE_COLOR)
    if not source.isNull():
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        x, y, dw, dh = _fit_rect(width, height, source.width(), source.height(), preview=preview, left_align=left_align, y_shift=y_shift)
        painter.drawPixmap(x, y, dw, dh, source)
    if locked:
        painter.fillRect(0, 0, width, height, QColor(0, 0, 0, 30))
        if lock_pixmap is not None and not lock_pixmap.isNull():
            lock_size = int(min(width, height) * 0.35)
            lock = lock_pixmap.scaled(
                lock_size,
                lock_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            lx = (width - lock.width()) // 2
            ly = (height - lock.height()) // 2
            painter.setOpacity(0.85)
            painter.drawPixmap(lx, ly, lock)
            painter.setOpacity(1.0)
    painter.end()
    return plate


_TRUCK_TYPE_DISPLAY = {
    'UID_TRUCKS_TYPE_SCOUT': 'Scouts',
    'UID_TRUCKS_TYPE_SPECIAL': 'Special Equipment',
    'UID_TRUCKS_TYPE_ROADWORKS': 'Road Work',
    'UID_TRUCKS_TYPE_CARGO': 'Cargo',
    'UID_TRUCKS_TYPE_LOGGING': 'Logging',
    'UID_TRUCKS_TYPE_CRANE': 'Cranes',
    'UID_TRUCKS_TYPE_CRANE_STATIC': 'Cranes',
    'UID_TRUCKS_TYPE_SAR_TRUCK': 'SAR Trucks',
}

TRUCK_CATEGORY_ORDER = ['Scouts', 'Special Equipment', 'Road Work', 'Cargo', 'Logging', 'Cranes', 'SAR Trucks']
TRUCK_CONDITIONS = ('All', 'Normal', 'Rusty', 'Base')

# Lazy-loaded trucks data
_trucks_data = None


def _ensure_trucks_data_loaded():
    global _trucks_data
    if _trucks_data is None:
        try:
            _trucks_data = load_json(os.path.join('game_data', 'trucks.json'))
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            _trucks_data = {}
    return _trucks_data


def _get_trucks_data():
    return _ensure_trucks_data_loaded()


# These will trigger lazy load on first access
class _LazyTruckDict:
    def __init__(self, key):
        self._key = key
    def __getattr__(self, name):
        return getattr(_get_trucks_data().get(self._key, {}), name)
    def __getitem__(self, key):
        return _get_trucks_data().get(self._key, {}).get(key)
    def __iter__(self):
        return iter(_get_trucks_data().get(self._key, {}))
    def __len__(self):
        return len(_get_trucks_data().get(self._key, {}))
    def get(self, key, default=None):
        return _get_trucks_data().get(self._key, {}).get(key, default)
    def items(self):
        return _get_trucks_data().get(self._key, {}).items()
    def keys(self):
        return _get_trucks_data().get(self._key, {}).keys()
    def values(self):
        return _get_trucks_data().get(self._key, {}).values()


TRUCK_ID_TO_GAME_ID = _LazyTruckDict('game_ids')
TRUCK_ID_TO_DISPLAY_NAME = _LazyTruckDict('display_names')
_TRUCK_STATS = _LazyTruckDict('stats')

def get_trucks_image_dir():
    """Get the trucks images directory, checking writable AppData first, then _MEIPASS, then project root."""
    return resource_path(os.path.join('game_data', 'images', 'trucks'))

_TRUCK_ID_TO_CATEGORY = {}

def _ensure_truck_categories_loaded():
    global _TRUCK_ID_TO_CATEGORY
    if not _TRUCK_ID_TO_CATEGORY:
        for tid, tdata in _TRUCK_STATS.items():
            raw = tdata.get('chassisUiType', '')
            _TRUCK_ID_TO_CATEGORY[tid] = _TRUCK_TYPE_DISPLAY.get(raw, 'Special')
    return _TRUCK_ID_TO_CATEGORY


TRUCK_CATEGORIES = ['All'] + TRUCK_CATEGORY_ORDER

TRUCK_CATEGORY_ICONS = {
    'All': 'ui_request_all_icon',
    'Scouts': 'ui_veh_modules_scout',
    'Special Equipment': 'ui_veh_modules_resource',
    'Road Work': 'ui_truck_filter_tools_icon',
    'Cargo': 'ui_veh_modules_cargo_bed',
    'Logging': 'ui_truck_filter_harvesters_icon',
    'Cranes': 'ui_veh_modules_crane',
    'SAR Trucks': 'ui_truck_filter_rescue_icon',
}

CAPABILITY_ICONS = {
    'scout': 'ui_veh_modules_scout',
    'cargoBed': 'ui_veh_modules_cargo_bed',
    'crane': 'ui_veh_modules_crane',
    'dumpTipper': 'ui_veh_modules_dump_tipper',
    'grader': 'ui_veh_modules_grader',
    'grabber': 'ui_veh_modules_grabber',
    'quarry': 'ui_veh_modules_quarry',
    'equipmentTransporter': 'ui_veh_modules_transporter',
    'mulcher': 'ui_veh_modules_mulcher',
    'asphaltPaver': 'ui_veh_modules_asphalt_paver',
    'roller': 'ui_veh_modules_roller',
    'harvester': 'ui_veh_modules_harvester',
    'recoveryTarget': 'ui_recovery_icon',
    'bridgeLayer': 'ui_veh_modules_bridge_layer',
    'cableLayer': 'ui_veh_modules_cable_layer',
    'resourceStorageAccess': 'ui_veh_modules_resource',
    'sarTruck': 'ui_truck_filter_rescue_icon',
}

CAPABILITY_NAMES = {
    'scout': 'Scout',
    'cargoBed': 'Cargo Bed',
    'crane': 'Crane',
    'dumpTipper': 'Dump Tipper',
    'grader': 'Grader',
    'grabber': 'Grabber',
    'quarry': 'Quarry',
    'equipmentTransporter': 'Transporter',
    'mulcher': 'Mulcher',
    'asphaltPaver': 'Paver',
    'roller': 'Roller',
    'harvester': 'Harvester',
    'recoveryTarget': 'Recovery',
    'bridgeLayer': 'Bridge Layer',
    'cableLayer': 'Cable Layer',
    'resourceStorageAccess': 'Resource',
    'sarTruck': 'Rescue',
}

STAT_NAMES = {
    'tractionType': 'Stability',
    'speedType': 'Mobility',
    'handlingType': 'Capability',
    'weightType': 'Weight',
}

STAT_ICONS = {
    'tractionType': 'ui_garage_traction',
    'speedType': 'ui_garage_fuel_consumption',
    'handlingType': 'ui_garage_utility',
    'weightType': 'ui_garage_fuel',
}

_STAT_LEVEL_MAP = {
    'tractionType': {'BAD': 1, 'BAD_AVARAGE': 2, 'AVERAGE': 3, 'AVARAGE_GOOD': 4, 'GOOD': 5, '': 3},
    'speedType': {'SLOW': 1, 'SLOW_AVARAGE': 2, 'AVERAGE': 3, 'AVARAGE_FAST': 4, 'FAST': 5, '': 3},
    'handlingType': {'BAD': 1, 'BAD_AVARAGE': 2, 'AVARAGE': 3, 'AVARAGE_GOOD': 4, 'GOOD': 5, '': 3},
    'weightType': {'LIGHT': 1, 'LIGHT_AVARAGE': 2, 'AVARAGE': 3, 'AVARAGE_HEAVY': 4, 'HEAVY': 5, '': 3},
}

STAT_LEVEL_LABELS = {
    'tractionType': {1: 'Bad', 2: 'Below Avg.', 3: 'Average', 4: 'Above Avg.', 5: 'Good'},
    'speedType': {1: 'Slow', 2: 'Below Avg.', 3: 'Average', 4: 'Above Avg.', 5: 'Fast'},
    'handlingType': {1: 'Bad', 2: 'Below Avg.', 3: 'Average', 4: 'Above Avg.', 5: 'Good'},
    'weightType': {1: 'Light', 2: 'Below Avg.', 3: 'Average', 4: 'Above Avg.', 5: 'Heavy'},
}

def stat_bar_level(stat_field: str, enum_value: str) -> int:
    return _STAT_LEVEL_MAP.get(stat_field, {}).get(enum_value, 3)

DRIVETRAIN_FIELDS = ('lowGearType', 'awdType', 'diffLockType')

DRIVETRAIN_NAMES = {
    'awdType': 'AWD',
    'diffLockType': 'Diff. Lock',
    'lowGearType': 'Low Gear',
}

DRIVETRAIN_ICONS = {
    'awdType': 'ui_hud_drive_control_awd_icon',
    'diffLockType': 'ui_hud_drive_control_differential_icon',
    'lowGearType': 'ui_hud_drive_control_reduced_gear_icon',
}

DRIVETRAIN_VALUE_NAMES = {
    'awdType': {'NONE': 'None', 'ENGAGABLE': 'Adjustable', 'ALWAYS_ON': 'Always on'},
    'diffLockType': {'NONE': 'None', 'ENGAGABLE': 'Engagable', 'ALWAYS_ON': 'Always on'},
    'lowGearType': {'NONE': 'No Low Gear', 'ENGAGABLE': 'Engagable', 'ALWAYS_ON': 'Always On'},
}

def drivetrain_label(stat_field: str, enum_value: str) -> str:
    if not enum_value:
        return DRIVETRAIN_VALUE_NAMES.get(stat_field, {}).get('NONE', '')
    return DRIVETRAIN_VALUE_NAMES.get(stat_field, {}).get(enum_value, enum_value.replace('_', ' ').title())

_LIST_NAME_HINTS = (
    ('trailer_fridge', 'Fridge trailer'),
    ('trailer_fuel', 'Fuel trailer'),
    ('trailer_tent', 'Tent trailer'),
    ('trailer_cargo', 'Cargo trailer'),
    ('trailer_', 'Trailer'),
    ('cargo_main', 'Cargo'),
    ('crane_cargo', 'Cargo crane'),
    ('cargo_dozer', 'Dozer cargo'),
    ('personnel', 'Personnel'),
    ('utility', 'Utility'),
    ('gas_semitrailer', 'Fuel semi'),
    ('_ai', 'AI'),
)


def classify_truck(truck_id: str) -> str:
    result = _TRUCK_ID_TO_CATEGORY.get(truck_id)
    if result is not None:
        return result
    return 'Special'


def is_base_truck(truck_id: str) -> bool:
    return truck_id.startswith('base_')


def get_truck_rarity(truck_id: str) -> str:
    if is_base_truck(truck_id):
        return 'Base'
    tid = truck_id.lower()
    if '_old' in tid or tid.endswith('_mutt') or tid == 'don_71':
        return 'Rusty'
    return 'Normal'


def matches_truck_condition(truck_id: str, condition: str) -> bool:
    if condition == 'All':
        return get_truck_rarity(truck_id) != 'Base'
    return get_truck_rarity(truck_id) == condition


def _truck_id_hint(truck_id: str) -> str:
    tid = truck_id[5:] if truck_id.startswith('base_') else truck_id
    for needle, label in _LIST_NAME_HINTS:
        if needle in tid:
            return label
    if tid.endswith('_old'):
        return 'Rusty'
    return ''


def format_truck_list_name(truck_id: str, display_name: str) -> str:
    hint = _truck_id_hint(truck_id)
    if not hint:
        return display_name
    if hint.lower() in display_name.lower():
        return display_name
    return f'{display_name} ({hint})'


class TruckClassifier:

    @staticmethod
    def get_truck_type(truck_id: str, display_name: str) -> str:
        return classify_truck(truck_id)

    @staticmethod
    def get_truck_rarity(truck_id: str, display_name: str) -> str:
        return get_truck_rarity(truck_id)

    @staticmethod
    def get_truck_category(truck_id: str) -> str:
        return classify_truck(truck_id)


class TrucksData:

    def __init__(self):
        self.truck_data = TRUCK_ID_TO_DISPLAY_NAME
        self.classifier = TruckClassifier()
        self._display_cache: Dict[str, Optional[QPixmap]] = {}
        self._thumb_cache: Dict[tuple, QPixmap] = {}

    def get_display_name(self, truck_id: str) -> str:
        return self.truck_data.get(truck_id, truck_id)

    def get_all_trucks(self) -> Dict[str, str]:
        return self.truck_data.copy()

    def get_truck_image_path(self, truck_id: str) -> Optional[str]:
        if not truck_id:
            return None
        image_dirs = resource_dirs(os.path.join('game_data', 'images', 'trucks'))
        if not image_dirs:
            fallback = get_trucks_image_dir()
            if os.path.isdir(fallback):
                image_dirs = [fallback]
        game_id = TRUCK_ID_TO_GAME_ID.get(truck_id)
        for image_dir in image_dirs:
            for ext in ['.png', '.webp', '.jpg', '.jpeg']:
                path = os.path.join(image_dir, f'{truck_id}{ext}')
                if os.path.isfile(path):
                    return path
            if game_id:
                for ext in ['.png', '.webp', '.jpg', '.jpeg']:
                    path = os.path.join(image_dir, f'{game_id}{ext}')
                    if os.path.isfile(path):
                        return path
        tid_norm = truck_id.lower().replace('_', '')
        for image_dir in image_dirs:
            for fname in os.listdir(image_dir):
                fn_lower = fname.lower().replace('-', '_')
                ext = os.path.splitext(fn_lower)[1]
                if ext not in ('.png', '.webp', '.jpg', '.jpeg'):
                    continue
                name_part = os.path.splitext(fn_lower)[0]
                match_name = name_part
                for p in ['ui_veh_icon_', 'ui_veh_', 'ui_vehicle_', 'ui_']:
                    if match_name.startswith(p):
                        match_name = match_name[len(p):]
                        break
                name_norm = match_name.replace('_', '')
                if truck_id.lower() in name_part or name_part in truck_id.lower() or tid_norm in name_norm or (name_norm in tid_norm):
                    return os.path.join(image_dir, fname)
        return None

    def get_display_pixmap(self, truck_id: str) -> Optional[QPixmap]:
        if not truck_id:
            return None
        if truck_id in self._display_cache:
            return self._display_cache[truck_id]
        path = self.get_truck_image_path(truck_id)
        if not path:
            self._display_cache[truck_id] = None
            return None
        pix = QPixmap(path)
        self._display_cache[truck_id] = pix if not pix.isNull() else None
        return self._display_cache[truck_id]

    def get_truck_thumbnail(
        self,
        truck_id: str,
        width: int,
        height: int,
        *,
        locked: bool = False,
        lock_pixmap: Optional[QPixmap] = None,
    ) -> QPixmap:
        key = (truck_id, width, height, locked)
        cached = self._thumb_cache.get(key)
        if cached is not None:
            return cached
        pix = self.get_display_pixmap(truck_id)
        thumb = compose_icon_on_plate(
            pix if pix else QPixmap(),
            width,
            height,
            locked=locked,
            lock_pixmap=lock_pixmap,
        )
        self._thumb_cache[key] = thumb
        return thumb

    def get_truck_stats(self, truck_id: str) -> dict:
        display_name = self.get_display_name(truck_id)
        return {'id': truck_id, 'display_name': display_name, 'type': self.classifier.get_truck_type(truck_id, display_name), 'rarity': self.classifier.get_truck_rarity(truck_id, display_name), 'category': self.classifier.get_truck_category(truck_id), 'has_image': bool(self.get_truck_image_path(truck_id))}
