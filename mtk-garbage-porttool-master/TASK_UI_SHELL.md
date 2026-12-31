# Task 使用说明：命令行桥接接口 / UI Shell Bridge Task

> 本文档定义工具目录（mtk-garbage-porttool-master/）内的 `porttool_cli.py`（命令行桥接入口）的全部使用接口与规范，
> 供其它平台（Java / C / C++ / Rust / .NET 等）UI 壳调用。
> 壳只需启动本进程、按本文档传参、读取 stdout / 日志文件，即可复用工具的全部核心功能。

## 1. 概述 / Overview

`porttool_cli.py` 是纯命令行进程接口（无 GUI 依赖，不引入 tkinter）：

- **传入**：命令行参数（方案名、镜像路径、移植条目开关、输出类型、日志文件）
- **传出**：stdout 日志流（与 GUI 日志格式完全一致，带 `【】` 标记）+ 可选 `--log-file` 落盘 + 退出码
- **产物**：写入工具目录 `out/<时间戳>/` 子目录

壳开发时只需要：**拼参数 → 起进程 → 读 stdout / 退出码**。

## 2. 运行环境 / Requirements

- Python 3.10+（Linux 使用系统 Python；Windows 发行包自带 `bin/win/python315/python.exe`，无需系统 Python）
- **Windows 免安装运行时**：`bin/win/python315/` 为官方 Python 3.15.3 embeddable，补充 `DLLs/_tkinter.pyd` + `tcl90.dll`/`tcl9tk90.dll`/`zlib1.dll` 与 `Lib/tkinter/` 兼容旧 Tk 回退界面，并在 `Lib/site-packages` 放置 PyQt6 6.12.2（Qt 6.12.1，保留 QtCore/QtGui/QtWidgets/QtSvg/QtSvgWidgets/QtNetwork 及 Windows 平台/style/image/icon 插件）；`python315._pth` 已包含工具根、`Lib`、`Lib\site-packages`，可从任意工作目录导入 `porttool`。图形界面默认使用 PyQt6，Linux 缺少 PyQt6 时才回退旧 Tk 界面；`run.bat` 优先使用内置 Python，缺失时才回退系统 Python。
- CLI 无系统 Python 的 Windows 机器可直接用内置解释器：`bin\win\python315\python.exe porttool_cli.py ...`（参数/输出/退出码不变）；Linux 仍用 `python3 porttool_cli.py ...`。
- 纯标准库，**无需第三方依赖**（CLI 不加载 tkinter；核心逻辑仅用 stdlib + 自带工具模块）
- 内置 brotli 压缩组件已随包附带 **Python 3.12 ~ 3.15（cp312/cp313/cp314/cp315）** 各 ABI 预编译库（`porttool/vendor/_vendor_brotli/`，win_amd64 + Linux x86_64/aarch64 manylinux2014，cp315 aarch64 为自编 `linux_aarch64`），Python 3.12+ 用户开箱即用、无需 pip 安装
- Linux（x86_64/aarch64）随包附带静态 `openssl` 与 `brotli`（`bin/linux/<架构>/`），OZIP/OPS 解密与 `new.dat.br` 解压无需系统安装对应命令
- 工作目录 = 工具目录（mtk-garbage-porttool-master/，CLI 启动时自动 `chdir` 到该目录，壳无需关心）
- 首次运行会生成 `tmp/`、`base/`、`out/` 运行目录（与 GUI 相同）
- 源码结构（2.0.0.001 起）：`porttool/core/` 移植核心、`porttool/ui/` 界面/更新/单实例（`porttool/ui/qt/` 为 PyQt6 界面，`porttool/ui/tk_ui.py` 为 Linux 缺 PyQt6 时的旧界面回退）、`porttool/assets/` 图标、`porttool/translator.py` + `porttool/translations/` 多语言翻译层（静态语言表，运行时无第三方翻译依赖）、`porttool/vendor/` 第三方组件、`porttool/tests/` 源码树回归测试、`tools/` 辅助脚本（`tools/fscheck.py`、组件下载批处理）、`docs/` 文档与版本元数据（其中 `docs/THIRD_PARTY_NOTICES.md` 随发行包分发）、`bin/win/python315/` 内置 Windows Python/PyQt 运行时；根目录固定入口 `main.py` / `porttool_cli.py` / `run.bat` / `run.sh`、运行时配置 `configs.json` / `cnfix.sh`、接口手册 `TASK_UI_SHELL.md` 与 `LICENSE` 路径保持不变，`porttool/utils.py` 保留为旧版自更新校验/外部导入兼容转发，`porttool/configs.py` / `porttool/LKPatch.py` / `porttool/oppo_decrypt.py` 同样保留为旧版顶层导入兼容转发（实现分别位于 `porttool/core/`）；首次启动新版会静默清理 1.3.7.068 覆盖升级残留的已知旧扁平文件/旧图标/旧组件目录（只删 1.3.7.068 独有路径，不碰新版文件；该清理仅在 GUI 启动路径调用，CLI 不执行）

## 3. 退出码 / Exit Codes

| 码 | 含义 |
|---|---|
| `0` | 成功 |
| `1` | 参数 / 校验错误（用法错误、方案不存在、文件缺失、非法组合） |
| `2` | 移植 / 执行失败（流程跑完但出错，日志中必有 `【移植异常】` 或 `【解密异常】`） |

壳必须依据退出码判断结果；不要用 stdout 文本做唯一判据（文本用于展示，退出码用于逻辑）。

## 4. 查询接口（壳动态加载配置）/ Query Interface

| 命令 | 输出 | 用途 |
|---|---|---|
| `python porttool_cli.py --version` | 版本号（格式 `x.y.z.ppp`） | 版本展示 / 更新比较 |
| `python porttool_cli.py --chipsets` | 每行一个方案名（首行为默认方案，壳应保持顺序） | 壳动态构建"芯片类型"下拉框 |
| `python porttool_cli.py --items --chipset "<方案名>"` | 每行 `条目键=值`（true/false） | 壳动态构建"移植条目"勾选列表 |
| `python porttool_cli.py --list-languages` | 每行一个受支持的语言代码（规范代码、顺序固定，不含别名/`auto`） | 壳动态构建语言列表 / 校验 `--lang` |

`--items` 输出的是该方案 `flags` 的**默认值**；壳勾选后通过 `port --item/--no-item` 回传。

`configs.json` 顶层另有 `global_flags` 全局开关区（不属于任何方案），当前包含 `fit_base_size` 与 `ignore_sysimg_size_limit`。GUI 复选框初始值/切换方案复位值、CLI 未显式传参时的默认值，都从这里读取；`--items` 不重复输出这两个全局键。

