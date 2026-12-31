import re
import time
import threading
import tempfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import StringIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, BadZipFile
from os import walk, getcwd, chdir, symlink, readlink, name as osname, stat, lstat, unlink, chmod
import os
import os.path as op
from shutil import rmtree, copytree, copy2
import lzma
import subprocess
from sys import stdout
from hashlib import md5, sha256
from .bootimg import unpack_bootimg, repack_bootimg
from .imgextractor import Extractor, is_sparse_image, EXT4_SPARSE_HEADER_LEN
from .symlink_fix import fix_symlinks, fix_inode_bitmaps, fix_block_bitmaps, verify_image_integrity
from .configs import (
    make_ext4fs_bin,
    magiskboot_bin,
    img2simg_bin,
)

from .sdat2img import main as sdat2img, Sdat2imgError
from ..vendor.img2sdat import main as img2sdat

from .boot_patch import BootPatcher, parseMagiskApk
import glob
import contextlib
import sys
import gzip
import zlib
import struct
from .logtag import tagline

if osname == 'nt':
    from ctypes import windll


def _copy_file(src, dst, chunk_size=4 * 1024 * 1024):
    """流式复制文件（#43-1）：替代 ``write_bytes(read_bytes())`` 的整读复制。

    system.img 可达 GB 级，整读复制时源数据与写出缓冲同时在内存中，峰值约为
    文件大小的 2 倍；这里按 4 MB 分块读写，内存占用与文件大小无关。
    """
    with open(src, 'rb') as fsrc, open(dst, 'wb') as fdst:
        while True:
            chunk = fsrc.read(chunk_size)
            if not chunk:
                break
            fdst.write(chunk)
    return dst


def _clear_attrs(path):
    """清除 Windows 只读/系统/隐藏属性，使文件可被写入或删除。"""
    try:
        if osname == 'nt':
            windll.kernel32.SetFileAttributesW(str(path), 0x80)  # FILE_ATTRIBUTE_NORMAL
        else:
            # POSIX：保留原有权限，仅确保可写。
            # 不能直接 chmod(path, S_IWRITE)（=0200 只写），否则后续读取文件会 PermissionError 中断移植。
            chmod(path, stat(path).st_mode | 0o222)
    except Exception:
        pass


def _rmtree(path):
    """健壮版 rmtree：遇到只读/系统属性等拒绝删除时，先清属性再重试。"""
    if not Path(path).exists():
        return
    def _onerror(func, p, exc_info):
        _clear_attrs(p)
        try:
            func(p)
        except Exception:
            pass
    rmtree(str(path), onerror=_onerror)


def _fmt_size(nbytes):
    """格式化文件大小（字节 -> 可读文本）。"""
    if nbytes >= 1024 ** 3:
        return f"{nbytes / 1024 ** 3:.2f} GB"
    if nbytes >= 1024 ** 2:
        return f"{nbytes / 1024 ** 2:.1f} MB"
    return f"{nbytes / 1024:.1f} KB"


# ---------- 移植信息读取（移植流程中自动读取并打印，无独立入口） ----------
_LINUX_VER_RE = re.compile(rb'Linux version\s+([^\x00\n\r]+)')
_LINUX_LOOSE_RE = re.compile(rb'Linux[ \t]+(?:version|kernel)[ \t]*([^\x00\n\r]+)')
_GCC_RE = re.compile(r'gcc version\s+([^\s\)]+)')


def _extract_linux_ver(kernel_path):
    """从内核文件提取 Linux 版本与 GCC 版本。

    支持未压缩 Image、gzip 内核，以及 32 位自解压 zImage
    （版本字符串藏在 gzip/LZMA/xz 压缩 payload 内，需先解压再搜索）。
    """
    p = Path(kernel_path)
    if not p.exists():
        return None, None
    raw = p.read_bytes()
    if raw[:2] == b'\x1f\x8b':  # 直接是 gzip
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    m = _LINUX_VER_RE.search(raw) or _LINUX_LOOSE_RE.search(raw)
    if not m:
        payload = _decompress_zimage_payload(raw)
        if payload:
            m = _LINUX_VER_RE.search(payload) or _LINUX_LOOSE_RE.search(payload)
    if not m:
        return None, None
    ver = m.group(1).decode('latin-1', errors='replace').strip()
    gm = _GCC_RE.search(ver)
    return ver, (gm.group(1) if gm else None)


def _decompress_zimage_payload(raw):
    """尝试从自解压 zImage 中解压出真实 vmlinux（支持 gzip / xz / lzma-alone）。"""
    # gzip payload（zImage 最常见）
    idx = 0
    while True:
        pos = raw.find(b'\x1f\x8b\x08', idx)
        if pos == -1:
            break
        try:
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            out = d.decompress(raw[pos:])
            if out and len(out) > 1024 * 1024:  # 排除误匹配的小块
                return out
        except Exception:
            pass
        idx = pos + 3
    # xz payload
    idx = 0
    while True:
        pos = raw.find(b'\xfd7zXZ\x00', idx)
        if pos == -1:
            break
        try:
            d = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            out = d.decompress(raw[pos:])
            if out and len(out) > 1024 * 1024:
                return out
        except Exception:
            pass
        idx = pos + 1
    # lzma-alone payload（MTK 老内核常用）
    idx = 0
    while True:
        pos = raw.find(b'\x5d\x00\x00\x00', idx)
        if pos == -1:
            break
        try:
            d = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)
            out = d.decompress(raw[pos:])
            if out and len(out) > 1024 * 1024:
                return out
        except Exception:
            pass
        idx = pos + 1
    return None


def _elf_class(p) -> int:
    """读取 ELF 文件头 e_ident[EI_CLASS]：1=ELFCLASS32（32位）、2=ELFCLASS64（64位）。
    支持 gzip 压缩的内核（kernel.gz，首字节 1f 8b）；非 ELF / 读取失败返回 None。"""
    try:
        with open(p, 'rb') as f:
            head = f.read(8)
    except OSError:
        return None
    if len(head) >= 2 and head[:2] == b'\x1f\x8b':
        # gzip 压缩：流式解压只读前 8 字节，避免整包解压大内核
        try:
            with gzip.open(p, 'rb') as f:
                head = f.read(8)
        except (OSError, EOFError, zlib.error):
            return None
    if len(head) < 8 or head[:4] != b'\x7fELF':
        return None
    cls = head[4]  # e_ident[EI_CLASS]
    return 1 if cls == 1 else (2 if cls == 2 else None)


def _infer_boot_abi(bootdir) -> int:
    """从解包后的 boot 目录推断 ABI：优先 kernel（未压缩）→ kernel.gz（解流）→ initrd/init。
    返回 1=32位 / 2=64位 / None=未知。"""
    for cand in ("kernel", "kernel.gz", "initrd/init"):
        p = Path(bootdir).joinpath(cand)
        if p.is_file():
            c = _elf_class(p)
            if c in (1, 2):
                return c
    return None


# abilist 判定 64 位的关键 token（覆盖 ARM/x86/MIPS 三大架构的 64 位 ABI）
_ABI64_TOKENS = ("arm64-v8a", "x86_64", "mips64")


def _infer_dir_abi(sysdir) -> int:
    """从解包后的 system 目录推断 ABI：优先 build.prop abilist（含 64 位 token 即 64 位系统，兼容运行 32 位），
    其次 ELF 实测（固定候选），最后 lib64/lib 目录布局兜底。返回 1=32位 / 2=64位 / None=未知。"""
    sysdir = Path(sysdir)
    # 1) build.prop：abilist / abilist64 含 64 位 token → 64 位；否则按 32 位列表
    bp = sysdir.joinpath("build.prop")
    if bp.is_file():
        try:
            prop = _read_build_prop(str(bp))
        except Exception:
            prop = {}
        abilist = (prop.get('ro.product.cpu.abilist') or '').strip()
        abilist64 = (prop.get('ro.product.cpu.abilist64') or '').strip()
        if abilist64 or abilist:
            if any(t in abilist64 for t in _ABI64_TOKENS) or any(t in abilist for t in _ABI64_TOKENS):
                return 2
            return 1
    # 2) ELF 实测：固定候选按优先级（linker64/app_process64 存在即 64 位；其余看 ELF class）
    for cand in ("bin/linker64", "bin/app_process64", "bin/linker", "bin/app_process", "bin/sh", "bin/toybox"):
        p = sysdir.joinpath(cand)
        if p.is_file():
            c = _elf_class(p)
            if c in (1, 2):
                return c
    # 3) 目录布局兜底：lib64 下存在 64 位 ELF 或 .so → 64 位；lib 下存在 .so → 32 位
    lib64 = sysdir.joinpath("lib64")
    if lib64.is_dir():
        for cand in ("linker64",):
            c = _elf_class(lib64.joinpath(cand))
            if c in (1, 2):
                return c
        if any(f.suffix == '.so' for f in lib64.iterdir()):
            return 2
    lib = sysdir.joinpath("lib")
    if lib.is_dir() and any(f.suffix == '.so' for f in lib.iterdir()):
        return 1
    return None


def _read_bootinfo(bootinfo_path):
    """读取 bootimg 解包生成的 bootinfo.txt（base/ramdisk_addr/name/cmdline 等）。"""
    p = Path(bootinfo_path)
    if not p.exists():
        return {}
    info = {}
    for line in p.read_text(encoding='ascii', errors='ignore').splitlines():
        if ':' in line:
            k, v = line.strip().split(':', 1)
            info[k.strip()] = v.strip()
    return info


def _read_build_prop(prop_path):
    """读取 build.prop 全部有效键值（自动检测编码，跳过注释行）。"""
    p = Path(prop_path)
    if not p.exists():
        return {}
    raw = p.read_bytes()
    enc = 'utf-8'
    for enc_cand in ('utf-8', 'gbk', 'latin-1', 'gb18030'):
        try:
            raw.decode(enc_cand)
            enc = enc_cand
            break
        except UnicodeDecodeError:
            continue
    info = {}
    for line in raw.decode(enc, errors='replace').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            info[k.strip()] = v.strip()
    return info


# build.prop 字段 -> 中文标签（按展示顺序）
_SYSTEM_INFO_KEYS = (
    ('ro.build.version.release', 'Android版本'),
    ('ro.build.version.sdk', 'SDK/API'),
    ('ro.build.version.security_patch', '安全补丁'),
    ('ro.product.model', '产品型号'),
    ('ro.product.device', '设备代号'),
    ('ro.product.board', '主板/芯片'),
    ('ro.product.manufacturer', '制造商'),
    ('ro.product.brand', '品牌'),
    ('ro.mediatek.platform', 'MTK平台'),
    ('ro.hardware', 'hardware'),
    ('ro.product.cpu.abi', 'CPU ABI'),
    ('ro.product.cpu.abilist', 'CPU ABI列表'),
    ('ro.build.display.id', '构建ID'),
    ('ro.build.fingerprint', '构建指纹'),
)


def _system_info_rows(prop_path, sys_dir):
    """整理 system 信息（build.prop 摘要 + 目录布局），返回 (标签, 值) 列表。"""
    rows = []
    info = _read_build_prop(prop_path)
    for key, label in _SYSTEM_INFO_KEYS:
        val = info.get(key)
        if val:
            rows.append((label, val))
    d = Path(sys_dir)
    if d.exists():
        # 架构判定：优先 build.prop 的 ABI，辅以 lib64 实际库数（避免空壳 lib64 误判）
        abi = info.get('ro.product.cpu.abi', '')
        lib64 = d / 'lib64'
        n64 = 0
        if lib64.is_dir():
            try:
                n64 = sum(1 for _ in lib64.glob('*.so'))
            except Exception:
                n64 = 0
        if 'arm64' in abi or 'x86_64' in abi:
            arch = '64位(arm64)'
        elif 'arm64' in info.get('ro.product.cpu.abilist', '') or 'x86_64' in info.get('ro.product.cpu.abilist', ''):
            arch = '64位(arm64)'
        elif n64 >= 10:
            arch = f'64位(arm64)，lib64含{n64}个库'
        elif n64 > 0:
            arch = f'32位为主（lib64仅{n64}个库）'
        else:
            arch = '32位(arm)'
        rows.append(('系统架构', arch))
        has_vendor = (d / 'vendor').is_dir()
        rows.append(('Vendor目录', '存在' if has_vendor else '不存在'))
        try:
            n_files = sum(1 for _ in d.rglob('*') if _.is_file())
            rows.append(('文件总数', f'{n_files} 个'))
        except Exception:
            pass
    return rows


def _print_rows(std, title, rows):
    """以树形缩进打印信息区块（整块属于设备属性，来源处打 prop 标记）。"""
    if not rows:
        print(tagline('prop', f"{title}：未读取到有效信息"), file=std)
        return
    print(tagline('prop', f"{title}："), file=std)
    for i, (k, v) in enumerate(rows):
        prefix = "  ├─ " if i < len(rows) - 1 else "  └─ "
        print(tagline('prop', f"{prefix}{k}：{v}"), file=std)


tool_author = 'affggh'; tool_version = '2.0.0.002'

class proputil:
    def __init__(self, propfile: str):
        proppath = Path(propfile)
        if proppath.exists():
            self.propfile = propfile
            self.encoding = self.__detect_encoding(propfile)
            self.propfd = Path(propfile).open('r+', encoding=self.encoding.rstrip('-sig'), newline='\n')  # 写句柄去 sig，避免给无 BOM 文件注入 BOM；newline='\n' 强制 LF，防止 Windows 把 Android 属性文件 CRLF 化
        else:
            raise FileNotFoundError(f"File {propfile} does not exist!")
        self.prop = self.__loadprop

    def __detect_encoding(self, filepath):
        encodings = ['utf-8-sig', 'utf-8', 'gbk', 'latin-1', 'gb18030']  # utf-8-sig 剥 BOM
        for encoding in encodings:
            try:
                with open(filepath, 'r', encoding=encoding) as f:
                    f.readlines()
                return encoding
            except UnicodeDecodeError:
                continue
        return 'latin-1'  # 默认回退编码

    @property
    def __loadprop(self) -> list:
        # 默认 universal newline：读入时 \r\n/\r 统一转 \n，避免修改后混入混合行尾；
        # 写句柄已设 newline='\n'，保证落盘纯 LF（Android 属性文件不允许 CRLF）
        with open(self.propfile, 'r', encoding=self.encoding) as f:
            return f.readlines()

    def getprop(self, key: str) -> str | None:
        for i in self.prop:
            if i.startswith(key + '='): return i.rstrip().split('=', 1)[1]
        return None
    
    def setprop(self, key, value) -> None:
        flag: bool = False
        for index, current in enumerate(self.prop):
            if current.startswith(key + '='):
                if not value: value = ''
                self.prop[index] = current.split('=', 1)[0] + '=' + value + '\n'
                flag = True
        if not flag:
            # 原文件末行可能不带换行符；先补齐行尾再追加，避免新属性粘在上一行末尾
            if self.prop and not self.prop[-1].endswith(('\n', '\r')):
                self.prop[-1] += '\n'
            self.prop.append(key + '=' + value + '\n')

    def save(self):
        self.propfd.seek(0, 0)
        self.propfd.truncate()
        self.propfd.writelines(self.prop)
        self.propfd.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.save()


def _sync_screen_build_prop(base_prop, port_prop, std):
    """把底包屏幕配置同步到移植源 build.prop。

    - ro.sf.lcd_density：底包有值则写入移植源（原 fit_density 行为）；
    - ro.sf.hwrotation：底包有值则原样带入移植源，保证面板安装方向与触摸坐标系
      和原厂一致（否则部分旋转屏设备会出现显示方向正常但触摸错位，或画面旋转异常）。
      底包未设置而移植源带有非 0 值时，按原厂默认方向重置为 0，避免移植源厂商的
      旋转值污染本机。
    返回 (dpi_value, hwrotation_value)，未写入/未涉及时为 None。
    """
    dpi_value = None
    hw_value = None
    with proputil(str(port_prop)) as pp, proputil(str(base_prop)) as bp:
        dpi_value = bp.getprop('ro.sf.lcd_density')
        if dpi_value is not None and dpi_value.strip():
            dpi_value = dpi_value.strip()
            pp.setprop('ro.sf.lcd_density', dpi_value)
            print(f"  - 同步DPI值：{dpi_value}", file=std)
        else:
            dpi_value = None
            print(tagline('warn', "  - 跳过（底包中未找到ro.sf.lcd_density）"), file=std)

        base_rot = bp.getprop('ro.sf.hwrotation')
        port_rot = pp.getprop('ro.sf.hwrotation')
        if base_rot is not None and base_rot.strip() != '':
            hw_value = base_rot.strip()
            pp.setprop('ro.sf.hwrotation', hw_value)
            print(f"  - 同步屏幕旋转：ro.sf.hwrotation = {hw_value}", file=std)
        elif port_rot is not None and port_rot.strip() not in ('', '0'):
            old_rot = port_rot.strip()
            hw_value = '0'
            pp.setprop('ro.sf.hwrotation', '0')
            print(tagline('warn', f"  - 底包未设置 ro.sf.hwrotation，移植源原值 {old_rot} 已重置为 0（避免显示方向/触摸错位）"), file=std)
        else:
            print("  - 屏幕旋转：底包未设置 ro.sf.hwrotation，保持默认值 0", file=std)
    return dpi_value, hw_value


def _infer_fs_mode(unix_path: str, st_mode: int = 0) -> str:
    """推断 fs_config 权限：可执行文件按 755，其余 644；保留 suid 位。
    #74：判定 = 真实 st_mode 执行位（Linux 解包保留）OR 路径位于 bin/xbin/vendor/bin
    （Windows 落盘后无扩展名二进制的 st_mode 不带执行位，需路径兜底，否则 vendor/bin 全压 0644）"""
    suid = '4' if st_mode & 0o4000 else '0'
    parts = unix_path.lstrip('/').split('/')
    path_exec = len(parts) > 2 and parts[0] == 'system' and (
        parts[1] in ('bin', 'xbin') or (parts[1] == 'vendor' and parts[2] == 'bin')
        or (parts[1] == 'etc' and parts[2] == 'init.d'))  # init.d 脚本需可执行位
    is_exec = bool(st_mode & 0o111) or path_exec
    return suid + ('755' if is_exec else '644')

# Android API → 主版本号（用于判断硬件 HAL ABI 是否跨大版本）。
# 同一主版本内（如 7.0↔7.1、5.0↔5.1）老式 C HAL 基本兼容；主版本不同时，
# 独立服务型 HAL（音频/相机/媒体硬解/基带RIL/WiFi/蓝牙）ABI 会不兼容。
_ANDROID_MAJOR = {
    19: 4, 20: 4,              # 4.4 / 4.4W
    21: 5, 22: 5,              # 5.0 / 5.1
    23: 6,                     # 6.0
    24: 7, 25: 7,              # 7.0 / 7.1（7.0 起 audioserver/mediacodec 独立、HAL 接口变更）
    26: 8, 27: 8,              # 8.0 / 8.1（Treble，gralloc/HWC/sensors 等转 HIDL）
    28: 9, 29: 10, 30: 11,     # 9 / 10 / 11
    31: 12, 32: 12,            # 12 / 12L
    33: 13, 34: 14, 35: 15,    # 13 / 14 / 15
}

def cross_major_version(base_sdk, port_sdk) -> bool:
    """底包(base)与移植源(port)是否处于不同 Android 主版本。
    任一版本读不到(None/未知)时返回 False，保守地不改变原有替换行为。"""
    if base_sdk is None or port_sdk is None:
        return False
    bm = _ANDROID_MAJOR.get(base_sdk)
    pm = _ANDROID_MAJOR.get(port_sdk)
    return bool(bm is not None and pm is not None and bm != pm)

# 向后兼容旧名
audio_cross_version = cross_major_version

# === 跨 Android 大版本硬件替换策略（同平台、Android 7.x 及以下无 VNDK 老设备）===
# 原则：
#  - 独立服务型 HAL（音频/相机/媒体硬解/RIL/WiFi/蓝牙）跨大版本 ABI 不兼容，覆盖底包旧库
#    会让对应独立进程（audioserver/cameraserver/mediacodec/rild/wpa_supplicant/bluetooth）
#    崩溃；这些进程崩溃一般不阻断开机，故跨版本【提示高风险但仍执行替换】，
#    由用户自行权衡（个别设备跨版本替换反而可用，如 mt6582 词典笔补 WiFi 三库）。
#  - 图形栈（malidriver/gralloc/hwcomposer）默认【不替换】（与老工具一致，configs.json 默认 false）：
#    图形 HAL 与移植源 ROM 的 surfaceflinger/图形框架强成套，跨机型用底包图形栈覆盖移植源
#    会导致图形合成异常/黑屏/卡二（G79 新旧工具对比实证）。确需替换时由用户显式勾选。
#    跨大版本：malidriver/gralloc 属于 GRAPHICS_REPLACE_GROUPS，【保留移植源】跳过替换；
#    hwcomposer 例外——与底包内核 DISP/DSI 驱动强绑定，跨大版本【保留底包】（照常替换）。
#  - sensors/lights/power/vibrator/gps 等老式 C HAL 在 8.0 前 ABI 稳定；
#    firmware/mddb/.tp/keylayout 是与硬件绑定的数据，均继续替换。

# 手动 replace 循环：跨版本高风险替换项（音频/相机/RIL/WiFi/蓝牙）。
# 这些组里的 modem/wifi/bt 固件与射频数据由独立的 firmware、mddb 组继续替换，不受影响。
# 注意：跨大版本时不再整组静默跳过，而是【提示高风险但仍执行】，
# 由用户自行决定是否用底包 HAL 覆盖移植源（个别设备跨版本替换反而可用）。
CROSS_SKIP_REPLACE_GROUPS = frozenset({
    'audiodriver', 'audiohal', 'audioconf',
    'camera', 'cameracustom', 'ril', 'wifi', 'bluetooth',
})

# 音频三组：硬件 primary HAL / 音频配置与策略 / 底层引擎与功放库，与移植源 ROM 的音频框架
# （libaudioflinger / audio_policy / audio_effects 配置）强成套。实测即使同芯片、同 Android
# 大版本，跨机型用底包音频 HAL 覆盖移植源，也会让 audioserver 加载即空指针崩溃（SIGSEGV
# fault addr 0x4）、卡第二屏（mt6582 Android7.1.2 同版本移植实证）。因此 audiohal/audioconf 默认
# 关闭、保留移植源整套以优先保证开机；仅当用户手动勾选时执行，并打印醒目风险警告。
# audiodriver（底层引擎/功放）默认开启——该类库跟随硬件且不参与音频框架 ABI 配对，跨版本安全。
AUDIO_REPLACE_GROUPS = frozenset({
    'audiodriver', 'audiohal', 'audioconf',
})

# 图形栈：GPU(mali等)/gralloc 与移植源 ROM 的 surfaceflinger/图形框架强成套，且是开机合成必需。
# 实测跨大版本（5.0→7.1.2）用底包旧 GPU/gralloc 覆盖移植源 → 黑屏/壁纸异常（mt6582 词典笔实证），
# 故跨大版本【保留移植源、跳过替换】；同 Android 大版本内 C ABI 稳定可替换、照常替换。
# hwcomposer 例外：它直接与底包内核 DISP/DSI 驱动强绑定（走 ioctl 通道，非纯 framework ABI），
# 移植源高版本 hwcomposer 在底包内核上黑屏/壁纸异常（词典笔 5.0→7.1.2 实测：保留移植源 → 黑屏；
# 设备侧换回底包 hwcomposer → 壁纸立即正常）。故 hwcomposer 不在本集合内，跨大版本照常替换=保留底包。
GRAPHICS_REPLACE_GROUPS = frozenset({
    'malidriver', 'gralloc',
})

