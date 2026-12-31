# -*- coding: utf-8 -*-
"""可复用的 PyQt6 控件与日志组件。"""
from __future__ import annotations

import math
import queue
import re

from PyQt6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QParallelAnimationGroup,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QTextCharFormat,
    QTextCursor,
)
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..update import markdown_to_html
from ...core.logtag import split_tag
from . import theme
from .glass_glow import GlassCursorHalo
from .liquid_sidebar import LiquidSidebar


def _theme_icon_color(variant):
    if variant == 'primary':
        return '#FFFFFF'
    if variant in ('danger', 'ghost-danger'):
        return theme.DANGER
    return theme.TEXT_SECONDARY


class ThemedButton(QPushButton):
    """带主题刷新能力的按钮：切换深浅色时自动重绘图标颜色。"""

    def __init__(self, text='', variant=None, icon_name=None, icon_color=None,
                 icon_size=16, parent=None):
        super().__init__(text, parent)
        self._variant = variant
        self._icon_name = icon_name
        self._icon_custom_color = icon_color
        self._icon_size = icon_size
        if variant:
            self.setProperty('variant', variant)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_theme()

    def refresh_theme(self):
        if self._icon_name:
            color = self._icon_custom_color
            if color is None or color == '#5B6B82':
                # 默认图标色跟随主题；显式传入的自定义颜色保留
                color = _theme_icon_color(self._variant)
            self.setIcon(theme.svg_icon(self._icon_name, color, self._icon_size))
            self.setIconSize(QSize(self._icon_size, self._icon_size))
        self.update()


def make_button(text='', variant=None, icon_name=None, icon_color=None,
                icon_size=16, min_height=None, parent=None):
    """创建统一风格的按钮，variant 取 primary / secondary / danger / ghost / ghost-danger / link / None。"""
    btn = ThemedButton(text, variant=variant, icon_name=icon_name,
                       icon_color=icon_color, icon_size=icon_size, parent=parent)
    if min_height:
        btn.setMinimumHeight(min_height)
    return btn


class Badge(QLabel):
    """圆角小徽标，tone 取 info / success / warning / danger / neutral。"""

    def __init__(self, text='', tone='info', parent=None):
        super().__init__(text, parent)
        self.setObjectName('Badge')
        self.setProperty('tone', tone)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_badge(self, text, tone):
        self.setText(text)
        self.setProperty('tone', tone)
        theme.repolish(self)


class Card(QFrame):
    """圆角卡片：可选标题/说明/图标，内容添加到 self.body 布局。"""

    def __init__(self, title=None, hint=None, icon_name=None, parent=None):
        super().__init__(parent)
        self.setObjectName('Card')
        self._icon_name = icon_name
        self._icon_label = None
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 18)
        root.setSpacing(12)
        self.header = None
        if title:
            self.header = QHBoxLayout()
            self.header.setContentsMargins(0, 0, 0, 0)
            self.header.setSpacing(8)
            if icon_name:
                ic = QLabel()
                ic.setFixedSize(20, 20)
                ic.setPixmap(theme.svg_pixmap(icon_name, theme.CARD_ICON, 18))
                self._icon_label = ic
                self.header.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
            text_col = QVBoxLayout()
            text_col.setContentsMargins(0, 0, 0, 0)
            text_col.setSpacing(2)
            self.title_label = label(title, 'CardTitle')
            text_col.addWidget(self.title_label)
            self.hint_label = None
            if hint:
                self.hint_label = label(hint, 'CardHint', wrap=True)
                text_col.addWidget(self.hint_label)
            self.header.addLayout(text_col, 1)
            root.addLayout(self.header)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        root.addLayout(self.body, 1)
        self._halo = GlassCursorHalo(self, intensity=0.95)

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._halo.watch()

    def paintEvent(self, event):  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        if rect.width() > 4 and rect.height() > 4:
            self._halo.paint(painter, _rounded_path(rect, 13.25))
        painter.end()

    def refresh_theme(self):
        if self._icon_label is not None and self._icon_name:
            self._icon_label.setPixmap(theme.svg_pixmap(self._icon_name, theme.CARD_ICON, 18))
        self.update()

    def add_header_widget(self, widget):
        if self.header is not None:
            self.header.addWidget(widget, 0, Qt.AlignmentFlag.AlignTop)
        return widget


