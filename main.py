import sys
import os
import re
import json
import glob
import shutil
import hashlib
from datetime import datetime
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QPushButton, QFileDialog, QListWidgetItem, QStatusBar, QMessageBox, QFrame, QDialog, QSpinBox, QMenu, QScrollArea
from PyQt6.QtGui import QPixmap, QColor, QIcon, QPainter, QImage, QShortcut, QKeySequence
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtCore import Qt, QSize, QByteArray, QRectF, QTimer

# When frozen, ensure ROADCRAFT_ROOT is set for game detection in main process
if getattr(sys, 'frozen', False):
    if not os.environ.get('ROADCRAFT_ROOT') and os.environ.get('ROADCRAFT_GAME_ROOT'):
        os.environ['ROADCRAFT_ROOT'] = os.environ['ROADCRAFT_GAME_ROOT']

from scripts.lib.common import resolve_game_root, latest_game_mtime
from trucks import TrucksData, TRUCK_CATEGORIES, TRUCK_CONDITIONS, classify_truck, format_truck_list_name, matches_truck_condition, compose_icon_on_plate
from style import StyleManager
from config import Config
from lib.save_codec import SaveCodec, atomic_write_bytes
from lib.background import run_in_background
from lib.game_process import is_game_running
from panels import InlineProgressPanel, HomePanel, DifficultyPanel, BackupsPanel, CustomizationPanel, SettingsPanel, MapsPanel, TrucksPanel, customization_preview_from_save
from lib.save_stats import (
    write_career_stats,
    read_level_fog,
    read_level_buildings,
    level_has_saved_buildings,
    sanitize_buildings_for_save,
    apply_building_done_state,
    snapshot_buildings,
    patch_map_file,
    apply_fog_percent_to_tiles,
    ssl_list,
    ssl_dict,
    merge_ssl_dict,
    merge_ssl_level_ids,
    preserve_ssl_list,
    preserve_ssl_dict,
)
from lib.map_objectives import (
    read_map_objectives,
    read_catalog_objectives,
    map_save_exists,
    map_save_path,
    snapshot_objectives,
    objectives_changed,
)
from utils import resource_path, resource_dirs, display_path
from constants import *
from constants import LOGO_COLOR_MATERIAL_KEYS, MATERIAL_ORDER, LOGO_SAVE_VALUES, BG_SAVE_VALUES
IMAGES_DIR = resource_path(os.path.join('game_data', IMAGES_DIR_NAME))
UI_IMAGES_DIR = resource_path(os.path.join('game_data', IMAGES_DIR_NAME, UI_IMAGES_DIR_NAME))
APP_UI_DIR = resource_path(os.path.join('assets', UI_IMAGES_DIR_NAME))
BACKGROUND_IMAGE = resource_path(os.path.join('assets', UI_IMAGES_DIR_NAME, 'background.jpg'))
ICON_PATH = resource_path(os.path.join('assets', UI_IMAGES_DIR_NAME, 'icon.ico'))

def _idx_from_logo_material(name):
    keys = LOGO_COLOR_MATERIAL_KEYS()
    if name in keys:
        return keys.index(name)
    return -1


def _pad_resources(values, n=8):
    """Copy of a FOB resources list padded with zeros to at least ``n`` slots (empty -> n zeros)."""
    res = list(values) if values else [0] * n
    if len(res) < n:
        res += [0] * (n - len(res))
    return res


