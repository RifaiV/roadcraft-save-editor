from PyQt6.QtGui import QColor, QPalette, QFont
from PyQt6.QtWidgets import QStyleFactory, QPushButton, QLabel
from PyQt6.QtWidgets import QSpinBox, QLineEdit
from PyQt6.QtCore import Qt
import os
from utils import resource_path as _resource_path

class StyleManager:
    DARK_THEME = {'background': '#0D0D0D', 'secondary_bg': '#141414', 'tertiary_bg': '#1A1A1A', 'text': '#EBEBEB', 'text_secondary': '#999999', 'accent': '#F0B800', 'accent_glow': '#FFD940', 'disabled': '#444444', 'border': '#2A2A2A', 'selection_bg': '#2A2A2A', 'error': '#E05555', 'success': '#4CAF50', 'card_bg': '#1C1C1C', 'header_bg': '#1E1E1E', 'panel_bg': '#111111', 'hover_raise': '#222222', 'profile_card_bg': 'rgba(22, 22, 22, 220)'}
    FONTS = {'default': QFont('Segoe UI', 9), 'header': QFont('Segoe UI', 11, QFont.Weight.Bold), 'title': QFont('Segoe UI', 11, QFont.Weight.Bold), 'button': QFont('Segoe UI', 9, QFont.Weight.Bold), 'small': QFont('Segoe UI', 8), 'monospace': QFont('Consolas', 9)}
    DEFAULT_WINDOW_SIZE = (1360, 860)
    MIN_WINDOW_SIZE = (860, 560)
    PANEL_MARGINS = (8, 8, 8, 8)
    PANEL_SPACING = 6
    FORM_LAYOUT_SPACING = 8
    QUICK_BUTTONS_SPACING = 6
    LEVELS_TABLE_HEADER_HEIGHT = 52
    LEVELS_TABLE_ROW_HEIGHT = 40
    LEVELS_TABLE_COLUMN_WIDTHS = [200, 72, 72, 80, 80, 72, 80, 72, 72]
    FOOTER_BUTTON_MIN_WIDTH = 140
    FILE_ENTRY_MIN_WIDTH = 280
    TRUCK_LIST_MIN_WIDTH = 400
    TRUCK_IMAGE_SIZE = 640
    PROFILE_LOGO_GRID_HEIGHT = 580
    PROFILE_GRID_SCROLL_HEIGHT = 420
    PROFILE_COLOR_PICKER_SLOT = 108
    PROFILE_COLOR_PICKER_TOP_OFFSET = -12
    PROFILE_COLOR_SWATCH_SIZE = 28
    PROFILE_COLOR_SWATCH_H_SPACING = 4
    PROFILE_COLOR_SWATCH_V_SPACING = 10
    PROFILE_TITLE_HEIGHT = 16
    PROFILE_CARD_TOP_INSET = {'LIVERY': 8, 'LOGO': -6, 'LOGO BG': -6}
    PROFILE_SWATCH_SIZE = 54
    PROFILE_ICON_SIZE = 76
    PROFILE_ICON_BTN_PAD = 2
    PROFILE_LIVERY_BASE_COLS = 6
    PROFILE_LIVERY_PATTERN_COLS = 6
    PROFILE_LOGO_COLS = 6
    PROFILE_BG_COLS = 6
    PROFILE_CELL_MIN = 44
    BUILDING_TILE_WIDTH = 108
    BUILDING_TILE_HEIGHT = 182
    BUILDING_ICON_SIZE = 72
    BUILDING_CAROUSEL_EXTRA = 40
    SCROLL_TRACK_WIDTH = 12
    SCROLL_TRACK_BG = '#141414'
    SCROLL_THUMB_COLOR = '#4A4A4A'
    SCROLL_THUMB_HOVER = '#5E5E5E'
    SCROLL_THUMB_MIN = 32
    SCROLL_TRACK_RADIUS = 4
    SCROLLBAR_STYLE = (
        "QScrollBar:vertical {"
        f"  width: {SCROLL_TRACK_WIDTH}px;"
        f"  background: {SCROLL_TRACK_BG};"
        f"  border-radius: {SCROLL_TRACK_RADIUS}px;"
        "  margin: 0;"
        "}"
        "QScrollBar::handle:vertical {"
        f"  background: {SCROLL_THUMB_COLOR};"
        f"  min-height: {SCROLL_THUMB_MIN}px;"
        f"  border-radius: {SCROLL_TRACK_RADIUS}px;"
        "}"
        "QScrollBar::handle:vertical:hover {"
        f"  background: {SCROLL_THUMB_HOVER};"
        "}"
        "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
        "  height: 0;"
        "}"
        "QScrollBar:horizontal {"
        f"  height: {SCROLL_TRACK_WIDTH}px;"
        f"  background: {SCROLL_TRACK_BG};"
        f"  border-radius: {SCROLL_TRACK_RADIUS}px;"
        "  margin: 0;"
        "}"
        "QScrollBar::handle:horizontal {"
        f"  background: {SCROLL_THUMB_COLOR};"
        f"  min-width: {SCROLL_THUMB_MIN}px;"
        f"  border-radius: {SCROLL_TRACK_RADIUS}px;"
        "}"
        "QScrollBar::handle:horizontal:hover {"
        f"  background: {SCROLL_THUMB_HOVER};"
        "}"
        "QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {"
        "  width: 0;"
        "}"
    )
    STYLES = {'panel': 'background-color: rgba(20, 20, 20, 240);border-radius: 8px;border: 1px solid {border};padding: 10px;', 'title_label': 'font-size: 11px; font-weight: bold; color: {accent};margin-bottom: 4px; border-bottom: 1px solid {border}; padding-bottom: 6px;', 'main_title_label': 'font-size: 20px; font-weight: bold; color: {accent};', 'dialog_label': 'font-size: 13px; font-weight: bold; margin-bottom: 8px;', 'input_field': 'QLineEdit {{background-color: rgba(30, 30, 30, 220); border: 1px solid {border};border-radius: 6px; padding: 7px 10px; color: {text}; font-size: 13px;}}QLineEdit:focus {{ border: 1px solid {accent}; background-color: rgba(40, 40, 40, 240); }}', 'button': 'QPushButton {{background-color: rgba(40, 40, 40, 220); color: {text}; border: 1px solid {border};border-radius: 6px; padding: 6px 12px; font-weight: bold; font-size: 12px;}}QPushButton:hover {{ background-color: rgba(60, 60, 60, 240); border-color: #555; }}QPushButton:pressed {{ background-color: rgba(30, 30, 30, 250); }}QPushButton:disabled {{ background-color: rgba(28, 28, 28, 180); color: {disabled}; }}', 'action_button': 'QPushButton {{background-color: {accent}; color: #0A0A0A; border: none;border-radius: 6px; padding: 7px 14px; font-weight: bold; font-size: 12px;}}QPushButton:hover {{ background-color: {accent_glow}; }}QPushButton:pressed {{ background-color: #C89600; }}QPushButton:disabled {{ background-color: rgba(180, 140, 40, 180); color: rgba(40, 40, 40, 180); }}', 'ghost_button': 'QPushButton {{background-color: transparent; color: {text_secondary}; border: 1px solid {border};border-radius: 6px; padding: 6px 12px; font-weight: bold; font-size: 12px;}}QPushButton:hover {{ color: {accent}; border-color: {accent}; background-color: rgba(240,184,0,15); }}QPushButton:pressed {{ color: {accent_glow}; }}', 'spinbox': 'QSpinBox {{background-color: rgba(30, 30, 30, 220); border: 1px solid {border};border-radius: 6px; padding: 4px 6px; color: {text}; font-weight: bold; font-size: 13px;min-width: 48px; min-height: 20px;}}QSpinBox:focus {{ border: 1px solid {accent}; }}QSpinBox::up-button {{width: 18px; background-color: rgba(50, 50, 50, 220); border-radius: 2px; margin: 2px 2px 0 2px;}}QSpinBox::down-button {{width: 18px; background-color: rgba(50, 50, 50, 220); border-radius: 2px; margin: 0 2px 2px 2px;}}QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background-color: rgba(80, 80, 80, 240); }}QSpinBox::up-arrow {{image: url("{arrow_up}"); width: 10px; height: 10px;}}QSpinBox::down-arrow {{image: url("{arrow_down}"); width: 10px; height: 10px;}}', 'table_cell_spinbox': 'QSpinBox {{background-color: rgba(30, 30, 30, 220); border: 1px solid {border};border-radius: 4px; padding: 3px 4px; color: {text}; font-weight: bold;min-width: 42px; min-height: 16px; font-size: 12px;}}QSpinBox:focus {{ border: 1px solid {accent}; background-color: rgba(40, 40, 40, 240); }}QSpinBox::up-button, QSpinBox::down-button {{background-color: rgba(48, 48, 48, 220); width: 16px; height: 12px; border-radius: 2px;}}QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background-color: rgba(72, 72, 72, 240); }}', 'list_widget': 'QListWidget {{border: none; background-color: transparent; outline: none;padding: 4px 2px 4px 6px;}}QListWidget::item {{padding: 6px 8px; border: none; border-radius: 5px; margin: 1px 2px;color: {text_secondary}; font-size: 12px;}}QListWidget::item:selected {{background-color: rgba(240, 184, 0, 20); color: {accent};border-left: 2px solid {accent};}}QListWidget::item:hover:!selected {{background-color: rgba(255, 255, 255, 8); color: {text};}}', 'tab_widget': 'QTabWidget::pane {{border-top: 1px solid {border}; background-color: transparent;border-radius: 0 0 8px 8px; top: -1px;}}QTabBar {{ background: transparent; qproperty-drawBase: 0; }}QTabBar::tab {{background-color: rgba(20, 20, 20, 190); color: {text_secondary};padding: 9px 22px; border: 1px solid rgba(42, 42, 42, 140); border-bottom: none; border-top-left-radius: 7px; border-top-right-radius: 7px;margin-right: 4px; font-size: 12px; font-weight: 600; min-width: 78px;}}QTabBar::tab:selected {{color: {accent}; background-color: rgba(240, 184, 0, 16);border: 1px solid rgba(240, 184, 0, 55); border-bottom: 2px solid {accent}; font-weight: bold;}}QTabBar::tab:hover:!selected {{color: {text}; background-color: rgba(255, 255, 255, 10);border: 1px solid #3A3A3A; border-bottom: none;}}QTabBar::scroller {{ width: 24px; }}QTabBar QToolButton {{background: rgba(30, 30, 30, 200); border: 1px solid {border};border-radius: 4px; color: {text_secondary};}}QTabBar QToolButton:hover {{ color: {accent}; border-color: {accent}; }}', 'profile_stat_card': 'QFrame#profileStatCard {{background-color: {profile_card_bg}; border: 1px solid {border};border-radius: 10px; padding: 14px 16px;}}QFrame#profileStatCard:hover {{ border-color: rgba(240, 184, 0, 40); }}', 'profile_stat_value': 'QLabel {{ color: {accent}; font-size: 11px; font-weight: bold;letter-spacing: 1px; background: transparent; border: none; }}', 'profile_stat_label': 'QLabel {{ color: {text_secondary}; font-size: 10px; font-weight: 600;letter-spacing: 1.5px; background: transparent; border: none; }}', 'profile_summary_card': 'QFrame#profileSummaryCard {{background-color: {profile_card_bg}; border: 1px solid {border}; border-radius: 12px;}}', 'profile_logo_well': 'QFrame#profileLogoWell {{background-color: rgba(30, 30, 30, 160); border: 1px solid {border}; border-radius: 10px;}}', 'profile_field_label': 'QLabel {{ color: {text_secondary}; font-size: 11px; font-weight: 600; letter-spacing: 0.3px; background: transparent; border: none; }}', 'profile_stat_tile': 'QFrame#profileStatTile {{background-color: rgba(30, 30, 30, 160); border: 1px solid {border}; border-radius: 8px; padding: 8px 10px;}}', 'career_stat_label': 'QLabel {{ color: {text_secondary}; font-size: 11px; font-weight: 600; letter-spacing: 0.3px; background: transparent; border: none; }}', 'career_stat_spin': 'QSpinBox, QDoubleSpinBox {{background-color: rgba(26, 26, 26, 200); border: 1px solid {border}; border-radius: 4px; padding: 2px 4px; color: {text}; font-weight: bold; font-size: 13px; min-height: 26px; max-height: 28px;}}QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid rgba(240, 184, 0, 55); }}QSpinBox::up-button, QDoubleSpinBox::up-button {{width: 16px; background-color: rgba(44, 44, 44, 220); border-radius: 2px; margin: 2px 2px 0 2px;}}QSpinBox::down-button, QDoubleSpinBox::down-button {{width: 16px; background-color: rgba(44, 44, 44, 220); border-radius: 2px; margin: 0 2px 2px 2px;}}QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{ background-color: rgba(64, 64, 64, 240); }}QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{image: url("{arrow_up}"); width: 10px; height: 10px;}}QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{image: url("{arrow_down}"); width: 10px; height: 10px;}}', 'profile_section_card': 'QFrame#profileSection {{background-color: {profile_card_bg}; border: 1px solid {border};border-radius: 10px;}}', 'profile_section_header': 'QFrame#profileSectionHeader {{background-color: rgba(14, 14, 14, 255);border: 1px solid {border}; border-radius: 8px;}}', 'profile_section_title': 'QLabel {{ color: {accent}; font-size: 10px; font-weight: bold;letter-spacing: 1px; background: transparent; border: none;padding: 0; margin: 0; max-height: 14px; }}', 'profile_subsection_label': 'QLabel {{ color: {text_secondary}; font-size: 9px; font-weight: 600;letter-spacing: 0.5px; padding: 2px 0 0 0; margin: 0;background: transparent; border: none; }}', 'profile_grid_frame': 'QFrame#profileGrid {{background-color: rgba(12, 12, 12, 255);border: 1px solid {border}; border-radius: 8px;}}', 'profile_section_body': 'QFrame#profileSectionBody {{ background: transparent; border: none; }}', 'profile_grid_scroll': 'QScrollArea#profileGridScroll {{ background: transparent; border: none; padding: 0; }}QScrollArea#profileGridScroll > QWidget > QWidget {{ background: transparent; }}QScrollArea#profileGridScroll QScrollBar:vertical {{ width: 0px; max-width: 0px; margin: 0; }}QScrollArea#profileGridScroll QScrollBar:horizontal {{ height: 0px; max-height: 0px; margin: 0; }}', 'sidebar_scroll': 'QScrollArea#truckListScroll, QScrollArea#sidebarScroll {{background: transparent; border: none;}}', 'profile_icon_button': 'QPushButton {{background: rgba(18, 18, 18, 200); border: 1px solid {border}; border-radius: 4px;padding: 0px; margin: 0px; min-width: 0px; min-height: 0px;}}QPushButton:hover {{ border-color: #555; background: rgba(28, 28, 28, 220); }}QPushButton:checked {{border-color: {accent}; background: rgba(240, 184, 0, 18);}}', 'profile_color_swatch': 'QPushButton {{ background-color: {rgba_fill}; border: 1px solid {border};border-radius: 4px; padding: 0; margin: 0; min-width: 0; min-height: 0; }}QPushButton:hover {{ border-color: #888; }}QPushButton:checked {{ border: 2px solid {accent}; }}', 'profile_quick_chip': 'QPushButton {{background-color: rgba(28, 28, 28, 200); color: {text_secondary};border: 1px solid {border}; border-radius: 14px; padding: 5px 14px;font-size: 11px; font-weight: bold;}}QPushButton:hover {{background-color: rgba(240, 184, 0, 12); border-color: rgba(240, 184, 0, 50); color: {text};}}', 'breadcrumb_label': 'QLabel {{ color: {text_secondary}; font-size: 11px; background: transparent; border: none; }}', 'nav_context_label': 'QLabel {{ color: {accent}; font-size: 11px; font-weight: bold;background: transparent; border: none; letter-spacing: 0.5px; }}', 'status_bar': 'QStatusBar {{ background-color: rgba(15, 15, 15, 240); color: #999; padding: 4px 10px; border-top: 1px solid {border}; font-size: 11px; }}', 'dialog': 'QDialog {{ background-color: {background}; border: 1px solid {border}; border-radius: 8px; }}QDialog QLabel {{ color: {text}; font-size: 13px; }}', 'message_box': 'QMessageBox {{ background-color: {background}; }}QMessageBox QLabel {{ color: {text}; font-size: 13px; }}QMessageBox QPushButton {{ min-width: 70px; min-height: 28px; }}', 'progress_bar': 'QProgressBar {{ border: 1px solid #333; border-radius: 4px; background-color: #222; text-align: center; height: 16px; font-size: 10px; color: #0A0A0A; font-weight: bold; }}QProgressBar::chunk {{ background-color: {accent}; border-radius: 3px; }}', 'scrollarea_plain': 'QScrollArea {{ border: none; background: transparent; }} QScrollArea > QWidget > QWidget {{ background: transparent; }}', 'scrollarea': 'QScrollArea {{ border: 1px solid {border}; border-radius: 6px; background-color: transparent; }}QScrollArea #scrollAreaWidgetContents {{ background-color: transparent; }}', 'tooltip': 'QToolTip {{ background-color: rgba(20, 20, 20, 240); color: {accent}; border: 1px solid {border}; padding: 5px; border-radius: 4px; font-size: 11px; }}', 'combo_box': 'QComboBox {{background-color: #1E1E1E; border: 1px solid #3A3A3A;border-radius: 5px; padding: 3px 8px; padding-right: 24px;color: {text}; font-size: 11px; font-weight: 600; min-height: 22px; max-height: 26px;}}QComboBox:hover {{ border: 1px solid #555555; background-color: #242424; }}QComboBox:focus, QComboBox:on {{ border: 1px solid {accent}; }}QComboBox::drop-down {{subcontrol-origin: padding; subcontrol-position: top right; width: 22px;border-left: 1px solid #3A3A3A;border-top-right-radius: 4px; border-bottom-right-radius: 4px;background-color: #282828;}}QComboBox::down-arrow {{width: 8px; height: 8px; image: url({arrow_down}); border: none;}}', 'combo_box_popup': 'QAbstractItemView {{background-color: #1A1A1A; color: {text};border: 1px solid #3A3A3A; border-radius: 5px;padding: 2px; outline: none;selection-background-color: {accent}; selection-color: #111111;}}QAbstractItemView::item {{background-color: transparent; color: {text};padding: 4px 8px; min-height: 18px; border-radius: 3px;font-size: 11px;}}QAbstractItemView::item:hover {{background-color: rgba(240, 184, 0, 22); color: {accent};}}QAbstractItemView::item:selected {{background-color: {accent}; color: #111111;}}QAbstractItemView::item:selected:!active {{background-color: rgba(240, 184, 0, 200); color: #111111;}}', 'main_window': 'QWidget#central_bg {{ background-color: #0D0D0D; }}', 'main_window_with_bg': "QWidget#central_bg {{border-image: url('{background_image}') 0 0 0 0 stretch stretch; background-color: #0D0D0D;}}", 'form_label': 'QLabel {{ font-size: 12px; font-weight: bold; color: {text_secondary}; }}', 'window_min_button': 'QPushButton {{ background-color: transparent; color: #777; border: none; font-size: 16px; min-width: 28px; min-height: 28px; }}QPushButton:hover {{ background-color: #2A2A2A; color: {accent}; }}QPushButton:pressed {{ background-color: #1A1A1A; }}', 'window_max_button': 'QPushButton {{ background-color: transparent; color: #777; border: none; font-size: 13px; min-width: 28px; min-height: 28px; }}QPushButton:hover {{ background-color: #2A2A2A; color: {accent}; }}QPushButton:pressed {{ background-color: #1A1A1A; }}', 'window_close_button': 'QPushButton {{ background-color: transparent; color: #D44; border: none; font-size: 16px; min-width: 28px; min-height: 28px; }}QPushButton:hover {{ background-color: #D44; color: #FFF; }}QPushButton:pressed {{ background-color: #A22; color: #FBB; }}', 'logo_label': 'QLabel {{ background: transparent; margin-left: 6px; margin-right: 6px; }}', 'header_frame': 'QFrame#headerFrame {{background-color: rgba(18, 18, 18, 220); border: 1px solid rgba(46, 46, 46, 180); border-bottom: 2px solid rgba(240, 184, 0, 70); border-radius: 8px; padding: 8px 14px;}}', 'truck_frame': 'background-color: rgba(20, 20, 20, 200); border: 1px solid {border}; border-radius: 6px; padding: 4px;', 'truck_details_small_label': 'font-size: 10px; color: {text_secondary}; margin-top: 4px;', 'splitter': 'QSplitter::handle {{ background-color: {border}; }}QSplitter::handle:horizontal {{ width: 1px; }}QSplitter::handle:vertical {{ height: 1px; }}', 'section_header': 'QLabel {{ color: {accent}; font-size: 10px; font-weight: bold;background: transparent; border: none; padding: 6px 0 2px 8px;letter-spacing: 1px; text-transform: uppercase; }}', 'settings_section_card': 'QFrame#settingsSection {{background-color: {profile_card_bg}; border: 1px solid {border};border-radius: 10px;}}', 'settings_section_title': 'QLabel {{ color: {accent}; font-size: 10px; font-weight: bold;letter-spacing: 1px; background: transparent; border: none; }}', 'settings_row_title': 'QLabel {{ color: {text}; font-size: 12px; font-weight: 600;background: transparent; border: none; }}', 'settings_row_desc': 'QLabel {{ color: {text_secondary}; font-size: 10px;background: transparent; border: none; }}', 'settings_about_body': 'QLabel {{ color: {text_secondary}; font-size: 12px; line-height: 1.45;background: transparent; border: none; }}', 'settings_page_title': 'QLabel {{ color: {accent}; font-size: 22px; font-weight: bold; background: transparent; border: none; }}', 'settings_page_subtitle': 'QLabel {{ color: {text_secondary}; font-size: 12px; background: transparent; border: none; padding-bottom: 4px; }}', 'settings_section_subtitle': 'QLabel {{ color: {text_secondary}; font-size: 11px; background: transparent; border: none; margin-bottom: 4px; }}', 'settings_toolbar': 'QFrame {{ background: rgba(18, 18, 18, 160); border: 1px solid {border}; border-radius: 8px; }}', 'settings_divider': 'QFrame#settingsDivider {{ background-color: {border}; border: none; max-height: 1px; }}', 'settings_debug_button': 'QPushButton {{background-color: rgba(28, 28, 28, 180); color: {text_secondary};border: 1px solid {border}; border-radius: 6px; padding: 6px 12px;font-size: 10px; font-weight: 600;}}QPushButton:hover {{background-color: rgba(40, 40, 40, 200); color: {text}; border-color: #444;}}'}

    @classmethod
    def apply_dark_theme(cls, app):
        try:
            app.setStyle(QStyleFactory.create('Fusion'))
            palette = QPalette()
            c = cls.DARK_THEME
            palette.setColor(QPalette.ColorRole.Window, QColor(c['background']))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(c['text']))
            palette.setColor(QPalette.ColorRole.Base, QColor(c['secondary_bg']))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor(c['tertiary_bg']))
            palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(c['background']))
            palette.setColor(QPalette.ColorRole.ToolTipText, QColor(c['accent']))
            palette.setColor(QPalette.ColorRole.Text, QColor(c['text']))
            palette.setColor(QPalette.ColorRole.Button, QColor(c['secondary_bg']))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor(c['text']))
            palette.setColor(QPalette.ColorRole.BrightText, QColor(c['accent']))
            palette.setColor(QPalette.ColorRole.Link, QColor(c['accent']))
            palette.setColor(QPalette.ColorRole.Highlight, QColor(c['accent']))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor(c['background']))
            palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(c['text_secondary']))
            for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
                palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(c['disabled']))
            app.setPalette(palette)
            app.setStyleSheet(cls.get_style('tooltip'))
        except Exception:
            pass

    _style_cache = {}
    _STYLE_CACHE_MAX = 512

    @classmethod
    def get_style(cls, style_name, **kwargs):
        # Memoized per (name, kwargs): the templates and theme are constant, and this is
        # called for every widget built. Unhashable kwargs fall through uncached.
        try:
            key = (cls, style_name, frozenset(kwargs.items()))
            hash(key)
        except TypeError:
            return cls._format_style(style_name, kwargs)
        cache = StyleManager._style_cache
        style = cache.get(key)
        if style is None:
            style = cls._format_style(style_name, kwargs)
            if len(cache) >= cls._STYLE_CACHE_MAX:
                cache.clear()
            cache[key] = style
        return style

    @classmethod
    def _format_style(cls, style_name, kwargs):
        try:
            if style_name not in cls.STYLES:
                return ''
            theme = {
                **cls.DARK_THEME,
                'arrow_up': cls.get_arrow_up_path().replace('\\', '/'),
                'arrow_down': cls.get_arrow_down_path().replace('\\', '/'),
                **kwargs,
            }
            return cls.STYLES[style_name].format(**theme)
        except Exception:
            return ''

    @classmethod
    def create_title_label(cls, text):
        label = QLabel(text)
        label.setStyleSheet(cls.get_style('title_label'))
        label.setFont(cls.FONTS['title'])
        return label

    @classmethod
    def create_button(cls, text, action_button=False, ghost=False):
        button = QPushButton(text)
        if ghost:
            button.setStyleSheet(cls.get_style('ghost_button'))
        else:
            style = 'action_button' if action_button else 'button'
            button.setStyleSheet(cls.get_style(style))
        button.setFont(cls.FONTS['button'])
        return button

    @classmethod
    def create_input_field(cls, placeholder='', read_only=False):
        field = QLineEdit()
        field.setStyleSheet(cls.get_style('input_field'))
        field.setFont(cls.FONTS['default'])
        if placeholder:
            field.setPlaceholderText(placeholder)
        if read_only:
            field.setReadOnly(True)
        return field

    @classmethod
    def create_spinbox(cls, min_val=0, max_val=100, value=0, table_cell=False):
        spinbox = QSpinBox()
        spinbox.setRange(min_val, max_val)
        spinbox.setValue(value)
        style = 'table_cell_spinbox' if table_cell else 'spinbox'
        spinbox.setStyleSheet(cls.get_style(style))
        spinbox.setFont(cls.FONTS['default'])
        return spinbox


    @classmethod
    def profile_tile_icon(cls, cell):
        return max(1, cell)

    @classmethod
    def profile_tile_outer(cls, cell):
        return cls.profile_tile_icon(cell) + cls.PROFILE_ICON_BTN_PAD

    @classmethod
    def hide_native_scrollbars(cls, widget):
        widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        if hasattr(widget, 'setViewportMargins'):
            widget.setViewportMargins(0, 0, 0, 0)

    @classmethod
    def apply_combo_style(cls, combo):
        combo.setStyleSheet(cls.get_style('combo_box'))
        view = combo.view()
        if view is None:
            return
        view.setStyleSheet(cls.get_style('combo_box_popup'))
        pal = view.palette()
        pal.setColor(QPalette.ColorRole.Base, QColor('#1A1A1A'))
        pal.setColor(QPalette.ColorRole.Window, QColor('#1A1A1A'))
        pal.setColor(QPalette.ColorRole.Text, QColor(cls.DARK_THEME['text']))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(cls.DARK_THEME['accent']))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor('#111111'))
        view.setPalette(pal)

    @classmethod
    def apply_list_style(cls, list_widget):
        list_widget.setStyleSheet(cls.get_style('list_widget'))
        list_widget.setAlternatingRowColors(False)

    @classmethod
    def apply_list_scroll_style(cls, list_widget):
        cls.hide_native_scrollbars(list_widget)
        cls.apply_list_style(list_widget)

    @staticmethod
    def resource_path(relative_path):
        return _resource_path(relative_path)

    @staticmethod
    def get_logo_path():
        return StyleManager.resource_path(os.path.join('assets', 'ui', 'logo.png'))

    @staticmethod
    def get_arrow_up_path():
        return StyleManager.resource_path(os.path.join('assets', 'ui', 'arrow_up.svg'))

    @staticmethod
    def get_arrow_down_path():
        return StyleManager.resource_path(os.path.join('assets', 'ui', 'arrow_down.svg'))
