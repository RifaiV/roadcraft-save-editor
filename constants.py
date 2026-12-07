import json
import os

from utils import load_json

WINDOW_TITLE = 'RoadCraft Save Editor'
CONFIG_DIR_NAME = '.roadcraft_editor'
CONFIG_FILE_NAME = 'config.json'
IMAGES_DIR_NAME = 'images'
UI_IMAGES_DIR_NAME = 'ui'
SAVE_FILE_HEADER_LENGTH = 53
_VANILLA_BG_SAVE_VALUES = ['empty'] + [f'bg_{i:02d}' for i in range(1, 13)]
_VANILLA_LOGO_SAVE_VALUES = ['empty'] + [
    'arrow_01', 'axe_01', 'axe_02', 'barrel_01', 'binoculars_01', 'binoculars_02', 'car_01',
    'compas_01', 'compas_02', 'compas_03', 'concrete_01', 'cone_01', 'crane_01', 'crane_02',
    'desert_01', 'docked_01', 'dozer_01', 'drop_01', 'flame_01', 'forest_01', 'forest_02',
    'forest_03', 'hand_01', 'hel_01', 'jerrycan_01', 'key_01', 'mountains_01', 'radio_01',
    'roller_01', 'tools_01', 'tools_02', 'tow_01', 'truck_01', 'tunnel_01',
]


def _graffiti_save_keys_from_json(layers, layer_name):
    keys = []
    for item in layers.get(layer_name, {}).get('items', []):
        save_key = item.get('save_key', '')
        texture = item.get('textureName', '')
        if not save_key or save_key.lower() in ('empty', '') or not texture or texture == 'empty':
            continue
        keys.append(save_key)
    return keys


def _load_logo_bg_save_values():
    """Logo/BG picker keys from game_data graffiti_layers (includes custom mods)."""
    try:
        data = load_json(os.path.join('game_data', 'game_data.json'))
        layers = data.get('graffiti_layers', {})
        logos = ['empty'] + _graffiti_save_keys_from_json(layers, 'LAYER_1')
        bgs = ['empty'] + _graffiti_save_keys_from_json(layers, 'LAYER_0')
        if len(logos) > 1 and len(bgs) > 1:
            return logos, bgs
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        pass
    return list(_VANILLA_LOGO_SAVE_VALUES), list(_VANILLA_BG_SAVE_VALUES)


# Lazy-loaded logo/bg save values
_LOGO_BG_SAVE_VALUES = None


def _ensure_logo_bg_save_values_loaded():
    global _LOGO_BG_SAVE_VALUES
    if _LOGO_BG_SAVE_VALUES is None:
        _LOGO_BG_SAVE_VALUES = _load_logo_bg_save_values()
    return _LOGO_BG_SAVE_VALUES


def LOGO_SAVE_VALUES():
    return _ensure_logo_bg_save_values_loaded()[0]


def BG_SAVE_VALUES():
    return _ensure_logo_bg_save_values_loaded()[1]


def LOGO_SAVE_INDEX():
    return {v: i for i, v in enumerate(LOGO_SAVE_VALUES())}


def BG_SAVE_INDEX():
    return {v: i for i, v in enumerate(BG_SAVE_VALUES())}
