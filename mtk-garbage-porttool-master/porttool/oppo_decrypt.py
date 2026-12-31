# -*- coding: utf-8 -*-
"""兼容旧版 ``porttool.oppo_decrypt`` 导入的转发模块。

实现位于 :mod:`porttool.core.oppo_decrypt`。2.0 目录重构后保留本模块，
避免 ``from porttool import oppo_decrypt`` 及 ``from porttool.oppo_decrypt
import _rmtree`` 等旧导入方式失效。
"""
from .core.oppo_decrypt import *  # noqa: F401,F403
from .core import oppo_decrypt as _core_oppo_decrypt


def __getattr__(name):
    return getattr(_core_oppo_decrypt, name)


def __dir__():
    return sorted(set(globals()) | set(dir(_core_oppo_decrypt)))
