# -*- coding: utf-8 -*-
"""日志类别隐藏标记。

写入日志时在文本开头附加类别标记（私用区字符包裹，不会显示给用户），
由日志接收端剥离并据此分类，用于「只看设备属性 / 只看警告 / 只看错误」过滤。

约定：
- 标记只加在**来源处**（各模块的打印点），接收端不做任何关键词猜测；
- 没有标记的行只在「全部」视图显示，不进任何过滤视图；
- 接收端（GUI 日志框 LogLabel / CLI 的 TeeLog）负责剥离标记，保证用户看不到。
"""

TAG_OPEN = '\ue000'
TAG_CLOSE = '\ue001'
KINDS = ('prop', 'warn', 'error')


def tagline(kind, text):
    """给一段日志文本打类别标记；kind 为 None 时原样返回（用于条件行）。"""
    if not kind:
        return text
    if kind not in KINDS:
        raise ValueError('未知日志类别: %r' % (kind,))
    return TAG_OPEN + kind + TAG_CLOSE + text


def split_tag(text):
    """拆出开头的类别标记，返回 (类别或 None, 去掉标记后的文本)。"""
    if text.startswith(TAG_OPEN):
        end = text.find(TAG_CLOSE, len(TAG_OPEN))
        if end > 0:
            kind = text[len(TAG_OPEN):end]
            if kind in KINDS:
                return kind, text[end + 1:]
    return None, text


def strip_tags(text):
    """去掉文本中所有类别标记（CLI / 日志文件输出用）。"""
    while TAG_OPEN in text:
        start = text.index(TAG_OPEN)
        end = text.find(TAG_CLOSE, start)
        if end < 0:
            break
        if text[start + 1:end] not in KINDS:
            break
        text = text[:start] + text[end + 1:]
    return text