BACKUP_FILE_PATTERN = 'CompleteSave_backup_{timestamp}.bak'
BACKUP_MAPS_SUFFIX = '_maps'
BACKUP_MAX_COUNT = 5
STATUS_READY = 'Ready — Open a CompleteSave file to begin.'
STATUS_SAVE_SUCCESS = 'Changes saved successfully.'
STATUS_SAVE_FAIL = 'Save failed — {error}'
STATUS_LOAD_SUCCESS = 'Save file loaded successfully.'
STATUS_LOAD_FAIL = 'Load failed — {error}'
LABEL_MONEY = 'Money'
LABEL_XP = 'Experience'
LABEL_COMPANY_NAME = 'Company Name'
LABEL_AUTO_BACKUP = 'Auto-create backups when saving'
LABEL_MAX_BACKUPS = 'Max backups'
LABEL_BACKUP_FOLDER = 'Backup folder'
LABEL_BACKUP_FOLDER_DESC = 'Backups use the loaded save file folder by default. Browse to choose a different location.'
PLACEHOLDER_BACKUP_FOLDER = 'Same folder as save file'
BUTTON_BROWSE_FOLDER = 'Browse…'
BUTTON_USE_DEFAULT_FOLDER = 'Use save folder'
SETTINGS_PAGE_TITLE = 'Settings'
SETTINGS_PAGE_SUBTITLE = 'Configure backups and editor preferences.'
PROFILE_PAGE_TITLE = 'Profile'
PROFILE_PAGE_SUBTITLE = 'Edit company details, logo, livery, and player stats.'
DIFFICULTY_PAGE_TITLE = 'Difficulty'
DIFFICULTY_PAGE_SUBTITLE = 'Choose a preset or tweak individual settings.'
LABEL_BACKUP_MANAGER = 'Backup manager'
LABEL_BACKUP_MANAGER_DESC = 'View, restore, or delete backups for the loaded save file.'
LABEL_ABOUT_CONTENT = "<b>RoadCraft Save Editor</b> - a tool for editing RoadCraft save files.<br><br><b>GitHub:</b> <a href='https://github.com/RifaiV/roadcraft-save-editor' style='color:#FFCC00;'>https://github.com/RifaiV/roadcraft-save-editor</a><br><br>Unlock trucks, edit stats, modify maps, and manage resources.<br><br>Not affiliated with Saber Interactive. Use at your own risk."
BUTTON_OPEN_SAVE_FILE = 'Open Save File'
BUTTON_SAVE_CHANGES = 'Save Changes'
DIALOG_WARNING_TITLE = 'Warning'
DIALOG_CONFIRM_TITLE = 'Confirm'
DIALOG_ERROR_TITLE = 'Error'
DIALOG_LOADING_TITLE = 'Loading Save'
DIALOG_SELECT_SAVE_TITLE = 'Select CompleteSave file'
DIALOG_SAVING_CHANGES_TITLE = 'Saving'
DIALOG_SELECT_SAVE_FILTER = 'CompleteSave files (CompleteSave);;All files (*)'
DIALOG_LOADING_READING = 'Reading file...'
DIALOG_LOADING_PARSING = 'Parsing data...'
DIALOG_LOADING_VALIDATING = 'Validating...'
DIALOG_LOADING_COMPLETE = 'Done.'
DIALOG_SAVING_CHANGES_MESSAGE = 'Writing save file...'
DIALOG_SAVE_PROGRESS = 'Encoding...'
DIALOG_SAVE_COMPLETE = 'Saved.'
ERROR_SELECT_SAVE_FILE = 'Select a CompleteSave file first.'
ERROR_DECOMPRESS_SAVE = 'Could not decompress save data.'
ERROR_LOAD_SAVE = 'Failed to load save — {error}'
ERROR_MISSING_ORIGINAL_FILE_OR_PATH = 'No file loaded. Reopen the save file.'
ERROR_SAVE_CHANGES = 'Save failed — {error}'
WARNING_MISSING_SSLVALUE = 'SslValue block missing from save.'
WARNING_MISSING_FIELD = 'Missing field — {field}'
WARNING_MONEY_NOT_NUMERIC = 'Money is not numeric.'
WARNING_XP_NOT_NUMERIC = 'XP is not numeric.'
WARNING_LOCKED_TRUCKS_NOT_LIST = 'lockedTrucks is not a list.'
WARNING_UNLOCKED_TRUCKS_NOT_DICT = 'unlockedTrucks is not a dict.'
WARNING_DECOMPRESSED_SIZE_MISMATCH = 'Decompressed size mismatch ({actual} vs {expected}).'
WARNING_COMPRESSED_SIZE_MISMATCH = 'Compressed size mismatch ({actual} vs {expected}).'
WARNING_MD5_MISMATCH = 'Save file MD5 checksum does not match stored value — file may be corrupted.'
CONFIRM_SAVE_DAMAGED = ('This save failed its integrity check when it was loaded:\n\n{details}\n\n'
                        'Saving writes a new checksum and hides the damage from the game. Save anyway?')
CONFIRM_GAME_RUNNING = ('RoadCraft is running. It may overwrite your changes when it saves or exits. '
                        'Close the game first. Continue anyway?')