class _CollapsibleArrow(QLabel):
    """可折叠卡片的旋转箭头：收起/展开时在 0°↔90° 之间平滑旋转。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 22)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon = None
        self._angle = 0.0
        self._expanded = False
        self._anim = QPropertyAnimation(self, b'angle', self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def _get_angle(self):
        return self._angle

    def _set_angle(self, value):
        self._angle = float(value)
        self.update()

    angle = pyqtProperty(float, fget=_get_angle, fset=_set_angle)

    def set_icon_pixmap(self, pixmap):
        self._icon = pixmap
        # 保留 QLabel 的 pixmap() 访问，兼容既有检查；实际绘制由 paintEvent 旋转完成。
        super().setPixmap(pixmap)
        self.update()

    def set_expanded(self, expanded, animated=True):
        target = 90.0 if expanded else 0.0
        self._expanded = bool(expanded)
        self._anim.stop()
        if animated and abs(self._angle - target) > 0.01:
            self._anim.setStartValue(float(self._angle))
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._set_angle(target)

    def paintEvent(self, event):  # noqa: N802
        if self._icon is None or self._icon.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.translate(self.width() / 2.0, self.height() / 2.0)
        painter.rotate(self._angle)
        side = 18.0
        painter.drawPixmap(
            QRectF(-side / 2.0, -side / 2.0, side, side),
            self._icon,
            QRectF(0.0, 0.0, float(self._icon.width()),
                   float(self._icon.height())),
        )
        painter.end()


class _CollapsibleHeader(QFrame):
    """可折叠卡片的整行标题栏：鼠标/键盘均可切换。"""

    clicked = pyqtSignal()

    _KB_FOCUS_REASONS = (
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
    )

    def __init__(self, title, icon_name=None, parent=None):
        super().__init__(parent)
        self.setObjectName('CollapsibleHeader')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(title)
        self._icon_name = icon_name

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self._icon_label = QLabel()
        self._icon_label.setFixedSize(20, 20)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.title_label = label(title, 'CardTitle')
        layout.addWidget(self.title_label, 1, Qt.AlignmentFlag.AlignVCenter)

        self._arrow_label = _CollapsibleArrow()
        layout.addWidget(self._arrow_label, 0, Qt.AlignmentFlag.AlignVCenter)

        for child in (self._icon_label, self.title_label, self._arrow_label):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_expanded_visual(self, expanded, animated=True):
        if self._icon_name:
            self._icon_label.setPixmap(
                theme.svg_pixmap(self._icon_name, theme.CARD_ICON, 18))
        self._arrow_label.set_icon_pixmap(
            theme.svg_pixmap('chevron_right', theme.MUTED, 18))
        self._arrow_label.set_expanded(expanded, animated=animated)

    def refresh_theme(self):
        self.update()

    def _set_kb_focus(self, active):
        active = bool(active)
        try:
            if bool(self.property('keyboardFocus')) == active:
                return
            self.setProperty('keyboardFocus', active)
            theme.repolish(self)
        except RuntimeError:
            pass

    def focusInEvent(self, event):  # noqa: N802
        self._set_kb_focus(event.reason() in self._KB_FOCUS_REASONS)
        super().focusInEvent(event)

    def focusOutEvent(self, event):  # noqa: N802
        self._set_kb_focus(False)
        super().focusOutEvent(event)

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if (event.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(event.position().toPoint())):
            self.clearFocus()
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() in (
                Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clearFocus()
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class CollapsibleCard(Card):
    """可点击展开/收起并带高度动画的卡片；内容添加到 ``self.content`` 布局。"""

    toggled = pyqtSignal(bool)

    def __init__(self, title, icon_name=None, expanded=False, parent=None):
        super().__init__(title=None, hint=None, parent=parent)
        # 独立皮肤：悬停底色由卡片自身绘制（在鼠标光斑之下），避免铺满整卡的标题栏子控件
        # 用不透明背景盖住父卡片 paintEvent 中的液态玻璃光斑。
        self.setObjectName('CollapsibleCard')
        self._expanded = bool(expanded)
        root = self.layout()
        # 标题栏自身铺满整张卡片（内边距移入标题栏布局），整张收起态卡片都可点击；
        # 不再让外层边距形成点不到的空白边。
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._header = _CollapsibleHeader(title, icon_name=icon_name, parent=self)
        self._header.clicked.connect(self.toggle)
        root.insertWidget(0, self._header)

        self._body_wrap = QWidget(self)
        self._body_wrap.setObjectName('CollapsibleBody')
        self.content = QVBoxLayout(self._body_wrap)
        self.content.setContentsMargins(18, 10, 18, 14)
        self.content.setSpacing(10)
        self._divider = Divider()
        self.content.addWidget(self._divider)
        self.body.addWidget(self._body_wrap)

        self._anim = QPropertyAnimation(self._body_wrap, b'maximumHeight', self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.finished.connect(self._on_anim_finished)
        self._anim.valueChanged.connect(self._on_anim_value_changed)

        self._body_wrap.setVisible(self._expanded)
        self._body_wrap.setMaximumHeight(16777215 if self._expanded else 0)
        self._body_wrap.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, not self._expanded)
        self.refresh_theme()

    @property
    def expanded(self):
        return self._expanded

    def refresh_theme(self):
        super().refresh_theme()
        self._header.set_expanded_visual(self._expanded, animated=False)
        self._header.refresh_theme()

    def _content_height(self):
        self._body_wrap.layout().activate()
        return max(1, self._body_wrap.sizeHint().height())

    def toggle(self):
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded, animated=True):
        target = bool(expanded)
        if target == self._expanded:
            self._header.set_expanded_visual(target, animated=animated)
            if not animated and self._anim.state() != QAbstractAnimation.State.Stopped:
                self._anim.stop()
                self._body_wrap.setVisible(target)
                self._body_wrap.setMaximumHeight(
                    16777215 if target else 0)
                self._body_wrap.setAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents, not target)
            return
        self._expanded = target
        self._header.set_expanded_visual(target, animated=animated)
        self._anim.stop()

        if not animated:
            self._body_wrap.setVisible(target)
            self._body_wrap.setMaximumHeight(16777215 if target else 0)
            self._body_wrap.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, not target)
            self.updateGeometry()
            self.toggled.emit(target)
            return

        if target:
            was_visible = self._body_wrap.isVisible()
            start = self._body_wrap.height() if was_visible else 0
            self._body_wrap.setVisible(True)
            self._body_wrap.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            self._body_wrap.setMaximumHeight(max(0, start))
            end = self._content_height()
        else:
            start = self._body_wrap.height() if self._body_wrap.isVisible() else 0
            self._body_wrap.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            end = 0

        if start == end:
            self._on_anim_finished()
        else:
            self._anim.setStartValue(start)
            self._anim.setEndValue(end)
            self._anim.start()
        self.toggled.emit(target)

    def _sync_scroll_content_height(self):
        """同步调整最近 QScrollArea 的内容高度，避免动画中间帧挤压上方控件。

        QScrollArea(widgetResizable=True) 默认在下一轮事件循环收到 LayoutRequest 后
        才更新内容控件高度。高度动画期间卡片先变高、外层容器还保持旧高度，父级
        QVBoxLayout 会在单帧内压缩卡片上方的控件，视觉上表现为上方文字闪动。这里
        在动画每一帧立即按 QScrollArea 的规则更新内容高度并激活布局。
        """
        content = self.parentWidget()
        if content is None:
            return
        scroll = None
        ancestor = content.parentWidget()
        while ancestor is not None:
            if isinstance(ancestor, QScrollArea):
                scroll = ancestor
                break
            ancestor = ancestor.parentWidget()
        if scroll is None or scroll.widget() is not content:
            return
        layout = content.layout()
        if layout is not None:
            layout.invalidate()
        target_height = max(
            scroll.viewport().height(), content.sizeHint().height())
        if content.height() != target_height:
            content.resize(content.width(), target_height)
        if layout is not None:
            layout.activate()

    def _on_anim_value_changed(self, _value):
        self.updateGeometry()
        self._sync_scroll_content_height()

    def _on_anim_finished(self):
        if self._expanded:
            self._body_wrap.setVisible(True)
            self._body_wrap.setMaximumHeight(16777215)
            self._body_wrap.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        else:
            self._body_wrap.setMaximumHeight(0)
            self._body_wrap.setVisible(False)
            self._body_wrap.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.updateGeometry()
        self._sync_scroll_content_height()


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------
class Divider(QFrame):
    """主题感知分割线。"""

    def __init__(self, color=None, parent=None):
        super().__init__(parent)
        self._color = color
        self.setFixedHeight(1)
        self.refresh_theme()

    def refresh_theme(self):
        color = self._color or theme.DIVIDER
        self.setStyleSheet('background:%s; border:none;' % color)


def divider(color=None):
    return Divider(color=color)


def hbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    layout = QHBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            continue
        if isinstance(item, int):
            layout.addStretch(item)
        elif isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return layout


def vbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    layout = QVBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            continue
        if isinstance(item, int):
            layout.addStretch(item)
        elif isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return layout


def label(text='', object_name=None, wrap=False, selectable=False):
    lbl = QLabel(text)
    if object_name:
        lbl.setObjectName(object_name)
    lbl.setWordWrap(wrap)
    if selectable:
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lbl


class PageHeader(QWidget):
    """页面顶部的标题区：左侧标题与说明，右侧可选徽标/操作。"""

    def __init__(self, title, subtitle='', parent=None):
        super().__init__(parent)
        self._title = QLabel(title)
        self._title.setObjectName('PageTitle')
        self._subtitle = QLabel(subtitle)
        self._subtitle.setObjectName('PageSubtitle')
        self._subtitle.setWordWrap(True)
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(3)
        text_col.addWidget(self._title)
        if subtitle:
            text_col.addWidget(self._subtitle)
        self._right = QHBoxLayout()
        self._right.setContentsMargins(0, 0, 0, 0)
        self._right.setSpacing(8)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        root.addLayout(text_col, 1)
        root.addLayout(self._right, 0)
        root.setAlignment(self._right, Qt.AlignmentFlag.AlignTop)

    def add_right(self, widget):
        self._right.addWidget(widget)
        return widget


def _to_qcolor(value):
    if isinstance(value, QColor):
        return QColor(value)
    if isinstance(value, str):
        return QColor(value)
    return QColor(int(value[0]), int(value[1]), int(value[2]), int(value[3]))


def _alpha_color(value, factor=1.0):
    color = _to_qcolor(value)
    color.setAlpha(max(0, min(255, int(round(color.alpha() * factor)))))
    return color


def _mix_color(a, b, t):
    ca, cb = _to_qcolor(a), _to_qcolor(b)
    t = max(0.0, min(1.0, float(t)))
    return QColor(
        int(round(ca.red() + (cb.red() - ca.red()) * t)),
        int(round(ca.green() + (cb.green() - ca.green()) * t)),
        int(round(ca.blue() + (cb.blue() - ca.blue()) * t)),
        int(round(ca.alpha() + (cb.alpha() - ca.alpha()) * t)),
    )


def _glass_gradient(rect, top_rgba, bottom_rgba):
    grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    grad.setColorAt(0.0, _to_qcolor(top_rgba))
    grad.setColorAt(1.0, _to_qcolor(bottom_rgba))
    return grad


def _rounded_path(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


class ThemedComboBox(QComboBox):
    """主题化下拉框：重绘弹出容器，避免 Windows 原生弹出框上下留黑边。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._apply_popup_style()

    def _apply_popup_style(self):
        view = self.view()
        if view is None:
            return
        popup = view.window()
        if popup is not None and popup is not self:
            popup.setWindowFlags(
                popup.windowFlags()
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.NoDropShadowWindowHint
            )
            popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            popup.setAutoFillBackground(False)
            popup.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            popup.setStyleSheet(
                'background-color: %s; border: 1px solid %s; border-radius: 10px;'
                % (theme.CARD, theme.BORDER_STRONG)
            )
        view.setStyleSheet(
            'QComboBoxListView { background: transparent; border: none; padding: 4px; }'
        )

    def showPopup(self):  # noqa: N802
        self._apply_popup_style()
        super().showPopup()

    def refresh_theme(self):
        self._apply_popup_style()


