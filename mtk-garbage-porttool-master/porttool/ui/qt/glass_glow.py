# -*- coding: utf-8 -*-
"""液态玻璃表面的鼠标跟随柔光与边缘折射高光。

设计取舍：
- 所有玻璃控件共用同一个光斑半径与亮度，避免不同控件上光斑大小不一；
- 光斑仍画在各玻璃控件自己的 paintEvent 内并裁剪到各自玻璃路径，不另建顶层窗口；
  但指针落在任一玻璃控件上时，半径覆盖范围内的相邻玻璃元素也会按同一光源位置受光，
  形成参考图那种光斑跨过相邻元素的效果；
- 样式为参考图那种无环带的液态玻璃聚光：宽幅白/冷蓝高光从指针处向外平滑衰减，
  再叠一小块略偏左上的镜面亮核；玻璃边框叠加随指针靠近而增强的菲涅尔式边缘反射；
- 调度由应用级路由器统一分发事件：不依赖单个控件的 Enter/Leave 是否齐全，
  鼠标到非玻璃区域时所有玻璃立即淡出，窗口失活/遮罩时抑制重显以防卡住；
- 静止时无定时器与轮询；仅在移动/淡入淡出时刷新旧、新光斑所在的小矩形。
"""
from __future__ import annotations

from PyQt6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    pyqtProperty,
)
from PyQt6.QtGui import QBrush, QColor, QCursor, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QAbstractScrollArea, QApplication, QMenu, QWidget

from . import theme

# 全部液态玻璃控件统一使用同一光斑半径（逻辑像素），不再按控件各自缩小/放大
HALO_RADIUS = 84.0


def paint_glass_halo(painter, center, radius, clip_path, opacity=1.0, offset=None):
    """在 clip_path 内绘制以 center 为中心的液态玻璃柔光（无锐利环带）。"""
    opacity = max(0.0, min(1.0, float(opacity)))
    radius = float(radius)
    if opacity <= 0.001 or radius <= 1.0 or clip_path.isEmpty():
        return
    c = QPointF(center)
    if offset is not None:
        c = QPointF(c.x() + offset.x(), c.y() + offset.y())

    try:
        core = QColor(*theme.GLASS_HALO_CORE_RGBA)
        bloom = QColor(*theme.GLASS_HALO_BLOOM_RGBA)
        tail = QColor(*theme.GLASS_HALO_TAIL_RGBA)
    except AttributeError:
        return

    def _alpha(color, factor):
        col = QColor(color)
        col.setAlpha(max(0, min(255, int(round(color.alpha() * factor)))))
        return col

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setOpacity(painter.opacity() * opacity)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setClipPath(clip_path)

    # 正圆主光斑：中心亮、向外快速连续衰减；中段不再维持接近同亮度的平台，
    # 中心到约半个半径内亮度明显下降，外圈保留很低的柔光尾巴后平滑归零，
    # 这样既有明显的衰减层次，也不会形成边缘生硬的圆盘，同时仍能柔化照亮邻近元素。
    body = QRadialGradient(c, radius)
    body.setColorAt(0.00, _alpha(core, 1.00))
    body.setColorAt(0.09, _alpha(core, 0.88))
    body.setColorAt(0.20, _alpha(core, 0.66))
    body.setColorAt(0.32, _alpha(bloom, 0.46))
    body.setColorAt(0.46, _alpha(bloom, 0.30))
    body.setColorAt(0.58, _alpha(bloom, 0.22))
    body.setColorAt(0.70, _alpha(bloom, 0.15))
    body.setColorAt(0.82, _alpha(tail, 0.25))
    body.setColorAt(0.91, _alpha(tail, 0.10))
    body.setColorAt(1.00, _alpha(tail, 0.00))
    painter.setBrush(body)
    painter.drawEllipse(c, radius, radius)

    # 镜面亮核：略偏左上，叠在柔光上形成液态玻璃的聚光感
    spec_c = QPointF(c.x() - radius * 0.14, c.y() - radius * 0.18)
    spec = QRadialGradient(spec_c, radius * 0.50)
    spec.setColorAt(0.00, _alpha(core, 0.58))
    spec.setColorAt(0.34, _alpha(core, 0.30))
    spec.setColorAt(0.68, _alpha(core, 0.08))
    spec.setColorAt(1.00, _alpha(core, 0.00))
    painter.setBrush(spec)
    painter.drawEllipse(spec_c, radius * 0.50, radius * 0.50)

    painter.restore()


