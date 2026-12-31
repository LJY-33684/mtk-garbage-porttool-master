# -*- coding: utf-8 -*-
"""兼容旧版自更新校验与外部 ``porttool.utils`` 导入的转发模块。

实现位于 :mod:`porttool.core.utils`。旧版本升级到新目录结构时，
``stage_update()`` 会检查包内是否存在 ``porttool/utils.py``，因此保留此文件。
"""
from .core.utils import *  # noqa: F401,F403