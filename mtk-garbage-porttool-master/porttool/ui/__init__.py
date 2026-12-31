# -*- coding: utf-8 -*-
"""图形界面（PyQt6 主界面，Linux 缺 PyQt6 时回退 Tk）、更新与单实例管理。"""

__all__ = ['MyUI']


def __getattr__(name):
    # 延迟导入 Tk UI：走 PyQt6 路径时不强制依赖 tkinter（部分 Linux 发行版未预装）
    if name == 'MyUI':
        from .tk_ui import MyUI
        return MyUI
    raise AttributeError('module %r has no attribute %r' % (__name__, name))