class updaterutil:
    def __init__(self, fd):
        self.fd = fd
        if not self.fd:
            raise IOError("fd is not valid!")
        self.content = self.__parse_commands
    
    @property
    def __parse_commands(self):
        self.fd.seek(0, 0)
        # #205：非贪婪 (.*?) 会被参数内的括号提前截断，这里允许括号内嵌套一对括号
        commands = re.findall(r'(\w+)\(((?:[^()]*\([^()]*\))*[^()]*)\)', self.fd.read().replace('\n', ''))
        parsed_commands = [[command, *(arg[0] or arg[1] or arg[2] for arg in re.findall(r'(?:"([^"]+)"|(\b\d+\b)|(\b\S+\b))', args))] for command, args in commands]
        return parsed_commands

    def generate(self, author: str, version: str, partitions: dict, sdat: bool = False):
        def add_quotes_if_needed(arg, force_quote=False):
            # #204：纯数字路径（如 symlink 目标为纯数字，罕见）也须加引号；
            # 普通纯数字参数（uid/gid/mode）保持不加引号
            return arg if (arg.isdigit() and not force_quote) else f'"{arg}"'
        self.fd.seek(0, 0)
        updater_script = self.fd.read().replace('\n', '')
        # #205：同上，正则支持参数内一对括号
        pattern = r'(\w+)\(((?:[^()]*\([^()]*\))*[^()]*)\)'
        commands = re.findall(pattern, updater_script)
        filtered_commands = [(command, *(arg[0] or arg[1] or arg[2] for arg in re.findall(r'(?:"([^"]+)"|(\b\d+\b)|(\b\S+\b))', args))) for command, args in commands if command in {'symlink', 'set_metadata_recursive', 'set_metadata'}]
        updater_script_content = []
        for command, *args in filtered_commands:
            if command == 'symlink' and len(args) > 1:
                quoted = [add_quotes_if_needed(args[0])] + [add_quotes_if_needed(a, force_quote=True) for a in args[1:]]
            else:
                quoted = [add_quotes_if_needed(a) for a in args]
            updater_script_content.append(f"{command}({', '.join(quoted)});")

        # #36：partitions 为空（6/7 方案默认无分区信息）时，从移植源 updater-script 自动解析分区路径
        parts = dict(partitions or {})
        if not parts.get("system") or not parts.get("boot"):
            parsed = self.__parse_partitions(updater_script)
            parts.setdefault("system", parsed.get("system"))
            parts.setdefault("boot", parsed.get("boot"))

        if sdat:
            # sdat 卡刷包必须同时具备 system 与 boot 分区信息
            if not (parts.get("system") and parts.get("boot")):
                return None
            sys_ok = boot_ok = True
        else:
            # 常规卡刷包：boot 必需（仅移植内核方案可只刷 boot）；system 缺失时跳过 system 段
            sys_ok = bool(parts.get("system"))
            boot_ok = bool(parts.get("boot"))
            if not boot_ok:
                return None

        header_commands = [
            "ui_print(\"\");",
            "ui_print(\"======== Auto Generated By MTK PORT TOOL ========\");",
            f"ui_print(\"- Author: {author}\");",
            f"ui_print(\"- Version: {version}\");",
            "ui_print(\"- MTK PORT TOOL Info below:\");",
            f"ui_print(\"    TOOL Author: {tool_author}\");",
            f"ui_print(\"    TOOL Version: {tool_version}\");",
            f"ui_print(\"{'='*49}\");",
        ]
        if sdat:
            # sdat 卡刷包：块级写入，文件树/符号链接/metadata 均由 new.dat 内嵌保留
            body_commands = [
                "ifelse(is_mounted(\"/system\"), unmount(\"/system\"));",
                "set_progress(0.1);",
                "ui_print(\"- Flashing system (SDAT)...\");",
                "set_progress(0.2);",
                f"block_image_update(\"{parts['system']}\", package_extract_file(\"system.transfer.list\"), \"system.new.dat\", \"system.patch.dat\");",
                "set_progress(0.8);",
                "ui_print(\"- Flash boot image...\");",
                f"package_extract_file(\"boot.img\", \"{parts['boot']}\");",
                "set_progress(0.9);",
                "ui_print(\"- Done!\");",
                "set_progress(1);",
            ]
        else:
            body_commands = [
                "ifelse(is_mounted(\"/system\"), unmount(\"/system\"));",
            ]
            if sys_ok:
                body_commands += [
                    # 只保留 format（自带创建 ext4 文件系统能力）；run_program("mke2fs")
                    # 与 format 重复格式化，耗时翻倍（#202/#209）
                    f"format(\"ext4\", \"EMMC\", \"{parts['system']}\", \"0\", \"/system\");",
                    "set_progress(0.1);",
                    "ui_print(\"- Mounting system partition...\");",
                    f"mount(\"ext4\", \"EMMC\", \"{parts['system']}\", \"/system\", \"max_batch_time=0,commit=1,data=ordered,barrier=1,errors=panic,nodelalloc\");",
                    "ui_print(\"- Extract system conditionally...\");",
                    "set_progress(0.2);",
                    "package_extract_dir(\"system\", \"/system\");",
                    "set_progress(0.5);",
                    "ui_print(\"- Create symlinks and setup metadata...\");",
                    *updater_script_content,
                    "set_progress(0.8);",
                ]
            else:
                body_commands += [
                    "set_progress(0.1);",
                    "ui_print(\"- 未解析到 system 分区信息，仅刷写 boot...\");",
                ]
            body_commands += [
                "ui_print(\"- Flash boot image...\");",
                f"package_extract_file(\"boot.img\", \"{parts['boot']}\");",
                "set_progress(0.9);",
                "ui_print(\"- Done!\");",
            ]
            if sys_ok:
                body_commands += ["unmount(\"/system\");"]
            body_commands += ["set_progress(1);"]
        full_commands = header_commands + body_commands
        return "\n".join(full_commands)

    def __parse_partitions(self, script: str) -> dict:
        """#36：从移植源 updater-script 文本解析 system/boot 分区路径"""
        parts = {}
        m = re.search(r'(?:format|mount)\("(?:ext4|yaffs2|f2fs)",\s*"EMMC",\s*"([^"]+)"', script, re.I)
        if m:
            parts["system"] = m.group(1)
        else:
            m = re.search(r'block_image_update\("([^"]+)"', script)
            if m:
                parts["system"] = m.group(1)
        for m in re.finditer(r'package_extract_file\(\s*"([^"]*boot[^"]*)",\s*"([^"]+)"\s*\)', script, re.I):
            parts["boot"] = m.group(2)
            break
        return parts

class ziputil:
    def __init__(self):
        pass

    @staticmethod
    def _safe_extract_member(zipf, name, outdir):
        """#170 zip slip：校验解压目标路径不逃出 outdir"""
        outdir_abs = op.abspath(outdir)
        target = op.abspath(op.join(outdir_abs, name))
        if not target.startswith(outdir_abs + op.sep) and target != outdir_abs:
            raise ValueError(f"非法 zip 条目（路径穿越）: {name}")
        zipf.extract(name, outdir_abs)
        # #193：S_IFLNK 条目经 zipfile.extract 后类型信息丢失（Windows 解成普通文件、
        # 无 !<symlink> 标记），导致 decompress→compress 往返后符号链接变普通文件。
        # 此处还原为与 Windows 解包产物一致的 !<symlink> 标记文件（目标转 UTF-16 带 BOM），
        # compress 侧统一识别（#122 词典笔 WiFi 根因同源）——闭环。
        try:
            _zi = zipf.getinfo(name)
            _is_symlink = (_zi.create_system == 3 and
                           ((_zi.external_attr >> 16) & 0o170000) == 0o120000)
            if _is_symlink and not op.islink(target):
                with open(target, 'rb') as _f:
                    _raw = _f.read()
                _text = _raw.decode('utf-8', errors='replace').rstrip('\0')
                with open(target, 'wb') as _f:
                    _f.write(b"!<symlink>" + _text.encode('utf-16') + b'\0\0')
        except (OSError, KeyError, UnicodeError):
            pass

    _ZIP64_LIMIT = (1 << 31) - 1
    _ZIP_MEM_LIMIT = 4 * 1024 * 1024

    @staticmethod
    def _resolve_workers(workers, task_count, default_max=8):
        if workers is None:
            try:
                cpu = os.cpu_count() or 2
            except Exception:
                cpu = 2
            workers = min(default_max, max(2, cpu))
        try:
            workers = int(workers)
        except (TypeError, ValueError):
            workers = 1
        return max(1, min(workers, max(1, task_count)))

    @staticmethod
    def _remove_partial(name, outdir_abs):
        target = op.abspath(op.join(outdir_abs, name))
        if op.isfile(target):
            try:
                unlink(target)
            except OSError:
                pass

    @staticmethod
    def _corrupt_error(name):
        return ValueError(
            f"移植包内文件 {name} 数据损坏（CRC 校验失败或压缩数据异常），"
            "移植包可能下载不完整或已损坏，请重新获取移植包"
        )

    @staticmethod
    def decompress(zippath: str, outdir: str, workers=None):
        """解压 zip 到 outdir。

        #33：包损坏时给出可读提示，不静默跳过任何条目。任一条目数据损坏
        （CRC 不符 / deflate 流非法 / 文件头非法）时，先删除写了一半的目标文件，
        再抛出说明“移植包损坏、请重新获取”的异常；中央目录本身读不出来
        （多为下载不完整）时同样处理。

        多线程版本：按 zip 条目分发到线程池，每个工作线程持有独立 ZipFile 句柄，
        避免多个线程争用同一个文件流；目录条目在主线程顺序创建，文件条目并行解压，
        错误处理与单线程版本保持一致。
        """
        outdir_abs = op.abspath(outdir)
        try:
            zipf = ZipFile(zippath, 'r')
        except BadZipFile:
            raise ValueError(
                f"移植包不是有效的 zip 文件或已损坏（可能下载不完整）：{zippath}，请重新获取移植包"
            ) from None
        with zipf:
            infos = zipf.infolist()
            names = []
            for zi in infos:
                name = zi.filename
                target = op.abspath(op.join(outdir_abs, name))
                if not target.startswith(outdir_abs + op.sep) and target != outdir_abs:
                    raise ValueError(f"非法 zip 条目（路径穿越）: {name}")
                if zi.is_dir():
                    if not op.isdir(target):
                        os.makedirs(target, exist_ok=True)
                else:
                    parent = op.dirname(target)
                    if parent and not op.isdir(parent):
                        os.makedirs(parent, exist_ok=True)
                    names.append(name)

            worker_count = ziputil._resolve_workers(workers, len(names), default_max=4)
            if worker_count <= 1 or len(names) <= 1:
                for name in names:
                    try:
                        ziputil._safe_extract_member(zipf, name, outdir_abs)
                    except (BadZipFile, zlib.error, EOFError):
                        ziputil._remove_partial(name, outdir_abs)
                        raise ziputil._corrupt_error(name) from None
                return

            local = threading.local()
            opened = []
            opened_lock = threading.Lock()

            def _thread_zipf():
                zf = getattr(local, 'zipf', None)
                if zf is None:
                    zf = ZipFile(zippath, 'r')
                    local.zipf = zf
                    with opened_lock:
                        opened.append(zf)
                return zf

            def _extract_worker(name):
                try:
                    ziputil._safe_extract_member(_thread_zipf(), name, outdir_abs)
                except (BadZipFile, zlib.error, EOFError):
                    ziputil._remove_partial(name, outdir_abs)
                    raise ziputil._corrupt_error(name) from None

            executor = ThreadPoolExecutor(max_workers=worker_count)
            futures = [executor.submit(_extract_worker, name) for name in names]
            try:
                for fut in as_completed(futures):
                    fut.result()
            except BaseException:
                for fut in futures:
                    fut.cancel()
                raise
            finally:
                executor.shutdown(wait=True)
                for zf in opened:
                    try:
                        zf.close()
                    except Exception:
                        pass

    def extract_onefile(zippath: str, filename: str, outpath: str):
        with ZipFile(zippath, 'r') as zipf:
            outdir = op.dirname(outpath)
            ziputil._safe_extract_member(zipf, filename, outdir)

    @staticmethod
    def _write_symlink_entry(zipf, zip_path, target):
        _zi = ZipInfo(zip_path)
        _zi.create_system = 3                 # Unix
        _zi.external_attr = 0o120777 << 16    # S_IFLNK | rwxrwxrwx
        _zi.compress_type = ZIP_DEFLATED
        zipf.writestr(_zi, target)

    @staticmethod
    def _compress_worker(file_path, level, tmp_dir, seq, mem_limit):
        """线程池工作函数：读取文件并计算 CRC / deflate 压缩数据。

        小文件把压缩结果留在内存；大文件写入临时文件，避免同时缓存多个大文件
        的压缩结果导致内存暴涨。返回 (payload_or_path, crc, 原始大小, 压缩大小)。
        """
        crc = 0
        file_size = 0
        compress_size = 0
        compressor = zlib.compressobj(level, zlib.DEFLATED, -15)
        in_memory = op.getsize(file_path) <= mem_limit
        parts = [] if in_memory else None
        out_path = None
        out_fp = None
        try:
            if not in_memory:
                out_path = op.join(tmp_dir, f'zip_{seq}.tmp')
                out_fp = open(out_path, 'wb')
            with open(file_path, 'rb') as src:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    file_size += len(chunk)
                    crc = zlib.crc32(chunk, crc)
                    data = compressor.compress(chunk)
                    if data:
                        compress_size += len(data)
                        if in_memory:
                            parts.append(data)
                        else:
                            out_fp.write(data)
            data = compressor.flush()
            if data:
                compress_size += len(data)
                if in_memory:
                    parts.append(data)
                else:
                    out_fp.write(data)
            if not in_memory:
                out_fp.close()
                out_fp = None
            crc &= 0xFFFFFFFF
            if in_memory:
                return b''.join(parts), crc, file_size, compress_size
            return out_path, crc, file_size, compress_size
        finally:
            if out_fp is not None:
                try:
                    out_fp.close()
                except OSError:
                    pass

    @staticmethod
    def _append_precompressed(zipf, zinfo, payload):
        """把已并行压缩好的数据按顺序写入 ZipFile，并更新其内部索引。"""
        zipf.fp.seek(zipf.start_dir)
        zinfo.header_offset = zipf.fp.tell()
        # UTF-8 文件名标志：仅非 ASCII 文件名需要；旧版 Python 的 FileHeader
        # 不会自行纠正 flag_bits，统一置 0x800 会让纯 ASCII 条目也带上该标志。
        if zinfo.filename.isascii():
            zinfo.flag_bits &= ~0x800
        else:
            zinfo.flag_bits |= 0x800
        if hasattr(zipf, '_writecheck'):
            zipf._writecheck(zinfo)
        zipf._didModify = True
        zip64 = zinfo.file_size * 1.05 > ziputil._ZIP64_LIMIT
        zipf.fp.write(zinfo.FileHeader(zip64))
        if isinstance(payload, bytes):
            zipf.fp.write(payload)
        else:
            try:
                with open(payload, 'rb') as src:
                    while True:
                        chunk = src.read(1024 * 1024)
                        if not chunk:
                            break
                        zipf.fp.write(chunk)
            finally:
                try:
                    os.unlink(payload)
                except OSError:
                    pass
        zipf.filelist.append(zinfo)
        zipf.NameToInfo[zinfo.filename] = zinfo
        zipf.start_dir = zipf.fp.tell()

    @staticmethod
    def compress(zippath: str, indir: str, workers=None):
        """打包 zip；文件压缩按条目并行，写入顺序与遍历顺序保持一致。

        真符号链接与 Windows 的 !<symlink> 标记文件仍由主线程按原顺序写入；
        普通文件由线程池并行计算 CRC 与 deflate 数据，主线程只负责按顺序写本地
        头、压缩数据和中央目录，避免 zipfile 写端并发冲突。
        """
        _symlink_mark = bytes.fromhex('213C73796D6C696E6B3EFFFE')
        ops = []
        for root, dirs, files in walk(indir):
            # os.walk 把指向目录的符号链接放在 dirs 且默认不跟随，若不单独收集
            # 会在打包时被静默丢弃；写入 S_IFLNK 条目并移出 dirs，避免误递归。
            for dname in list(dirs):
                dpath = op.join(root, dname)
                if not op.islink(dpath):
                    continue
                try:
                    _target = readlink(dpath)
                except OSError:
                    continue
                dirs.remove(dname)
                zip_path = op.relpath(op.abspath(dpath), op.abspath(indir)).replace('\\', '/')
                ops.append(('link', zip_path, _target))
            for file in files:
                file_path = op.join(root, file)
                zip_path = op.relpath(op.abspath(file_path), op.abspath(indir)).replace('\\', '/')
                # 真符号链接（类 Unix 环境解包 S_IFLNK 条目时 zipfile 直接建 os.symlink，
                # 无 !<symlink> 标记）→ 读取链接目标，写回带 Unix 软链接属性的条目；
                # 否则 zipf.write 会跟随链接把目标内容当普通文件写入，往返后类型丢失。
                if op.islink(file_path):
                    try:
                        _target = readlink(file_path)
                        ops.append(('link', zip_path, _target))
                        continue
                    except OSError:
                        pass
                # Windows 解包产物中的软链接标记文件（!<symlink>）→ 转成带 Unix 软链接
                # 属性的 zip 条目（数据为链接目标文本），刷机侧才能恢复为真正的符号链接；
                # 否则会被当作普通小文件刷入，命令不可执行（#122 词典笔 WiFi 根因）。
                try:
                    with open(file_path, 'rb') as _f:
                        _head = _f.read(12)
                    if _head == _symlink_mark:
                        with open(file_path, 'rb') as _f:
                            _f.seek(12)
                            _target = _f.read().decode('utf-16').rstrip('\0')
                        ops.append(('marker', zip_path, _target))
                        continue
                except OSError:
                    pass
                ops.append(('file', file_path, zip_path))

        file_count = sum(1 for item in ops if item[0] == 'file')
        worker_count = ziputil._resolve_workers(workers, file_count, default_max=8)
        if worker_count <= 1 or file_count <= 1:
            with ZipFile(zippath, 'w', ZIP_DEFLATED) as zipf:
                for kind, file_path, zip_path in ops:
                    if kind == 'file':
                        zipf.write(file_path, zip_path)
                    else:
                        ziputil._write_symlink_entry(zipf, file_path, zip_path)
            return

        tmp_dir = tempfile.mkdtemp(prefix='mtk_zip_')
        executor = ThreadPoolExecutor(max_workers=worker_count)
        seq = 0
        pending = deque()
        try:
            with ZipFile(zippath, 'w', ZIP_DEFLATED) as zipf:
                level = getattr(zipf, 'compresslevel', None)
                if level is None:
                    level = zlib.Z_DEFAULT_COMPRESSION
                max_inflight = max(2, worker_count * 2)

                def _drain_one():
                    zinfo, fut = pending.popleft()
                    payload, crc, file_size, compress_size = fut.result()
                    zinfo.CRC = crc
                    zinfo.file_size = file_size
                    zinfo.compress_size = compress_size
                    ziputil._append_precompressed(zipf, zinfo, payload)

                for kind, file_path, zip_path in ops:
                    if kind != 'file':
                        while pending:
                            _drain_one()
                        ziputil._write_symlink_entry(zipf, file_path, zip_path)
                        continue
                    while len(pending) >= max_inflight:
                        _drain_one()
                    zinfo = ZipInfo.from_file(
                        file_path, zip_path,
                        strict_timestamps=getattr(zipf, '_strict_timestamps', True))
                    zinfo.compress_type = ZIP_DEFLATED
                    # Python 3.10~3.12 的 ZipInfo 只有私有 _compresslevel；
                    # 直接写 zinfo.compress_level 会 AttributeError（云端 #55）。
                    if hasattr(zinfo, 'compress_level'):
                        zinfo.compress_level = zipf.compresslevel
                    elif hasattr(zinfo, '_compresslevel'):
                        zinfo._compresslevel = zipf.compresslevel
                    fut = executor.submit(
                        ziputil._compress_worker, file_path, level, tmp_dir, seq,
                        ziputil._ZIP_MEM_LIMIT)
                    seq += 1
                    pending.append((zinfo, fut))
                while pending:
                    _drain_one()
        finally:
            executor.shutdown(wait=True, cancel_futures=True)
            rmtree(tmp_dir, ignore_errors=True)

class xz_util:
    def __init__(self):
        pass

    def compress(src_file_path, dest_file_path):
        with open(src_file_path, 'rb') as src_file:
            with lzma.open(dest_file_path, 'wb') as dest_file:
                dest_file.write(src_file.read())

class bootutil:
    def __init__(self, bootpath):
        self.bootpath = op.abspath(bootpath)
        self.bootdir = op.dirname(self.bootpath)
        self.retcwd = getcwd()
    
    def unpack(self):
        chdir(self.bootdir)
        err_buf = StringIO()
        try:
            with contextlib.redirect_stderr(err_buf):
                unpack_bootimg(self.bootpath)
        except Exception:
            sys.stderr.write(err_buf.getvalue())
            # #43-6：解析失败的说明已由 bootimg.py 的中文异常给出；
            # #46-1：原先这里再写一句"不是有效的 boot/recovery 镜像"，与异常文本重复，
            #        现在只转发内层 stderr 并原样上抛，异常类型与调用方行为不变
            raise
        finally:
            chdir(self.retcwd)
    
    def repack(self):
        chdir(self.bootdir)
        try:
            with open("bootinfo.txt", encoding='utf-8-sig') as f:
                (
                    base,
                    ramdisk_addr,
                    second_addr,
                    tags_addr,
                    page_size,
                    name,
                    cmdline,
                    padding_size,
                ) = [i.lstrip("\x00").rstrip().split(':', 1)[1] for i in iter(f.readline, "")]
            cmdline = cmdline.strip()  # #174：与 base/page_size 等数值字段去空格对齐
            err_buf = StringIO()
            try:
                with contextlib.redirect_stderr(err_buf):
                    repack_bootimg(base, cmdline, page_size, padding_size, None)
            except Exception:
                sys.stderr.write(err_buf.getvalue())
                raise
        finally:
            chdir(self.retcwd)
    
    def __enter__(self):
        return self

    def __exit__(self, *vars):
        chdir(self.retcwd)

