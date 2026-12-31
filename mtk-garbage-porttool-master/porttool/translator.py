# -*- coding: utf-8 -*-
"""多语言翻译层（渲染层翻译）。

设计要点：
- 核心代码、日志源、CLI 输出保持简体中文原文，不在业务逻辑里改写文案；
- UI 文案、日志框、CLI 日志在“渲染层”统一调用本模块查表翻译；
- 语言表是静态 JSON（porttool/translations/<code>.json），运行时不依赖任何
  翻译库或网络；未命中时按回退链返回原文（简体中文），不翻译也不影响功能。

回退链：
- 一般语言：当前语言 -> 英文 -> 简体中文原文
- zh-TW 特例：当前语言(zh-TW) -> 简体中文原文（缺失时不回退英文）

模板机制：
- 动态文案（f-string / % 格式化 / str.format）在抽取时转成 ``{0}`` ``{1}``
  占位符模板作为 key（与静态文案同表）；运行时先精确查表，再按 ``{N}``
  生成的正则做模板匹配并回填参数。
"""
from __future__ import annotations

import json
import os
import re
import sys

DEFAULT_LANGUAGE = 'zh-CN'
FALLBACK_LANGUAGE = 'en'
AUTO_LANGUAGE = 'auto'

_TRANSLATIONS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'translations')

# 语言代码归一化别名（大小写不敏感，下划线等同连字符）
_ALIASES = {
    'zh': 'zh-CN', 'zh-cn': 'zh-CN', 'zh-hans': 'zh-CN', 'zh-hans-cn': 'zh-CN',
    'zh-sg': 'zh-CN', 'zh-hans-sg': 'zh-CN',
    'zh-tw': 'zh-TW', 'zh-hk': 'zh-TW', 'zh-mo': 'zh-TW',
    'zh-hant': 'zh-TW', 'zh-hant-tw': 'zh-TW', 'zh-hant-hk': 'zh-TW',
    'zh-hant-mo': 'zh-TW',
    'en': 'en', 'en-us': 'en', 'en-gb': 'en', 'en-au': 'en', 'en-ca': 'en',
    'ja': 'ja', 'ja-jp': 'ja',
    'ko': 'ko', 'ko-kr': 'ko',
    'ru': 'ru', 'ru-ru': 'ru',
    'vi': 'vi', 'vi-vn': 'vi',
    'id': 'id', 'id-id': 'id', 'in': 'id',
    'pt': 'pt-BR', 'pt-br': 'pt-BR',
    'es': 'es', 'es-es': 'es', 'es-419': 'es',
    'de': 'de', 'de-de': 'de',
    'th': 'th', 'th-th': 'th',
}

# 语言自称（下拉栏显示）与展示顺序；实际可用语言以 translations/*.json 为准
LANG_ORDER = (
    'zh-CN', 'zh-TW', 'en', 'ja', 'ko', 'ru', 'vi', 'id',
    'pt-BR', 'es', 'de', 'th',
)
LANG_NAMES = {
    'zh-CN': '简体中文',
    'zh-TW': '繁體中文',
    'en': 'English',
    'ja': '日本語',
    'ko': '한국어',
    'ru': 'Русский',
    'vi': 'Tiếng Việt',
    'id': 'Bahasa Indonesia',
    'pt-BR': 'Português (Brasil)',
    'es': 'Español',
    'de': 'Deutsch',
    'th': 'ไทย',
}

_HAN_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff]')
_PLACEHOLDER_RE = re.compile(r'\{(\d+)\}')

_current = DEFAULT_LANGUAGE
_tables = {}        # lang -> {zh_key: translated}
_norm_tables = {}   # lang -> {去掉首尾空白后的 zh_key: 去掉首尾空白的译文}
_tpl_cache = {}     # lang -> [(min_len, key_len, regex, key), ...]
_memo = {}          # 最近一次语言下的翻译缓存（原始文本 -> 译文）
_depth = [0]        # 模板占位符嵌套翻译的递归深度保护


