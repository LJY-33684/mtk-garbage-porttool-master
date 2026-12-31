# MTK 低階機 ROM 移植工具

> **語言 / Language**：[简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> 目前版本：**2.0.0.002**

> **儲存庫位址：**
> - **GitHub**：https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Gitee 鏡像**（中國大陸備用）：https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## 目錄

- [專案介紹](#project)
- [致謝](#credits)
- [協作 AI](#ai)
- [功能特點](#features)
- [多語言支援](#languages)
- [支援方案](#presets)
- [移植項目](#items)
- [CLI 橋接介面](#cli)
- [環境需求](#env)
- [使用步驟](#usage)
- [移植核心流程](#process)
- [注意事項](#notes)
- [常見問題](#faq)
- [免責聲明](#disclaimer)
- [軟體截圖](#screenshots)
- [早期變更](#early-changes)
- [近期更新](#recent-updates)
- [效能參考](#performance)
  - [實機測試](#benchmark)
- [改進者 QQ／信箱](#contact)
- [相關群組](#group)


<a name="project"></a>
## 專案介紹

本工具針對 **MTK 低階晶片系列（如 MT65xx、MT67xx 入門款）** 提供 ROM 移植輔助，簡化「底包（目前裝置的官方 ROM）」與「移植來源（目標 ROM）」之間 boot/system 映像的適配流程，自動完成檔案替換、設定同步、映像重新打包等繁瑣步驟，降低低階機 ROM 移植的技術門檻。

<a name="credits"></a>
## 致謝

感謝 [@affggh](https://github.com/affggh) 分享原始檔案；本移植工具是以原工具為基礎改進而來。

原作者：[@affggh](https://github.com/affggh)

本工具最早源自：[ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- 僅移植 Recovery 的流程參考 [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool) 的分支實作。
- LK 警告移除工具整合自 [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch)。
- OPPO 韌體解密參考 [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) 的 TIK 實作（基於 bkerler MIT 授權，已完成 GPL-3.0 相容性評估並登錄第三方聲明）。
- 移植包資源與實機測試協助：[@KoCleo](https://github.com/KoCleo)（[KoCleo 資源站](https://kc.fuquan.moe/)）。

<a name="ai"></a>
## 協作 AI

本工具在介面重構、功能開發、翻譯與品質檢查期間，與以下 AI 助手協作：

| 助手 | 所屬公司 | 官網 |
|---|---|---|
| 豆包 | 字節跳動 | https://www.doubao.com/ |
| DeepSeek | 深度求索 | https://www.deepseek.com/ |
| GLM | 智譜 | https://www.zhipuai.cn/ |
| MiniMax | 稀宇科技 | https://www.minimaxi.com/ |

可於「設定 → 關於 → 作者與貢獻者 → 協作 AI」檢視官方圖示，點擊即可前往官網。圖示取自 LobeHub Icons（MIT），第三方聲明見 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

<a name="features"></a>
## 功能特點

- **1. 多種來源支援：**
- 移植來源可選：ZIP 刷機包／獨立的 boot.img + system.img
- 輸出類型可選：ZIP 刷機包（僅支援 ZIP 來源）／boot.img + system.img（支援所有來源）

- **2. 自動化移植：**
- 自動處理 boot 映像：替換核心、調整 fstab 分區表、開啟 SELinux 寬容模式、開啟 ADB 偵錯
- 自動處理 system 映像：替換驅動檔案、同步螢幕 DPI 與旋轉方向（`ro.sf.hwrotation`）、同步裝置型號／時區／語言
- 支援 Magisk boot.img 修補（選用）
- 移植時自動讀取並顯示底包／移植來源資訊（核心版本、Android 版本、晶片平台、系統架構等）

- **3. 體驗最佳化：**
- 避免重複點擊：「一鍵移植」按鈕執行期間自動停用，防止多行程／多視窗衝突
- 移植項目支援全選／三態全選（部分選取顯示「-」），清單捲動流暢
- 結構化日誌：清楚顯示每一步操作（例如「解包 boot.img」「替換核心檔案」），便於排查
- 單一實例保護：同一目錄僅允許執行一個實例；再次啟動可切換到正在執行的視窗，或清除殘留狀態鎖（強制結束後自動接手，不會一直卡在鎖定狀態）
- 帶時間戳記的輸出目錄：移植／修補結果統一儲存於 `out/<時間戳記>/`（每次按下開始時依當下時間產生，例如 `out/20260926-10：26：45/`），各方案底部「開啟輸出目錄」按鈕可一鍵跳轉

- **4. 多種方案與自動辨識：**
- 內建 7 套預設方案：mt6572/mt6582/mt6592、G79（mt6735/mt6737）、mt6580/mt8321、mt8163 平板、**mt6797（Helio X20/X25）** 等
- **未列晶片（同平台自動辨識）**：自動掃描底包並替換硬體檔案（firmware／HAL／GPU／音訊／WiFi／RIL 等），不更動系統框架函式庫
- **僅移植核心（只輸出 boot）**：略過 system 處理，僅輸出 boot.img
- **僅移植 Recovery（只輸出 recovery）**：獨立的 recovery.img 移植流程，僅支援 img 輸出（參考 [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool)）
- **LK 警告移除（相容大多數 Android 版本）**：移除 Orange/Red 警告與 5 秒延遲；支援掃描／修補／驗證／還原／自動備份（整合自 [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)）
- **OPPO 韌體解密（相容大多數 Android 版本）**：支援官方 OFP／OZIP／OPS 三種格式的辨識與解密；沿用輸出類型（ZIP 刷機包直接取出 OZIP／img 映像展開為分區映像）；自動辨識明文 OZIP（realmeUI 1.0 舊版包偽裝成 .ozip）；內建 openssl／brotli 加速元件（參考 [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK)）

- **5. 檔案系統修復與自查：**
- 符號連結修復（Windows 解包後遺失的 `!<symlink>` 標記還原為真正的符號連結，支援 raw／sparse）
- GDT_CSUM 校驗和重算（修正 TWRP 刷入時出現的「Structure needs cleaning」）
- inode bitmap 修復，以及打包後自動執行 5 項檔案系統一致性自查

- **6. 快取最佳化：**
- base 快取：底包 system 解包結果依 MD5（分塊計算）快取；MD5 相同且目錄存在時略過重複解包；可勾選「完成後清除 base 目錄」

- **7. 更新檢查：**
- 設定頁「檢查更新」支援「自動偵測／GitHub／Gitee」更新來源：自動偵測會同時查詢兩端版本，版本相同時預設使用 Gitee，某一端版本較新時使用較新的一端
- 手動檢查更新、顯示 Markdown 更新說明、以進度條下載並校驗 SHA256 後安裝（安裝前需二次確認，任務執行期間禁止更新）
- 發現新版本時，側欄底部版本卡片會出現藍色「安裝更新」膠囊按鈕：點擊後依序顯示「下載中 x%」→「校驗中」→「安裝中」，各階段旁有旋轉載入動畫；SHA256 使用下載來源儲存庫提供的 `update_sha256`（Gitee 下載用 Gitee、GitHub 下載用 GitHub），校驗通過後自動進入安裝
- 啟動時靜默檢查更新，發現新版本自動顯示更新視窗；設定頁「公告」會抓取儲存庫的 `notice.md`

- **8. 版本偵測與警告：**
- 自動偵測底包／移植來源的 Android 版本（API），Android 8.0+（可能啟用 Treble/VNDK）與跨大版本移植會提出警告

- **9. 全新 PyQt6 介面：**
- 左側液態玻璃側欄切換「系統移植／LK 警告移除／OPPO 解密／設定」，頁面依側欄方向縱向滑動切換（270ms）；選取膠囊覆蓋層以 200ms 滑動至對應導覽項目，切換時流光單次掃過（靜態玻璃快取，無常駐重繪）；記住上次所在頁面
- 視窗全面統一淺色／深色主題，不再深淺混搭；設定頁「顯示模式」支援跟隨系統／深色模式／淺色模式，即時生效並持久化
- 設定頁包含檢查更新、公告、關於；設定自動儲存在使用者目錄（更新覆蓋程式目錄也不會遺失），並提供需二次確認的「還原預設設定」
- 分段選擇器、項目核取開關與日誌篩選膠囊統一為液態玻璃自繪控制項，具備滑動／懸停／流光過渡動畫；系統移植頁「全選」為玻璃核取方塊並維持全選／半選／未選三態，項目清單依內容高度自動調整，捲動到底部不再出現大片空白；更新說明與公告 Markdown 配色隨深淺主題切換，深色模式不再出現白底；執行日誌支援標題、清單、引用、粗體、行內程式碼分層呈現（警告黃色、錯誤紅色）
- 高 DPI 適配：Qt6 路徑在建立 QApplication 前明確宣告 PassThrough 小數縮放，Windows 下由 Qt 自動啟用 PerMonitorV2（150% 縮放實測 DPR=1.5）
- 視窗自適應：啟動時依目前螢幕可用區域縮小初始與最小視窗尺寸（預設 1250×830／最小 1080×720，1080p@150% 自動降至 1248×616，保底 960×600）；窄視窗下設定頁顯示模式會自動換行、檢查更新區可捲動，不會壓縮控制項
- 舊版 Tk 介面保留為 Linux 缺少 PyQt6 時的回退方案，CLI 介面維持不變

- **10. 多語言支援：**
- 介面、日誌、對話方塊與 CLI 支援簡體中文、繁體中文、English、日本語、한국어、Русский、Tiếng Việt、Bahasa Indonesia、Português (Brasil)、Español、Deutsch、ไทย 共 12 種語言
- 預設跟隨系統語言，可在「設定 → 一般設定 → 介面語言」手動切換；切換後立即重建視窗並持久化
- CLI 支援 `--lang <CODE>` 指定輸出語言，`--list-languages` 列出所有支援的語言代碼

<a name="languages"></a>
## 多語言支援

工具內建 12 種介面與日誌語言，預設跟隨系統語言，也可在「設定 → 一般設定 → 介面語言」手動指定。切換語言後主要視窗會立即重建，並保留目前頁面與視窗位置；任務執行期間會阻止切換。CLI 不傳 `--lang` 時維持簡體中文輸出，相容舊版呼叫方式。

| 語言 | 代碼 | README |
|---|---|---|
| 簡體中文 | `zh-CN` | [README.md](README.md) |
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

- `--lang <CODE>`：頂層可選參數，位置不拘，支援常見語言別名；未知語言會回退為簡體中文，並以目前語言提示。
- `--list-languages`：逐行輸出 12 個標準語言代碼後結束。
- 遠端儲存庫的更新說明與 `notice.md` 公告依原文顯示，不隨介面語言自動翻譯。

<a name="presets"></a>
## 支援方案

工具內建以下預設方案（於介面「晶片類型」下拉選單選擇，共 11 套）：

| 方案 | 說明 |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | 經典舊平台（Android 4.x～7.x 入門機；通用性較高，實測相容 3.10.35 核心） |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | 3.4.5 無 SELinux 世代（MT6572/82/92，核心 Binder 修補 + cmdline disabled + 模組順序／fstab 對齊） |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | 常見入門機方案（含條碼槍／掃描裝置） |
| `mt6580/mt8321 (通用, Android 5.1-7.1.2)` | 通用入門平台 |
| `mt8163/mt8127/mt8167 (平板, Android 5.1-7.1.2)` | 學習平板方案 |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | 十核高階入門（含雙架構驅動） |
| `未列晶片 (同平台自動辨識)` | auto 模式：自動掃描底包並依設定表精準辨識硬體，不更動系統框架函式庫 |
| `LK 警告移除 (相容大多數 Android 版本, 去 Orange/Red 警告 + 5s 延遲)` | 獨立功能：LK 警告移除修補（掃描／修補／驗證／還原／自動備份） |
| `OPPO 韌體解密 (OFP/OZIP/OPS, 相容大多數 Android 版本)` | 獨立功能：OPPO 官方韌體解密（OFP/OZIP/OPS，ZIP 刷機包／img 映像輸出） |
| `僅移植 Recovery (只輸出 recovery)` | 僅移植 recovery.img（獨立流程，僅支援 img 輸出） |
| `僅移植核心 (只輸出 boot)` | 僅移植 boot.img，略過 system 處理 |

<a name="items"></a>
## 移植項目

每個方案下可勾選的移植項目（介面支援全選／三態全選，部分選取顯示「-」），依功能分組：

**系統與啟動：**

| 項目 | 說明 |
|---|---|
| 替換核心 kernel | 以移植來源核心取代底包核心 |
| fstab 掛載表 | 適配分區掛載表 |
| init 啟動腳本 | 替換平台 init 腳本（部分方案） |
| SELinux 寬容模式 | 關閉 SELinux 強制模式（提高開機成功率） |
| 開啟 ADB 偵錯 | 設定 `ro.secure=0`／`ro.debuggable=1`／adb |
| 產生刷機腳本 | 輸出 ZIP 時產生 updater-script |
| 自訂 update-binary | 使用內建的 update-binary |

**硬體驅動：**

| 項目 | 說明 |
|---|---|
| 音訊驅動 HAL（高風險） | 替換 audio.primary 等；跨廠商極易不相容，預設不勾選 |
| 音訊引擎／音效設定 | 音效函式庫與設定檔 |
| TFA 智慧擴音 | 擴音驅動（與外放無聲相關） |
| 藍牙 vendor 函式庫 | 藍牙 HAL／函式庫 |
| 相機 HAL／函式庫 | camera HAL |
| 硬體韌體 firmware | 各類硬體韌體檔案 |
| GPS HAL | gps HAL |
| 顯示合成 HAL（gralloc） | 需與 hwcomposer 成套替換 |
| 顯示合成 HAL（hwcomposer） | 需與 gralloc 成套替換 |
| GPU Mali 驅動 | Mali 圖形驅動 |
| mddb 感測器座標 | 感測器座標資料 |
| 按鍵配置 mtk-kpd | 按鍵對應配置 |
| 音量鍵修復 | 將 Generic.kl 的 key2/key4 對應為 VOLUME_DOWN/VOLUME_UP（MTK 舊裝置音量鍵修復，預設關閉，視需要勾選） |
| 電源 HAL | power HAL |
| 基頻 RIL | 通訊基頻 HAL |
| 感測器 HAL | sensors |
| 溫控設定 .tp | 底包 `system/etc/.tp`、`vendor/etc/.tp` 熱表（預設勾選，防止 `thermal_manager` 註冊高版本溫區造成開機崩潰） |
| 震動 HAL | vibrator |
| WiFi | WiFi 相關檔案 |
| 開機畫面 logo | 開機 logo 畫面 |
| 自動辨識同平台硬體 | auto 模式：依設定表精準掃描替換 |

**裝置資訊：**

| 項目 | 說明 |
|---|---|
| 同步裝置型號 | 裝置型號（build.prop） |
| 同步平台／晶片資訊 | 平台／晶片資訊 |
| 同步時區 | 時區設定 |
| 同步語言地區 | 語言／地區設定 |
| 同步螢幕 DPI／旋轉方向 | 螢幕密度與面板安裝方向（`ro.sf.hwrotation`），避免旋轉式螢幕顯示方向與觸控錯位 |
| 中國境內網路／時間伺服器 | WiFi 連線偵測 + 中國 NTP 節點 |
| 儲存修復·boot 端 | 修復外接儲存掛載（僅 6572/6582/6592 方案，預設勾選） |
| 儲存修復·system 端 | 備援：boot 端修復失效時替換 sdcard/vold（僅 6572/6582/6592 方案，預設不勾選） |
| 單 SIM 設定 | 單 SIM 卡設定 |
| 雙 SIM 設定 | 雙 SIM 卡設定 |

<a name="cli"></a>
## CLI 橋接介面

工具內建純命令列橋接入口 `porttool_cli.py`（與 main.py 同目錄），供 **Java／C／C++／Rust** 等其他平台的 UI 外殼重複使用本工具功能：參數傳入（方案、路徑、項目開關、輸出類型），日誌與結果經 stdout 輸出（可選 `--log-file` 儲存），退出碼約定 **0=成功／1=參數或驗證錯誤／2=執行失敗**。

- 子命令：`port`（移植，一般／kernel-only／recovery-only，img 或 zip 輸出）、`lk`（LK 警告移除：scan/patch/verify/restore）、`fscheck`（檔案系統自查）、`decrypt`（OPPO 韌體解密：OFP/OZIP/OPS）、`check-update`；頂層查詢：`--chipsets`／`--items`／`--version`
- 多語言與查詢：`--lang <CODE>` 指定輸出語言，`--list-languages` 列出所有支援的語言代碼；不傳 `--lang` 時維持簡體中文輸出。

完整介面規格見同目錄 [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md)（該手冊同時隨發行版 ZIP 資產散布，僅下載發行版也能查看介面規格）。

<a name="env"></a>
## 環境需求

- **Windows 發行包免安裝執行**：`bin/win/python315/` 已內建 Python 3.15.3 embeddable、PyQt6 6.12.2（Qt 6.12.1，保留 QtWidgets/Svg/Network 執行元件）與 Tcl/Tk 9.0（舊介面回退），直接雙擊 `run.bat` 即可啟動，無需另外安裝 Python；預設以 `pythonw.exe` 無主控台執行，終端機視窗不會停留（需要查看主控台輸出時執行 `run.bat --console`）。
- **Linux／原始碼執行**：Python 3.10 以上版本；預設介面需 PyQt6（`pip install PyQt6`），缺少 PyQt6 時自動回退 Tk 介面，需自備 tkinter 函式庫。

<a name="usage"></a>
## 使用步驟

- **1. 準備檔案：**
- 底包：目前裝置的 boot.img + system.img（從官方 ROM 擷取）
- 移植來源：目標 ROM 的 ZIP 刷機包，或 boot.img + system.img

- **2. 啟動工具：**
- 下載或複製專案到本機
- 開啟終端機，進入專案目錄後執行：
  ```bash
  python main.py
  ```
  或直接雙擊 `run.bat`。

- **3. 設定移植：**
- 選擇晶片類型（需與底包晶片相符）
- 勾選需要的移植項目（工具會自動載入對應晶片的預設項目，支援全選）
- 選擇輸出類型：ZIP 刷機包／img 映像
- （選用）勾選「修補 Magisk」，選擇 Magisk APK 並指定架構（例如 arm64）

- **4. 執行移植：**
- 點擊「一鍵移植」，於對話方塊中選擇：
- 底包的 boot.img 與 system.img
- 移植來源的 ZIP 刷機包，或 boot.img + system.img
- 等待流程完成，輸出檔案會儲存在 `out` 目錄下

<a name="process"></a>
## 移植核心流程

工具會自動執行以下步驟：

- 解壓縮／複製移植來源檔案到暫存目錄
- 解包底包與移植來源的 boot.img，顯示雙方核心資訊，自動替換核心／分區表，設定 SELinux／ADB
- 重新打包 boot.img
- 解包底包與移植來源的 system.img，顯示雙方系統資訊，自動替換驅動、同步裝置設定
- 打包輸出（ZIP 刷機包或 img 映像）
- 清理暫存檔案（base 快取預設保留，可勾選完成後清除）
- 僅移植核心（kernel-only）模式：只執行第 1～3 步並輸出 boot.img，略過 system 處理。

<a name="notes"></a>
## 注意事項

- **1. 相容性前提：**
- 底包與移植來源的晶片架構必須一致，且建議為同平台／同晶片系列（例如皆為 MT6739、MT6737），驅動才相容
- 底包與移植來源的 system 分區大小建議接近，避免映像產生失敗

- **2. 版本限制：**
- 本工具面向 Android 7.1.2 及以下（無 VNDK）的舊裝置；Android 8.0+（含 VNDK/Treble）建議直接刷 GSI
- 底包與移植來源 Android 大版本相差 ≥3 時工具會警告，HAL 介面可能不相容

- **3. 風險提醒：**
- 刷機有風險，請提前備份裝置資料
- 僅在測試裝置上使用，請勿用於商業或非法用途

- **4. 其他說明：**
- 輸出 ZIP 刷機包時，僅支援以 ZIP 刷機包作為移植來源
- 請確保底包 boot 已移除加密／簽章驗證，本工具不負責移除驗證

<a name="faq"></a>
## 常見問題

- **Q：** 點擊「一鍵移植」後按鈕變灰，沒有其他反應？
- **A：** 這是防止重複執行的機制，工具正在背景處理流程，可透過「日誌輸出」查看進度。

- **Q：** ADB 偵錯沒有生效？
- **A：** 工具會優先修改 `system/build.prop` 中的 `ro.debuggable` 等設定，若未生效可手動檢查該檔案。

- **Q：** 映像產生失敗？
- **A：** 檢查 `bin` 目錄下的工具是否與目前系統平台相符（例如 Windows 對應 `win/x86_64`）。

- **Q：** 移植後卡在開機第一屏或外放無聲？
- **A：** 多為底包與移植來源非同平台導致驅動不相容。請確認兩者為同晶片系列，並優先使用 auto 模式或相符方案；音訊異常可檢查音訊驅動／參數是否隨底包替換。

<a name="disclaimer"></a>
## 免責聲明

本工具僅供 ROM 移植技術學習與交流，請勿用於侵害他人智慧財產權或違反裝置廠商協議的行為。因使用本工具造成的裝置損壞、資料遺失等問題，開發者不承擔任何責任。

<a name="screenshots"></a>
## 軟體截圖

全新 PyQt6 介面（2.0.0.002）：

<img width="1250" alt="系統移植" src="screenshots/port.png" />
<img width="1250" alt="LK 警告移除" src="screenshots/lk.png" />
<img width="1250" alt="OPPO 解密" src="screenshots/oppo.png" />
<img width="1250" alt="設定 · 檢查更新" src="screenshots/settings_update.png" />
<img width="1250" alt="設定 · 公告" src="screenshots/settings_notice.png" />
<img width="1250" alt="設定 · 關於" src="screenshots/settings_about.png" />
<img width="1250" alt="設定 · 意見與回饋" src="screenshots/settings_feedback.png" />
<img width="1250" alt="深色模式 · 系統移植" src="screenshots/port_dark.png" />
<img width="1250" alt="深色模式 · 檢查更新" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="側欄 · 安裝更新按鈕" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## 早期變更

- 修正處理 build.prop 檔案時遇到非 UTF-8 字元導致報錯的問題
- 新增將獨立 system 與 boot 映像移植為 img 映像的功能
- 改善輸出日誌的描述
- 修正工具在報錯時無法自動刪除暫存檔案以及漏刪 base 資料夾的問題
- 修正重複點擊「一鍵移植」按鈕會開啟多個視窗的問題
- 修正符號連結遺失／GDT_CSUM 校驗和／inode bitmap／bootimg 全域變數未重設（卡開機根本原因）等嚴重錯誤；硬體驅動設定全面適配現代 MTK 裝置（vendor 分區）

<a name="recent-updates"></a>
## 近期更新

- **2.0.0.002**（介面重構：PyQt6 + 效能最佳化）
  - **更新安裝器**：修復 Windows 11 下自動更新安裝器卡死的問題；`2.0.0.001` 及更早版本請手動下載並手動替換，不要在舊版內點擊更新；若安裝器已卡死，請重新啟動電腦。升級到 `2.0.0.002` 後自動更新恢復正常。
  - **效能最佳化**：ZIP 與 ext4 解包／打包多執行緒加速；解包產物、項目順序、CRC 與權限屬性與單執行緒版本一致。
  - **ZIP 解壓縮／打包**：`ziputil.decompress` 依項目多執行緒解壓縮（每個執行緒擁有獨立 `ZipFile` 控制代碼，預設最多 4 執行緒）；`ziputil.compress` 平行計算 CRC 與 deflate 資料，並由主執行緒依原順序寫入封包（預設最多 8 執行緒）。路徑穿越檢查、損壞封包的中文錯誤訊息與半成品清理、符號連結標記往返、暫存檔案清理皆保持一致。
  - **ext4 解包**：`Extractor` 對不小於 1 MiB 的大檔案平行讀取寫出（每個執行緒獨立映像控制代碼，預設 2 執行緒），小檔案、中繼資料與符號連結仍依原順序處理；解包產物與單執行緒版本逐位元組一致。
  - **相容性修正**：修正 Python 3.10–3.12 下 `ziputil.compress` 平行分支因 `ZipInfo` 使用私有 `_compresslevel` 而崩潰；平行／順序打包依檔名是否為 ASCII 寫入 UTF-8 標記位元；保留指向目錄的符號連結項目；Linux 非 root 解包改為子項目寫完後統一回寫目錄權限，避免 0555 等唯讀目錄觸發 `PermissionError`。
  - **實測**：在斑點貓物聯網貓眼 SP-S200 原廠 `system.img` 與移植來源素材上，多輪交替實測中位提速：ext4 解包約 1.46×（2.21s → 1.52s）、多檔案 ZIP 解壓縮約 2.16×（3.02s → 1.40s）、ZIP 打包約 1.64×（11.94s → 7.28s）；單一大項目 ZIP（如移植來源內 686MB `system.new.dat`）受限於單項目序列處理，解壓縮耗時基本不變（約 2.03s）。
  - **全新介面**：主介面改用 PyQt6，左側液態玻璃側欄「系統移植／LK 警告移除／OPPO 解密／設定」，玻璃底圖與選取膠囊快取為靜態點陣圖（無常駐動畫），點擊導覽時膠囊覆蓋層以 200ms 滑動至對應位置並單次掃過流光，不再疊畫焦點方框；頁面依側欄方向縱向滑動切換（270ms），導覽懸停／選取、卡片與分段控制項動畫細緻；記住上次所在頁面。
  - **統一主題與顯示模式**：整個視窗統一淺色或深色調色（視窗背景、側欄玻璃、卡片、輸入框、日誌面板與狀態色同步），不再深色側欄搭配淺色內容；設定頁新增「顯示模式」：跟隨系統／深色模式／淺色模式，即時切換並持久化。
  - **獨立頁面**：LK 警告移除與 OPPO 解密從方案下拉選單拆為獨立頁面；系統移植頁保留方案下拉（過濾 LK/OPPO 虛擬方案）、三態全選、中文項目、Magisk 與輸出類型；僅核心／Recovery 模式強制 img 輸出，切回一般方案時恢復原輸出類型。
  - **設定中心**：檢查更新（自動偵測／GitHub／Gitee；版本相同預設 Gitee，某一端較新時使用較新的一端）、公告（抓取儲存庫 `notice.md`）、關於（版本、功能概覽、儲存庫連結、設定路徑）。發現新版本時側欄版本卡片出現「安裝更新」膠囊按鈕：依序顯示「下載中 x%」→「校驗中」→「安裝中」，附旋轉載入動畫；SHA256 依下載來源儲存庫（Gitee 或 GitHub）提供的 `update_sha256` 校驗，通過後自動進入安裝。
  - **協作 AI 欄目**：「設定 → 關於 → 作者與貢獻者」對話方塊新增「協作 AI」欄目，列出豆包（字節跳動）、DeepSeek（深度求索）、GLM（智譜）、MiniMax（稀宇科技）；左側使用隨包內建的官方模型標識圓形頭像，名稱下方以公司名小字標註，點擊項目或按 Enter／空白鍵可開啟官網；標識取自 LobeHub Icons（MIT），已同步第三方聲明。
  - **多語言**：新增渲染層翻譯（`porttool/translator.py` + `porttool/translations/*.json` 靜態語言表，核心程式碼維持簡體中文原文），介面文案、日誌框與 CLI 輸出依目前語言查表翻譯，支援簡體中文、繁體中文、English、日本語、한국어、Русский、Tiếng Việt、Bahasa Indonesia、Português (Brasil)、Español、Deutsch、ไทย；設定頁「一般設定」新增「介面語言」下拉（首項「跟隨系統」為預設，依系統語言辨識），切換後立即重建主視窗並持久化；CLI 新增可選 `--lang <CODE>`（位置不拘，不傳時維持簡體中文、輸出與舊版逐字一致；未知語言回退簡體並提示）和 `--list-languages`（列出 12 個支援的語言代碼）；`--magisk-apk` 不再隱含 `--patch-magisk`（未指定時僅顯示提示）。
  - **其他**：「協作 AI」欄目豆包頭像換為 C 端官方虛擬形象（官方 App 圖示）；README「近期更新」僅保留最近 5 個版本，更早記錄移至 [UPDATE_HISTORY.md](UPDATE_HISTORY.md)。
  - **設定持久化**：設定以原子寫入方式儲存於使用者目錄 JSON（Windows `%APPDATA%\MTKPortTool\settings.json`；Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` 或 `~/.config/mtk-porttool/settings.json`），更新覆蓋程式目錄不影響既有設定；「還原預設設定」需二次確認，只重設介面語言、更新來源、啟動時自動檢查、啟動頁與顯示模式。
  - **執行環境**：Windows 內建 Python 3.15.3 + PyQt6 6.12.2，免安裝直接執行；`run.bat` 預設以 `pythonw.exe` 無主控台啟動（`run.bat --console` 保留除錯主控台）；Linux 缺少 PyQt6 時自動回退舊版 Tk 介面；CLI 介面與參數維持不變。
- **1.3.7.068**（p 系列修補：LK 備份歸屬強化 + 6582 相機群組 + libcameracustom 單選項）
  - **LK 警告移除（#49、#50）**：備份／修補產物寫入 `.meta.json` 歸屬中繼資料；「驗證」「還原」僅使用屬於目前映像的備份與產物，別家同名備份會被拒絕並略過；輸出目錄依韌體目錄區分 `out/<日期-時間>-<6 位目錄指紋>/`，同名備份另存 `_2`、`_3`…；關閉「修補 A」不再誤報反組譯不符。
  - **歸屬驗證強化（#53、#54）**：歸屬判定增加內容 MD5 比對，同路徑更換映像後舊備份不再被認領；原地覆寫／再次修補無論是否開啟自動備份、跨工作階段都會跨目錄認領舊備份並補記修補後 MD5（清單去重）；找不到原映像備份時不再把已修補映像當成原映像備份；唯讀驗證／還原不建立空 `out/` 目錄。
  - **轉換錯誤顯示於介面（#52）**：`system.new.dat` 轉換失敗原因（清單格式錯誤、不支援的命令、空清單等）顯示於介面日誌，清理半成品，CLI 退出碼不變。
  - **相機選項**：6582 兩方案（kernel-3.4.67、kernel-3.4.5）補上 `replace.camera` 14 項；新增 `replace_cameracustom`（`libcameracustom.so`）單檔案選項，實測相機偏綠只換該函式庫即可，已收錄於 5 個含相機方案；不含 `etc/camera` 資料。
  - **文案與手冊**：音訊 HAL 選項改為「裝置外放／錄音無聲可優先嘗試此項目」；`TASK_UI_SHELL.md` 同步相機項目、LK 輸出與歸屬約定。
  - **驗證**：本版新增／回歸 49+42+64 項全數通過（`test_53_fix.py`／`test_54_fix.py`／`test_round.py`）；`compileall` 通過；`porttool_cli.py --version` 輸出 `1.3.7.068`。
  - **版本號**：063 + 5 個修補模組（`LKPatch.py`／`sdat2img.py`／`utils.py`／`ui.py`／設定項目）→ `1.3.7.068`。
- **1.3.7.063**（累積修補：映像修復安全 + 自行更新確認流程 + 三處流程小修）
  - **映像修復（#39）**：`fixmoto` 只在副本上操作，沒有有效特徵或偏移超出範圍時原樣傳回，不再刪除或截斷使用者的底包；命中特徵時從偏移處完整寫到檔案結尾（舊實作只寫 15,360 位元組，產物無法解包）；失敗時回退原映像並清理暫存產物。
  - **自行更新（#40、#43-2、#45）**：下載校驗完成後先顯示確認對話方塊，選「是」才啟動替換腳本並結束，腳本等待舊行程真正結束後再覆蓋；選「否」或啟動失敗時清理更新包與解壓目錄；舊備份目錄刪不乾淨時先強制清理，仍不行就改用帶時間戳記的新目錄名稱。
  - **顯示與其他（#44、#42、#43、#41）**：修正 9 處格式說明符，容量與進度恢復 `27.1 MB`、`512.0/2048.0 MB` 的顯示；大映像改為 4 MB 分塊複製（256 MB 複製記憶體峰值約 8.3 MB）；`oppo_metadata` 明確以 UTF-8 解碼、brotli 串流完整性校驗與探測編碼容錯；手冊版本號以 `--version` 為準；清理重複定義、未使用的變數與匯入、190 處無佔位符 f-string 前綴。
  - **流程小修（#46）**：非啟動映像只提示一行中文；Linux 替換腳本依殭屍狀態（Z）判定，不再空等約 60 秒；brotli 解壓縮改為 `.part` 暫存檔 + 原子替換。
  - **驗證**：本版專項 27/27、回歸 23/23；全量 `py_compile` 與 `pyflakes` 乾淨；`porttool_cli.py --version` 輸出 `1.3.7.063`。
  - **版本號**：045 + 18 個修補模組（055 的 10 + 059 的 4 + 063 的 4）→ `1.3.7.063`。
- **1.3.7.045**（孤立 print 空行回歸修復）
  - **問題**：#36 修復後，兩處不帶參數的 `print(file=...)`（`ui.py:840`【OPPO 解密】分隔、`utils.py:3150`【開始移植】分隔）不再生效——孤立 `print` 只寫一個換行，與帶文字 `print` 結尾寫入的換行在 `write` 層面完全相同，被「丟棄行結束符」邏輯誤刪，分段標題前少一個空行。
  - **方案**：依「意圖寫在來源處、接收端不做猜測」原則，將兩處改為 `print('', file=...)`；`LogLabel` 邏輯一行未動，#36 已驗證的行為保持不變。`porttool_cli.py:227/264` 的孤立 `print` 走 `TeeLog`（其 `write` 沒有 `end` 參數），不受影響，未修改。
  - **驗證**：#36/#38 回歸 14/14（新增「GUI 側無孤立 print」AST 掃描與「兩處已改為 `print('')`」兩項）；邏輯回歸 31/31；真實 Tk 冒煙 18/18；`porttool_cli.py --version` 輸出 `1.3.7.045`。
  - **版本號**：043 + 2 個修補模組（`ui.py`／`utils.py`）→ `1.3.7.045`。
- **1.3.7.043**（日誌框空行修復 + 發行包壓縮率回退修復）
  - **問題**：① `print()` 會分兩次 `write`（正文一次、行結束符一次），而 `LogLabel.write` 每次都無條件補 `end='\n'`，行結束符被補成兩個換行，「全部」檢視每條日誌後多出空行；`symlink_fix.py`／`utils.py` 裡自帶 `\n` 的 `write(x + '\n')` 同樣被多補一個。② 重新整理發行 ZIP 時把未變動項目也重新壓縮，042 包比 040 包大 723,616 位元組（`openssl`／`brotli`／`cygwin1.dll`／`libeay32.dll` 等 88 個項目變大）。
  - **方案**：① 佇列改存 `(正文, end)` 二元組，由主執行緒依入隊順序統一處理——正文自帶換行時不再補 `end`；正文恰為 `\n` 且上一塊已以換行結尾時判定為 `print` 的行結束符並丟棄。刻意列印的空行（`print('')`）仍保留一條，`print('\n…')` 的前置空行與多行 traceback 結構不變，篩選檢視不受影響。② 更新腳本改為未變動項目原樣複製已壓縮資料（優先取 CRC 相同的舊包壓縮資料），只重新壓縮變動的檔案（zlib level 9）。
  - **驗證**：邏輯回歸 31/31；真實 Tk 冒煙 18/18；#36 空行回歸 11/11；發行 ZIP 160 條／28,427,006 位元組（比 042 小 724,373 位元組，比 040 還小 757 位元組），157 條沿用 040 壓縮資料、1 條沿用目前包、2 條重新壓縮（`ui.py`／`utils.py`）；逐條校驗 CRC／原始大小／壓縮方式／時間戳記／內外部屬性／`create_system`，WSL 真實解壓 `unzip -t` 無錯誤，權限 146×644 + 14×755。
  - **版本號**：042 + 1 個修補模組（`ui.py`）→ `1.3.7.043`。

> 更早版本的更新記錄已移至 [UPDATE_HISTORY.md](UPDATE_HISTORY.md)（保存全部歷史版本）。

<a name="performance"></a>
## 效能參考

> 估算基準：底包 system 2.8GB + 移植來源 system 0.94GB，全量移植（boot+system），img 映像輸出。
> 估算模型：總時長 ≈ 底包大小(GB)×1.5s + 移植來源大小(GB)×1.2s + 固定開銷約 5s，再依 CPU 單核效能與磁碟寫入速度調整。

| 等級 | CPU 範例 | 磁碟類型 | 預估時間 | 主要瓶頸 |
|---|---|---|---|---|
| 高階 | i7-13650HX / i9 HX（8 核以上，P 核 4.5GHz+） | Gen4 NVMe | ～15s | 無瓶頸 |
| 中高階 | i5-12/13 代 / R5-5 代（6 核） | Gen3 NVMe | ～30～45s | 寫入速度 ～1.5GB/s 上限 |
| 中階 | i5-8/10 代 / R5-3 代（4 核） | SATA SSD | 1～1.5 分鐘 | 單核 + SSD 寫入 ～450MB/s |
| 入門 | Celeron／舊 Pentium（雙核） | SATA SSD | 2～3 分鐘 | 單核 |
| 低階 | 雙核 2GHz 等級 | 機械硬碟 7200rpm | 5～10 分鐘 | 機械硬碟 ～100MB/s |
| 下限 | 舊雙核 + 機械硬碟 + 5GB+ 映像 | 機械硬碟 | 15～30 分鐘 | 機械硬碟幾乎滿載 |

**映像大小影響**（同一台機器）：

| 底包大小 | 高階 | 中階 | 低階 |
|---|---|---|---|
| ～1 GB（入門機 ROM） | ～8s | ～40s | 2～4 分鐘 |
| ～3 GB | ～15s | 1～1.5 分鐘 | 5～10 分鐘 |
| ～6 GB（大型 ROM） | ～25s | 2～3 分鐘 | 10～20 分鐘 |

**規律：**
- 磁碟 > CPU：映像越大磁碟佔比越高，機械硬碟換 SATA SSD 通常可提速 4～6 倍
- 固定開銷約 5s（boot 流程／啟動／清理），小映像時佔比較高
- 流程為序列執行，多核幾乎用不上，單核速度才是關鍵
- 輸出 ZIP 刷機包比 img 多一段 img2sdat 差分計算（約 +10～20%）

<a name="benchmark"></a>
### 實機測試

2026-09-26 實測（底包：白牌機 szj 2.8GB + 移植來源：條碼槍 bq 0.94GB，方案 mt6572/mt6582/mt6592 kernel-3.4.67，全量 img 輸出）：

| 項目 | 數值 |
|---|---|
| 機器 | THUNDEROBOT R16 雷神筆記型電腦 |
| CPU | Intel Core i7-13650HX（14 核 20 執行緒，最高 4.9GHz） |
| 記憶體 | 16GB DDR5 4800MHz |
| 硬碟 | Crucial P3 Plus 1TB NVMe（Gen4） |
| 作業系統 | Windows 11 專業版 |
| 解包（底包 + 移植來源 3.7GB） | 4.2s |
| system 移植（驅動替換 + build.prop） | 5.9s |
| 打包（make_ext4fs 2.79GB + 符號連結修復 + 一致性自查） | 2.5s |
| **總時長** | **14.8s** |

<a name="contact"></a>
## 改進者 QQ／信箱

3368436451@qq.com

<a name="group"></a>
## 相關群組

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
