# -*- coding: utf-8 -*-
"""PyQt6 系统移植页：方案选择、移植条目、输出选项与运行日志。"""
from __future__ import annotations

import copy
import platform
import sys
import threading
import traceback
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...core.configs import global_flags, support_chipset, support_chipset_portstep
from ...core.logtag import tagline
from ...core.utils import portutils, tool_version
from . import theme
from .dialogs import FileSelectDialog
from .labels import ITEM_LABEL, port_schemes
from .widgets import (
    Badge,
    Card,
    CheckRow,
    LogHub,
    LogPanel,
    PageHeader,
    SegmentedControl,
    ThemedComboBox,
    divider,
    label,
    make_button,
)


class PortPage(QWidget):
    runningChanged = pyqtSignal(bool)
    portFinished = pyqtSignal()
    outputDirReady = pyqtSignal(str)

    def __init__(self, log_hub: LogHub, parent=None):
        super().__init__(parent)
        self.log = log_hub
        self.is_running = False
        self.last_outdir = None
        self.item = []  # [(key, CheckRow)]
        self._ghwc_warned = False
        self._magisk_visible = True

        self._schemes = port_schemes(support_chipset, support_chipset_portstep)
        if not self._schemes:
            self._schemes = list(support_chipset)
        self._build_ui()
        self.portFinished.connect(self._on_port_finished)

        self.chipset_combo.blockSignals(True)
        from ... import translator as _translator
        for name in self._schemes:
            # 显示译文，itemData 保留原始方案键（供配置查找与 CLI/壳接口稳定）
            self.chipset_combo.addItem(_translator.translate_text(name), name)
        self.chipset_combo.blockSignals(False)
        self._load_scheme(self._schemes[0], initial=True)

        print(
            'MTK 移植工具已启动 | Python %s | %s %s' % (
                sys.version.split()[0], platform.system(), platform.machine()),
            file=self.log,
        )

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        header = PageHeader(
            '系统移植',
            '选择目标方案与要替换的条目，生成适配当前设备的可刷入移植包。',
        )
        header.add_right(Badge('v' + tool_version, 'info'))
        root.addWidget(header)

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(16)
        root.addLayout(content, 1)

        # ---------------- 左列：配置 ----------------
        left = QWidget()
        left.setFixedWidth(424)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        self.left_scroll = QScrollArea()
        self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        settings_wrap = QWidget()
        settings_layout = QVBoxLayout(settings_wrap)
        settings_layout.setContentsMargins(0, 0, 6, 0)
        settings_layout.setSpacing(10)

        # 方案卡片
        scheme_card = Card('移植方案', '选择与设备平台、内核版本对应的移植方案', icon_name='chip')
        self.chipset_combo = ThemedComboBox()
        self.chipset_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        # 方案名称可能很长（含芯片与内核说明），按最小内容长度布局，避免撑宽左列导致卡片内容被裁切
        self.chipset_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.chipset_combo.setMinimumContentsLength(12)
        self.chipset_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.chipset_combo.setMinimumWidth(0)
        self.chipset_combo.currentTextChanged.connect(self._on_scheme_changed)
        scheme_card.body.addWidget(self.chipset_combo)
        settings_layout.addWidget(scheme_card)

        # 移植条目卡片
        items_card = Card('移植条目', '根据设备情况勾选需要替换或修复的项目', icon_name='spark')
        self.select_all = CheckRow('全选', checked=False, compact=True, tristate=True,
                                   auto_toggle=False, checkbox=True)
        self.select_all.setMinimumWidth(84)
        self.select_all.clicked.connect(self._on_select_all)
        items_card.add_header_widget(self.select_all)
        self.items_scroll = QScrollArea()
        self.items_scroll.setWidgetResizable(True)
        self.items_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.items_scroll.setFixedHeight(178)
        self.items_container = QWidget()
        self.items_layout = QVBoxLayout(self.items_container)
        self.items_layout.setContentsMargins(0, 0, 4, 0)
        self.items_layout.setSpacing(1)
        self.items_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.items_scroll.setWidget(self.items_container)
        self.items_scroll.viewport().installEventFilter(self)
        items_card.body.addWidget(self.items_scroll)
        settings_layout.addWidget(items_card)

        # 输出与附加选项卡片
        opts_card = Card('输出与附加选项', '控制最终产物格式与附加处理', icon_name='file')
        out_row = QHBoxLayout()
        out_row.setContentsMargins(0, 0, 0, 0)
        out_row.setSpacing(8)
        out_row.addWidget(label('输出类型', 'FieldLabel'))
        out_row.addStretch(1)
        self.output_segment = SegmentedControl(
            [('zip 卡刷包', 'zip'), ('img 镜像', 'img')], current='zip')
        self.output_segment.setMinimumWidth(210)
        self.output_segment.valueChanged.connect(self._on_output_changed)
        self._last_normal_output = 'zip'
        out_row.addWidget(self.output_segment)
        opts_card.body.addLayout(out_row)
        self.output_hint = label('', 'InfoText', wrap=True)
        self.output_hint.setVisible(False)
        opts_card.body.addWidget(self.output_hint)

        opts_card.body.addWidget(divider())

        self.magisk_check = CheckRow('修补 Magisk', compact=True)
        self.magisk_check.toggled.connect(self._on_magisk_toggled)
        opts_card.body.addWidget(self.magisk_check)
        self.magisk_box = QWidget()
        magisk_layout = QVBoxLayout(self.magisk_box)
        magisk_layout.setContentsMargins(34, 0, 0, 2)
        magisk_layout.setSpacing(6)
        arch_row = QHBoxLayout()
        arch_row.setContentsMargins(0, 0, 0, 0)
        arch_row.setSpacing(8)
        arch_row.addWidget(label('目标架构', 'FieldLabel'))
        arch_row.addStretch(1)
        self.magisk_arch_combo = ThemedComboBox()
        self.magisk_arch_combo.addItems(['arm64', 'arm', 'x86', 'x86_64'])
        self.magisk_arch_combo.setFixedWidth(120)
        arch_row.addWidget(self.magisk_arch_combo)
        magisk_layout.addLayout(arch_row)
        apk_row = QHBoxLayout()
        apk_row.setContentsMargins(0, 0, 0, 0)
        apk_row.setSpacing(8)
        self.magisk_apk_edit = QLineEdit('magisk.apk')
        self.magisk_apk_edit.setPlaceholderText('选择 magisk.apk 路径')
        self.magisk_apk_browse = make_button('选择', icon_name='folder', icon_size=14)
        self.magisk_apk_browse.setMinimumWidth(78)
        self.magisk_apk_browse.clicked.connect(self._browse_magisk_apk)
        apk_row.addWidget(self.magisk_apk_edit, 1)
        apk_row.addWidget(self.magisk_apk_browse)
        magisk_layout.addLayout(apk_row)
        self.magisk_box.setVisible(False)
        opts_card.body.addWidget(self.magisk_box)

        opts_card.body.addWidget(divider())
        self.clean_base_check = CheckRow('完成后清除 base 缓存目录', compact=True)
        opts_card.body.addWidget(self.clean_base_check)
        settings_layout.addWidget(opts_card)

        warn = label(
            '刷机有风险，操作前务必备份原系统；即使移植后能正常开机，也请保留原厂固件以备恢复。',
            'WarningText', wrap=True)
        settings_layout.addWidget(warn)
        settings_layout.addStretch(1)

        self.left_scroll.setWidget(settings_wrap)
        left_layout.addWidget(self.left_scroll, 1)

        # 操作按钮区（固定在左列底部）
        self.port_button = make_button('一键移植', 'primary', icon_name='bolt', min_height=46)
        self.port_button.setStyleSheet('font-size: 11pt; font-weight: 700;')
        self.port_button.clicked.connect(self._start_port)
        left_layout.addWidget(self.port_button)
        self.open_out_btn = make_button('打开输出目录', icon_name='folder', min_height=38)
        self.open_out_btn.clicked.connect(self._open_last_outdir)
        left_layout.addWidget(self.open_out_btn)
        content.addWidget(left)

        # ---------------- 右列：日志 ----------------
        self.log_panel = LogPanel(self.log, subtitle='移植过程输出 · 支持按类别筛选')
        content.addWidget(self.log_panel, 1)

    # ------------------------------------------------------------------
    # 方案与条目
    # ------------------------------------------------------------------
    def current_chipset(self):
        data = self.chipset_combo.currentData()
        if isinstance(data, str) and data:
            return data
        return self.chipset_combo.currentText()

    def _current_flags(self):
        return support_chipset_portstep.get(self.current_chipset(), {}).get('flags', {})

    def _on_scheme_changed(self, select=None):
        chipset = self.current_chipset()
        if chipset:
            self._load_scheme(chipset)

    def eventFilter(self, obj, event):  # noqa: N802
        if obj is self.items_scroll.viewport() and event.type() in (
                QEvent.Type.Resize, QEvent.Type.Show):
            QTimer.singleShot(0, self._fit_items_height)
        return super().eventFilter(obj, event)

    def _fit_items_height(self):
        """按当前可用宽度计算换行后的真实内容高度，避免滚动到底部出现大片空位。"""
        if not hasattr(self, 'items_container'):
            return
        width = self.items_container.width()
        if width <= 0:
            width = self.items_scroll.viewport().width()
        if width <= 0:
            return
        height = self.items_layout.heightForWidth(width)
        if height <= 0:
            height = self.items_layout.sizeHint().height()
        viewport_height = self.items_scroll.viewport().height()
        target = max(int(height), int(viewport_height))
        if (self.items_container.height() != target
                or self.items_container.minimumHeight() != target
                or self.items_container.maximumHeight() != target):
            self.items_container.setFixedHeight(target)

    def _clear_items(self):
        while self.items_layout.count():
            item = self.items_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.item = []

    def _load_scheme(self, select, initial=False):
        """加载选中芯片类型对应的移植条目。"""
        from ... import translator as _translator
        print('选中移植方案为%s...' % _translator.translate_text(select), file=self.log)
        cfg = support_chipset_portstep.get(select, {})
        flags = cfg.get('flags', {})
        item_dict = {
            k: v for k, v in flags.items()
            if k not in ('recovery_only_mode', 'kernel_only_mode',
                         'lk_patch_mode', 'oppo_decrypt_mode', 'legacy345_mode')
        }
        is_rec = bool(flags.get('recovery_only_mode', False))
        is_ko = bool(flags.get('kernel_only_mode', False))
        if is_rec or is_ko:
            item_dict.pop('generate_script', None)

        self._clear_items()
        self._ghwc_warned = False

        # M2 修复：切换方案时重置大小策略开关为默认值，避免跨方案继承
        fit_default = bool(global_flags.get('fit_base_size', True))
        ignore_default = bool(global_flags.get('ignore_sysimg_size_limit', False))
        self.fit_base_row = CheckRow('按照底包镜像大小打包', checked=fit_default)
        self.ignore_row = CheckRow('忽略底包镜像大小限制', checked=ignore_default)
        self.items_layout.addWidget(self.fit_base_row)
        self.items_layout.addWidget(self.ignore_row)
        self.items_layout.addWidget(divider())

        for key, default in item_dict.items():
            row = CheckRow(ITEM_LABEL.get(key, key), checked=bool(default))
            row.toggled.connect(lambda _checked, r=row: self._sync_select_all())
            self.item.append([key, row])
            self.items_layout.addWidget(row)

        self._sync_select_all()
        self._apply_scheme_mode(is_rec, is_ko)
        self._fit_items_height()
        QTimer.singleShot(0, self._fit_items_height)

    def _apply_scheme_mode(self, is_rec, is_ko):
        """根据方案模式调整输出类型与 Magisk 区域的可用状态。"""
        if is_rec:
            self.output_segment.set_value('img')
            self.output_segment.setEnabled(False)
            self.output_hint.setText('仅移植 Recovery 模式仅支持 img 镜像输出')
            self.output_hint.setVisible(True)
            self.magisk_check.setVisible(False)
            self.magisk_box.setVisible(False)
            self._magisk_visible = False
        elif is_ko:
            self.output_segment.set_value('img')
            self.output_segment.setEnabled(False)
            self.output_hint.setText('仅移植内核模式仅支持 img 镜像输出')
            self.output_hint.setVisible(True)
            self.magisk_check.setVisible(True)
            self.magisk_box.setVisible(self.magisk_check.isChecked())
            self._magisk_visible = True
        else:
            # 从仅 Recovery / 仅内核模式切回普通方案时，恢复用户原先选择的输出类型
            self.output_segment.setEnabled(True)
            if self._last_normal_output in ('zip', 'img'):
                self.output_segment.set_value(self._last_normal_output)
            self.output_hint.setVisible(False)
            self.magisk_check.setVisible(True)
            self.magisk_box.setVisible(self.magisk_check.isChecked())
            self._magisk_visible = True

    def _on_output_changed(self, value):
        # 记录普通方案下的输出类型，供强制 img 模式切回时恢复
        if self.output_segment.isEnabled():
            self._last_normal_output = value
        # 实际校验在开始移植时进行

    def _on_magisk_toggled(self, checked):
        if self._magisk_visible:
            self.magisk_box.setVisible(bool(checked))

    def _browse_magisk_apk(self):
        start = self.magisk_apk_edit.text().strip()
        directory = str(Path(start).parent) if start and Path(start).parent.exists() else ''
        path, _ = QFileDialog.getOpenFileName(
            self, '选择 Magisk APK', directory, 'Android APK (*.apk);;所有文件 (*.*)')
        if path:
            self.magisk_apk_edit.setText(path)

    def _sync_select_all(self):
        vals = [row.isChecked() for _key, row in self.item]
        if vals and all(vals):
            self.select_all.setChecked(True)
            self.select_all.setPartial(False)
        elif not any(vals):
            self.select_all.setChecked(False)
            self.select_all.setPartial(False)
        else:
            self.select_all.setChecked(False)
            self.select_all.setPartial(True)

        # #159：gralloc 与 hwcomposer 必须成套替换，单独换一个会黑屏
        state = {k: row.isChecked() for k, row in self.item}
        if 'replace_gralloc' in state and 'replace_hwcomposer' in state:
            if state['replace_gralloc'] != state['replace_hwcomposer']:
                if not self._ghwc_warned:
                    print(tagline(
                        'warn',
                        '【警告】gralloc 与 hwcomposer 只勾选了一个：二者必须成套替换，'
                        '只换其中一个会导致黑屏！请保持同时勾选或同时取消。'), file=self.log)
                    self._ghwc_warned = True
            else:
                self._ghwc_warned = False

    def _on_select_all(self):
        if not self.item:
            return
        vals = [row.isChecked() for _key, row in self.item]
        target = not all(vals)
        for _key, row in self.item:
            row.setChecked(target)
        self._sync_select_all()

    # ------------------------------------------------------------------
    # 移植流程
    # ------------------------------------------------------------------
    def _set_running(self, running):
        self.is_running = bool(running)
        self.port_button.setEnabled(not running)
        self.port_button.setText('移植中...' if running else '一键移植')
        self.open_out_btn.setEnabled(not running)
        self.runningChanged.emit(self.is_running)

    def _fail(self, msg):
        print(tagline('error', msg), file=self.log)
        self._set_running(False)

    def _start_port(self):
        """一键移植按钮回调。"""
        if self.is_running:
            print('【提示】移植流程正在执行中，请勿重复点击！', file=self.log)
            return
        if len(self.item) == 0:
            print(tagline('error', 'Error: 移植条目为0，请先加载移植条目！'), file=self.log)
            return

        self._set_running(True)
        print('【提示】开始执行移植流程...', file=self.log)
        try:
            chipset = self.current_chipset()
            flags = self._current_flags()
            is_recovery = bool(flags.get('recovery_only_mode', False))
            is_kernel_only = bool(flags.get('kernel_only_mode', False))
            pack_type = self.output_segment.value()

            if is_recovery and pack_type == 'zip':
                self._fail('错误：仅移植Recovery模式仅支持 img 镜像输出，请将输出类型切换为 img！')
                return

            dlg = FileSelectDialog(self, pack_type, chipset)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                self._set_running(False)
                return
            files = dlg.selected_files()
            baseboot, basesys, port_source, source_type = files

            if pack_type == 'zip' and source_type != 'zip':
                self._fail('错误：输出zip卡刷包时仅支持zip格式的移植源！')
                return

            if is_recovery:
                if not (baseboot != '' and Path(baseboot).exists()):
                    self._fail('底包Recovery镜像未选择或不存在')
                    return
                if not (port_source != '' and Path(port_source).exists()):
                    self._fail('移植Recovery镜像未选择或不存在')
                    return
            elif is_kernel_only:
                if not (baseboot != '' and Path(baseboot).exists()):
                    self._fail('底包boot镜像未选择或不存在')
                    return
            else:
                for file_path in [baseboot, basesys]:
                    if not file_path or not Path(file_path).exists():
                        self._fail('文件%s未选择或不存在' % file_path)
                        return

            if is_recovery:
                pass
            elif is_kernel_only:
                if source_type == 'zip':
                    if not port_source or not Path(port_source).exists():
                        self._fail('移植包%s未选择或不存在' % port_source)
                        return
                else:
                    portboot, _portsys = port_source
                    if not portboot or not Path(portboot).exists():
                        self._fail('移植用boot.img未选择或不存在')
                        return
            elif source_type == 'zip':
                if not port_source or not Path(port_source).exists():
                    self._fail('移植包%s未选择或不存在' % port_source)
                    return
            else:
                portboot, portsys = port_source
                if not portboot or not portsys or not Path(portboot).exists() or not Path(portsys).exists():
                    self._fail('移植用boot.img或system.img未选择或不存在')
                    return

            if is_recovery:
                print('底包Recovery路径：%s\n移植Recovery路径：%s' % (baseboot, port_source), file=self.log)
            elif is_kernel_only:
                print('底包boot路径：%s' % baseboot, file=self.log)
                if source_type == 'zip':
                    print('移植包路径：%s' % port_source, file=self.log)
                else:
                    print('移植用boot.img路径：%s' % port_source[0], file=self.log)
            else:
                print('底包boot路径：%s\n底包system路径：%s' % (baseboot, basesys), file=self.log)
                if source_type == 'zip':
                    print('移植包路径：%s' % port_source, file=self.log)
                else:
                    print('移植用boot.img路径：%s\n移植用system.img路径：%s' % (
                        port_source[0], port_source[1]), file=self.log)

            # 配置移植参数（深拷贝，避免勾选值污染模块级全局配置）
            newdict = copy.deepcopy(support_chipset_portstep[chipset])
            for key, row in self.item:
                newdict[key] = row.isChecked()
            newdict['fit_base_size'] = self.fit_base_row.isChecked()
            newdict['ignore_sysimg_size_limit'] = self.ignore_row.isChecked()
            newdict['patch_magisk'] = self.magisk_check.isChecked()
            newdict['magisk_apk'] = self.magisk_apk_edit.text()
            newdict['target_arch'] = self.magisk_arch_combo.currentText()
            newdict['clean_base_after'] = self.clean_base_check.isChecked()

            if is_kernel_only and pack_type == 'zip':
                self._fail('错误：仅移植内核模式（kernel-only）仅支持 img 输出，请将输出类型切换为 img！')
                return
            genimg = True if pack_type == 'img' else False

            if genimg and newdict.get('generate_script'):
                print('【提示】generate_script 仅 zip 输出生效，img 输出下该条目将被忽略（非错误）',
                      file=self.log)

            def run_port_process():
                try:
                    _port_src = (port_source, '') if is_recovery else port_source
                    _base_sys = '' if is_recovery else basesys
                    _pu = portutils(
                        newdict, baseboot, _base_sys, _port_src,
                        'img' if is_recovery else source_type, genimg, self.log)
                    self.last_outdir = str(_pu.outdir)
                    _pu.start()
                except (Exception, SystemExit) as exc:  # noqa: BLE001
                    print(tagline('error', '【移植异常】执行过程出错：%s' % str(exc)), file=self.log)
                    print(tagline('error', traceback.format_exc()), file=self.log)
                finally:
                    self.portFinished.emit()

            threading.Thread(target=run_port_process, daemon=True).start()
        except Exception as exc:  # noqa: BLE001
            print(tagline('error', '【执行异常】%s' % str(exc)), file=self.log)
            print(tagline('error', traceback.format_exc()), file=self.log)
            self._set_running(False)

    def _on_port_finished(self):
        self._set_running(False)
        print('【提示】移植流程结束，按钮已恢复可用！', file=self.log)
        if self.last_outdir:
            self.open_out_btn.setEnabled(True)
            self.outputDirReady.emit(self.last_outdir)

    def _open_last_outdir(self):
        """打开输出目录：未执行过任务时打开 out/，执行过任务则打开最近的时间戳目录。"""
        outdir = self.last_outdir
        if outdir and Path(outdir).is_dir():
            outdir = str(Path(outdir).resolve())
        else:
            outdir = str(Path.cwd() / 'out')
            try:
                Path(outdir).mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                print(tagline('error', '创建输出目录失败：%s' % exc), file=self.log)
                return
        try:
            QDesktopServices.openUrl(QUrl.fromLocalFile(outdir))
        except Exception as exc:  # noqa: BLE001
            print(tagline('error', '打开输出目录失败：%s' % exc), file=self.log)