# ---------------------------------------------------------------------------
# 语言代码归一化与系统语言检测
# ---------------------------------------------------------------------------
def normalize_language(code):
    """把任意语言代码规范化为受支持的规范代码；无法识别返回 None。"""
    if not code:
        return None
    s = str(code).strip().lower().replace('_', '-')
    if not s:
        return None
    s = s.split('.', 1)[0].split('@', 1)[0]
    if s in _ALIASES:
        return _ALIASES[s]
    if s in ('c', 'posix'):
        return None
    head = s.split('-', 1)[0]
    if head == 'zh':
        if any(tag in s for tag in ('hant', 'tw', 'hk', 'mo')):
            return 'zh-TW'
        return 'zh-CN'
    return _ALIASES.get(head)


def available_languages():
    """扫描 translations/*.json 返回可用语言代码列表（按 LANG_ORDER 排序）。"""
    found = set()
    try:
        for fn in os.listdir(_TRANSLATIONS_DIR):
            if fn.lower().endswith('.json'):
                canon = normalize_language(fn[:-5])
                if canon:
                    found.add(canon)
    except OSError:
        pass
    found.add(DEFAULT_LANGUAGE)
    ordered = [code for code in LANG_ORDER if code in found]
    ordered += sorted(code for code in found if code not in LANG_ORDER)
    return ordered


def detect_system_language(fallback=FALLBACK_LANGUAGE):
    """检测系统语言并返回受支持的规范代码；识别不了返回 fallback。"""
    raw = ''
    try:
        if sys.platform.startswith('win'):
            try:
                import ctypes
                buf = ctypes.create_unicode_buffer(128)
                n = ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 128)
                if n:
                    raw = buf.value
            except Exception:
                raw = ''
        elif sys.platform == 'darwin':
            try:
                import subprocess
                proc = subprocess.run(
                    ['defaults', 'read', '-g', 'AppleLanguages'],
                    capture_output=True, text=True, timeout=2)
                m = re.search(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*', proc.stdout or '')
                if m:
                    raw = m.group(0)
            except Exception:
                raw = ''
        else:
            for var in ('LC_ALL', 'LC_MESSAGES', 'LANG'):
                val = os.environ.get(var, '') or ''
                if val and val.strip() not in ('C', 'POSIX'):
                    raw = val
                    break
    except Exception:
        raw = ''
    if not raw:
        try:
            import locale
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                raw = locale.getlocale()[0] or ''
        except Exception:
            raw = ''
    canon = normalize_language(raw) if raw else None
    return canon or fallback


# ---------------------------------------------------------------------------
# 语言表加载
# ---------------------------------------------------------------------------
def _load_table(lang):
    if lang in _tables:
        return _tables[lang]
    data = {}
    if lang != DEFAULT_LANGUAGE:
        path = os.path.join(_TRANSLATIONS_DIR, lang + '.json')
        if os.path.isfile(path):
            try:
                with open(path, 'r', encoding='utf-8') as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict):
                    data = {
                        str(k): str(v) for k, v in raw.items()
                        if isinstance(k, str) and isinstance(v, str)
                        and not k.startswith('_')
                    }
            except Exception:
                data = {}
    _tables[lang] = data
    return data


def _load_norm_table(lang):
    """加载翻译表并做首尾空白归一化。

    源码里的文案常带缩进、前导换行或行尾换行，而日志渲染层（LogHub/TeeLog）
    可能按行切分或由调用方补缩进；统一用 strip 后的键值查表，外层空白由调用
    前后的原文保留，避免因空白差异漏翻。
    """
    if lang in _norm_tables:
        return _norm_tables[lang]
    raw = {}
    for k, v in _load_table(lang).items():
        ks = k.strip()
        if ks and ks not in raw:
            raw[ks] = v.strip()
    _norm_tables[lang] = raw
    return raw