class SegmentedControl(QFrame):
    """分段选择器（互斥单选）：液态玻璃轨道 + 滑动玻璃选中块 + 流光/悬停动画。"""

    valueChanged = pyqtSignal(str)

    def __init__(self, options, current=None, parent=None):
        super().__init__(parent)
        self.setObjectName('Segmented')
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(2)
        self._buttons = {}
        self._current = None
        self._from_rect = QRectF()
        self._to_rect = QRectF()
        self._thumb_t = 1.0
        self._sheen = 1.0
        self._hover_rect = QRectF()
        self._hover_t = 0.0

        self._thumb_anim = QPropertyAnimation(self, b'thumbT', self)
        self._thumb_anim.setDuration(220)
        self._thumb_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim = QPropertyAnimation(self, b'hoverT', self)
        self._hover_anim.setDuration(140)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sheen_anim = QPropertyAnimation(self, b'sheen', self)
        self._sheen_anim.setDuration(380)
        self._sheen_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        for option in options:
            if isinstance(option, (tuple, list)):
                text, value = option[0], option[1]
            else:
                text, value = str(option), str(option)
            btn = QPushButton(text)
            btn.setObjectName('Segment')
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _checked=False, v=value: self._on_clicked(v))
            btn.installEventFilter(self)
            self._layout.addWidget(btn, 1)
            self._buttons[value] = btn
        initial = current if current in self._buttons else next(iter(self._buttons), None)
        if initial is not None:
            self._current = initial
            self._buttons[initial].setChecked(True)
        self._halo = GlassCursorHalo(self, intensity=0.58)
        self._halo.watch()

    # --- 动画属性 ---
    def _get_thumb_t(self):
        return self._thumb_t

    def _set_thumb_t(self, value):
        self._thumb_t = float(value)
        self.update()

    thumbT = pyqtProperty(float, fget=_get_thumb_t, fset=_set_thumb_t)

    def _get_sheen(self):
        return self._sheen

    def _set_sheen(self, value):
        self._sheen = float(value)
        self.update()

    sheen = pyqtProperty(float, fget=_get_sheen, fset=_set_sheen)

    def _get_hover_t(self):
        return self._hover_t

    def _set_hover_t(self, value):
        self._hover_t = float(value)
        self.update()

    hoverT = pyqtProperty(float, fget=_get_hover_t, fset=_set_hover_t)

    # --- 选中块几何 ---
    def _button_rect(self, value):
        btn = self._buttons.get(value)
        if btn is None:
            return QRectF()
        rect = QRectF(btn.geometry())
        if rect.width() < 2 or rect.height() < 2:
            return QRectF()
        return rect

    def _current_thumb_rect(self):
        running = self._thumb_anim.state() == QAbstractAnimation.State.Running
        if running or 0.0 < self._thumb_t < 1.0:
            t = max(0.0, min(1.0, self._thumb_t))
            f, e = self._from_rect, self._to_rect
            if f.isNull() or e.isNull():
                return QRectF()
            return QRectF(
                f.x() + (e.x() - f.x()) * t,
                f.y() + (e.y() - f.y()) * t,
                f.width() + (e.width() - f.width()) * t,
                f.height() + (e.height() - f.height()) * t,
            )
        if not self._to_rect.isNull():
            return QRectF(self._to_rect)
        return self._button_rect(self._current)

    def _sync_thumb(self):
        rect = self._button_rect(self._current)
        if rect.isNull():
            return
        self._thumb_anim.stop()
        self._from_rect = QRectF(rect)
        self._to_rect = QRectF(rect)
        self._thumb_t = 1.0
        self.update()

    def _deferred_sync(self):
        if self._thumb_anim.state() != QAbstractAnimation.State.Running:
            self._sync_thumb()

    def _animate_thumb_to(self, value):
        target = self._button_rect(value)
        current = self._current_thumb_rect()
        if target.isNull() or current.isNull() or not self.isVisible():
            self._sync_thumb()
            return
        self._from_rect = QRectF(current)
        self._to_rect = QRectF(target)
        self._thumb_t = 0.0
        self._thumb_anim.stop()
        self._thumb_anim.setStartValue(0.0)
        self._thumb_anim.setEndValue(1.0)
        self._thumb_anim.start()
        self.trigger_sheen()

    def trigger_sheen(self):
        self._sheen_anim.stop()
        self._sheen = 0.0
        self._sheen_anim.setStartValue(0.0)
        self._sheen_anim.setEndValue(1.0)
        self._sheen_anim.start()
        self.update()

    def _animate_hover(self, target):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_t)
        self._hover_anim.setEndValue(float(target))
        self._hover_anim.start()

    def eventFilter(self, obj, event):  # noqa: N802
        etype = event.type()
        if etype == QEvent.Type.Enter:
            for value, btn in self._buttons.items():
                if btn is obj:
                    self._hover_rect = QRectF(btn.geometry())
                    self._animate_hover(1.0)
                    break
        elif etype == QEvent.Type.Leave:
            self._animate_hover(0.0)
        return super().eventFilter(obj, event)

    # --- 交互 ---
    def _on_clicked(self, value):
        if value == self._current:
            # 单选分段不提供“取消全部”，重复点击保持选中
            self._buttons[value].setChecked(True)
            return
        self._current = value
        for v, btn in self._buttons.items():
            btn.setChecked(v == value)
        self._animate_thumb_to(value)
        self.valueChanged.emit(value)

    def value(self):
        return self._current

    def set_value(self, value, emit=False):
        if value not in self._buttons:
            return
        changed = value != self._current
        self._current = value
        for v, btn in self._buttons.items():
            btn.setChecked(v == value)
        if changed:
            if self.isVisible() and self._button_rect(value).isValid():
                self._animate_thumb_to(value)
            else:
                self._sync_thumb()
        if emit and changed:
            self.valueChanged.emit(value)

    def refresh_theme(self):
        self.update()

    # --- 生命周期 ---
    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        if self._thumb_anim.state() != QAbstractAnimation.State.Running:
            self._sync_thumb()
        QTimer.singleShot(0, self._deferred_sync)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if self._thumb_anim.state() != QAbstractAnimation.State.Running:
            self._sync_thumb()
        else:
            target = self._button_rect(self._current)
            if not target.isNull():
                self._to_rect = QRectF(target)

    def paintEvent(self, _event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if track.width() < 4 or track.height() < 4:
            painter.end()
            return
        if not self.isEnabled():
            painter.setOpacity(0.58)
        radius = min(10.0, track.height() / 2.0)

        # 玻璃轨道投影与底色
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_alpha_color(theme.GLASS_TRACK_SHADOW_RGBA, 0.78))
        painter.drawRoundedRect(track.translated(0.0, 1.2), radius, radius)
        painter.setBrush(_glass_gradient(track, theme.GLASS_TRACK_TOP_RGBA, theme.GLASS_TRACK_BOTTOM_RGBA))
        painter.setPen(QPen(_to_qcolor(theme.GLASS_TRACK_BORDER_RGBA), 1.0))
        painter.drawRoundedRect(track, radius, radius)

        # 悬停玻璃片
        if self._hover_t > 0.001 and not self._hover_rect.isNull():
            hover = self._hover_rect.adjusted(1.0, 1.0, -1.0, -1.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_alpha_color(theme.GLASS_THUMB_TOP_RGBA, 0.42 * self._hover_t))
            painter.drawRoundedRect(hover, min(8.0, hover.height() / 2.0), min(8.0, hover.height() / 2.0))

        # 玻璃选中块
        thumb = self._current_thumb_rect()
        if not thumb.isNull() and thumb.width() > 2 and thumb.height() > 2:
            r = min(8.0, thumb.height() / 2.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_alpha_color(theme.GLASS_THUMB_SHADOW_RGBA, 0.86))
            painter.drawRoundedRect(thumb.translated(0.0, 1.4), r, r)
            painter.setBrush(_alpha_color(theme.GLASS_THUMB_HINT_RGBA, 0.60))
            painter.drawRoundedRect(thumb.adjusted(-0.7, -0.7, 0.7, 0.7), r + 0.7, r + 0.7)
            painter.setBrush(_glass_gradient(thumb, theme.GLASS_THUMB_TOP_RGBA, theme.GLASS_THUMB_BOTTOM_RGBA))
            painter.setPen(QPen(_to_qcolor(theme.GLASS_THUMB_BORDER_RGBA), 1.0))
            painter.drawRoundedRect(thumb, r, r)

            painter.save()
            painter.setClipPath(_rounded_path(thumb, r))
            if 0.001 < self._sheen < 0.999:
                cx = thumb.left() - 36.0 + (thumb.width() + 72.0) * self._sheen
                sg = QLinearGradient(cx - 26.0, 0.0, cx + 26.0, 0.0)
                sg.setColorAt(0.0, QColor(255, 255, 255, 0))
                sg.setColorAt(0.5, _to_qcolor(theme.GLASS_SHEEN_RGBA))
                sg.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.fillRect(thumb, sg)
            painter.restore()
        self._halo.paint(painter, _rounded_path(track, radius))
        # 选中大胶囊本身也是液态玻璃：边界折射高光需贴其轮廓绘制，
        # 否则只有整条轨道外框受光，胶囊边框仍是静态暗线。
        if not thumb.isNull() and thumb.width() > 2 and thumb.height() > 2:
            self._halo.paint_rim(painter, _rounded_path(thumb, min(8.0, thumb.height() / 2.0)))
        painter.end()