def paint_glass_rim(painter, center, radius, clip_path, opacity=1.0, offset=None):
    """在玻璃边界内侧绘制随指针位置变化的折射/菲涅尔反射亮边。

    光穿过玻璃与空气的介质边界时，靠近光源的那一段边界会变亮；指针越靠近玻璃
    内边缘，径向渐变在边界处的 alpha 越高，边缘高光越明显。
    """
    opacity = max(0.0, min(1.0, float(opacity)))
    radius = float(radius)
    if opacity <= 0.001 or radius <= 1.0 or clip_path.isEmpty():
        return
    c = QPointF(center)
    if offset is not None:
        c = QPointF(c.x() + offset.x(), c.y() + offset.y())
    try:
        rim = QColor(*theme.GLASS_HALO_RIM_RGBA)
        bloom = QColor(*theme.GLASS_HALO_BLOOM_RGBA)
    except AttributeError:
        return

    def _alpha(color, factor):
        col = QColor(color)
        col.setAlpha(max(0, min(255, int(round(color.alpha() * factor)))))
        return col

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setOpacity(painter.opacity() * opacity)
    painter.setClipPath(clip_path)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    # 内侧柔光带：模拟湿润玻璃边缘的散射，只露出路径内侧半宽
    soft = QRadialGradient(c, radius * 1.02)
    soft.setColorAt(0.00, _alpha(rim, 0.42))
    soft.setColorAt(0.40, _alpha(rim, 0.26))
    soft.setColorAt(0.72, _alpha(bloom, 0.14))
    soft.setColorAt(0.92, _alpha(bloom, 0.035))
    soft.setColorAt(1.00, _alpha(bloom, 0.0))
    soft_pen = QPen(QBrush(soft), 6.0)
    soft_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.strokePath(clip_path, soft_pen)

    # 清晰亮边：紧贴介质边界，指针靠近边框时这一段会明显变亮
    crisp = QRadialGradient(c, radius * 0.98)
    crisp.setColorAt(0.00, _alpha(rim, 0.96))
    crisp.setColorAt(0.45, _alpha(rim, 0.68))
    crisp.setColorAt(0.75, _alpha(bloom, 0.36))
    crisp.setColorAt(0.93, _alpha(bloom, 0.08))
    crisp.setColorAt(1.00, _alpha(bloom, 0.0))
    crisp_pen = QPen(QBrush(crisp), 1.65)
    crisp_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.strokePath(clip_path, crisp_pen)
    painter.restore()


def _event_global_pos(event):
    try:
        gp = event.globalPosition()
        if gp is not None:
            return gp.toPoint()
    except AttributeError:
        pass
    return QCursor.pos()


def _hit_in_top_widget(top, global_pos):
    """在指定的顶层控件内做命中测试；不在矩形内时返回 None。"""
    if top is None:
        return None
    try:
        if not top.isVisible() or top.isMinimized():
            return None
        local = top.mapFromGlobal(global_pos)
        if not top.rect().contains(local):
            return None
        child = top.childAt(local)
        return child if child is not None else top
    except RuntimeError:
        return None


