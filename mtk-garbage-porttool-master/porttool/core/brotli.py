# -*- coding: utf-8 -*-
"""
brotli.py — .br 解压统一入口（多后端探测，跨平台，开箱即用）

背景：Android 9+ OTA 卡刷包中 system/vendor 分区常为 new.dat.br（brotli 压缩）。
brotli 没有可用的纯 Python 实现（唯一项目无许可证且极慢），故采用与
openssl 加速组件一致的多后端策略，探测顺序依次为
  1. 工具自带 brotli 二进制（Windows：bin/win/x86_64/brotli.exe；
     Linux：bin/linux/<架构>/brotli；随包提供 x86_64 与 aarch64，缺失才走系统命令）
  2. 系统 PATH 中的 brotli 命令（Linux 发行版 apt/dnf 安装后即有）
  3. 工具内置 vendor brotli 库（porttool/vendor/_vendor_brotli/，按解释器 ABI 匹配
     cp312–cp315 × win + cp312–cp315 × Linux x86_64；Linux aarch64 覆盖
     cp312–cp314 官方 wheel + cp315 自编 wheel，开箱即用）
  4. Python 的 brotli 库（pip install brotli，跨平台）
  5. Python 的 brotlicffi 库（pip install brotlicffi，跨平台）
均未命中时抛出 BrotliUnavailable 并在日志中给出明确安装提示（不静默降级）。

注意：老固件（Android 8 以下，new.dat 无 .br）不会触发本模块。
"""
import os
import platform
import shutil
import subprocess
import sys

# Windows pythonw 无控制台：调用 brotli.exe 探测/解压时隐藏子进程控制台窗口
_CREATE_NO_WINDOW = (
    getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0)

# ---- 异常 ----------------------------------------------------------
class BrotliUnavailable(RuntimeError):
    """未找到任何可用的 brotli 解码后端。"""


def _linux_arch():
    """返回 Linux 架构短名；ARM64 统一归到 aarch64（与 bin/linux/aarch64 对齐），未知架构原样返回。"""
    machine = platform.machine().lower()
    if machine in ('x86_64', 'amd64'):
        return 'x86_64'
    if machine in ('aarch64', 'arm64', 'armv8', 'arm64v8'):
        return 'aarch64'
    return machine or 'unknown'


# ---- 后端探测 ------------------------------------------------------
# 工具自带 brotli 命令路径（Windows / Linux 分别随包分发；Linux 按架构取目录）
_TOOL_BIN = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'bin',
    'linux' if sys.platform.startswith('linux') else 'win',
    'x86_64' if sys.platform.startswith('win') else _linux_arch(),
    'brotli' if sys.platform.startswith('linux') else 'brotli.exe')
# 工具内置 vendor 库目录（wheel 解包，扁平结构：_brotli.pyd/.so + brotli.py）
_VENDOR_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'vendor', '_vendor_brotli')
_BIN = None          # 外部 brotli 命令路径（None=未找到）
_MOD = None          # 已导入的 Python 库模块（vendor / brotli / brotlicffi）
_BACKEND_NAME = None

def _probe():
    global _BIN, _MOD, _BACKEND_NAME
    if _BACKEND_NAME is not None:
        return
    # 1) 工具自带 brotli.exe → 系统命令
    for cand in (_TOOL_BIN, shutil.which('brotli')):
        if not cand or not os.path.isfile(cand):
            continue
        # 冒烟验证：命令确实能执行（避免 PATH 里是同名垃圾）
        try:
            # #43-5：显式指定编码并容错；解码失败时 stdout/stderr 可能为 None，不能直接拼接
            r = subprocess.run([cand, '--version'], capture_output=True,
                               timeout=10, text=True,
                               encoding='utf-8', errors='replace',
                               creationflags=_CREATE_NO_WINDOW)
            _probe_out = (r.stdout or '') + (r.stderr or '')
            if r.returncode == 0 or 'brotli' in _probe_out.lower():
                _BIN = cand
                _BACKEND_NAME = 'bundle-cmd' if cand == _TOOL_BIN else 'system-cmd'
                return
        except Exception:
            pass
    _BIN = None
    # 2) 工具内置 vendor 库（按 ABI 试 import，匹配不上自动跳过）
    if os.path.isdir(_VENDOR_DIR):
        for sub in sorted(os.listdir(_VENDOR_DIR)):
            pkgdir = os.path.join(_VENDOR_DIR, sub)
            if not os.path.isfile(os.path.join(pkgdir, 'brotli.py')):
                continue
            try:
                sys.path.insert(0, pkgdir)
                mod = __import__('brotli')
                if hasattr(mod, 'decompress'):
                    _MOD = mod
                    _BACKEND_NAME = 'vendor:' + sub.split('-')[2]
                    return
            except Exception:
                pass
            finally:
                sys.path.pop(0)
    # 3) Python 库
    for modname in ('brotli', 'brotlicffi'):
        try:
            mod = __import__(modname)
            # 冒烟验证存在解压 API
            if hasattr(mod, 'decompress'):
                _MOD = mod
                _BACKEND_NAME = 'python:' + modname
                return
        except Exception:
            continue
    _BACKEND_NAME = 'none'


