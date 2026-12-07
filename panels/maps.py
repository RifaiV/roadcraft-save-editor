"""Maps tab and its building strip.

Part of the panels package (split from the former panels.py; code unchanged)."""
import os
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout, QLineEdit, QFrame, QListWidget, QSizePolicy, QWidget, QSplitter
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QEvent
from style import StyleManager
from constants import LABEL_FUEL, RESOURCE_LABELS, RESOURCE_MAXES, RESOURCE_SAVE_INDICES, building_icon_path
from constants import RESOURCE_LABELS as _RESOURCE_LABELS, RESOURCE_MAXES as _RESOURCE_MAXES, RESOURCE_SAVE_INDICES as _RESOURCE_SAVE_INDICES, LABEL_FUEL as _LABEL_FUEL
from utils import resource_path
from lib.save_stats import (
    apply_building_done_state,
)
from lib.map_objectives import count_display_objectives, has_catalog_objectives
from panels.common import (
    HorizontalScrollArea,
    ListScrollPanel,
    ScalableImageLabel,
    ScrollTrack,
    ToggleSwitch,
    _EditorTabMixin,
    _pixmap_cache,
    clear_layout,
)
from panels.objectives import (
    ObjectiveCategoryTile,
    ObjectivesEditorDialog,
    _OBJECTIVE_CATEGORY_META,
)