def _widget_at(global_pos):
    """本应用内的顶层命中测试：按窗口矩形定位后再取最深层子控件。

    有些平台/无交互会话里原生 widgetAt() 会返回空；这里改用顶层窗口与子控件的
    几何关系判断，结果与鼠标事件接收者一致，且不受外部遮罩影响。
    优先检查活动弹出层（右键菜单 / 下拉框）、可见 QMenu、活动模态窗与活动窗口，
    避免 topLevelWidgets() 顺序不稳定时把菜单下方的父窗口误当成命中对象。
    """
    app = QApplication.instance()
    if app is None:
        return None
    # 1) 活动弹出层（右键菜单、下拉弹窗等）始终位于最上层
    try:
        hit = _hit_in_top_widget(app.activePopupWidget(), global_pos)
        if hit is not None:
            return hit
    except RuntimeError:
        pass
    # 2) 所有可见 QMenu（某些平台 activePopupWidget 可能为空）
    try:
        for top in app.topLevelWidgets():
            if isinstance(top, QMenu):
                hit = _hit_in_top_widget(top, global_pos)
                if hit is not None:
                    return hit
    except RuntimeError:
        pass
    # 3) 活动模态窗 / 活动主窗口
    for getter in ('activeModalWidget', 'activeWindow'):
        try:
            top = getattr(app, getter)()
        except RuntimeError:
            top = None
        hit = _hit_in_top_widget(top, global_pos)
        if hit is not None:
            return hit
    # 4) 退路：仍按顶层窗口矩形匹配
    try:
        windows = app.topLevelWidgets()
    except Exception:
        return None
    for top in reversed(windows):
        hit = _hit_in_top_widget(top, global_pos)
        if hit is not None:
            return hit
    return None


