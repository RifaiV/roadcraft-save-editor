"""Difficulty, Settings and Backups tabs.

Part of the panels package (split from the former panels.py; code unchanged)."""
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout, QSpinBox, QFrame, QListWidget, QSizePolicy, QWidget
from PyQt6.QtCore import Qt, pyqtSignal
from style import StyleManager
from constants import DIFFICULTY_PRESETS, DIFFICULTY_BOOL_SETTINGS, DIFFICULTY_STEPPER_SETTINGS, DIFFICULTY_SETTING_ICONS, LABEL_AUTO_BACKUP, LABEL_MAX_BACKUPS, LABEL_BACKUP_FOLDER, LABEL_BACKUP_FOLDER_DESC, PLACEHOLDER_BACKUP_FOLDER, BUTTON_BROWSE_FOLDER, BUTTON_USE_DEFAULT_FOLDER, SETTINGS_PAGE_TITLE, SETTINGS_PAGE_SUBTITLE, DIFFICULTY_PAGE_TITLE, DIFFICULTY_PAGE_SUBTITLE, LABEL_BACKUP_MANAGER, LABEL_BACKUP_MANAGER_DESC, LABEL_ABOUT_CONTENT
from panels.common import (
    ListScrollPanel,
    ToggleSwitch,
    _EditorTabMixin,
    _build_tab_page_header,
    _make_level_combo,
    _settings_block,
    _settings_row,
)


