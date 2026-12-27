# MTK低端机ROM移植工具 / MTK Low-End Device ROM Porting Tool

> 当前版本 / Current version：**1.3.7.068**

> **仓库地址 / Repository：**
> - **GitHub**：https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Gitee 镜像**（国内访问备用）：https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## 目录 / Table of Contents

- [项目介绍 / Project Introduction](#project)
- [项目致谢 / Credits](#credits)
- [功能特点 / Features](#features)
- [支持方案 / Supported Presets](#presets)
- [移植条目 / Porting Items](#items)
- [CLI 桥接接口 / CLI Bridge Interface](#cli)
- [环境要求 / Environment Requirements](#env)
- [使用步骤 / Usage Steps](#usage)
- [移植核心流程 / Core Porting Process](#process)
- [注意事项 / Notes](#notes)
- [常见问题 / FAQ](#faq)
- [免责声明 / Disclaimer](#disclaimer)
- [软件截图 / Software Screenshots](#screenshots)
- [早期改动 / Early Changes](#early-changes)
- [近期更新 / Recent Updates](#recent-updates)
- [性能参考 / Performance Reference](#performance)
  - [实机测试 / Real-Machine Test](#benchmark)
- [改进者QQ/邮箱 / Improver's QQ/Email](#contact)
- [相关群聊 / Related Chat Group](#group)


<a name="project"></a>
## 项目介绍 / Project Introduction

这是一个针对 **MTK低端芯片系列（如MT65xx、MT67xx入门款）** 的ROM移植辅助工具，旨在简化“底包（当前设备官方ROM）”与“移植源（目标ROM）”之间的boot/system镜像适配流程，自动完成文件替换、配置同步、镜像打包等繁琐步骤，降低低端机ROM移植的技术门槛。

This is a ROM porting assistance tool specifically designed for MTK low-end chip series (such as MT65xx, MT67xx entry-level models). It aims to simplify the adaptation process of boot/system images between the "base package (official ROM of the current device)" and the "donor source (target ROM)". It automates tedious steps such as file replacement, configuration synchronization, and image repacking, lowering the technical barrier for ROM porting on low-end devices.

<a name="credits"></a>
## 感谢[@affggh](https://github.com/affggh)分享的原文件，此移植工具基于原工具进行的改进 / Thanks to [@affggh](https://github.com/affggh) for sharing the original files. This porting tool is an improvement based on the original tool.

原作者/Original Author [@affggh](https://github.com/affggh)

本工具最初源自 / Originally forked from: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- 恢复模式移植参考 [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool) 分支实现 / Recovery-only porting based on [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool)'s branch.
- LK 去警告工具整合自 [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch) / LK warning patch integrated from [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch).
- OPPO 固件解密参考 [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) 的 TIK 实现（基于 bkerler MIT 协议，已按 GPL-3.0 兼容性评估并登记第三方声明）/ OPPO firmware decryption based on [@ColdWindScholar](https://github.com/ColdWindScholar/TIK)'s TIK (bkerler MIT base, GPL-3.0 compatibility assessed & third-party notice included).
- 移植包资源与实机测试支持 [@KoCleo](https://github.com/KoCleo)（[KoCleo资源站](https://kc.fuquan.moe/)） / Porting package collection & on-device testing by [@KoCleo](https://github.com/KoCleo) ([KoCleo resource site](https://kc.fuquan.moe/)).

<a name="features"></a>
## 功能特点 / Features

- **1. 多源支持 / Multi-Source Support：**
- 移植源可选： ZIP卡刷包 / 单独boot.img+system.img
- Donor source options: ZIP flashable package / Separate boot.img+system.img
- 输出类型可选： ZIP卡刷包（仅支持ZIP源） / boot.img+system.img（支持所有源）
- Output type options: ZIP flashable package (only for ZIP donor source) / boot.img+system.img (for all donor sources)

- **2. 自动化移植 / Automated Porting：**
- 自动处理boot镜像：内核替换、fstab分区表适配、SELinux宽容模式开启、ADB调试开启
- Automatic boot image processing: kernel replacement, fstab partition table adaptation, SELinux permissive mode enabling, ADB debugging enabling.
- 自动处理system镜像：驱动文件替换、屏幕DPI同步、设备型号/时区/语言同步
- Automatic system image processing: driver file replacement, screen DPI synchronization, device model/timezone/language synchronization.
- 支持Magisk boot.img修补（可选）
- Supports Magisk boot.img patching (optional).
- 移植时自动读取并打印底包/移植源信息（内核版本、Android版本、芯片平台、系统架构等）
- Automatically reads and prints base/donor info (kernel version, Android version, chip platform, architecture, etc.) during porting.

- **3. 体验优化 / Experience Optimization：**
- 防止重复点击：“一键移植”按钮执行中自动禁用，避免多进程/多窗口冲突
- Prevents repeated clicks: The "One-Click Porting" button is automatically disabled during execution to avoid multi-process/window conflicts.
- 移植条目支持全选/三态全选（部分选中显示“-”），滚轮流畅滚动
- Porting items support select-all / tri-state select-all (partial selection shows "-"), with smooth wheel scrolling.
- 结构化日志：清晰显示每一步操作（如“解包boot.img”“替换内核文件”），便于排查问题
- Structured logging: Clearly displays each operation step (e.g., "Unpacking boot.img", "Replacing kernel files") for easier troubleshooting.
- 单实例保护：同一目录仅允许运行一个实例；再次启动可跳转至正在运行的程序，或清除残留状态锁（强杀后自动接管，不再误锁死）
- Single-instance guard: only one instance per directory; re-launch can jump to the running instance or clear the stale lock (auto-takeover after force-kill).
- 时间戳输出目录：移植/打补丁输出统一保存到 out/<时间戳>/ 实时时间戳目录（每次点击开始移植/打补丁时按当前时间生成，如 out/20260926-10：26：45/），各方案底部“打开输出目录”按钮一键跳转
- Timestamped output dirs (out/<timestamp>/, generated in real time at each run, e.g. out/20260926-10：26：45/); an "Open Output Dir" button at the bottom of every mode opens the latest output.

- **4. 多方案与自动识别 / Presets & Auto Mode：**
- 内置7套预设方案：mt6572/mt6582/mt6592、G79(mt6735/mt6737)、mt6580/mt8321、mt8163平板、**mt6797(Helio X20/X25)** 等
- 7 built-in presets: mt6572/mt6582/mt6592, G79(mt6735/mt6737), mt6580/mt8321, mt8163 tablet, **mt6797 (Helio X20/X25)**, etc.
- **未列芯片（同平台自动识别）**：自动扫描底包并识别替换硬件文件（firmware/HAL/GPU/音频/WiFi/RIL等），不触碰系统框架库
- **Unknown chip (auto mode)**: automatically scans and replaces hardware files (firmware/HAL/GPU/audio/WiFi/RIL, etc.) without touching system framework libraries.
- **仅移植内核（只输出boot）**：跳过system处理，只输出boot.img
- **Kernel-only mode**: skips system processing and outputs only boot.img.
- **仅移植Recovery（只输出recovery）**：独立 recovery.img 移植流程，仅支持 img 镜像输出（参考 [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool) 分支实现）
- **Recovery-only mode**: standalone recovery.img porting flow, img output only (based on [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool)'s branch).
- **LK去警告（兼容大多数安卓版本）**：去除 Orange/Red 警告与 5 秒延时；支持扫描/打补丁/校验/还原/自动备份（整合自 [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)）
- **LK warning patch mode** (works on most Android versions): removes Orange/Red warnings + 5s delay; scan/patch/verify/restore/auto-backup (integrated from [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)).
- **OPPO固件解密（兼容大多数安卓版本）**：支持官方固件 OFP / OZIP / OPS 三种格式识别与解密；输出类型复用（zip 卡刷包直接搬 OZIP / img 镜像展开转分区镜像）；自动识别明文 OZIP（realmeUI 1.0 旧包伪装 .ozip）；随包内置 openssl / brotli 加速组件（参考 [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK) 实现）
- **OPPO firmware decryption mode** (works on most Android versions): recognizes & decrypts OFP / OZIP / OPS official firmware; output type reused (zip flashable from OZIP / img images by expansion); auto-detects plaintext OZIP (realmeUI 1.0 disguised .ozip); bundled openssl / brotli accelerators (based on [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK)).

- **5. 文件系统修复与自查 / FS Fix & Verification：**
- 符号链接修复（Windows解包丢失的 !<symlink> 标记转回真符号链接，支持raw/sparse）
- Symlink fix (converts !<symlink> markers lost during Windows unpacking back to real symlinks, raw/sparse supported).
- GDT_CSUM校验和重算（修复TWRP刷入报“Structure needs cleaning”）
- GDT_CSUM recalculation (fixes "Structure needs cleaning" when flashing with TWRP).
- inode bitmap修复 + 打包后自动5项文件系统一致性自查
- inode bitmap fix + automatic 5-item filesystem integrity check after packaging.

- **6. 缓存优化 / Cache Optimization：**
- base缓存：底包system解包结果按MD5缓存（分块计算），MD5一致且目录存在时跳过重复解包；可勾选“完成后清除base目录”
- Base cache: base system unpack results are cached by MD5 (chunked calculation); unpack is skipped when MD5 matches and the directory exists; optional "clear base directory after completion" checkbox.

- **7. 更新检查 / Update Check：**
- 标题栏“检查更新”按钮（30秒超时提示失败），更新源支持 GitHub / Gitee 切换
- "Check Update" button in the title bar (30s timeout shows failure), switchable between GitHub / Gitee sources.
- 启动时静默检查更新，发现新版本自动弹出更新窗口
- Silent update check on startup; pops up the update window automatically when a new version is found.

- **8. 版本检测与警告 / Version Detection：**
- 自动检测底包/移植源Android版本（API），Android 8.0+（可能启用Treble/VNDK）与跨大版本移植给出警告
- Auto-detects base/donor Android version (API); warns on Android 8.0+ (possible Treble/VNDK) and cross-major-version porting.

<a name="presets"></a>
## 支持方案 / Supported Presets

工具内置以下预设方案（UI「芯片类型」下拉框选择，11 套）：

| 方案 / Preset | 说明 / Description |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | 经典老平台（Android 4.x~7.x 入门机；通用性更高，实测兼容 3.10.35 内核） |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | 3.4.5 无 SELinux 一代（MT6572/82/92，内核 Binder 补丁 + cmdline disabled + 模块顺序/fstab 对齐） |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | 常见入门机方案（含巴枪/扫码设备） |
| `mt6580/mt8321 (通用, Android 5.1-7.1.2)` | 通用入门平台 |
| `mt8163/mt8127/mt8167 (平板, Android 5.1-7.1.2)` | 学习平板方案 |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | 十核高端入门（含双架构驱动） |
| `未列芯片 (同平台自动识别)` | auto 模式：自动扫描底包按配置表精准识别硬件，不触碰系统框架库 |
| `LK去警告 (兼容大多数安卓版本, 去Orange/Red警告+5s延时)` | 独立功能：LK 去警告补丁（扫描/打补丁/校验/还原/自动备份） |
| `OPPO固件解密 (OFP/OZIP/OPS, 兼容大多数安卓版本)` | 独立功能：OPPO 官方固件解密（OFP/OZIP/OPS，zip 卡刷包 / img 镜像输出） |
| `仅移植Recovery (只输出recovery)` | 只移植 recovery.img（独立流程，仅支持 img 输出） |
| `仅移植内核 (只输出boot)` | 只移植 boot.img，跳过 system 处理 |

<a name="items"></a>
## 移植条目 / Porting Items

每个方案下可勾选的移植条目（UI 支持全选 / 三态全选，部分选中显示“-”），按功能分组：

**系统与启动 / System & Boot**：

| 条目 / Item | 说明 / Description |
|---|---|
| 替换内核 kernel | 用移植源内核替换底包内核 |
| fstab 挂载表 | 适配分区挂载表 |
| init 启动脚本 | 替换平台 init 脚本（部分方案） |
| SELinux 宽容模式 | 关闭 SELinux 强制（提高开机率） |
| 开启 ADB 调试 | 打开 ro.secure=0 / ro.debuggable=1 / adb |
| 生成刷机脚本 | 输出 zip 时生成 updater-script |
| 自定义 update-binary | 使用内置 update-binary |

**硬件驱动 / Hardware HAL & Drivers**：

| 条目 / Item | 说明 / Description |
|---|---|
| 音频驱动 HAL（高风险） | 替换 audio.primary 等；跨厂商极易不兼容，默认不勾选 |
| 音频引擎/音效配置 | 音效库与配置文件 |
| TFA 智能功放 | 功放驱动（外放无声相关） |
| 蓝牙 vendor 库 | 蓝牙 HAL/库 |
| 相机 HAL/库 | camera HAL |
| 硬件固件 firmware | 各类硬件固件文件 |
| GPS HAL | gps HAL |
| 显示合成 HAL（gralloc） | 需与 hwcomposer 成套替换 |
| 显示合成 HAL（hwcomposer） | 需与 gralloc 成套替换 |
| GPU Mali 驱动 | Mali 图形驱动 |
| mddb 传感器坐标 | 传感器坐标数据 |
| 按键布局 mtk-kpd | 按键映射布局 |
| 音量键修复 | 把 Generic.kl 的 key2/key4 映射为 VOLUME_DOWN/VOLUME_UP（MTK 老设备音量键修复，默认关闭，按需勾选） |
| 电源 HAL | power HAL |
| 基带 RIL | 通信基带 HAL |
| 传感器 HAL | sensors |
| 温控 HAL | thermal |
| 震动 HAL | vibrator |
| WiFi | wifi 相关文件 |
| 开机画面 logo | 开机 logo 画面 |
| 自动识别同平台硬件 | auto 模式：按配置表精准扫描替换 |

**设备信息 / Device Info**：

| 条目 / Item | 说明 / Description |
|---|---|
| 同步设备型号 | 设备型号（build.prop） |
| 同步平台/芯片信息 | 平台/芯片信息 |
| 同步时区 | 时区设置 |
| 同步语言区域 | 语言/区域设置 |
| 同步屏幕 DPI | 屏幕密度 |
| 国内网络/时间服务器 | WiFi 连通性检测 + NTP 国内节点 |
| 存储修复·boot侧 | 修复外置存储挂载（仅 6572/6582/6592 方案，默认勾选） |
| 存储修复·system侧 | 兜底：boot侧修复失效时替换 sdcard/vold（仅 6572/6582/6592 方案，默认不勾选） |
| 单卡配置 | 单 SIM 卡配置 |
| 双卡配置 | 双 SIM 卡配置 |

<a name="cli"></a>
## CLI 桥接接口 / CLI Bridge Interface

工具内置纯命令行桥接入口 `porttool_cli.py`（与 main.py 同级），供 **Java / C / C++ / Rust** 等其它平台的 UI 壳复用本工具能力：参数传入（方案、路径、条目开关、输出类型），日志与结果经 stdout 传出（可选 `--log-file` 落盘），退出码约定 **0=成功 / 1=参数·校验错误 / 2=执行失败**。

The tool ships a pure command-line bridge entry `porttool_cli.py` (in the same directory as main.py), so UI shells on other platforms (**Java / C / C++ / Rust** ...) can reuse this tool's capabilities: parameters in (preset, paths, item toggles, output type), logs & results out via stdout (optional `--log-file`), exit codes **0=ok / 1=arg/validation error / 2=execution failure**.

- 子命令：`port`（移植，普通 / kernel-only / recovery-only，img 或 zip 输出）、`lk`（LK 去警告：scan/patch/verify/restore）、`fscheck`（文件系统自查）、`decrypt`（OPPO 固件解密：OFP/OZIP/OPS）、`check-update`（检查更新）；顶层查询：`--chipsets` / `--items` / `--version`
- Subcommands: `port` (normal / kernel-only / recovery-only, img or zip output), `lk` (scan/patch/verify/restore), `fscheck` (filesystem integrity check), `decrypt` (OPPO firmware decryption: OFP/OZIP/OPS), `check-update`; top-level queries: `--chipsets` / `--items` / `--version`.

完整接口规范见同目录 [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md)（该手册同时随发行版 zip 资产分发，仅下载发行版也能看到接口规范）。

Full interface spec: [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md) in the same directory (also shipped inside the release zip asset, so the spec is available even if you only download the release).

<a name="env"></a>
## 环境要求 / Environment Requirements

- **运行环境 / Runtime Environment：**
- Python 3.10 及以上版本（需自带 tkinter 库，Windows 通常默认安装）
- Python 3.10 or higher (requires the built-in tkinter library, usually pre-installed on Windows).

<a name="usage"></a>
## 使用步骤 / Usage Steps

- **1. 准备文件 / Prepare Files：**
- 底包：当前设备的 boot.img + system.img（从官方ROM中提取）
- Base package: The current device's boot.img + system.img (extracted from the official ROM).
- 移植源：目标ROM的 ZIP卡刷包 或 boot.img+system.img
- Donor source: The target ROM's ZIP flashable package OR boot.img+system.img.

- **2. 启动工具 / Start the Tool：**
- 下载/克隆项目到本地
- Download/clone the project locally.
- 打开终端，进入项目目录，执行命令启动 / Open a terminal, navigate to the project directory, and run:
  ```bash
  python main.py
  ```
  或直接双击 `run.bat` / Or double-click `run.bat`.

- **3. 配置移植 / Configure Porting：**
- 选择芯片类型（需与底包芯片匹配）
- Select the chip type (must match the base package chip).
- 勾选需要的移植条目（工具会自动加载对应芯片的默认条目，支持全选）
- Check the required porting items (the tool will auto-load default items for the selected chip; select-all supported).
- 选择输出类型： ZIP卡刷包 / img镜像
- Select the output type: ZIP flashable package / img images.
- （可选）勾选“修补Magisk”，选择Magisk APK并指定架构（如 arm64）
- (Optional) Check "Patch Magisk", select the Magisk APK, and specify the architecture (e.g., arm64).

- **4. 执行移植 / Execute Porting：**
- 点击“一键移植”，在弹窗中选择：
- Click "One-Click Porting". In the pop-up window, select:
- 底包的 boot.img 和 system.img
- The base package's boot.img and system.img.
- 移植源的 ZIP卡刷包 或 boot.img+system.img
- The donor source's ZIP flashable package OR boot.img+system.img.
- 等待流程完成，输出文件会保存在 out 目录下
- Wait for the process to complete. Output files will be saved in the out directory.

<a name="process"></a>
## 移植核心流程 / Core Porting Process

工具自动执行以下步骤：
The tool automatically executes the following steps:

- 解压/复制移植源文件到临时目录
- Extract/Copy donor source files to a temporary directory.

- 解包底包&移植源的boot.img，打印双端内核信息，自动替换内核/分区表，配置SELinux/ADB
- Unpack the base package & donor source's boot.img, print kernel info of both sides, automatically replace the kernel/partition table, and configure SELinux/ADB.

- 重新打包boot.img
- Repack the boot.img.

- 解包底包&移植源的system.img，打印双端系统信息，自动替换驱动、同步设备配置
- Unpack the base package & donor source's system.img, print system info of both sides, automatically replace drivers and synchronize device configurations.

- 打包输出（ZIP卡刷包或img镜像）
- Package the output (ZIP flashable package or img images).

- 清理临时文件（base缓存默认保留，可勾选完成后清除）
- Clean up temporary files (base cache kept by default; optional cleanup after completion).

- 仅移植内核（kernel-only）模式：只执行第1～3步并输出 boot.img，跳过 system 处理。
- Kernel-only mode: only executes steps 1-3 and outputs boot.img, skipping system processing.

<a name="notes"></a>
## 注意事项 / Notes

- **1. 兼容性前提 / Compatibility Prerequisites：**
- 底包与移植源的芯片架构必须一致，且建议为同平台/同芯片系列（如均为MT6739、MT6737），驱动才兼容
- The chip architecture of the base package and donor source must match, and they should ideally be the same platform/chip series (e.g., both MT6739/MT6737) for driver compatibility.
- 底包与移植源的system分区大小建议接近，避免镜像生成失败
- The system partition sizes of the base package and donor source should be similar to avoid image generation failures.

- **2. 版本限制 / Version Limits：**
- 本工具面向 Android 7.1.2 及更低版本（无VNDK）的老设备；Android 8.0+（有VNDK/Treble）建议直接刷GSI
- This tool targets legacy devices on Android 7.1.2 and below (no VNDK); for Android 8.0+ (with VNDK/Treble), flashing GSI is recommended.
- 底包与移植源Android大版本差≥3时工具会警告，HAL接口可能不兼容
- The tool warns when base/donor Android major versions differ by ≥3; HAL interfaces may be incompatible.

- **3. 风险提示 / Risk Warning：**
- 刷机有风险，请提前备份设备数据
- Flashing carries risks; please back up your device data in advance.
- 仅在测试设备上使用，请勿用于商用或非法用途
- Use only on test devices. Do not use for commercial or illegal purposes.

- **4. 其他说明 / Other Notes：**
- 输出ZIP卡刷包时，仅支持以ZIP卡刷包作为移植源
- When outputting a ZIP flashable package, only a ZIP flashable package is supported as the donor source.
- 请确保底包boot已去除加密/签名校验，本工具不负责去除校验
- Make sure the base boot has encryption/signature verification removed; this tool does not handle that.

<a name="faq"></a>
## 常见问题 / FAQ

- **Q：** 点击“一键移植”后按钮变灰，无其他反应？
- **A：** 这是防止重复执行的机制，工具正在后台处理流程，可通过“日志输出”查看进度。

- **Q：** ADB调试未生效？
- **A：** 工具会优先修改 system/build.prop 中的 ro.debuggable 等配置，若未生效可手动检查该文件。

- **Q：** 镜像生成失败？
- **A：** 检查 bin 目录下的工具是否与当前系统平台匹配（如Windows对应 win/x86_64 目录）。

- **Q：** 移植后卡第一屏或外放无声？
- **A：** 多为底包与移植源非同平台导致驱动不兼容。请确认两者为同芯片系列，并优先使用auto模式或匹配方案；音频异常可检查音频驱动/参数是否随底包替换。

- **Q:** After clicking "One-Click Porting", the button turns gray and there's no other response?
- **A:** This is a mechanism to prevent repeated execution. The tool is processing in the background. Check the progress via the "Log Output".

- **Q:** ADB debugging doesn't take effect?
- **A:** The tool prioritizes modifying configurations like ro.debuggable in system/build.prop. If it doesn't work, manually check that file.

- **Q:** Image generation failed?
- **A:** Check if the tools in the bin directory match your system platform (e.g., Windows corresponds to the win/x86_64 directory).

- **Q:** Stuck at first screen or no external speaker sound after porting?
- **A:** Usually caused by driver incompatibility when base/donor are not from the same platform. Make sure they are the same chip series, prefer the auto mode or a matching preset; for audio issues, check whether audio drivers/params were replaced from the base package.

<a name="disclaimer"></a>
## 免责声明 / Disclaimer

本工具仅用于ROM移植技术学习与交流，请勿用于侵犯他人知识产权、违反设备厂商协议的行为。因使用本工具导致的设备损坏、数据丢失等问题，开发者不承担任何责任。

This tool is intended only for technical learning and exchange regarding ROM porting. Do not use it for infringing on others' intellectual property rights or violating device manufacturer agreements. The developer bears no responsibility for device damage, data loss, or other issues arising from the use of this tool.

<a name="screenshots"></a>
## 软件截图 / Software Screenshots

<img width="1356" height="670" alt="image" src="https://github.com/user-attachments/assets/42c1f934-4bac-420e-8b2a-12f6ebea2713" />

<img width="678" height="335" alt="image" src="https://github.com/user-attachments/assets/b2cd3341-c4a0-4975-8885-61312b8af8b9" />


<img width="1509" height="619" alt="image" src="https://github.com/user-attachments/assets/0383b891-e021-4021-a738-aabd3137b60e" />

<img width="678" height="335" alt="image" src="https://github.com/user-attachments/assets/5248154e-76f8-4493-9bd2-dee941b6987e" />

<a name="early-changes"></a>
## 早期改动 / Early Changes

- 修复了处理build.prop文件时遇到非utf-8字符导致报错
- Fixed errors caused by non-UTF-8 characters when processing the build.prop file.

- 新增了单独system和boot镜像移植为img镜像的功能
- Added the function to port separate system and boot images into img images.

- 优化了输出日志的描述
- Optimized the description of the output logs.

- 解决了工具在报错时无法自动删除临时文件以及漏删base文件夹
- Fixed the issue where the tool failed to automatically delete temporary files and leaked the base folder upon error.

- 解决了重复点击“一键移植”按钮会弹出多个窗口的问题
- Fixed the issue where repeated clicks on the "One-Click Porting" button would open multiple windows.

- 符号链接丢失/GDT_CSUM校验和/inode bitmap/bootimg全局变量不重置（卡开机根因）等致命bug修复，硬件驱动配置全面适配现代MTK设备（vendor分区）
- Fatal bugs including lost symlinks / GDT_CSUM checksum / inode bitmap / bootimg module globals not reset (boot-loop root cause); hardware driver configs fully adapted to modern MTK devices (vendor partition).

<a name="recent-updates"></a>
## 近期更新 / Recent Updates

- **1.3.7.068**（p 系列修补：LK 备份归属加固 + 6582 相机组 + libcameracustom 单选项 / p-series fixes: LK backup ownership hardening, camera group for 6582, standalone libcameracustom option）
  - **LK 去警告 / LK patching（#49、#50）**：备份/补丁产物写入 `.meta.json` 归属元数据；「校验」「还原」只使用属于当前镜像的备份与产物，别家同名备份拒绝并跳过；输出目录按固件目录区分 `out/<日期-时间>-<6位目录指纹>/`，同名备份另存 `_2`、`_3`…；关闭「补丁 A」不再误报反汇编不符。
  - **归属校验加固 / Ownership hardening（#53、#54）**：归属判定增加内容 MD5 比对，同路径换镜像后旧备份不认领；原地覆盖/再打补丁无论是否开自动备份、跨会话都跨目录认领旧备份并补记补丁后 MD5（列表去重）；找不到原镜像备份时不再把已打补丁镜像当原镜像备份；只读校验/还原不建空 `out/` 目录。
  - **转换报错进界面 / Conversion errors（#52）**：`system.new.dat` 转换失败原因（清单格式错误、不支持命令、空清单等）显示在界面日志，清理半成品，CLI 退出码不变。
  - **相机项 / Camera options**：6582 两方案（kernel-3.4.67、kernel-3.4.5）补 `replace.camera` 14 项；新增 `replace_cameracustom`（`libcameracustom.so`）单文件选项，实测相机偏绿只换该库即可，已收录于 5 个带相机方案；不含 `etc/camera` 数据。
  - **文案与手册 / Wording & docs**：音频 HAL 选项改为「设备外放/录音无声可优先尝试此条目」；`TASK_UI_SHELL.md` 同步相机项、LK 输出与归属约定。
  - **实证 / Validation**：本版新增/回归 49+42+64 项全过（`test_53_fix.py` / `test_54_fix.py` / `test_round.py`）；`compileall` 通过；`porttool_cli.py --version` 输出 `1.3.7.068`
  - **版本号 / Versioning**：063 + 5 个修补模块（`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / 配置条目）→ `1.3.7.068`
- **1.3.7.063**（累积修补：镜像修复安全 + 自更新确认流程 + 三处流程小修 / cumulative fixes: safer image repair, self-update confirmation flow, three workflow fixes）
  - **镜像修复 / Image repair（#39）**：`fixmoto` 只在副本上操作，没有有效特征或偏移越界时原样返回，不再删除或截断用户底包；命中特征时从偏移处完整写到文件末尾（旧实现只写 15,360 字节，产物无法解包）；失败回落原镜像并清理临时产物。
  - **自更新 / Self-update（#40、#43-2、#45）**：下载校验完先弹确认框，选「是」才启动替换脚本并退出，脚本等旧进程真正退出后再覆盖；选「否」或启动失败时清理更新包与解压目录；旧备份目录删不干净时先强制清理，仍不行就改用带时间戳的新目录名。
  - **显示与其它 / Display & others（#44、#42、#43、#41）**：修正 9 处格式说明符，容量与进度恢复 `27.1 MB`、`512.0/2048.0 MB` 的显示；大镜像改为 4 MB 分块复制（256 MB 复制内存峰值约 8.3 MB）；`oppo_metadata` 显式 UTF-8 解码、brotli 流完整性校验与探测编码容错；手册版本号以 `--version` 为准；清理重复定义、未使用的变量与导入、190 处无占位符 f-string 前缀。
  - **流程小修 / Workflow fixes（#46）**：非启动镜像只提示一句中文；Linux 替换脚本按僵尸状态（Z）判定，不再白等约 60 秒；brotli 解压改为 `.part` 临时文件 + 原子替换。
  - **实证 / Validation**：本版专项 27/27、回归 23/23；全量 `py_compile` 与 `pyflakes` 干净；`porttool_cli.py --version` 输出 `1.3.7.063`
  - **版本号 / Versioning**：045 + 18 个修补模块（055 的 10 + 059 的 4 + 063 的 4）→ `1.3.7.063`
- **1.3.7.045**（裸 print 空行回归修复 / bare-print blank line regression fix）
  - **问题 / Problem**：#36 修复后，两处不带参数的 `print(file=...)`（`ui.py:840`【OPPO解密】分隔、`utils.py:3150`【开始移植】分隔）不再生效——裸 `print` 只写一个换行，与带文字 `print` 收尾时写的换行在 `write` 层面完全一样，被「行结束符丢弃」逻辑误杀，分段标题前少一个空行
  - **方案 / Approach**：按「意图写在来源处、接收端不做猜测」处理，把两处改成 `print('', file=...)`；`LogLabel` 逻辑一行不动，#36 已验证的行为保持不变。`porttool_cli.py:227/264` 的裸 `print` 走 `TeeLog`（`write` 没有 `end` 参数），不受影响，未改
  - **实证 / Validation**：#36/#38 回归 14/14（新增「GUI 侧无裸 print」AST 扫描与「两处已改为 `print('')`」两项）；逻辑回归 31/31；真实 Tk 冒烟 18/18；`porttool_cli.py --version` 输出 `1.3.7.045`
  - **版本号 / Versioning**：043 + 2 个修补模块（`ui.py` / `utils.py`）→ `1.3.7.045`
- **1.3.7.043**（日志框空行修复 + 发行包压缩率回退修复 / log blank-line fix & zip compression regression fix）
  - **问题 / Problem**：① `print()` 会分两次 `write`（正文一次、行结束符一次），而 `LogLabel.write` 每次都无条件补 `end='\n'`，行结束符被补成两个换行，「全部」视图每条日志后多出空行；`symlink_fix.py` / `utils.py` 里自带 `\n` 的 `write(x + '\n')` 同样被多补一个。② 刷新发行 zip 时把未改动条目也重新压缩，042 包比 040 包大 723,616 字节（`openssl` / `brotli` / `cygwin1.dll` / `libeay32.dll` 等 88 个条目变大）
  - **方案 / Approach**：① 队列改为存 `(正文, end)` 二元组，由主线程按入队顺序统一处理——正文自带换行时不再补 `end`；正文恰为 `\n` 且上一块已以换行结尾时判定为 `print` 的行结束符并丢弃。故意打印的空行（`print('')`）仍保留一条，`print('\n…')` 的前置空行与多行 traceback 结构不变，过滤视图不受影响。② 刷新脚本改为未改动条目原样复制已压缩数据（优先取 CRC 相同的旧包压缩数据），只重新压缩改动的文件（zlib level 9）
  - **实证 / Validation**：逻辑回归 31/31；真实 Tk 冒烟 18/18；#36 空行回归 11/11；发行 zip 160 条 / 28,427,006 字节（比 042 小 724,373 字节，比 040 还小 757 字节），157 条沿用 040 压缩数据、1 条沿用当前包、2 条重压（`ui.py` / `utils.py`）；逐条校验 CRC / 原始大小 / 压缩方式 / 时间戳 / 内部与外部属性 / `create_system`，WSL 真实解压 `unzip -t` 无错误，权限 146×644 + 14×755
  - **版本号 / Versioning**：042 + 1 个修补模块（`ui.py`）→ `1.3.7.043`
- **1.3.7.042**（警告/错误续行补标记 / follow-up lines of warnings & errors tagged）
  - **问题 / Problem**：多行提示只有首行打了类别标记，续行未打标，导致勾「只看警告 / 只看错误」时提示被截断。典型如 `utils.py` 的「架构不匹配」严重警告：首行已标 `warn`，后续「会导致内核与用户态 ABI 不匹配，开机卡在第一屏」「请确认同为 32 位或 64 位后再移植」两行未打标，过滤视图里只能看到第一行
  - **方案 / Approach**：仍按「只在来源处打标记」处理，不在接收端做续行归并（避免把进度行误收进警告视图）。对 894/895 等 22 处续行补 `tagline('warn', ...)`；另有两处镜像大小策略行改条件标记——`tagline('warn' if fit_size > part_size else None, ...)` 与 `tagline('warn' if is_sparse else None, ...)`，保证只在对应警告成立时才进警告视图，正常路径下仍只在「全部」显示
  - **打标范围 / Tagged sites**：来源处由 254 处增至 278 处（`utils.py` 136→156 / `LKPatch.py` 33→37；其余模块不变）。新增覆盖：架构不匹配续行、SELinux init 降级回退、音频无跨版本保护续行、Treble/VNDK 续行、跨大版本严重警告整块（HAL/图形栈/hwcomposer/稳定 HAL/固件）、图形栈与 hwcomposer 保留说明、cnfix 内置模板回退续行、`ro.` 属性只写一次提示、镜像大小策略行、LK 未检出镜像的查找范围、LK 扫描出的警告文本段、LK 已拦截镜像清单
  - **实证 / Validation**：逻辑回归 31/31；真实 Tk 冒烟 18/18；AST 复扫确认 warn/error 块内剩余未打标行均为正常路径的进度行或 else 分支（如「警告文本: 无（可能已清空）」），无漏标续行；`porttool_cli.py --version` 输出 `1.3.7.042`
  - **版本号 / Versioning**：040 + 2 个修补模块（`utils.py` / `LKPatch.py`）→ `1.3.7.042`
- **1.3.7.040**（日志过滤改为来源标记 / log filter switched to source-side tags）
  - **问题 / Problem**：日志框「只看设备属性 / 只看警告 / 只看错误」原先靠关键词与前缀猜测。`print(x, file=log)` 会分两次 `write`（正文 + 换行），空行把属性区块状态机重置，勾「只看设备属性」后 `├─` 属性行全部丢失；同时 `（非错误）`、`错误 0 个`、`黑屏/壁纸异常`、`仅补缺失`、`缺失的权限配置` 这类普通说明被误判为错误
  - **方案 / Approach**：新增 `porttool/logtag.py`，类别只由来源处的隐藏标记决定——`tagline(kind, text)` 用私用区字符（`\ue000`+类别+`\ue001`）包裹 `prop` / `warn` / `error`，接收端 `LogLabel` 解析标记后入库并剥离文本，整块多行（如 traceback）继承同一类别；识别不到标记的行只在「全部」视图显示，不进任何过滤视图。CLI 侧 `TeeLog` 写 stdout 与日志文件前剥离标记，命令行输出保持不变
  - **打标范围 / Tagged sites**：来源处共 254 处（`utils.py` 136 / `oppo_decrypt.py` 42 / `LKPatch.py` 33 / `ui.py` 24 / `boot_patch.py` 15 / `symlink_fix.py` 4），另有条件标记：LK 校验汇总与大小/内核参数/警告残留/头部、`【流程结束】LK去警告`、镜像一致性自查汇总、LK `apply()` 按日志级别
  - **实证 / Validation**：逻辑回归 31/31（含「带错误/警告前缀的写入点无漏标」与「标记未写到 stderr/stdout」两项扫描）；真实 Tk 冒烟 18/18（Python 3.15.2）；发行 zip 解包自检通过，`porttool_cli.py --version` 输出 `1.3.7.040`
  - **版本号 / Versioning**：033 + 7 个修补模块（`ui.py` / `utils.py` / `boot_patch.py` / `LKPatch.py` / `oppo_decrypt.py` / `symlink_fix.py` / `porttool_cli.py`；新增模块 `logtag.py` 不计入）→ `1.3.7.040`
- **1.3.7.033**（默认方案顺序调整 / default preset order）
  - **调整 / Change**：GUI「芯片类型」默认项由 `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` 改为 `mt6572/mt6582/mt6592 kernel-3.4.67`；两方案在 `configs.py` 与 `configs.json` 中互换位置，CLI `--chipset` 名称与各方案内容均不变
  - **原因 / Reason**：3.4.67 方案通用性更高，实测兼容 3.10.35 内核；3.4.5 方案保留给无 SELinux 一代，避免新用户默认落入特化流程
  - **版本号 / Versioning**：032 + 1 个修补模块（默认方案顺序）→ `1.3.7.033`
- **1.3.7.032**（自更新备份完整性标记 / self-update backup completeness marker）
  - **问题 / Fix**：更新替换脚本原先只检查 `<工具目录>.backup/main.py` 是否存在；若备份复制在写完 `main.py` 后中途失败、文件被安全软件清理，仍可能把半截备份当成完整备份。`update.py` 现在只在 `shutil.copytree` 完整返回后写入同级 `<backup>.complete` 标记（内容 `mtk-porttool-backup-v1`），Windows `.bat` 与 Linux `.sh` 替换脚本先检查标记、再检查 `main.py`；复制失败不会留下标记，脚本拒绝覆盖
  - **标记位置 / Marker placement**：标记放在备份目录旁边而不是目录内部，回滚时不会被复制回程序目录，也不会把上一次的旧标记误当成新备份完成的证据；每次备份前会先删除旧标记
  - **实证 / Validation**：临时目录构造含 `out/` 与旧半截备份的测试树，`prepare_update_backup()` 生成完整备份并写标记，`out/` 被排除；模拟 `copytree` 抛错时标记不存在；Windows `.bat` 与 Linux `.sh` 生成脚本均包含标记检查与 `main.py` 检查
  - **版本号 / Versioning**：031 + 1 个修补模块（自更新备份完整性）→ `1.3.7.032`
- **1.3.7.031**（1KiB 块 ext4 位图偏移修复 / 1KiB block ext4 bitmap offset fix）
  - **问题 / Fix**：块号转块位图索引时补上 `s_first_data_block`。1KiB 块镜像该值为 1，原先直接 `divmod(block, blocks_per_group)` 会把块 772 的位算成 771；涉及 `symlink_fix.py` 的 `_free_block`、`verify_image_integrity`、`fix_block_bitmaps`（含末组有效位数）与 `fscheck.py`
  - **实证 / Validation**：1KiB 干净镜像 `fscheck` 0 错误，`fix_block_bitmaps` 返回 0 且镜像 SHA256 不变；1KiB `!<symlink>` 镜像转换后邻居文件的数据块仍保持标记；4KiB 干净镜像同样 0 修复，030 的 X1 4KiB 产物 `fscheck` 仍为 0 错误，旧 16:33 产物仍准确报 168 个未标记块
  - **版本号 / Versioning**：030 + 1 个修补模块（1KiB 块位图偏移）→ `1.3.7.031`
- **1.3.7.030**（ext4 位序修复 + 打包权限回归修复 / ext4 bitmap bit order & zip permission regression）
  - **位序修复 / Bit order fix**：`symlink_fix.py`、`ext4.py`、`fscheck.py` 中 10 处 `1 << (7 - bit % 8)` 全部改为标准的 `1 << (bit % 8)`（ext4 位图为字节内低位在前，覆盖 7 个函数/位置）。涉及 `_free_block`、`verify_image_integrity`、`fix_inode_bitmaps`、`fix_block_bitmaps` 的置位/清位与空闲计数、`Inode.is_in_use`、`fscheck.py`
  - **实证 / Validation**：原厂 PA03 system.img 修复前 `fscheck` 报 13 个假错误（10 块 + 3 inode），修复后 0 错误；028 生成的 16:00/16:33 两套 system.img 用修复后的检查器实测 168 个真实文件块未标记（`/app/Bluetooth/Bluetooth.apk`、`/bin/6620_launcher` 等），说明旧产物已受污染，需重新生成，不能直接复用
  - **打包权限回归 / Packaging permission regression**：`build_zip.py` 现在为全部条目写入 Unix host（`create_system=3`），`run.sh`、`cnfix.sh`、`bin/linux/**` 统一 0755，恢复 020 的发布包权限；避免 Linux 解压后 `./run.sh` 与自更新 `exec "$APP/run.sh"` 出现 Permission denied
  - **版本号 / Versioning**：028 + 2 个修补模块（位序修复 / 打包权限）→ `1.3.7.030`
- **1.3.7.028**（音量键修复改为默认关闭 / volume key fix off by default）
  - **按反馈调整 / Feedback adjustment**：`fix_volume_key` 保留为可选项，但 `configs.json` 与 `configs.py` 默认改为 `False`（不勾选）；只有 GUI 手动勾选「音量键修复（Generic.kl key2/key4）」或 CLI 显式 `--item fix_volume_key` 时才执行
  - **原因 / Reason**：该问题只在个别设备（X1 MT6582 / BEANSTALK 7.1.2）出现；同方案、同移植源的其他设备此前音量键正常，不应默认改写 `Generic.kl` 的数字键映射
  - **版本号 / Versioning**：027 + 1 个修补模块（默认开关）→ `1.3.7.028`
- **1.3.7.027**（音量键修复 / volume key fix）
  - **新增条目 / New item**：`configs.json` 与 `configs.py` 的 `mt6572/mt6582/mt6592 kernel-3.4.5` 方案新增 `fix_volume_key`（默认开启；1.3.7.028 起改为默认关闭）；GUI 显示为「音量键修复（Generic.kl key2/key4）」，CLI 可用 `--item fix_volume_key` / `--no-item fix_volume_key` 覆盖
  - **修复逻辑 / Fix logic**：`utils.py` 在 system 移植阶段把 `usr/keylayout/Generic.kl` 的 `key 2` / `key 4` 改写为 `VOLUME_DOWN` / `VOLUME_UP`，并同步校正 `mtk-kpd.kl`；幂等，文件缺失或已是目标映射时跳过并打印原因
  - **实证 / Validation**：X1 口袋学习机（MT6582 / BEANSTALK 7.1.2）`getevent` 只出 `KEY_3`（键码 4），系统给 mtk-kpd 加载 `Generic.kl`，原文件把 key4 映射成字符 `3`；修复结果与设备实测文件 `Generic.kl.fixed_lf` 的 SHA256 完全一致（`1189FD5A70ACA910C1EC084AD4EFA37F96D0DABDD192047CD72156C716F10F03`）
  - **自查 / Self-check**：对 `out/20261204-16：33：59/system.img` 运行 `fscheck.py`：2139 inode / 159171 数据块，0 错误；注意该已刷镜像仍是旧 `Generic.kl`，需重跑移植或重打镜像后本条修复才进入产物
  - **版本号 / Versioning**：026 + 1 个修补模块（音量键修复；`configs` / `ui` 为同一条目配套）→ `1.3.7.027`
- **1.3.7.026**（底包大小打包 + 文件框焦点 + ext4 block bitmap + 全局配置 / fit-size, dialog focus, block bitmap & global flags）
  - **按底包镜像大小打包 / Fit base image size**：GUI 移植条目新增「按照底包镜像大小打包」复选框（位于「忽略底包镜像大小限制」上方），切换方案时复位；`utils.py` 新增 `fit_base_size` 尺寸策略与 `__calc_system_img_size()`：raw 底包取文件大小，sparse 底包取 `total_blks * blk_size`，关闭时退回旧的内容+预留封顶逻辑；CLI 新增 `--no-fit-base-size`
  - **文件框焦点修复 / File dialog focus fix**：包装 `_askopenfilename` / `_askdirectory` 强制传 `parent`；新增原生对话框存活计数 `_native_dialog_depth` 与 `_file_chooser_active`；`FileChooser.transient(parent.winfo_toplevel())`；日志区悬停聚焦在对话框活跃时直接返回，避免主界面抢焦点把文件选择框挡到后面
  - **block bitmap 修复 / Block bitmap repair**：`symlink_fix.py` 新增 `fix_block_bitmaps()`，遍历所有可达 inode 的 extent/xattr 块，并补标记各组 block bitmap / inode bitmap / inode table 元数据块；按位图重算 `bg_free_blocks_count`、超级块空闲块计数并重算 `GDT_CSUM`，修复 `make_ext4fs` 漏标数据块与 inode table 尾部块
  - **生成流程接入 / Pipeline hook**：`utils.py` 的 raw/SDAT 与直接 system.img 两条生成路径，都在 inode bitmap 修复后调用 block bitmap 修复，再执行一致性自查
  - **自查遍历修正 / Verifier traversal fix**：`verify_image_integrity()` 与 `fscheck.py` 不再只递归目录，普通文件/符号链接的 inode 与数据块也纳入检查，避免只报目录块、漏报文件块
  - **全局开关配置 / Global flags**：`configs.json` 顶层新增 `global_flags`（`fit_base_size` / `ignore_sysimg_size_limit`），GUI 初始值/切换方案复位值与 CLI 未显式传参默认值统一从该区读取；`configs.py` 加载时把全局区与方案列表分离，旧配置缺该键时回退内嵌默认值，配置文件缺失时生成的新 `configs.json` 也包含该区
  - **实测 / Validation**：4.6GB system.img 副本修复前 7 个数据块 + 61 个元数据块未标记；修复后共补 68 块，`fscheck` 检查 2139 inode / 159171 数据块 0 错误，组/超级块空闲计数一致
  - **版本号 / Versioning**：020 + 6 个修补模块（`ui.py` / `utils.py` / `porttool_cli.py` / `symlink_fix.py` / `fscheck.py` / `configs.py` 全局配置）→ `1.3.7.026`
- **1.3.7.020**（§203 复验修补 / post-audit fix）
  - **自更新备份瘦身 / Lean update backup**：备份改用 `shutil.copytree` 并排除 `out/`、`tmp/`、`ramdisk/`、`kernel/`、`bootinfo/`、`__pycache__/`、`.git/`、`*.log`，不再把用户解包产生的几百 MB 到几 GB 运行时目录复制进 `<app>.backup`；保留 `configs.json` 等配置
  - **回滚保留运行时 / Runtime-safe rollback**：Windows 与 Linux 的回滚不再镜像删除工具目录，只把备份中的代码/配置覆盖回原位，避免失败回滚把用户 `out/` 一并删掉
  - **配置备份 / Config backup**：覆盖更新前把现有 `configs.json` 复制为 `configs.json.bak`，手工改过配置的用户可一键恢复
  - **重启窗口 / Restart window**：Windows 更新成功后用独立 `cmd /c` 窗口重启 `run.bat`，脚本错误和 `pause` 提示不再被 `/B` 隐藏
  - **打包清理 / Package cleanup**：发行 zip 不再包含 `porttool/test_legacy345.py`（仅源码树保留用于手动回归）；`获取brotli解压组件.bat` 移除 `ghfast.top`、`mirror.ghproxy.com` 两个第三方镜像，仅保留 Google 官方 GitHub 地址与固定 SHA256 校验
  - **版本号 / Versioning**：019 + 1 个修补模块（`update.py` 自更新备份/回滚/配置/重启）→ `1.3.7.020`
- **1.3.7.019**（§202 复验加固 / post-audit hardening）
  - **自更新备份/回滚 / Self-update backup & rollback**：替换前把当前程序目录完整备份到同级 `<app>.backup`；Windows 用 `robocopy /MIR` 先备份，覆盖失败时用备份镜像回滚；Linux 用 `cp -a` 备份 + `set -eu`，复制失败先删除半覆盖目录再从备份恢复；不再出现“新 .py + 旧 .pyd”的半覆盖状态
  - **更新包 SHA256 / Update SHA256**：`latest_version.txt` 新增 `update_sha256=`，`download_update()` 边下载边计算 SHA256，与远端字段不一致时删除下载文件并拒绝安装
  - **更新期间拦截与清理 / Update guard & cleanup**：移植流程 `is_running` 时点击“下载并安装”直接提示并拒绝；替换成功后删除 `mtk_porttool_update.zip` 与解压暂存目录，失败路径也清理下载文件
  - **32 位架构拦截 / 32-bit architecture guard**：`archdetect.py` 不再放行 Linux `arm`/`x86`，仅允许随包有二进制对应的 `aarch64`/`x86_64`，避免通过检测后找不到 magiskboot/openssl
  - **OpenSSL 超时 / OpenSSL timeout**：`_openssl_decrypt()` 增加 120s 超时并捕获 `TimeoutExpired`，大块解密卡住时不再无限挂起
  - **fsutil 内联 / fsutil inline**：将仅 `oppo_decrypt.py` 使用的 `porttool/fsutil.py` 两个函数内联回解密模块，移除独立小模块；独立 OPPO 工具同步同一改法
  - **版本号 / Versioning**：016 + 3 个修补模块（自更新加固 / 架构检测 / OpenSSL 超时）→ `1.3.7.019`
- **1.3.7.016**（11 项健壮性与可移植性修补 / 11 robustness & portability fixes）
  - **x86_64 magiskboot / x86_64 magiskboot**：`bin/linux/x86_64/magiskboot` 原为误放的 aarch64 ELF，现替换为官方 Magisk v31.1 的 x86_64 静态二进制；启动时按 ELF `e_machine` 校验主机架构，错放时明确报错而不是执行失败
  - **Linux 可执行权限 / Linux executable bits**：`run.sh`、`cnfix.sh`、`bin/linux/**` 在 git index 与 release zip 中统一为 `0755`（zip `create_system=3`），避免 Linux 解压后 Permission denied
  - **启动前置检查 / Startup preflight**：`run.sh` 先检查 `python3` 是否存在且版本 ≥ 3.10，缺失/过低时中文报错并 `exit 1`；Windows `run.bat` 保留同类检查
  - **版本比较 / Version comparison**：更新检查不再用字符串相等，新增 `parse_version`/`compare_versions`/`version_status`，支持 `1.3.7.006 > 1.3.7.005`、`1.3.7 == 1.3.7.000`、`v` 前缀与缺位补零；远端更旧/相同/更新分别给出明确提示
  - **命令超时 / Command timeout**：`portutils.execv()` 默认按命令类型设置超时（magiskboot 120s、simg2img/img2simg 300s、make_ext4fs 600s，其余 300s），超时返回 `(-2, …)` 并终止子进程，避免解包/打包卡死
  - **符号链接健壮性 / Symlink robustness**：Windows `__readlink()` 对 `OSError`/`UnicodeError` 返回 None；`__pack_fit_size()` 改用 `lstat()`，断链/目录链接不再中断容量统计
  - **组件下载安全 / Component download security**：`获取openssl加速组件.bat` 改用 FireDaemon 官方 3.5.9 包，`获取brotli解压组件.bat` 改用 Google 官方 v1.2.0；两者均先 `certutil` 校验固定 SHA256 再解压，Brotli 的镜像仅作传输兜底且同一哈希校验，失败即删除
  - **解密磁盘与临时文件 / Decrypt disk & temp cleanup**：`_ozip_decryptfile()` 解密前用 `shutil.disk_usage()` 预检 `dsize*1.2` 空间，失败清理 `.tmp`，成功后 `os.replace()` 原子替换；调用点检查返回值，失败中止而不是继续
  - **程序内自更新 / In-app self-update**：更新弹窗新增「下载并安装」；下载限 http/https、300 MiB 上限并校验 Content-Length，`stage_update()` 拒绝绝对路径/`..`/非预期顶层目录且要求 `main.py`、`run.bat`、`porttool/utils.py`，Windows 用 `robocopy` 覆盖后重启、Linux 用 `cp -a` 后 `exec run.sh`
  - **版本号 / Versioning**：按「修 N 升 N」，005 + 11 项修补 → `1.3.7.016`
  - **开发自检脚本 / Dev self-test**：`porttool/test_legacy345.py` 保留在源码树用于 3.4.5 回归自检（37 项）；它只在手动执行时运行，不影响正常启动。1.3.7.020 起不再打入发行 zip。
- **1.3.7.005**（PR #8 合并后的稳定性修补 / post-merge stability patch）
  - **新预设 / New preset**：合并 [@Xxinn034](https://github.com/Xxinn034) 的 PR #8，新增 `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` 预设（11 套）；预设保留 `legacy345_mode` + Binder/SELinux/模块序/fstab 全套 3.4.5 适配项
  - **模块加载段重写 / Module block rewrite**：插入点改回「第一条模块行所在的 on 段」，注释/空行隔开不再把 12 条 insmod 插成顶层；无 insmod 行时只补在 `on post-fs-data` / `on boot` 段尾，找不到 on 段拒绝改；`.ko.ko` 兜底修复；每个模块保留自己的命令形态与参数（`mac=...` 不再被复制给全部模块）；wlan 槽位按 donor 的 `mt6572/mt6582` 变体选择；其他 on 段不跨段搬动、不重复补
  - **Binder 补丁 / Binder guard**：Binder 缺陷特征必须唯一，多处命中拒绝盲选；site/cave 4 字节对齐校验；`beq site_va - 0x50` 作为待验证假设，回跳目标必须在 kernel 地址范围内、非空、不与 cave 重叠，否则放弃补丁；所有 B/BEQ 校验 ±32MB 与端点范围；新增 ADR (`add/sub pc`) 引用扫描，避免 cave 落在被 `ADR` 引用的零区
  - **SELinux 分支 / SELinux branch**：按 donor init 字节取证自动分流——`patched`/`unknown` 写 `androidboot.selinux=disabled` 作保险；`stock`/`partial` 判定为「cmdline 无法修复」，立即中止本次移植并明确告警，不再产出必然重启进 recovery 的包
  - **fstab 对齐 / fstab align**：`align_fstab` 同时扫描根 `init.rc` 与 `init.mt*.rc` 的 `mount_all`，覆盖 fstab 引用写在根 rc 的 donor
  - **代码折叠 / Code fold**：删除 PR 新增的独立 `porttool/legacy345.py` 与 `Legacy345Porter`/`BootImage` 死代码（含 `/dev/emmc@android`、`size=0x600000`、`t6-insmod`、`chipid 0x6572` 等机型硬编码），标准管线用到的 `KernelImage`/`patch_binder`/`find_cave`/`rewrite_mtk_module_loads`/`classify_init_selinux_boot` 全部折进 `porttool/utils.py`；测试改为直接测上线函数
  - **版本号 / Versioning**：按「修 N 升 N」，001 + 4 个修补模块（模块段 / Binder / SELinux / fstab 根 rc）→ `1.3.7.005`
- **1.3.7.001**（Linux/ARM64 解密环境补全 + OPPO 核心合并 + UI 小功能 / Linux & ARM64 decrypt stack + OPPO core merge + UI niceties）
  - **OPPO 解密核心合并 / OPPO decrypt core merge**：`oppo_decrypt.py` / `brotli.py` 与独立版 `oppo-firmware-decrypt` 1.0.0.009 对齐——平台/架构过滤更严格（WSL 下不再误用 Windows `openssl.exe`、ARM64 不再尝试 x86_64 二进制）、OZIP 小块改走 pyaes 批量路径、失败路径与临时目录清理加固；新增 `porttool/fsutil.py`（带 Windows 只读属性清理的 `_rmtree`；019 已内联回 `oppo_decrypt.py`）
  - **Linux/ARM64 随包组件 / Bundled Linux & ARM64 components**：新增 `bin/linux/{aarch64,x86_64}/openssl` 与 `brotli`，`porttool/_vendor_brotli/` 补齐 cp312–cp315 的 aarch64 wheel（cp315 为自编 `linux_aarch64`）；Linux/ARM64 上 3GB 级 OZIP/OPS 解密由纯 Python pyaes 回退转为随包 OpenSSL 加速，无需系统安装 openssl
  - **临时目录对齐 / Temp dir aligned**：临时缓存统一回到工具目录 `tmp/oppo_decrypt/`（解密结束自动清理），不再依赖输出目录可写
  - **UI 小功能 / UI niceties**：窗口图标改用透明标题栏 `app_blank.ico`（非 Windows 用 `app.png`）；标题栏左侧新增 `app_header.png` LOGO，点击跳转作者 GitHub 主页；日志输出区顶部新增「清空日志」按钮（同步清空待写入队列，避免清空后残留日志回填）
  - **版本号 / Versioning**：补全 Linux/ARM64 解密环境属于功能增强，z 位 6→7、p 位重置为 001 → `1.3.7.001`
- **1.3.6.012**（配置与启动可用性修补 / config & startup robustness patch）
  - **内嵌配置漂移修复 / Embedded config drift fix**：`configs.py` 的内嵌默认表长期未随 `configs.json` 更新（内嵌 9 套方案 vs json 10 套、按叶子键比对 101 处差异，缺 `OPPO 固件解密`、`_ext` 分区拆分键、camera/malidriver 新条目，`replace_gralloc`/`replace_hwcomposer` 内嵌 `True` 而 json `False`），在缺少 json 或 json 损坏时用户拿到的其实是旧配置；现已以 `configs.json` 为准重建内嵌表，`ast.literal_eval` 回环比对 `== json` 通过
  - **配置降级不再静默 / No more silent config fallback**：新增 `CONFIG_LOAD_STATE` / `CONFIG_LOAD_MESSAGE`，启动后按状态弹窗——json 解析失败弹警告并附错误原文与修复指引，首次运行自动生成配置弹提示；不再只往 stderr 打印（GUI 模式下 stderr 等效于不存在）
  - **单实例跳转修复 / Single-instance focus fix**：`singleton.py` 只 `import ctypes` 却使用 `ctypes.wintypes.RECT`，「跳转至正在运行的程序」抛 `AttributeError` 静默失效；补 `ctypes.wintypes` 导入；跳转失败也不再无条件关闭本实例，改为在提示窗说明「未能定位到窗口，可手动切换或点清除状态锁」
  - **启动脚本前置检测 / Launcher preflight**：`run.bat` 增加 Python 存在性与 3.10+ 版本检测（实测 `python --version` 而非 `where`，避开 WindowsApps 零字节存根），失败时给中文提示并 `pause`，不再启动失败即闪退；UTF-8 + `chcp 65001` 保证提示在 CMD 与网页端都不乱码
  - **版本号 / Versioning**：按模块数规则，009 +3 模块（配置加载 / 单实例跳转 / 启动脚本）→ 1.3.6.012
- **1.3.6.009**（1.3.6.007 的紧急修补 / emergency patch for 1.3.6.007）
  - **mddb 替换崩溃修复 / mddb replacement crash fix**：底包 `etc/mddb` 为符号链接标记文件、移植源为真目录时，原文件分支以写模式打开目录抛 `PermissionError [Errno 13]` 导致移植中断；文件分支与通配文件分支加「类型对冲」，目标已存在为目录时先删除再写入，保证替换结果与源形态一致
  - **外置 combo 守护注入 / External combo daemon injection**：外置 MT6630 类 combo（需 wmt_loader + wmt_launcher 双守护）移植到 SoC 内置 CONSYS 方案（仅 wmt_loader）时，ramdisk 缺 wmt_launcher service 致守护永不启动、STP 通道未建、固件未加载、WiFi/BT 全挂；`__port_boot` 自动从底包正常 .rc 提取 wmt_launcher 完整 service 块、插入移植源 wmt_loader 后（已存在则跳过，排除 factory/meta），复用底包命令行
  - **版本号 / Versioning**：按模块数规则，007 +2 模块（文件替换 / ramdisk 注入）→ 1.3.6.009
- **1.3.6.007**（版本号体系变更 + 攒批治理 / versioning change + batched governance）
  - **版本号变更 / Versioning**：版本号由 `1.3-beta6p2` 切换为新格式 **`1.3.6.007`**（`x.y.z.ppp`——x.y=主版本、z=beta号、ppp=p号三位数，如 003=原 beta6p3）。**ppp 升号规则改为按本次修补模块数升**（修 N 个模块升 N），不再按发布次数 +1；本次 4 模块：configs 条目体系 / GUI 显示层 / 接口手册 / tkinter 懒加载
  - **移植条目拆分 / Item split**：与上游存在差异的条目拆为「上游定点」+「扩展」两条（mt6572 拆 gralloc/hwcomposer/malidriver/ril/firmware/mddb/libshowlogo 7 条、G79 拆 camera/malidriver/firmware/mddb/libshowlogo 5 条），扩展默认关，两条都勾 = 拆分前完整行为；**仅移植内核方案补回** `replace_firmware`/`replace_mddb`（对齐上游 kernel-only 行为）
  - **条目顺序重排 / Item order**：存储修复·boot/system、WiFi、音频HAL primary、音频配置/参数 置顶（GUI 与 CLI `--items` 输出同步）
  - **GUI 标签简化 / Label cleanup**：去掉「上游定点」字样、「后引入扩展」改为「扩展」
  - **tkinter 懒加载修复**：GUI 启动不再因 tkinter 导入顺序异常抛错
- **1.3-beta6p2**（1.3-beta6p1 的紧急修补 / emergency patch for 1.3-beta6p1）：wifi 替换列表恢复上游行为——configs 移除 `libwifi-service`/`libwpa_client`/`libpalwlan_mtk` 等预编译 so（含 lib64 变体），修复 C80 学习机（MT6735）移植 Lineage 14.1 卡开机动画根因（Android 5.x 旧库混入 7.1.2 system → `dlopen failed: cannot locate symbol "ucnv_open_53"` → WifiP2pService 无法加载 → system_server 崩溃循环）；新增「忽略底包镜像大小限制」开关（CLI `--ignore-sysimg-size-limit` / GUI 复选框，sparse 底包文件大小≠分区容量时按内容+预留生成，默认不勾选并有变砖风险提示）；镜像预留比例化（固定 64MiB → `max(64MiB, 内容/32)`，覆盖 inode 表随镜像增长，镜像 >3.2GiB 时固定 64MiB 系统性不足、实测差 0.9MB 失败）；打包失败上报修复（make_ext4fs/img2simg 失败不再静默 `return`，CLI exit 2 / GUI 显示失败并清理半成品镜像）；GUI 开关跨方案重置、sparse 严格检测、风险提示补强；发行版打包修复（补回 `run.bat` 一键启动脚本）
  - **1.3-beta6p2** (emergency patch for 1.3-beta6p1): wifi replacement list restored to upstream behavior — removed prebuilt `libwifi-service`/`libwpa_client`/`libpalwlan_mtk` .so (incl. lib64 variants); fixes the C80 learning pad (MT6735) Lineage 14.1 boot-loop root cause (Android 5.x libs in a 7.1.2 system → `dlopen failed: cannot locate symbol "ucnv_open_53"` → WifiP2pService fails → system_server crash loop); new "ignore base image size limit" switch (CLI `--ignore-sysimg-size-limit` / GUI checkbox — for sparse bases whose file size != partition capacity, generates by content+reserve, unchecked by default with a brick-risk warning); mirror reserve now scales as `max(64MiB, content/32)` (fixed 64MiB proved insufficient above ~3.2GiB, a real 0.9MB shortfall failure); pack failures now raise errors instead of silent `return` (CLI exit 2 / GUI failure notice) with half-built images cleaned up; GUI switch reset across profiles, strict sparse detection (reuses imgextractor.is_sparse_image), stronger warnings; release packaging fix (the `run.bat` one-click launcher is back).
- **1.3-beta6p1**（1.3-beta6 的紧急修补 / emergency patch for 1.3-beta6）：修复 GUI 勾选「音频HAL primary」时抛 `AttributeError`（`_portutils__replace_audiohal` 名称改写问题，utils.py 闭包调用误加 `self.`）导致移植中断；音频三组默认策略实证修正——PA03 设备（底包 mt6735m/Android 6.0 → 移植源 mt6737m/Android 7.1.2）实测发现 `audiodriver` 默认勾选会把底包引擎库（`libaudiocompensationfilter`/`libaudiocomponentengine`）盖入移植源，与高版本框架不配套导致**媒体流无声（系统音正常）**，现三组（`audiodriver`/`audiohal`/`audioconf`）默认全部不勾、完全不动音频，需要时按需勾选；UI 新增「点击获取移植包（KoCleo提供）」入口，引入 KoCleo 的资源站链接（[kc.fuquan.moe](https://kc.fuquan.moe/)，提供移植包大全与设备测试资源）
  - **1.3-beta6p1** (emergency patch for 1.3-beta6): fixed the GUI crash when checking "音频HAL primary" — `AttributeError: _portutils__replace_audiohal` (name-mangling bug, a stray `self.` on a closure call in utils.py) that aborted porting; audio trio default policy corrected by on-device evidence — on a PA03 (base mt6735m/Android 6.0 → donor mt6737m/Android 7.1.2), the `audiodriver` default-on shipped the base's engine libs (`libaudiocompensationfilter`/`libaudiocomponentengine`) into the donor, mismatching the newer framework and causing **silent media stream (system sounds fine)**; all three audio groups (`audiodriver`/`audiohal`/`audioconf`) now default OFF — audio is untouched unless explicitly checked; UI adds a "点击获取移植包（KoCleo提供）" entry linking KoCleo's resource site ([kc.fuquan.moe](https://kc.fuquan.moe/) — porting package collection & device testing).
- **1.3-beta6**：新增 32/64 位架构校验（移植流程内自动对比底包与移植源 ABI，检测到不匹配时输出明确警告，提前规避"32 位移植包移植 64 位底包导致卡一"类问题）；kernel 替换组保护（kernel.gz 不再因打包流程被误清理或导致打包失败，G79 方案修复）；图形栈三组默认关闭（`replace_malidriver`/`replace_gralloc`/`replace_hwcomposer` 默认 `False`，与老工具一致，避免跨机型图形合成异常/黑屏/卡二）；内置 brotli 库补齐 Python 3.15（cp315）组件——Windows `win_amd64` 本地编译 + Linux `manylinux2014` 云编译，Python 3.15 用户开箱即用、无需 pip 安装；软链接全量补齐与多项解包/打包边界修复（#268~#272）
  - **1.3-beta6**: added 32/64-bit architecture check (the porting flow now compares base ROM vs source ABI automatically and prints a clear warning on mismatch, preventing "32-bit source onto 64-bit base → stuck at logo" issues); kernel replacement group protection (kernel.gz no longer wrongly cleaned up or failing the pack step — G79 fix); graphics stack trio defaults off (`replace_malidriver`/`replace_gralloc`/`replace_hwcomposer` default `False`, matching the old tool, avoiding cross-model graphics compositing corruption/black screen/stuck-at-logo); vendored brotli now covers Python 3.15 (cp315) — Windows `win_amd64` built locally + Linux `manylinux2014` built in the cloud, so Python 3.15 users work out of the box with no pip install; full symlink backfill and more unpack/pack edge fixes (#268~#272).
- **1.3-beta5p5**：国内网络/时间服务器修复机制重构——由依赖 init.d/sysinit 执行器的开机自启脚本，改为向 boot 侧 init.rc 注入原生 `service cnfix`（`on property:sys.boot_completed=1` 触发，Android 4.x 起通用），开机由 init 以 root 直接执行 `/system/bin/cnfix.sh` 写 settings 全局表；脚本不再自删、改为逐键先检测后写入（幂等），恢复出厂/清空 settings 表后下次开机自动重写、持续生效；无需 root/ADB、不依赖 init.d/sysinit（词典笔等精简 ROM 无 init.d 执行器也能生效，实机验证：清表后刷入自动写回 ntp_server 与 captive portal 国内节点）
  - **1.3-beta5p5**: China network/time-server fix mechanism reworked — replaced the init.d/sysinit-dependent boot script with a native `service cnfix` injected into boot-side init.rc (`on property:sys.boot_completed=1`, syntax works since Android 4.x); init now runs `/system/bin/cnfix.sh` as root at boot to write the settings table; the script no longer self-deletes and is idempotent (per-key check-then-write), so after a factory reset / settings wipe it rewrites automatically on next boot; no root/ADB needed, no init.d/sysinit dependency (works on slim ROMs like the dictionary pen without an init.d executor — verified on-device: settings wiped, re-flashed, ntp_server + captive portal China nodes auto-restored).
- **1.3-beta5p4**：存储修复按 AMG 教程原文重做（无条件删除所有 `/devices/` 存储声明、仅补 sdcard1/usbotg 标准 voldmanaged 行；init.rc 删除 `ro.vold.primary_physical` 但保留注释行、存储 symlink 逐列对齐、on fs 块无条件添加教程固定 4 行——产物与群友手工按教程正确修补的 boot-new.img 逐行一致，修复“单卡槽设备刷入后冒出多个损坏 SD 卡卷”）；fstab 无芯片名场景加固（`mount_all` 引用优先级：芯片名 fstab → 裸 fstab → 仅辅助表时跳过并提示）；芯片名推补（无法从 fstab 文件名推出时，扫描包内 `init.mtXXXX.rc` / `ueventd.mtXXXX.rc` 等文件名正则统计推导，不再因裸 fstab 跳过 init.rc 修补）
  - **1.3-beta5p4**: storage fix reworked strictly per the AMG tutorial (unconditionally removes all `/devices/` storage lines, adds only standard sdcard1/usbotg voldmanaged lines; init.rc drops `ro.vold.primary_physical` while keeping the comment, aligns storage symlinks column-by-column, unconditionally inserts the tutorial's fixed 4 lines in the on fs block — output now line-identical to a peer's hand-made boot-new.img correctly patched per the tutorial, fixing the "multiple damaged SD volumes on a single-slot device" issue); fstab-without-chipname hardening (mount_all reference priority: chip-named fstab → bare fstab → skip with notice when only auxiliary tables exist); chip-name inference (when the fstab filename yields no chip name, scans filenames such as `init.mtXXXX.rc` / `ueventd.mtXXXX.rc` and infers by regex count, so a bare fstab no longer skips the init.rc patch).
- **1.3-beta5p3**：权限/SELinux 配置全局去重（system_fs_config 按路径去重，与 system_file_contexts 对齐，修复镜像打包时重复条目导致 make_ext4fs 生成失败）；卡刷脚本移除冗余格式化（updater-script 不再重复执行 mke2fs，卡刷打包耗时减半）；updater-script 解析健壮性（symlink 纯数字目标强制加引号、解析/重写正则支持参数内括号）；解包/软链接边界修复（tmp/install 目录排除改精确匹配、symlink 目标超 4KB 防御性截断、imgextractor 配置目录参数化）；CLI 帮助文案修正（fscheck 位置参数必填说明与实现对齐，接口不变）
  - **1.3-beta5p3**: permission/SELinux config global dedup (system_fs_config dedup by path, aligned with system_file_contexts, fixing make_ext4fs failure on duplicate entries); updater-script redundant formatting removed (no repeated mke2fs — flashable packaging time halved); updater-script parsing robustness (pure-digit symlink targets quoted, regex supports parens inside args); extraction/symlink edge fixes (tmp/install exclusion now exact-match, >4KB symlink targets defensively truncated, imgextractor config dir parameterized); CLI help text fix (fscheck positional arg requirement aligned with implementation, interface unchanged).
- **1.3-beta5p2**：国内网络/时间服务器修复（移植时注入开机自启脚本，将网络连通性检测服务器与 NTP 时间同步服务器切换为国内节点，执行完成后自动清理脚本，设备具备 root/ADB 权限时直接生效）；软链接（symlink）往返修复（#193——解包还原软链接属性、打包正确转回软链接，避免 toybox 等被当作普通小文件刷入导致命令不可执行）；Linux 真软链接往返补强（类 Unix 环境解包产生的真 symlink 正确写回软链接条目）
  - **1.3-beta5p2**: China network/time-server fix (injects a boot-time self-cleaning script that switches the WiFi connectivity check + NTP to China nodes; effective when the device has root/ADB); symlink round-trip fix (#193 — restores symlink attributes on unpack and writes back real symlink entries on pack, so toybox etc. are no longer flashed as ordinary small files); Linux real-symlink round-trip hardening (real symlinks produced on Unix-like systems now map back to symlink entries correctly).
- **1.3-beta5p1**：存储修复拆分为两个独立条目——`存储修复·boot侧`（fstab 收敛 + init.rc 挂载修正，**默认勾选**）与 `存储修复·system侧`（兜底替换 sdcard/vold，默认不勾选，仅当 boot 侧修复失效时尝试）；system 侧新增**版本一致性守卫**（底包与移植源 Android 大版本不一致时自动跳过，避免 vold/sdcard 跨版本不兼容）
  - **1.3-beta5p1**: split storage fix into two independent items — "Storage fix · boot-side" (fstab convergence + init.rc mount fix, **checked by default**) and "Storage fix · system-side" (fallback sdcard/vold replacement, unchecked by default, try only when boot-side fix fails); system-side now has a **version-consistency guard** (auto-skips when base and porting source are on different Android major versions to avoid vold/sdcard cross-version incompatibility).
- **1.3-beta5**：新增「存储修复（收敛外置存储）」移植条目（仅 mt6572/mt6582/mt6592 方案）——boot 侧 fstab 收敛 + init.rc 挂载修正，system 侧底包 sdcard/vold 替换；打包过滤加固（`del_`/`tmp_` 前缀开发脚本不再混入发行包）；修复单实例弹窗 NameError（`Tk`/`singleton` 未定义，触发“同目录已有实例”必崩）；README 补充仓库地址（GitHub/Gitee）、目录快速跳转、支持方案与移植条目说明
  - **1.3-beta5**: new "Storage fix (converge external storage)" porting item (mt6572/mt6582/mt6592 only) — boot-side fstab convergence + init.rc mount fix, system-side base sdcard/vold replacement; packaging filter hardened (`del_`/`tmp_`-prefixed dev scripts no longer leak into release); fixed single-instance dialog NameError (`Tk`/`singleton` undefined, crash when "already running" pops up); README adds repository links (GitHub/Gitee), TOC jump links, presets & porting-item docs.

- **1.3-beta4**：新增风险提示（窗口底部刷机备份提醒）、日志分割线（每次任务前打印 `=` 分割线便于定位）、国内服务器移植条目（WiFi 连通性检测 + NTP 对时改为国内节点）；Python 3.10 启动探测修复（#178——文件级 import 在版本探测前就因 match-case 语法崩溃，改为延迟导入，低版本现在能看到友好提示而非 SyntaxError）；启动日志首行显示 Python 环境；pyaes Python 2 残留代码清理；OPPO 解密 Linux NameError 修复；brotli.py Pylance 警告消除；auto 模式精准扫描配置微调
  - **1.3-beta4**: added risk warning (bottom backup reminder), log divider line before each run, and a new porting item to switch WiFi connectivity check + NTP to China nodes; Python 3.10 startup probe fixed (#178 — lazy imports so old Python shows a friendly message instead of SyntaxError); startup log shows Python environment; pyaes Python 2 dead code removed; OPPO decrypt Linux NameError fix; brotli.py Pylance warnings silenced; auto-mode precise scan config tweaks.
- ⚠️ **1.3-beta3p2（紧急修复，强烈建议立即更新 / emergency fix — please update）**：实机实锤修复「同芯片同安卓版本仍卡第二屏、外放无声」的严重问题——旧 auto 模式会关键词全目录瞎扫，把底包的 `audio.primary` / `gralloc` / `hwcomposer` / `sensors` 等 HAL 盖进移植包；即使同芯片同安卓版本，不同厂商这些 HAL 也不通用，盖错后 audioserver 崩溃（SIGSEGV），表现为卡第二屏但 ADB 可连、外放无声。现改为按配置表精准识别，且音频/显示/传感器 HAL 默认不再自动替换、保持移植包原样；gralloc/hwcomposer 单独勾选时日志警告必须成套替换；移植条目改中文显示；修复条目区滚动顶部露白。**旧版本产出的包不保证能开机或有声音，请更新后重新移植。**
  - ⚠️ **1.3-beta3p2 (emergency fix — please update)**: fixes a serious issue where porting could still end at boot-loop / no external audio even on the same chip and Android version. The old auto-mode keyword scan blindly copied the base's `audio.primary` / `gralloc` / `hwcomposer` / `sensors` HALs into the donor; these HALs are not interchangeable across vendors even on the same chip, so a mismatch crashes audioserver (SIGSEGV) — device stalls at second boot screen with ADB available but no sound. Now scans precisely per config table, and audio/display/sensor HALs default to NOT being replaced (kept from the donor); warns in the log when gralloc/hwcomposer are checked without their pair; porting items now show Chinese labels; fixes the scroll-area empty-gap. **Packages produced by older versions may not boot or may be silent — please update and re-port.**
- 1.3-beta3p1（1.3-beta3 的紧急修补 / emergency patch for 1.3-beta3）：修复 Linux 端移植必崩（`bin/linux/` 下 8 个可执行文件 git 位 100644→100755 + zip 打包显式写 0755，解压即带执行位，无需手动 chmod）；change_locale 加 `persist.sys.locale` 兜底（底包只写 persist 键时也能同步语言区域）；Magisk APK 文件选择加 `*.apk` 过滤；CLI 手册退出码表修正（【参数错误】归退出码 1，退出码 2 改为【移植异常】/【解密异常】）；openssl 加速组件 bat 删重复 `:download` 标签 + fulgan 源 403 时提示自动切换国内可直连备用源
  - 1.3-beta3p1 (emergency patch for 1.3-beta3): fixed Linux porting crash (8 `bin/linux/` executables now 100755 in git + zip embeds 0755, executable on extract without manual chmod); change_locale falls back to `persist.sys.locale`; Magisk APK picker now filters `*.apk`; CLI manual exit-code table corrected (【参数错误】is exit 1, exit 2 now lists 【移植异常】/【解密异常】); openssl bat dedup'd the `:download` label + fulgan 403 now prompts automatic fallback to the China-direct mirror.
- 1.3-beta3（自 beta2p2 之后的所有改动 / all changes after beta2p2）：新增 OPPO 固件解密方案（OFP / OZIP / OPS 识别与解密，兼容大多数安卓版本，输出类型复用 zip卡刷包 / img镜像，自动识别明文 OZIP，参考 [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK) 实现）；openssl 加速组件随包分发（内置 1.0.2u 四件套 + 逐项探测链 + 安装/重装/卸载 bat，解密默认走 openssl 后端）；brotli 解压组件随包分发（内置多平台库 + brotli.exe，无需 pip）；解密分区镜像动态收集（system/product/odm 全覆盖）；CLI 新增 `decrypt` 子命令；系列解密修复（pyaes CFB/ECB 接口、openssl 攒批性能优化、zip 损坏明确提示、解密失败不再误报等）
  - 1.3-beta3: added OPPO firmware decryption preset (OFP/OZIP/OPS recognition & decryption, works on most Android versions, output type reused zip-flashable/img-images, auto-detects plaintext OZIP, based on [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK)); bundled openssl accelerator components (1.0.2u four-piece set + probe chain + install/reinstall/uninstall bat, decryption defaults to openssl backend); bundled brotli decompression components (multi-platform libs + brotli.exe, no pip needed); dynamic partition-image collection (system/product/odm); CLI `decrypt` subcommand; decryption fix round (pyaes CFB/ECB, openssl batching perf, clear corrupt-zip notice, no false "decrypt failed").
- 1.3-beta2p2（1.3-beta2p1 的紧急修补 / emergency patch for 1.3-beta2p1）：修复 zip 移植源崩溃（输入概览 UnboundLocalError）；非 sdat zip 输出不再包含未移植的 donor 原版 system.img；CLI LK patch 空转改为强制指定补丁；CLI Magisk 架构默认对齐 GUI（arm64）；发行版 Linux 工具执行权限修复（zip 内 0755 + 运行前自动 chmod）；run.sh shebang 规范化为 /bin/sh；p2 归档轮收尾——Magisk stub 链路修复（stub.apk 缺失不再传空参数 + 输出缺失警告）、平板方案无效「替换init」残留条目清理、boot 移植 init 替换空值守卫（防静默空转）、解包 symlink 目标路径引号清理
  - 1.3-beta2p2 (emergency patch for 1.3-beta2p1): fixed zip-donor crash (UnboundLocalError in input overview); non-sdat zip output no longer embeds the unported donor system.img; CLI LK patch no longer idles silently (requires at least one patch flag); CLI Magisk arch default aligned with GUI (arm64); release Linux tool exec-permission fix (0755 in zip + auto chmod before exec); run.sh shebang normalized to /bin/sh; p2 archiving round — Magisk stub fixes (no empty argv when stub.apk missing + missing-stub warning), tablet preset invalid "replace init" leftover cleanup, empty-value guard for boot init replacement (no silent no-op), symlink target quote cleanup in extraction.
- 1.3-beta2p1（1.3-beta2 的紧急修补 / emergency patch for 1.3-beta2）：修复 CLI 边界问题——`--log-file` 指向无效路径时不再抛 traceback 崩溃（降级为仅 stdout 并提示）；`--donor-zip` 与 `--donor-boot/--donor-system` 互斥校验（原静默忽略改为明确报错）
  - 1.3-beta2p1 (emergency patch for 1.3-beta2): fixed CLI edge cases — invalid `--log-file` path no longer crashes with a traceback (degrades to stdout-only with a notice); `--donor-zip` vs `--donor-boot/--donor-system` mutual-exclusion check (silent ignore now reports an error).
- 1.3-beta2（自 1.3-beta1p1 之后的所有改动 / all changes after beta1p1）：新增 CLI 桥接接口 `porttool_cli.py` 与接口规范 `TASK_UI_SHELL.md`（供其它平台 UI 壳复用；接口/退出码/日志规范详见手册，手册同时随发行版 zip 资产分发）；修复 CLI lk 子命令参数崩溃、argparse 退出码统一、check-update 下载链解析；CLI 与手册随源码置于 `mtk-garbage-porttool-master/` 子目录（与 main.py 同级）
  - 1.3-beta2: added the CLI bridge entry `porttool_cli.py` + interface spec `TASK_UI_SHELL.md` (for UI shells on other platforms; the spec is also shipped inside the release zip); fixed the lk subcommand argument crash, unified argparse exit codes, check-update download-URL parsing; CLI & manual live in `mtk-garbage-porttool-master/` alongside main.py.
- 1.3-beta1p1（1.3-beta1 的紧急修补 / emergency patch for 1.3-beta1）：修复 LK 去警告跨会话备份查找失效——重启工具后「校验」「还原」「打开输出目录」找不到上次会话的备份/补丁（会话级全局变量问题），现改为扫描 out/ 下所有时间戳子目录查找 `<名字>_original_backup` / `<名字>_patched`，旧备份仍可识别
  - 1.3-beta1p1 (emergency patch for 1.3-beta1): fixed LK warning-patch cross-session backup lookup — after restarting the tool, "Verify" / "Restore" / "Open Output Dir" could not find previous backups/patched images (session-level global issue); now scans all timestamped subdirs under out/ for `<name>_original_backup` / `<name>_patched`, old backups remain recognizable.
- 1.3-beta1（自 beta6 之后的所有改动 / all changes after beta6）：新增恢复模式移植（仅移植Recovery，独立 recovery.img 流程，参考 [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool) 分支实现）；整合 LK 去警告工具（兼容大多数安卓版本，去Orange/Red警告+5s延时，整合自 [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)）；输出目录时间戳化（out/<时间戳>/，每次运行实时生成）+ 全方案“打开输出目录”按钮；单实例保护（同目录单实例、跳转至运行实例/清除状态锁/残留锁自动接管）；输出类型区 Labelframe 分组；LZ4 支持强化（内置 lz4.py、失败写日志）；kernel-only/Recovery 输出限制完善；系列整合修复
  - 1.3-beta1: added Recovery-only porting (standalone recovery.img flow, based on [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool)'s branch); integrated the LK warning patch tool (works on most Android versions, removes Orange/Red warnings + 5s delay, from [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)); timestamped output dirs (out/<timestamp>/, generated at each run) + "Open Output Dir" button for all modes; single-instance guard (jump to running instance / clear stale lock / auto-takeover); Labelframe grouping for output type; hardened LZ4 support (built-in lz4.py, failures logged); kernel-only/Recovery output restrictions; integration fixes.
- 1.2-beta6p3（自 beta6p2 之后的所有改动 / all changes after beta6p2）：boot.img 解包兼容性修复——自动搜索 ANDROID! 魔数跳过 MTK 头部等前缀；ramdisk 多格式支持（gzip/raw cpio/lz4），未知格式不再崩溃、复制 ramdisk.raw 兜底；修正带 MTK 头时 padding 对齐错位；识别 boot header v1（Android 8+ system-as-root）——此类设备 ramdisk_size=0 属正常不再误报，Android 7 及以下设备缺失 ramdisk 才给出无法开机的警告
  - 1.2-beta6p3: boot.img unpack compatibility fixes — auto-skip MTK headers via ANDROID! magic search; multi-format ramdisk support (gzip/raw cpio/lz4) with raw-copy fallback on unknown formats (no crash); fixed padding misalignment when an MTK header is present; detects boot header v1 (Android 8+ system-as-root) so ramdisk_size=0 is treated as normal, while warning of unbootable results only when an Android 7-or-lower device lacks a ramdisk.
- 1.2-beta6p2（自 beta6p1 之后的所有改动 / all changes after beta6p1）：解包健壮性全面修复——底包缓存 MD5 写入时序（解包成功后才写，杜绝静默使用残缺底包产出错误镜像）；ext4 目录名 GBK 解码回退、损坏目录块与越界 inode 防御、xattr 两处崩溃修复；单个坏目录不再中断整个移植并输出警告；异常日志补全完整堆栈；Linux 下临时文件权限清理修复；DPI/型号同步增加“ro.* 属性可能被更早来源覆盖”提示；移除 sdat2img Python 2 死代码
  - 1.2-beta6p2: comprehensive extraction robustness fixes — base cache MD5 written only after successful unpack (prevents silently using a partial base and producing broken images); ext4 dir-name GBK fallback, corrupt block & out-of-range inode guards, two xattr crash fixes; a single bad directory no longer aborts the whole port (warnings logged); full traceback on errors; Linux temp-file permission cleanup fix; DPI/model sync now hints that ro.* props may be overridden by earlier sources; removed sdat2img Python 2 dead code.
- 1.2-beta6（自 beta5 之后的所有改动 / all changes after beta5）：SDAT 卡刷包结构修复（block_image_update 脚本/contexts 回退/raw 先行转 sparse）；刷机脚本分区自动解析（不再硬编码，支持 boot-only）；kernel-only + ZIP 坏包拦截；mt6572/mt6580 补 wifi 替换与缺失路径跳过提示；权限推断增强（bin/xbin 精确匹配+suid）；配置收窄与去重（wifi vendor/firmware 通配、libcam_utils/libstagefrighthw 白名单、auto modem 固件保留）；底层模块与工具启动系列修复（ext4/大小换算/xattr、imgextractor 分块/容错、proputil BOM、Magisk 旧版 apk、fscheck 包导入、配置路径基于文件定位、更新检查线程安全）；boot-only 卡刷与 BootPatcher 友好阻断
  - 1.2-beta6: SDAT package structure fix (block_image_update script / contexts fallback / raw-then-sparse); automatic partition parsing in updater scripts (no more hardcoding, boot-only supported); kernel-only + ZIP bad-package guard; wifi replacement added for mt6572/mt6580 with skip notice for missing paths; permission inference refined (exact bin/xbin + suid); config narrowing & dedup (wifi vendor/firmware wildcards, libcam_utils/libstagefrighthw whitelist, auto modem firmware preserved); low-level & tooling fixes (ext4/size/xattr, imgextractor chunked IO/robustness, proputil BOM, legacy Magisk APK, fscheck package import, config paths relative to file, thread-safe update check); BootPatcher friendly abort.
- 1.2-beta5（自 beta4 之后的所有改动 / all changes after beta4）：新增mt6797(Helio X20/X25)方案与双架构驱动补齐；G79外放无声根治（音频/TFA功放驱动）；auto模式增强（lib64/egl/TFA）；移植信息自动读取与日志优化；方案改名与排序；UI交互优化（移植条目滚轮修复与滚动速度优化、三态全选，部分选中显示“-”）；版本号更新
  - 1.2-beta5: Added mt6797 (Helio X20/X25) preset with dual-arch drivers; fixed G79 no-sound issue (audio/TFA amp drivers); enhanced auto mode (lib64/egl/TFA); auto info reading & log optimization; preset renaming & ordering; UI improvements (wheel scrolling fix & speed, tri-state select-all showing "-" for partial); version bump.
- 1.2-beta4：更新检查（GitHub/Gitee双源、静默启动检查、30s超时）；base缓存与“完成后清除base目录”选项；API版本检测与跨大版本/VNDK警告；sparse镜像支持；仅移植内核只输出boot；左下角版本号显示、Magisk选择按钮
  - 1.2-beta4: Update check (GitHub/Gitee sources, silent startup check, 30s timeout); base cache & "clear base after completion" option; API version detection with cross-version/VNDK warnings; sparse image support; kernel-only outputs boot only; version label at bottom-left, Magisk picker button.

<a name="performance"></a>
## 性能参考 / Performance Reference

> 估算基准 / Baseline：底包 system 2.8GB + 移植源 system 0.94GB，全量移植（boot+system），img 镜像输出。
> 估算模型 / Model：总时长 ≈ 底包大小(GB)×1.5s + 移植源大小(GB)×1.2s + 固定开销约5s，再按 CPU 单核能力与磁盘写入速度打折。

| 配置档次 / Tier | CPU 示例 / Example | 磁盘类型 / Disk | 预估时长 / Est. time | 主要瓶颈 / Bottleneck |
|---|---|---|---|---|
| 高端 High-end | i7-13650HX / i9 HX（8核+，P核4.5GHz+） | Gen4 NVMe | ～15s | 无瓶颈 none |
| 中高端 Upper-mid | i5-12/13代 / R5-5代（6核） | Gen3 NVMe | ～30～45s | 写速 ～1.5GB/s 上限 |
| 中端 Mid | i5-8/10代 / R5-3代（4核） | SATA SSD | 1～1.5 分钟 | 单核 + SSD 写 ～450MB/s |
| 入门 Entry | 赛扬/老奔腾（双核） | SATA SSD | 2～3 分钟 | 单核 |
| 低端 Low-end | 双核 2GHz 级 | 机械盘 7200rpm | 5～10 分钟 | 机械盘 ～100MB/s |
| 下限 Floor | 老双核 + 机械盘 + 5GB+ 镜像 | 机械盘 | 15～30 分钟 | 机械盘近乎全占 |

**镜像规模影响 / Impact of image size**（同一台机器 / same machine）：

| 底包大小 / Base size | 高端 High-end | 中端 Mid | 低端 Low-end |
|---|---|---|---|
| ～1 GB（入门机 ROM） | ～8s | ～40s | 2～4 分钟 |
| ～3 GB | ～15s | 1～1.5 分钟 | 5～10 分钟 |
| ～6 GB（大 ROM） | ～25s | 2～3 分钟 | 10～20 分钟 |

**规律 / Notes**：
- 磁盘 > CPU：镜像越大磁盘占比越高，机械盘换 SATA SSD 通常提速 4～6 倍 / Disk matters more than CPU on large images; HDD→SATA SSD usually gives 4-6x speedup.
- 固定开销约 5s（boot 流程/启动/清理），小镜像时占比高 / ～5s fixed overhead (boot flow/startup/cleanup), dominant on small images.
- 流程串行，多核基本用不上，单核快才是关键 / Pipeline is serial; single-core speed matters more than core count.
- 输出 zip 卡刷包比 img 多一段 img2sdat 差分计算（约 +10～20%）/ Zip output adds img2sdat diffing (～+10-20%).

<a name="benchmark"></a>
### 实机测试 / Real-Machine Test

2026-09-26 实测（底包 山寨机 szj 2.8GB + 移植源 巴枪 bq 0.94GB，方案 mt6572/mt6582/mt6592 kernel-3.4.67，全量 img 输出）：

| 项 / Item | 值 / Value |
|---|---|
| 机器 / Machine | THUNDEROBOT R16 雷神笔记本 |
| CPU | Intel Core i7-13650HX（14核20线程，睿频4.9GHz） |
| 内存 / RAM | 16GB DDR5 4800MHz |
| 硬盘 / Disk | Crucial P3 Plus 1TB NVMe（Gen4） |
| 系统 / OS | Windows 11 专业版 |
| 解包（底包+移植源 3.7GB） | 4.2s |
| system 移植（驱动替换 + build.prop） | 5.9s |
| 打包（make_ext4fs 2.79GB + 符号链接修复 + 一致性自查） | 2.5s |
| **总时长 / Total** | **14.8s** |

<a name="contact"></a>
## 改进者QQ/邮箱 / Improver's QQ/Email

3368436451@qq.com

<a name="group"></a>
## 相关群聊 / Related Chat Group

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />

