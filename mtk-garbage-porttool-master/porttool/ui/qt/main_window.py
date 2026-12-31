# -*- coding: utf-8 -*-
"""PyQt6 主窗口：左侧液态玻璃侧栏 + 右侧纵向滑动页面容器。"""
from __future__ import annotations

import os
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from ... import translator
from ...core.utils import tool_version
from . import theme
from .lk_page import LKPage
from .oppo_page import OPPOPage
from .port_page import PortPage
from .settings_page import SettingsPage
from .settings_store import SettingsStore
from .widgets import (
    InstallUpdateButton,
    LiquidSidebar,
    LogHub,
    NavButton,
    SlidingStackedWidget,
    label,
)


def configure_high_dpi():
    """在创建 QApplication 前显式声明高 DPI 缩放策略。

    Qt 6 默认启用高 DPI 并按平台自动设置进程 DPI 感知（Windows 下为
    PerMonitorV2）；此处明确采用 PassThrough，使 125%/150% 等小数缩放
    按真实比例渲染而不是取整到 1x/2x。必须在 QApplication 实例化之前调用。
    """
    if QApplication.instance() is None:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)


_PAGE_ORDER = ('port', 'lk', 'oppo', 'settings')
_PAGE_LABELS = {
    'port': ('bolt', '系统移植', '跨版本系统移植'),
    'lk': ('shield', 'LK 去警告', '修复 LK 警告与 5 秒延时'),
    'oppo': ('key', 'OPPO 解密', 'OFP / OZIP / OPS 固件解密'),
    'settings': ('settings', '设置', '检查更新、公告与关于'),
}