class portutils:
    def __init__(self, items: dict, bootimg: str, sysimg: str, port_source, source_type: str, genimg: bool = False, stdlog = None):
        self.items = items
        self.sysimg = sysimg
        self.bootimg = bootimg
        self.port_source = port_source  # zip路径 或 (boot.img, system.img)元组
        self.source_type = source_type  # 'zip' 或 'img'
        self.genimg = genimg  # True=输出img，False=输出zip
        # 输出统一放在 out/<时间戳>/ 子目录（点击开始移植时生成，Windows 目录名不允许冒号，用中文冒号）
        self.outdir = Path("out") / time.strftime("%Y%m%d-%H：%M：%S")
        self.outdir.mkdir(parents=True, exist_ok=True)
        self.std = stdlog if stdlog else stdout
        self.sdat = False  # 提前赋值，确保属性始终存在
        # 跨 Android 大版本标志：底包与移植源主版本不同时为 True。
        # 在 __port_system 版本检测后置位；置位后对音频/相机/媒体硬解/RIL/WiFi/蓝牙
        # 等独立服务型 HAL 的跨版本替换打印【高风险提示但仍执行】（由用户自行决定），
        # 图形栈默认不替换：malidriver/gralloc 跨大版本保留移植源跳过，hwcomposer 保留底包照常替换。
        self._cross_major = False
        if not self.__check_exist:
            print(tagline('error', "【检查失败】必要文件不存在，移植流程终止"), file=self.std)
            raise RuntimeError("移植初始化失败：底包或移植源文件不存在，请检查路径配置")
    
    @property
    def __check_exist(self) -> bool:
        # LK去警告 模式：只需 LK 镜像文件
        if self._flag('lk_patch_mode'):
            if not Path(self.bootimg).exists():
                print(tagline('error', f"【缺失文件】LK镜像 {self.bootimg} 不存在"), file=self.std)
                return False
            return True
        # Recovery 模式：只需底包Recovery + 移植Recovery（无 system 参与）
        if self._flag('recovery_only_mode'):
            if not Path(self.bootimg).exists():
                print(tagline('error', f"【缺失文件】底包Recovery镜像 {self.bootimg} 不存在"), file=self.std)
                return False
            port_boot, _port_sys = self.port_source
            if not Path(port_boot).exists():
                print(tagline('error', f"【缺失文件】移植Recovery镜像 {port_boot} 不存在"), file=self.std)
                return False
            return True
        # kernel-only 模式：只需底包boot + 移植源boot（无 system 参与）
        if self._flag('kernel_only_mode'):
            if not Path(self.bootimg).exists():
                print(tagline('error', f"【缺失文件】底包boot镜像 {self.bootimg} 不存在"), file=self.std)
                return False
            if self.source_type == 'zip':
                if not Path(self.port_source).exists():
                    print(tagline('error', f"【缺失文件】移植包 {self.port_source} 不存在"), file=self.std)
                    return False
            else:
                port_boot, _port_sys = self.port_source
                if not Path(port_boot).exists():
                    print(tagline('error', f"【缺失文件】移植用boot.img {port_boot} 不存在"), file=self.std)
                    return False
            return True
        # 检查底包
        for i in (self.sysimg, self.bootimg):
            if not Path(i).exists():
                print(tagline('error', f"【缺失文件】底包文件 {i} 不存在"), file=self.std)
                return False
        # 检查移植源
        if self.source_type == 'zip':
            if not Path(self.port_source).exists():
                print(tagline('error', f"【缺失文件】移植包 {self.port_source} 不存在"), file=self.std)
                return False
        else:
            port_boot, port_sys = self.port_source
            if not Path(port_boot).exists():
                print(tagline('error', f"【缺失文件】移植用boot.img {port_boot} 不存在"), file=self.std)
                return False
            if not Path(port_sys).exists():
                print(tagline('error', f"【缺失文件】移植用system.img {port_sys} 不存在"), file=self.std)
                return False
        return True

    def _flag(self, item: str) -> bool:
        """读取移植项开关。优先顶层键（UI 设置方式），回退到 flags 字典。"""
        return bool(self.items.get(item, self.items.get('flags', {}).get(item, False)))

    def __print_boot_info(self, label: str, bootdir: Path):
        """自动读取并打印 boot 镜像信息（内核版本/GCC/boot头参数）。"""
        rows = []
        for kname in ("kernel", "kernel.gz"):
            if bootdir.joinpath(kname).exists():
                lv, gcc = _extract_linux_ver(bootdir.joinpath(kname))
                if lv:
                    rows.append(("内核版本", lv + (f"（GCC {gcc}）" if gcc else "")))
                break
        bi = _read_bootinfo(bootdir.joinpath("bootinfo.txt"))
        for key, label2 in (("base", "base地址"), ("ramdisk_addr", "ramdisk地址"),
                            ("second_addr", "second地址"), ("tags_addr", "tags地址"),
                            ("page_size", "页大小"), ("name", "boot名称"),
                            ("cmdline", "cmdline")):
            if bi.get(key):
                rows.append((label2, bi[key]))
        _print_rows(self.std, f"【信息】{label} boot.img", rows)

    def __print_system_info(self, label: str, prop_path: str, sys_dir: str):
        """自动读取并打印 system 镜像信息（build.prop 关键字段 + 目录布局）。"""
        _print_rows(self.std, f"【信息】{label} system.img",
                    _system_info_rows(prop_path, sys_dir))

    def __check_abi_warning(self, side: str):
        """移植包 vs 底包 ABI（32/64 位）一致性检查：不一致时【严重警告】但不阻断。
        side='boot' 查 tmp/base 与 tmp/port（kernel/kernel.gz/initrd/init）；
        side='system' 查 base/system 与 tmp/rom/system（abilist/ELF 实测/lib64 兜底）。"""
        try:
            if side == 'boot':
                base_abi = _infer_boot_abi(Path("tmp/base"))
                port_abi = _infer_boot_abi(Path("tmp/port"))
                side_name = "boot"
            else:
                base_abi = _infer_dir_abi(Path("base/system"))
                port_abi = _infer_dir_abi(Path("tmp/rom/system"))
                side_name = "system"
        except Exception:
            print(tagline('warn', f"【信息】{side} 架构检测异常，已跳过（不影响移植）"), file=self.std)
            return
        base_tag = {1: '32位', 2: '64位'}.get(base_abi, '未知')
        port_tag = {1: '32位', 2: '64位'}.get(port_abi, '未知')
        if base_abi is not None and port_abi is not None and base_abi != port_abi:
            print(tagline('warn', f"【严重警告】{side_name} 架构不匹配：底包 {base_tag} vs 移植源 {port_tag}"), file=self.std)
            print(tagline('warn', "  32 位移植包配 64 位底包（或反之）会导致内核与用户态 ABI 不匹配，开机卡在第一屏（卡一）"), file=self.std)
            print(tagline('warn', "  请确认移植包与底包同为 32 位或同为 64 位后再移植；本工具按勾选继续执行，不阻断"), file=self.std)
        else:
            if base_abi is None or port_abi is None:
                print(f"【信息】{side_name} 架构：底包 {base_tag} / 移植源 {port_tag}（部分无法识别 ELF，仅作参考）", file=self.std)
            else:
                print(f"【信息】{side_name} 架构一致：底包 {base_tag} / 移植源 {port_tag}", file=self.std)

    @staticmethod
    def _exec_timeout_for(cmd):
        """按外部命令类型返回超时秒数；0 表示不限制（仅供特殊调用覆盖）。"""
        if not cmd or not isinstance(cmd[0], str):
            return 300
        name = Path(cmd[0]).name.lower()
        if name in ('simg2img', 'img2simg'):
            return 300
        if name == 'magiskboot':
            return 120
        if name == 'make_ext4fs':
            return 600
        return 300

    def execv(self, cmd, verbose=False, timeout=None):
        """
        执行系统命令（优化版）
        :param cmd: 命令列表
        :param verbose: 是否输出原始命令和完整输出
        :param timeout: 超时秒数；None 时按命令类型自动选择，0 表示不限制
        :return: (返回码, 命令输出字节串)
        """
        if verbose:
            print(f"【执行命令】{' '.join(cmd)}", file=self.std)
        
        creationflags = subprocess.CREATE_NO_WINDOW if osname == 'nt' else 0
        # 防御：Linux 下 zip 解压可能丢失执行权限，执行前确保目标二进制可执行（#62）
        if osname != 'nt' and cmd and isinstance(cmd[0], str):
            try:
                os.chmod(cmd[0], 0o755)
            except OSError:
                pass
        if timeout is None:
            timeout = self._exec_timeout_for(cmd)
        try:
            ret = subprocess.run(
                cmd,
                shell=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
                timeout=timeout or None
            )
            cmd_output = ret.stdout
            ret_code = ret.returncode
        except subprocess.TimeoutExpired:
            err_msg = f"【执行超时】命令超过 {timeout} 秒未结束，已终止：{os.path.basename(cmd[0]) if cmd else ''}"
            self.std.write(err_msg + "\n")
            return (-2, err_msg.encode('utf-8'))
        except Exception as e:
            err_msg = f"【执行失败】无法执行命令：{str(e)}"
            self.std.write(err_msg + "\n")
            return (-1, err_msg.encode('utf-8'))
        
        if verbose:
            output_str = cmd_output.decode('utf-8', errors='ignore')
            print(f"【命令输出】{output_str}", file=self.std)
        
        return (ret_code, cmd_output)

    def __decompress_portzip(self):
        outdir = Path("tmp/rom")
        if outdir.exists():
            print("【清理临时文件】删除已有 tmp/rom 目录", file=self.std)
            _rmtree(outdir)
        outdir.mkdir(parents=True)
        
        # Recovery 模式：无 system 参与，移植源 recovery 由 __port_boot 直接处理
        if self._flag('recovery_only_mode'):
            print("【Recovery模式】跳过 system 复制，移植源 recovery 直接进入移植流程", file=self.std)
            return
        # kernel-only 模式：无 system 参与，移植源仅需提供 boot
        if self._flag('kernel_only_mode'):
            if self.source_type == 'zip':
                print(f"【解压移植包】正在解压 {self.port_source} 到 tmp/rom...", file=self.std)
                ziputil.decompress(self.port_source, str(outdir))
                print("【解压完成】移植包已解压到 tmp/rom", file=self.std)
            else:
                port_boot, _port_sys = self.port_source
                _copy_file(port_boot, outdir.joinpath("boot.img"))
                print("【kernel-only】仅复制移植源 boot.img（不处理 system）", file=self.std)
            return

        if self.source_type == 'zip':
            print(f"【解压移植包】正在解压 {self.port_source} 到 tmp/rom...", file=self.std)
            ziputil.decompress(self.port_source, str(outdir))
            print("【解压完成】移植包已解压到 tmp/rom", file=self.std)
        else:
            print("【复制镜像】正在复制移植用镜像文件到 tmp/rom...", file=self.std)
            port_boot, port_sys = self.port_source
            # 复制到tmp/rom供后续处理（#43-1：流式复制，避免 GB 级 system.img 整读进内存）
            _copy_file(port_boot, outdir.joinpath("boot.img"))
            _copy_file(port_sys, outdir.joinpath("system.img"))
            print("【复制完成】boot.img和system.img已复制到 tmp/rom", file=self.std)
    
    def __port_boot(self) -> bool:
        def __replace(src: Path, dest: Path):
            print(f"【文件替换】{src.name} -> {dest.parent}/{dest.name}...", file=self.std)
            dest.parent.mkdir(parents=True, exist_ok=True)
            _clear_attrs(dest)
            _copy_file(src, dest)
            return True
        
        basedir = Path("tmp/base")
        portdir = Path("tmp/port")
        
        # 清理旧目录
        if basedir.exists():
            _rmtree(basedir)
        if portdir.exists():
            _rmtree(portdir)
        basedir.mkdir(parents=True)
        portdir.mkdir(parents=True)
        
        # Recovery 模式处理 recovery.img，否则处理 boot.img
        imgname = 'recovery.img' if self._flag('recovery_only_mode') else 'boot.img'
        labelname = 'Recovery镜像' if self._flag('recovery_only_mode') else 'boot.img'
        
        # 复制底包镜像并解包
        print(f"【处理底包】复制底包{labelname}到 tmp/base...", file=self.std)
        _copy_file(self.bootimg, basedir.joinpath(imgname))
        base = basedir.joinpath(imgname)
        
        # 处理移植源boot.img
        if self.source_type == 'zip':
            try:
                print("【提取boot.img】从移植包中提取boot.img...", file=self.std)
                ziputil.extract_onefile(self.port_source, "boot.img", "tmp/port/")
            except Exception as e:
                err_msg = f"【提取失败】无法从移植包解压boot.img：{str(e)}"
                print(err_msg, file=self.std)
                return False
        else:
            port_boot, _ = self.port_source
            print(f"【复制{labelname}】复制移植用{labelname}到 tmp/port...", file=self.std)
            _copy_file(port_boot, Path("tmp/port").joinpath(imgname))
        
        port = Path(portdir.joinpath(imgname))
        
        # 解包镜像（recovery 模式下为 recovery.img）
        print(f"【解包{imgname}】正在解包底包{imgname}...", file=self.std)
        bootutil(str(base)).unpack()
        print(f"【解包{imgname}】正在解包移植源{imgname}...", file=self.std)
        bootutil(str(port)).unpack()

        # 自动读取并打印底包/移植源 boot 信息
        self.__print_boot_info("底包", basedir)
        self.__print_boot_info("移植源", portdir)

        # ABI 架构一致性检查（32/64 位不匹配 → 卡一，§160）
        self.__check_abi_warning("boot")
        
        # 执行移植逻辑（recovery 模式下为 recovery.img）
        print(f"【开始移植】执行{imgname}移植逻辑...", file=self.std)
        for item in self.items['flags']:
            item_flag = self._flag(item)
            if not item_flag:
                continue
            
            match item:
                case 'replace_kernel':
                    print("【移植项】替换内核文件...", file=self.std)
                    for i in self.items.get('replace', {}).get('kernel', []):
                        if basedir.joinpath(i).exists():
                            print(f"  - 替换 {i}", file=self.std)
                            __replace(basedir.joinpath(i), portdir.joinpath(i))
                        else:
                            print(tagline('warn', f"  - 跳过 {i}（底包中不存在）"), file=self.std)
                    # 底包只有一种内核格式时，清掉移植源残留的另一格式，防止 repack 误选
                    # 保护：删除前确认 portdir 里已有底包格式的内核（即替换已成功），否则不删并警告——
                    # 避免 replace.kernel 未配对应格式时把唯一内核删掉导致 repack 报 FileNotFoundError
                    if basedir.joinpath('kernel').exists() and not basedir.joinpath('kernel.gz').exists():
                        stale = portdir.joinpath('kernel.gz')
                        if stale.exists() and portdir.joinpath('kernel').exists():
                            print("  - 移除移植源残留的 kernel.gz（底包为未压缩内核）", file=self.std)
                            stale.unlink()
                        elif stale.exists():
                            print("  - 保留移植源 kernel.gz（底包 kernel 未替换到移植源，删除将导致无内核可打包）", file=self.std)
                    if basedir.joinpath('kernel.gz').exists() and not basedir.joinpath('kernel').exists():
                        stale = portdir.joinpath('kernel')
                        if stale.exists() and portdir.joinpath('kernel.gz').exists():
                            print("  - 移除移植源残留的 kernel（底包为压缩内核）", file=self.std)
                            stale.unlink()
                        elif stale.exists():
                            print("  - 保留移植源 kernel（底包 kernel.gz 未替换到移植源，删除将导致无内核可打包）", file=self.std)
                case 'replace_fstab':
                    print("【移植项】替换分区表文件...", file=self.std)
                    for i in self.items.get('replace', {}).get('fstab', []):
                        if basedir.joinpath(i).exists():
                            print(f"  - 替换 {i}", file=self.std)
                            __replace(basedir.joinpath(i), portdir.joinpath(i))
                        else:
                            print(tagline('warn', f"  - 跳过 {i}（底包中不存在）"), file=self.std)
                case 'patch_binder_kernel':
                    print("【移植项】3.4.5 内核 Binder NULL 守卫补丁...", file=self.std)
                    _kn = None
                    for _c in ('kernel', 'kernel.gz'):
                        if portdir.joinpath(_c).exists():
                            _kn = portdir.joinpath(_c); break
                    if _kn is None:
                        print(tagline('warn', "  - 跳过（boot 内未找到内核文件）"), file=self.std)
                        continue
                    _tmpk = portdir.joinpath('kernel.patched')
                    _k = KernelImage(_kn)
                    if _k.has('selinuxfs'):
                        print(tagline('warn', "  ! 移植源内核带 selinuxfs，可能非 3.4.5 无 SELinux 情形；仍尝试 Binder 补丁"), file=self.std)
                    _diag = []
                    _man = patch_binder(_k, str(_tmpk), _diag)
                    if _man:
                        _clear_attrs(_kn)
                        _kn.write_bytes(_tmpk.read_bytes())
                        _tmpk.unlink()
                        print(f"  - 补丁完成：site {_man['site']} -> cave {_man['cave']}（{_man.get('cave_len','?')} 字节空洞，唯一特征 {_man.get('candidates','?')} 处）", file=self.std)
                        print("  - 内核已就地修补（zImage 总长不变，FNAME 填充）", file=self.std)
                    else:
                        if _tmpk.exists():
                            _tmpk.unlink()
                        for _m in _diag:
                            print(tagline('error', f"  ! {_m}"), file=self.std)
                        print(tagline('warn', "  - 未打 Binder 补丁（内核可能已修补、非该代 binder，或特征/跳转校验未通过），保持原件"), file=self.std)
                case 'selinux_disabled_cmdline':
                    print("【移植项】3.4.5 SELinux 启动失败防护（底包无 selinuxfs）...", file=self.std)
                    # 事实（AOSP 7.0.0_r1/7.1.2_r36）：stock init 的
                    # selinux_status_from_cmdline() 只认 permissive，无 disabled 值；
                    # load_policy 失败 → security_failure() → 重启进 recovery。
                    # 因此 cmdline 对 stock 7.x init **无效**；只有 donor init 已打过
                    # 社区补丁（去掉失败重启路径）才可继续。这里做字节级核验，
                    # stock/partial 一律不写 cmdline，也不再继续出包。
                    _init_check = portdir.joinpath('initrd', 'init')
                    _verdict = 'unknown'
                    if _init_check.is_file():
                        _v = classify_init_selinux_boot(_init_check.read_bytes())
                        _verdict = _v['verdict']
                        if _verdict == 'patched':
                            print("  - 移植源 init 核验：无 SELinux 启动失败重启路径（已被社区补丁去除），"
                                  "cmdline disabled 作保险写入", file=self.std)
                        elif _verdict == 'stock':
                            print(tagline('warn', "  ! 【高风险】移植源 init 仍是 stock 逻辑（解析 androidboot.selinux"
                                  " 且引用 security_failure）：stock 7.x 只认 permissive，"
                                  "底包无 selinuxfs 时 load_policy 失败会直接重启进 recovery。"
                                  "cmdline 无法修复此路径，需先对 init 打社区补丁"
                                  "（load_policy 失败分支 return false）后重试"), file=self.std)
                        elif _verdict == 'partial':
                            print(tagline('warn', "  ! 移植源 init 的 SELinux 失败路径特征不完整（部分补丁），"
                                  "建议人工反汇编确认 load_policy 失败是否仍会重启"), file=self.std)
                        else:
                            print(tagline('warn', "  - 移植源 init 未检出该失败消息（可能为 4.x init 或非 ELF32），"
                                  "按保险写入 cmdline"), file=self.std)
                    else:
                        print(tagline('warn', "  - 未找到移植源 initrd/init，无法核验 SELinux 失败路径；"
                              "按 unknown 处理，仅写保险 cmdline"), file=self.std)

                    if _verdict in ('stock', 'partial'):
                        print(tagline('error', "  ! 已中止本次移植：stock/partial init 无法靠 cmdline 修复，"
                              "继续出包会在开机时重启进 recovery；请先修 init 再重跑本项"
                              "（不产出必然 bootloop 的包）"), file=self.std)
                        return False

                    _bi_path = portdir.joinpath("bootinfo.txt")
                    if not _bi_path.exists():
                        print(tagline('warn', "  - 跳过（未找到 bootinfo.txt）"), file=self.std)
                        continue
                    _lines = [i.rstrip('\n') for i in _bi_path.open(encoding='utf-8-sig').readlines()]
                    _changed = False
                    for _i, _l in enumerate(_lines):
                        if _l.startswith('cmdline:'):
                            _cmd = _l.split(':', 1)[1].strip()
                            if 'androidboot.selinux=' in _cmd:
                                _new_cmd = re.sub(r'androidboot\.selinux=\w+',
                                                  'androidboot.selinux=disabled', _cmd)
                            else:
                                _new_cmd = _cmd + ' androidboot.selinux=disabled'
                            if _new_cmd != _cmd:
                                _lines[_i] = 'cmdline:' + _new_cmd; _changed = True
                    if _changed:
                        _clear_attrs(_bi_path)
                        with _bi_path.open('w', encoding='utf-8', newline='\n') as _f:
                            _f.write('\n'.join(_lines) + '\n')
                        print("  - cmdline 已设为 androidboot.selinux=disabled", file=self.std)
                    else:
                        print("  - cmdline 无需修改", file=self.std)
                case 'patch_module_order':
                    print("【移植项】3.4.5 MTK 模块加载顺序重写...", file=self.std)
                    _rcdir = portdir.joinpath('initrd')
                    if not _rcdir.is_dir():
                        print(tagline('warn', "  - 跳过（未找到 initrd 目录）"), file=self.std)
                        continue
                    _rcs = sorted(p for p in _rcdir.glob('init.mt*.rc') if p.is_file()
                                  and not p.name.endswith(('.usb.rc', '.aee.rc', '.environ.rc')))
                    if not _rcs:
                        print(tagline('warn', "  - 跳过（未找到平台主 rc）"), file=self.std)
                        continue
                    _rc = _rcs[0]
                    _wlan = None
                    if '6572' in _rc.name:
                        _wlan = 'wlan_mt6572.ko'
                    elif '6582' in _rc.name or '6592' in _rc.name:
                        _wlan = 'wlan_mt6582.ko'
                    _txt = _rc.read_text(encoding='utf-8', errors='replace')
                    _new, _total, _miss, _changed, _note = rewrite_mtk_module_loads(
                        _txt, wlan_name=_wlan)
                    if _note:
                        print(f"  - {_note}", file=self.std)
                    if not _changed:
                        print(f"  - {_rc.name} 模块加载段已规范（{_total} 项），无需修改", file=self.std)
                        continue
                    _clear_attrs(_rc)
                    _rc.write_text(_new, encoding='utf-8', newline='\n')
                    print(f"  - 已重写 {_rc.name} 模块加载段：按依赖序共 {_total} 项，补全缺失 {_miss} 项"
                          "（每个模块保留自己的命令形态/参数；不跨 on 段搬动；幂等）", file=self.std)
                case 'align_fstab':
                    print("【移植项】fstab 名称对齐（把底包挂载表内容写到移植源 mount_all 实际引用的文件名）...", file=self.std)
                    _rcd = portdir.joinpath('initrd')
                    _bini = basedir.joinpath('initrd')
                    if not _rcd.is_dir() or not _bini.is_dir():
                        print(tagline('warn', "  - 跳过（initrd 目录缺失）"), file=self.std)
                        continue
                    _targets = []
                    _rc_paths = []
                    _root_rc = _rcd.joinpath('init.rc')
                    if _root_rc.is_file():
                        _rc_paths.append(_root_rc)
                    _rc_paths += sorted(
                        p for p in _rcd.glob('init.mt*.rc')
                        if p.is_file() and not p.name.endswith(
                            ('.usb.rc', '.aee.rc', '.environ.rc')))
                    for _p in _rc_paths:
                        for _m in re.finditer(r'mount_all\b[^\n]*', _p.read_text(encoding='utf-8', errors='replace')):
                            for _tok in _m.group(0).split():
                                if 'fstab' in _tok and not _tok.startswith('-'):
                                    _targets.append(_tok.lstrip('/'))
                    _targets = list(dict.fromkeys(_targets))
                    if not _targets:
                        print(tagline('warn', "  - 跳过（移植源 rc 未解析到 mount_all fstab 引用）"), file=self.std)
                        continue
                    def _base_pick(_name):
                        _x = _bini.joinpath(_name)
                        if _x.is_file():
                            return _x
                        _bare = _bini.joinpath('fstab')
                        if _bare.is_file():
                            return _bare
                        _c = sorted([q for q in _bini.iterdir()
                                     if q.is_file() and ('fstab' in q.name.lower())])
                        return _c[0] if _c else None
                    _n_align = 0
                    for _name in _targets:
                        _src = _base_pick(_name)
                        if _src is None:
                            print(tagline('warn', f"  - 警告：底包 initrd 无任何 fstab 文件，{_name} 保持移植源原样"), file=self.std)
                            continue
                        _dst = _rcd.joinpath(_name)
                        _cont = _src.read_bytes()
                        if _dst.is_file() and _dst.read_bytes() == _cont:
                            continue
                        _dst.parent.mkdir(parents=True, exist_ok=True)
                        _clear_attrs(_dst)
                        _dst.write_bytes(_cont)
                        _n_align += 1
                        print(f"  - 底包 {_src.name} 内容 → 移植源 {_name}（分区描述以目标机为准）", file=self.std)
                    if _n_align == 0:
                        print("  - 已对齐，无需修改", file=self.std)
                case 'replace_init':
                    # #76：空值守卫——方案 replace 未配置 init 条目时跳过，避免静默空转（与 #55补 对齐）
                    if not self.items.get('replace', {}).get('init'):
                        print("  - 跳过（当前方案 replace 配置无 init 条目）", file=self.std)
                        continue
                    print("【移植项】替换ramdisk init配置文件...", file=self.std)
                    for i in self.items.get('replace', {}).get('init', []):
                        if basedir.joinpath(i).exists():
                            print(f"  - 替换 {i}", file=self.std)
                            __replace(basedir.joinpath(i), portdir.joinpath(i))
                        else:
                            print(tagline('warn', f"  - 跳过 {i}（底包中不存在）"), file=self.std)
                case 'selinux_permissive':
                    print("【移植项】开启SELinux宽容模式...", file=self.std)
                    if portdir.joinpath("bootinfo.txt").exists():
                        with portdir.joinpath("bootinfo.txt").open("r+", encoding="utf-8-sig", newline='\n') as f:
                            lines = [i.rstrip() for i in f.readlines()]
                            if any("androidboot.selinux=permissive" in line for line in lines):
                                print("  - 已开启SELinux宽容模式，无需重复操作", file=self.std)
                                continue
                            f.truncate(0)
                            f.seek(0, 0)
                            for line in lines:
                                if line.startswith("cmdline:"):
                                    f.write(line + " androidboot.selinux=permissive\n")
                                else:
                                    f.write(line + '\n')
                        print("  - SELinux宽容模式已开启", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到bootinfo.txt）"), file=self.std)
                case 'enable_adb':
                    print("【移植项】开启ADB调试...", file=self.std)
                    if portdir.joinpath("initrd/default.prop").exists():
                        with proputil(str(portdir.joinpath("initrd/default.prop"))) as p:
                            kv = [
                                ('ro.secure', '0'), 
                                ('ro.adb.secure', '0'), 
                                ('ro.debuggable', '1'), 
                                ('persist.sys.usb.config', 'mtp,adb')
                            ]
                            for key, value in kv:
                                p.setprop(key, value)
                                print(f"  - 设置 {key} = {value}", file=self.std)
                        print("  - ADB调试已开启", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到default.prop）"), file=self.std)
                case 'fix_storage':
                    # AMG 教程：收敛外置存储拓扑（删 /devices/ 声明 + 补标准 voldmanaged 行 + init.rc 存储修正）
                    print("【移植项】存储修复（AMG 教程）...", file=self.std)
                    fixdir = portdir.joinpath("initrd")
                    if not fixdir.is_dir():
                        print(tagline('warn', "  - 跳过（未找到 initrd 目录）"), file=self.std)
                        continue
                    # 文本读取：UTF-8/GBK 严格解码保真（不静默丢字节），只按 \n 切分并归一化 \r 行尾
                    # （避免 splitlines 按 U+000B/U+000C/U+0085/U+2028 额外断行，及 CRLF 残留破坏 fstab/init 解析）
                    def _read_lines_safe(_p):
                        try:
                            _data = _p.read_bytes()
                        except OSError as e:
                            print(tagline('error', f"  - 跳过 {_p.name}（读取失败：{e}）"), file=self.std)
                            return None
                        _text = None
                        for _enc in ("utf-8", "gbk"):
                            try:
                                _text = _data.decode(_enc)
                                break
                            except UnicodeDecodeError:
                                continue
                        if _text is None:
                            print(tagline('warn', f"  - 跳过 {_p.name}（检测到非 UTF-8/GBK 编码，保留原文件）"), file=self.std)
                            return None
                        _out = [ln.rstrip("\r") for ln in _text.split("\n")]
                        if _out and _out[-1] == "":  # 去掉文件末尾换行产生的空串，避免产物尾部多出空行
                            _out.pop()
                        return _out
                    # 旧式 sdcard symlink 判定（H1/M4 修复）：symlink <target> <linkpath> 两端都必须落在
                    # sdcard/sdcard0 命名空间才算"旧式存储链接"——精确覆盖 /sdcard→/mnt/sdcard、
                    # /sdcard→/storage/sdcard0、/storage/sdcard0→/sdcard 等 legacy 形态；
                    # 标准形 storage/sdcard 不命中；/system/etc→/etc 等无关链接、sdcard1 外置卡链接不误删
                    _LEG_NODES = {"sdcard", "sdcard0", "mnt/sdcard", "mnt/sdcard0", "storage/sdcard0"}
                    _STD_TGT = "storage/sdcard"

                    def _p(s):
                        return s.strip().strip('"').lstrip("/").rstrip("/")

                    def _symlink_args(line):
                        tok = line.strip().split()
                        if len(tok) < 3 or tok[0] != "symlink":
                            return None
                        return _p(tok[1]), _p(tok[2])

                    def _is_legacy_sdcard_symlink(line):
                        a = _symlink_args(line)
                        if not a:
                            return False
                        target, link = a
                        return target in _LEG_NODES and link in _LEG_NODES

                    def _is_std_sdcard_symlink(line):
                        a = _symlink_args(line)
                        if not a:
                            return False
                        target, link = a
                        return target == _STD_TGT and link in {"sdcard", "mnt/sdcard"}

                    # 平台主 rc 定位：芯片名大小写不敏感（fstab.MT6582 也能匹配 init.mt6582.rc/init.MT6582.rc），
                    # 排除 usb/aee/environ 等变体 rc（L5 修复）
                    def _chip_rcs(_chip):
                        _out = []
                        for _p_rc in fixdir.glob("init.*.rc"):
                            if not _p_rc.is_file():
                                continue
                            _core = _p_rc.name[len("init."):-len(".rc")]  # init.mt6582.usb.rc → mt6582.usb
                            if _core.lower() == _chip.lower():
                                _out.append(_p_rc)
                        return sorted(_out)
                    # 1) fstab：删除带 /devices/ 的存储行，补 msdc.1 + usbotg 标准行
                    #    （兼容两种命名：fstab.mtXXXX / mtXXXX.fstab，教程注明后者同样存在）
                    fstabs = sorted({fixdir.joinpath(n) for n in
                                     {p.name for p in list(fixdir.glob("fstab*")) + list(fixdir.glob("*.fstab")) if p.is_file()}})
                    if not fstabs:
                        print(tagline('warn', "  - 跳过 fstab（initrd 中未找到 fstab 文件）"), file=self.std)
                    for fstab in fstabs:
                        lines = _read_lines_safe(fstab)
                        if lines is None:
                            continue
                        # AMG 教程第 3-4 步（严格按原文）：删除**所有**携带 /devices/ 的存储声明行，
                        # 无论是否含 voldmanaged——包括损坏的 sdcard0 行：sdcard0:<数字分区号> 形式
                        # 会让老 MTK vold 解析失败，回退把所有 mmc 节点（mmcblk0/boot0/boot1）当
                        # SD 卡扫描，表现为三张 SD 卡全部"已损坏"。删完后只补 sdcard1 + usbotg
                        # 两行标准声明（内置 emulated 存储由 /data + vold 默认逻辑承载，无需
                        # sdcard0 声明；教程删完图证实：只剩 5 行 /emmc@ 主分区行）。
                        keep = [ln for ln in lines if not ln.lstrip().startswith("/devices/")]
                        add = []
                        if not any("voldmanaged=sdcard1:auto" in ln for ln in keep):
                            add.append("/devices/platform/mtk-msdc.1/mmc_host* auto auto defaults voldmanaged=sdcard1:auto,encryptable=userdata")
                        if not any("voldmanaged=usbotg:auto" in ln for ln in keep):
                            add.append("/devices/platform/mt_usb auto auto defaults voldmanaged=usbotg:auto")
                        removed = len(lines) - len(keep)
                        # 等价判定（M3 修复）：不再用"删除行集合 vs 待补行集合"比较（会漏删带空格的
                        # /devices/ 损坏行），改为整份新内容 vs 原文比较——内容等价才报"无需修改"
                        out = keep + add  # 补行紧跟末行，不加空行分隔（与正确修补产物 boot-new.img 一致）
                        new_text = "\n".join(out) + "\n"
                        orig_text = "\n".join(lines) + "\n"
                        if new_text == orig_text:
                            print(f"  - {fstab.name} 无需修改（已是标准 voldmanaged 形态）", file=self.std)
                        elif removed or add:
                            try:
                                fstab.write_text(new_text, encoding="utf-8", newline='\n')  # newline='\n' 强制 LF：CRLF 会让 fstab 解析残留 \r（三张SD卡/挂载异常）
                            except OSError as e:
                                print(tagline('error', f"  - 跳过 {fstab.name}（写入失败：{e}，保留原文件）"), file=self.std)
                                continue
                            print(f"  - 修正 {fstab.name}（删除 {removed} 行 /devices/ 存储声明，补充 {len(add)} 行标准声明）", file=self.std)
                        else:
                            print(f"  - {fstab.name} 无需修改", file=self.std)
                    # 2) init.rc：删 ro.vold.primary_physical、补 symlink、on fs 块补 protect/mount_all
                    #    （AMG 教程只改平台主 rc：init.mtXXXX.rc，芯片名取自 fstab.mtXXXX；
                    #      其余 init*.rc（usb/aee/environ 等变体）不动，避免误改）
                    rcs = []
                    if fstabs:
                        # 兼容 fstab.mtXXXX 与 mtXXXX.fstab 两种命名（教程注明变体存在）
                        chip_cands = [p.name.replace("fstab.", "").replace(".fstab", "") for p in fstabs]
                        chip_cands = [c for c in chip_cands if c.lower().startswith("mt")]  # M1：大小写不敏感
                        chip_name = chip_cands[0] if chip_cands else None
                        if chip_name:
                            rcs = _chip_rcs(chip_name)  # L5：大小写不敏感 + 排除变体 rc
                        if not rcs:
                            # 从包内其他文件名推补芯片名：init.mtXXXX.usb.rc / ueventd.mtXXXX.rc 等
                            # （正则统计限定文件名形态：init*/ueventd*/fstab*，排除第三方文件干扰——L6 修复）
                            mt_re = re.compile(r'mt\d{4}', re.I)
                            cands = {}
                            try:
                                for p in fixdir.rglob('*'):
                                    if not p.name.startswith(("init", "ueventd", "fstab")):
                                        continue
                                    m = mt_re.search(p.name)
                                    if m:
                                        c = m.group(0).lower()
                                        cands[c] = cands.get(c, 0) + 1
                            except OSError as e:
                                print(tagline('warn', f"  - 推补芯片名遍历中断（{e}），跳过"), file=self.std)
                            if cands:
                                chip_name = max(cands, key=cands.get)
                                rcs = _chip_rcs(chip_name)
                                print(f"  - 从包内文件名推补芯片名：{chip_name}", file=self.std)
                        if not rcs:
                            # 兜底：取 init.mt*.rc 第一个（排除 usb/aee/environ 等变体——L5 修复；
                            # 裸 fstab 设备通常仅一个平台主 rc）
                            _variant_suffixes = (".usb.rc", ".aee.rc", ".environ.rc")
                            mt_rcs = sorted(p for p in fixdir.glob("init.mt*.rc") if p.is_file()
                                            and not any(p.name.endswith(v) for v in _variant_suffixes))
                            if mt_rcs:
                                rcs = [mt_rcs[0]]
                                print(f"  - 未推出芯片名，回退定位平台主 rc：{mt_rcs[0].name}", file=self.std)
                    if not rcs:
                        print(tagline('warn', "  - 跳过 init.rc（未定位到平台主文件 init.<chip>.rc）"), file=self.std)
                    fstab_name = None
                    if fstabs:
                        # mount_all 必须引用真实文件名，优先级：
                        # 1) 芯片名形式 fstab.mtXXXX / mtXXXX.fstab（最标准，教程形态）
                        # 2) 裸 fstab（无芯片名设备的唯一主挂载表）
                        # 3) 其他辅助文件（fstab.nand / fstab.fat 等子表）不适用作 mount_all 目标，
                        #    跳过补丁并提示，避免 sorted 误取 fstab.fat 等导致挂载错误
                        chip_cands = [p.name for p in fstabs
                                      if p.name.replace("fstab.", "").replace(".fstab", "").lower().startswith("mt")]  # M1：大小写不敏感
                        if chip_cands:
                            fstab_name = chip_cands[0]  # 保留真实文件名（大小写），mount_all 引用它
                        else:
                            bare = [p.name for p in fstabs if p.name == "fstab"]
                            if bare:
                                fstab_name = "fstab"
                            else:
                                print(tagline('warn', f"  - 跳过 mount_all 补丁（fstab 均无芯片名且非裸 fstab："
                                      f"{sorted(p.name for p in fstabs)}）"), file=self.std)
                    for rc in rcs:
                        lines = _read_lines_safe(rc)
                        if lines is None:
                            continue
                        orig_len = len(lines)
                        _setprop_primary = "setprop ro.vold.primary_physical 1"
                        had_primary = any(ln.strip() == _setprop_primary for ln in lines)
                        # 2.1) 删除 setprop ro.vold.primary_physical 1（AMG 教程第 6 步：
                        #      教程"删之前/删之后"对比图实证：仅删除 setprop 行，
                        #      上一行注释 "# By default, primary storage is physical" 保留；
                        #      精确匹配行首指令，注释行不被误删——L3 修复）
                        lines = [ln for ln in lines if ln.strip() != _setprop_primary]
                        # 2.2) on init 块：将旧式 sdcard symlink 原位替换为标准形式
                        #      （symlink storage/sdcard /sdcard + /mnt/sdcard；已是标准形式则不补行，
                        #       但旧式行仍须删除——残留 sdcard0 链接会导致设置→存储打不开）
                        #      AMG 教程第 7 步：替换发生在原 symlink 位置（# Support legacy paths 下），
                        #      且必须与上行对齐（错误演示图：symlink 前多出缩进 → 替换失效）
                        #      H1/M4 修复：判定按 sdcard/sdcard0 命名空间精确匹配，不误删无关 symlink、
                        #      不漏删 /storage/sdcard0 旧式行；L4 修复：遍历所有 on init 块逐块处理
                        symlink_fixed = False
                        while True:
                            _tgt_block = None
                            for i, ln in enumerate(lines):
                                if ln.strip() != "on init":
                                    continue
                                end = len(lines)
                                for j in range(i + 1, len(lines)):
                                    if lines[j].strip().startswith("on "):  # 下一个 on 行即块边界（含 on init）
                                        end = j
                                        break
                                legacy_idxs = [k for k in range(i + 1, end)
                                               if _is_legacy_sdcard_symlink(lines[k])]
                                if legacy_idxs:
                                    _tgt_block = (i, end, legacy_idxs)
                                    break
                            if not _tgt_block:
                                break
                            _init_i, _end_i, legacy_idxs = _tgt_block
                            has_std = any(_is_std_sdcard_symlink(lines[k]) for k in range(_init_i + 1, _end_i))
                            replace_pos = legacy_idxs[0]
                            old_set = set(legacy_idxs)
                            new_lines = []
                            # 继承原 symlink 行的行首缩进，保证替换行与上行逐列对齐
                            #（AMG 教程："注意与上行对齐，否则替换失效"，错误演示图即第二行多出缩进）
                            prefix = lines[replace_pos][:len(lines[replace_pos]) - len(lines[replace_pos].lstrip())]
                            for i in range(len(lines)):
                                if i == replace_pos and not has_std:
                                    new_lines.append(prefix + "symlink storage/sdcard /sdcard")
                                    new_lines.append(prefix + "symlink storage/sdcard /mnt/sdcard")
                                elif i in old_set:
                                    continue
                                else:
                                    new_lines.append(lines[i])
                            lines = new_lines
                            symlink_fixed = True
                        # 2.3) on fs 块补 mkdir protect_f/protect_s、mount_all、Mount_END
                        #      AMG 教程第 8 步：插在挂载块结束处——即 eMMC 挂载 4 行
                        #      （Mount_All_START→mount_all→Mount_All_END→Mount_START）之后、
                        #      第一个 service 之前（"在该块的第一小块下添加"，添加后图实证
                        #      Mount_START 之后紧跟 mkdir protect_f）
                        fs_idxs = [i for i, ln in enumerate(lines) if ln.strip() == "on fs"]
                        fs_idx = fs_idxs[0] if fs_idxs else None
                        if len(fs_idxs) > 1:
                            # L4：多 on fs 块只注入第一个（避免重复 mount_all），打印告警
                            print(f"  - 检测到 {len(fs_idxs)} 个 on fs 块，仅处理第一个（其余块内旧式配置未动）", file=self.std)
                        add_fs = []
                        # AMG 教程第 8 步：on fs 块"第一小块下"固定添加这 4 行（原文"添加如下代码"，
                        # 无条件添加、不查重）——正确修补产物实证（群友手工 boot-new.img）：即使块内
                        # 已有 mount_all / Mount_All_END，仍按教程原文重复添加 mount_all 与
                        # "INIT:NAND:Mount_END"（bootprof 为日志标记，重复/风格混用不影响挂载；
                        # 与正确修补产物逐行一致为准）
                        # L2：无可挂载主 fstab 时整体不注入（mkdir/Mount_END 无挂载动作且标记会误导排查，
                        # 上方 fstab 段已打印"跳过 mount_all 补丁"提示）
                        if fstab_name:
                            add_fs.append("    mkdir /protect_f 0771 system system")
                            add_fs.append("    mkdir /protect_s 0771 system system")
                            add_fs.append(f"    mount_all /{fstab_name}")
                            add_fs.append('    write /proc/bootprof "INIT:NAND:Mount_END"')
                        if add_fs:
                            if fs_idx is not None:
                                # 定位插入点：挂载块最后一个 bootprof 标记（Mount_START/Mount_All_END）之后，
                                # 若块内只有 service（无挂载标记），则插在第一个 service 之前
                                fs_end = len(lines)
                                for j in range(fs_idx + 1, len(lines)):
                                    if lines[j].strip().startswith("on ") and lines[j].strip() != "on fs":
                                        fs_end = j
                                        break
                                insert_at = fs_idx + 1
                                last_mount_prof = None
                                for j in range(fs_idx + 1, fs_end):
                                    if "bootprof" in lines[j] and ("Mount_START" in lines[j]
                                                                   or "Mount_END" in lines[j]
                                                                   or "Mount_All" in lines[j]):
                                        last_mount_prof = j
                                    if lines[j].strip().startswith("service "):
                                        break
                                if last_mount_prof is not None:
                                    insert_at = last_mount_prof + 1
                                lines[insert_at:insert_at] = add_fs
                            else:
                                # AMG 教程第 8 步要求在 on fs 块补挂载逻辑；平台主 rc 缺失 on fs 块时，
                                # 优先把 4 行插到含 mount_all 的挂载动作之后（M2：避免落在 service 段后），
                                # 仍无则文件尾新建并明确日志
                                host_at = None
                                for i, ln in enumerate(lines):
                                    if ln.strip().startswith("mount_all"):
                                        host_at = i
                                        break
                                if host_at is not None:
                                    lines[host_at + 1:host_at + 1] = add_fs
                                else:
                                    lines += ["", "on fs"] + add_fs
                                    print(tagline('warn', "  - 未找到 on fs/含 mount_all 的块，已在文件尾新建 on fs 块"), file=self.std)
                        changed = len(lines) != orig_len
                        if changed:
                            try:
                                rc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline='\n')  # newline='\n' 强制 LF：CRLF 会破坏 init 按 \n 切行（service 注册残留 \r，WiFi 不可用根因）
                            except OSError as e:
                                # M5：写入失败不中断整次移植，跳过该 rc 并明确提示
                                print(tagline('error', f"  - 跳过 {rc.name}（写入失败：{e}，保留原文件）"), file=self.std)
                                continue
                            # 按实际改动项打印明细，避免笼统文案与实际不符（如只删了 primary_physical
                            # 却打印"补充 symlink/protect/mount_all"，误导排查）
                            changes = []
                            if had_primary and not any(ln.strip() == _setprop_primary for ln in lines):
                                changes.append("删除 primary_physical")
                            if symlink_fixed:
                                changes.append("补充 sdcard symlink 标准形")
                            if any(x.strip().startswith("mkdir /protect_f") for x in add_fs):
                                changes.append("补充 mkdir /protect_f")
                            if any(x.strip().startswith("mkdir /protect_s") for x in add_fs):
                                changes.append("补充 mkdir /protect_s")
                            if any(x.strip().startswith("mount_all") for x in add_fs):
                                changes.append("补充 mount_all 挂载行")
                            if any("Mount_END" in x or "Mount_All_END" in x for x in add_fs):
                                changes.append("补充 Mount_END 标记")
                            if fs_idx is None and add_fs:
                                changes.append("新建 on fs 块")
                            if not changes:
                                changes.append("有改动")
                            print(f"  - 修正 {rc.name}（{', '.join(changes)}）", file=self.std)
                        else:
                            # 打印核对依据，避免"无需修改"误导
                            #（此前 on fs 块缺失被整段跳过时同样误报无需修改，实际 init 侧未修）
                            checks = []
                            if not any(ln.strip() == _setprop_primary for ln in lines):
                                checks.append("primary_physical 已清理")
                            if any("symlink storage/sdcard /sdcard" in ln for ln in lines) and \
                               any("symlink storage/sdcard /mnt/sdcard" in ln for ln in lines):
                                checks.append("sdcard symlink 标准形")
                            if any(ln.strip().startswith("mkdir /protect_f") for ln in lines) and \
                               any(ln.strip().startswith("mkdir /protect_s") for ln in lines):
                                checks.append("protect 分区 mkdir 已含")
                            if any(ln.strip().startswith("mount_all /") for ln in lines):
                                checks.append("mount_all 已含")
                            if any("INIT:NAND:Mount_END" in ln or "Mount_All_END" in ln for ln in lines):
                                checks.append("Mount_END 已含")
                            print(f"  - {rc.name} 无需修改（核对通过：{', '.join(checks) if checks else '未检测到需改动项'}）", file=self.std)
                    print("  - 存储修复完成", file=self.std)

        # 7.1+ 移植适配：p2p_supplicant 服务标志与底包对齐（只补齐，绝不删除）
        # wpa_supplicant / p2p_supplicant 在 AOSP 中本就是 disabled + oneshot：
        #   disabled —— 开机不由 init 自动拉起，由 framework 通过 ctl.start 管理生命周期；
        #   oneshot  —— 退出后 init 不自动重启，崩溃后等 framework 干净地重新 ctl.start。
        # 若移植源（通常是更低安卓版本）缺少这两个标志，按底包补齐；移植源已具备时保持原样（空操作）。
        # 严禁删除 oneshot：否则 init 会在 supplicant 每次退出后无限自动重启，这些实例 framework
        # 无法接管，表现为每约 5 秒 "Successfully initialized wpa_supplicant" 后静默死亡、
        # framework 永久 "Supplicant not running, cannot connect"（实测 MTK combo 机型必现）。
        try:
            bdir = basedir.joinpath("initrd")
            pdir = portdir.joinpath("initrd")

            def parse_services(text):
                lines = text.splitlines()
                blocks = {}
                i = 0
                while i < len(lines):
                    s = lines[i].strip()
                    if s.startswith("service "):
                        parts = s.split()
                        svc = parts[1] if len(parts) > 1 else ""
                        j = i + 1
                        while j < len(lines):
                            l2 = lines[j]
                            if l2.strip() == "" or l2[:1] in (" ", "\t"):
                                j += 1
                                continue
                            break
                        blocks[svc] = (i, j, lines[i:j])
                        i = j
                    else:
                        i += 1
                return lines, blocks

            if bdir.is_dir() and pdir.is_dir():
                for brc in sorted(bdir.glob("init.mt*.rc")):
                    prc = pdir.joinpath(brc.name)
                    if not prc.is_file():
                        continue
                    btext = brc.read_text(encoding="utf-8", errors="ignore")
                    ptext = prc.read_text(encoding="utf-8", errors="ignore")
                    if not ('service p2p_supplicant' in btext and 'socket wpa_wlan0' in btext
                            and 'service p2p_supplicant' in ptext):
                        continue
                    _, bblocks = parse_services(btext)
                    plines, pblocks = parse_services(ptext)
                    if 'p2p_supplicant' not in bblocks or 'p2p_supplicant' not in pblocks:
                        continue
                    bblk = bblocks['p2p_supplicant'][2]
                    pbi, pbj, pblk = pblocks['p2p_supplicant']

                    def opt_present(blk, opt):
                        return any(l.strip() == opt for l in blk)

                    need = [o for o in ('disabled', 'oneshot')
                            if opt_present(bblk, o) and not opt_present(pblk, o)]
                    if not need:
                        print(f"  - {brc.name} p2p_supplicant 服务标志（disabled/oneshot）已与底包一致，无需修改", file=self.std)
                        continue
                    indent = "\t"
                    for l in pblk:
                        st = l.strip()
                        if st in ('class main', 'disabled', 'oneshot') or st.startswith(('socket ', 'class ', 'group ', 'user ')):
                            indent = l[:len(l) - len(l.lstrip())] or "\t"
                            break
                    newblk = list(pblk)
                    while newblk and newblk[-1].strip() == "":
                        newblk.pop()
                    newblk.extend(f"{indent}{o}" for o in need)
                    prc.write_text("\n".join(plines[:pbi] + newblk + plines[pbj:]) + "\n", encoding="utf-8", newline='\n')  # newline='\n' 强制 LF，与 init.rc 同防 CRLF 破坏
                    print(f"  - 适配 {brc.name}：p2p_supplicant 对齐底包补齐 {'/'.join(need)}（disabled+oneshot，由 framework 管理 supplicant 生命周期）", file=self.std)
        except Exception as e:
            print(tagline('warn', f"  - 跳过 p2p_supplicant 服务对齐（{e}）"), file=self.std)

        # 网络修复（set_cn_servers）：改为 init.rc 原生 service 直接执行 /system/bin/cnfix.sh，
        # 不再依赖 CM 系 init.d 机制（/system/bin/sysinit 遍历执行 /system/etc/init.d/*）。
        # 词典笔等精简 ROM 通常没有 sysinit 执行器，init.d 脚本开机不会执行、网络修复失效（实测 ntp_server 为空）。
        # 此处在 repack 前向根 init.rc 补齐 cnfix 服务（仅在勾选网络修复时，无副作用最小改动）。
        # 语法用 service + oneshot + disabled + on property:sys.boot_completed=1：该组合自 Android 4.x 起通用，
        # 规避 7.1 专属 init 项在 6.0 及以下不生效的坑；显式触发确保 settings 服务就绪后再写表。
        if self._flag('set_cn_servers'):
            try:
                initrc_path = portdir.joinpath("initrd/init.rc")
                if initrc_path.is_file():
                    rc_text = initrc_path.read_text(encoding="utf-8", errors="ignore")
                    if "service cnfix" not in rc_text:
                        with initrc_path.open('a', encoding='utf-8', newline='\n') as f:  # newline='\n' 强制 LF：CRLF 会破坏 init 按 \n 切行
                            f.write(
                                "\n# MTK 移植工具注入：国内网络/时间服务器（开机自动执行 /system/bin/cnfix.sh，幂等保留）\n"
                                "service cnfix /system/bin/cnfix.sh\n"
                                "    class late_start\n"
                                "    user root\n"
                                "    group root\n"
                                "    oneshot\n"
                                "    disabled\n"
                                "\n"
                                "# 显式触发器：sys.boot_completed=1 由框架必经设置，确保 settings 服务就绪后执行。\n"
                                "# 仅靠 class 拉起在部分 MTK 底包 init 上时机不可靠（class_start 挂载时机差异），故显式触发。\n"
                                "on property:sys.boot_completed=1\n"
                                "    start cnfix\n"
                            )
                        print("  - 已向 init.rc 注入 cnfix 服务（开机自动执行 /system/bin/cnfix.sh，不依赖 init.d/sysinit）", file=self.std)
                    else:
                        print("  - init.rc 已含 cnfix 服务，无需注入", file=self.std)
                else:
                    print(tagline('warn', "  - 跳过 cnfix 服务注入（boot ramdisk 未找到 init.rc）"), file=self.std)
            except OSError as e:
                print(tagline('error', f"  - 注入 cnfix 服务失败（{e}）"), file=self.std)

        # 连接架构适配：外置 combo（如 MT6630）需 wmt_launcher 经 /dev/stpwmt 建立 SDIO STP 通道、
        # 从 /vendor/firmware 加载固件 patch 才能上电；SoC 内置 CONSYS 仅需 wmt_loader。
        # 当底包=外置（ramdisk 含 wmt_launcher service）、移植源=内置（无该 service），且默认 replace_init=false
        # 不移植连接性启动脚本时，wmt_launcher 二进制虽被 vendor/bin/wmt* 通配复制进 vendor/bin，却无 service 拉起，
        # 外置芯片无法上电 → WiFi/BT/GPS/FM 全挂（实测 TCL T700X MT6750+MT6630 ← Sony XA tuba MT6755 CONSYS）。
        # 此处补注 service：仅在底包有、移植源无时注入，内置↔内置 / 外置↔外置等正常移植无副作用。
        if self._flag('replace_wifi') or self._flag('replace_bluetooth') or self._flag('replace_firmware'):
            try:
                b_initrd = basedir.joinpath("initrd")
                p_initrd = portdir.joinpath("initrd")

                # 正常开机加载的 .rc（排除 factory/meta 模式文件，其 launcher 块缺 class 且非开机路径）
                def _rc_files(root):
                    return [p for p in root.rglob("*.rc")
                            if not op.basename(p).startswith(("factory_init", "meta_init"))]

                # 定位指定 service 块，返回 (结束行索引, 块文本行)；未找到返回 None
                def _find_service(text, svcname):
                    lines = text.splitlines()
                    i = 0
                    while i < len(lines):
                        if lines[i].strip().startswith("service "):
                            parts = lines[i].split()
                            name = parts[1] if len(parts) > 1 else ""
                            j = i + 1
                            while j < len(lines) and (lines[j][:1] in (" ", "\t") or lines[j].strip() == ""):
                                j += 1
                            if name == svcname:
                                return j, lines[i:j]
                            i = j
                        else:
                            i += 1
                    return None

                # 1) 从底包提取 wmt_launcher service 块（命令行/参数原样对齐底包）
                launcher_blk = None
                for brc in _rc_files(b_initrd):
                    hit = _find_service(brc.read_text(encoding="utf-8", errors="ignore"), "wmt_launcher")
                    if hit:
                        launcher_blk = list(hit[1])
                        break
                if launcher_blk:
                    # 2) 移植源已存在 wmt_launcher service 则不注入
                    already = False
                    for prc in _rc_files(p_initrd):
                        if _find_service(prc.read_text(encoding="utf-8", errors="ignore"), "wmt_launcher"):
                            already = True
                            break
                    if already:
                        print("  - 移植源 ramdisk 已含 wmt_launcher 服务，无需注入", file=self.std)
                    else:
                        while launcher_blk and launcher_blk[-1].strip() == "":
                            launcher_blk.pop()
                        # 3) 定位移植源 wmt_loader service（命名可能为 wmt_loader/wmtLoader），在其后注入保证 loader 先、launcher 后
                        target_rc = None
                        insert_at = None
                        p_lines = None
                        for prc in _rc_files(p_initrd):
                            text = prc.read_text(encoding="utf-8", errors="ignore")
                            hit = None
                            for cand in ("wmt_loader", "wmtLoader"):
                                hit = _find_service(text, cand)
                                if hit:
                                    break
                            if hit:
                                target_rc, insert_at, p_lines = prc, hit[0], text.splitlines()
                                break
                        if target_rc is not None:
                            new_lines = p_lines[:insert_at] + [""] + launcher_blk + [""] + p_lines[insert_at:]
                            target_rc.write_text("\n".join(new_lines) + "\n", encoding="utf-8", newline='\n')
                            print(f"  - 已向 {op.basename(target_rc)} 注入 wmt_launcher 服务（外置 combo 建 SDIO STP 通道/加载固件，对齐底包启动流程）", file=self.std)
                        else:
                            # 兜底：未找到 wmt_loader 则追加到根 init.rc（launcher 自带 power-on 重试，可等待驱动就绪）
                            root_rc = p_initrd.joinpath("init.rc")
                            if root_rc.is_file():
                                with root_rc.open('a', encoding='utf-8', newline='\n') as f:
                                    f.write("\n# MTK 移植工具注入：外置 combo wmt_launcher（未定位到 wmt_loader，兜底追加到根 init.rc）\n")
                                    f.write("\n".join(launcher_blk) + "\n")
                                print("  - 已向 init.rc 兜底追加 wmt_launcher 服务（未定位到 wmt_loader）", file=self.std)
                            else:
                                print(tagline('warn', "  - 跳过 wmt_launcher 注入（移植源 ramdisk 无 init.rc 兜底）"), file=self.std)
            except Exception as e:
                print(tagline('error', f"  - 注入 wmt_launcher 服务失败（{e}），不阻断打包"), file=self.std)

        # 重新打包镜像
        print(f"【打包{imgname}】正在重新打包移植后的{imgname}...", file=self.std)
        bootutil(str(port)).repack()
        outboot = Path(portdir.joinpath("boot-new.img"))
        to = Path("tmp/rom").joinpath(imgname)
        __replace(outboot, to)
        
        # Magisk修补
        if self.items.get("patch_magisk") and op.isfile(self.items.get("magisk_apk")):
            print("【Magisk修补】开始修补boot.img...", file=self.std)
            parseMagiskApk(self.items['magisk_apk'], self.items['target_arch'], self.std)
            bp = BootPatcher(magiskboot_bin, legacysar=True, log=self.std)
            if bp.patch(str(to)):
                __replace(Path("new-boot.img"), to)
                unlink("new-boot.img")
                print("【Magisk修补】boot.img修补完成", file=self.std)
            else:
                print(tagline('error', "【Magisk修补】boot.img修补失败"), file=self.std)
            bp.cleanup()
        else:
            if self.items.get("patch_magisk"):
                print(tagline('warn', "【Magisk修补】跳过（未找到magisk.apk）"), file=self.std)
        
        if self._flag('recovery_only_mode'):
            print(f"【recovery移植完成】{imgname}处理完毕", file=self.std)
        else:
            print(f"【boot移植完成】{imgname}处理完毕", file=self.std)
        return True

    def __port_system(self):
        def __replace(val: str):
            print(f"【文件替换】底包/{val} -> 移植源/{val}...", file=self.std)
            src = base_prefix.joinpath(val)
            dst = port_prefix.joinpath(val)

            def _merge_copy(s, d):
                # 合并复制：覆盖前清掉目标只读位（Windows 只读文件无法直接截断写入）
                if op.lexists(d):
                    _clear_attrs(Path(d))
                copy2(s, d)

            # firmware 目录按硬件/芯片名单个加载，多文件共存无害，采用合并覆盖：
            # 底包固件覆盖同名项，同时保留移植源独有、底包没有的固件（如传感器固件）。
            # mddb / GPU egl / 音频参数 / 热配置等必须与底包对应 HAL/modem 严格配套，仍整套替换。
            merge_dir = 'firmware' in val.replace('\\', '/').lower()
            if "*" in val:
                matched = 0
                for file in glob.glob(op.join(str(base_prefix), val)):
                    matched += 1
                    relfile = op.relpath(file, str(base_prefix))
                    dst2 = port_prefix.joinpath(relfile)
                    src_file = base_prefix.joinpath(relfile)
                    if op.isdir(src_file):
                        # 通配命中目录：firmware 合并，其余整体目录替换
                        if merge_dir:
                            if dst2.exists() and not dst2.is_dir():
                                _clear_attrs(dst2)
                                dst2.unlink()
                            copytree(src_file, dst2, dirs_exist_ok=True, copy_function=_merge_copy)
                            print(f"  - 合并通配目录（保留移植源独有文件）{file}", file=self.std)
                        else:
                            if dst2.exists():
                                if dst2.is_dir():
                                    _rmtree(dst2)
                                else:
                                    _clear_attrs(dst2)
                                    dst2.unlink()
                            copytree(src_file, dst2)
                            print(f"  - 替换通配目录 {file}", file=self.std)
                    else:
                        dst2.parent.mkdir(parents=True, exist_ok=True)
                        # 类型对冲（同文件分支）：通配命中文件但 dst2 已存在为目录时，
                        # 先移除目录再写文件，避免 Windows wb 打开目录 PermissionError
                        if dst2.is_dir():
                            _rmtree(dst2)
                        _clear_attrs(dst2)
                        _copy_file(src_file, dst2)
                        print(f"  - 替换通配文件 {file}", file=self.std)
                if matched == 0:
                    print(f"  - 未匹配任何文件（底包中无 {val}）", file=self.std)
            elif src.is_dir():
                if merge_dir:
                    if dst.exists() and not dst.is_dir():
                        _clear_attrs(dst)
                        dst.unlink()
                    copytree(src, dst, dirs_exist_ok=True, copy_function=_merge_copy)
                    print(f"  - 合并替换目录 {val}（底包覆盖同名，保留移植源独有固件）", file=self.std)
                else:
                    if dst.exists():
                        if dst.is_dir():
                            _rmtree(dst)
                        else:
                            _clear_attrs(dst)
                            dst.unlink()
                    copytree(src, dst)
                    print(f"  - 替换目录 {val}", file=self.std)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                # 类型对冲：src 为文件而 dst 已存在且为目录（如底包 mddb 为文件、移植源 mddb 为目录）
                # 时，Windows 上以 wb 打开目录直接 PermissionError（1.3.6.007 实测崩溃）；
                # 先移除目录再落文件，保证替换结果形态与 src 一致。
                if dst.is_dir():
                    _rmtree(dst)
                _clear_attrs(dst)
                _copy_file(src, dst)
                print(f"  - 替换文件 {val}", file=self.std)
            else:
                print(tagline('warn', f"  - 跳过（底包中不存在 {val}）"), file=self.std)

        def __replace_audiohal(patterns):
            """音频 primary HAL 替换（含跨芯片改名映射）。

            底包 audio.primary.<底包平台>.so 复制为 audio.primary.<移植源平台>.so：
            AudioFlinger 按 ro.board.platform 加载 HAL 文件名，跨芯片不改名则底包 HAL
            不会被加载（PA03 外放无声实证：底包 6.0 HAL 改名 mt6735m→mt6737m 后正常出声）。
            同名（文件名平台 == 移植源平台）或读不到平台属性时，原文件名替换。
            """
            port_prop = port_prefix.joinpath("build.prop")
            target_platform = None
            if port_prop.exists():
                try:
                    with proputil(str(port_prop)) as pp:
                        target_platform = pp.getprop('ro.board.platform')
                except Exception:
                    target_platform = None
            if target_platform:
                print(f"  - 音频HAL改名目标平台：ro.board.platform = {target_platform}（移植源）", file=self.std)
            for val in patterns:
                if "*" not in val:
                    __replace(val)
                    continue
                matched = 0
                for file in glob.glob(op.join(str(base_prefix), val)):
                    matched += 1
                    rel = op.relpath(file, str(base_prefix))
                    name = op.basename(rel)
                    src_file = base_prefix.joinpath(rel)
                    if name.startswith('audio.primary.') and name.endswith('.so') and target_platform:
                        src_platform = name[len('audio.primary.'):-3]
                        if src_platform and src_platform != target_platform:
                            new_name = 'audio.primary.%s.so' % target_platform
                            new_rel = op.join(op.dirname(rel), new_name)
                            dst = port_prefix.joinpath(new_rel)
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            _clear_attrs(dst)
                            _copy_file(src_file, dst)
                            print(f"  - 改名替换 {rel} -> {new_rel}（{src_platform} → {target_platform}）", file=self.std)
                            continue
                    dst = port_prefix.joinpath(rel)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    _clear_attrs(dst)
                    _copy_file(src_file, dst)
                    print(f"  - 替换通配文件 {file}", file=self.std)
                if matched == 0:
                    print(f"  - 未匹配任何文件（底包中无 {val}）", file=self.std)
        
        # 检查并解包底包system.img（分块计算MD5，避免大文件全读入内存）
        unpack_flag = False
        sysmd5 = md5()
        with open(self.sysimg, 'rb') as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                sysmd5.update(chunk)
        sysmd5 = sysmd5.hexdigest()
        md5path = Path("base/system.md5")
        
        # MD5不一致、或MD5一致但目录不存在（上次解包中途失败/手动删了目录），都需要解包
        need_unpack = not md5path.exists() or md5path.read_text().strip() != sysmd5 or not Path("base/system").exists()
        if need_unpack:
            unpack_flag = True
            if Path("base/system").exists():
                print("【清理缓存】删除旧的base/system目录", file=self.std)
                _rmtree("base/system")

        # 解包进度：小文件只做聚合统计，大文件按 1 秒 / 8 MB 回报。
        # 底包有近 2000 个小文件，逐文件打印会制造 2000+ 行日志，
        # 在 MIO 的富文本日志框里反而拖慢移植。
        _progress_state = {"current": None, "files": 0, "last_emit": 0.0}

        def _unpack_progress(path, done, total):
            now = time.monotonic()
            total = int(total or 0)
            done = int(done or 0)
            big = total >= 8 * 1024 * 1024

            if done <= 0:
                if _progress_state["current"] != path:
                    _progress_state["current"] = path
                    _progress_state["files"] += 1
                    if big:
                        print(f"  - 解包 {path}  0.0/{total / 1048576:.1f} MB",
                              file=self.std)
                        _progress_state["last_emit"] = now
                return

            if big:
                if done >= total or now - _progress_state["last_emit"] >= 1.0:
                    print(f"  - 解包 {path}  {done / 1048576:.1f}/{total / 1048576:.1f} MB",
                          file=self.std)
                    _progress_state["last_emit"] = now
                return

            # 小文件：每 200 个或每 5 秒汇总一次，保留“仍在推进”的可见性。
            if _progress_state["files"] % 200 == 0 or now - _progress_state["last_emit"] >= 5.0:
                print(f"  - 已解包 {_progress_state['files']} 个文件（当前 {path}）",
                      file=self.std)
                _progress_state["last_emit"] = now

        if unpack_flag:
            print("【解包system.img】正在解包底包system.img到 base/system...", file=self.std)
            _extractor = Extractor(progress_cb=_unpack_progress)
            _extractor.main(self.sysimg, "base/system")
            for _w in _extractor.warnings:
                print(f"  - {_w}", file=self.std)
            # MD5 必须等解包【成功之后】再写入。
            # 若在解包前写入，一旦解包中途失败，下次运行会因 MD5 一致而跳过解包，
            # 静默使用不完整的 base/system（会导致底包文件被误判为"不存在"而跳过替换）。
            md5path.parent.mkdir(parents=True, exist_ok=True)
            md5path.write_text(sysmd5)
            print("【解包完成】底包system.img解包完毕", file=self.std)
        else:
            print("【使用缓存】base/system目录已存在且MD5一致，跳过解包", file=self.std)
        
        # 解包移植源system.img
        if Path("tmp/rom/system.new.dat").exists():
            print("【格式转换】检测到system.new.dat，转换为img格式...", file=self.std)
            self.sdat = True
            try:
                with open("tmp/rom/system.transfer.list", encoding='utf-8-sig') as t:
                    _first = t.readline().rstrip()
                try:
                    self.sdat_ver = int(_first)
                except ValueError:
                    raise Sdat2imgError('transfer list 首行不是版本号：%r' % _first)
                # 传日志对象：转换进度与失败原因都进界面/日志（旧实现既不传 log 也不捕获，
                # 失败原因只进 stderr，GUI 线程里 SystemExit 还会被 except Exception 漏掉）
                sdat2img("tmp/rom/system.transfer.list", "tmp/rom/system.new.dat",
                         "tmp/rom/system.img", log=self.std)
            except Sdat2imgError as e:
                print(tagline('error', f"【移植异常】system.new.dat 转换失败：{e}"), file=self.std)
                print(tagline('error', "  请检查移植源 system.transfer.list 是否完整"
                                      "（常见原因：清单被截断、含非法命令、版本行损坏、清单为空）"), file=self.std)
                raise
            print("【转换完成】system.new.dat已转为system.img", file=self.std)
        
        if Path("tmp/rom/system.img").exists():
            print("【解包system.img】正在解包移植源system.img到 tmp/rom/system...", file=self.std)
            Extractor(progress_cb=_unpack_progress).main("tmp/rom/system.img", "tmp/rom/system", "tmp/rom")
            print("【解包完成】移植源system.img解包完毕", file=self.std)

        # 自动读取并打印底包/移植源 system 信息
        self.__print_system_info("底包", "base/system/build.prop", "base/system")
        self.__print_system_info("移植源", "tmp/rom/system/build.prop", "tmp/rom/system")

        # ABI 架构一致性检查（32/64 位不匹配 → 卡一，§160）
        self.__check_abi_warning("system")

        # === API 版本检测与跨大版本警告 ===
        _API_VER = {19: "4.4", 20: "4.4W", 21: "5.0", 22: "5.1", 23: "6.0",
                    24: "7.0", 25: "7.1", 26: "8.0", 27: "8.1", 28: "9",
                    29: "10", 30: "11", 31: "12", 32: "12L", 33: "13", 34: "14", 35: "15"}
        def _read_sdk(prop_path):
            p = Path(prop_path)
            if not p.exists():
                return None
            try:
                with proputil(str(p)) as pp:
                    s = pp.getprop('ro.build.version.sdk')
                return int(s) if s else None
            except Exception:
                return None

        base_sdk = _read_sdk("base/system/build.prop")
        port_sdk = _read_sdk("tmp/rom/system/build.prop")
        if base_sdk is not None:
            ver = _API_VER.get(base_sdk, f"API {base_sdk}")
            print(tagline('prop', f"【版本检测】底包 Android {ver}（API {base_sdk}）"), file=self.std)
        if port_sdk is not None:
            ver = _API_VER.get(port_sdk, f"API {port_sdk}")
            print(tagline('prop', f"【版本检测】移植源 Android {ver}（API {port_sdk}）"), file=self.std)
        if base_sdk is None or port_sdk is None:
            print(tagline('warn', "【提示】未能完整读取底包/移植源的 Android 版本（build.prop 缺失或无 ro.build.version.sdk）"), file=self.std)
            print(tagline('warn', "  音频驱动替换将按勾选执行，无法进行跨版本自动保护；"), file=self.std)
            print(tagline('warn', "  若开机卡第二屏且 logcat 出现 audioserver/audioflinger 崩溃，请手动取消音频相关勾选后重试。"), file=self.std)

        # 高版本警告：Android 8.0+ 可能引入 Treble/VNDK，文件替换移植不一定适用
        for label, sdk in (("底包", base_sdk), ("移植源", port_sdk)):
            if sdk is not None and sdk > 25:
                ver = _API_VER.get(sdk, f"API {sdk}")
                print(tagline('warn', f"【警告】{label} 为 Android {ver}（API {sdk}），可能已启用 Treble/VNDK"), file=self.std)
                print(tagline('warn', "  本工具面向无 VNDK 的老设备（Android 7.1.2 及以下）"), file=self.std)
                print(tagline('warn', "  有 VNDK 的设备建议直接刷 GSI，文件替换移植可能导致硬件不工作"), file=self.std)

        # 跨大版本警告：底包与移植源 API 差异 >=3 视为跨大版本
        if base_sdk is not None and port_sdk is not None and abs(base_sdk - port_sdk) >= 3:
            bv = _API_VER.get(base_sdk, f"API {base_sdk}")
            pv = _API_VER.get(port_sdk, f"API {port_sdk}")
            print(tagline('warn', f"【警告】跨大版本移植：底包 Android {bv} → 移植源 Android {pv}"), file=self.std)
            print(tagline('warn', "  跨大版本 HAL 接口可能不兼容，建议同平台同 Android 大版本移植"), file=self.std)

        # === 跨 Android 大版本硬件替换策略判定 ===
        # 独立服务型 HAL 的 ABI 随 Android 主版本变化（7.0 起 audioserver/mediacodec 独立，
        # 相机/RIL/WiFi/蓝牙接口随版本演进）。同一主版本内（7.0↔7.1、5.0↔5.1）基本兼容可正常
        # 替换；主版本不同时把底包旧 HAL 盖进移植源，会让对应独立进程崩溃（音频即表现为卡第二屏、
        # ADB 可连）。按主版本号判断，比上面的“API 差≥3”更敏感（6.0 API23 → 7.1 API25 差仅 2 也能抓到）。
        if cross_major_version(base_sdk, port_sdk):
            self._cross_major = True
            bv = _API_VER.get(base_sdk, f"API {base_sdk}")
            pv = _API_VER.get(port_sdk, f"API {port_sdk}")
            print(tagline('warn', f"【严重警告】检测到跨 Android 大版本移植：底包 Android {bv} → 移植源 Android {pv}"), file=self.std)
            print(tagline('warn', "  下列【独立服务型】HAL/库（音频/相机/媒体硬解/RIL/WiFi/蓝牙）跨大版本 ABI 不兼容，"), file=self.std)
            print(tagline('warn', "  用底包旧库覆盖移植源可能导致对应进程崩溃（音频即卡第二屏、WiFi/蓝牙/信号不可用）。"), file=self.std)
            print(tagline('warn', "  若已勾选这些替换项，本工具会【继续执行替换】但强烈建议取消；"), file=self.std)
            print(tagline('warn', "  若未勾选，则保留移植源自带实现以保证开机（代价是对应功能可能不可用）。"), file=self.std)
            print(tagline('warn', "  图形 gralloc/GPU(mali) 与移植源图形框架强成套，跨大版本已【保留移植源】、跳过替换；"), file=self.std)
            print(tagline('warn', "    用底包旧 gralloc/GPU 覆盖会黑屏/壁纸异常（词典笔 5.0→7.1.2 实证）；同版本移植则照常替换。"), file=self.std)
            print(tagline('warn', "    hwcomposer 例外：与底包内核 DISP/DSI 驱动强绑定，跨大版本【保留底包】（照常替换），"), file=self.std)
            print(tagline('warn', "    移植源高版本 hwcomposer 在底包内核上黑屏/壁纸异常（词典笔实证：换回底包 hwcomposer 立即正常）。"), file=self.std)
            print(tagline('warn', "  传感器/灯/电源/震动/GPS 等稳定 HAL，以及 firmware/mddb/按键布局等硬件数据照常替换；"), file=self.std)
            print(tagline('warn', "    modem/WiFi/蓝牙固件与射频数据（firmware、mddb）与硬件绑定，也照常替换。"), file=self.std)

        # 执行system移植逻辑
        print("【开始移植】执行system.img移植逻辑...", file=self.std)
        base_prefix = Path("base/system")
        port_prefix = Path("tmp/rom/system")

        # === 同平台通用（未列芯片/同平台自动识别）模式 ===
        # auto 不再用关键词全目录“瞎扫”（旧逻辑会把底包 audio.primary.* 等所有 hw HAL 一并盖进移植源，
        # 跨机型音频 HAL/框架错配即致 audioserver 崩溃、卡第二屏，Dream. mt6582 实证）。
        # 改为与手动方案【统一】：下方遍历 flags / replace 组，以 configs.json 各组里的路径/通配符为“识别词”，
        # 在底包 system 中精准 glob 命中后再替换；是否替换完全由该组 flag（界面勾选 / 默认开关）决定。
        # 默认矩阵（均衡）：传感器/灯/GPS/电源/震动/散热、firmware/mddb/按键/开机画面默认替换；
        # 相机/基带/WiFi/蓝牙同平台默认替换、跨大版本【提示高风险仍执行】；
        # 图形三组（malidriver/gralloc/hwcomposer）默认【不替换】；音频默认矩阵：
        # 底层引擎/功放（audiodriver）默认【替换】（跟随硬件），primary HAL/配置（audiohal/audioconf）默认【不替换】。
        if self._flag('auto_replace'):
            print("【自动移植】未列芯片·同平台模式：按内置硬件识别表精准匹配底包文件并替换...", file=self.std)

        for item in self.items['flags']:
            item_flag = self._flag(item)
            if not item_flag or item in ['replace_kernel', 'replace_fstab', 'replace_init']:
                continue
            
            if item.startswith("replace_"):
                replace_type = item[len("replace_"):]
                # 跨 Android 大版本：音频/相机/RIL/WiFi/蓝牙组为高风险项（独立服务型 HAL ABI 不兼容，
                # 覆盖会让对应进程崩溃，音频即表现为卡第二屏；详见版本检测处的严重警告）。
                # 不再整组静默跳过——改为提示高风险但仍执行，由用户自行决定（个别设备跨版本替换反而可用）。
                # 图形 gralloc/malidriver：跨大版本【跳过替换、保留移植源】——
                # 实测底包旧图形栈盖进高版本移植源会黑屏/壁纸异常（mt6582 词典笔 5.0→7.1.2 实证）。
                # hwcomposer 例外：直接与底包内核 DISP/DSI 驱动强绑定，跨大版本【保留底包】（照常替换），
                # 移植源高版本 hwcomposer 在底包内核上黑屏/壁纸异常（词典笔实证：换回底包 hwcomposer 立即正常）。
                # 同版本时照常替换；modem/wifi/bt 固件与射频数据由独立的 firmware、mddb 组继续替换。
                if (self._cross_major and replace_type in GRAPHICS_REPLACE_GROUPS
                        and not self._flag('legacy345_mode')):
                    print(f"【移植项】替换{replace_type}相关文件...", file=self.std)
                    print(tagline('warn', f"  ! 跨大版本图形栈：{replace_type} 与移植源图形框架（surfaceflinger）强成套，"), file=self.std)
                    print(tagline('warn', "  ! 用底包旧图形栈覆盖移植源会导致黑屏/壁纸异常（词典笔 5.0→7.1.2 实证）。"), file=self.std)
                    print(tagline('warn', "  ! 已【保留移植源】图形栈、跳过替换；同版本移植仍会正常替换。"), file=self.std)
                    continue
                if self._cross_major and replace_type == 'hwcomposer':
                    print("【移植项】替换hwcomposer相关文件...", file=self.std)
                    print(tagline('warn', "  ! 跨大版本：hwcomposer 与底包内核 DISP/DSI 驱动强绑定，"), file=self.std)
                    print(tagline('warn', "  ! 移植源高版本 hwcomposer 在底包内核上黑屏/壁纸异常（词典笔 5.0→7.1.2 实证），"), file=self.std)
                    print(tagline('warn', "  ! 已【保留底包】hwcomposer（照常替换）；gralloc/GPU 仍保留移植源。"), file=self.std)
                if self._cross_major and replace_type in CROSS_SKIP_REPLACE_GROUPS:
                    print(f"【移植项】替换{replace_type}相关文件...", file=self.std)
                    print(tagline('warn', f"  ! 跨大版本高风险：{replace_type} 为独立服务型 HAL，底包旧库覆盖移植源"), file=self.std)
                    print(tagline('warn', "  ! 可能导致对应进程崩溃（音频卡第二屏 / WiFi/蓝牙/信号不可用）。"), file=self.std)
                    print(tagline('warn', "  ! 已按勾选继续执行替换；若刷入后功能异常，请取消该项后重新移植。"), file=self.std)
                # auto 模式下手动选项优先：若 replace 字典有配置则用手动路径覆盖自动替换结果
                if not self.items.get('replace', {}).get(replace_type):  # #55补：空值也跳过（防空转）
                    continue  # 该方案未配置此替换项的路径，跳过
                if replace_type in AUDIO_REPLACE_GROUPS:
                    print(tagline('warn', f"  ! 【高风险警告】你手动开启了「{replace_type}」替换。"), file=self.std)
                    print(tagline('warn', "  ! 音频硬件 HAL / 效果策略配置 / 功放库与移植源 ROM 的音频框架（audioflinger 等）强成套，"), file=self.std)
                    print(tagline('warn', "  ! 跨机型覆盖底包音频——即使同芯片、同 Android 版本——也可能导致 audioserver 崩溃、卡第二屏或外放异常。"), file=self.std)
                    print(tagline('warn', f"  ! 该选项默认关闭以优先保证开机；若刷入后卡第二屏 / 无声音 / 炸外放，请取消「{replace_type}」后重新移植。"), file=self.std)
                if replace_type == 'audiohal':
                    print("【移植项】替换audiohal相关文件...", file=self.std)
                    print("  - 音频 primary HAL 走改名映射：底包 audio.primary.<底包平台> -> audio.primary.<移植源平台>", file=self.std)
                    print("  - （PA03 实证：底包 HAL 不改名则 AudioFlinger 按 ro.board.platform 找不到，外放无声）", file=self.std)
                    __replace_audiohal(self.items['replace'][replace_type])
                    continue
                print(f"【移植项】替换{replace_type}相关文件...", file=self.std)
                for i in self.items['replace'][replace_type]:
                    if base_prefix.joinpath(i).exists() or "*" in i:
                        __replace(i)
                    else:
                        print(tagline('warn', f"  - 跳过 {i}（底包中不存在）"), file=self.std)
                continue
            
            match item:
                case 'single_simcard' | 'dual_simcard':
                    sim_type = "单卡" if item == 'single_simcard' else "双卡"
                    print(f"【移植项】修改为{sim_type}模式...", file=self.std)
                    build_prop_path = port_prefix.joinpath("build.prop")
                    if build_prop_path.exists():
                        with proputil(str(build_prop_path)) as p:
                            kv = [
                                ('persist.multisim.config', 'ss' if item == 'single_simcard' else 'dsds'),
                                ('persist.radio.multisim.config', 'ss' if item == 'single_simcard' else 'dsds'),
                                ('ro.telephony.sim.count', '1' if item == 'single_simcard' else '2'),
                                ('persist.dsds.enabled', 'false' if item == 'single_simcard' else 'true'),
                                ('ro.dual.sim.phone', 'false' if item == 'single_simcard' else 'true')
                            ]
                            for key, value in kv:
                                p.setprop(key, value)
                                print(f"  - 设置 {key} = {value}", file=self.std)
                        print(f"  - {sim_type}模式已配置完成", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到system/build.prop）"), file=self.std)
                case 'fit_density':
                    print("【移植项】同步底包屏幕配置（DPI / 旋转方向）...", file=self.std)
                    port_prop = port_prefix.joinpath("build.prop")
                    base_prop = base_prefix.joinpath("build.prop")
                    if port_prop.exists() and base_prop.exists():
                        dpi_value, hw_value = _sync_screen_build_prop(base_prop, port_prop, self.std)
                        if dpi_value is not None or hw_value is not None:
                            print("  - 提示：ro. 属性只写一次，若被更早来源（ramdisk/cust/lk）先设置，build.prop 中的值会被忽略，开机后请核实实际生效的密度和旋转方向", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到build.prop）"), file=self.std)
                case 'change_timezone':
                    print("【移植项】同步底包时区...", file=self.std)
                    port_prop = port_prefix.joinpath("build.prop")
                    base_prop = base_prefix.joinpath("build.prop")
                    if port_prop.exists() and base_prop.exists():
                        with proputil(str(port_prop)) as pp, proputil(str(base_prop)) as bp:
                            timezone = bp.getprop('persist.sys.timezone')
                            if timezone:
                                pp.setprop('persist.sys.timezone', timezone)
                                print(f"  - 同步时区：{timezone}", file=self.std)
                            else:
                                print(tagline('warn', "  - 跳过（底包中未找到persist.sys.timezone）"), file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到build.prop）"), file=self.std)
                case 'change_locale':
                    print("【移植项】同步底包语言区域...", file=self.std)
                    port_prop = port_prefix.joinpath("build.prop")
                    base_prop = base_prefix.joinpath("build.prop")
                    if port_prop.exists() and base_prop.exists():
                        with proputil(str(port_prop)) as pp, proputil(str(base_prop)) as bp:
                            locale = bp.getprop('ro.product.locale') or bp.getprop('persist.sys.locale')
                            if locale:
                                pp.setprop('ro.product.locale', locale)
                                pp.setprop('persist.sys.locale', locale)
                                # language/region 拆分（locale 形如 zh-CN）
                                if '-' in locale:
                                    lang, region = locale.split('-', 1)
                                    pp.setprop('ro.product.locale.language', lang)
                                    pp.setprop('ro.product.locale.region', region)
                                print(f"  - 同步语言区域：{locale}", file=self.std)
                            else:
                                print(tagline('warn', "  - 跳过（底包中未找到 ro.product.locale / persist.sys.locale）"), file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到build.prop）"), file=self.std)
                case 'set_cn_servers':
                    print("【移植项】切换网络连通性检测/时间服务器为国内节点...", file=self.std)
                    build_prop_path = port_prefix.joinpath("build.prop")
                    if build_prop_path.exists():
                        with proputil(str(build_prop_path)) as p:
                            kv = [
                                # 连通性检测 captive portal：Google -> 小米 MIUI
                                ('captive_portal_http_url', 'http://connect.rom.miui.com/generate_204'),
                                ('captive_portal_https_url', 'https://connect.rom.miui.com/generate_204'),
                                ('captive_portal_use_https', '0'),
                                # NTP 时间同步：Google -> 阿里云
                                ('ro.ntp.server', 'ntp.aliyun.com'),
                            ]
                            for key, value in kv:
                                p.setprop(key, value)
                                print(f"  - 设置 {key} = {value}", file=self.std)
                        print("  - 已写入 build.prop（兜底：部分框架/老版本仍读取 ro.* 属性）", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过 build.prop（未找到 system/build.prop）"), file=self.std)
                    # Android 7.1+ 网络验证/时间服务器只读 settings 全局表（captive_portal_* / ntp_server），
                    # 不读 build.prop 的 ro.* 属性；settings 表存在 /data，system 镜像侧改不到。
                    # 方案：boot 侧注入 cnfix 服务（service cnfix），开机由 init 以 root 直接执行 /system/bin/cnfix.sh 写 settings。
                    # 脚本不删除：恢复出厂/清空 settings 表后脚本仍在，下次开机自动重写，持续生效。
                    # 幂等：逐个键检测，已设置的键跳过。
                    # 脚本独立化（1.3-beta6 起）：优先使用工具根目录的独立模板 cnfix.sh——
                    # 用户可自行编辑该文件，在文末"自定义开机指令区"插入自己的命令，移植时随工具拷入产物开机执行；
                    # 模板缺失时回退内置默认脚本（功能不退化）。
                    script_path = port_prefix.joinpath("bin/cnfix.sh")
                    cnfix_template = Path(__file__).resolve().parent.parent.parent.joinpath("cnfix.sh")
                    try:
                        if cnfix_template.is_file():
                            raw = cnfix_template.read_bytes()
                            # LF 归一化：CRLF 会破坏 sh 脚本（WiFi 修复同源教训），用户编辑模板可能引入 CRLF
                            if b"\r\n" in raw or b"\r" in raw:
                                raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
                            script_path.parent.mkdir(parents=True, exist_ok=True)
                            script_path.write_bytes(raw)
                            print("  - 已注入 /system/bin/cnfix.sh（来自独立模板 cnfix.sh，可自行编辑插入开机指令）", file=self.std)
                        else:
                            script = (
                                "#!/system/bin/sh\n"
                                "# MTK 移植工具注入：国内网络连通性检测 + NTP 时间服务器\n"
                                "# 开机由 init 的 cnfix 服务自动执行（root 权限，无需 ADB/手动操作）；脚本保留不删除，恢复出厂后自动重写，持续生效\n"
                                "# 幂等：逐个键检测，已设置的键跳过（恢复出厂/清空 settings 表后自动补齐）\n"
                                "# 等待系统完全启动、settings 服务可用（最多 120s，init 触发时通常已就绪，双保险）\n"
                                "i=0\n"
                                "while [ \"$(getprop sys.boot_completed)\" != \"1\" ] && [ $i -lt 60 ]; do\n"
                                "  sleep 2; i=$((i+1))\n"
                                "done\n"
                                "if [ \"$(settings get global captive_portal_http_url 2>/dev/null)\" != \"http://connect.rom.miui.com/generate_204\" ]; then\n"
                                "  settings put global captive_portal_http_url http://connect.rom.miui.com/generate_204\n"
                                "  settings put global captive_portal_https_url https://connect.rom.miui.com/generate_204\n"
                                "  settings put global captive_portal_use_https 0\n"
                                "fi\n"
                                "if [ \"$(settings get global ntp_server 2>/dev/null)\" != \"ntp.aliyun.com\" ]; then\n"
                                "  settings put global ntp_server ntp.aliyun.com\n"
                                "fi\n"
                            )
                            # newline='\n' 强制 LF：CRLF 会破坏 sh 脚本（WiFi 修复同源教训）
                            script_path.parent.mkdir(parents=True, exist_ok=True)
                            with script_path.open('w', encoding='utf-8', newline='\n') as f:
                                f.write(script)
                            print(tagline('warn', "  - 未找到独立模板 cnfix.sh，已注入内置默认 /system/bin/cnfix.sh（如需自定义请在工具根目录创建 cnfix.sh 后重跑移植）"), file=self.std)
                        print(tagline('warn', "  - boot 侧已注入 cnfix 服务（service cnfix + boot_completed 触发），不依赖 init.d/sysinit"), file=self.std)
                    except OSError as e:
                        print(tagline('error', f"  - 注入 cnfix 脚本失败（{e}），仅保留 build.prop 兜底"), file=self.std)
                case 'fix_storage_system':
                    # AMG 教程补充节：6582 设备移植 6572 固件后存储仍异常时，
                    # 从同版本 6582 移植包提取 sdcard/vold 替换进移植后 system。
                    # 工具替换方向为 底包 -> 移植源，底包即"同版本原厂/移植包"，直接套用。
                    # 独立条目：仅当 boot 侧 fix_storage 修复后存储仍异常时再勾选此兜底项。
                    print("【移植项】存储修复·system侧（替换sdcard/vold）...", file=self.std)
                    # 版本一致性守卫（M8 修复）：优先比 SDK（release 字符串无法区分 4.4.2/4.4.4 等
                    # 同 API 小版本），读取失败时明确提示自行确认，不静默执行
                    base_sdk = _read_sdk(str(base_prefix.joinpath("build.prop")))
                    port_sdk = _read_sdk(str(port_prefix.joinpath("build.prop")))
                    if base_sdk is not None and port_sdk is not None and base_sdk != port_sdk:
                        print(tagline('warn', f"  ! 注意：底包 API {base_sdk} vs 移植源 API {port_sdk} 不一致，"), file=self.std)
                        print(tagline('warn', "  ! vold/sdcard 与 Android 版本强绑定，跨版本替换可能直接不可用；"), file=self.std)
                        print(tagline('warn', "  ! 已按勾选继续执行（提示不阻断，若刷入后存储异常请取消此项）"), file=self.std)
                    elif base_sdk is None or port_sdk is None:
                        print(tagline('warn', "  ! 提示：未能读取底包/移植源 Android 版本（build.prop 缺失或无 SDK），"), file=self.std)
                        print(tagline('warn', "  ! 无法校验版本一致性，请自行确认底包与移植源为同安卓版本"), file=self.std)
                    _symlink_mark = bytes.fromhex('213C73796D6C696E6B3EFFFE')  # !<symlink> + UTF-16LE 目标（M9：识别软链接标记形态）
                    for f in ('bin/sdcard', 'bin/vold'):
                        src = base_prefix.joinpath(f)
                        dst = port_prefix.joinpath(f)
                        if not src.is_file():
                            print(tagline('warn', f"  - 跳过 {f}（底包中不存在）"), file=self.std)
                            continue
                        try:
                            data = src.read_bytes()
                        except OSError as e:
                            print(tagline('error', f"  - 跳过 {f}（读取失败：{e}）"), file=self.std)
                            continue
                        _digest = sha256(data).hexdigest()[:12]
                        if data[:len(_symlink_mark)] == _symlink_mark:
                            try:
                                _tgt = data[len(_symlink_mark):].decode('utf-16-le').rstrip('\x00').lstrip('\ufeff')
                            except Exception:
                                _tgt = '(无法解析)'
                            _desc = f"底包为软链接 → {_tgt}"
                        else:
                            _desc = f"底包实体文件 {len(data)} 字节"
                        try:
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            _clear_attrs(dst)
                            dst.write_bytes(data)
                        except OSError as e:
                            # M10：复制失败不中断整次移植，跳过该项并明确提示
                            print(tagline('error', f"  - 跳过 {f}（写入失败：{e}）"), file=self.std)
                            continue
                        print(f"  - 替换 {f}（{_desc}，sha256:{_digest}，底包 -> 移植源）", file=self.std)
                    print("  - system侧存储修复完成", file=self.std)
                case 'fix_volume_key':
                    # X1 口袋学习机（MT6582 / BEANSTALK 7.1.2）实证：
                    # 系统给 mtk-kpd 加载的是 Generic.kl，而 Generic.kl 把 key2/key4
                    # 映射成字符 '1'/'3'；音量键实际上报 key2/key4（getevent 只见 KEY_3），
                    # 因此音量键无响应。按设备实测结果改写为 VOLUME_DOWN/VOLUME_UP。
                    # 同时检查 mtk-kpd.kl，避免某些底包把音量键映射写反。
                    print("【移植项】修复音量键（Generic.kl key2/key4）...", file=self.std)
                    _fixed = 0
                    for _rel in ('usr/keylayout/Generic.kl', 'usr/keylayout/mtk-kpd.kl'):
                        _p = port_prefix.joinpath(_rel)
                        if not _p.is_file():
                            print(tagline('warn', f"  - 跳过 {_rel}（移植源中不存在）"), file=self.std)
                            continue
                        try:
                            _raw = _p.read_bytes()
                        except OSError as _e:
                            print(tagline('error', f"  - 跳过 {_rel}（读取失败：{_e}）"), file=self.std)
                            continue
                        _new = re.sub(rb'(?m)^(key\s+2)\s+[^\r\n]*',
                                      b'key 2     VOLUME_DOWN', _raw)
                        _new = re.sub(rb'(?m)^(key\s+4)\s+[^\r\n]*',
                                      b'key 4     VOLUME_UP', _new)
                        if _new == _raw:
                            print(f"  - {_rel} 已是音量键映射，无需修改", file=self.std)
                            continue
                        try:
                            _clear_attrs(_p)
                            _p.write_bytes(_new)
                        except OSError as _e:
                            print(tagline('error', f"  - 跳过 {_rel}（写入失败：{_e}）"), file=self.std)
                            continue
                        _fixed += 1
                        print(f"  - 已修复 {_rel}：key2 -> VOLUME_DOWN、key4 -> VOLUME_UP", file=self.std)
                    if _fixed == 0:
                        print("  - 未改动（目标文件缺失或已修复）", file=self.std)
                case 'enable_adb':
                    print("【移植项】开启ADB调试...", file=self.std)
                    build_prop_path = port_prefix.joinpath("build.prop")
                    if build_prop_path.exists():
                        with proputil(str(build_prop_path)) as p:
                            kv = [
                                ('ro.secure', '0'),
                                ('ro.adb.secure', '0'),
                                ('ro.debuggable', '1'),
                                ('persist.sys.usb.config', 'mtp,adb')
                            ]
                            for key, value in kv:
                                p.setprop(key, value)
                                print(f"  - 设置 {key} = {value}", file=self.std)
                        print("  - ADB调试已在build.prop中开启", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到system/build.prop）"), file=self.std)            
                case 'change_model':
                    print("【移植项】同步底包设备型号信息...", file=self.std)
                    keys = ['ro.product.manufacturer', 'ro.build.product', 'ro.product.model', 'ro.product.device', 'ro.product.board', 'ro.product.brand']
                    port_prop = port_prefix.joinpath("build.prop")
                    base_prop = base_prefix.joinpath("build.prop")
                    if port_prop.exists() and base_prop.exists():
                        with proputil(str(port_prop)) as pp, proputil(str(base_prop)) as bp:
                            for key in keys:
                                value = bp.getprop(key)
                                if value:
                                    pp.setprop(key, value)
                                    print(f"  - 设置 {key} = {value}", file=self.std)
                                else:
                                    print(tagline('warn', f"  - 跳过 {key}（底包中未找到）"), file=self.std)
                        print("  - 设备型号信息同步完成", file=self.std)
                        print(tagline('warn', "  - 提示：ro. 属性只写一次，若被更早来源（ramdisk/cust/lk）先设置，build.prop 中的值会被忽略，开机后请核实实际生效值"), file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到build.prop）"), file=self.std)
                case 'change_platform':
                    print("【移植项】同步底包平台/WLAN信息...", file=self.std)
                    keys = ['ro.mediatek.platform', 'mediatek.wlan.chip', 'mediatek.wlan.module.postfix', 'ro.hardware']
                    port_prop = port_prefix.joinpath("build.prop")
                    base_prop = base_prefix.joinpath("build.prop")
                    if port_prop.exists() and base_prop.exists():
                        with proputil(str(port_prop)) as pp, proputil(str(base_prop)) as bp:
                            for key in keys:
                                value = bp.getprop(key)
                                if value:
                                    pp.setprop(key, value)
                                    print(f"  - 设置 {key} = {value}", file=self.std)
                                else:
                                    print(tagline('warn', f"  - 跳过 {key}（底包中未找到）"), file=self.std)
                        print("  - 平台/WLAN信息同步完成", file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到build.prop）"), file=self.std)

        # === 补齐移植源缺失的 bin/xbin 命令软链接 ===
        # 老芯片 ROM（CM/AOSP/类原生 zip）打包时常丢失 /system/bin、/system/xbin 的
        # toybox 命令软链接（cat/ls/cp/mknod/insmod/mount...），而 init 脚本用绝对路径
        # 调用（如 init.mt6582.rc: exec /system/bin/mknod /dev/wmtWifi），缺失会导致
        # 设备节点创建失败、WiFi/蓝牙等启动链路异常（词典笔 MT6582 实证：旧版产物
        # 含底包软链接 WiFi 正常，新版产物缺失 WiFi 打不开）。
        # 从底包补齐：仅补缺失条目，不覆盖移植源已有文件（纯命令入口，跨大版本安全）。
        # 目标重写：底包 5.x 的命令软链接指向 toolbox，而 Android 7+ 移植源的核心命令
        # 由 toybox 提供（toolbox 仅剩 start/stop 等少量命令，无 mknod/cat/insmod）。
        # 若照抄底包目标，init 用绝对路径执行 /system/bin/mknod 时仍会失败（词典笔
        # MT6582 实证：底包目标 toolbox 实机 WiFi 依旧打不开；旧版产物目标 toybox 正常）。
        # 因此补齐时按移植源实际命令表重写解释器目标：命令在 toybox 命令表内 -> toybox，
        # 否则回退 toolbox；特殊目标（app_process32/dalvikvm32 等）保留原样。
        print("【软链接补齐】从底包补齐 bin/xbin 命令软链接（按移植源解释器重写目标）...", file=self.std)
        _symlink_mark = bytes.fromhex('213C73796D6C696E6B3EFFFE')

        # 探测移植源命令解释器与 toybox 命令表
        _port_toybox = port_prefix.joinpath('bin/toybox')
        _port_toolbox = port_prefix.joinpath('bin/toolbox')
        _toybox_cmds = set()
        if _port_toybox.is_file():
            try:
                for _m in re.finditer(rb'[A-Za-z][A-Za-z0-9_]{1,19}', _port_toybox.read_bytes()):
                    _t = _m.group().decode('ascii', 'ignore')
                    if _t.isalpha() or _t.isalnum():
                        _toybox_cmds.add(_t)
            except OSError:
                pass

        def _rewrite_symlink(_raw: bytes, _name: str) -> bytes:
            if _raw[:len(_symlink_mark)] != _symlink_mark:
                return _raw
            try:
                _tgt = _raw[10:].decode('utf-16-le').rstrip('\x00').lstrip('\ufeff')
            except Exception:
                return _raw
            if _tgt not in ('toolbox', 'toybox'):
                return _raw  # 特殊目标（app_process32/dalvikvm32 等）保留原样
            if _port_toybox.is_file() and _name in _toybox_cmds:
                _new = 'toybox'
            elif _port_toolbox.is_file():
                _new = 'toolbox'
            else:
                return _raw  # 移植源无解释器，保留原目标
            return _symlink_mark + _new.encode('utf-16-le') + b'\x00\x00'

        _merged = 0
        for _rel in ('bin', 'xbin'):
            _bd = base_prefix.joinpath(_rel)
            _pd = port_prefix.joinpath(_rel)
            if not _bd.is_dir():
                continue
            _pd.mkdir(parents=True, exist_ok=True)
            for _e in sorted(_bd.iterdir()):
                if not _e.is_file():
                    continue
                try:
                    _raw = _e.read_bytes()
                    if _raw[:12] != _symlink_mark:
                        continue
                except OSError:
                    continue
                _dst = _pd.joinpath(_e.name)
                if _dst.exists():
                    continue  # 移植源已有同名条目，不覆盖
                try:
                    _new_raw = _rewrite_symlink(_raw, _e.name)
                    _dst.write_bytes(_new_raw)
                    _merged += 1
                    if _new_raw[:len(_symlink_mark)] == _symlink_mark:
                        _t_disp = _new_raw[10:].decode('utf-16-le').rstrip('\x00').lstrip('\ufeff')
                    else:
                        _t_disp = '(原样)'
                    print(f"  - 补齐 {_rel}/{_e.name} -> {_t_disp}", file=self.std)
                except OSError as _err:
                    print(tagline('error', f"  - 跳过 {_rel}/{_e.name}（复制失败：{_err}）"), file=self.std)
        if _merged:
            print(f"  - 共补齐 {_merged} 个命令软链接（来自底包，仅补缺失）", file=self.std)
        else:
            print("  - 无需补齐（移植源命令软链接已完整）", file=self.std)

        print("【system移植完成】system.img处理完毕", file=self.std)
        return True
    
    def __pack_rom(self):
        print("【开始打包】生成zip卡刷包...", file=self.std)
        # 执行卡刷包定制逻辑
        for item in self.items['flags']:
            item_flag = self._flag(item)
            if not item_flag:
                continue
            
            match item:
                case 'use_custom_update-binary':
                    print("【定制项】使用自定义update-binary...", file=self.std)
                    update_binary_path = Path("tmp/rom/META-INF/com/google/android/update-binary")
                    update_binary_path.parent.mkdir(parents=True, exist_ok=True)
                    update_binary_path.write_bytes(Path("bin/update-binary").read_bytes())
                    print("  - 自定义update-binary已替换", file=self.std)
                case 'generate_script':
                    print("【定制项】生成自动刷机脚本...", file=self.std)
                    updater_script_path = Path("tmp/rom/META-INF/com/google/android/updater-script")
                    if updater_script_path.exists():
                        with updater_script_path.open('r+', encoding='utf-8', newline='\n') as f:
                            author = self.items.get('author') or tool_author
                            version = self.items.get('version') or tool_version
                            new_script = updaterutil(f).generate(author, version, self.items['partitions'], self.sdat)
                            if new_script:
                                # #68：非 sdat 且方案未配置分区路径（或移植源 updater-script 解析不到 system）时，
                                # generate() 返回"仅刷写 boot"脚本，system 移植静默不生效——显式警告
                                if '仅刷写 boot' in new_script:
                                    print(tagline('warn', "【警告】未解析到 system 分区路径，生成的脚本仅刷写 boot，system 移植不会生效（该方案未配置分区路径，且移植源 updater-script 中未找到 system 分区信息）"), file=self.std)
                                f.seek(0, 0)
                                f.truncate()
                                f.write(new_script)
                                print("  - 刷机脚本生成成功", file=self.std)
                            else:
                                print(tagline('error', "  - 刷机脚本生成失败（未解析到分区信息，请确认移植源updater-script含分区路径）"), file=self.std)
                    else:
                        print(tagline('warn', "  - 跳过（未找到updater-script）"), file=self.std)
        
        # 打包zip
        if isinstance(self.port_source, tuple):
            outname = f"MTK-Ported-{tool_version}.zip"
        else:
            outname = op.basename(self.port_source)
        outpath = self.outdir.joinpath(outname)
        if outpath.exists():
            print(f"【清理旧文件】删除已有 {outpath.name}", file=self.std)
            outpath.unlink()
        
        if self.sdat:
            print("【格式处理】使用SDAT格式打包system分区...", file=self.std)
            config_dir = Path("tmp/rom/config")
            config_dir.mkdir(parents=True, exist_ok=True)
            
            # 清理文件上下文配置
            fc_path = config_dir.joinpath("system_file_contexts")
            if fc_path.exists():
                with fc_path.open('r+', encoding='utf-8-sig', newline='\n') as fc:
                    fc_info = list(dict.fromkeys([i.rstrip() for i in fc]))
                    fc.seek(0, 0)
                    fc.truncate()
                    fc.write("\n".join(fc_info))
                print("  - 清理重复的文件上下文配置", file=self.std)
            else:
                # 移植源无 SELinux xattr（如 sdat 重建镜像）时 imgextractor 不生成 file_contexts，
                # 回退使用底包的上下文配置，避免 make_ext4fs -S 引用缺失文件失败
                base_fc = Path("base/config/system_file_contexts")
                if base_fc.exists():
                    fc_path.write_bytes(base_fc.read_bytes())
                    print("  - 使用底包文件上下文配置", file=self.std)
            
            # 生成文件系统配置
            fs_label = [["/", '0', '0', '0755'], ["/lost+found", '0', '0', '0700']]
            fs_files = [i[0] for i in fs_label]
            
            for root, dirs, files in walk("tmp/rom/system"):
                if "tmp/install" in root.replace('\\', '/'):
                    continue
                for dir in dirs:
                    unix_path = op.join("/system", op.relpath(op.join(root, dir), "tmp/rom/system")).replace("\\", "/").replace("[", "\\[")
                    if unix_path not in fs_files:
                        fs_label.append([unix_path.lstrip('/'), '0', '0', '0755'])
                        fs_files.append(unix_path)
                for file in files:
                    unix_path = op.join("/system", op.relpath(op.join(root, file), "tmp/rom/system")).replace("\\", "/").replace("[", "\\[")
                    if unix_path not in fs_files:
                        link = self.__readlink(op.join(root, file))
                        if link:
                            fs_label.append([unix_path.lstrip('/'), '0', '2000', '0755', link])
                        else:
                            mode = _infer_fs_mode(unix_path, os.stat(op.join(root, file)).st_mode)
                            fs_label.append([unix_path.lstrip('/'), '0', '2000', mode])
                        fs_files.append(unix_path)
            
            # 写入文件系统配置（newline='\n' 强制 LF：fs_config 是 Android 侧文件，CRLF 会污染权限解析）
            with config_dir.joinpath("system_fs_config").open('w', encoding='utf-8', newline='\n') as f:
                for fs in sorted(fs_label):
                    f.write(" ".join(fs) + '\n')
            print(f"  - 生成文件系统配置：{len(fs_label)} 条记录", file=self.std)
            
            # 生成raw镜像
            fit_size = self.__pack_fit_size()
            sys_size = stat(self.sysimg).st_size
            is_sparse, real_size = self._is_sparse_img(self.sysimg)
            img_size = self.__calc_system_img_size(fit_size, sys_size, is_sparse, real_size)
            
            print(f"【生成镜像】创建system_raw.img（大小：{round(img_size/(1024**3),2)}GB）...", file=self.std)
            # 先生成 raw 镜像（symlink/bitmap/一致性修复需在 raw 上执行），
            # 修复完成后由 img2simg 转为 sparse 再交给 img2sdat
            ret_code, _ = self.execv([
                make_ext4fs_bin, '-J', '-T', '1', '-l', f'{img_size}',
                '-C', str(config_dir.joinpath('system_fs_config')), 
                '-S', str(config_dir.joinpath('system_file_contexts')),
                '-L', 'system', '-a', 'system', 
                str(self.outdir.joinpath("system_raw.img")), "tmp/rom/system"
            ], verbose=False)
            
            if ret_code != 0:
                print(tagline('error', f"【生成失败】system_raw.img创建失败（返回码：{ret_code}）"), file=self.std)
                # M3 修复：失败时清理可能已创建的半成品，避免误刷
                if self.outdir.joinpath("system_raw.img").exists():
                    unlink(str(self.outdir.joinpath("system_raw.img")))
                # M1 修复：sparse 且未勾选时，异常文案指向勾选开关而非"精简"
                _hint = "若因内容超出镜像容量，请精简 /system 后重试"
                if self.items.get('ignore_sysimg_size_limit', False):
                    _hint = "已忽略底包大小限制；若仍失败，请确认内容是否超出目标分区实际容量"
                elif self.items.get('fit_base_size', True):
                    _hint = "按底包大小打包时空间不足：请精简 /system，或勾选「忽略底包镜像大小限制」后重试"
                elif is_sparse:
                    _hint = "底包为 sparse 且已关闭按底包大小打包，按文件大小封顶可能不足；请勾选「按照底包镜像大小打包」或「忽略底包镜像大小限制」后重试"
                raise RuntimeError(f"system_raw.img 创建失败（make_ext4fs 返回码 {ret_code}），产物未生成；{_hint}")

            # 修复符号链接（支持 sparse/raw 两种格式）
            print("【符号链接修复】正在修复 system_raw.img 中的符号链接...", file=self.std)
            try:
                fixed = fix_symlinks(str(self.outdir.joinpath("system_raw.img")), log=self.std)
                print(f"  - 修复完成，共转换 {fixed} 个符号链接", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - 符号链接修复失败：{e}"), file=self.std)

            # 修复 make_ext4fs 可能产生的 inode bitmap 未标记问题
            print("\n【inode bitmap 修复】正在检查并修复 inode bitmap...", file=self.std)
            try:
                ib_fixed = fix_inode_bitmaps(str(self.outdir.joinpath("system_raw.img")), log=self.std)
                if ib_fixed > 0:
                    print(f"  - 修复完成，共修复 {ib_fixed} 个未标记 inode", file=self.std)
                else:
                    print("  - 无需修复", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - inode bitmap 修复异常：{e}"), file=self.std)

            # 修复 make_ext4fs 可能产生的 block bitmap 未标记问题
            print("\n【block bitmap 修复】正在检查并修复 block bitmap...", file=self.std)
            try:
                bb_fixed = fix_block_bitmaps(str(self.outdir.joinpath("system_raw.img")), log=self.std)
                if bb_fixed > 0:
                    print(f"  - 修复完成，共修复 {bb_fixed} 个未标记块（数据/元数据）", file=self.std)
                else:
                    print("  - 无需修复", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - block bitmap 修复异常：{e}"), file=self.std)

            # 文件系统一致性自查
            print("【一致性自查】正在校验 system_raw.img 文件系统完整性...", file=self.std)
            try:
                ok, errs = verify_image_integrity(str(self.outdir.joinpath("system_raw.img")), log=self.std)
                if ok:
                    print("  - 一致性自查通过", file=self.std)
                else:
                    print(f"  - 一致性自查发现 {len(errs)} 个问题", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - 一致性自查异常：{e}"), file=self.std)

            # 转换为稀疏镜像
            print("【格式转换】将system_raw.img转为稀疏镜像...", file=self.std)
            ret_code, _ = self.execv([img2simg_bin, str(self.outdir.joinpath("system_raw.img")), str(self.outdir.joinpath("system.img"))], verbose=False)
            if ret_code != 0:
                # M3 修复：img2simg 失败不再静默 return（原会导致 CLI 退出码 0 且产物缺失），改为抛错并清理半成品
                print(tagline('error', f"【转换失败】稀疏镜像生成失败（返回码：{ret_code}）"), file=self.std)
                if self.outdir.joinpath("system.img").exists():
                    unlink(str(self.outdir.joinpath("system.img")))
                raise RuntimeError(f"稀疏镜像 system.img 生成失败（img2simg 返回码 {ret_code}），产物未完整生成")
            
            # 转换为SDAT格式
            print("【格式转换】将system.img转为SDAT格式...", file=self.std)
            _rmtree("tmp/rom/system")
            img2sdat(str(self.outdir.joinpath("system.img")), "tmp/rom", self.sdat_ver)
            # 注：img2sdat 的 OUTDIR 参数为文件名前缀（prefix + ".transfer.list"），
            # 三件套直接输出在 tmp/rom/ 根，zip 打包后即在 zip 根，无需移动
            if Path("tmp/rom/system.img").exists():
                unlink("tmp/rom/system.img")
            print("  - SDAT格式转换完成", file=self.std)
        
        # 非 sdat 移植源：tmp/rom/system.img 是解包遗留的 donor 原版（未移植），
        # 脚本实际刷入的是 system/ 目录；残留会让产物 zip 内含陈旧镜像（#59），打包前删除
        if not self.sdat and Path("tmp/rom/system.img").exists():
            print("  - 清理解包遗留的 donor 原版 system.img（非 sdat 打包不引用）", file=self.std)
            unlink("tmp/rom/system.img")

        # 最终打包zip
        print("【打包zip】正在压缩为卡刷包...", file=self.std)
        ziputil.compress(str(outpath), "tmp/rom/")
        print(f"【打包完成】卡刷包已生成：{outpath}", file=self.std)
    
    def __pack_img(self):
        """生成img镜像（日志优化核心方法）"""
        def __symlink(src: str, dest: str):
            pdest = Path(dest)
            pdest.parent.mkdir(parents=True, exist_ok=True)
            if osname == 'nt':
                with open(dest, 'wb') as f:
                    f.write(b"!<symlink>" + src.encode('utf-16') + b'\0\0')
            else:
                symlink(src, dest)
        
        print("\n【开始打包】生成img镜像文件...", file=self.std)

        # kernel-only 模式：只输出 boot.img，不打包 system.img
        if self._flag('kernel_only_mode'):
            out_boot = self.outdir.joinpath("boot.img")
            out_boot.parent.mkdir(parents=True, exist_ok=True)
            src_boot = Path("tmp/rom/boot.img")
            if src_boot.exists():
                _copy_file(src_boot, out_boot)
                print("【kernel-only】仅输出 boot.img（不生成 system.img）", file=self.std)
                print(f"  └─ boot.img：{self.outdir.as_posix()}/boot.img", file=self.std)
            else:
                print(tagline('error', "【kernel-only】错误：未找到 tmp/rom/boot.img"), file=self.std)
            print("\n【打包完成】kernel-only 模式，仅 boot.img", file=self.std)
            return

        # recovery-only 模式：只输出 recovery.img，不打包 system.img
        if self._flag('recovery_only_mode'):
            out_rec = self.outdir.joinpath("recovery.img")
            out_rec.parent.mkdir(parents=True, exist_ok=True)
            src_rec = Path("tmp/rom/recovery.img")
            if src_rec.exists():
                _copy_file(src_rec, out_rec)
                print("【recovery-only】仅输出 recovery.img（不生成 system.img）", file=self.std)
                print(f"  └─ recovery.img：{self.outdir.as_posix()}/recovery.img", file=self.std)
            else:
                print(tagline('error', "【recovery-only】错误：未找到 tmp/rom/recovery.img"), file=self.std)
            print("\n【打包完成】recovery-only 模式，仅 recovery.img", file=self.std)
            return

        updater = Path("tmp/rom/META-INF/com/google/android/updater-script")
        config_dir = Path("tmp/config")
        
        # 清理旧配置
        if config_dir.exists():
            _rmtree(config_dir)
        config_dir.mkdir(parents=True)
        
        # 解析刷机脚本获取权限配置（zip源）或使用默认配置（img源）
        print("【配置生成】解析权限配置（SD卡刷包源）...", file=self.std)
        fs_label = [["/", '0', '0', '0755'], ["/lost+found", '0', '0', '0700']]
        fc_label = [['/', 'u:object_r:system_file:s0'], ['/system(/.*)?', 'u:object_r:system_file:s0']]
        
        if updater.exists():
            with updater.open('r', encoding='utf-8') as f:
                contents = updaterutil(f).content
            
            last_fpath = ''
            for content in contents:
                command, *args = content
                match command:
                    case 'symlink':
                        src, *targets = args
                        for target in targets:
                            __symlink(src, str(Path("tmp/rom").joinpath(target.lstrip('/'))))
                    case 'set_metadata' | 'set_metadata_recursive':
                        dirmode = command == 'set_metadata_recursive'
                        fpath, *fargs = args
                        fpath = fpath.replace("+", "\\+").replace("[", "\\[").replace('//', '/')
                        if fpath == last_fpath:
                            continue
                        
                        # 解析权限参数
                        uid, gid, mode, extra = '0', '0', '644', ''
                        selable = 'u:object_r:system_file:s0'
                        fmode_val = dmode_val = None
                        for idx, farg in enumerate(fargs):
                            match farg:
                                case 'uid': uid = fargs[idx+1]
                                case 'gid': gid = fargs[idx+1]
                                case 'mode':
                                    mode = fargs[idx+1]
                                case 'fmode':
                                    fmode_val = fargs[idx+1]
                                case 'dmode':
                                    dmode_val = fargs[idx+1]
                                case 'capabilities':
                                    extra = 'capabilities=' + fargs[idx+1] if fargs[idx+1] != '0x0' else ''
                                case 'selabel': selable = fargs[idx+1]
                        # set_metadata_recursive 的 fpath 是目录，根条目必须用 dmode（通常 0755）；
                        # fmode 是子文件权限，而子文件/子目录由下方实际遍历逐个补全，不能拿 fmode 压目录根。
                        # 旧实现让 dmode 后写覆盖 fmode 恰好正确；#72 改成 fmode 优先会把 /system 挂载点
                        # 压成 0644（无 x 位），system_server 无法遍历，刷入卡第二屏。
                        if dirmode:
                            if dmode_val:
                                mode = dmode_val
                        elif fmode_val:
                            mode = fmode_val
                        
                        fs_label.append([fpath.lstrip('/'), uid, gid, mode, extra])
                        fc_label.append([fpath, selable])
                        last_fpath = fpath
            print(f"  - 从刷机脚本解析到 {len(fs_label)} 条权限配置", file=self.std)
        else:
            print(tagline('warn', "  - 未找到刷机脚本，使用默认权限配置"), file=self.std)
        
        # 补充缺失的文件权限
        print("【配置生成】补充文件权限配置...", file=self.std)
        fs_files = [i[0] for i in fs_label]
        config_count = 0
        
        for root, dirs, files in walk("tmp/rom/system"):
            # #214：精确匹配名为 tmp/install 的目录（刷机残留），不误伤
            # system 内 tmp/install-xxx / tmp/installfoo 等同名前缀目录
            _norm = root.replace('\\', '/').rstrip('/')
            if _norm == 'tmp/install' or _norm.endswith('/tmp/install'):
                continue
            
            for dir in dirs:
                unix_path = op.join("/system", op.relpath(op.join(root, dir), "tmp/rom/system")).replace("\\", "/").replace("[", "\\[")
                if unix_path not in fs_files:
                    fs_label.append([unix_path.lstrip('/'), '0', '0', '0755'])
                    fs_files.append(unix_path)
                    config_count += 1
            
            for file in files:
                unix_path = op.join("/system", op.relpath(op.join(root, file), "tmp/rom/system")).replace("\\", "/").replace("[", "\\[")
                if unix_path not in fs_files:
                    link = self.__readlink(op.join(root, file))
                    if link:
                        fs_label.append([unix_path.lstrip('/'), '0', '2000', '0755', link])
                    else:
                        mode = _infer_fs_mode(unix_path, os.stat(op.join(root, file)).st_mode)
                        fs_label.append([unix_path.lstrip('/'), '0', '2000', mode])
                    fs_files.append(unix_path)
                    config_count += 1
        
        print(f"  - 补充 {config_count} 条缺失的权限配置，总计 {len(fs_label)} 条", file=self.std)
        
        # 生成配置文件（newline='\n' 强制 LF，Android 侧文件防 CRLF）
        # system_fs_config 必须按 path 全局去重（保留最后一条）：updater-script 中
        # 同一路径可能被多条 set_metadata 隔开设置，仅 last_fpath 连续去重会漏；
        # 保留最后一条 = 补充遍历的权限（更准确），与 system_file_contexts 去重对齐
        print("【配置生成】写入权限配置文件...", file=self.std)
        fs_dedup = {}
        for fs in fs_label:
            fs_dedup[fs[0]] = fs
        if len(fs_dedup) != len(fs_label):
            print(f"  - 权限配置去重：{len(fs_label)} → {len(fs_dedup)} 条", file=self.std)
        with config_dir.joinpath("system_fs_config").open('w', encoding='utf-8', newline='\n') as f:
            for fs in sorted(fs_dedup.values()):
                f.write(" ".join(filter(None, fs)) + '\n')
        
        # system_file_contexts 必须全局去重：updater-script 中同一路径可能被多条
        # set_metadata 隔开设置（权限/selabel 分开），last_fpath 仅挡连续重复；
        # make_ext4fs -S 遇到相同 (regex, selabel) 规格会报 Multiple same specifications 直接失败
        fc_unique = list(dict.fromkeys(tuple(fc) for fc in fc_label))
        with config_dir.joinpath("system_file_contexts").open('w', encoding='utf-8', newline='\n') as f:
            for fc in sorted(fc_unique):
                f.write(" ".join(fc) + '\n')
        if len(fc_unique) != len(fc_label):
            print(f"  - SELinux上下文去重：{len(fc_label)} → {len(fc_unique)} 条", file=self.std)
        print("  - 配置文件已写入到 tmp/config 目录", file=self.std)
        
        # 生成system.img（日志核心优化）
        fit_size = self.__pack_fit_size()
        sys_size = stat(self.sysimg).st_size
        is_sparse, real_size = self._is_sparse_img(self.sysimg)
        img_size_bytes = self.__calc_system_img_size(fit_size, sys_size, is_sparse, real_size)
        img_size_gb = round(img_size_bytes / (1024**3), 2)
        
        # 结构化日志输出
        print("\n【生成system.img】核心参数说明：", file=self.std)
        print("  ├─ 工具：make_ext4fs（创建ext4格式分区镜像）", file=self.std)
        print(f"  ├─ 镜像大小：{img_size_gb} GB（{img_size_bytes} 字节）", file=self.std)
        print("  ├─ 镜像标签：system", file=self.std)
        print("  ├─ 挂载点：/system", file=self.std)
        print(f"  ├─ 权限配置：{config_dir}/system_fs_config", file=self.std)
        print(f"  ├─ SELinux上下文：{config_dir}/system_file_contexts", file=self.std)
        print("  ├─ 源目录：tmp/rom/system", file=self.std)
        print(f"  └─ 输出路径：{self.outdir.as_posix()}/system.img", file=self.std)
        
        print("\n【执行中】正在创建system.img文件系统...", file=self.std)
        make_ext4fs_cmd = [
            make_ext4fs_bin,
            '-J', '-T', '1', '-l', f'{img_size_bytes}',
            '-C', str(config_dir.joinpath('system_fs_config')),
            '-S', str(config_dir.joinpath('system_file_contexts')),
            '-L', 'system', '-a', 'system',
            str(self.outdir.joinpath("system.img")), "tmp/rom/system"
        ]
        
        # 执行命令并获取输出
        ret_code, cmd_output = self.execv(make_ext4fs_cmd, verbose=False)
        cmd_output_str = cmd_output.decode('utf-8', errors='ignore')
        
        # 解析命令输出，提取关键信息
        if ret_code == 0:
            # 提取配置条目数
            fs_config_match = re.search(r'loaded (\d+) fs_config entries', cmd_output_str)
            fs_config_count = fs_config_match.group(1) if fs_config_match else "未知"
            
            # 提取镜像大小
            size_match = re.search(r'Size: (\d+)', cmd_output_str)
            if size_match:
                actual_size_gb = round(int(size_match.group(1)) / (1024**3), 2)
                actual_size_info = f"{actual_size_gb} GB"
            else:
                actual_size_info = f"{img_size_gb} GB（预估）"
            
            print("【生成成功】system.img创建完成！", file=self.std)
            print(f"  ├─ 权限配置条目：{fs_config_count} 条", file=self.std)
            print(f"  ├─ 实际镜像大小：{actual_size_info}", file=self.std)
            print(f"  └─ 输出路径：{self.outdir.as_posix()}/system.img", file=self.std)

            # 修复符号链接：Windows 解包/打包会把符号链接打成 !<symlink> 标记文件，
            # 这里在 ext4 镜像上把标记文件转回真正的符号链接
            print("\n【符号链接修复】正在将 !<symlink> 标记转回真正的符号链接...", file=self.std)
            try:
                fixed = fix_symlinks(str(self.outdir.joinpath("system.img")), log=self.std)
                print(f"  - 修复完成，共转换 {fixed} 个符号链接", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - 符号链接修复失败（不影响其它步骤，但建议检查镜像）：{e}"), file=self.std)

            # 修复 make_ext4fs 可能产生的 inode bitmap 未标记问题
            print("\n【inode bitmap 修复】正在检查并修复 inode bitmap...", file=self.std)
            try:
                ib_fixed = fix_inode_bitmaps(str(self.outdir.joinpath("system.img")), log=self.std)
                if ib_fixed > 0:
                    print(f"  - 修复完成，共修复 {ib_fixed} 个未标记 inode", file=self.std)
                else:
                    print("  - 无需修复", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - inode bitmap 修复异常：{e}"), file=self.std)

            # 修复 make_ext4fs 可能产生的 block bitmap 未标记问题
            print("\n【block bitmap 修复】正在检查并修复 block bitmap...", file=self.std)
            try:
                bb_fixed = fix_block_bitmaps(str(self.outdir.joinpath("system.img")), log=self.std)
                if bb_fixed > 0:
                    print(f"  - 修复完成，共修复 {bb_fixed} 个未标记块（数据/元数据）", file=self.std)
                else:
                    print("  - 无需修复", file=self.std)
            except Exception as e:
                print(tagline('error', f"  - block bitmap 修复异常：{e}"), file=self.std)

            # 文件系统一致性自查（组校验和 / 位图 / 目录项类型 / 标记残留）
            print("\n【一致性自查】正在校验 system.img 文件系统完整性...", file=self.std)
            try:
                ok, errs = verify_image_integrity(str(self.outdir.joinpath("system.img")), log=self.std)
                if ok:
                    print("  - 一致性自查通过", file=self.std)
                else:
                    print(tagline('warn', f"  - 一致性自查发现 {len(errs)} 个问题（建议重新生成或检查）"), file=self.std)
            except Exception as e:
                print(tagline('error', f"  - 一致性自查异常：{e}"), file=self.std)
        else:
            print(tagline('error', "【生成失败】system.img创建失败！"), file=self.std)
            print(tagline('error', f"  ├─ 返回码：{ret_code}"), file=self.std)
            print(tagline('error', f"  └─ 错误信息：{cmd_output_str[:500]}"), file=self.std)
            # M3 修复：失败时清理可能已创建的半成品，避免误刷
            if self.outdir.joinpath("system.img").exists():
                unlink(str(self.outdir.joinpath("system.img")))
            # M1 修复：sparse 且未勾选时，异常文案指向勾选开关而非"精简"
            _hint = "若因内容超出镜像容量，请精简 /system 后重试"
            if self.items.get('ignore_sysimg_size_limit', False):
                _hint = "已忽略底包大小限制；若仍失败，请确认内容是否超出目标分区实际容量"
            elif self.items.get('fit_base_size', True):
                _hint = "按底包大小打包时空间不足：请精简 /system，或勾选「忽略底包镜像大小限制」后重试"
            elif is_sparse:
                _hint = "底包为 sparse 且已关闭按底包大小打包，按文件大小封顶可能不足；请勾选「按照底包镜像大小打包」或「忽略底包镜像大小限制」后重试"
            raise RuntimeError(f"system.img 创建失败（make_ext4fs 返回码 {ret_code}），产物未生成；{_hint}")
        
        # 复制boot.img
        print("\n【复制文件】复制移植后的boot.img到out目录...", file=self.std)
        _copy_file("tmp/rom/boot.img", self.outdir.joinpath("boot.img"))
        
        # 最终提示
        print("\n【打包完成】img镜像生成完毕！", file=self.std)
        print(f"  ├─ boot.img：{self.outdir.as_posix()}/boot.img", file=self.std)
        print(f"  └─ system.img：{self.outdir.as_posix()}/system.img", file=self.std)
        

    def _is_sparse_img(self, path):
        """检测镜像是否为 sparse（压缩）格式，返回 (is_sparse, real_size_bytes)

        sparse 文件头（sparse v1）：offset0=magic(0xED26FF3A)、offset12=block_size、offset16=total_blocks，
        真实展开大小 = total_blocks × block_size（底包 system 为 sparse 时，stat 到的文件大小≠分区容量）。

        M5 修复：复用 imgextractor.is_sparse_image 做严格判定（校验 magic/版本/头大小/块大小 2 的幂/块数>0），
        避免把 raw ext4 内容中偶然出现的 0xED26FF3A 误判为 sparse，再读满 28 字节头取 block_size/total_blocks。
        """
        try:
            if not is_sparse_image(path):
                return False, None
            with open(path, 'rb') as f:
                head = f.read(EXT4_SPARSE_HEADER_LEN)
            blk_sz = int.from_bytes(head[12:16], 'little')
            total_blks = int.from_bytes(head[16:20], 'little')
            if blk_sz <= 0:
                return True, 0
            return True, total_blks * blk_sz
        except OSError:
            return False, None

    def __calc_system_img_size(self, fit_size: int, sys_size: int, is_sparse: bool, real_size) -> int:
        """计算 system.img 的 ext4 大小。

        默认按底包 system 分区大小打包：raw 底包取文件大小；sparse 底包取
        sparse 头展开大小（total_blks*blk_size）。这样 /system 文件系统会铺满
        分区，避免开机就 90%+ 满。可用 items['fit_base_size']=False 关闭，
        退回按内容大小封顶；勾选「忽略底包镜像大小限制」时按内容+预留生成。
        """
        if self.items.get('ignore_sysimg_size_limit', False):
            print(tagline('warn', "  - 警告：已忽略底包镜像大小限制，按内容+预留生成（不按底包大小封顶）；若目标分区装不下，可能产生超分区镜像，刷入可能越界写坏相邻分区导致变砖，刷入前请自行确认分区容量"), file=self.std)
            print(tagline('warn', f"  - 镜像大小策略：忽略底包限制，按内容+预留（{fit_size} 字节）"), file=self.std)
            return fit_size

        if self.items.get('fit_base_size', True):
            if is_sparse and not real_size:
                print(tagline('warn', "  ⚠ 警告：sparse 底包展开大小解析失败，回退按底包文件大小计算"), file=self.std)
            part_size = int(real_size) if (is_sparse and real_size) else int(sys_size)
            if part_size <= 0:
                print(tagline('warn', "  ⚠ 警告：底包 system 大小无效，回退按内容大小封顶"), file=self.std)
                return min(fit_size, sys_size)
            if fit_size > part_size:
                print(tagline('warn', f"  ⚠ 警告：内容预估 {fit_size} 字节（含预留）> 底包大小 {part_size} 字节；按底包大小打包可能因空间不足失败，请精简 /system 或勾选「忽略底包镜像大小限制」"), file=self.std)
            print(tagline('warn' if fit_size > part_size else None,
                          f"  - 镜像大小策略：按底包大小打包（{part_size} 字节 / {part_size // 4096} 个 4K 块）"), file=self.std)
            return part_size

        if is_sparse:
            real_mb = real_size // (1024 * 1024) if real_size else '?'
            print(tagline('warn', f"  ⚠ 提示：底包 system 为 sparse（压缩）格式（文件 {sys_size} 字节 ≈ {sys_size//1024//1024} MiB，真实展开约 {real_mb} MiB），已关闭按底包大小打包，按文件大小封顶可能导致镜像生成失败"), file=self.std)
        img_size = min(fit_size, sys_size)
        print(tagline('warn' if is_sparse else None,
                      f"  - 镜像大小策略：按内容大小封顶（{img_size} 字节 / {img_size // 4096} 个 4K 块）"), file=self.std)
        return img_size

    def __pack_fit_size(self):
        """计算镜像适配大小：文件总大小 + 预留（比例 + 保底，覆盖 ext4 元数据 + 安全余量）

        去掉原 ×1.2 百分比系数（会造成镜像膨胀、刷机变慢，满格底包时触发超分区高危 bug）；
        预留 = max(64 MiB, 内容总大小//32)：make_ext4fs 按镜像大小/16KiB 自动分配 inode 表
        （≈镜像的 1/64，3.25GiB 镜像→~53MB），加位图/组描述符/目录块后 3.2GiB 以上固定 64MiB
        即不足（§181 实测差 0.9MB）；比例预留覆盖 inode 表随镜像增长，64MiB 保底照顾小镜像。
        默认「按底包镜像大小打包」时调用处直接取底包分区大小；仅在关闭该项且未勾选
        「忽略底包镜像大小限制」时，调用处才用 min(fit_size, sys_size) 封顶。
        """
        PACK_EXTRA_RESERVE = 64 * 1024 * 1024  # 保底预留 64 MiB（小镜像）
        total = 0
        for root, dirs, files in walk("tmp/rom/system"):
            for file in files:
                path = op.join(root, file)
                try:
                    # 不跟随符号链接：断链/目录链接不应中断打包，链接本身只占少量空间
                    total += lstat(path).st_size
                except OSError as e:
                    print(tagline('warn', f"【警告】跳过无法统计的文件：{path}（{e}）"), file=self.std)
        ratio = max(PACK_EXTRA_RESERVE, int(total) // 32)
        return int(total) + ratio

    def __readlink(self, dest: str):
        """读取符号链接"""
        if osname == 'nt':
            try:
                with open(dest, 'rb') as f:
                    header = f.read(10)
                    if header == b'!<symlink>':
                        return f.read().decode('utf-16').rstrip('\0')
                    return None
            except (OSError, UnicodeError):
                return None
        else:
            try:
                return readlink(dest)
            except:
                return None

    def start(self):
        """启动移植流程"""
        print('', file=self.std)
        print("=" * 60, file=self.std)
        print("【开始移植】MTK低端机移植工具启动...", file=self.std)
        print(f"  ├─ 工具版本：{tool_version}", file=self.std)
        print(f"  ├─ 输出类型：{'img镜像' if self.genimg else 'zip卡刷包'}", file=self.std)
        print(f"  ├─ 移植源类型：{'zip卡刷包' if self.source_type == 'zip' else '单独img镜像'}", file=self.std)
        # 输入文件概览（路径 + 大小）
        if self._flag('lk_patch_mode'):
            # LK去警告：输入为固件目录（自动检测 lk/lk2）
            print(f"  ├─ 固件目录：{self.bootimg}", file=self.std)
            try:
                from .LKPatch import detect_lk_files as _dlk
                _lks = [op.basename(f) for f in _dlk(self.bootimg)]
                print(f"  └─ 检测到 LK 镜像：{'、'.join(_lks) if _lks else '（未检测到）'}", file=self.std)
            except Exception:
                pass
        else:
            print(f"  ├─ 底包 boot：{self.bootimg}（{_fmt_size(Path(self.bootimg).stat().st_size)}）", file=self.std)
            if self.sysimg:
                print(f"  ├─ 底包 system：{self.sysimg}（{_fmt_size(Path(self.sysimg).stat().st_size)}）", file=self.std)
            else:
                print("  ├─ 底包 system：不参与（本方案无需 system）", file=self.std)
            if self.source_type == 'zip':
                print(f"  └─ 移植包：{self.port_source}（{_fmt_size(Path(self.port_source).stat().st_size)}）", file=self.std)
            else:
                pb, ps = self.port_source
                print(f"  ├─ 移植用 boot：{pb}（{_fmt_size(Path(pb).stat().st_size)}）", file=self.std)
                if ps:
                    print(f"  └─ 移植用 system：{ps}（{_fmt_size(Path(ps).stat().st_size)}）", file=self.std)
                else:
                    print("  └─ 移植用 system：不参与（本方案无需 system）", file=self.std)
        
        # kernel-only / recovery-only + zip 输出二次拦截：UI 已拦截，此处防绕过 UI 直接调用
        if self._flag('kernel_only_mode') and not self.genimg:
            print(tagline('error', "【移植失败】kernel-only（仅替换内核）仅支持 img 输出，请将输出类型切换为 img"), file=self.std)
            return False
        if self._flag('recovery_only_mode') and not self.genimg:
            print(tagline('error', "【移植失败】recovery-only（仅移植Recovery）仅支持 img 输出，请将输出类型切换为 img"), file=self.std)
            return False
        if self._flag('recovery_only_mode') and self.source_type == 'zip':
            print(tagline('error', "【移植失败】recovery-only（仅移植Recovery）仅支持 img 移植源（不支持 zip 卡刷包源）"), file=self.std)
            return False

        # LK去警告 模式：直接执行 LK 打补丁（无解包 / 无 system 参与）
        if self._flag('lk_patch_mode'):
            if not self.genimg:
                print(tagline('error', "【移植失败】LK去警告（仅去警告）仅支持 img 输出"), file=self.std)
                return False
            from .LKPatch import run_lk_patch
            _ok = run_lk_patch(self.bootimg, self.std)
            print(tagline('error' if not _ok else None,
                          f"\n【流程结束】LK去警告{'成功' if _ok else '失败'}，流程结束"), file=self.std)
            return _ok

        try:
            self.__decompress_portzip()
            if not self.__port_boot():
                print(tagline('error', "【移植失败】boot.img移植过程出错"), file=self.std)
                return False
            # kernel-only / recovery-only 模式：只处理 boot/recovery，跳过 system.img
            if self._flag('kernel_only_mode'):
                print("\n【kernel-only】仅替换内核模式，跳过 system.img 处理", file=self.std)
            elif self._flag('recovery_only_mode'):
                print("\n【recovery-only】仅移植Recovery模式，跳过 system.img 处理", file=self.std)
            else:
                self.__port_system()
            
            if self.genimg:
                self.__pack_img()
            else:
                self.__pack_rom()
        
            print("\n【流程结束】移植工具执行完毕！", file=self.std)
            return True
        finally:  # 新增finally：无论成功/失败都执行清理
            # 异常冒泡到 finally 时，真正的失败点在上面最后一条执行日志附近（先清理后报错只是顺序问题）
            if sys.exc_info()[0] is not None:
                print(tagline('error', "\n【异常清理】检测到错误：真正的失败点在上面最后一条执行日志附近，以下为清理日志"), file=self.std)
            self.clean()
    def clean(self):
        """清理临时文件；base/ 缓存默认保留，勾选"完成后清除base目录"时删除"""
        print("【清理临时文件】删除tmp目录...", file=self.std)
        if Path("tmp").exists():
            _rmtree("tmp")
        print("【清理完成】临时文件已删除", file=self.std)
        if self.items.get('clean_base_after', False):
            print("【清理缓存】删除base目录（已勾选完成后清除）...", file=self.std)
            if Path("base").exists():
                _rmtree("base")
            print("【清理完成】base目录已删除", file=self.std)

MTK_MAGIC = 0x58881688

# MTK 3.4.5 模块加载顺序：ccci 在 STP 前，STP core 在 combo 前。
# 规范槽位用主名；wlan 按芯片有 mt6572/mt6582 两个变体，归一到同一槽位。
MTK_MODULE_ORDER = [
    'devinfo.ko', 'sec.ko', 'devapc.ko',
    'ccci_plat.ko', 'ccci.ko',
    'mtk_stp_wmt.ko', 'mtk_stp_bt.ko', 'mtk_stp_gps.ko', 'mtk_fm_drv.ko',
    'mtk_wmt_wifi.ko', 'wlan_mt6582.ko',
    'vcodec_kernel_driver.ko',
]
_WLAN = ('wlan_mt6582.ko', 'wlan_mt6572.ko')   # 同一槽位的芯片变体（主名在前）
_WLAN_SLOT = MTK_MODULE_ORDER.index('wlan_mt6582.ko')

# insmod 行：native `insmod <path>` 或 `exec -- <helper> insmod <path>`
# （helper 形态原样保留；只认 .ko 结尾，避免把注释/其他命令误判）
_INSMOD_RE = re.compile(
    r'^([ \t]*(?:(?:exec\b[^\n]*?)?insmod[ \t]+)(\S+\.ko)[^\n]*?)[ \t]*$')
_RANK = {}
for _i, _n in enumerate(MTK_MODULE_ORDER):
    _RANK[_n] = _i
for _w in _WLAN:
    _RANK[_w] = _WLAN_SLOT


def _module_line_form(sample_line):
    """从一条现有 insmod 行提取「命令模板」：(head, tail)。

    head = 行首到模块 basename 之前（含 helper 与 /system/lib/modules/ 前缀），
    tail = basename(.ko) 之后到行尾。新行 = head + 模块名 + tail，
    从而原样保留 native / exec -- helper 与路径前缀，只换模块文件名。
    没有可识别样本时 tail 为空，绝不能返回 '.ko'——模块名本身已带 .ko，
    否则会拼出 devinfo.ko.ko。
    """
    m = _INSMOD_RE.match(sample_line)
    if not m:
        return '    insmod /system/lib/modules/', ''
    path = m.group(2)                       # 例如 /system/lib/modules/wlan_mt6582.ko
    idx = sample_line.find(path)
    if idx < 0:
        return '    insmod /system/lib/modules/', ''
    slash = path.rfind('/')
    base_start = idx + slash + 1            # basename（含 .ko）在原行中的起点
    head = sample_line[:base_start]
    tail = sample_line[idx + len(path):].rstrip()
    return head, tail


_SECTION_RE = re.compile(r'^\s*(on|service|import)\s+\S')


def _section_starts(lines):
    """返回所有段起点 (下标, 类型)；类型为 on/service/import。

    service/import 也必须算段边界：否则 `service` 块里的 insmod 会被误认成
    前面 `on` 段的命令，重写后落进 service 块。
    """
    starts = []
    for i, ln in enumerate(lines):
        m = _SECTION_RE.match(ln)
        if m:
            starts.append((i, m.group(1)))
    return starts


def _section_of(idx, starts):
    """idx 所属段 (下标, 类型)；顶层返回 None。"""
    owner = None
    for s in starts:
        if s[0] <= idx:
            owner = s
        else:
            break
    return owner


def _section_end(start, starts, n):
    """段结束下标（不含）：下一个 on/service/import 行或文件尾。"""
    start_idx = start[0] if isinstance(start, tuple) else start
    for s in starts:
        if s[0] > start_idx:
            return s[0]
    return n


def rewrite_mtk_module_loads(txt, wlan_name=None):
    """重写 rc 的 MTK 模块加载段：按 MTK_MODULE_ORDER 重排并补全缺失项。

    - 只处理「第一条已识别模块行所在的 on 段」；其他 on 段的模块行原样保留，
      不跨 trigger 搬动（避免把晚加载的模块提前）。
    - 插入点就是该段第一条模块行的位置，不再回退到 `on boot` 之前或文件尾；
      空行/注释隔开的真实 rc 不会把 insmod 插成顶层命令。
    - 每个模块保留 donor 自己的命令形态与参数；只有确实缺失的槽位才用
      第一条模块行的 head 补，且 tail 为空（不把某个模块的 mac=... 参数
      复制给全部模块）。
    - wlan 槽位按 donor 实际变体选择；缺行时优先 wlan_name，其次文本里出现的
      变体，最后才用主名 wlan_mt6582.ko。
    - 返回 (新文本, 规范槽位数, 补全数, 是否变更, 说明)。
    """
    lines = txt.split('\n')
    starts = _section_starts(lines)
    records = []
    for i, ln in enumerate(lines):
        m = _INSMOD_RE.match(ln)
        if not m:
            continue
        base = m.group(2).rsplit('/', 1)[-1]
        if base not in _RANK:
            continue
        head, tail = _module_line_form(ln)
        records.append({'i': i, 'base': base, 'head': head, 'tail': tail,
                        'sec': _section_of(i, starts)})

    total = len(MTK_MODULE_ORDER)

    # 没有任何已识别模块行：只在 on post-fs-data / on boot 段尾补一整块。
    # 找不到 on 段时宁可不改，也不把顶层/文件尾塞成非法 rc。
    if not records:
        anchor = None
        for pat in (r'^\s*on\s+post-fs-data\b', r'^\s*on\s+boot\b'):
            for i, ln in enumerate(lines):
                if re.match(pat, ln):
                    anchor = i
                    break
            if anchor is not None:
                break
        if anchor is None:
            return txt, total, 0, False, \
                '未找到 on post-fs-data/on boot 段，未修改（不向顶层或文件尾追加）'

        pos = _section_end(anchor, starts, len(lines))
        default_head = '    insmod /system/lib/modules/'
        _wlan = wlan_name if wlan_name in _WLAN else None
        if _wlan is None:
            _wlan = next((w for w in _WLAN if w in txt), None)
        block = []
        for i, name in enumerate(MTK_MODULE_ORDER):
            if i == _WLAN_SLOT and _wlan:
                name = _wlan
            block.append(default_head + name)
        out = lines[:pos] + block + lines[pos:]
        new = '\n'.join(out)
        return new, total, total, new != txt, \
            '原 rc 无 MTK insmod 行，已在 on 段尾补全 %d 项' % total

    # 有模块行：只重写第一条模块行所在的 on 段。
    target_sec = records[0]['sec']
    if target_sec is None:
        return txt, total, 0, False, \
            '识别到 insmod 行但不在任何段内，未修改（疑似非法顶层命令）'
    if target_sec[1] != 'on':
        return txt, total, 0, False, \
            'insmod 行位于 %s 段而非 on 段，未修改（避免写进 service/import 块）' % target_sec[1]

    target_recs = [r for r in records if r['sec'] == target_sec]
    other_recs = [r for r in records if r['sec'] != target_sec]

    chosen = {}                             # slot idx -> basename（donor 实际用名优先）
    forms = {}                              # basename -> (head, tail)
    for r in target_recs:
        slot = _RANK[r['base']]
        chosen.setdefault(slot, r['base'])
        forms.setdefault(r['base'], (r['head'], r['tail']))

    present_other = {_RANK[r['base']] for r in other_recs}

    default_head = target_recs[0]['head']
    _wlan = wlan_name if wlan_name in _WLAN else None
    if _wlan is None:
        _wlan = next((w for w in _WLAN if w in txt), None)

    block = []
    added = 0
    for slot, name in enumerate(MTK_MODULE_ORDER):
        if slot in chosen:
            base = chosen[slot]
            head, tail = forms[base]
        elif slot in present_other:
            # 该模块已在其他 on 段出现；不在本段重复补，避免二次 insmod。
            continue
        else:
            base = _wlan if (slot == _WLAN_SLOT and _wlan) else name
            head, tail = default_head, ''     # 缺失项不继承任何模块参数
            added += 1
        block.append(head + base + tail)

    # 删除本段原识别行，插回第一条模块行的位置（kept 坐标系）。
    rec_idx = {r['i'] for r in target_recs}
    first_idx = min(rec_idx)
    kept = [ln for i, ln in enumerate(lines) if i not in rec_idx]
    pos = first_idx                         # 第一条模块行之前没有本段删除项
    out = kept[:pos] + block + kept[pos:]
    new = '\n'.join(out)

    notes = []
    if other_recs:
        notes.append('其他段 %d 条模块行保持原样（不跨段搬动）' % len(other_recs))
    if present_other:
        notes.append('%d 个槽位已在其他段，未重复补' % len(present_other))
    note = '；'.join(notes)
    return new, total, added, new != txt, note


def _elf32_load_segments(data):
    """ELF32 的 PT_LOAD 表 (file_off, vaddr, filesz)；非 ELF32 返回 None。"""
    if len(data) < 52 or data[:4] != b'\x7fELF' or data[4] != 1:
        return None
    try:
        ph_off = struct.unpack('<I', data[0x1c:0x20])[0]
        ph_num, ph_entsize = struct.unpack('<HH', data[0x2a:0x2e])
    except struct.error:
        return None
    segs = []
    for i in range(ph_num):
        o = ph_off + i * ph_entsize
        if o + 32 > len(data):
            break
        t, off, va, _pa, fs, _ms, _fl, _al = struct.unpack('<8I', data[o:o + 32])
        if t == 1 and fs:
            segs.append((off, va, fs))
    return segs or None


def _off2va(segs, off):
    for o, v, f in segs:
        if o <= off < o + f:
            return v + (off - o)
    return None


SECFAIL_NEEDLE = b'Security failure; rebooting into recovery mode'


def classify_init_selinux_boot(init_bytes):
    """判定移植源 init 二进制的启动期 SELinux 失败路径（字节级取证，无外部依赖）。

    背景（AOSP 7.0.0_r1 / 7.1.2_r36 源码）：
      selinux_status_from_cmdline() **只认 androidboot.selinux=permissive**，没有
      disabled 这个值；selinux_initialize() 无条件调用 selinux_android_load_policy()，
      失败即 security_failure() → "Security failure; rebooting into recovery mode"。
      → 底包内核无 selinuxfs 时，**任何 cmdline 值都救不了 stock init**；
        能开机的前提是 donor init 已被去掉该失败路径（TestMT6572 / ferhung
        mt6582_patches 一类社区补丁，典型改法是 load_policy 失败分支 return false）。

    判定两个字节特征：
      parses_cmdline     —— init 里有 'androidboot.selinux' 串（stock 的 cmdline 解析器）
      secfail_referenced —— 'Security failure; rebooting into recovery mode' 串是否
                            仍被字面量池引用（被删干净的补丁会让串变悬空/消失）

    verdict：
      'patched'  两者皆无 → boot 期无失败重启路径，安全（cmdline 仅作保险）
      'stock'    解析 cmdline 且失败消息被引用 → 无 selinuxfs 底包上必启动失败
      'partial'  只有其一 → 风险不明，提示人工确认
      'unknown'  非 ELF32 / 找不到该消息（如 4.x init，本就不含此逻辑）
    """
    out = {'parses_cmdline': None, 'secfail_present': None,
           'secfail_referenced': None, 'verdict': 'unknown'}
    if not init_bytes:
        return out
    out['parses_cmdline'] = b'androidboot.selinux' in init_bytes
    p = init_bytes.find(SECFAIL_NEEDLE)
    if p < 0:
        # 4.x init 之类根本没有这条消息；无法判定也意味着无此失败路径
        out['verdict'] = 'unknown'
        return out
    start = init_bytes.rfind(b'\x00', 0, p) + 1
    segs = _elf32_load_segments(init_bytes)
    if segs is None:
        return out
    out['secfail_present'] = True
    va = _off2va(segs, start)
    if va is None:
        return out
    out['secfail_referenced'] = init_bytes.count(struct.pack('<I', va)) > 0
    if out['parses_cmdline'] and out['secfail_referenced']:
        out['verdict'] = 'stock'
    elif not out['parses_cmdline'] and not out['secfail_referenced']:
        out['verdict'] = 'patched'
    else:
        out['verdict'] = 'partial'
    return out


class KernelImage:
    """MTK zImage（KERN 头 + gzip/xz 载荷）。"""

    def __init__(self, path):
        self.path = str(path)
        self.raw = Path(path).read_bytes()
        body, self.base = self.raw, 0
        if struct.unpack('<I', self.raw[:4])[0] == MTK_MAGIC:
            size = struct.unpack('<I', self.raw[4:8])[0]
            self.base = 512
            body = self.raw[512:512 + size]
        self.body = body
        self.kind = self.comp_off = self.vmlinux = None
        for pat, kind in ((b'\x1f\x8b\x08', 'gzip'), (b'\xfd7zXZ\x00', 'xz')):
            i = body.find(pat)
            while i >= 0:
                try:
                    if kind == 'gzip':
                        o = zlib.decompressobj(31)
                        v = o.decompress(body[i:]) + o.flush()
                    else:
                        v = lzma.decompress(body[i:], format=lzma.FORMAT_XZ)
                    if v.find(b'Linux version') >= 0:
                        self.kind, self.comp_off, self.vmlinux = kind, i, v
                        break
                except Exception:
                    pass
                i = body.find(pat, i + 1)
            if self.vmlinux:
                break
        if self.vmlinux is None:
            raise ValueError('%s: 找不到可解压的内核载荷' % path)
        self.base_va = 0xc0008000
        self.elf = self.vmlinux[:4] == b'\x7fELF'
        m = re.search(rb'Linux version ([0-9.]+)', self.vmlinux)
        self.version = m.group(1).decode() if m else '?'

    def has(self, needle):
        if isinstance(needle, str):
            needle = needle.encode()
        return self.vmlinux.find(needle) >= 0

    def recompress(self, vmlinux, levels=(9, 8), mems=(7, 8, 9)):
        span = len(self.body) - self.comp_off - 8
        best = None          # (level, memlevel, payload)
        for lv in levels:
            for mem in mems:
                c = zlib.compressobj(lv, zlib.DEFLATED, 31, mem)
                gz = c.compress(vmlinux) + c.flush()
                if len(gz) <= span and (best is None or len(gz) < len(best[2])):
                    best = (lv, mem, gz)
        if best is None:
            raise ValueError('补丁后内核压不进原压缩跨度')
        lv, mem, gz = best
        pad = span - len(gz)
        if pad:
            gz = bytearray(gz)
            gz[3] |= 0x08          # Linux 3.4 的 gunzip 只跳 FNAME
            gz = bytes(gz[:10]) + b'P' * (pad - 1) + b'\x00' + bytes(gz[10:])
        return gz, lv, mem, pad

    def rebuild(self, vmlinux, out):
        gz, lv, mem, pad = self.recompress(vmlinux)
        img = bytearray(self.raw[:self.base + self.comp_off])
        img += gz
        img += self.raw[self.base + self.comp_off + len(gz):]
        Path(out).write_bytes(bytes(img))
        return out, lv, mem, pad


def _arm_imm(imm12):
    """ARM 数据 processing 立即数：imm8 循环右移 2*rot。"""
    imm8 = imm12 & 0xFF
    rot = (imm12 >> 8) & 0xF
    if rot:
        imm8 = ((imm8 >> (2 * rot)) | (imm8 << (32 - 2 * rot))) & 0xFFFFFFFF
    return imm8


def find_cave(vmlinux, need=24, lo=None, hi=None, base=0xc0008000):
    """找无人引用的全零区：字面量、B/BL 目标、ADR (add/sub pc) 都不落入。

    注意：MTK zImage 解压出的是 raw vmlinux，没有 ELF program header，
    无法从字节上证明 zero 区位于可执行段；本函数只做引用扫描。
    """
    n = len(vmlinux)
    refs = set()
    for off in range(0, n - 3, 4):
        w = struct.unpack_from('<I', vmlinux, off)[0]
        if base <= w < base + n:
            refs.add(w)
        if (w & 0x0F000000) in (0x0A000000, 0x0B000000):
            imm = w & 0x00FFFFFF
            if imm & 0x00800000:
                imm -= 0x01000000
            refs.add(base + off + 8 + (imm << 2))
        # ADR 伪指令：add/sub rd, pc, #imm
        if (w & 0xFFFFF000) == 0xE28F0000:
            refs.add(base + off + 8 + _arm_imm(w & 0xFFF))
        elif (w & 0xFFFFF000) == 0xE24F0000:
            refs.add(base + off + 8 - _arm_imm(w & 0xFFF))

    i = lo or 0
    end = min(hi or n, n)
    while i < end:
        if vmlinux[i] == 0:
            j = i
            while j < n and vmlinux[j] == 0:
                j += 1
            if j - i >= need and i % 4 == 0:
                va = base + i
                if not any(va <= v < va + need for v in refs):
                    return i, j - i
            i = j
        else:
            i += 1
    return None


def _branch_edges(vmlinux, base):
    """收集所有 B/BL（含条件 B）的 (源地址, 目标地址)，用于反推回调标签。"""
    edges = []
    n = len(vmlinux)
    for off in range(0, n - 3, 4):
        w = struct.unpack_from('<I', vmlinux, off)[0]
        if (w & 0x0F000000) not in (0x0A000000, 0x0B000000):
            continue
        imm = w & 0x00FFFFFF
        if imm & 0x00800000:
            imm -= 0x01000000
        edges.append((base + off, base + off + 8 + (imm << 2)))
    return edges


def patch_binder(kimg, out, diagnostics=None):
    """MTK Binder waiter.private NULL 守卫。找到唯一特征就补，否则返回 None。

    PR 原稿无条件取 cands[0] 并硬编码 `beq site_va - 0x50`；这里改为：
      - 特征必须唯一，多处命中直接拒绝（避免改错函数）；
      - 优先从 site 之后的 B/BEQ 目标反推「原回调」标签（不写死偏移）；
        找不到才回退 -0x50，并继续做范围/对齐/非空/cave 重叠校验；
      - site/cave 必须 4 字节对齐；
      - 所有 B/BEQ 都校验源/目标在内核范围内，超出 ±32MB 直接放弃。
    回退 -0x50 仍不保证跨机型正确，但目标不合法就不打补丁，而不是把错误
    跳转写进内核。
    """
    def diag(msg):
        if diagnostics is not None:
            diagnostics.append(msg)

    v = bytearray(kimg.vmlinux)
    base = kimg.base_va
    needle = bytes.fromhex('003094e5')
    cands, pos = [], v.find(needle)
    while pos >= 0:
        if pos % 4 == 0 and pos + 16 <= len(v):
            w = bytes(v[pos:pos + 16])
            if b'\x80\xc0\x0b\xe5' in w and bytes.fromhex('020053e3') in w:
                cands.append(pos)
        pos = v.find(needle, pos + 1)
    if not cands:
        diag('未发现 MTK Binder 缺陷三连')
        return None
    if len(cands) != 1:
        diag('发现 %d 处 Binder 特征（%s），拒绝盲选第一处'
             % (len(cands), ', '.join(hex(base + c) for c in cands[:4])))
        return None

    site = cands[0]
    if site % 4:
        diag('Binder 特征 site 未 4 字节对齐: %s' % hex(base + site))
        return None
    cave = find_cave(bytes(v), 24, lo=0x200000, hi=len(v) - 0x1000, base=base)
    if cave is None:
        diag('未找到无人引用的 24 字节零空洞')
        return None
    cave_off, cave_len = cave
    if cave_off % 4:
        diag('cave 未 4 字节对齐: %s' % hex(base + cave_off))
        return None

    def branch(src_va, dst_va, cond=0xe):
        if not (base <= src_va < base + len(v)) or not (base <= dst_va < base + len(v)):
            raise ValueError('分支端点不在内核地址范围')
        off = dst_va - (src_va + 8)
        if off % 4 or not (-(1 << 25) <= off < (1 << 25)):
            raise ValueError('分支超出 ±32MB 或未对齐')
        return struct.pack('<I', (cond << 28) | 0x0A000000 | ((off >> 2) & 0xFFFFFF))

    site_va, cave_va = base + site, base + cave_off
    # 回调标签：优先找 site 之后 0x200 内、指向 site 前 0x10..0x100 的 B/BEQ。
    back = []
    for src_va, dst_va in _branch_edges(v, base):
        if (site_va <= src_va <= site_va + 0x200
                and site_va - 0x100 <= dst_va <= site_va - 0x10
                and dst_va % 4 == 0):
            back.append(dst_va)
    if back:
        counts = {}
        for t in back:
            counts[t] = counts.get(t, 0) + 1
        null_va = max(counts, key=lambda t: (counts[t], t))
        null_src = 'branch-target'
    else:
        null_va = site_va - 0x50
        null_src = 'fallback -0x50'
        diag('未找到 site 前的 B/BEQ 目标，回退 -0x50（继续校验）')

    if not (base <= null_va < base + len(v)) or null_va % 4:
        diag('原回调候选 %s 不在内核范围/未对齐，放弃补丁' % hex(null_va))
        return None
    if cave_va <= null_va < cave_va + cave_len:
        diag('原回调候选 %s 落在 cave 内，放弃补丁' % hex(null_va))
        return None
    if bytes(v[null_va - base:null_va - base + 4]) == b'\x00\x00\x00\x00':
        diag('原回调候选 %s 处为空字节，疑似错误偏移，放弃补丁' % hex(null_va))
        return None

    stub = bytes.fromhex('80c00be5')                # str ip,[fp,#-0x80]
    stub += bytes.fromhex('000054e3')               # cmp r4,#0
    stub += branch(cave_va + 8, null_va, 0)         # beq -> 原回调
    stub += bytes.fromhex('003094e5')               # ldr r3,[r4]
    stub += branch(cave_va + 16, site_va + 8)       # b   -> 续
    v[site:site + 4] = branch(site_va, cave_va)
    v[cave_off:cave_off + len(stub)] = stub
    out, lv, mem, pad = kimg.rebuild(bytes(v), out)
    return {'site': hex(site_va), 'cave': hex(cave_va), 'cave_len': cave_len,
            'null_target': hex(null_va), 'null_source': null_src,
            'candidates': len(cands),
            'stub': stub.hex(), 'gzip_level': lv, 'gzip_memlevel': mem,
            'fname_pad': pad, 'output': str(out)}