class CheckRow(QWidget):
    """液态玻璃勾选行：默认拨动开关，checkbox=True 时为玻璃复选框；支持多行文字换行、悬停高亮、三态与过渡动画。"""

    toggled = pyqtSignal(bool)
    clicked = pyqtSignal()

    def __init__(self, text, checked=False, compact=False, tristate=False,
                 auto_toggle=True, checkbox=False, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self._partial = False
        self._compact = compact
        self._tristate = tristate
        self._auto_toggle = auto_toggle
        self._checkbox = bool(checkbox)
        self._pad_top = 4 if compact else 7
        self._knob = 1.0 if self._checked else 0.0
        self._hover_level = 0.0
        self._sheen = 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        pad_top = self._pad_top
        self._label = QLabel(text, self)
        self._label.setWordWrap(True)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout = QVBoxLayout(self)
        if self._checkbox:
            layout.setContentsMargins(28, pad_top, 6, pad_top)
        else:
            layout.setContentsMargins(46, pad_top, 10, pad_top)
        layout.setSpacing(0)
        layout.addWidget(self._label)

        self._knob_anim = QPropertyAnimation(self, b'knob', self)
        self._knob_anim.setDuration(190)
        self._knob_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim = QPropertyAnimation(self, b'hoverLevel', self)
        self._hover_anim.setDuration(140)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sheen_anim = QPropertyAnimation(self, b'sheen', self)
        self._sheen_anim.setDuration(340)
        self._sheen_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.refresh_theme()
        # 开启跨元素受光：光斑影响范围内的相邻行也会绘制同一光源的光晕与边界反射，
        # 这样跨行边界时两侧元素边框连续受光，不会出现只有单侧边框发亮或空白带。
        self._halo = GlassCursorHalo(self, intensity=0.62)
        self._halo.watch()

    # --- 动画属性 ---
    def _get_knob(self):
        return self._knob

    def _set_knob(self, value):
        self._knob = float(value)
        self.update()

    knob = pyqtProperty(float, fget=_get_knob, fset=_set_knob)

    def _get_hover(self):
        return self._hover_level

    def _set_hover(self, value):
        self._hover_level = float(value)
        self.update()

    hoverLevel = pyqtProperty(float, fget=_get_hover, fset=_set_hover)

    def _get_sheen(self):
        return self._sheen

    def _set_sheen(self, value):
        self._sheen = float(value)
        self.update()

    sheen = pyqtProperty(float, fget=_get_sheen, fset=_set_sheen)

    def hasHeightForWidth(self):  # noqa: N802
        return True

    def heightForWidth(self, width):  # noqa: N802
        """按给定宽度计算换行后的真实行高（Qt 默认 QBoxLayout 只按最小高度算，会少算换行行）。"""
        if width <= 0:
            return -1
        left = 28 if self._checkbox else 46
        right = 6 if self._checkbox else 10
        label_w = max(1, int(width) - left - right)
        label_h = self._label.heightForWidth(label_w)
        if label_h <= 0:
            label_h = self._label.sizeHint().height()
        return max(1, int(label_h) + self._pad_top * 2)

    def refresh_theme(self):
        self._label.setStyleSheet('background: transparent; color: %s; font-size: %spt;' % (
            theme.TEXT, '9' if self._compact else '9.5'))
        self.update()

    def _target_knob(self):
        if self._checked:
            return 1.0
        if self._partial:
            return 0.5
        return 0.0

    def _animate_knob(self):
        target = self._target_knob()
        if abs(target - self._knob) < 0.001:
            return
        if not self.isVisible():
            self._knob_anim.stop()
            self._knob = target
            self.update()
            return
        self._knob_anim.stop()
        self._knob_anim.setStartValue(self._knob)
        self._knob_anim.setEndValue(target)
        self._knob_anim.start()
        self.trigger_sheen()

    def trigger_sheen(self):
        self._sheen_anim.stop()
        self._sheen = 0.0
        self._sheen_anim.setStartValue(0.0)
        self._sheen_anim.setEndValue(1.0)
        self._sheen_anim.start()
        self.update()

    def _animate_hover(self, target):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_level)
        self._hover_anim.setEndValue(float(target))
        self._hover_anim.start()

    def isChecked(self):  # noqa: N802
        return self._checked

    def setChecked(self, checked, emit=False):  # noqa: N802
        checked = bool(checked)
        if checked == self._checked:
            return
        self._checked = checked
        self._animate_knob()
        self.update()
        if emit:
            self.toggled.emit(self._checked)

    def setPartial(self, partial):  # noqa: N802
        partial = bool(partial)
        if partial != self._partial:
            self._partial = partial
            self._animate_knob()
            self.update()

    def isPartial(self):  # noqa: N802
        return self._partial

    def text(self):
        return self._label.text()

    def setText(self, text):  # noqa: N802
        self._label.setText(text)

    def enterEvent(self, event):  # noqa: N802
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            if self.rect().contains(event.position().toPoint()):
                self._activate()
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        if self.isEnabled() and event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._activate()
            event.accept()
            return
        super().keyPressEvent(event)

    def _activate(self):
        self.clicked.emit()
        if self._auto_toggle:
            self._checked = not self._checked
            self._animate_knob()
            self.update()
            self.toggled.emit(self._checked)

    def paintEvent(self, _event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()

        # 悬停时整行玻璃高亮（淡入淡出）。使用低不透明度，保证底下卡片容器的
        # 连续光斑与边框反射能透出来，跨入行边界时不会出现一整条发暗的空带。
        if self._hover_level > 0.001 and enabled:
            hover_bg = QColor(theme.CHECK_HOVER_BG)
            hover_bg.setAlpha(int(round(110 * min(1.0, self._hover_level))))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(hover_bg)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        if enabled:
            self._halo.paint(
                painter, _rounded_path(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10.0))

        if self._checkbox:
            self._paint_checkbox(painter, enabled)
            painter.end()
            return

        track_w, track_h = 32.0, 18.0
        label_top = float(self._label.y()) if self._label.height() > 0 else (4.0 if self._compact else 7.0)
        line_h = float(self._label.fontMetrics().height()) or 16.0
        track = QRectF(8.0, label_top + (line_h - track_h) / 2.0, track_w, track_h)
        if track.top() < 2.0:
            track.moveTop(2.0)

        if not enabled:
            painter.setOpacity(0.55)

        k = max(0.0, min(1.0, self._knob))
        off_top = _to_qcolor(theme.GLASS_OFF_TOP_RGBA)
        off_bottom = _to_qcolor(theme.GLASS_OFF_BOTTOM_RGBA)
        off_border = _to_qcolor(theme.GLASS_OFF_BORDER_RGBA)
        on_top = QColor(theme.ACCENT_HOVER)
        on_bottom = QColor(theme.ACCENT_PRESSED)
        on_border = QColor(255, 255, 255, 165)
        top = _mix_color(off_top, on_top, k)
        bottom = _mix_color(off_bottom, on_bottom, k)
        border = _mix_color(off_border, on_border, k)

        # 悬停 / 焦点光晕
        if self._hover_level > 0.001 and enabled:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_alpha_color(theme.GLASS_THUMB_HINT_RGBA, 0.85 * min(1.0, self._hover_level)))
            painter.drawRoundedRect(track.adjusted(-3.0, -3.0, 3.0, 3.0), 12.0, 12.0)

        # 轨道阴影与玻璃渐变
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_alpha_color(theme.GLASS_TRACK_SHADOW_RGBA, 0.85))
        painter.drawRoundedRect(track.translated(0.0, 1.2), 9.0, 9.0)
        grad = _glass_gradient(track, top, bottom)
        painter.setBrush(grad)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(track, 9.0, 9.0)

        radius = track_h / 2.0
        painter.save()
        painter.setClipPath(_rounded_path(track, radius))
        gloss_rect = QRectF(track.left(), track.top(), track.width(), track.height() * 0.52)
        gloss = QLinearGradient(gloss_rect.topLeft(), gloss_rect.bottomLeft())
        gloss.setColorAt(0.0, QColor(255, 255, 255, int(76 * (1.0 - 0.35 * k))))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(gloss_rect, gloss)
        if 0.001 < self._sheen < 0.999:
            cx = track.left() - 30.0 + (track.width() + 60.0) * self._sheen
            sg = QLinearGradient(cx - 20.0, 0.0, cx + 20.0, 0.0)
            sg.setColorAt(0.0, QColor(255, 255, 255, 0))
            sg.setColorAt(0.5, _to_qcolor(theme.GLASS_SHEEN_RGBA))
            sg.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(track, sg)
        painter.restore()

        # 玻璃滑块
        d = 14.0
        pad = 2.0
        kx = track.left() + pad + (track.width() - d - 2.0 * pad) * k
        ky = track.center().y() - d / 2.0
        knob = QRectF(kx, ky, d, d)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_alpha_color(theme.GLASS_KNOB_SHADOW_RGBA, 0.9))
        painter.drawEllipse(knob.translated(0.0, 1.4))
        kg = _glass_gradient(knob, theme.GLASS_KNOB_TOP_RGBA, theme.GLASS_KNOB_BOTTOM_RGBA)
        painter.setBrush(kg)
        painter.setPen(QPen(_to_qcolor(theme.GLASS_KNOB_BORDER_RGBA), 1.0))
        painter.drawEllipse(knob)
        # 滑块左上小高光
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 120))
        painter.drawEllipse(QRectF(kx + 3.6, ky + 3.0, 3.6, 3.6))
        # 三态横线
        if self._partial and not self._checked:
            painter.setPen(QPen(QColor(theme.ACCENT_TEXT), 1.7, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QPointF(knob.center().x() - 2.8, knob.center().y()),
                             QPointF(knob.center().x() + 2.8, knob.center().y()))

        if self.hasFocus() and enabled:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.CHECK_FOCUS_RING), 1.8))
            painter.drawRoundedRect(track.adjusted(-2.2, -2.2, 2.2, 2.2), 11.2, 11.2)
        painter.end()

    def _paint_checkbox(self, painter, enabled):
        """绘制玻璃复选框（支持未选 / 半选横线 / 选中对勾）。"""
        label_top = float(self._label.y()) if self._label.height() > 0 else (4.0 if self._compact else 7.0)
        line_h = float(self._label.fontMetrics().height()) or 16.0
        side = 16.0
        box = QRectF(6.0, label_top + (line_h - side) / 2.0, side, side)
        if box.top() < 2.0:
            box.moveTop(2.0)
        if not enabled:
            painter.setOpacity(0.55)

        k = max(0.0, min(1.0, self._knob))
        fill_k = max(k, 0.72) if (self._partial and not self._checked) else k
        off_top = _to_qcolor(theme.GLASS_OFF_TOP_RGBA)
        off_bottom = _to_qcolor(theme.GLASS_OFF_BOTTOM_RGBA)
        off_border = _to_qcolor(theme.GLASS_OFF_BORDER_RGBA)
        on_top = QColor(theme.ACCENT_HOVER)
        on_bottom = QColor(theme.ACCENT_PRESSED)
        top = _mix_color(off_top, on_top, fill_k)
        bottom = _mix_color(off_bottom, on_bottom, fill_k)
        border = _mix_color(off_border, QColor(255, 255, 255, 175), fill_k)

        if self._hover_level > 0.001 and enabled:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_alpha_color(theme.GLASS_THUMB_HINT_RGBA, 0.85 * min(1.0, self._hover_level)))
            painter.drawRoundedRect(box.adjusted(-3.0, -3.0, 3.0, 3.0), 8.0, 8.0)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_alpha_color(theme.GLASS_TRACK_SHADOW_RGBA, 0.85))
        painter.drawRoundedRect(box.translated(0.0, 1.1), 5.0, 5.0)
        painter.setBrush(_glass_gradient(box, top, bottom))
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(box, 4.8, 4.8)

        painter.save()
        painter.setClipPath(_rounded_path(box, 4.8))
        gloss_rect = QRectF(box.left(), box.top(), box.width(), box.height() * 0.52)
        gloss = QLinearGradient(gloss_rect.topLeft(), gloss_rect.bottomLeft())
        gloss.setColorAt(0.0, QColor(255, 255, 255, int(82 * (1.0 - 0.35 * fill_k))))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(gloss_rect, gloss)
        if 0.001 < self._sheen < 0.999:
            cx = box.left() - 18.0 + (box.width() + 36.0) * self._sheen
            sg = QLinearGradient(cx - 10.0, 0.0, cx + 10.0, 0.0)
            sg.setColorAt(0.0, QColor(255, 255, 255, 0))
            sg.setColorAt(0.5, _to_qcolor(theme.GLASS_SHEEN_RGBA))
            sg.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(box, sg)
        painter.restore()

        if self._checked:
            alpha = max(0.0, min(1.0, (k - 0.15) / 0.65))
            pen = QPen(QColor(255, 255, 255, int(255 * alpha)), 1.9,
                       Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            cx, cy = box.center().x(), box.center().y()
            check = QPainterPath()
            check.moveTo(cx - 3.6, cy + 0.4)
            check.lineTo(cx - 0.9, cy + 3.1)
            check.lineTo(cx + 4.0, cy - 2.7)
            painter.drawPath(check)
        elif self._partial:
            painter.setPen(QPen(QColor(255, 255, 255, 235), 1.9, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QPointF(box.center().x() - 3.3, box.center().y()),
                             QPointF(box.center().x() + 3.3, box.center().y()))

        if self.hasFocus() and enabled:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.CHECK_FOCUS_RING), 1.8))
            painter.drawRoundedRect(box.adjusted(-2.2, -2.2, 2.2, 2.2), 7.0, 7.0)


