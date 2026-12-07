"""Company logo / livery images: load, tint and compose the preview pixmaps.

Part of the panels package (split from the former panels.py; code unchanged)."""
import os
from PyQt6.QtGui import QColor, QPixmap, QPainter, QImage
from PyQt6.QtCore import Qt, QByteArray, QRectF
from PyQt6.QtSvg import QSvgRenderer
from constants import IMAGES_DIR_NAME, LOGO_SAVE_INDEX, BG_SAVE_INDEX, LOGO_SAVE_VALUES, BG_SAVE_VALUES, LOGO_COLOR_MATERIAL_KEYS, MATERIAL_DETAILS, bg_asset_filename, logo_asset_filename
from constants import LOGO_COLOR_MATERIAL_KEYS as _LOGO_COLOR_MATERIAL_KEYS, MATERIAL_DETAILS as _MATERIAL_DETAILS
from constants import LOGO_SAVE_VALUES as _LOGO_SAVE_VALUES, BG_SAVE_VALUES as _BG_SAVE_VALUES, LOGO_SAVE_INDEX as _LOGO_SAVE_INDEX, BG_SAVE_INDEX as _BG_SAVE_INDEX
from utils import resource_path
from panels.common import (
    _pixmap_cache,
)


def _tint_pixmap(source, rgba):
    if source is None or source.isNull():
        return source
    r, g, b, _a = rgba
    img = source.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    out = QImage(img.size(), QImage.Format.Format_ARGB32)
    out.fill(0)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.drawImage(0, 0, img)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(out.rect(), QColor(r, g, b))
    p.end()
    return QPixmap.fromImage(out)


def _customization_dir():
    return resource_path(os.path.join('game_data', 'images'))


def _resolve_customization_file(subdir, filename):
    if os.path.isdir(subdir):
        direct = os.path.join(subdir, filename)
        if os.path.isfile(direct):
            return direct
        rel_sub = os.path.basename(os.path.normpath(subdir))
        cand = resource_path(os.path.join('game_data', 'images', rel_sub, filename))
        return cand if os.path.isfile(cand) else direct
    return resource_path(os.path.join('game_data', 'images', subdir, filename))


@_pixmap_cache(1024)
def _load_customization_pixmap(subdir, filename, color_idx=None, size=64):
    if not filename:
        return QPixmap()
    path = _resolve_customization_file(subdir, filename)
    if not os.path.exists(path):
        stem, ext = os.path.splitext(filename)
        if ext == '.svg':
            alt = _resolve_customization_file(subdir, stem + '.png')
            if os.path.exists(alt):
                path = alt
            else:
                return QPixmap()
        else:
            return QPixmap()
    if path.lower().endswith('.svg'):
        with open(path, 'rb') as stub_check:
            raw = stub_check.read(4096)
        if raw.lstrip().startswith(b'__type:') or b'<svg' not in raw[:4096]:
            stem, _ext = os.path.splitext(filename)
            alt = _resolve_customization_file(subdir, stem + '.png')
            if os.path.exists(alt):
                path = alt
            else:
                return QPixmap()
        if path.lower().endswith('.svg'):
            with open(path, 'rb') as handle:
                renderer = QSvgRenderer(QByteArray(handle.read()))
            if not renderer.isValid():
                return QPixmap()
            image = QImage(size, size, QImage.Format.Format_ARGB32)
            image.fill(QColor(0, 0, 0, 0))
            painter = QPainter(image)
            renderer.render(painter, QRectF(0, 0, size, size))
            painter.end()
            pixmap = QPixmap.fromImage(image)
        else:
            pixmap = QPixmap(path)
            if pixmap.isNull():
                return QPixmap()
    else:
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return QPixmap()
    if color_idx is not None:
        pixmap = _tint_pixmap(pixmap, _logo_color_rgba(color_idx))
    return pixmap


def _get_logo_files():
    return [logo_asset_filename(k) for k in _LOGO_SAVE_VALUES()]


def _get_logo_names():
    return ['None'] + [
        (k.replace('_', ' ').title() if k.startswith('custom_') else f'Logo {i}')
        for i, k in enumerate(_LOGO_SAVE_VALUES()[1:], 1)
    ]