class MapsPanel(_EditorTabMixin, QWidget):
    objectives_data_changed = pyqtSignal()
    buildings_data_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent; border: none;')
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(0)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet(StyleManager.get_style('splitter'))
        splitter.addWidget(self._build_left_column())
        splitter.addWidget(self._build_right_column())
        splitter.setSizes([440, 860])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        outer.addWidget(splitter, 1)

    def _build_left_column(self):
        column = QWidget()
        column.setStyleSheet('background: transparent; border: none;')
        column.setMinimumWidth(400)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(10)
        maps_card, maps_layout = self._section_card('MAPS')
        self.level_search = QLineEdit()
        self.level_search.setPlaceholderText('Search maps...')
        self.level_search.setStyleSheet(self._LIST_SEARCH_STYLE)
        self.level_search.setClearButtonEnabled(True)
        maps_layout.addWidget(self.level_search)
        self.level_list = QListWidget()
        self.level_list.setIconSize(QSize(64, 36))
        StyleManager.apply_list_scroll_style(self.level_list)
        self.level_list_panel = ListScrollPanel(self.level_list, 'levelListScroll')
        maps_layout.addWidget(self.level_list_panel, 1)
        layout.addWidget(maps_card, 1)
        bulk_card, bulk_layout = self._section_card('BULK ACTIONS')
        row1 = QHBoxLayout()
        row1.setSpacing(6)
        self.unlock_all_btn = StyleManager.create_button('Unlock', ghost=True)
        self.lock_all_btn = StyleManager.create_button('Lock', ghost=True)
        row1.addWidget(self.unlock_all_btn, 1)
        row1.addWidget(self.lock_all_btn, 1)
        bulk_layout.addLayout(row1)
        self.complete_all_btn = StyleManager.create_button('Complete', ghost=True)
        bulk_layout.addWidget(self.complete_all_btn)
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.set_progress_btn = StyleManager.create_button('Progress', ghost=True)
        self.set_resources_btn = StyleManager.create_button('Resources', ghost=True)
        row2.addWidget(self.set_progress_btn, 1)
        row2.addWidget(self.set_resources_btn, 1)
        bulk_layout.addLayout(row2)
        self.clear_fog_all_btn = StyleManager.create_button('Clear Fog', ghost=True)
        bulk_layout.addWidget(self.clear_fog_all_btn)
        layout.addWidget(bulk_card)
        return column

    def _build_map_info_panel(self):
        """Map status (compact) + objectives (bigger)."""
        panel = QFrame()
        panel.setObjectName('mapInfoPanel')
        panel.setStyleSheet('QFrame#mapInfoPanel { background: transparent; border: none; }')
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        status_card, status_layout = self._section_card('MAP STATUS')
        status_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.level_unlocked_cb   = ToggleSwitch(checked=False)
        self.level_completed_cb  = ToggleSwitch(checked=False)
        self.level_fog_cleared_cb = ToggleSwitch(checked=False)

        def _status_row(label, toggle, spin=None):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            lbl = QLabel(label)
            lbl.setStyleSheet(StyleManager.get_style('settings_row_title'))
            row.addWidget(lbl)
            row.addStretch(1)
            if spin:
                row.addWidget(spin)
            row.addWidget(toggle)
            return row

        self.level_progress_spin = self._responsive_spinbox(0, 100, 0)
        self.level_progress_spin.setFixedWidth(0)
        self.level_progress_spin.setFixedHeight(0)
        self.level_progress_spin.hide()
        self.level_fog_progress_spin = self._responsive_spinbox(0, 100, 0)
        self.level_fog_progress_spin.setFixedWidth(0)
        self.level_fog_progress_spin.setFixedHeight(0)
        self.level_fog_progress_spin.hide()
        status_layout.addLayout(_status_row('Unlocked', self.level_unlocked_cb))
        status_layout.addLayout(_status_row('Completed', self.level_completed_cb))
        status_layout.addLayout(_status_row('Fog Clear', self.level_fog_cleared_cb))
        layout.addWidget(status_card)
        objectives_card = self._build_objectives_panel()
        objectives_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(objectives_card, 1)
        return panel

    def _build_resources_row(self):
        """FOB Resources (4 spinboxes) + Service Tokens in a single horizontal card."""
        card, layout = self._section_card('FOB RESOURCES & SERVICE TOKENS')
        row = QHBoxLayout()
        row.setSpacing(10)
        row.setContentsMargins(0, 0, 0, 0)
        self.level_res_spins = {}
        for ui, (rlbl, rmax) in enumerate(zip(_RESOURCE_LABELS(), _RESOURCE_MAXES())):
            save_idx = _RESOURCE_SAVE_INDICES()[ui]
            sp = self._responsive_spinbox(0, rmax, 0)
            self.level_res_spins[save_idx] = sp
            row.addWidget(self._resource_field(rlbl, sp, save_idx), 1)
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedWidth(1)
        sep.setStyleSheet('background: #2a2a2a; border: none;')
        row.addWidget(sep)
        self.level_fuel_spin = self._responsive_spinbox(0, 9999, 0)
        row.addWidget(self._resource_field(_LABEL_FUEL(), self.level_fuel_spin, 'service_tokens'), 1)
        layout.addLayout(row)
        return card

    def _build_right_column(self):
        column = QWidget()
        column.setStyleSheet('background: transparent; border: none;')
        layout = QVBoxLayout(column)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(6)

        name_plate = QFrame()
        name_plate.setObjectName('previewNamePlate')
        name_plate.setStyleSheet(self._PREVIEW_NAME_PLATE)
        name_plate_layout = QHBoxLayout(name_plate)
        name_plate_layout.setContentsMargins(12, 10, 12, 10)
        self.level_name_label = QLabel('Select a map')
        self.level_name_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.level_name_label.setWordWrap(True)
        self.level_name_label.setStyleSheet(self._PREVIEW_NAME_STYLE)
        name_plate_layout.addWidget(self.level_name_label, 1)
        layout.addWidget(name_plate)

        top_strip = QHBoxLayout()
        top_strip.setSpacing(12)
        top_strip.setContentsMargins(0, 0, 0, 0)

        preview_frame = QFrame()
        preview_frame.setObjectName('levelPreview')
        preview_frame.setStyleSheet('background: transparent; border: none;')
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(0)
        self.level_image = ScalableImageLabel(fill_bg=True, y_shift=15)
        self.level_image.setFixedSize(360, 360)
        preview_layout.addWidget(self.level_image, 0, Qt.AlignmentFlag.AlignTop)

        self._map_info_panel = self._build_map_info_panel()
        self._map_info_panel.installEventFilter(self)

        top_strip.addWidget(preview_frame, 0, Qt.AlignmentFlag.AlignTop)
        top_strip.addWidget(self._map_info_panel, 1)
        layout.addLayout(top_strip)

        resources_card = self._build_resources_row()
        resources_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        buildings_card = self._build_buildings_panel()
        buildings_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(resources_card, 0)
        layout.addWidget(buildings_card, 1)

        from PyQt6.QtWidgets import QScrollArea
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(StyleManager.get_style('scrollarea_plain'))
        scroll.setWidget(column)
        return scroll

    def eventFilter(self, obj, event):
        if obj is getattr(self, '_map_info_panel', None) and event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest, QEvent.Type.Show):
            target = max(260, min(640, self._map_info_panel.height()))
            if target > 0 and self.level_image.width() != target:
                self.level_image.setFixedSize(target, target)
        return super().eventFilter(obj, event)

    def _build_objectives_panel(self):
        card = QFrame()
        card.setObjectName('settingsSection')
        card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 6, 16, 16)
        layout.setSpacing(10)
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(6)
        title_lbl = QLabel('OBJECTIVES')
        title_lbl.setStyleSheet(StyleManager.get_style('settings_section_title'))
        title_row.addWidget(title_lbl, 1)
        self.complete_all_objectives_btn = StyleManager.create_button('Complete All', ghost=True)
        self.reset_all_objectives_btn    = StyleManager.create_button('Reset All',    ghost=True)
        self.open_objectives_btn         = StyleManager.create_button('Open Editor')
        self.open_objectives_btn.clicked.connect(lambda: self._open_objectives_dialog('All'))
        title_row.addWidget(self.complete_all_objectives_btn)
        title_row.addWidget(self.reset_all_objectives_btn)
        title_row.addWidget(self.open_objectives_btn)
        layout.addLayout(title_row)
        self._catalog_notice = QFrame()
        self._catalog_notice.setObjectName('catalogNotice')
        self._catalog_notice.setStyleSheet(
            'QFrame#catalogNotice { background: rgba(240, 184, 0, 18); border: 1px solid rgba(240,184,0,60);'
            ' border-radius: 6px; }'
        )
        notice_row = QHBoxLayout(self._catalog_notice)
        notice_row.setContentsMargins(10, 6, 10, 6)
        notice_row.setSpacing(8)
        notice_icon = QLabel('⚠')
        notice_icon.setStyleSheet('color: #F0B800; font-size: 13px; background: transparent; border: none;')
        notice_text = QLabel(
            'This map has not been entered in-game yet — objectives are previewed from game data. '
            'Enter the map in-game once to create its per-map save file before saving objective edits.'
        )
        notice_text.setWordWrap(True)
        notice_text.setStyleSheet('color: #C8A000; font-size: 10px; background: transparent; border: none;')
        notice_row.addWidget(notice_icon, 0, Qt.AlignmentFlag.AlignTop)
        notice_row.addWidget(notice_text, 1)
        self._catalog_notice.setVisible(False)
        layout.addWidget(self._catalog_notice)
        tile_row = QHBoxLayout()
        tile_row.setSpacing(8)
        tile_row.setContentsMargins(0, 0, 0, 0)
        self._objective_category_tiles = []
        for i, meta in enumerate(_OBJECTIVE_CATEGORY_META):
            tile = ObjectiveCategoryTile(meta, horizontal=False)
            tile.clicked.connect(lambda filt=meta[0]: self._open_objectives_dialog(filt))
            tile_row.addWidget(tile, 1)
            self._objective_category_tiles.append(tile)
        layout.addLayout(tile_row)
        self._level_objectives = []
        self._objectives_from_save = False
        self._objectives_map_name  = ''
        self._objectives_dialog    = None
        return card

    def _open_objectives_dialog(self, filter_label='All'):
        dlg = ObjectivesEditorDialog(
            self._level_objectives,
            map_name=self._objectives_map_name,
            initial_filter=filter_label,
            from_save=self._objectives_from_save,
            parent=self.window(),
        )
        dlg.objectives_changed.connect(self._on_objectives_changed)
        self._objectives_dialog = dlg
        dlg.exec()
        self._objectives_dialog = None
        self._update_objective_category_tiles()

    def _on_objectives_changed(self):
        self._update_objective_category_tiles()
        self.objectives_data_changed.emit()

    def set_level_objectives(self, objectives, from_save=True, map_name=''):
        self._level_objectives = list(objectives or [])
        self._objectives_from_save = from_save and bool(self._level_objectives)
        self._objectives_map_name = map_name or ''
        is_catalog = has_catalog_objectives(self._level_objectives)
        self._catalog_notice.setVisible(is_catalog)
        self._update_objective_category_tiles()

    def _update_objective_category_tiles(self):
        for tile in self._objective_category_tiles:
            tile.update_counts(self._level_objectives)
            if tile._meta[0] != 'All':
                _, total = count_display_objectives(self._level_objectives, tile._meta[0])
                tile.setVisible(total > 0)
            else:
                tile.setVisible(True)

    def get_level_objectives(self):
        return list(self._level_objectives)

    def _set_all_objectives(self, finished):
        if not self._level_objectives:
            return
        for item in self._level_objectives:
            item.finished = finished
        if self._objectives_dialog is not None:
            self._objectives_dialog.set_all_finished(finished)
        self._update_objective_category_tiles()
        self.objectives_data_changed.emit()

    def _build_buildings_panel(self):
        card = QFrame()
        card.setObjectName('settingsSection')
        card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = QLabel('BUILDINGS')
        title.setStyleSheet(StyleManager.get_style('settings_section_title'))
        header.addWidget(title)
        header.addStretch(1)
        self.complete_all_buildings_btn = StyleManager.create_button('Complete All', ghost=True)
        header.addWidget(self.complete_all_buildings_btn)
        layout.addLayout(header)
        self.buildings_carousel = BuildingsScrollPanel(compact=True)
        carousel_h = BUILDING_STRIP_TILE_HEIGHT + BUILDING_STRIP_TRACK_HEIGHT + 8
        self.buildings_carousel.setFixedHeight(carousel_h)
        layout.addWidget(self.buildings_carousel)
        self._building_tiles = []
        return card

    def set_level_buildings(self, buildings, from_save=True):
        row = self.buildings_carousel._row
        clear_layout(row)
        self._building_tiles = []
        self._buildings_from_save = from_save
        buildings = buildings or []
        strip = self.buildings_carousel._compact
        tile_w = BUILDING_STRIP_TILE_WIDTH if strip else StyleManager.BUILDING_TILE_WIDTH
        tile_h = BUILDING_STRIP_TILE_HEIGHT if strip else StyleManager.BUILDING_TILE_HEIGHT
        if not buildings:
            row.addStretch(1)
            host = self.buildings_carousel._host
            host.setMinimumWidth(0)
            host.setFixedHeight(tile_h + 8)
            self.buildings_carousel.track.update()
            return
        for index, building in enumerate(buildings):
            tile = BuildingTile(
                index,
                building.get('libName') or building.get('name') or f'Building {index + 1}',
                building.get('texture'),
                bool(building.get('isDone')),
                compact=strip,
            )
            tile.toggled.connect(self.buildings_data_changed.emit)
            row.addWidget(tile)
            self._building_tiles.append(tile)
        row.addStretch(1)
        host = self.buildings_carousel._host
        host.setMinimumWidth(max(1, len(buildings) * (tile_w + 10) + 16))
        host.setFixedHeight(tile_h + 8)
        self.buildings_carousel.track.update()

    def get_level_buildings(self, buildings, originals=None):
        updated = [dict(item) for item in (buildings or [])]
        originals = originals or []
        for tile in self._building_tiles:
            index = tile.building_index()
            if 0 <= index < len(updated):
                original = originals[index] if 0 <= index < len(originals) else None
                apply_building_done_state(updated[index], tile.is_done(), original)
        return updated


