# -*- coding: utf-8 -*-
"""Qt 渲染层翻译钩子。

核心代码里的界面文案仍是简体中文；本模块在 Qt 控件构造与文本 setter 处统一
拦截，经 ``translator.translate_text`` 查表翻译，未命中（或当前为简体中文）
时原样返回，因此不会影响原有逻辑与数据。

安装一次即可（run_qt 创建主窗口前调用）。被跳过的数据类控件（如下拉框
addItem 的方案名）保持原文，避免翻译后与配置键/取值错位。
"""
from __future__ import annotations

from ... import translator

_INSTALLED = False


def install():
    """安装 Qt 文案翻译钩子（幂等）。"""
    global _INSTALLED
    if _INSTALLED:
        return True
    from PyQt6.QtGui import QAction
    from PyQt6.QtWidgets import (
        QAbstractButton,
        QCheckBox,
        QFileDialog,
        QGroupBox,
        QLabel,
        QLineEdit,
        QMenu,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QRadioButton,
        QTextEdit,
        QToolButton,
        QWidget,
    )

    tr = translator.translate_text

    def _patch_ctor(cls):
        orig = cls.__init__

        def __init__(self, *args, **kwargs):
            if args and isinstance(args[0], str):
                args = (tr(args[0]),) + args[1:]
            orig(self, *args, **kwargs)

        __init__.__name__ = '__init__'
        cls.__init__ = __init__

    def _patch_setter(cls, name):
        orig = getattr(cls, name)

        def wrapper(self, *args, **kwargs):
            if args and isinstance(args[0], str):
                args = (tr(args[0]),) + args[1:]
            return orig(self, *args, **kwargs)

        wrapper.__name__ = name
        setattr(cls, name, wrapper)

    # 构造期带文本的控件（首参为 str 才翻译）
    for cls in (QLabel, QPushButton, QCheckBox, QRadioButton, QToolButton,
                QGroupBox, QMenu, QAction, QLineEdit):
        _patch_ctor(cls)

    # 动态 setter
    _patch_setter(QLabel, 'setText')
    _patch_setter(QGroupBox, 'setTitle')
    _patch_setter(QAction, 'setText')
    _patch_setter(QMenu, 'setTitle')
    _patch_setter(QWidget, 'setWindowTitle')
    _patch_setter(QWidget, 'setToolTip')
    _patch_setter(QWidget, 'setAccessibleName')
    _patch_setter(QWidget, 'setStatusTip')
    _patch_setter(QLineEdit, 'setPlaceholderText')
    _patch_setter(QTextEdit, 'setPlaceholderText')
    _patch_setter(QPlainTextEdit, 'setPlaceholderText')
    _patch_setter(QMessageBox, 'setText')
    _patch_setter(QMessageBox, 'setInformativeText')
    # QMessageBox 在自身类里重写了 setWindowTitle，QWidget 上的钩子不会命中
    _patch_setter(QMessageBox, 'setWindowTitle')
    # QPushButton / QCheckBox / QRadioButton / QToolButton 均继承 QAbstractButton；
    # 只补 QLabel.setText 会漏掉运行时改成「移植中...」「安装更新」「已复制」等按钮文案。
    _patch_setter(QAbstractButton, 'setText')

    # QFileDialog 静态方法的标题/过滤器不经过控件 setter，这里统一翻译
    def _patch_file_dialog_static(name, str_indices):
        orig = getattr(QFileDialog, name, None)
        if orig is None:
            return

        def _wrapped(*args, **kwargs):
            args = list(args)
            for idx, key in str_indices:
                if idx < len(args) and isinstance(args[idx], str):
                    args[idx] = tr(args[idx])
                elif key in kwargs and isinstance(kwargs[key], str):
                    kwargs[key] = tr(kwargs[key])
            return orig(*args, **kwargs)

        setattr(QFileDialog, name, staticmethod(_wrapped))

    _patch_file_dialog_static('getOpenFileName',
                              ((1, 'caption'), (3, 'filter'), (4, 'initialFilter')))
    _patch_file_dialog_static('getOpenFileNames',
                              ((1, 'caption'), (3, 'filter'), (4, 'initialFilter')))
    _patch_file_dialog_static('getSaveFileName',
                              ((1, 'caption'), (3, 'filter'), (4, 'initialFilter')))
    _patch_file_dialog_static('getExistingDirectory', ((1, 'caption'),))
    _patch_file_dialog_static('getExistingDirectoryUrl', ((1, 'caption'),))

    # QMessageBox.addButton(str, role)
    orig_add_button = QMessageBox.addButton

    def _add_button(self, *args, **kwargs):
        if args and isinstance(args[0], str):
            args = (tr(args[0]),) + args[1:]
        return orig_add_button(self, *args, **kwargs)

    QMessageBox.addButton = _add_button

    # QMenu.addAction(text) 在 C++ 侧直接创建 QAction，绕过 QAction 构造/setText 钩子
    orig_menu_add_action = QMenu.addAction

    def _menu_add_action(self, *args, **kwargs):
        args = list(args)
        if args:
            if isinstance(args[0], str):
                args[0] = tr(args[0])
            elif len(args) >= 2 and isinstance(args[1], str):
                args[1] = tr(args[1])
        if isinstance(kwargs.get('text'), str):
            kwargs['text'] = tr(kwargs['text'])
        return orig_menu_add_action(self, *args, **kwargs)

    QMenu.addAction = _menu_add_action

    # 静态弹窗（标题、正文及后续字符串参数如按钮文本均纳入翻译）
    for fname in ('information', 'warning', 'critical', 'question', 'about'):
        orig_static = getattr(QMessageBox, fname, None)
        if orig_static is None:
            continue

        def _make_static(fn):
            def _static(cls_or_parent, *args, **kwargs):
                args = list(args)
                for i, arg in enumerate(args):
                    if isinstance(arg, str):
                        args[i] = tr(arg)
                for key in ('title', 'text'):
                    if isinstance(kwargs.get(key), str):
                        kwargs[key] = tr(kwargs[key])
                return fn(cls_or_parent, *args, **kwargs)

            return staticmethod(_static)

        setattr(QMessageBox, fname, _make_static(orig_static))

    _INSTALLED = True
    return True


def is_installed():
    return _INSTALLED