DIALOG_LOADING_MESSAGE = 'Loading save file...'
PLACEHOLDER_COMPANY = 'Company name'
STATUS_ALL_TRUCKS_UNLOCKED = 'All trucks unlocked.'
STATUS_ALL_TRUCKS_LOCKED = 'All trucks locked.'
STATUS_UNSAVED = 'Unsaved changes.'
TAB_TRUCKS = 'Trucks'
TAB_HOME = 'Home'
TAB_MAPS = 'Maps'
TAB_DIFFICULTY = 'Difficulty'
TAB_CUSTOMIZATION = 'Profile'
TAB_SETTINGS = 'Settings'
HARDMODE_OPTIONS_KEY = 'hardmodeOptions'

# Real difficulty level enum (from game's HardModeOptionDifficulty):
# 0 VERY_EASY = "Trivial"
# 1 EASY = "Easy"
# 2 NORMAL = "Normal"
# 3 HARD = "Tough"
# 4 VERY_HARD = "Hard"
# 5 IMPOSSIBLE = "Impossible"
_DIFFICULTY_LEVEL_NAMES = [('Trivial', 0), ('Easy', 1), ('Normal', 2), ('Tough', 3), ('Hard', 4), ('Impossible', 5)]

# Per-option allowed levels (from auto_hard_mode_settings.sso):
# quarryZones: VERY_EASY, NORMAL, HARD, VERY_HARD
# bridges: EASY, NORMAL, HARD
# vehicleCost: VERY_EASY, EASY, NORMAL, HARD, VERY_HARD
# fuelCost: EASY, NORMAL, HARD
# recovery: NORMAL, HARD, VERY_HARD, IMPOSSIBLE
# concreteConsumption: NORMAL, HARD, VERY_HARD, IMPOSSIBLE
# objectiveReward (Economy): EASY, NORMAL, HARD (from level library)
_DIFF_QUARRY = [('Trivial', 0), ('Normal', 2), ('Tough', 3), ('Hard', 4)]
_DIFF_BRIDGES = [('Easy', 1), ('Normal', 2), ('Tough', 3)]
_DIFF_VEHICLE_COST = [('Trivial', 0), ('Easy', 1), ('Normal', 2), ('Tough', 3), ('Hard', 4)]
_DIFF_FUEL_COST = [('Easy', 1), ('Normal', 2), ('Tough', 3)]
_DIFF_RECOVERY = [('Normal', 2), ('Tough', 3), ('Hard', 4), ('Impossible', 5)]
_DIFF_CONCRETE = [('Normal', 2), ('Tough', 3), ('Hard', 4), ('Impossible', 5)]
_DIFF_ECONOMY = [('Easy', 1), ('Normal', 2), ('Tough', 3)]

DIFFICULTY_BOOL_SETTINGS = [
    ('fuel', 'Fuel', 'Trucks consume fuel.', False),
    ('realisticConvoys', 'Fewer Convoys', 'Half as many convoys with double rewards per trip.', False),
    ('convoyTerrainDeformationEnable', 'Convoy Difficulty', 'AI convoys deform terrain over time, requiring route maintenance.', False),
]

DIFFICULTY_STEPPER_SETTINGS = {
    'bridges': ('Bridge Costs', _DIFF_BRIDGES),
    'fuelCost': ('Fuel Cost', _DIFF_FUEL_COST),
    'recovery': ('Recovery Rules', _DIFF_RECOVERY),
    'vehicleCost': ('Vehicle Cost', _DIFF_VEHICLE_COST),
    'objectiveReward': ('Economic Modifiers', _DIFF_ECONOMY),
    'quarryZones': ('Quarry Zone Size', _DIFF_QUARRY),
    'concreteConsumption': ('Concrete Consumption', _DIFF_CONCRETE),
}