class GlassFilterChip(QPushButton):
    """日志筛选等开关型胶囊：液态玻璃质感 + 悬停/选中动画 + 选中流光。"""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setObjectName('LogFilter')
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setStyleSheet('background: transparent; border: none; padding: 0;')
        self.setFont(theme.ui_font(8.5, QFont.Weight.Medium))
        self._hover = 0.0
        self._active = 0.0
        self._sheen = 1.0
        self._active_anim = QPropertyAnimation(self, b'activeLevel', self)
        self._active_anim.setDuration(180)
        self._active_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim = QPropertyAnimation(self, b'hoverLevel', self)
        self._hover_anim.setDuration(140)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sheen_anim = QPropertyAnimation(self, b'sheen', self)
        self._sheen_anim.setDuration(320)
        self._sheen_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._on_toggled)
        self._halo = GlassCursorHalo(self, intensity=0.40)
        self._halo.watch()

    def _get_hover(self):
        return self._hover

    def _set_hover(self, value):
        self._hover = float(value)
        self.update()

    hoverLevel = pyqtProperty(float, fget=_get_hover, fset=_set_hover)

    def _get_active(self):
        return self._active

    def _set_active(self, value):
        self._active = float(value)
        self.update()

    activeLevel = pyqtProperty(float, fget=_get_active, fset=_set_active)

    def _get_sheen(self):
        return self._sheen

    def _set_sheen(self, value):
        self._sheen = float(value)
        self.update()

    sheen = pyqtProperty(float, fget=_get_sheen, fset=_set_sheen)

    def _on_toggled(self, checked):
        self._active_anim.stop()
        target = 1.0 if checked else 0.0
        if self.isVisible():
            self._active_anim.setStartValue(self._active)
            self._active_anim.setEndValue(target)
            self._active_anim.start()
        else:
            self._active = target
            self.update()
        if checked:
            self.trigger_sheen()

    def trigger_sheen(self):
        self._sheen_anim.stop()
        self._sheen = 0.0
        self._sheen_anim.setStartValue(0.0)
        self._sheen_anim.setEndValue(1.0)
        self._sheen_anim.start()
        self.update()

    def enterEvent(self, event):  # noqa: N802
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def refresh_theme(self):
        self.setFont(theme.ui_font(8.5, QFont.Weight.Medium))
        self.update()

    def sizeHint(self):  # noqa: N802
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self.text()) + 26, max(26, fm.height() + 11))

    def paintEvent(self, _event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if rect.width() < 4 or rect.height() < 4:
            painter.end()
            return
        radius = rect.height() / 2.0
        a = max(0.0, min(1.0, self._active))
        h = max(0.0, min(1.0, self._hover))
        if not self.isEnabled():
            painter.setOpacity(0.55)

        off_top = _to_qcolor(theme.GLASS_OFF_TOP_RGBA)
        off_bottom = _to_qcolor(theme.GLASS_OFF_BOTTOM_RGBA)
        off_border = _to_qcolor(theme.GLASS_OFF_BORDER_RGBA)
        on_top = _alpha_color(theme.ACCENT, 0.36)
        on_bottom = _alpha_color(theme.ACCENT_PRESSED, 0.28)
        on_border = _alpha_color(theme.ACCENT, 0.72)
        top = _mix_color(off_top, on_top, a)
        bottom = _mix_color(off_bottom, on_bottom, a)
        border = _mix_color(off_border, on_border, a)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_alpha_color(theme.GLASS_TRACK_SHADOW_RGBA, 0.82))
        painter.drawRoundedRect(rect.translated(0.0, 1.2), radius, radius)
        painter.setBrush(_glass_gradient(rect, top, bottom))
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, radius, radius)

        painter.save()
        painter.setClipPath(_rounded_path(rect, radius))
        gloss_rect = QRectF(rect.left(), rect.top(), rect.width(), rect.height() * 0.55)
        gloss = QLinearGradient(gloss_rect.topLeft(), gloss_rect.bottomLeft())
        gloss.setColorAt(0.0, QColor(255, 255, 255, int(72 + 40 * h)))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(gloss_rect, gloss)
        if h > 0.001 or a > 0.001:
            hint = _alpha_color(theme.GLASS_THUMB_HINT_RGBA, 0.62 * max(h * 0.8, a * 0.55))
            painter.fillRect(rect.adjusted(2, 2, -2, -2), hint)
        if 0.001 < self._sheen < 0.999:
            cx = rect.left() - 30.0 + (rect.width() + 60.0) * self._sheen
            sg = QLinearGradient(cx - 22.0, 0.0, cx + 22.0, 0.0)
            sg.setColorAt(0.0, QColor(255, 255, 255, 0))
            sg.setColorAt(0.5, _to_qcolor(theme.GLASS_SHEEN_RGBA))
            sg.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(rect, sg)
        painter.restore()
        self._halo.paint(painter, _rounded_path(rect, radius))

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(_alpha_color(theme.ACCENT, 0.55), 1.4))
            painter.drawRoundedRect(rect.adjusted(-1.2, -1.2, 1.2, 1.2), radius + 1.2, radius + 1.2)

        text_color = _mix_color(theme.LOG_BUTTON_TEXT, theme.ACCENT_TEXT, max(a, 0.0))
        if h > 0.001 and a < 0.5:
            text_color = _mix_color(text_color, theme.LOG_BUTTON_HOVER_TEXT, 0.45 * h)
        painter.setPen(QPen(text_color))
        painter.setFont(self.font())
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), self.text())
        painter.end()


