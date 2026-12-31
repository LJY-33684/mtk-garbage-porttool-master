# -*- coding: utf-8 -*-
"""作者与贡献者数据：README 解析、头像联网获取与本地缓存。

- 贡献者名单从仓库 README 的致谢区（``credits``）解析，启动时联网更新；
- 头像在每次启动时优先联网获取，成功后原子写入缓存；联网失败时回退缓存；
- 缓存位于用户配置目录下的 ``cache/``（与 ``settings.json`` 同级），
  升级覆盖程序目录不会影响缓存与设置；
- 联网与缓存均不可用时退回内置致谢名单与首字母占位头像。
"""
from __future__ import annotations

import base64
import json
import os
import re
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .settings_store import settings_file_path

AUTHOR_LOGIN = 'LJY-33684'
AUTHOR_PROFILE = 'https://github.com/LJY-33684'
AUTHOR_ROLE = '项目作者'
AUTHOR_GITEE_LOGIN = 'Q3368436451'

# 「协作 AI」栏目：模型名称、所属公司、官网与内置模型标识
AI_COLLABORATORS = (
    {'name': '豆包', 'company': '字节跳动',
     'url': 'https://www.doubao.com/', 'icon': 'ai_doubao.png'},
    {'name': 'DeepSeek', 'company': '深度求索',
     'url': 'https://www.deepseek.com/', 'icon': 'ai_deepseek.svg'},
    {'name': 'GLM', 'company': '智谱',
     'url': 'https://www.zhipuai.cn/', 'icon': 'ai_glm.svg'},
    {'name': 'MiniMax', 'company': '稀宇科技',
     'url': 'https://www.minimaxi.com/', 'icon': 'ai_minimax.svg'},
)

# Gitee raw 国内直连较快；GitHub raw 在当前网络可能被重置，使用 contents API 兜底
README_SOURCES = (
    ('Gitee', 'raw',
     'https://gitee.com/Q3368436451/mtk-garbage-porttool-master/raw/main/README.md'),
    ('GitHub', 'github_api',
     'https://api.github.com/repos/LJY-33684/mtk-garbage-porttool-master/contents/README.md'),
)

_UA = 'MTK-PortTool'
_MAX_AVATAR_BYTES = 2 * 1024 * 1024

# 离线且无缓存时的兜底名单（与仓库 README「项目致谢」保持一致）
BUILTIN_CONTRIBUTORS = (
    ('affggh', '原作者'),
    ('ColdWindScholar', '原始项目作者 · OPPO 解密参考'),
    ('Xxinn034', '恢复模式移植参考'),
    ('justistab3-bot', 'LK 去警告工具'),
    ('KoCleo', '移植包资源与实机测试'),
)

_README_LINK_RE = re.compile(
    r'https?://(?:www\.)?github\.com/([A-Za-z0-9][A-Za-z0-9_.-]{0,38})',
    re.IGNORECASE,
)
_LOGIN_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,38}$')
_EXCLUDED_GITHUB_PATHS = {
    'about', 'apps', 'features', 'login', 'marketplace', 'notifications',
    'orgs', 'pricing', 'security', 'settings', 'signup', 'site', 'sponsors',
    'topics', 'user-attachments',
}


def _cache_root():
    override = os.environ.get('MTK_PORTTOOL_CACHE_DIR', '').strip()
    if override:
        return Path(override).expanduser()
    return settings_file_path().parent / 'cache'


def contributors_cache_path():
    return _cache_root() / 'contributors.json'


def avatar_cache_dir():
    return _cache_root() / 'avatars'


def avatar_cache_path(login):
    safe = re.sub(r'[^A-Za-z0-9_.-]+', '_', str(login or 'unknown'))
    return avatar_cache_dir() / (safe + '.img')


def _profile_url(login):
    return 'https://github.com/%s' % login


def _make_person(login, role='', avatar=None, avatar_state='missing', is_author=False):
    return {
        'login': login,
        'role': role or ('项目作者' if is_author else '贡献者'),
        'profile': _profile_url(login),
        'avatar': avatar,
        'avatar_state': avatar_state,
        'is_author': bool(is_author),
    }


def _builtin_contributors():
    return [
        {'login': login, 'role': role, 'profile': _profile_url(login)}
        for login, role in BUILTIN_CONTRIBUTORS
    ]


