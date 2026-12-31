# -*- coding: utf-8 -*-
"""兼容旧版 ``porttool.configs`` 导入的转发模块。

实现位于 :mod:`porttool.core.configs`。2.0 目录重构后保留本模块，
避免外部脚本或 MIO 插件沿用旧导入路径时报 ``ModuleNotFoundError``。
"""
from .core.configs import *  # noqa: F401,F403
from .core import configs as _core_configs


def __getattr__(name):
    return getattr(_core_configs, name)


def __dir__():
    return sorted(set(globals()) | set(dir(_core_configs)))