class InstallUpdateButton(QPushButton):
    """侧栏底部「安装更新」胶囊按钮：液态玻璃蓝渐变 + 内嵌转圈动画。

    state 取值：hidden / available / downloading / verifying / waiting / installing。
    下载与校验阶段按钮右侧跟随进度文字，左侧旋转加载环；运行时不可重复点击。
    「waiting」表示更新包已校验通过、但检测到任务正在运行，等待任务结束后自动安装。
    """

    _ACTIVE_STATES = ('downloading', 'verifying', 'installing')
    _WAITING_STATE = 'waiting'

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('InstallUpdateButton')
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedSize(128, 30)
        self._state = 'hidden'
        self._pct = 0
        self._spinner_angle = 0.0
        self._hover_level = 0.0
        self._reveal_level = 1.0
        self.setText('安装更新')
        self._spinner_anim = QPropertyAnimation(self, b'spinnerAngle', self)
        self._spinner_anim.setStartValue(0.0)
        self._spinner_anim.setEndValue(360.0)
        self._spinner_anim.setDuration(900)
        self._spinner_anim.setLoopCount(-1)
        self._spinner_anim.setEasingCurve(QEasingCurve.Type.Linear)
        self._hover_anim = QPropertyAnimation(self, b'hoverLevel', self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._reveal_anim = QPropertyAnimation(self, b'revealLevel', self)
        self._reveal_anim.setDuration(240)
        self._reveal_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.hide()
        self._halo = GlassCursorHalo(self, intensity=0.55)
        self._halo.watch()

    # --- 动画属性 ---
    def _get_spinner_angle(self):
        return self._spinner_angle

    def _set_spinner_angle(self, value):
        self._spinner_angle = float(value)
        self.update()

    spinnerAngle = pyqtProperty(float, fget=_get_spinner_angle, fset=_set_spinner_angle)

    def _get_hover_level(self):
        return self._hover_level

    def _set_hover_level(self, value):
        self._hover_level = float(value)
        self.update()

    hoverLevel = pyqtProperty(float, fget=_get_hover_level, fset=_set_hover_level)

    def _get_reveal_level(self):
        return self._reveal_level

    def _set_reveal_level(self, value):
        self._reveal_level = float(value)
        self.update()

    revealLevel = pyqtProperty(float, fget=_get_reveal_level, fset=_set_reveal_level)

    def state(self):
        return self._state

    def progress(self):
        return self._pct

    def label_for_state(self):
        if self._state == 'available':
            return '安装更新'
        if self._state == 'downloading':
            return '下载中 %d%%' % self._pct
        if self._state == 'verifying':
            return '校验中'
        if self._state == 'waiting':
            return '等待安装'
        if self._state == 'installing':
            return '安装中'
        return ''

    def set_state(self, state, pct=0):
        if state not in ('hidden', 'available', self._WAITING_STATE) + self._ACTIVE_STATES:
            state = 'hidden'
        was_hidden = self.isHidden()
        self._state = state
        if state == 'downloading':
            self._pct = max(0, min(100, int(pct)))
        elif state in ('verifying', 'installing', 'waiting'):
            self._pct = 100
        else:
            self._pct = 0
        label = self.label_for_state()
        self.setText(label)
        self.setAccessibleName(label)
        if state == 'hidden':
            self._spinner_anim.stop()
            self._hover_anim.stop()
            self._hover_level = 0.0
            self.hide()
            return
        active = state in self._ACTIVE_STATES
        self.setEnabled(state == 'available')
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if state == 'available'
            else Qt.CursorShape.ArrowCursor)
        if active:
            if self._spinner_anim.state() != QAbstractAnimation.State.Running:
                self._spinner_anim.start()
        else:
            self._spinner_anim.stop()
            self._spinner_angle = 0.0
        if was_hidden:
            self._reveal_anim.stop()
            self._reveal_anim.setStartValue(0.0)
            self._reveal_anim.setEndValue(1.0)
            self.show()
            self._reveal_anim.start()
        self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):  # noqa: N802
        if self.isEnabled():
            self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def _animate_hover(self, target):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_level)
        self._hover_anim.setEndValue(float(target))
        self._hover_anim.start()

    def paintEvent(self, _event):  # noqa: N802
        if self._state == 'hidden':
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        reveal = max(0.0, min(1.0, self._reveal_level))
        painter.setOpacity(reveal)
        painter.translate(0.0, (1.0 - reveal) * 4.0)

        hover = max(0.0, min(1.0, self._hover_level))
        pressed = self.isDown() and self.isEnabled()
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        if pressed:
            rect.translate(0.0, 0.6)
        radius = rect.height() / 2.0

        # 底部投影与悬停光晕
        glow_rect = rect.adjusted(0.0, 1.4, 0.0, 1.4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_alpha_color(theme.ACCENT, 0.16 + 0.16 * hover))
        painter.drawRoundedRect(glow_rect, radius, radius)

        # 主渐变：液态玻璃蓝，顶部提亮、底部压深
        top = _mix_color(theme.ACCENT, QColor(255, 255, 255), 0.26 + 0.10 * hover)
        mid = _mix_color(theme.ACCENT, QColor(255, 255, 255), 0.06)
        bottom = _mix_color(theme.ACCENT_PRESSED, QColor(0, 0, 0), 0.04)
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, top)
        grad.setColorAt(0.45, mid)
        grad.setColorAt(1.0, bottom)
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor(255, 255, 255, 96), 1.0))
        painter.drawRoundedRect(rect, radius, radius)

        # 顶部高光与悬停流光
        clip = _rounded_path(rect, radius)
        painter.save()
        painter.setClipPath(clip)
        hi = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.center().y()))
        hi.setColorAt(0.0, QColor(255, 255, 255, 86))
        hi.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(
            QRectF(rect.left(), rect.top(), rect.width(), rect.height() * 0.58), QBrush(hi))
        if hover > 0.01:
            sweep = QLinearGradient(rect.left(), 0.0, rect.right(), 0.0)
            sweep.setColorAt(0.0, QColor(255, 255, 255, 0))
            sweep.setColorAt(0.32, QColor(255, 255, 255, int(34 * hover)))
            sweep.setColorAt(0.50, QColor(255, 255, 255, int(58 * hover)))
            sweep.setColorAt(0.68, QColor(255, 255, 255, int(34 * hover)))
            sweep.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(rect, QBrush(sweep))
        painter.restore()
        self._halo.paint(
            painter, clip, offset=QPointF(0.0, -(1.0 - reveal) * 4.0))

        # 内容：加载环 + 文本
        active = self._state in self._ACTIVE_STATES
        label = self.label_for_state()
        font = theme.ui_font(8.0, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = painter.fontMetrics()
        text_w = float(fm.horizontalAdvance(label))
        spinner_w = 12.0 if active else 0.0
        gap = 4.0 if active else 0.0
        total_w = spinner_w + gap + text_w
        x0 = rect.center().x() - total_w / 2.0
        cy = rect.center().y()
        if active:
            cx = x0 + spinner_w / 2.0
            arc_rect = QRectF(cx - 5.0, cy - 5.0, 10.0, 10.0)
            track_pen = QPen(QColor(255, 255, 255, 76), 1.5)
            track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(track_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(arc_rect)
            arc_pen = QPen(QColor(255, 255, 255, 242), 1.7)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)
            painter.drawArc(arc_rect, int(-self._spinner_angle * 16.0), int(255 * 16.0))
            x0 += spinner_w + gap
        text_color = QColor(255, 255, 255, 255)
        if pressed:
            text_color = QColor(255, 255, 255, 224)
        painter.setPen(text_color)
        painter.drawText(
            QRectF(x0, rect.top(), text_w + 3.0, rect.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label)

        # 键盘焦点环
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 255, 255, 170), 1.2))
            painter.drawRoundedRect(self.rect().adjusted(0.8, 0.8, -0.8, -0.8), radius + 0.8, radius + 0.8)
        painter.end()


class SlidingStackedWidget(QWidget):
    """带缓动滑动动画的页面容器，支持横向 / 纵向切换（可复用）。"""

    currentChanged = pyqtSignal(int)

    def __init__(self, parent=None, duration=260, orientation='horizontal'):
        super().__init__(parent)
        self._pages = []
        self._current = -1
        self._duration = duration
        self._orientation = 'vertical' if str(orientation).lower().startswith('v') else 'horizontal'
        self._group = None
        self._old_page = None
        self._new_page = None
        self._target = -1
        self.setMinimumSize(0, 0)

    def orientation(self):
        return self._orientation

    def addWidget(self, page):  # noqa: N802
        page.setParent(self)
        page.hide()
        self._pages.append(page)
        if self._current < 0:
            self._current = 0
            page.setGeometry(self.rect())
            page.show()
        return len(self._pages) - 1

    add_widget = addWidget

    def count(self):
        return len(self._pages)

    def currentIndex(self):  # noqa: N802
        return self._current

    current_index = currentIndex

    def currentWidget(self):  # noqa: N802
        if 0 <= self._current < len(self._pages):
            return self._pages[self._current]
        return None

    def widget(self, index):
        if 0 <= index < len(self._pages):
            return self._pages[index]
        return None

    def setCurrentIndex(self, index):  # noqa: N802
        self.set_current_index(index, animated=True)

    def set_current_index(self, index, animated=True):
        if index < 0 or index >= len(self._pages) or index == self._current:
            return
        if self._group is not None:
            self._finish_animation()
        old_index = self._current
        old = self._pages[old_index] if old_index >= 0 else None
        new = self._pages[index]
        width, height = self.width(), self.height()
        if not animated or old is None or width <= 0 or height <= 0:
            if old is not None:
                old.hide()
            new.setGeometry(self.rect())
            new.show()
            new.raise_()
            self._current = index
            self.currentChanged.emit(index)
            return

        direction = 1 if index > old_index else -1
        if self._orientation == 'vertical':
            end_old = QRect(0, -direction * height, width, height)
            start_new = QRect(0, direction * height, width, height)
        else:
            end_old = QRect(-direction * width, 0, width, height)
            start_new = QRect(direction * width, 0, width, height)
        new.setGeometry(start_new)
        new.show()
        new.raise_()
        old.show()
        old.lower()

        group = QParallelAnimationGroup(self)
        anim_new = QPropertyAnimation(new, b'geometry', group)
        anim_new.setDuration(self._duration)
        anim_new.setStartValue(start_new)
        anim_new.setEndValue(QRect(0, 0, width, height))
        anim_new.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim_old = QPropertyAnimation(old, b'geometry', group)
        anim_old.setDuration(self._duration)
        anim_old.setStartValue(old.geometry())
        anim_old.setEndValue(end_old)
        anim_old.setEasingCurve(QEasingCurve.Type.OutCubic)
        group.addAnimation(anim_new)
        group.addAnimation(anim_old)
        group.finished.connect(self._on_animation_finished)
        self._group = group
        self._old_page = old
        self._new_page = new
        self._target = index
        group.start()

    def _on_animation_finished(self):
        if self._group is None:
            return
        old, new, target = self._old_page, self._new_page, self._target
        self._group.deleteLater()
        self._group = None
        self._old_page = None
        self._new_page = None
        self._target = -1
        if old is not None:
            old.hide()
        if new is not None:
            new.setGeometry(self.rect())
            new.show()
            new.raise_()
        if target >= 0:
            self._current = target
            self.currentChanged.emit(target)

    def _finish_animation(self):
        if self._group is None:
            return
        group = self._group
        old, new, target = self._old_page, self._new_page, self._target
        group.stop()
        group.deleteLater()
        self._group = None
        self._old_page = None
        self._new_page = None
        self._target = -1
        for page in self._pages:
            if page is not new:
                page.hide()
        if new is not None:
            new.setGeometry(self.rect())
            new.show()
            new.raise_()
        if target >= 0:
            self._current = target
            self.currentChanged.emit(target)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if self._group is not None:
            self._finish_animation()
        if 0 <= self._current < len(self._pages):
            page = self._pages[self._current]
            page.setGeometry(self.rect())
            page.show()
            page.raise_()


