# -*- coding: utf-8 -*-
"""作者与贡献者入口卡片与详情弹窗。"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QRectF, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...translator import translate_text as _tr
from . import theme
from .contributors import (
    AI_COLLABORATORS,
    AUTHOR_LOGIN,
    AUTHOR_PROFILE,
    AUTHOR_ROLE,
)
from .glass_glow import GlassCursorHalo
from .hover_tip import hide_active_tooltip
from .widgets import Badge, _rounded_path, label, make_button

_ASSETS_DIR = Path(__file__).resolve().parents[2] / 'assets'

FOOTER_INVITE_TEXT = '欢迎向仓库提交 PR 或联系作者反馈意见，有机会加入贡献者名单～'


def circular_avatar_pixmap(login, data, size=56, dpr=2.0):
    """把头像字节裁成圆形高分屏像素图；无图时绘制首字母占位头像。"""
    side = max(8, int(round(size * dpr)))
    canvas = QPixmap(side, side)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    rect = QRectF(1.5, 1.5, side - 3.0, side - 3.0)
    clip = QPainterPath()
    clip.addEllipse(rect)
    painter.save()
    painter.setClipPath(clip)

    image = QPixmap()
    loaded = bool(data) and image.loadFromData(data) and not image.isNull()
    if loaded:
        scaled = image.scaled(
            side, side,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (scaled.width() - side) // 2
        y = (scaled.height() - side) // 2
        painter.drawPixmap(-x, -y, scaled)
    else:
        painter.fillRect(0, 0, side, side, QColor(theme.ACCENT_SOFT))
        font = QFont(theme.pick_font_family())
        font.setPixelSize(max(10, int(side * 0.4)))
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(theme.ACCENT_TEXT))
        initial = (str(login or '?')[:1] or '?').upper()
        painter.drawText(QRectF(0, 0, side, side),
                         Qt.AlignmentFlag.AlignCenter, initial)
    painter.restore()

    pen = QPen(QColor(theme.BORDER_STRONG))
    pen.setWidthF(max(1.4, 1.1 * dpr))
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(rect)
    painter.end()
    canvas.setDevicePixelRatio(dpr)
    return canvas


def circular_ai_logo_pixmap(icon_name, fallback_text='AI', size=46, dpr=2.0):
    """把内置 AI 模型 SVG 标识裁成圆形高分屏头像；缺图时退回字母占位。"""
    side = max(8, int(round(size * dpr)))
    canvas = QPixmap(side, side)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    rect = QRectF(1.5, 1.5, side - 3.0, side - 3.0)
    clip = QPainterPath()
    clip.addEllipse(rect)
    painter.save()
    painter.setClipPath(clip)

    asset_path = _ASSETS_DIR / 'ai' / str(icon_name or '')
    drawn = False
    if asset_path.suffix.lower() == '.png':
        # 位图标识（如豆包 C 端官方形象）：等比缩放居中绘制
        pm = QPixmap(str(asset_path))
        if not pm.isNull():
            scaled = pm.scaled(
                side, side,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap((side - scaled.width()) // 2,
                               (side - scaled.height()) // 2, scaled)
            drawn = True
    else:
        renderer = QSvgRenderer(str(asset_path))
        if renderer.isValid():
            renderer.render(painter, QRectF(0, 0, side, side))
            drawn = True
    if not drawn:
        painter.fillRect(0, 0, side, side, QColor(theme.ACCENT_SOFT))
        font = QFont(theme.pick_font_family())
        font.setPixelSize(max(10, int(side * 0.34)))
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(theme.ACCENT_TEXT))
        painter.drawText(QRectF(0, 0, side, side),
                         Qt.AlignmentFlag.AlignCenter,
                         str(fallback_text or 'AI')[:1].upper())
    painter.restore()

    pen = QPen(QColor(theme.BORDER_STRONG))
    pen.setWidthF(max(1.4, 1.1 * dpr))
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(rect)
    painter.end()
    canvas.setDevicePixelRatio(dpr)
    return canvas


class _RowKeyboardFocusMixin:
    """可点击条目行：仅键盘 Tab 聚焦时显示焦点边框，鼠标点击/外跳不残留选中框。"""

    _KB_FOCUS_REASONS = (
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
    )

    def _set_kb_focus(self, active):
        active = bool(active)
        try:
            if bool(self.property('keyboardFocus')) == active:
                return
            self.setProperty('keyboardFocus', active)
            style = self.style()
            if style is not None:
                style.unpolish(self)
                style.polish(self)
            self.update()
        except RuntimeError:
            pass

    def focusInEvent(self, event):  # noqa: N802
        self._set_kb_focus(event.reason() in self._KB_FOCUS_REASONS)
        super().focusInEvent(event)

    def focusOutEvent(self, event):  # noqa: N802
        self._set_kb_focus(False)
        super().focusOutEvent(event)

    def mousePressEvent(self, event):  # noqa: N802
        super().mousePressEvent(event)
        self.clearFocus()


class PersonRow(_RowKeyboardFocusMixin, QFrame):
    """可点击的人物行：圆形头像 + 用户名 + 角色胶囊，单击打开主页。"""

    def __init__(self, person, avatar_size=54, parent=None):
        super().__init__(parent)
        self.person = dict(person or {})
        self._avatar_size = avatar_size
        self.setObjectName('ContributorRow')
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        login = self.person.get('login', '')
        role = self.person.get('role', '') or ('项目作者' if self.person.get('is_author') else '贡献者')
        # 角色会被拼进 tooltip/无障碍名称，先单独翻译，避免非模板整句漏翻
        role_text = _tr(role)
        self._tip_title = login
        self._tip_detail = '%s · 点击访问 GitHub 主页' % role_text
        self.setToolTip('%s\n%s' % (self._tip_title, self._tip_detail))
        self.setAccessibleName('%s - %s' % (login, role_text))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(14)

        self._avatar = QLabel()
        self._avatar.setFixedSize(avatar_size, avatar_size)
        self._avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._avatar.setStyleSheet('background: transparent; border: none;')
        layout.addWidget(self._avatar, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(5)
        self._name = QLabel(login)
        self._name.setStyleSheet('background: transparent;')
        text_col.addWidget(self._name)
        self._badge = Badge(role, 'info')
        text_col.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(text_col, 1)

        self._arrow = QLabel()
        self._arrow.setFixedSize(22, 22)
        self._arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._arrow.setStyleSheet('background: transparent; border: none;')
        layout.addWidget(self._arrow, 0, Qt.AlignmentFlag.AlignVCenter)

        for child in (self._avatar, self._name, self._badge, self._arrow):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._halo = GlassCursorHalo(self, intensity=0.90)
        self.refresh_theme()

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
        self._avatar.setPixmap(circular_avatar_pixmap(
            self.person.get('login', ''), self.person.get('avatar'),
            self._avatar_size, 2.0))
        self._name.setStyleSheet(
            'font-size: 11.5pt; font-weight: 600; color: %s; background: transparent;'
            % theme.TEXT)
        self._arrow.setPixmap(theme.svg_pixmap('external', theme.MUTED, 16))

    def open_profile(self):
        self.clearFocus()
        profile = self.person.get('profile') or ''
        if profile.lower().startswith(('http://', 'https://')):
            QDesktopServices.openUrl(QUrl(profile))

    def mouseReleaseEvent(self, event):
        if (event.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(event.position().toPoint())):
            hide_active_tooltip()
            self.open_profile()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            hide_active_tooltip()
            self.open_profile()
            event.accept()
            return
        super().keyPressEvent(event)


class AiModelRow(_RowKeyboardFocusMixin, QFrame):
    """可点击的协作 AI 行：圆形模型标识 + 名称 + 所属公司小字，单击打开官网。"""

    def __init__(self, model, avatar_size=46, parent=None):
        super().__init__(parent)
        self.model = dict(model or {})
        self._avatar_size = avatar_size
        self.setObjectName('ContributorRow')
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        name = self.model.get('name', '')
        company = self.model.get('company', '')
        url = self.model.get('url', '')
        host = url.split('://', 1)[-1].rstrip('/') if url else ''
        name_text = _tr(name)
        company_text = _tr(company)
        self._tip_title = '%s · %s' % (name_text, company_text)
        self._tip_detail = ('点击访问官网 %s' % host) if host else '点击访问官网'
        self.setToolTip('%s\n%s' % (self._tip_title, self._tip_detail))
        self.setAccessibleName('%s - %s - 协作AI' % (name_text, company_text))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 14, 6)
        layout.setSpacing(14)

        self._avatar = QLabel()
        self._avatar.setFixedSize(avatar_size, avatar_size)
        self._avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._avatar.setStyleSheet('background: transparent; border: none;')
        layout.addWidget(self._avatar, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(5)
        self._name = QLabel(name)
        self._name.setStyleSheet('background: transparent;')
        text_col.addWidget(self._name)
        self._company = Badge(company, 'info')
        text_col.addWidget(self._company, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(text_col, 1)

        self._arrow = QLabel()
        self._arrow.setFixedSize(22, 22)
        self._arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._arrow.setStyleSheet('background: transparent; border: none;')
        layout.addWidget(self._arrow, 0, Qt.AlignmentFlag.AlignVCenter)

        for child in (self._avatar, self._name, self._company, self._arrow):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._halo = GlassCursorHalo(self, intensity=0.90)
        self.refresh_theme()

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
        self._avatar.setPixmap(circular_ai_logo_pixmap(
            self.model.get('icon', ''), self.model.get('name', ''),
            self._avatar_size, 2.0))
        self._name.setStyleSheet(
            'font-size: 11.5pt; font-weight: 600; color: %s; background: transparent;'
            % theme.TEXT)
        self._arrow.setPixmap(theme.svg_pixmap('external', theme.MUTED, 16))

    def open_site(self):
        self.clearFocus()
        url = self.model.get('url') or ''
        if url.lower().startswith(('http://', 'https://')):
            QDesktopServices.openUrl(QUrl(url))

    def mouseReleaseEvent(self, event):
        if (event.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(event.position().toPoint())):
            hide_active_tooltip()
            self.open_site()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            hide_active_tooltip()
            self.open_site()
            event.accept()
            return
        super().keyPressEvent(event)


class ContributorsEntryCard(_RowKeyboardFocusMixin, QFrame):
    """关于页「作者与贡献者」入口卡片，整行可点击。"""

    clicked = pyqtSignal()

    def __init__(self, subtitle='', parent=None):
        super().__init__(parent)
        self.setObjectName('ContributorsEntry')
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._tip_title = '作者与贡献者'
        self._tip_detail = '查看作者、贡献者与协作 AI 及相关主页'
        self.setToolTip('%s\n%s' % (self._tip_title, self._tip_detail))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 14, 16, 14)
        layout.setSpacing(14)

        self._icon_box = QLabel()
        self._icon_box.setFixedSize(40, 40)
        self._icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon_box, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(3)
        self._title = label('作者与贡献者', 'CardTitle')
        self._subtitle = label(subtitle, 'CardHint', wrap=True)
        text_col.addWidget(self._title)
        text_col.addWidget(self._subtitle)
        layout.addLayout(text_col, 1)

        self._arrow = QLabel()
        self._arrow.setFixedSize(22, 22)
        self._arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._arrow, 0, Qt.AlignmentFlag.AlignVCenter)

        for child in (self._icon_box, self._title, self._subtitle, self._arrow):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._halo = GlassCursorHalo(self, intensity=0.90)
        self.refresh_theme()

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

    def set_subtitle(self, text):
        self._subtitle.setText(text)

    def refresh_theme(self):
        self._icon_box.setPixmap(theme.svg_pixmap('users', theme.ACCENT, 21))
        self._icon_box.setStyleSheet(
            'background: %s; border: none; border-radius: 11px;' % theme.ACCENT_SOFT)
        self._arrow.setPixmap(theme.svg_pixmap('chevron_right', theme.MUTED, 18))

    def _activate(self):
        self.clearFocus()
        self.clicked.emit()

    def mouseReleaseEvent(self, event):
        if (event.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(event.position().toPoint())):
            hide_active_tooltip()
            self._activate()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            hide_active_tooltip()
            self._activate()
            event.accept()
            return
        super().keyPressEvent(event)


class ContributorsDialog(QDialog):
    """作者与贡献者列表弹窗：头像在左、名称在右，单击任意一行打开主页。"""

    def __init__(self, data=None, loading=False, parent=None):
        super().__init__(parent)
        self._data = {}
        self._loading = bool(loading)
        self._rows = []
        self.setWindowTitle('作者与贡献者')
        self.setModal(True)
        self.setMinimumSize(540, 500)
        self.resize(620, 700)
        self.setSizeGripEnabled(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 14)
        root.setSpacing(10)

        self._title = QLabel('作者与贡献者')
        root.addWidget(self._title)
        self._subtitle = label(
            '感谢以下作者、贡献者与协作 AI 为本项目提供的帮助与支持；点击任意一行可访问对应主页或官网。',
            'InfoText', wrap=True)
        root.addWidget(self._subtitle)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._container = QWidget()
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 2, 6, 2)
        self._list_layout.setSpacing(9)
        self._scroll.setWidget(self._container)
        root.addWidget(self._scroll, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 0)
        footer.setSpacing(10)
        self._status = QLabel('')
        self._status.setWordWrap(True)
        footer.addWidget(self._status, 1)
        close_btn = make_button('关闭', 'primary')
        close_btn.setMinimumWidth(92)
        close_btn.setDefault(True)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(footer)

        self.refresh_theme()
        theme.bus.changed.connect(self._on_theme_changed)
        self.set_data(data, loading=loading)

    # ------------------------------------------------------------------
    # 数据刷新
    # ------------------------------------------------------------------
    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            else:
                child = item.layout()
                if child is not None:
                    ContributorsDialog._clear_layout(child)

    def _section_header(self, title, count=None, unit='人'):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(2, 4, 2, 0)
        layout.setSpacing(8)
        layout.addWidget(label(title, 'FieldLabel'))
        if count is not None:
            layout.addStretch(1)
            layout.addWidget(label('%d %s' % (count, _tr(unit)), 'InfoText'))
        return row

    def set_data(self, data, loading=None):
        if loading is not None:
            self._loading = bool(loading)
        self._data = dict(data or {})
        hide_active_tooltip()
        self._rows = []
        self._clear_layout(self._list_layout)

        author = self._data.get('author') or {
            'login': AUTHOR_LOGIN,
            'role': AUTHOR_ROLE,
            'profile': AUTHOR_PROFILE,
            'avatar': None,
            'is_author': True,
        }
        contributors = list(self._data.get('contributors') or [])

        self._list_layout.addWidget(self._section_header('作者'))
        author_row = PersonRow(author, avatar_size=58)
        self._rows.append(author_row)
        self._list_layout.addWidget(author_row)

        self._list_layout.addWidget(self._section_header('贡献者', len(contributors)))
        if contributors:
            for person in contributors:
                row = PersonRow(person, avatar_size=52)
                self._rows.append(row)
                self._list_layout.addWidget(row)
        else:
            self._list_layout.addWidget(label('暂无贡献者信息', 'InfoText'))

        self._list_layout.addWidget(
            self._section_header('协作 AI', len(AI_COLLABORATORS), '个'))
        for model in AI_COLLABORATORS:
            row = AiModelRow(model, avatar_size=46)
            self._rows.append(row)
            self._list_layout.addWidget(row)
        self._list_layout.addWidget(label(
            '图标与商标归各自公司所有，仅用于产品识别。', 'InfoText', wrap=True))
        self._list_layout.addStretch(1)
        self._update_status()

    def set_loading(self, loading):
        self._loading = bool(loading)
        self._update_status()

    def _update_status(self):
        if self._loading:
            self._status.setText('正在联网获取最新贡献者与头像…')
        else:
            self._status.setText(FOOTER_INVITE_TEXT)

    # ------------------------------------------------------------------
    # 主题
    # ------------------------------------------------------------------
    def refresh_theme(self):
        self._title.setStyleSheet(
            'font-size: 18pt; font-weight: 700; color: %s; background: transparent;'
            % theme.TEXT)
        self._status.setStyleSheet(
            'font-size: 8.5pt; color: %s; background: transparent;' % theme.MUTED)
        for row in getattr(self, '_rows', []):
            try:
                row.refresh_theme()
            except RuntimeError:
                pass

    def _on_theme_changed(self, _resolved=''):
        self.refresh_theme()

    def hideEvent(self, event):
        hide_active_tooltip()
        super().hideEvent(event)