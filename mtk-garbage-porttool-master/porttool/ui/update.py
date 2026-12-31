# update.py — 更新检查功能模块（网络请求、版本解析、内容拉取、markdown 渲染）
# 由 tk_ui.py / Qt UI 调用，界面层只负责窗口与交互
import urllib.request
import json
import base64
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
import webbrowser
import zipfile
from concurrent.futures import ThreadPoolExecutor
from html import escape as _html_escape
from pathlib import Path

# 兼容旧 Tk 代码里的 END 字面量（Tk Text 的 END 本身就是字符串 'end'）
END = 'end'

# 更新源配置
UPDATE_SOURCES = {
    'GitHub': {
        'raw': 'https://raw.githubusercontent.com/LJY-33684/mtk-garbage-porttool-master/main/latest_version.txt',
        'api': 'https://api.github.com/repos/LJY-33684/mtk-garbage-porttool-master/releases/tags/{tag}',
        'contents_api': 'https://api.github.com/repos/LJY-33684/mtk-garbage-porttool-master/contents/latest_version.txt',
        'url_key': 'update_url_1',
    },
    'Gitee': {
        'raw': 'https://gitee.com/Q3368436451/mtk-garbage-porttool-master/raw/main/latest_version.txt',
        'api': 'https://gitee.com/api/v5/repos/Q3368436451/mtk-garbage-porttool-master/releases/tags/{tag}',
        'url_key': 'update_url_2',
    },
}
AUTO_SOURCE = '自动检测'
UPDATE_SOURCE_CHOICES = (AUTO_SOURCE, 'GitHub', 'Gitee')
NOTICE_URLS = {
    'GitHub': 'https://raw.githubusercontent.com/LJY-33684/mtk-garbage-porttool-master/main/notice.md',
    'Gitee': 'https://gitee.com/Q3368436451/mtk-garbage-porttool-master/raw/main/notice.md',
}
UPDATE_TIMEOUT = 30  # 秒
_UA = "MTK-PortTool"


def parse_version(value):
    """把 1.3.7.005 / v1.3-beta6p1 等版本串转成可比较的数字元组。"""
    if not value:
        return ()
    return tuple(int(x) for x in re.findall(r'\d+', str(value)))


def compare_versions(left, right):
    """返回 -1 / 0 / 1；缺位按 0 补齐，无法解析时返回 None。"""
    a, b = parse_version(left), parse_version(right)
    if not a or not b:
        return None
    width = max(len(a), len(b))
    a = a + (0,) * (width - len(a))
    b = b + (0,) * (width - len(b))
    return (a > b) - (a < b)


def version_status(remote, local):
    """返回 newer / same / older / unknown。"""
    cmp_result = compare_versions(remote, local)
    if cmp_result is None:
        return 'unknown'
    return {1: 'newer', 0: 'same', -1: 'older'}[cmp_result]


class UpdateResult:
    """更新检查结果对象（线程安全，只读数据）"""
    __slots__ = ('ok', 'tag', 'body', 'download_url', 'sha256', 'reason', 'source', 'note')

    def __init__(self, ok=False, tag=None, body='', download_url=None, sha256=None,
                 reason='', source=None, note=''):
        self.ok = ok
        self.tag = tag
        self.body = body
        self.download_url = download_url
        self.sha256 = sha256
        self.reason = reason
        self.source = source
        self.note = note


class NoticeResult:
    """公告拉取结果对象。"""
    __slots__ = ('ok', 'text', 'source', 'reason')

    def __init__(self, ok=False, text='', source=None, reason=''):
        self.ok = ok
        self.text = text
        self.source = source
        self.reason = reason


def _error_reason(exc):
    """把网络/解析异常转成界面友好的中文原因。"""
    text = str(exc)
    if text in ('版本信息格式错误',):
        return text
    low = text.lower()
    if 'timed out' in low or 'timeout' in low:
        return '网络超时'
    return '网络错误: %s' % text


def _parse_latest_text(raw):
    """解析 latest_version.txt，返回 (tag, urls, sha256)。"""
    tag = None
    sha256 = None
    all_urls = {}
    for line in raw.splitlines():
        line = line.strip()
        m = re.match(r'latest_version\s*=\s*(.+?)\s*$', line)
        if m:
            tag = m.group(1).strip().strip('"').strip("'")
        m = re.match(r'(update_url(?:_\d+)?)\s*=\s*(.+?)\s*$', line)
        if m:
            all_urls[m.group(1)] = m.group(2).strip().strip('"').strip("'")
        m = re.match(r'update_sha256\s*=\s*(.+?)\s*$', line)
        if m:
            sha256 = m.group(1).strip().strip('"').strip("'").lower()
    return tag, all_urls, sha256


def _localize_reason(text):
    """将单个错误原因按当前界面语言渲染，避免复合原因拼接后漏翻。"""
    try:
        from .. import translator
        return translator.translate_text(str(text))
    except Exception:
        return str(text)


