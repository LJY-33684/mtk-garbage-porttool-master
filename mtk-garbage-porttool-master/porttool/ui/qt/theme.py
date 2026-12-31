# -*- coding: utf-8 -*-
"""界面主题与可复用图标资源。

- 全部颜色、字体、QSS 集中管理，支持浅色 / 深色两套完整调色板；
- ``display_mode`` 支持 system（跟随系统）/ light / dark，并在运行时即时切换；
- 自定义控件通过 ``refresh_theme()`` 刷新自绘图标与内联样式；
- 侧栏液态玻璃所需的半透明色值与光斑配置也集中在这里。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from string import Template

from PyQt6.QtCore import QByteArray, QObject, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QWidget

THEME_MODES = ('system', 'dark', 'light')
DEFAULT_THEME_MODE = 'system'

# ---------------------------------------------------------------------------
# 完整调色板：浅色与深色都保持整窗统一（侧栏、卡片、输入框、日志、对话框）
# ---------------------------------------------------------------------------
PALETTES = {
    'light': {
        # 窗口与内容
        'BG': '#F2F5FB',
        'BG_TOP': '#F7F9FE',
        'BG_BOTTOM': '#EBF1FA',
        'CARD': '#FFFFFF',
        'CARD_ALT': '#F7F9FD',
        'INNER_BG': '#F5F8FD',
        'BORDER': '#E0E8F3',
        'BORDER_STRONG': '#CBD9EB',
        'DIVIDER': '#E6EDF6',
        'TEXT': '#1B2A41',
        'TEXT_SECONDARY': '#40526B',
        'TEXT_BODY': '#34445C',
        'MUTED': '#6B7D96',
        'ACCENT': '#3F7DF0',
        'ACCENT_HOVER': '#2F6FE4',
        'ACCENT_PRESSED': '#245FCB',
        'ACCENT_SOFT': '#E6EFFF',
        'ACCENT_TEXT': '#2864D7',
        'LINK': '#2F6BDB',
        'SUCCESS': '#1C9A6C',
        'SUCCESS_SOFT': '#E8F7F0',
        'WARNING': '#C7771B',
        'WARNING_SOFT': '#FFF4E3',
        'DANGER': '#D94B4B',
        'DANGER_SOFT': '#FDECEC',
        'INFO_SOFT': '#E8F1FF',
        'NEUTRAL_SOFT': '#EDF2F8',
        'REPO_GITHUB_LOGO': '#24292F',
        # 输入与按钮
        'INPUT_BG': '#F7FAFE',
        'INPUT_FOCUS_BG': '#FFFFFF',
        'INPUT_HOVER_BORDER': '#B4C6DD',
        'DISABLED_BG': '#EEF2F8',
        'DISABLED_TEXT': '#98A7BA',
        'DISABLED_BORDER': '#E0E7F0',
        'BTN_BG': '#FFFFFF',
        'BTN_HOVER_BG': '#F4F8FD',
        'BTN_PRESSED_BG': '#E9F0FA',
        'BTN_BORDER': '#CBD9EB',
        'BTN_HOVER_BORDER': '#B4C6DD',
        'GHOST_HOVER_BG': '#EAF1FA',
        'PRIMARY_DISABLED_BG': '#B4CAF2',
        'DANGER_BG': '#FFF7F7',
        'DANGER_BORDER': '#F0CACA',
        'SEG_BG': '#E9EFF8',
        'SEG_BORDER': '#DCE6F3',
        'SEG_ACTIVE_BG': '#FFFFFF',
        'SEG_ACTIVE_BORDER': '#CADAF0',
        'SEG_ACTIVE_TEXT': '#2C62CF',
        'SEG_TEXT': '#53657D',
        'SEG_HOVER_BG': 'rgba(255, 255, 255, 0.60)',
        # 滚动条 / 进度条 / 提示
        'SCROLL_HANDLE': '#C4D1E2',
        'SCROLL_HANDLE_HOVER': '#A9BAD0',
        'PROGRESS_BG': '#E6EDF6',
        'TOOLTIP_BG': '#FFFFFF',
        'TOOLTIP_TEXT': '#172235',
        'TOOLTIP_BORDER': '#CBD9EB',
        'TOOLTIP_MUTED': '#6B7D96',
        # 液态玻璃右键菜单
        'MENU_GLASS_TOP_RGBA': (250, 253, 255, 246),
        'MENU_GLASS_BOTTOM_RGBA': (232, 242, 253, 240),
        'MENU_BORDER_RGBA': (160, 190, 228, 218),
        'MENU_SHEEN_RGBA': (255, 255, 255, 130),
        'MENU_ITEM_HOVER_BG': '#E7F0FF',
        'MENU_ITEM_HOVER_BORDER': '#BCD3F5',
        # 侧栏（浅色液态玻璃）
        'SIDEBAR_TOP': '#EAF2FF',
        'SIDEBAR_BOTTOM': '#DCE9FB',
        'SIDEBAR_GLASS_TOP': (240, 246, 255, 232),
        'SIDEBAR_GLASS_BOTTOM': (218, 232, 251, 212),
        'SIDEBAR_BLOBS': [
            (110, 165, 255, 78, 0.16, 0.12, 0.58, 0.00),
            (86, 206, 220, 58, 0.88, 0.40, 0.52, 0.33),
            (172, 150, 255, 52, 0.26, 0.84, 0.58, 0.66),
        ],
        'SIDEBAR_BORDER_RGBA': (255, 255, 255, 175),
        'SIDEBAR_SHADOW_RGBA': (38, 70, 122, 26),
        'SIDEBAR_SHEEN_ALPHA': 92,
        'ACTIVE_PILL_TOP_RGBA': (255, 255, 255, 248),
        'ACTIVE_PILL_BOTTOM_RGBA': (240, 247, 255, 232),
        'ACTIVE_PILL_BORDER_RGBA': (122, 156, 214, 205),
        'ACTIVE_PILL_SHADOW_RGBA': (28, 68, 136, 74),
        'BRAND_TITLE': '#1A2B45',
        'BRAND_SUBTITLE': '#667C99',
        'BRAND_LOGO_BG': 'rgba(63, 125, 240, 0.12)',
        'BRAND_LOGO_BORDER': 'rgba(63, 125, 240, 0.20)',
        'BRAND_LOGO_ICON': '#2F6FE4',
        'SIDEBAR_SECTION': '#617A9B',
        'SIDEBAR_VERSION': '#4B5F7B',
        'SIDEBAR_VERSION_SMALL': '#7C90AB',
        'SIDEBAR_CARD_BG': 'rgba(255, 255, 255, 0.46)',
        'SIDEBAR_CARD_BORDER': 'rgba(255, 255, 255, 0.72)',
        'SIDEBAR_LINK': '#50647E',
        'SIDEBAR_LINK_HOVER': '#1E4E9C',
        'NAV_TEXT': '#40546F',
        'NAV_ACTIVE_TEXT': '#173E7A',
        'NAV_ICON': '#607896',
        'NAV_ACTIVE_ICON': '#2F6FE4',
        'NAV_HOVER_RGBA': (255, 255, 255, 110),
        'NAV_ACTIVE_GLOW_RGBA': (63, 125, 240, 34),
        'NAV_BADGE_BORDER': '#EAF2FF',
        'NAV_BADGE': '#1FAFA5',
        'NAV_FOCUS_RGBA': (63, 125, 240, 140),
        # 日志面板（浅色也保持浅底，整窗不再黑白混搭）
        'LOG_BG': '#F7FAFE',
        'LOG_BORDER': '#D9E5F3',
        'LOG_TEXT': '#23344D',
        'LOG_TITLE': '#1C2B41',
        'LOG_SUBTITLE': '#6A7C94',
        'LOG_PROP': '#1D63C4',
        'LOG_WARN': '#A8650C',
        'LOG_ERROR': '#C43D3D',
        'LOG_BUTTON_BORDER': '#C9D8EA',
        'LOG_BUTTON_TEXT': '#506784',
        'LOG_BUTTON_HOVER_BG': '#EAF2FB',
        'LOG_BUTTON_HOVER_TEXT': '#243B58',
        'LOG_FILTER_ACTIVE_BG': '#DCEBFF',
        'LOG_FILTER_ACTIVE_BORDER': '#6BA0F0',
        'LOG_FILTER_ACTIVE_TEXT': '#1D55B8',
        'LOG_SELECTION_BG': '#C7DDFB',
        'LOG_SELECTION_TEXT': '#14253D',
        'LOG_TITLE_ICON': '#3F7DF0',
        'LOG_CLEAR_ICON': '#607894',
        'LOG_CODE_BG': '#E8EEF7',
        # 卡片 / 勾选
        'CARD_ICON': '#5E7695',
        'CHECK_HOVER_BG': '#EEF4FC',
        'CHECK_BOX_BG': '#FFFFFF',
        'CHECK_BOX_BORDER': '#B5C5DB',
        'CHECK_BOX_HOVER_BORDER': '#7F9BC2',
        'CHECK_BOX_DISABLED_BG': '#F0F4F9',
        'CHECK_BOX_DISABLED_BORDER': '#D6DFEB',
        'CHECK_DISABLED_ACCENT': '#9DB6E2',
        'CHECK_FOCUS_RING': '#A9CCF8',
        'CHECK_MARK': '#FFFFFF',
        # Markdown / 更新说明（随主题切换，避免深色模式出现白底黑字）
        'MD_HEADING': '#1F2937',
        'MD_CODE_BG': '#EEF2F7',
        'MD_CODE_TEXT': '#B45309',
        'MD_PRE_BG': '#F1F5F9',
        'MD_PRE_TEXT': '#334155',
        'MD_HR': '#E2E8F0',
        'MD_QUOTE_BORDER': '#B9C7DC',
        'MD_QUOTE_TEXT': '#64748B',
        'MD_LINK': '#3B78E7',
        # 切换开关 / 分段控件的液态玻璃
        'GLASS_TRACK_TOP_RGBA': (206, 221, 242, 238),
        'GLASS_TRACK_BOTTOM_RGBA': (180, 202, 233, 234),
        'GLASS_TRACK_BORDER_RGBA': (112, 141, 187, 230),
        'GLASS_TRACK_SHADOW_RGBA': (40, 72, 122, 42),
        'GLASS_OFF_TOP_RGBA': (204, 220, 240, 238),
        'GLASS_OFF_BOTTOM_RGBA': (178, 201, 232, 236),
        'GLASS_OFF_BORDER_RGBA': (110, 138, 180, 232),
        'GLASS_KNOB_TOP_RGBA': (255, 255, 255, 255),
        'GLASS_KNOB_BOTTOM_RGBA': (235, 244, 255, 250),
        'GLASS_KNOB_BORDER_RGBA': (255, 255, 255, 255),
        'GLASS_KNOB_SHADOW_RGBA': (20, 45, 92, 88),
        'GLASS_THUMB_TOP_RGBA': (255, 255, 255, 255),
        'GLASS_THUMB_BOTTOM_RGBA': (236, 245, 255, 252),
        'GLASS_THUMB_BORDER_RGBA': (108, 140, 194, 225),
        'GLASS_THUMB_SHADOW_RGBA': (24, 56, 112, 92),
        'GLASS_THUMB_HINT_RGBA': (63, 125, 240, 48),
        'GLASS_SHEEN_RGBA': (255, 255, 255, 115),
        # 液态玻璃鼠标跟随柔光（镜面亮核 / 柔和光斑 / 远端蓝调消散，无硬边色环）
        'GLASS_HALO_CORE_RGBA': (255, 255, 255, 205),
        'GLASS_HALO_BLOOM_RGBA': (98, 160, 255, 172),
        'GLASS_HALO_TAIL_RGBA': (62, 130, 238, 82),
        'GLASS_HALO_RIM_RGBA': (255, 255, 255, 235),
    },
    'dark': {
        'BG': '#0C131F',
        'BG_TOP': '#0F1827',
        'BG_BOTTOM': '#080F1A',
        'CARD': '#121D2E',
        'CARD_ALT': '#0F1827',
        'INNER_BG': '#0E1726',
        'BORDER': '#223249',
        'BORDER_STRONG': '#31455F',
        'DIVIDER': '#1E2D43',
        'TEXT': '#E7EEF9',
        'TEXT_SECONDARY': '#B4C3D8',
        'TEXT_BODY': '#C7D4E6',
        'MUTED': '#8397B4',
        'ACCENT': '#5B9CFF',
        'ACCENT_HOVER': '#6EA9FF',
        'ACCENT_PRESSED': '#4585EA',
        'ACCENT_SOFT': '#1A2D4A',
        'ACCENT_TEXT': '#78B0FF',
        'LINK': '#6FA8FF',
        'SUCCESS': '#4BC79A',
        'SUCCESS_SOFT': '#122F28',
        'WARNING': '#E5A24B',
        'WARNING_SOFT': '#33261A',
        'DANGER': '#F07171',
        'DANGER_SOFT': '#3A1F24',
        'INFO_SOFT': '#19304F',
        'NEUTRAL_SOFT': '#1B293D',
        'REPO_GITHUB_LOGO': '#E9F0FB',
        'INPUT_BG': '#0F1A2B',
        'INPUT_FOCUS_BG': '#13213A',
        'INPUT_HOVER_BORDER': '#3D5472',
        'DISABLED_BG': '#121C2B',
        'DISABLED_TEXT': '#5F718A',
        'DISABLED_BORDER': '#1B2A40',
        'BTN_BG': '#142033',
        'BTN_HOVER_BG': '#1B2A42',
        'BTN_PRESSED_BG': '#223553',
        'BTN_BORDER': '#304763',
        'BTN_HOVER_BORDER': '#446184',
        'GHOST_HOVER_BG': '#1A2A42',
        'PRIMARY_DISABLED_BG': '#2B456B',
        'DANGER_BG': '#26171C',
        'DANGER_BORDER': '#5B3038',
        'SEG_BG': '#0E1827',
        'SEG_BORDER': '#24354E',
        'SEG_ACTIVE_BG': '#1D304B',
        'SEG_ACTIVE_BORDER': '#39567C',
        'SEG_ACTIVE_TEXT': '#D6E8FF',
        'SEG_TEXT': '#9AB0CC',
        'SEG_HOVER_BG': 'rgba(255, 255, 255, 0.06)',
        'SCROLL_HANDLE': '#2C405B',
        'SCROLL_HANDLE_HOVER': '#3D5577',
        'PROGRESS_BG': '#1B2B42',
        'TOOLTIP_BG': '#1E293B',
        'TOOLTIP_TEXT': '#F1F5F9',
        'TOOLTIP_BORDER': '#3A506D',
        'TOOLTIP_MUTED': '#A9BCD6',
        'MENU_GLASS_TOP_RGBA': (24, 40, 64, 246),
        'MENU_GLASS_BOTTOM_RGBA': (13, 24, 42, 242),
        'MENU_BORDER_RGBA': (120, 160, 214, 92),
        'MENU_SHEEN_RGBA': (255, 255, 255, 42),
        'MENU_ITEM_HOVER_BG': '#1C314E',
        'MENU_ITEM_HOVER_BORDER': '#36577F',
        'SIDEBAR_TOP': '#17263C',
        'SIDEBAR_BOTTOM': '#0D1727',
        'SIDEBAR_GLASS_TOP': (22, 36, 58, 238),
        'SIDEBAR_GLASS_BOTTOM': (12, 21, 36, 232),
        'SIDEBAR_BLOBS': [
            (64, 139, 255, 96, 0.16, 0.12, 0.58, 0.00),
            (52, 196, 212, 72, 0.88, 0.40, 0.52, 0.33),
            (128, 102, 244, 64, 0.26, 0.84, 0.58, 0.66),
        ],
        'SIDEBAR_BORDER_RGBA': (255, 255, 255, 36),
        'SIDEBAR_SHADOW_RGBA': (0, 0, 0, 76),
        'SIDEBAR_SHEEN_ALPHA': 30,
        'ACTIVE_PILL_TOP_RGBA': (255, 255, 255, 38),
        'ACTIVE_PILL_BOTTOM_RGBA': (255, 255, 255, 16),
        'ACTIVE_PILL_BORDER_RGBA': (255, 255, 255, 52),
        'ACTIVE_PILL_SHADOW_RGBA': (0, 8, 20, 72),
        'BRAND_TITLE': '#F4F8FF',
        'BRAND_SUBTITLE': '#8BA0BF',
        'BRAND_LOGO_BG': 'rgba(104, 166, 255, 0.16)',
        'BRAND_LOGO_BORDER': 'rgba(147, 196, 255, 0.22)',
        'BRAND_LOGO_ICON': '#8FC2FF',
        'SIDEBAR_SECTION': '#93AAC8',
        'SIDEBAR_VERSION': '#B6C5DA',
        'SIDEBAR_VERSION_SMALL': '#7186A4',
        'SIDEBAR_CARD_BG': 'rgba(255, 255, 255, 0.055)',
        'SIDEBAR_CARD_BORDER': 'rgba(255, 255, 255, 0.09)',
        'SIDEBAR_LINK': '#93A8C5',
        'SIDEBAR_LINK_HOVER': '#E8F0FC',
        'NAV_TEXT': '#A9BAD2',
        'NAV_ACTIVE_TEXT': '#F4F8FF',
        'NAV_ICON': '#8096B4',
        'NAV_ACTIVE_ICON': '#9CC6FF',
        'NAV_HOVER_RGBA': (255, 255, 255, 24),
        'NAV_ACTIVE_GLOW_RGBA': (91, 156, 255, 46),
        'NAV_BADGE_BORDER': '#18243A',
        'NAV_BADGE': '#5CC8C1',
        'NAV_FOCUS_RGBA': (125, 180, 255, 140),
        'LOG_BG': '#0A1320',
        'LOG_BORDER': '#1F314B',
        'LOG_TEXT': '#D7E3F3',
        'LOG_TITLE': '#E7EEF9',
        'LOG_SUBTITLE': '#7187A6',
        'LOG_PROP': '#8FC9FF',
        'LOG_WARN': '#F2CB77',
        'LOG_ERROR': '#FF8F8F',
        'LOG_BUTTON_BORDER': '#2A3E5A',
        'LOG_BUTTON_TEXT': '#9FB4D0',
        'LOG_BUTTON_HOVER_BG': '#172840',
        'LOG_BUTTON_HOVER_TEXT': '#DCE8F8',
        'LOG_FILTER_ACTIVE_BG': '#244066',
        'LOG_FILTER_ACTIVE_BORDER': '#4C77BE',
        'LOG_FILTER_ACTIVE_TEXT': '#EDF5FF',
        'LOG_SELECTION_BG': '#2F4F79',
        'LOG_SELECTION_TEXT': '#FFFFFF',
        'LOG_TITLE_ICON': '#7FB4FF',
        'LOG_CLEAR_ICON': '#9FB0C8',
        'LOG_CODE_BG': '#1A2A42',
        'CARD_ICON': '#7C94B4',
        'CHECK_HOVER_BG': '#17263C',
        'CHECK_BOX_BG': '#0F1B2C',
        'CHECK_BOX_BORDER': '#45607F',
        'CHECK_BOX_HOVER_BORDER': '#7FA3CF',
        'CHECK_BOX_DISABLED_BG': '#121D2E',
        'CHECK_BOX_DISABLED_BORDER': '#2B3D56',
        'CHECK_DISABLED_ACCENT': '#41587B',
        'CHECK_FOCUS_RING': '#33557F',
        'CHECK_MARK': '#FFFFFF',
        'MD_HEADING': '#E7EEF9',
        'MD_CODE_BG': '#1B2B42',
        'MD_CODE_TEXT': '#F2CB77',
        'MD_PRE_BG': '#0E1726',
        'MD_PRE_TEXT': '#C7D4E6',
        'MD_HR': '#223249',
        'MD_QUOTE_BORDER': '#3A5274',
        'MD_QUOTE_TEXT': '#8FA3BF',
        'MD_LINK': '#78B0FF',
        'GLASS_TRACK_TOP_RGBA': (255, 255, 255, 22),
        'GLASS_TRACK_BOTTOM_RGBA': (8, 16, 30, 78),
        'GLASS_TRACK_BORDER_RGBA': (255, 255, 255, 30),
        'GLASS_TRACK_SHADOW_RGBA': (0, 0, 0, 70),
        'GLASS_OFF_TOP_RGBA': (255, 255, 255, 20),
        'GLASS_OFF_BOTTOM_RGBA': (4, 10, 22, 70),
        'GLASS_OFF_BORDER_RGBA': (150, 180, 220, 72),
        'GLASS_KNOB_TOP_RGBA': (246, 250, 255, 246),
        'GLASS_KNOB_BOTTOM_RGBA': (196, 214, 238, 220),
        'GLASS_KNOB_BORDER_RGBA': (255, 255, 255, 215),
        'GLASS_KNOB_SHADOW_RGBA': (0, 0, 0, 110),
        'GLASS_THUMB_TOP_RGBA': (255, 255, 255, 42),
        'GLASS_THUMB_BOTTOM_RGBA': (255, 255, 255, 16),
        'GLASS_THUMB_BORDER_RGBA': (255, 255, 255, 58),
        'GLASS_THUMB_SHADOW_RGBA': (0, 6, 16, 86),
        'GLASS_THUMB_HINT_RGBA': (91, 156, 255, 42),
        'GLASS_SHEEN_RGBA': (255, 255, 255, 46),
        # 液态玻璃鼠标跟随柔光（镜面亮核 / 柔和光斑 / 远端蓝调消散，无硬边色环）
        'GLASS_HALO_CORE_RGBA': (255, 255, 255, 82),
        'GLASS_HALO_BLOOM_RGBA': (150, 200, 255, 104),
        'GLASS_HALO_TAIL_RGBA': (86, 150, 255, 38),
        'GLASS_HALO_RIM_RGBA': (226, 242, 255, 215),
    },
}

# 当前生效状态
_mode = DEFAULT_THEME_MODE
_resolved = None
_applying = False


class _ThemeBus(QObject):
    changed = pyqtSignal(str)


bus = _ThemeBus()

# 启动时先把浅色值挂到模块全局，控件在 apply_theme 之前构造也不会缺属性
globals().update(PALETTES['light'])
AACCENT = ACCENT


def _activate_palette(name):
    pal = PALETTES.get(name) or PALETTES['light']
    globals().update(pal)
    globals()['AACCENT'] = pal['ACCENT']


def md_palette():
    """返回当前主题下 Markdown 富文本使用的颜色集合。"""
    pal = PALETTES.get(_resolved or 'light') or PALETTES['light']
    return {
        'heading': pal['MD_HEADING'],
        'code_bg': pal['MD_CODE_BG'],
        'code_text': pal['MD_CODE_TEXT'],
        'pre_bg': pal['MD_PRE_BG'],
        'pre_text': pal['MD_PRE_TEXT'],
        'hr': pal['MD_HR'],
        'quote_border': pal['MD_QUOTE_BORDER'],
        'quote_text': pal['MD_QUOTE_TEXT'],
        'link': pal['MD_LINK'],
    }


# ---------------------------------------------------------------------------
# 字体
# ---------------------------------------------------------------------------
_UI_FONT_CANDIDATES = [
    'Microsoft YaHei UI', 'Microsoft YaHei', 'PingFang SC',
    'Noto Sans CJK SC', 'Source Han Sans SC', 'Segoe UI', 'Arial',
]

_MONO_FONT_CANDIDATES = [
    'Cascadia Mono', 'Consolas', 'JetBrains Mono', 'DejaVu Sans Mono',
    'Microsoft YaHei UI',
]


def pick_font_family(candidates=None):
    """返回当前系统可用的第一个字体族名。"""
    candidates = candidates or _UI_FONT_CANDIDATES
    available = set(QFontDatabase.families())
    for family in candidates:
        if family in available:
            return family
    return candidates[-1]


def ui_font(size=10, weight=QFont.Weight.Normal):
    font = QFont(pick_font_family())
    font.setPointSizeF(float(size))
    font.setWeight(weight)
    return font


def mono_font(size=9):
    font = QFont(pick_font_family(_MONO_FONT_CANDIDATES))
    font.setPointSizeF(float(size))
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


# ---------------------------------------------------------------------------
# 内联 SVG 图标（不依赖外部图片文件，统一线条风格）
# ---------------------------------------------------------------------------
_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
    'fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" '
    'stroke-linejoin="round">{body}</svg>'
)

_SVG_BODIES = {
    'chip': (
        '<rect x="7" y="7" width="10" height="10" rx="2"/>'
        '<path d="M9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4"/>'
        '<rect x="10.5" y="10.5" width="3" height="3" rx="0.6"/>'
    ),
    'shield': (
        '<path d="M12 3l7 3v5.5c0 4.2-2.8 7.7-7 9.5-4.2-1.8-7-5.3-7-9.5V6l7-3z"/>'
        '<path d="M9 12l2.2 2.2L15.2 10"/>'
    ),
    'key': (
        '<circle cx="8.5" cy="15.5" r="3.5"/>'
        '<path d="M11 13l8.5-8.5M16 8l2.2 2.2M13.8 10.2l2 2"/>'
    ),
    'settings': (
        '<path d="M4 7h8M17 7h3M4 17h3M12 17h8"/>'
        '<circle cx="14.5" cy="7" r="2.2"/><circle cx="9.5" cy="17" r="2.2"/>'
    ),
    'refresh': (
        '<path d="M20 11a8 8 0 0 0-14.3-4.3L4 8.5"/>'
        '<path d="M4 4v4.5h4.5"/>'
        '<path d="M4 13a8 8 0 0 0 14.3 4.3L20 15.5"/>'
        '<path d="M20 20v-4.5h-4.5"/>'
    ),
    'download': (
        '<path d="M12 3v12"/><path d="M7.5 10.5L12 15l4.5-4.5"/>'
        '<path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>'
    ),
    'folder': (
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>'
    ),
    'bolt': (
        '<path d="M13 2L4.5 13.5H11L10 22l8.5-11.5H12L13 2z"/>'
    ),
    'search': (
        '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>'
    ),
    'wrench': (
        '<path d="M14.5 6.5a4 4 0 0 1 5-5l-2.7 2.7 1 2.3 2.3 1L22.5 5a4 4 0 0 1-5 5l-8.2 8.2a2.2 2.2 0 0 1-3.1-3.1l8.3-8.6z"/>'
        '<path d="M4.5 19.5l3-3"/>'
    ),
    'check_circle': (
        '<circle cx="12" cy="12" r="9"/><path d="M8 12.2l2.7 2.7L16 9.5"/>'
    ),
    'restore': (
        '<path d="M4 9V4.5M4 9h4.5"/><path d="M4.7 9A8 8 0 1 1 6 17.2"/>'
    ),
    'bell': (
        '<path d="M6 9a6 6 0 1 1 12 0c0 4 1.5 5.5 2 6H4c.5-.5 2-2 2-6z"/>'
        '<path d="M10 19a2 2 0 0 0 4 0"/>'
    ),
    'info': (
        '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>'
    ),
    'link': (
        '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l2.6-2.6a4.5 4.5 0 0 0-6.4-6.4L11.5 6"/>'
        '<path d="M14 10a4.5 4.5 0 0 0-6.4 0L5 12.6a4.5 4.5 0 0 0 6.4 6.4L12.5 18"/>'
    ),
    'file': (
        '<path d="M6 3h8l4 4v14H6V3z"/><path d="M14 3v4h4"/>'
    ),
    'copy': (
        '<rect x="9" y="9" width="11" height="11" rx="2"/>'
        '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>'
    ),
    'trash': (
        '<path d="M4 7h16M9 7V4h6v3M6.5 7l1 13h9l1-13M10 11v5M14 11v5"/>'
    ),
    'chevron_right': (
        '<path d="M9 5l7 7-7 7"/>'
    ),
    'chevron_down': (
        '<path d="M5 9l7 7 7-7"/>'
    ),
    'message': (
        '<path d="M5 4h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H10l-4.5 3.5V16H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/>'
        '<path d="M8 9h8M8 12h5"/>'
    ),
    'alert': (
        '<path d="M12 3.5L22 20H2L12 3.5z"/><path d="M12 9v5M12 17v.4"/>'
    ),
    'external': (
        '<path d="M14 4h6v6M20 4l-8.5 8.5"/>'
        '<path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'
    ),
    'clock': (
        '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>'
    ),
    'spark': (
        '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z"/>'
        '<path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z"/>'
    ),
    'monitor': (
        '<rect x="3" y="4" width="18" height="12" rx="2"/>'
        '<path d="M8 20h8M12 16v4"/>'
    ),
    'sun': (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2.2M12 19.8V22M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6'
        'M2 12h2.2M19.8 12H22M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6"/>'
    ),
    'moon': (
        '<path d="M20 13.2A8 8 0 1 1 10.8 4a6.5 6.5 0 0 0 9.2 9.2z"/>'
    ),
    'users': (
        '<circle cx="9" cy="8" r="3.2"/>'
        '<path d="M3.5 19c0-3.1 2.5-5.3 5.5-5.3s5.5 2.2 5.5 5.3"/>'
        '<path d="M16.2 5.4a3 3 0 0 1 0 5.7"/>'
        '<path d="M17.5 14.2c2.1.5 3.5 2.2 3.5 4.8"/>'
    ),
}


def color_svg(name, color='#FFFFFF'):
    body = _SVG_BODIES.get(name)
    if body is None:
        return None
    return _SVG_TEMPLATE.format(color=color, body=body)


def svg_pixmap(name, color='#FFFFFF', size=18, dpr=2.0):
    """把内联 SVG 渲染为高分屏 QPixmap。"""
    svg = color_svg(name, color)
    if not svg:
        return QPixmap()
    side = int(round(size * dpr))
    pm = QPixmap(side, side)
    pm.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def repo_logo_pixmap(name, size=19, dpr=2.0):
    """仓库品牌图标：GitHub 随明暗主题着色，Gitee 保留红白品牌色。"""
    files = {'github': 'icon_github.png', 'gitee': 'icon_gitee.png'}
    filename = files.get(name)
    if not filename:
        return QPixmap()
    path = Path(__file__).resolve().parents[2] / 'assets' / filename
    src = QPixmap(str(path))
    if src.isNull():
        return QPixmap()
    side = int(round(size * dpr))
    scaled = src.scaled(
        side, side,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    if name == 'github':
        tinted = QPixmap(scaled.size())
        tinted.fill(Qt.GlobalColor.transparent)
        painter = QPainter(tinted)
        painter.drawPixmap(0, 0, scaled)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(tinted.rect(), QColor(REPO_GITHUB_LOGO))
        painter.end()
        scaled = tinted
    canvas = QPixmap(side, side)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.drawPixmap(
        (side - scaled.width()) // 2, (side - scaled.height()) // 2, scaled)
    painter.end()
    canvas.setDevicePixelRatio(dpr)
    return canvas


def svg_icon(name, color='#475569', size=18, checked_color=None):
    icon = QIcon()
    icon.addPixmap(svg_pixmap(name, color, size), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(svg_pixmap(name, checked_color or color, size), QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(svg_pixmap(name, MUTED, size), QIcon.Mode.Disabled, QIcon.State.Off)
    return icon


# ---------------------------------------------------------------------------
# QSS：所有控件都从当前调色板取值，浅色/深色内部一致
# ---------------------------------------------------------------------------
_QSS_TEMPLATE = """
* {
    outline: 0;
}
QMainWindow#MainWindow {
    background: qlineargradient(x1:0, y1:0, x2:0.35, y2:1,
                                stop:0 $BG_TOP, stop:0.55 $BG, stop:1 $BG_BOTTOM);
}
QWidget#CentralRoot, QWidget#PageRoot {
    background: transparent;
}
QWidget {
    color: $TEXT;
    font-family: "$UI_FONT";
}
QFrame#LiquidSidebar {
    background: transparent;
    border: none;
}
QLabel#BrandTitle {
    color: $BRAND_TITLE;
    font-size: 14pt;
    font-weight: 700;
    background: transparent;
}
QLabel#BrandSubtitle {
    color: $BRAND_SUBTITLE;
    font-size: 8.5pt;
    letter-spacing: 1px;
    background: transparent;
}
QLabel#SidebarSection {
    color: $SIDEBAR_SECTION;
    font-size: 8pt;
    font-weight: 600;
    letter-spacing: 1px;
    background: transparent;
}
QLabel#SidebarVersion {
    color: $SIDEBAR_VERSION;
    font-size: 8.5pt;
    background: transparent;
}
QLabel#SidebarVersionSmall {
    color: $SIDEBAR_VERSION_SMALL;
    font-size: 8pt;
    background: transparent;
}
QFrame#SidebarCard {
    background: $SIDEBAR_CARD_BG;
    border: 1px solid $SIDEBAR_CARD_BORDER;
    border-radius: 12px;
}
QPushButton#SidebarLink {
    background: transparent;
    border: none;
    color: $SIDEBAR_LINK;
    padding: 4px 2px;
    font-size: 8.5pt;
    text-align: left;
}
QPushButton#SidebarLink:hover {
    color: $SIDEBAR_LINK_HOVER;
}
QFrame#Card, QFrame#CollapsibleCard {
    background: $CARD;
    border: 1px solid $BORDER;
    border-radius: 14px;
}
QFrame#CollapsibleCard:hover {
    background: $BTN_HOVER_BG;
    border-color: $BTN_HOVER_BORDER;
}
QFrame#CollapsibleHeader {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
}
QFrame#CollapsibleHeader[keyboardFocus="true"] {
    border: 1px solid $ACCENT;
}
QFrame#ContributorsEntry, QFrame#ContributorRow {
    background: $CARD;
    border: 1px solid $BORDER;
    border-radius: 14px;
}
QFrame#ContributorsEntry:hover, QFrame#ContributorRow:hover {
    background: $BTN_HOVER_BG;
    border-color: $BTN_HOVER_BORDER;
}
QFrame#ContributorsEntry[keyboardFocus="true"], QFrame#ContributorRow[keyboardFocus="true"] {
    border: 1px solid $ACCENT;
}
QFrame#InnerPanel {
    background: $INNER_BG;
    border: 1px solid $DIVIDER;
    border-radius: 10px;
}
QLabel#PageTitle {
    color: $TEXT;
    font-size: 20pt;
    font-weight: 700;
}
QLabel#PageSubtitle {
    color: $MUTED;
    font-size: 9.5pt;
}
QLabel#CardTitle {
    color: $TEXT;
    font-size: 11pt;
    font-weight: 600;
}
QLabel#CardHint {
    color: $MUTED;
    font-size: 9pt;
}
QLabel#FieldLabel {
    color: $TEXT_SECONDARY;
    font-size: 9.5pt;
    font-weight: 600;
}
QLabel#Muted {
    color: $MUTED;
    font-size: 9pt;
}
QLabel#WarningText {
    color: $WARNING;
    font-size: 8.5pt;
}
QLabel#ErrorText {
    color: $DANGER;
    font-size: 9pt;
}
QLabel#SuccessText {
    color: $SUCCESS;
    font-size: 9pt;
}
QLabel#InfoText {
    color: $MUTED;
    font-size: 9pt;
}
QLabel#BigVersion {
    color: $TEXT;
    font-size: 24pt;
    font-weight: 700;
}
QLabel#Badge {
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}
QLabel#Badge[tone="info"] {
    background: $INFO_SOFT;
    color: $ACCENT_TEXT;
}
QLabel#Badge[tone="success"] {
    background: $SUCCESS_SOFT;
    color: $SUCCESS;
}
QLabel#Badge[tone="warning"] {
    background: $WARNING_SOFT;
    color: $WARNING;
}
QLabel#Badge[tone="danger"] {
    background: $DANGER_SOFT;
    color: $DANGER;
}
QLabel#Badge[tone="neutral"] {
    background: $NEUTRAL_SOFT;
    color: $TEXT_SECONDARY;
}
QLineEdit, QComboBox {
    background: $INPUT_BG;
    color: $TEXT;
    border: 1px solid $BORDER_STRONG;
    border-radius: 8px;
    padding: 7px 10px;
    min-height: 21px;
    selection-background-color: $ACCENT;
    selection-color: #FFFFFF;
}
QLineEdit:hover, QComboBox:hover {
    border-color: $INPUT_HOVER_BORDER;
}
QLineEdit:focus, QComboBox:focus {
    background: $INPUT_FOCUS_BG;
    border: 1px solid $ACCENT;
}
QLineEdit:disabled, QComboBox:disabled {
    background: $DISABLED_BG;
    color: $DISABLED_TEXT;
}
QComboBox::drop-down {
    border: none;
    width: 26px;
}
QComboBox QAbstractItemView {
    background: $CARD;
    color: $TEXT;
    border: 1px solid $BORDER;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: $ACCENT_SOFT;
    selection-color: $TEXT;
    outline: 0;
}
QPushButton {
    background: $BTN_BG;
    border: 1px solid $BTN_BORDER;
    border-radius: 9px;
    padding: 8px 14px;
    color: $TEXT_SECONDARY;
    font-weight: 600;
}
QPushButton:hover {
    background: $BTN_HOVER_BG;
    border-color: $BTN_HOVER_BORDER;
}
QPushButton:pressed {
    background: $BTN_PRESSED_BG;
}
QPushButton:disabled {
    background: $DISABLED_BG;
    border-color: $DISABLED_BORDER;
    color: $DISABLED_TEXT;
}
QPushButton[variant="primary"] {
    background: $ACCENT;
    border: 1px solid $ACCENT;
    color: #FFFFFF;
}
QPushButton[variant="primary"]:hover {
    background: $ACCENT_HOVER;
    border-color: $ACCENT_HOVER;
}
QPushButton[variant="primary"]:pressed {
    background: $ACCENT_PRESSED;
    border-color: $ACCENT_PRESSED;
}
QPushButton[variant="primary"]:disabled {
    background: $PRIMARY_DISABLED_BG;
    border-color: $PRIMARY_DISABLED_BG;
    color: #F4F8FF;
}
QPushButton[variant="danger"] {
    background: $DANGER_BG;
    border: 1px solid $DANGER_BORDER;
    color: $DANGER;
}
QPushButton[variant="danger"]:hover {
    background: $DANGER_SOFT;
}
QPushButton[variant="ghost"] {
    background: transparent;
    border: 1px solid transparent;
    color: $TEXT_SECONDARY;
}
QPushButton[variant="ghost"]:hover {
    background: $GHOST_HOVER_BG;
}
QPushButton[variant="ghost-danger"] {
    background: transparent;
    border: 1px solid $DANGER_BORDER;
    color: $DANGER;
}
QPushButton[variant="ghost-danger"]:hover {
    background: $DANGER_SOFT;
    border-color: $DANGER;
}
QPushButton[variant="secondary"] {
    background: $BTN_BG;
    border: 1px solid $BTN_BORDER;
    color: $TEXT_SECONDARY;
}
QPushButton[variant="secondary"]:hover {
    background: $BTN_HOVER_BG;
    border-color: $BTN_HOVER_BORDER;
}
QPushButton[variant="link"] {
    background: transparent;
    border: none;
    color: $LINK;
    padding: 3px 4px;
}
QPushButton[variant="link"]:hover {
    color: $ACCENT_HOVER;
    text-decoration: underline;
}
QPushButton#Segment {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 7px 16px;
    color: $SEG_TEXT;
    font-weight: 600;
}
QPushButton#Segment:hover {
    background: transparent;
}
QPushButton#Segment:checked {
    background: transparent;
    border: 1px solid transparent;
    color: $SEG_ACTIVE_TEXT;
}
QPushButton#Segment:disabled {
    color: $DISABLED_TEXT;
}
QFrame#Segmented {
    background: transparent;
    border: none;
}
QPushButton#LogFilter {
    background: transparent;
    border: 1px solid $LOG_BUTTON_BORDER;
    border-radius: 8px;
    padding: 4px 10px;
    color: $LOG_BUTTON_TEXT;
    font-weight: 500;
    font-size: 8.5pt;
}
QPushButton#LogFilter:hover {
    background: $LOG_BUTTON_HOVER_BG;
    color: $LOG_BUTTON_HOVER_TEXT;
}
QPushButton#LogFilter:checked {
    background: $LOG_FILTER_ACTIVE_BG;
    border-color: $LOG_FILTER_ACTIVE_BORDER;
    color: $LOG_FILTER_ACTIVE_TEXT;
}
QPushButton#LogClear, QPushButton#LogCopy {
    background: transparent;
    border: 1px solid $LOG_BUTTON_BORDER;
    border-radius: 8px;
    padding: 4px 10px;
    color: $LOG_BUTTON_TEXT;
    font-weight: 500;
    font-size: 8.5pt;
}
QPushButton#LogClear:hover, QPushButton#LogCopy:hover {
    background: $LOG_BUTTON_HOVER_BG;
    color: $LOG_BUTTON_HOVER_TEXT;
}
QFrame#LogPanel {
    background: $LOG_BG;
    border: 1px solid $LOG_BORDER;
    border-radius: 14px;
}
QLabel#LogTitle {
    color: $LOG_TITLE;
    font-size: 10.5pt;
    font-weight: 600;
    background: transparent;
}
QLabel#LogSubtitle {
    color: $LOG_SUBTITLE;
    font-size: 8.5pt;
    background: transparent;
}
QTextEdit#LogView {
    background: transparent;
    border: none;
    color: $LOG_TEXT;
    selection-background-color: $LOG_SELECTION_BG;
    selection-color: $LOG_SELECTION_TEXT;
    padding: 6px 4px;
}
QTextBrowser#MarkdownView {
    background: transparent;
    border: none;
    color: $TEXT_BODY;
    padding: 2px;
}
QScrollArea {
    border: none;
    background: transparent;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 2px 0 2px 0;
}
QScrollBar::handle:vertical {
    background: $SCROLL_HANDLE;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: $SCROLL_HANDLE_HOVER;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 9px;
    margin: 0 2px;
}
QScrollBar::handle:horizontal {
    background: $SCROLL_HANDLE;
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: $SCROLL_HANDLE_HOVER;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}
QProgressBar {
    background: $PROGRESS_BG;
    border: none;
    border-radius: 5px;
    height: 8px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 $ACCENT, stop:1 #5FC7D0);
    border-radius: 5px;
}
QDialog {
    background: $BG;
}
QDialog QLabel {
    color: $TEXT;
}
QFrame#DialogCard {
    background: $CARD;
    border: 1px solid $BORDER;
    border-radius: 14px;
}
QToolTip {
    background: $TOOLTIP_BG;
    color: $TOOLTIP_TEXT;
    border: none;
    padding: 6px 9px;
}
QMenu {
    background: transparent;
    border: none;
    padding: 6px;
    color: $TEXT;
    font-size: 9.5pt;
}
QMenu::item {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 7px 24px 7px 10px;
    margin: 2px 0px;
    color: $TEXT;
}
QMenu::item:selected {
    background: $MENU_ITEM_HOVER_BG;
    border: 1px solid $MENU_ITEM_HOVER_BORDER;
    color: $TEXT;
}
QMenu::item:disabled {
    color: $DISABLED_TEXT;
}
QMenu::separator {
    height: 1px;
    background: $DIVIDER;
    margin: 5px 8px;
}
QMessageBox {
    background: $BG;
}
QMessageBox QLabel {
    color: $TEXT;
}
"""


def build_stylesheet():
    pal = dict(PALETTES[_resolved or 'light'])
    pal['UI_FONT'] = pick_font_family()
    return Template(_QSS_TEMPLATE).substitute(pal)


# ---------------------------------------------------------------------------
# 模式解析、系统监听与运行时切换
# ---------------------------------------------------------------------------
def _system_scheme():
    """读取系统当前深浅色偏好；Qt 无法判断时回退平台配置/浅色。"""
    app = QApplication.instance()
    if app is not None:
        try:
            scheme = app.styleHints().colorScheme()
        except Exception:  # noqa: BLE001
            scheme = None
        if scheme == Qt.ColorScheme.Dark:
            return 'dark'
        if scheme == Qt.ColorScheme.Light:
            return 'light'
    if sys.platform == 'win32':
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
            ) as key:
                value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            return 'light' if int(value) else 'dark'
        except Exception:  # noqa: BLE001
            pass
    gtk_theme = os.environ.get('GTK_THEME', '')
    if 'dark' in gtk_theme.lower():
        return 'dark'
    return 'light'


def resolve_mode(mode=None):
    mode = mode or _mode or DEFAULT_THEME_MODE
    if mode == 'dark':
        return 'dark'
    if mode == 'light':
        return 'light'
    return _system_scheme()


def current_mode():
    return _mode


def resolved_mode():
    return _resolved or 'light'


def install_watcher():
    """监听系统深浅色变化；重复调用安全。"""
    app = QApplication.instance()
    if app is None:
        return
    if getattr(app, '_mtk_theme_watcher_installed', False):
        return
    try:
        app.styleHints().colorSchemeChanged.connect(_on_system_scheme_changed)
        app._mtk_theme_watcher_installed = True
    except Exception:  # noqa: BLE001
        pass


def _on_system_scheme_changed(*_args):
    global _resolved
    if _applying or _mode != 'system':
        return
    actual = _system_scheme()
    if actual == _resolved:
        return
    app = QApplication.instance()
    if app is not None:
        apply_theme(app, 'system')


def apply_theme(app=None, mode=None, force=False):
    """应用主题：更新调色板、QSS、引导色与系统监听，并在解析结果变化时通知界面刷新。"""
    global _mode, _resolved, _applying
    if app is None:
        app = QApplication.instance()
    if mode is None:
        mode = _mode or DEFAULT_THEME_MODE
    if mode not in THEME_MODES:
        mode = DEFAULT_THEME_MODE
    _mode = mode

    install_watcher()

    if app is not None:
        _applying = True
        try:
            hints = app.styleHints()
            target = {
                'dark': Qt.ColorScheme.Dark,
                'light': Qt.ColorScheme.Light,
                'system': Qt.ColorScheme.Unknown,
            }.get(mode, Qt.ColorScheme.Unknown)
            if hasattr(hints, 'setColorScheme'):
                hints.setColorScheme(target)
        except Exception:  # noqa: BLE001
            pass
        finally:
            _applying = False

    resolved = resolve_mode(mode)
    changed = (resolved != _resolved) or bool(force)
    _activate_palette(resolved)
    _resolved = resolved

    if app is not None:
        app.setStyle('Fusion')
        app.setFont(QFont(pick_font_family(), 10))
        app.setStyleSheet(build_stylesheet())
        from .hover_tip import install_tooltip_manager
        install_tooltip_manager(app)
        from .context_menu import install_glass_context_menu
        install_glass_context_menu(app)

    if changed:
        bus.changed.emit(resolved)


def refresh_tree(root):
    """遍历控件树调用各自的 ``refresh_theme()``（图标、内联样式与自绘缓存）。"""
    if root is None:
        return
    targets = [root]
    try:
        targets.extend(root.findChildren(QWidget))
    except Exception:  # noqa: BLE001
        pass
    seen = set()
    for widget in targets:
        ident = id(widget)
        if ident in seen:
            continue
        seen.add(ident)
        fn = getattr(widget, 'refresh_theme', None)
        if callable(fn):
            fn()
    try:
        root.update()
    except Exception:  # noqa: BLE001
        pass


def repolish(widget):
    """动态修改 property 后刷新样式。"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def badge_tone_color(tone):
    return {
        'info': (ACCENT_TEXT, INFO_SOFT),
        'success': (SUCCESS, SUCCESS_SOFT),
        'warning': (WARNING, WARNING_SOFT),
        'danger': (DANGER, DANGER_SOFT),
        'neutral': (TEXT_SECONDARY, NEUTRAL_SOFT),
    }.get(tone, (TEXT_SECONDARY, NEUTRAL_SOFT))