def _get_bg_files():
    return [bg_asset_filename(k) for k in _BG_SAVE_VALUES()]


def _get_bg_names():
    return ['None'] + [
        (k.replace('_', ' ').title() if k.startswith('custom_') else f'BG Style {i}')
        for i, k in enumerate(_BG_SAVE_VALUES()[1:], 1)
    ]


_LOGO_FILES = _get_logo_files()
_LOGO_NAMES = _get_logo_names()
_BG_FILES = _get_bg_files()
_BG_NAMES = _get_bg_names()


def _logo_color_rgba(color_idx):
    if color_idx is not None and 0 <= color_idx < len(_LOGO_COLOR_MATERIAL_KEYS()):
        rgba = _MATERIAL_DETAILS().get(_LOGO_COLOR_MATERIAL_KEYS()[color_idx], {}).get('rgba')
        if rgba:
            return rgba
    return _MATERIAL_DETAILS().get('customization_material_logo_00', {}).get('rgba', (200, 200, 200, 255))


def compose_company_logo_pixmap(logo_icon_idx, logo_color_idx, bg_style_idx, bg_color_idx, size=152):
    canvas = QPixmap(size, size)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if bg_style_idx is not None and 0 <= bg_style_idx < len(_BG_FILES):
        bg_file = _BG_FILES[bg_style_idx]
        if bg_file:
            bg_pm = _load_customization_pixmap('logo_bg', bg_file, color_idx=bg_color_idx, size=size)
            if not bg_pm.isNull():
                scaled = bg_pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                x = (size - scaled.width()) // 2
                y = (size - scaled.height()) // 2
                painter.drawPixmap(x, y, scaled)
    if logo_icon_idx is not None and 0 <= logo_icon_idx < len(_LOGO_FILES):
        logo_file = _LOGO_FILES[logo_icon_idx]
        if logo_file:
            logo_pm = _load_customization_pixmap('logos', logo_file, color_idx=logo_color_idx, size=size)
            if not logo_pm.isNull():
                scaled = logo_pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                x = (size - scaled.width()) // 2
                y = (size - scaled.height()) // 2
                painter.drawPixmap(x, y, scaled)
    painter.end()
    return canvas


def compose_livery_pixmap(material_key, size=80):
    if not material_key or not isinstance(material_key, str):
        return QPixmap()
    details = _MATERIAL_DETAILS().get(material_key, {})
    rgba = details.get('rgba')
    icon = details.get('icon')
    canvas = QPixmap(size, size)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if details.get('isLivery') and icon:
        path = resource_path(os.path.join('game_data', 'images', 'liveries', icon + '.png'))
        if os.path.exists(path):
            img = QPixmap(path).scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap(0, 0, img)
    elif rgba:
        painter.fillRect(0, 0, size, size, QColor(*rgba))
    painter.end()
    return canvas


def customization_preview_from_save(cc):
    if not cc:
        return {}
    preview = {}
    truck_material = cc.get('truckMaterialName', '')
    if truck_material:
        preview['livery_material'] = truck_material
    logo_save = cc.get('graffitiLogotype', 'empty')
    if logo_save in _LOGO_SAVE_INDEX():
        preview['logo_icon'] = _LOGO_SAVE_INDEX()[logo_save]
    logo_mat = cc.get('LogotypeMaterialName', '')
    for i, key in enumerate(_LOGO_COLOR_MATERIAL_KEYS()):
        if key == logo_mat:
            preview['logo_color'] = i
            break
    bg_mat = cc.get('BackgoundMaterialName', '')
    for i, key in enumerate(_LOGO_COLOR_MATERIAL_KEYS()):
        if key == bg_mat:
            preview['bg_color'] = i
            break
    bg_save = cc.get('graffitiBackgound', 'empty')
    if bg_save in _BG_SAVE_INDEX():
        preview['bg_style'] = _BG_SAVE_INDEX()[bg_save]
    else:
        preview['bg_style'] = 0
    return preview
