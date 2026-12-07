"""Map objectives editor dialog, category tiles, section headers and rows.

Part of the panels package (split from the former panels.py; code unchanged)."""
from PyQt6.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QFrame, QSizePolicy, QScrollArea, QWidget, QDialog
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from style import StyleManager
from lib.map_objectives import sync_objective_key_state, count_display_objectives, entry_matches_display_filter
from panels.common import (
    ToggleSwitch,
    _EditorTabMixin,
    clear_layout,
    _hex_to_rgb,
    _load_ui_svg_icon,
    _ui_icon_pixmap,
)


_OBJECTIVE_CATEGORY_META = (
    ('Goals',  'Main Objectives',             ('Main Goal',),                   '#F0B800', 'ui_objectives_primary_sq'),
    ('Tasks',  'Completed Objectives',        ('Main Task', 'Objective Step'),  '#D4A017', 'ui_objectives_primary_sq'),
    ('Side',   'Side Objectives',             'Side Objective',                 '#4CAF50', 'ui_objectives_secondary_sq'),
    ('Routes', 'Infrastructure Requests Completed', 'Infrastructure Request',   '#4A90D9', 'ui_maplayers_infrastructure_icon'),
    ('Steps',  'Sub-Steps',                   'Task Step',                      '#7A7A7A', 'ui_objectives_primary_sq'),
)


_OBJECTIVE_SECTION_ORDER = (
    'Main Goal',
    'Main Task',
    'Objective Step',
    'Task Step',
    'Side Objective',
    'Infrastructure Request',
    'Map Prop',
    'Other',
)


_SECTION_HEADER_LABELS = {
    'Main Goal':             'MAIN OBJECTIVES',
    'Main Task':             'TASKS',
    'Objective Step':        'OBJECTIVE STEPS',
    'Task Step':             'SUB-STEPS',
    'Side Objective':        'SIDE OBJECTIVES',
    'Infrastructure Request': 'ROUTES',
    'Map Prop':              'MAP PROPS',
    'Other':                 'OTHER',
}


_SECTION_HEADER_COLORS = {
    'Main Goal':             '#F0B800',
    'Main Task':             '#D4A017',
    'Objective Step':        '#B8922E',
    'Task Step':             '#7A7A7A',
    'Side Objective':        '#4CAF50',
    'Infrastructure Request': '#4A90D9',
    'Map Prop':              '#666666',
    'Other':                 '#888888',
}


_DIALOG_FILTER_LABELS = {
    'All':    'All',
    'Goals':  'Main Objectives',
    'Tasks':  'Completed Objectives',
    'Side':   'Side Objectives',
    'Routes': 'Infrastructure Requests',
    'Steps':  'Sub-Steps',
}


_DIALOG_FILTERS = ('All', 'Goals', 'Tasks', 'Side', 'Routes', 'Steps')


_section_header_icons = {
    'Main Goal':             'ui_objectives_primary_sq',
    'Main Task':             'ui_objectives_primary_sq',
    'Objective Step':        'ui_objectives_primary_sq',
    'Task Step':             None,
    'Side Objective':        'ui_objectives_secondary_sq',
    'Infrastructure Request': 'ui_maplayers_infrastructure_icon',
    'Map Prop':              None,
    'Other':                 None,
}


def _available_dialog_filters(objectives):
    if not objectives:
        return ['All']
    available = ['All']
    for filt in _DIALOG_FILTERS[1:]:
        _, total = count_display_objectives(objectives, filt)
        if total > 0:
            available.append(filt)
    return available


def _objective_matches_filter(item, filt):
    return entry_matches_display_filter(item, filt)