class NavButton(QWidget):
    """侧栏导航按钮：只负责图标/文字与悬停反馈；选中覆盖层由 LiquidSidebar 统一绘制。"""

    clicked = pyqtSignal()

    def __init__(self, icon_name, text, parent=None):
        super().__init__(parent)
        from ... import translator as _translator
        self._icon_name = icon_name
        self._text = _translator.translate_text(text)
        self._icon = theme.svg_pixmap(icon_name, theme.NAV_ICON, 19)
        self._active = False
        self._hovered = False
        self._hover_level = 0.0
        self._active_level = 0.0
        self._badge = False
        self.setFixedHeight(46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # 仅 Tab 键聚焦：鼠标点击不会留下蓝色焦点方框（选中态完全交给液态玻璃覆盖层）
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._hover_anim = QPropertyAnimation(self, b'hoverLevel', self)
        self._hover_anim.setDuration(140)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._active_anim = QPropertyAnimation(self, b'activeLevel', self)
        self._active_anim.setDuration(180)
        self._active_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # --- 供 QPropertyAnimation 使用的属性 ---
    def _get_hover(self):
        return self._hover_level

    def _set_hover(self, value):
        self._hover_level = float(value)
        self.update()

    hoverLevel = pyqtProperty(float, fget=_get_hover, fset=_set_hover)

    def _get_active(self):
        return self._active_level

    def _set_active(self, value):
        self._active_level = float(value)
        self.update()

    activeLevel = pyqtProperty(float, fget=_get_active, fset=_set_active)

    def setActive(self, active):  # noqa: N802
        active = bool(active)
        if active == self._active:
            return
        self._active = active
        self._icon = theme.svg_pixmap(
            self._icon_name, theme.NAV_ACTIVE_ICON if active else theme.NAV_ICON, 19)
        self._active_anim.stop()
        self._active_level = 1.0 if active else 0.0
        self.update()

    def setBadge(self, visible):  # noqa: N802
        if self._badge != bool(visible):
            self._badge = bool(visible)
            self.update()

    def refresh_theme(self):
        self._icon = theme.svg_pixmap(
            self._icon_name, theme.NAV_ACTIVE_ICON if self._active else theme.NAV_ICON, 19)
        self.update()

    def enterEvent(self, event):  # noqa: N802
        self._hovered = True
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_level)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self._hovered = False
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_level)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clearFocus()
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(10, 2, -10, -2)
        active = self._active_level
        hover = self._hover_level

        # 悬停：仅画很淡的柔和底色，不画边框/方框；选中覆盖层由 LiquidSidebar 绘制
        if hover > 0.001 and active < 0.6:
            hr = theme.NAV_HOVER_RGBA
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(hr[0], hr[1], hr[2], int(hr[3] * hover * 0.75)))
            p.drawRoundedRect(rect, 10, 10)

        # 图标
        icon_x = int(rect.left() + 16)
        icon_y = int(rect.center().y() - 9.5)
        p.drawPixmap(QPoint(icon_x, icon_y), self._icon)

        # 文字
        font = QFont(theme.pick_font_family(), 10)
        font.setWeight(QFont.Weight.DemiBold if self._active else QFont.Weight.Medium)
        p.setFont(font)
        base = QColor(theme.NAV_ACTIVE_TEXT if self._active else theme.NAV_TEXT)
        p.setPen(base)
        text_rect = QRectF(rect.left() + 46, rect.top(), rect.width() - 60, rect.height())
        p.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)

        if self._badge:
            dot = QRectF(rect.right() - 18, rect.center().y() - 4, 8, 8)
            p.setPen(QPen(QColor(theme.NAV_BADGE_BORDER), 2))
            p.setBrush(QColor(theme.NAV_BADGE))
            p.drawEllipse(dot)
        p.end()


# ---------------------------------------------------------------------------
# 日志中心与日志面板
# ---------------------------------------------------------------------------
class ElidedLabel(QLabel):
    """单行省略标签：窄栏或长译文下用省略号收尾，悬停可查看完整文本。"""

    def __init__(self, text='', object_name=None, parent=None):
        super().__init__(parent)
        if object_name:
            self.setObjectName(object_name)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setText(text)

    def setText(self, text):
        QLabel.setText(self, text)
        self.setToolTip(QLabel.text(self))
        self.updateGeometry()
        self.update()

    def minimumSizeHint(self):  # noqa: N802
        hint = super().minimumSizeHint()
        return QSize(0, max(hint.height(), self.fontMetrics().height()))

    def paintEvent(self, _event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(
            self.text(), Qt.TextElideMode.ElideRight, rect.width())
        painter.drawText(rect, int(self.alignment()), text)
        painter.end()


class LogHub:
    """线程安全的日志中心：任意线程 print 写入队列，主线程 QTimer 批量分发。

    完整历史保存在 records 中，可同时供多个 LogPanel（移植/LK/OPPO）显示。
    类别完全由来源处的隐藏标记决定（见 core/logtag.py），接收端不做关键词猜测。
    """

    def __init__(self, parent=None):
        # 不继承 QObject 也可以：这里只用 queue + QTimer + 回调列表
        from PyQt6.QtCore import QObject
        self._object = QObject(parent)
        self._queue = queue.Queue()
        self._records = []
        self._last_ended_nl = False
        self._listeners = []
        self._cleared_listeners = []
        self._timer = QTimer(self._object)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._pump)
        self._timer.start()

    @property
    def records(self):
        return self._records

    def add_listener(self, on_records, on_cleared=None):
        self._listeners.append(on_records)
        if on_cleared is not None:
            self._cleared_listeners.append(on_cleared)

    def attach(self, hub_self):
        """兼容把本对象直接当 file 使用时的占位（无操作）。"""
        return self

    def write(self, *vars, end='\n'):
        """print(file=log) 的写入入口，可从任意线程调用。"""
        self._queue.put((''.join(str(v) for v in vars), end))

    def flush(self):
        pass

    def isatty(self):
        return False

    def clear(self):
        try:
            while True:
                self._queue.get_nowait()
        except queue.Empty:
            pass
        self._records.clear()
        self._last_ended_nl = False
        for cb in list(self._cleared_listeners):
            try:
                cb()
            except Exception:
                pass

    def _split_records(self, chunk):
        kind, clean = split_tag(chunk)
        from ... import translator as _translator
        out = []
        # 整块交给翻译层：优先匹配多行/带前导换行的整段模板，未命中时翻译层
        # 会自行退化为逐行翻译，再按行拆分显示，避免先切行导致整段模板失配。
        translated = _translator.translate_text(clean) if clean.strip() else clean
        parts = translated.split('\n')
        for i, part in enumerate(parts):
            nl = i < len(parts) - 1
            if not part and not nl:
                continue
            has_text = bool(part.strip())
            out.append((part, kind if has_text else None, nl))
        return out

    def _pump(self):
        batch = []
        try:
            while True:
                text, end = self._queue.get_nowait()
                if text == '\n' and self._last_ended_nl:
                    continue  # print 的行结束符：上一块已换行，丢弃避免空行
                chunk = text if text.endswith('\n') else text + end
                self._last_ended_nl = chunk.endswith('\n')
                for rec in self._split_records(chunk):
                    self._records.append(rec)
                    batch.append(rec)
        except queue.Empty:
            pass
        if batch:
            for cb in list(self._listeners):
                try:
                    cb(batch)
                except Exception:
                    pass


