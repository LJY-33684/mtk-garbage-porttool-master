# -*- coding: utf-8 -*-
"""全局主题化悬停提示：拦截 QEvent.ToolTip，按固定悬停延迟显示自绘圆角卡片。"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsDropShadowEffect,
    QLabel,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from . import theme

_SHADOW_X = 14
_SHADOW_TOP = 14
_SHADOW_BOTTOM = 18
_CARD_RADIUS = 10.0


class _TipCard(QWidget):
    """圆角卡片本体：自绘抗锯齿圆角，避免 QSS／原生窗口四角残留方形底色。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(
            0.5, 0.5,
            max(1.0, self.width() - 1.0),
            max(1.0, self.height() - 1.0))
        painter.setPen(QPen(QColor(theme.TOOLTIP_BORDER), 1.0))
        painter.setBrush(QColor(theme.TOOLTIP_BG))
        painter.drawRoundedRect(rect, _CARD_RADIUS, _CARD_RADIUS)
        painter.end()


class HoverTip(QWidget):
    """随主题变化的轻量悬浮提示：圆角卡片 + 细描边 + 柔和阴影。"""

    def __init__(self):
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowTransparentForInput)
        self.source = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(
            _SHADOW_X, _SHADOW_TOP, _SHADOW_X, _SHADOW_BOTTOM)
        outer.setSpacing(0)

        self._card = _TipCard(self)
        outer.addWidget(self._card)

        self._shadow = QGraphicsDropShadowEffect(self._card)
        self._shadow.setBlurRadius(22.0)
        self._shadow.setOffset(0.0, 4.0)
        self._card.setGraphicsEffect(self._shadow)

        inner = QVBoxLayout(self._card)
        inner.setContentsMargins(13, 9, 13, 10)
        inner.setSpacing(2)
        self._title = QLabel('')
        self._title.setTextFormat(Qt.TextFormat.PlainText)
        self._detail = QLabel('')
        self._detail.setTextFormat(Qt.TextFormat.PlainText)
        for child in (self._title, self._detail):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        inner.addWidget(self._title)
        inner.addWidget(self._detail)
        theme.bus.changed.connect(self._on_theme_changed)
        self.refresh_theme()

    def set_text(self, text):
        lines = str(text or '').splitlines()
        title = lines[0].strip() if lines else ''
        detail = '\n'.join(lines[1:]).strip()
        self._title.setText(title)
        self._detail.setText(detail)
        self._detail.setVisible(bool(detail))
        self._card.layout().activate()
        self._card.adjustSize()
        self.adjustSize()

    def _on_theme_changed(self, _resolved=''):
        self.refresh_theme()
        if self.isVisible():
            self._card.update()
            self._card.adjustSize()
            self.adjustSize()

    def refresh_theme(self):
        self._title.setStyleSheet(
            'font-size: 10pt; font-weight: 600; color: %s; background: transparent;'
            % theme.TOOLTIP_TEXT)
        self._detail.setStyleSheet(
            'font-size: 8.5pt; color: %s; background: transparent;'
            % theme.TOOLTIP_MUTED)
        if theme.resolved_mode() == 'dark':
            self._shadow.setColor(QColor(0, 0, 0, 120))
        else:
            self._shadow.setColor(QColor(23, 34, 53, 48))
        self._card.update()

    def place_at(self, cursor_pos):
        self.adjustSize()
        card_w = max(40, self._card.width())
        card_h = max(32, self._card.height())
        screen = QApplication.screenAt(cursor_pos) or QApplication.primaryScreen()
        avail = (screen.availableGeometry() if screen is not None
                 else QRect(0, 0, 1920, 1080))
        card_x = cursor_pos.x() + 14
        card_y = cursor_pos.y() + 20
        if card_x + card_w > avail.right() - 4:
            card_x = cursor_pos.x() - 14 - card_w
        if card_y + card_h > avail.bottom() - 4:
            card_y = cursor_pos.y() - 20 - card_h
        card_x = max(avail.left() + 4, min(card_x, avail.right() - 4 - card_w))
        card_y = max(avail.top() + 4, min(card_y, avail.bottom() - 4 - card_h))
        self.move(card_x - _SHADOW_X, card_y - _SHADOW_TOP)