BUILDING_STRIP_TILE_WIDTH = 160


BUILDING_STRIP_TILE_HEIGHT = 220


BUILDING_STRIP_ICON_SIZE = 80


BUILDING_STRIP_TRACK_HEIGHT = 28


class BuildingsScrollPanel(QWidget):

    def __init__(self, parent=None, compact=False):
        super().__init__(parent)
        self._compact = compact
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self._scroll = HorizontalScrollArea()
        self._scroll.setObjectName('buildingsCarouselScroll')
        self._scroll.setWidgetResizable(False)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        StyleManager.hide_native_scrollbars(self._scroll)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._scroll.setStyleSheet(StyleManager.get_style('scrollarea_plain'))
        self._host = QWidget()
        self._host.setStyleSheet('background: transparent; border: none;')
        self._row = QHBoxLayout(self._host)
        self._row.setContentsMargins(4, 6, 4, 6)
        self._row.setSpacing(10)
        self._row.addStretch(1)
        self._scroll.setWidget(self._host)
        self.track = ScrollTrack(self._scroll, self, orientation=Qt.Orientation.Horizontal)
        layout.addWidget(self._scroll, 1)
        layout.addWidget(self.track)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.track.update()


class BuildingIconLabel(QLabel):
    double_clicked = pyqtSignal()

    def mouseDoubleClickEvent(self, event):
        self.double_clicked.emit()
        event.accept()