# ---------------------------------------------------------------------------
# README 获取与解析
# ---------------------------------------------------------------------------
def fetch_readme(timeout=8):
    """按 Gitee raw → GitHub contents API 顺序拉取 README；返回 dict。"""
    errors = []
    for name, kind, url in README_SOURCES:
        try:
            headers = {'User-Agent': _UA}
            if kind == 'github_api':
                headers['Accept'] = 'application/vnd.github+json'
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            if kind == 'github_api':
                payload = json.loads(raw.decode('utf-8'))
                content = payload.get('content') if isinstance(payload, dict) else None
                if not content:
                    raise ValueError('GitHub contents API 未返回 README 内容')
                text = base64.b64decode(content).decode('utf-8-sig')
            else:
                text = raw.decode('utf-8-sig')
            if not text.strip():
                raise ValueError('README 内容为空')
            return {'source': name, 'text': text, 'error': ''}
        except Exception as exc:  # noqa: BLE001
            errors.append('%s: %s' % (name, exc))
    return {'source': None, 'text': '', 'error': '；'.join(errors) or '没有可用的 README 地址'}


def _role_for_line(line):
    """从 README 致谢区的单行文字中提取贡献说明，按出现顺序去重。"""
    low = line.lower()
    roles = []
    if '原作者' in line or 'original author' in low:
        roles.append('原作者')
    if 'forked from' in low or '最初源自' in line or '原始项目作者' in line:
        roles.append('原始项目作者')
    if '恢复模式' in line or 'recovery-only porting' in low:
        roles.append('恢复模式移植参考')
    if 'lk 去警告' in low or 'lk去警告' in low or 'lk warning' in low:
        roles.append('LK 去警告工具')
    if 'tik' in low or 'oppo 固件解密' in line or 'oppo firmware decryption' in low:
        roles.append('OPPO 解密参考')
    if '移植包资源' in line or '实机测试' in line or 'on-device testing' in low:
        roles.append('移植包资源与实机测试')
    return list(dict.fromkeys(roles))


def _credits_section(text):
    m = re.search(
        r'<a\s+name=["\']?credits["\']?\s*>\s*</a>(.*?)'
        r'<a\s+name=["\']?features["\']?\s*>\s*</a>',
        text, re.S | re.IGNORECASE)
    if m:
        return m.group(1)
    # 没有锚点时在常见「致谢 / Credits」标题附近截取一段兜底
    m = re.search(
        r'(?im)^#{1,6}[^\n]*(?:感谢|致谢|credits|contributors?)[^\n]*$', text)
    if m:
        rest = text[m.start():]
        nxt = re.search(r'(?m)^##\s+', rest[m.end() - m.start():])
        if nxt:
            return rest[:m.end() - m.start() + nxt.start()]
        return rest[:6000]
    return ''


def parse_readme_contributors(text):
    """解析 README 致谢区中的 GitHub 用户链接，返回 ``[{'login', 'role', 'profile'}]``。

    - 排除项目作者本人及 GitHub 功能路径；
    - 按链接出现顺序去重；
    - 角色说明取自对应行的致谢文字（同一用户出现多行时合并）。
    """
    section = _credits_section(text or '')
    if not section:
        return []
    order = []
    records = {}
    for line in section.splitlines():
        found = []
        for m in _README_LINK_RE.finditer(line):
            login = m.group(1)
            if login.lower().endswith('.git'):
                login = login[:-4]
            low = login.lower()
            if (not _LOGIN_RE.match(login) or low in _EXCLUDED_GITHUB_PATHS
                    or low == AUTHOR_LOGIN.lower()):
                continue
            if low not in records:
                records[low] = {'login': login, 'roles': []}
                order.append(low)
            if low not in found:
                found.append(low)
        if found:
            roles = _role_for_line(line)
            if roles:
                for low in found:
                    target = records[low]['roles']
                    for role in roles:
                        if role not in target:
                            target.append(role)
    result = []
    for low in order:
        rec = records[low]
        result.append({
            'login': rec['login'],
            'role': ' · '.join(rec['roles']) or '贡献者',
            'profile': _profile_url(rec['login']),
        })
    return result


# ---------------------------------------------------------------------------
# 缓存读写
# ---------------------------------------------------------------------------
def _atomic_write_bytes(path, data):
    tmp_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix='.' + path.name + '.', suffix='.tmp', dir=str(path.parent))
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(tmp_path, path)
        tmp_path = None
        return True
    except Exception:  # noqa: BLE001
        try:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        return False


def save_cached_contributors(contributors, source=''):
    path = contributors_cache_path()
    payload = {
        'version': 1,
        'source': source,
        'updated_at': int(time.time()),
        'contributors': [
            {'login': item['login'], 'role': item.get('role', '贡献者')}
            for item in contributors
        ],
    }
    try:
        text = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    except Exception:  # noqa: BLE001
        return False
    return _atomic_write_bytes(path, text.encode('utf-8'))