class ObjectiveCategoryTile(QFrame):
    """Category tile shown on the Maps panel."""
    clicked = pyqtSignal()

    def __init__(self, meta, horizontal=False, parent=None):
        super().__init__(parent)
        self._meta = meta
        self.setObjectName('objectiveCategoryTile')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        accent = meta[3]

        self.setFixedHeight(360)
        self.setMinimumWidth(120)

        rgb = _hex_to_rgb(accent)
        self._base_style = (
            f'QFrame#objectiveCategoryTile {{'
            f' background: qlineargradient(x1:0, y1:0, x2:0, y2:1,'
            f'   stop:0 rgba(30,30,30,200), stop:1 rgba(22,22,22,200));'
            f' border: 1px solid rgba({rgb}, 0.20);'
            f' border-radius: 12px; }}'
            f'QFrame#objectiveCategoryTile:hover {{'
            f' border: 1px solid rgba({rgb}, 0.45);'
            f' background: qlineargradient(x1:0, y1:0, x2:0, y2:1,'
            f'   stop:0 rgba(36,36,36,200), stop:1 rgba(28,28,28,200)); }}'
        )
        self.setStyleSheet(self._base_style)

        col = QVBoxLayout(self)
        col.setContentsMargins(14, 16, 14, 12)
        col.setSpacing(8)

        icon_lbl = QLabel()
        icon_icon = meta[4]
        if icon_icon:
            pix = _ui_icon_pixmap(icon_icon, size=96, colorize=accent)
            if not pix.isNull():
                icon_lbl.setPixmap(pix)
                icon_lbl.setFixedSize(104, 104)
            else:
                icon_lbl.setText('◎')
                icon_lbl.setFixedSize(104, 104)
        else:
            icon_lbl.setText('◎')
            icon_lbl.setFixedSize(104, 104)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(
            f'QLabel {{ color: {accent}; font-size: 40px; font-weight: bold;'
            f' background: rgba(18,18,22,200); border: 1px solid rgba({rgb}, 0.15);'
            f' border-radius: 52px; }}'
        )
        col.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignHCenter)

        info_row = QVBoxLayout()
        info_row.setSpacing(3)
        self._title_lbl = QLabel(meta[1])
        self._title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl.setStyleSheet(
            f'QLabel {{ color: #E0E0E0; font-size: 18px; font-weight: 600;'
            f' background: transparent; border: none; }}'
        )
        info_row.addWidget(self._title_lbl)

        self._count_lbl = QLabel('')
        self._count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._count_lbl.setStyleSheet(
            'QLabel { color: #777; font-size: 14px; font-weight: 500;'
            ' background: transparent; border: none; }'
        )
        info_row.addWidget(self._count_lbl)
        col.addLayout(info_row)

        self._prog_bar = QProgressBar()
        self._prog_bar.setRange(0, 100)
        self._prog_bar.setValue(0)
        self._prog_bar.setFixedHeight(6)
        self._prog_bar.setTextVisible(False)
        self._prog_bar.setStyleSheet(
            f'QProgressBar {{ background: rgba(255,255,255,6); border: none; border-radius: 2px; }}'
            f'QProgressBar::chunk {{ background: {accent}; border-radius: 2px; }}'
        )
        col.addWidget(self._prog_bar)

    def update_counts(self, objectives):
        done, total = count_display_objectives(objectives, self._meta[0])
        all_done = total > 0 and done == total
        self._apply_style(all_done)
        accent = self._meta[3]
        if total > 0:
            pct = int(round(done / total * 100))
            if all_done:
                self._count_lbl.setStyleSheet(
                    f'QLabel {{ color: {accent}; font-size: 10px; font-weight: 600;'
                    f' background: transparent; border: none; }}'
                )
                self._count_lbl.setText(f'{done}/{total} ✓')
            else:
                self._count_lbl.setStyleSheet(
                    'QLabel { color: #777; font-size: 10px; font-weight: 500;'
                    ' background: transparent; border: none; }'
                )
                self._count_lbl.setText(f'{done}/{total}')
            if self._prog_bar is not None:
                self._prog_bar.setValue(pct)
        else:
            self._count_lbl.setText('')
            if self._prog_bar is not None:
                self._prog_bar.setValue(0)
        self.setToolTip(f'{self._meta[1]}: {done} of {total} complete' if total else self._meta[1])

    def _apply_style(self, complete):
        accent = self._meta[3]
        rgb = _hex_to_rgb(accent)
        opacity = '0.45' if complete else '0.20'
        self._base_style = (
            f'QFrame#objectiveCategoryTile {{'
            f' background: qlineargradient(x1:0, y1:0, x2:0, y2:1,'
            f'   stop:0 rgba(30,30,30,200), stop:1 rgba(22,22,22,200));'
            f' border: 1px solid rgba({rgb}, {opacity});'
            f' border-radius: 8px; }}'
            f'QFrame#objectiveCategoryTile:hover {{'
            f' border: 1px solid rgba({rgb}, 0.45);'
            f' background: qlineargradient(x1:0, y1:0, x2:0, y2:1,'
            f'   stop:0 rgba(36,36,36,200), stop:1 rgba(28,28,28,200)); }}'
        )
        self.setStyleSheet(self._base_style)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class ObjectiveSectionHeader(QFrame):
    def __init__(self, title, accent='#F0B800', icon_name=None, parent=None):
        super().__init__(parent)
        self.setObjectName('objectiveSectionHeader')
        bg_color = f'rgba({_hex_to_rgb(accent)}, 0.10)'
        self.setStyleSheet(
            f'QFrame#objectiveSectionHeader {{ background: {bg_color};'
            f' border: none; border-radius: 6px; }}'
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 5, 10, 5)
        row.setSpacing(8)
        if icon_name:
            icon_lbl = QLabel()
            pix = _ui_icon_pixmap(icon_name, size=16, colorize=accent)
            if not pix.isNull():
                icon_lbl.setPixmap(pix)
            else:
                icon_lbl.setText('●')
                icon_lbl.setStyleSheet(
                    f'QLabel {{ color: {accent}; font-size: 8px; background: transparent; border: none; }}'
                )
            icon_lbl.setFixedSize(20, 20)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            dot = QLabel('●')
            dot.setStyleSheet(
                f'QLabel {{ color: {accent}; font-size: 8px; background: transparent; border: none; }}'
            )
            row.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
        name = QLabel(title)
        name.setStyleSheet(
            f'QLabel {{ color: {accent}; font-size: 10px; font-weight: bold; letter-spacing: 1px;'
            f' background: transparent; border: none; }}'
        )
        row.addWidget(name, 1)