DIFFICULTY_SETTING_ICONS = {
    'fuel': 'ui_fuel_station',
    'realisticConvoys': 'ui_point_on_map_icon',
    'convoyTerrainDeformationEnable': 'ui_convoy_icon',
    'fuelCost': 'ui_fuel_cost_icon',
    'vehicleCost': 'ui_vehicle_cost_icon',
    'objectiveReward': 'ui_main_menu_currency_icon',
    'recovery': 'ui_recovery_coin_icon',
    'bridges': 'ui_maplayers_bridge_straight_icon',
    'quarryZones': 'ui_icon_maplayers_quarry',
    'concreteConsumption': 'ui_veh_modules_quarry',
}

# Preset values matching real game difficulty presets
# Normal: all at Normal (2) except bools off
# Trivial: fuel off, all steppers at VERY_EASY (0) where available, else lowest
# Easy: fuel on, steppers at EASY (1) where available, else lowest
# Tough: fuel on, convoy difficulty on, steppers at HARD (3) where available
# Hard: fuel on, both convoy toggles on, steppers at HARD (3) or VERY_HARD (4)
# Impossible: fuel on, both convoy toggles on, steppers at VERY_HARD (4) or IMPOSSIBLE (5)
DIFFICULTY_PRESETS = {
    'Normal': {
        'fuel': False, 'realisticConvoys': False, 'convoyTerrainDeformationEnable': False,
        'fuelCost': 2, 'recovery': 2, 'vehicleCost': 2, 'objectiveReward': 2,
        'quarryZones': 2, 'bridges': 2, 'concreteConsumption': 2
    },
    'Trivial': {
        'fuel': False, 'realisticConvoys': False, 'convoyTerrainDeformationEnable': False,
        'fuelCost': 1, 'recovery': 2, 'vehicleCost': 0, 'objectiveReward': 1,
        'quarryZones': 0, 'bridges': 1, 'concreteConsumption': 2
    },
    'Easy': {
        'fuel': True, 'realisticConvoys': False, 'convoyTerrainDeformationEnable': False,
        'fuelCost': 1, 'recovery': 2, 'vehicleCost': 1, 'objectiveReward': 1,
        'quarryZones': 2, 'bridges': 1, 'concreteConsumption': 2
    },
    'Tough': {
        'fuel': True, 'realisticConvoys': True, 'convoyTerrainDeformationEnable': False,
        'fuelCost': 3, 'recovery': 3, 'vehicleCost': 3, 'objectiveReward': 3,
        'quarryZones': 3, 'bridges': 3, 'concreteConsumption': 3
    },
    'Hard': {
        'fuel': True, 'realisticConvoys': True, 'convoyTerrainDeformationEnable': True,
        'fuelCost': 3, 'recovery': 4, 'vehicleCost': 4, 'objectiveReward': 3,
        'quarryZones': 4, 'bridges': 3, 'concreteConsumption': 4
    },
    'Impossible': {
        'fuel': True, 'realisticConvoys': True, 'convoyTerrainDeformationEnable': True,
        'fuelCost': 3, 'recovery': 5, 'vehicleCost': 4, 'objectiveReward': 3,
        'quarryZones': 4, 'bridges': 3, 'concreteConsumption': 5
    },
}
_STEAM_PATTERNS = [os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'Saber', 'RoadCraftGame', 'storage', 'steam', 'user')]
_EPIC_PATTERNS = [os.path.join(os.getenv('LOCALAPPDATA', ''), 'Saber', 'RoadCraftGame', 'storage', 'epic', 'user')]

def _find_ms_store_root():
    # detect_save_files() expects <root>\<user>\Main\save\SLOT_n, so return the folder that
    # CONTAINS the user folder. Xbox app (wgs) containers normally store hashed file names
    # instead of Main\save folders; in that case nothing is found and '' is returned.
    packages = os.path.join(os.getenv('LOCALAPPDATA', ''), 'Packages')
    if not os.path.isdir(packages):
        return ''
    for folder in os.listdir(packages):
        lower = folder.lower()
        if 'roadcraft' in lower or ('saber' in lower and 'road' in lower):
            wgs = os.path.join(packages, folder, 'SystemAppData', 'wgs')
            if not os.path.isdir(wgs):
                continue
            if _find_root([wgs]):
                return wgs
            for root, dirs, _ in os.walk(wgs):
                if 'Main' in dirs and os.path.isdir(os.path.join(root, 'Main', 'save')):
                    return os.path.dirname(root)
    return ''