class DifficultyPanel(QWidget):
    modified = pyqtSignal()
    _PRESET_INFO = {
        'Normal': ('○', 'Balanced — fuel off, all settings at Normal, standard recovery'),
        'Trivial': ('◔', 'Easiest — fuel off, free vehicles (Trivial), minimal quarry/bridges, Normal recovery/concrete'),
        'Easy': ('◑', 'Easy — fuel on, low costs (Easy/Normal), reduced rewards, Normal recovery/concrete'),
        'Tough': ('◕', 'Tough — fuel on, fewer convoys, Tough costs (3), Hard quarry/vehicle, Normal recovery'),
        'Hard': ('◉', 'Hard — fuel, convoy terrain wear, Hard costs (3-4), Very Hard recovery, Hard concrete'),
        'Impossible': ('●', 'Impossible — max fuel cost, Impossible recovery, max concrete, tiny quarry'),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent; border: none;')
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._preset_buttons = {}
        self._active_preset = None
        self._checkboxes = {}
        self._combos = {}
        self._loaded_keys = set()  # Track which keys were explicitly in the save
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(14)
        layout.addWidget(_build_tab_page_header(DIFFICULTY_PAGE_TITLE, DIFFICULTY_PAGE_SUBTITLE))
        layout.addWidget(self._build_presets_section())
        layout.addWidget(self._build_toggles_section())
        layout.addWidget(self._build_levels_section())
        layout.addStretch(1)

    @staticmethod
    def _section_card(title):
        card = QFrame()
        card.setObjectName('settingsSection')
        card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        outer = QVBoxLayout(card)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.setSpacing(12)
        header = QLabel(title)
        header.setStyleSheet(StyleManager.get_style('settings_section_title'))
        outer.addWidget(header)
        return (card, outer)

    def _build_presets_section(self):
        card, layout = self._section_card('PRESETS')
        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        for name, (icon, desc) in self._PRESET_INFO.items():
            btn = StyleManager.create_button(f'  {icon}  {name}  ', ghost=True)
            btn.setMinimumWidth(80)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setToolTip(desc)
            btn.clicked.connect(lambda checked, n=name: self._apply_preset(n))
            self._preset_buttons[name] = btn
            preset_row.addWidget(btn, 1)
        layout.addLayout(preset_row)
        return card

    def _build_toggles_section(self):
        card, layout = self._section_card('TOGGLES')
        for key, label, desc, default in DIFFICULTY_BOOL_SETTINGS:
            toggle = ToggleSwitch(checked=default)
            toggle.setToolTip(desc)
            toggle.toggled.connect(self._on_setting_changed)
            self._checkboxes[key] = toggle
            layout.addWidget(_settings_row(
                label, toggle, desc, icon_name=DIFFICULTY_SETTING_ICONS.get(key),
                colorize='#F0B800',
            ))
        return card

    def _build_levels_section(self):
        card, layout = self._section_card('DIFFICULTY LEVELS')
        for key, (label, levels) in DIFFICULTY_STEPPER_SETTINGS.items():
            combo = _make_level_combo(levels, self._on_setting_changed)
            self._combos[key] = combo
            layout.addWidget(_settings_row(
                label, combo, icon_name=DIFFICULTY_SETTING_ICONS.get(key),
                colorize='#F0B800',
            ))
        return card

    def _update_preset_highlight(self, preset_name=None):
        for name, btn in self._preset_buttons.items():
            btn.setStyleSheet(StyleManager.get_style('action_button' if name == preset_name else 'ghost_button'))

    def _detect_preset(self):
        current = self.get_difficulty_data()
        for name, values in DIFFICULTY_PRESETS.items():
            match = True
            for k, v in values.items():
                if self._loaded_keys and k not in self._loaded_keys:
                    continue
                if current.get(k) != v:
                    match = False
                    break
            if match:
                return name
        return None

    def _apply_preset(self, name):
        values = DIFFICULTY_PRESETS.get(name, {})
        for key, toggle in self._checkboxes.items():
            if key in values:
                toggle.blockSignals(True)
                toggle.setChecked(bool(values[key]))
                toggle.blockSignals(False)
        for key, combo in self._combos.items():
            if key in values:
                target = int(values[key])
                combo.blockSignals(True)
                for i in range(combo.count()):
                    if combo.itemData(i) == target:
                        combo.setCurrentIndex(i)
                        break
                combo.blockSignals(False)
        self._active_preset = name
        self._update_preset_highlight(name)
        self.modified.emit()

    def _on_setting_changed(self, *_args):
        self.modified.emit()
        detected = self._detect_preset()
        if detected != self._active_preset:
            self._active_preset = detected
            self._update_preset_highlight(detected)

    def get_difficulty_data(self):
        result = {}
        for key, toggle in self._checkboxes.items():
            result[key] = toggle.isChecked()
        for key, combo in self._combos.items():
            result[key] = combo.currentData()
        return result

    def set_difficulty_data(self, data):
        if not isinstance(data, dict):
            data = {}
        # Track which keys were explicitly provided in the save
        self._loaded_keys = set(data.keys())
        for key, toggle in self._checkboxes.items():
            default = next((d for k, _, _, d in DIFFICULTY_BOOL_SETTINGS if k == key), True)
            toggle.blockSignals(True)
            toggle.setChecked(bool(data.get(key, default)))
            toggle.blockSignals(False)
        for key, combo in self._combos.items():
            try:
                val = int(data.get(key, 0))
            except (TypeError, ValueError, OverflowError):
                val = 0
            combo.blockSignals(True)
            matched = False
            for i in range(combo.count()):
                if combo.itemData(i) == val:
                    combo.setCurrentIndex(i)
                    matched = True
                    break
            if not matched:
                items = [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]
                items.sort(key=lambda x: abs(x[1] - val))
                combo.setCurrentIndex(combo.findData(items[0][1]))
            combo.blockSignals(False)
        detected = self._detect_preset()
        self._active_preset = detected
        self._update_preset_highlight(detected)


class SettingsPanel(QWidget):

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent; border: none;')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(_build_tab_page_header(SETTINGS_PAGE_TITLE, SETTINGS_PAGE_SUBTITLE))
        top_row = QHBoxLayout()
        top_row.setSpacing(14)
        top_row.setAlignment(Qt.AlignmentFlag.AlignTop)
        top_row.addWidget(self._build_backup_section(config), 3)
        top_row.addWidget(self._build_about_section(), 2)
        layout.addLayout(top_row)

    @staticmethod
    def _section_card(title, subtitle=None):
        return _EditorTabMixin._section_card(title, subtitle)

    @staticmethod
    def _divider():
        return _EditorTabMixin._divider()

    def _build_backup_section(self, config):
        card, layout = self._section_card('BACKUP', 'Automatic copies created before each save.')
        self.auto_backup_toggle = ToggleSwitch(checked=config.get('auto_backup', True))
        layout.addWidget(_settings_row(LABEL_AUTO_BACKUP, self.auto_backup_toggle, 'Keep a restore point before overwriting your save.'))
        layout.addWidget(self._divider())
        self.backup_count_spin = QSpinBox()
        self.backup_count_spin.setMinimum(1)
        self.backup_count_spin.setMaximum(20)
        self.backup_count_spin.setValue(config.get('backup_count', 5))
        self.backup_count_spin.setFixedWidth(72)
        self.backup_count_spin.setStyleSheet(StyleManager.get_style('spinbox'))
        layout.addWidget(_settings_row(LABEL_MAX_BACKUPS, self.backup_count_spin, 'Oldest backups are removed when this limit is exceeded.'))
        layout.addWidget(self._divider())
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.backup_folder_entry = StyleManager.create_input_field(PLACEHOLDER_BACKUP_FOLDER)
        self.backup_folder_entry.setReadOnly(True)
        self.browse_backup_folder_btn = StyleManager.create_button(BUTTON_BROWSE_FOLDER, ghost=True)
        self.reset_backup_folder_btn = StyleManager.create_button(BUTTON_USE_DEFAULT_FOLDER, ghost=True)
        path_row.addWidget(self.backup_folder_entry, 1)
        path_row.addWidget(self.browse_backup_folder_btn)
        path_row.addWidget(self.reset_backup_folder_btn)
        path_widget = QWidget()
        path_widget.setStyleSheet('background: transparent; border: none;')
        path_widget.setLayout(path_row)
        layout.addWidget(_settings_block(LABEL_BACKUP_FOLDER, LABEL_BACKUP_FOLDER_DESC, path_widget))
        return card

    def _build_about_section(self):
        card, layout = self._section_card('ABOUT')
        about_content = QLabel()
        about_content.setTextFormat(Qt.TextFormat.RichText)
        about_content.setOpenExternalLinks(True)
        about_content.setText(LABEL_ABOUT_CONTENT)
        about_content.setWordWrap(True)
        about_content.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        about_content.setStyleSheet(StyleManager.get_style('settings_about_body'))
        layout.addWidget(about_content)
        layout.addStretch(1)
        return card


class BackupsPanel(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent; border: none;')
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        card = QFrame()
        card.setObjectName('settingsSection')
        card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 18)
        cl.setSpacing(12)
        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title = QLabel(LABEL_BACKUP_MANAGER.upper())
        title.setStyleSheet(StyleManager.get_style('settings_section_title'))
        subtitle = QLabel(LABEL_BACKUP_MANAGER_DESC)
        subtitle.setStyleSheet(StyleManager.get_style('settings_section_subtitle'))
        subtitle.setWordWrap(True)
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header_row.addLayout(title_col, 1)
        self.manual_backup_btn = StyleManager.create_button('Create Backup', action_button=True)
        header_row.addWidget(self.manual_backup_btn, 0, Qt.AlignmentFlag.AlignTop)
        cl.addLayout(header_row)
        toolbar = QFrame()
        toolbar.setObjectName('settingsToolbar')
        toolbar.setStyleSheet(StyleManager.get_style('settings_toolbar'))
        btn_row = QHBoxLayout(toolbar)
        btn_row.setContentsMargins(10, 8, 10, 8)
        btn_row.setSpacing(8)
        self.refresh_btn = StyleManager.create_button('Refresh', ghost=True)
        self.restore_btn = StyleManager.create_button('Restore', ghost=True)
        self.open_folder_btn = StyleManager.create_button('Open Folder', ghost=True)
        self.delete_btn = StyleManager.create_button('Delete', ghost=True)
        for btn in (self.refresh_btn, self.restore_btn, self.open_folder_btn, self.delete_btn):
            btn_row.addWidget(btn)
        btn_row.addStretch(1)
        cl.addWidget(toolbar)
        self.backup_list = QListWidget()
        StyleManager.apply_list_scroll_style(self.backup_list)
        self.backup_list_panel = ListScrollPanel(self.backup_list, 'backupListScroll')
        self.backup_list_panel.setMinimumHeight(220)
        cl.addWidget(self.backup_list_panel, 1)
        self.info_label = QLabel('Load a save file to view its backups.')
        self.info_label.setStyleSheet(StyleManager.get_style('settings_row_desc'))
        self.info_label.setWordWrap(True)
        cl.addWidget(self.info_label)
        outer.addWidget(card, 1)