def _has_integrity_warning(warnings):
    """True if the decode warnings include a checksum or block-size mismatch."""
    size_prefixes = tuple(w.split('{', 1)[0] for w in (WARNING_DECOMPRESSED_SIZE_MISMATCH, WARNING_COMPRESSED_SIZE_MISMATCH))
    return any(w == WARNING_MD5_MISMATCH or w.startswith(size_prefixes) for w in warnings or ())

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self._modified = False
        self._busy = False
        self.config = Config()
        self.current_save_path = None
        self._loaded_save_path = None
        self._load_warnings = []
        self._integrity_confirm_pending = False  # loaded save failed MD5/size checks; ask before the first save
        self.original_file_content = None
        self.json_data = None
        self.save_codec = SaveCodec(xor_key=self.config.get('xor_key', '') or None)
        self.trucks_data = TrucksData()
        self._locked_set = set()
        self._unlocked_set = set()
        self._garage_set = set()
        self._garage_count = {}
        self._original_locked_set = set()
        self._lock_gold = QPixmap()
        for lock_name in ('lock.svg', 'ui_customization_lock.svg'):
            lock_svg = resource_path(os.path.join('game_data', IMAGES_DIR_NAME, UI_IMAGES_DIR_NAME, lock_name))
            if not os.path.exists(lock_svg):
                lock_svg = resource_path(os.path.join('assets', UI_IMAGES_DIR_NAME, lock_name))
            if not os.path.exists(lock_svg):
                continue
            with open(lock_svg, 'rb') as f:
                svg_data = f.read()
            renderer = QSvgRenderer(QByteArray(svg_data))
            if renderer.isValid():
                img = QImage(256, 256, QImage.Format.Format_ARGB32)
                img.fill(QColor(0, 0, 0, 0))
                p = QPainter(img)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                renderer.render(p, QRectF(0, 0, 256, 256))
                p.end()
                self._lock_gold = QPixmap.fromImage(img)
                break
        if self._lock_gold.isNull():
            self._lock_gold = QPixmap(128, 128)
            self._lock_gold.fill(Qt.GlobalColor.transparent)
        self._original_unlocked_trucks = {}
        self._original_new_unlocked = []
        self._original_new_unlocked_raw = None
        self._new_unlocked_list = []
        self._original_unlocked_levels = set()
        self._original_completed_levels = set()
        self._original_stored_trucks = {}
        self.setWindowTitle(WINDOW_TITLE)
        self.setMinimumSize(*StyleManager.MIN_WINDOW_SIZE)
        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            w = min(StyleManager.DEFAULT_WINDOW_SIZE[0], max(StyleManager.MIN_WINDOW_SIZE[0], int(avail.width() * 0.9)))
            h = min(StyleManager.DEFAULT_WINDOW_SIZE[1], max(StyleManager.MIN_WINDOW_SIZE[1], int(avail.height() * 0.9)))
            self.resize(w, h)
        else:
            self.resize(*StyleManager.DEFAULT_WINDOW_SIZE)
        if os.path.exists(ICON_PATH):
            self.setWindowIcon(QIcon(ICON_PATH))
        self._apply_native_dark_titlebar()
        app = QApplication.instance()
        if app:
            StyleManager.apply_dark_theme(app)
        self._init_ui()
        self.customization_panel.money_spin.valueChanged.connect(self._mark_modified)
        self.customization_panel.xp_spin.valueChanged.connect(self._mark_modified)
        self.customization_panel.company_name_entry.textChanged.connect(self._mark_modified)
        self._setup_shortcuts()
        # Start hidden, check for updates first
        QTimer.singleShot(0, self._check_for_game_updates)

    def _check_for_game_updates(self):
        """Check if game files have changed and run extraction before showing UI."""
        game_root = resolve_game_root(pick_folder=False)
        if not game_root:
            self.show()
            return

        resources_pak = game_root / 'paks' / 'client' / 'resources.pak'
        if not resources_pak.exists():
            self.show()
            return

        # Compare against every game PAK (base data, textures and any DLC packs) so
        # updates that only touch DLC/other content still trigger a re-extract.
        pak_mtime = latest_game_mtime(game_root)
        if not pak_mtime:
            self.show()
            return
        
        # Get writable metadata path (AppData when frozen, project root when dev)
        from scripts.lib.common import get_writable_data_dir
        from utils import _get_bundled_base_dir
        writable_data_dir = get_writable_data_dir()
        metadata_path = writable_data_dir / 'game_data.json'
        bundled_metadata_path = _get_bundled_base_dir() / 'game_data' / 'game_data.json'

        known_mtime = 0
        for candidate in (metadata_path, bundled_metadata_path):
            if candidate.is_file():
                try:
                    with open(candidate, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    known_mtime = max(known_mtime, float(data.get('last_pak_mtime', 0) or 0))
                except Exception:
                    pass

        needs_update = pak_mtime > known_mtime
        if needs_update:
            writable_data_dir.mkdir(parents=True, exist_ok=True)
            self._run_extraction_scripts(pak_mtime, metadata_path, game_root)
        else:
            self.show()
        
    def _run_extraction_scripts(self, mtime, metadata_path, game_root):
        from PyQt6.QtCore import QThread, pyqtSignal
        
        class StreamCapture:
            """Capture stdout/stderr and emit lines in real-time via a callback."""
            def __init__(self, callback):
                self.callback = callback
                self.buffer = ''
                
            def write(self, text):
                if not text:
                    return
                self.buffer += text
                # Process complete lines
                while '\n' in self.buffer:
                    line, self.buffer = self.buffer.split('\n', 1)
                    if line.strip():
                        self.callback(line.strip())
                # Also flush partial lines periodically (for progress without newlines)
                if len(self.buffer) > 80:
                    self.callback(self.buffer.strip())
                    self.buffer = ''
                    
            def flush(self):
                if self.buffer.strip():
                    self.callback(self.buffer.strip())
                    self.buffer = ''
                # Also flush the underlying stdout if needed
                try:
                    sys.__stdout__.flush()
                except:
                    pass
        
        class ExtractionWorker(QThread):
            progress = pyqtSignal(str)
            finished = pyqtSignal(bool, str)
            script_started = pyqtSignal(str)

            def __init__(self):
                super().__init__()
                self._cancelled = False

            def cancel(self):
                self._cancelled = True

            def run(self):
                try:
                    # When frozen, run extraction in-process by importing and calling main()
                    # When dev, run scripts as subprocesses
                    is_frozen = getattr(sys, 'frozen', False)
                    
                    if is_frozen:
                        # Import extraction modules and run directly
                        script_dir = os.path.join(sys._MEIPASS, 'scripts')
                    else:
                        script_dir = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'scripts')
                    
                    scripts = [
                        ('extract_data', 'Updating game data (trucks, maps, buildings)...'),
                        ('extract_images', 'Extracting icons and images...'),
                    ]
                    
                    for module_name, label in scripts:
                        if self._cancelled:
                            self.finished.emit(False, "Cancelled by user")
                            return
                        
                        self.script_started.emit(label)
                        
                        if is_frozen:
                            # Run in-process by importing the module with real-time stdout capture
                            import importlib.util
                            import sys as sys_mod
                            
                            # Add script_dir to path
                            if script_dir not in sys_mod.path:
                                sys_mod.path.insert(0, script_dir)
                            
                            # Import and run the module's main function
                            spec = importlib.util.spec_from_file_location(module_name, os.path.join(script_dir, f"{module_name}.py"))
                            module = importlib.util.module_from_spec(spec)
                            
                            # Set up environment for the module
                            os.environ['ROADCRAFT_ROOT'] = str(game_root)
                            os.environ['ROADCRAFT_GAME_ROOT'] = str(game_root)
                            os.environ['ROADCRAFT_METADATA_PATH'] = str(metadata_path)
                            
                            # Real-time stdout capture
                            stream_capture = StreamCapture(lambda line: self.progress.emit(line))
                            old_stdout = sys.stdout
                            sys.stdout = stream_capture
                            
                            try:
                                spec.loader.exec_module(module)
                                if hasattr(module, 'main'):
                                    module.main()
                            except Exception as e:
                                sys.stdout = old_stdout
                                self.finished.emit(False, f"{module_name} failed: {e}")
                                return
                            finally:
                                # Restore stdout and flush any remaining buffer
                                stream_capture.flush()
                                sys.stdout = old_stdout
                        else:
                            # Run as subprocess in dev mode
                            import subprocess
                            script_path = os.path.join(script_dir, f"{module_name}.py")
                            env = os.environ.copy()
                            env['ROADCRAFT_ROOT'] = str(game_root)
                            env['ROADCRAFT_GAME_ROOT'] = str(game_root)
                            env['ROADCRAFT_METADATA_PATH'] = str(metadata_path)
                            
                            self._proc = subprocess.Popen(
                                [sys.executable, '-u', script_path],
                                stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,
                                text=True,
                                bufsize=0,
                                env=env
                            )
                            
                            while True:
                                if self._cancelled:
                                    self._proc.terminate()
                                    self.finished.emit(False, "Cancelled by user")
                                    return
                                
                                line = self._proc.stdout.readline()
                                if not line and self._proc.poll() is not None:
                                    break
                                if line.strip():
                                    self.progress.emit(line.strip())
                            
                            self._proc.wait()
                            if self._proc.returncode != 0:
                                self.finished.emit(False, f"{module_name} failed with code {self._proc.returncode}")
                                return
                    
                    self.finished.emit(True, "")
                except Exception as e:
                    self.finished.emit(False, str(e))
        
        # Setup Professional Live Progress Dialog
        from PyQt6.QtWidgets import QProgressBar, QTextEdit
        from PyQt6.QtGui import QFont, QTextCursor
        import time

        dlg = QDialog(self)
        dlg.setWindowTitle('RoadCraft Save Editor — Updating Game Data')
        dlg.setMinimumSize(620, 380)
        dlg.resize(680, 440)
        dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
        dlg.setStyleSheet(
            'QDialog { background-color: #0D0D0D; color: #EBEBEB; }'
            'QLabel { background: transparent; border: none; }'
        )
        if os.path.exists(ICON_PATH):
            dlg.setWindowIcon(QIcon(ICON_PATH))
        if sys.platform == 'win32':
            try:
                import ctypes
                hwnd = int(dlg.winId())
                val = ctypes.c_int(1)
                dwm = ctypes.windll.dwmapi
                if dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val)) != 0:
                    dwm.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
                cap = ctypes.c_int(0x000D0D0D)
                dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), ctypes.sizeof(cap))
            except Exception:
                pass

        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        # Header
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(12)
        hdr_text = QVBoxLayout()
        hdr_text.setSpacing(2)
        title_lbl = QLabel('Updating Game Data & Assets')
        title_lbl.setStyleSheet('font-size: 16px; font-weight: bold; color: #F0B800;')
        sub_lbl = QLabel(f'Source: {display_path(str(game_root))}')
        sub_lbl.setStyleSheet('font-size: 11px; color: #8A8A8A;')
        sub_lbl.setWordWrap(True)
        hdr_text.addWidget(title_lbl)
        hdr_text.addWidget(sub_lbl)
        hdr_row.addLayout(hdr_text, 1)

        elapsed_lbl = QLabel('00:00')
        elapsed_lbl.setStyleSheet(
            'font-family: Consolas; font-size: 12px; font-weight: bold; color: #999;'
            'background: #161616; border: 1px solid #2A2A2A; border-radius: 6px; padding: 5px 10px;'
        )
        hdr_row.addWidget(elapsed_lbl, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(hdr_row)

        # Step pills
        pills_row = QHBoxLayout()
        pills_row.setSpacing(8)
        pill_base = (
            'font-size: 11px; font-weight: 600; border-radius: 6px; padding: 5px 12px;'
            'background: #161616; color: #777; border: 1px solid #262626;'
        )
        pill_active = (
            'font-size: 11px; font-weight: bold; border-radius: 6px; padding: 5px 12px;'
            'background: rgba(240, 184, 0, 18); color: #F0B800; border: 1px solid rgba(240, 184, 0, 90);'
        )
        pill_done = (
            'font-size: 11px; font-weight: bold; border-radius: 6px; padding: 5px 12px;'
            'background: rgba(76, 175, 80, 18); color: #4CAF50; border: 1px solid rgba(76, 175, 80, 80);'
        )
        pill_data = QLabel('1. Game Data (JSON)')
        pill_data.setStyleSheet(pill_base)
        pill_imgs = QLabel('2. Trucks, Maps & Icons')
        pill_imgs.setStyleSheet(pill_base)
        pills_row.addWidget(pill_data)
        pills_row.addWidget(pill_imgs)
        pills_row.addStretch(1)
        items_lbl = QLabel('0 items')
        items_lbl.setStyleSheet('font-size: 11px; color: #8A8A8A;')
        pills_row.addWidget(items_lbl)
        layout.addLayout(pills_row)

        # Progress card
        prog_card = QFrame()
        prog_card.setStyleSheet(
            'QFrame { background: #141414; border: 1px solid #262626; border-radius: 8px; }'
        )
        prog_lo = QVBoxLayout(prog_card)
        prog_lo.setContentsMargins(14, 12, 14, 12)
        prog_lo.setSpacing(8)

        status_row = QHBoxLayout()
        stage_lbl = QLabel('Preparing extraction...')
        stage_lbl.setStyleSheet('font-size: 12px; font-weight: 600; color: #EBEBEB;')
        pct_lbl = QLabel('0%')
        pct_lbl.setStyleSheet('font-family: Consolas; font-size: 13px; font-weight: bold; color: #F0B800;')
        status_row.addWidget(stage_lbl, 1)
        status_row.addWidget(pct_lbl, 0)
        prog_lo.addLayout(status_row)

        pbar = QProgressBar()
        pbar.setTextVisible(False)
        pbar.setFixedHeight(10)
        pbar.setRange(0, 1000)
        pbar.setValue(0)
        pbar.setStyleSheet(
            'QProgressBar { background: #1E1E1E; border: 1px solid #2E2E2E; border-radius: 5px; }'
            'QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0,'
            ' stop:0 #D49B00, stop:0.6 #F0B800, stop:1 #FFD940); border-radius: 4px; }'
        )
        prog_lo.addWidget(pbar)

        detail_lbl = QLabel('Scanning RoadCraft PAK archives...')
        detail_lbl.setStyleSheet('font-family: Consolas; font-size: 11px; color: #888;')
        prog_lo.addWidget(detail_lbl)
        layout.addWidget(prog_card)

        # Live log panel
        term = QTextEdit()
        term.setReadOnly(True)
        term.setFont(QFont('Consolas', 9))
        term.setStyleSheet(
            'QTextEdit { background: #101010; color: #C8C8C8; border: 1px solid #242424;'
            ' border-radius: 6px; padding: 8px; }'
        )
        layout.addWidget(term, 1)

        # Footer buttons
        footer_row = QHBoxLayout()
        footer_row.setSpacing(8)
        toggle_log_btn = StyleManager.create_button('Hide Log', ghost=True)
        cancel_btn = StyleManager.create_button('Cancel', ghost=True)
        footer_row.addWidget(toggle_log_btn)
        footer_row.addStretch(1)
        footer_row.addWidget(cancel_btn)
        layout.addLayout(footer_row)

        def _toggle_log():
            vis = not term.isVisible()
            term.setVisible(vis)
            toggle_log_btn.setText('Hide Log' if vis else 'Show Log')
            dlg.setMinimumHeight(380 if vis else 240)
            if not vis:
                dlg.resize(dlg.width(), 240)
            else:
                dlg.resize(dlg.width(), max(dlg.height(), 440))

        toggle_log_btn.clicked.connect(_toggle_log)

        # Elapsed timer
        t_start = time.monotonic()
        clock = QTimer(dlg)
        clock.setInterval(500)
        def _tick_clock():
            sec = int(time.monotonic() - t_start)
            elapsed_lbl.setText(f'{sec // 60:02d}:{sec % 60:02d}')
        clock.timeout.connect(_tick_clock)
        clock.start()

        # Live progress state (0..1000 for smooth 0.1% increments)
        state = {
            'phase': 0,       # 1 = extract_data, 2 = extract_images
            'progress': 0.0,  # 0..1000
            'items': 0,
            'sub_base': 250.0,
            'sub_span': 350.0,
            'sub_total': 0,
            'sub_done': 0,
        }

        def _set_progress(val: float):
            clamped = max(state['progress'], min(995.0, val))
            state['progress'] = clamped
            pbar.setValue(int(clamped))
            pct_lbl.setText(f'{int(clamped // 10)}%')

        def _append_log(line: str):
            import html as _html
            esc = _html.escape(line)
            if line.startswith('---') and line.endswith('---'):
                html_line = f'<span style="color:#F0B800;font-weight:bold;">{esc}</span>'
            elif 'FAIL' in line or 'ERROR' in line:
                html_line = f'<span style="color:#E05555;">{esc}</span>'
            elif line.startswith('Done.'):
                html_line = f'<span style="color:#4CAF50;font-weight:bold;">{esc}</span>'
            else:
                html_line = f'<span style="color:#B8B8B8;">{esc}</span>'
            term.append(html_line)
            term.moveCursor(QTextCursor.MoveOperation.End)

        worker = ExtractionWorker()

        def update_term(text):
            _append_log(text)
            low = text.lower()

            if state['phase'] == 1:
                # extract_data milestones (0% -> 25%)
                milestones = {
                    '--- trucks ---': (40, 'Extracting vehicle catalog...'),
                    '--- maps ---': (80, 'Extracting map definitions...'),
                    '--- fob resources ---': (120, 'Extracting FOB resources...'),
                    '--- buildings ---': (160, 'Extracting map buildings...'),
                    '--- objectives ---': (200, 'Extracting mission objectives...'),
                    '--- profile (materials / logos) ---': (230, 'Extracting paints, liveries & logos...'),
                }
                if low in milestones:
                    val, msg = milestones[low]
                    stage_lbl.setText(msg)
                    _set_progress(val)
                elif text.startswith('Done.'):
                    _set_progress(250)
                    pill_data.setStyleSheet(pill_done)
                    pill_data.setText('✓ 1. Game Data (JSON)')
                else:
                    detail_lbl.setText(text[:90])
                    _set_progress(state['progress'] + 2.5)
            else:
                # extract_images milestones (25% -> 99.5%)
                img_sections = {
                    '--- trucks & maps ---': (260, 360, 'Extracting truck & map images...'),
                    '--- fob resource icons ---': (630, 30, 'Extracting resource icons...'),
                    '--- building icons ---': (665, 35, 'Extracting building icons...'),
                    '--- profile (liveries, logos) ---': (705, 165, 'Extracting liveries & company logos...'),
                    '--- bsvg vector icons ---': (875, 95, 'Converting BSVG vector icons...'),
                    '--- ui icons (hub, garage, etc.) ---': (972, 22, 'Extracting UI icons...'),
                }
                if low in img_sections:
                    base, span, msg = img_sections[low]
                    state['sub_base'] = float(base)
                    state['sub_span'] = float(span)
                    state['sub_total'] = 0
                    state['sub_done'] = 0
                    stage_lbl.setText(msg)
                    _set_progress(base)
                    return

                m_found = re.search(r':\s*(\d+)\s+found', text)
                if m_found:
                    state['sub_total'] = max(1, int(m_found.group(1)))
                    state['sub_done'] = 0
                    detail_lbl.setText(text[:90])
                    return

                if text.startswith('Done.'):
                    _set_progress(995)
                    detail_lbl.setText('Finalizing update...')
                    return

                # Individual extracted asset line
                state['items'] += 1
                items_lbl.setText(f"{state['items']} items")
                detail_lbl.setText(text[:90])
                if state['sub_total'] > 0:
                    state['sub_done'] += 1
                    frac = min(1.0, state['sub_done'] / state['sub_total'])
                    _set_progress(state['sub_base'] + frac * state['sub_span'])
                else:
                    _set_progress(min(state['sub_base'] + state['sub_span'], state['progress'] + 2.0))

        worker.progress.connect(update_term)

        def on_script_started(label):
            _append_log(f'--- {label} ---')
            stage_lbl.setText(label)
            if 'Updating' in label:
                state['phase'] = 1
                pill_data.setStyleSheet(pill_active)
                _set_progress(15)
            else:
                state['phase'] = 2
                pill_data.setStyleSheet(pill_done)
                pill_data.setText('✓ 1. Game Data (JSON)')
                pill_imgs.setStyleSheet(pill_active)
                _set_progress(255)

        worker.script_started.connect(on_script_started)

        def _on_cancel():
            cancel_btn.setEnabled(False)
            cancel_btn.setText('Cancelling...')
            stage_lbl.setText('Cancelling extraction...')
            worker.cancel()

        cancel_btn.clicked.connect(_on_cancel)

        def on_finished(success, msg):
            clock.stop()
            if success:
                pbar.setValue(1000)
                pct_lbl.setText('100%')
                pill_imgs.setStyleSheet(pill_done)
                pill_imgs.setText('✓ 2. Trucks, Maps & Icons')
                stage_lbl.setText('Update complete!')
            worker.deleteLater()
            self._on_extraction_finished(success, msg, mtime, metadata_path)

        worker.finished.connect(on_finished)

        self._extraction_worker = worker
        self._extraction_dialog = dlg

        worker.start()
        dlg.exec()

    def _on_extraction_finished(self, success, msg, mtime, metadata_path):
        # Clean up references
        if hasattr(self, '_extraction_dialog'):
            self._extraction_dialog.close()
            delattr(self, '_extraction_dialog')
        if hasattr(self, '_extraction_worker'):
            delattr(self, '_extraction_worker')
        
        if success:
            with open(metadata_path, 'r+', encoding='utf-8') as f:
                data = json.load(f)
                data['last_pak_mtime'] = mtime
                f.seek(0)
                json.dump(data, f, indent=2)
                f.truncate()
            # Successfully updated - reload app content
            QMessageBox.information(self, 'Update Complete', 'Extraction complete. The editor will now reload data.')
            # Reload the application to pick up new game_data
            import subprocess
            relaunch_env = {
                k: v for k, v in os.environ.items()
                if k != '_MEIPASS2' and not k.startswith('_PYI_')
            }
            if getattr(sys, 'frozen', False):
                cmd = [sys.executable] + sys.argv[1:]
            else:
                cmd = [sys.executable] + sys.argv
            subprocess.Popen(cmd, env=relaunch_env)
            QApplication.quit()
            return
        else:
            # Warning only - don't block user
            QMessageBox.warning(self, 'Update Warning', f'Extraction had issues:\n{msg}\n\nYou can continue, but some icons/data may be outdated.')
        self.show()

    def _init_ui(self):
        central = QWidget()
        central.setObjectName('central_bg')
        self.setCentralWidget(central)
        if os.path.exists(BACKGROUND_IMAGE):
            self.setStyleSheet(StyleManager.get_style('main_window_with_bg', background_image=BACKGROUND_IMAGE.replace(os.sep, '/')))
        else:
            self.setStyleSheet(StyleManager.get_style('main_window'))
        ml = QVBoxLayout(central)
        ml.setContentsMargins(10, 8, 10, 8)
        ml.setSpacing(8)

        # Unified Modern Top Navigation Bar
        header = QFrame()
        header.setObjectName('headerFrame')
        self._header = header
        header.setStyleSheet(
            'QFrame#headerFrame {'
            '  background-color: rgba(16, 17, 19, 240);'
            '  border: 1px solid rgba(52, 55, 62, 190);'
            '  border-bottom: 2px solid rgba(240, 184, 0, 95);'
            '  border-radius: 10px;'
            '}'
        )
        top_row = QHBoxLayout(header)
        top_row.setContentsMargins(14, 8, 14, 8)
        top_row.setSpacing(10)

        logo_path = StyleManager.get_logo_path()
        if os.path.exists(logo_path):
            logo_label = QLabel()
            pixmap = QPixmap(logo_path).scaled(150, 34, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            logo_label.setPixmap(pixmap)
            logo_label.setStyleSheet('QLabel { background: transparent; border: none; padding: 0 2px 0 0; }')
            top_row.addWidget(logo_label)
        else:
            title_label = QLabel(WINDOW_TITLE.upper())
            title_label.setStyleSheet(StyleManager.get_style('main_title_label'))
            top_row.addWidget(title_label)

        # Subtle vertical divider
        nav_sep = QFrame()
        nav_sep.setFixedSize(1, 26)
        nav_sep.setStyleSheet('background-color: rgba(255, 255, 255, 22); border: none;')
        top_row.addWidget(nav_sep)

        # Modern Navigation Pills
        from panels.common import _ui_icon_pixmap
        nav_specs = [
            (TAB_HOME, 'ui_markers_building'),
            (TAB_TRUCKS, 'ui_building_menu_truck_icon'),
            (TAB_MAPS, 'ui_icon_maplayers_quarry'),
            (TAB_CUSTOMIZATION, 'ui_multiplayer_empty_member_icon'),
            (TAB_DIFFICULTY, 'ui_fuel_station'),
            (TAB_SETTINGS, 'ui_truck_filter_tools_icon'),
        ]
        nav_bar_style = (
            'QPushButton {'
            '  background: transparent; color: #A0A6AD; border: 1px solid transparent;'
            '  border-radius: 7px; padding: 6px 10px; font-size: 12px; font-weight: 600;'
            '}'
            'QPushButton:hover {'
            '  background: rgba(255, 255, 255, 10); color: #F0F2F5;'
            '  border: 1px solid rgba(255, 255, 255, 18);'
            '}'
            'QPushButton:checked {'
            '  background: rgba(240, 184, 0, 22); color: #F0B800;'
            '  border: 1px solid rgba(240, 184, 0, 110); font-weight: bold;'
            '}'
        )
        self._nav_buttons = []
        nav_layout = QHBoxLayout()
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(4)
        for idx, (label, icon_name) in enumerate(nav_specs):
            btn = QPushButton(f' {label}')
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(nav_bar_style)
            pm = _ui_icon_pixmap(icon_name, 16, colorize='#C8C8C8')
            if not pm.isNull():
                btn.setIcon(QIcon(pm))
                btn.setIconSize(QSize(16, 16))
            btn.clicked.connect(lambda checked, i=idx: self._select_nav_tab(i))
            nav_layout.addWidget(btn)
            self._nav_buttons.append((btn, icon_name))
        top_row.addLayout(nav_layout)

        top_row.addStretch(1)

        # Active Save Pill
        self._header_save_badge = QLabel('No save loaded')
        self._header_save_badge.setStyleSheet(
            'QLabel { background: rgba(255, 255, 255, 6); color: #8A9098;'
            ' border: 1px solid rgba(255, 255, 255, 16); border-radius: 7px;'
            ' padding: 6px 12px; font-size: 11px; font-weight: 600; }'
        )
        top_row.addWidget(self._header_save_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        # Save button right in the header (Open Save stays in Home + Ctrl+O)
        self.save_button = StyleManager.create_button(BUTTON_SAVE_CHANGES, action_button=True)
        self.save_button.setMinimumWidth(116)
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setToolTip('Save Changes (Ctrl+S)')
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._save_changes)
        top_row.addWidget(self.save_button, 0, Qt.AlignmentFlag.AlignVCenter)

        ml.addWidget(header)

        # Stacked Tab Container (native tab bar hidden; driven by top nav pills)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().hide()
        self.tabs.setStyleSheet('QTabWidget::pane { border: none; background: transparent; }')
        self.home_tab = QWidget()
        self.trucks_tab = QWidget()
        self.difficulty_tab = QWidget()
        self.levels_tab = QWidget()
        self.settings_tab = QWidget()
        self.customization_tab = QWidget()
        self.tabs.addTab(self.home_tab, TAB_HOME)
        self.tabs.addTab(self.trucks_tab, TAB_TRUCKS)
        self.tabs.addTab(self.levels_tab, TAB_MAPS)
        self.tabs.addTab(self.customization_tab, TAB_CUSTOMIZATION)
        self.tabs.addTab(self.difficulty_tab, TAB_DIFFICULTY)
        self.tabs.addTab(self.settings_tab, TAB_SETTINGS)
        self.tabs.currentChanged.connect(self._sync_nav_buttons)
        ml.addWidget(self.tabs, 1)

        # Compact bottom status + progress bar
        self.status = QStatusBar()
        self.status.setStyleSheet(StyleManager.get_style('status_bar'))
        self.setStatusBar(self.status)
        self.status.showMessage(STATUS_READY)
        self._progress = InlineProgressPanel()
        self.status.addPermanentWidget(self._progress)
        self._sync_nav_buttons(0)
        self._init_home_tab()
        self._init_trucks_tab()
        self._init_difficulty_tab()
        self._init_levels_tab()
        self._init_customization_tab()
        self._init_settings_tab()

    def _select_nav_tab(self, index):
        if 0 <= index < self.tabs.count():
            self.tabs.setCurrentIndex(index)

    def _sync_nav_buttons(self, index):
        from panels.common import _ui_icon_pixmap
        for i, (btn, icon_name) in enumerate(getattr(self, '_nav_buttons', [])):
            active = (i == index)
            btn.blockSignals(True)
            btn.setChecked(active)
            btn.blockSignals(False)
            pm = _ui_icon_pixmap(icon_name, 16, colorize='#F0B800' if active else '#9A9FA6')
            if not pm.isNull():
                btn.setIcon(QIcon(pm))

    def _init_home_tab(self):
        layout = QVBoxLayout(self.home_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(StyleManager.get_style('scrollarea_plain'))
        self.home_panel = HomePanel()
        self.home_panel.browse_requested.connect(self._browse_save_file)
        self.home_panel.save_selected.connect(self._load_detected_save)
        scroll.setWidget(self.home_panel)
        layout.addWidget(scroll, 1)
        self.home_panel.refresh_detected_saves(save_codec=self.save_codec)
        self.home_panel.set_summary()

    def _init_trucks_tab(self):
        if self.trucks_tab.layout() is not None:
            return
        layout = QVBoxLayout(self.trucks_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.trucks_panel = TrucksPanel(TRUCK_CATEGORIES, list(TRUCK_CONDITIONS))
        self.truck_list = self.trucks_panel.truck_list
        self.truck_list_panel = self.trucks_panel.truck_list_panel
        self.truck_search = self.trucks_panel.truck_search
        self._filter_buttons = self.trucks_panel.filter_buttons
        self._condition_filter_buttons = self.trucks_panel.condition_filter_buttons
        self._current_filter = 'All'
        self._current_condition_filter = 'All'
        self.truck_image_label = self.trucks_panel.truck_image_label
        self.truck_image_label.set_lock_pixmap(self._lock_gold)
        self._truck_name_label = self.trucks_panel.truck_name_label
        self._garage_label = self.trucks_panel.garage_label
        self._garage_sub_btn = self.trucks_panel.garage_sub_btn
        self._garage_add_btn = self.trucks_panel.garage_add_btn
        self.toggle_truck_btn = self.trucks_panel.toggle_truck_btn
        self._new_badge_btn = self.trucks_panel.new_badge_btn
        self.unlock_all_btn = self.trucks_panel.unlock_all_btn
        self.lock_all_btn = self.trucks_panel.lock_all_btn
        self.garage_all_btn = self.trucks_panel.garage_all_btn
        self.ungarage_all_btn = self.trucks_panel.ungarage_all_btn
        for btn in self._filter_buttons:
            btn.clicked.connect(lambda checked, b=btn: self._set_type_filter(b.property('cat')))
        for btn in self._condition_filter_buttons:
            btn.clicked.connect(lambda checked, b=btn: self._set_condition_filter(b.text()))
        self.truck_list.customContextMenuRequested.connect(self._truck_context_menu)
        self.truck_list.itemSelectionChanged.connect(self._on_truck_selected)
        self.truck_search.textChanged.connect(self._apply_truck_search)
        self.unlock_all_btn.clicked.connect(self._unlock_all_trucks)
        self.lock_all_btn.clicked.connect(self._lock_all_trucks)
        self.garage_all_btn.clicked.connect(self._garage_all_trucks)
        self.ungarage_all_btn.clicked.connect(self._ungarage_all_trucks)
        self._garage_sub_btn.clicked.connect(lambda: self._adjust_garage(-1))
        self._garage_add_btn.clicked.connect(lambda: self._adjust_garage(1))
        self.toggle_truck_btn.clicked.connect(self._toggle_selected_truck)
        self._new_badge_btn.clicked.connect(self._clear_new_unlocked)
        layout.addWidget(self.trucks_panel, 1)

    def _set_type_filter(self, cat):
        self._current_filter = cat
        for btn in self._filter_buttons:
            btn.setChecked(btn.property('cat') == cat)
        self._apply_truck_filter()

    def _set_condition_filter(self, condition):
        self._current_condition_filter = condition
        for btn in self._condition_filter_buttons:
            btn.setChecked(btn.text() == condition)
        self._apply_truck_filter()

    def _apply_truck_filter(self):
        if hasattr(self, '_all_truck_data'):
            self._filter_truck_list()

    def _apply_truck_search(self):
        # Debounced: filtering on every keystroke is wasted work while the user types.
        if not hasattr(self, '_truck_search_timer'):
            self._truck_search_timer = QTimer(self)
            self._truck_search_timer.setSingleShot(True)
            self._truck_search_timer.setInterval(150)
            self._truck_search_timer.timeout.connect(self._apply_truck_filter)
        self._truck_search_timer.start()

    def _truck_matches_filter(self, truck_id, *, category=True, search=True, condition=True):
        if condition and not matches_truck_condition(truck_id, self._current_condition_filter):
            return False
        if category:
            cat = self._current_filter
            if cat != 'All' and classify_truck(truck_id) != cat:
                return False
        if search:
            query = self.truck_search.text().strip().lower()
            if query:
                display = self.trucks_data.get_display_name(truck_id).lower()
                if query not in display and query not in truck_id.lower():
                    return False
        return True

    def _populate_truck_list(self):
        """Rebuild every truck item (after loading a save), then apply the filters."""
        self.truck_list.clear()
        self._truck_items = {}
        if not hasattr(self, '_all_truck_data'):
            self.trucks_panel.set_trucks_count(0)
            return
        self.truck_list.setIconSize(QSize(64, 36))
        self.truck_list.setUpdatesEnabled(False)
        try:
            for truck_id in sorted(self._all_truck_data.keys()):
                item = QListWidgetItem()
                item.setData(Qt.ItemDataRole.UserRole, truck_id)
                self._style_truck_item(item, truck_id)
                self.truck_list.addItem(item)
                self._truck_items[truck_id] = item
        finally:
            self.truck_list.setUpdatesEnabled(True)
        self._filter_truck_list()

    def _style_truck_item(self, item, truck_id):
        """Text, colour and thumbnail of one truck row from its lock/garage state."""
        display = format_truck_list_name(truck_id, self.trucks_data.get_display_name(truck_id))
        is_unlocked = truck_id in self._unlocked_set
        if truck_id in self._garage_set:
            item.setText(f'  {display}  [{self._garage_count.get(truck_id, 0)}]')
            item.setForeground(QColor('#4CAF50'))
        else:
            item.setText(f'  {display}')
            color = 'accent' if is_unlocked else 'text_secondary'
            item.setForeground(QColor(StyleManager.DARK_THEME[color]))
        thumb = self.trucks_data.get_truck_thumbnail(
            truck_id, 64, 36, locked=not is_unlocked, lock_pixmap=self._lock_gold,
        )
        item.setIcon(QIcon(thumb) if not thumb.isNull() else QIcon())

    def _refresh_truck_items(self, truck_ids=None):
        """Restyle the given trucks (all when None) without rebuilding the list."""
        items = getattr(self, '_truck_items', None)
        if not items:
            self._populate_truck_list()
            return
        for truck_id in (list(items) if truck_ids is None else truck_ids):
            item = items.get(truck_id)
            if item is not None:
                self._style_truck_item(item, truck_id)

    def _filter_truck_list(self):
        """Show only trucks that match the category, condition and search filters."""
        items = getattr(self, '_truck_items', {})
        pool = visible = 0
        first_visible = None
        for truck_id, item in items.items():
            if self._truck_matches_filter(truck_id, category=False, search=False, condition=True):
                pool += 1
            show = self._truck_matches_filter(truck_id)
            item.setHidden(not show)
            if show:
                visible += 1
                if first_visible is None:
                    first_visible = item
        selected = self.truck_list.selectedItems()
        if first_visible is not None and (not selected or selected[0].isHidden()):
            self.truck_list.setCurrentItem(first_visible)
        self.truck_list_panel.sync_list_size()
        self.trucks_panel.set_trucks_count(visible, pool)

    def _on_truck_selected(self):
        items = self.truck_list.selectedItems()
        if not items:
            self.toggle_truck_btn.setEnabled(False)
            return
        truck_id = items[0].data(Qt.ItemDataRole.UserRole)
        self._show_truck_details(truck_id)
        self.toggle_truck_btn.setEnabled(True)
        is_unlocked = truck_id in self._unlocked_set
        self.toggle_truck_btn.setText('Lock' if is_unlocked else 'Unlock')
        if is_unlocked:
            self.toggle_truck_btn.setStyleSheet(StyleManager.get_style('ghost_button'))
        else:
            self.toggle_truck_btn.setStyleSheet(StyleManager.get_style('action_button'))

    def _show_truck_details(self, truck_id):
        self._garage_truck_id = truck_id
        stats = self.trucks_data.get_truck_stats(truck_id)
        display = stats.get('display_name', 'Unknown')
        is_unlocked = truck_id in self._unlocked_set
        gc = self._garage_count.get(truck_id, 0)
        pix = self.trucks_data.get_display_pixmap(truck_id) or QPixmap()
        self.truck_image_label.set_source_pixmap(pix, locked=not is_unlocked)
        self._truck_name_label.setText(display)
        self.trucks_panel.set_capabilities(truck_id)
        self.trucks_panel.set_stats(truck_id)
        self._garage_label.setText(str(gc))

    def _truck_context_menu(self, pos):
        item = self.truck_list.itemAt(pos)
        if not item:
            return
        truck_id = item.data(Qt.ItemDataRole.UserRole)
        is_unlocked = truck_id in self._unlocked_set
        in_garage = truck_id in self._garage_set
        count = self._garage_count.get(truck_id, 0)
        menu = QMenu(self)
        menu.setStyleSheet(StyleManager.get_style('combo_box', arrow_down=StyleManager.get_arrow_down_path().replace(os.sep, '/')))
        if is_unlocked:
            menu.addAction('Lock').triggered.connect(lambda: self._set_truck_locked(truck_id))
        else:
            menu.addAction('Unlock').triggered.connect(lambda: self._set_truck_unlocked(truck_id))
        menu.addSeparator()
        menu.addAction('Add to Garage').triggered.connect(lambda: self._set_truck_garage(truck_id, 1))
        if in_garage:
            menu.addAction('Remove One Copy').triggered.connect(lambda: self._set_truck_garage(truck_id, -2))
            menu.addAction(f'Remove All ({count})').triggered.connect(lambda: self._set_truck_garage(truck_id, -1))
        menu.exec(self.truck_list.mapToGlobal(pos))
        menu.deleteLater()

    def _lock_truck_state(self, truck_id):
        self._unlocked_set.discard(truck_id)
        self._locked_set.add(truck_id)
        self._garage_set.discard(truck_id)
        self._garage_count.pop(truck_id, None)

    def _unlock_truck_state(self, truck_id):
        self._locked_set.discard(truck_id)
        self._unlocked_set.add(truck_id)

    def _set_truck_locked(self, truck_id):
        self._mark_modified()
        self._lock_truck_state(truck_id)
        self._refresh_truck_items([truck_id])

    def _set_truck_unlocked(self, truck_id):
        self._mark_modified()
        self._unlock_truck_state(truck_id)
        self._refresh_truck_items([truck_id])

    def _set_truck_garage(self, truck_id, delta):
        self._mark_modified()
        if delta == -1:
            self._garage_set.discard(truck_id)
            self._garage_count.pop(truck_id, None)
        elif delta == -2:
            count = self._garage_count.get(truck_id, 0)
            if count > 1:
                self._garage_count[truck_id] = count - 1
            else:
                self._garage_set.discard(truck_id)
                self._garage_count.pop(truck_id, None)
        else:
            if truck_id not in self._unlocked_set:
                self._unlock_truck_state(truck_id)
            self._garage_set.add(truck_id)
            self._garage_count[truck_id] = self._garage_count.get(truck_id, 0) + delta
        self._refresh_truck_items([truck_id])
        if hasattr(self, '_garage_truck_id') and self._garage_truck_id == truck_id:
            self._show_truck_details(truck_id)

    def _clear_new_unlocked(self):
        if not self._new_unlocked_list:
            self.status.showMessage('No new badges to clear.')
            return
        if QMessageBox.question(self, DIALOG_CONFIRM_TITLE, "Clear all 'new' indicators on unlocked trucks?") != QMessageBox.StandardButton.Yes:
            return
        self._mark_modified()
        self._new_unlocked_list = []
        self.status.showMessage('New badges cleared.')

    def _toggle_selected_truck(self):
        items = self.truck_list.selectedItems()
        if not items:
            return
        truck_id = items[0].data(Qt.ItemDataRole.UserRole)
        self._mark_modified()
        if truck_id in self._unlocked_set:
            self._lock_truck_state(truck_id)
        else:
            self._unlock_truck_state(truck_id)
        self._refresh_truck_items([truck_id])
        self._show_truck_details(truck_id)
        self.toggle_truck_btn.setText('Lock' if truck_id in self._unlocked_set else 'Unlock')

    def _adjust_garage(self, delta):
        if not hasattr(self, '_garage_truck_id') or not self._garage_truck_id:
            return
        tid = self._garage_truck_id
        if tid not in self._unlocked_set and delta > 0:
            return
        count = self._garage_count.get(tid, 0) + delta
        if count < 0:
            count = 0
        self._garage_count[tid] = count
        if count > 0:
            self._garage_set.add(tid)
        else:
            self._garage_set.discard(tid)
        self._garage_label.setText(f'Garage: {count}')
        self._mark_modified()
        self._refresh_truck_items([tid])  # keeps the current selection

    def _unlock_all_trucks(self):
        if QMessageBox.question(self, DIALOG_CONFIRM_TITLE, 'Unlock all trucks?') != QMessageBox.StandardButton.Yes:
            return
        self._mark_modified()
        for truck_id in getattr(self, '_all_truck_data', {}):
            self._unlock_truck_state(truck_id)
        self._refresh_truck_items()
        self.status.showMessage(STATUS_ALL_TRUCKS_UNLOCKED)

    def _lock_all_trucks(self):
        if QMessageBox.question(self, DIALOG_CONFIRM_TITLE, 'Lock all trucks?') != QMessageBox.StandardButton.Yes:
            return
        self._mark_modified()
        for truck_id in getattr(self, '_all_truck_data', {}):
            self._lock_truck_state(truck_id)
        self._refresh_truck_items()
        self.status.showMessage(STATUS_ALL_TRUCKS_LOCKED)

    def _init_difficulty_tab(self):
        layout = QVBoxLayout(self.difficulty_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(StyleManager.get_style('scrollarea_plain'))
        inner = QWidget()
        inner.setStyleSheet('background: transparent;')
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 0, 0)
        inner_layout.setSpacing(0)
        self.difficulty_panel = DifficultyPanel()
        self.difficulty_panel.modified.connect(self._mark_modified)
        inner_layout.addWidget(self.difficulty_panel)
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)

    def _init_levels_tab(self):
        if self.levels_tab.layout() is not None:
            return
        layout = QVBoxLayout(self.levels_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._levels_known = LEVELS_KNOWN
        self._level_widgets = {}
        self._current_level_id = None
        self._level_image_map = self._build_level_image_map()
        self.levels_panel = MapsPanel()
        self._level_list = self.levels_panel.level_list
        self._level_list_panel = self.levels_panel.level_list_panel
        self.level_search = self.levels_panel.level_search
        self._level_image = self.levels_panel.level_image
        self._level_name_label = self.levels_panel.level_name_label
        self._level_unlocked_cb = self.levels_panel.level_unlocked_cb
        self._level_completed_cb = self.levels_panel.level_completed_cb
        self._level_progress_spin = self.levels_panel.level_progress_spin
        self._level_fuel_spin = self.levels_panel.level_fuel_spin
        self._level_res_spins = self.levels_panel.level_res_spins
        self._level_fog_cleared_cb = self.levels_panel.level_fog_cleared_cb
        self._level_fog_progress_spin = self.levels_panel.level_fog_progress_spin
        self._level_list.itemSelectionChanged.connect(self._on_level_selected)
        self.level_search.textChanged.connect(self._apply_level_search)
        self.levels_panel.unlock_all_btn.clicked.connect(self._levels_unlock_all)
        self.levels_panel.lock_all_btn.clicked.connect(self._levels_lock_all)
        self.levels_panel.complete_all_btn.clicked.connect(self._levels_complete_all)
        self.levels_panel.set_progress_btn.clicked.connect(self._levels_set_all_progress)
        self.levels_panel.set_resources_btn.clicked.connect(self._levels_set_all_resources)
        self.levels_panel.clear_fog_all_btn.clicked.connect(self._levels_clear_all_fog)
        self.levels_panel.complete_all_buildings_btn.clicked.connect(self._levels_complete_all_buildings)
        self.levels_panel.complete_all_objectives_btn.clicked.connect(self._levels_complete_all_objectives)
        self.levels_panel.reset_all_objectives_btn.clicked.connect(self._levels_reset_all_objectives)
        self.levels_panel.objectives_data_changed.connect(self._on_level_objectives_changed)
        self.levels_panel.buildings_data_changed.connect(self._on_level_buildings_changed)
        self._level_unlocked_cb.toggled.connect(self._on_level_unlocked_changed)
        self._level_completed_cb.toggled.connect(self._on_level_completed_changed)
        self._level_fuel_spin.valueChanged.connect(self._on_level_field_changed)
        for sp in self._level_res_spins.values():
            sp.valueChanged.connect(self._on_level_field_changed)
        self._level_fog_cleared_cb.toggled.connect(self._on_fog_cleared_changed)
        layout.addWidget(self.levels_panel, 1)

    def _init_settings_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(StyleManager.get_style('scrollarea_plain'))
        inner = QWidget()
        inner.setStyleSheet('background: transparent;')
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(16)
        self.settings_panel = SettingsPanel(self.config)
        self.auto_backup_toggle = self.settings_panel.auto_backup_toggle
        self.backup_count_spin = self.settings_panel.backup_count_spin
        self.auto_backup_toggle.toggled.connect(self._save_settings)
        # Debounced: each arrow click used to rewrite config.json.
        self._settings_save_timer = QTimer(self)
        self._settings_save_timer.setSingleShot(True)
        self._settings_save_timer.setInterval(400)
        self._settings_save_timer.timeout.connect(self._save_settings)
        self.backup_count_spin.valueChanged.connect(self._settings_save_timer.start)
        self.settings_panel.browse_backup_folder_btn.clicked.connect(self._browse_backup_folder)
        self.settings_panel.reset_backup_folder_btn.clicked.connect(self._reset_backup_folder)
        self.settings_panel.backup_folder_entry.editingFinished.connect(self._save_settings)
        layout.addWidget(self.settings_panel)
        self.backups_panel = BackupsPanel()
        self.backups_panel.refresh_btn.clicked.connect(self._refresh_backups)
        self.backups_panel.restore_btn.clicked.connect(self._restore_backup)
        self.backups_panel.open_folder_btn.clicked.connect(self._open_backup_folder)
        self.backups_panel.delete_btn.clicked.connect(self._delete_backup)
        self.backups_panel.manual_backup_btn.clicked.connect(self._manual_backup)
        layout.addWidget(self.backups_panel, 1)
        scroll.setWidget(inner)
        tab_layout = QVBoxLayout(self.settings_tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.addWidget(scroll)
        self._sync_backup_folder_display()

    def _build_level_image_map(self):
        img_dirs = resource_dirs(os.path.join('game_data', IMAGES_DIR_NAME, 'maps'))
        mapping = {}
        if not img_dirs:
            return mapping

        maps_json_path = resource_path(os.path.join('game_data', 'maps.json'))
        if os.path.exists(maps_json_path):
            try:
                with open(maps_json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for item in data.get('maps', []):
                    lid = item.get('id')
                    asset = item.get('minimap_asset')
                    if lid and asset:
                        for img_dir in img_dirs:
                            img_path = os.path.join(img_dir, f'{asset}.png')
                            if os.path.isfile(img_path):
                                mapping[lid] = img_path
                                break
            except Exception:
                pass

        # Fallback dynamic matching if any maps were not matched via maps.json
        for img_dir in img_dirs:
            for fname in os.listdir(img_dir):
                base = os.path.splitext(fname)[0]
                match = re.search(r'map_?(\d+)', base)
                if match:
                    img_num = int(match.group(1))
                    for lid, _ in LEVELS_KNOWN:
                        if lid not in mapping and (f'_{img_num:02d}_' in lid or f'_{img_num}_' in lid):
                            mapping[lid] = os.path.join(img_dir, fname)
                            break
        return mapping

    def _apply_level_search(self):
        if not hasattr(self, '_level_list'):
            return
        search = self.level_search.text().strip().lower()
        level_names = dict(getattr(self, '_levels_known', LEVELS_KNOWN))
        for i in range(self._level_list.count()):
            item = self._level_list.item(i)
            level_id = item.data(Qt.ItemDataRole.UserRole)
            level_name = level_names.get(level_id, '').lower()
            if search and search not in level_name and search not in str(level_id).lower():
                item.setHidden(True)
            else:
                item.setHidden(False)
        self._level_list_panel.sync_list_size()

    def _on_level_selected(self):
        self._save_level_edits()
        items = self._level_list.selectedItems()
        if not items:
            self._current_level_id = None
            return
        lid = items[0].data(Qt.ItemDataRole.UserRole)
        self._current_level_id = lid
        self._show_level_details(lid)

    def _map_should_persist_stats(self, w):
        return bool(w.get('map_stats_dirty'))

    def _merge_fob_resources(self, sv, level_id, resources):
        original = ssl_dict(sv.get('fobsResources')).get(level_id, {})
        merged = list(original.get('resources') or [])
        if not merged:
            merged = [0] * 8
        for save_idx, value in enumerate(resources or []):
            while len(merged) <= save_idx:
                merged.append(0)
            merged[save_idx] = value
        return {'resources': merged}

    def _save_level_edits(self):
        if self._current_level_id and self._current_level_id in self._level_widgets:
            prev = self._level_widgets[self._current_level_id].get('resources', [])
            res = _pad_resources(prev)
            for save_idx, sp in self._level_res_spins.items():
                res[save_idx] = sp.value()
            prev_w = self._level_widgets[self._current_level_id]
            completed = self._level_completed_cb.isChecked()
            progress = prev_w.get('progress', 0)
            if completed != bool(prev_w.get('completed', False)):
                progress = 100 if completed else 0
            prev_fog = float(prev_w.get('fog_progress', 0) or 0)
            fog = prev_fog
            fog_checked = self._level_fog_cleared_cb.isChecked()
            if fog_checked != (prev_fog >= 100):
                fog = 100.0 if fog_checked else 0.0
            prev_buildings = prev_w.get('buildings', [])
            originals = prev_w.get('buildings_original', [])
            buildings = self.levels_panel.get_level_buildings(prev_buildings, originals)
            prev_objectives = prev_w.get('objectives', [])
            objectives = self.levels_panel.get_level_objectives() or prev_objectives
            self._level_widgets[self._current_level_id] = {
                'unlocked': self._level_unlocked_cb.isChecked(),
                'completed': completed,
                'progress': progress,
                'fuel': self._level_fuel_spin.value(),
                'resources': res,
                'fog_progress': fog,
                'fog_original': prev_w.get('fog_original', prev_fog),
                'buildings': buildings,
                'buildings_from_save': prev_w.get('buildings_from_save', False),
                'buildings_original': prev_w.get('buildings_original', []),
                'objectives': objectives,
                'objectives_from_save': prev_w.get('objectives_from_save', False),
                'objectives_snapshot': prev_w.get('objectives_snapshot', []),
                'objectives_dirty': objectives_changed(objectives, prev_w.get('objectives_snapshot')),
                'buildings_dirty': prev_w.get('buildings_dirty', False),
                'had_progress': prev_w.get('had_progress', False),
                'had_fog': prev_w.get('had_fog', False),
                'had_fobs': prev_w.get('had_fobs', False),
                'had_fuel': prev_w.get('had_fuel', False),
                'map_stats_dirty': prev_w.get('map_stats_dirty', False),
            }

    def _on_level_unlocked_changed(self, _checked=False):
        self._mark_modified()
        self._save_level_edits()
        item = self._current_level_item()
        if item is not None:
            self._refresh_level_item(item)

    def _on_level_completed_changed(self, _checked=False):
        self._mark_modified()
        checked = self._level_completed_cb.isChecked()
        if self._current_level_id and self._current_level_id in self._level_widgets:
            w = self._level_widgets[self._current_level_id]
            # Update the stored state before touching the fog toggle: its handler calls
            # _save_level_edits(), which replaces this dict and compares toggles against it.
            w['completed'] = checked
            if checked:
                w['progress'] = 100
                w['fog_progress'] = 100.0
                w['map_stats_dirty'] = True
                self._level_fog_cleared_cb.setChecked(True)
            else:
                w['progress'] = 0
        self._save_level_edits()
        item = self._current_level_item()
        if item is not None:
            self._refresh_level_item(item)

    def _on_level_objectives_changed(self):
        self._mark_modified()
        self._save_level_edits()

    def _on_level_buildings_changed(self):
        self._mark_modified()
        if self._current_level_id and self._current_level_id in self._level_widgets:
            self._level_widgets[self._current_level_id]['buildings_dirty'] = True
        self._save_level_edits()

    def _on_level_field_changed(self):
        self._mark_modified()
        if self._current_level_id and self._current_level_id in self._level_widgets:
            self._level_widgets[self._current_level_id]['map_stats_dirty'] = True
        self._save_level_edits()
        item = self._current_level_item()
        if item is not None:
            self._refresh_level_item(item)

    def _level_list_icon(self, img_path, locked=False):
        """Minimap thumbnail for the map list (cached: it was reloaded on every spin tick)."""
        icon_w, icon_h = (64, 36)
        if not img_path:
            return QPixmap()
        cache = self.__dict__.setdefault('_level_icon_cache', {})
        key = (img_path, bool(locked))
        if key not in cache:
            if not os.path.exists(img_path):
                return QPixmap()
            cache[key] = compose_icon_on_plate(
                QPixmap(img_path),
                icon_w,
                icon_h,
                locked=locked,
                lock_pixmap=self._lock_gold,
            )
        return QPixmap(cache[key])

    def _level_name(self, lid):
        known = getattr(self, '_levels_known', LEVELS_KNOWN)
        names = self.__dict__.get('_level_names_cache')
        if names is None or names[0] is not known:
            names = (known, dict(known))
            self._level_names_cache = names
        return names[1].get(lid, lid)

    def _current_level_item(self):
        """List item of the selected map (or None)."""
        if not self._current_level_id:
            return None
        for i in range(self._level_list.count()):
            item = self._level_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == self._current_level_id:
                return item
        return None

    def _refresh_level_item(self, item):
        lid = item.data(Qt.ItemDataRole.UserRole)
        w = self._level_widgets.get(lid, {})
        item.setText(f'  {self._level_name(lid)}')
        if w.get('completed'):
            item.setForeground(QColor('#4CAF50'))
        elif w.get('unlocked'):
            item.setForeground(QColor(StyleManager.DARK_THEME['accent']))
        else:
            item.setForeground(QColor(StyleManager.DARK_THEME['text_secondary']))
        img_path = self._level_image_map.get(lid)
        icon = self._level_list_icon(img_path, locked=not w.get('unlocked', False))
        if not icon.isNull():
            item.setIcon(QIcon(icon))

    def _show_level_details(self, lid):
        map_name = ''
        if lid:
            for lid2, name in self._levels_known:
                if lid2 == lid:
                    map_name = name
                    break
        img_path = self._level_image_map.get(lid) if lid else None
        if img_path and os.path.exists(img_path):
            self._level_image.set_source_path(img_path)
        else:
            self._level_image.clear_image()
        self._level_name_label.setText(map_name)
        w = self._level_widgets.get(lid) if lid else None
        if w:
            self._level_unlocked_cb.blockSignals(True)
            self._level_unlocked_cb.setChecked(w['unlocked'])
            self._level_unlocked_cb.blockSignals(False)
            self._level_completed_cb.blockSignals(True)
            self._level_completed_cb.setChecked(w['completed'])
            self._level_completed_cb.blockSignals(False)
            self._level_fuel_spin.blockSignals(True)
            self._level_fuel_spin.setValue(w['fuel'])
            self._level_fuel_spin.blockSignals(False)
            for ri, sp in self._level_res_spins.items():
                sp.blockSignals(True)
                sp.setValue(w['resources'][ri] if len(w['resources']) > ri else 0)
                sp.blockSignals(False)
            fog = float(w.get('fog_progress', 0))
            self._level_fog_cleared_cb.blockSignals(True)
            self._level_fog_cleared_cb.setChecked(fog >= 100)
            self._level_fog_cleared_cb.blockSignals(False)
            self.levels_panel.set_level_buildings(
                w.get('buildings', []),
                from_save=w.get('buildings_from_save', False),
            )
            self.levels_panel.set_level_objectives(
                w.get('objectives', []),
                from_save=w.get('objectives_from_save', False),
                map_name=map_name,
            )
        else:
            self.levels_panel.set_level_buildings([], from_save=False)
            self.levels_panel.set_level_objectives([], from_save=False, map_name=map_name)

    def _on_fog_cleared_changed(self, checked):
        self._on_level_field_changed()

    def _refresh_current_level_details(self):
        # Re-sync the detail toggles/spins (signals blocked) with _level_widgets after bulk
        # edits, so a later _save_level_edits() does not write stale widget state back.
        if self._current_level_id:
            self._show_level_details(self._current_level_id)

    def _levels_unlock_all(self):
        self._mark_modified()
        for w in self._level_widgets.values():
            w['unlocked'] = True
        self._refresh_current_level_details()
        self._refresh_level_list()

    def _levels_lock_all(self):
        self._mark_modified()
        for w in self._level_widgets.values():
            w['unlocked'] = False
        self._refresh_current_level_details()
        self._refresh_level_list()

    def _levels_complete_all(self):
        self._mark_modified()
        for w in self._level_widgets.values():
            w['completed'] = True
            w['unlocked'] = True
            w['progress'] = 100
            w['fog_progress'] = 100.0
            w['map_stats_dirty'] = True
        self._refresh_current_level_details()
        self._refresh_level_list()

    def _levels_set_all_progress(self):
        from PyQt6.QtWidgets import QInputDialog
        v, ok = QInputDialog.getInt(self, 'Set All Progress', 'Progress % for all maps:', 50, 0, 100)
        if ok:
            self._mark_modified()
            for w in self._level_widgets.values():
                w['progress'] = v
                w['map_stats_dirty'] = True
            if self._current_level_id:
                self._show_level_details(self._current_level_id)

    def _levels_set_all_resources(self):
        dlg = QDialog(self)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)  # was leaked on every use
        dlg.setWindowTitle('Set All Resources')
        dlg.setMinimumWidth(400)
        dlg.setStyleSheet('QDialog{background-color:#141414;}QLabel{color:#CCC;}')
        dl = QVBoxLayout(dlg)
        dl.setSpacing(6)
        dl.addWidget(QLabel('Apply to all maps (fields left at "Keep" are not changed):'))
        spins = {}
        for l, mx in [('Progress %', 100), (LABEL_FUEL(), 9999)]:
            r = QHBoxLayout()
            r.addWidget(QLabel(l))
            s = QSpinBox()
            s.setRange(-1, mx)
            s.setSpecialValueText('Keep')
            s.setValue(-1)
            s.setStyleSheet(StyleManager.get_style('spinbox'))
            r.addWidget(s)
            dl.addLayout(r)
            spins[l] = s
        for ri, (rlbl, rmax) in enumerate(zip(RESOURCE_LABELS(), RESOURCE_MAXES())):
            r = QHBoxLayout()
            r.addWidget(QLabel(rlbl))
            s = QSpinBox()
            s.setRange(-1, rmax)
            s.setSpecialValueText('Keep')
            s.setValue(-1)
            s.setStyleSheet(StyleManager.get_style('spinbox'))
            r.addWidget(s)
            dl.addLayout(r)
            spins[rlbl] = s
        btns = QHBoxLayout()
        btns.addStretch()
        okb = QPushButton('Apply')
        okb.setStyleSheet(StyleManager.get_style('action_button'))
        okb.clicked.connect(dlg.accept)
        cb = QPushButton('Cancel')
        cb.setStyleSheet(StyleManager.get_style('ghost_button'))
        cb.clicked.connect(dlg.reject)
        btns.addWidget(cb)
        btns.addWidget(okb)
        dl.addLayout(btns)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if all(s.value() < 0 for s in spins.values()):
                return
            self._mark_modified()
            progress_v = spins['Progress %'].value()
            fuel_v = spins[LABEL_FUEL()].value()
            for w in self._level_widgets.values():
                if progress_v >= 0:
                    w['progress'] = progress_v
                if fuel_v >= 0:
                    w['fuel'] = fuel_v
                r = _pad_resources(w.get('resources', []))
                for ui, rlbl in enumerate(RESOURCE_LABELS()):
                    if spins[rlbl].value() >= 0:
                        r[RESOURCE_SAVE_INDICES()[ui]] = spins[rlbl].value()
                w['resources'] = r
                w['map_stats_dirty'] = True
            if self._current_level_id:
                self._show_level_details(self._current_level_id)

    def _levels_clear_all_fog(self):
        self._mark_modified()
        for w in self._level_widgets.values():
            w['fog_progress'] = 100.0
            w['map_stats_dirty'] = True
        if self._current_level_id:
            self._show_level_details(self._current_level_id)

    def _levels_complete_all_buildings(self):
        if not self._current_level_id:
            return
        w = self._level_widgets.get(self._current_level_id)
        if not w:
            return
        if not w.get('buildings'):
            QMessageBox.warning(
                self,
                DIALOG_WARNING_TITLE,
                'No building data found for this map.',
            )
            return
        self._mark_modified()
        w['map_stats_dirty'] = True
        w['buildings_dirty'] = True
        if not w['completed']:
            w['completed'] = True
            w['progress'] = 100
        buildings = [dict(item) for item in w.get('buildings', [])]
        for building in buildings:
            apply_building_done_state(building, True)
        w['buildings'] = buildings
        self._refresh_current_level_details()
        self._save_level_edits()
        self._refresh_level_list()

    def _levels_complete_all_objectives(self):
        self._mark_modified()
        self.levels_panel._set_all_objectives(True)
        if self._current_level_id and self._current_level_id in self._level_widgets:
            w = self._level_widgets[self._current_level_id]
            w['objectives_dirty'] = True
            w['progress'] = 100
            w['fog_progress'] = 100.0
            w['map_stats_dirty'] = True
            self._level_fog_cleared_cb.setChecked(True)
            self._level_completed_cb.setChecked(True)
        self._save_level_edits()
        self._refresh_level_list()

    def _levels_reset_all_objectives(self):
        self._mark_modified()
        if self._current_level_id and self._current_level_id in self._level_widgets:
            self._level_widgets[self._current_level_id]['objectives_dirty'] = True
        self.levels_panel._set_all_objectives(False)

    def _refresh_level_list(self):
        for i in range(self._level_list.count()):
            self._refresh_level_item(self._level_list.item(i))

    def _init_customization_tab(self):
        layout = QVBoxLayout(self.customization_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.customization_panel = CustomizationPanel()
        self.customization_panel.modified.connect(self._mark_modified)
        self.customization_panel.modified.connect(self._refresh_home_customization)
        layout.addWidget(self.customization_panel)

    def _set_busy(self, busy):
        # Save is only possible while idle and with a successfully loaded save (P3).
        self._busy = busy
        if hasattr(self, 'save_button'):
            self.save_button.setEnabled(
                not busy and self.json_data is not None and self.original_file_content is not None
            )

    @staticmethod
    def _fog_changed(w):
        return abs(float(w.get('fog_progress', 0) or 0) - float(w.get('fog_original', 0) or 0)) > 1e-9

    def _per_map_files_to_write(self, slot_dir):
        """Per-map files that the next save will modify (fog, objectives/building actors)."""
        paths = []
        if not slot_dir or not getattr(self, '_level_widgets', None):
            return paths
        for lid, w in self._level_widgets.items():
            if self._fog_changed(w):
                fog_path = os.path.join(slot_dir, lid + '_fog_of_war')
                if os.path.isfile(fog_path):
                    paths.append(fog_path)
            if (w.get('objectives') and w.get('objectives_dirty')) or (w.get('buildings') and w.get('buildings_dirty')):
                map_path = map_save_path(slot_dir, lid)
                if os.path.isfile(map_path) and map_path not in paths:
                    paths.append(map_path)
        return paths

    def _create_save_backup(self, map_files):
        backup_dir = self._get_backup_dir(create=True)
        if not backup_dir:
            raise Exception('No backup folder available.')
        backup_path = self.save_codec.create_backup(self.current_save_path, backup_dir)
        if map_files:
            self.save_codec.backup_map_files(backup_path, map_files)
        self.save_codec.cleanup_old_backups(backup_dir, self.config.get('backup_count', BACKUP_MAX_COUNT))
        return backup_path

    def _confirm_unsaved_changes(self):
        """Return True if it is OK to continue (changes saved or discarded)."""
        if not self._modified or self.json_data is None:
            return True
        buttons = QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
        answer = QMessageBox.question(
            self, DIALOG_CONFIRM_TITLE,
            'You have unsaved changes. Save them before continuing?',
            buttons, QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            return bool(self._save_changes())
        return answer == QMessageBox.StandardButton.Discard

    def closeEvent(self, a0):
        if self._busy or not self._confirm_unsaved_changes():
            if a0:
                a0.ignore()
            return
        timer = getattr(self, '_settings_save_timer', None)
        if timer is not None and timer.isActive():
            timer.stop()
            self._save_settings()  # flush a pending debounced settings write
        super().closeEvent(a0)

    def _confirm_game_not_running(self):
        """Return True to continue. Asks first (default No) when RoadCraft is running."""
        if not is_game_running():
            return True
        answer = QMessageBox.question(
            self, DIALOG_WARNING_TITLE, CONFIRM_GAME_RUNNING,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _confirm_save_damaged(self):
        """Return True to continue. If the loaded save failed its MD5/size checks, ask (default
        No) before the first save; once confirmed it is not asked again for this loaded file."""
        if not self._integrity_confirm_pending:
            return True
        details = '\n'.join(self.save_codec._decode_warnings) or WARNING_MD5_MISMATCH
        answer = QMessageBox.question(
            self, DIALOG_WARNING_TITLE, CONFIRM_SAVE_DAMAGED.format(details=details),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self._integrity_confirm_pending = False
        return True

    def _save_changes(self):
        if self._busy or not self.json_data:
            return False
        if self.original_file_content is None or self.current_save_path is None:
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, ERROR_MISSING_ORIGINAL_FILE_OR_PATH)
            return False
        if not self._confirm_save_damaged():
            self.status.showMessage('Save cancelled — the loaded save failed its integrity check.')
            return False
        if not self._confirm_game_not_running():
            self.status.showMessage('Save cancelled — RoadCraft is running.')
            return False
        self._save_level_edits()
        self._set_busy(True)
        self._progress.begin(DIALOG_SAVING_CHANGES_TITLE, DIALOG_SAVING_CHANGES_MESSAGE)
        saved = False
        map_snapshots = {}
        complete_written = False
        try:
            slot_dir = os.path.dirname(self.current_save_path)
            map_files = self._per_map_files_to_write(slot_dir)
            if self.config.get('auto_backup', True):
                try:
                    self._create_save_backup(map_files)
                except Exception as e:
                    answer = QMessageBox.question(
                        self, DIALOG_WARNING_TITLE,
                        f'Could not create a backup before saving:\n{e}\n\nSave anyway without a backup?',
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    if answer != QMessageBox.StandardButton.Yes:
                        self.status.showMessage('Save cancelled — backup failed.')
                        return False
            # Keep the current bytes of every per-map file this save may rewrite. If the save
            # fails before CompleteSave is written, they are put back so the slot stays consistent.
            map_snapshots = self._snapshot_files(map_files)
            write_errors = []
            failed_fog, failed_objectives, failed_buildings = set(), set(), set()
            sv = self.json_data['SslValue']
            orig_locked = sv.get('lockedTrucks')
            if self._locked_set != self._original_locked_set:
                sv['lockedTrucks'] = preserve_ssl_list(orig_locked, sorted(self._locked_set))
            original_global_unlocked = set()
            orig_ut = sv.get('unlockedTrucks')
            if isinstance(orig_ut, dict):
                for trucks in orig_ut.values():
                    if isinstance(trucks, (list, tuple, set)):
                        original_global_unlocked.update(trucks)
            newly_unlocked = self._unlocked_set - original_global_unlocked
            newly_locked = original_global_unlocked - self._unlocked_set
            if newly_unlocked or newly_locked:
                updated_ut = {k: list(v) if isinstance(v, (list, tuple, set)) else [] for k, v in orig_ut.items()} if isinstance(orig_ut, dict) else {}
                target_maps = list(dict.fromkeys([mid for mid, _ in LEVELS_KNOWN] + list(updated_ut.keys())))
                for map_id in target_maps:
                    map_trucks = set(updated_ut.get(map_id, []))
                    map_trucks = (map_trucks | newly_unlocked) - newly_locked
                    updated_ut[map_id] = sorted(map_trucks)
                sv['unlockedTrucks'] = preserve_ssl_dict(sv.get('unlockedTrucks'), updated_ut)
            stored = {}
            for tid in self._garage_set:
                count = self._garage_count.get(tid, 1)
                raw_orig = self._original_stored_trucks.get(tid)
                original = [x for x in raw_orig if isinstance(x, int)] if isinstance(raw_orig, list) else []
                if original:
                    if len(original) < count:
                        next_id = max(original) + 1
                        original = original + list(range(next_id, next_id + count - len(original)))
                    stored[tid] = original[:count]
                else:
                    stored[tid] = list(range(count))
            orig_stored = sv.get('storedTrucks')
            if stored != ssl_dict(orig_stored):
                sv['storedTrucks'] = preserve_ssl_dict(orig_stored, stored)
            if self._new_unlocked_list != self._original_new_unlocked:
                sv['newUnlockedTrucks'] = preserve_ssl_list(
                    self._original_new_unlocked_raw,
                    self._new_unlocked_list,
                )
            stats_changes = self.customization_panel.get_changed_stats_data()
            if 'money' in stats_changes:
                sv['money'] = stats_changes['money']
            if 'xp' in stats_changes:
                sv['xp'] = stats_changes['xp']
            if 'company_name' in stats_changes:
                sv['companyName'] = stats_changes['company_name']
            if 'skip_tutorial' in stats_changes:
                sv['skipTutorial'] = bool(stats_changes['skip_tutorial'])
            write_career_stats(sv, self.customization_panel.get_career_stats())
            if hasattr(self, 'customization_panel'):
                cd = self.customization_panel.get_data()
                originals = getattr(self, '_customization_originals', {})
                cc = dict(sv.get('companyCustomization') or {})
                livery_mat = cd.get('livery')
                if livery_mat and isinstance(livery_mat, str):
                    orig = originals.get('livery')
                    if orig and orig == livery_mat:
                        cc['truckMaterialName'] = orig
                    elif livery_mat in MATERIAL_ORDER():
                        cc['truckMaterialName'] = livery_mat
                    else:
                        cc['truckMaterialName'] = 'customization_material_26'
                logo_icon_idx = cd.get('logo_icon')
                if logo_icon_idx is not None:
                    orig = originals.get('logo_icon')
                    if orig and logo_icon_idx < len(LOGO_SAVE_VALUES()) and (LOGO_SAVE_VALUES()[logo_icon_idx] == orig):
                        cc['graffitiLogotype'] = orig
                    elif 0 <= logo_icon_idx < len(LOGO_SAVE_VALUES()):
                        cc['graffitiLogotype'] = LOGO_SAVE_VALUES()[logo_icon_idx]
                logo_color_idx = cd.get('logo_color')
                if logo_color_idx is not None:
                    orig = originals.get('logo_color')
                    if orig and _idx_from_logo_material(orig) == logo_color_idx:
                        cc['LogotypeMaterialName'] = orig
                    elif 0 <= logo_color_idx < len(LOGO_COLOR_MATERIAL_KEYS()):
                        cc['LogotypeMaterialName'] = LOGO_COLOR_MATERIAL_KEYS()[logo_color_idx]
                    else:
                        cc['LogotypeMaterialName'] = 'customization_material_logo_00'
                    cc['LogotypeRegionName'] = 'logo'
                bg_color_idx = cd.get('bg_color')
                if bg_color_idx is not None:
                    orig = originals.get('bg_color')
                    if orig and _idx_from_logo_material(orig) == bg_color_idx:
                        cc['BackgoundMaterialName'] = orig
                    elif 0 <= bg_color_idx < len(LOGO_COLOR_MATERIAL_KEYS()):
                        cc['BackgoundMaterialName'] = LOGO_COLOR_MATERIAL_KEYS()[bg_color_idx]
                    else:
                        cc['BackgoundMaterialName'] = 'customization_material_logo_00'
                    cc['BackgoundRegionName'] = 'logo_base'
                bg_idx = cd.get('bg_style')
                if bg_idx is not None:
                    orig = originals.get('bg_style')
                    if orig and bg_idx < len(BG_SAVE_VALUES()) and (BG_SAVE_VALUES()[bg_idx] == orig):
                        cc['graffitiBackgound'] = orig
                    elif 0 <= bg_idx < len(BG_SAVE_VALUES()):
                        cc['graffitiBackgound'] = BG_SAVE_VALUES()[bg_idx]
                if cc:
                    cc.setdefault('graffitiBackgound', 'empty')
                    cc.setdefault('graffitiLogotype', 'empty')
                    cc.setdefault('BackgoundRegionName', 'logo_base')
                    cc.setdefault('LogotypeRegionName', 'logo')
                    sv['companyCustomization'] = cc
            difficulty_data = self.difficulty_panel.get_difficulty_data()
            if not isinstance(sv.get(HARDMODE_OPTIONS_KEY), dict):
                sv[HARDMODE_OPTIONS_KEY] = {}
            sv[HARDMODE_OPTIONS_KEY].update(difficulty_data)
            if hasattr(self, '_level_widgets') and self._level_widgets:
                known_ids = set((mid for mid, _ in LEVELS_KNOWN))
                edited_unlocked, edited_completed = set(), set()
                edited_progress, edited_recovery, edited_fogs, edited_fobs, edited_buildings = {}, {}, {}, {}, {}
                for lid, w in self._level_widgets.items():
                    if w['unlocked']:
                        edited_unlocked.add(lid)
                    if w['completed']:
                        edited_completed.add(lid)
                    fog_value = float(w.get('fog_progress', 0) or 0)
                    if w['unlocked'] or w['completed'] or self._map_should_persist_stats(w):
                        edited_progress[lid] = w['progress']
                        edited_recovery[lid] = w['fuel']
                        edited_fobs[lid] = self._merge_fob_resources(sv, lid, w['resources'])
                        edited_fogs[lid] = fog_value
                    # Only rewrite the per-map fog tile file when the fog value was edited (S1);
                    # the generated tile pattern would otherwise replace the real explored area.
                    if slot_dir and self._fog_changed(w):
                        fpath = os.path.join(slot_dir, lid + '_fog_of_war')
                        if os.path.isfile(fpath):
                            try:
                                fog_codec = SaveCodec()
                                hdr, tile_data = fog_codec.decode_file(fpath)
                                tile_data = apply_fog_percent_to_tiles(tile_data, fog_value)
                                fog_codec.encode_file(hdr, tile_data, fpath)
                            except Exception as e:
                                failed_fog.add(lid)
                                write_errors.append(f'{lid}_fog_of_war: fog update failed — {e}')
                    if w.get('buildings') and w.get('buildings_dirty'):
                        edited_buildings[lid] = sanitize_buildings_for_save(w['buildings'])
                edited_unlocked_set = set(edited_unlocked)
                edited_completed_set = set(edited_completed)
                if edited_unlocked_set != self._original_unlocked_levels:
                    sv['unlockedLevels'] = merge_ssl_level_ids(
                        sv.get('unlockedLevels'), known_ids, edited_unlocked,
                    )
                if edited_completed_set != self._original_completed_levels:
                    sv['completedLevels'] = merge_ssl_level_ids(
                        sv.get('completedLevels'), known_ids, edited_completed,
                    )
                if edited_progress:
                    sv['levelsProgress'] = merge_ssl_dict(sv.get('levelsProgress'), edited_progress)
                if edited_recovery:
                    sv['recoveryCoins'] = merge_ssl_dict(sv.get('recoveryCoins'), edited_recovery)
                if edited_fobs:
                    sv['fobsResources'] = merge_ssl_dict(sv.get('fobsResources'), edited_fobs)
                if edited_fogs:
                    sv['fogOfWarProgress'] = merge_ssl_dict(sv.get('fogOfWarProgress'), edited_fogs)
                if edited_buildings:
                    sv['buildings'] = merge_ssl_dict(sv.get('buildings'), edited_buildings)
                if slot_dir:
                    map_jobs = []
                    for lid, w in self._level_widgets.items():
                        objs = w['objectives'] if (w.get('objectives') and w.get('objectives_dirty')) else None
                        blds = edited_buildings.get(lid)
                        if objs is not None or blds is not None:
                            map_jobs.append((lid, objs, blds))
                    # One decode + one encode per per-map file, run off the UI thread.
                    map_results = self._run_blocking(self._patch_map_files, slot_dir, map_jobs)
                    for lid, res in map_results.items():
                        r = res.get('objectives')
                        if r == 'missing':
                            failed_objectives.add(lid)
                            write_errors.append(
                                f'{lid}: objectives not written — per-map save file missing. '
                                'Enter the map in-game first.'
                            )
                        elif isinstance(r, Exception):
                            failed_objectives.add(lid)
                            write_errors.append(f'{lid}: objectives write failed — {r}')
                        r = res.get('buildings')
                        if r == 'missing':
                            failed_buildings.add(lid)
                            write_errors.append(f'{lid}: building actors not updated — per-map file missing.')
                        elif r == 'no_actors':
                            failed_buildings.add(lid)
                            write_errors.append(f'{lid}: building actors not updated — per-map file unreadable or has no ACTORS block.')
                        elif isinstance(r, Exception):
                            failed_buildings.add(lid)
                            write_errors.append(f'{lid}: building actors update failed — {r}')
            self._progress.update_progress(90, DIALOG_SAVE_PROGRESS)
            written = self._run_blocking(
                self._encode_save_file, self.save_codec,
                self.original_file_content[:SAVE_FILE_HEADER_LENGTH], self.json_data, self.current_save_path,
            )
            complete_written = True
            self.original_file_content = written
            self._progress.update_progress(100, DIALOG_SAVE_COMPLETE)
            self.customization_panel.commit_saved_stats()
            self._original_locked_set = set(self._locked_set)
            self._original_new_unlocked_raw = sv.get('newUnlockedTrucks')
            self._original_new_unlocked = list(self._new_unlocked_list)
            self._original_stored_trucks = ssl_dict(sv.get('storedTrucks'))
            saved_cc = sv.get('companyCustomization') or {}
            if isinstance(saved_cc, dict):
                self._customization_originals = {
                    'livery': saved_cc.get('truckMaterialName'),
                    'logo_icon': saved_cc.get('graffitiLogotype'),
                    'logo_color': saved_cc.get('LogotypeMaterialName'),
                    'bg_color': saved_cc.get('BackgoundMaterialName'),
                    'bg_style': saved_cc.get('graffitiBackgound'),
                }
            if write_errors:
                self.status.showMessage(f'CompleteSave saved, but {len(write_errors)} per-map file update(s) failed.')
            else:
                self.status.showMessage(STATUS_SAVE_SUCCESS)
                self._clear_modified()
            if hasattr(self, '_level_widgets') and self._level_widgets:
                self._original_unlocked_levels = {lid for lid, w in self._level_widgets.items() if w['unlocked']}
                self._original_completed_levels = {lid for lid, w in self._level_widgets.items() if w['completed']}
                for lid, w in self._level_widgets.items():
                    w['map_stats_dirty'] = False
                    if lid not in failed_fog:
                        w['fog_original'] = float(w.get('fog_progress', 0) or 0)
                    if lid not in failed_buildings:
                        w['buildings_dirty'] = False
                        if w.get('buildings'):
                            w['buildings_original'] = snapshot_buildings(w['buildings'])
                    if lid not in failed_objectives:
                        w['objectives_dirty'] = False
                        if w.get('objectives'):
                            w['objectives_snapshot'] = snapshot_objectives(w['objectives'])
            self._populate_home_panel(sv)
            self._refresh_backups()
            saved = not write_errors
            if write_errors:
                QMessageBox.warning(
                    self, DIALOG_WARNING_TITLE,
                    'CompleteSave was saved, but some per-map files could not be updated:\n\n'
                    + '\n'.join(write_errors),
                )
        except Exception as e:
            rollback_note = ''
            if map_snapshots and not complete_written:
                failed_restores = self._rollback_files(map_snapshots)
                if failed_restores:
                    rollback_note = (
                        '\n\nSome per-map files were already changed and could not be put back:\n'
                        + '\n'.join(failed_restores)
                        + '\n\nRestore the latest backup from Settings before playing.'
                    )
                else:
                    rollback_note = '\n\nNo files were changed: per-map files were put back as they were before this save.'
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, ERROR_SAVE_CHANGES.format(error=e) + rollback_note)
            self.status.showMessage(STATUS_SAVE_FAIL.format(error=e))
        finally:
            self._progress.end()
            self._set_busy(False)
        return saved

    def _run_blocking(self, fn, *args, **kwargs):
        """Run ``fn`` on a worker thread; the window keeps painting but its controls are
        disabled so nothing can change the data being read or written."""
        tabs = getattr(self, 'tabs', None)
        was_enabled = tabs.isEnabled() if tabs is not None else True
        if tabs is not None:
            tabs.setEnabled(False)
        try:
            return run_in_background(fn, *args, **kwargs)
        finally:
            if tabs is not None:
                tabs.setEnabled(was_enabled)

    @staticmethod
    def _patch_map_files(slot_dir, jobs):
        """Worker: apply objectives + buildings to each per-map file (one decode/encode each)."""
        results = {}
        for lid, objectives, buildings in jobs:
            try:
                results[lid] = patch_map_file(slot_dir, lid, objectives=objectives, buildings=buildings)
            except Exception as e:  # the file itself could not be read or written
                res = {}
                if objectives is not None:
                    res['objectives'] = e
                if buildings is not None:
                    res['buildings'] = e
                results[lid] = res
        return results

    @staticmethod
    def _decode_save_file(path, xor_key):
        """Worker: decode CompleteSave and parse its JSON. Returns (codec, raw file, json)."""
        codec = SaveCodec(xor_key=xor_key)
        file_content, decompressed = codec.decode_file(path)
        if decompressed is None:
            raise Exception(ERROR_DECOMPRESS_SAVE)
        json_data = json.loads(decompressed.decode('utf-8'))
        if not isinstance(json_data, dict):
            raise Exception('Save data is not a JSON object.')
        return codec, file_content, json_data

    @staticmethod
    def _encode_save_file(codec, header, json_data, path):
        """Worker: serialise and atomically write CompleteSave. Returns the written bytes."""
        payload = json.dumps(json_data, separators=(',', ':')).encode('utf-8')
        codec.encode_file(header, payload, path)
        with open(path, 'rb') as f:
            return f.read()

    @staticmethod
    def _read_all_map_objectives(slot_dir, level_ids):
        """Worker: read every map's objectives from its per-map file (exceptions kept per map)."""
        out = {}
        for lid in level_ids:
            try:
                out[lid] = read_map_objectives(slot_dir, lid)
            except Exception as e:
                out[lid] = e
        return out

    @staticmethod
    def _snapshot_files(paths):
        """Read the current bytes of each file (used to undo a failed multi-file save)."""
        snapshots = {}
        for path in paths:
            with open(path, 'rb') as f:
                snapshots[path] = f.read()
        return snapshots

    @staticmethod
    def _rollback_files(snapshots):
        """Write back every file whose content differs from its snapshot. Returns failure messages."""
        failed = []
        for path, original in snapshots.items():
            try:
                with open(path, 'rb') as f:
                    if f.read() == original:
                        continue
            except OSError:
                pass
            try:
                atomic_write_bytes(path, original)
            except OSError as e:
                failed.append(f'{os.path.basename(path)}: {e}')
        return failed

    def _set_current_file(self, path):
        self.current_save_path = path
        self.home_panel.set_file_path(path)
        self._sync_backup_folder_display()

    def _browse_save_file(self):
        if self._busy:
            return
        start_dir = ROADCRAFT_SAVE_PATH if ROADCRAFT_SAVE_PATH and os.path.exists(ROADCRAFT_SAVE_PATH) else ''
        file_path, _ = QFileDialog.getOpenFileName(self, DIALOG_SELECT_SAVE_TITLE, start_dir, DIALOG_SELECT_SAVE_FILTER)
        if file_path:
            if not self._confirm_unsaved_changes():
                return
            self._set_current_file(file_path)
            self._load_save()

    def _load_detected_save(self, path):
        if self._busy or not self._confirm_unsaved_changes():
            return
        self._set_current_file(path)
        self._load_save()

    def _load_save(self):
        if self._busy:
            return False
        if not self.current_save_path:
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, ERROR_SELECT_SAVE_FILE)
            return False
        self._set_busy(True)
        self._progress.begin(DIALOG_LOADING_TITLE, DIALOG_LOADING_MESSAGE)
        try:
            try:
                self._progress.update_progress(10, DIALOG_LOADING_READING)
                codec, file_content, json_data = self._run_blocking(
                    self._decode_save_file, self.current_save_path,
                    self.config.get('xor_key', '') or None,
                )
                self._progress.update_progress(60, DIALOG_LOADING_PARSING)
            except Exception as e:
                # Nothing was committed: keep the previously loaded save (if any) and point the
                # path back at it, so Save can never write old data over the file that failed.
                self.current_save_path = self._loaded_save_path
                self.home_panel.set_file_path(self._loaded_save_path or '')
                self._sync_backup_folder_display()
                QMessageBox.critical(self, DIALOG_ERROR_TITLE, ERROR_LOAD_SAVE.format(error=e))
                self.status.showMessage(STATUS_LOAD_FAIL.format(error=e))
                return False
            self.save_codec = codec
            self.original_file_content = file_content
            self.json_data = json_data
            self._loaded_save_path = None
            self._integrity_confirm_pending = _has_integrity_warning(codec._decode_warnings)
            self._progress.update_progress(80, DIALOG_LOADING_VALIDATING)
            if self.save_codec._decode_warnings:
                QMessageBox.warning(self, DIALOG_WARNING_TITLE, '\n'.join(self.save_codec._decode_warnings))
            warnings = self.save_codec.validate_save_data(self.json_data)
            if warnings:
                QMessageBox.warning(self, DIALOG_WARNING_TITLE, '\n'.join(warnings))
            self._progress.update_progress(100, DIALOG_LOADING_COMPLETE)
            try:
                self._populate_save_data()
            except Exception as e:
                self.json_data = None
                self.original_file_content = None
                QMessageBox.critical(self, DIALOG_ERROR_TITLE, ERROR_LOAD_SAVE.format(error=e))
                self.status.showMessage(STATUS_LOAD_FAIL.format(error=e))
                return False
            self._loaded_save_path = self.current_save_path
            self._refresh_backups()
            self.status.showMessage(STATUS_LOAD_SUCCESS)
            self._clear_modified()
            if self._load_warnings:
                QMessageBox.warning(
                    self, DIALOG_WARNING_TITLE,
                    'Some per-map data could not be read; defaults were used:\n\n' + '\n'.join(self._load_warnings),
                )
            return True
        except Exception as e:
            if self._loaded_save_path != self.current_save_path:
                self.json_data = None
                self.original_file_content = None
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, ERROR_LOAD_SAVE.format(error=e))
            self.status.showMessage(STATUS_LOAD_FAIL.format(error=e))
            return False
        finally:
            self._progress.end()
            self._set_busy(False)

    def _populate_save_data(self):
        if not self.json_data:
            return
        sv = self.json_data.get('SslValue', {})
        self._all_truck_data = self.trucks_data.get_all_trucks()
        locked_list = ssl_list(sv.get('lockedTrucks'))
        unlocked_dict = ssl_dict(sv.get('unlockedTrucks'))
        self._locked_set = set(locked_list)
        self._unlocked_set = set()
        self._original_locked_set = set(locked_list)
        self._original_unlocked_trucks = {
            k: list(v) if isinstance(v, (list, tuple, set)) else []
            for k, v in unlocked_dict.items()
        }
        self._original_new_unlocked_raw = sv.get('newUnlockedTrucks')
        self._original_new_unlocked = ssl_list(sv.get('newUnlockedTrucks'))
        self._new_unlocked_list = list(self._original_new_unlocked)
        self._original_stored_trucks = ssl_dict(sv.get('storedTrucks'))
        self._garage_set = set(self._original_stored_trucks.keys())
        self._garage_count = {
            k: len(v) if isinstance(v, (list, tuple)) else 0
            for k, v in self._original_stored_trucks.items()
        }
        for trucks in unlocked_dict.values():
            if isinstance(trucks, (list, tuple, set)):
                self._unlocked_set.update(trucks)
        self._populate_truck_list()
        stats_data = {'money': sv.get('money', 0), 'xp': sv.get('xp', 0), 'companyName': sv.get('companyName', '')}
        self.customization_panel.set_stats_data(stats_data)
        self.customization_panel.set_career_stats(sv)
        hardmode = sv.get(HARDMODE_OPTIONS_KEY, {})
        self.difficulty_panel.blockSignals(True)
        self.difficulty_panel.set_difficulty_data(hardmode)
        self.difficulty_panel.blockSignals(False)
        cc = sv.get('companyCustomization', {})
        self._populate_customization_data(cc)
        completed = set(ssl_list(sv.get('completedLevels')))
        unlocked = set(ssl_list(sv.get('unlockedLevels')))
        self._original_unlocked_levels = set(unlocked)
        self._original_completed_levels = set(completed)
        progress = ssl_dict(sv.get('levelsProgress'))
        recovery_coins = ssl_dict(sv.get('recoveryCoins'))
        fobs_resources = ssl_dict(sv.get('fobsResources'))
        fog_progress = ssl_dict(sv.get('fogOfWarProgress'))
        # Forget the previous save's selected map so the selection change below cannot
        # write the old detail widgets into the new save's map entry.
        self._current_level_id = None
        self._load_warnings = []
        slot_dir = os.path.dirname(self.current_save_path) if self.current_save_path else None
        prefetched = self._run_blocking(
            self._read_all_map_objectives, slot_dir, [lid for lid, _ in self._levels_known],
        )
        self._level_list.clear()
        self._level_widgets.clear()
        for level_id, level_name in self._levels_known:
            item = QListWidgetItem(level_name)
            item.setData(Qt.ItemDataRole.UserRole, level_id)
            item.setText(f'  {level_name}')
            if level_id in completed:
                c = QColor('#4CAF50')
            elif level_id in unlocked:
                c = QColor(StyleManager.DARK_THEME['accent'])
            else:
                c = QColor(StyleManager.DARK_THEME['text_secondary'])
            item.setForeground(c)
            img_path = self._level_image_map.get(level_id)
            icon = self._level_list_icon(img_path, locked=level_id not in unlocked)
            if not icon.isNull():
                item.setIcon(QIcon(icon))
            self._level_list.addItem(item)
            fv = [0] * 8
            try:
                if level_id in fobs_resources and 'resources' in fobs_resources[level_id]:
                    # list() first: a non-list value still raises and is reported below.
                    fv = _pad_resources(list(fobs_resources[level_id]['resources']))
            except Exception as e:
                fv = [0] * 8
                self._load_warnings.append(f'{level_name}: FOB resources unreadable ({e}).')
            try:
                loaded_buildings = read_level_buildings(sv, level_id)
                from_save = level_has_saved_buildings(sv, level_id)
            except Exception as e:
                loaded_buildings, from_save = [], False
                self._load_warnings.append(f'{level_name}: buildings unreadable ({e}).')
            objectives_from_save = map_save_exists(slot_dir, level_id)
            try:
                objectives = prefetched.get(level_id)
                if isinstance(objectives, Exception):
                    raise objectives
                if objectives is None:
                    objectives = read_map_objectives(slot_dir, level_id)
            except Exception as e:
                objectives_from_save = False
                try:
                    objectives = read_catalog_objectives(level_id)
                except Exception:
                    objectives = []
                self._load_warnings.append(f'{level_name}: per-map save file unreadable ({e}); objectives taken from game data.')
            fog_value = read_level_fog(sv, level_id, 0.0)
            self._level_widgets[level_id] = {
                'unlocked': level_id in unlocked,
                'completed': level_id in completed,
                'progress': progress.get(level_id, 0),
                'fuel': recovery_coins.get(level_id, 0),
                'resources': fv,
                'fog_progress': fog_value,
                'fog_original': fog_value,
                'buildings': loaded_buildings,
                'buildings_original': snapshot_buildings(loaded_buildings),
                'buildings_from_save': from_save,
                'objectives': objectives,
                'objectives_from_save': objectives_from_save,
                'objectives_snapshot': snapshot_objectives(objectives),
                'objectives_dirty': False,
                'buildings_dirty': False,
                'had_progress': level_id in progress,
                'had_fog': level_id in fog_progress,
                'had_fobs': level_id in fobs_resources,
                'had_fuel': level_id in recovery_coins,
                'map_stats_dirty': False,
            }
        if self._level_list.count() > 0:
            self._level_list.setCurrentRow(0)
        self._apply_level_search()
        self._level_list_panel.sync_list_size()
        self._populate_home_panel(sv)

    def _populate_customization_data(self, cc):
        if not hasattr(self, 'customization_panel'):
            return
        data = {}
        originals = {}
        tn = cc.get('truckMaterialName', '')
        if tn and tn in MATERIAL_ORDER():
            data['livery'] = tn
            originals['livery'] = tn
        lg = cc.get('graffitiLogotype', 'empty')
        # Unknown/modded values get no selection, so saving keeps the original value
        # instead of writing index 0 ('empty') over it.
        if lg in LOGO_SAVE_INDEX():
            data['logo_icon'] = LOGO_SAVE_INDEX()[lg]
        originals['logo_icon'] = lg
        ln = cc.get('LogotypeMaterialName', '')
        logo_idx = _idx_from_logo_material(ln)
        if logo_idx >= 0:
            data['logo_color'] = logo_idx
            originals['logo_color'] = ln
        bn = cc.get('BackgoundMaterialName', '')
        bg_color_idx = _idx_from_logo_material(bn)
        if bg_color_idx >= 0:
            data['bg_color'] = bg_color_idx
            originals['bg_color'] = bn
        bg = cc.get('graffitiBackgound', 'empty')
        if bg in BG_SAVE_INDEX():
            data['bg_style'] = BG_SAVE_INDEX()[bg]
        originals['bg_style'] = bg
        self.customization_panel.set_data(data)
        self._customization_originals = originals

    def _populate_home_panel(self, sv):
        completed = set(ssl_list(sv.get('completedLevels')))
        unlocked = set(ssl_list(sv.get('unlockedLevels')))
        known_ids = set((mid for mid, _ in LEVELS_KNOWN))
        cc = sv.get('companyCustomization', {})
        last_lid = sv.get('lastLoadedLevel') or ''
        last_map_name = self._level_name(last_lid) if last_lid else ''
        summary = {'file_path': self.current_save_path or '', 'last_map': last_map_name, 'money': sv.get('money', 0), 'xp': sv.get('xp', 0), 'company': sv.get('companyName', ''), 'unlocked_trucks': len(self._unlocked_set), 'total_trucks': len(self._all_truck_data), 'garage_trucks': sum(self._garage_count.values()), 'levels_unlocked': len(unlocked & known_ids), 'levels_completed': len(completed & known_ids), 'total_levels': len(LEVELS_KNOWN)}
        summary.update(customization_preview_from_save(cc))
        self.home_panel.set_summary(summary)
        if hasattr(self, '_header_save_badge'):
            slot_name = os.path.basename(os.path.dirname(self.current_save_path)) if self.current_save_path else ''
            company = (sv.get('companyName') or '').strip()
            parts = [p for p in (slot_name, company, last_map_name) if p]
            self._header_save_badge.setText('  ·  '.join(parts) if parts else 'Save loaded')
            self._header_save_badge.setStyleSheet(
                'QLabel { background: rgba(240, 184, 0, 18); color: #F0B800;'
                ' border: 1px solid rgba(240, 184, 0, 85); border-radius: 6px;'
                ' padding: 5px 12px; font-size: 11px; font-weight: bold; }'
            )

    def _refresh_home_customization(self):
        if not hasattr(self, 'home_panel') or not hasattr(self, 'customization_panel'):
            return
        cd = self.customization_panel.get_data()
        self.home_panel._update_customization_preview({'logo_icon': cd.get('logo_icon'), 'logo_color': cd.get('logo_color'), 'bg_style': cd.get('bg_style'), 'bg_color': cd.get('bg_color'), 'livery_material': cd.get('livery')})

    @staticmethod
    def _backup_subfolder_name(save_path):
        """Per-save folder name inside a custom backup folder, e.g. '<user id>_SLOT_0'."""
        slot_dir = os.path.dirname(os.path.abspath(save_path))
        slot = os.path.basename(slot_dir)
        parent = os.path.dirname(slot_dir)
        if os.path.basename(parent).lower() == 'save' and os.path.basename(os.path.dirname(parent)).lower() == 'main':
            name = f'{os.path.basename(os.path.dirname(os.path.dirname(parent)))}_{slot}'
        else:
            digest = hashlib.md5(os.path.normcase(slot_dir).encode('utf-8')).hexdigest()[:8]
            name = f'{os.path.basename(parent)}_{slot}_{digest}'
        name = re.sub(r'[^A-Za-z0-9._-]+', '_', name).strip('._')
        return name or 'save'

    def _get_backup_dir(self, create=False):
        custom = (self.config.get('backup_folder') or '').strip()
        if custom:
            target = custom
            if self.current_save_path:
                target = os.path.join(custom, self._backup_subfolder_name(self.current_save_path))
            if create and not os.path.isdir(target):
                os.makedirs(target, exist_ok=True)
            return target
        if self.current_save_path:
            return os.path.dirname(self.current_save_path)
        return None

    def _sync_backup_folder_display(self):
        if not hasattr(self, 'settings_panel'):
            return
        entry = self.settings_panel.backup_folder_entry
        custom = (self.config.get('backup_folder') or '').strip()
        if custom:
            entry.setReadOnly(True)
            entry.setText(display_path(custom))
            entry.setPlaceholderText('')
            entry.setToolTip(custom)
            return
        entry.setReadOnly(True)
        if self.current_save_path:
            save_dir = os.path.dirname(self.current_save_path)
            entry.setText(display_path(save_dir))
            entry.setPlaceholderText('')
            entry.setToolTip('Backups use the same folder as the loaded save file.')
        else:
            entry.clear()
            entry.setPlaceholderText(PLACEHOLDER_BACKUP_FOLDER)
            entry.setToolTip('Load a save file to show its folder path.')

    def _save_settings(self):
        self.config.set('auto_backup', self.auto_backup_toggle.isChecked())
        self.config.set('backup_count', self.backup_count_spin.value())
        self.config.save_config()

    def _browse_backup_folder(self):
        start = (self.config.get('backup_folder') or '').strip()
        if not start or not os.path.isdir(start):
            start = self._get_backup_dir() or os.path.expanduser('~')
        folder = QFileDialog.getExistingDirectory(self, 'Select backup folder', start)
        if folder:
            self.config.set('backup_folder', folder)
            self._save_settings()
            self._sync_backup_folder_display()
            self._refresh_backups()

    def _reset_backup_folder(self):
        self.config.set('backup_folder', '')
        self._save_settings()
        self._sync_backup_folder_display()
        self._refresh_backups()

    def _apply_native_dark_titlebar(self):
        if sys.platform != 'win32':
            return
        try:
            import ctypes
            hwnd = int(self.winId())
            val = ctypes.c_int(1)
            dwm = ctypes.windll.dwmapi
            # Windows 10 20H1+ / Windows 11 dark title bar (20), fallback older Win10 (19)
            if dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val)) != 0:
                dwm.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
            # Windows 11 caption color (#0D0D0D in BGR = 0x000D0D0D)
            caption_color = ctypes.c_int(0x000D0D0D)
            dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color))
        except Exception:
            pass

    def _setup_shortcuts(self):
        QShortcut(QKeySequence('Ctrl+O'), self, self._browse_save_file)
        QShortcut(QKeySequence('Ctrl+S'), self, self._save_changes)
        QShortcut(QKeySequence('Ctrl+Q'), self, self.close)

    def _mark_modified(self):
        if hasattr(self, 'status'):
            self.status.showMessage(STATUS_UNSAVED)
        if self._modified:
            return  # title and Save button already show the unsaved state (called per keystroke)
        self._modified = True
        self.setWindowTitle('* ' + WINDOW_TITLE)
        if hasattr(self, 'save_button'):
            self.save_button.setStyleSheet(StyleManager.get_style('action_button'))
            self.save_button.setText('Save Changes ●')

    def _clear_modified(self):
        self._modified = False
        self.setWindowTitle(WINDOW_TITLE)
        if hasattr(self, 'save_button'):
            self.save_button.setStyleSheet(StyleManager.get_style('ghost_button'))
            self.save_button.setText(BUTTON_SAVE_CHANGES)

    def _garage_all_trucks(self):
        if QMessageBox.question(self, DIALOG_CONFIRM_TITLE, 'Add 1 copy of each unlocked truck to garage?') != QMessageBox.StandardButton.Yes:
            return
        self._mark_modified()
        for tid in self._unlocked_set:
            self._garage_set.add(tid)
            self._garage_count[tid] = self._garage_count.get(tid, 0) + 1
        self._refresh_truck_items()
        self.status.showMessage('All unlocked trucks added to garage.')

    def _ungarage_all_trucks(self):
        if QMessageBox.question(self, DIALOG_CONFIRM_TITLE, 'Remove all trucks from garage?') != QMessageBox.StandardButton.Yes:
            return
        self._mark_modified()
        self._garage_set.clear()
        self._garage_count.clear()
        self._refresh_truck_items()
        self.status.showMessage('All trucks removed from garage.')

    def _refresh_backups(self):
        if not self.current_save_path:
            self.backups_panel.backup_list.clear()
            self.backups_panel.info_label.setText('Load a save file to view its backups.')
            self.backups_panel.backup_list_panel.sync_list_size()
            return
        backup_dir = self._get_backup_dir(create=True)
        if not backup_dir:
            self.backups_panel.backup_list.clear()
            self.backups_panel.info_label.setText('Choose a backup folder in settings, or load a save file.')
            self.backups_panel.backup_list_panel.sync_list_size()
            return
        pattern = os.path.join(backup_dir, BACKUP_FILE_PATTERN.replace('{timestamp}', '*'))
        backups = sorted(glob.glob(pattern), key=os.path.basename, reverse=True)
        self.backups_panel.backup_list.clear()
        for path in backups:
            size_kb = os.path.getsize(path) / 1024
            mtime = datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d  %H:%M:%S')
            name = os.path.basename(path)
            item = QListWidgetItem(f'{name}    {mtime}    {size_kb:.1f} KB')
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.backups_panel.backup_list.addItem(item)
        count = len(backups)
        folder_note = display_path(backup_dir)
        if not (self.config.get('backup_folder') or '').strip():
            folder_note = f'{folder_note}  (save folder)'
        self.backups_panel.info_label.setText(f'{count} backup(s) in: {folder_note}' if count else f'No backups in: {folder_note}')
        self.backups_panel.backup_list_panel.sync_list_size()

    def _restore_backup(self):
        items = self.backups_panel.backup_list.selectedItems()
        if not items:
            QMessageBox.warning(self, DIALOG_WARNING_TITLE, 'Select a backup to restore.')
            return
        if not self.current_save_path:
            QMessageBox.warning(self, DIALOG_WARNING_TITLE, 'Load a save file first.')
            return
        if self._busy:
            return
        if not self._confirm_game_not_running():
            self.status.showMessage('Restore cancelled — RoadCraft is running.')
            return
        backup_path = items[0].data(Qt.ItemDataRole.UserRole)
        if self._modified and self.json_data is not None:
            discard = QMessageBox.question(self, DIALOG_CONFIRM_TITLE, 'You have unsaved changes. Restoring a backup discards them. Continue?')
            if discard != QMessageBox.StandardButton.Yes:
                return
        save_path = self.current_save_path
        slot_dir = os.path.dirname(save_path)
        maps_dir = backup_path + BACKUP_MAPS_SUFFIX
        map_names = []
        if os.path.isdir(maps_dir):
            # Only per-map files this editor backs up (<level_id> and <level_id>_fog_of_war);
            # anything else in the folder is ignored so it can't overwrite other slot files.
            known_files = set()
            for lid, _ in LEVELS_KNOWN:
                known_files.update((lid, lid + '_fog_of_war'))
            map_names = sorted(
                n for n in os.listdir(maps_dir)
                if n in known_files and os.path.isfile(os.path.join(maps_dir, n))
            )
        extra = f'\n\nIt also restores {len(map_names)} per-map file(s).' if map_names else ''
        confirm = QMessageBox.question(self, DIALOG_CONFIRM_TITLE, f'Restore backup:\n{os.path.basename(backup_path)}\n\nThis will overwrite the current save and reload it. The current save is backed up first.{extra}\n\nContinue?')
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            backup_dir = self._get_backup_dir(create=True)
            if not backup_dir:
                raise Exception('No backup folder available.')
            pre_restore = self.save_codec.create_backup(save_path, backup_dir)
            current_maps = [os.path.join(slot_dir, n) for n in map_names if os.path.isfile(os.path.join(slot_dir, n))]
            if current_maps:
                self.save_codec.backup_map_files(pre_restore, current_maps)
        except Exception as e:
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, f'Could not back up the current save before restoring: {e}\n\nRestore cancelled.')
            return
        targets = [save_path] + [os.path.join(slot_dir, n) for n in map_names]
        try:
            # In-memory copy of every file the restore touches, so a failure part-way
            # through can put the whole slot back instead of leaving it half restored.
            snapshots = self._snapshot_files([p for p in targets if os.path.isfile(p)])
        except OSError as e:
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, f'Could not read the current save files: {e}\n\nRestore cancelled.')
            return
        created = []
        try:
            self._replace_file_from(backup_path, save_path)
            for name in map_names:
                dst = os.path.join(slot_dir, name)
                if dst not in snapshots:
                    created.append(dst)
                self._replace_file_from(os.path.join(maps_dir, name), dst)
        except Exception as e:
            failed = self._rollback_files(snapshots)
            for path in created:
                try:
                    if os.path.isfile(path):
                        os.remove(path)
                except OSError as rm_err:
                    failed.append(f'{os.path.basename(path)}: {rm_err}')
            if failed:
                detail = ('Some files could not be put back:\n' + '\n'.join(failed)
                          + f'\n\nThe save as it was before the restore is in:\n{os.path.basename(pre_restore)}')
            else:
                detail = 'Nothing was changed: the slot was put back as it was before the restore.'
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, f'Restore failed: {e}\n\n{detail}')
            self._refresh_backups()
            if not failed:
                return
        else:
            self.status.showMessage(f'Restored: {os.path.basename(backup_path)}')
        if not self._load_save():
            # The file on disk is now the restored backup; never allow the old in-memory data to be saved over it.
            self.json_data = None
            self.original_file_content = None
            self._set_busy(False)

    @staticmethod
    def _replace_file_from(src, dst):
        """Atomically replace ``dst`` with the contents of ``src`` (temp file, fsync, os.replace)."""
        with open(src, 'rb') as f:
            data = f.read()
        atomic_write_bytes(dst, data)

    def _delete_backup(self):
        items = self.backups_panel.backup_list.selectedItems()
        if not items:
            QMessageBox.warning(self, DIALOG_WARNING_TITLE, 'Select a backup to delete.')
            return
        backup_path = items[0].data(Qt.ItemDataRole.UserRole)
        confirm = QMessageBox.question(self, DIALOG_CONFIRM_TITLE, f'Permanently delete:\n{os.path.basename(backup_path)}')
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            os.remove(backup_path)
            if os.path.isdir(backup_path + BACKUP_MAPS_SUFFIX):
                shutil.rmtree(backup_path + BACKUP_MAPS_SUFFIX, ignore_errors=True)
            self._refresh_backups()
            self.status.showMessage(f'Deleted: {os.path.basename(backup_path)}')
        except Exception as e:
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, f'Delete failed: {e}')

    def _open_backup_folder(self):
        folder = self._get_backup_dir(create=False)
        items = self.backups_panel.backup_list.selectedItems()
        if items:
            folder = os.path.dirname(items[0].data(Qt.ItemDataRole.UserRole))
        if folder and os.path.isdir(folder):
            if hasattr(os, 'startfile'):
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', folder])
            return
        QMessageBox.warning(self, DIALOG_WARNING_TITLE, 'No backup folder available.')

    def _manual_backup(self):
        if not self.current_save_path:
            QMessageBox.warning(self, DIALOG_WARNING_TITLE, 'Load a save file first.')
            return
        try:
            backup_dir = self._get_backup_dir(create=True)
            if not backup_dir:
                QMessageBox.warning(self, DIALOG_WARNING_TITLE, 'Choose a backup folder in settings, or load a save file.')
                return
            path = self.save_codec.create_backup(self.current_save_path, backup_dir)
            self.save_codec.cleanup_old_backups(backup_dir, self.config.get('backup_count', BACKUP_MAX_COUNT))
            self._refresh_backups()
            self.status.showMessage(f'Backup created: {os.path.basename(path)}')
        except Exception as e:
            QMessageBox.critical(self, DIALOG_ERROR_TITLE, f'Backup failed: {e}')

def main():
    app = QApplication(sys.argv)
    StyleManager.apply_dark_theme(app)
    window = MainWindow()
    window.showMaximized()
    sys.exit(app.exec())
if __name__ == '__main__':
    main()
