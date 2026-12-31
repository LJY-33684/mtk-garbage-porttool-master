# -*- coding: utf-8 -*-
"""
MTK LK 去警告补丁 —— 移植工具集成版

逻辑来自 mtk-lk-warning-patch 仓库（lk_core.py），随移植工具整体分发，
除标准库外零依赖，可直接 import 调用。

用途：一键去除 MTK lk.img / lk.bin 镜像的 Orange/Red State + dm-verity
开机警告和 5 秒启动延时。

参考: https://www.hovatek.com/forum/thread-31664.html
"""
from __future__ import annotations

import hashlib
import os
import time
import struct
from typing import Dict, List, Optional, Tuple
from .logtag import tagline

# ----------------------------------------------------------------------------
# 常量
# ----------------------------------------------------------------------------
MAGIC = 0x58881688
EXT_MAGIC = 0x58891689
PART_SIZE = 0x100000                      # lk 分区大小 1MB

# 5 秒延时 / 警告分发函数的特征码
SIG_PRE_A10 = bytes.fromhex('7B441B681B68012B')      # Android 10 以下
SIG_A10PLUS = bytes.fromhex('7B441B681B68022B')      # Android 10 及以上
SIGS = [('Android 10 以下', SIG_PRE_A10),
        ('Android 10 及以上', SIG_A10PLUS)]

PATCH_A_LEAD = bytes.fromhex('08B5002008BD')         # push {r3,lr}; movs r0,#0; pop {r3,pc}
PREFIX = bytes.fromhex('08B5')                       # 命中处前 4 字节必须是 08B5****

# 警告文本（补丁 B 要清空的内容）
# 注意：不要把 "work properly" 这类通用片段单独列为 key——它还会出现在
# “wrong setting / device is corrupt”等未被补丁 A 接管的提示里，作为全局
# 残留计数会导致永远误报残留（实际警告文本里它紧跟在 "may not" 之后，
# 位于清空区间 [起始, guard) 内，无需单列）。
WARN_KEYS = [
    b'Orange State',
    b'Red State',
    b'Your device will boot in 5 seconds',
    b"Your device has been unlocked and can't be trusted",
    b'Your device has failed verification and may not',
]

# 内核启动参数 —— 绝对不能动
GUARD_KEYS = [
    b'androidboot.verifiedbootstate',
    b'androidboot.veritymode',
    b'androidboot.atm',
]


# ----------------------------------------------------------------------------
# 工具函数
# ----------------------------------------------------------------------------
def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def find_all(data: bytes, needle: bytes) -> List[int]:
    out, s = [], 0
    while True:
        i = data.find(needle, s)
        if i < 0:
            return out
        out.append(i)
        s = i + 1


def cstr(data: bytes, off: int, limit: int = 96) -> str:
    if not (0 <= off < len(data)):
        return ''
    e = data.find(b'\0', off)
    if e < 0 or e - off > limit:
        e = off + limit
    return data[off:e].decode('utf-8', 'replace').replace('\n', ' ').strip()


def warn_block_text(data: bytes, start: int, end: int) -> str:
    """提取清空区间 [start, end) 里的全部可读文本行（按 NUL 分隔的多条字符串）。

    有些 LK 把一条完整警告拆成多行/多个 C 字符串（例如 5 秒撤回提示后面
    紧跟 Please download ... / or disable verified boot. 等说明），只显示
    起点处的 cstr 看上去像“后面还有词没扫到”。这里把区间内非空文本行用
    ' / ' 连起来，供扫描日志完整展示。
    """
    parts = []
    for raw in data[start:end].split(b'\0'):
        text = raw.decode('utf-8', 'replace').replace('\r', '').strip()
        if text:
            text = ' '.join(text.splitlines()).strip()
            if text:
                parts.append(text)
    return ' / '.join(parts)


def diff_ranges(a: bytes, b: bytes) -> List[Tuple[int, int]]:
    """返回 [a, b] 中所有不同的连续区间 (start, end_inclusive)"""
    out, s = [], None
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            if s is None:
                s = i
        elif s is not None:
            out.append((s, i - 1))
            s = None
    if s is not None:
        out.append((s, min(len(a), len(b)) - 1))
    return out


# ----------------------------------------------------------------------------
# 解析
# ----------------------------------------------------------------------------
def parse_header(data: bytes) -> Dict:
    if len(data) < 0x38:
        return {'valid': False, 'reason': '文件太小'}
    magic, size = struct.unpack_from('<II', data, 0)
    ext = struct.unpack_from('<I', data, 0x30)[0]
    name = data[8:20].split(b'\0')[0].decode('latin1', 'replace')
    return {
        'valid': magic == MAGIC,
        'magic': magic,
        'size': size,
        'ext_magic': ext,
        'name': name,
        'reason': '' if magic == MAGIC else 'magic 不匹配（可能不是 MTK LK 镜像）',
    }


def find_patch_a(data: bytes) -> Optional[Dict]:
    """定位警告分发函数（教程方法二的特征码）"""
    for arch, sig in SIGS:
        for sig_off in find_all(data, sig):
            pre = data[sig_off - 4:sig_off]
            if len(pre) == 4 and pre[:2] == PREFIX:
                off = sig_off - 4
                old12 = bytes(data[off:off + 12])
                if len(old12) < 12:
                    continue
                new12 = PATCH_A_LEAD + old12[6:12]
                return {
                    'offset': off,
                    'sig_offset': sig_off,
                    'arch': arch,
                    'old12': old12,
                    'new12': new12,
                }
    return None