class _HoverTipManager(QObject):
    """应用级事件过滤器：接管 ToolTip，并用自有计时器保证每次都需悬停等待。"""

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._tip = None
        self._pending_source = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_hover_timeout)
        app.installEventFilter(self)

    def _hover_delay_ms(self):
        """读取系统/Qt 推荐的悬停唤醒延迟；本机 Fusion 为 700ms。"""
        delay = 700
        try:
            style = self._app.style() if self._app is not None else None
            if style is not None:
                value = style.styleHint(QStyle.StyleHint.SH_ToolTip_WakeUpDelay)
                if value and int(value) > 0:
                    delay = int(value)
        except (RuntimeError, TypeError, ValueError):
            pass
        return delay

    @staticmethod
    def _tooltip_owner(widget):
        """从鼠标所在控件向上找到真正设置了 tooltip 的宿主控件。"""
        w = widget
        while isinstance(w, QWidget):
            try:
                if w.toolTip():
                    return w
            except RuntimeError:
                return None
            w = w.parentWidget()
        return None

    def tip(self):
        if self._tip is None:
            self._tip = HoverTip()
        return self._tip

    def _schedule(self, source):
        """开始新的悬停等待；同一宿主内移动不会重置或立即弹出。"""
        tip = self._tip
        if tip is not None and tip.isVisible() and tip.source is source:
            return
        if self._pending_source is source and self._timer.isActive():
            return
        self._timer.stop()
        self._pending_source = None
        self.hide()
        if not isinstance(source, QWidget):
            return
        try:
            if not source.toolTip():
                return
        except RuntimeError:
            return
        self._pending_source = source
        self._timer.start(self._hover_delay_ms())

    def _on_hover_timeout(self):
        source = self._pending_source
        self._pending_source = None
        if not isinstance(source, QWidget):
            return
        try:
            if not source.isVisible():
                return
            text = source.toolTip()
            if not text:
                return
            cursor = QCursor.pos()
            if not source.rect().contains(source.mapFromGlobal(cursor)):
                return
            self.show_tip(source, text, cursor)
        except RuntimeError:
            return

    def show_tip(self, source, text, global_pos):
        self.hide()
        tip = self.tip()
        tip.source = source
        tip.set_text(text)
        tip.place_at(global_pos)
        tip.show()
        tip.raise_()
        try:
            source.destroyed.connect(self._on_source_destroyed)
        except (AttributeError, RuntimeError, TypeError):
            pass

    def _on_source_destroyed(self, *_args):
        tip = self._tip
        if tip is not None:
            tip.source = None
            tip.hide()

    def hide(self, source=None):
        if source is None:
            self._timer.stop()
            self._pending_source = None
        elif self._pending_source is source:
            self._timer.stop()
            self._pending_source = None
        tip = self._tip
        if tip is None:
            return
        if source is not None and tip.source is not source:
            return
        old = tip.source
        if old is not None:
            try:
                old.destroyed.disconnect(self._on_source_destroyed)
            except (AttributeError, RuntimeError, TypeError):
                pass
        tip.source = None
        tip.hide()

    @staticmethod
    def _contains(watched, source):
        if not isinstance(watched, QWidget) or not isinstance(source, QWidget):
            return False
        return watched is source or watched.isAncestorOf(source)

    def eventFilter(self, watched, event):
        etype = event.type()
        if etype == QEvent.Type.Enter:
            if isinstance(watched, QWidget):
                owner = self._tooltip_owner(watched)
                if owner is not None:
                    self._schedule(owner)
            return False
        if etype == QEvent.Type.ToolTip:
            if isinstance(watched, QWidget):
                owner = self._tooltip_owner(watched)
                if owner is not None:
                    tip = self._tip
                    already = (
                        (tip is not None and tip.isVisible() and tip.source is owner)
                        or (self._pending_source is owner and self._timer.isActive())
                    )
                    if not already:
                        self._schedule(owner)
                    return True
            return False
        if etype == QEvent.Type.Leave:
            if isinstance(watched, QWidget):
                self.hide(watched)
            return False
        if etype in (
                QEvent.Type.MouseButtonPress,
                QEvent.Type.MouseButtonDblClick,
                QEvent.Type.Wheel,
                QEvent.Type.KeyPress,
                QEvent.Type.WindowDeactivate,
                QEvent.Type.ApplicationDeactivate):
            self.hide()
            return False
        if etype in (QEvent.Type.Hide, QEvent.Type.Close):
            tip = self._tip
            if isinstance(watched, QWidget):
                if tip is not None and tip.source is not None:
                    if self._contains(watched, tip.source):
                        self.hide()
                if self._pending_source is not None:
                    if self._contains(watched, self._pending_source):
                        self.hide(self._pending_source)
        return False


_manager = None


def install_tooltip_manager(app=None):
    """在 QApplication 上安装一次全局提示过滤器；重复调用安全。"""
    global _manager
    if app is None:
        app = QApplication.instance()
    if app is None:
        return None
    if _manager is not None:
        try:
            if _manager.parent() is app:
                return _manager
        except RuntimeError:
            _manager = None
    _manager = _HoverTipManager(app)
    return _manager


def active_tooltip():
    if _manager is None:
        return None
    try:
        return _manager._tip
    except RuntimeError:
        return None


def hide_active_tooltip():
    if _manager is not None:
        try:
            _manager.hide()
        except RuntimeError:
            pass