def _templates_for(lang):
    """返回当前语言可用的模板匹配列表（含回退语言），按模板长度降序。"""
    if lang in _tpl_cache:
        return _tpl_cache[lang]
    keys = set(_load_norm_table(lang).keys())
    if lang != 'zh-TW':
        keys |= set(_load_norm_table(FALLBACK_LANGUAGE).keys())
    compiled = []
    for key in keys:
        if not _PLACEHOLDER_RE.search(key):
            continue
        parts = _PLACEHOLDER_RE.split(key)
        pattern_parts = []
        min_len = 0
        groups = 0
        for i, part in enumerate(parts):
            if i % 2 == 0:
                pattern_parts.append(re.escape(part))
                min_len += len(part)
            else:
                # 允许空参数：如“文件%s未选择或不存在” % '' 得到“文件未选择或不存在”，
                # 仍应能命中“文件{0}未选择或不存在”模板。
                pattern_parts.append('(.*?)')
                groups += 1
        if groups == 0:
            continue
        try:
            # 不用 re.S：占位符不应跨行吞掉整段多行文本（如自定义 tooltip），
            # 否则会阻止 translate_text 退化为逐行翻译；模板自带 \n 时字面换行仍可正常匹配。
            rx = re.compile('^' + ''.join(pattern_parts) + '$')
        except re.error:
            continue
        compiled.append((min_len, len(key), rx, key))
    # 优先匹配字面量更长（更具体）的模板，避免通用模板抢先吃掉专用模板
    compiled.sort(key=lambda x: (-x[0], -x[1], x[3]))
    _tpl_cache[lang] = compiled
    return compiled


# ---------------------------------------------------------------------------
# 语言切换
# ---------------------------------------------------------------------------
def _unsupported_language_warning(raw):
    """构造未知语言提示：按当前/系统语言渲染，并列出支持的语言代码。"""
    key = '[提示] 不支持的语言代码 "{0}"，已回退为简体中文；支持的语言代码：{1}'
    codes = ', '.join(available_languages())
    lang = _current
    if lang == DEFAULT_LANGUAGE:
        try:
            detected = detect_system_language(fallback=FALLBACK_LANGUAGE)
        except Exception:
            detected = FALLBACK_LANGUAGE
        if detected and detected != DEFAULT_LANGUAGE:
            lang = detected
    if lang == DEFAULT_LANGUAGE:
        tpl = key
    else:
        tpl = _load_norm_table(lang).get(key)
        if tpl is None:
            tpl = _load_norm_table(FALLBACK_LANGUAGE).get(key)
        if tpl is None:
            tpl = key
    try:
        return tpl.format(raw, codes)
    except Exception:
        return key.format(raw, codes)


def set_language(code, warn=True):
    """设置当前语言并返回实际生效的规范代码。

    - None / 空 / 'zh-CN' 等合法代码：直接生效；
    - 'auto' / 'system'：按系统语言自动识别；
    - 未支持的语言代码：warn=True 时向 stderr 打印提示（含支持的语言代码列表）
      并回退简体中文，不抛异常。
    """
    global _current
    raw = '' if code is None else str(code).strip()
    if not raw:
        resolved = DEFAULT_LANGUAGE
    elif raw.lower() in (AUTO_LANGUAGE, 'system'):
        resolved = detect_system_language()
    else:
        canon = normalize_language(raw)
        if canon is None:
            if warn:
                try:
                    sys.stderr.write(_unsupported_language_warning(raw) + '\n')
                except Exception:
                    pass
            canon = DEFAULT_LANGUAGE
        resolved = canon
    if resolved != _current or _memo:
        _memo.clear()
    _current = resolved
    return resolved


def apply_setting(value, warn=False):
    """按设置项应用语言（可为 auto）。"""
    return set_language(value, warn=warn)


def get_language():
    return _current


def is_auto(setting_value):
    """设置项取值是否为「跟随系统」。"""
    return str(setting_value or '').strip().lower() in (AUTO_LANGUAGE, 'system', '')


def setting_value_for_current():
    """当前界面语言对应的下拉初始化值（无法判断时给 auto）。"""
    return _current


# ---------------------------------------------------------------------------
# 翻译查询
# ---------------------------------------------------------------------------
def _translate_group(text):
    """翻译模板占位符捕获到的动态文本（如中文状态/开关值/嵌套模板）。"""
    if not isinstance(text, str) or not text:
        return text
    if not _HAN_RE.search(text):
        # 仅对带全角括号的片段做查表（例如“（GCC 4.8）”），其余纯 ASCII 不动
        if not any(ch in text for ch in '（）'):
            return text
    if _depth[0] >= 4:
        return text
    _depth[0] += 1
    try:
        lead = text[:len(text) - len(text.lstrip())]
        trail = text[len(text.rstrip()):]
        body = text.strip()
        # 先查精确词条（例如“主板/芯片”“img镜像”），避免被路径判断跳过
        direct = _load_norm_table(_current).get(body)
        if direct is None and _current != 'zh-TW':
            direct = _load_norm_table(FALLBACK_LANGUAGE).get(body)
        if direct is not None:
            return lead + direct + trail
        # 路径/文件名里的中文按约定不处理，避免误伤
        if '\\' in body or '/' in body:
            return text
        out, matched = _translate_core(body)
        if matched:
            return lead + out + trail
        return text
    except Exception:
        return text
    finally:
        _depth[0] -= 1


