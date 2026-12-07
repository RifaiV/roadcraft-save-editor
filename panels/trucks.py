"""Trucks tab: details panel and stat bars.

Part of the panels package (split from the former panels.py; code unchanged)."""
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QFrame, QListWidget, QSizePolicy, QGridLayout, QScrollArea, QWidget, QSplitter
from PyQt6.QtGui import QColor, QPixmap, QPainter, QIcon, QPen
from PyQt6.QtCore import Qt, QSize
from style import StyleManager
from trucks import TRUCK_CATEGORY_ICONS, CAPABILITY_ICONS, CAPABILITY_NAMES, STAT_NAMES, STAT_ICONS, stat_bar_level, DRIVETRAIN_FIELDS, DRIVETRAIN_NAMES, DRIVETRAIN_ICONS, drivetrain_label, _TRUCK_STATS
from panels.common import (
    ListScrollPanel,
    ScalableImageLabel,
    _EditorTabMixin,
    _ui_icon_pixmap,
)


class StatBarWidget(QWidget):
    _BAR_HEIGHT = 10
    _BAR_SPACING = 5
    _BAR_COUNT = 5
    _BAR_RADIUS = 3
    _ACTIVE_COLOR = QColor('#F0B800')
    _INACTIVE_COLOR = QColor('#3a3a3a')
    _INACTIVE_BORDER = QColor('#2a2a2a')

    def __init__(self, stat_field, label, level=3, icon_name=None, parent=None):
        super().__init__(parent)
        self._stat_field = stat_field
        self._level = max(1, min(5, level))
        self._label = label
        self._icon_name = icon_name
        self.setFixedHeight(72)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_level(self, level):
        self._level = max(1, min(5, level))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()

        icon_size = 36
        margin = 5
        top_gap = 8
        if self._icon_name:
            px = _ui_icon_pixmap(self._icon_name, icon_size, colorize='#777')
            if not px.isNull():
                p.drawPixmap(margin, top_gap, px.scaled(icon_size, icon_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

        p.setPen(QColor('#CCC'))
        font = p.font()
        font.setPointSize(14)
        font.setBold(True)
        p.setFont(font)
        label_x = margin + icon_size + 4
        p.drawText(label_x, top_gap, w - label_x - margin, icon_size, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        bar_y = top_gap + icon_size + margin + 6
        bar_x = margin
        area_w = w - margin * 2
        bar_w = max(6, (area_w - (self._BAR_COUNT - 1) * self._BAR_SPACING) // self._BAR_COUNT)
        bar_w = min(bar_w, 28)

        for i in range(self._BAR_COUNT):
            x = bar_x + i * (bar_w + self._BAR_SPACING)
            active = i < self._level
            if active:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(self._ACTIVE_COLOR)
            else:
                p.setPen(QPen(self._INACTIVE_BORDER, 1))
                p.setBrush(self._INACTIVE_COLOR)
            p.drawRoundedRect(x, bar_y, bar_w, self._BAR_HEIGHT, self._BAR_RADIUS, self._BAR_RADIUS)
        p.end()


class TrucksPanel(_EditorTabMixin, QWidget):
    _FILTER_BTN = 'QPushButton { background: transparent; color: #CCC;border: none; border-radius: 0; padding: 2px;font-size: 11px; font-weight: bold; min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px; }QPushButton:checked { border: none; border-bottom: 2px solid #F0B800; background: transparent; }QPushButton:hover:!checked { }'
    _FILTER_BTN_COND = 'QPushButton { background: transparent; color: #CCC;border: 1px solid #3a3a3a; border-radius: 6px; padding: 4px 8px;font-size: 11px; font-weight: bold; }QPushButton:checked { border: 1px solid #F0B800; color: #F0B800; background: transparent; }QPushButton:hover:!checked { border-color: #F0B800; color: #FFF; }'
    _FILTER_BTN_ALL = 'QPushButton { background: transparent; color: #CCC;border: none; border-radius: 0; padding: 2px;font-size: 11px; font-weight: bold; min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px; }QPushButton:checked { border: none; border-bottom: 2px solid #F0B800; background: transparent; }QPushButton:hover:!checked { }'
    _STEP_BTN = 'QPushButton { background: rgba(30, 30, 30, 220); color: #CCC;border: 1px solid #2A2A2A; border-radius: 6px; font-weight: bold; font-size: 18px; }QPushButton:hover { border-color: #F0B800; color: #FFF; }'
    _GARAGE_COUNT_STYLE = 'QLabel { background: rgba(30, 30, 30, 220); color: #F0B800;border: 1px solid #2A2A2A; border-radius: 6px; padding: 8px 12px;font-size: 14px; font-weight: bold; }'

    def __init__(self, categories, conditions, parent=None):
        super().__init__(parent)
        self.filter_buttons = []
        self.condition_filter_buttons = []
        self.setStyleSheet('background: transparent; border: none;')
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(0)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet(StyleManager.get_style('splitter'))
        splitter.addWidget(self._build_left_column(categories, conditions))
        splitter.addWidget(self._build_right_column())
        splitter.setSizes([440, 860])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        outer.addWidget(splitter, 1)

    def _build_left_column(self, categories, conditions):
        column = QScrollArea()
        column.setWidgetResizable(True)
        column.setMinimumWidth(StyleManager.TRUCK_LIST_MIN_WIDTH)
        column.setStyleSheet('QScrollArea { background: transparent; border: none; }')
        column.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        column.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        inner = QWidget()
        inner.setStyleSheet('background: transparent; border: none;')
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(10)
        trucks_card, trucks_layout = self._build_trucks_list_card()
        self.truck_search = QLineEdit()
        self.truck_search.setPlaceholderText('Search trucks...')
        self.truck_search.setStyleSheet(self._LIST_SEARCH_STYLE)
        self.truck_search.setClearButtonEnabled(True)
        trucks_layout.addWidget(self.truck_search)
        self.truck_list = QListWidget()
        self.truck_list.setObjectName('truckList')
        self.truck_list.setIconSize(QSize(64, 36))
        self.truck_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.truck_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        StyleManager.apply_list_scroll_style(self.truck_list)
        self.truck_list_panel = ListScrollPanel(self.truck_list, 'truckListScroll')
        trucks_layout.addWidget(self.truck_list_panel, 1)
        filter_card = QFrame()
        filter_card.setObjectName('settingsSection')
        filter_card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        filter_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        filter_card.setMinimumWidth(0)
        filter_layout = QVBoxLayout(filter_card)
        filter_layout.setContentsMargins(16, 10, 16, 10)
        filter_layout.setSpacing(0)
        cats_row = QHBoxLayout()
        cats_row.setSpacing(4)
        cats_row.setContentsMargins(0, 0, 0, 0)
        def _set_btn_icon(btn, icon_name):
            if not icon_name:
                return
            color = '#FFF' if btn.isChecked() else '#777'
            px = _ui_icon_pixmap(icon_name, 20, colorize=color)
            if not px.isNull():
                btn.setIcon(QIcon(px))
                btn.setIconSize(QSize(20, 20))

        all_btn = QPushButton()
        all_btn.setToolTip('All')
        all_btn.setProperty('cat', 'All')
        all_btn.setProperty('icon_name', 'ui_request_all_icon')
        all_btn.setCheckable(True)
        all_btn.setChecked(True)
        all_btn.setStyleSheet(self._FILTER_BTN_ALL)
        _set_btn_icon(all_btn, 'ui_request_all_icon')
        all_btn.toggled.connect(lambda checked, b=all_btn, n='ui_request_all_icon': _set_btn_icon(b, n))
        cats_row.addWidget(all_btn)
        self._all_filter_btn = all_btn
        self.filter_buttons.append(all_btn)
        for cat in categories:
            if cat == 'All':
                continue
            btn = QPushButton()
            btn.setToolTip(cat)
            btn.setProperty('cat', cat)
            btn.setCheckable(True)
            btn.setStyleSheet(self._FILTER_BTN)
            icon_name = TRUCK_CATEGORY_ICONS.get(cat)
            if icon_name:
                btn.setProperty('icon_name', icon_name)
                _set_btn_icon(btn, icon_name)
                btn.toggled.connect(lambda checked, b=btn, n=icon_name: _set_btn_icon(b, n))
            cats_row.addWidget(btn)
            self.filter_buttons.append(btn)
        cats_row.addStretch()
        cats_widget = QWidget()
        cats_widget.setStyleSheet('background: transparent; border: none;')
        cats_widget.setLayout(cats_row)
        cats_scroll = QScrollArea()
        cats_scroll.setWidget(cats_widget)
        cats_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        cats_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cats_scroll.setWidgetResizable(True)
        cats_scroll.setStyleSheet('QScrollArea { background: transparent; border: none; } QScrollBar:horizontal { background: rgba(255,255,255,8); height: 4px; border-radius: 2px; } QScrollBar::handle:horizontal { background: rgba(255,255,255,30); border-radius: 2px; min-width: 20px; } QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }')
        cats_scroll.setMinimumHeight(38)
        cats_scroll.setMaximumHeight(38)
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedWidth(1)
        sep.setStyleSheet('background: rgba(255,255,255,20); border: none;')
        sep.setMinimumHeight(24)
        self._type_filter_label = QLabel('All')
        self._type_filter_label.setStyleSheet('QLabel { color: #999; font-size: 12px; font-weight: bold; background: transparent; border: none; padding: 0; }')
        def _update_type_label():
            for btn in self.filter_buttons:
                if btn.isChecked():
                    self._type_filter_label.setText(btn.property('cat'))
                    break
        for btn in self.filter_buttons:
            btn.toggled.connect(_update_type_label)
        cats_hull = QHBoxLayout()
        cats_hull.setSpacing(8)
        cats_hull.setContentsMargins(0, 0, 0, 0)
        cats_hull.addWidget(cats_scroll)
        cats_hull.addWidget(sep)
        cats_hull.addWidget(self._type_filter_label)
        cats_hull.addStretch()
        filter_layout.addLayout(cats_hull)
        layout.addWidget(filter_card)
        layout.addWidget(trucks_card, 1)
        condition_card, condition_layout = self._section_card('CONDITION')
        condition_row = QHBoxLayout()
        condition_row.setSpacing(6)
        condition_row.setContentsMargins(0, 0, 0, 0)
        for label in conditions:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(label == 'All')
            btn.setMinimumHeight(26)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setStyleSheet(self._FILTER_BTN_COND)
            condition_row.addWidget(btn)
            self.condition_filter_buttons.append(btn)
        condition_layout.addLayout(condition_row)
        layout.addWidget(condition_card)
        bulk_card, bulk_layout = self._section_card('BULK ACTIONS')
        row = QHBoxLayout()
        row.setSpacing(6)
        self.unlock_all_btn = StyleManager.create_button('Unlock', ghost=True)
        self.unlock_all_btn.setMinimumHeight(26)
        self.unlock_all_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.lock_all_btn = StyleManager.create_button('Lock', ghost=True)
        self.lock_all_btn.setMinimumHeight(26)
        self.lock_all_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.garage_all_btn = StyleManager.create_button('Garage +', ghost=True)
        self.garage_all_btn.setMinimumHeight(26)
        self.garage_all_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.ungarage_all_btn = StyleManager.create_button('Garage -', ghost=True)
        self.ungarage_all_btn.setMinimumHeight(26)
        self.ungarage_all_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row.addWidget(self.unlock_all_btn, 1)
        row.addWidget(self.lock_all_btn, 1)
        row.addWidget(self.garage_all_btn, 1)
        row.addWidget(self.ungarage_all_btn, 1)
        bulk_layout.addLayout(row)
        layout.addWidget(bulk_card)
        layout.addStretch()
        column.setWidget(inner)
        return column

    _TRUCKS_COUNT_STYLE = (
        'QLabel { color: #999; font-size: 11px; font-weight: bold;'
        ' background: transparent; border: none; padding: 0; margin: 0; }'
    )

    def _build_trucks_list_card(self):
        card = QFrame()
        card.setObjectName('settingsSection')
        card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)
        title = QLabel('TRUCKS')
        title.setStyleSheet(StyleManager.get_style('settings_section_title'))
        self.trucks_count_label = QLabel('')
        self.trucks_count_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.trucks_count_label.setStyleSheet(self._TRUCKS_COUNT_STYLE)
        header_row.addWidget(title)
        header_row.addStretch(1)
        header_row.addWidget(self.trucks_count_label)
        layout.addLayout(header_row)
        return card, layout

    def set_trucks_count(self, visible, pool=None):
        if not pool and visible <= 0:
            self.trucks_count_label.setText('')
            return
        search_active = bool(self.truck_search.text().strip())
        category_active = any(btn.isChecked() and btn is not self._all_filter_btn for btn in self.filter_buttons)
        condition_active = any(btn.isChecked() and btn.text() != 'All' for btn in self.condition_filter_buttons)
        if (search_active or category_active or condition_active) and pool is not None:
            text = f'{visible} / {pool}'
        else:
            text = str(visible)
        self.trucks_count_label.setText(text)

    def _build_garage_content(self):
        self.garage_label = QLabel('0')
        self.garage_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.garage_label.setStyleSheet(self._GARAGE_COUNT_STYLE)
        self.garage_label.setMinimumHeight(30)
        self.garage_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.garage_sub_btn = QPushButton('−')
        self.garage_sub_btn.setFixedSize(36, 36)
        self.garage_sub_btn.setStyleSheet(self._STEP_BTN)
        self.garage_add_btn = QPushButton('+')
        self.garage_add_btn.setFixedSize(36, 36)
        self.garage_add_btn.setStyleSheet(self._STEP_BTN)
        adjust_row = QHBoxLayout()
        adjust_row.setSpacing(8)
        adjust_row.addWidget(self.garage_sub_btn)
        adjust_row.addWidget(self.garage_add_btn)
        adjust_wrap = QWidget()
        adjust_wrap.setStyleSheet('background: transparent; border: none;')
        adjust_wrap.setLayout(adjust_row)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.setContentsMargins(0, 0, 0, 0)
        copies_label = QLabel('Copies')
        copies_label.setStyleSheet('color: #999; font-size: 11px; font-weight: bold; background: transparent; border: none;')
        row.addWidget(copies_label)
        row.addWidget(self.garage_label)
        row.addWidget(adjust_wrap)
        row.addStretch()
        w = QWidget()
        w.setStyleSheet('background: transparent; border: none;')
        w.setLayout(row)
        return w

    def _build_actions_content(self):
        self.toggle_truck_btn = StyleManager.create_button('Unlock', action_button=True)
        self.toggle_truck_btn.setEnabled(False)
        self.toggle_truck_btn.setMinimumHeight(36)
        self.toggle_truck_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.new_badge_btn = StyleManager.create_button('Clear New Badges', ghost=True)
        self.new_badge_btn.setToolTip("Clear the 'New' indicators on unlocked trucks (newUnlockedTrucks)")
        self.new_badge_btn.setMinimumHeight(36)
        self.new_badge_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.toggle_truck_btn, 1)
        row.addWidget(self.new_badge_btn, 1)
        w = QWidget()
        w.setStyleSheet('background: transparent; border: none;')
        w.setLayout(row)
        return w

    def _build_right_column(self):
        column = QWidget()
        column.setStyleSheet('background: transparent; border: none;')
        layout = QVBoxLayout(column)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(10)

        preview_frame = QFrame()
        preview_frame.setObjectName('truckPreview')
        preview_frame.setStyleSheet('background: transparent; border: none;')
        preview_layout = QGridLayout(preview_frame)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(0)

        self.truck_image_label = ScalableImageLabel(min_width=240, min_height=160)
        preview_layout.addWidget(self.truck_image_label, 0, 0, 2, 1)
        preview_layout.setRowStretch(0, 1)
        preview_layout.setRowStretch(1, 0)

        self._stats_overlay = QFrame(preview_frame)
        self._stats_overlay.setStyleSheet('background: transparent; border: none;')
        self._stats_overlay.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        ol = QVBoxLayout(self._stats_overlay)
        ol.setContentsMargins(10, 10, 0, 0)
        self._stats_card = QFrame()
        self._stats_card.setObjectName('statsOverlay')
        self._stats_card.setStyleSheet(
            'QFrame#statsOverlay { background: rgba(18,18,22,55);'
            ' border: 1px solid rgba(255,255,255,4); border-radius: 8px; }'
        )
        self._stats_card.setFixedWidth(240)
        self._stats_layout = QVBoxLayout(self._stats_card)
        self._stats_layout.setContentsMargins(12, 10, 12, 10)
        self._stats_layout.setSpacing(3)
        self._stats_widgets = {}
        for sf in ('tractionType', 'speedType', 'handlingType', 'weightType'):
            sb = StatBarWidget(sf, STAT_NAMES[sf], 3, STAT_ICONS.get(sf))
            self._stats_widgets[sf] = sb
            self._stats_layout.addWidget(sb)

        self._drivetrain_widget = QWidget()
        self._drivetrain_widget.setStyleSheet('background: transparent; border: none;')
        self._dt_layout = QHBoxLayout(self._drivetrain_widget)
        self._dt_layout.setContentsMargins(4, 4, 0, 0)
        self._dt_layout.setSpacing(20)
        self._dt_labels = {}
        self._dt_icon_labels = {}
        for df in DRIVETRAIN_FIELDS:
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(44, 44)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_lbl.setStyleSheet('background: transparent; border: none;')
            icon_name = DRIVETRAIN_ICONS.get(df)
            if icon_name:
                px = _ui_icon_pixmap(icon_name, 42, colorize='#555')
                if not px.isNull():
                    icon_lbl.setPixmap(px)
            icon_lbl.setToolTip(DRIVETRAIN_NAMES.get(df, df))
            self._dt_layout.addWidget(icon_lbl)
            self._dt_labels[df] = icon_lbl
            self._dt_icon_labels[df] = icon_lbl
        self._dt_layout.addStretch()
        self._drivetrain_widget.setVisible(False)
        dt_divider = QFrame()
        dt_divider.setFrameShape(QFrame.Shape.HLine)
        dt_divider.setFixedHeight(1)
        dt_divider.setStyleSheet('background: rgba(255,255,255,12); border: none;')
        self._stats_layout.addWidget(dt_divider)
        self._stats_layout.addWidget(self._drivetrain_widget)

        self._caps_card = QFrame()
        self._caps_card.setObjectName('capsOverlay')
        self._caps_card.setStyleSheet(
            'QFrame#capsOverlay { background: rgba(18,18,22,55);'
            ' border: 1px solid rgba(255,255,255,4); border-radius: 8px; }'
        )
        self._caps_layout = QHBoxLayout(self._caps_card)
        self._caps_card.setFixedWidth(240)
        self._caps_layout.setContentsMargins(16, 6, 10, 6)
        self._caps_layout.setSpacing(8)
        self._caps_card.setVisible(False)

        name_plate = QFrame()
        name_plate.setObjectName('previewNamePlate')
        name_plate.setStyleSheet(self._PREVIEW_NAME_PLATE)
        name_plate_layout = QHBoxLayout(name_plate)
        name_plate_layout.setContentsMargins(14, 8, 14, 8)
        self.truck_name_label = QLabel('')
        self.truck_name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.truck_name_label.setWordWrap(True)
        self.truck_name_label.setTextFormat(Qt.TextFormat.RichText)
        self.truck_name_label.setStyleSheet(self._PREVIEW_NAME_STYLE)
        name_plate_layout.addWidget(self.truck_name_label, 1)
        name_plate.setFixedWidth(240)

        self._stats_card.setVisible(False)
        self._caps_card.setVisible(False)
        ol.addWidget(name_plate, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        ol.addSpacing(4)
        ol.addWidget(self._stats_card, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        ol.addSpacing(6)
        ol.addWidget(self._caps_card, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        ol.addStretch()
        self._stats_overlay.setVisible(False)
        preview_layout.addWidget(self._stats_overlay, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        preview_layout.setColumnStretch(0, 1)
        layout.addWidget(preview_frame, 1)

        bottom_card = QFrame()
        bottom_card.setObjectName('bottomControls')
        bottom_card.setStyleSheet(
            'QFrame#bottomControls { background: rgba(22,22,22,220);'
            ' border: 1px solid #2A2A2A; border-radius: 10px; }'
        )
        bottom_row = QHBoxLayout(bottom_card)
        bottom_row.setContentsMargins(14, 8, 14, 8)
        bottom_row.setSpacing(12)
        bottom_row.addWidget(self._build_garage_content())
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedWidth(1)
        sep.setStyleSheet('background: rgba(255,255,255,12); border: none;')
        bottom_row.addWidget(sep)
        bottom_row.addWidget(self._build_actions_content())
        layout.addWidget(bottom_card)
        return column

    STAT_FIELDS = ('tractionType', 'speedType', 'handlingType', 'weightType')

    def set_stats(self, truck_id):
        s = _TRUCK_STATS.get(truck_id, {})
        shown = 0
        for sf in self.STAT_FIELDS:
            enum_val = s.get(sf, '')
            level = stat_bar_level(sf, enum_val)
            w = self._stats_widgets.get(sf)
            if w:
                w.set_level(level)
                shown += 1

        for df in DRIVETRAIN_FIELDS:
            lbl = self._dt_labels.get(df)
            if lbl:
                enum_val = s.get(df, '')
                color = '#555'
                if enum_val == 'ENGAGABLE':
                    color = '#FFF'
                elif enum_val == 'ALWAYS_ON':
                    color = '#F0B800'
                icon_name = DRIVETRAIN_ICONS.get(df)
                px = _ui_icon_pixmap(icon_name, 36, colorize=color) if icon_name else QPixmap()
                if not px.isNull():
                    lbl.setPixmap(px)
                lbl.setToolTip(f'{DRIVETRAIN_NAMES.get(df, df)}: {drivetrain_label(df, enum_val)}')
        self._drivetrain_widget.setVisible(True)
        visible = shown > 0
        self._stats_card.setVisible(visible)
        self._stats_overlay.setVisible(visible)

    def set_capabilities(self, truck_id):
        while self._caps_layout.count():
            item = self._caps_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        cap_data = _TRUCK_STATS.get(truck_id, {}).get('capabilities', {})
        shown = 0
        for cap_key in sorted(cap_data.keys()):
            if cap_key == 'sarTruck':
                continue
            icon_name = CAPABILITY_ICONS.get(cap_key)
            if not icon_name:
                continue
            px = _ui_icon_pixmap(icon_name, 22)
            if px.isNull():
                continue
            label = QLabel()
            label.setPixmap(px.scaled(22, 22, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            label.setToolTip(CAPABILITY_NAMES.get(cap_key, cap_key))
            label.setFixedSize(26, 26)
            label.setStyleSheet('background: transparent; border: none;')
            self._caps_layout.addWidget(label)
            shown += 1
        if shown:
            self._caps_layout.addStretch()
        self._caps_card.setVisible(shown > 0)
