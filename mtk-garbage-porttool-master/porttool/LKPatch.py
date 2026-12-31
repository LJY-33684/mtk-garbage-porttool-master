# -*- coding: utf-8 -*-
"""兼容旧版 ``porttool.LKPatch`` 导入的转发模块。

实现位于 :mod:`porttool.core.LKPatch`。2.0 目录重构后保留本模块，
避免 ``from porttool import LKPatch`` 等旧导入方式失效。
"""
from .core.LKPatch import *  # noqa: F401,F403
from .core import LKPatch as _core_lkpatch


def __getattr__(name):
    return getattr(_core_lkpatch, name)


def __dir__():
    return sorted(set(globals()) | set(dir(_core_lkpatch)))
