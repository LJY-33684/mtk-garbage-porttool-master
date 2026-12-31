# -*- coding: utf-8 -*-
"""全局液态玻璃右键菜单：接管文本控件的原生菜单并统一光效与圆角外观。"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, QPoint, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QDesktopServices,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QTextBrowser,
    QTextEdit,
    QWidget,
)
from PyQt6.QtCore import QUrl

from . import theme
from .glass_glow import GlassCursorHalo, _get_router

_MENU_RADIUS = 12.0

# Qt 的 createStandardContextMenu() 动作文本跟随 Qt 自身语言（默认英文，且含 & 助记符），
# 这里统一映射为中文，保留原有的 \tCtrl+Z 等快捷键后缀与动作图标/连接。
_STANDARD_ACTION_ZH = {
    'undo': '撤销',
    'redo': '重做',
    'cut': '剪切',
    'copy': '复制',
    'paste': '粘贴',
    'delete': '删除',
    'select all': '全选',
    'copy link location': '复制链接地址',
    'paste and match style': '粘贴并匹配样式',
    'insert unicode control character': '插入 Unicode 控制字符',
}


def _rounded_path(rect: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def _action_label(text: str) -> str:
    """去掉快捷键后缀与 & 助记符，返回用于匹配的纯标签文本。"""
    head = text.split('\t', 1)[0]
    return ' '.join(head.replace('&', '').split()).strip()


def _localize_action(action):
    raw = action.text()
    if raw:
        head, sep, tail = raw.partition('\t')
        zh = _STANDARD_ACTION_ZH.get(_action_label(raw).lower())
        if zh is not None:
            from ... import translator as _translator
            label = _translator.translate_text(zh)
            action.setText(label + (sep + tail if sep else ''))
    submenu = action.menu()
    if submenu is not None:
        _localize_menu_actions(submenu)


def _localize_menu_actions(menu):
    for action in menu.actions():
        if action.isSeparator():
            continue
        _localize_action(action)


class GlassMenu(QMenu):
    """主题化液态玻璃弹出菜单：自绘半透明圆角面板，并接入鼠标柔光与边界折射。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('GlassMenu')
        self.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._halo = GlassCursorHalo(self, intensity=0.86)
        theme.bus.changed.connect(self._on_theme_changed)

    def _on_theme_changed(self, *_args):
        self.update()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._halo.watch()
        # 菜单刚弹出时鼠标可能没有移动事件；按当前真实指针位置主动点亮一次，
        # 保证右键菜单在静止鼠标下也立即呈现玻璃光效。
        QTimer.singleShot(0, self._prime_halo)

    def _prime_halo(self):
        if not self.isVisible():
            return
        router = _get_router()
        if router is None:
            return
        router._pointer_global = QPoint(QCursor.pos())
        router._refresh_from_cursor()

    def _glass_colors(self):
        if theme.resolved_mode() == 'dark':
            top = QColor(*getattr(theme, 'MENU_GLASS_TOP_RGBA', (24, 40, 64, 246)))
            bottom = QColor(*getattr(theme, 'MENU_GLASS_BOTTOM_RGBA', (13, 24, 42, 242)))
            border = QColor(*getattr(theme, 'MENU_BORDER_RGBA', (120, 160, 214, 92)))
            sheen = QColor(*getattr(theme, 'MENU_SHEEN_RGBA', (255, 255, 255, 42)))
        else:
            top = QColor(*getattr(theme, 'MENU_GLASS_TOP_RGBA', (250, 253, 255, 246)))
            bottom = QColor(*getattr(theme, 'MENU_GLASS_BOTTOM_RGBA', (232, 242, 253, 240)))
            border = QColor(*getattr(theme, 'MENU_BORDER_RGBA', (160, 190, 228, 218)))
            sheen = QColor(*getattr(theme, 'MENU_SHEEN_RGBA', (255, 255, 255, 130)))
        return top, bottom, border, sheen

    def paintEvent(self, event):  # noqa: N802
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        if rect.width() > 4 and rect.height() > 4:
            path = _rounded_path(rect, _MENU_RADIUS)
            top, bottom, border, sheen = self._glass_colors()
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            grad = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
            grad.setColorAt(0.0, top)
            grad.setColorAt(1.0, bottom)
            painter.fillPath(path, grad)

            # 顶部柔和镜面光泽，模拟玻璃面板受光的上缘高光
            painter.save()
            painter.setClipPath(path)
            sheen_grad = QLinearGradient(0.0, rect.top(), 0.0, rect.top() + rect.height() * 0.55)
            sheen_grad.setColorAt(0.0, sheen)
            sheen_grad.setColorAt(1.0, QColor(sheen.red(), sheen.green(), sheen.blue(), 0))
            painter.fillRect(QRectF(rect.left(), rect.top(), rect.width(), rect.height() * 0.55), sheen_grad)
            painter.restore()

            painter.setPen(QPen(border, 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
            painter.end()
        super().paintEvent(event)
        if rect.width() > 4 and rect.height() > 4:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            self._halo.paint(painter, _rounded_path(rect, _MENU_RADIUS))
            painter.end()


def _move_actions(source: QMenu, target: QMenu, skip_labels=()):
    """把标准菜单里的动作迁移到 GlassMenu，保留图标、快捷键与信号连接。"""
    skip = {label.lower() for label in skip_labels}
    for action in list(source.actions()):
        source.removeAction(action)
        if action.isSeparator():
            target.addSeparator()
            continue
        if action.menu() is None and _action_label(action.text()).lower() in skip:
            action.deleteLater()
            continue
        action.setParent(target)
        submenu = action.menu()
        if submenu is not None:
            submenu.setParent(target)
        target.addAction(action)


def _resolve_text_target(watched):
    """把滚动区域视口上的右键事件解析到具体文本控件，并返回视口坐标。"""
    if isinstance(watched, (QLineEdit, QTextEdit, QPlainTextEdit, QTextBrowser)):
        return watched, watched, None
    if isinstance(watched, QWidget):
        parent = watched.parentWidget()
        if isinstance(parent, (QTextEdit, QPlainTextEdit, QTextBrowser)):
            try:
                if parent.viewport() is watched:
                    return parent, parent.viewport(), watched
            except RuntimeError:
                return None, None, None
    return None, None, None


def _label_select_all(widget):
    """全选可选文本 QLabel（供 triggered(bool) 安全调用：首个参数不是 widget）。"""
    try:
        widget.setSelection(0, len(widget.text()))
    except (RuntimeError, AttributeError):
        pass


def _label_has_links(lbl):
    try:
        flags = lbl.textInteractionFlags()
    except (RuntimeError, AttributeError):
        return False
    return bool(flags & (
        Qt.TextInteractionFlag.LinksAccessibleByMouse
        | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
    ))


def _ensure_label_hover_cache(lbl):
    """为可链接 QLabel 缓存最近悬停/激活的 href（PyQt6 QLabel 无 linkAt()）。"""
    if getattr(lbl, '_glass_link_cache_hooked', False):
        return
    try:
        lbl.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        def _remember(href, w=lbl):
            try:
                setattr(w, '_glass_hover_href', href or '')
            except RuntimeError:
                pass

        lbl.linkHovered.connect(_remember)
        lbl.linkActivated.connect(_remember)
        lbl._glass_link_cache_hooked = True
    except (RuntimeError, AttributeError):
        pass


def _label_href_at(lbl, pos=None):
    """取可链接 QLabel 在 pos 处的链接：优先 linkAt（若存在），否则用缓存的悬停 href。"""
    href = ''
    if pos is not None:
        fn = getattr(lbl, 'linkAt', None)
        if callable(fn):
            try:
                href = fn(pos) or ''
            except (RuntimeError, TypeError, AttributeError):
                href = ''
    if not href:
        href = getattr(lbl, '_glass_hover_href', '') or ''
    return href


class _GlassContextMenuManager(QObject):
    """应用级事件过滤器：拦截文本控件与可选标签的右键菜单，改用 GlassMenu。"""

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        app.installEventFilter(self)

    def eventFilter(self, watched, event):  # noqa: N802
        etype = event.type()
        if isinstance(watched, QLabel):
            # 链接标签在创建/显示/首次移入时就装好悬停缓存钩子，避免首次右键时
            # linkHovered 已经发过而缓存为空，导致菜单为空或吞掉第一次右键。
            if etype in (
                    QEvent.Type.Polish,
                    QEvent.Type.Show,
                    QEvent.Type.Enter,
                    QEvent.Type.HoverEnter,
                    QEvent.Type.HoverMove,
            ):
                if _label_has_links(watched):
                    _ensure_label_hover_cache(watched)
                    if etype in (QEvent.Type.HoverEnter, QEvent.Type.HoverMove):
                        return False
                return False
        if etype != QEvent.Type.ContextMenu:
            return False
        if not isinstance(watched, QWidget):
            return False
        try:
            if watched.contextMenuPolicy() != Qt.ContextMenuPolicy.DefaultContextMenu:
                return False
        except RuntimeError:
            return False
        try:
            menu = self._build_menu(watched, event)
        except (RuntimeError, AttributeError):
            return False
        if menu is None:
            return False
        if menu.isEmpty():
            menu.deleteLater()
            # 没有可展示的菜单项时不要吞掉右键，交回 Qt 默认处理。
            return False
        try:
            gp = event.globalPos()
        except AttributeError:
            gp = watched.mapToGlobal(event.pos())
        menu.exec(gp)
        menu.deleteLater()
        return True

    def _build_menu(self, watched, event):
        target, receiver, viewport = _resolve_text_target(watched)
        if target is not None:
            return self._build_text_menu(target, receiver, viewport, event)
        if isinstance(watched, QLabel):
            return self._build_label_menu(watched, event)
        return None

    def _build_text_menu(self, target, receiver, viewport, event):
        if viewport is not None:
            viewport_pos = event.pos()
        else:
            pos = event.pos()
            if isinstance(target, (QTextEdit, QPlainTextEdit)):
                vp = target.viewport()
                viewport_pos = vp.mapFrom(target, pos) if vp is not None and vp is not target else pos
            else:
                viewport_pos = pos

        if isinstance(target, QTextEdit):
            self._place_text_cursor(target, viewport_pos)
        elif isinstance(target, QPlainTextEdit):
            self._place_plain_cursor(target, viewport_pos)

        menu = GlassMenu(target)
        has_link_actions = False
        if isinstance(target, QTextBrowser):
            anchor = target.anchorAt(viewport_pos)
            if anchor:
                has_link_actions = True
                open_act = menu.addAction('打开链接')
                open_act.triggered.connect(lambda _=False, url=anchor: QDesktopServices.openUrl(QUrl(url)))
                copy_link = menu.addAction('复制链接地址')
                copy_link.triggered.connect(
                    lambda _=False, url=anchor: QApplication.clipboard().setText(url))
                menu.addSeparator()

        standard = None
        if isinstance(target, (QLineEdit, QTextEdit, QPlainTextEdit)):
            standard = target.createStandardContextMenu()
        if standard is not None:
            _localize_menu_actions(standard)
            _move_actions(
                standard,
                menu,
                skip_labels=('复制链接地址',) if has_link_actions else (),
            )
            standard.deleteLater()
        return menu

    @staticmethod
    def _place_text_cursor(edit, viewport_pos):
        try:
            cursor = edit.cursorForPosition(viewport_pos)
            current = edit.textCursor()
            clicked = cursor.position()
            if current.hasSelection():
                lo, hi = sorted((current.selectionStart(), current.selectionEnd()))
                if lo <= clicked <= hi:
                    return
            edit.setTextCursor(cursor)
        except RuntimeError:
            pass

    @staticmethod
    def _place_plain_cursor(edit, viewport_pos):
        try:
            edit.setTextCursor(edit.cursorForPosition(viewport_pos))
        except RuntimeError:
            pass

    def _build_label_menu(self, lbl, event):
        flags = lbl.textInteractionFlags()
        selectable = bool(flags & (
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        ))
        links = bool(flags & (
            Qt.TextInteractionFlag.LinksAccessibleByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
        ))
        if not selectable and not links:
            return None
        menu = GlassMenu(lbl)
        if links:
            _ensure_label_hover_cache(lbl)
            try:
                pos = event.pos()
                if event.reason() == event.Reason.Keyboard:
                    pos = lbl.rect().center()
            except (AttributeError, RuntimeError):
                pos = None
            href = _label_href_at(lbl, pos)
            if href:
                open_act = menu.addAction('打开链接')
                open_act.triggered.connect(lambda _=False, url=href: QDesktopServices.openUrl(QUrl(url)))
                copy_link = menu.addAction('复制链接地址')
                copy_link.triggered.connect(
                    lambda _=False, url=href: QApplication.clipboard().setText(url))
                menu.addSeparator()
        if selectable:
            selected = lbl.selectedText()
            copy_act = menu.addAction('复制')
            copy_act.setShortcut(QKeySequence.StandardKey.Copy)
            copy_act.setEnabled(bool(selected))
            copy_act.triggered.connect(
                lambda _=False, text=selected: QApplication.clipboard().setText(text))

            all_act = menu.addAction('全选')
            all_act.setShortcut(QKeySequence.StandardKey.SelectAll)
            # triggered(bool) 会带一个 bool 参数：必须显式绑定 widget，不能直接把 lbl 当槽位参数
            all_act.triggered.connect(lambda _checked=False, w=lbl: _label_select_all(w))
        return menu


_manager = None


def install_glass_context_menu(app=None):
    """在 QApplication 上安装全局液态玻璃右键菜单过滤器；重复调用安全。"""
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
    _manager = _GlassContextMenuManager(app)
    return _manager