def load_cached_contributors():
    """读取本地缓存的贡献者名单，返回 ``(contributors, source, updated_at)``。"""
    path = contributors_cache_path()
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(raw, dict):
            return [], '', 0
        items = raw.get('contributors')
        if not isinstance(items, list):
            return [], '', 0
        result = []
        seen = set()
        for item in items:
            if not isinstance(item, dict):
                continue
            login = str(item.get('login', '')).strip()
            if not _LOGIN_RE.match(login) or login.lower() in seen:
                continue
            if login.lower() == AUTHOR_LOGIN.lower():
                continue
            seen.add(login.lower())
            role = str(item.get('role', '') or '贡献者')
            result.append({
                'login': login,
                'role': role,
                'profile': _profile_url(login),
            })
        try:
            updated_at = float(raw.get('updated_at') or 0)
        except (TypeError, ValueError):
            updated_at = 0
        return result, str(raw.get('source') or ''), updated_at
    except Exception:  # noqa: BLE001
        return [], '', 0


# ---------------------------------------------------------------------------
# 头像联网获取与缓存
# ---------------------------------------------------------------------------
def avatar_urls_for(login):
    urls = [
        'https://github.com/%s.png?size=256' % login,
        'https://avatars.githubusercontent.com/%s?size=256' % login,
    ]
    if str(login).lower() == AUTHOR_LOGIN.lower():
        urls.append('https://gitee.com/%s.png' % AUTHOR_GITEE_LOGIN)
    return urls


def _is_image_bytes(data):
    if not data:
        return False
    return (
        data.startswith(b'\x89PNG\r\n\x1a\n')
        or data.startswith(b'\xff\xd8\xff')
        or data.startswith(b'GIF8')
        or (len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'WEBP')
    )


def _read_cached_avatar(login):
    path = avatar_cache_path(login)
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) > _MAX_AVATAR_BYTES or not _is_image_bytes(data):
        return None
    return data


def fetch_avatar(login, timeout=6, use_network=True):
    """优先联网获取头像并写入缓存；失败时读取缓存，返回 ``(bytes|None, state)``。"""
    cached = _read_cached_avatar(login)
    if use_network:
        for url in avatar_urls_for(login):
            try:
                req = urllib.request.Request(url, headers={
                    'User-Agent': _UA, 'Accept': 'image/*,*/*;q=0.8'})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = resp.read(_MAX_AVATAR_BYTES + 1)
                if len(data) > _MAX_AVATAR_BYTES:
                    raise ValueError('头像文件过大')
                if not _is_image_bytes(data):
                    raise ValueError('返回内容不是图片')
                _atomic_write_bytes(avatar_cache_path(login), data)
                return data, 'network'
            except Exception:  # noqa: BLE001
                continue
    if cached is not None:
        return cached, 'cache'
    return None, 'missing'


def load_cached_snapshot():
    """同步读取本地缓存，用于启动瞬间/弹窗打开时的即时展示（不访问网络）。"""
    return load_contributor_data(use_network=False)


def load_contributor_data(use_network=True, timeout=8):
    """组装作者与贡献者数据（含头像字节）。

    ``use_network=True`` 时每次启动都会优先联网更新 README 名单与头像，
    成功即写入缓存；任何一步失败都会回退到上次缓存，再退回内置名单/占位头像。
    ``use_network=False`` 仅读缓存，不发起任何网络请求。
    """
    cached_list, cached_source, cached_at = load_cached_contributors()
    contributors = cached_list
    source = 'cache' if cached_list else 'builtin'
    readme_online = False
    readme_error = ''
    updated_at = cached_at

    if use_network:
        fetched = fetch_readme(timeout=timeout)
        parsed = parse_readme_contributors(fetched['text']) if fetched['text'] else []
        if parsed:
            contributors = parsed
            source = fetched['source']
            readme_online = True
            updated_at = time.time()
            save_cached_contributors(contributors, source)
        else:
            readme_error = fetched['error'] or 'README 中未解析到贡献者'
            if cached_list:
                contributors = cached_list
                source = 'cache'
            else:
                contributors = _builtin_contributors()
                source = 'builtin'
    elif not contributors:
        contributors = _builtin_contributors()
        source = 'builtin'

    author = {'login': AUTHOR_LOGIN, 'role': AUTHOR_ROLE,
              'profile': AUTHOR_PROFILE}

    def _read(person, is_author=False):
        login = person['login']
        if use_network:
            data, state = fetch_avatar(login, timeout=min(timeout, 8), use_network=True)
        else:
            data = _read_cached_avatar(login)
            state = 'cache' if data is not None else 'missing'
        return _make_person(
            login, person.get('role', ''), avatar=data,
            avatar_state=state, is_author=is_author)

    people = [author] + list(contributors)
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(people)))) as pool:
        futures = [pool.submit(_read, p, i == 0) for i, p in enumerate(people)]
        results = [fut.result() for fut in futures]

    return {
        'author': results[0],
        'contributors': results[1:],
        'source': source,
        'readme_online': readme_online,
        'readme_error': readme_error,
        'updated_at': updated_at,
        'cache_time': cached_at,
        'pending': False,
    }