class ObjectivesEditorDialog(QDialog):
    objectives_changed = pyqtSignal()

    def __init__(self, objectives, map_name='', initial_filter='All', from_save=True, parent=None):
        super().__init__(parent)
        self._objectives = objectives or []
        available = _available_dialog_filters(self._objectives)
        self._filter = initial_filter if initial_filter in available else 'All'
        self._rows = []
        self._row_aggregates = {}
        self._filter_buttons = {}
        self.setWindowTitle(f'Objectives — {map_name}' if map_name else 'Objectives Editor')
        self.setMinimumSize(620, 460)
        self.resize(860, 640)
        self.setStyleSheet(
            'QDialog { background-color: #0D0D0D; color: #EBEBEB; }'
            'QDialog QLabel { color: #CCC; background: transparent; border: none; }'
        )
        import sys
        if sys.platform == 'win32':
            try:
                import ctypes
                hwnd = int(self.winId())
                val = ctypes.c_int(1)
                dwm = ctypes.windll.dwmapi
                if dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val)) != 0:
                    dwm.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
                cap = ctypes.c_int(0x000D0D0D)
                dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), ctypes.sizeof(cap))
            except Exception:
                pass
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        header_card = QFrame()
        header_card.setObjectName('objectivesDialogHeader')
        header_card.setStyleSheet(
            'QFrame#objectivesDialogHeader {'
            '  background-color: #141517;'
            '  border: 1px solid #2A2D33;'
            '  border-bottom: 2px solid rgba(240, 184, 0, 95);'
            '  border-radius: 10px;'
            '}'
        )
        header_layout = QVBoxLayout(header_card)
        header_layout.setContentsMargins(18, 14, 18, 14)
        header_layout.setSpacing(10)
        kicker = QLabel('OBJECTIVES')
        kicker.setStyleSheet('color: #F0B800; font-size: 10px; font-weight: bold; letter-spacing: 1.4px;')
        header_layout.addWidget(kicker)
        title_row = QHBoxLayout()
        title_row.setSpacing(12)
        icon = QLabel()
        pix = _load_ui_svg_icon('ui_objectives_secondary_minimap_icon', 28, '#F0B800')
        if not pix.isNull():
            icon.setPixmap(pix)
        icon.setFixedSize(32, 32)
        title_row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_col.setContentsMargins(0, 0, 0, 0)
        title = QLabel(map_name or 'Map Objectives')
        title.setStyleSheet('font-size: 19px; font-weight: bold; color: #F5F5F5;')
        title_col.addWidget(title)
        title_row.addLayout(title_col, 1)
        header_layout.addLayout(title_row)
        prog_row = QHBoxLayout()
        prog_row.setSpacing(10)
        prog_row.setContentsMargins(0, 0, 0, 0)
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setFixedHeight(10)
        self._progress.setTextVisible(False)
        self._progress.setStyleSheet(
            'QProgressBar { background: #1E1E1E; border: 1px solid #2E2E2E; border-radius: 5px; }'
            'QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0,'
            ' stop:0 #D49B00, stop:0.6 #F0B800, stop:1 #FFD940); border-radius: 4px; }'
        )
        prog_row.addWidget(self._progress, 1)
        self._progress_lbl = QLabel('')
        self._progress_lbl.setStyleSheet('font-family: Consolas; color: #F0B800; font-size: 11px; font-weight: bold;')
        self._progress_lbl.setFixedWidth(84)
        self._progress_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        prog_row.addWidget(self._progress_lbl)
        header_layout.addLayout(prog_row)
        root.addWidget(header_card)

        if not self._objectives:
            empty_card = QFrame()
            empty_card.setStyleSheet(StyleManager.get_style('settings_section_card'))
            empty_layout = QVBoxLayout(empty_card)
            empty_layout.setContentsMargins(24, 28, 24, 28)
            empty = QLabel(
                'No objective data for this map.' if from_save else 'Visit this map in-game once so its save file exists.'
            )
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet('color: #888; font-size: 13px;')
            empty_layout.addWidget(empty)
            root.addWidget(empty_card, 1)
            footer = self._build_dialog_footer(show_bulk=False)
            root.addLayout(footer)
            return

        body_card = QFrame()
        body_card.setObjectName('objectivesDialogBody')
        card_style = StyleManager.get_style('settings_section_card')
        card_style = card_style.replace('QFrame {', 'QFrame { border: 1px solid rgba(255,255,255,8);')
        body_card.setStyleSheet(card_style)
        body_layout = QVBoxLayout(body_card)
        body_layout.setContentsMargins(16, 14, 16, 14)
        body_layout.setSpacing(12)
        self._search = QLineEdit()
        self._search.setPlaceholderText('Search by name, description, or ID...')
        self._search.setStyleSheet(_EditorTabMixin._LIST_SEARCH_STYLE)
        self._search.setClearButtonEnabled(True)
        # Debounced: rebuild once typing pauses for 150 ms instead of on every keystroke.
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(150)
        self._search_timer.timeout.connect(self._rebuild_list)
        self._search.textChanged.connect(lambda _text: self._search_timer.start())
        body_layout.addWidget(self._search)
        if len(available) > 1:
            filter_row = QHBoxLayout()
            filter_row.setSpacing(6)
            filter_row.setContentsMargins(0, 0, 0, 0)
            _chip_accent = {
                'All':    '#E8C040',
                'Goals':  '#F0B800',
                'Tasks':  '#D4A017',
                'Side':   '#4CAF50',
                'Routes': '#4A90D9',
                'Steps':  '#7A7A7A',
            }
            for key in available:
                display = _DIALOG_FILTER_LABELS.get(key, key)
                accent  = _chip_accent.get(key, '#888')
                chip_style = (
                    f'QPushButton {{ background: rgba(22,22,22,220); color: #AAA;'
                    f' border: 1px solid #333; border-radius: 12px;'
                    f' padding: 5px 13px; font-size: 10px; font-weight: bold; min-height: 26px; }}'
                    f'QPushButton:checked {{ background: {accent}; color: #111;'
                    f' border: 1px solid {accent}; }}'
                    f'QPushButton:hover:!checked {{ border-color: {accent};'
                    f' color: {accent}; background: rgba(34,34,34,230); }}'
                )
                btn = QPushButton(display)
                btn.setCheckable(True)
                btn.setProperty('filter_key', key)
                btn.setChecked(key == self._filter)
                btn.setStyleSheet(chip_style)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _c, b=btn: self._set_filter(b.property('filter_key')))
                filter_row.addWidget(btn)
                self._filter_buttons[key] = btn
            filter_row.addStretch()
            body_layout.addLayout(filter_row)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet('QScrollArea { background: transparent; border: none; }')
        StyleManager.hide_native_scrollbars(self._scroll)
        self._list_host = QWidget()
        self._list_host.setStyleSheet('background: transparent;')
        self._list_layout = QVBoxLayout(self._list_host)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(8)
        self._list_layout.addStretch(1)
        self._scroll.setWidget(self._list_host)
        body_layout.addWidget(self._scroll, 1)
        root.addWidget(body_card, 1)
        root.addLayout(self._build_dialog_footer(show_bulk=True))
        self._rebuild_list()

    def _build_dialog_footer(self, show_bulk=True):
        footer = QVBoxLayout()
        footer.setSpacing(12)
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFixedHeight(1)
        divider.setStyleSheet('background: #2A2A2A; border: none;')
        footer.addWidget(divider)
        row = QHBoxLayout()
        row.setSpacing(8)
        if show_bulk:
            self._complete_btn = StyleManager.create_button('Complete All', ghost=True)
            self._reset_btn = StyleManager.create_button('Reset All', ghost=True)
            self._complete_btn.clicked.connect(lambda: self.set_all_finished(True))
            self._reset_btn.clicked.connect(lambda: self.set_all_finished(False))
            row.addWidget(self._complete_btn)
            row.addWidget(self._reset_btn)
        row.addStretch()
        close_btn = StyleManager.create_button('Close')
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        footer.addLayout(row)
        return footer

    def _set_filter(self, label):
        self._filter = label
        for key, btn in self._filter_buttons.items():
            btn.setChecked(key == label)
        self._stop_search_timer()
        self._rebuild_list()

    def _stop_search_timer(self):
        """Cancel a pending debounced rebuild; returns True if one was pending."""
        timer = getattr(self, '_search_timer', None)
        if timer is not None and timer.isActive():
            timer.stop()
            return True
        return False

    def _sync_header(self):
        done, total = count_display_objectives(self._objectives, 'All')
        pct = int(round((done / total) * 100)) if total else 0
        self._progress.setValue(pct)
        if total:
            self._progress_lbl.setText(f'{done} / {total}')
            self._progress.setToolTip(f'{done} of {total} objectives complete ({pct}%)')
        else:
            self._progress_lbl.setText('')

    def _clear_list_layout(self):
        clear_layout(self._list_layout)

    def _add_section_header(self, category):
        accent = _SECTION_HEADER_COLORS.get(category, '#F0B800')
        label  = _SECTION_HEADER_LABELS.get(category, category.upper())
        icon   = _section_header_icons.get(category)
        self._list_layout.addWidget(ObjectiveSectionHeader(label, accent, icon))

    def _key_aggregates(self):
        """Per objective key: (every entry finished, sorted distinct type labels), in one pass."""
        agg = {}
        for o in self._objectives:
            entry = agg.get(o.key)
            if entry is None:
                entry = agg[o.key] = [True, set()]
            if not o.finished:
                entry[0] = False
            entry[1].add(o.type_label)
        return {key: (finished, sorted(types)) for key, (finished, types) in agg.items()}

    def _add_objective_row(self, index, item):
        key = item.key
        aggregate = self._row_aggregates.get(key)
        if aggregate is None:  # not built by _rebuild_list (or key not in the list)
            aggregate = self._key_aggregates().get(key, (True, []))
        finished, parts = aggregate
        subtitle = item.display_subtitle or item.category
        if len(parts) > 1:
            subtitle = f"{' + '.join(parts)} — {subtitle}" if subtitle else ' + '.join(parts)
        row = ObjectiveRow(
            index,
            item.label,
            subtitle,
            item.category,
            finished,
        )
        row.toggled.connect(lambda _=False, i=index: self._on_row_toggled(i))
        self._list_layout.addWidget(row)
        self._rows.append(row)

    def _rebuild_list(self):
        self._clear_list_layout()
        self._rows = []
        self._row_aggregates = self._key_aggregates()
        query = self._search.text().strip().lower() if hasattr(self, '_search') else ''
        visible = []
        for index, item in enumerate(self._objectives):
            if not _objective_matches_filter(item, self._filter):
                continue
            hay = ' '.join((item.label, item.display_subtitle, item.key, item.category)).lower()
            if query and query not in hay:
                continue
            visible.append((index, item))
        shown_keys = set()
        if self._filter == 'All':
            grouped = {}
            for index, item in visible:
                grouped.setdefault(item.category, []).append((index, item))
            for category in _OBJECTIVE_SECTION_ORDER:
                entries = grouped.get(category)
                if not entries:
                    continue
                self._add_section_header(category)
                for index, item in entries:
                    if item.key in shown_keys:
                        continue
                    shown_keys.add(item.key)
                    self._add_objective_row(index, item)
            for category, entries in grouped.items():
                if category in _OBJECTIVE_SECTION_ORDER:
                    continue
                self._add_section_header(category)
                for index, item in entries:
                    if item.key in shown_keys:
                        continue
                    shown_keys.add(item.key)
                    self._add_objective_row(index, item)
        else:
            for index, item in visible:
                if item.key in shown_keys:
                    continue
                shown_keys.add(item.key)
                self._add_objective_row(index, item)
        if not visible:
            empty_card = QFrame()
            empty_card.setStyleSheet(
                'QFrame { background: rgba(20, 20, 20, 180); border: 1px dashed #333; border-radius: 8px; }'
            )
            empty_layout = QVBoxLayout(empty_card)
            empty_layout.setContentsMargins(20, 24, 20, 24)
            empty = QLabel('No objectives match the current search or filter.')
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet('color: #777; font-size: 12px; background: transparent; border: none;')
            empty_layout.addWidget(empty)
            self._list_layout.addWidget(empty_card)
        self._list_layout.addStretch(1)
        self._sync_header()

    def _on_row_toggled(self, index):
        if not (0 <= index < len(self._objectives)):
            return
        row = next((r for r in self._rows if r.objective_index() == index), None)
        if row is None:
            return
        finished = row.is_done()
        key = self._objectives[index].key
        sync_objective_key_state(self._objectives, key, finished)
        for other in self._rows:
            other_index = other.objective_index()
            if 0 <= other_index < len(self._objectives) and self._objectives[other_index].key == key:
                other.set_done(finished, emit=False)
        self._sync_header()
        self.objectives_changed.emit()

    def set_all_finished(self, finished):
        if self._stop_search_timer():
            self._rebuild_list()  # rows must reflect the current search text first
        query = self._search.text().strip().lower() if hasattr(self, '_search') else ''
        matched_keys = set()
        for item in self._objectives:
            if not _objective_matches_filter(item, self._filter):
                continue
            hay = ' '.join((item.label, item.display_subtitle, item.key, item.category)).lower()
            if query and query not in hay:
                continue
            matched_keys.add(item.key)
        for key in matched_keys:
            sync_objective_key_state(self._objectives, key, finished)
        for row in self._rows:
            row.set_done(finished, emit=False)
        self._sync_header()
        self.objectives_changed.emit()


