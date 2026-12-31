# -*- coding: utf-8 -*-
"""PyQt6 设置页：检查更新（自动检测源）、公告、关于与恢复默认。"""
from __future__ import annotations

import os
import tempfile
import threading
import time
from html import escape as html_escape
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
)
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.utils import tool_version
from ... import translator
from ..update import (
    AUTO_SOURCE,
    NoticeResult,
    UpdateResult,
    discard_update_files,
    download_update,
    fetch_notice,
    fetch_update_info,
    launch_update_installer,
    markdown_to_html,
    stage_update,
    verify_update_sha256,
    version_status,
)
from . import theme
from .contributors import AUTHOR_LOGIN, load_cached_snapshot, load_contributor_data
from .contributors_dialog import ContributorsDialog, ContributorsEntryCard
from .dialogs import confirm, show_error, show_info, show_warning
from .settings_store import SettingsStore
from .widgets import (
    Badge,
    Card,
    CheckRow,
    CollapsibleCard,
    MarkdownBrowser,
    PageHeader,
    SegmentedControl,
    SlidingStackedWidget,
    ThemedComboBox,
    divider,
    label,
    make_button,
)


_TAB_KEYS = ('update', 'notice', 'about')


class SettingsPage(QWidget):
    updateAvailable = pyqtSignal(str)
    defaultsRestored = pyqtSignal()
    languageChanged = pyqtSignal(str)
    # 侧栏更新按钮状态：hidden / available / downloading / verifying / waiting / installing
    installStateChanged = pyqtSignal(str, int)

    _updateFinished = pyqtSignal(object)
    _silentResult = pyqtSignal(object)
    _noticeFinished = pyqtSignal(object)
    _downloadProgress = pyqtSignal(int, int)
    _downloadStageReady = pyqtSignal(str, str)
    _downloadFailed = pyqtSignal(str)
    _contributorsLoaded = pyqtSignal(object)

    def __init__(self, store: SettingsStore, parent=None):
        super().__init__(parent)
        self.store = store
        self._loading_settings = False
        self._external_busy = False
        self._update_busy = False
        self._silent_auto_checked = False
        self._notice_busy = False
        self._notice_requested = False
        self._notice_loaded_once = False
        self._download_busy = False
        self._auto_install = False
        self._waiting_install = False
        self._pending_install = None  # (stage_root, zip_path)：已校验、等待任务结束后安装
        self._install_state = 'hidden'
        self._last_update_result = None
        self._update_status_tone = 'muted'
        self._notice_status_tone = 'muted'
        self._notice_status_text = '尚未加载公告'
        self._link_labels = []
        self._repo_logos = []
        self._fetch_lock = threading.Lock()
        self._contributors_entry = None
        self._contributor_dialog = None
        self._contributor_busy = False
        self._contributor_data = load_cached_snapshot()

        self._build_ui()

        self._updateFinished.connect(self._on_update_finished)
        self._silentResult.connect(self._on_silent_result)
        self._noticeFinished.connect(self._on_notice_finished)
        self._downloadProgress.connect(self._on_download_progress)
        self._downloadStageReady.connect(self._on_download_stage_ready)
        self._downloadFailed.connect(self._on_download_failed)
        self._contributorsLoaded.connect(self._on_contributors_loaded)
        # 启动时即联网刷新贡献者名单与头像（后台线程，不阻塞界面）
        QTimer.singleShot(0, self.refresh_contributors_async)

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------
    def _safe_emit(self, signal_name, *args):
        """后台线程安全发射信号：窗口因切换语言被重建/销毁后不抛 RuntimeError。"""
        try:
            getattr(self, signal_name).emit(*args)
        except RuntimeError:
            pass

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        header = PageHeader('设置', '管理界面语言、更新方式，查看仓库公告与关于信息。')
        header.add_right(Badge('v' + tool_version, 'info'))
        root.addWidget(header)

        self._header_narrow = None
        self._controls_grid = QGridLayout()
        self._controls_grid.setContentsMargins(0, 0, 0, 0)
        self._controls_grid.setHorizontalSpacing(10)
        self._controls_grid.setVerticalSpacing(10)
        self._controls_grid.setColumnStretch(1, 1)
        self.tab_segment = SegmentedControl(
            [('检查更新', 'update'), ('公告', 'notice'), ('关于', 'about')], current='update')
        self.tab_segment.setMinimumWidth(348)
        self.tab_segment.valueChanged.connect(self._on_tab_changed)
        self._theme_label = label('显示模式', 'FieldLabel')
        self.theme_segment = SegmentedControl(
            [('跟随系统', 'system'), ('深色模式', 'dark'), ('浅色模式', 'light')],
            current=self.store.get('theme_mode', 'system'))
        self.theme_segment.setMinimumWidth(324)
        self.theme_segment.valueChanged.connect(self._on_theme_mode_changed)
        self._apply_controls_layout(False)
        root.addLayout(self._controls_grid)

        self.stack = SlidingStackedWidget()
        self.stack.addWidget(self._build_update_page())
        self.stack.addWidget(self._build_notice_page())
        self.stack.addWidget(self._build_about_page())
        root.addWidget(self.stack, 1)

    def _apply_controls_layout(self, narrow):
        if self._header_narrow == narrow:
            return
        self._header_narrow = narrow
        for widget in (self.tab_segment, self._theme_label, self.theme_segment):
            self._controls_grid.removeWidget(widget)
        if narrow:
            # 窄窗口：标签页独占第一行，显示模式右对齐放第二行，避免与标签页重叠
            self._controls_grid.addWidget(
                self.tab_segment, 0, 0, 1, 4,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self._controls_grid.addWidget(
                self._theme_label, 1, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._controls_grid.addWidget(self.theme_segment, 1, 3)
        else:
            self._controls_grid.addWidget(
                self.tab_segment, 0, 0,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self._controls_grid.addWidget(
                self._theme_label, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._controls_grid.addWidget(self.theme_segment, 0, 3)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_controls_layout(self.width() < 820)

    def _build_update_page(self):
        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 8, 4)
        layout.setSpacing(14)

        # 通用设置
        settings_card = Card('通用设置', '界面语言、更新来源与启动时是否检查更新', icon_name='download')
        lang_row = QHBoxLayout()
        lang_row.setContentsMargins(0, 0, 0, 0)
        lang_row.setSpacing(10)
        lang_row.addWidget(label('界面语言', 'FieldLabel'))
        lang_row.addStretch(1)
        self.language_combo = ThemedComboBox()
        self.language_combo.setFixedWidth(240)
        self.language_combo.setToolTip('切换后界面与日志立即按所选语言显示，并自动保存')
        self._lang_codes = ['auto'] + translator.available_languages()
        self._populate_language_combo()
        self.language_combo.currentIndexChanged.connect(self._on_language_index_changed)
        lang_row.addWidget(self.language_combo)
        settings_card.body.addLayout(lang_row)
        settings_card.body.addWidget(label(
            '默认「跟随系统」：自动识别系统语言；也可手动指定一种语言。',
            'InfoText', wrap=True))
        settings_card.body.addWidget(divider())

        source_row = QHBoxLayout()
        source_row.setContentsMargins(0, 0, 0, 0)
        source_row.setSpacing(10)
        source_row.addWidget(label('更新源', 'FieldLabel'))
        source_row.addStretch(1)
        self.source_segment = SegmentedControl(
            [(AUTO_SOURCE, AUTO_SOURCE), ('GitHub', 'GitHub'), ('Gitee', 'Gitee')],
            current=self.store.get('update_source', AUTO_SOURCE))
        self.source_segment.setMinimumWidth(310)
        self.source_segment.valueChanged.connect(self._on_source_changed)
        source_row.addWidget(self.source_segment)
        settings_card.body.addLayout(source_row)
        settings_card.body.addWidget(label(
            '自动检测：同时查询 GitHub 与 Gitee 的最新版本；两端版本相同时默认使用 Gitee，'
            '某端版本更高时使用版本更高的一端。',
            'InfoText', wrap=True))
        settings_card.body.addWidget(divider())
        self.auto_check_row = CheckRow(
            '启动后自动检查更新',
            checked=bool(self.store.get('auto_check_update', True)),
            compact=True)
        self.auto_check_row.toggled.connect(self._on_auto_check_toggled)
        settings_card.body.addWidget(self.auto_check_row)
        settings_card.body.addWidget(label(
            '仅静默检查，不会自动下载或安装；发现新版本时会在侧栏“设置”上显示提示点。',
            'InfoText', wrap=True))
        settings_card.body.addWidget(divider())
        reset_row = QHBoxLayout()
        reset_row.setContentsMargins(0, 0, 0, 0)
        reset_row.setSpacing(10)
        reset_row.addWidget(label('将更新源、启动检查等恢复为默认值', 'InfoText'), 1)
        self.reset_btn = make_button('恢复默认设置', 'ghost-danger', icon_name='restore', icon_size=15)
        self.reset_btn.clicked.connect(self._reset_defaults)
        reset_row.addWidget(self.reset_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        settings_card.body.addLayout(reset_row)
        layout.addWidget(settings_card)

        # 检查更新
        check_card = Card('检查更新', '手动检查仓库最新版本与发行说明', icon_name='refresh')
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(8)
        self.check_btn = make_button('检查更新', 'primary', icon_name='refresh', icon_size=15)
        self.check_btn.setMinimumWidth(118)
        self.check_btn.clicked.connect(self._check_update)
        self.install_btn = make_button('下载并安装', icon_name='download', icon_size=15)
        self.install_btn.setMinimumWidth(120)
        self.install_btn.setVisible(False)
        self.install_btn.clicked.connect(lambda: self._start_self_update())
        self.open_dl_btn = make_button('前往下载', 'secondary', icon_name='external', icon_size=14)
        self.open_dl_btn.setMinimumWidth(104)
        self.open_dl_btn.setVisible(False)
        self.open_dl_btn.clicked.connect(self._open_download_page)
        actions.addWidget(self.check_btn)
        actions.addWidget(self.install_btn)
        actions.addWidget(self.open_dl_btn)
        actions.addStretch(1)
        check_card.body.addLayout(actions)

        self.update_status = label('尚未检查更新', 'InfoText', wrap=True)
        check_card.body.addWidget(self.update_status)

        self.update_progress = QProgressBar()
        self.update_progress.setRange(0, 100)
        self.update_progress.setValue(0)
        self.update_progress.setTextVisible(False)
        self.update_progress.setFixedHeight(8)
        self.update_progress.setStyleSheet(
            'QProgressBar { background: %s; border: none; border-radius: 4px; }'
            'QProgressBar::chunk { background: %s; border-radius: 4px; }'
            % (theme.PROGRESS_BG, theme.ACCENT))
        self.update_progress.setVisible(False)
        check_card.body.addWidget(self.update_progress)

        self.update_notes = MarkdownBrowser()
        self.update_notes.setMinimumHeight(140)
        self.update_notes.set_markdown(
            '当前版本 **v%s**。\n\n'
            '点击上方「检查更新」获取仓库最新版本与更新内容。' % tool_version)
        check_card.body.addWidget(self.update_notes, 1)
        layout.addWidget(check_card, 1)
        scroll.setWidget(wrap)
        outer_layout.addWidget(scroll)
        return outer

    def _build_notice_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        card = Card(
            '仓库公告',
            '拉取仓库 notice.md（自动检测优先 Gitee，失败时回退 GitHub）',
            icon_name='bell')
        self.notice_btn = make_button('刷新公告', icon_name='refresh', icon_size=15)
        self.notice_btn.clicked.connect(self._refresh_notice)
        card.add_header_widget(self.notice_btn)
        self.notice_status = label('尚未加载公告', 'InfoText', wrap=True)
        card.body.addWidget(self.notice_status)
        self.notice_view = MarkdownBrowser()
        self.notice_view.set_markdown('', '点击“刷新公告”获取最新公告。')
        card.body.addWidget(self.notice_view, 1)
        layout.addWidget(card, 1)
        return page

    def _build_about_page(self):
        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._about_scroll = scroll
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 8, 4)
        layout.setSpacing(14)

        # Hero 卡片
        hero = Card()
        hero_row = QHBoxLayout()
        hero_row.setContentsMargins(0, 0, 0, 0)
        hero_row.setSpacing(16)
        icon_box = QLabel()
        icon_box.setFixedSize(64, 64)
        icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_box.setPixmap(theme.svg_pixmap('bolt', theme.ACCENT, 32))
        icon_box.setStyleSheet(
            'background: %s; border-radius: 16px; border: none;' % theme.ACCENT_SOFT)
        self._hero_icon_label = icon_box
        hero_row.addWidget(icon_box, 0, Qt.AlignmentFlag.AlignTop)
        hero_text = QVBoxLayout()
        hero_text.setContentsMargins(0, 0, 0, 0)
        hero_text.setSpacing(5)
        title = QLabel('MTK 移植工具')
        title.setStyleSheet('font-size: 18pt; font-weight: 700; color: %s; background: transparent;' % theme.TEXT)
        self._hero_title = title
        hero_text.addWidget(title)
        hero_text.addWidget(label(
            '联发科设备跨版本系统移植、LK 去警告与 OPPO 固件解密的一体化桌面工具。',
            'PageSubtitle', wrap=True))
        badge_row = QHBoxLayout()
        badge_row.setContentsMargins(0, 2, 0, 0)
        badge_row.setSpacing(8)
        badge_row.addWidget(Badge('v' + tool_version, 'info'))
        badge_row.addWidget(Badge('GPL-3.0', 'neutral'))
        badge_row.addWidget(Badge('PyQt6', 'success'))
        badge_row.addStretch(1)
        hero_text.addLayout(badge_row)
        hero_row.addLayout(hero_text, 1)
        hero.body.addLayout(hero_row)
        layout.addWidget(hero)

        # 作者与贡献者入口（位于顶栏与功能概览之间，点击弹出详情窗口）
        self._contributors_entry = ContributorsEntryCard()
        self._contributors_entry.clicked.connect(self._open_contributors_dialog)
        layout.addWidget(self._contributors_entry)
        self._update_contributors_entry()

        # 功能概览
        feature_card = Card('功能概览', icon_name='spark')
        for name, desc in (
            ('系统移植', '按芯片平台与内核版本选择移植方案与条目，生成 zip 卡刷包或 img 镜像。'),
            ('LK 去警告', '扫描并修复 LK 镜像橙/红警告与 5 秒延时，支持备份、校验与还原。'),
            ('OPPO 固件解密', '解密 OFP / OZIP / OPS 固件，可展开为分区镜像或直接输出卡刷包。'),
        ):
            row_col = QVBoxLayout()
            row_col.setContentsMargins(0, 0, 0, 0)
            row_col.setSpacing(2)
            row_col.addWidget(label(name, 'FieldLabel'))
            row_col.addWidget(label(desc, 'InfoText', wrap=True))
            feature_card.body.addLayout(row_col)
        layout.addWidget(feature_card)

        # 项目与链接
        link_card = Card('项目与链接', icon_name='link')
        link_card.body.addWidget(self._link_row(
            'GitHub 仓库', 'https://github.com/LJY-33684/mtk-garbage-porttool-master',
            logo='github'))
        link_card.body.addWidget(self._link_row(
            'Gitee 仓库', 'https://gitee.com/Q3368436451/mtk-garbage-porttool-master',
            logo='gitee'))
        layout.addWidget(link_card)

        # 意见与反馈（默认收起；展开/收起状态持久化到设置文件）
        self._feedback_card = CollapsibleCard(
            '意见与反馈', icon_name='message',
            expanded=bool(self.store.get('feedback_expanded', False)))
        self._feedback_card.content.addWidget(label(
            '遇到问题或有改进建议？欢迎通过 GitHub 或 Gitee 的 Issues 提交反馈。',
            'InfoText', wrap=True))
        self._feedback_card.content.addWidget(self._link_row(
            'GitHub Issue',
            'https://github.com/LJY-33684/mtk-garbage-porttool-master/issues',
            logo='github'))
        self._feedback_card.content.addWidget(self._link_row(
            'Gitee Issue',
            'https://gitee.com/Q3368436451/mtk-garbage-porttool-master/issues',
            logo='gitee'))
        self._feedback_card.toggled.connect(self._on_feedback_toggled)
        layout.addWidget(self._feedback_card)

        # 设置存储
        data_card = Card('设置与数据', icon_name='info')
        data_card.body.addWidget(label(
            '配置文件：%s\n该文件保存在用户目录中，更新程序覆盖程序目录时不会影响已有设置。'
            % self.store.path, 'InfoText', wrap=True, selectable=True))
        layout.addWidget(data_card)

        # 免责声明
        warn_card = Card('免责声明', icon_name='alert')
        warn_card.body.addWidget(label(
            '刷机与修改固件存在风险，请务必提前备份原系统，并确认固件来源可靠。'
            '因操作不当或固件不兼容造成的设备损坏与数据丢失，需由使用者自行承担。',
            'WarningText', wrap=True))
        layout.addWidget(warn_card)

        layout.addStretch(1)
        scroll.setWidget(wrap)
        outer_layout.addWidget(scroll)
        return outer

    def _on_feedback_toggled(self, expanded):
        # 持久化展开/收起状态，关闭程序或切换语言重建窗口后保持上次状态。
        if not self.store.set('feedback_expanded', bool(expanded)):
            show_warning(self, '保存设置失败', '无法写入设置文件：\n%s' % self.store.path)
        # 等展开/收起动画结束后把卡片滚入可见区域，避免展开后链接仍在视口下方。
        QTimer.singleShot(260, self._reveal_feedback_card)

    def _reveal_feedback_card(self):
        try:
            scroll = getattr(self, '_about_scroll', None)
            card = getattr(self, '_feedback_card', None)
            if scroll is None or card is None or not card.isVisible():
                return
            bar = scroll.verticalScrollBar()
            margin = 16 if card.expanded else 8
            top = card.mapTo(scroll.widget(), QPoint(0, 0)).y()
            bottom = top + card.height()
            view_height = scroll.viewport().height()
            current = bar.value()
            target = current
            if bottom > current + view_height - margin:
                target = bottom + margin - view_height
            elif top < current + margin:
                target = top - margin
            target = max(bar.minimum(), min(bar.maximum(), target))
            if target == current:
                return
            anim = getattr(self, '_about_scroll_anim', None)
            if anim is not None:
                anim.stop()
            # 用短动画平滑滚动，避免展开/收起后上方文字在单帧内突然上跳。
            anim = QPropertyAnimation(bar, b'value', self)
            anim.setDuration(180)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.setStartValue(current)
            anim.setEndValue(target)
            anim.start()
            self._about_scroll_anim = anim
        except RuntimeError:
            pass

    def _link_row(self, title, url, logo=None):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        if logo:
            logo_label = QLabel()
            logo_label.setFixedSize(30, 30)
            logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            logo_label.setPixmap(theme.repo_logo_pixmap(logo, 19))
            logo_label.setStyleSheet(
                'background: %s; border: 1px solid %s; border-radius: 9px;'
                % (theme.INNER_BG, theme.BORDER))
            self._repo_logos.append((logo_label, logo))
            layout.addWidget(logo_label)
        layout.addWidget(label(title, 'FieldLabel'))
        layout.addSpacing(12)
        link = QLabel()
        link.setOpenExternalLinks(False)
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.setStyleSheet('background: transparent; font-size: 9.5pt;')
        # 只保留鼠标可点的链接交互：不允许拖选文本，也不抢占焦点，
        # 避免点击外链后留下选中框/蓝色焦点框。
        link.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        link.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        link.linkActivated.connect(
            lambda _href='', lbl=link, target=url: self._open_external_link(lbl, target))
        link.setText('<a href="%s" style="color:%s; text-decoration:none;">%s</a>' % (
            html_escape(url, quote=True), theme.LINK, html_escape(url)))
        self._link_labels.append((link, url))
        layout.addWidget(link, 1)
        return row

    def _open_external_link(self, label_widget, url):
        try:
            label_widget.clearFocus()
            label_widget.setSelection(0, 0)
        except RuntimeError:
            pass
        QTimer.singleShot(0, self._clear_link_focus)
        QDesktopServices.openUrl(QUrl(url))

    def _clear_link_focus(self):
        for link, _url in getattr(self, '_link_labels', ()):
            try:
                link.clearFocus()
                link.setSelection(0, 0)
            except RuntimeError:
                continue

    # ------------------------------------------------------------------
    # 作者与贡献者
    # ------------------------------------------------------------------
    def _update_contributors_entry(self):
        entry = getattr(self, '_contributors_entry', None)
        if entry is None:
            return
        data = self._contributor_data or {}
        count = len(data.get('contributors') or [])
        if self._contributor_busy:
            subtitle = '%s 与 %d 位贡献者 · 正在联网更新头像…' % (AUTHOR_LOGIN, count)
        else:
            subtitle = '%s 与 %d 位贡献者 · 点击查看头像与主页' % (AUTHOR_LOGIN, count)
        entry.set_subtitle(subtitle)

    def refresh_contributors_async(self):
        """启动/打开时后台联网刷新 README 名单与头像，失败自动回退缓存。"""
        if self._contributor_busy:
            return
        self._contributor_busy = True
        self._update_contributors_entry()
        if self._contributor_dialog is not None:
            try:
                self._contributor_dialog.set_loading(True)
            except RuntimeError:
                self._contributor_dialog = None

        def worker():
            try:
                data = load_contributor_data(use_network=True)
            except Exception as exc:  # noqa: BLE001
                data = load_cached_snapshot()
                data['readme_error'] = str(exc)
            self._safe_emit('_contributorsLoaded', data)

        threading.Thread(target=worker, daemon=True, name='mtk-contributors').start()

    def _on_contributors_loaded(self, data):
        self._contributor_busy = False
        self._contributor_data = data or load_cached_snapshot()
        self._update_contributors_entry()
        if self._contributor_dialog is not None:
            try:
                self._contributor_dialog.set_data(self._contributor_data, loading=False)
            except RuntimeError:
                self._contributor_dialog = None

    def _open_contributors_dialog(self):
        try:
            self._contributors_entry.clearFocus()
        except (AttributeError, RuntimeError):
            pass
        dialog = ContributorsDialog(
            self._contributor_data, loading=self._contributor_busy, parent=self)
        self._contributor_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._contributor_dialog = None
            try:
                self._contributors_entry.clearFocus()
            except (AttributeError, RuntimeError):
                pass
            dialog.deleteLater()

    # ------------------------------------------------------------------
    # 持久化设置
    # ------------------------------------------------------------------
    def _populate_language_combo(self):
        """语言下拉：第一项「跟随系统」(auto)，其后按 translations/*.json 扫描。"""
        self.language_combo.blockSignals(True)
        try:
            self.language_combo.clear()
            for code in self._lang_codes:
                name = translator.tr('跟随系统') if code == 'auto' else translator.LANG_NAMES.get(code, code)
                self.language_combo.addItem(name, code)
        finally:
            self.language_combo.blockSignals(False)
        self._select_language_value(self.store.get('language', 'auto'))

    def _select_language_value(self, value):
        if translator.is_auto(value):
            code = 'auto'
        else:
            code = translator.normalize_language(value) or 'auto'
        try:
            idx = self._lang_codes.index(code)
        except ValueError:
            idx = 0
        self.language_combo.blockSignals(True)
        try:
            self.language_combo.setCurrentIndex(idx)
        finally:
            self.language_combo.blockSignals(False)

    def _current_language_value(self):
        code = self.language_combo.currentData()
        return code if code in self._lang_codes else 'auto'

    def _on_language_index_changed(self, _index):
        if self._loading_settings:
            return
        code = self._current_language_value()
        if self._external_busy:
            self._select_language_value(self.store.get('language', 'auto'))
            show_info(self, '任务运行中', '当前有任务正在运行，请等待任务结束后再切换语言。')
            return
        if not self.store.set('language', code):
            self._select_language_value(self.store.get('language', 'auto'))
            show_warning(self, '保存设置失败', '无法写入设置文件：\n%s' % self.store.path)
            return
        # 交给主窗口应用并重建界面，使全部文案与日志立即按新语言渲染
        self.languageChanged.emit(code)

    def _on_source_changed(self, value):
        if self._loading_settings:
            return
        if value not in (AUTO_SOURCE, 'GitHub', 'Gitee'):
            return
        if not self.store.set('update_source', value):
            show_warning(self, '保存设置失败', '无法写入设置文件：\n%s' % self.store.path)

    def _on_auto_check_toggled(self, checked):
        if self._loading_settings:
            return
        if not self.store.set('auto_check_update', bool(checked)):
            show_warning(self, '保存设置失败', '无法写入设置文件：\n%s' % self.store.path)

    def _on_theme_mode_changed(self, value):
        if self._loading_settings:
            return
        if value not in ('system', 'dark', 'light'):
            return
        if not self.store.set('theme_mode', value):
            show_warning(self, '保存设置失败', '无法写入设置文件：\n%s' % self.store.path)
        app = QApplication.instance()
        if app is not None:
            theme.apply_theme(app, value)

    def refresh_theme(self):
        if hasattr(self, 'update_progress'):
            self.update_progress.setStyleSheet(
                'QProgressBar { background: %s; border: none; border-radius: 4px; }'
                'QProgressBar::chunk { background: %s; border-radius: 4px; }'
                % (theme.PROGRESS_BG, theme.ACCENT))
        if hasattr(self, 'update_status') and self.update_status.text():
            self._set_update_status(self.update_status.text(), self._update_status_tone)
        if hasattr(self, 'notice_status') and self._notice_status_text:
            self._set_notice_status(self._notice_status_text, self._notice_status_tone)
        if hasattr(self, '_hero_icon_label'):
            self._hero_icon_label.setPixmap(theme.svg_pixmap('bolt', theme.ACCENT, 32))
            self._hero_icon_label.setStyleSheet(
                'background: %s; border-radius: 16px; border: none;' % theme.ACCENT_SOFT)
        if hasattr(self, '_hero_title'):
            self._hero_title.setStyleSheet(
                'font-size: 18pt; font-weight: 700; color: %s; background: transparent;' % theme.TEXT)
        for logo_label, logo in self._repo_logos:
            logo_label.setPixmap(theme.repo_logo_pixmap(logo, 19))
            logo_label.setStyleSheet(
                'background: %s; border: 1px solid %s; border-radius: 9px;'
                % (theme.INNER_BG, theme.BORDER))
        for link, url in self._link_labels:
            link.setText('<a href="%s" style="color:%s; text-decoration:none;">%s</a>' % (
                html_escape(url, quote=True), theme.LINK, html_escape(url)))
        if getattr(self, '_feedback_card', None) is not None:
            self._feedback_card.refresh_theme()
        if getattr(self, '_contributors_entry', None) is not None:
            self._contributors_entry.refresh_theme()
            self._update_contributors_entry()

    def _reset_defaults(self):
        if not confirm(
            self, '恢复默认设置',
            '确定要将所有设置恢复为默认值吗？\n\n'
            '• 界面语言：跟随系统\n'
            '• 显示模式：跟随系统\n'
            '• 更新源：自动检测\n'
            '• 启动时自动检查更新：开启\n'
            '• 启动页：系统移植\n\n'
            '该操作不会删除固件、输出目录或缓存。',
            ok_text='恢复默认', cancel_text='取消', danger=True,
        ):
            return
        if not self.store.reset_to_defaults():
            show_error(self, '恢复失败', '无法写入设置文件：\n%s' % self.store.path)
            return
        old_effective = translator.get_language()
        self._loading_settings = True
        try:
            self.theme_segment.set_value(self.store.get('theme_mode', 'system'))
            self.source_segment.set_value(self.store.get('update_source', AUTO_SOURCE))
            self.auto_check_row.setChecked(bool(self.store.get('auto_check_update', True)))
            self._select_language_value(self.store.get('language', 'auto'))
            if getattr(self, '_feedback_card', None) is not None:
                self._feedback_card.set_expanded(
                    bool(self.store.get('feedback_expanded', False)), animated=False)
        finally:
            self._loading_settings = False
        app = QApplication.instance()
        if app is not None:
            theme.apply_theme(app, self.store.get('theme_mode', 'system'))
        self._silent_auto_checked = False
        self.defaultsRestored.emit()
        new_code = self.store.get('language', 'auto')
        if translator.apply_setting(new_code) != old_effective:
            # 语言实际发生变化：走主窗口重建流程，界面与日志立即按新语言渲染
            self.languageChanged.emit(new_code)
            return
        show_info(self, '已恢复默认设置', '设置已恢复为默认值并写入配置文件。')

    # ------------------------------------------------------------------
    # 标签页
    # ------------------------------------------------------------------
    def _on_tab_changed(self, key):
        if key not in _TAB_KEYS:
            return
        self.stack.setCurrentIndex(_TAB_KEYS.index(key))
        if key == 'notice' and not self._notice_requested:
            self._notice_requested = True
            self._refresh_notice()

    def set_external_busy(self, busy):
        """由主窗口通知当前是否有移植/解密任务在执行。

        任务执行期间仍允许下载与校验更新包；真正的安装前检测在
        `_proceed_pending_install()` 中完成。若更新已处于「等待安装」，
        任务结束（busy=False）后自动继续安装。
        """
        self._external_busy = bool(busy)
        if not self._external_busy and self._waiting_install and self._pending_install:
            QTimer.singleShot(0, self._continue_waiting_install)

    # ------------------------------------------------------------------
    # 检查更新
    # ------------------------------------------------------------------
    def _set_update_status(self, text, tone='muted'):
        colors = {
            'muted': theme.MUTED,
            'success': theme.SUCCESS,
            'warning': theme.WARNING,
            'danger': theme.DANGER,
            'info': theme.ACCENT_TEXT,
        }
        self._update_status_tone = tone
        self.update_status.setText(text)
        self.update_status.setStyleSheet(
            'color: %s; font-size: 9.5pt; background: transparent;' % colors.get(tone, theme.MUTED))

    def _check_update(self):
        if self._update_busy or self._download_busy:
            return
        source = self.source_segment.value()
        self._update_busy = True
        self._last_update_result = None
        self.check_btn.setEnabled(False)
        self.check_btn.setText('检查中...')
        self.install_btn.setVisible(False)
        self.open_dl_btn.setVisible(False)
        self.update_progress.setVisible(False)
        self._emit_install_state('hidden')
        self._set_update_status('正在检查更新（%s）...' % source, 'info')
        self.update_notes.set_markdown('正在获取最新版本信息，请稍候...')

        def worker():
            with self._fetch_lock:
                try:
                    result = fetch_update_info(source)
                except Exception as exc:  # noqa: BLE001
                    result = UpdateResult(ok=False, reason='检查更新异常：%s' % exc)
            self._safe_emit('_updateFinished', result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_finished(self, result):
        self._update_busy = False
        self.check_btn.setEnabled(True)
        self.check_btn.setText('检查更新')
        if not result.ok:
            self._last_update_result = None
            self.install_btn.setVisible(False)
            self.open_dl_btn.setVisible(False)
            self._emit_install_state('hidden')
            self._set_update_status('检查更新失败：%s' % result.reason, 'danger')
            self.update_notes.set_markdown(
                '## 检查更新失败\n\n%s\n\n请检查网络连接或切换更新源后重试。' % (result.reason or '未知原因'))
            return
        self._last_update_result = result
        self._render_update_result(result)

    def _render_update_result(self, result):
        status = version_status(result.tag, tool_version)
        source = result.source or self.source_segment.value()
        if status == 'newer':
            self._set_update_status(
                '发现新版本 v%s（来源：%s）' % (result.tag, source), 'warning')
        elif status == 'same':
            self._set_update_status(
                '已是最新版本 v%s（来源：%s）' % (tool_version, source), 'success')
        elif status == 'older':
            self._set_update_status(
                '当前版本 v%s 高于仓库版本 v%s（来源：%s）' % (tool_version, result.tag, source),
                'info')
        else:
            self._set_update_status(
                '远端版本 %s，无法与当前版本比较（来源：%s）' % (result.tag, source), 'warning')

        self.install_btn.setVisible(status == 'newer' and bool(result.download_url))
        self.install_btn.setEnabled(bool(result.download_url) and not self._download_busy)
        self.install_btn.setText('下载并安装')
        self.open_dl_btn.setVisible(status != 'older' and bool(result.download_url))
        if not self._download_busy:
            if status == 'newer' and bool(result.download_url):
                self._emit_install_state('available')
            else:
                self._emit_install_state('hidden')

        parts = []
        parts.append(translator.translate_text(
            '<div style="color:%s; font-size:9pt; margin-bottom:6px;">'
            '当前版本 v%s &nbsp;·&nbsp; 最新版本 v%s &nbsp;·&nbsp; 来源：%s</div>' % (
                theme.TEXT_SECONDARY, html_escape(tool_version),
                html_escape(str(result.tag or '-')), html_escape(str(source)))))
        if result.note:
            parts.append(
                '<div style="color:%s; font-size:9pt; margin-bottom:6px;">%s</div>' % (
                    theme.ACCENT_TEXT,
                    html_escape(translator.translate_text(str(result.note)))))
        body_text = result.body or ''
        # 发行说明正文通常自带「## x.y.z 更新说明」，正文已有标题时不再重复追加应用侧标题
        if not body_text.lstrip().startswith('#'):
            parts.append(translator.translate_text(
                '<h2 style="margin:10px 0 5px 0; color:%s; font-size:14.5pt;">v%s 更新说明</h2>' % (
                    theme.TEXT, html_escape(str(result.tag or '')))))
        parts.append(markdown_to_html(body_text, theme.md_palette()))
        self.update_notes.set_rich_html(''.join(parts))

    def _open_download_page(self):
        result = self._last_update_result
        if not result or not result.download_url:
            return
        QDesktopServices.openUrl(QUrl(result.download_url))

    # ------------------------------------------------------------------
    # 静默自动检查
    # ------------------------------------------------------------------
    def maybe_silent_check(self):
        """启动后调用一次：按设置静默检查更新，发现新版本时更新提示并通知主窗口。"""
        if self._silent_auto_checked:
            return
        self._silent_auto_checked = True
        if not self.store.get('auto_check_update', True):
            return
        source = self.store.get('update_source', AUTO_SOURCE)

        def worker():
            with self._fetch_lock:
                try:
                    result = fetch_update_info(source)
                except Exception:  # noqa: BLE001
                    return
            self._safe_emit('_silentResult', result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_silent_result(self, result):
        if not result.ok:
            return
        if version_status(result.tag, tool_version) != 'newer':
            return
        if self._update_busy or self._download_busy:
            return
        self._last_update_result = result
        self._render_update_result(result)
        self.updateAvailable.emit(str(result.tag))

    # ------------------------------------------------------------------
    # 自更新下载与安装
    # ------------------------------------------------------------------
    def _emit_install_state(self, state, pct=0):
        state = state if state in (
            'hidden', 'available', 'downloading', 'verifying', 'waiting', 'installing'
        ) else 'hidden'
        self._install_state = state
        self.installStateChanged.emit(state, max(0, min(100, int(pct))))

    def _available_install_state(self):
        result = self._last_update_result
        if (
            result and result.ok and result.download_url
            and version_status(result.tag, tool_version) == 'newer'
        ):
            return 'available'
        return 'hidden'

    def start_self_update(self, auto_install=True):
        """供侧栏「安装更新」按钮调用：自动完成下载 → SHA256 校验 → 安装。"""
        self._start_self_update(auto_install=bool(auto_install))

    def _start_self_update(self, auto_install=False):
        if self._download_busy:
            return
        result = self._last_update_result
        if not result or not result.ok or not result.download_url:
            return
        if version_status(result.tag, tool_version) != 'newer':
            return

        self._download_busy = True
        self._auto_install = bool(auto_install)
        self._waiting_install = False
        self._pending_install = None
        self.install_btn.setEnabled(False)
        self.install_btn.setText('下载中 0%')
        self.open_dl_btn.setEnabled(False)
        self.update_progress.setRange(0, 100)
        self.update_progress.setValue(0)
        self.update_progress.setVisible(True)
        self._emit_install_state('downloading', 0)
        self._set_update_status('正在下载更新包...', 'info')

        url = result.download_url
        sha256 = result.sha256
        zip_path = os.path.join(tempfile.gettempdir(), 'mtk_porttool_update.zip')

        def worker():
            try:
                if os.path.exists(zip_path):
                    os.remove(zip_path)

                def on_progress(got, total):
                    self._safe_emit('_downloadProgress', int(got), int(total))

                # 先完成下载并在独立阶段校验 SHA256，让界面明确显示「校验中」
                download_update(url, zip_path, progress=on_progress, expected_sha256=None)
                self._safe_emit('_downloadProgress', 100, 100)
                self._safe_emit('_downloadStageReady', 'verifying', zip_path)
                verify_started = time.monotonic()
                verify_update_sha256(zip_path, sha256)
                # 校验通常很快，保留最短可见时长，避免「校验中」与转圈一闪而过
                remain = 0.45 - (time.monotonic() - verify_started)
                if remain > 0:
                    time.sleep(remain)
                stage_root = stage_update(zip_path)
                self._safe_emit('_downloadStageReady', stage_root, zip_path)
            except Exception as exc:  # noqa: BLE001
                try:
                    if os.path.exists(zip_path):
                        os.remove(zip_path)
                except OSError:
                    pass
                self._safe_emit('_downloadStageReady', 'failed', '')
                self._safe_emit('_downloadFailed', str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_download_progress(self, got, total):
        if not self._download_busy:
            return
        pct = int(got * 100 / total) if total else 0
        pct = max(0, min(100, pct))
        self.update_progress.setValue(pct)
        self.install_btn.setText('下载中 %d%%' % pct)
        self._emit_install_state('downloading', pct)
        if total:
            self._set_update_status(
                '正在下载更新包... %d%%（%.1f / %.1f MiB）' % (
                    pct, got / 1048576.0, total / 1048576.0), 'info')
        else:
            self._set_update_status('正在下载更新包... %d%%' % pct, 'info')

    def _reset_download_ui(self, status_text=None, tone='muted'):
        self._download_busy = False
        self._auto_install = False
        self._waiting_install = False
        self._pending_install = None
        self.update_progress.setVisible(False)
        self.install_btn.setEnabled(True)
        self.install_btn.setText('下载并安装')
        self.open_dl_btn.setEnabled(True)
        self._emit_install_state(self._available_install_state())
        if status_text is not None:
            self._set_update_status(status_text, tone)

    def _quit_for_update(self):
        self._set_update_status('正在退出并应用更新...', 'info')
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _enter_waiting_install(self):
        """已下载并通过校验，但因任务正在执行而暂停在「等待安装」。"""
        self._waiting_install = True
        self.install_btn.setText('等待安装')
        self.install_btn.setEnabled(False)
        self._emit_install_state('waiting', 100)
        if self._auto_install:
            status = '更新包已下载并校验通过；检测到任务正在运行，等待任务结束后自动安装...'
        else:
            status = '更新包已下载并校验通过；检测到任务正在运行，等待任务结束后继续安装...'
        self._set_update_status(status, 'warning')
        self.update_progress.setValue(100)

    def _continue_waiting_install(self):
        if not self._waiting_install or not self._pending_install:
            return
        if self._external_busy:
            return
        self._proceed_pending_install()

    def _proceed_pending_install(self):
        """安装前任务检测：无任务进入安装，有任务则停在「等待安装」。"""
        pending = self._pending_install
        if not pending:
            return
        if self._external_busy:
            self._enter_waiting_install()
            return
        stage_root, zip_path = pending
        auto_install = bool(self._auto_install)
        self._waiting_install = False
        self._pending_install = None
        self.install_btn.setText('更新已就绪')
        self.update_progress.setValue(100)
        if auto_install:
            # 侧栏「安装更新」一键流程：校验通过且无任务时直接进入安装
            self.install_btn.setText('安装中...')
            self._emit_install_state('installing', 100)
            self._set_update_status('更新包 SHA256 校验通过，正在启动安装...', 'info')
            try:
                launch_update_installer(stage_root, zip_path, wait_pid=os.getpid())
            except Exception as exc:  # noqa: BLE001
                discard_update_files(stage_root, zip_path)
                self._reset_download_ui('启动更新失败', 'danger')
                show_error(self, '自动更新失败', '启动更新失败：%s' % exc)
                return
            QTimer.singleShot(450, self._quit_for_update)
            return
        # 设置页按钮流程：先让用户确认，确认后再启动替换脚本
        self._set_update_status('更新包已下载并校验通过，等待确认安装。', 'warning')
        self._emit_install_state('available')
        if not confirm(
            self, '更新已就绪',
            '更新包已下载并校验通过。\n\n'
            '现在退出程序并自动替换文件吗？\n'
            '（选“否”将放弃本次更新，并清理已下载的更新文件）',
            ok_text='立即安装', cancel_text='暂不更新',
        ):
            discard_update_files(stage_root, zip_path)
            self._reset_download_ui('已取消本次更新', 'muted')
            return
        self.install_btn.setText('安装中...')
        self._emit_install_state('installing', 100)
        self._set_update_status('正在退出并应用更新...', 'info')
        try:
            launch_update_installer(stage_root, zip_path, wait_pid=os.getpid())
        except Exception as exc:  # noqa: BLE001
            discard_update_files(stage_root, zip_path)
            self._reset_download_ui('启动更新失败', 'danger')
            show_error(self, '自动更新失败', '启动更新失败：%s' % exc)
            return
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _on_download_stage_ready(self, stage_root, zip_path):
        if stage_root in ('verifying', 'stage_pending'):
            self.install_btn.setText('校验中...')
            self._emit_install_state('verifying', 100)
            self._set_update_status('下载完成，正在校验 SHA256 并解压更新包...', 'info')
            return
        if stage_root == 'failed':
            return
        # 更新包已下载并校验通过：先暂存，安装前再检测是否有正在运行的任务
        self._pending_install = (stage_root, zip_path)
        self._proceed_pending_install()

    def _on_download_failed(self, err):
        self._reset_download_ui('自动更新失败', 'danger')
        show_error(
            self, '自动更新失败',
            '更新失败：%s\n\n可点击“前往下载”手动下载。' % err)

    # ------------------------------------------------------------------
    # 公告
    # ------------------------------------------------------------------
    def _set_notice_status(self, text, tone='muted'):
        colors = {
            'muted': theme.MUTED,
            'success': theme.SUCCESS,
            'danger': theme.DANGER,
            'info': theme.ACCENT_TEXT,
        }
        self._notice_status_text = text
        self._notice_status_tone = tone
        self.notice_status.setText(text)
        self.notice_status.setStyleSheet(
            'color: %s; font-size: 9pt; background: transparent;'
            % colors.get(tone, theme.MUTED))

    def _refresh_notice(self):
        if self._notice_busy:
            return
        self._notice_busy = True
        self.notice_btn.setEnabled(False)
        self.notice_btn.setText('加载中...')
        self._set_notice_status('正在获取公告...', 'muted')

        def worker():
            try:
                result = fetch_notice(AUTO_SOURCE)
            except Exception as exc:  # noqa: BLE001
                result = NoticeResult(ok=False, reason='获取公告异常：%s' % exc)
            self._safe_emit('_noticeFinished', result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_notice_finished(self, result):
        self._notice_busy = False
        self.notice_btn.setEnabled(True)
        self.notice_btn.setText('刷新公告')
        if result.ok:
            self._notice_loaded_once = True
            self._set_notice_status(
                '公告来源：%s · 更新时间 %s' % (result.source, time.strftime('%H:%M:%S')),
                'success')
            self.notice_view.set_markdown(result.text, '公告内容为空')
        else:
            self._set_notice_status('获取公告失败：%s' % result.reason, 'danger')
            if not self._notice_loaded_once:
                self.notice_view.set_markdown('', '公告暂时无法获取，请稍后点击“刷新公告”重试。')