def find_warnings(data: bytes) -> List[Tuple[int, int, str]]:
    """返回需要清空的文本区间 [(start, end_exclusive, 文本)]"""
    found = []
    for k in WARN_KEYS:
        for i in find_all(data, k):
            found.append((i, len(k)))
    if not found:
        return []
    found.sort()
    guard = data.find(GUARD_KEYS[0])
    out = []
    for n, (s, klen) in enumerate(found):
        if n + 1 < len(found):
            e = found[n + 1][0]
        elif guard > s:
            # 最后一段警告一直清到首个内核参数之前：同一条提示常被拆成多个
            # 相邻的 C 字符串（续行说明/撤回倒计时），只清到首个字符串末尾
            # 会留下“Please download ... / or disable verified boot”等残句
            e = guard
        else:
            e = s + klen + 1
        if guard > 0:
            e = min(e, guard)
        if e > s:
            out.append((s, e, warn_block_text(data, s, e)))
    return out


def scan(data: bytes) -> Dict:
    """完整扫描，供界面展示"""
    hdr = parse_header(data)
    warns = [(s, t) for s, _e, t in find_warnings(data)]
    p = find_patch_a(data)
    already = bool(find_all(data, PATCH_A_LEAD)) and p is None
    params = {}
    for g in GUARD_KEYS:
        vals = []
        for i in find_all(data, g):
            vals.append(cstr(data, i))
        params[g.decode()] = vals
    # 尾部填充
    tail_off = 0x200 + hdr.get('size', 0)
    tail = data[tail_off:] if 0 < tail_off < len(data) else b''
    tail_nonzero = sum(1 for b in tail if b != 0)
    # 适配结论：一眼判断该镜像能否打补丁
    if not hdr['valid']:
        if not any(data):
            fit, fit_ok = '不匹配（全零文件，疑似空占位槽位，无需打补丁）', False
        else:
            fit, fit_ok = '不匹配（非 MTK LK 镜像：magic 错误）', False
    elif p:
        fit, fit_ok = '适配（%s平台，可打补丁）' % p['arch'], True
    elif already:
        fit, fit_ok = '已打过补丁（无原始特征码）', True
    elif not warns:
        fit, fit_ok = '不匹配（无特征码且无警告文本，可能是空占位文件）', False
    else:
        fit, fit_ok = '不匹配（特征码未找到，该镜像不支持去延时）', False
    return {
        'size': len(data),
        'md5': md5(data),
        'header': hdr,
        'warnings': warns,
        'patch_a': p,
        'already_patched': already,
        'params': params,
        'payload_end': tail_off,
        'tail_nonzero': tail_nonzero,
        'fit': fit,
        'fit_ok': fit_ok,
    }


# ----------------------------------------------------------------------------
# 打补丁
# ----------------------------------------------------------------------------
def apply(data: bytes, patch_a: bool = True, patch_b: bool = True):
    """返回 (新数据, 日志列表[(级别, 文本)])"""
    d = bytearray(data)
    log: List[Tuple[str, str]] = []

    if patch_a:
        p = find_patch_a(d)
        if p is None:
            if find_all(d, PATCH_A_LEAD):
                log.append(('warn', '补丁A：特征码未找到，但检测到已打补丁的痕迹，跳过'))
            else:
                log.append(('warn', '补丁A：未找到 5 秒延时特征码，镜像可能不匹配，跳过'))
        else:
            d[p['offset']:p['offset'] + 12] = p['new12']
            log.append(('ok', '补丁A @0x%06X  %s -> %s  (%s)'
                        % (p['offset'], p['old12'].hex().upper(),
                           p['new12'].hex().upper(), p['arch'])))
            log.append(('info', '       该函数是橙/红状态警告分发器，改为 return 0 后'
                                '警告文本与 5 秒等待一并跳过'))
    else:
        log.append(('info', '补丁A：未启用'))

    if patch_b:
        ws = find_warnings(d)
        if not ws:
            log.append(('warn', '补丁B：未找到警告文本（可能已清空）'))
        for s, e, t in ws:
            d[s:e] = b'\x00' * (e - s)
            log.append(('ok', '补丁B @0x%06X-0x%06X (%2d 字节) 清空: %s'
                        % (s, e - 1, e - s, t[:46])))
        log.append(('info', '       内核参数 androidboot.* 未改动'))
    else:
        log.append(('info', '补丁B：未启用'))

    return bytes(d), log


# ----------------------------------------------------------------------------
# 校验
# ----------------------------------------------------------------------------
def verify(orig: bytes, new: bytes) -> Dict:
    r = {
        'size_same': len(orig) == len(new),
        'diff_ranges': diff_ranges(orig, new),
        'header_ok': orig[:0x50] == new[:0x50],
        'guards': {},
        'residual': {},
        'patch_a_ok': False,
        'md5_orig': md5(orig),
        'md5_new': md5(new),
    }
    for g in GUARD_KEYS:
        r['guards'][g.decode()] = (orig.count(g), new.count(g))
    for k in WARN_KEYS:
        r['residual'][k.decode()] = new.count(k)

    # 反汇编验证（capstone 可选）
    p = find_patch_a(orig)
    if p:
        seg = new[p['offset']:p['offset'] + 6]
        r['patch_a_ok'] = seg == PATCH_A_LEAD
        r['patch_a_offset'] = p['offset']
    return r