def _lookup_template(key, groups):
    lang = _current
    tpl = _load_norm_table(lang).get(key)
    if tpl is None and lang != 'zh-TW':
        tpl = _load_norm_table(FALLBACK_LANGUAGE).get(key)
    if tpl is None:
        return None
    try:
        values = [_translate_group(g) for g in groups]
        out = tpl.format(*values)
        if any(v == '' for v in values):
            # 空占位符会在译文里留下多余空格（如 "File  is not..."），统一合并
            out = re.sub(r'[ \t]{2,}', ' ', out)
        return out
    except Exception:
        return None


def _translate_core(core):
    """翻译已去掉首尾空白的 core；返回 (译文, 是否命中)。"""
    lang = _current
    val = _load_norm_table(lang).get(core)
    if val is not None:
        return val, True
    if lang != 'zh-TW':
        val = _load_norm_table(FALLBACK_LANGUAGE).get(core)
        if val is not None:
            return val, True
    core_len = len(core)
    for min_len, _key_len, rx, key in _templates_for(lang):
        if core_len < min_len:
            continue
        m = rx.match(core)
        if m is not None:
            val = _lookup_template(key, m.groups())
            if val is not None:
                return val, True
    return core, False


def _might_need_translate(text):
    if _HAN_RE.search(text):
        return True
    # 无汉字但属于树状信息行时仍需规范化全角冒号（如“├─ cmdline：0x...”）
    return ('├─' in text or '└─' in text) and '：' in text


def _translate_one(text):
    """翻译单行/单块文本（保留其首尾空白）；返回 (译文, 是否命中)。"""
    if not isinstance(text, str) or not text:
        return text, False
    if _current == DEFAULT_LANGUAGE:
        return text, False
    if not _might_need_translate(text):
        return text, False
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    body = text.strip()
    if not body:
        return text, False
    try:
        out, matched = _translate_core(body)
    except Exception:
        return text, False
    if matched:
        return lead + out + trail, True
    # 兼容调用方在日志行前加的状态符号/树状引导符（如“✓ 补丁A ...”“• 该函数…”）
    try:
        prefix = ''
        rest = body
        while True:
            m = re.match(r'^([│|✔✓•·!！\-–—*]+[ \t]*)(.+)$', rest, re.S)
            if not m:
                break
            prefix += m.group(1)
            rest = m.group(2)
        if prefix and _HAN_RE.search(rest):
            out2, matched2 = _translate_core(rest.strip())
            if matched2:
                return lead + prefix + out2 + trail, True
    except Exception:
        pass
    return text, False


def translate_text(text):
    """渲染层翻译入口：整块模板 -> 单行/逐行回退；保留首尾空白与换行结构。"""
    if not isinstance(text, str) or not text:
        return text
    if _current == DEFAULT_LANGUAGE:
        return text
    if not _might_need_translate(text):
        return text
    cached = _memo.get(text)
    if cached is not None:
        return cached
    out, matched = _translate_one(text)
    if not matched and '\n' in text:
        # 多行块整体没有对应模板时，退化为逐行翻译（保持每行换行符不变）
        pieces = text.split('\n')
        changed = False
        translated = []
        for idx, part in enumerate(pieces):
            line_out, line_matched = _translate_one(part)
            if line_matched:
                changed = True
            translated.append(line_out if line_matched else part)
        if changed:
            out = '\n'.join(translated)
        else:
            out = text
    if len(_memo) >= 8192:
        _memo.clear()
    _memo[text] = out
    return out


def tr(text):
    """UI 文案翻译（与 translate_text 等价，语义更贴近“界面文本”）。"""
    return translate_text(text)