def _fetch_latest_meta(source, timeout=UPDATE_TIMEOUT):
    """请求指定源的 latest_version.txt 并返回解析后的元数据。"""
    src_cfg = UPDATE_SOURCES[source]
    # GitHub 优先用 contents API（无 CDN 缓存，修改后立即可见），失败降级 raw
    raw = None
    if source == 'GitHub' and 'contents_api' in src_cfg:
        try:
            req_c = urllib.request.Request(src_cfg['contents_api'], headers={
                "User-Agent": _UA, "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req_c, timeout=timeout) as resp_c:
                file_data = json.loads(resp_c.read().decode("utf-8"))
                raw = base64.b64decode(file_data['content']).decode("utf-8-sig")
        except Exception:
            raw = None
    if raw is None:
        req = urllib.request.Request(src_cfg['raw'], headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8-sig")
    tag, all_urls, sha256 = _parse_latest_text(raw)
    if not tag:
        raise ValueError('版本信息格式错误')
    return {'source': source, 'tag': tag, 'urls': all_urls, 'sha256': sha256}


def _result_from_meta(source, meta, timeout=UPDATE_TIMEOUT):
    """按选定的更新源组装 UpdateResult（附带该源的发行版说明）。"""
    src_cfg = UPDATE_SOURCES[source]
    # 选择对应源的下载链接
    download_url = meta['urls'].get(src_cfg['url_key']) or meta['urls'].get('update_url')
    # 获取更新内容：直接走 releases API（#73：不依赖仓库内 update_notes/ 目录）
    body = fetch_release_body(src_cfg, meta['tag'], timeout)
    return UpdateResult(
        ok=True,
        tag=meta['tag'],
        body=body,
        download_url=download_url,
        sha256=meta['sha256'],
        source=source,
    )


def fetch_auto_update_info(timeout=UPDATE_TIMEOUT):
    """自动检测更新：同时查询 GitHub / Gitee，选择版本更高的仓库。

    规则：
    - 两端版本相同：默认使用 Gitee 下载；
    - 某端版本更高：使用版本更高的仓库；
    - 只有一端可用：使用可用的一端；
    - 两端都失败：返回 ok=False，并在 reason 中分别说明原因。
    """
    result = UpdateResult()
    metas = {}
    errors = {}

    def _one(src):
        try:
            return src, _fetch_latest_meta(src, timeout), None
        except Exception as exc:  # noqa: BLE001
            return src, None, exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_one, s) for s in ('GitHub', 'Gitee')]
        for fut in futures:
            src, meta, err = fut.result()
            if meta is not None:
                metas[src] = meta
            else:
                errors[src] = _error_reason(err)

    if not metas:
        result.reason = 'GitHub: %s; Gitee: %s' % (
            _localize_reason(errors.get('GitHub', '不可用')),
            _localize_reason(errors.get('Gitee', '不可用')))
        return result

    if len(metas) == 2:
        gh_tag = metas['GitHub']['tag']
        gitee_tag = metas['Gitee']['tag']
        cmp_result = compare_versions(gitee_tag, gh_tag)
        if cmp_result is None:
            chosen = 'Gitee'
            note = '自动检测：版本无法比较，默认使用 Gitee'
        elif cmp_result > 0:
            chosen = 'Gitee'
            note = '自动检测：Gitee 版本更高（%s > %s）' % (gitee_tag, gh_tag)
        elif cmp_result < 0:
            chosen = 'GitHub'
            note = '自动检测：GitHub 版本更高（%s > %s）' % (gh_tag, gitee_tag)
        else:
            chosen = 'Gitee'
            note = '自动检测：两端版本相同（%s），默认使用 Gitee' % gitee_tag
    else:
        chosen = next(iter(metas))
        other = 'GitHub' if chosen == 'Gitee' else 'Gitee'
        note = '自动检测：%s 不可用（%s），使用 %s' % (
            other, errors.get(other, '不可用'), chosen)

    try:
        chosen_result = _result_from_meta(chosen, metas[chosen], timeout)
    except Exception as exc:  # noqa: BLE001
        result.reason = _error_reason(exc)
        return result
    chosen_result.note = note

    # 两端版本相同时，若所选源取不到 release 说明，可尝试另一源补齐说明文本
    fail_marker = '更新内容获取失败，请前往下载页面查看详情。'
    if len(metas) == 2 and fail_marker in chosen_result.body:
        other = 'GitHub' if chosen == 'Gitee' else 'Gitee'
        if compare_versions(metas[chosen]['tag'], metas[other]['tag']) == 0:
            alt_body = fetch_release_body(UPDATE_SOURCES[other], metas[other]['tag'], timeout)
            if fail_marker not in alt_body:
                chosen_result.body = alt_body
    return chosen_result


def fetch_update_info(source, timeout=UPDATE_TIMEOUT):
    """线程安全：请求对应源 latest_version.txt + 更新内容（markdown）。

    source 取 '自动检测' 时同时查询 GitHub / Gitee 并按规则自动选择。
    返回 UpdateResult：
      ok=True  时 tag/body/download_url 有效，source 为实际选用的仓库；
      ok=False 时 reason 为失败原因。
    """
    if source in (AUTO_SOURCE, 'auto', 'Auto'):
        return fetch_auto_update_info(timeout)
    src_name = source if source in UPDATE_SOURCES else 'GitHub'
    result = UpdateResult()
    try:
        meta = _fetch_latest_meta(src_name, timeout)
        result = _result_from_meta(src_name, meta, timeout)
        result.source = src_name
    except Exception as exc:  # noqa: BLE001
        result.reason = _error_reason(exc)
    return result


def fetch_notice(source=AUTO_SOURCE, timeout=UPDATE_TIMEOUT):
    """拉取仓库 notice.md 公告；自动检测时按 Gitee -> GitHub 回退。"""
    if source in (AUTO_SOURCE, 'auto', 'Auto'):
        order = ('Gitee', 'GitHub')
    else:
        order = (source,) if source in NOTICE_URLS else ('Gitee', 'GitHub')
    errors = []
    for name in order:
        url = NOTICE_URLS.get(name)
        if not url:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode('utf-8-sig')
            return NoticeResult(ok=True, text=text, source=name)
        except Exception as exc:  # noqa: BLE001
            errors.append('%s: %s' % (name, _localize_reason(_error_reason(exc))))
    return NoticeResult(
        ok=False, reason='; '.join(errors) or _localize_reason('未配置公告地址'))


def fetch_release_body(src_cfg, tag, timeout=UPDATE_TIMEOUT):
    """获取更新内容（markdown）：直接走 releases API（#73：已移除 notes_api 尝试，更新内容完全来自发行版描述）"""
    body = ""
    try:
        api_url = src_cfg['api'].format(tag=tag)
        req2 = urllib.request.Request(api_url, headers={"User-Agent": _UA, "Accept": "application/json"})
        with urllib.request.urlopen(req2, timeout=timeout) as resp2:
            release_data = json.loads(resp2.read().decode("utf-8"))
            body = release_data.get("body", "") or ""
    except Exception:
        pass
    if not body:
        body = f"## {tag}\n\n更新内容获取失败，请前往下载页面查看详情。"
    return body


def download_update(url, dest_path, progress=None, timeout=180, expected_sha256=None):
    """下载更新 zip 到 dest_path；progress(got, total) 用于 UI 进度回调。

    只接受 http/https，限制最大 300 MiB；下载时同步计算 SHA256，若远端
    latest_version.txt 带 update_sha256 则必须一致，否则删除下载文件并报错。
    """
    if not url or not str(url).lower().startswith(("http://", "https://")):
        raise ValueError("更新地址不是有效的 http/https 链接")
    expected_sha256 = (expected_sha256 or "").strip().lower() or None
    if expected_sha256 is not None and not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ValueError("更新包 SHA256 格式不合法")
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(str(url), headers={"User-Agent": _UA})
    digest = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        if total > 300 * 1024 * 1024:
            raise ValueError(f"更新包过大（{total / (1024 ** 2):.1f} MiB），已拒绝下载")
        got = 0
        with open(dest_path, "wb") as f:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                got += len(chunk)
                if got > 300 * 1024 * 1024:
                    raise ValueError("更新包超过 300 MiB，已中止下载")
                f.write(chunk)
                digest.update(chunk)
                if progress:
                    progress(got, total)
    if total and got != total:
        try:
            dest_path.unlink()
        except OSError:
            pass
        raise IOError(f"更新包不完整：应为 {total} 字节，实际 {got} 字节")
    actual_sha256 = digest.hexdigest()
    if expected_sha256 and actual_sha256 != expected_sha256:
        try:
            dest_path.unlink()
        except OSError:
            pass
        raise ValueError(
            f"更新包 SHA256 不匹配：期望 {expected_sha256}，实际 {actual_sha256}"
        )
    return str(dest_path)


def verify_update_sha256(zip_path, expected_sha256):
    """独立校验已下载更新包的 SHA256，返回实际值。

    期望值来自下载源自己的 latest_version.txt（update_sha256）：从 Gitee
    下载就与 Gitee 提供的值比较，从 GitHub 下载就与 GitHub 提供的值比较。
    缺少或格式不合法的期望值视为校验失败，避免静默跳过校验。
    """
    expected = (expected_sha256 or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("更新源未提供有效的 SHA256 校验值")
    digest = hashlib.sha256()
    with open(zip_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    actual = digest.hexdigest()
    if actual != expected:
        raise ValueError(
            f"更新包 SHA256 不匹配：期望 {expected}，实际 {actual}"
        )
    return actual


def stage_update(zip_path):
    """校验并解压更新包到临时目录，返回解压后的 mtk-garbage-porttool-master 根目录。

    安全约束：拒绝绝对路径、.. 路径穿越和非预期顶层目录；必须包含 main.py、
    porttool/core/utils.py 和 run.bat，避免把损坏包/错包覆盖到程序目录。
    （兼容旧版更新包：也接受 ``porttool/utils.py`` 作为存在标记。）
    """
    zip_path = Path(zip_path)
    if not zip_path.is_file():
        raise FileNotFoundError("更新包不存在")
    stage_root = Path(tempfile.mkdtemp(prefix="mtk_porttool_update_"))
    expected_prefix = "mtk-garbage-porttool-master/"
    try:
        with zipfile.ZipFile(zip_path) as z:
            bad = z.testzip()
            if bad:
                raise ValueError(f"更新包损坏：{bad}")
            for info in z.infolist():
                name = info.filename.replace("\\", "/")
                if not name or name.endswith("/"):
                    continue
                if name.startswith("/") or ".." in Path(name).parts:
                    raise ValueError(f"更新包含非法路径：{name}")
                if not name.startswith(expected_prefix):
                    raise ValueError(f"更新包顶层目录不符合预期：{name}")
                rel = name[len(expected_prefix):]
                target = stage_root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                mode = (info.external_attr >> 16) & 0o777
                if rel in ("run.sh", "cnfix.sh") or rel.startswith("bin/linux/"):
                    # 兼容旧包/DOS 属性包：Linux 启动脚本与随包二进制必须有执行位
                    mode = (mode or 0o755) | 0o111
                if mode:
                    try:
                        os.chmod(target, mode)
                    except OSError:
                        pass
    except Exception:
        shutil.rmtree(stage_root, ignore_errors=True)
        raise

    app_root = stage_root
    for required in ("main.py", "run.bat"):
        if not (app_root / required).is_file():
            shutil.rmtree(stage_root, ignore_errors=True)
            raise ValueError(f"更新包缺少必要文件：{required}")
    if not (app_root / "porttool/core/utils.py").is_file() and not (app_root / "porttool/utils.py").is_file():
        shutil.rmtree(stage_root, ignore_errors=True)
        raise ValueError("更新包缺少必要文件：porttool/core/utils.py")
    return str(app_root)


UPDATE_BACKUP_IGNORE = (
    "out",
    "tmp",
    "ramdisk",
    "kernel",
    "bootinfo",
    "__pycache__",
    ".git",
    "*.log",
)

# 备份完整性标记放在备份目录旁边，而不是目录内部：这样回滚时不会把标记
# 复制回程序目录，也不会把上一次的旧标记误当成新备份完成的证据。
UPDATE_BACKUP_MARKER_SUFFIX = ".complete"
UPDATE_BACKUP_MARKER_CONTENT = "mtk-porttool-backup-v1\n"


def _update_backup_marker(backup_root):
    return Path(str(backup_root) + UPDATE_BACKUP_MARKER_SUFFIX)


def _force_rmtree(path):
    """尽量彻底删除目录：遇到只读/属性异常文件时先清属性再重试。

    返回 True 表示目录已不存在。旧实现用 ``rmtree(ignore_errors=True)``，只读残留
    会让后续 ``copytree`` 抛 FileExistsError（#43-2），导致每次更新都在同一处失败。
    """
    def _onexc(func, target, _exc):
        try:
            os.chmod(target, 0o700)
        except OSError:
            pass
        try:
            func(target)
        except OSError:
            pass

    try:
        shutil.rmtree(path, onexc=_onexc)            # Python 3.12+
    except TypeError:
        try:
            shutil.rmtree(path, onerror=_onexc)      # Python 3.10 / 3.11
        except OSError:
            pass
    except OSError:
        pass
    return not os.path.exists(path)


def prepare_update_backup(app_root, backup_root):
    """备份程序目录，但跳过可再生成的运行时产物。

    旧实现用 ``robocopy /MIR`` 或 ``cp -a`` 备份整个根目录，用户解过包后
    ``out/`` 可能有几百 MB 到几 GB，更新前的备份会白白复制这些文件。
    这里用 ``shutil.copytree`` 统一两端的排除规则；``symlinks=True`` 保留
    Linux 包内已有的符号链接。

    备份完成后写一个同级 ``<backup>.complete`` 标记，供替换脚本判断备份
    是否完整。标记只在 ``copytree`` 成功返回后写入；复制中途失败时不会留下
    标记，脚本即使被误启动也会拒绝覆盖。

    返回**实际使用**的备份目录（Path）。旧备份删不干净（只读残留 / 被占用）时
    改用带时间戳的新目录名，不再硬撞同一个路径（#43-2）。
    """
    app_root = Path(app_root)
    backup_root = Path(backup_root)
    marker = _update_backup_marker(backup_root)
    try:
        marker.unlink()
    except FileNotFoundError:
        pass
    if backup_root.exists() and not _force_rmtree(backup_root):
        backup_root = Path("%s.%s" % (backup_root, time.strftime("%Y%m%d-%H%M%S")))
        marker = _update_backup_marker(backup_root)
    shutil.copytree(
        app_root,
        backup_root,
        symlinks=True,
        ignore=shutil.ignore_patterns(*UPDATE_BACKUP_IGNORE),
    )
    marker.write_text(UPDATE_BACKUP_MARKER_CONTENT, encoding="utf-8")
    return backup_root


def discard_update_files(stage_root, zip_path=None):
    """用户放弃更新（或替换脚本没能启动）时，清理已下载的更新包与解压暂存目录。

    旧实现选“否”只恢复按钮，几十 MB 的更新包和解压目录会一直留在临时目录里，
    而提示文字却写着“保留已下载的更新包”，与实际不符（#45）。这里统一清理，
    清理失败不抛异常：它只负责释放空间，不能影响界面恢复可用。
    """
    if zip_path:
        try:
            if os.path.isfile(zip_path):
                os.remove(zip_path)
        except OSError:
            pass
    if stage_root:
        try:
            if os.path.isdir(stage_root):
                _force_rmtree(stage_root)
        except Exception:
            pass


def launch_update_installer(stage_root, zip_path=None, wait_pid=None):
    """生成并在后台启动替换脚本；调用方应立即退出程序。

    替换前先把当前程序目录备份到同级 ``<app>.backup``；复制失败时
    用备份回滚，避免“新 .py + 旧 .pyd”的半覆盖状态。备份阶段已跳过
    ``out/`` 等运行时产物；复制成功后再删除更新 zip 与解压暂存目录。

    wait_pid：当前进程 PID。给出时脚本轮询等待该进程真正退出（最长约 60 秒）
    后再覆盖，避免“更新已就绪”提示框还开着、程序仍在运行时就被 robocopy 覆盖
    （#40）；未给出时退回固定等待。失败时 Windows 端用记事本弹出错误日志，
    不再只有静默的 %TEMP% 日志。
    """
    app_root = Path(__file__).resolve().parent.parent.parent
    stage_root = Path(stage_root)
    backup_root = prepare_update_backup(app_root, Path(str(app_root) + ".backup"))
    zip_path = str(zip_path) if zip_path else ""
    if wait_pid:
        wait_block = (
            'set "WAITPID=%d"\n' % int(wait_pid)
            + 'set /a _tries=0\n'
            + ':waitloop\n'
            + '"%SystemRoot%\\System32\\tasklist.exe" /FI "PID eq %WAITPID%" 2>nul'
              ' | "%SystemRoot%\\System32\\find.exe" "%WAITPID%" >nul\n'
            + 'if errorlevel 1 goto waited\n'
            + 'set /a _tries+=1\n'
            + 'if %_tries% GEQ 60 goto waited\n'
            + '"%SystemRoot%\\System32\\ping.exe" -n 2 127.0.0.1 >nul\n'
            + 'goto waitloop\n'
            + ':waited\n'
            + '"%SystemRoot%\\System32\\ping.exe" -n 2 127.0.0.1 >nul\n'
        )
        sh_wait_block = (
            'WAITPID="%d"\n' % int(wait_pid)
            + 'i=0\n'
            + 'while [ "$i" -lt 60 ]; do\n'
            + '  if ! kill -0 "$WAITPID" 2>/dev/null; then break; fi\n'
            + '  # #46-2：旧进程已退出但未被父进程回收（僵尸）时 kill -0 仍返回成功，\n'
            + '  #        原本会白等满 60 秒；这里读 /proc/<pid>/stat 的状态字段，Z 视为已退出。\n'
            + '  if [ -r "/proc/$WAITPID/stat" ]; then\n'
            + '    _st=$(sed -e "s/^.*) //" "/proc/$WAITPID/stat" 2>/dev/null | cut -d" " -f1 || true)\n'
            + '    if [ "$_st" = "Z" ]; then break; fi\n'
            + '  fi\n'
            + '  sleep 1\n'
            + '  i=$((i+1))\n'
            + 'done\n'
            + 'sleep 1\n'
        )
    else:
        wait_block = '"%SystemRoot%\\System32\\ping.exe" -n 4 127.0.0.1 >nul\n'
        sh_wait_block = 'sleep 3\n'
    if os.name == "nt":
        script = Path(tempfile.gettempdir()) / "mtk_porttool_apply_update.bat"
        script.write_text(
            "@echo off\n"
            '"%SystemRoot%\\System32\\chcp.com" 65001 >nul 2>nul\n'
            f'set "SRC={stage_root}"\n'
            f'set "DST={app_root}"\n'
            f'set "BACKUP={backup_root}"\n'
            'set "BACKUP_MARKER=%BACKUP%.complete"\n'
            f'set "ZIP={zip_path}"\n'
            + wait_block +
            'if not exist "%BACKUP_MARKER%" (\n'
            '  echo [ERROR] backup incomplete before update > "%TEMP%\\mtk_porttool_update_error.log"\n'
            '  call :fail\n'
            '  exit /b 1\n'
            ')\n'
            'if not exist "%BACKUP%\\main.py" (\n'
            '  echo [ERROR] backup main.py missing before update > "%TEMP%\\mtk_porttool_update_error.log"\n'
            '  call :fail\n'
            '  exit /b 1\n'
            ')\n'
            'if exist "%DST%\\configs.json" copy /y "%DST%\\configs.json" "%DST%\\configs.json.bak" >nul\n'
            '"%SystemRoot%\\System32\\robocopy.exe" "%SRC%" "%DST%" /E /IS /IT /NFL /NDL /NJH /NJS /NP /R:2 /W:1 >nul\n'
            'if errorlevel 8 (\n'
            '  echo [ERROR] update copy failed, robocopy exit=%ERRORLEVEL% > "%TEMP%\\mtk_porttool_update_error.log"\n'
            '  "%SystemRoot%\\System32\\robocopy.exe" "%BACKUP%" "%DST%" /E /IS /IT /NFL /NDL /NJH /NJS /NP /R:2 /W:1 >nul\n'
            '  if errorlevel 8 (\n'
            '    echo [ERROR] rollback failed, backup kept at "%BACKUP%" >> "%TEMP%\\mtk_porttool_update_error.log"\n'
            '  ) else (\n'
            '    echo [INFO] rolled back to "%BACKUP%" >> "%TEMP%\\mtk_porttool_update_error.log"\n'
            '  )\n'
            '  call :fail\n'
            '  exit /b 1\n'
            ')\n'
            'if exist "%SRC%" rmdir /s /q "%SRC%"\n'
            'if exist "%ZIP%" del /f /q "%ZIP%"\n'
            'start "" cmd /c ""%DST%\\run.bat""\n'
            'exit /b 0\n'
            '\n'
            ':fail\n'
            'rem #40：失败不再静默——用记事本弹出错误日志，用户能立刻看到\n'
            'start "" notepad.exe "%TEMP%\\mtk_porttool_update_error.log"\n'
            'exit /b 0\n',
            encoding="utf-8",
            newline="\r\n",
        )
        cmd_exe = os.environ.get("ComSpec") or r"C:\Windows\System32\cmd.exe"
        # Windows 11 默认终端下，DETACHED_PROCESS 会让 cmd 无控制台，脚本里的
        # tasklist / find / ping 各自新建可见终端窗口；其中 find 在管道输入
        # 失效时会阻塞在控制台输入上，导致替换脚本卡死、更新永远不落地。
        # CREATE_NO_WINDOW 给整棵子进程树一个隐藏控制台，脚本可正常执行且不弹窗。
        subprocess.Popen(
            [cmd_exe, "/c", str(script)],
            cwd=str(app_root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
        )
    else:
        script = Path(tempfile.gettempdir()) / "mtk_porttool_apply_update.sh"
        zip_cleanup = f'rm -f "{zip_path}"' if zip_path else ':'
        script.write_text(
            "#!/bin/sh\n"
            "set -eu\n"
            'LOG="${TMPDIR:-/tmp}/mtk_porttool_update_error.log"\n'
            + sh_wait_block +
            f'BACKUP="{backup_root}"\n'
            f'APP="{app_root}"\n'
            f'STAGE="{stage_root}"\n'
            'if [ ! -f "$BACKUP.complete" ]; then\n'
            '  echo "[ERROR] backup incomplete before update" | tee -a "$LOG" >&2\n'
            '  exit 1\n'
            'fi\n'
            'if [ ! -f "$BACKUP/main.py" ]; then\n'
            '  echo "[ERROR] backup main.py missing before update" | tee -a "$LOG" >&2\n'
            '  exit 1\n'
            'fi\n'
            'if [ -f "$APP/configs.json" ]; then\n'
            '  cp -a "$APP/configs.json" "$APP/configs.json.bak"\n'
            'fi\n'
            'if ! cp -a "$STAGE"/. "$APP"/; then\n'
            '  echo "[ERROR] update copy failed; rolling back from $BACKUP" | tee -a "$LOG" >&2\n'
            '  cp -a "$BACKUP"/. "$APP"/ || echo "[ERROR] rollback failed; backup kept at $BACKUP" | tee -a "$LOG" >&2\n'
            '  exit 1\n'
            'fi\n'
            f'rm -rf "{stage_root}"\n'
            f'{zip_cleanup}\n'
            f'exec "{app_root}/run.sh"\n',
            encoding="utf-8",
        )
        script.chmod(0o755)
        subprocess.Popen(
            ["/bin/sh", str(script)],
            cwd=str(app_root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    return str(script)


_MD_DEFAULT_COLORS = {
    'heading': '#1F2937',
    'code_bg': '#EEF2F7',
    'code_text': '#B45309',
    'pre_bg': '#F1F5F9',
    'pre_text': '#334155',
    'hr': '#E2E8F0',
    'quote_border': '#B9C7DC',
    'quote_text': '#64748B',
    'link': '#3B78E7',
}


def _md_inline(text, colors=None):
    """把一行 markdown 行内语法转成 Qt 富文本可用的安全 HTML。"""
    c = colors or _MD_DEFAULT_COLORS
    s = _html_escape(text)
    # 链接（仅接受 http/https，避免 javascript: 等协议）
    s = re.sub(
        r'\[([^\]]+)\]\((https?://[^)\s]+)\)',
        r'<a href="\2" style="color:%s; text-decoration:none;">\1</a>' % c['link'],
        s,
    )
    # 粗体与行内代码
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(
        r'`([^`]+)`',
        lambda m: (
            '<span style="font-family:Consolas,monospace; background-color:%s; '
            'color:%s;">&nbsp;%s&nbsp;</span>' % (c['code_bg'], c['code_text'], m.group(1))
        ),
        s,
    )
    return s


def markdown_to_html(markdown_text, colors=None):
    """把公告/更新说明等简单 Markdown 转成 HTML 片段（供 Qt QTextBrowser 显示）。

    ``colors`` 为 None 时使用浅色默认值；Qt 界面传入当前主题的 ``theme.md_palette()``，
    确保深色模式下标题、行内代码、代码块、分隔线与引用块不再出现硬编码的白底/深字。
    """
    if not markdown_text:
        return ''
    c = colors or _MD_DEFAULT_COLORS
    out = []
    paragraph = []
    list_items = []
    list_tag = None
    in_code = False
    code_lines = []

    def flush_paragraph():
        if paragraph:
            out.append('<p style="margin:6px 0; line-height:150%%;">%s</p>' %
                       '<br>'.join(_md_inline(x, c) for x in paragraph))
            paragraph.clear()

    def flush_list():
        nonlocal list_tag
        if list_items and list_tag:
            out.append('<%s style="margin:4px 0 8px 18px; line-height:150%%;">%s</%s>' % (
                list_tag,
                ''.join('<li>%s</li>' % _md_inline(x, c) for x in list_items),
                list_tag,
            ))
        list_items.clear()
        list_tag = None

    for raw_line in markdown_text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        stripped = raw_line.strip()
        if stripped.startswith('```'):
            flush_paragraph()
            flush_list()
            if in_code:
                body = _html_escape('\n'.join(code_lines))
                out.append(
                    '<pre style="margin:6px 0; padding:8px 10px; background-color:%s; '
                    'color:%s; font-family:Consolas,monospace; font-size:9pt;">%s</pre>'
                    % (c['pre_bg'], c['pre_text'], body))
                code_lines.clear()
            in_code = not in_code
            continue
        if in_code:
            code_lines.append(raw_line)
            continue
        if not stripped:
            flush_paragraph()
            flush_list()
            continue
        m = re.match(r'^(#{1,4})\s+(.*)$', stripped)
        if m:
            flush_paragraph()
            flush_list()
            level = len(m.group(1))
            sizes = {1: '17pt', 2: '14.5pt', 3: '12pt', 4: '10.5pt'}
            out.append('<h%d style="margin:10px 0 5px 0; color:%s; font-size:%s;">%s</h%d>' % (
                level, c['heading'], sizes[level], _md_inline(m.group(2), c), level))
            continue
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', stripped):
            flush_paragraph()
            flush_list()
            out.append('<hr style="color:%s; height:1px;">' % c['hr'])
            continue
        m = re.match(r'^[-*+]\s+(.*)$', stripped)
        if m:
            flush_paragraph()
            if list_tag and list_tag != 'ul':
                flush_list()
            list_tag = 'ul'
            list_items.append(m.group(1))
            continue
        m = re.match(r'^\d+[.)]\s+(.*)$', stripped)
        if m:
            flush_paragraph()
            if list_tag and list_tag != 'ol':
                flush_list()
            list_tag = 'ol'
            list_items.append(m.group(1))
            continue
        if stripped.startswith('>'):
            flush_paragraph()
            flush_list()
            content = re.sub(r'^>\s?', '', stripped)
            out.append(
                '<p style="margin:5px 0; padding-left:10px; border-left:3px solid %s; '
                'color:%s;">%s</p>' % (c['quote_border'], c['quote_text'], _md_inline(content, c)))
            continue
        paragraph.append(stripped)

    flush_paragraph()
    flush_list()
    if in_code and code_lines:
        body = _html_escape('\n'.join(code_lines))
        out.append(
            '<pre style="margin:6px 0; padding:8px 10px; background-color:%s; '
            'color:%s; font-family:Consolas,monospace; font-size:9pt;">%s</pre>'
            % (c['pre_bg'], c['pre_text'], body))
    return ''.join(out)


def render_markdown(text_widget, markdown_text):
    """简单 markdown 渲染：标题、粗体、列表、代码块、链接"""
    # 配置 tag 样式
    text_widget.tag_configure('h1', font=('Microsoft YaHei', 16, 'bold'), spacing1=8, spacing3=4)
    text_widget.tag_configure('h2', font=('Microsoft YaHei', 14, 'bold'), spacing1=6, spacing3=3)
    text_widget.tag_configure('h3', font=('Microsoft YaHei', 12, 'bold'), spacing1=4, spacing3=2)
    text_widget.tag_configure('bold', font=('Microsoft YaHei', 10, 'bold'))
    text_widget.tag_configure('code', font=('Consolas', 9), background='#f0f0f0')
    text_widget.tag_configure('link', foreground='#0066cc', underline=True)
    text_widget.tag_configure('list', lmargin1=20, lmargin2=20)
    text_widget.tag_configure('blockquote', lmargin1=16, lmargin2=16, foreground='#888888')

    in_code_block = False
    for line in markdown_text.splitlines():
        stripped = line.strip()

        # 代码块
        if stripped.startswith('```'):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            text_widget.insert(END, line + '\n', 'code')
            continue

        # 标题（标题行也走内联解析，支持 [链接](url)、**粗体** 等行内格式）
        if stripped.startswith('### '):
            _insert_inline(text_widget, stripped[4:], style='h3')
            text_widget.insert(END, '\n', 'h3')
            continue
        if stripped.startswith('## '):
            _insert_inline(text_widget, stripped[3:], style='h2')
            text_widget.insert(END, '\n', 'h2')
            continue
        if stripped.startswith('# '):
            _insert_inline(text_widget, stripped[2:], style='h1')
            text_widget.insert(END, '\n', 'h1')
            continue

        # 列表项
        if re.match(r'^[-*]\s+', stripped):
            content = re.sub(r'^[-*]\s+', '', stripped)
            text_widget.insert(END, '• ', 'list')
            _insert_inline(text_widget, content)
            text_widget.insert(END, '\n')
            continue
        if re.match(r'^\d+\.\s+', stripped):
            content = re.sub(r'^\d+\.\s+', '', stripped)
            text_widget.insert(END, stripped.split('.')[0] + '. ', 'list')
            _insert_inline(text_widget, content)
            text_widget.insert(END, '\n')
            continue

        # 引用块（blockquote）
        if stripped.startswith('>'):
            content = re.sub(r'^>\s?', '', stripped)
            text_widget.insert(END, '  ', 'blockquote')
            _insert_inline(text_widget, content, style='blockquote')
            text_widget.insert(END, '\n')
            continue

        # 普通行（处理内联格式）
        if stripped:
            _insert_inline(text_widget, stripped)
        text_widget.insert(END, '\n')


def _insert_inline(text_widget, text, style=None):
    """处理行内 markdown：**粗体**、`代码`、[链接](url)
    style：可选标题样式名（h1/h2/h3），传入时普通文本与行内元素都继承该样式
    """
    # 用正则分割：**bold**、`code`、[link](url)
    pattern = r'(\*\*.+?\*\*|`.+?`|\[.+?\]\(.+?\))'
    parts = re.split(pattern, text)
    base = (style,) if style else ()
    for part in parts:
        if not part:
            continue
        if part.startswith('**') and part.endswith('**'):
            text_widget.insert(END, part[2:-2], base + ('bold',))
        elif part.startswith('`') and part.endswith('`'):
            text_widget.insert(END, part[1:-1], base + ('code',))
        elif part.startswith('[') and '](' in part:
            m = re.match(r'\[(.+?)\]\((.+?)\)', part)
            if m:
                label, url = m.group(1), m.group(2)
                tag_name = f"link_{id(url)}"
                # 同时打多个 tag：样式走 base+('link',)（蓝色下划线），link_{id} 负责独立可点击事件
                # （多个链接各自绑定，互不覆盖）
                text_widget.insert(END, label, base + ('link', tag_name))
                text_widget.tag_bind(tag_name, '<Button-1>', lambda e, u=url: webbrowser.open(u))
                # 悬停手型光标（tag 样式不支持 -cursor，用 Enter/Leave 事件模拟）
                text_widget.tag_bind(tag_name, '<Enter>', lambda e: text_widget.config(cursor='hand2'))
                text_widget.tag_bind(tag_name, '<Leave>', lambda e: text_widget.config(cursor=''))
            else:
                text_widget.insert(END, part, base)
        else:
            text_widget.insert(END, part, base)
