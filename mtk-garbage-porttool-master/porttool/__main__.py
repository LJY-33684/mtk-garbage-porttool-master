#!/usr/bin/env python3
# 注意：.ui / .singleton 在 main() 版本探测之后再 import
# （低版本 Python 会在文件级 import 链上因 match-case 语法 SyntaxError，探测代码跑不到）
from os import name
if name == 'nt':
    import ctypes
    from multiprocessing.dummy import freeze_support
    freeze_support()


# 1.3.7.068（重构前扁平目录）遗留的已知旧路径。
# 新版自更新使用 robocopy /E / cp -a 覆盖复制，不会删除旧文件；
# 首次启动新版时只清理这些确定已迁移/废弃的旧位置，绝不碰新版仍使用的 shim 与目录。
_LEGACY_068_PATHS = (
    # 根目录旧位置（新版分别迁到 tools/ 与 docs/）
    'fscheck.py',
    'THIRD_PARTY_NOTICES.md',
    '获取openssl加速组件.bat',
    '获取brotli解压组件.bat',
    # porttool 顶层旧图标（新版迁到 porttool/assets/）
    'porttool/app.ico',
    'porttool/app.png',
    'porttool/app_blank.ico',
    'porttool/app_header.png',
    'porttool/icon_gitee.png',
    'porttool/icon_github.png',
    # porttool 顶层旧扁平模块（新版迁到 porttool/core/ 或 porttool/ui/）
    'porttool/archdetect.py',
    'porttool/boot_patch.py',
    'porttool/bootimg.py',
    'porttool/brotli.py',
    'porttool/ext4.py',
    'porttool/hexpatch.py',
    'porttool/imgextractor.py',
    'porttool/logtag.py',
    'porttool/lz4.py',
    'porttool/sdat2img.py',
    'porttool/singleton.py',
    'porttool/symlink_fix.py',
    'porttool/test_legacy345.py',
    'porttool/ui.py',
    'porttool/update.py',
    # porttool 顶层旧组件目录（新版迁到 porttool/vendor/）
    'porttool/_vendor_brotli',
    'porttool/img2sdat',
    'porttool/pyaes',
)


def _cleanup_legacy_068_layout(root=None):
    """清理 1.3.7.068 覆盖升级后残留的已知旧文件/旧目录（静默、尽力而为）。"""
    import shutil
    from pathlib import Path

    base = Path(root) if root is not None else Path(__file__).resolve().parent.parent
    removed = []
    for rel in _LEGACY_068_PATHS:
        target = base / rel
        try:
            if target.is_symlink() or target.is_file():
                target.unlink()
                removed.append(rel)
            elif target.is_dir():
                shutil.rmtree(target)
                removed.append(rel)
        except OSError:
            # 文件被占用/权限不足等不影响启动；下次启动会再尝试
            pass
    return removed


def _setup_high_dpi():
    """在创建任何窗口之前设置进程 DPI 感知，否则高分辨率屏下窗口/字体极小。

    必须在 Tk() 之前调用；在窗口创建后设置不生效。
    """
    if name != 'nt':
        return 1.0
    try:
        # PROCESS_PER_MONITOR_DPI_AWARE = 2（优先，支持多显示器不同缩放）
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            # 回退：PROCESS_SYSTEM_DPI_AWARE = 1
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                # 再回退：旧式 SetProcessDPIAware（Win7/8）
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    try:
        scalefactor = ctypes.windll.shcore.GetScaleFactorForDevice(0)
        return scalefactor / 75.0
    except Exception:
        return 1.0