class ObjectiveRow(QFrame):
    """Single objective entry in the editor dialog.

    Layout:
        [4px accent bar] | [content: title + subtitle + category pill] | [toggle + status]
    """
    toggled = pyqtSignal()

    _ACCENT = {
        'Main Goal':             '#F0B800',
        'Main Task':             '#D4A017',
        'Objective Step':        '#B8922E',
        'Task Step':             '#666666',
        'Side Objective':        '#4CAF50',
        'Infrastructure Request': '#4A90D9',
        'Map Prop':              '#555555',
        'Other':                 '#777777',
    }
    _BADGE_LABEL = {
        'Main Goal':             'GOAL',
        'Main Task':             'TASK',
        'Objective Step':        'STEP',
        'Task Step':             'STEP',
        'Side Objective':        'SIDE',
        'Infrastructure Request': 'ROUTE',
        'Map Prop':              'PROP',
        'Other':                 'OTHER',
    }

    def __init__(self, index, title, subtitle, category, is_done, parent=None):
        super().__init__(parent)
        self.setObjectName('objectiveRow')
        self._index    = index
        self._category = category
        self._accent   = self._ACCENT.get(category, '#888')
        self.setMinimumHeight(62)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 14, 0)
        outer.setSpacing(0)

        stripe = QFrame()
        stripe.setFixedWidth(4)
        stripe.setStyleSheet(
            f'QFrame {{ background: {self._accent}; border-radius: 0px;'
            f' border-top-left-radius: 8px; border-bottom-left-radius: 8px; border: none; }}'
        )
        outer.addWidget(stripe)
        outer.addSpacing(12)

        content = QVBoxLayout()
        content.setSpacing(3)
        content.setContentsMargins(0, 10, 0, 10)

        title_row = QHBoxLayout()
        title_row.setSpacing(7)
        title_row.setContentsMargins(0, 0, 0, 0)
        badge_lbl = self._BADGE_LABEL.get(category, 'OBJ')
        badge = QLabel(badge_lbl)
        badge.setFixedHeight(18)
        badge.setContentsMargins(5, 0, 5, 0)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f'QLabel {{ background: {self._accent}; color: #111; border-radius: 3px;'
            f' font-size: 8px; font-weight: bold; letter-spacing: 0.8px; }}'
        )
        title_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        self._title = QLabel(title)
        self._title.setWordWrap(True)
        self._title.setToolTip(title)
        self._title.setStyleSheet(
            'QLabel { color: #ECECEC; font-size: 12px; font-weight: bold;'
            ' background: transparent; border: none; }'
        )
        title_row.addWidget(self._title, 1)
        content.addLayout(title_row)

        if subtitle:
            self._subtitle = QLabel(subtitle)
            self._subtitle.setWordWrap(True)
            self._subtitle.setToolTip(subtitle)
            self._subtitle.setStyleSheet(
                'QLabel { color: #888; font-size: 10px; background: transparent; border: none; }'
            )
            content.addWidget(self._subtitle)
        else:
            self._subtitle = None

        outer.addLayout(content, 1)

        right_col = QVBoxLayout()
        right_col.setSpacing(3)
        right_col.setContentsMargins(0, 10, 0, 10)
        right_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._toggle = ToggleSwitch(checked=is_done)
        self._toggle.toggled.connect(self._on_toggle)
        right_col.addWidget(self._toggle, 0, Qt.AlignmentFlag.AlignRight)
        self._status = QLabel()
        self._status.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._status.setStyleSheet(
            'QLabel { font-size: 9px; font-weight: bold; background: transparent; border: none; }'
        )
        right_col.addWidget(self._status)
        outer.addLayout(right_col, 0)

        self._apply_style(is_done)

    def objective_index(self):
        return self._index

    def is_done(self):
        return self._toggle.isChecked()

    def _apply_style(self, done):
        if done:
            bg            = f'rgba({_hex_to_rgb(self._accent)}, 0.08)'
            border        = f'rgba({_hex_to_rgb(self._accent)}, 0.25)'
            title_color   = '#E8E8E8'
            status_color  = self._accent
            status_text   = '✓ Complete'
        else:
            bg            = 'rgba(22, 22, 22, 180)'
            border        = 'rgba(255,255,255,6)'
            title_color   = '#C8C8C8'
            status_color  = '#555'
            status_text   = 'Pending'
        self.setStyleSheet(
            f'QFrame#objectiveRow {{ background: {bg}; border: 1px solid {border}; border-radius: 8px; }}'
            f'QFrame#objectiveRow:hover {{ background: rgba(38,38,38,220); border: 1px solid rgba(255,255,255,12); }}'
        )
        self._title.setStyleSheet(
            f'QLabel {{ color: {title_color}; font-size: 12px; font-weight: bold;'
            f' background: transparent; border: none; }}'
        )
        self._status.setText(status_text)
        self._status.setStyleSheet(
            f'QLabel {{ color: {status_color}; font-size: 9px; font-weight: bold;'
            f' background: transparent; border: none; }}'
        )

    def set_done(self, is_done, emit=True):
        self._toggle.blockSignals(True)
        self._toggle.setChecked(bool(is_done))
        self._toggle.blockSignals(False)
        self._apply_style(bool(is_done))
        if emit:
            self.toggled.emit()

    def _on_toggle(self, _checked):
        self._apply_style(self._toggle.isChecked())
        self.toggled.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self._toggle.geometry().contains(event.pos()):
            self.set_done(not self.is_done())
            event.accept()
            return
        super().mousePressEvent(event)
