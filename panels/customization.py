"""Profile tab: company name, money/XP, career stats, logo and livery pickers.

Part of the panels package (split from the former panels.py; code unchanged)."""
import os
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout, QPushButton, QSpinBox, QDoubleSpinBox, QFrame, QSizePolicy, QGridLayout, QScrollArea, QWidget
from PyQt6.QtGui import QColor, QPixmap, QPainter, QImage, QIcon, QPen
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from style import StyleManager
from constants import LABEL_MONEY, LABEL_XP, LABEL_COMPANY_NAME, PLACEHOLDER_COMPANY, PROFILE_PAGE_TITLE, PROFILE_PAGE_SUBTITLE, IMAGES_DIR_NAME, BASE_COLOR_MATERIAL_KEYS, LIVERY_ICON_TO_MATERIAL, LIVERY_MATERIAL_KEYS, LOGO_COLOR_MATERIAL_KEYS, MATERIAL_DETAILS
from constants import LIVERY_MATERIAL_KEYS as _LIVERY_MATERIAL_KEYS, BASE_COLOR_MATERIAL_KEYS as _BASE_COLOR_MATERIAL_KEYS, LOGO_COLOR_MATERIAL_KEYS as _LOGO_COLOR_MATERIAL_KEYS, MATERIAL_DETAILS as _MATERIAL_DETAILS, LIVERY_ICON_TO_MATERIAL as _LIVERY_ICON_TO_MATERIAL
from utils import resource_path
from lib.save_stats import (
    ROOT_INT_STATS,
    ROOT_FLOAT_STATS,
    PROFILE_INT_STATS,
    read_career_stats,
    game_time_unit,
    game_time_to_display,
    game_time_from_display,
    game_time_field_label,
    game_time_likely_stale,
    game_time_tooltip,
)
from panels.common import (
    BasePanel,
    FlowLayout,
    ProfileGridScrollPanel,
    ScrollPanel,
    _APP_ROOT,
    _EditorTabMixin,
    _build_tab_page_header,
    _clamp_spin_value,
    _profile_cell_size,
)
from panels.customization_art import (
    _BG_FILES,
    _BG_NAMES,
    _LOGO_FILES,
    _LOGO_NAMES,
    _load_customization_pixmap,
    _tint_pixmap,
    compose_company_logo_pixmap,
    compose_livery_pixmap,
)
from panels.home import (
    HomePanel,
)