def _show_already_running(pid, singleton):
    """同目录已有实例在运行：弹出提示窗口。

    可选：跳转至已运行窗口 / 清除残留状态锁后继续 / 直接退出。
    返回 True=用户已清除状态锁且本进程已重新上锁，可继续启动；False=关闭退出。
    """
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("MTK 移植工具")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    msg = ("检测到本目录已有一个正在运行的实例。\n"
           "同一目录仅允许运行一个实例，以免文件读写冲突。\n"
           "如需同时运行多个实例，请将本工具所在目录复制到其他位置后再打开运行。\n\n"
           "提示：若你确认当前并没有其他实例在运行、但仍弹出此窗口，\n"
           "说明上次进程被强制结束后残留了状态锁，请点击「清除状态锁」按钮后重试。")
    ttk.Label(root, text=msg, justify='left', wraplength=420).pack(padx=20, pady=(16, 6))

    result = {"clear": False}
    tip = ttk.Label(root, text="", foreground="#cc0000")
    btns = ttk.Frame(root)

    def _jump():
        # 只有跳转成功才关闭提示窗并退出本实例；失败时留在窗口里给出提示，
        # 避免「点了跳转、本实例直接退出、已有窗口也没出来」的静默失效（§197-2）。
        try:
            moved = bool(singleton.focus_window(pid))
        except Exception:
            moved = False
        if moved:
            root.destroy()
        else:
            tip.config(text="未能定位到正在运行的窗口（可能已最小化或已退出）。\n"
                            "可先手动切换过去，或点击「清除状态锁」后继续。")
            tip.pack(pady=(0, 4))

    def _clear():
        # 若检测到仍有实例在运行：二次弹窗让用户确认是否强制清除
        if singleton.pid_alive(pid):
            import tkinter.messagebox as messagebox
            ans = messagebox.askyesno(
                "确认清除状态锁",
                "检测到仍有一个实例可能在运行（PID：%s）。\n\n"
                "强制清除状态锁后，该实例将失去本工具的单实例保护，\n"
                "若两实例同时操作可能造成文件冲突。\n\n"
                "确认强制清除并继续启动吗？\n"
                "（若该实例仍在使用，建议先关闭它，或点击「跳转至正在运行的程序」切换过去）" % pid,
                parent=root)
            if not ans:
                return
        # 实例已确认退出 / 用户确认强制清除：删除状态锁并重新上锁
        singleton.clear_lock()
        ok, _ = singleton.acquire()
        if ok:
            result["clear"] = True
            root.destroy()
        else:
            tip.config(text="清除后仍检测到其他实例在运行，请先确认是否已有程序打开。")
            tip.pack(pady=(0, 4))

    ttk.Button(btns, text="跳转至正在运行的程序", command=_jump).pack(side='left', padx=6)
    ttk.Button(btns, text="清除状态锁", command=_clear).pack(side='left', padx=6)
    ttk.Button(btns, text="好的", command=root.destroy).pack(side='left', padx=6)
    btns.pack(pady=(6, 14))

    root.update_idletasks()
    w = root.winfo_width()
    h = root.winfo_height()
    x = (root.winfo_screenwidth() - w) // 2
    y = (root.winfo_screenheight() - h) // 3
    root.geometry(f"+{x}+{y}")
    root.mainloop()
    return result["clear"]


def _warn_config_degraded(root):
    """配置未正常加载时显式告警。

    GUI 模式下 stderr 不可见，只 print 等于静默降级——用户会拿着内嵌默认配置
    跑移植却没有任何提示，最后表现为「怎么没换对文件」。
    """
    try:
        from .core import configs
        state = getattr(configs, "CONFIG_LOAD_STATE", "file")
        if state == "file":
            return
        import tkinter.messagebox as mb
        if state == "embedded_fallback":
            mb.showwarning(
                "配置文件解析失败",
                "configs.json 解析失败，本次已降级使用程序内嵌的默认配置。\n\n"
                "内嵌默认已与 configs.json 保持同步，但仍建议修复该文件后重启：\n"
                "常见原因是手动编辑时多了逗号、少了引号或括号不匹配。\n\n"
                "错误信息：%s" % (getattr(configs, "CONFIG_LOAD_MESSAGE", "") or "未知"),
                parent=root)
        else:
            mb.showinfo(
                "已生成默认配置文件",
                "未找到 configs.json，已按内嵌默认配置生成一份。\n"
                "如需自定义移植方案，可编辑该文件后重新启动。",
                parent=root)
    except Exception:
        pass


def _warn_config_degraded_qt(parent=None):
    """PyQt 版配置降级告警（对应 Tk 版 _warn_config_degraded）。"""
    try:
        from .core import configs
        state = getattr(configs, "CONFIG_LOAD_STATE", "file")
        if state == "file":
            return
        from .ui.qt.dialogs import show_info, show_warning
        if state == "embedded_fallback":
            show_warning(
                parent, "配置文件解析失败",
                "configs.json 解析失败，本次已降级使用程序内嵌的默认配置。\n\n"
                "内嵌默认已与 configs.json 保持同步，但仍建议修复该文件后重启：\n"
                "常见原因是手动编辑时多了逗号、少了引号或括号不匹配。\n\n"
                "错误信息：%s" % (getattr(configs, "CONFIG_LOAD_MESSAGE", "") or "未知"))
        else:
            show_info(
                parent, "已生成默认配置文件",
                "未找到 configs.json，已按内嵌默认配置生成一份。\n"
                "如需自定义移植方案，可编辑该文件后重新启动。")
    except Exception:
        pass


def _qt_available():
    try:
        import importlib.util
        if importlib.util.find_spec("PyQt6") is None:
            return False
        from PyQt6 import QtWidgets  # noqa: F401
        return True
    except Exception:
        return False