def disasm_patch(data: bytes, offset: int, count: int = 5) -> List[str]:
    """尝试反汇编补丁点，需要 capstone；不可用时返回空列表"""
    try:
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    except ImportError:
        return []
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    out = []
    p = offset
    end = offset + 0x20
    while p < end and len(out) < count:
        got = False
        for ins in md.disasm(data[p:end], p):
            out.append('%06X  %-8s %s' % (ins.address, ins.mnemonic, ins.op_str))
            p = ins.address + ins.size
            got = True
            break
        if not got:
            p += 2
    return out


# ----------------------------------------------------------------------------
# 文件辅助
# ----------------------------------------------------------------------------
LK_NAMES = ['lk.img', 'lk2.img', 'lk.bin', 'lk2.bin',
            'lk_a.img', 'lk_b.img', 'lk_a.bin', 'lk_b.bin']

# 本次输出目录：out/<时间戳>-<固件目录指纹>/（按固件目录分别生成并缓存；
# 同一次运行换固件目录会得到各自独立的输出目录，避免互相覆盖）
_OUT_TS_BY_FOLDER: Dict[str, str] = {}

# 备份/补丁产物的归属元数据后缀：记录源镜像绝对路径与内容 MD5，还原/校验时据此核对归属
META_SUFFIX = '.meta.json'


def _folder_key(folder: Optional[str]) -> str:
    """固件目录指纹：规范化绝对路径的 sha1 前 6 位（同一目录稳定、不同目录不同）"""
    norm = os.path.normcase(os.path.abspath(folder or os.getcwd()))
    return hashlib.sha1(norm.encode('utf-8', 'ignore')).hexdigest()[:6]


def _out_dir(folder: Optional[str] = None, create: bool = True) -> str:
    """返回该固件目录对应的输出目录 out/<时间戳>-<指纹>/，首次访问时创建。

    folder 省略时取当前工作目录（兼容旧调用）。时间戳与主工具/OPPO 输出目录统一使用
    全角冒号分隔时分秒（Windows 文件名禁止半角 ':'，全角 '：' 可正常创建并与现有
    out/ 目录命名风格保持一致）。
    create=False 只算路径不建目录（校验 / 还原这类只读操作不该在 out/ 下留下空目录）。
    """
    key = _folder_key(folder)
    ts = _OUT_TS_BY_FOLDER.get(key)
    if ts is None:
        ts = '%s-%s' % (time.strftime("%Y%m%d-%H：%M：%S"), key)
        _OUT_TS_BY_FOLDER[key] = ts
    d = os.path.join(os.getcwd(), 'out', ts)
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def _meta_path(path: str) -> str:
    return path + META_SUFFIX


def _write_meta(path: str, src: str, data: bytes, orig_md5: Optional[str] = None) -> bool:
    """为备份/补丁产物写归属元数据（源镜像绝对路径 + 内容 MD5），供还原/校验核对。

    - 备份：md5 = 备份内容（原镜像）MD5；稍后用 _update_meta_patched 补记 patched_md5（补丁后 MD5）
    - 补丁产物：md5 = 补丁后内容 MD5；orig_md5 = 打补丁前原镜像 MD5
    当前镜像内容只要等于其中任意一个 MD5，才算与这条记录对得上（#53：同一路径换镜像后旧记录失效）。
    返回 True=写入成功；False=写失败（调用方负责打印警告，缺少元数据的产物不会被校验/还原认领）。
    """
    import json
    meta = {
        'src_path': os.path.normcase(os.path.abspath(src)),
        'src_name': os.path.basename(src),
        'size': len(data),
        'md5': md5(data),
        'created': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    if orig_md5:
        meta['orig_md5'] = orig_md5
    try:
        with open(_meta_path(path), 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False  # 元数据写失败不阻断主流程；调用方打印警告，还原/校验会因"无法确认归属"而拒绝使用


def _meta_patched_list(meta: Dict) -> List[str]:
    """读取备份元数据里的补丁后 MD5 列表（兼容旧版单值字符串写法）"""
    v = meta.get('patched_md5')
    if isinstance(v, str):
        return [v] if v else []
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str) and x]
    return []


