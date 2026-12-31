# MTK Low-End Device ROM Porting Tool

> **Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> Current version: **2.0.0.002**

> **Repository:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Gitee mirror** (fallback for users in China): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## Table of Contents

- [Project Introduction](#project)
- [Credits](#credits)
- [Collaborating AI](#ai)
- [Features](#features)
- [Localization](#languages)
- [Supported Presets](#presets)
- [Porting Items](#items)
- [CLI Bridge Interface](#cli)
- [Environment Requirements](#env)
- [Usage Steps](#usage)
- [Core Porting Process](#process)
- [Notes](#notes)
- [FAQ](#faq)
- [Disclaimer](#disclaimer)
- [Software Screenshots](#screenshots)
- [Early Changes](#early-changes)
- [Recent Updates](#recent-updates)
- [Performance Reference](#performance)
  - [Real-Machine Test](#benchmark)
- [Improver's QQ/Email](#contact)
- [Related Chat Group](#group)


<a name="project"></a>
## Project Introduction

This is a ROM porting assistance tool specifically designed for MTK low-end chip series (such as MT65xx and MT67xx entry-level models). It simplifies the adaptation of boot/system images between the "base firmware (the official ROM of the current device)" and the "port source (target ROM)", automating file replacement, configuration synchronization, image repacking and other tedious steps to lower the technical barrier of ROM porting on low-end devices.

<a name="credits"></a>
## Credits

Thanks to [@affggh](https://github.com/affggh) for sharing the original files; this porting tool is an improvement based on the original tool.

Original author: [@affggh](https://github.com/affggh)

Originally forked from: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- Recovery-only porting is based on [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool)'s branch.
- The LK warning patch tool is integrated from [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch).
- OPPO firmware decryption is based on [@ColdWindScholar](https://github.com/ColdWindScholar/TIK)'s TIK implementation (bkerler MIT base; GPL-3.0 compatibility assessed and third-party notice included).
- Porting packages and on-device testing were provided by [@KoCleo](https://github.com/KoCleo) ([KoCleo resource site](https://kc.fuquan.moe/)).

<a name="ai"></a>
## Collaborating AI

The following AI assistants collaborated on the UI rebuild, feature development, translation and QA of this tool:

| Assistant | Company | Website |
|---|---|---|
| Doubao | ByteDance | https://www.doubao.com/ |
| DeepSeek | DeepSeek (Hangzhou DeepSeek Artificial Intelligence) | https://www.deepseek.com/ |
| GLM | Zhipu AI | https://www.zhipuai.cn/ |
| MiniMax | MiniMax | https://www.minimaxi.com/ |

The official icons are shown in "Settings → About → Authors & Contributors → Collaborating AI", and clicking an entry opens its website. Icons are from LobeHub Icons (MIT); see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party notices.

<a name="features"></a>
## Features

- **1. Multi-Source Support:**
- Donor source options: ZIP flashable package / separate boot.img + system.img
- Output type options: ZIP flashable package (only for ZIP donor source) / boot.img + system.img (for all donor sources)

- **2. Automated Porting:**
- Automatic boot image processing: kernel replacement, fstab partition table adaptation, SELinux permissive mode, ADB debugging enabled
- Automatic system image processing: driver file replacement, screen DPI and rotation (`ro.sf.hwrotation`) synchronization, device model/timezone/language synchronization
- Optional Magisk boot.img patching
- Automatically reads and prints base/donor information during porting (kernel version, Android version, chip platform, architecture, etc.)

- **3. Experience Optimization:**
- Prevents repeated clicks: the "One-Click Porting" button is disabled during execution to avoid multi-process/window conflicts
- Porting items support select-all / tri-state select-all (partial selection shows "-") and smooth wheel scrolling
- Structured logging clearly displays every operation step (e.g. unpacking boot.img, replacing kernel files) for easier troubleshooting
- Single-instance guard: only one instance is allowed per directory; relaunching can switch to the running instance or clear a stale state lock (auto-takeover after force-kill, no permanent lock)
- Timestamped output directories: porting/patching outputs are saved under `out/<timestamp>/` generated in real time at each run (e.g. `out/20260926-10：26：45/`); the "Open Output Directory" button at the bottom of each mode opens the latest output directory

- **4. Presets & Auto Mode:**
- 7 built-in presets: mt6572/mt6582/mt6592, G79 (mt6735/mt6737), mt6580/mt8321, mt8163 tablet, **mt6797 (Helio X20/X25)**, etc.
- **Unknown chip (auto mode)**: scans the base firmware and replaces hardware files (firmware/HAL/GPU/audio/WiFi/RIL, etc.) without touching system framework libraries
- **Kernel-only mode**: skips system processing and outputs only boot.img
- **Recovery-only mode**: standalone recovery.img porting flow, img output only (based on [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool))
- **LK warning patch** (works on most Android versions): removes Orange/Red warnings and the 5-second delay; supports scan/patch/verify/restore/auto-backup (integrated from [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch))
- **OPPO firmware decryption** (works on most Android versions): recognizes and decrypts official OFP / OZIP / OPS firmware; reuses output types (ZIP flashable from OZIP / img images expanded from partitions); auto-detects plaintext OZIP (realmeUI 1.0 packages disguised as .ozip); bundled openssl / brotli accelerators (based on [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK))

- **5. Filesystem Repair & Self-Check:**
- Symlink repair (converts `!<symlink>` markers lost during Windows unpacking back to real symlinks; raw/sparse supported)
- GDT_CSUM checksum recalculation (fixes "Structure needs cleaning" when flashing with TWRP)
- inode bitmap repair + automatic 5-item filesystem consistency self-check after packaging

- **6. Cache Optimization:**
- Base cache: base system unpack results are cached by MD5 (chunked calculation); when the MD5 matches and the directory exists, unpacking is skipped; optional "clear base directory after completion" checkbox

- **7. Update Check:**
- Settings → Check Update supports Auto / GitHub / Gitee sources: auto mode queries both repos and prefers Gitee when versions match, or the repo with the newer version
- Manual update check, rendered Markdown release notes, progress-bar download with SHA256 verification before installation (confirmation required; blocked while a task is running)
- When a new version is found, a blue "Install Update" capsule button appears in the sidebar version card: clicking it walks through "Downloading x%" → "Verifying" → "Installing", with a spinner at each stage; SHA256 is verified against `update_sha256` from the source repo (Gitee for Gitee downloads, GitHub for GitHub downloads), and a successful check enters installation automatically
- Silent update check on startup with an update prompt; Settings → Notice fetches the repository `notice.md`

- **8. Version Detection & Warnings:**
- Auto-detects base/donor Android versions (API); warns on Android 8.0+ (possible Treble/VNDK) and cross-major-version porting

- **9. New PyQt6 UI:**
- Left liquid-glass sidebar switches between Port / LK Patch / OPPO Decrypt / Settings with vertical page transitions (270ms); a cached glass highlight pill slides to the selected item in 200ms with a single sheen sweep (static glass cache, no permanent repaint loop); remembers the last page
- Unified light/dark window palette (no mixed dark sidebar with light content); Settings offers Follow System / Dark / Light display modes, applied instantly and persisted
- Settings includes Update / Notice / About; settings are saved to the user directory (survive program updates) with a confirmed "Restore Defaults" action
- Segmented controls, toggle switches and log filter chips use animated liquid-glass painting; the Port page "Select All" is a glass checkbox with checked/partial/unchecked states, and the item list sizes itself to its content so no large blank area appears at the bottom; Markdown release notes/notices follow the active theme (no white blocks in dark mode); logs render headings, lists, quotes, bold and inline code with yellow warnings and red errors
- High-DPI: the Qt6 path explicitly selects PassThrough fractional scaling before creating QApplication; Qt automatically enables PerMonitorV2 on Windows (verified DPR=1.5 at 150% scaling)
- Adaptive window sizing: initial and minimum sizes shrink to fit the current screen's available area (default 1250×830 / min 1080×720; 1080p@150% drops to 1248×616, floor 960×600); on narrow windows the Settings display-mode selector wraps to a second row and the Update pane scrolls instead of compressing controls
- Legacy Tk UI is kept as a Linux fallback when PyQt6 is unavailable; CLI interface is unchanged

- **10. Localization:**
- 12 interface, log, dialog and CLI languages: Simplified Chinese, Traditional Chinese, English, Japanese, Korean, Russian, Vietnamese, Indonesian, Brazilian Portuguese, Spanish, German and Thai
- Follows the system language by default and can be switched in "Settings → General Settings → Interface Language"; switching immediately rebuilds the window and is persisted
- CLI supports `--lang <CODE>` to select the output language and `--list-languages` to list all supported language codes

<a name="languages"></a>
## Localization

The tool ships with 12 interface and log languages. It follows the system language by default, or you can select one manually in "Settings → General Settings → Interface Language". Switching immediately rebuilds the main window while preserving the current page and window position; switching is blocked while a task is running. When `--lang` is omitted, the CLI keeps Simplified Chinese output compatible with previous calls.

| Language | Code | README |
|---|---|---|
| Simplified Chinese | `zh-CN` | [README.md](README.md) |
| Traditional Chinese | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
| English | `en` | [README-en.md](README-en.md) |
| Japanese | `ja` | [README-ja.md](README-ja.md) |
| Korean | `ko` | [README-ko.md](README-ko.md) |
| Russian | `ru` | [README-ru.md](README-ru.md) |
| Vietnamese | `vi` | [README-vi.md](README-vi.md) |
| Indonesian | `id` | [README-id.md](README-id.md) |
| Brazilian Portuguese | `pt-BR` | [README-pt-BR.md](README-pt-BR.md) |
| Spanish | `es` | [README-es.md](README-es.md) |
| German | `de` | [README-de.md](README-de.md) |
| Thai | `th` | [README-th.md](README-th.md) |

- `--lang <CODE>`: top-level optional argument, position-independent, accepts common language aliases; unknown languages fall back to Simplified Chinese with a localized notice.
- `--list-languages`: prints the 12 canonical language codes, one per line, then exits.
- Remote release notes and the `notice.md` announcement are displayed as stored in the repository and are not automatically translated.

<a name="presets"></a>
## Supported Presets

Built-in presets (11 entries in the UI chip-type dropdown):

| Preset | Description |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | Classic legacy platform (Android 4.x–7.x entry devices; broadly compatible, also tested with 3.10.35 kernels) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | 3.4.5 generation without SELinux (MT6572/82/92; kernel Binder patch + cmdline disabled + module order/fstab alignment) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | Common entry-device preset (including barcode/scanner devices) |
| `mt6580/mt8321 (universal, Android 5.1-7.1.2)` | Universal entry platform |
| `mt8163/mt8127/mt8167 (tablet, Android 5.1-7.1.2)` | Educational tablet preset |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | Deca-core high-end entry platform (with dual-architecture drivers) |
| `Unknown chip (auto, same platform)` | Auto mode: scans the base firmware and identifies hardware from the config table without touching system framework libraries |
| `LK warning patch (most Android versions, Orange/Red + 5s delay)` | Standalone feature: LK warning patch (scan/patch/verify/restore/auto-backup) |
| `OPPO firmware decryption (OFP/OZIP/OPS, most Android versions)` | Standalone feature: OPPO official firmware decryption (OFP/OZIP/OPS; ZIP flashable / img output) |
| `Recovery-only porting (recovery output)` | Ports recovery.img only (standalone flow, img output only) |
| `Kernel-only porting (boot output)` | Ports boot.img only, skipping system processing |

<a name="items"></a>
## Porting Items

Selectable items under each preset (the UI supports select-all / tri-state select-all, showing "-" for partial selection), grouped by function:

**System & Boot:**

| Item | Description |
|---|---|
| Replace kernel | Replace the base kernel with the donor kernel |
| fstab mount table | Adapt the partition mount table |
| init startup scripts | Replace platform init scripts (some presets) |
| SELinux permissive mode | Disable SELinux enforcing (improves boot success) |
| Enable ADB debugging | Set ro.secure=0 / ro.debuggable=1 / adb |
| Generate flashing script | Generate updater-script for ZIP output |
| Custom update-binary | Use the bundled update-binary |

**Hardware Drivers:**

| Item | Description |
|---|---|
| Audio HAL (high risk) | Replace audio.primary, etc.; easily incompatible across vendors, off by default |
| Audio engine/effects config | Sound libraries and configuration files |
| TFA smart amplifier | Amplifier driver (related to silent speaker issues) |
| Bluetooth vendor libraries | Bluetooth HAL/libraries |
| Camera HAL/libraries | camera HAL |
| Hardware firmware | Various hardware firmware files |
| GPS HAL | gps HAL |
| Display composition HAL (gralloc) | Replace together with hwcomposer |
| Display composition HAL (hwcomposer) | Replace together with gralloc |
| GPU Mali driver | Mali graphics driver |
| mddb sensor calibration | Sensor coordinate data |
| Key layout mtk-kpd | Key mapping layout |
| Volume key fix | Map key2/key4 in Generic.kl to VOLUME_DOWN/VOLUME_UP (for legacy MTK volume keys; off by default) |
| Power HAL | power HAL |
| Baseband RIL | Cellular baseband HAL |
| Sensors HAL | sensors |
| Thermal config .tp | Base `system/etc/.tp` and `vendor/etc/.tp` thermal tables (enabled by default to prevent `thermal_manager` boot crashes from higher thermal zones) |
| Vibrator HAL | vibrator |
| Wi-Fi | Wi-Fi related files |
| Boot logo | Boot logo image |
| Auto-detect same-platform hardware | Auto mode: scan and replace accurately from the config table |

**Device Info:**

| Item | Description |
|---|---|
| Sync device model | Device model (build.prop) |
| Sync platform/chip info | Platform/chip information |
| Sync timezone | Timezone setting |
| Sync locale | Language/region setting |
| Sync screen DPI / rotation | Screen density and panel orientation (`ro.sf.hwrotation`), preventing display/touch mismatch on rotated panels |
| China network/time servers | Wi-Fi connectivity probe + China NTP servers |
| Storage fix (boot side) | Fix external storage mounting (6572/6582/6592 presets only; enabled by default) |
| Storage fix (system side) | Fallback: replace sdcard/vold when the boot-side fix fails (6572/6582/6592 presets only; off by default) |
| Single-SIM config | Single SIM configuration |
| Dual-SIM config | Dual SIM configuration |

<a name="cli"></a>
## CLI Bridge Interface

The tool includes a pure CLI bridge entry `porttool_cli.py` (in the same directory as main.py) so UI shells on other platforms (**Java / C / C++ / Rust**, etc.) can reuse its capabilities: parameters in (preset, paths, item toggles, output type), logs and results out via stdout (optional `--log-file`), exit codes **0=success / 1=argument/validation error / 2=execution failure**.

- Subcommands: `port` (normal / kernel-only / recovery-only, img or zip output), `lk` (LK warning patch: scan/patch/verify/restore), `fscheck` (filesystem self-check), `decrypt` (OPPO firmware decryption: OFP/OZIP/OPS), `check-update`; top-level queries: `--chipsets` / `--items` / `--version`
- Localization and queries: `--lang <CODE>` sets the output language, and `--list-languages` lists all supported language codes; omitting `--lang` keeps Simplified Chinese output.

Full interface specification: [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md) in the same directory (also shipped inside the release zip asset, so the spec is available even if you only download the release).

<a name="env"></a>
## Environment Requirements

- **Windows package is self-contained**: `bin/win/python315/` bundles Python 3.15.3 embeddable, PyQt6 6.12.2 (Qt 6.12.1, QtWidgets/Svg/Network runtime subset) and Tcl/Tk 9.0 (legacy UI fallback); double-click `run.bat` to launch without installing Python. It starts via `pythonw.exe` with no persistent console window (use `run.bat --console` to keep the console for debugging).
- **Linux / source runs**: Python 3.10 or higher; the default UI requires PyQt6 (`pip install PyQt6`), and falls back to the Tk UI with tkinter when PyQt6 is missing.

<a name="usage"></a>
## Usage Steps

- **1. Prepare Files:**
- Base firmware: the current device's boot.img + system.img (extracted from the official ROM)
- Port source: the target ROM's ZIP flashable package or boot.img + system.img

- **2. Start the Tool:**
- Download or clone the project locally
- Open a terminal in the project directory and run:
  ```bash
  python main.py
  ```
  or double-click `run.bat`.

- **3. Configure Porting:**
- Select the chip type (must match the base firmware chip)
- Check the required porting items (the tool loads the preset's default items; select-all supported)
- Select the output type: ZIP flashable package / img images
- (Optional) Check "Patch Magisk", select the Magisk APK, and choose the architecture (e.g. arm64)

- **4. Execute Porting:**
- Click "One-Click Porting" and select in the dialog:
- The base firmware's boot.img and system.img
- The port source's ZIP flashable package or boot.img + system.img
- Wait for completion; output files are saved under the `out` directory

<a name="process"></a>
## Core Porting Process

The tool automatically executes the following steps:

- Extract/copy port source files to a temporary directory
- Unpack the base and port source boot.img, print kernel info from both sides, replace the kernel/partition table, and configure SELinux/ADB
- Repack boot.img
- Unpack the base and port source system.img, print system info from both sides, replace drivers and synchronize device configuration
- Package the output (ZIP flashable package or img images)
- Clean up temporary files (base cache is kept by default; optional cleanup after completion)
- Kernel-only mode: executes only steps 1–3 and outputs boot.img, skipping system processing

<a name="notes"></a>
## Notes

- **1. Compatibility Prerequisites:**
- The base firmware and port source must share the same chip architecture, and preferably the same platform/chip family (e.g. both MT6739 or MT6737) for driver compatibility
- The base and port source system partition sizes should be close to avoid image generation failures

- **2. Version Limits:**
- This tool targets legacy devices on Android 7.1.2 and below (no VNDK); for Android 8.0+ (with VNDK/Treble), flashing GSI is recommended
- The tool warns when base/port source Android major versions differ by ≥3; HAL interfaces may be incompatible

- **3. Risk Warning:**
- Flashing carries risks; back up device data in advance
- Use only on test devices. Do not use for commercial or illegal purposes

- **4. Other Notes:**
- ZIP flashable output only supports a ZIP flashable package as the port source
- Make sure the base boot has encryption/signature verification removed; this tool does not handle that

<a name="faq"></a>
## FAQ

- **Q:** After clicking "One-Click Porting", the button turns gray and nothing else happens?
- **A:** This is the anti-repeat mechanism. The tool is processing in the background; check progress in the log output.

- **Q:** ADB debugging doesn't take effect?
- **A:** The tool prioritizes modifying `ro.debuggable` and related settings in `system/build.prop`; if it still doesn't work, check that file manually.

- **Q:** Image generation failed?
- **A:** Check that the tools under `bin` match the current system platform (e.g. `win/x86_64` on Windows).

- **Q:** Stuck at the first boot screen or no speaker sound after porting?
- **A:** Usually caused by driver incompatibility when the base and port source are not from the same platform. Confirm they are the same chip family and prefer auto mode or a matching preset; for audio issues, check whether audio drivers/parameters were replaced from the base firmware.

<a name="disclaimer"></a>
## Disclaimer

This tool is intended only for technical learning and exchange regarding ROM porting. Do not use it for infringing on others' intellectual property rights or violating device manufacturer agreements. The developer bears no responsibility for device damage, data loss, or other issues arising from the use of this tool.

<a name="screenshots"></a>
## Software Screenshots

New PyQt6 interface (2.0.0.002):

<img width="1250" alt="System porting" src="screenshots/port.png" />
<img width="1250" alt="LK warning removal" src="screenshots/lk.png" />
<img width="1250" alt="OPPO firmware decryption" src="screenshots/oppo.png" />
<img width="1250" alt="Settings · Check for updates" src="screenshots/settings_update.png" />
<img width="1250" alt="Settings · Notice" src="screenshots/settings_notice.png" />
<img width="1250" alt="Settings · About" src="screenshots/settings_about.png" />
<img width="1250" alt="Settings · Feedback" src="screenshots/settings_feedback.png" />
<img width="1250" alt="Dark mode · System porting" src="screenshots/port_dark.png" />
<img width="1250" alt="Dark mode · Check for updates" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="Sidebar · Install update button" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## Early Changes

- Fixed errors caused by non-UTF-8 characters when processing the build.prop file
- Added the function to port separate system and boot images into img images
- Optimized the description of the output logs
- Fixed the issue where the tool failed to automatically delete temporary files and leaked the base folder upon error
- Fixed the issue where repeated clicks on the "One-Click Porting" button would open multiple windows
- Fatal bugs fixed, including lost symlinks, GDT_CSUM checksums, inode bitmap, and bootimg module globals not being reset (root cause of boot loops); hardware driver configs fully adapted to modern MTK devices (vendor partition)

<a name="recent-updates"></a>
## Recent Updates

- **2.0.0.002** (UI rebuilt with PyQt6 + parallel ZIP/ext4)
  - **Update installer**: fixed the auto-updater hanging on Windows 11. Users on `2.0.0.001` and earlier must download and replace the files manually instead of using the in-app update button; if the installer is already stuck, restart your computer. Auto-update works normally after upgrading to `2.0.0.002`.
  - **Performance**: multi-threaded ZIP and ext4 unpacking/repacking; outputs, entry order, CRC and permission attributes match the single-threaded version.
  - **ZIP I/O**: `ziputil.decompress` unpacks entries in parallel (each worker has its own `ZipFile` handle, up to 4 threads by default); `ziputil.compress` computes CRC and deflate data in parallel and writes entries in original order from the main thread (up to 8 threads by default). Path-traversal validation, localized corrupt-archive errors, partial-output cleanup, symlink marker round-tripping and temp-file cleanup are preserved.
  - **ext4 extraction**: `Extractor` reads/writes files ≥1 MiB in parallel (one image handle per worker, 2 threads by default); small files, metadata and symlinks keep their original order; output matches the single-threaded version byte for byte.
  - **Compatibility fixes**: fixed `ziputil.compress` crashing on Python 3.10–3.12 in the parallel path because `ZipInfo` uses private `_compresslevel`; UTF-8 filename flags are set according to whether names are ASCII in both parallel and sequential paths; directory symlink entries are preserved; non-root Linux extraction rewrites directory permissions after children are written, avoiding `PermissionError` on read-only directories such as 0555.
  - **Benchmarks**: on the Spotpear IoT cat-eye SP-S200 stock `system.img` and donor material, repeated interleaved runs gave median speedups of about 1.46× for ext4 extraction (2.21s → 1.52s), 2.16× for multi-entry ZIP extraction (3.02s → 1.40s), and 1.64× for ZIP packing (11.94s → 7.28s); a single large ZIP entry (such as the 686MB `system.new.dat` in the donor) is limited by single-entry serial handling and stays nearly unchanged (about 2.03s).
  - **New UI**: the main UI uses PyQt6 with a liquid-glass sidebar for System Porting / LK Warning Removal / OPPO Firmware Decryption / Settings. The glass background and selected pill are cached as static bitmaps (no permanent animation); clicking navigation slides the pill overlay to the target in 200ms with a single sheen sweep, without drawing a focus rectangle; pages slide vertically in the sidebar direction (270ms), with smooth hover/selection/card/segmented animations; the last page is remembered.
  - **Unified themes & display mode**: window background, sidebar glass, cards, inputs, log panel and status colors share one light or dark palette (no dark sidebar paired with light content); Settings adds Display Mode: Follow System / Dark / Light, applied instantly and persisted.
  - **Dedicated pages**: LK Warning Removal and OPPO Firmware Decryption are split from the preset dropdown into standalone pages; System Porting keeps the preset dropdown (filtering LK/OPPO pseudo-presets), tri-state select-all, Chinese item names, Magisk and output type; kernel-only/recovery-only force img output, and returning to a normal preset restores the previous output type.
  - **Settings center**: Check Update (Auto / GitHub / Gitee; Gitee preferred on equal versions, otherwise the newer side), Notice (fetches repository `notice.md`), About (version, feature overview, repo links, config path). When an update is available, an "Install Update" capsule appears in the sidebar version card: "Downloading x%" → "Verifying" → "Installing" with a spinner; SHA256 is verified against `update_sha256` from the download source repo (Gitee or GitHub), and installation starts automatically after verification.
  - **Collaborating AI section**: the "Settings → About → Authors & Contributors" dialog adds a "Collaborating AI" section listing Doubao (ByteDance), DeepSeek, GLM (Zhipu AI) and MiniMax; circular icons use the bundled official model marks, company names are shown below the names, and clicking an entry or pressing Enter/Space opens its website; icons come from LobeHub Icons (MIT), with third-party notices updated.
  - **Localization**: added a render-layer translator (`porttool/translator.py` + `porttool/translations/*.json` static tables; core code stays in Simplified Chinese), translating UI text, log panel and CLI output dynamically. Supports Simplified Chinese, Traditional Chinese, English, Japanese, Korean, Russian, Vietnamese, Indonesian, Brazilian Portuguese, Spanish, German and Thai. Settings → General Settings adds an Interface Language dropdown (first item "Follow System", selected by default and resolved from the system locale); switching rebuilds the main window immediately and persists. CLI adds optional `--lang <CODE>` (position-independent; omitting it keeps byte-identical Simplified Chinese output; unknown languages fall back to Simplified Chinese with a notice) and `--list-languages` (lists the 12 supported language codes). `--magisk-apk` no longer implies `--patch-magisk` (only prints a hint when the latter is absent).
  - **Misc**: the Doubao avatar in Collaborating AI uses the official consumer app icon; README Recent Updates keeps only the latest 5 versions, with older entries moved to [UPDATE_HISTORY.md](UPDATE_HISTORY.md).
  - **Persisted settings**: settings are atomically written to a JSON file in the user directory (Windows `%APPDATA%\MTKPortTool\settings.json`; Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` or `~/.config/mtk-porttool/settings.json`), unaffected by program directory updates. "Restore Defaults" requires confirmation and resets only interface language, update source, startup auto-check, startup page and display mode.
  - **Runtime**: Windows bundles Python 3.15.3 + PyQt6 6.12.2 and runs without installing Python; `run.bat` starts via `pythonw.exe` without a persistent console (`run.bat --console` keeps the debug console); Linux falls back to the legacy Tk UI when PyQt6 is missing; CLI interface and arguments stay compatible.
- **1.3.7.068** (p-series fixes: LK backup ownership hardening, camera group for 6582, standalone libcameracustom option)
  - **LK warning patch (#49, #50)**: backup/patch outputs write `.meta.json` ownership metadata; Verify/Restore only use backups and outputs belonging to the current image, rejecting and skipping same-name backups from other images; output directories are keyed by firmware directory `out/<date-time>-<6-char fingerprint>/`, with duplicate backup names saved as `_2`, `_3`…; disabling Patch A no longer false-alarms on disassembly mismatch.
  - **Ownership hardening (#53, #54)**: ownership checks now compare content MD5 so old backups are not claimed after swapping the image at the same path; in-place overwrite/re-patching claims old backups across directories regardless of auto-backup or session and records the post-patch MD5 (deduplicated list); when the original image backup is missing, patched images are no longer mistaken for original backups; read-only verify/restore does not create an empty `out/` directory.
  - **Conversion errors in UI (#52)**: `system.new.dat` conversion failure reasons (bad manifest, unsupported command, empty manifest, etc.) are shown in the UI log, partial outputs are cleaned up, and CLI exit codes are unchanged.
  - **Camera options**: both 6582 presets (kernel-3.4.67, kernel-3.4.5) gain 14 `replace.camera` items; a new `replace_cameracustom` (`libcameracustom.so`) single-file option fixes green-tinted cameras in testing and is included in 5 camera presets; `etc/camera` data is not included.
  - **Wording & docs**: the audio HAL option now reads "try this item first if speaker/recording is silent"; `TASK_UI_SHELL.md` syncs camera items, LK output and ownership conventions.
  - **Validation**: 49+42+64 new/regression checks passed (`test_53_fix.py` / `test_54_fix.py` / `test_round.py`); `compileall` passed; `porttool_cli.py --version` reports `1.3.7.068`.
  - **Versioning**: 063 + 5 patched modules (`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / config items) → `1.3.7.068`.
- **1.3.7.063** (cumulative fixes: safer image repair, self-update confirmation flow, three workflow fixes)
  - **Image repair (#39)**: `fixmoto` operates only on a copy and returns the original unchanged when no signature matches or the offset is out of range, instead of deleting/truncating the user's base firmware; when matched, it writes from the offset to the end of the file (the old implementation wrote only 15,360 bytes, making the output un-unpackable); failures fall back to the original image and clean up temporary outputs.
  - **Self-update (#40, #43-2, #45)**: after download verification a confirmation dialog appears; only choosing Yes launches the replacement script and exits, and the script waits for the old process to actually exit before overwriting; choosing No or launch failure cleans up the update zip and extracted directory; if the old backup directory cannot be removed cleanly, force-clean it first, then use a timestamped directory name if still needed.
  - **Display & others (#44, #42, #43, #41)**: fixed 9 format specifiers so capacities/progress again show `27.1 MB` and `512.0/2048.0 MB`; large images copy in 4 MB chunks (peak memory ~8.3 MB for 256 MB); `oppo_metadata` uses explicit UTF-8 decoding, brotli stream integrity checks and tolerant encoding detection; manual version comes from `--version`; removed duplicate definitions, unused variables/imports and 190 placeholder-less f-string prefixes.
  - **Workflow fixes (#46)**: non-boot images print only one Chinese line; the Linux replace script checks zombie state (Z) instead of waiting ~60 seconds; brotli extraction uses a `.part` temp file plus atomic replace.
  - **Validation**: 27/27 targeted checks and 23/23 regressions; full `py_compile` and `pyflakes` clean; `porttool_cli.py --version` reports `1.3.7.063`.
  - **Versioning**: 045 + 18 patched modules (10 in 055 + 4 in 059 + 4 in 063) → `1.3.7.063`.
- **1.3.7.045** (bare-print blank line regression fix)
  - **Problem**: after the #36 fix, two bare `print(file=...)` calls (the `ui.py:840` [OPPO Decryption] separator and the `utils.py:3150` [Start Porting] separator) stopped working. A bare `print` writes only a newline, indistinguishable at the `write` level from the trailing newline of a text `print`, so the "drop line terminator" logic removed it and section headings lost one leading blank line.
  - **Approach**: follow the "express intent at the source, never guess at the receiver" rule and change both calls to `print('', file=...)`; `LogLabel` logic is unchanged and the #36-verified behavior remains. Bare `print` in `porttool_cli.py:227/264` goes through `TeeLog` whose `write` has no `end` parameter, so it is unaffected and left unchanged.
  - **Validation**: #36/#38 regressions 14/14 (added AST scan for "no bare print on GUI side" and checks that the two calls are `print('')`); logic regression 31/31; real Tk smoke 18/18; `porttool_cli.py --version` reports `1.3.7.045`.
  - **Versioning**: 043 + 2 patched modules (`ui.py` / `utils.py`) → `1.3.7.045`.
- **1.3.7.043** (log blank-line fix & release zip compression regression)
  - **Problem**: ① `print()` writes twice (body then line terminator), while `LogLabel.write` unconditionally appended `end='\n'`, resulting in double newlines and a blank line after every log line in the All view; `symlink_fix.py` / `utils.py` calls like `write(x + '\n')` got an extra newline too. ② Refreshing the release zip recompressed unchanged entries as well, making the 042 package 723,616 bytes larger than 040 (88 entries such as `openssl`, `brotli`, `cygwin1.dll`, `libeay32.dll` grew).
  - **Approach**: ① queue `(text, end)` pairs and let the main thread process them in order: no extra `end` when the text already ends with a newline; when the text is exactly `\n` and the previous chunk ended with a newline, treat it as a `print` line terminator and drop it. Deliberate blank lines (`print('')`) are preserved, as are leading blank lines from `print('\n…')` and multi-line tracebacks; filtered views are unaffected. ② Refresh scripts copy already-compressed data for unchanged entries (preferring old archive data with the same CRC) and recompress only changed files (zlib level 9).
  - **Validation**: logic regression 31/31; real Tk smoke 18/18; #36 blank-line regression 11/11; release zip 160 entries / 28,427,006 bytes (724,373 smaller than 042 and 757 smaller than 040), 157 entries reused 040 compressed data, 1 reused current archive data, 2 recompressed (`ui.py` / `utils.py`); per-entry verification of CRC, uncompressed size, compression method, timestamp, internal/external attributes and `create_system`; real WSL `unzip -t` passed; permissions 146×644 + 14×755.
  - **Versioning**: 042 + 1 patched module (`ui.py`) → `1.3.7.043`.

> Older release notes have been moved to [UPDATE_HISTORY.md](UPDATE_HISTORY.md), which keeps the full history.

<a name="performance"></a>
## Performance Reference

> Baseline estimate: base system 2.8GB + port source system 0.94GB, full porting (boot+system), img output.
> Estimation model: total time ≈ base size (GB) × 1.5s + port source size (GB) × 1.2s + ~5s fixed overhead, further adjusted by single-core CPU performance and disk write speed.

| Tier | Example CPU | Disk | Estimated time | Main bottleneck |
|---|---|---|---|---|
| High-end | i7-13650HX / i9 HX (8+ cores, P-core 4.5GHz+) | Gen4 NVMe | ~15s | None |
| Upper-mid | i5-12/13th gen / R5 3rd–5th gen (6 cores) | Gen3 NVMe | ~30–45s | Write speed ~1.5GB/s ceiling |
| Mid | i5-8/10th gen / R5 3rd gen (4 cores) | SATA SSD | 1–1.5 min | Single-core + SSD write ~450MB/s |
| Entry | Celeron / older Pentium (dual-core) | SATA SSD | 2–3 min | Single-core |
| Low-end | Dual-core 2GHz class | HDD 7200rpm | 5–10 min | HDD ~100MB/s |
| Floor | Old dual-core + HDD + 5GB+ image | HDD | 15–30 min | HDD nearly saturated |

**Impact of image size** (same machine):

| Base size | High-end | Mid | Low-end |
|---|---|---|---|
| ~1 GB (entry ROM) | ~8s | ~40s | 2–4 min |
| ~3 GB | ~15s | 1–1.5 min | 5–10 min |
| ~6 GB (large ROM) | ~25s | 2–3 min | 10–20 min |

**Notes:**
- Disk > CPU: larger images are more disk-bound; HDD → SATA SSD usually gives a 4–6× speedup.
- ~5s fixed overhead (boot flow/startup/cleanup), dominant for small images.
- The pipeline is serial; multi-core is mostly unused, single-core speed is key.
- ZIP output adds img2sdat diffing compared with img (~+10–20%).

<a name="benchmark"></a>
### Real-Machine Test

Measured on 2026-09-26 (base: unbranded szj 2.8GB + port source: barcode terminal bq 0.94GB; preset mt6572/mt6582/mt6592 kernel-3.4.67; full img output):

| Item | Value |
|---|---|
| Machine | THUNDEROBOT R16 laptop |
| CPU | Intel Core i7-13650HX (14 cores / 20 threads, up to 4.9GHz) |
| RAM | 16GB DDR5 4800MHz |
| Disk | Crucial P3 Plus 1TB NVMe (Gen4) |
| OS | Windows 11 Pro |
| Unpack (base + donor 3.7GB) | 4.2s |
| system porting (driver replacement + build.prop) | 5.9s |
| Pack (make_ext4fs 2.79GB + symlink repair + consistency check) | 2.5s |
| **Total** | **14.8s** |

<a name="contact"></a>
## Improver's QQ/Email

3368436451@qq.com

<a name="group"></a>
## Related Chat Group

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