def _show_already_running_qt(pid, singleton):
    """PyQt 版单实例提示：与 Tk 版相同的跳转/清除状态锁/退出逻辑。"""
    import sys
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QVBoxLayout
    from .ui.qt import theme
    from .ui.qt.dialogs import confirm
    from .ui.qt.main_window import configure_high_dpi
    from .ui.qt.widgets import make_button

    configure_high_dpi()
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    theme.apply_theme(app)

    dlg = QDialog()
    dlg.setWindowTitle("MTK 移植工具")
    dlg.setMinimumWidth(500)
    dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(24, 20, 24, 18)
    layout.setSpacing(12)

    msg = QLabel(
        "检测到本目录已有一个正在运行的实例。\n"
        "同一目录仅允许运行一个实例，以免文件读写冲突。\n"
        "如需同时运行多个实例，请将本工具所在目录复制到其他位置后再打开运行。\n\n"
        "提示：若你确认当前并没有其他实例在运行、但仍弹出此窗口，\n"
        "说明上次进程被强制结束后残留了状态锁，请点击「清除状态锁」按钮后重试。")
    msg.setWordWrap(True)
    layout.addWidget(msg)

    tip = QLabel("")
    tip.setWordWrap(True)
    tip.setStyleSheet("color: #D94B4B; background: transparent;")
    tip.setVisible(False)
    layout.addWidget(tip)

    result = {"clear": False}

    def _jump():
        try:
            moved = bool(singleton.focus_window(pid))
        except Exception:
            moved = False
        if moved:
            dlg.accept()
        else:
            tip.setText("未能定位到正在运行的窗口（可能已最小化或已退出）。\n"
                        "可先手动切换过去，或点击「清除状态锁」后继续。")
            tip.setVisible(True)

    def _clear():
        if singleton.pid_alive(pid):
            ans = confirm(
                dlg, "确认清除状态锁",
                "检测到仍有一个实例可能在运行（PID：%s）。\n\n"
                "强制清除状态锁后，该实例将失去本工具的单实例保护，\n"
                "若两实例同时操作可能造成文件冲突。\n\n"
                "确认强制清除并继续启动吗？\n"
                "（若该实例仍在使用，建议先关闭它，或点击「跳转至正在运行的程序」切换过去）" % pid,
                ok_text="强制清除并继续", cancel_text="取消", danger=True)
            if not ans:
                return
        singleton.clear_lock()
        ok, _ = singleton.acquire()
        if ok:
            result["clear"] = True
            dlg.accept()
        else:
            tip.setText("清除后仍检测到其他实例在运行，请先确认是否已有程序打开。")
            tip.setVisible(True)

    btns = QHBoxLayout()
    btns.setContentsMargins(0, 4, 0, 0)
    btns.addStretch(1)
    jump_btn = make_button("跳转至正在运行的程序")
    clear_btn = make_button("清除状态锁", "ghost-danger")
    ok_btn = make_button("好的", "primary")
    jump_btn.clicked.connect(_jump)
    clear_btn.clicked.connect(_clear)
    ok_btn.clicked.connect(dlg.reject)
    btns.addWidget(jump_btn)
    btns.addWidget(clear_btn)
    btns.addWidget(ok_btn)
    layout.addLayout(btns)

    dlg.exec()
    return result["clear"]


def main():
    # Python 3.10+ 环境探测
    import sys
    if sys.version_info < (3, 10):
        try:
            import tkinter.messagebox as mb
            mb.showerror(
                "需要 Python 3.10+",
                "本工具需要 Python 3.10 或更高版本运行。\n"
                "当前版本：%s\n\n请从 python.org 下载安装最新版 Python 3 后重试。"
                % sys.version.split()[0]
            )
        except Exception:
            print("[错误] 需要 Python 3.10+，当前：%s" % sys.version.split()[0])
        return

    # 延迟 import：确保低版本 Python 在版本探测后才会碰到 match-case 语法
    from .ui import singleton
    import atexit

    # 优先 PyQt6；Linux 缺少 PyQt6 时回退 Tk
    if _qt_available():
        from .ui.qt.main_window import run_qt
        # 尽早应用界面语言并安装 Qt 翻译钩子：单实例提示等前置窗口也能跟随设置语言
        try:
            from .ui.qt.i18n_qt import install as _install_i18n_hooks
            from . import translator as _translator
            from .ui.qt.settings_store import SettingsStore as _SettingsStore
            _install_i18n_hooks()
            _translator.apply_setting(_SettingsStore().get('language', 'auto'))
        except Exception:
            pass
        ok, pid = singleton.acquire()
        if not ok:
            if not _show_already_running_qt(pid, singleton):
                return
        _cleanup_legacy_068_layout()
        atexit.register(singleton.release)
        run_qt(before_show=_warn_config_degraded_qt)
        return

    from tkinter import Tk
    from .ui import MyUI

    # 高 DPI 必须在 Tk() 之前设置
    scaling = _setup_high_dpi()

    # 单实例检查：同目录只允许一个实例
    ok, pid = singleton.acquire()
    if not ok:
        # 用户清除状态锁成功时（_show_already_running 返回 True）已在本进程重新上锁，继续启动
        if not _show_already_running(pid, singleton):
            return
    _cleanup_legacy_068_layout()
    atexit.register(singleton.release)

    root = Tk()
    root.title("MTK Port Tool")
    #root.geometry("860x480")

    if scaling != 1.0:
        root.tk.call('tk', 'scaling', scaling)

    myapp = MyUI(root)
    myapp.pack(side='top', fill='both', padx=5, pady=5, expand='yes')

    root.update()
    _warn_config_degraded(root)
    root.mainloop()

