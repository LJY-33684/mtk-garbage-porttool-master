# -*- coding: utf-8 -*-
"""液态玻璃侧栏（可复用）。

设计取舍：
- 玻璃底图（渐变、极光色团、高光、波纹、折射描边）只在尺寸/主题变化时渲染一次并缓存为
  QPixmap，平时不跑任何常驻定时器，避免低性能设备上持续重绘造成卡顿；
- 选中覆盖层（玻璃胶囊）使用独立缓存图，切换页面时沿侧栏纵向快速滑动到对应导航项
  （200ms OutCubic），不再由旧导航按钮自行绘制方框；
- 切换瞬间叠加一道斜向流光，动画结束即恢复静态，无空转开销。
"""
from __future__ import annotations

import math

from PyQt6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    pyqtProperty,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QFrame

from . import theme
from .glass_glow import GlassCursorHalo


class LiquidSidebar(QFrame):
    """悬浮液态玻璃侧栏，带移动的选中覆盖层与切换流光。"""

    _PANEL_PAD_L = 8.0
    _PANEL_PAD_T = 10.0
    _PANEL_PAD_R = 7.0
    _PANEL_PAD_B = 10.0
    _PANEL_RADIUS = 22.0
    _OVERLAY_MARGIN = 8
    _PILL_X_INSET = 4.0
    _PILL_Y_INSET = 1.0
    _PILL_H_INSET = 2.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('LiquidSidebar')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self._sheen = 1.0
        self._sheen_dir = 1
        self._active_widget = None
        self._active_y = 0.0
        self._active_h = 0.0
        self._bg_cache = None
        self._bg_key = None
        self._pill_cache = None
        self._pill_key = None

        self._sheen_anim = QPropertyAnimation(self, b'sheen', self)
        self._sheen_anim.setDuration(420)
        self._sheen_anim.setStartValue(0.0)
        self._sheen_anim.setEndValue(1.0)
        self._sheen_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._pill_anim = QPropertyAnimation(self, b'activeY', self)
        self._pill_anim.setDuration(200)
        self._pill_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._halo = GlassCursorHalo(self)

    def _panel_rect(self):
        return QRectF(
            self._PANEL_PAD_L,
            self._PANEL_PAD_T,
            self.width() - self._PANEL_PAD_L - self._PANEL_PAD_R,
            self.height() - self._PANEL_PAD_T - self._PANEL_PAD_B,
        )

    def _panel_path(self):
        path = QPainterPath()
        path.addRoundedRect(self._panel_rect(), self._PANEL_RADIUS, self._PANEL_RADIUS)
        return path

    def _active_pill_rect(self):
        """当前选中玻璃胶囊在侧栏坐标系中的实际绘制矩形（与缓存图落点一致）。"""
        widget = self._active_widget
        if widget is None or self._active_h <= 0:
            return QRectF()
        try:
            pos = widget.mapTo(self, QPoint(0, 0))
        except RuntimeError:
            return QRectF()
        m = self._OVERLAY_MARGIN
        x = int(round(pos.x() - self._PILL_X_INSET - m))
        y = int(round(self._active_y + self._PILL_Y_INSET - m))
        w = float(widget.width())
        h = float(max(1, widget.height() - int(self._PILL_H_INSET)))
        return QRectF(x + m, y + m, w, h)

    # --- 动画属性 ---
    def _get_sheen(self):
        return self._sheen

    def _set_sheen(self, value):
        self._sheen = float(value)
        self.update()

    sheen = pyqtProperty(float, fget=_get_sheen, fset=_set_sheen)

    def _get_active_y(self):
        return self._active_y

    def _set_active_y(self, value):
        self._active_y = float(value)
        self.update()

    activeY = pyqtProperty(float, fget=_get_active_y, fset=_set_active_y)

    # --- 覆盖层控制 ---
    def set_active_widget(self, widget, animated=False, pulse=False, direction=1):
        """设置当前选中的导航项；animated 时覆盖层滑到目标位置并触发一次流光。"""
        if widget is not self._active_widget:
            self._active_widget = widget
            self._pill_cache = None
            self._pill_key = None
        if widget is None:
            self._active_h = 0.0
            self.update()
            return
        self._active_h = float(widget.height())
        target = float(widget.mapTo(self, QPoint(0, 0)).y())
        self._sheen_dir = 1 if direction >= 0 else -1
        if animated and self.isVisible() and target > 0 and abs(target - self._active_y) > 0.5:
            self._pill_anim.stop()
            self._pill_anim.setStartValue(self._active_y)
            self._pill_anim.setEndValue(target)
            self._pill_anim.start()
            self.trigger_sheen()
        else:
            self._pill_anim.stop()
            self._active_y = target
        if pulse:
            self.trigger_sheen()
        self.update()

    def trigger_sheen(self):
        self._sheen_anim.stop()
        self._sheen_anim.setStartValue(0.0)
        self._sheen_anim.setEndValue(1.0)
        self._sheen_anim.start()

    def refresh_theme(self):
        self._bg_cache = None
        self._bg_key = None
        self._pill_cache = None
        self._pill_key = None
        self.update()

    # --- 尺寸变化 / 布局同步 ---
    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._bg_cache = None
        self._bg_key = None
        self._halo.watch()
        self._sync_active_geometry(animated=False)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._bg_cache = None
        self._bg_key = None
        self._pill_cache = None
        self._pill_key = None
        self._sync_active_geometry(animated=False)

    def _sync_active_geometry(self, animated=False):
        if self._active_widget is None:
            return
        self._active_h = float(self._active_widget.height())
        if self._pill_anim.state() == QAbstractAnimation.State.Running:
            # 滑动动画进行中：位置由动画驱动，避免被重绘/布局同步回终点
            return
        target = float(self._active_widget.mapTo(self, QPoint(0, 0)).y())
        if abs(target - self._active_y) > 0.5:
            self._active_y = target
            self.update()

    # --- 缓存绘制 ---
    @staticmethod
    def _new_pixmap(width, height):
        dpr = 1.0
        try:
            from PyQt6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                dpr = float(screen.devicePixelRatio()) or 1.0
        except Exception:
            dpr = 1.0
        pm = QPixmap(max(1, int(round(width * dpr))), max(1, int(round(height * dpr))))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        return pm

    def _ensure_bg_cache(self):
        w, h = self.width(), self.height()
        if w < 24 or h < 24:
            return
        key = (w, h, theme.resolved_mode())
        if self._bg_key == key and self._bg_cache is not None:
            return
        pm = self._new_pixmap(w, h)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._draw_glass_background(p, w, h)
        p.end()
        self._bg_cache = pm
        self._bg_key = key

    def _ensure_overlay_cache(self):
        widget = self._active_widget
        if widget is None or widget.width() <= 0 or widget.height() <= 0:
            return
        w = widget.width()
        h = max(1, widget.height() - int(self._PILL_H_INSET))
        key = (w, h, theme.resolved_mode())
        if self._pill_key == key and self._pill_cache is not None:
            return
        m = self._OVERLAY_MARGIN
        pm = self._new_pixmap(w + 2 * m, h + 2 * m)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._draw_overlay_pill(p, QRectF(m, m, w, h))
        p.end()
        self._pill_cache = pm
        self._pill_key = key

    def _draw_glass_background(self, p, width, height):
        panel = QRectF(
            self._PANEL_PAD_L,
            self._PANEL_PAD_T,
            width - self._PANEL_PAD_L - self._PANEL_PAD_R,
            height - self._PANEL_PAD_T - self._PANEL_PAD_B,
        )
        radius = self._PANEL_RADIUS
        # 外侧柔和阴影（玻璃悬浮感）
        shadow = theme.SIDEBAR_SHADOW_RGBA
        p.setPen(Qt.PenStyle.NoPen)
        for i, alpha_scale in ((3, 0.35), (2, 0.55), (1, 1.0)):
            p.setBrush(QColor(shadow[0], shadow[1], shadow[2], int(shadow[3] * alpha_scale)))
            shadow_rect = panel.adjusted(-i * 0.6, -i * 0.6 + 2.5, i * 0.6, i * 0.6 + 2.5)
            p.drawRoundedRect(shadow_rect, radius + i * 0.5, radius + i * 0.5)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(panel, radius, radius)
        p.save()
        p.setClipPath(clip_path)

        # 半透明玻璃基底
        base = QLinearGradient(panel.topLeft(), panel.bottomRight())
        base.setColorAt(0.0, QColor(*theme.SIDEBAR_GLASS_TOP))
        base.setColorAt(1.0, QColor(*theme.SIDEBAR_GLASS_BOTTOM))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(base))
        p.drawRect(panel)

        # 静态极光色团（只画进缓存一次，不再常驻动画重绘）
        two_pi = math.pi * 2.0
        phase = 0.18
        for item in theme.SIDEBAR_BLOBS:
            r, g, b, alpha, fx, fy, rr, shift = item
            ang = two_pi * (phase + shift)
            cx = panel.left() + panel.width() * (fx + 0.04 * math.sin(ang))
            cy = panel.top() + panel.height() * (fy + 0.03 * math.cos(ang * 0.9))
            rad = max(panel.width(), panel.height()) * rr
            pulse = 0.90 + 0.10 * (0.5 + 0.5 * math.sin(ang * 1.4))
            grad = QRadialGradient(QPointF(cx, cy), rad)
            grad.setColorAt(0.0, QColor(r, g, b, int(alpha * pulse)))
            grad.setColorAt(0.52, QColor(r, g, b, int(alpha * pulse * 0.42)))
            grad.setColorAt(1.0, QColor(r, g, b, 0))
            p.setBrush(QBrush(grad))
            p.drawRect(panel.adjusted(-2, -2, 2, 2))

        # 镜面高光：左上柔光
        spec = QRadialGradient(
            QPointF(panel.left() + panel.width() * 0.22,
                    panel.top() + panel.height() * 0.14),
            panel.height() * 0.72,
        )
        spec_alpha = 86 if theme.resolved_mode() == 'light' else 54
        spec.setColorAt(0.0, QColor(255, 255, 255, spec_alpha))
        spec.setColorAt(0.45, QColor(255, 255, 255, int(spec_alpha * 0.28)))
        spec.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(spec))
        p.drawRect(panel)

        # 细波纹（静态烘焙）
        p.setBrush(Qt.BrushStyle.NoBrush)
        wave_alpha = 16 if theme.resolved_mode() == 'light' else 13
        for k in range(2):
            base_y = panel.top() + panel.height() * (0.28 + 0.24 * k)
            wave_y = base_y + math.sin(two_pi * (phase + k * 0.37)) * 14.0
            wave = QPainterPath()
            wave.moveTo(panel.left() - 8, wave_y)
            wave.cubicTo(
                panel.left() + panel.width() * 0.30,
                wave_y - 18.0 + math.sin(two_pi * (phase + 0.2)) * 8.0,
                panel.left() + panel.width() * 0.68,
                wave_y + 18.0 + math.cos(two_pi * (phase + 0.45)) * 8.0,
                panel.right() + 8, wave_y - 4.0,
            )
            p.setPen(QPen(QColor(255, 255, 255, wave_alpha), 1.0))
            p.drawPath(wave)

        p.restore()

        # 玻璃边缘：外缘折射高光 + 内缘细描边
        border = theme.SIDEBAR_BORDER_RGBA
        border_grad = QLinearGradient(panel.topLeft(), panel.bottomRight())
        border_grad.setColorAt(0.0, QColor(255, 255, 255, min(255, border[3] + 74)))
        border_grad.setColorAt(0.42, QColor(*border))
        border_grad.setColorAt(0.78, QColor(*border))
        border_grad.setColorAt(1.0, QColor(255, 255, 255, max(0, border[3] - 14)))
        p.setPen(QPen(QBrush(border_grad), 1.15))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(panel.adjusted(0.55, 0.55, -0.55, -0.55), radius - 0.5, radius - 0.5)

        inner = panel.adjusted(4.0, 4.0, -4.0, -4.0)
        inner_alpha = 30 if theme.resolved_mode() == 'light' else 16
        p.setPen(QPen(QColor(255, 255, 255, inner_alpha), 1.0))
        p.drawRoundedRect(inner, radius - 4.5, radius - 4.5)

    def _draw_overlay_pill(self, p, pill):
        """在缓存图上绘制玻璃选中胶囊（阴影 + 渐变 + 折射色 + 高光 + 左侧指示条）。"""
        radius = 12.0

        # 滑块阴影（贴近玻璃的层次）
        sh = theme.ACTIVE_PILL_SHADOW_RGBA
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(sh[0], sh[1], sh[2], int(sh[3] * 0.55)))
        p.drawRoundedRect(pill.adjusted(-1.2, -0.2, 1.2, 2.8), 13.5, 13.5)
        p.setBrush(QColor(sh[0], sh[1], sh[2], sh[3]))
        p.drawRoundedRect(pill.adjusted(0, 0.5, 0, 2.0), 12.5, 12.5)

        # 玻璃胶囊填充
        fill = QLinearGradient(pill.topLeft(), pill.bottomLeft())
        fill.setColorAt(0.0, QColor(*theme.ACTIVE_PILL_TOP_RGBA))
        fill.setColorAt(0.55, QColor(*theme.ACTIVE_PILL_BOTTOM_RGBA))
        fill.setColorAt(1.0, QColor(*theme.ACTIVE_PILL_TOP_RGBA))
        p.setBrush(QBrush(fill))
        p.drawRoundedRect(pill, radius, radius)

        # 左侧淡蓝折射色（对应手机液态玻璃的色散感）
        tint = QColor(theme.ACCENT)
        tint.setAlpha(26 if theme.resolved_mode() == 'light' else 34)
        tint_grad = QLinearGradient(pill.left(), 0, pill.right(), 0)
        tint_grad.setColorAt(0.0, tint)
        tint_grad.setColorAt(0.55, QColor(tint.red(), tint.green(), tint.blue(), int(tint.alpha() * 0.35)))
        tint_grad.setColorAt(1.0, QColor(tint.red(), tint.green(), tint.blue(), 0))
        p.setBrush(QBrush(tint_grad))
        p.drawRoundedRect(pill, radius, radius)

        # 胶囊边框与顶部高光
        pb = theme.ACTIVE_PILL_BORDER_RGBA
        p.setPen(QPen(QColor(*pb), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(pill.adjusted(0.5, 0.5, -0.5, -0.5), 11.5, 11.5)
        top_highlight = QLinearGradient(pill.left(), pill.top(), pill.right(), pill.top())
        top_highlight.setColorAt(0.0, QColor(255, 255, 255, 0))
        top_highlight.setColorAt(0.40, QColor(255, 255, 255, 120 if theme.resolved_mode() == 'light' else 64))
        top_highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(QPen(QBrush(top_highlight), 1.1))
        p.drawLine(QPointF(pill.left() + 13, pill.top() + 1.15),
                   QPointF(pill.right() - 13, pill.top() + 1.15))

        # 左侧强调指示条
        bar = QRectF(pill.left() + 3.2, pill.center().y() - 11.0, 3.2, 22.0)
        bar_grad = QLinearGradient(bar.topLeft(), bar.bottomLeft())
        bar_grad.setColorAt(0.0, QColor(theme.ACCENT).lighter(130))
        bar_grad.setColorAt(1.0, QColor(theme.ACCENT))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bar_grad))
        p.drawRoundedRect(bar, 1.6, 1.6)

    def _draw_sheen(self, p):
        s = self._sheen
        if not (0.001 < s < 0.999):
            return
        panel = QRectF(
            self._PANEL_PAD_L,
            self._PANEL_PAD_T,
            self.width() - self._PANEL_PAD_L - self._PANEL_PAD_R,
            self.height() - self._PANEL_PAD_T - self._PANEL_PAD_B,
        )
        clip = QPainterPath()
        clip.addRoundedRect(panel, self._PANEL_RADIUS, self._PANEL_RADIUS)
        p.save()
        p.setClipPath(clip)
        t = s if self._sheen_dir >= 0 else 1.0 - s
        intensity = math.sin(math.pi * s)
        band_w = panel.width() * 0.58
        center_x = panel.left() - band_w * 0.35 + t * (panel.width() + band_w * 0.7)
        sheen_grad = QLinearGradient(center_x, panel.top(),
                                     center_x + band_w * 0.45, panel.bottom())
        peak = int(theme.SIDEBAR_SHEEN_ALPHA * intensity)
        sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 0))
        sheen_grad.setColorAt(0.38, QColor(255, 255, 255, int(peak * 0.38)))
        sheen_grad.setColorAt(0.50, QColor(255, 255, 255, peak))
        sheen_grad.setColorAt(0.62, QColor(210, 233, 255, int(peak * 0.32)))
        sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(sheen_grad))
        p.drawRect(panel)
        p.restore()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        self._ensure_bg_cache()
        if self._bg_cache is not None:
            p.drawPixmap(0, 0, self._bg_cache)

        widget = self._active_widget
        if widget is not None and self._active_h > 0:
            self._ensure_overlay_cache()
            if self._pill_cache is not None:
                pos = widget.mapTo(self, QPoint(0, 0))
                m = self._OVERLAY_MARGIN
                x = int(round(pos.x() - self._PILL_X_INSET - m))
                y = int(round(self._active_y + self._PILL_Y_INSET - m))
                p.drawPixmap(x, y, self._pill_cache)

        self._draw_sheen(p)
        self._halo.paint(p, self._panel_path())
        # 侧栏面板是大玻璃底，选中胶囊是叠在其上的大玻璃胶囊：
        # 光斑与边界高光都需要落在胶囊自身的轮廓上，否则胶囊边界始终发暗、
        # 菲涅尔亮边只出现在远离指针的侧栏外框上。
        pill = self._active_pill_rect()
        if not pill.isNull() and pill.width() > 4 and pill.height() > 4:
            pill_path = QPainterPath()
            pill_path.addRoundedRect(pill, 12.0, 12.0)
            self._halo.paint_rim(p, pill_path)
        p.end()