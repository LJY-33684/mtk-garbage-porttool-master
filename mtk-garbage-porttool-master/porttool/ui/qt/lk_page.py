# -*- coding: utf-8 -*-
"""PyQt6 LK 去警告页：检测、扫描、打补丁、校验与还原。"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core import LKPatch
from ...core.logtag import tagline
from . import theme
from .dialogs import confirm, show_info
from .widgets import (
    Card,
    CheckRow,
    LogHub,
    LogPanel,
    PageHeader,
    divider,
    label,
    make_button,
)


class LKPage(QWidget):
    def __init__(self, log_hub: LogHub, parent=None):
        super().__init__(parent)
        self.log = log_hub
        self.lk_files = []  # [(path, CheckRow)]
        self.last_outdir = None
        self._hint_tone = 'muted'
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        root.addWidget(PageHeader(
            'LK 去警告',
            '扫描并修复联发科 LK 镜像中的橙/红警告与 5 秒延时，支持备份、校验与还原。',
        ))

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(16)
        root.addLayout(content, 1)

        # ---------------- 左列 ----------------
        left = QWidget()
        left.setFixedWidth(440)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        wrap = QWidget()
        cards = QVBoxLayout(wrap)
        cards.setContentsMargins(0, 0, 6, 0)
        cards.setSpacing(12)

        # 目录卡片
        dir_card = Card('固件目录', '选择包含 lk.img / lk2.img 等 LK 镜像的固件目录（刷机工具导出或固件包均可）', icon_name='folder')
        dir_row = QHBoxLayout()
        dir_row.setContentsMargins(0, 0, 0, 0)
        dir_row.setSpacing(8)
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText('固件目录（含 LK 镜像）')
        self.dir_edit.returnPressed.connect(self._detect)
        self.browse_btn = make_button('浏览', icon_name='folder', icon_size=14)
        self.browse_btn.setMinimumWidth(74)
        self.browse_btn.clicked.connect(self._browse)
        self.detect_btn = make_button('重新检测')
        self.detect_btn.setMinimumWidth(88)
        self.detect_btn.clicked.connect(self._detect)
        dir_row.addWidget(self.dir_edit, 1)
        dir_row.addWidget(self.browse_btn)
        dir_row.addWidget(self.detect_btn)
        dir_card.body.addLayout(dir_row)
        self.hint_label = label('未选择目录', 'InfoText', wrap=True)
        dir_card.body.addWidget(self.hint_label)
        cards.addWidget(dir_card)

        # 镜像列表卡片
        files_card = Card('检测到的镜像', '勾选需要处理的 LK 镜像（A/B 双槽建议同时处理）', icon_name='chip')
        self.files_scroll = QScrollArea()
        self.files_scroll.setWidgetResizable(True)
        self.files_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.files_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.files_scroll.setFixedHeight(78)
        self.files_container = QWidget()
        self.files_layout = QVBoxLayout(self.files_container)
        self.files_layout.setContentsMargins(0, 0, 4, 0)
        self.files_layout.setSpacing(1)
        self.files_scroll.setWidget(self.files_container)
        files_card.body.addWidget(self.files_scroll)
        cards.addWidget(files_card)

        # 补丁选项卡片
        opts_card = Card('补丁选项', '选择补丁内容与输出保护策略', icon_name='wrench')
        self.patch_a_check = CheckRow('补丁A：去橙/红警告 + 5 秒延时', checked=True, compact=True)
        self.patch_b_check = CheckRow('补丁B：清空警告文本', checked=True, compact=True)
        opts_card.body.addWidget(self.patch_a_check)
        opts_card.body.addWidget(self.patch_b_check)
        opts_card.body.addWidget(divider())
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.backup_check = CheckRow('自动备份', checked=True, compact=True)
        self.report_check = CheckRow('生成校验报告', checked=True, compact=True)
        row.addWidget(self.backup_check, 1)
        row.addWidget(self.report_check, 1)
        opts_card.body.addLayout(row)
        self.inplace_check = CheckRow('直接覆盖原文件（不推荐）', checked=False, compact=True)
        self.inplace_check.toggled.connect(self._on_inplace_toggled)
        opts_card.body.addWidget(self.inplace_check)
        self.inplace_hint = label('关闭时输出到独立文件，不改动原始 LK 镜像。', 'InfoText', wrap=True)
        opts_card.body.addWidget(self.inplace_hint)
        cards.addWidget(opts_card)
        cards.addStretch(1)

        scroll.setWidget(wrap)
        left_layout.addWidget(scroll, 1)

        self.status_label = label('就绪：选择固件目录后点击“重新检测”', 'InfoText', wrap=True)
        left_layout.addWidget(self.status_label)

        # 操作按钮区
        row1 = QHBoxLayout()
        row1.setContentsMargins(0, 0, 0, 0)
        row1.setSpacing(8)
        self.scan_btn = make_button('扫描', 'secondary', icon_name='search', icon_size=15)
        self.scan_btn.clicked.connect(self._scan)
        self.verify_btn = make_button('校验', 'secondary', icon_name='check_circle', icon_size=15)
        self.verify_btn.clicked.connect(self._verify)
        self.restore_btn = make_button('还原备份', 'ghost-danger', icon_name='restore', icon_size=15)
        self.restore_btn.clicked.connect(self._restore)
        row1.addWidget(self.scan_btn, 1)
        row1.addWidget(self.verify_btn, 1)
        row1.addWidget(self.restore_btn, 1)
        left_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setContentsMargins(0, 0, 0, 0)
        row2.setSpacing(8)
        self.patch_btn = make_button('打补丁', 'primary', icon_name='bolt', min_height=44)
        self.patch_btn.setStyleSheet('font-size: 10.5pt; font-weight: 700;')
        self.patch_btn.clicked.connect(self._patch)
        self.open_out_btn = make_button('打开输出', icon_name='folder', icon_size=15, min_height=44)
        self.open_out_btn.setMinimumWidth(118)
        self.open_out_btn.clicked.connect(self._open_output)
        row2.addWidget(self.patch_btn, 1)
        row2.addWidget(self.open_out_btn)
        left_layout.addLayout(row2)
        content.addWidget(left)

        # ---------------- 右列：日志 ----------------
        self.log_panel = LogPanel(self.log, subtitle='LK 处理输出 · 支持按类别筛选')
        content.addWidget(self.log_panel, 1)

        self._show_files_placeholder()

    # ------------------------------------------------------------------
    # 辅助
    # ------------------------------------------------------------------
    def _folder(self):
        return self.dir_edit.text().strip().strip('"')

    def _set_hint(self, text, tone='muted'):
        colors = {
            'muted': theme.MUTED,
            'info': theme.ACCENT_TEXT,
            'error': theme.DANGER,
        }
        self._hint_tone = tone
        self.hint_label.setText(text)
        self.hint_label.setStyleSheet(
            'color: %s; font-size: 9pt; background: transparent;' % colors.get(tone, theme.MUTED))

    def refresh_theme(self):
        if hasattr(self, 'hint_label'):
            self._set_hint(self.hint_label.text(), self._hint_tone)

    def _set_status(self, text):
        self.status_label.setText(text)

    def _clear_files_layout(self):
        while self.files_layout.count():
            item = self.files_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _show_files_placeholder(self, text='选择目录后会自动检测 lk.img / lk2.img 等 LK 镜像'):
        self._clear_files_layout()
        self.files_layout.addWidget(label(text, 'InfoText', wrap=True))
        self.files_layout.addStretch(1)

    def _selected(self):
        folder = self._folder()
        if not folder or not Path(folder).is_dir():
            return []
        if not self.lk_files:
            return []
        return [p for p, row in self.lk_files if row.isChecked()]

    def _warn_no_selection(self):
        print(tagline('warn', '请先选择固件目录并勾选要处理的镜像'), file=self.log)

    def _enable_output(self, folder):
        try:
            self.last_outdir = LKPatch._out_dir(folder)
            self.open_out_btn.setEnabled(bool(self.last_outdir))
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------
    # 操作
    # ------------------------------------------------------------------
    def _browse(self):
        directory = self._folder()
        if not directory or not Path(directory).is_dir():
            directory = ''
        d = QFileDialog.getExistingDirectory(
            self, '选择固件目录（含 lk.img / lk2.img 等 LK 镜像）', directory)
        if d:
            self.dir_edit.setText(d)
            self._detect()

    def _detect(self):
        folder = self._folder()
        self._clear_files_layout()
        self.lk_files = []
        if not folder or not Path(folder).is_dir():
            self._set_hint('目录不存在', 'error')
            self._set_status('目录不存在')
            self._show_files_placeholder('目录不存在')
            return
        try:
            found = LKPatch.detect_lk_files(folder)
        except Exception as exc:  # noqa: BLE001
            self._set_hint('检测失败：%s' % exc, 'error')
            self._set_status('检测失败')
            self._show_files_placeholder('检测失败')
            return
        if not found:
            self._set_hint('该目录下没有可用的 LK 镜像', 'error')
            self._set_status('未检测到镜像')
            self._show_files_placeholder('该目录下没有可用的 LK 镜像（lk.img / lk2.img / lk.bin 等）')
            return
        for p in found:
            try:
                size = LKPatch.human_size(Path(p).stat().st_size)
            except OSError:
                size = '?'
            row = CheckRow('%s   (%s)' % (Path(p).name, size), checked=True, compact=True)
            self.lk_files.append((p, row))
            self.files_layout.addWidget(row)
        self.files_layout.addStretch(1)
        same = ''
        if len(found) >= 2:
            try:
                d0 = LKPatch.read_file(found[0])
                if all(LKPatch.read_file(f) == d0 for f in found[1:]):
                    same = '  ·  内容完全相同（A/B 双槽，需同时刷入）'
            except OSError:
                pass
        self._set_hint('检测到 %d 个镜像%s' % (len(found), same), 'info')
        self._set_status('检测到 %d 个镜像' % len(found))
        print('【LK检测】目录 %s 检测到 %d 个 LK 镜像' % (folder, len(found)), file=self.log)

    def _on_inplace_toggled(self, checked):
        if checked:
            self.inplace_hint.setText('直接覆盖原文件，不保留补丁副本。')
        else:
            self.inplace_hint.setText('输出到独立文件，不改动原始镜像。')

    def _scan(self):
        sel = self._selected()
        if not sel:
            self._warn_no_selection()
            return
        try:
            LKPatch.scan_report(self._folder(), self.log, sel)
            self._set_status('扫描完成')
        except Exception as exc:  # noqa: BLE001
            print(tagline('error', '【LK扫描异常】%s' % exc), file=self.log)
            self._set_status('扫描失败')

    def _patch(self):
        sel = self._selected()
        if not sel:
            self._warn_no_selection()
            return
        folder = self._folder()
        try:
            LKPatch.patch_files(
                folder, self.log, sel,
                patch_a=self.patch_a_check.isChecked(),
                patch_b=self.patch_b_check.isChecked(),
                auto_backup=self.backup_check.isChecked(),
                gen_report=self.report_check.isChecked(),
                inplace=self.inplace_check.isChecked(),
            )
            self._enable_output(folder)
            self._set_status('补丁处理完成，输出目录已就绪' if not self.inplace_check.isChecked()
                             else '补丁处理完成（已覆盖原文件）')
        except Exception as exc:  # noqa: BLE001
            print(tagline('error', '【LK打补丁异常】%s' % exc), file=self.log)
            self._set_status('打补丁失败')

    def _verify(self):
        sel = self._selected()
        if not sel:
            self._warn_no_selection()
            return
        try:
            ok = LKPatch.verify_files(self._folder(), self.log, sel)
            self._set_status('校验完成' if ok else '校验未完成')
        except Exception as exc:  # noqa: BLE001
            print(tagline('error', '【LK校验异常】%s' % exc), file=self.log)
            self._set_status('校验失败')

    def _restore(self):
        sel = self._selected()
        if not sel:
            self._warn_no_selection()
            return
        names = '\n'.join('  ' + Path(p).name for p in sel)
        if not confirm(self, '还原 LK 备份', '将用备份覆盖以下文件：\n\n%s\n\n确认还原？' % names,
                       ok_text='确认还原', danger=True):
            return
        try:
            LKPatch.restore_files(self._folder(), self.log, sel)
            self._set_status('还原完成')
        except Exception as exc:  # noqa: BLE001
            print(tagline('error', '【LK还原异常】%s' % exc), file=self.log)
            self._set_status('还原失败')

    def _open_output(self):
        """打开输出目录：尚未处理过镜像时打开 out/，处理后打开对应时间戳目录。"""
        outdir = self.last_outdir
        if not outdir or not Path(outdir).is_dir():
            outdir = str(Path.cwd() / 'out')
            try:
                Path(outdir).mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                print(tagline('error', '创建输出目录失败：%s' % exc), file=self.log)
                return
        QDesktopServices.openUrl(QUrl.fromLocalFile(outdir))