class MainWindow(QMainWindow):
    def __init__(self, store: SettingsStore | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName('MainWindow')
        self.store = store or SettingsStore()
        app = QApplication.instance()
        if app is not None:
            theme.apply_theme(app, self.store.get('theme_mode', 'system'))
        self.log_hub = LogHub()
        self._current_key = None
        self._port_busy = False
        self._oppo_busy = False
        self._language_restarting = False
        self._pages = {}
        self.nav_buttons = {}

        self.setWindowTitle('MTK 移植工具 v' + tool_version)
        self.setWindowIcon(theme.svg_icon('bolt', theme.ACCENT, 64))
        self.resize(1250, 830)
        self.setMinimumSize(1080, 720)

        central = QWidget()
        central.setObjectName('CentralRoot')
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setCentralWidget(central)

        self.sidebar = self._build_sidebar()
        root.addWidget(self.sidebar)

        right = QWidget()
        right.setObjectName('PageRoot')
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        # 侧栏上下排列，主页面也使用纵向滑动，方向与导航保持一致
        self.stack = SlidingStackedWidget(duration=270, orientation='vertical')
        self.port_page = PortPage(self.log_hub)
        self.lk_page = LKPage(self.log_hub)
        self.oppo_page = OPPOPage(self.log_hub)
        self.settings_page = SettingsPage(self.store)
        self._pages = {
            'port': self.port_page,
            'lk': self.lk_page,
            'oppo': self.oppo_page,
            'settings': self.settings_page,
        }
        for key in _PAGE_ORDER:
            self.stack.addWidget(self._pages[key])
        right_layout.addWidget(self.stack)
        root.addWidget(right, 1)

        # 信号绑定
        self.port_page.runningChanged.connect(self._on_port_running_changed)
        if hasattr(self.oppo_page, 'runningChanged'):
            self.oppo_page.runningChanged.connect(self._on_oppo_running_changed)
        self.settings_page.updateAvailable.connect(self._on_update_available)
        self.settings_page.installStateChanged.connect(self._on_install_state_changed)
        self.settings_page.defaultsRestored.connect(self._on_defaults_restored)
        self.settings_page.languageChanged.connect(self._on_language_changed)
        theme.bus.changed.connect(self._on_theme_changed)

        # 恢复上次停留的页面（首次启动默认系统移植）
        last = self.store.get('last_page', 'port')
        if last not in _PAGE_ORDER:
            last = 'port'
        self._navigate(last, save=False, animated=False)

        QTimer.singleShot(900, self.settings_page.maybe_silent_check)

    # ------------------------------------------------------------------
    # 侧栏
    # ------------------------------------------------------------------
    def _build_sidebar(self):
        sidebar = LiquidSidebar()
        sidebar.setFixedWidth(232)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(24, 24, 20, 24)
        layout.setSpacing(5)

        # 品牌区
        brand = QHBoxLayout()
        brand.setContentsMargins(2, 0, 2, 0)
        brand.setSpacing(10)
        self._brand_logo = QLabel()
        self._brand_logo.setFixedSize(40, 40)
        self._brand_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.addWidget(self._brand_logo)
        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(1)
        self._brand_title = label('MTK 移植工具', 'BrandTitle')
        # 俄语/葡语等长译文允许在品牌区换行，避免为单行标题把侧栏撑得过宽或裁切。
        self._brand_title.setWordWrap(True)
        brand_text.addWidget(self._brand_title)
        brand_text.addWidget(label('PORT TOOL', 'BrandSubtitle'))
        brand.addLayout(brand_text, 1)
        layout.addLayout(brand)
        layout.addSpacing(22)

        layout.addWidget(label('工作台', 'SidebarSection'))
        layout.addSpacing(4)
        for key in ('port', 'lk', 'oppo'):
            layout.addWidget(self._make_nav_button(key))
        layout.addSpacing(14)
        layout.addWidget(label('系统', 'SidebarSection'))
        layout.addSpacing(4)
        layout.addWidget(self._make_nav_button('settings'))

        layout.addStretch(1)

        # 底部版本卡片
        foot = QFrame()
        foot.setObjectName('SidebarCard')
        foot_layout = QVBoxLayout(foot)
        foot_layout.setContentsMargins(12, 10, 12, 10)
        foot_layout.setSpacing(2)
        foot_layout.addWidget(label('版本 v' + tool_version, 'SidebarVersion'))
        foot_layout.addWidget(label('GPL-3.0 · PyQt6', 'SidebarVersionSmall'))
        self.update_install_btn = InstallUpdateButton(foot)
        self.update_install_btn.setToolTip('发现新版本时可一键下载、校验并安装')
        self.update_install_btn.clicked.connect(self._start_sidebar_update)
        foot_layout.addSpacing(6)
        foot_layout.addWidget(
            self.update_install_btn, 0, Qt.AlignmentFlag.AlignRight)
        layout.addWidget(foot)
        self._refresh_brand_logo()
        self._sidebar = sidebar
        self._fit_sidebar_width()
        return sidebar

    def _fit_sidebar_width(self):
        """按当前语言文案计算侧栏宽度，避免译文被裁切（中文基线 232px）。"""
        try:
            from PyQt6.QtGui import QFont, QFontMetrics
            width = 232
            nav_font = QFont(theme.pick_font_family(), 10)
            nav_font.setWeight(QFont.Weight.DemiBold)
            nav_fm = QFontMetrics(nav_font)
            for btn in self.nav_buttons.values():
                text = getattr(btn, '_text', '') or ''
                # 左侧 46px 图标与间距 + 右侧 30px 留白 + 侧栏布局左右边距 44px
                width = max(width, nav_fm.horizontalAdvance(text) + 46 + 30 + 44 + 2)
            brand = self._brand_title
            brand.ensurePolished()
            brand_fm = QFontMetrics(brand.font())
            # 24 左 + 40 logo + 10 间距 + 标题 + 20 右
            width = max(width, brand_fm.horizontalAdvance(brand.text()) + 24 + 40 + 10 + 20)
            self._sidebar.setFixedWidth(min(int(width), 460))
        except Exception:
            pass

    def _refresh_brand_logo(self):
        self._brand_logo.setPixmap(theme.svg_pixmap('bolt', theme.BRAND_LOGO_ICON, 22))
        self._brand_logo.setStyleSheet(
            'background: %s; border: 1px solid %s; border-radius: 12px;'
            % (theme.BRAND_LOGO_BG, theme.BRAND_LOGO_BORDER))

    def _make_nav_button(self, key):
        icon_name, text, tip = _PAGE_LABELS[key]
        btn = NavButton(icon_name, text)
        btn.setToolTip(tip)
        btn.clicked.connect(lambda k=key: self._navigate(k))
        self.nav_buttons[key] = btn
        return btn

    # ------------------------------------------------------------------
    # 页面切换
    # ------------------------------------------------------------------
    def _navigate(self, key, save=True, animated=True):
        if key not in self._pages:
            return
        if key == self._current_key:
            if key == 'settings':
                self.nav_buttons['settings'].setBadge(False)
            return
        old_index = _PAGE_ORDER.index(self._current_key) if self._current_key in _PAGE_ORDER else -1
        new_index = _PAGE_ORDER.index(key)
        direction = 1 if new_index >= old_index else -1
        self._current_key = key
        for k, btn in self.nav_buttons.items():
            btn.setActive(k == key)
        index = new_index
        self.stack.set_current_index(index, animated=animated)
        if hasattr(self, 'sidebar'):
            self.sidebar.set_active_widget(
                self.nav_buttons[key],
                animated=animated and self.isVisible(),
                pulse=animated,
                direction=direction,
            )
        if key == 'settings':
            self.nav_buttons['settings'].setBadge(False)
        if save and self.store.get('last_page') != key:
            self.store.set('last_page', key)

    def _on_update_available(self, _tag):
        if self._current_key != 'settings':
            self.nav_buttons['settings'].setBadge(True)

    def _on_install_state_changed(self, state, pct):
        if hasattr(self, 'update_install_btn'):
            self.update_install_btn.set_state(state, pct)
        # 安装阶段禁用主窗口交互按键，防止替换文件过程中误触任务或导航
        central = self.centralWidget()
        if central is not None:
            want_enabled = state != 'installing'
            if central.isEnabled() != want_enabled:
                central.setEnabled(want_enabled)

    def _start_sidebar_update(self):
        self.settings_page.start_self_update(auto_install=True)

    def _on_defaults_restored(self):
        # 恢复默认后 store 已重置，当前仍停留在设置页，下次启动回到系统移植页
        pass

    # ------------------------------------------------------------------
    # 语言切换：应用后重建主窗口，使全部文案与日志立即按新语言渲染
    # ------------------------------------------------------------------
    def _on_language_changed(self, code):
        if self._language_restarting:
            return
        translator.apply_setting(code)
        self._language_restarting = True
        QTimer.singleShot(0, self._rebuild_for_language)

    def _rebuild_for_language(self):
        app = QApplication.instance()
        old = self
        # 顶层窗口的 geometry() 是客户区，不含标题栏/边框；直接拿它 move 新窗口会向右下
        # 偏移一个窗口边框的距离。这里用 frameGeometry() 记录外框位置，并在 show 之后
        # 按 frameGeometry 再校准一次，保证新旧窗口外框完全重合。
        frame_geo = old.frameGeometry()
        client_size = old.size()
        was_max = old.isMaximized()
        page = old._current_key or 'port'
        old._language_restarting = False
        win = MainWindow(old.store)
        if app is not None:
            setattr(app, '_doubao_main_window', win)
        win._navigate(page, save=False, animated=False)
        # 先隐藏旧窗口再显示新窗口，避免 Windows 把同进程的新窗口当作重复窗口做级联偏移
        old.hide()
        if was_max:
            win.showMaximized()
        else:
            win.resize(client_size)
            win.move(frame_geo.topLeft())
            win.show()
            _align_window_frame(win, frame_geo.topLeft())
            QTimer.singleShot(0, lambda w=win, p=frame_geo.topLeft(): _align_window_frame(w, p))
        bring_window_to_front(win)
        QTimer.singleShot(120, lambda w=win: bring_window_to_front(w))
        try:
            old.log_hub._timer.stop()
        except Exception:
            pass
        old.close()
        old.deleteLater()

    # ------------------------------------------------------------------
    # 主题切换
    # ------------------------------------------------------------------
    def refresh_theme(self):
        self.setWindowIcon(theme.svg_icon('bolt', theme.ACCENT, 64))
        self._refresh_brand_logo()
        self.update()

    def _on_theme_changed(self, _resolved):
        theme.refresh_tree(self)
        theme.repolish(self)
        self.update()

    # ------------------------------------------------------------------
    # 任务状态
    # ------------------------------------------------------------------
    def _sync_external_busy(self):
        self.settings_page.set_external_busy(self._port_busy or self._oppo_busy)

    def _on_port_running_changed(self, running):
        self._port_busy = bool(running)
        self._sync_external_busy()

    def _on_oppo_running_changed(self, running):
        self._oppo_busy = bool(running)
        self._sync_external_busy()

    def fit_to_screen(self, screen=None):
        """按当前屏幕可用区域收敛初始窗口与最小尺寸，兼容高 DPI 小逻辑屏。

        默认使用 1250×830，最小 1080×720；当屏幕可用区域更小时（例如
        1920×1080 @150% 逻辑屏仅约 1280×680），预留窗口边框和任务栏空间后
        等比收紧宽高，并把最小尺寸同步下调，避免标题栏或底部按钮超出屏幕。
        """
        screen = screen or self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        # 预留窗口边框/标题栏及少量桌边空隙（逻辑像素）；保底 960×600 维持基本布局
        max_w = max(960, avail.width() - 32)
        max_h = max(600, avail.height() - 64)
        min_w = min(1080, max_w)
        min_h = min(720, max_h)
        self.setMinimumSize(min_w, min_h)
        target_w = max(min_w, min(1250, max_w))
        target_h = max(min_h, min(830, max_h))
        self.resize(target_w, target_h)

    def center_on_screen(self):
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        geo = self.frameGeometry()
        geo.moveCenter(screen.availableGeometry().center())
        self.move(geo.topLeft())


def _align_window_frame(win, target_top_left):
    """把顶层窗口外框左上角对齐到目标位置（兼容 Windows 标题栏/边框偏移）。"""
    try:
        win.move(target_top_left)
        for _ in range(2):
            delta = target_top_left - win.frameGeometry().topLeft()
            if delta.isNull():
                break
            win.move(win.pos() + delta)
    except Exception:
        pass


def _force_native_foreground(win):
    """Windows 前台锁兜底：run.bat 通过 start 启动 pythonw 后，Qt show() 偶尔拿不到前台焦点。"""
    if os.name != 'nt':
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
        user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        user32.SetForegroundWindow.restype = ctypes.c_int
        user32.BringWindowToTop.argtypes = [ctypes.c_void_p]
        user32.BringWindowToTop.restype = ctypes.c_int
        user32.AttachThreadInput.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int]
        user32.AttachThreadInput.restype = ctypes.c_int
        user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.ShowWindow.restype = ctypes.c_int
        user32.SetWindowPos.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong,
        ]
        user32.SetWindowPos.restype = ctypes.c_int
        kernel32.GetCurrentThreadId.restype = ctypes.c_ulong

        hwnd = int(win.winId())
        if not hwnd or user32.GetForegroundWindow() == hwnd:
            return
        fg = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = 0
        if fg:
            proc_id = ctypes.c_ulong()
            # 返回值为前台窗口所属线程 ID，proc_id 仅接收进程 ID
            fg_tid = int(user32.GetWindowThreadProcessId(fg, ctypes.byref(proc_id)) or 0)
        attached = False
        if fg_tid and fg_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, 1))
        try:
            user32.ShowWindow(hwnd, 9 if win.isMinimized() else 5)  # SW_RESTORE / SW_SHOW
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(cur_tid, fg_tid, 0)
        if user32.GetForegroundWindow() != hwnd:
            # 仍被前台锁拦截时短暂置顶再取消置顶，保证窗口显示在桌面前层
            flags = 0x0002 | 0x0001 | 0x0040  # SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
            user32.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, flags)  # HWND_TOPMOST
            user32.SetWindowPos(hwnd, ctypes.c_void_p(-2), 0, 0, 0, 0, flags)  # HWND_NOTOPMOST
    except Exception:
        pass