class _GlassGlowRouter(QObject):
    """应用级鼠标路由：统一分发指针活动，消除单个控件漏收 Leave 导致的卡住。"""

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._halos = []
        self._scroll_bars = []
        self._pointer_global = None
        self._cursor_sync_pending = False
        app.installEventFilter(self)

    def add(self, halo):
        if halo not in self._halos:
            self._halos.append(halo)

    def _hook_scroll_ancestors(self, obj):
        """连接指针所在控件祖先链上的滚动条，滚动时按静止光标重投影光斑。"""
        if not isinstance(obj, QWidget):
            return
        w = obj
        while w is not None:
            if isinstance(w, QAbstractScrollArea):
                for bar in (w.verticalScrollBar(), w.horizontalScrollBar()):
                    if bar is None:
                        continue
                    try:
                        if bar not in self._scroll_bars:
                            bar.valueChanged.connect(self._on_scroll_value_changed)
                            self._scroll_bars.append(bar)
                    except RuntimeError:
                        continue
            try:
                w = w.parentWidget()
            except RuntimeError:
                break

    def _on_scroll_value_changed(self, _value=0):
        # 滚动条数值变化会先移动视口内容；立即重算一次，再排一个 0ms 后的兜底同步，
        # 覆盖布局/滚动条范围更新的异步顺序。鼠标静止时仍以全局指针位置投影，
        # 这样光斑与边框留在光标周围，而不是跟着元素一起滚动。
        self._refresh_from_cursor()
        self._schedule_cursor_sync()

    def _schedule_cursor_sync(self):
        """把光斑重新投影到静止光标位置（滚动/布局/展开动画等几何变化后）。

        几何变化会先移动控件，之后同一轮事件循环里再按最新几何刷新一次，
        避免邻近玻璃宿主继续用旧的局部坐标显示光斑。
        """
        if self._cursor_sync_pending:
            return
        self._cursor_sync_pending = True

        def _run():
            try:
                self._cursor_sync_pending = False
                self._refresh_from_cursor()
            except RuntimeError:
                pass

        QTimer.singleShot(0, _run)

    def _refresh_from_cursor(self):
        halos = self._live_halos()
        if not halos:
            return
        gp = self._pointer_global
        if gp is None:
            gp = QCursor.pos()
        gp = QPoint(gp)
        hit = _widget_at(gp)
        glass_active = self._glass_hit(hit)
        if not glass_active:
            glass_active = self._near_glass_edge(gp, hit)
        for halo in halos:
            try:
                halo._on_pointer_activity(
                    None, gp, hit, glass_active=glass_active, reproject=True)
            except RuntimeError:
                continue

    def _nested_wheel_should_consume(self, obj, event):
        """内层滚动区已到当前方向边界时吞掉滚轮，避免带动外层整页滚动。"""
        if not isinstance(obj, QWidget):
            return False
        try:
            delta = event.angleDelta().y()
            if delta == 0:
                delta = event.pixelDelta().y()
        except Exception:
            return False
        if delta == 0:
            return False
        areas = []
        w = obj
        while w is not None:
            if isinstance(w, QAbstractScrollArea):
                areas.append(w)
            try:
                w = w.parentWidget()
            except RuntimeError:
                break
        if len(areas) < 2:
            return False
        for idx, area in enumerate(areas):
            try:
                if not area.isVisible() or not area.isEnabled():
                    continue
                bar = area.verticalScrollBar()
                if bar is None or bar.maximum() <= bar.minimum():
                    continue
                outer_scrollable = False
                for outer in areas[idx + 1:]:
                    try:
                        if not outer.isVisible() or not outer.isEnabled():
                            continue
                        obar = outer.verticalScrollBar()
                        if obar is not None and obar.maximum() > obar.minimum():
                            outer_scrollable = True
                            break
                    except RuntimeError:
                        continue
                if not outer_scrollable:
                    return False
                at_top = bar.value() <= bar.minimum()
                at_bottom = bar.value() >= bar.maximum()
                if (delta > 0 and at_top) or (delta < 0 and at_bottom):
                    return True
                # 内层还能滚：交给 QAbstractScrollArea 自己消费，外层不会被带动
                return False
            except RuntimeError:
                continue
        return False

    def _live_halos(self):
        alive = []
        for halo in self._halos:
            try:
                halo._host.isVisible()
            except RuntimeError:
                continue
            alive.append(halo)
        self._halos = alive
        return alive

    def _glass_hit(self, hit):
        """判断最深层命中控件是否落在某个液态玻璃宿主上。"""
        if not isinstance(hit, QWidget):
            return False
        for halo in self._live_halos():
            try:
                if halo._hit_is_host(hit):
                    return True
            except RuntimeError:
                continue
        return False

    def _near_glass_edge(self, global_pos, hit=None):
        """鼠标落在同一窗口内玻璃宿主边界 1px 内时仍算有效玻璃区域，避免跨边界时闪断。"""
        if not isinstance(hit, QWidget):
            return False
        try:
            hit_window = hit.window()
        except RuntimeError:
            return False
        tol = 1.0
        for halo in self._live_halos():
            host = halo._host
            try:
                if not host.isVisible() or not host.isEnabled():
                    continue
                if host.window() is not hit_window:
                    continue
                local = QPointF(host.mapFromGlobal(global_pos))
                if QRectF(host.rect()).adjusted(-tol, -tol, tol, tol).contains(local):
                    return True
            except RuntimeError:
                continue
        return False

    def eventFilter(self, obj, event):  # noqa: N802
        etype = event.type()
        if etype in (
            QEvent.Type.MouseMove,
            QEvent.Type.Enter,
            QEvent.Type.HoverMove,
            QEvent.Type.Wheel,
        ):
            global_pos = _event_global_pos(event)
            self._pointer_global = QPoint(global_pos)
            self._hook_scroll_ancestors(obj)
            if etype == QEvent.Type.Wheel and self._nested_wheel_should_consume(obj, event):
                event.accept()
                return True
            hit = _widget_at(global_pos)
            glass_active = self._glass_hit(hit)
            if not glass_active:
                glass_active = self._near_glass_edge(global_pos, hit)
            for halo in self._live_halos():
                halo._on_pointer_activity(obj, global_pos, hit, glass_active=glass_active)
            if etype == QEvent.Type.Wheel:
                self._schedule_cursor_sync()
        elif etype == QEvent.Type.Leave:
            # 离开事件后可能紧跟布局/滚动重投影：同步真实指针位置，避免用离开前的
            # 旧坐标把已经移出窗口的光斑重新点亮。
            try:
                self._pointer_global = QPoint(QCursor.pos())
            except Exception:
                pass
            for halo in self._live_halos():
                halo._on_pointer_leave(obj)
        elif etype in (QEvent.Type.WindowDeactivate, QEvent.Type.ApplicationDeactivate):
            # 窗口失焦时只淡出、不永久抑制：窗口不聚焦时鼠标移入玻璃仍应渲染光斑。
            for halo in self._live_halos():
                if etype == QEvent.Type.ApplicationDeactivate or halo._owns_window(obj):
                    halo._on_deactivated()
        elif etype == QEvent.Type.WindowActivate:
            self._pointer_global = QPoint(QCursor.pos())
            self._schedule_cursor_sync()
        elif etype == QEvent.Type.Hide:
            for halo in self._live_halos():
                halo._on_widget_hidden(obj)
        elif etype in (QEvent.Type.Resize, QEvent.Type.Move):
            for halo in self._live_halos():
                if obj is halo._host:
                    # 卡片展开/收起动画、布局重排或窗口缩放会移动玻璃宿主：
                    # 必须按新几何重新投影全部光斑，远离光标的邻近元素应及时熄灭。
                    self._schedule_cursor_sync()
                    break
        elif etype == QEvent.Type.EnabledChange:
            for halo in self._live_halos():
                if obj is halo._host:
                    halo._on_enabled_changed()
        return False


