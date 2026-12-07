"""Save Editor UI panels.

Formerly one 4,200-line panels.py. The modules below hold the same code; every name
is re-exported here so ``from panels import X`` keeps working.

  panels.common         Shared widgets and helpers: icons, settings rows, progress panel, scroll areas, toggles.
  panels.settings       Difficulty, Settings and Backups tabs.
  panels.objectives     Map objectives editor dialog, category tiles, section headers and rows.
  panels.maps           Maps tab and its building strip.
  panels.trucks         Trucks tab: details panel and stat bars.
  panels.customization_art Company logo / livery images: load, tint and compose the preview pixmaps.
  panels.home           Home tab: detected save slots and save summary.
  panels.customization  Profile tab: company name, money/XP, career stats, logo and livery pickers.
"""
from panels.common import (  # noqa: F401
    _APP_ROOT,
    _pixmap_cache,
    _ui_icon_pixmap,
    _settings_row,
    _settings_block,
    _build_tab_page_header,
    _clamp_spin_value,
    InlineProgressPanel,
    ScalableImageLabel,
    BasePanel,
    ToggleSwitch,
    _EditorTabMixin,
    FlowLayout,
    _profile_cell_size,
    ScrollTrack,
    HorizontalScrollArea,
    _load_ui_svg_icon,
    _hex_to_rgb,
    ListScrollArea,
    ListScrollPanel,
    ScrollPanel,
    ProfileGridScrollPanel,
    _make_level_combo,
    clear_layout,
)
from panels.settings import (  # noqa: F401
    DifficultyPanel,
    SettingsPanel,
    BackupsPanel,
)
from panels.objectives import (  # noqa: F401
    _OBJECTIVE_CATEGORY_META,
    _OBJECTIVE_SECTION_ORDER,
    _SECTION_HEADER_LABELS,
    _SECTION_HEADER_COLORS,
    _DIALOG_FILTER_LABELS,
    _DIALOG_FILTERS,
    _section_header_icons,
    _available_dialog_filters,
    _objective_matches_filter,
    ObjectiveCategoryTile,
    ObjectiveSectionHeader,
    ObjectivesEditorDialog,
    ObjectiveRow,
)
from panels.maps import (  # noqa: F401
    MapsPanel,
    BUILDING_STRIP_TILE_WIDTH,
    BUILDING_STRIP_TILE_HEIGHT,
    BUILDING_STRIP_ICON_SIZE,
    BUILDING_STRIP_TRACK_HEIGHT,
    BuildingsScrollPanel,
    BuildingIconLabel,
    BuildingTile,
)
from panels.trucks import (  # noqa: F401
    StatBarWidget,
    TrucksPanel,
)
from panels.customization_art import (  # noqa: F401
    _tint_pixmap,
    _customization_dir,
    _load_customization_pixmap,
    _LOGO_FILES,
    _LOGO_NAMES,
    _BG_FILES,
    _BG_NAMES,
    _logo_color_rgba,
    compose_company_logo_pixmap,
    compose_livery_pixmap,
    customization_preview_from_save,
)
from panels.home import (  # noqa: F401
    HomePanel,
)
from panels.customization import (  # noqa: F401
    _BaseColorGrid,
    _ColorSwatchButton,
    _ColorPickerRow,
    _SvgGridWidget,
    CustomizationPanel,
)
