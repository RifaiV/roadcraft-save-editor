"""Shared widgets and helpers: icons, settings rows, progress panel, scroll areas, toggles.

Part of the panels package (split from the former panels.py; code unchanged)."""
import os
import re
import functools
from PyQt6.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QHBoxLayout, QPushButton, QSpinBox, QDoubleSpinBox, QLineEdit, QFrame, QApplication, QSizePolicy, QScrollArea, QComboBox, QWidget, QLayout
from PyQt6.QtGui import QColor, QPixmap, QPainter, QImage, QPen
from PyQt6.QtCore import Qt, QByteArray, QPointF, QRectF, QSize, QRect, QTimer
from PyQt6.QtSvg import QSvgRenderer
from style import StyleManager
from trucks import compose_icon_on_plate
from constants import resource_icon_path
from utils import resource_path

# Project root (images/, game_data/): this module lives in <root>/panels/.
_APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def clear_layout(layout, recursive=False):
    """Remove every item from ``layout``; widgets are deleted with deleteLater().

    With ``recursive`` a nested layout is emptied the same way (the nested layout itself
    is only taken out, as before). Spacers/stretches are simply removed.
    """
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        elif recursive and item.layout() is not None:
            clear_layout(item.layout(), recursive=True)


def _pixmap_cache(maxsize=512):
    """Memoize a function that renders a QPixmap from files on disk.

    Icons were re-read and re-rendered from SVG on every selection change. Each call
    still returns its own QPixmap handle, so a caller painting on the result cannot
    change the cached copy (QPixmap copies are implicitly shared until written).
    """
    def decorate(fn):
        cached = functools.lru_cache(maxsize=maxsize)(fn)

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                pm = cached(*args, **kwargs)
            except TypeError:  # unhashable argument: render without caching
                return fn(*args, **kwargs)
            return QPixmap(pm) if pm is not None else pm

        wrapper.cache_clear = cached.cache_clear
        return wrapper
    return decorate