_router = None


def _get_router():
    global _router
    app = QApplication.instance()
    if app is None:
        return None
    try:
        if _router is not None and _router._app is app:
            return _router
    except RuntimeError:
        pass
    _router = _GlassGlowRouter(app)
    return _router


class GlassCursorHalo(QObject):
    """绑定到单个玻璃控件的鼠标柔光状态机（位置跟踪 + 淡入淡出）。

    同一窗口内所有光晕共享全局指针位置：指针在任一玻璃宿主上时，位于光斑
    影响范围内的相邻玻璃宿主也会绘制同一光源，因此光会照到相邻元素。
    """

    def __init__(self, host, radius=HALO_RADIUS, intensity=1.0,
                 duration=170, cross_element=True):
        super().__init__(host)
        self._host = host
        self._radius = float(radius)
        self._intensity = float(intensity)
        self._cross_element = bool(cross_element)
        self._pos = QPointF()
        self._pos_valid = False
        self._opacity = 0.0
        self._suppressed = False
        self._leave_token = 0
        self._watched = []

        self._anim = QPropertyAnimation(self, b'glowOpacity', self)
        self._anim.setDuration(int(duration))
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # --- 动画属性 ---
    def _get_glow_opacity(self):
        return self._opacity

    def _set_glow_opacity(self, value):
        new = max(0.0, min(1.0, float(value)))
        if abs(new - self._opacity) < 1e-4:
            return
        self._opacity = new
        if self._pos_valid:
            self._update_rect_at(self._pos)
        else:
            try:
                self._host.update()
            except RuntimeError:
                pass

    glowOpacity = pyqtProperty(float, fget=_get_glow_opacity, fset=_set_glow_opacity)

    # --- 监听注册 ---
    def watch(self):
        """开启宿主子树的鼠标跟踪并安装事件过滤器，同时注册到应用级路由器。"""
        host = self._host
        try:
            targets = [host]
            targets.extend(host.findChildren(QWidget))
            win = host.window()
            if win is not None and win is not host:
                targets.append(win)
        except RuntimeError:
            return
        for widget in targets:
            try:
                widget.setMouseTracking(True)
                if widget not in self._watched:
                    widget.installEventFilter(self)
                    self._watched.append(widget)
            except RuntimeError:
                continue
        router = _get_router()
        if router is not None:
            router.add(self)
            router._hook_scroll_ancestors(host)

    def eventFilter(self, obj, event):  # noqa: N802
        """对象级后备：真实事件由应用级路由器统一处理，这里保证直接 sendEvent 也生效。"""
        etype = event.type()
        if etype in (
            QEvent.Type.MouseMove,
            QEvent.Type.Enter,
            QEvent.Type.HoverMove,
            QEvent.Type.Wheel,
        ):
            gp = _event_global_pos(event)
            hit = _widget_at(gp)
            router = _get_router()
            glass_active = router._glass_hit(hit) if router is not None else self._in_host_tree(hit)
            self._on_pointer_activity(obj, gp, hit, glass_active=glass_active)
        elif etype == QEvent.Type.Leave:
            self._on_pointer_leave(obj)
        elif etype in (QEvent.Type.WindowDeactivate, QEvent.Type.ApplicationDeactivate):
            self._on_deactivated()
        elif etype == QEvent.Type.Hide:
            self._on_widget_hidden(obj)
        elif etype in (QEvent.Type.Resize, QEvent.Type.Move):
            if obj is self._host:
                self._on_geometry_changed()
        elif etype == QEvent.Type.EnabledChange:
            if obj is self._host:
                self._on_enabled_changed()
        return False

    # --- 路由器回调 ---
    def _owns_window(self, obj):
        try:
            return obj is self._host.window()
        except RuntimeError:
            return False

    def _in_host_tree(self, obj):
        if not isinstance(obj, QWidget):
            return False
        try:
            return obj is self._host or self._host.isAncestorOf(obj)
        except RuntimeError:
            return False

    def _hit_is_host(self, hit):
        return self._in_host_tree(hit)

    def _any_glass_hit(self, hit):
        if hit is None:
            return False
        router = _get_router()
        if router is not None:
            return router._glass_hit(hit)
        return self._in_host_tree(hit)

    def _in_influence(self, pos):
        """指针是否位于本玻璃宿主的光斑影响范围内（含相邻元素）。"""
        host = self._host
        rect = QRectF(host.rect())
        margin = self._radius * 0.94
        return rect.adjusted(-margin, -margin, margin, margin).contains(pos)

    def _reanchor(self, pos):
        """几何变化后把正在发光/淡出的光斑改锚到最新局部坐标，并清掉旧位置。"""
        if not self._pos_valid:
            return
        if self._opacity <= 0.001 and self._anim.state() != QAbstractAnimation.State.Running:
            return
        new = QPointF(pos)
        old = self._pos
        if abs(old.x() - new.x()) <= 0.35 and abs(old.y() - new.y()) <= 0.35:
            return
        self._pos = new
        self._update_rect_at(old)
        self._update_rect_at(new)

    def _reproject_anchor(self, global_pos):
        if not self._pos_valid:
            return
        if self._opacity <= 0.001 and self._anim.state() != QAbstractAnimation.State.Running:
            return
        try:
            local = QPointF(self._host.mapFromGlobal(global_pos))
        except RuntimeError:
            return
        self._reanchor(local)

    def _on_pointer_activity(self, obj, global_pos, hit=None, glass_active=None,
                             reproject=False):
        host = self._host
        try:
            if not host.isVisible() or not host.isEnabled():
                self._fade_out()
                return
        except RuntimeError:
            return
        if hit is None:
            # 合成事件或暂未显示时，才退回事件接收者；真实窗口运动事件一律以上层命中为准，
            # 避免祖先窗口/窗口句柄事件把“指针仍在玻璃上”误判成已离开
            if self._in_host_tree(obj):
                hit = obj
        if glass_active is None:
            glass_active = self._any_glass_hit(hit) if hit is not None else self._in_host_tree(obj)
        if not glass_active:
            # 指针不在任何玻璃宿主上：所有玻璃立即淡出
            if reproject:
                self._reproject_anchor(global_pos)
            if self._opacity > 0.001 or self._pos_valid:
                self._fade_out()
            return
        if isinstance(hit, QWidget):
            try:
                if hit.window() is not host.window():
                    # 指针命中其它窗口（例如模态弹窗）：本窗口玻璃不应在背后受光
                    if reproject:
                        self._reproject_anchor(global_pos)
                    if self._opacity > 0.001 or self._pos_valid:
                        self._fade_out()
                    return
            except RuntimeError:
                return
        try:
            local = QPointF(host.mapFromGlobal(global_pos))
        except RuntimeError:
            return
        if self._cross_element:
            near = self._in_influence(local)
        else:
            # 透明玻璃底座上的行控件只在指针位于自身矩形（含 1.5px 边界容差）时
            # 点亮，避免相邻行各自出现边缘轮廓线；不依赖 hit 的跨控件命中结果，
            # 防止鼠标贴着行边界移动时悬停高亮已出现、行内光斑却未渲染的缺口。
            near = QRectF(host.rect()).adjusted(-1.5, -1.5, 1.5, 1.5).contains(local)
        if near:
            self._suppressed = False
            self._leave_token += 1
            self._show_at(local)
        else:
            # 距离光源超过影响范围（或点位于偏离玻璃处）时淡出；
            # 布局/滚动重投影时先把锚点移到指针的真实投影位置，避免在旧坐标残留余光。
            if reproject:
                self._reanchor(local)
            if self._opacity > 0.001 or self._pos_valid:
                self._fade_out()

    def _on_pointer_leave(self, obj):
        host = self._host
        relevant = self._in_host_tree(obj) or self._owns_window(obj)
        if not relevant:
            return
        try:
            if not host.isVisible() or not host.isEnabled():
                self._fade_out()
                return
        except RuntimeError:
            return
        hit = _widget_at(QCursor.pos())
        if hit is None or not self._any_glass_hit(hit):
            self._fade_out()
            return
        # 仍在任一玻璃宿主上（例如从行容器进入内部文字/图标或相邻元素）：先不打断；
        # 极短延时后仍无后续内部事件则收起（覆盖弹窗、截图遮罩等指针已不在本窗口的场景）
        self._leave_token += 1
        token = self._leave_token
        QTimer.singleShot(90, lambda t=token: self._leave_guard(t))

    def _leave_guard(self, token):
        if token != self._leave_token or self._suppressed:
            return
        try:
            if not self._host.isVisible() or not self._host.isEnabled():
                return
        except RuntimeError:
            return
        # 离开事件常由指针从宿主移入其子控件时触发，此时若不再有鼠标移动事件，
        # 仅凭延时就会把仍在玻璃上的光晕误收掉。收起前必须重新核对真实指针位置。
        gp = QCursor.pos()
        hit = _widget_at(gp)
        router = _get_router()
        glass_active = router._glass_hit(hit) if router is not None else self._any_glass_hit(hit)
        if not glass_active and router is not None and router._near_glass_edge(gp, hit):
            glass_active = True
        if not glass_active:
            self._fade_out()
            return
        try:
            local = QPointF(self._host.mapFromGlobal(gp))
        except RuntimeError:
            return
        if self._cross_element:
            near = self._in_influence(local)
        else:
            near = QRectF(self._host.rect()).adjusted(-1.5, -1.5, 1.5, 1.5).contains(local)
        if not near:
            self._fade_out()

    def _on_widget_hidden(self, obj):
        if not isinstance(obj, QWidget):
            return
        try:
            host = self._host
            if obj is host or obj is host.window() or (obj.isAncestorOf(host)):
                self._cancel_immediately()
        except RuntimeError:
            return

    def _on_geometry_changed(self):
        # 宿主移动/缩放后，旧局部坐标不再对应真实指针位置：交给应用级路由器
        # 在本轮事件循环内统一按最新几何重新投影全部玻璃光斑。
        router = _get_router()
        if router is not None:
            router._schedule_cursor_sync()
            return
        if self._pos_valid and not self._in_influence(self._pos):
            self._fade_out()

    def _on_enabled_changed(self):
        try:
            enabled = self._host.isEnabled()
        except RuntimeError:
            return
        if not enabled:
            self._suppress_and_fade()

    def _on_deactivated(self):
        # 只淡出，不置 _suppressed：窗口未聚焦时鼠标移入玻璃仍可正常点亮光斑。
        self._leave_token += 1
        self._fade_out()

    def _suppress_and_fade(self):
        self._suppressed = True
        self._leave_token += 1
        self._fade_out()

    def _cancel_immediately(self):
        self._anim.stop()
        self._leave_token += 1
        self._opacity = 0.0
        self._pos_valid = False
        self._suppressed = False
        try:
            self._host.update()
        except RuntimeError:
            pass

    # --- 状态更新 ---
    def _show_at(self, local):
        old_pos = QPointF(self._pos)
        was_active = self._opacity > 0.001 and self._pos_valid
        moved = (not self._pos_valid) or abs(local.x() - self._pos.x()) > 0.35 \
            or abs(local.y() - self._pos.y()) > 0.35
        if moved:
            self._pos = QPointF(local)
            self._pos_valid = True
        state = self._anim.state()
        if state != QAbstractAnimation.State.Running and self._opacity < 0.999:
            self._anim.stop()
            self._anim.setStartValue(self._opacity)
            self._anim.setEndValue(1.0)
            self._anim.start()
        elif state == QAbstractAnimation.State.Running:
            # 正在淡出途中又被指针/重新投影重新照到：反转回淡入，
            # 否则旧的淡出动画会继续把光斑压到 0，表现为「刷新后还是灭的」。
            try:
                ending = float(self._anim.endValue())
            except (TypeError, ValueError):
                ending = 1.0
            if ending < 0.999:
                self._anim.stop()
                self._anim.setStartValue(self._opacity)
                self._anim.setEndValue(1.0)
                self._anim.start()
        if moved:
            if was_active:
                self._update_rect_at(old_pos)
            self._update_rect_at(self._pos)

    def _fade_out(self):
        if self._opacity <= 0.001 and self._anim.state() != QAbstractAnimation.State.Running:
            return
        self._leave_token += 1
        self._anim.stop()
        self._anim.setStartValue(self._opacity)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _update_rect_at(self, pos):
        r = self._radius + 3.0
        rect = QRectF(pos.x() - r, pos.y() - r, 2.0 * r, 2.0 * r).toAlignedRect()
        try:
            self._host.update(rect)
        except RuntimeError:
            pass

    # --- 绘制 ---
    def opacity(self):
        return self._opacity

    def position(self):
        return QPointF(self._pos)

    def paint(self, painter, clip_path, offset=None):
        try:
            if not self._host.isEnabled():
                return
        except RuntimeError:
            return
        if not self._pos_valid or self._opacity <= 0.001:
            return
        alpha = self._opacity * self._intensity
        paint_glass_halo(painter, self._pos, self._radius, clip_path,
                         alpha, offset=offset)
        paint_glass_rim(painter, self._pos, self._radius, clip_path,
                        alpha, offset=offset)

    def paint_rim(self, painter, clip_path, offset=None):
        """只绘制随指针变化的玻璃边界折射高光，用于内嵌的大玻璃胶囊等次级玻璃边界。"""
        try:
            if not self._host.isEnabled():
                return
        except RuntimeError:
            return
        if not self._pos_valid or self._opacity <= 0.001:
            return
        paint_glass_rim(painter, self._pos, self._radius, clip_path,
                        self._opacity * self._intensity, offset=offset)