class LogPanel(QFrame):
    """主题统一的运行日志面板：标题、三类互斥过滤与清空。"""

    FILTERS = (('prop', '设备属性'), ('warn', '警告'), ('error', '错误'))
    _INLINE_MD_RE = re.compile(r'(\*\*.+?\*\*|`[^`]+`)')

    def __init__(self, hub: LogHub, parent=None, subtitle='实时输出 · 支持按类别筛选'):
        super().__init__(parent)
        self.setObjectName('LogPanel')
        self._halo = GlassCursorHalo(self, intensity=0.80)
        self.hub = hub
        self._filter = None
        self._filter_buttons = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self._title_icon = QLabel()
        self._title_icon.setPixmap(theme.svg_pixmap('spark', theme.LOG_TITLE_ICON, 16))
        header.addWidget(self._title_icon, 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)
        title_col.addWidget(label('运行日志', 'LogTitle'))
        title_col.addWidget(ElidedLabel(subtitle, 'LogSubtitle'))
        header.addLayout(title_col, 1)
        root.addLayout(header)

        # 复制/清空按钮独立成右侧纵向按钮组，窄栏或多语言长文案下不会挤压标题或裁切按钮。
        toolbar = QVBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(6)
        self._copy_btn = QPushButton('复制日志')
        self._copy_btn.setObjectName('LogCopy')
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_btn.setIcon(theme.svg_icon('copy', theme.LOG_CLEAR_ICON, 14))
        self._copy_btn.setIconSize(QSize(14, 14))
        self._copy_btn.setToolTip('复制当前显示的日志（跟随“只看”筛选）')
        self._copy_btn.clicked.connect(self._on_copy)
        toolbar.addWidget(self._copy_btn, 0, Qt.AlignmentFlag.AlignRight)
        self._clear_btn = QPushButton('清空日志')
        self._clear_btn.setObjectName('LogClear')
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.setIcon(theme.svg_icon('trash', theme.LOG_CLEAR_ICON, 14))
        self._clear_btn.setIconSize(QSize(14, 14))
        self._clear_btn.clicked.connect(self._on_clear)
        toolbar.addWidget(self._clear_btn, 0, Qt.AlignmentFlag.AlignRight)
        root.addLayout(toolbar)
        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.setInterval(1200)
        self._copy_reset_timer.timeout.connect(lambda: self._copy_btn.setText('复制日志'))

        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(0, 0, 0, 0)
        filter_row.setSpacing(6)
        self._only_label = QLabel('只看：')
        self._only_label.setStyleSheet(
            'color:%s; font-size:8.5pt; background:transparent;' % theme.LOG_SUBTITLE)
        filter_row.addWidget(self._only_label)
        for key, text in self.FILTERS:
            btn = GlassFilterChip(text)
            btn.setObjectName('LogFilter')
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self._on_filter_clicked(k))
            filter_row.addWidget(btn)
            self._filter_buttons[key] = btn
        filter_row.addStretch(1)
        root.addLayout(filter_row)

        self.view = QTextEdit()
        self.view.setObjectName('LogView')
        self.view.setReadOnly(True)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setFont(theme.mono_font(9))
        self.view.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.view.document().setDocumentMargin(4)
        root.addWidget(self.view, 1)

        self._formats = self._build_formats()
        self.hub.add_listener(self._on_records, self._on_cleared)
        if self.hub.records:
            self._rerender()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._halo.watch()

    def paintEvent(self, event):  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        if rect.width() > 4 and rect.height() > 4:
            self._halo.paint(painter, _rounded_path(rect, 13.25))
        painter.end()

    def _build_formats(self):
        """构建日志字体格式：警告黄、错误红，其它（含设备属性）保持黑/白主题正文色。"""
        self._kind_colors = {
            None: theme.LOG_TEXT,
            'prop': theme.LOG_TEXT,
            'warn': theme.LOG_WARN,
            'error': theme.LOG_ERROR,
        }
        formats = {}
        for kind, color in self._kind_colors.items():
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            fmt.setFont(theme.mono_font(9))
            formats[kind] = fmt

        self._bold_formats = {}
        self._code_formats = {}
        self._heading_formats = {}
        sizes = {1: 13.5, 2: 12.0, 3: 11.0, 4: 10.0, 5: 9.5, 6: 9.0}
        for kind, color in self._kind_colors.items():
            bold = QTextCharFormat(formats[kind])
            bold.setFontWeight(int(QFont.Weight.Bold))
            self._bold_formats[kind] = bold
            code = QTextCharFormat(formats[kind])
            code.setFont(theme.mono_font(8.5))
            code.setBackground(QColor(theme.LOG_CODE_BG))
            self._code_formats[kind] = code
            for level, size in sizes.items():
                heading = QTextCharFormat()
                heading.setForeground(QColor(color))
                heading.setFont(theme.mono_font(size))
                heading.setFontWeight(int(QFont.Weight.Bold))
                self._heading_formats[(kind, level)] = heading
        return formats

    def _insert_inline_markdown(self, cursor, text, kind, base_fmt=None, heading=False):
        """渲染一行内的 **粗体** 与 `行内代码`，其余按类别颜色输出。"""
        k = kind if kind in self._kind_colors else None
        base = base_fmt or self._formats[k]
        bold = base if heading else self._bold_formats[k]
        code = self._code_formats[k]
        pos = 0
        for match in self._INLINE_MD_RE.finditer(text):
            if match.start() > pos:
                cursor.insertText(text[pos:match.start()], base)
            token = match.group(0)
            if token.startswith('**') and token.endswith('**') and len(token) >= 4:
                inner = token[2:-2]
                if inner:
                    cursor.insertText(inner, bold)
            elif token.startswith('`') and token.endswith('`') and len(token) >= 2:
                inner = token[1:-1]
                if inner:
                    cursor.insertText(inner, code)
            else:
                cursor.insertText(token, base)
            pos = match.end()
        if pos < len(text):
            cursor.insertText(text[pos:], base)

    def _insert_record(self, cursor, text, kind, nl):
        """按 Markdown 样式分层渲染一条日志：## 标题、- 列表、**粗体**、`代码`。"""
        k = kind if kind in self._kind_colors else None
        raw = text or ''
        heading = re.match(r'^\s*(#{1,6})\s+(.*)$', raw)
        if heading:
            level = len(heading.group(1))
            content = heading.group(2).strip()
            hfmt = self._heading_formats[(k, level)]
            self._insert_inline_markdown(cursor, content, k, base_fmt=hfmt, heading=True)
        else:
            bullet = re.match(r'^(\s*)[-*+]\s+(.*)$', raw)
            if bullet:
                cursor.insertText(bullet.group(1) + '• ', self._formats[k])
                self._insert_inline_markdown(cursor, bullet.group(2), k)
            else:
                quote = re.match(r'^\s*>\s?(.*)$', raw)
                if quote:
                    cursor.insertText('│ ', self._formats[k])
                    self._insert_inline_markdown(cursor, quote.group(1), k)
                else:
                    self._insert_inline_markdown(cursor, raw, k)
        if nl:
            cursor.insertText('\n', self._formats[k])

    def refresh_theme(self):
        self._title_icon.setPixmap(theme.svg_pixmap('spark', theme.LOG_TITLE_ICON, 16))
        self._copy_btn.setIcon(theme.svg_icon('copy', theme.LOG_CLEAR_ICON, 14))
        self._clear_btn.setIcon(theme.svg_icon('trash', theme.LOG_CLEAR_ICON, 14))
        self._only_label.setStyleSheet(
            'color:%s; font-size:8.5pt; background:transparent;' % theme.LOG_SUBTITLE)
        for chip in self._filter_buttons.values():
            chip.refresh_theme()
        self._formats = self._build_formats()
        self._rerender()

    def _on_filter_clicked(self, key):
        btn = self._filter_buttons[key]
        if btn.isChecked():
            for k, other in self._filter_buttons.items():
                if k != key:
                    other.setChecked(False)
            self._filter = key
        else:
            self._filter = None
        self._rerender()

    def _matches(self, rec):
        return self._filter is None or rec[1] == self._filter

    def _append_records(self, records, scroll=True):
        shown = [r for r in records if self._matches(r)]
        if not shown:
            return
        cursor = QTextCursor(self.view.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.beginEditBlock()
        for text, kind, nl in shown:
            self._insert_record(cursor, text, kind, nl)
        cursor.endEditBlock()
        if scroll:
            bar = self.view.verticalScrollBar()
            bar.setValue(bar.maximum())

    def _on_records(self, records):
        self._append_records(list(records))

    def _on_cleared(self):
        self.view.clear()

    def _rerender(self):
        self.view.clear()
        self._append_records(self.hub.records)

    def _on_clear(self):
        self.hub.clear()

    def _on_copy(self):
        """复制当前日志视图内容；受「只看」筛选影响（仅复制筛选后显示的日志）。"""
        text = self.view.toPlainText().rstrip('\n')
        if text.strip():
            QApplication.clipboard().setText(text)
            self._copy_btn.setText('已复制')
        else:
            self._copy_btn.setText('无日志')
        self._copy_reset_timer.start()


class MarkdownBrowser(QTextBrowser):
    """统一外观的 Markdown / 富文本展示区，切换主题时自动重绘。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('MarkdownView')
        self.setOpenExternalLinks(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFont(theme.ui_font(10))
        self._kind = 'markdown'
        self._markdown_text = ''
        self._empty_text = '暂无内容'
        self._rich_body = ''
        self.refresh_theme()

    def refresh_theme(self):
        self.setFont(theme.ui_font(10))
        self.document().setDefaultStyleSheet('a { color:%s; text-decoration:none; }' % theme.LINK)
        self.setStyleSheet(
            'QTextBrowser { background: transparent; border: none; color: %s; }' % theme.TEXT_BODY)
        self._render()

    def set_markdown(self, text, empty_text='暂无内容'):
        self._kind = 'markdown'
        self._markdown_text = text or ''
        self._empty_text = empty_text
        self._render()

    def set_rich_html(self, body_html, empty_text='暂无内容'):
        """设置已经拼接好的 HTML 片段（外层字体/颜色由主题统一包裹）。"""
        self._kind = 'html'
        self._rich_body = body_html or ''
        self._empty_text = empty_text
        self._render()

    def _render(self):
        from ... import translator as _translator
        family = theme.pick_font_family()
        empty = _translator.translate_text(self._empty_text)
        if self._kind == 'html':
            body_html = self._rich_body
            if not body_html or not body_html.strip():
                self.setHtml('<p style="color:%s;">%s</p>' % (theme.MUTED, empty))
                return
            self.setHtml(
                '<body style="font-family:\'%s\'; font-size:10pt; color:%s;">%s</body>'
                % (family, theme.TEXT_BODY, body_html))
            return
        text = _translator.translate_text(self._markdown_text)
        if not text or not text.strip():
            self.setHtml('<p style="color:%s;">%s</p>' % (theme.MUTED, empty))
            return
        body = markdown_to_html(text, theme.md_palette())
        self.setHtml(
            '<body style="font-family:\'%s\'; font-size:10pt; color:%s;">%s</body>'
            % (family, theme.TEXT_BODY, body))