# -*- coding: utf-8 -*-
"""PyQt6 OPPO 固件解密页：选择固件、输出格式与后台解密。"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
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

from ...core import oppo_decrypt
from ...core.logtag import tagline
from . import theme
from .dialogs import show_info
from .widgets import (
    Card,
    LogHub,
    LogPanel,
    PageHeader,
    SegmentedControl,
    divider,
    label,
    make_button,
)


_FORMAT_NAMES = {
    'ofp_qc_zip': '高通 QC OFP（ZIP 容器）',
    'ofp_qc': '高通 QC OFP（加密镜像流）',
    'ofp_mtk': '联发科 OFP',
    'ozip': 'OPPO OZIP（AES 加密）',
    'ops': 'OPPO OPS',
}


class OPPOPage(QWidget):
    decryptFinished = pyqtSignal(bool, str, str)
    runningChanged = pyqtSignal(bool)

    def __init__(self, log_hub: LogHub, parent=None):
        super().__init__(parent)
        self.log = log_hub
        self.is_running = False
        self.last_outdir = None
        self._status_tone = 'muted'
        self._format_tone = 'muted'
        self._build_ui()
        self.decryptFinished.connect(self._on_decrypt_finished)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        root.addWidget(PageHeader(
            'OPPO 固件解密',
            '解密 OPPO / Realme / OnePlus 的 OFP、OZIP、OPS 固件，支持展开为分区镜像或直接输出卡刷包。',
        ))

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(16)
        root.addLayout(content, 1)

        # ---------------- 左列 ----------------
        left = QWidget()
        left.setFixedWidth(450)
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

        # 固件文件卡片
        file_card = Card('固件文件', '选择 .ofp / .ozip / .ops 固件文件', icon_name='file')
        file_row = QHBoxLayout()
        file_row.setContentsMargins(0, 0, 0, 0)
        file_row.setSpacing(8)
        self.fw_edit = QLineEdit()
        self.fw_edit.setPlaceholderText('点击右侧按钮选择 OPPO 系固件...')
        self.fw_edit.editingFinished.connect(self._update_format_hint)
        self.browse_btn = make_button('选择', icon_name='folder', icon_size=14)
        self.browse_btn.setMinimumWidth(78)
        self.browse_btn.clicked.connect(self._browse)
        file_row.addWidget(self.fw_edit, 1)
        file_row.addWidget(self.browse_btn)
        file_card.body.addLayout(file_row)
        self.format_label = label('未选择固件', 'InfoText', wrap=True)
        file_card.body.addWidget(self.format_label)
        cards.addWidget(file_card)

        # 输出类型卡片
        out_card = Card('输出类型', '选择解密产物的组织方式', icon_name='download')
        self.output_segment = SegmentedControl(
            [('展开为 img 镜像', 'img'), ('zip 卡刷包（不展开）', 'zip')], current='img')
        out_card.body.addWidget(self.output_segment)
        out_card.body.addWidget(label(
            'img：展开并转换分区镜像；zip：直接输出解密卡刷包。\n'
            'zip 输出仅对 OZIP / 高通 QC zip 型生效，其余格式会自动回退为 img 输出。',
            'InfoText', wrap=True))
        cards.addWidget(out_card)

        # 说明卡片
        info_card = Card('说明', icon_name='info')
        for text in (
            '• 支持 OFP（联发科 / 高通 QC）、OZIP、OPS 固件格式。',
            '• 输出目录自动创建在程序目录的 out/<时间戳>/ 下。',
            '• 解密过程只读取源固件，不会改动原始文件。',
        ):
            info_card.body.addWidget(label(text, 'InfoText', wrap=True))
        cards.addWidget(info_card)
        cards.addStretch(1)

        scroll.setWidget(wrap)
        left_layout.addWidget(scroll, 1)

        self.status_label = label('就绪：选择固件文件后点击“开始解密”', 'InfoText', wrap=True)
        left_layout.addWidget(self.status_label)

        self.start_btn = make_button('开始解密', 'primary', icon_name='key', min_height=46)
        self.start_btn.setStyleSheet('font-size: 11pt; font-weight: 700;')
        self.start_btn.clicked.connect(self._start)
        left_layout.addWidget(self.start_btn)
        self.open_out_btn = make_button('打开输出目录', icon_name='folder', min_height=38)
        self.open_out_btn.clicked.connect(self._open_output)
        left_layout.addWidget(self.open_out_btn)
        content.addWidget(left)

        # ---------------- 右列：日志 ----------------
        self.log_panel = LogPanel(self.log, subtitle='固件解密输出 · 支持按类别筛选')
        content.addWidget(self.log_panel, 1)

    # ------------------------------------------------------------------
    # 辅助
    # ------------------------------------------------------------------
    def _set_status(self, text, tone='muted'):
        colors = {
            'muted': theme.MUTED,
            'success': theme.SUCCESS,
            'error': theme.DANGER,
            'info': theme.ACCENT_TEXT,
        }
        self._status_tone = tone
        self.status_label.setText(text)
        self.status_label.setStyleSheet(
            'color: %s; font-size: 9pt; background: transparent;' % colors.get(tone, theme.MUTED))

    def _apply_format_style(self):
        if self._format_tone == 'info':
            self.format_label.setStyleSheet(
                'color: %s; font-size: 9pt; background: transparent;' % theme.ACCENT_TEXT)
        elif self._format_tone == 'warning':
            self.format_label.setStyleSheet(
                'color: %s; font-size: 9pt; background: transparent;' % theme.WARNING)
        else:
            self.format_label.setStyleSheet('')

    def refresh_theme(self):
        if hasattr(self, 'status_label'):
            self._set_status(self.status_label.text(), self._status_tone)
        if hasattr(self, 'format_label'):
            self._apply_format_style()

    def _browse(self):
        start = self.fw_edit.text().strip().strip('"')
        directory = str(Path(start).parent) if start and Path(start).parent.is_dir() else ''
        f, _ = QFileDialog.getOpenFileName(
            self, '选择 OPPO 系固件', directory,
            'OPPO 系固件 (*.ofp *.ozip *.ops);;所有文件 (*.*)')
        if f:
            self.fw_edit.setText(f)
            self._set_status('已选择：' + os.path.basename(f))
            print('【OPPO解密】已选择固件：%s' % f, file=self.log)
            self._update_format_hint()

    def _update_format_hint(self):
        fw = self.fw_edit.text().strip().strip('"')
        if not fw or not Path(fw).is_file():
            self.format_label.setText('未选择固件')
            self._format_tone = 'muted'
            self._apply_format_style()
            return
        try:
            fmt = oppo_decrypt.detect_format(fw)
        except Exception:  # noqa: BLE001
            fmt = None
        if fmt:
            text = '识别格式：%s' % _FORMAT_NAMES.get(fmt, fmt)
            self.format_label.setText(text)
            self._format_tone = 'info'
            self._apply_format_style()
        else:
            self.format_label.setText('未能识别固件格式（仍可尝试解密）')
            self._format_tone = 'warning'
            self._apply_format_style()

    def _set_running(self, running):
        self.is_running = bool(running)
        self.start_btn.setEnabled(not running)
        self.start_btn.setText('解密中...' if running else '开始解密')
        self.open_out_btn.setEnabled(not running)
        self.runningChanged.emit(self.is_running)

    def _open_output(self):
        """打开输出目录：未执行过任务时打开 out/，执行过任务则打开最近的时间戳目录。"""
        outdir = self.last_outdir
        if not outdir or not Path(outdir).is_dir():
            outdir = os.path.join(os.getcwd(), 'out')
            try:
                os.makedirs(outdir, exist_ok=True)
            except OSError as exc:
                print(tagline('error', '创建输出目录失败：%s' % exc), file=self.log)
                return
        QDesktopServices.openUrl(QUrl.fromLocalFile(outdir))

    # ------------------------------------------------------------------
    # 解密流程
    # ------------------------------------------------------------------
    def _start(self):
        if self.is_running:
            return
        fw = self.fw_edit.text().strip().strip('"')
        if not fw or not Path(fw).is_file():
            print(tagline('warn', '请先选择固件文件（.ofp/.ozip/.ops）'), file=self.log)
            self._set_status('请先选择固件文件', 'error')
            return

        out_type = 'zip' if self.output_segment.value() == 'zip' else 'img'
        # zip 输出仅对 OZIP / 高通 QC zip 型生效；其余格式为分区镜像流，弹窗提示并回退 img
        if out_type == 'zip':
            try:
                fmt = oppo_decrypt.detect_format(fw)
            except Exception:  # noqa: BLE001
                fmt = None
            if fmt not in ('ozip', 'ofp_qc_zip'):
                show_info(
                    self, '提示',
                    'zip 输出仅对 OZIP 或高通 QC zip 型生效；\n'
                    'MTK OFP / OPS / 加密型 QC OFP 为分区镜像流，本次仍按 img 输出。')
                out_type = 'img'
                self.output_segment.set_value('img')

        ts = time.strftime('%Y%m%d-%H：%M：%S')
        outdir = os.path.join(os.getcwd(), 'out', ts)
        try:
            os.makedirs(outdir, exist_ok=True)
        except OSError as exc:
            print(tagline('error', '创建输出目录失败：%s' % exc), file=self.log)
            self._set_status('创建输出目录失败', 'error')
            return

        self.last_outdir = outdir
        self._set_running(True)
        self._set_status('正在解密，请稍候...')
        print('', file=self.log)
        print('=' * 60, file=self.log)
        print('【OPPO解密】开始解密，输出目录：%s，输出类型：%s' % (
            outdir,
            'zip 卡刷包（不展开）' if out_type == 'zip' else 'img 镜像（展开并转换分区镜像）'
        ), file=self.log)

        def task():
            try:
                ok = oppo_decrypt.decrypt(fw, outdir, self.log, out_type=out_type)
                msg = '解密完成' if ok else '解密失败，请查看日志'
            except Exception as exc:  # noqa: BLE001
                ok = False
                msg = '解密异常：%s' % exc
                print(tagline('error', '【解密异常】%s' % exc), file=self.log)
            self.decryptFinished.emit(bool(ok), msg, outdir)

        threading.Thread(target=task, daemon=True).start()

    def _on_decrypt_finished(self, ok, msg, outdir):
        self.last_outdir = outdir or self.last_outdir
        self._set_running(False)
        self._set_status(msg, 'success' if ok else 'error')
        if self.last_outdir and Path(self.last_outdir).is_dir():
            self.open_out_btn.setEnabled(True)