# -*- coding: utf-8 -*-
"""PyQt 界面使用的中文条目名称（与 tk_ui.py 中的 ITEM_LABEL 保持一致）。"""

ITEM_LABEL = {
    'patch_binder_kernel': '内核 Binder 补丁（3.4.5 必开，Android7 epoll 等待项防崩）',
    'patch_module_order': '模块加载顺序重写（ccci→STP→WiFi/蓝牙/FM）',
    'selinux_disabled_cmdline': 'cmdline SELinux 关闭（底包内核无 selinuxfs 时必开）',
    'replace_modules': '内核模块 lib/modules（底包，3.4.5 通常需开）',
    'legacy345_mode': '3.4.5 跨版本标志（GPU 强制底包+勿单关）',
    'replace_kernel': '替换内核 kernel',
    'replace_audiodriver': '音频驱动（底层引擎/功放）',
    'replace_audiohal': '音频HAL primary（设备外放/录音无声可优先尝试此条目）',
    'replace_audioconf': '音频配置/参数',
    'replace_bluetooth': '蓝牙 vendor 库',
    'replace_camera': '相机 HAL/库',
    'replace_camera_ext': '相机 HAL/库·扩展（lib64/vendor）',
    'replace_cameracustom': '相机校准库 libcameracustom.so（仅此一个库，偏绿/偏色可单独试）',
    'replace_firmware': '硬件固件 firmware',
    'replace_firmware_ext': '硬件固件 firmware·扩展（vendor 分区）',
    'replace_fstab': 'fstab 挂载表',
    'align_fstab': 'fstab 名称对齐（按 init.rc 挂载引用对齐挂载表文件名）',
    'replace_gps': 'GPS HAL',
    'replace_gralloc': '显示合成 HAL（gralloc）',
    'replace_gralloc_ext': '显示合成 HAL（gralloc）·扩展（lib64/vendor/extra）',
    'replace_hwcomposer': '显示合成 HAL（hwcomposer）',
    'replace_hwcomposer_ext': '显示合成 HAL（hwcomposer）·扩展（lib64/vendor）',
    'replace_init': 'init 启动脚本',
    'replace_libshowlogo': '开机画面 logo',
    'replace_libshowlogo_ext': '开机画面 logo·扩展（lib64/vendor）',
    'replace_malidriver': 'GPU Mali 驱动',
    'replace_malidriver_ext': 'GPU Mali 驱动·扩展（egl/vulkan/gpu_aux）',
    'replace_mddb': 'mddb 传感器坐标',
    'replace_mddb_ext': 'mddb 传感器坐标·扩展（vendor 分区）',
    'replace_mtk-kpd': '按键布局 mtk-kpd',
    'fix_volume_key': '音量键修复（Generic.kl key2/key4）',
    'replace_power': '电源 HAL',
    'replace_ril': '基带 RIL',
    'replace_ril_ext': '基带 RIL·扩展（vendor 部分）',
    'replace_sensors': '传感器 HAL',
    'replace_thermal': '温控配置 .tp（底包热表，防开机温控崩溃）',
    'replace_vibrator': '震动 HAL',
    'replace_wifi': 'WiFi',
    'selinux_permissive': 'SELinux 宽容模式',
    'enable_adb': '开启 ADB 调试',
    'auto_replace': '自动识别同平台硬件',
    'change_locale': '同步语言区域',
    'set_cn_servers': '国内网络/时间服务器',
    'change_model': '同步设备型号',
    'change_platform': '同步平台/芯片信息',
    'change_timezone': '同步时区',
    'fit_density': '同步屏幕 DPI / 旋转方向',
    'fix_storage': '存储修复·boot侧（收敛外置存储）',
    'fix_storage_system': '存储修复·system侧（仅当boot侧修复失效时可尝试）',
    'generate_script': '生成刷机脚本',
    'single_simcard': '单卡配置',
    'dual_simcard': '双卡配置',
    'use_custom_update-binary': '自定义 update-binary',
}


def port_schemes(support_chipset, support_chipset_portstep):
    """返回移植页可选方案（排除独立工具 LK / OPPO 的伪方案）。"""
    out = []
    for name in support_chipset:
        flags = support_chipset_portstep.get(name, {}).get('flags', {})
        if flags.get('lk_patch_mode') or flags.get('oppo_decrypt_mode'):
            continue
        out.append(name)
    return out