def _update_meta_patched(path: str, patched_md5: str) -> bool:
    """把补丁后的 MD5 追加进备份元数据列表（原地多次覆盖也能认领）。

    返回 False 表示元数据缺失或写失败（调用方应提示：当前文件已改写，但备份可能认领不到）。
    """
    import json
    meta = _read_meta(path)
    if meta is None:
        return False
    lst = _meta_patched_list(meta)
    if patched_md5 in lst:
        return True
    lst.append(patched_md5)
    meta['patched_md5'] = lst
    try:
        with open(_meta_path(path), 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


def _read_meta(path: str) -> Optional[Dict]:
    import json
    try:
        with open(_meta_path(path), 'r', encoding='utf-8') as f:
            m = json.load(f)
        return m if isinstance(m, dict) else None
    except (OSError, ValueError):
        return None


def _owned_by(path: str, src: str) -> Tuple[bool, str]:
    """核对产物是否属于源镜像 src。

    条件：①元数据源路径与 src 一致；②产物内容 MD5 与元数据记录一致；
    ③当前镜像内容也与这条记录对得上（等于记录的 md5 / 补丁后 patched_md5 / 原镜像 orig_md5 之一）。
    第③条用于识别「同一路径换成了另一台设备的镜像」：旧备份的路径没变，但内容对不上，拒绝使用。
    无元数据（旧版本产物）一律判为不可用——宁可拒绝，也不能拿别的固件备份覆盖当前镜像。
    """
    meta = _read_meta(path)
    if meta is None:
        return False, '缺少归属元数据（%s）' % os.path.basename(_meta_path(path))
    want = os.path.normcase(os.path.abspath(src))
    if meta.get('src_path') != want:
        return False, '归属不符（元数据源为 %s）' % meta.get('src_path')
    try:
        data = read_file(path)
    except OSError as e:
        return False, '读取失败：%s' % e
    if meta.get('md5') and md5(data) != meta['md5']:
        return False, '内容 MD5 与元数据不一致（文件可能被改动）'
    try:
        cur = md5(read_file(src))
    except OSError as e:
        return False, '读取当前镜像失败：%s' % e
    allowed = {x for x in (meta.get('md5'), meta.get('orig_md5')) if x}
    allowed.update(_meta_patched_list(meta))
    if cur not in allowed:
        return False, '内容与当前镜像不符（当前镜像 MD5 %s，不是该记录对应的原镜像或补丁结果）' % cur
    return True, ''


def _unique_path(path: str) -> str:
    """同名文件已存在时返回带序号的新路径（不覆盖已有文件）"""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists('%s_%d%s' % (base, n, ext)):
        n += 1
    return '%s_%d%s' % (base, n, ext)


def _out_files() -> List[str]:
    """out/ 下所有时间戳子目录中的产物文件（最新目录优先，排除元数据文件）"""
    base = os.path.join(os.getcwd(), 'out')
    if not os.path.isdir(base):
        return []
    files = []
    for d in sorted(os.listdir(base), reverse=True):
        full = os.path.join(base, d)
        if not os.path.isdir(full):
            continue
        for n in sorted(os.listdir(full)):
            p = os.path.join(full, n)
            if os.path.isfile(p) and not p.endswith(META_SUFFIX):
                files.append(p)
    return files


def _find_in_out(fname: str) -> Optional[str]:
    """跨会话兜底：在 out/ 下所有时间戳子目录中查找 fname（最新目录优先），找不到返回 None。

    注意：返回值只代表"存在同名文件"，调用方必须再用 _owned_by 核对归属。
    """
    base = os.path.join(os.getcwd(), 'out')
    if not os.path.isdir(base):
        return None
    for d in sorted(os.listdir(base), reverse=True):
        cand = os.path.join(base, d, fname)
        if os.path.isfile(cand):
            return cand
    return None


def _resolve_owned(kind: str, src: str) -> Tuple[Optional[str], str]:
    """按归属解析 src 对应的产物（kind: 'backup' / 'patched'）。

    候选顺序：本固件输出目录 → out/ 下其它目录（最新优先），逐个核对归属元数据。
    返回 (路径, '') 或 (None, 原因)。
    """
    base, ext = os.path.splitext(os.path.basename(src))
    prefix = base + ('_original_backup' if kind == 'backup' else '_patched')
    own = _out_dir(os.path.dirname(src), create=False)
    cands = [p for p in _out_files()
             if os.path.basename(p).startswith(prefix) and p.endswith(ext)]
    cands.sort(key=lambda p: 0 if os.path.dirname(p) == own else 1)
    if not cands:
        return None, '未找到 %s*%s' % (prefix, ext)
    # 只对「元数据源路径就是当前镜像路径」的候选给明细；其它固件的同名产物直接忽略，
    # 免得原地覆盖等没有补丁产物的场合列出一长串别家文件的归属不符原因（§248-9 P5-2）
    want = os.path.normcase(os.path.abspath(src))
    related = []
    for c in cands:
        m = _read_meta(c)
        if m is not None and m.get('src_path') == want:
            related.append(c)
    if not related:
        return None, '未找到属于当前镜像的 %s*%s' % (prefix, ext)
    reasons = []
    for c in related:
        ok, why = _owned_by(c, src)
        if ok:
            return c, ''
        reasons.append('%s：%s' % (_rel(c), why))
    return None, '；'.join(reasons)


def latest_lk_out_dir() -> Optional[str]:
    """out/ 下最近一个含 LK 产物（*_patched / *_original_backup）的时间戳目录；无则 None"""
    base = os.path.join(os.getcwd(), 'out')
    if not os.path.isdir(base):
        return None
    for d in sorted(os.listdir(base), reverse=True):
        full = os.path.join(base, d)
        if not os.path.isdir(full):
            continue
        for n in os.listdir(full):
            low = n.lower()
            if (low.endswith('_patched.img') or low.endswith('_patched.bin')
                    or low.endswith('_original_backup.img') or low.endswith('_original_backup.bin')):
                return full
    return None


def _rel(p: str) -> str:
    """相对 cwd 的正斜杠路径（日志展示用）"""
    return os.path.relpath(p, os.getcwd()).replace(os.sep, '/')


def detect_lk_files(folder: str) -> List[str]:
    """在目录中找出 lk / lk2 镜像（含 A/B 双槽）"""
    if not os.path.isdir(folder):
        return []
    out = []
    for n in LK_NAMES:
        p = os.path.join(folder, n)
        if os.path.isfile(p):
            out.append(p)
    if out:
        return out
    # 退路：按前缀匹配
    for n in sorted(os.listdir(folder)):
        low = n.lower()
        if low.startswith('lk') and low.endswith(('.img', '.bin')):
            out.append(os.path.join(folder, n))
    return out


def backup_path(path: str) -> str:
    """备份统一输出到 out/<时间戳>-<指纹>/（按固件目录区分，与原文件分开，避免污染固件目录）"""
    base, ext = os.path.splitext(os.path.basename(path))
    return os.path.join(_out_dir(os.path.dirname(path)), base + '_original_backup' + ext)


def patched_path(path: str) -> str:
    """打补丁产物统一输出到 out/<时间戳>-<指纹>/（按固件目录区分）"""
    base, ext = os.path.splitext(os.path.basename(path))
    return os.path.join(_out_dir(os.path.dirname(path)), base + '_patched' + ext)


def read_file(path: str) -> bytes:
    with open(path, 'rb') as f:
        return f.read()


def write_file(path: str, data: bytes) -> None:
    with open(path, 'wb') as f:
        f.write(data)


def human_size(n: int) -> str:
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return '%.1f %s' % (n, unit) if unit != 'B' else '%d B' % n
        n /= 1024.0
    return str(n)


# ----------------------------------------------------------------------------
# 移植工具集成层
# ----------------------------------------------------------------------------
def run_lk_patch(folder: str, log=None) -> bool:
    """移植工具集成入口（目录模式）：自动检测 lk/lk2 镜像 → 逐个打补丁

    复用原版 LKTool 的目录选择方式：
    - 目录中检测 lk.img / lk2.img（含 lk.bin / A/B 槽等，见 detect_lk_files）
    - 每个镜像输出 <原名>_patched.img 到移植工具 out/<时间戳>-<指纹>/ 目录，备份 <原名>_original_backup.img 也在同一目录
    - 备份/输出均带 .meta.json 归属元数据，还原/校验只接受属于本镜像的产物
    - A/B 双槽（lk + lk2）一起处理

    日志遵循移植工具【】风格；返回 True=全部成功，False=失败/不适配。
    """
    import sys
    from pathlib import Path
    std = log if log is not None else sys.stdout

    print("【LK去警告】开始处理固件目录中的 LK 镜像...", file=std)
    files = detect_lk_files(folder)
    if not files:
        print(tagline('warn', f"  ! 目录中未检测到 LK 镜像：{folder}"), file=std)
        print(tagline('warn', "  （查找：lk.img / lk2.img / lk.bin / lk2.bin / lk_a / lk_b 等）"), file=std)
        print(tagline('warn', "【LK去警告】无镜像可处理，流程结束"), file=std)
        return False
    print(f"  ├─ 检测到 {len(files)} 个 LK 镜像：", file=std)
    for f in files:
        print(f"  │   - {f}", file=std)

    ok_all = True
    for lk_path in files:
        print(f"\n【LK去警告】处理：{lk_path}", file=std)
        try:
            data = read_file(lk_path)
        except Exception as e:
            print(tagline('error', f"  ! 读取失败：{e}"), file=std)
            ok_all = False
            continue

        info = scan(data)

        # 打印扫描信息
        print(f"  ├─ 文件大小：{human_size(len(data))}", file=std)
        print(f"  ├─ MD5：{info['md5']}", file=std)
        hdr = info['header']
        if hdr['valid']:
            print(f"  ├─ LK头：magic=0x{hdr['magic']:08X} name={hdr['name']!r} "
                  f"size={hdr['size']}（0x{hdr['size']:X}）", file=std)
        print(f"  └─ 适配结论：{info['fit']}", file=std)

        if not info['fit_ok']:
            print(tagline('warn', f"【LK去警告】{os.path.basename(lk_path)} 不适配，已跳过（fail-safe）"), file=std)
            ok_all = False
            continue

        p = info['patch_a']
        if p:
            print(f"  ├─ 警告分发器：@0x{p['offset']:06X}（{p['arch']}）", file=std)
            print(f"  │    原 12 字节：{p['old12'].hex().upper()}", file=std)
            print(f"  │    改 12 字节：{p['new12'].hex().upper()}", file=std)
        if info['warnings']:
            print(f"  ├─ 待清空警告文本：{len(info['warnings'])} 处", file=std)

        new_data, logs = apply(data)
        for lv, text in logs:
            mark = '✓' if lv == 'ok' else ('•' if lv == 'info' else '!')
            print(tagline('warn' if lv not in ('ok', 'info') else None, f"  {mark} {text}"), file=std)

        # 输出补丁结果到 out/<时间戳>-<指纹>/（<原名>_patched.img，与普通移植输出目录一致）
        out_img = patched_path(lk_path)
        try:
            write_file(out_img, new_data)
            if not _write_meta(out_img, lk_path, new_data, orig_md5=md5(data)):
                print(tagline('warn', f"  ! 写输出元数据失败（不影响补丁输出）：校验/还原可能无法认领 {_rel(out_img)}"), file=std)
        except Exception as e:
            print(tagline('error', f"  ! 写入输出失败：{e}"), file=std)
            ok_all = False
            continue

        # 备份原镜像（放 out/<时间戳>-<指纹>/，供救砖/还原）；同名备份不属于本镜像时另存，不覆盖
        backup = backup_path(lk_path)
        bak_ok = False
        if os.path.exists(backup):
            _ok_own, _why_own = _owned_by(backup, lk_path)
            if _ok_own:
                print(f"  ├─ 备份已存在：{_rel(backup)}", file=std)
                bak_ok = True
            else:
                print(tagline('warn', f"  ├─ 同名备份不可用（{_why_own}），另存新备份"), file=std)
                backup = _unique_path(backup)
                try:
                    write_file(backup, data)
                    if not _write_meta(backup, lk_path, data):
                        raise OSError('写备份元数据失败，还原/校验无法认领该备份')
                    print(f"  ├─ 已备份原镜像：{_rel(backup)}", file=std)
                    bak_ok = True
                except Exception as e:
                    print(tagline('warn', f"  ! 备份失败（不影响补丁输出）：{e}"), file=std)
        else:
            try:
                write_file(backup, data)
                if not _write_meta(backup, lk_path, data):
                    raise OSError('写备份元数据失败，还原/校验无法认领该备份')
                print(f"  ├─ 已备份原镜像：{_rel(backup)}", file=std)
                bak_ok = True
            except Exception as e:
                print(tagline('warn', f"  ! 备份失败（不影响补丁输出）：{e}"), file=std)
        if bak_ok:
            if not _update_meta_patched(backup, md5(new_data)):
                print(tagline('warn', f"  ! 写备份元数据失败（不影响补丁输出）：还原/校验可能无法认领 {_rel(backup)}"), file=std)

        # 校验
        v = verify(data, new_data)
        print(f"  ├─ 校验：大小一致={v['size_same']} 头部未动={v['header_ok']} "
              f"补丁A生效={v['patch_a_ok']}", file=std)
        if v['diff_ranges']:
            print(f"  ├─ 差异区间：{len(v['diff_ranges'])} 处（仅补丁点/警告文本，未动内核参数）", file=std)
        for key, vals in info['params'].items():
            if vals:
                print(f"  ├─ 保留内核参数：{key} = {vals}", file=std)
        print(f"  └─ 输出：{_rel(out_img)}", file=std)

    print("\n【LK去警告】处理完成！", file=std)
    print(tagline('warn', "【提醒】LK 为 A/B 双槽（lk + lk2），两个都要刷，否则设备可能从另一槽启动，警告依旧存在！"), file=std)
    return ok_all


# ----------------------------------------------------------------------------
# 移植工具集成层 —— 原版 LKTool 全功能（除清空日志）
# ----------------------------------------------------------------------------
def _pick(folder: str, selected=None) -> List[str]:
    """返回要处理的镜像列表：selected 传入时用之，否则检测目录内全部"""
    files = selected if selected is not None else detect_lk_files(folder)
    return [f for f in files if f] if files else []


def scan_report(folder: str, log=None, selected=None) -> bool:
    """【扫描】只检测不打补丁（对齐原版 do_scan）。返回 True=完成（含不适配）"""
    import sys
    std = log if log is not None else sys.stdout
    files = _pick(folder, selected)
    if not files:
        print(tagline('warn', "【LK扫描】目录中未检测到 LK 镜像，请先选择固件目录"), file=std)
        return False
    print(f"【LK扫描】共 {len(files)} 个镜像，开始扫描（只检测，不打补丁）...", file=std)
    for p in files:
        name = os.path.basename(p)
        try:
            data = read_file(p)
        except OSError as e:
            print(tagline('error', f"  ! 读取失败 {name}: {e}"), file=std)
            continue
        s = scan(data)
        print(f"  【{name}】 {human_size(s['size'])}   MD5 {s['md5']}", file=std)
        print(f"    适配状态: {s['fit']}", file=std)
        h = s['header']
        if h['valid']:
            print(f"    头部: magic 0x{h['magic']:08X} · ext 0x{h['ext_magic']:08X} · "
                  f"size 0x{h['size']:X} · name {h['name']!r}", file=std)
        else:
            print(tagline('warn', f"    头部: 异常 —— {h['reason']}"), file=std)
        print(f"    负载结束于 0x{s['payload_end']:06X}，其后 {s['tail_nonzero']} 个非零字节", file=std)
        if s['warnings']:
            print(tagline('warn', f"    警告文本 {len(s['warnings'])} 段:"), file=std)
            for off, t in s['warnings']:
                print(tagline('warn', f"      @0x{off:06X}  {t}"), file=std)
        else:
            print(f"    警告文本: 无（可能已清空）", file=std)
        if s['patch_a']:
            pa = s['patch_a']
            print(f"    补丁点: @0x{pa['offset']:06X}   {pa['arch']}", file=std)
            print(f"            {pa['old12'].hex().upper()}  ->  {pa['new12'].hex().upper()}", file=std)
        elif s['already_patched']:
            print(tagline('warn', f"    补丁点: 未找到（检测到已打补丁的痕迹）"), file=std)
        else:
            print(tagline('warn', f"    补丁点: 未找到 —— 镜像可能不匹配，请勿打补丁"), file=std)
        for k, vals in s['params'].items():
            if vals:
                print(f"    内核参数: {k}  {len(vals)} 项（不会被改动）", file=std)
        print('', file=std)
    print("【LK扫描】扫描完成", file=std)
    return True


def patch_files(folder: str, log=None, selected=None,
                patch_a: bool = True, patch_b: bool = True,
                auto_backup: bool = True, gen_report: bool = True,
                inplace: bool = False):
    """【打补丁】对齐原版 do_patch（含备份/校验/覆盖选项）。

    返回 (outputs, blocked, problems)：成功输出列表 / 不匹配被拦截列表 / 处理异常列表。
    """
    import sys
    std = log if log is not None else sys.stdout
    files = _pick(folder, selected)
    _out_dir(folder)  # 点击打补丁即创建该固件目录对应的 out/<时间戳>-<指纹>/ 输出目录
    if not files:
        print(tagline('warn', "【LK打补丁】目录中未检测到 LK 镜像，请先选择固件目录并勾选要处理的镜像"), file=std)
        return [], [], []
    print(f"【LK打补丁】开始...  补丁A={'开' if patch_a else '关'}  补丁B={'开' if patch_b else '关'}  "
          f"自动备份={'开' if auto_backup else '关'}  生成校验报告={'开' if gen_report else '关'}  "
          f"覆盖原文件={'是' if inplace else '否'}", file=std)
    outputs, problems, blocked = [], [], []
    for idx, p in enumerate(files, 1):
        name = os.path.basename(p)
        print(f"  [{idx}/{len(files)}] {name}", file=std)
        try:
            data = read_file(p)
        except OSError as e:
            print(tagline('error', f"    ! 读取失败: {e}"), file=std)
            problems.append(name)
            continue
        # 不匹配镜像直接拦截：不备份、不打补丁、不输出
        s = scan(data)
        if not s['fit_ok']:
            print(f"    已拦截: {s['fit']}", file=std)
            blocked.append('%s（%s）' % (name, s['fit']))
            continue
        print(f"    原始 MD5 : {md5(data)}", file=std)
        # 备份（按归属核对：先跨目录找属于当前镜像的已有备份——GUI 每次打开是新进程、
        # 新会话时间戳目录里没有备份，若不跨目录认领会把已打补丁镜像当原镜像另存或漏补记 #54）
        bak = backup_path(p)
        bak_ok = False
        owned_bak, _why_owned = _resolve_owned('backup', p)
        if owned_bak:
            bak = owned_bak
            bak_ok = True
            if auto_backup:
                print(f"    备份已存在: {_rel(bak)}", file=std)
            else:
                print(f"    备份已存在（未启用自动备份，未改动）: {_rel(bak)}", file=std)
        elif auto_backup:
            if s.get('already_patched'):
                # 当前镜像已是补丁产物，且 out/ 里找不到属于它的原镜像备份：
                # 绝不能把它当“原镜像”写进 lk_original_backup.img（否则还原会写回已打补丁镜像）
                print(tagline('warn', "    当前镜像已是补丁产物，未找到原镜像备份，未备份（不能把已打补丁的镜像当原镜像备份）"), file=std)
            elif os.path.exists(bak):
                ok, why = _owned_by(bak, p)
                print(tagline('warn', f"    同名备份不可用（{why}），另存新备份，不覆盖原文件"), file=std)
                bak = _unique_path(bak)
                try:
                    write_file(bak, data)
                    if not _write_meta(bak, p, data):
                        raise OSError('写备份元数据失败，还原/校验无法认领该备份')
                    print(f"    已备份   : {_rel(bak)}", file=std)
                    bak_ok = True
                except OSError as e:
                    print(tagline('error', f"    备份失败: {e}"), file=std)
                    problems.append(name)
                    continue
            else:
                try:
                    write_file(bak, data)
                    if not _write_meta(bak, p, data):
                        raise OSError('写备份元数据失败，还原/校验无法认领该备份')
                    print(f"    已备份   : {_rel(bak)}", file=std)
                    bak_ok = True
                except OSError as e:
                    print(tagline('error', f"    备份失败: {e}"), file=std)
                    problems.append(name)
                    continue
        elif os.path.exists(bak):
            # 未启用自动备份：不新建/不改动备份文件；本会话目录若有同名但不属于当前镜像的备份，提示一下
            ok, why = _owned_by(bak, p)
            if ok:  # 理论上 _resolve_owned 已认领，兜底
                print(f"    备份已存在（未启用自动备份，未改动）: {_rel(bak)}", file=std)
                bak_ok = True
            else:
                print(tagline('warn', f"    同名备份不可用（{why}），未启用自动备份，未另存: {_rel(bak)}"), file=std)
        # 打补丁
        new, logs = apply(data, patch_a=patch_a, patch_b=patch_b)
        for lvl, txt in logs:
            print(f"    {txt}", file=std)
        if new == data:
            print(f"    文件内容未发生变化（可能已经是补丁状态）", file=std)
        out = p if inplace else patched_path(p)
        try:
            write_file(out, new)
        except OSError as e:
            print(tagline('error', f"    写出失败: {e}"), file=std)
            problems.append(name)
            continue
        if not inplace:
            if not _write_meta(out, p, new, orig_md5=md5(data)):
                print(tagline('warn', f"    写输出元数据失败（不影响补丁输出）：校验/还原可能无法认领 {_rel(out)}"), file=std)
        if bak_ok:
            # 备份元数据补记补丁后 MD5（列表追加）：原地覆盖后当前文件=补丁产物，靠它仍能认定备份归属
            if not _update_meta_patched(bak, md5(new)):
                print(tagline('warn', f"    写备份元数据失败（不影响补丁输出）：还原/校验可能无法认领 {_rel(bak)}"), file=std)
        print(f"    新   MD5 : {md5(new)}", file=std)
        print(f"    输出     : {_rel(out)}", file=std)
        outputs.append(out)
        # 校验报告
        if gen_report:
            v = verify(data, new)
            total = sum(e - b + 1 for b, e in v['diff_ranges'])
            guard_ok = all(a == c for a, c in v['guards'].values())
            residual = sum(v['residual'].values())
            good = guard_ok and residual == 0 and v['header_ok']
            print(tagline('error' if not good else None,
                          f"    校验: 差异 {total} 字节 / {len(v['diff_ranges'])} 段 · 内核参数"
                          f"{'完好' if guard_ok else '异常'} · 警告残留 {residual} · 头部"
                          f"{'未变' if v['header_ok'] else '异常'}"), file=std)
            # 仅在本次启用补丁A 时才校验补丁点：关闭补丁A 时新数据仍是原始指令，
            # 反汇编必然与预期不符，旧实现会误报并把镜像记入问题列表
            if patch_a and v.get('patch_a_offset') is not None:
                for line in disasm_patch(new, v['patch_a_offset'], 3):
                    print(f"      {line}", file=std)
                if not v['patch_a_ok']:
                    print(tagline('error', f"      !! 补丁点反汇编与预期不符"), file=std)
                    problems.append(name)
    # 汇总
    print(f"  ---- 汇总 ----", file=std)
    print(f"  成功输出 {len(outputs)} 个文件", file=std)
    if blocked:
        print(tagline('warn', f"  已拦截 {len(blocked)} 个不匹配镜像（未做任何处理）:"), file=std)
        for b in blocked:
            print(tagline('warn', f"    - {b}"), file=std)
    if problems:
        print(tagline('error', f"  以下文件有问题: {', '.join(problems)}"), file=std)
    print(tagline('warn', f"  刷入提醒：lk 与 lk2 是 A/B 双槽，两个都要刷；只刷一个的话设备可能从另一槽启动，警告依旧存在。"), file=std)
    return outputs, blocked, problems


def verify_files(folder: str, log=None, selected=None) -> bool:
    """【校验】原始备份 vs 当前输出（对齐原版 do_verify）。返回 True=完成"""
    import sys
    std = log if log is not None else sys.stdout
    files = _pick(folder, selected)
    if not files:
        print(tagline('warn', "【LK校验】目录中未检测到 LK 镜像，请先选择固件目录并勾选要处理的镜像"), file=std)
        return False
    print("【LK校验】原始备份 vs 当前输出...", file=std)
    for p in files:
        name = os.path.basename(p)
        bak, why_bak = _resolve_owned('backup', p)
        if not bak:
            try:
                s = scan(read_file(p))
                if not s['fit_ok']:
                    print(tagline('warn', f"  {name}: 不匹配镜像，已拦截未处理 —— {s['fit']}（因此无备份、无补丁输出可对比）"), file=std)
                    continue
            except OSError:
                pass
            print(tagline('warn', f"  {name}: 没有可用备份（{why_bak}），无法对比"), file=std)
            print(tagline('warn', "    为避免误用其它固件的同名备份，已拒绝跨目录兜底；请对该固件重新打补丁生成备份"), file=std)
            continue
        pat, why_pat = _resolve_owned('patched', p)
        if not pat and why_pat and not why_pat.startswith('未找到'):
            print(tagline('warn', f"  {name}: 已拒绝不属于当前镜像的补丁输出（{why_pat}）"), file=std)
        cand = [c for c in (pat, p) if c and os.path.isfile(c)]
        if not cand:
            print(tagline('warn', f"  {name}: 没有可校验的输出文件"), file=std)
            continue
        out = cand[0]
        o, n = read_file(bak), read_file(out)
        v = verify(o, n)
        print(f"  【{os.path.basename(out)}】 vs {_rel(bak)}", file=std)
        print(tagline('warn' if not v['size_same'] else None,
                      f"    大小一致 : {'是' if v['size_same'] else '否'}"), file=std)
        total = sum(e - b + 1 for b, e in v['diff_ranges'])
        print(f"    差异     : {total} 字节 / {len(v['diff_ranges'])} 段", file=std)
        for b, e in v['diff_ranges']:
            print(f"       0x{b:06X}-0x{e:06X}  ({e - b + 1} 字节)", file=std)
        for k, (a, c) in v['guards'].items():
            print(tagline('error' if a != c else None,
                          f"    内核参数 {k}  {a} -> {c}  {'OK' if a == c else '异常'}"), file=std)
        res = sum(v['residual'].values())
        print(tagline('warn' if res != 0 else None,
                      f"    警告文本残留: {res}  {'OK' if res == 0 else '仍有残留'}"), file=std)
        print(tagline('error' if not v['header_ok'] else None,
                      f"    头部未变 : {'是' if v['header_ok'] else '否'}"), file=std)
        print(f"    MD5 原始 : {v['md5_orig']}", file=std)
        print(f"    MD5 补丁 : {v['md5_new']}", file=std)
        if v.get('patch_a_offset') is not None:
            for line in disasm_patch(n, v['patch_a_offset'], 3):
                print(f"      {line}", file=std)
        print('', file=std)
    print("【LK校验】校验完成", file=std)
    return True


def restore_files(folder: str, log=None, selected=None) -> bool:
    """【还原】用备份覆盖原文件（对齐原版 do_restore）。返回 True=完成"""
    import sys
    std = log if log is not None else sys.stdout
    files = _pick(folder, selected)
    if not files:
        print(tagline('warn', "【LK还原】目录中未检测到 LK 镜像，请先选择固件目录并勾选要处理的镜像"), file=std)
        return False
    todo = []
    for p in files:
        bak, why = _resolve_owned('backup', p)
        if bak:
            todo.append((p, bak))
        else:
            print(tagline('warn', f"  {os.path.basename(p)}: 无可用备份（{why}），已跳过还原"), file=std)
    if not todo:
        print(tagline('warn', "【LK还原】没有找到属于当前镜像的备份文件，未做任何改动"), file=std)
        return False
    print("【LK还原】用备份覆盖原文件...", file=std)
    for p, bak in todo:
        try:
            write_file(p, read_file(bak))
            print(f"  已还原 {os.path.basename(p)}  <-  {_rel(bak)}", file=std)
        except OSError as e:
            print(tagline('error', f"  还原失败 {os.path.basename(p)}: {e}"), file=std)
    print("【LK还原】还原完成", file=std)
    return True