def backend_name():
    """当前生效的后端名称（用于日志输出）。"""
    _probe()
    return _BACKEND_NAME


def is_available():
    _probe()
    return _BACKEND_NAME != 'none'


# ---- 解压 ----------------------------------------------------------
def _safe_remove(path):
    """删除可能残留的半截产物，删除失败不抛异常（避免掩盖真正的错误）。"""
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _commit(tmp_path, dst_path):
    """把临时文件原子替换成目标文件；替换失败时清理临时文件并抛错。"""
    try:
        os.replace(tmp_path, dst_path)
    except OSError as e:
        _safe_remove(tmp_path)
        raise RuntimeError(f"brotli 解压结果写入失败：{e}")


def brotli_decompress(src_path, dst_path, emit=None):
    """把 .br 文件解压到目标文件。
    src_path / dst_path：绝对或相对路径。
    emit(msg)：日志回调（默认 print）。
    失败抛出 BrotliUnavailable / 子进程错误。
    """
    if emit is None:
        emit = print
    _probe()
    if _BACKEND_NAME == 'none':
        raise BrotliUnavailable(
            "未找到可用的 brotli 解码后端：工具已内置 Windows brotli.exe（bin/win/x86_64）"
            "与 Linux x86_64/arm64 brotli（bin/linux/<架构>），以及 Python 库（porttool/vendor/_vendor_brotli/，cp312-315）；"
            "请确认这些文件未被删除或损坏。Linux 也可另行 apt/dnf install brotli 或 pip install brotli 作为后备。"
            "（仅 Android 9+ 固件的 new.dat.br 需要，老固件不受影响）")
    os.makedirs(os.path.dirname(os.path.abspath(dst_path)) or '.', exist_ok=True)
    # #46-3：先写临时文件、校验完整后再原子替换目标文件。解压被超时或强制中断（被杀）时，
    #        目标路径不会留下半截产物——否则下次运行会被 oppo_decrypt 当成"已解压"直接跳过。
    tmp_path = dst_path + '.part'
    for _stale in (tmp_path, dst_path):
        _safe_remove(_stale)
    if _BIN:
        if _BACKEND_NAME == 'bundle-cmd':
            emit("【解压】使用工具自带 brotli 命令解压 %s ..." % os.path.basename(src_path))
        else:
            emit(f"【解压】使用系统 brotli 命令解压 {os.path.basename(src_path)} ...")
        r = subprocess.run([_BIN, '-d', '-f', '-o', tmp_path, src_path],
                           capture_output=True, timeout=3600,
                           creationflags=_CREATE_NO_WINDOW)
        if r.returncode != 0:
            # 失败时清理可能残留的半截产物，避免后续流程当成有效 .new.dat
            _safe_remove(tmp_path)
            raise RuntimeError(
                f"brotli 解压失败（exit {r.returncode}）："
                f"{r.stderr.decode('utf-8', errors='replace').strip()}")
        _commit(tmp_path, dst_path)
        return
    emit(f"【解压】使用内置/系统 brotli 库（{_BACKEND_NAME}）解压 {os.path.basename(src_path)} ...")
    # #94：流式解压（Decompressor.process 增量），避免 GB 级 .br 整文件读入内存
    decompressor = getattr(_MOD, 'Decompressor', None)
    if decompressor is None:
        # 罕见：库仅一次性 decompress、无流式 API → 回退整文件（保留可用性）。
        # 注意：一次性 API 无法判定流是否完整（无 is_finished），截断输入可能静默返回半截数据。
        try:
            with open(src_path, 'rb') as f:
                data = _MOD.decompress(f.read())
            with open(tmp_path, 'wb') as f:
                f.write(data)
        except Exception as e:
            _safe_remove(tmp_path)
            raise RuntimeError(f"brotli 库解压失败：{e}")
        _commit(tmp_path, dst_path)
        return
    try:
        d = decompressor()
        with open(src_path, 'rb') as fin, open(tmp_path, 'wb') as fout:
            while True:
                chunk = fin.read(1 << 20)
                if not chunk:
                    break
                fout.write(d.process(chunk))
        # 仅 brotlicffi 的 Decompressor 有 finish()；官方 brotli 库无（增量已输出完）
        finish = getattr(d, 'finish', None)
        if finish:
            tail = finish()
            if tail:
                with open(tmp_path, 'ab') as fout:
                    fout.write(tail)
        # #43-4：截断/损坏的 .br 流不会抛异常，只会静默产出半截数据（实测截断一半仅产出
        # 2.3% 内容且无报错），必须显式校验流是否完整结束；否则残缺 .new.dat 会被送进
        # sdat2img，并被上层误报为"解压完成"。
        is_finished = getattr(d, 'is_finished', None)
        if callable(is_finished) and not is_finished():
            raise RuntimeError("brotli 压缩流不完整（.br 被截断或损坏），已中止解压")
    except Exception as e:
        # 失败时清理半截产物，避免残留文件被后续流程当成有效 .new.dat
        _safe_remove(tmp_path)
        raise RuntimeError(f"brotli 库解压失败：{e}")
    _commit(tmp_path, dst_path)