def _find_root(paths):
    for p in paths:
        if not p or not os.path.isdir(p):
            continue
        for d in os.listdir(p):
            if os.path.isdir(os.path.join(p, d, 'Main', 'save')):
                return p
    return ''

def _detect_game_save_root():
    root = _find_root(_STEAM_PATTERNS)
    if root:
        return root
    root = _find_root(_EPIC_PATTERNS)
    if root:
        return root
    return _find_ms_store_root()

def detect_save_files():
    root = get_roadcraft_save_root()
    if not root:
        return {}
    users = {}
    for user_folder in os.listdir(root):
        save_dir = os.path.join(root, user_folder, 'Main', 'save')
        if os.path.isdir(save_dir):
            slots = sorted([f for f in os.listdir(save_dir) if f.startswith('SLOT_')])
            if slots:
                users[user_folder] = slots
    return users
_SAVE_ROOT_CACHE = None

def get_roadcraft_save_root():
    global _SAVE_ROOT_CACHE
    if _SAVE_ROOT_CACHE is None:
        _SAVE_ROOT_CACHE = _detect_game_save_root()
    return _SAVE_ROOT_CACHE

def get_roadcraft_save_path():
    root = get_roadcraft_save_root()
    if root:
        return root
    return os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'Saber', 'RoadCraftGame', 'storage', 'steam', 'user')
ROADCRAFT_SAVE_PATH = get_roadcraft_save_path()


def _graffiti_texture_maps(layers):
    logo_tex = {}
    for item in layers.get('LAYER_1', {}).get('items', []):
        save_key = item.get('save_key', '')
        texture_name = item.get('textureName', '')
        if save_key and save_key != 'Empty' and texture_name:
            logo_tex[save_key] = texture_name
    bg_tex = {}
    for item in layers.get('LAYER_0', {}).get('items', []):
        save_key = item.get('save_key', '')
        texture_name = item.get('textureName', '')
        if save_key == 'Empty':
            bg_tex['empty'] = texture_name or 'none'
        elif save_key and texture_name:
            bg_tex[save_key] = texture_name
    return logo_tex, bg_tex


def _material_details_from_json(raw_materials, order):
    details = {}
    for key in order:
        mat = raw_materials.get(key, {})
        color = mat.get('color', {})
        details[key] = {
            'icon': mat.get('uiLiveryIconKey', ''),
            'rgba': (
                color.get('r', 0),
                color.get('g', 0),
                color.get('b', 0),
                color.get('a', 255),
            ),
            'materialName': mat.get('materialName', ''),
            'isLivery': bool(mat.get('isLivery')),
            'isLogo': bool(mat.get('isLogo')),
            'isBlockedByPROS': bool(mat.get('isBlockedByPROS')),
        }
    return details


def _load_maps():
    try:
        data = load_json(os.path.join('game_data', 'maps.json'))
        return [(item['id'], item['display_name']) for item in data.get('maps', [])]
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return []


def _load_customization():
    try:
        data = load_json(os.path.join('game_data', 'game_data.json'))
        order = data.get('material_name_order') or list(data.get('materials', {}).keys())
        details = _material_details_from_json(data.get('materials', {}), order)
        logo_tex, bg_tex = _graffiti_texture_maps(data.get('graffiti_layers', {}))
        livery_keys = [key for key in order if details[key]['isLivery']]
        livery_icon_map = {}
        for key in livery_keys:
            icon = details[key]['icon']
            if icon:
                livery_icon_map[f'{icon}.png'] = key
        logo_color_keys = [key for key in order if details[key]['isLogo']]
        base_color_keys = [
            key for key in order
            if not details[key]['isLivery'] and not details[key]['isLogo']
        ]
        return order, details, logo_tex, bg_tex, livery_keys, livery_icon_map, logo_color_keys, base_color_keys
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return [], {}, {}, {}, [], {}, [], []