def bring_window_to_front(win):
    """在 show 后把主窗口带到前台并激活（兼容 Windows 前台锁限制）。"""
    try:
        if win.isMinimized():
            win.showNormal()
        win.raise_()
        win.activateWindow()
        handle = win.windowHandle()
        if handle is not None:
            handle.requestActivate()
    except Exception:
        pass
    _force_native_foreground(win)


def run_qt(before_show=None):
    """创建 QApplication、应用主题并启动主窗口事件循环。

    before_show(win)：窗口显示前的可选回调（如配置降级提示）。
    """
    configure_high_dpi()
    from .i18n_qt import install as install_i18n_hooks
    install_i18n_hooks()
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setApplicationName('MTKPortTool')
    app.setOrganizationName('MTKPortTool')
    store = SettingsStore()
    # 语言：设置页可选「跟随系统」(auto) 或具体语言；须在创建主窗口前生效
    translator.apply_setting(store.get('language', 'auto'))
    theme.apply_theme(app, store.get('theme_mode', 'system'))
    win = MainWindow(store)
    setattr(app, '_doubao_main_window', win)
    win.fit_to_screen()
    if before_show is not None:
        try:
            before_show(win)
        except Exception:
            pass
    win.center_on_screen()
    win.show()
    bring_window_to_front(win)
    # 批处理窗口退出过程中 Windows 可能延迟交接前台权，事件循环启动后再补两次
    QTimer.singleShot(0, lambda: bring_window_to_front(win))
    QTimer.singleShot(120, lambda: bring_window_to_front(win))
    return app.exec()