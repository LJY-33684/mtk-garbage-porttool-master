# -*- coding: utf-8 -*-
"""PyQt6 对话框：移植文件选择与统一消息确认框。"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...core.configs import support_chipset_portstep
from . import theme
from .widgets import Card, SegmentedControl, label, make_button


# 底包文件夹自动识别：按用户常见命名及优先级匹配（大小写不敏感）
BASE_BOOT_NAMES = ('boot.img', 'boot.bin', 'bootimg.img', 'bootimg.bin')
BASE_SYSTEM_NAMES = ('system.img', 'system.bin', 'android.img', 'android.bin')
BASE_RECOVERY_NAMES = ('recovery.img', 'recovery.bin') + BASE_BOOT_NAMES


def detect_base_files(folder, recovery=False):
    """在底包文件夹中识别 boot / system 镜像，返回 ``{'boot': 路径, 'system': 路径}``。

    支持 boot.img/bin、system.img/bin、BOOTIMG.img/bin、ANDROID.img/bin（大小写不敏感），
    Recovery 模式额外优先识别 recovery.img/bin；未找到的项返回空字符串。
    """
    result = {'boot': '', 'system': ''}
    if not folder:
        return result
    root = Path(folder)
    if not root.is_dir():
        return result
    try:
        entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return result
    by_name = {}
    for entry in entries:
        try:
            if entry.is_file():
                by_name.setdefault(entry.name.lower(), entry)
        except OSError:
            continue
    boot_names = BASE_RECOVERY_NAMES if recovery else BASE_BOOT_NAMES
    for name in boot_names:
        matched = by_name.get(name)
        if matched is not None:
            result['boot'] = str(matched.resolve())
            break
    for name in BASE_SYSTEM_NAMES:
        matched = by_name.get(name)
        if matched is not None:
            result['system'] = str(matched.resolve())
            break
    return result


def _file_row(label_text, file_filter='所有文件 (*.*)'):
    """构建「标签 + 路径输入框 + 选择文件」一行。"""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    lbl = QLabel(label_text)
    lbl.setObjectName('FieldLabel')
    lbl.setMinimumWidth(132)
    edit = QLineEdit()
    edit.setPlaceholderText('点击右侧按钮选择文件...')
    btn = make_button('选择文件', icon_name='folder', icon_color=theme.TEXT_SECONDARY, icon_size=15)
    btn.setMinimumWidth(96)
    layout.addWidget(lbl)
    layout.addWidget(edit, 1)
    layout.addWidget(btn)
    return row, edit, btn


class FileSelectDialog(QDialog):
    """移植文件选择弹窗：按方案模式（普通 / Recovery / kernel-only）展示底包与移植包两个分区。"""

    def __init__(self, parent, pack_type, chipset=None):
        super().__init__(parent)
        self.pack_type = pack_type
        self.setModal(True)
        self.setMinimumWidth(720)
        flags = {}
        if chipset:
            flags = support_chipset_portstep.get(chipset, {}).get('flags', {})
        self.is_recovery = bool(flags.get('recovery_only_mode', False))
        self.is_kernel_only = bool(flags.get('kernel_only_mode', False))
        self._source_type = 'zip'
        self._base_folder = ''

        if self.is_recovery:
            title = '选择 Recovery 镜像'
            subtitle = '底包 Recovery 提供与设备匹配的内核与 boot 参数，移植 Recovery 提供第三方 ramdisk（如 TWRP）。'
            base_caption_text = '底包：设备的原厂包，提供与设备匹配的 Recovery 内核与 boot 参数。'
            port_caption_text = '移植包：目标 Recovery 镜像（如 TWRP 的第三方 ramdisk）。'
        elif self.is_kernel_only:
            title = '选择移植内核镜像'
            subtitle = '仅移植内核只需底包 boot 与移植源 boot，输出 boot.img（无需 system）。'
            base_caption_text = '底包：设备的原厂包，提供与设备匹配的 boot 内核与硬件配置。'
            port_caption_text = '移植包：目标系统的 boot 镜像，提供要移植的内核与 ramdisk。'
        else:
            title = '选择底包与移植源'
            subtitle = '底包提供硬件配置与内核，移植源提供要适配的系统与驱动文件。'
            base_caption_text = '底包：设备的原厂包，提供与设备匹配的内核、驱动和硬件配置。'
            port_caption_text = '移植包：目标系统的包，提供要移植到设备上的系统与驱动文件。'
        self.setWindowTitle(title)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet('font-size:16pt; font-weight:700; color:%s;' % theme.TEXT)
        root.addWidget(title_lbl)
        sub_lbl = label(subtitle, 'Muted', wrap=True)
        root.addWidget(sub_lbl)

        # ---------------- 底包区域 ----------------
        self.base_card = Card('底包', icon_name='folder')
        self.base_folder_btn = make_button(
            '选择文件夹', icon_name='folder', icon_color=theme.TEXT_SECONDARY, icon_size=15)
        self.base_folder_btn.setObjectName('BaseFolderButton')
        self.base_folder_btn.setToolTip(
            '选择底包文件夹，自动识别 boot.img/bin、system.img/bin、BOOTIMG.img/bin、ANDROID.img/bin')
        self.base_folder_btn.clicked.connect(self._choose_base_folder)
        self.base_card.add_header_widget(self.base_folder_btn)

        self.base_boot_row, self.base_boot_edit, self.base_boot_btn = _file_row(
            '底包 boot 镜像', 'Boot/Recovery 镜像 (*.img *.bin);;所有文件 (*.*)')
        self.base_sys_row, self.base_sys_edit, self.base_sys_btn = _file_row(
            '底包 system 镜像', 'System 镜像 (*.img *.bin);;所有文件 (*.*)')

        # 预填 base 目录中已有的底包（与旧版行为一致）
        base_sys = Path('base/system.img')
        base_boot = Path('base/boot.img')
        if not self.is_recovery and base_boot.exists():
            self.base_boot_edit.setText(str(base_boot.resolve()))
        if self.is_recovery and base_boot.exists():
            self.base_boot_edit.setText(str(base_boot.resolve()))
        if base_sys.exists():
            self.base_sys_edit.setText(str(base_sys.resolve()))

        for row in (self.base_boot_row, self.base_sys_row):
            self.base_card.body.addWidget(row)
        self.base_scan_label = label('', 'Muted', wrap=True)
        self.base_scan_label.setVisible(False)
        self.base_card.body.addWidget(self.base_scan_label)
        self.base_caption = label(base_caption_text, 'Muted', wrap=True)
        self.base_card.body.addWidget(self.base_caption)
        root.addWidget(self.base_card)

        # ---------------- 移植包区域（与底包分区） ----------------
        self.port_card = Card('移植包', icon_name='file')
        self.port_zip_row, self.port_zip_edit, self.port_zip_btn = _file_row(
            '移植包 (zip)', '移植包 ZIP (*.zip);;所有文件 (*.*)')
        self.port_boot_row, self.port_boot_edit, self.port_boot_btn = _file_row(
            '移植用 boot.img', 'Boot/Recovery 镜像 (*.img *.bin);;所有文件 (*.*)')
        self.port_sys_row, self.port_sys_edit, self.port_sys_btn = _file_row(
            '移植用 system.img', 'System 镜像 (*.img *.bin);;所有文件 (*.*)')

        # Recovery 模式改标签
        if self.is_recovery:
            self._set_row_label(self.base_boot_row, '底包 Recovery 镜像')
            self._set_row_label(self.port_boot_row, '移植 Recovery 镜像')

        # 移植源类型（仅 img 输出时提供 zip / 单镜像切换）
        self.source_segment = None
        if not self.is_recovery and (self.is_kernel_only or self.pack_type == 'img'):
            src_wrap = QWidget()
            src_layout = QHBoxLayout(src_wrap)
            src_layout.setContentsMargins(0, 2, 0, 2)
            src_layout.setSpacing(8)
            src_lbl = QLabel('移植源类型')
            src_lbl.setObjectName('FieldLabel')
            src_lbl.setMinimumWidth(132)
            self.source_segment = SegmentedControl(
                [('zip 卡刷包', 'zip'), ('单独 img 镜像', 'img')], current='zip')
            self.source_segment.valueChanged.connect(self._on_source_changed)
            src_layout.addWidget(src_lbl)
            src_layout.addWidget(self.source_segment, 0)
            src_layout.addStretch(1)
            self.port_card.body.addWidget(src_wrap)

        for row in (self.port_zip_row, self.port_boot_row, self.port_sys_row):
            self.port_card.body.addWidget(row)

        self.tip_label = label('', 'Muted', wrap=True)
        self.port_card.body.addWidget(self.tip_label)
        self.port_caption = label(port_caption_text, 'Muted', wrap=True)
        self.port_card.body.addWidget(self.port_caption)
        root.addWidget(self.port_card)

        # 事件绑定
        self.base_boot_btn.clicked.connect(lambda: self._browse(
            self.base_boot_edit, '选择底包 boot 镜像', 'Boot/Recovery 镜像 (*.img *.bin);;所有文件 (*.*)'))
        self.base_sys_btn.clicked.connect(lambda: self._browse(
            self.base_sys_edit, '选择底包 system 镜像', 'System 镜像 (*.img *.bin);;所有文件 (*.*)'))
        self.port_zip_btn.clicked.connect(lambda: self._browse(
            self.port_zip_edit, '选择移植包', '移植包 ZIP (*.zip);;所有文件 (*.*)'))
        self.port_boot_btn.clicked.connect(lambda: self._browse(
            self.port_boot_edit, '选择移植用 boot 镜像', 'Boot/Recovery 镜像 (*.img *.bin);;所有文件 (*.*)'))
        self.port_sys_btn.clicked.connect(lambda: self._browse(
            self.port_sys_edit, '选择移植用 system 镜像', 'System 镜像 (*.img *.bin);;所有文件 (*.*)'))

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 2, 0, 0)
        bottom.addStretch(1)
        cancel_btn = make_button('取消')
        cancel_btn.setMinimumWidth(92)
        ok_btn = make_button('确定', 'primary')
        ok_btn.setMinimumWidth(104)
        ok_btn.setDefault(True)
        cancel_btn.clicked.connect(self.reject)
        ok_btn.clicked.connect(self.accept)
        bottom.addWidget(cancel_btn)
        bottom.addWidget(ok_btn)
        root.addLayout(bottom)

        self._apply_mode()

    @staticmethod
    def _set_row_label(row, text):
        for child in row.findChildren(QLabel):
            child.setText(text)
            break

    def _browse(self, edit, title, file_filter):
        start = edit.text().strip()
        directory = str(Path(start).parent) if start and Path(start).parent.exists() else ''
        path, _ = QFileDialog.getOpenFileName(self, title, directory, file_filter)
        if path:
            edit.setText(path)

    def _choose_base_folder(self):
        """选择底包文件夹并自动回填识别到的 boot / system 镜像。"""
        start = ''
        for edit in (self.base_boot_edit, self.base_sys_edit):
            value = edit.text().strip()
            if value:
                parent = Path(value).parent
                if parent.is_dir():
                    start = str(parent)
                    break
        if not start and self._base_folder and Path(self._base_folder).is_dir():
            start = self._base_folder
        folder = QFileDialog.getExistingDirectory(
            self, '选择底包文件夹（自动识别 boot / system 镜像）', start)
        if not folder:
            return
        self._base_folder = folder
        self._apply_base_folder(folder)

    def _apply_base_folder(self, folder):
        found = detect_base_files(folder, recovery=self.is_recovery)
        boot = found.get('boot', '')
        system = found.get('system', '')
        self.base_boot_edit.setText(boot)
        self.base_sys_edit.setText(system)

        need_system = not self.is_recovery and not self.is_kernel_only
        names = []
        missing = []
        if boot:
            names.append(Path(boot).name)
        else:
            missing.append('Recovery/boot' if self.is_recovery else 'boot')
        if need_system:
            if system:
                names.append(Path(system).name)
            else:
                missing.append('system')
        if names and not missing:
            text = '已识别底包：' + '、'.join(names)
            tone = 'ok'
        elif names:
            text = '已识别底包：%s；未找到 %s 镜像' % ('、'.join(names), '、'.join(missing))
            tone = 'warn'
        else:
            expect = 'Recovery/boot' if self.is_recovery else ('boot' if not need_system else 'boot / system')
            text = '未在该文件夹识别到底包镜像（需要 %s，支持 boot.img/bin、system.img/bin、BOOTIMG.img/bin、ANDROID.img/bin）' % expect
            tone = 'error'
        self._set_base_scan(text, tone)

    def _set_base_scan(self, text, tone='muted'):
        colors = {
            'muted': theme.MUTED,
            'ok': theme.ACCENT_TEXT,
            'warn': theme.WARNING,
            'error': theme.DANGER,
        }
        self.base_scan_label.setText(text)
        self.base_scan_label.setStyleSheet(
            'color:%s; font-size:8.5pt; background:transparent;' % colors.get(tone, theme.MUTED))
        self.base_scan_label.setVisible(bool(text))

    def _on_source_changed(self, value):
        self._source_type = value
        self._apply_mode()

    def _apply_mode(self):
        """根据模式与移植源类型显示对应行。"""
        if self.is_recovery:
            self.base_boot_row.setVisible(True)
            self.base_sys_row.setVisible(False)
            self.port_zip_row.setVisible(False)
            self.port_boot_row.setVisible(True)
            self.port_sys_row.setVisible(False)
            self.tip_label.setText('说明：仅支持输出 img 镜像。')
            self.tip_label.setVisible(True)
            self._source_type = 'img'
            return

        if self.is_kernel_only:
            self.base_boot_row.setVisible(True)
            self.base_sys_row.setVisible(False)
            if self._source_type == 'zip':
                self.port_zip_row.setVisible(True)
                self.port_boot_row.setVisible(False)
                self.port_sys_row.setVisible(False)
            else:
                self.port_zip_row.setVisible(False)
                self.port_boot_row.setVisible(True)
                self.port_sys_row.setVisible(False)
            self.tip_label.setText('说明：仅移植内核只需底包 boot 与移植源 boot，输出 boot.img（无需 system）。')
            self.tip_label.setVisible(True)
            return

        self.base_boot_row.setVisible(True)
        self.base_sys_row.setVisible(True)
        if self.pack_type == 'zip':
            self._source_type = 'zip'
            self.port_zip_row.setVisible(True)
            self.port_boot_row.setVisible(False)
            self.port_sys_row.setVisible(False)
            self.tip_label.setText('提示：输出 zip 时仅支持 zip 格式的移植源。')
            self.tip_label.setVisible(True)
        else:
            if self._source_type == 'zip':
                self.port_zip_row.setVisible(True)
                self.port_boot_row.setVisible(False)
                self.port_sys_row.setVisible(False)
            else:
                self.port_zip_row.setVisible(False)
                self.port_boot_row.setVisible(True)
                self.port_sys_row.setVisible(True)
            self.tip_label.setVisible(False)

    def selected_files(self):
        """返回 (baseboot, basesys, port_source, source_type)，与旧版 FileChooser.get() 一致。"""
        base_boot = self.base_boot_edit.text().strip()
        base_sys = self.base_sys_edit.text().strip()
        port_zip = self.port_zip_edit.text().strip()
        port_boot = self.port_boot_edit.text().strip()
        port_sys = self.port_sys_edit.text().strip()
        if self.is_recovery:
            return [base_boot, '', port_boot, 'img']
        if self.is_kernel_only:
            if self._source_type == 'zip':
                return [base_boot, '', port_zip, 'zip']
            return [base_boot, '', (port_boot, ''), 'img']
        if self.pack_type == 'zip':
            return [base_boot, base_sys, port_zip, 'zip']
        if self._source_type == 'zip':
            return [base_boot, base_sys, port_zip, 'zip']
        return [base_boot, base_sys, (port_boot, port_sys), 'img']


def _message_box(parent, title, text, icon, buttons, default_index=0):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(icon)
    added = []
    for i, (label_text, role) in enumerate(buttons):
        btn = box.addButton(label_text, role)
        added.append(btn)
        if i == default_index:
            box.setDefaultButton(btn)
    box.exec()
    return added, box.clickedButton()


def confirm(parent, title, text, ok_text='确定', cancel_text='取消', danger=False):
    """统一确认框，返回用户是否点击了确认。"""
    icon = QMessageBox.Icon.Warning if danger else QMessageBox.Icon.Question
    added, clicked = _message_box(parent, title, text, icon, [
        (cancel_text, QMessageBox.ButtonRole.RejectRole),
        (ok_text, QMessageBox.ButtonRole.AcceptRole),
    ], default_index=0)
    return clicked is added[1]


def show_info(parent, title, text):
    _message_box(parent, title, text, QMessageBox.Icon.Information, [
        ('知道了', QMessageBox.ButtonRole.AcceptRole),
    ])


def show_warning(parent, title, text):
    _message_box(parent, title, text, QMessageBox.Icon.Warning, [
        ('知道了', QMessageBox.ButtonRole.AcceptRole),
    ])


def show_error(parent, title, text):
    _message_box(parent, title, text, QMessageBox.Icon.Critical, [
        ('知道了', QMessageBox.ButtonRole.AcceptRole),
    ])