**多语言输出（可选 `--lang`，2.0.0.001 起）**：所有子命令与顶层查询均可附加可选参数 `--lang <CODE>`，位置不敏感（写在子命令前或后均可，`--lang=en` 写法也支持）。不传时固定简体中文，**输出与旧版逐字节一致**；`--lang zh-CN` 合法且等价于不传。支持的语言代码：`zh-CN`（简体，默认）、`zh-TW`（繁體）、`en`、`ja`、`ko`、`ru`、`vi`、`id`、`pt-BR`、`es`、`de`、`th`（实际可用列表以 `porttool/translations/*.json` 为准）；常见别名自动归一（大小写不敏感、`_` 等同 `-`：`zh_CN`/`zh-Hans`/`zh-SG`→`zh-CN`，`zh-HK`/`zh-MO`/`zh-Hant`→`zh-TW`，`en-US`/`en-GB`→`en` 等）。未知语言代码：向 stderr 打印一行提示（包含受支持的语言代码列表，按当前/系统语言渲染，无法识别时用英文）并回退简体中文（不中断、退出码不变）；也可用 `--list-languages` 获取规范代码列表（每行一个，不含别名/`auto`）；`--lang` 缺值：报【参数错误】，退出码 `1`。传 `--lang` 时 stdout 日志与错误提示按该语言输出（路径、方案名、条目键、隐藏标记等程序性内容不译）；**壳若依赖解析中文日志文本，请不要传 `--lang`**（逻辑判断请用退出码与第 4 节查询接口）。

## 5. 移植子命令 `port` / Port Subcommand

```
python porttool_cli.py port \
  --chipset "<方案名>" \
  --base-boot <底包boot.img路径> \
  [--base-system <底包system.img路径>] \
  --donor-boot <移植用boot.img路径> \
  [--donor-system <移植用system.img路径>] | --donor-zip <移植用zip路径> \
  [--out-type img|zip] \
  [--item <KEY>]... [--no-item <KEY>]... \
  [--patch-magisk] [--magisk-apk <路径>] [--target-arch arm64] \
  [--clean-base] [--no-fit-base-size] [--ignore-sysimg-size-limit] [--log-file <路径>] \
  [--lang <CODE>]
```