@_pixmap_cache()
def _scaled_building_pixmap(path, size):
    """Building icon scaled to ``size`` (cached by path and size; each call gets its own QPixmap)."""
    if os.path.isfile(path):
        return QPixmap(path).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return QPixmap()


class BuildingTile(QFrame):
    toggled = pyqtSignal()

    def __init__(self, index, lib_name, texture, is_done, compact=False, parent=None):
        super().__init__(parent)
        self.setObjectName('buildingTile')
        self._index = index
        self._lib_name = lib_name
        self._texture = texture
        self._compact = compact
        tile_w = BUILDING_STRIP_TILE_WIDTH if compact else StyleManager.BUILDING_TILE_WIDTH
        tile_h = BUILDING_STRIP_TILE_HEIGHT if compact else StyleManager.BUILDING_TILE_HEIGHT
        icon_size = BUILDING_STRIP_ICON_SIZE if compact else StyleManager.BUILDING_ICON_SIZE
        self._icon_size = icon_size
        self.setFixedSize(tile_w, tile_h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        col = QVBoxLayout(self)
        margins = 8 if compact else 8
        col.setContentsMargins(margins, margins, margins, margins)
        col.setSpacing(3 if compact else 5)
        self._icon = BuildingIconLabel()
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon.setFixedSize(icon_size, icon_size)
        self._icon.setToolTip('Double-click icon to toggle')
        self._icon.double_clicked.connect(self._toggle_done)
        pix = self._load_pixmap()
        if not pix.isNull():
            self._icon.setPixmap(pix)
        col.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignHCenter)
        name = self._display_name(lib_name)
        self._label = QLabel(name)
        self._label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._label.setWordWrap(True)
        self._label.setStyleSheet('QLabel { color: #BBB; font-size: 11px; background: transparent; border: none; }')
        self._label.setMaximumHeight(32)
        col.addWidget(self._label)
        toggle_row = QHBoxLayout()
        toggle_row.setContentsMargins(0, 0, 0, 0)
        toggle_row.setSpacing(6)
        toggle_row.addStretch(1)
        self._toggle = ToggleSwitch(checked=is_done)
        self._toggle.toggled.connect(self._on_toggle)
        toggle_row.addWidget(self._toggle)
        toggle_row.addStretch(1)
        col.addLayout(toggle_row)
        if not compact:
            self._done_lbl = QLabel('Done')
            self._done_lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            self._done_lbl.setStyleSheet(StyleManager.get_style('settings_row_desc'))
            col.addWidget(self._done_lbl)
        else:
            self._done_lbl = None
        self._apply_done_style(bool(is_done))

    @staticmethod
    def _display_name(lib_name):
        text = str(lib_name or 'Building')
        if text.startswith('map_') and '_building_' in text:
            text = text.split('_building_', 1)[-1]
        return text.replace('_', ' ').strip().title() or 'Building'

    def _load_pixmap(self):
        rel = building_icon_path(self._lib_name, self._texture)
        path = resource_path(rel)
        if not os.path.isfile(path):
            fallback_rel = building_icon_path('', None)
            path = resource_path(fallback_rel)
        return _scaled_building_pixmap(path, self._icon_size)

    def building_index(self):
        return self._index

    def is_done(self):
        return self._toggle.isChecked()

    def _apply_done_style(self, done):
        if done:
            bg = (
                'qlineargradient(x1:0, y1:0, x2:0, y2:1,'
                '  stop:0 rgba(30,30,30,200), stop:1 rgba(22,22,22,200))'
            )
            border = 'rgba(255,255,255,10)'
            icon_opacity = 1.0
            status_style = 'color: #9EC9A0;'
            status_text = 'Done'
        else:
            bg = 'rgba(26, 26, 26, 170)'
            border = '#2a2a2a'
            icon_opacity = 0.45
            status_style = 'color: #777;'
            status_text = 'Locked'
        self.setStyleSheet(
            f'QFrame#buildingTile {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}'
        )
        self._icon.setStyleSheet(
            f'background: transparent; border: none; opacity: {icon_opacity};'
        )
        if self._done_lbl is not None:
            self._done_lbl.setText(status_text)
            self._done_lbl.setStyleSheet(StyleManager.get_style('settings_row_desc') + status_style)

    def set_done(self, is_done, emit=True):
        self._toggle.blockSignals(True)
        self._toggle.setChecked(bool(is_done))
        self._toggle.blockSignals(False)
        self._apply_done_style(bool(is_done))
        if emit:
            self.toggled.emit()

    def _toggle_done(self):
        self.set_done(not self.is_done())

    def _on_toggle(self, _checked):
        self._apply_done_style(self._toggle.isChecked())
        self.toggled.emit()

    def mouseDoubleClickEvent(self, event):
        if not self._icon.geometry().contains(event.pos()):
            self._toggle_done()
        event.accept()