@_pixmap_cache()
def _ui_icon_pixmap(icon_name, size=28, colorize=None):
    """Load a UI SVG/PNG icon. Checks game_data/images/ui/ first (extracted game icons),
    then falls back to assets/ui/ (bundled app assets)."""
    if not icon_name:
        return QPixmap()
    
    # Resolve per-file so a partial AppData/game_data/images/ui folder never hides bundled icons.
    pm = QPixmap()
    svg_path = ''
    for rel_dir in (os.path.join('game_data', 'images', 'ui'), os.path.join('assets', 'ui')):
        cand = resource_path(os.path.join(rel_dir, f'{icon_name}.svg'))
        if os.path.isfile(cand):
            svg_path = cand
            break

    if svg_path:
        with open(svg_path, 'rb') as handle:
            svg_data = handle.read()
        renderer = QSvgRenderer(QByteArray(svg_data))
        if renderer.isValid():
            render_size = max(size * 3, 64)
            img = QImage(render_size, render_size, QImage.Format.Format_ARGB32)
            img.fill(QColor(0, 0, 0, 0))
            painter = QPainter(img)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            renderer.render(painter, QRectF(0, 0, render_size, render_size))
            painter.end()
            pm = QPixmap.fromImage(img)

    # Try PNG fallback in same order
    if pm.isNull():
        for rel_dir in (os.path.join('game_data', 'images', 'ui'), os.path.join('assets', 'ui')):
            png_path = resource_path(os.path.join(rel_dir, f'{icon_name}.png'))
            if os.path.isfile(png_path):
                pm = QPixmap(png_path)
                if not pm.isNull():
                    break
    
    if not pm.isNull():
        if colorize:
            painter = QPainter(pm)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(pm.rect(), QColor(colorize))
            painter.end()
        return pm.scaled(
            size, size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return QPixmap()


def _settings_row(title, control, description=None, icon_name=None, colorize=None):
    row = QFrame()
    row.setStyleSheet('background: transparent; border: none;')
    row.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    row_layout = QHBoxLayout(row)
    row_layout.setContentsMargins(0, 4, 0, 4)
    row_layout.setSpacing(12)
    if icon_name:
        pix = _ui_icon_pixmap(icon_name, colorize=colorize)
        if not pix.isNull():
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(28, 28)
            icon_lbl.setPixmap(pix)
            icon_lbl.setStyleSheet('background: transparent; border: none; padding: 0;')
            row_layout.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
    text_col = QVBoxLayout()
    text_col.setSpacing(2)
    title_lbl = QLabel(title)
    title_lbl.setWordWrap(True)
    title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    title_lbl.setStyleSheet(StyleManager.get_style('settings_row_title'))
    text_col.addWidget(title_lbl)
    if description:
        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet(StyleManager.get_style('settings_row_desc'))
        desc_lbl.setWordWrap(True)
        desc_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        text_col.addWidget(desc_lbl)
    row_layout.addLayout(text_col, 2)
    if isinstance(control, QComboBox):
        control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row_layout.addWidget(control, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    else:
        row_layout.addWidget(control, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return row


def _settings_block(title, description, widget):
    block = QFrame()
    block.setStyleSheet('background: transparent; border: none;')
    layout = QVBoxLayout(block)
    layout.setContentsMargins(0, 6, 0, 6)
    layout.setSpacing(6)
    title_lbl = QLabel(title)
    title_lbl.setStyleSheet(StyleManager.get_style('settings_row_title'))
    layout.addWidget(title_lbl)
    if description:
        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet(StyleManager.get_style('settings_row_desc'))
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)
    layout.addWidget(widget)
    return block


def _build_tab_page_header(title, subtitle):
    header = QFrame()
    header.setStyleSheet('background: transparent; border: none;')
    hl = QVBoxLayout(header)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.setSpacing(4)
    title_lbl = QLabel(title)
    title_lbl.setStyleSheet(StyleManager.get_style('settings_page_title'))
    subtitle_lbl = QLabel(subtitle)
    subtitle_lbl.setStyleSheet(StyleManager.get_style('settings_page_subtitle'))
    subtitle_lbl.setWordWrap(True)
    hl.addWidget(title_lbl)
    hl.addWidget(subtitle_lbl)
    return header


def _clamp_spin_value(spin, value):
    """Coerce a save value into the spinbox range (QSpinBox.setValue clamps silently and
    raises OverflowError for values >= 2**31)."""
    is_float = isinstance(spin, QDoubleSpinBox)
    try:
        v = float(value) if is_float else int(value)
    except (TypeError, ValueError, OverflowError):
        v = 0
    if is_float and v != v:
        v = 0.0
    return max(spin.minimum(), min(spin.maximum(), v))


class InlineProgressPanel(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('inlineProgressPanel')
        self.setVisible(False)
        self.setFixedWidth(300)
        self.setStyleSheet(StyleManager.get_style('settings_section_card'))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        self._title = QLabel()
        self._title.setStyleSheet(StyleManager.get_style('dialog_label'))
        self._bar = QProgressBar()
        self._bar.setValue(0)
        self._bar.setFixedHeight(8)
        self._bar.setTextVisible(False)
        self._bar.setStyleSheet(StyleManager.get_style('progress_bar'))
        self._detail = QLabel('')
        self._detail.setWordWrap(True)
        self._detail.setStyleSheet(StyleManager.get_style('settings_row_desc'))
        layout.addWidget(self._title)
        layout.addWidget(self._bar)
        layout.addWidget(self._detail)

    def begin(self, title='', message=''):
        self._title.setText(title)
        self._detail.setText(message)
        self._bar.setValue(0)
        self.setVisible(True)
        QApplication.processEvents()

    def update_progress(self, value, detail=''):
        self._bar.setValue(value)
        if detail:
            self._detail.setText(detail)
        QApplication.processEvents()

    def end(self):
        self.setVisible(False)
        self._bar.setValue(0)
        self._title.clear()
        self._detail.clear()


class ScalableImageLabel(QLabel):

    def __init__(self, parent=None, min_width=240, min_height=160, fill_bg=True, left_align=False, y_shift=0):
        super().__init__(parent)
        self._source = QPixmap()
        self._lock_pixmap = QPixmap()
        self._locked = False
        self._scaled_key = (0, 0, 0, False)
        self._fill_bg = fill_bg
        self._left_align = left_align
        self._y_shift = y_shift
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(min_width, min_height)
        self.setStyleSheet('background: transparent; border: none;')

    def set_lock_pixmap(self, pixmap):
        self._lock_pixmap = pixmap if pixmap is not None and not pixmap.isNull() else QPixmap()
        self._scaled_key = (0, 0, 0, self._locked)
        self._rescale()

    def set_source_path(self, path):
        if path and os.path.exists(path):
            self.set_source_pixmap(QPixmap(path))
        else:
            self.clear_image()

    def set_source_pixmap(self, pixmap, locked=False):
        self._source = pixmap if pixmap is not None and (not pixmap.isNull()) else QPixmap()
        self._locked = locked
        self._scaled_key = (0, 0, 0, locked)
        self._rescale()

    def clear_image(self):
        self._source = QPixmap()
        self._locked = False
        self._scaled_key = (0, 0, 0, False)
        w = max(1, self.width())
        h = max(1, self.height())
        self.setPixmap(compose_icon_on_plate(QPixmap(), w, h, preview=True))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def _rescale(self):
        w = max(1, self.width())
        h = max(1, self.height())
        source_key = id(self._source)
        key = (source_key, w, h, self._locked)
        if key == self._scaled_key and self.pixmap() and (not self.pixmap().isNull()):
            return
        self._scaled_key = key
        self.setPixmap(compose_icon_on_plate(
            self._source,
            w,
            h,
            preview=True,
            locked=self._locked,
            lock_pixmap=self._lock_pixmap,
            fill=self._fill_bg,
            left_align=self._left_align,
            y_shift=self._y_shift,
        ))


class BasePanel(QFrame):

    def __init__(self, title='', parent=None):
        super().__init__(parent)
        self.setObjectName('basePanel')
        self.setStyleSheet(StyleManager.get_style('panel'))
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(*StyleManager.PANEL_MARGINS)
        self.main_layout.setSpacing(StyleManager.PANEL_SPACING)
        if title:
            self.title_label = StyleManager.create_title_label(title)
            self.main_layout.addWidget(self.title_label)


class ToggleSwitch(QPushButton):

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(44, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        on = self.isChecked()
        bg = QColor('#F0B800') if on else QColor('#2a2a2a')
        bdr = QColor('#F0B800') if on else QColor('#555')
        p.setPen(QPen(bdr, 1))
        p.setBrush(bg)
        p.drawRoundedRect(r, 11, 11)
        knob_r = 8
        y = r.center().y() - knob_r
        x = r.right() - knob_r * 2 - 2 if on else r.left() + 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#fff'))
        p.drawEllipse(QPointF(int(x + knob_r), int(y + knob_r)), knob_r, knob_r)
        p.end()


class _EditorTabMixin:
    _PREVIEW_NAME_PLATE = 'QFrame#previewNamePlate { background: rgba(22,22,22,220); border: 1px solid #2A2A2A; border-radius: 10px; }'
    _PREVIEW_NAME_STYLE = 'QLabel { color: #FFF; font-size: 16px; font-weight: bold; background: transparent; border: none; padding: 0; }'
    _LIST_SEARCH_STYLE = 'QLineEdit { background: rgba(30, 30, 30, 220); border: 1px solid #2A2A2A;border-radius: 6px; padding: 6px 10px; color: #CCC; font-size: 12px; }QLineEdit:focus { border-color: #F0B800; }'

    @staticmethod
    def _section_card(title, subtitle=None):
        card = QFrame()
        card.setObjectName('settingsSection')
        card.setStyleSheet(StyleManager.get_style('settings_section_card'))
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)
        header = QLabel(title)
        header.setStyleSheet(StyleManager.get_style('settings_section_title'))
        layout.addWidget(header)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setStyleSheet(StyleManager.get_style('settings_row_desc'))
            sub.setWordWrap(True)
            layout.addWidget(sub)
        return (card, layout)

    @staticmethod
    def _divider():
        line = QFrame()
        line.setObjectName('settingsDivider')
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(StyleManager.get_style('settings_divider'))
        return line

    _RESOURCE_ICON_SIZE = 40

    @staticmethod
    def _resource_icon_pixmap(icon_key, size=None):
        if size is None:
            size = _EditorTabMixin._RESOURCE_ICON_SIZE
        rel = resource_icon_path(icon_key)
        if not rel:
            return QPixmap()
        path = resource_path(rel)
        if not os.path.isfile(path):
            return QPixmap()
        return QPixmap(path).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

    @staticmethod
    def _resource_field(title, control, icon_key):
        frame = QFrame()
        frame.setStyleSheet('background: transparent; border: none;')
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        col = QVBoxLayout(frame)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        icon_size = _EditorTabMixin._RESOURCE_ICON_SIZE
        icon = QLabel()
        pix = _EditorTabMixin._resource_icon_pixmap(icon_key, icon_size)
        if pix.isNull():
            icon.setFixedSize(0, 0)
        else:
            icon.setPixmap(pix)
            icon.setFixedSize(icon_size, icon_size)
            icon.setScaledContents(True)
            icon.setStyleSheet('background: transparent; border: none;')
        lbl = QLabel(title)
        lbl.setStyleSheet(StyleManager.get_style('settings_row_desc'))
        lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lbl.setWordWrap(True)
        col.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)
        col.addWidget(lbl, 0, Qt.AlignmentFlag.AlignHCenter)
        col.addWidget(control)
        return frame

    @staticmethod
    def _responsive_spinbox(min_val, max_val, value=0):
        spin = StyleManager.create_spinbox(min_val, max_val, value)
        spin.setMinimumWidth(96)
        spin.setMinimumHeight(30)
        spin.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return spin


class FlowLayout(QLayout):

    def __init__(self, parent=None, margin=4, spacing=4, h_spacing=None, v_spacing=None):
        super().__init__(parent)
        self.setContentsMargins(margin, margin, margin, margin)
        self._h_spacing = spacing if h_spacing is None else h_spacing
        self._v_spacing = spacing if v_spacing is None else v_spacing
        self._items = []

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return QSize(200, 80)

    def minimumSize(self):
        return QSize(80, 40)

    def _do_layout(self, rect, only_height):
        m = self.contentsMargins()
        x = rect.x() + m.left()
        y = rect.y() + m.top()
        line_h = 0
        total_w = rect.width() - m.left() - m.right()
        for item in self._items:
            w = item.widget().minimumSize().width()
            h = item.widget().minimumSize().height()
            if x + w > rect.x() + total_w and line_h > 0:
                x = rect.x() + m.left()
                y += line_h + self._v_spacing
                line_h = 0
            if not only_height:
                item.setGeometry(QRect(x, y, w, h))
            x += w + self._h_spacing
            line_h = max(line_h, h)
        return y + line_h + m.bottom() - rect.y()


def _profile_cell_size(viewport_width, cols):
    margins = 0
    spacing = 6
    if cols <= 0 or viewport_width <= margins:
        return StyleManager.PROFILE_CELL_MIN
    inner = viewport_width - margins - spacing * (cols - 1)
    return max(StyleManager.PROFILE_CELL_MIN, inner // cols - 4)


class ScrollTrack(QFrame):

    def __init__(self, scroll_widget, parent=None, orientation=Qt.Orientation.Vertical):
        super().__init__(parent)
        self._scroll = scroll_widget
        self._drag_offset = None
        self._thumb_hover = False
        self._orientation = orientation
        if orientation == Qt.Orientation.Horizontal:
            self.setFixedHeight(StyleManager.SCROLL_TRACK_WIDTH)
            sb = scroll_widget.horizontalScrollBar()
        else:
            self.setFixedWidth(StyleManager.SCROLL_TRACK_WIDTH)
            sb = scroll_widget.verticalScrollBar()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        sb.valueChanged.connect(self._refresh)
        sb.rangeChanged.connect(lambda *_: self._refresh())

    def _refresh(self):
        if self._orientation == Qt.Orientation.Horizontal:
            sb = self._scroll.horizontalScrollBar()
        else:
            sb = self._scroll.verticalScrollBar()
        self.setVisible(sb.maximum() > 0)
        self.update()

    def _metrics(self):
        if self._orientation == Qt.Orientation.Horizontal:
            sb = self._scroll.horizontalScrollBar()
            span_max = self.width()
        else:
            sb = self._scroll.verticalScrollBar()
            span_max = self.height()
        if sb.maximum() <= 0 or span_max <= 0:
            return None
        page = sb.pageStep()
        total = sb.maximum() + page
        thumb = max(StyleManager.SCROLL_THUMB_MIN, int(span_max * page / total))
        span = max(1, span_max - thumb)
        pos = int(span * sb.value() / max(1, sb.maximum()))
        return (sb, span_max, thumb, span, pos)

    def paintEvent(self, event):
        m = self._metrics()
        if not m:
            return
        _sb, span_max, thumb, _span, pos = m
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        r = StyleManager.SCROLL_TRACK_RADIUS
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(StyleManager.SCROLL_TRACK_BG))
        p.drawRoundedRect(1, 1, w - 2, h - 2, r, r)
        thumb_color = StyleManager.SCROLL_THUMB_HOVER if self._thumb_hover else StyleManager.SCROLL_THUMB_COLOR
        p.setBrush(QColor(thumb_color))
        if self._orientation == Qt.Orientation.Horizontal:
            p.drawRoundedRect(pos, 2, thumb, h - 4, r, r)
        else:
            p.drawRoundedRect(2, pos, w - 4, thumb, r, r)
        p.end()

    def _thumb_rect(self):
        m = self._metrics()
        if not m:
            return None
        _sb, span_max, thumb, _span, pos = m
        if self._orientation == Qt.Orientation.Horizontal:
            return QRect(pos, 0, thumb, self.height())
        return QRect(0, pos, self.width(), thumb)

    def mousePressEvent(self, event):
        m = self._metrics()
        if not m or event.button() != Qt.MouseButton.LeftButton:
            return
        sb, span_max, thumb, span, pos = m
        if self._orientation == Qt.Orientation.Horizontal:
            cursor_pos = int(event.position().x())
            on_thumb = pos <= cursor_pos <= pos + thumb
        else:
            cursor_pos = int(event.position().y())
            on_thumb = pos <= cursor_pos <= pos + thumb
        if on_thumb:
            self._drag_offset = cursor_pos - pos
        else:
            self._drag_offset = thumb // 2
            sb.setValue(int((cursor_pos - self._drag_offset) / span * sb.maximum()))

    def mouseMoveEvent(self, event):
        rect = self._thumb_rect()
        self._thumb_hover = rect is not None and rect.contains(int(event.position().x()), int(event.position().y()))
        self.update()
        if self._drag_offset is None:
            return
        m = self._metrics()
        if not m:
            return
        sb, _span_max, _thumb, span, _pos = m
        if self._orientation == Qt.Orientation.Horizontal:
            cursor_pos = int(event.position().x())
        else:
            cursor_pos = int(event.position().y())
        sb.setValue(int(max(0, min(1, (cursor_pos - self._drag_offset) / span)) * sb.maximum()))

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

    def leaveEvent(self, event):
        self._thumb_hover = False
        self.update()

    def wheelEvent(self, event):
        if hasattr(self._scroll, 'wheelEvent'):
            self._scroll.wheelEvent(event)


class HorizontalScrollArea(QScrollArea):

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            bar = self.horizontalScrollBar()
            step = max(48, bar.singleStep() * 2)
            bar.setValue(bar.value() - int(delta / 120 * step))
            event.accept()
            return
        super().wheelEvent(event)


@_pixmap_cache()
def _load_ui_svg_icon(filename, size=40, tint=None):
    # Check AppData/game_data/images/ui/ first (extracted game icons), then assets/ui/ (bundled app assets)
    path = resource_path(os.path.join('game_data', 'images', 'ui', f'{filename}.svg'))
    if not os.path.isfile(path):
        path = resource_path(os.path.join('assets', 'ui', f'{filename}.svg'))
        if not os.path.isfile(path):
            return QPixmap()
    with open(path, 'rb') as handle:
        svg_data = handle.read()
    renderer = QSvgRenderer(QByteArray(svg_data))
    if not renderer.isValid():
        return QPixmap()
    img = QImage(size * 2, size * 2, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if tint is not None:
        painter.setOpacity(0.95)
    renderer.render(painter, QRectF(0, 0, size * 2, size * 2))
    painter.end()
    pix = QPixmap.fromImage(img).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    if tint is not None and not pix.isNull():
        tinted = QPixmap(pix.size())
        tinted.fill(QColor(0, 0, 0, 0))
        tp = QPainter(tinted)
        tp.setRenderHint(QPainter.RenderHint.Antialiasing)
        tp.drawPixmap(0, 0, pix)
        tp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        tp.fillRect(tinted.rect(), QColor(tint))
        tp.end()
        return tinted
    return pix


def _hex_to_rgb(hex_color: str) -> str:
    """Convert '#RRGGBB' to 'R, G, B' for use in rgba()."""
    h = hex_color.lstrip('#')
    if len(h) == 6:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f'{r}, {g}, {b}'
    return '200, 200, 200'


class ListScrollArea(QScrollArea):

    def __init__(self, list_widget, object_name='listScroll', parent=None):
        super().__init__(parent)
        self._list = list_widget
        self.setObjectName(object_name)
        self.setWidgetResizable(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        StyleManager.hide_native_scrollbars(self)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setStyleSheet(f'QScrollArea#{object_name} {{ background: transparent; border: none; }}')
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setWidget(list_widget)
        QTimer.singleShot(0, self.sync_list_size)

    def sync_list_size(self):
        vp = self.viewport()
        w = max(1, vp.width())
        self._list.setFixedWidth(w)
        count = self._list.count()
        if count == 0:
            content_h = 1
        else:
            content_h = sum((self._list.sizeHintForRow(i) for i in range(count) if not self._list.isRowHidden(i)))
            fw = self._list.frameWidth() * 2
            m = self._list.contentsMargins()
            content_h += fw + m.top() + m.bottom()
        self._list.setFixedHeight(max(1, content_h))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sync_list_size()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_list_size()


class ListScrollPanel(QWidget):

    def __init__(self, list_widget, object_name='listScroll', parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll = ListScrollArea(list_widget, object_name, self)
        self.track = ScrollTrack(self.scroll, self)
        layout.addWidget(self.scroll, 1)
        layout.addWidget(self.track)

    def sync_list_size(self):
        self.scroll.sync_list_size()
        self.track.update()


class ScrollPanel(QWidget):

    def __init__(self, scroll_widget, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        StyleManager.hide_native_scrollbars(scroll_widget)
        self.scroll = scroll_widget
        self.track = ScrollTrack(scroll_widget, self)
        layout.addWidget(scroll_widget, 1)
        layout.addWidget(self.track)


class ProfileGridScrollPanel(QWidget):

    def __init__(self, grid, parent=None, height=None):
        super().__init__(parent)
        self._grid = grid
        self._fixed_height = height or StyleManager.PROFILE_GRID_SCROLL_HEIGHT
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._scroll = QScrollArea()
        self._scroll.setObjectName('profileGridScroll')
        self._scroll.setWidgetResizable(False)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        StyleManager.hide_native_scrollbars(self._scroll)
        self._scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(self._fixed_height)
        self._scroll.setMinimumHeight(self._fixed_height)
        self._scroll.setStyleSheet(StyleManager.get_style('profile_grid_scroll'))
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._scroll.setWidget(grid)
        grid.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.track = ScrollTrack(self._scroll, self)
        layout.addWidget(self._scroll, 1)
        layout.addWidget(self.track)

    def _sync_grid_width(self):
        width = self._scroll.viewport().width()
        if width > 0 and hasattr(self._grid, 'reflow_to_width'):
            self._grid.reflow_to_width(width)
        self.track.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_grid_width()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_grid_width()


def _make_level_combo(levels, on_change=None):
    cb = QComboBox()
    StyleManager.apply_combo_style(cb)
    cb.setMinimumWidth(120)
    cb.setMinimumHeight(30)
    cb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    cb.setMinimumContentsLength(12)
    for label, value in levels:
        cb.addItem(label, value)
    if on_change is not None:
        cb.currentIndexChanged.connect(on_change)
    return cb