> **路径提示 / Path Note**：所有镜像/目录路径参数请传**绝对路径**（CLI 启动后工作目录为工具目录 mtk-garbage-porttool-master/，相对路径会按工具目录解析，而非调用方当前目录）。
> All image/directory path arguments should be **absolute paths** (the CLI chdirs to the tool directory at startup; relative paths resolve against it, not the caller's cwd).

### 5.1 文件传入接口（核心）/ File Inputs

| 参数 | 必填 | 说明 |
|---|---|---|
| `--chipset` | 是 | 方案名，必须与 `--chipsets` 输出完全一致 |
| `--base-boot` | 是 | 底包 boot.img（recovery 方案为底包 recovery 镜像） |
| `--base-system` | 视模式 | 底包 system.img；**普通移植必填**；kernel-only / recovery-only 模式省略 |
| `--donor-boot` | img 源必填 | 移植用 boot.img（recovery 方案为移植用 recovery 镜像） |
| `--donor-system` | 普通模式必填 | 移植用 system.img |
| `--donor-zip` | zip 源 | 移植用 zip 卡刷包（与 donor-boot/donor-system 二选一；同时传时 CLI 报【参数错误】互斥提示，exit=1） |
| `--out-type` | 否 | `img`（默认）/ `zip` |

**模式自动判定**：不需要显式传"模式"——CLI 从方案配置的 `flags` 自动识别
`lk_patch_mode` / `recovery_only_mode` / `kernel_only_mode`，并按对应模式做文件校验与流程裁剪。

### 5.2 组合校验规则（与 GUI 完全一致）/ Validation Rules

| 组合 | 结果 |
|---|---|
| kernel-only / recovery-only + `--out-type zip` | 拒绝（仅支持 img） |
| recovery-only + `--donor-zip` | 拒绝（仅支持 img 移植源） |
| `--out-type zip` + img 移植源 | 拒绝（输出 zip 必须用 zip 源） |
| 底包 / 移植源文件不存在 | 拒绝，退出码 `1` |
| 未知方案名 | 拒绝，退出码 `1` |

### 5.3 移植条目传入 / Port Items

- 方案自带默认勾选（`flags`），CLI 默认按方案默认值执行，**无需全量传**
- `--item <KEY>` 开启某条目；`--no-item <KEY>` 关闭某条目（可多次）
- 覆盖规则：命令行 > 方案默认（与 GUI 勾选行为一致，拍平到 items 顶层）
- 同名冲突：同一 KEY 同时出现在 `--item` 与 `--no-item` 时，**`--no-item` 生效**（后拍平覆盖）
- `--magisk-apk <路径>` **不隐含** `--patch-magisk`：未显式传 `--patch-magisk` 时本次不修补 Magisk，仅在日志打印一行【提示】（保持旧壳行为不变）
- 常用条目键（可用 `--items` 查全部）：

| 键 | 含义 |
|---|---|
| `replace_kernel` | 替换内核（boot 内 kernel / kernel.gz 按存在替换） |
| `selinux_permissive` | 开启 SELinux 宽容模式 |
| `enable_adb` | 开启 ADB 调试 |
| `replace_firmware` / `replace_mddb` | 替换 firmware / mddb（上游定点：`etc/firmware` / `etc/mddb`） |
| `replace_firmware_ext` / `replace_mddb_ext` | 后引入扩展：额外替换 vendor 分区内的 firmware / mddb（默认关） |
| `replace_malidriver` | 替换 GPU Mali 驱动（上游定点：`lib/libMali.so`） |
| `replace_malidriver_ext` | 后引入扩展：egl/vulkan/gpu_aux/jni_eglfence 及 lib64/vendor 变体（默认关） |
| `replace_audiodriver` | 替换音频底层引擎/功放库（libaudiocomp*/libaudioroute*/libaudioparam*/libtfa* 等） |
| `replace_audiohal` | 替换音频 primary HAL（`audio.primary.*.so`） |
| `replace_audioconf` | 替换音频配置/参数（`audio_policy.default.so`、`audio_effects.conf`、`audio_policy.conf`、`audio_param`、`audio_device.xml`） |
| `replace_gralloc` / `replace_hwcomposer` | 替换 gralloc / hwcomposer（上游定点：`lib/hw/gralloc.mt6572/6582/6592.so` 等 32 位定点） |
| `replace_gralloc_ext` / `replace_hwcomposer_ext` | 后引入扩展：lib64/vendor 变体（gralloc 另含 libgralloc_extra，默认关） |
| `replace_camera` | 替换相机 HAL/库（上游定点 13 个 32 位 lib，G79 方案；**mt6572/mt6582/mt6592 两方案 1.3.7.068 起也提供**：14 项 = 13 个 lib + `lib/hw/camera.*`，默认关） |
| `replace_camera_ext` | 后引入扩展：lib64/vendor 相机全家（默认关） |
| `replace_cameracustom` | **单文件粒度**：只替换相机校准库 `libcameracustom.so`（路径取自各方案 camera 组：6582 两方案 = `lib/libcameracustom.so`；G79 / mt6797 / 未列芯片 = `lib` + `lib64` + `vendor/lib` + `vendor/lib64` 四处；mt8163 = `lib` + `lib64` 两处；mt6580/mt8321 = `lib/libcameracustom.so`；默认关）。实测：相机偏绿只换这一个库即恢复正常。**同时勾选 `replace_camera` / `replace_camera_ext` 时以本项为准**（处理顺序排在相机组之后，单文件结果覆盖整组结果）；跨大版本按独立服务型 HAL 处理（提示高风险但仍执行） |
| `replace_thermal` | 温控配置 `.tp`：整套替换底包 `system/etc/.tp` 与 `vendor/etc/.tp`（热表 `thermal.conf` / `thermal.off.conf` / `.ht120.mtc` 等；未列芯片方案另含 `vendor/bin/thermald`），**所有普通移植方案默认勾选**（含 3.4.5 方案，1.3.7.x 后续版本补入）。实测 SP-S200（MT6580，原厂 5.1→dotOS 7.1.2）开机崩在 `thermal_manager` 注册 BTS 温区：移植源 `thermal.conf` 多出 `tzbts` 温区并绑定 `mtktspa-sysrst` / `mtk-cl-bcct*`，底包旧内核无对应实现导致空指针 panic；换回底包 `.tp` 即可，thermal_manager/thermal/thermald 等二进制无需替换。跨大版本仍照常替换（硬件热表跟随底包内核/硬件） |
| `replace_ril` | 替换基带 RIL（上游定点：bin/ccci_fsd、bin/rild 等 11 项） |
| `replace_ril_ext` | 后引入扩展：vendor/bin、vendor/lib 的 ril 全家（默认关） |
| `replace_libshowlogo` | 替换开机画面 logo（上游定点：`lib/libshowlogo.so`） |
| `replace_libshowlogo_ext` | 后引入扩展：lib64/vendor 变体（默认关） |
| `fit_density` / `change_model` | 同步底包屏幕配置（`ro.sf.lcd_density` + `ro.sf.hwrotation` 旋转方向；底包有 `ro.sf.hwrotation` 时原样带入，底包未设置而移植源带非 0 值时重置为 0，避免旋转屏显示方向与触摸错位）/ 型号信息 |
| `change_timezone` / `change_locale` | 同步时区 / 语言区域 |
| `set_cn_servers` | 切换国内网络/时间服务器（captive portal→小米、NTP→阿里云）。双通道：①写入 build.prop（兜底，部分框架仍读 ro.*）；②boot 侧向 init.rc 注入 `service cnfix`（`on property:sys.boot_completed=1` 触发，Android 4.x 起通用语法），开机由 init 以 root 直接执行 `/system/bin/cnfix.sh` 写 settings 全局表；**脚本保留不删除、幂等**：逐个键检测，已设置的键跳过，恢复出厂/清空 settings 表后下次开机自动重写，持续生效（Android 7.1+ 网络验证/NTP 只读 settings，不读 build.prop）。**无需 root/ADB、不依赖 init.d/sysinit**（精简 ROM 无 init.d 执行器也能生效）。**1.3-beta6 起脚本独立化**：优先使用工具根目录的独立模板 `cnfix.sh`（可自行编辑，在文末"自定义开机指令区"插入自己的命令，开机自动以 root 执行），模板缺失时回退内置默认脚本 |
| `single_simcard` / `dual_simcard` | 单 / 双卡配置 |
| `fix_storage` | 存储修复·boot 侧（AMG 教程，仅 mt6572/mt6582/mt6592 方案提供）：收敛 fstab 外置存储声明（删除 `/devices/` 存储行、补标准 sdcard1/usbotg 行），并在 init.rc 删除 `ro.vold.primary_physical`、补充 protect 挂载 / `mount_all` / 存储 symlink，修复"单卡槽设备刷入后冒出多个损坏 SD 卡卷"的问题。多数设备此条目即可解决 |
| `fix_storage_system` | 存储修复·system 侧（兜底，仅 mt6572/mt6582/mt6592 方案提供，默认关闭）：**仅当 fix_storage（boot 侧）修复后存储仍异常时勾选**。将底包 `system/bin/sdcard` + `system/bin/vold` 替换进移植源（对应 AMG 教程"6582 移植 6572 固件后仍异常时从同版本 6582 包提取这两个文件"）。带版本守卫：底包与移植源 Android 大版本不一致时自动跳过（vold/sdcard 跨版本不兼容），仅保留 boot 侧修复 |
| `fix_volume_key` | 音量键修复（默认关闭，仅 mt6572/mt6582/mt6592 kernel-3.4.5 方案提供，按需勾选）：把移植源 `system/usr/keylayout/Generic.kl` 的 `key 2`/`key 4` 改写为 `VOLUME_DOWN`/`VOLUME_UP`，并同步校正 `mtk-kpd.kl`。适用于系统给 mtk-kpd 加载 Generic.kl、音量键上报 key2/key4 的个别 MTK 老设备（X1 口袋学习机 MT6582 实证：getevent 只见 KEY_3，音量键无响应）。 |
| `generate_script` | 生成自动刷机脚本（**仅 zip 输出生效**；img 输出无卡刷脚本概念，CLI/GUI 会自动忽略该条目，非 bug） |
| `legacy345_mode` | 3.4.5 跨版本标志（GPU 强制底包、勿单关）；仅 `kernel-3.4.5` 预设默认开 |
| `patch_binder_kernel` | 3.4.5 binder waiter.private NULL 守卫：特征必须唯一，多处命中拒绝盲选；`beq site-0x50` 为待验证假设，回跳目标不合法则跳过并打印原因（不产出错误补丁） |
| `selinux_disabled_cmdline` | 3.4.5 SELinux 失败路径分流：按 donor `initrd/init` 字节取证，`patched`/`unknown` 写 `androidboot.selinux=disabled` 作保险；`stock`/`partial` 立即中止本次移植并告警（cmdline 无法修复，继续出包会重启进 recovery） |
| `patch_module_order` | 3.4.5 模块加载段重写：只处理第一条模块行所在的 `on` 段，按依赖序补全；每个模块保留自己的命令形态/参数，wlan 按 donor 变体选择；不跨 `on` 段搬动、不向顶层追加 |
| `align_fstab` | fstab 名称对齐：扫描根 `init.rc` 与 `init.mt*.rc` 的 `mount_all` 引用，把底包挂载表写到 donor 实际引用的文件名 |

> **§188 条目拆分说明（1.3.6.007 起）**：凡与上游（`ColdWindScholar/mtk-garbage-porttool` 的 `porttool/configs.py`）存在差异的移植条目，均拆为两条——**上游定点**（32 位原版行为，默认值继承拆分前）与**后引入扩展**（lib64/vendor/通配等本地新增维度，默认关）。GUI 勾"上游定点"= 对齐上游行为；勾"后引入扩展"= 启用本地扩展；两条都勾 = 拆分前完整行为。仅 `mt6572/mt6582/mt6592 kernel-3.4.67`（gralloc/hwcomposer/malidriver/ril/firmware/mddb/libshowlogo）与 `G79 (mt6735/mt6735m/mt6737)`（camera/malidriver/firmware/mddb/libshowlogo）执行拆分（上游有精确定义）；其余方案为本地自建、无上游对照，保持单条。**仅移植内核方案**已补回 `replace_firmware`/`replace_mddb`（上游行为：`etc/firmware` + `etc/mddb`，默认开启）。

**独立开关（非移植条目）**：

| 参数 | 说明 |
|---|---|
| `--no-fit-base-size` | 关闭「按底包镜像大小打包」（默认取 `configs.json` → `global_flags.fit_base_size`，当前默认开启；GUI 对应「按照底包镜像大小打包」复选框，初始/复位值同源）。默认生成 system 镜像时按底包 system 分区大小打包：raw 底包取文件大小，sparse 底包取 sparse 头展开大小（total_blks×block_size），使 `/system` 铺满分区，避免开机就 90%+ 满。关闭后退回旧行为：按内容+预留大小生成，并用底包文件大小封顶。与 `--ignore-sysimg-size-limit` 同时使用时，忽略限制优先 |
| `--ignore-sysimg-size-limit` | 忽略底包镜像大小限制：生成 system 镜像时不按底包大小封顶，直接按内容+64MiB预留生成。默认取 `configs.json` → `global_flags.ignore_sysimg_size_limit`（当前默认关闭；GUI 初始/复位值同源）。**适用场景**：已关闭「按底包镜像大小打包」且底包 system 为 sparse（压缩）格式（文件大小≠分区容量，按文件大小封顶会导致镜像生成失败）、或内容+64MiB确实超出底包大小但用户明确要强制生成。注意：忽略限制后若内容超出目标分区实际容量，刷入可能越界写坏相邻分区导致变砖，需用户自行确认分区容量 |

> **L7 生效范围**：上述两个开关仅在**生成 system 镜像**的路径生效（普通移植 + img 输出、SDAT zip 输出，走 make_ext4fs 的两处生成点）。recovery-only / kernel-only 模式、non-SDAT 的 zip 输出、OPPO 解密 / LK 去警告面板均**不生成 system 镜像**，这些开关无效果（GUI 侧这些模式不显示对应复选框，CLI 传参时被忽略，属正常）。

### 5.4 输出约定 / Outputs

- 产物目录：`out/<YYYYMMDD-HH：MM：SS>/`（**全角冒号**，Windows 目录名限制；每次运行实时生成）
- 产物命名：`boot.img` / `system.img`（img 输出）；`recovery.img`（recovery-only 模式）；`zip 卡刷包`（zip 输出）
- LK 模式：输出目录按**固件目录**区分——`out/<YYYYMMDD-HH：MM：SS>-<6位目录指纹>/`（**全角冒号**，与移植输出一致；指纹 = 固件目录规范化绝对路径的 sha1 前 6 位；同一毫秒多固件也互不覆盖，同一次运行换固件不会再写进上一个固件的目录）；备份 `<名字>_original_backup<img后缀>`、补丁 `<名字>_patched<img后缀>` 落在该目录下，且每个备份/补丁产物旁有 `<产物名>.meta.json` 归属元数据（src_path / src_name / size / md5 / created；备份另记补丁后 MD5 列表 `patched_md5`（每次打补丁/原地覆盖追加，兼容旧单值写法），补丁产物另记原镜像 MD5 `orig_md5`）。元数据写入失败时会在日志打印警告（补丁产物写失败不影响补丁输出；备份元数据写失败按备份失败处理），缺少元数据的产物不会被校验/还原认领
- LK 打补丁时先跨目录按归属认领属于当前镜像的已有备份（GUI 每次打开是新进程，新会话时间戳目录里没有备份——认领到旧目录备份就直接复用并补记 `patched_md5`，不重复新建；无论自动备份开关）；自动备份开启但 out/ 里找不到原镜像备份、且当前镜像已是补丁产物（`scan()['already_patched']`）时，不把已打补丁镜像写入 `lk_original_backup.img`，提示「未找到原镜像备份，未备份」
- LK 模式的 `verify` / `restore` 只接受**属于当前镜像**的备份与产物：`.meta.json` 源路径一致、产物内容 MD5 与记录一致，且**当前镜像内容**也等于记录的原镜像/补丁后 MD5 之一（同一路径换成另一台设备的镜像后旧备份不再被认领）；同名备份若不属于当前镜像会另存新文件（`_2`、`_3`…）而非覆盖/误用；关闭「自动备份」时不新建备份，但同名备份若属于当前镜像仍会被认领并补记补丁后 MD5；找不到属于本镜像的备份时明确提示「未做任何改动」并跳过，绝不跨目录兜底拿别的固件同名备份；别家固件的同名产物在原因里静默忽略；`verify` / `restore` 只读，不会在 `out/` 下新建空目录

### 5.5 跨 Android 大版本硬件策略 / Cross-Major HAL Safety

- 工具读取底包与移植源 `build.prop` 的 `ro.build.version.sdk`，当二者 **Android 主版本不同**（如 6.0 API23 → 7.1.2 API25；同主版本 7.0↔7.1、5.0↔5.1 不算跨版本）时自动进入跨版本安全策略，日志打印【严重警告】总说明 + 逐条 `【移植项】...` 提示：
  - **独立服务型 HAL**（音频 `audiodriver`/`audiohal`/`audioconf`、相机 `camera`/`cameracustom`、媒体硬解 OMX/codec、RIL `ril`、WiFi `wifi` 的库与守护进程、蓝牙 `bluetooth` 的 vendor 库）：**不再整组静默跳过**——跨大版本时【提示高风险但仍执行替换】（个别设备跨版本替换反而可用），由用户自行权衡；若刷入后对应功能异常，取消该项重新移植即可
  - **图形 malidriver / gralloc**：跨大版本【保留移植源、跳过替换】——底包旧 GPU/gralloc 覆盖移植源高版本会黑屏/壁纸异常（mt6582 词典笔 5.0→7.1.2 实证）
  - **hwcomposer 例外**：与底包内核 DISP/DSI 驱动强绑定，跨大版本【保留底包】（照常替换）——移植源高版本 hwcomposer 在底包内核上黑屏/壁纸异常（词典笔实证：换回底包 hwcomposer 立即正常）
- **图形栈三组默认关闭**（`replace_malidriver` / `replace_gralloc` / `replace_hwcomposer` 默认 `False`，1.3-beta5p5 起与老工具一致）：图形 HAL 与移植源 ROM 的 surfaceflinger/图形框架强成套，**即使同 Android 大版本**，跨机型用底包图形栈覆盖移植源也会导致图形合成异常/黑屏/卡二（G79 新旧工具对比实证：老工具默认不替换 → 能开机；新工具默认替换 → 卡二）。故默认保持移植源原样、不替换；确需替换时壳侧传 `--item replace_malidriver` 等并由用户自行承担风险。
- **音频三组默认策略**（1.3-beta6 拆分、PA03 实证后）：三组**默认均不勾选**——底层引擎/功放 `replace_audiodriver`（libaudiocomp*/libaudioroute*/libaudioparam*/libtfa* 等）**默认不勾**（PA03 实证 2026-10-16：底包引擎库跨 Android 大版本与移植源框架不配套，勾选后媒体流无声、仅系统音正常；1.3-beta6 曾默认勾选，实证后改回默认不勾）；primary HAL `replace_audiohal` 与配置 `replace_audioconf` **默认不勾**——即使**同芯片同 Android 版本**，不同厂商的 `audio.primary` / audio_policy 等 HAL 也不通用，盖错会导致 `audioserver` SIGSEGV（卡第二屏、ADB 可连、外放无声）。确需替换 HAL 时壳侧传 `--item replace_audiohal`，工具自动按移植源 `ro.board.platform` 改名（PA03 实证：改名 primary 单独替换跨版本安全、媒体流正常）；旧键 `replace_audioengine` / `replace_tfa` 已并入 `replace_audiodriver`。
- **照常替换**：sensors / lights / gps / power / vibrator / thermal(.tp) 等老式 C HAL 与硬件配置、`firmware` 与 `mddb`（含 wifi/bt/modem 固件与射频数据）、keylayout、wifi/bt 纯配置文件。
- 读不到任一端 sdk 时保守不跳过（维持原替换行为，日志有【提示】）。
- 该策略对 GUI 与 CLI 完全一致、**无额外参数**；壳只需透传【严重警告】与各跳过/提示明细行，无需自行判断版本。

### 5.6 架构（32/64 位）一致性检查 / ABI Consistency Check

- 1.3-beta6 起，工具在移植流程内自动对比**底包 vs 移植源**的 ABI：
  - **boot 侧**：解包后读 kernel（未压缩）/ kernel.gz（解流）/ initrd/init 的 ELF 头 `e_ident[EI_CLASS]`（1=32 位、2=64 位）
  - **system 侧**：读 build.prop `ro.product.cpu.abilist` / `abilist64`（含 `arm64-v8a`/`x86_64`/`mips64` 任一 64 位 token 即 64 位）→ 回落 ELF 实测（`bin/linker64`/`app_process64`/`linker` 等）→ 再回落 `lib64`（含 .so 或 linker64 ELF）/`lib`（含 .so）目录布局
- 两侧均能识别且不一致时打印【严重警告】`boot/system 架构不匹配：底包 X 位 vs 移植源 Y 位`，提示 32 位移植包配 64 位底包（或反之）会内核/用户态 ABI 不匹配、**开机卡第一屏（卡一）**；**仅警告、不阻断**，按勾选继续执行
- 一致时打印【信息】`架构一致`；任一侧无法识别时打印【信息】并注明"仅作参考"（诚实告知检测未生效）
- 纯内置流程，**无额外 CLI 参数**；该检查对 GUI 与 CLI 完全一致，壳只需透传警告/信息行


## 6. 日志接口（重点）/ Log Interface

日志是壳与用户交互的核心通道，规范如下：

1. **stdout 为主**：所有日志经 stdout 输出，行尾 `\n`；壳应实时读取（可逐行展示）
2. **可选落盘**：`--log-file <路径>` 时 stdout 与文件**双写**（内容一致，UTF-8）；路径无效（目录不存在/无权限）时打印【参数错误】日志文件无法写入，并降级为仅 stdout 继续运行（不中断任务、不抛 traceback）
3. **格式**：所有行带 `【】` 中文标记前缀，与 GUI 日志逐字一致，例如：
   - `【开始移植】...` / `【解包boot.img】...` / `【移植项】...` / `【打包完成】...`
   - `【信息】底包 boot.img：`（缩进子行以 `  ├─` / `  └─` 开头）
   - `【CLI】...`：CLI 自身附加的信息行（方案、输出类型、输出目录）
   - `【参数错误】...` / `【移植异常】...` / `【流程结束】...`
   - `【移植项】` 下的操作明细以 `  - ` 开头（`  - 替换 ...` / `  - 跳过 ...（底包中不存在）` / `  - 跳过（...）` 守卫提示 / `  - 警告：...` 非致命警告，如 `apk 中未找到 stub.apk，跳过 stub`），壳可直接透传展示
4. **进度语义**：`【提示】开始执行...` 到 `【流程结束】...` / `【移植异常】...` 为一个完整任务区间
5. 壳若需要结构化信息（版本、方案列表、条目列表），用第 4 节的查询接口，不要解析日志
6. **多语言**：传 `--lang` 时，stdout 与 `--log-file` 中的中文提示/日志按该语言翻译（隐藏分类标记、路径、方案名、条目键等程序性内容不译）；不传 `--lang` 时输出与旧版逐字一致。需要解析日志文本的壳请勿传 `--lang`

## 7. LK 去警告子命令 `lk` / LK Subcommand

```
python porttool_cli.py lk <scan|patch|verify|restore> --folder <固件目录> [选项] [--log-file <路径>]
```

| 操作 | 选项 | 说明 |
|---|---|---|
| `scan` | — | 扫描目录内 LK 镜像并报告警告 |
| `patch` | `--patch-a` `--patch-b` `--auto-backup` `--gen-report` `--inplace` | 打补丁去警告；默认输出到 out/，`--inplace` 原地写。**CLI 默认所有补丁关闭，至少需指定 `--patch-a` 或 `--patch-b`**（补丁A=去橙/红警告并追加5秒延时；补丁B=清空警告文本；不指定时报【参数错误】，exit=1） |
| `verify` | — | 校验补丁是否成功（只对比属于当前镜像的备份/产物；找不到属于本镜像的备份时给出原因并跳过） |
| `restore` | — | 用备份还原原镜像（只还原属于当前镜像的备份，找不到时不改任何文件） |

- `--folder`：固件目录（含 `lk.img` / `lk2.img` / `lk.bin` 等 LK 镜像，可来自其它刷机工具导出或下载的固件包解压目录），自动检测 `lk.img` / `lk2.img` / `lk_a.img` / `lk_b.img` / `lk.bin` / `lk2.bin` / `lk_a.bin` / `lk_b.bin`（8 个候选）
- `--auto-backup`：CLI 默认**不**自动备份，建议显式开启（GUI 默认开启）；`--inplace` 原地写时强烈建议配合备份
- 备份 / 补丁产物写入**该固件目录专属**的 `out/<YYYYMMDD-HH：MM：SS>-<6位目录指纹>/`（见 5.4）；产物旁附 `.meta.json` 归属元数据，还原/校验据此只认自己固件目录生成的文件，不跨目录兜底
- `patch` 退出码按 `patch_files` 返回的 `(outputs, blocked, problems)` 判定：仅当目录内待处理 LK 镜像全部匹配且成功输出（`outputs` 非空、`blocked` 与 `problems` 均为空）时退出码 `0`；目录无 LK 镜像、存在被拦截镜像或问题镜像时退出码 `2`；参数错误（缺 `--patch-a`/`--patch-b` 等）退出码 `1`

## 8. 固件解密子命令 `decrypt` / Decrypt Subcommand

```
python porttool_cli.py decrypt --input <固件路径> [--out-type img|zip] [--outdir <输出目录>] [--log-file <路径>]
```

| 参数 | 必填 | 说明 |
|---|---|---|
| `--input` | 是 | OPPO/Realme/OnePlus 固件（`.ofp`（联发科 / 高通 QC）/ `.ozip` / `.ops`） |
| `--out-type` | 否 | `img`（默认）/ `zip`；`img`=展开并转换分区镜像，`zip`=直接输出解密后的卡刷包（不展开，仅 OZIP / 高通 QC zip 型生效） |
| `--outdir` | 否 | 输出目录；省略时自动使用 `out/<时间戳>/` |

- 自动识别格式：MTK OFP（AES-CFB128，头部 `MMM`）/ 高通 QC OFP（尾部 `0x7CEF` 页索引 + 加密 XML 分派，含加密型与 PK zip 型）/ OZIP（AES-ECB）/ OPS（OnePlus 自定义流密码）；**明文 OZIP**（部分 realmeUI 1.0 旧包为未加密 zip 伪装 `.ozip`）自动识别，无需解密直接按普通卡刷包使用；扩展名缺失/被改名时按结构兜底（`PK` → QC zip、尾部 `0x7CEF` → QC 加密型、`OPPOENCRYPT!` → OZIP）
- AES 后端：优先工具目录 / PATH 的 openssl（快，随包内置 `bin/win/x86_64/` 四件套），无则内置 pyaes 纯 Python 兜底（日志首行注明实际后端；Linux 缺失时提示 `apt/dnf install openssl`，Windows 提示双击 `tools\获取openssl加速组件.bat`）
- 输出：
  - `--out-type zip`：OZIP 解密后的 zip（标准卡刷包结构：META-INF + new.dat.br + firmware-update 等）直接搬至输出目录，不展开；高通 QC zip 型解压后重打包为 zip；**MTK OFP / QC 加密型 / OPS 无卡刷 zip 形态，选 zip 时提示并按镜像输出**
  - `--out-type img`（默认）：展开固件镜像；**全部 `*.new.dat.br` 分区（system/vendor 及 Android 10+ 的 product/odm/system_ext 等，动态收集）** 经 brotli（多后端：工具自带 brotli 命令 → 内置 vendor 库 → 系统命令 → Python brotli/brotlicffi，GB 级流式解压）解压后，用工具 sdat2img 逐个转成分区 `.img`，转换中间文件自动清理；brotli 组件缺失时明确报错并保留源 `.br`（不静默降级）
- 中间缓存 `tmp/oppo_decrypt/` 结束后自动清理，用户原始固件保持不动
- 失败：无法识别格式 / 固件 zip 结构损坏 / 密钥表未覆盖该机型 / 解密异常，均退出码 `2` 并打印明确错误，不伪成功；**解密成功但部分分区格式转换失败时不报「解密失败」，明确提示原文件保留**

## 9. 文件系统自查子命令 `fscheck` / FS Check Subcommand

```
python porttool_cli.py fscheck <system.img路径> [--log-file <路径>]
```

- 复用 `tools/fscheck.py`：校验 ext4 文件系统完整性（GD 校验和、inode/block bitmap、extent 一致性）
- 移植后建议对产物 `out/<时间戳>/system.img` 自查一次

## 10. 更新检查子命令 `check-update` / Update Check Subcommand

```
python porttool_cli.py check-update --url <latest_version.txt的URL> [--log-file <路径>]
```

- 远程文件格式（兼容有/无引号）：`latest_version=tag`（必填）+ 下载地址（任选其一可解析）
  - `update_url_1=<GitHub 下载直链>` / `update_url_2=<Gitee 下载直链>` / `update_url=<通用链接>`
  - `update_sha256=<64位十六进制>`（可选；GUI 程序内更新会校验，不匹配则删除下载并拒绝安装）
- 输出本地 / 远程版本语义比较（按数字段补零比较，不做字符串相等）：
  - 远端更新 → `发现新版本：<tag>（下载地址：<url>）`
  - 版本相同 → `当前已是最新版本（<本地版本>）`
  - 远端更旧 → `本地版本高于远程发行版（<本地> > <远程>），无需更新`
- 网络异常 / 解析失败 / 版本号无法比较：退出码 `2`，日志 `【更新检查】失败：...`
- GUI 更新弹窗另有「下载并安装」按钮（程序内自更新），CLI 壳仍按下发地址自行处理
- GUI 设置页更新源支持「自动检测 / GitHub / Gitee」：自动检测同时查询两端 `docs/latest_version.txt`，两端版本号相同时默认使用 Gitee，某端版本更高时使用版本更高的一端；下载安装前仍会校验 `update_sha256`
- GUI 设置保存在用户目录 JSON（Windows `%APPDATA%\MTKPortTool\settings.json`；Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` 或 `~/.config/mtk-porttool/settings.json`；可用环境变量 `MTK_PORTTOOL_CONFIG_DIR` 指定目录或 `MTK_PORTTOOL_SETTINGS_FILE` 指定完整文件），不在程序目录内，自更新覆盖程序文件不会清除设置；设置页的「恢复默认设置」需二次确认，只重置更新源、启动自动检查与启动页，不删除固件、输出目录或缓存
- GUI 设置页「公告」拉取仓库根目录 `notice.md`（自动检测优先 Gitee，失败回退 GitHub）
- 程序内自更新会先备份当前程序目录到同级 `<app>.backup`，覆盖失败自动回滚；移植任务执行中（`is_running`）不允许启动更新；成功后清理下载 zip 与解压暂存目录
- 壳可据此实现"检查更新"按钮（30s 超时已内置）

## 11. 壳接入建议 / Shell Integration Notes

1. **下拉框**：启动时跑一次 `--chipsets`，缓存到壳侧；切换方案时 `--items --chipset` 刷新勾选列表
2. **一键移植**：收集勾选 → 生成 `port` 参数 → 异步起进程 → 逐行读 stdout 追加到日志框 → 退出码 0/非0 决定按钮恢复与提示
3. **LK 面板**：目录选择 → `lk scan` → 勾选镜像 → `lk patch/verify/restore`
4. **打开输出目录**：从 stdout 的 `【CLI】输出目录：...` 行取最新路径（或直接浏览 `out/` 下最新时间戳目录）；若传了 `--lang`（非简体），该行文案会被翻译，请改用目录浏览或不传 `--lang`
5. **多实例**：CLI 进程本身无 UI 锁；若壳需要单实例保护，自行在壳层实现（与 GUI 的 singleton 等价）

## 12. 完整示例 / Examples

```bash
# 查询
python porttool_cli.py --chipsets
python porttool_cli.py --items --chipset "mt6572/mt6582/mt6592 kernel-3.4.67"

# 普通移植（img 输出，全默认条目，日志落盘）
python porttool_cli.py port \
  --chipset "mt6572/mt6582/mt6592 kernel-3.4.67" \
  --base-boot "D:\base\boot.img" --base-system "D:\base\system.img" \
  --donor-boot "D:\donor\boot.img" --donor-system "D:\donor\system.img" \
  --out-type img --log-file "D:\port.log"
# 成功退出码 0；产物 out/<时间戳>/boot.img + system.img

# 自定义条目：关闭 DPI 同步、开启单卡
python porttool_cli.py port --chipset "..." --no-item fit_density --item single_simcard ...

# kernel-only（只需 boot）
python porttool_cli.py port --chipset "仅移植内核 (只输出boot)" \
  --base-boot "D:\base\boot.img" --donor-boot "D:\donor\boot.img" --out-type img

# LK 去警告
python porttool_cli.py lk patch --folder "D:\firmware" --patch-a --auto-backup

# OPPO/Realme/OnePlus 固件解密（自动 out/<时间戳>/，img 展开+转换分区镜像）
python porttool_cli.py decrypt --input "D:\firmware\CPHxxxx.ozip"
# 解密后直接输出卡刷包（不展开）
python porttool_cli.py decrypt --input "D:\firmware\CPHxxxx.ozip" --out-type zip

# 文件系统自查
python porttool_cli.py fscheck "out\20260926-14：15：32\system.img"

# 检查更新
python porttool_cli.py check-update --url "https://github.com/LJY-33684/mtk-garbage-porttool-master/raw/main/latest_version.txt"
```

## 13. 版本 / Version

- 本桥接接口随工具版本发布：版本号以 `python porttool_cli.py --version` 输出为准（格式 = 主版本 `x.y` + beta号 `z` + 三位 p号 `ppp`；沿革：`1.3.6.003` +4 模块→`1.3.6.007`，+2→`1.3.6.009`（mddb 文件替换类型对冲 + wmt_launcher ramdisk 注入），+3→`1.3.6.012`（配置加载与内嵌表同步 / 单实例跳转 / 启动脚本前置检测）；`1.3.6.012` → `1.3.7.001` 属功能增强：升 z 位、p 重置 001，包含补全 Linux/ARM64 解密环境（随包 OpenSSL/brotli、OPPO 解密核心对齐、临时目录统一 `tmp/oppo_decrypt/`、窗口左上角 LOGO 图标显示、日志框一键清空）与合并独立 OPPO 工具的高通 QC OFP 分支（尾部 `0x7CEF` 页索引 + 加密 XML 分派、6 组密钥、Sahara/Chained 长度特判、PK zip 型固定密码解压、结构兜底）；`1.3.7.016`、`1.3.7.019` 为内部迭代，未单独发版；`1.3.7.020` 是 `1.3.7.005` 之后首个公开发布版，累计 15 个修补模块（`1.3.7.016` 11 项 + `1.3.7.019` 3 项复验加固：自更新备份/回滚与更新包 SHA256、32 位架构拦截、OpenSSL 超时 + 本版 1 项自更新收尾：备份排除运行时目录、回滚保留 `out/`、`configs.json.bak`、可见重启窗口），详见 README 1.3.7.020 节；`1.3.7.026` 在 020 基础上修 6 个模块（底包大小打包 / 文件框焦点 / block bitmap 修复 / 生成流程接入 / 自查遍历修正 / global_flags 全局配置），p 号 020→026；`1.3.7.027` 在 026 基础上修 1 个模块（音量键修复），p 号 026→027；`1.3.7.028` 按反馈把 `fix_volume_key` 改为默认关闭，p 号 027→028；`1.3.7.030` 在 028 基础上修 2 个模块（ext4 位图位序修复 / 发布包 Unix 权限回归修复），p 号 028→030；`1.3.7.031` 在 030 基础上修 1 个模块（1KiB 块 ext4 位图 `s_first_data_block` 偏移修复），p 号 030→031；`1.3.7.032` 在 031 基础上修 1 个模块（自更新备份完整性标记），p 号 031→032；此后版本不再逐条记录于此，以 `--version` 输出为准）
- 版本号唯一入口：`porttool/core/utils.py` 的 `tool_version`（`--version`、日志、zip 内 ui_print 均跟随；`porttool/utils.py` 仅作旧版兼容转发）
- 随包开发自检脚本：`porttool/tests/test_legacy345.py` 仅保留在源码树用于 3.4.5 回归自检（37 项），不再打入发行 zip；手动执行 `python -m porttool.tests.test_legacy345`，不影响正常启动

## 14. 已知限制 / Known Limitations

- **移植条目区的触控板二指滑动不生效**（Windows 笔记本 Precision Touchpad 实测）。鼠标滚轮正常；日志输出区、更新弹窗的触控板滚动正常；仅「支持的移植条目」列表区域无法用触控板双指滑动，需改用鼠标滚轮或拖动右侧滚动条。
  - 原因：Windows Precision Touchpad 默认发送 `delta=1` 的超高精度滚轮消息，Tk 8.6 的 Win32 事件层未将其转换成 `<MouseWheel>` 投递给 Canvas / Checkbutton，`bind_all`、`bindtags`、焦点转移都收不到事件（实测无任何回调、无日志）。
  - 已尝试且无效：widget 级 `<MouseWheel>` 绑定、`bind_all` 全局兜底、`focus_force` 焦点转移、`bindtags` 前置拦截、1px Text 代理、Canvas 自绘条目、Text 文本行承载。
  - 未采用：Win32 低级鼠标钩子（`WH_MOUSE_LL`），会拦截/抢占鼠标，且存在 `CallNextHookEx` 参数溢出问题。
  - 影响范围：仅 GUI 交互体验，不影响移植/解密功能与 CLI。
  - Linux 环境备注：传统 X11 + libinput 映射为 `Button-4/5` 时可通过补绑解决；Wayland / XWayland 平滑滚动下同样不生效。
  - PyQt6 界面已改用 Qt `QScrollArea` / 原生控件实现滚动，不再使用 Tk Canvas 承接条目列表（触控板实测待用户确认）。

## 15. 图形界面（PyQt6，2.0.0.001 起）

> 本节只描述桌面界面；第 3~12 节的 CLI 接口、参数与退出码保持不变。

- **启动与回退**：`main.py`（`run.bat` / `run.sh`）优先加载 `porttool/ui/qt/` 的 PyQt6 界面；Linux 缺少 PyQt6 时回退 `porttool/ui/tk_ui.py` 旧界面，并保留单实例锁与配置目录降级提示。Windows `run.bat` 默认用内置 `pythonw.exe` 无控制台启动（双击后批处理窗口自动退出，不驻留终端），调试时可执行 `run.bat --console` 或设置环境变量 `MTK_PORTTOOL_CONSOLE=1` 保留控制台；无控制台启动时的异常会写入 `tmp/startup_error.log` 并弹窗提示。
- **主窗口**：左侧侧栏含「系统移植」「LK 去警告」「OPPO 解密」「设置」四个导航项（工作台 / 系统分组）。侧栏底部版本卡片显示版本与许可证；检测到新版本时，卡片右下方出现蓝色胶囊「安装更新」按钮（`InstallUpdateButton`，128×30，自绘液态玻璃渐变、悬停光晕与流光、240ms 出现动画）。点击后按钮依次显示「下载中 x%」→「校验中」→「安装中」，进行中文本左侧带旋转加载环并禁用重复点击；下载完成后独立校验 SHA256，期望值取自**实际下载源仓库** `latest_version.txt` 的 `update_sha256`（Gitee 下载比对 Gitee、GitHub 下载比对 GitHub；缺失或非 64 位 hex 直接报错），校验通过后直接启动替换程序并在约 450ms 后退出旧进程（侧栏入口不再弹确认框；设置页「下载并安装」仍保留确认框），校验失败删除更新包、弹错并恢复「安装更新」。侧栏为悬浮液态玻璃面板：渐变、静态极光色团、镜面高光、静态波纹与内外折射描边只在尺寸或主题变化时渲染并缓存为位图，选中胶囊同样缓存；切换页面时胶囊覆盖层以 200ms OutCubic 平滑滑到目标导航项，流光以 420ms OutCubic 沿切换方向单次扫过（非常驻动画，避免持续重绘拖慢响应），鼠标点击不绘制焦点方框，选中态只由玻璃胶囊表达；页面通过 `SlidingStackedWidget` 纵向滑动切换（270ms OutCubic，向下切换时旧页上移退出、新页从下方进入，向上反之）；启动时恢复上次所在页面（`last_page`）并保存。
- **主题与显示模式**：整窗统一使用一套浅色调色板或深色调色板（窗口背景、侧栏玻璃、卡片、输入框、日志面板、状态色同步切换，不再深浅混搭）；设置页「显示模式」提供「跟随系统 / 深色模式 / 浅色模式」，即时生效并持久化到 `theme_mode`（默认 `system`）；跟随系统时监听系统深浅色变化并即时刷新。更新说明与公告的 Markdown 渲染统一读取 `theme.md_palette()`（标题、行内代码、代码块、引用、分隔线、链接均随主题换色，深色模式无硬编码浅色底）；发行说明正文自带标题时不再重复追加应用侧「vX 更新说明」标题。
- **多语言界面（2.0.0.001 起）**：新增渲染层翻译（`porttool/translator.py` + `porttool/translations/*.json` 静态语言表），核心代码保持简体中文原文，界面文案、日志框与 CLI 输出在渲染层按当前语言查表翻译，未命中回退中文原文。支持简体中文、繁體中文、English、日本語、한국어、Русский、Tiếng Việt、Bahasa Indonesia、Português (Brasil)、Español、Deutsch、ไทย（以 `translations/*.json` 为准）。设置页「通用设置」卡片内「界面语言」下拉框：首项「跟随系统」（`language=auto`，默认，按系统语言识别；识别不了回退英文）其后为各语言自称；切换立即生效并持久化，方式为保存后重建主窗口（界面与后续日志按新语言渲染，当前会话日志不保留）；有任务运行中时禁止切换并提示。恢复默认设置会把语言重置为「跟随系统」。Linux 缺 PyQt6 的旧 Tk 回退界面不翻译；缺省简体中文时所有文案与旧版一致。
- **高 DPI 适配**：Qt6 路径由 `configure_high_dpi()` 在创建 `QApplication` 前显式声明 `PassThrough` 小数缩放策略；Windows 下 `QApplication` 创建时由 Qt 自动将进程设为 PerMonitorV2（实测 150% 缩放下 DPR=1.5，逻辑窗口 1250×830 抓图为 1875×1245）。Tk 回退路径仍保留 `_setup_high_dpi()` 显式设置；Qt 路径不要提前调用它，避免把 PerMonitorV2 降为 PerMonitor v1。
- **窗口自适应**：主窗口启动时调用 `fit_to_screen()`，按当前屏幕可用区域（预留边框与桌边空隙）收紧初始与最小尺寸：默认 1250×830 / 最小 1080×720；小逻辑屏自动下调（如 1080p@150% 可用 1280×680 → 窗口 1248×616、最小 1080×616；1024×728 → 992×664），保底 960×600 维持基本布局。窄窗口下设置页标题行自动换行（显示模式移到第二行右对齐），检查更新内容区改为可滚动，避免控件压缩变形。
- **液态玻璃调节控件**：`SegmentedControl`（分段选择）、`CheckRow`（条目勾选为拨动开关；`checkbox=True` 时为玻璃复选框，支持选中对勾 / 半选横线 / 未选三态）与日志筛选 `GlassFilterChip` 均为自绘液态玻璃外观，由 `pyqtProperty` 驱动过渡动画：分段选中块 220ms、开关滑块 190ms（三态中点）、筛选胶囊选中/悬停 180ms/140ms，选中时单次流光扫过，悬停高亮淡入淡出。
- **系统移植页**：方案下拉（过滤 LK/OPPO 伪方案，保留 Recovery / kernel-only 模式）、全选三态复选框（全选/半选/未选）与中文条目标签；移植条目列表按当前宽度与换行后的真实内容高度自适应固定容器高度，滚动到底部无大片空位且换行文字不被截断；全局打包大小开关随方案复位；`replace_gralloc` 与 `replace_hwcomposer` 单独勾选时给出一次提示；Recovery / kernel-only 模式强制 img 输出并给出提示，Recovery 隐藏 Magisk 区，切回普通方案时恢复用户原先选择的输出类型；Magisk 架构与 APK 路径选择；输出类型支持 zip 卡刷包 / img 镜像；后台线程调用 `portutils`，实时日志支持设备属性/警告/错误筛选；流程结束恢复按钮并可打开输出目录。运行日志支持 Markdown 分层渲染：`##` 标题、`-` 列表、`>` 引用、`**粗体**`、`` `行内代码` ``；警告黄色字、错误红色字、其它输出保持当前主题正文色。
- **LK 去警告页**：选择固件目录并检测 `lk.img` / `lk2.img`（含大小与 A/B 内容一致性提示），支持扫描、打补丁（补丁 A/B、自动备份、校验报告、原地覆盖）、校验与还原备份（还原前二次确认）。
- **OPPO 固件解密页**：识别 `ofp_qc_zip` / `ofp_qc` / `ofp_mtk` / `ozip` / `ops`，选择输出 img 或 zip（不适用格式提示并回退 img），输出到 `out/<时间戳>`，后台线程执行并发出运行状态用于页面/更新互斥。
- **设置页**：分段标签「检查更新 / 公告 / 关于」带滑动动画；标签行右侧为「显示模式」三选控件（跟随系统 / 深色模式 / 浅色模式）；窗口较窄时显示模式自动换到第二行右对齐，避免与标签分段重叠。
  - 检查更新：更新源「自动检测 / GitHub / Gitee」，支持手动检查、Markdown 更新说明展示、显示实际来源与自动检测说明；发现新版本显示「下载并安装 / 前往下载」，侧栏版本卡片同步出现「安装更新」按钮；下载带进度，下载与 SHA256 校验分为独立阶段（校验期望值使用下载源同仓库的 `update_sha256`，不跨仓库借用），设置页安装前确认，侧栏「安装更新」校验通过直接进入安装；安装时阻止与移植/解密任务并发；内容区可滚动，小高度窗口下卡片与控件不被压缩。
  - 公告：首次进入自动拉取 `notice.md`（自动检测优先 Gitee，失败回退 GitHub），支持刷新，失败时显示原因与占位提示。
  - 关于：版本/许可证/PyQt6 徽标、功能概览、GitHub/Gitee 仓库链接、配置文件路径与免责声明。
  - 恢复默认设置：位于「通用设置」卡片底部，点击弹出二次确认，确认后重置界面语言、更新源、启动自动检查、启动页与显示模式并刷新控件/整窗主题；不删除固件、输出目录或缓存。
- **设置存储**：设置由 `SettingsStore` 以 JSON 原子写入用户目录（路径见第 10 节），不写入程序目录，更新覆盖程序文件不影响已有设置；缺失/非法字段回退默认值，损坏 JSON 回退默认并记录 `load_error`，下次保存自动重写修复。