def _load_resources():
    try:
        data = load_json(os.path.join('game_data', 'resources.json'))
        service = data.get('service_tokens', {})
        resources = data.get('resources', [])
        labels = [item['label'] for item in resources]
        maxes = [item['max'] for item in resources]
        indices = [item['save_index'] for item in resources]
        textures = {'service_tokens': service.get('texture', 'ui_resourses_recovery_icon')}
        for item in resources:
            textures[item['save_index']] = item['texture']
        return service.get('label', 'Service Tokens'), labels, maxes, indices, textures
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return 'Service Tokens', [], [], [], {'service_tokens': 'ui_resourses_recovery_icon'}


# Lazy-loaded constants - accessed via functions
_LEVELS_KNOWN = None
_RESOURCE_DATA = None
_CUSTOMIZATION_DATA = None


def _ensure_levels_loaded():
    global _LEVELS_KNOWN
    if _LEVELS_KNOWN is None:
        _LEVELS_KNOWN = _load_maps()
    return _LEVELS_KNOWN


def _ensure_resources_loaded():
    global _RESOURCE_DATA
    if _RESOURCE_DATA is None:
        _RESOURCE_DATA = _load_resources()
    return _RESOURCE_DATA


def _ensure_customization_loaded():
    global _CUSTOMIZATION_DATA
    if _CUSTOMIZATION_DATA is None:
        _CUSTOMIZATION_DATA = _load_customization()
    return _CUSTOMIZATION_DATA


# For backward compatibility - these will trigger lazy load on first access
class _LazyLevelsKnown:
    def __iter__(self):
        return iter(_ensure_levels_loaded())
    def __len__(self):
        return len(_ensure_levels_loaded())
    def __getitem__(self, idx):
        return _ensure_levels_loaded()[idx]

LEVELS_KNOWN = _LazyLevelsKnown()


# Functions instead of @property (module-level properties don't work)
def LABEL_FUEL():
    return _ensure_resources_loaded()[0]

def RESOURCE_LABELS():
    return _ensure_resources_loaded()[1]

def RESOURCE_MAXES():
    return _ensure_resources_loaded()[2]

def RESOURCE_SAVE_INDICES():
    return _ensure_resources_loaded()[3]

def RESOURCE_TEXTURES():
    return _ensure_resources_loaded()[4]


def MATERIAL_ORDER():
    return _ensure_customization_loaded()[0]

def MATERIAL_DETAILS():
    return _ensure_customization_loaded()[1]

def LOGO_GRAFFITI_TEX():
    return _ensure_customization_loaded()[2]

def BG_GRAFFITI_TEX():
    return _ensure_customization_loaded()[3]

def LIVERY_MATERIAL_KEYS():
    return _ensure_customization_loaded()[4]

def LIVERY_ICON_TO_MATERIAL():
    return _ensure_customization_loaded()[5]

def LOGO_COLOR_MATERIAL_KEYS():
    return _ensure_customization_loaded()[6]

def BASE_COLOR_MATERIAL_KEYS():
    return _ensure_customization_loaded()[7]


def resource_icon_path(key):
    texture = RESOURCE_TEXTURES().get(key)
    if not texture:
        return ''
    return os.path.join('game_data', IMAGES_DIR_NAME, 'resources', f'{texture}.png')


def _load_building_icon_lookup():
    path = os.path.join('game_data', 'building_icons.json')
    try:
        data = load_json(path)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return {}, 'ui_building_ghost_108x108'
    return (
        data.get('lib_icons') or {},
        data.get('fallback') or 'ui_building_ghost_108x108',
    )


BUILDING_LIB_ICONS, BUILDING_ICON_FALLBACK = _load_building_icon_lookup()


def building_icon_path(lib_name='', texture=None):
    tex = texture or BUILDING_LIB_ICONS.get(lib_name) or BUILDING_ICON_FALLBACK
    return os.path.join('game_data', IMAGES_DIR_NAME, 'buildings', f'{tex}.png')


def logo_asset_filename(save_key):
    if save_key == 'empty':
        return None
    texture_name = LOGO_GRAFFITI_TEX().get(save_key)
    if not texture_name:
        return None
    return f'ui_logos_{texture_name}.png'


def bg_asset_filename(save_key):
    if save_key == 'empty':
        return 'ui_customization_logo_bg_none.png'
    texture_name = BG_GRAFFITI_TEX().get(save_key)
    if not texture_name:
        return None
    return f'ui_logos_{texture_name}.png'
