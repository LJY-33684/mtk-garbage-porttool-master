# -*- coding: utf-8 -*-
"""界面设置的持久化存储。

配置文件保存在用户目录（Windows 为 ``%APPDATA%/MTKPortTool/settings.json``，
Linux 为 ``$XDG_CONFIG_HOME/mtk-porttool/settings.json`` 或
``~/.config/mtk-porttool/settings.json``），不在程序安装目录内，
因此程序更新/覆盖解压不会影响已有设置。

测试或便携场景可用环境变量 ``MTK_PORTTOOL_CONFIG_DIR`` 指定目录，
或 ``MTK_PORTTOOL_SETTINGS_FILE`` 直接指定文件路径。
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from ..update import AUTO_SOURCE, UPDATE_SOURCE_CHOICES
from ... import translator

SETTINGS_FILENAME = 'settings.json'
SETTINGS_SCHEMA_VERSION = 1

DEFAULT_SETTINGS = {
    'update_source': AUTO_SOURCE,
    'auto_check_update': True,
    'last_page': 'port',
    'theme_mode': 'system',
    'language': 'auto',
    'feedback_expanded': False,
}

THEME_MODE_CHOICES = ('system', 'dark', 'light')
LANGUAGE_AUTO = 'auto'


def settings_file_path():
    """返回当前平台的设置文件路径（不自动创建）。"""
    override = os.environ.get('MTK_PORTTOOL_SETTINGS_FILE', '').strip()
    if override:
        return Path(override).expanduser()
    override_dir = os.environ.get('MTK_PORTTOOL_CONFIG_DIR', '').strip()
    if override_dir:
        return Path(override_dir).expanduser() / SETTINGS_FILENAME
    if os.name == 'nt':
        base = os.environ.get('APPDATA')
        if base:
            return Path(base) / 'MTKPortTool' / SETTINGS_FILENAME
        return Path.home() / 'AppData' / 'Roaming' / 'MTKPortTool' / SETTINGS_FILENAME
    base = os.environ.get('XDG_CONFIG_HOME')
    if base:
        return Path(base) / 'mtk-porttool' / SETTINGS_FILENAME
    return Path.home() / '.config' / 'mtk-porttool' / SETTINGS_FILENAME


class SettingsStore:
    """简单的 JSON 键值设置存储，写入采用临时文件 + 原子替换。"""

    def __init__(self, path=None):
        self.path = Path(path) if path else settings_file_path()
        self._data = dict(DEFAULT_SETTINGS)
        self.load_error = ''
        self.load()

    # ------------------------------------------------------------------
    # 读写
    # ------------------------------------------------------------------
    def load(self):
        """读取配置文件；文件不存在或损坏时回退默认值，不抛异常。"""
        self._data = dict(DEFAULT_SETTINGS)
        self.load_error = ''
        try:
            if not self.path.is_file():
                return self._data
            raw = self.path.read_text(encoding='utf-8')
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ValueError('设置文件顶层必须是 JSON 对象')
            self._data = self._sanitize(obj)
        except Exception as exc:  # noqa: BLE001
            self.load_error = str(exc)
            self._data = dict(DEFAULT_SETTINGS)
        return self._data

    def _sanitize(self, obj):
        """只接受已知字段并校正非法取值，避免脏配置影响界面。"""
        data = dict(DEFAULT_SETTINGS)
        source = obj.get('update_source', data['update_source'])
        if source in UPDATE_SOURCE_CHOICES:
            data['update_source'] = source
        auto_check = obj.get('auto_check_update', data['auto_check_update'])
        if isinstance(auto_check, bool):
            data['auto_check_update'] = auto_check
        feedback_expanded = obj.get('feedback_expanded', data['feedback_expanded'])
        if isinstance(feedback_expanded, bool):
            data['feedback_expanded'] = feedback_expanded
        last_page = obj.get('last_page', data['last_page'])
        if isinstance(last_page, str) and last_page in ('port', 'lk', 'oppo', 'settings'):
            data['last_page'] = last_page
        theme_mode = obj.get('theme_mode', data['theme_mode'])
        if isinstance(theme_mode, str) and theme_mode in THEME_MODE_CHOICES:
            data['theme_mode'] = theme_mode
        language = obj.get('language', data['language'])
        if isinstance(language, str):
            if translator.is_auto(language):
                data['language'] = LANGUAGE_AUTO
            else:
                canon = translator.normalize_language(language)
                if canon is not None:
                    data['language'] = canon
        return data

    def save(self):
        """原子写入配置文件；返回 True/False，失败时保留原文件。"""
        tmp_path = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                'version': SETTINGS_SCHEMA_VERSION,
                **self._data,
            }
            fd, tmp_name = tempfile.mkstemp(
                prefix='.settings_', suffix='.tmp', dir=str(self.path.parent))
            tmp_path = Path(tmp_name)
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
                f.write('\n')
            os.replace(tmp_path, self.path)
            tmp_path = None
            return True
        except Exception:  # noqa: BLE001
            try:
                if tmp_path is not None and tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
            return False

    # ------------------------------------------------------------------
    # 访问接口
    # ------------------------------------------------------------------
    def get(self, key, default=None):
        return self._data.get(key, DEFAULT_SETTINGS.get(key, default))

    def set(self, key, value, save=True):
        if key not in DEFAULT_SETTINGS:
            raise KeyError('未知设置项: %s' % key)
        sanitized = self._sanitize({**self._data, key: value})
        changed = sanitized.get(key) != self._data.get(key)
        self._data = sanitized
        ok = True
        if save and changed:
            ok = self.save()
        return ok

    def update(self, values, save=True):
        for key, value in values.items():
            if key in DEFAULT_SETTINGS:
                self.set(key, value, save=False)
        return self.save() if save else True

    def as_dict(self):
        return dict(self._data)

    def reset_to_defaults(self, save=True):
        """恢复全部默认设置（并写回配置文件）。"""
        self._data = dict(DEFAULT_SETTINGS)
        if save:
            return self.save()
        return True