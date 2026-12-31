# MTK低端机ROM移植工具

> **语言 / Language**：[简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> 当前版本：**2.0.0.002**

> **仓库地址：**
> - **GitHub**：https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Gitee 镜像**（国内访问备用）：https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## 目录

- [项目介绍](#project)
- [项目致谢](#credits)
- [协作 AI](#ai)
- [功能特点](#features)
- [多语言支持](#languages)
- [支持方案](#presets)
- [移植条目](#items)
- [CLI 桥接接口](#cli)
- [环境要求](#env)
- [使用步骤](#usage)
- [移植核心流程](#process)
- [注意事项](#notes)
- [常见问题](#faq)
- [免责声明](#disclaimer)
- [软件截图](#screenshots)
- [早期改动](#early-changes)
- [近期更新](#recent-updates)
- [性能参考](#performance)
  - [实机测试](#benchmark)
- [改进者QQ/邮箱](#contact)
- [相关群聊](#group)


<a name="project"></a>
## 项目介绍

这是一个针对 **MTK低端芯片系列（如MT65xx、MT67xx入门款）** 的ROM移植辅助工具，旨在简化“底包（当前设备官方ROM）”与“移植源（目标ROM）”之间的boot/system镜像适配流程，自动完成文件替换、配置同步、镜像打包等繁琐步骤，降低低端机ROM移植的技术门槛。

<a name="credits"></a>
## 项目致谢

感谢 [@affggh](https://github.com/affggh) 分享的原文件，此移植工具基于原工具进行的改进。

原作者：[@affggh](https://github.com/affggh)

本工具最初源自：[ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- 恢复模式移植参考 [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool) 分支实现。
- LK 去警告工具整合自 [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch)。
- OPPO 固件解密参考 [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) 的 TIK 实现（基于 bkerler MIT 协议，已按 GPL-3.0 兼容性评估并登记第三方声明）。
- 移植包资源与实机测试支持 [@KoCleo](https://github.com/KoCleo)（[KoCleo资源站](https://kc.fuquan.moe/)）。

<a name="ai"></a>
## 协作 AI

本工具在界面重构、功能开发、翻译与质量检查过程中与以下 AI 助手协作：

| 助手 | 所属公司 | 官网 |
|---|---|---|
| 豆包 | 字节跳动 | https://www.doubao.com/ |
| DeepSeek | 深度求索 | https://www.deepseek.com/ |
| GLM | 智谱 | https://www.zhipuai.cn/ |
| MiniMax | 稀宇科技 | https://www.minimaxi.com/ |

在「设置 → 关于 → 作者与贡献者 → 协作 AI」中可查看相应官方图标并点击跳转官网。图标取自 LobeHub Icons（MIT），第三方声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

<a name="features"></a>
## 功能特点

- **1. 多源支持：**
- 移植源可选： ZIP卡刷包 / 单独boot.img+system.img
- 输出类型可选： ZIP卡刷包（仅支持ZIP源） / boot.img+system.img（支持所有源）

- **2. 自动化移植：**
- 自动处理boot镜像：内核替换、fstab分区表适配、SELinux宽容模式开启、ADB调试开启
- 自动处理system镜像：驱动文件替换、屏幕DPI与旋转方向同步、设备型号/时区/语言同步
- 支持Magisk boot.img修补（可选）
- 移植时自动读取并打印底包/移植源信息（内核版本、Android版本、芯片平台、系统架构等）

- **3. 体验优化：**
- 防止重复点击：“一键移植”按钮执行中自动禁用，避免多进程/多窗口冲突
- 移植条目支持全选/三态全选（部分选中显示“-”），滚轮流畅滚动
- 结构化日志：清晰显示每一步操作（如“解包boot.img”“替换内核文件”），便于排查问题
- 单实例保护：同一目录仅允许运行一个实例；再次启动可跳转至正在运行的程序，或清除残留状态锁（强杀后自动接管，不再误锁死）
- 时间戳输出目录：移植/打补丁输出统一保存到 out/<时间戳>/ 实时时间戳目录（每次点击开始移植/打补丁时按当前时间生成，如 out/20260926-10：26：45/），各方案底部“打开输出目录”按钮一键跳转

- **4. 多方案与自动识别：**
- 内置7套预设方案：mt6572/mt6582/mt6592、G79(mt6735/mt6737)、mt6580/mt8321、mt8163平板、**mt6797(Helio X20/X25)** 等
- **未列芯片（同平台自动识别）**：自动扫描底包并识别替换硬件文件（firmware/HAL/GPU/音频/WiFi/RIL等），不触碰系统框架库
- **仅移植内核（只输出boot）**：跳过system处理，只输出boot.img
- **仅移植Recovery（只输出recovery）**：独立 recovery.img 移植流程，仅支持 img 镜像输出（参考 [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool) 分支实现）
- **LK去警告（兼容大多数安卓版本）**：去除 Orange/Red 警告与 5 秒延时；支持扫描/打补丁/校验/还原/自动备份（整合自 [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)）
- **OPPO固件解密（兼容大多数安卓版本）**：支持官方固件 OFP / OZIP / OPS 三种格式识别与解密；输出类型复用（zip 卡刷包直接搬 OZIP / img 镜像展开转分区镜像）；自动识别明文 OZIP（realmeUI 1.0 旧包伪装 .ozip）；随包内置 openssl / brotli 加速组件（参考 [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK) 实现）

- **5. 文件系统修复与自查：**
- 符号链接修复（Windows解包丢失的 !<symlink> 标记转回真符号链接，支持raw/sparse）
- GDT_CSUM校验和重算（修复TWRP刷入报“Structure needs cleaning”）
- inode bitmap修复 + 打包后自动5项文件系统一致性自查

- **6. 缓存优化：**
- base缓存：底包system解包结果按MD5缓存（分块计算），MD5一致且目录存在时跳过重复解包；可勾选“完成后清除base目录”

- **7. 更新检查：**
- 设置页「检查更新」支持「自动检测 / GitHub / Gitee」更新源：自动检测同时查询两端版本号，版本相同时默认使用 Gitee，某端更高时使用版本更高的一端
- 手动检查更新、Markdown 更新说明展示、进度条下载并校验 SHA256 后安装（安装前二次确认，任务执行中禁止更新）
- 发现新版本时侧栏底部版本卡片出现蓝色「安装更新」胶囊按钮：点击后依次显示「下载中 x%」→「校验中」→「安装中」，每阶段旁有旋转加载动画；SHA256 使用下载来源仓库提供的 `update_sha256`（Gitee 下载用 Gitee、GitHub 下载用 GitHub），校验通过自动进入安装
- 启动时静默检查更新，发现新版本自动弹出更新窗口；设置页「公告」拉取仓库 `notice.md`

- **8. 版本检测与警告：**
- 自动检测底包/移植源Android版本（API），Android 8.0+（可能启用Treble/VNDK）与跨大版本移植给出警告

- **9. 全新 PyQt6 界面：**
- 左侧液态玻璃侧栏切换「系统移植 / LK 去警告 / OPPO 解密 / 设置」，页面随侧栏方向纵向滑动切换（270ms）；选中胶囊覆盖层以 200ms 滑到对应导航项，切换时流光单次扫过（静态玻璃缓存，无常驻重绘）；记住上次所在页面
- 整窗统一浅色/深色主题，不再深浅混搭；设置页「显示模式」支持跟随系统 / 深色模式 / 浅色模式，即时生效并持久化
- 设置页含检查更新、公告、关于；设置自动保存在用户目录（更新覆盖程序目录不会丢失），支持带二次确认的「恢复默认设置」
- 分段选择、条目勾选开关与日志筛选胶囊统一为液态玻璃自绘控件，带滑动/悬停/流光过渡动画；系统移植页「全选」为玻璃复选框并保持全选/半选/未选三态，条目列表按内容高度自适应，滚到底部不再出现大片空白；更新说明与公告 Markdown 配色随深浅主题切换，深色模式不再出现白底；运行日志支持标题、列表、引用、粗体、行内代码分层渲染（警告黄色、错误红色）
- 高 DPI 适配：Qt6 路径在创建 QApplication 前显式声明 PassThrough 小数缩放，Windows 下由 Qt 自动启用 PerMonitorV2（150% 缩放实测 DPR=1.5）
- 窗口自适应：启动时按当前屏幕可用区域收紧初始与最小窗口尺寸（默认 1250×830 / 最小 1080×720，1080p@150% 自动降至 1248×616，保底 960×600）；窄窗口下设置页显示模式自动换行、检查更新区可滚动，不压缩控件
- 旧版 Tk 界面保留为 Linux 缺少 PyQt6 时的回退方案，CLI 接口保持不变

- **10. 多语言支持：**
- 界面、日志、弹窗与 CLI 支持简体中文、繁體中文、English、日本語、한국어、Русский、Tiếng Việt、Bahasa Indonesia、Português (Brasil)、Español、Deutsch、ไทย 共 12 种语言
- 默认跟随系统语言，可在「设置 → 通用设置 → 界面语言」中手动切换；切换后立即重建界面并持久化
- CLI 支持 `--lang <CODE>` 指定输出语言，`--list-languages` 列出全部支持的语言代码

<a name="languages"></a>
## 多语言支持

工具内置 12 种界面与日志语言，默认跟随系统语言，也可在「设置 → 通用设置 → 界面语言」中手动指定。切换语言后主窗口会立即重建并保持当前页面与窗口位置，任务运行期间会阻止切换；CLI 不传 `--lang` 时保持简体中文输出，与旧版调用兼容。

| 语言 | 代码 | README |
|---|---|---|
| 简体中文 | `zh-CN` | [README.md](README.md) |
| 繁體中文 | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
| English | `en` | [README-en.md](README-en.md) |
| 日本語 | `ja` | [README-ja.md](README-ja.md) |
| 한국어 | `ko` | [README-ko.md](README-ko.md) |
| Русский | `ru` | [README-ru.md](README-ru.md) |
| Tiếng Việt | `vi` | [README-vi.md](README-vi.md) |
| Bahasa Indonesia | `id` | [README-id.md](README-id.md) |
| Português (Brasil) | `pt-BR` | [README-pt-BR.md](README-pt-BR.md) |
| Español | `es` | [README-es.md](README-es.md) |
| Deutsch | `de` | [README-de.md](README-de.md) |
| ไทย | `th` | [README-th.md](README-th.md) |

- `--lang <CODE>`：顶层可选参数，位置不敏感，支持常见语言别名；未知语言会回退简体中文并给出当前语言提示。
- `--list-languages`：逐行输出 12 个规范语言代码并退出。
- 远端仓库的更新说明与 `notice.md` 公告按仓库原文显示，不随界面语言自动翻译。

<a name="presets"></a>
## 支持方案

工具内置以下预设方案（UI「芯片类型」下拉框选择，11 套）：

| 方案 | 说明 |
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
## 移植条目

每个方案下可勾选的移植条目（UI 支持全选 / 三态全选，部分选中显示“-”），按功能分组：

**系统与启动：**

| 条目 | 说明 |
|---|---|
| 替换内核 kernel | 用移植源内核替换底包内核 |
| fstab 挂载表 | 适配分区挂载表 |
| init 启动脚本 | 替换平台 init 脚本（部分方案） |
| SELinux 宽容模式 | 关闭 SELinux 强制（提高开机率） |
| 开启 ADB 调试 | 打开 ro.secure=0 / ro.debuggable=1 / adb |
| 生成刷机脚本 | 输出 zip 时生成 updater-script |
| 自定义 update-binary | 使用内置 update-binary |

**硬件驱动：**

| 条目 | 说明 |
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
| 温控配置 .tp | 底包 `system/etc/.tp`、`vendor/etc/.tp` 热表（默认勾选，防 `thermal_manager` 注册高版本温区导致开机崩溃） |
| 震动 HAL | vibrator |
| WiFi | wifi 相关文件 |
| 开机画面 logo | 开机 logo 画面 |
| 自动识别同平台硬件 | auto 模式：按配置表精准扫描替换 |

**设备信息：**

| 条目 | 说明 |
|---|---|
| 同步设备型号 | 设备型号（build.prop） |
| 同步平台/芯片信息 | 平台/芯片信息 |
| 同步时区 | 时区设置 |
| 同步语言区域 | 语言/区域设置 |
| 同步屏幕 DPI / 旋转方向 | 屏幕密度与面板安装方向（ro.sf.hwrotation），避免旋转屏显示方向与触摸错位 |
| 国内网络/时间服务器 | WiFi 连通性检测 + NTP 国内节点 |
| 存储修复·boot侧 | 修复外置存储挂载（仅 6572/6582/6592 方案，默认勾选） |
| 存储修复·system侧 | 兜底：boot侧修复失效时替换 sdcard/vold（仅 6572/6582/6592 方案，默认不勾选） |
| 单卡配置 | 单 SIM 卡配置 |
| 双卡配置 | 双 SIM 卡配置 |

<a name="cli"></a>
## CLI 桥接接口

工具内置纯命令行桥接入口 `porttool_cli.py`（与 main.py 同级），供 **Java / C / C++ / Rust** 等其它平台的 UI 壳复用本工具能力：参数传入（方案、路径、条目开关、输出类型），日志与结果经 stdout 传出（可选 `--log-file` 落盘），退出码约定 **0=成功 / 1=参数·校验错误 / 2=执行失败**。

- 子命令：`port`（移植，普通 / kernel-only / recovery-only，img 或 zip 输出）、`lk`（LK 去警告：scan/patch/verify/restore）、`fscheck`（文件系统自查）、`decrypt`（OPPO 固件解密：OFP/OZIP/OPS）、`check-update`（检查更新）；顶层查询：`--chipsets` / `--items` / `--version`
- 多语言与查询：`--lang <CODE>` 指定输出语言，`--list-languages` 列出全部支持的语言代码；不传 `--lang` 时保持简体中文输出。

完整接口规范见同目录 [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md)（该手册同时随发行版 zip 资产分发，仅下载发行版也能看到接口规范）。

<a name="env"></a>
## 环境要求

- **Windows 发行包免安装运行**：`bin/win/python315/` 已内置 Python 3.15.3 embeddable、PyQt6 6.12.2（Qt 6.12.1，保留 QtWidgets/Svg/Network 运行组件）与 Tcl/Tk 9.0（旧界面回退），直接双击 `run.bat` 即可启动，无需另外安装 Python；默认以 `pythonw.exe` 无控制台运行，终端窗口不会驻留（需要看控制台输出时执行 `run.bat --console`）。
- **Linux / 源码运行**：Python 3.10 及以上版本；默认界面需 PyQt6（`pip install PyQt6`），缺少 PyQt6 时自动回退 Tk 界面，需自带 tkinter 库。

<a name="usage"></a>
## 使用步骤

- **1. 准备文件：**
- 底包：当前设备的 boot.img + system.img（从官方ROM中提取）
- 移植源：目标ROM的 ZIP卡刷包 或 boot.img+system.img

- **2. 启动工具：**
- 下载/克隆项目到本地
- 打开终端，进入项目目录，执行命令启动：
  ```bash
  python main.py
  ```
  或直接双击 `run.bat`。

- **3. 配置移植：**
- 选择芯片类型（需与底包芯片匹配）
- 勾选需要的移植条目（工具会自动加载对应芯片的默认条目，支持全选）
- 选择输出类型： ZIP卡刷包 / img镜像
- （可选）勾选“修补Magisk”，选择Magisk APK并指定架构（如 arm64）

- **4. 执行移植：**
- 点击“一键移植”，在弹窗中选择：
- 底包的 boot.img 和 system.img
- 移植源的 ZIP卡刷包 或 boot.img+system.img
- 等待流程完成，输出文件会保存在 out 目录下

<a name="process"></a>
## 移植核心流程

工具自动执行以下步骤：

- 解压/复制移植源文件到临时目录
- 解包底包&移植源的boot.img，打印双端内核信息，自动替换内核/分区表，配置SELinux/ADB
- 重新打包boot.img
- 解包底包&移植源的system.img，打印双端系统信息，自动替换驱动、同步设备配置
- 打包输出（ZIP卡刷包或img镜像）
- 清理临时文件（base缓存默认保留，可勾选完成后清除）
- 仅移植内核（kernel-only）模式：只执行第1～3步并输出 boot.img，跳过 system 处理。

<a name="notes"></a>
## 注意事项

- **1. 兼容性前提：**
- 底包与移植源的芯片架构必须一致，且建议为同平台/同芯片系列（如均为MT6739、MT6737），驱动才兼容
- 底包与移植源的system分区大小建议接近，避免镜像生成失败

- **2. 版本限制：**
- 本工具面向 Android 7.1.2 及更低版本（无VNDK）的老设备；Android 8.0+（有VNDK/Treble）建议直接刷GSI
- 底包与移植源Android大版本差≥3时工具会警告，HAL接口可能不兼容

- **3. 风险提示：**
- 刷机有风险，请提前备份设备数据
- 仅在测试设备上使用，请勿用于商用或非法用途

- **4. 其他说明：**
- 输出ZIP卡刷包时，仅支持以ZIP卡刷包作为移植源
- 请确保底包boot已去除加密/签名校验，本工具不负责去除校验

<a name="faq"></a>
## 常见问题

- **Q：** 点击“一键移植”后按钮变灰，无其他反应？
- **A：** 这是防止重复执行的机制，工具正在后台处理流程，可通过“日志输出”查看进度。

- **Q：** ADB调试未生效？
- **A：** 工具会优先修改 system/build.prop 中的 ro.debuggable 等配置，若未生效可手动检查该文件。

- **Q：** 镜像生成失败？
- **A：** 检查 bin 目录下的工具是否与当前系统平台匹配（如Windows对应 win/x86_64 目录）。

- **Q：** 移植后卡第一屏或外放无声？
- **A：** 多为底包与移植源非同平台导致驱动不兼容。请确认两者为同芯片系列，并优先使用auto模式或匹配方案；音频异常可检查音频驱动/参数是否随底包替换。

<a name="disclaimer"></a>
## 免责声明

本工具仅用于ROM移植技术学习与交流，请勿用于侵犯他人知识产权、违反设备厂商协议的行为。因使用本工具导致的设备损坏、数据丢失等问题，开发者不承担任何责任。

<a name="screenshots"></a>
## 软件截图

PyQt6 全新界面（2.0.0.002）：

<img width="1250" alt="系统移植" src="screenshots/port.png" />
<img width="1250" alt="LK 去警告" src="screenshots/lk.png" />
<img width="1250" alt="OPPO 解密" src="screenshots/oppo.png" />
<img width="1250" alt="设置 · 检查更新" src="screenshots/settings_update.png" />
<img width="1250" alt="设置 · 公告" src="screenshots/settings_notice.png" />
<img width="1250" alt="设置 · 关于" src="screenshots/settings_about.png" />
<img width="1250" alt="设置 · 意见与反馈" src="screenshots/settings_feedback.png" />
<img width="1250" alt="深色模式 · 系统移植" src="screenshots/port_dark.png" />
<img width="1250" alt="深色模式 · 检查更新" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="侧栏 · 安装更新按钮" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## 早期改动

- 修复了处理build.prop文件时遇到非utf-8字符导致报错
- 新增了单独system和boot镜像移植为img镜像的功能
- 优化了输出日志的描述
- 解决了工具在报错时无法自动删除临时文件以及漏删base文件夹
- 解决了重复点击“一键移植”按钮会弹出多个窗口的问题
- 符号链接丢失/GDT_CSUM校验和/inode bitmap/bootimg全局变量不重置（卡开机根因）等致命bug修复，硬件驱动配置全面适配现代MTK设备（vendor分区）

<a name="recent-updates"></a>
## 近期更新

- **2.0.0.002**（界面重构：PyQt6 + 性能优化）
  - **更新安装器**：修复 Windows 11 下自动更新安装器卡死的问题；`2.0.0.001` 及更早版本请手动下载并手动替换，不要在旧版内点击更新；若安装器已卡死，请重启电脑。升级到 `2.0.0.002` 后自动更新恢复正常。
  - **性能优化**：ZIP 与 ext4 解包/打包多线程加速；解包产物、条目顺序、CRC 与权限属性与单线程版本一致。
  - **ZIP 解压/打包**：`ziputil.decompress` 按条目多线程解压（每线程独立 `ZipFile` 句柄，默认最多 4 线程）；`ziputil.compress` 并行计算 CRC 与 deflate 数据并由主线程按原顺序写包（默认最多 8 线程）。路径穿越校验、损坏包中文报错与半成品清理、符号链接标记往返、临时文件清理保持一致。
  - **ext4 解包**：`Extractor` 对不小于 1 MiB 的大文件并行读取写出（每线程独立镜像句柄，默认 2 线程），小文件、元数据与符号链接仍按原顺序处理；解包产物与单线程版本逐字节一致。
  - **兼容性修复**：修复 Python 3.10–3.12 下 `ziputil.compress` 并行分支因 `ZipInfo` 使用私有 `_compresslevel` 而崩溃；并行/顺序打包按文件名是否 ASCII 写入 UTF-8 标志位；保留指向目录的符号链接条目；Linux 非 root 解包改为子项写完后统一回写目录权限，避免 0555 等只读目录触发 `PermissionError`。
  - **实测**：斑点猫物联网猫眼 SP-S200 原厂 `system.img` 与移植源素材上，多轮交替实测中位提速：ext4 解包约 1.46×（2.21s → 1.52s）、多文件 ZIP 解压约 2.16×（3.02s → 1.40s）、ZIP 打包约 1.64×（11.94s → 7.28s）；单一大条目 ZIP（如移植源内 686MB `system.new.dat`）受限于单条目串行，解压耗时基本不变（约 2.03s）。
  - **全新界面**：主界面改用 PyQt6，左侧液态玻璃侧栏「系统移植 / LK 去警告 / OPPO 解密 / 设置」，玻璃底图与选中胶囊缓存为静态位图（无常驻动画），点击导航时胶囊覆盖层以 200ms 滑到对应位置并单次扫过流光，不再叠画焦点方框；页面随侧栏方向纵向滑动切换（270ms），导航悬停/选中、卡片与分段控件动画细腻；记住上次所在页面。
  - **统一主题与显示模式**：整窗浅色或深色统一调色（窗口背景、侧栏玻璃、卡片、输入框、日志面板与状态色同步），不再深色侧栏搭配浅色内容；设置页新增「显示模式」：跟随系统 / 深色模式 / 浅色模式，即时切换并持久化。
  - **独立页面**：LK 去警告与 OPPO 解密从方案下拉拆为独立页面；系统移植页保留方案下拉（过滤 LK/OPPO 伪方案）、三态全选、中文条目、Magisk 与输出类型；仅内核/Recovery 模式强制 img 输出，切回普通方案恢复原输出类型。
  - **设置中心**：检查更新（自动检测 / GitHub / Gitee；版本相同默认 Gitee，某端更高用更高的一端）、公告（拉取仓库 `notice.md`）、关于（版本、功能概览、仓库链接、配置路径）。发现新版本时侧栏版本卡片出现「安装更新」胶囊按钮：依次显示「下载中 x%」→「校验中」→「安装中」，带旋转加载动画；SHA256 按下载来源仓库（Gitee 或 GitHub）提供的 `update_sha256` 校验，通过后自动进入安装。
  - **协作 AI 栏目**：「设置 → 关于 → 作者与贡献者」弹窗新增「协作AI」栏目，列出豆包（字节跳动）、DeepSeek（深度求索）、GLM（智谱）、MiniMax（稀宇科技）；左侧使用随包内置的官方模型标识圆形头像，名称下方以公司名小字标注，单击对应条目或按 Enter/空格打开其官网；标识取自 LobeHub Icons（MIT），第三方声明已同步。
  - **多语言**：新增渲染层翻译（`porttool/translator.py` + `porttool/translations/*.json` 静态语言表，核心代码保持简体中文原文），界面文案、日志框与 CLI 输出按当前语言查表翻译，支持简体中文、繁體中文、English、日本語、한국어、Русский、Tiếng Việt、Bahasa Indonesia、Português (Brasil)、Español、Deutsch、ไทย；设置页「通用设置」新增「界面语言」下拉（首项「跟随系统」为默认，按系统语言识别），切换后重建主窗口立即生效并持久化；CLI 新增可选 `--lang <CODE>`（位置不敏感，不传时保持简体中文、输出与旧版逐字一致；未知语言回退简体并提示）和 `--list-languages`（列出 12 个支持的语言代码）；`--magisk-apk` 不再隐含 `--patch-magisk`（未指定时仅打印提示）。
  - **其它**：「协作 AI」栏目豆包头像换为 C 端官方虚拟形象（官方 App 图标）；README「近期更新」仅保留最近 5 个版本，更早记录迁入 [UPDATE_HISTORY.md](UPDATE_HISTORY.md)。
  - **设置持久化**：设置原子写入用户目录 JSON（Windows `%APPDATA%\MTKPortTool\settings.json`，Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` 或 `~/.config/mtk-porttool/settings.json`），更新覆盖程序目录不影响已有配置；「恢复默认设置」带二次确认，只重置界面语言、更新源、启动自动检查、启动页与显示模式。
  - **运行时**：Windows 内置 Python 3.15.3 + PyQt6 6.12.2，免安装直接运行；`run.bat` 默认用 `pythonw.exe` 无控制台启动，终端窗口不再驻留（`run.bat --console` 保留调试控制台）；Linux 缺 PyQt6 时自动回退旧 Tk 界面；CLI 接口与参数保持不变。
- **1.3.7.068**（p 系列修补：LK 备份归属加固 + 6582 相机组 + libcameracustom 单选项）
  - **LK 去警告（#49、#50）**：备份/补丁产物写入 `.meta.json` 归属元数据；「校验」「还原」只使用属于当前镜像的备份与产物，别家同名备份拒绝并跳过；输出目录按固件目录区分 `out/<日期-时间>-<6位目录指纹>/`，同名备份另存 `_2`、`_3`…；关闭「补丁 A」不再误报反汇编不符。
  - **归属校验加固（#53、#54）**：归属判定增加内容 MD5 比对，同路径换镜像后旧备份不认领；原地覆盖/再打补丁无论是否开自动备份、跨会话都跨目录认领旧备份并补记补丁后 MD5（列表去重）；找不到原镜像备份时不再把已打补丁镜像当原镜像备份；只读校验/还原不建空 `out/` 目录。
  - **转换报错进界面（#52）**：`system.new.dat` 转换失败原因（清单格式错误、不支持命令、空清单等）显示在界面日志，清理半成品，CLI 退出码不变。
  - **相机项**：6582 两方案（kernel-3.4.67、kernel-3.4.5）补 `replace.camera` 14 项；新增 `replace_cameracustom`（`libcameracustom.so`）单文件选项，实测相机偏绿只换该库即可，已收录于 5 个带相机方案；不含 `etc/camera` 数据。
  - **文案与手册**：音频 HAL 选项改为「设备外放/录音无声可优先尝试此条目」；`TASK_UI_SHELL.md` 同步相机项、LK 输出与归属约定。
  - **实证**：本版新增/回归 49+42+64 项全过（`test_53_fix.py` / `test_54_fix.py` / `test_round.py`）；`compileall` 通过；`porttool_cli.py --version` 输出 `1.3.7.068`
  - **版本号**：063 + 5 个修补模块（`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / 配置条目）→ `1.3.7.068`
- **1.3.7.063**（累积修补：镜像修复安全 + 自更新确认流程 + 三处流程小修）
  - **镜像修复（#39）**：`fixmoto` 只在副本上操作，没有有效特征或偏移越界时原样返回，不再删除或截断用户底包；命中特征时从偏移处完整写到文件末尾（旧实现只写 15,360 字节，产物无法解包）；失败回落原镜像并清理临时产物。
  - **自更新（#40、#43-2、#45）**：下载校验完先弹确认框，选「是」才启动替换脚本并退出，脚本等旧进程真正退出后再覆盖；选「否」或启动失败时清理更新包与解压目录；旧备份目录删不干净时先强制清理，仍不行就改用带时间戳的新目录名。
  - **显示与其它（#44、#42、#43、#41）**：修正 9 处格式说明符，容量与进度恢复 `27.1 MB`、`512.0/2048.0 MB` 的显示；大镜像改为 4 MB 分块复制（256 MB 复制内存峰值约 8.3 MB）；`oppo_metadata` 显式 UTF-8 解码、brotli 流完整性校验与探测编码容错；手册版本号以 `--version` 为准；清理重复定义、未使用的变量与导入、190 处无占位符 f-string 前缀。
  - **流程小修（#46）**：非启动镜像只提示一句中文；Linux 替换脚本按僵尸状态（Z）判定，不再白等约 60 秒；brotli 解压改为 `.part` 临时文件 + 原子替换。
  - **实证**：本版专项 27/27、回归 23/23；全量 `py_compile` 与 `pyflakes` 干净；`porttool_cli.py --version` 输出 `1.3.7.063`
  - **版本号**：045 + 18 个修补模块（055 的 10 + 059 的 4 + 063 的 4）→ `1.3.7.063`
- **1.3.7.045**（裸 print 空行回归修复）
  - **问题**：#36 修复后，两处不带参数的 `print(file=...)`（`ui.py:840`【OPPO解密】分隔、`utils.py:3150`【开始移植】分隔）不再生效——裸 `print` 只写一个换行，与带文字 `print` 收尾时写的换行在 `write` 层面完全一样，被「行结束符丢弃」逻辑误杀，分段标题前少一个空行
  - **方案**：按「意图写在来源处、接收端不做猜测」处理，把两处改成 `print('', file=...)`；`LogLabel` 逻辑一行不动，#36 已验证的行为保持不变。`porttool_cli.py:227/264` 的裸 `print` 走 `TeeLog`（`write` 没有 `end` 参数），不受影响，未改
  - **实证**：#36/#38 回归 14/14（新增「GUI 侧无裸 print」AST 扫描与「两处已改为 `print('')`」两项）；逻辑回归 31/31；真实 Tk 冒烟 18/18；`porttool_cli.py --version` 输出 `1.3.7.045`
  - **版本号**：043 + 2 个修补模块（`ui.py` / `utils.py`）→ `1.3.7.045`
- **1.3.7.043**（日志框空行修复 + 发行包压缩率回退修复）
  - **问题**：① `print()` 会分两次 `write`（正文一次、行结束符一次），而 `LogLabel.write` 每次都无条件补 `end='\n'`，行结束符被补成两个换行，「全部」视图每条日志后多出空行；`symlink_fix.py` / `utils.py` 里自带 `\n` 的 `write(x + '\n')` 同样被多补一个。② 刷新发行 zip 时把未改动条目也重新压缩，042 包比 040 包大 723,616 字节（`openssl` / `brotli` / `cygwin1.dll` / `libeay32.dll` 等 88 个条目变大）
  - **方案**：① 队列改为存 `(正文, end)` 二元组，由主线程按入队顺序统一处理——正文自带换行时不再补 `end`；正文恰为 `\n` 且上一块已以换行结尾时判定为 `print` 的行结束符并丢弃。故意打印的空行（`print('')`）仍保留一条，`print('\n…')` 的前置空行与多行 traceback 结构不变，过滤视图不受影响。② 刷新脚本改为未改动条目原样复制已压缩数据（优先取 CRC 相同的旧包压缩数据），只重新压缩改动的文件（zlib level 9）
  - **实证**：逻辑回归 31/31；真实 Tk 冒烟 18/18；#36 空行回归 11/11；发行 zip 160 条 / 28,427,006 字节（比 042 小 724,373 字节，比 040 还小 757 字节），157 条沿用 040 压缩数据、1 条沿用当前包、2 条重压（`ui.py` / `utils.py`）；逐条校验 CRC / 原始大小 / 压缩方式 / 时间戳 / 内部与外部属性 / `create_system`，WSL 真实解压 `unzip -t` 无错误，权限 146×644 + 14×755
  - **版本号**：042 + 1 个修补模块（`ui.py`）→ `1.3.7.043`

> 更早版本的更新记录已迁移至 [UPDATE_HISTORY.md](UPDATE_HISTORY.md)（保存全部历史版本更新）。

<a name="performance"></a>
## 性能参考

> 估算基准：底包 system 2.8GB + 移植源 system 0.94GB，全量移植（boot+system），img 镜像输出。
> 估算模型：总时长 ≈ 底包大小(GB)×1.5s + 移植源大小(GB)×1.2s + 固定开销约5s，再按 CPU 单核能力与磁盘写入速度打折。

| 配置档次 | CPU 示例 | 磁盘类型 | 预估时长 | 主要瓶颈 |
|---|---|---|---|---|
| 高端 | i7-13650HX / i9 HX（8核+，P核4.5GHz+） | Gen4 NVMe | ～15s | 无瓶颈 |
| 中高端 | i5-12/13代 / R5-5代（6核） | Gen3 NVMe | ～30～45s | 写速 ～1.5GB/s 上限 |
| 中端 | i5-8/10代 / R5-3代（4核） | SATA SSD | 1～1.5 分钟 | 单核 + SSD 写 ～450MB/s |
| 入门 | 赛扬/老奔腾（双核） | SATA SSD | 2～3 分钟 | 单核 |
| 低端 | 双核 2GHz 级 | 机械盘 7200rpm | 5～10 分钟 | 机械盘 ～100MB/s |
| 下限 | 老双核 + 机械盘 + 5GB+ 镜像 | 机械盘 | 15～30 分钟 | 机械盘近乎全占 |

**镜像规模影响**（同一台机器）：

| 底包大小 | 高端 | 中端 | 低端 |
|---|---|---|---|
| ～1 GB（入门机 ROM） | ～8s | ～40s | 2～4 分钟 |
| ～3 GB | ～15s | 1～1.5 分钟 | 5～10 分钟 |
| ～6 GB（大 ROM） | ～25s | 2～3 分钟 | 10～20 分钟 |

**规律：**
- 磁盘 > CPU：镜像越大磁盘占比越高，机械盘换 SATA SSD 通常提速 4～6 倍
- 固定开销约 5s（boot 流程/启动/清理），小镜像时占比高
- 流程串行，多核基本用不上，单核快才是关键
- 输出 zip 卡刷包比 img 多一段 img2sdat 差分计算（约 +10～20%）

<a name="benchmark"></a>
### 实机测试

2026-09-26 实测（底包 山寨机 szj 2.8GB + 移植源 巴枪 bq 0.94GB，方案 mt6572/mt6582/mt6592 kernel-3.4.67，全量 img 输出）：

| 项 | 值 |
|---|---|
| 机器 | THUNDEROBOT R16 雷神笔记本 |
| CPU | Intel Core i7-13650HX（14核20线程，睿频4.9GHz） |
| 内存 | 16GB DDR5 4800MHz |
| 硬盘 | Crucial P3 Plus 1TB NVMe（Gen4） |
| 系统 | Windows 11 专业版 |
| 解包（底包+移植源 3.7GB） | 4.2s |
| system 移植（驱动替换 + build.prop） | 5.9s |
| 打包（make_ext4fs 2.79GB + 符号链接修复 + 一致性自查） | 2.5s |
| **总时长** | **14.8s** |

<a name="contact"></a>
## 改进者QQ/邮箱

3368436451@qq.com

<a name="group"></a>
## 相关群聊

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