class _BaseColorGrid(QWidget):
    selected = pyqtSignal(str)
    _SWATCH = 40
    _BASE_COLS = 14
    _LIVERY_COLS = 10

    def __init__(self, base_colors, livery_color_map, parent=None, swatch=None, base_cols=None, livery_cols=None):
        super().__init__(parent)
        self._SWATCH = swatch if swatch is not None else self._SWATCH
        self._BASE_COLS = base_cols if base_cols is not None else self._BASE_COLS
        self._LIVERY_COLS = livery_cols if livery_cols is not None else self._LIVERY_COLS
        self._base_colors = base_colors
        self._livery_color_map = livery_color_map
        self._selected_key = None
        self._buttons = {}
        self._mutex = False
        self.setStyleSheet('background: transparent; border: none;')
        self._layout = QGridLayout(self)
        self._layout.setSpacing(6)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._livery_img_dir = resource_path(os.path.join('game_data', 'images', 'liveries'))
        self._reflow_width = 0
        self._btn_pad = StyleManager.PROFILE_ICON_BTN_PAD
        btn_style = StyleManager.get_style('profile_icon_button')
        col = 0
        row = 0
        cols = self._BASE_COLS
        for mat_key, rgba, name in self._base_colors:
            btn = self._make_color_button(mat_key, rgba, name, btn_style)
            self._layout.addWidget(btn, row, col)
            self._buttons[mat_key] = btn
            col += 1
            if col >= cols:
                col = 0
                row += 1
        for fname, mat_key in sorted(_LIVERY_ICON_TO_MATERIAL().items(), key=lambda x: x[1]):
            if col >= cols:
                col = 0
                row += 1
            btn = self._make_livery_button(fname, mat_key, btn_style)
            self._layout.addWidget(btn, row, col)
            self._buttons[mat_key] = btn
            col += 1

    def _button_outer(self):
        return StyleManager.profile_tile_outer(self._SWATCH)

    def _tile_icon(self):
        return StyleManager.profile_tile_icon(self._SWATCH)

    def _make_color_button(self, mat_key, rgba, name, btn_style=None):
        r, g, b, a = rgba
        outer = self._button_outer()
        icon = self._tile_icon()
        btn = QPushButton()
        btn.setFixedSize(outer, outer)
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(name or mat_key)
        pm = QPixmap(icon, icon)
        pm.fill(QColor(r, g, b))
        btn.setIcon(QIcon(pm))
        btn.setIconSize(QSize(icon, icon))
        btn.setStyleSheet(btn_style or StyleManager.get_style('profile_icon_button'))
        btn.clicked.connect(lambda checked, k=mat_key: self._on_click(k))
        return btn

    def _make_livery_button(self, fname, mat_key, btn_style=None):
        outer = self._button_outer()
        icon = self._tile_icon()
        btn = QPushButton()
        btn.setFixedSize(outer, outer)
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(mat_key)
        path = resource_path(os.path.join('game_data', 'images', 'liveries', fname))
        if os.path.exists(path):
            img = QImage(path)
            if not img.isNull():
                pm = QPixmap.fromImage(img).scaled(
                    icon, icon, Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                btn.setIcon(QIcon(pm))
                btn.setIconSize(QSize(icon, icon))
        btn.setStyleSheet(btn_style or StyleManager.get_style('profile_icon_button'))
        btn.clicked.connect(lambda checked, k=mat_key: self._on_click(k))
        return btn

    def reflow_to_width(self, width):
        if width <= 0:
            return
        cell = _profile_cell_size(width, self._BASE_COLS)
        if width == self._reflow_width and cell == self._SWATCH:
            return
        self._reflow_width = width
        if cell != self._SWATCH:
            self._SWATCH = cell
            for mat_key, rgba, name in self._base_colors:
                btn = self._buttons.get(mat_key)
                if btn:
                    self._update_color_button(btn, mat_key, rgba, name)
            for fname, mat_key in sorted(_LIVERY_ICON_TO_MATERIAL().items(), key=lambda x: x[1]):
                btn = self._buttons.get(mat_key)
                if btn:
                    self._update_livery_button(btn, fname, mat_key)
        self.setFixedWidth(width)
        self.adjustSize()

    def _update_color_button(self, btn, mat_key, rgba, name):
        r, g, b, a = rgba
        outer = self._button_outer()
        icon = self._tile_icon()
        btn.setFixedSize(outer, outer)
        pm = QPixmap(icon, icon)
        pm.fill(QColor(r, g, b))
        btn.setIcon(QIcon(pm))
        btn.setIconSize(QSize(icon, icon))

    def _update_livery_button(self, btn, fname, mat_key):
        outer = self._button_outer()
        icon = self._tile_icon()
        btn.setFixedSize(outer, outer)
        path = resource_path(os.path.join('game_data', 'images', 'liveries', fname))
        if os.path.exists(path):
            img = QImage(path)
            if not img.isNull():
                pm = QPixmap.fromImage(img).scaled(
                    icon, icon, Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                btn.setIcon(QIcon(pm))
                btn.setIconSize(QSize(icon, icon))

    def _on_click(self, mat_key):
        if self._mutex:
            return
        self._mutex = True
        for k, w in self._buttons.items():
            w.setChecked(k == mat_key)
        self._mutex = False
        self._selected_key = mat_key
        self.selected.emit(mat_key)

    def set_selected(self, mat_key):
        if mat_key not in self._buttons:
            return
        self._selected_key = mat_key
        for k, w in self._buttons.items():
            w.setChecked(k == mat_key)

    def clear_selection(self):
        self._selected_key = None
        for w in self._buttons.values():
            w.setChecked(False)


class _ColorSwatchButton(QPushButton):

    def __init__(self, rgba, size, tooltip='', parent=None):
        super().__init__(parent)
        r, g, b = rgba[:3]
        a = rgba[3] if len(rgba) > 3 else 255
        self._color = QColor(r, g, b, a)
        self.setFixedSize(size, size)
        self.setCheckable(True)
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setStyleSheet('border: none; background: transparent; padding: 0; margin: 0;')
        self.toggled.connect(lambda _: self.update())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        radius = 4
        if self.isChecked():
            rect = self.rect().adjusted(2, 2, -2, -2)
            p.setPen(QPen(QColor(StyleManager.DARK_THEME['accent']), 2))
        elif self.underMouse():
            rect = self.rect().adjusted(1, 1, -1, -1)
            p.setPen(QPen(QColor('#888888'), 1))
        else:
            rect = self.rect().adjusted(1, 1, -1, -1)
            p.setPen(QPen(QColor(StyleManager.DARK_THEME['border']), 1))
        p.setBrush(self._color)
        p.drawRoundedRect(rect, radius, radius)
        p.end()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()


class _ColorPickerRow(QFrame):
    selected = pyqtSignal(int)

    def __init__(self, colors=None, parent=None, swatch_size=None):
        super().__init__(parent)
        self._colors = colors or []
        self._selected_index = -1
        self._buttons = {}
        self._size = swatch_size or StyleManager.PROFILE_COLOR_SWATCH_SIZE
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet('background: transparent; border: none;')
        self._layout = FlowLayout(self, margin=0, h_spacing=StyleManager.PROFILE_COLOR_SWATCH_H_SPACING, v_spacing=StyleManager.PROFILE_COLOR_SWATCH_V_SPACING)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        for i, (mat_key, rgba) in enumerate(self._colors):
            btn = _ColorSwatchButton(rgba, self._size, mat_key)
            btn.clicked.connect(lambda checked, idx=i: self._on_click(idx))
            self._layout.addWidget(btn)
            self._buttons[i] = btn
        self._sync_height()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        if width <= 0:
            return StyleManager.PROFILE_COLOR_PICKER_SLOT
        return self._layout.heightForWidth(width)

    def _sync_height(self):
        w = max(1, self.width())
        h = self._layout.heightForWidth(w)
        h = max(h, self._size)
        if self.height() != h:
            self.setFixedHeight(h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_height()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_height()

    def _on_click(self, idx):
        for i, w in self._buttons.items():
            w.setChecked(i == idx)
        self._selected_index = idx
        self.selected.emit(idx)

    def set_selected(self, idx):
        if idx < 0 or idx >= len(self._buttons):
            return
        self._selected_index = idx
        for i, w in self._buttons.items():
            w.setChecked(i == idx)

    def clear_selection(self):
        self._selected_index = -1
        for w in self._buttons.values():
            w.setChecked(False)

    def current_index(self):
        return self._selected_index


class _SvgGridWidget(QWidget):
    selected = pyqtSignal(int)

    def __init__(self, image_dir, items, display_names=None, color_map=None, cols=8, icon_size=56, parent=None):
        super().__init__(parent)
        self._image_dir = image_dir
        self._items = items
        self._display_names = display_names or items
        self._cols = cols
        self._btn_pad = StyleManager.PROFILE_ICON_BTN_PAD
        self._icon_size = icon_size
        self._btn_size = StyleManager.profile_tile_icon(icon_size)
        self._selected_index = -1
        self._widgets = {}
        self._source_pixmaps = {}
        self._tint_rgba = None
        self._mutex = False
        self._reflow_width = 0
        self.setStyleSheet('background: transparent; border: none;')
        self._layout = QGridLayout(self)
        self._layout.setSpacing(6)
        self._layout.setContentsMargins(0, 0, 0, 0)
        row = col = 0
        btn_style = StyleManager.get_style('profile_icon_button')
        for i, name in enumerate(items):
            btn = QPushButton()
            btn.setFixedSize(StyleManager.profile_tile_outer(icon_size), StyleManager.profile_tile_outer(icon_size))
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(self._display_names[i] if i < len(self._display_names) else name)
            src = self._load_source_pixmap(name)
            if src is not None:
                self._source_pixmaps[i] = src
            elif not name:
                btn.setText('—')
                btn.setStyleSheet(btn_style + ' QPushButton { color: #888; font-size: 16px; font-weight: 600; }')
            btn.setStyleSheet(btn_style)
            btn.clicked.connect(lambda checked, idx=i: self._on_click(idx))
            self._layout.addWidget(btn, row, col)
            self._widgets[i] = btn
            col += 1
            if col >= cols:
                col = 0
                row += 1
        if color_map:
            for i, name in enumerate(items):
                rgba = color_map.get(name)
                if rgba:
                    r, g, b, a = rgba
                    dot = QLabel(self._widgets[i])
                    dot_pm = QPixmap(10, 10)
                    dot_pm.fill(QColor(r, g, b))
                    dot.setPixmap(dot_pm)
                    dot.setFixedSize(10, 10)
                    dot.move(icon_size - 4, icon_size - 4)
                    dot.show()
        self._apply_tint()

    def reflow_to_width(self, width):
        if width <= 0:
            return
        cell = _profile_cell_size(width, self._cols)
        outer = StyleManager.profile_tile_outer(cell)
        icon = StyleManager.profile_tile_icon(cell)
        if width == self._reflow_width and cell == self._icon_size:
            return
        self._reflow_width = width
        if cell != self._icon_size:
            self._icon_size = cell
            self._btn_size = icon
            for btn in self._widgets.values():
                btn.setFixedSize(outer, outer)
            self._apply_tint(icon)
        self.setFixedWidth(width)
        self.adjustSize()

    def _load_source_pixmap(self, name):
        if not name:
            return None
        pixmap = _load_customization_pixmap(self._image_dir, name, size=self._btn_size)
        return None if pixmap.isNull() else pixmap

    def set_tint_rgba(self, rgba):
        self._tint_rgba = rgba
        self._apply_tint()

    def _apply_tint(self, icon_size=None):
        btn_size = icon_size if icon_size is not None else self._btn_size
        for i, btn in self._widgets.items():
            src = self._source_pixmaps.get(i)
            if src is None or src.isNull():
                continue
            pm = _tint_pixmap(src, self._tint_rgba) if self._tint_rgba else src
            pm = pm.scaled(btn_size, btn_size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            btn.setIcon(QIcon(pm))
            btn.setIconSize(QSize(btn_size, btn_size))

    def _on_click(self, idx):
        if self._mutex:
            return
        self._mutex = True
        for i, w in self._widgets.items():
            w.setChecked(i == idx)
        self._mutex = False
        self._selected_index = idx
        self.selected.emit(idx)

    def set_selected(self, idx):
        if idx < 0 or idx >= len(self._items):
            return
        self._selected_index = idx
        for i, w in self._widgets.items():
            w.setChecked(i == idx)

    def clear_selection(self):
        self._selected_index = -1
        for w in self._widgets.values():
            w.setChecked(False)

    def current_index(self):
        return self._selected_index


class CustomizationPanel(BasePanel):
    _LOGO_PREVIEW_SIZE = 100
    modified = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__('', parent)
        self.setStyleSheet('background: transparent; border: none;')
        self.main_layout.setContentsMargins(16, 12, 16, 16)
        self.main_layout.setSpacing(14)
        self._mutex = False
        self._data = {}
        self.main_layout.addWidget(_build_tab_page_header(PROFILE_PAGE_TITLE, PROFILE_PAGE_SUBTITLE))
        self._build_stats_header()
        self._build_ui()

    @staticmethod
    def _profile_stat_tile(title, widget, icon=None):
        tile = QFrame()
        tile.setObjectName('profileStatTile')
        tile.setStyleSheet(StyleManager.get_style('profile_stat_tile'))
        tile.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        col = QVBoxLayout(tile)
        col.setSpacing(6)
        col.setContentsMargins(0, 0, 0, 0)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        title_row.setContentsMargins(0, 0, 0, 0)
        if icon is not None and not icon.isNull():
            icon_lbl = QLabel()
            icon_lbl.setPixmap(icon)
            icon_lbl.setFixedSize(36, 36)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            title_row.addWidget(icon_lbl)
        lbl = QLabel(title)
        lbl.setStyleSheet(StyleManager.get_style('profile_field_label'))
        title_row.addWidget(lbl)
        title_row.addStretch(1)
        col.addLayout(title_row)
        widget.setMinimumHeight(26)
        col.addWidget(widget)
        return tile

    @staticmethod
    def _career_stat_inline(label, spin, tooltip=None, icon=None):
        wrap = QWidget()
        wrap.setStyleSheet('background: transparent; border: none;')
        wrap.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        col = QVBoxLayout(wrap)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        label_row = QHBoxLayout()
        label_row.setSpacing(4)
        label_row.setContentsMargins(0, 0, 0, 0)
        if icon is not None and not icon.isNull():
            icon_lbl = QLabel()
            icon_lbl.setPixmap(icon.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            icon_lbl.setFixedSize(24, 24)
            label_row.addWidget(icon_lbl)
        lbl = QLabel(label)
        lbl.setStyleSheet(StyleManager.get_style('career_stat_label'))
        lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if tooltip:
            lbl.setToolTip(tooltip)
            spin.setToolTip(tooltip)
        label_row.addWidget(lbl)
        label_row.addStretch(1)
        col.addLayout(label_row)
        spin.setStyleSheet(StyleManager.get_style('career_stat_spin'))
        spin.setMinimumHeight(20)
        spin.setMaximumHeight(20)
        spin.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        col.addWidget(spin)
        return wrap

    _section_card = _EditorTabMixin._section_card

    def _build_stats_header(self):
        summary = QFrame()
        summary.setObjectName('profileSummaryCard')
        summary.setStyleSheet(StyleManager.get_style('profile_summary_card'))
        summary.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        root = QHBoxLayout(summary)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(20)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        left_col = QVBoxLayout()
        left_col.setSpacing(8)
        left_col.setContentsMargins(0, 0, 0, 0)
        logo_well = QFrame()
        logo_well.setObjectName('profileLogoWell')
        logo_well.setStyleSheet(StyleManager.get_style('profile_logo_well'))
        well_pad = 8
        logo_size = 100
        logo_well.setFixedSize(logo_size + well_pad * 2, logo_size + well_pad * 2)
        well_layout = QVBoxLayout(logo_well)
        well_layout.setContentsMargins(well_pad, well_pad, well_pad, well_pad)
        well_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo_preview_label = QLabel()
        self._logo_preview_label.setFixedSize(logo_size, logo_size)
        self._logo_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo_preview_label.setStyleSheet('QLabel { background: transparent; border: none; padding: 0; }')
        well_layout.addWidget(self._logo_preview_label)
        left_col.addWidget(logo_well, alignment=Qt.AlignmentFlag.AlignHCenter)
        livery_well = QFrame()
        livery_well.setObjectName('profileLogoWell')
        livery_well.setStyleSheet(StyleManager.get_style('profile_logo_well'))
        livery_pad = 8
        livery_size = 100
        livery_well.setFixedSize(livery_size + livery_pad * 2, livery_size + livery_pad * 2)
        livery_layout = QVBoxLayout(livery_well)
        livery_layout.setContentsMargins(livery_pad, livery_pad, livery_pad, livery_pad)
        livery_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._livery_preview_label = QLabel()
        self._livery_preview_label.setFixedSize(livery_size, livery_size)
        self._livery_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._livery_preview_label.setStyleSheet('QLabel { background: transparent; border: none; padding: 0; }')
        livery_layout.addWidget(self._livery_preview_label)
        left_col.addWidget(livery_well, alignment=Qt.AlignmentFlag.AlignHCenter)
        root.addLayout(left_col, 0)

        details = QVBoxLayout()
        details.setSpacing(8)
        details.setContentsMargins(0, 0, 0, 0)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        top_row.setContentsMargins(0, 0, 0, 0)
        self.company_name_entry = StyleManager.create_input_field(PLACEHOLDER_COMPANY)
        comp_pm = HomePanel._icon('company')
        if not comp_pm.isNull():
            comp_pm = comp_pm.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        comp_tile = self._profile_stat_tile(LABEL_COMPANY_NAME, self.company_name_entry, comp_pm)
        top_row.addWidget(comp_tile, 1)
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        stats_row.setContentsMargins(0, 0, 0, 0)
        self.money_spin = QSpinBox()
        self.money_spin.setRange(0, 999999999)
        self.money_spin.setStyleSheet(StyleManager.get_style('spinbox'))
        self.money_spin.setFont(StyleManager.FONTS['default'])
        self.money_spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.money_spin.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.xp_spin = QSpinBox()
        self.xp_spin.setRange(0, 999999999)
        self.xp_spin.setStyleSheet(StyleManager.get_style('spinbox'))
        self.xp_spin.setFont(StyleManager.FONTS['default'])
        self.xp_spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.xp_spin.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        stats_row.addWidget(self._profile_stat_tile(LABEL_MONEY, self.money_spin, HomePanel._icon('money')), 1)
        stats_row.addWidget(self._profile_stat_tile(LABEL_XP, self.xp_spin, HomePanel._icon('xp')), 1)
        top_row.addLayout(stats_row, 2)
        details.addLayout(top_row)

        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet('background: #2a2a2a; max-height: 1px; border: none; margin-top: 2px;')
        details.addWidget(divider)

        self._career_stat_widgets = {}
        self._game_time_label = None
        self._game_time_unit = 'min'
        self._game_time_original_seconds = 0
        self._game_time_edited = False
        tooltips = {
            'gameTime': 'Stored play time (CompleteSave gameTime). Updated on the details label when loaded.',
            'completedSideObjectivesCount': 'Completed side objectives count',
            'roadPlanBuiltRoads': 'Roads built via road planning',
            'totalDistance': 'Total distance',
            'asphaltPaved': 'Asphalt paved (m²)',
            'sandMound': 'Sand mounded',
            'profileStatistics.vehiclesReachedRouteEnd': 'Routes completed',
            'profileStatistics.vehiclesRecovered': 'Vehicles recovered',
            'profileStatistics.resourcesRecycled': 'Resources recycled',
            'profileStatistics.resourcesPurchased': 'Resources purchased',
            'profileStatistics.bridgesBuilt': 'Bridges built',
            'profileStatistics.totalMoneyEarned': 'Total lifetime cash earned',
            'profileStatistics.totalSunkenTruck': 'Total sunken trucks',
        }
        entries = []
        for key, label in ROOT_INT_STATS:
            entries.append((key, label, 'int'))
        for key, label in ROOT_FLOAT_STATS:
            entries.append((key, label, 'float'))
        for key, label in PROFILE_INT_STATS:
            entries.append((f'profileStatistics.{key}', label, 'int'))

        career_grid = QGridLayout()
        career_grid.setHorizontalSpacing(8)
        career_grid.setVerticalSpacing(6)
        career_grid.setContentsMargins(0, 4, 0, 0)
        cols = 5
        for col_i in range(cols):
            career_grid.setColumnStretch(col_i, 1)
        for index, (key, label, kind) in enumerate(entries):
            row_i = index // cols
            col_i = index % cols
            if kind == 'float':
                spin = QDoubleSpinBox()
                spin.setRange(0, 999999999)
                spin.setDecimals(1)
                spin.setAlignment(Qt.AlignmentFlag.AlignRight)
            else:
                spin = QSpinBox()
                spin.setRange(0, 999999999)
                spin.setAlignment(Qt.AlignmentFlag.AlignRight)
            spin.setMinimumWidth(0)
            spin.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            if key == 'gameTime':
                spin.valueChanged.connect(self._on_game_time_changed)
            else:
                spin.valueChanged.connect(self.modified.emit)
            self._career_stat_widgets[key] = spin
            stat_wrap = self._career_stat_inline(label, spin, tooltips.get(key, label))
            if key == 'gameTime':
                self._game_time_label = stat_wrap.findChild(QLabel)
            career_grid.addWidget(stat_wrap, row_i, col_i)
        self._game_time_warning = QLabel('')
        self._game_time_warning.setWordWrap(True)
        self._game_time_warning.setStyleSheet('color: #c9a227; font-size: 10px; background: transparent; border: none; padding: 2px 0 0 0;')
        self._game_time_warning.hide()
        details.addLayout(career_grid)
        details.addWidget(self._game_time_warning)

        # Quick save option row (Skip Tutorial)
        from panels.common import ToggleSwitch
        opt_row = QHBoxLayout()
        opt_row.setContentsMargins(0, 4, 0, 0)
        opt_row.setSpacing(10)
        self.skip_tutorial_cb = ToggleSwitch()
        self.skip_tutorial_cb.setToolTip('Skip the in-game tutorial sequence for this save slot.')
        self.skip_tutorial_cb.toggled.connect(self.modified.emit)
        skip_lbl = QLabel('Skip Tutorial')
        skip_lbl.setStyleSheet(StyleManager.get_style('career_stat_label'))
        skip_lbl.setToolTip('Skip the in-game tutorial sequence for this save slot.')
        opt_row.addWidget(self.skip_tutorial_cb)
        opt_row.addWidget(skip_lbl)
        opt_row.addStretch(1)
        details.addLayout(opt_row)
        self._skip_tutorial_loaded = False

        root.addLayout(details, 1)
        self.main_layout.addWidget(summary)
        self._refresh_logo_preview()

    def _on_game_time_changed(self, _value):
        self._game_time_edited = True
        self.modified.emit()

    def set_career_stats(self, sv):
        data = read_career_stats(sv or {})
        sv = sv or {}
        seconds = int(data.get('gameTime', 0))
        self._game_time_original_seconds = seconds
        self._game_time_edited = False
        self._game_time_unit = game_time_unit(seconds)
        tip = game_time_tooltip(seconds, sv)
        if self._game_time_label is not None:
            self._game_time_label.setText(game_time_field_label(seconds))
        game_spin = self._career_stat_widgets.get('gameTime')
        if game_spin is not None:
            game_spin.setToolTip(tip)
            if self._game_time_label is not None:
                self._game_time_label.setToolTip(tip)
        if hasattr(self, '_game_time_warning'):
            if game_time_likely_stale(sv):
                dist_km = float(data.get('totalDistance', 0)) / 1000.0
                self._game_time_warning.setText(
                    f'Stored play time looks low for this save ({dist_km:.0f} km driven, '
                    f'{seconds} sec in file). The game only updates gameTime when exiting to the menu.'
                )
                self._game_time_warning.show()
            else:
                self._game_time_warning.hide()
        self._career_loaded = {}
        for key, spin in self._career_stat_widgets.items():
            spin.blockSignals(True)
            value = data.get(key, 0)
            if key == 'gameTime':
                value = game_time_to_display(seconds)
            spin.setValue(_clamp_spin_value(spin, value))
            self._career_loaded[key] = spin.value()
            spin.blockSignals(False)
        if hasattr(self, 'skip_tutorial_cb'):
            skip_val = bool(sv.get('skipTutorial', False))
            self.skip_tutorial_cb.blockSignals(True)
            self.skip_tutorial_cb.setChecked(skip_val)
            self.skip_tutorial_cb.blockSignals(False)
            self._skip_tutorial_loaded = skip_val

    def get_career_stats(self):
        """Return only the career stats the user changed since load/save (S17)."""
        data = {}
        loaded = getattr(self, '_career_loaded', {})
        for key, spin in self._career_stat_widgets.items():
            if key not in loaded or spin.value() == loaded[key]:
                continue
            if key == 'gameTime':
                data[key] = game_time_from_display(int(spin.value()), self._game_time_unit)
            elif isinstance(spin, QDoubleSpinBox):
                data[key] = spin.value()
            else:
                data[key] = int(spin.value())
        return data

    def get_stats_data(self):
        out = {'money': self.money_spin.value(), 'xp': self.xp_spin.value(), 'company_name': self.company_name_entry.text() or ''}
        if hasattr(self, 'skip_tutorial_cb'):
            out['skip_tutorial'] = bool(self.skip_tutorial_cb.isChecked())
        return out

    def get_changed_stats_data(self):
        """Money/XP/company name/skipTutorial values that differ from what was loaded (or last saved)."""
        current = self.get_stats_data()
        loaded = getattr(self, '_stats_loaded', {})
        changed = {k: v for k, v in current.items() if k in loaded and v != loaded[k]}
        if hasattr(self, 'skip_tutorial_cb') and current.get('skip_tutorial') != getattr(self, '_skip_tutorial_loaded', False):
            changed['skip_tutorial'] = current['skip_tutorial']
        return changed

    def commit_saved_stats(self):
        """After a successful save, the current values become the new baseline."""
        self._stats_loaded = self.get_stats_data()
        if hasattr(self, 'skip_tutorial_cb'):
            self._skip_tutorial_loaded = bool(self.skip_tutorial_cb.isChecked())
        changed_time = 'gameTime' in self.get_career_stats()
        if changed_time:
            spin = self._career_stat_widgets.get('gameTime')
            if spin is not None:
                self._game_time_original_seconds = game_time_from_display(int(spin.value()), self._game_time_unit)
        self._career_loaded = {key: spin.value() for key, spin in self._career_stat_widgets.items()}

    def set_stats_data(self, data):
        self.money_spin.blockSignals(True)
        self.money_spin.setValue(_clamp_spin_value(self.money_spin, data.get('money', 0)))
        self.money_spin.blockSignals(False)
        self.xp_spin.blockSignals(True)
        self.xp_spin.setValue(_clamp_spin_value(self.xp_spin, data.get('xp', 0)))
        self.xp_spin.blockSignals(False)
        name = data.get('companyName', '')
        self.company_name_entry.blockSignals(True)
        self.company_name_entry.setText(name if isinstance(name, str) else str(name or ''))
        self.company_name_entry.blockSignals(False)
        self._stats_loaded = self.get_stats_data()

    def _refresh_logo_preview(self):
        logo_pm = compose_company_logo_pixmap(
            self._data.get('logo_icon'),
            self._data.get('logo_color'),
            self._data.get('bg_style'),
            self._data.get('bg_color'),
            size=self._LOGO_PREVIEW_SIZE,
        )
        if logo_pm.isNull():
            self._logo_preview_label.clear()
            self._logo_preview_label.setText('—')
            self._logo_preview_label.setStyleSheet(
                'QLabel { color: #888; font-size: 10px; font-weight: 600; background: transparent; border: none; }'
            )
        else:
            self._logo_preview_label.setText('')
            self._logo_preview_label.setStyleSheet('QLabel { background: transparent; border: none; padding: 0; }')
            self._logo_preview_label.setPixmap(logo_pm)
        livery_key = self._data.get('livery_material') or self._data.get('livery')
        livery_pm = compose_livery_pixmap(livery_key, size=100)
        if livery_pm.isNull():
            self._livery_preview_label.clear()
        else:
            self._livery_preview_label.setPixmap(livery_pm)

    def _make_profile_column(self, title, grid, color_picker=None):
        card = QFrame()
        card.setObjectName('profileSection')
        card.setStyleSheet(StyleManager.get_style('profile_section_card'))
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        cl = QVBoxLayout(card)
        cl.setSpacing(0 if color_picker is not None else 2)
        cl.setContentsMargins(6, 4, 6, 6)
        hdr = QLabel(title)
        hdr.setStyleSheet(StyleManager.get_style('profile_section_title'))
        hdr.setFixedHeight(StyleManager.PROFILE_TITLE_HEIGHT)
        hdr.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        cl.addWidget(hdr)
        cl.addWidget(ProfileGridScrollPanel(grid))
        picker_slot = QWidget()
        picker_slot.setFixedHeight(StyleManager.PROFILE_COLOR_PICKER_SLOT)
        if color_picker is not None:
            picker_slot.setStyleSheet(f'background: transparent; margin-top: {StyleManager.PROFILE_COLOR_PICKER_TOP_OFFSET}px;')
        else:
            picker_slot.setStyleSheet('background: transparent;')
        slot_layout = QVBoxLayout(picker_slot)
        slot_layout.setContentsMargins(0, 0, 0, 0)
        slot_layout.setSpacing(0)
        if color_picker is not None:
            slot_layout.addWidget(color_picker)
        cl.addWidget(picker_slot)
        return card

    @staticmethod
    def _wrap_profile_column(card, top_spacing=0):
        wrap = QWidget()
        wrap.setStyleSheet('background: transparent;')
        wrap.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        wl = QVBoxLayout(wrap)
        wl.setSpacing(0)
        if top_spacing >= 0:
            wl.setContentsMargins(0, 0, 0, 0)
            if top_spacing > 0:
                wl.addSpacing(top_spacing)
        else:
            wl.setContentsMargins(0, top_spacing, 0, 0)
        wl.addWidget(card)
        return wrap

    @staticmethod
    def _build_livery_color_map():
        cm = {}
        for mat_key in _LIVERY_MATERIAL_KEYS():
            d = _MATERIAL_DETAILS().get(mat_key, {})
            icon = d.get('icon', '')
            rgba = d.get('rgba')
            if icon and rgba:
                cm[icon + '.png'] = rgba
        return cm

    @staticmethod
    def _build_base_color_list():
        out = []
        for mat_key in _BASE_COLOR_MATERIAL_KEYS():
            d = _MATERIAL_DETAILS().get(mat_key, {})
            rgba = d.get('rgba')
            if rgba:
                out.append((mat_key, rgba, ''))
        return out

    @staticmethod
    def _build_logo_color_list():
        out = []
        for mat_key in _LOGO_COLOR_MATERIAL_KEYS():
            d = _MATERIAL_DETAILS().get(mat_key, {})
            rgba = d.get('rgba')
            if rgba:
                out.append((mat_key, rgba))
        return out

    def _build_ui(self):
        logos_dir = resource_path(os.path.join('game_data', IMAGES_DIR_NAME, 'logos'))
        bg_dir = resource_path(os.path.join('game_data', IMAGES_DIR_NAME, 'logo_bg'))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        scroll.setStyleSheet(StyleManager.get_style('scrollarea'))
        inner = QWidget()
        inner.setStyleSheet('background: transparent;')
        main = QVBoxLayout(inner)
        main.setSpacing(12)
        main.setContentsMargins(2, 4, 2, 8)
        liv_color_map = self._build_livery_color_map()
        base_colors = self._build_base_color_list()
        logo_colors = self._build_logo_color_list()
        self._logo_colors = logo_colors
        self.livery_grid = _BaseColorGrid(base_colors, liv_color_map, swatch=StyleManager.PROFILE_SWATCH_SIZE, base_cols=StyleManager.PROFILE_LIVERY_BASE_COLS, livery_cols=StyleManager.PROFILE_LIVERY_PATTERN_COLS)
        self.livery_grid.selected.connect(self._on_material_change)
        self.bg_grid = _SvgGridWidget(bg_dir, _BG_FILES, display_names=_BG_NAMES, cols=StyleManager.PROFILE_BG_COLS, icon_size=StyleManager.PROFILE_ICON_SIZE)
        self.bg_color_picker = _ColorPickerRow(colors=logo_colors)
        self.bg_grid.selected.connect(lambda idx: self._on_change('bg_style', idx))
        self.bg_color_picker.selected.connect(self._on_bg_color_changed)
        self.logo_grid = _SvgGridWidget(logos_dir, _LOGO_FILES, display_names=_LOGO_NAMES, cols=StyleManager.PROFILE_LOGO_COLS, icon_size=StyleManager.PROFILE_ICON_SIZE)
        self.logo_color_picker = _ColorPickerRow(colors=logo_colors)
        self.logo_grid.selected.connect(lambda idx: self._on_change('logo_icon', idx))
        self.logo_color_picker.selected.connect(self._on_logo_color_changed)
        insets = StyleManager.PROFILE_CARD_TOP_INSET
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        cards_row.setAlignment(Qt.AlignmentFlag.AlignTop)
        cards_row.addWidget(self._wrap_profile_column(self._make_profile_column('LIVERY', self.livery_grid), insets.get('LIVERY', 0)), 1)
        cards_row.addWidget(self._wrap_profile_column(self._make_profile_column('LOGO', self.logo_grid, self.logo_color_picker), insets.get('LOGO', 0)), 1)
        cards_row.addWidget(self._wrap_profile_column(self._make_profile_column('LOGO BG', self.bg_grid, self.bg_color_picker), insets.get('LOGO BG', 0)), 1)
        main.addLayout(cards_row)
        scroll.setWidget(inner)
        self.main_layout.addWidget(ScrollPanel(scroll), 1)

    def _on_change(self, field, idx):
        if self._mutex:
            return
        if idx < 0:
            return
        self._data[field] = idx
        self._refresh_logo_preview()
        self.modified.emit()

    def _on_bg_color_changed(self, idx):
        self._on_change('bg_color', idx)
        self._apply_grid_tint(self.bg_grid, idx)

    def _on_logo_color_changed(self, idx):
        self._on_change('logo_color', idx)
        self._apply_grid_tint(self.logo_grid, idx)

    def _apply_grid_tint(self, grid, color_idx):
        colors = getattr(self, '_logo_colors', None) or self._build_logo_color_list()
        if 0 <= color_idx < len(colors):
            grid.set_tint_rgba(colors[color_idx][1])

    def _on_material_change(self, mat_key):
        if self._mutex:
            return
        self._data['livery'] = mat_key
        self._refresh_logo_preview()
        self.modified.emit()

    def set_data(self, data):
        self._mutex = True
        self._data = dict(data)
        # Clear first so a missing/unknown key does not keep the previous save's selection.
        self.livery_grid.clear_selection()
        self.bg_grid.clear_selection()
        self.logo_grid.clear_selection()
        self.bg_color_picker.clear_selection()
        self.logo_color_picker.clear_selection()
        self.bg_grid.set_tint_rgba(None)
        self.logo_grid.set_tint_rgba(None)
        livery = self._data.get('livery')
        if livery and isinstance(livery, str):
            self.livery_grid.set_selected(livery)
        bg = self._data.get('bg_style')
        if isinstance(bg, int):
            self.bg_grid.set_selected(bg)
        if isinstance(self._data.get('logo_icon'), int):
            self.logo_grid.set_selected(self._data['logo_icon'])
        if isinstance(self._data.get('bg_color'), int):
            self.bg_color_picker.set_selected(self._data['bg_color'])
            self._apply_grid_tint(self.bg_grid, self._data['bg_color'])
        if isinstance(self._data.get('logo_color'), int):
            self.logo_color_picker.set_selected(self._data['logo_color'])
            self._apply_grid_tint(self.logo_grid, self._data['logo_color'])
        self._mutex = False
        self._refresh_logo_preview()

    def get_data(self):
        return dict(self._data)
