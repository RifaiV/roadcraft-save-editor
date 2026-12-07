"""Home tab: detected save slots and save summary.

Part of the panels package (split from the former panels.py; code unchanged)."""
import os
import re
import json
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QFrame, QSizePolicy, QWidget
from PyQt6.QtGui import QColor, QPixmap, QPainter, QImage
from PyQt6.QtCore import Qt, pyqtSignal, QByteArray, QRectF
from PyQt6.QtSvg import QSvgRenderer
from style import StyleManager
from constants import BUTTON_OPEN_SAVE_FILE, get_roadcraft_save_path, detect_save_files
from utils import display_path, resource_path
from panels.common import (
    _APP_ROOT,
    _EditorTabMixin,
    _pixmap_cache,
    clear_layout,
)
from panels.customization_art import (
    compose_company_logo_pixmap,
    compose_livery_pixmap,
)


class HomePanel(_EditorTabMixin, QWidget):
    save_selected = pyqtSignal(str)
    browse_requested = pyqtSignal()
    _STAT_VALUE = 'QLabel { color: #F0B800; font-size: 32px; font-weight: bold; background: transparent; border: none; padding: 0; }'
    _STAT_LABEL = 'QLabel { color: #999; font-size: 12px; font-weight: 600; letter-spacing: 1px; background: transparent; border: none; padding: 0; }'
    _STAT_VALUE_LG = 'QLabel { color: #F0B800; font-size: 38px; font-weight: bold; background: transparent; border: none; padding: 0; }'
    _STAT_CARD = 'QFrame { background: rgba(255,255,255,4); border: 1px solid #2A2A2A; border-radius: 8px; }'
    _COMPANY_NAME = 'QLabel { color: #F0B800; font-size: 30px; font-weight: bold; background: transparent; border: none; }'
    _FILE_SUB = 'QLabel { color: #777; font-size: 12px; background: transparent; border: none; }'
    _SLOT_INACTIVE = 'QPushButton {background-color: rgba(28, 28, 28, 180); color: #AAA;border: 1px solid #2A2A2A; border-radius: 6px; padding: 8px 12px;font-size: 11px; font-weight: 600; text-align: left;}QPushButton:hover { background-color: rgba(240, 184, 0, 10);border-color: #F0B800; color: #DDD; }'
    _SLOT_ACTIVE = 'QPushButton {background-color: rgba(240, 184, 0, 14); color: #F0B800;border: 1px solid #F0B800; border-radius: 6px; padding: 8px 12px;font-size: 11px; font-weight: 600; text-align: left;}'
    _USER_INNER = 'QFrame#homeUserCard {background-color: rgba(28, 28, 28, 140); border: 1px solid #2A2A2A;border-radius: 8px; padding: 10px 12px;}'
    _PREVIEW_IMAGE = 'QLabel { background: transparent; border: none; padding: 0; }'
    _ICON_FILES = {
        'money': 'ui_main_menu_currency_icon',
        'xp': 'ui_objectives_secondary_minimap_icon',
        'trucks': 'ui_building_menu_truck_icon',
        'levels': 'ui_icon_maplayers_quarry',
        'garage': 'ui_markers_building',
        'user': 'ui_avatar',  
        'company': 'ui_multiplayer_empty_member_icon',
        'lock': 'lock',
    }

    @staticmethod
    @_pixmap_cache(64)
    def _icon(name):
        fname = HomePanel._ICON_FILES.get(name, name)
        svg_path = None
        for rel_dir in (os.path.join('game_data', 'images', 'ui'), os.path.join('assets', 'ui')):
            cand = resource_path(os.path.join(rel_dir, f'{fname}.svg'))
            if os.path.isfile(cand):
                svg_path = cand
                break
        if svg_path:
            with open(svg_path, 'rb') as f:
                svg_data = f.read()
            renderer = QSvgRenderer(QByteArray(svg_data))
            if renderer.isValid():
                img = QImage(96, 96, QImage.Format.Format_ARGB32)
                img.fill(QColor(0, 0, 0, 0))
                painter = QPainter(img)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                renderer.render(painter, QRectF(0, 0, 96, 96))
                painter.end()
                return QPixmap.fromImage(img).scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        for rel_dir in (os.path.join('game_data', 'images', 'ui'), os.path.join('assets', 'ui')):
            png_path = resource_path(os.path.join(rel_dir, f'{fname}.png'))
            if os.path.isfile(png_path):
                pm = QPixmap(png_path)
                if not pm.isNull():
                    return pm.scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        return QPixmap()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent; border: none;')
        self._slot_buttons = {}
        self._active_path = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(18)
        top_row = QHBoxLayout()
        top_row.setSpacing(14)
        top_row.addWidget(self._build_profile_section(), 1)
        top_row.addWidget(self._build_stats_section(), 3)
        outer.addLayout(top_row)
        saves_card, saves_layout = self._section_card('DETECTED SAVES')
        self._saves_container = QWidget()
        self._saves_container.setStyleSheet('background: transparent; border: none;')
        self._users_flow = QHBoxLayout(self._saves_container)
        self._users_flow.setContentsMargins(0, 0, 0, 0)
        self._users_flow.setSpacing(12)
        self._users_flow.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        saves_layout.addWidget(self._saves_container, 1)
        outer.addWidget(saves_card, 1)
        file_card, file_layout = self._section_card('CURRENT SAVE')
        file_row = QHBoxLayout()
        file_row.setSpacing(10)
        self._file_entry = QLineEdit()
        self._file_entry.setReadOnly(True)
        self._file_entry.setStyleSheet(StyleManager.get_style('input_field'))
        self._file_entry.setPlaceholderText('Browse for a save file...')
        browse_btn = StyleManager.create_button(BUTTON_OPEN_SAVE_FILE, action_button=True)
        browse_btn.clicked.connect(self.browse_requested.emit)
        file_row.addWidget(self._file_entry, 1)
        file_row.addWidget(browse_btn)
        file_layout.addLayout(file_row)
        outer.addWidget(file_card)

    def _build_profile_section(self):
        card, layout = self._section_card('COMPANY')
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        name_card = QFrame()
        name_card.setStyleSheet(HomePanel._STAT_CARD)
        ncl = QVBoxLayout(name_card)
        ncl.setSpacing(3)
        ncl.setContentsMargins(14, 12, 14, 12)
        self._company_name_label = QLabel('Not loaded')
        self._company_name_label.setStyleSheet(self._COMPANY_NAME)
        self._company_name_label.setWordWrap(True)
        ncl.addWidget(self._company_name_label)
        self._file_subtitle_label = QLabel('No save loaded')
        self._file_subtitle_label.setStyleSheet(self._FILE_SUB)
        ncl.addWidget(self._file_subtitle_label)
        layout.addWidget(name_card)
        brand = QWidget()
        brand.setStyleSheet('background: transparent; border: none;')
        bh = QHBoxLayout(brand)
        bh.setSpacing(12)
        bh.setContentsMargins(0, 6, 0, 0)
        logo_card = QFrame()
        logo_card.setStyleSheet(HomePanel._STAT_CARD)
        lv = QVBoxLayout(logo_card)
        lv.setSpacing(4)
        lv.setContentsMargins(12, 10, 12, 10)
        self._logo_preview_label = QLabel()
        self._logo_preview_label.setFixedSize(96, 96)
        self._logo_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo_preview_label.setStyleSheet(self._PREVIEW_IMAGE)
        lv.addWidget(self._logo_preview_label, alignment=Qt.AlignmentFlag.AlignCenter)
        bh.addWidget(logo_card)
        liv_card = QFrame()
        liv_card.setStyleSheet(HomePanel._STAT_CARD)
        lv2 = QVBoxLayout(liv_card)
        lv2.setSpacing(4)
        lv2.setContentsMargins(10, 8, 10, 8)
        self._livery_preview_label = QLabel()
        self._livery_preview_label.setFixedSize(84, 84)
        self._livery_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._livery_preview_label.setStyleSheet(self._PREVIEW_IMAGE)
        lv2.addWidget(self._livery_preview_label, alignment=Qt.AlignmentFlag.AlignCenter)
        bh.addWidget(liv_card)
        layout.addWidget(brand)
        layout.addStretch(1)
        return card

    def _build_stats_section(self):
        card, layout = self._section_card('SAVE STATISTICS')
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._stats_host = QWidget()
        self._stats_host.setStyleSheet('background: transparent; border: none;')
        self._stats_layout = QVBoxLayout(self._stats_host)
        self._stats_layout.setContentsMargins(8, 6, 8, 12)
        self._stats_layout.setSpacing(12)
        self._stats_row1 = QHBoxLayout()
        self._stats_row1.setSpacing(12)
        self._stats_row2 = QHBoxLayout()
        self._stats_row2.setSpacing(12)
        self._stats_layout.addLayout(self._stats_row1)
        self._stats_layout.addLayout(self._stats_row2)
        layout.addWidget(self._stats_host)
        return card

    @staticmethod
    def _stat_cell(value, label, icon=None, large=False):
        cell = QFrame()
        cell.setStyleSheet(HomePanel._STAT_CARD)
        cell.setMinimumSize(90, 86 if not large else 104)
        cell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        cl = QVBoxLayout(cell)
        cl.setSpacing(5 if not large else 6)
        cl.setContentsMargins(12, 10, 12, 10)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.setContentsMargins(0, 0, 0, 0)
        if icon is not None and not icon.isNull():
            sz = 30 if not large else 38
            icon_lbl = QLabel()
            icon_lbl.setPixmap(icon.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            icon_lbl.setFixedSize(sz, sz)
            top.addWidget(icon_lbl)
        ll = QLabel(label.upper())
        ll.setStyleSheet(HomePanel._STAT_LABEL)
        top.addWidget(ll)
        top.addStretch(1)
        cl.addLayout(top)
        vl = QLabel(str(value))
        vl.setStyleSheet(HomePanel._STAT_VALUE_LG if large else HomePanel._STAT_VALUE)
        cl.addWidget(vl)
        return cell

    def _on_detected_clicked(self, path):
        self.save_selected.emit(path)

    _company_cache = {}
    _COMPANY_RE = re.compile(rb'"companyName"\s*:\s*"((?:[^"\\]|\\.)*)"')

    @staticmethod
    def _peek_company(save_path, save_codec=None):
        """Company name of a save slot for the Home cards (cached by path, mtime and size)."""
        try:
            st = os.stat(save_path)
        except OSError:
            return ''
        key = (os.path.abspath(save_path), st.st_mtime_ns, st.st_size)
        cached = HomePanel._company_cache.get(key)
        if cached is not None:
            return cached
        company = ''
        try:
            from lib.save_codec import SaveCodec

            # A fresh codec per slot: decode_file() stores detection state on the codec,
            # and the editor's own codec must keep the state of the loaded save.
            codec = SaveCodec(xor_key=getattr(save_codec, '_xor_key', None))
            _, decompressed = codec.decode_file(save_path)
            if decompressed:
                m = HomePanel._COMPANY_RE.search(decompressed)
                if m:
                    company = json.loads(b'"' + m.group(1) + b'"')
        except Exception:
            company = ''
        HomePanel._company_cache[key] = company
        return company

    def refresh_detected_saves(self, save_codec=None):
        self._slot_buttons.clear()
        clear_layout(self._users_flow)
        saves = detect_save_files()
        base = get_roadcraft_save_path()
        if not saves:
            empty = QLabel('No saves auto-detected. Use Open Save File below to browse.')
            empty.setStyleSheet(StyleManager.get_style('settings_row_desc'))
            empty.setWordWrap(True)
            self._users_flow.addWidget(empty)
            return
        import datetime as _dt
        for uid, slots in saves.items():
            card = QFrame()
            card.setObjectName('homeUserCard')
            card.setStyleSheet(self._USER_INNER)
            card.setMinimumWidth(220)
            card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
            cl = QVBoxLayout(card)
            cl.setSpacing(8)
            cl.setContentsMargins(0, 0, 0, 0)
            hdr = QHBoxLayout()
            hdr.setSpacing(8)
            avatar = QLabel()
            pix = self._icon('company')
            if not pix.isNull():
                avatar.setPixmap(pix)
            avatar.setFixedSize(28, 28)
            avatar.setScaledContents(True)
            avatar.setStyleSheet('background: transparent; border: none;')
            name_lbl = QLabel(uid)
            name_lbl.setStyleSheet(StyleManager.get_style('settings_row_title'))
            name_lbl.setWordWrap(True)
            hdr.addWidget(avatar)
            hdr.addWidget(name_lbl, 1)
            cl.addLayout(hdr)
            for slot in sorted(slots, reverse=True):
                path = os.path.join(base, uid, 'Main', 'save', slot, 'CompleteSave')
                company = self._peek_company(path, save_codec)
                try:
                    mtime = _dt.datetime.fromtimestamp(os.path.getmtime(path))
                    date_str = mtime.strftime('%b %d  %H:%M')
                except OSError:
                    date_str = ''
                if company:
                    label = f'{slot}  ·  {company}  ·  {date_str}'
                else:
                    label = f'{slot}  ·  {date_str}'
                btn = QPushButton(label)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda checked, p=path: self._on_detected_clicked(p))
                cl.addWidget(btn)
                self._slot_buttons[path] = btn
            self._users_flow.addWidget(card)
        self._apply_active_highlight()

    def _apply_active_highlight(self):
        for path, btn in self._slot_buttons.items():
            if self._active_path and os.path.normcase(path) == os.path.normcase(self._active_path):
                btn.setStyleSheet(self._SLOT_ACTIVE)
            else:
                btn.setStyleSheet(self._SLOT_INACTIVE)

    def set_file_path(self, path):
        self._file_entry.setText(display_path(path))
        self._active_path = path
        self._apply_active_highlight()

    def set_summary(self, data=None):
        if not data:
            data = {'file_path': '', 'money': 0, 'xp': 0, 'company': 'Not loaded', 'unlocked_trucks': 0, 'total_trucks': 0, 'levels_unlocked': 0, 'levels_completed': 0, 'total_levels': 0, 'garage_trucks': 0}
        file_name = os.path.basename(data.get('file_path', '')) or 'No save loaded'
        last_map = (data.get('last_map') or '').strip()
        company = data.get('company', '—') or '—'
        self._company_name_label.setText(company)
        self._file_subtitle_label.setText(f'{file_name}  ·  Last map: {last_map}' if last_map else file_name)
        stats = [('money', f"${data.get('money', 0):,}", 'Money'), ('xp', f"{data.get('xp', 0):,}", 'Experience'), ('trucks', f"{data.get('unlocked_trucks', 0)} / {data.get('total_trucks', 0)}", 'Trucks'), ('maps', f"{data.get('levels_unlocked', 0)} / {data.get('total_levels', 0)}", 'Maps'), ('garage', str(data.get('garage_trucks', 0)), 'Garage')]
        # The stat cells show only these values: keep them when nothing changed instead of
        # destroying and recreating all five cells (labels and preview are still refreshed).
        if stats == getattr(self, '_last_summary_stats', None):
            self._update_customization_preview(data)
            return
        self._last_summary_stats = stats
        clear_layout(self._stats_row1, recursive=True)
        clear_layout(self._stats_row2, recursive=True)
        icons = {'money': self._icon('money'), 'xp': self._icon('xp'), 'trucks': self._icon('trucks'), 'maps': self._icon('levels'), 'garage': self._icon('garage')}
        money_cell = self._stat_cell(stats[0][1], stats[0][2], icons.get('money'), large=True)
        self._stats_row1.addWidget(money_cell, 1)
        xp_cell = self._stat_cell(stats[1][1], stats[1][2], icons.get('xp'), large=True)
        self._stats_row1.addWidget(xp_cell, 1)
        for col, key in enumerate(('trucks', 'maps', 'garage')):
            idx = {'trucks': 2, 'maps': 3, 'garage': 4}[key]
            val, lbl = stats[idx][1], stats[idx][2]
            cell = self._stat_cell(val, lbl, icons.get(key))
            self._stats_row2.addWidget(cell, 1)
        self._update_customization_preview(data)

    def _update_customization_preview(self, data):
        logo_pm = compose_company_logo_pixmap(data.get('logo_icon'), data.get('logo_color'), data.get('bg_style'), data.get('bg_color'), size=96)
        if logo_pm.isNull():
            self._logo_preview_label.clear()
        else:
            self._logo_preview_label.setPixmap(logo_pm)
        livery_key = data.get('livery_material') or data.get('livery')
        livery_pm = compose_livery_pixmap(livery_key, size=84)
        if livery_pm.isNull():
            self._livery_preview_label.clear()
        else:
            self._livery_preview_label.setPixmap(livery_pm)
