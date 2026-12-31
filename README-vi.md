# Công cụ port ROM cho thiết bị MTK phổ thông

> **Ngôn ngữ / Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> Phiên bản hiện tại: **2.0.0.002**

> **Kho mã nguồn:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Bản sao Gitee** (dự phòng tại Trung Quốc): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## Mục lục

- [Giới thiệu dự án](#project)
- [Lời cảm ơn](#credits)
- [AI cộng tác](#ai)
- [Tính năng](#features)
- [Hỗ trợ đa ngôn ngữ](#languages)
- [Preset hỗ trợ](#presets)
- [Các mục port](#items)
- [Giao diện cầu nối CLI](#cli)
- [Yêu cầu môi trường](#env)
- [Các bước sử dụng](#usage)
- [Quy trình port cơ bản](#process)
- [Lưu ý](#notes)
- [Câu hỏi thường gặp](#faq)
- [Miễn trừ trách nhiệm](#disclaimer)
- [Ảnh chụp màn hình](#screenshots)
- [Thay đổi ban đầu](#early-changes)
- [Cập nhật gần đây](#recent-updates)
- [Tham khảo hiệu năng](#performance)
  - [Kiểm thử thực tế](#benchmark)
- [QQ/Email người cải tiến](#contact)
- [Nhóm trao đổi](#group)


<a name="project"></a>
## Giới thiệu dự án

Đây là công cụ hỗ trợ port ROM dành cho **các dòng chip MTK phổ thông (như MT65xx, MT67xx bản giá rẻ)**, nhằm đơn giản hóa việc thích ứng ảnh boot/system giữa "firmware gốc (ROM chính hãng của thiết bị hiện tại)" và "nguồn port (ROM đích)". Công cụ tự động thay file, đồng bộ cấu hình, đóng gói lại ảnh và các bước thủ công khác, giúp hạ thấp rào cản kỹ thuật khi port ROM trên máy phổ thông.

<a name="credits"></a>
## Lời cảm ơn

Cảm ơn [@affggh](https://github.com/affggh) đã chia sẻ các tệp gốc; công cụ này được cải tiến từ công cụ port ban đầu của anh ấy.

Tác giả gốc: [@affggh](https://github.com/affggh)

Nguồn gốc ban đầu: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- Quy trình porter recovery tham khảo nhánh của [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool).
- Công cụ gỡ cảnh báo LK được tích hợp từ [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch).
- Giải mã firmware OPPO tham khảo cách triển khai TIK của [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) (dựa trên phần MIT của bkerler, đã đánh giá tương thích GPL-3.0 và ghi vào thông báo bên thứ ba).
- Tài nguyên gói port và hỗ trợ kiểm thử thực tế: [@KoCleo](https://github.com/KoCleo) ([trang tài nguyên KoCleo](https://kc.fuquan.moe/)).

<a name="ai"></a>
## AI cộng tác

Trong quá trình làm lại giao diện, phát triển tính năng, dịch thuật và kiểm tra chất lượng, công cụ đã có sự cộng tác của các trợ lý AI sau:

| Trợ lý | Công ty | Trang web |
|---|---|---|
| Doubao | ByteDance | https://www.doubao.com/ |
| DeepSeek | DeepSeek | https://www.deepseek.com/ |
| GLM | Zhipu AI | https://www.zhipuai.cn/ |
| MiniMax | MiniMax | https://www.minimaxi.com/ |

Biểu tượng chính thức được hiển thị tại "Cài đặt → Giới thiệu → Tác giả và người đóng góp → AI cộng tác"; nhấp vào mục sẽ mở trang web tương ứng. Biểu tượng lấy từ LobeHub Icons (MIT), thông báo bên thứ ba xem tại [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<a name="features"></a>
## Tính năng

- **1. Hỗ trợ nhiều nguồn:**
- Nguồn port: gói ZIP flash / riêng boot.img + system.img
- Định dạng xuất: gói ZIP flash (chỉ với nguồn ZIP) / boot.img + system.img (mọi nguồn)

- **2. Tự động hóa port:**
- Tự động xử lý ảnh boot: thay kernel, thích ứng bảng phân vùng fstab, bật SELinux permissive, bật gỡ lỗi ADB
- Tự động xử lý ảnh system: thay tệp driver, đồng bộ DPI màn hình và hướng xoay (`ro.sf.hwrotation`), đồng bộ model/thời gian/khu vực
- Vá boot.img bằng Magisk (tùy chọn)
- Tự động đọc và in thông tin firmware gốc/nguồn port khi port (phiên bản kernel, phiên bản Android, nền tảng chip, kiến trúc...)

- **3. Tối ưu trải nghiệm:**
- Chống nhấp lặp: nút "Port một cú nhấp" bị vô hiệu trong lúc chạy để tránh xung đột nhiều tiến trình/cửa sổ
- Các mục port hỗ trợ chọn tất cả / chọn ba trạng thái (chọn một phần hiển thị "-"), cuộn mượt
- Nhật ký có cấu trúc: hiển thị rõ từng bước (giải nén boot.img, thay tệp kernel...) để dễ xử lý sự cố
- Bảo vệ một phiên bản: mỗi thư mục chỉ cho chạy một phiên bản; khi chạy lại có thể chuyển tới cửa sổ đang chạy hoặc xóa khóa trạng thái còn sót (tự tiếp quản sau khi buộc dừng, không bị treo khóa)
- Thư mục đầu ra có dấu thời gian: kết quả port/vá được lưu trong `out/<dấu thời gian>/` (tạo theo thời gian thực mỗi lần bắt đầu, ví dụ `out/20260926-10：26：45/`); nút "Mở thư mục đầu ra" ở cuối mỗi chế độ mở ngay thư mục mới nhất

- **4. Nhiều preset và tự nhận diện:**
- 7 preset có sẵn: mt6572/mt6582/mt6592, G79 (mt6735/mt6737), mt6580/mt8321, máy tính bảng mt8163, **mt6797 (Helio X20/X25)**...
- **Chip chưa có trong danh sách (tự nhận diện cùng nền tảng)**: tự quét firmware gốc và thay tệp phần cứng (firmware/HAL/GPU/âm thanh/Wi‑Fi/RIL...) mà không động tới thư viện framework hệ thống
- **Chỉ port kernel (chỉ xuất boot)**: bỏ qua xử lý system, chỉ xuất boot.img
- **Chỉ port Recovery (chỉ xuất recovery)**: quy trình riêng cho recovery.img, chỉ hỗ trợ xuất img (tham khảo [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool))
- **Gỡ cảnh báo LK (tương thích đa số phiên bản Android)**: xóa cảnh báo Orange/Red và độ trễ 5 giây; hỗ trợ quét/vá/kiểm tra/khôi phục/sao lưu tự động (tích hợp từ [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch))
- **Giải mã firmware OPPO (tương thích đa số phiên bản Android)**: nhận diện và giải mã ba định dạng OFP / OZIP / OPS; dùng lại định dạng xuất (gói ZIP lấy thẳng OZIP / ảnh img mở thành ảnh phân vùng); tự nhận diện OZIP dạng rõ (gói realmeUI 1.0 cũ giả .ozip); kèm sẵn thành phần tăng tốc openssl / brotli (tham khảo [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK))

- **5. Sửa hệ thống tệp và tự kiểm tra:**
- Sửa liên kết tượng trưng (đánh dấu `!<symlink>` bị mất khi giải nén trên Windows được khôi phục thành liên kết thật; hỗ trợ raw/sparse)
- Tính lại mã kiểm tra GDT_CSUM (sửa lỗi "Structure needs cleaning" khi flash bằng TWRP)
- Sửa `inode bitmap` và tự kiểm tra 5 mục nhất quán hệ thống tệp sau khi đóng gói

- **6. Tối ưu bộ nhớ đệm:**
- Bộ nhớ đệm base: kết quả giải nén system của firmware gốc được lưu theo MD5 (tính theo khối); nếu MD5 khớp và thư mục tồn tại thì bỏ qua giải nén lại; có tùy chọn "Xóa thư mục base sau khi hoàn tất"

- **7. Kiểm tra cập nhật:**
- "Kiểm tra cập nhật" trong Cài đặt hỗ trợ nguồn "Tự động / GitHub / Gitee": tự động kiểm tra cả hai kho, nếu cùng phiên bản thì ưu tiên Gitee, nếu một bên cao hơn thì dùng bên cao hơn
- Kiểm tra cập nhật thủ công, hiển thị ghi chú bản phát hành Markdown, tải xuống có thanh tiến trình và kiểm tra SHA256 trước khi cài (cần xác nhận trước khi cài, không cho cập nhật khi tác vụ đang chạy)
- Khi có bản mới, thẻ phiên bản dưới thanh bên hiện nút viên thuốc màu xanh "Cài đặt bản cập nhật": nhấp vào sẽ lần lượt hiển thị "Đang tải x%" → "Đang kiểm tra" → "Đang cài đặt", mỗi giai đoạn có biểu tượng quay; SHA256 dùng `update_sha256` do kho tải về cung cấp (Gitee dùng Gitee, GitHub dùng GitHub), kiểm tra xong tự động chuyển sang cài đặt
- Khi khởi động sẽ âm thầm kiểm tra cập nhật, có bản mới thì tự mở cửa sổ cập nhật; mục "Thông báo" trong Cài đặt tải `notice.md` từ kho

- **8. Phát hiện phiên bản và cảnh báo:**
- Tự động phát hiện phiên bản Android (API) của firmware gốc/nguồn port; cảnh báo với Android 8.0+ (có thể dùng Treble/VNDK) và khi port khác phiên bản chính

- **9. Giao diện PyQt6 mới:**
- Thanh bên kính lỏng bên trái chuyển "Port hệ thống / Gỡ cảnh báo LK / Giải mã OPPO / Cài đặt"; trang trượt dọc theo hướng thanh bên (270ms); nền kính và viên chọn được lưu đệm dạng ảnh tĩnh (không vẽ lại liên tục), khi nhấp mục viên chọn trượt tới trong 200ms và một vệt sáng lướt qua một lần; nhớ trang đã mở lần trước
- Toàn bộ cửa sổ dùng thống nhất giao diện sáng/tối (không còn trộn thanh bên tối với nội dung sáng); "Chế độ hiển thị" trong Cài đặt hỗ trợ theo hệ thống / tối / sáng, áp dụng ngay và lưu lại
- Cài đặt gồm kiểm tra cập nhật, thông báo, giới thiệu; cài đặt tự lưu trong thư mục người dùng (không mất khi cập nhật ghi đè thư mục chương trình), có "Khôi phục cài đặt mặc định" kèm xác nhận
- Bộ chọn phân đoạn, công tắc trong dòng mục và viên lọc nhật ký đều vẽ theo phong cách kính lỏng với hiệu ứng trượt/rê chuột/vệt sáng; "Chọn tất cả" ở trang Port là hộp kiểm kính ba trạng thái, danh sách mục co theo chiều cao nội dung nên không còn khoảng trống lớn dưới đáy; màu Markdown của ghi chú cập nhật/thông báo theo giao diện, chế độ tối không còn nền trắng; nhật ký phân tầng tiêu đề, danh sách, trích dẫn, đậm, mã nội dòng (cảnh báo màu vàng, lỗi màu đỏ)
- Hỗ trợ DPI cao: nhánh Qt6 khai báo rõ PassThrough cho tỉ lệ phân số trước khi tạo QApplication; trên Windows Qt tự bật PerMonitorV2 (đo thực tế ở 150% có DPR=1.5)
- Cửa sổ tự thích ứng: khi khởi động, kích thước ban đầu và tối thiểu co theo vùng khả dụng của màn hình (mặc định 1250×830 / tối thiểu 1080×720, 1080p@150% tự co còn 1248×616, sàn 960×600); cửa sổ hẹp thì chế độ hiển thị tự xuống dòng, vùng kiểm tra cập nhật cuộn được, không nén nút điều khiển
- Giao diện Tk cũ được giữ làm phương án dự phòng trên Linux khi thiếu PyQt6; giao diện CLI giữ nguyên

- **10. Hỗ trợ đa ngôn ngữ:**
- Giao diện, nhật ký, hộp thoại và CLI hỗ trợ 12 ngôn ngữ: Trung giản thể, Trung phồn thể, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย
- Mặc định theo ngôn ngữ hệ thống, có thể đổi trong "Cài đặt → Cài đặt chung → Ngôn ngữ giao diện"; đổi xong cửa sổ được dựng lại ngay và lưu lại
- CLI hỗ trợ `--lang <CODE>` để chọn ngôn ngữ xuất và `--list-languages` để liệt kê mã ngôn ngữ hỗ trợ

<a name="languages"></a>
## Hỗ trợ đa ngôn ngữ

Công cụ tích hợp sẵn 12 ngôn ngữ giao diện và nhật ký, mặc định theo ngôn ngữ hệ thống, cũng có thể chọn thủ công trong "Cài đặt → Cài đặt chung → Ngôn ngữ giao diện". Sau khi đổi, cửa sổ chính được dựng lại ngay mà vẫn giữ trang hiện tại và vị trí cửa sổ; đang chạy tác vụ thì không cho chuyển. Nếu CLI không truyền `--lang`, đầu ra vẫn là tiếng Trung giản thể, tương thích với cách gọi cũ.

| Ngôn ngữ | Mã | README |
|---|---|---|
| Trung giản thể | `zh-CN` | [README.md](README.md) |
| Trung phồn thể | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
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

- `--lang <CODE>`: tham số tùy chọn cấp trên cùng, không phụ thuộc vị trí, hỗ trợ bí danh ngôn ngữ thông dụng; ngôn ngữ lạ sẽ quay về tiếng Trung giản thể kèm thông báo bằng ngôn ngữ hiện tại.
- `--list-languages`: in 12 mã ngôn ngữ chuẩn, mỗi mã một dòng rồi thoát.
- Ghi chú cập nhật và thông báo `notice.md` lấy từ kho từ xa được hiển thị nguyên văn, không tự dịch theo ngôn ngữ giao diện.

<a name="presets"></a>
## Preset hỗ trợ

Công cụ có 11 preset (chọn trong danh sách "Loại chip" của giao diện):

| Preset | Mô tả |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | Nền tảng cũ kinh điển (máy Android 4.x–7.x; tương thích rộng, đã thử với kernel 3.10.35) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | Thế hệ 3.4.5 không SELinux (MT6572/82/92: vá Binder trong kernel + cmdline disabled + sắp xếp module/fstab) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | Preset phổ biến (gồm máy quét mã vạch/thiết bị đầu cuối) |
| `mt6580/mt8321 (phổ thông, Android 5.1-7.1.2)` | Nền tảng phổ thông |
| `mt8163/mt8127/mt8167 (máy tính bảng, Android 5.1-7.1.2)` | Preset máy tính bảng học tập |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | Mười nhân cao cấp phổ thông (kèm driver hai kiến trúc) |
| `Chip chưa có (tự nhận diện cùng nền tảng)` | Chế độ auto: quét firmware gốc và nhận diện phần cứng theo bảng cấu hình, không động vào framework hệ thống |
| `Gỡ cảnh báo LK (đa số phiên bản Android, bỏ cảnh báo Orange/Red + 5 giây)` | Tính năng riêng: vá cảnh báo LK (quét/vá/kiểm tra/khôi phục/sao lưu tự động) |
| `Giải mã firmware OPPO (OFP/OZIP/OPS, đa số phiên bản Android)` | Tính năng riêng: giải mã firmware chính hãng OPPO (OFP/OZIP/OPS, xuất gói ZIP hoặc ảnh img) |
| `Chỉ port Recovery (chỉ xuất recovery)` | Chỉ port recovery.img (quy trình riêng, chỉ xuất img) |
| `Chỉ port kernel (chỉ xuất boot)` | Chỉ port boot.img, bỏ qua xử lý system |

<a name="items"></a>
## Các mục port

Các mục có thể chọn dưới mỗi preset (hỗ trợ chọn tất cả / ba trạng thái, chọn một phần hiển thị "-"), chia theo chức năng:

**Hệ thống và khởi động:**

| Mục | Mô tả |
|---|---|
| Thay thế kernel | Thay kernel firmware gốc bằng kernel nguồn port |
| Bảng gắn kết fstab | Thích ứng bảng phân vùng gắn kết |
| Script khởi động init | Thay script init của nền tảng (một số preset) |
| Chế độ SELinux permissive | Tắt SELinux enforcing (tăng khả năng khởi động) |
| Bật gỡ lỗi ADB | Đặt `ro.secure=0` / `ro.debuggable=1` / adb |
| Tạo script flash | Tạo updater-script khi xuất ZIP |
| update-binary tùy chỉnh | Dùng update-binary tích hợp sẵn |

**Driver phần cứng:**

| Mục | Mô tả |
|---|---|
| HAL âm thanh (rủi ro cao) | Thay audio.primary...; rất dễ không tương thích khác hãng, mặc định tắt |
| Engine âm thanh/hiệu ứng | Thư viện âm thanh và tệp cấu hình |
| Khuếch đại thông minh TFA | Driver khuếch đại (liên quan mất tiếng loa ngoài) |
| Thư viện nhà cung cấp Bluetooth | HAL/thư viện Bluetooth |
| HAL/thư viện camera | camera HAL |
| Firmware phần cứng | Các tệp firmware phần cứng |
| GPS HAL | gps HAL |
| HAL tổng hợp hiển thị (gralloc) | Phải thay cùng hwcomposer |
| HAL tổng hợp hiển thị (hwcomposer) | Phải thay cùng gralloc |
| Driver GPU Mali | Driver đồ họa Mali |
| Tọa độ cảm biến mddb | Dữ liệu tọa độ cảm biến |
| Bố cục phím mtk-kpd | Bố cục ánh xạ phím |
| Sửa phím âm lượng | Gán key2/key4 trong Generic.kl thành VOLUME_DOWN/VOLUME_UP (cho máy MTK cũ, mặc định tắt) |
| HAL nguồn | power HAL |
| RIL băng tần gốc | HAL mạng di động |
| HAL cảm biến | sensors |
| Cấu hình điều nhiệt .tp | Bảng nhiệt của firmware gốc `system/etc/.tp`, `vendor/etc/.tp` (bật mặc định, tránh `thermal_manager` đăng ký vùng nhiệt phiên bản cao làm lỗi khởi động) |
| HAL rung | vibrator |
| Wi‑Fi | Tệp liên quan Wi‑Fi |
| Logo khởi động | Ảnh logo khởi động |
| Tự nhận diện phần cứng cùng nền tảng | Chế độ auto: quét và thay chính xác theo bảng cấu hình |

**Thông tin thiết bị:**

| Mục | Mô tả |
|---|---|
| Đồng bộ model | Model thiết bị (build.prop) |
| Đồng bộ nền tảng/chip | Thông tin nền tảng/chip |
| Đồng bộ múi giờ | Cấu hình múi giờ |
| Đồng bộ ngôn ngữ/khu vực | Cấu hình ngôn ngữ/khu vực |
| Đồng bộ DPI/hướng xoay | Mật độ màn hình và hướng lắp panel (`ro.sf.hwrotation`), tránh lệch hướng hiển thị và cảm ứng trên màn hình xoay |
| Máy chủ mạng/thời gian trong nước Trung Quốc | Kiểm tra kết nối Wi‑Fi + máy chủ NTP Trung Quốc |
| Sửa lưu trữ phía boot | Sửa gắn kết lưu trữ ngoài (chỉ preset 6572/6582/6592, bật mặc định) |
| Sửa lưu trữ phía system | Dự phòng: thay sdcard/vold khi sửa phía boot không hiệu quả (chỉ preset 6572/6582/6592, mặc định tắt) |
| Cấu hình một SIM | Cấu hình một SIM |
| Cấu hình hai SIM | Cấu hình hai SIM |

<a name="cli"></a>
## Giao diện cầu nối CLI

Công cụ có sẵn cầu nối dòng lệnh thuần `porttool_cli.py` (cùng thư mục với main.py), để các vỏ giao diện trên nền tảng khác (**Java / C / C++ / Rust**...) dùng lại khả năng của công cụ: truyền tham số (preset, đường dẫn, bật/tắt mục, định dạng xuất), nhật ký và kết quả ra stdout (tùy chọn `--log-file`), mã thoát **0=thành công / 1=lỗi tham số·kiểm tra / 2=lỗi thực thi**.

- Lệnh con: `port` (port thường / kernel-only / recovery-only, xuất img hoặc zip), `lk` (gỡ cảnh báo LK: scan/patch/verify/restore), `fscheck` (tự kiểm tra hệ thống tệp), `decrypt` (giải mã firmware OPPO: OFP/OZIP/OPS), `check-update`; truy vấn cấp trên: `--chipsets` / `--items` / `--version`
- Đa ngôn ngữ và truy vấn: `--lang <CODE>` chọn ngôn ngữ xuất, `--list-languages` liệt kê mã ngôn ngữ hỗ trợ; không truyền `--lang` thì vẫn xuất tiếng Trung giản thể.

Đặc tả đầy đủ tại [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md) cùng thư mục (tài liệu này cũng nằm trong gói ZIP phát hành nên chỉ tải bản phát hành cũng xem được).

<a name="env"></a>
## Yêu cầu môi trường

- **Bản Windows chạy không cần cài đặt**: `bin/win/python315/` đã có sẵn Python 3.15.3 embeddable, PyQt6 6.12.2 (Qt 6.12.1, giữ thành phần QtWidgets/Svg/Network) và Tcl/Tk 9.0 (giao diện cũ dự phòng). Nhấp đúp `run.bat` là chạy, không cần cài Python riêng; mặc định chạy bằng `pythonw.exe` không có console, cửa sổ terminal không còn (cần xem console thì chạy `run.bat --console`).
- **Linux / chạy từ mã nguồn**: Python 3.10 trở lên; giao diện mặc định cần PyQt6 (`pip install PyQt6`), thiếu PyQt6 sẽ tự quay về giao diện Tk và cần tkinter.

<a name="usage"></a>
## Các bước sử dụng

- **1. Chuẩn bị tệp:**
- Firmware gốc: boot.img + system.img của thiết bị hiện tại (trích từ ROM chính hãng)
- Nguồn port: gói ZIP flash của ROM đích hoặc boot.img + system.img

- **2. Khởi động công cụ:**
- Tải hoặc clone dự án về máy
- Mở terminal, vào thư mục dự án và chạy:
  ```bash
  python main.py
  ```
  hoặc nhấp đúp `run.bat`.

- **3. Cấu hình port:**
- Chọn loại chip (phải khớp chip của firmware gốc)
- Tích các mục port cần thiết (công cụ tự nạp mục mặc định của chip, hỗ trợ chọn tất cả)
- Chọn định dạng xuất: gói ZIP flash / ảnh img
- (Tùy chọn) Tích "Vá Magisk", chọn APK Magisk và kiến trúc (ví dụ arm64)

- **4. Thực hiện port:**
- Nhấp "Port một cú nhấp" và chọn trong hộp thoại:
- boot.img và system.img của firmware gốc
- Gói ZIP flash hoặc boot.img + system.img của nguồn port
- Chờ hoàn tất; tệp xuất nằm trong thư mục `out`

<a name="process"></a>
## Quy trình port cơ bản

Công cụ tự động thực hiện các bước sau:

- Giải nén/sao chép tệp nguồn port vào thư mục tạm
- Giải nén boot.img của cả hai phía, in thông tin kernel hai bên, tự thay kernel/bảng phân vùng, cấu hình SELinux/ADB
- Đóng gói lại boot.img
- Giải nén system.img của cả hai phía, in thông tin hệ thống hai bên, tự thay driver và đồng bộ cấu hình thiết bị
- Đóng gói kết quả (gói ZIP flash hoặc ảnh img)
- Dọn tệp tạm (bộ nhớ đệm base mặc định giữ lại, có thể tích xóa sau khi hoàn tất)
- Chế độ chỉ port kernel (kernel-only): chỉ thực hiện bước 1–3 và xuất boot.img, bỏ qua xử lý system.

<a name="notes"></a>
## Lưu ý

- **1. Điều kiện tương thích:**
- Kiến trúc chip của firmware gốc và nguồn port phải giống nhau, tốt nhất cùng nền tảng/cùng dòng chip (ví dụ đều MT6739, MT6737) để driver tương thích
- Kích thước phân vùng system của hai phía nên gần nhau để tránh lỗi tạo ảnh

- **2. Giới hạn phiên bản:**
- Công cụ hướng tới thiết bị cũ Android 7.1.2 trở xuống (không VNDK); Android 8.0+ (có VNDK/Treble) nên flash GSI trực tiếp
- Nếu phiên bản chính Android của hai phía chênh ≥3, công cụ sẽ cảnh báo, giao diện HAL có thể không tương thích

- **3. Cảnh báo rủi ro:**
- Flash máy có rủi ro, hãy sao lưu dữ liệu trước
- Chỉ dùng trên máy thử nghiệm, không dùng cho mục đích thương mại hoặc trái pháp luật

- **4. Khác:**
- Khi xuất gói ZIP flash, nguồn port cũng chỉ hỗ trợ gói ZIP flash
- Hãy chắc chắn boot của firmware gốc đã bỏ mã hóa/chữ ký; công cụ không xử lý việc này

<a name="faq"></a>
## Câu hỏi thường gặp

- **Q:** Nhấp "Port một cú nhấp" xong nút chuyển xám, không có phản ứng gì khác?
- **A:** Đây là cơ chế chống nhấp lặp, công cụ đang xử lý nền; xem tiến độ trong nhật ký.

- **Q:** Gỡ lỗi ADB không có hiệu lực?
- **A:** Công cụ ưu tiên sửa `ro.debuggable` và các mục liên quan trong `system/build.prop`; nếu vẫn không được hãy kiểm tra tệp thủ công.

- **Q:** Tạo ảnh thất bại?
- **A:** Kiểm tra công cụ trong `bin` có khớp nền tảng hiện tại không (Windows dùng `win/x86_64`).

- **Q:** Sau khi port bị kẹt ở màn hình đầu hoặc loa ngoài không có tiếng?
- **A:** Phần lớn do firmware gốc và nguồn port khác nền tảng làm driver không tương thích. Hãy xác nhận cùng dòng chip và ưu tiên chế độ auto hoặc preset khớp; nếu âm thanh lỗi hãy kiểm tra driver/tham số âm thanh có được thay theo firmware gốc không.

<a name="disclaimer"></a>
## Miễn trừ trách nhiệm

Công cụ chỉ dùng cho học tập và trao đổi kỹ thuật port ROM. Không dùng để xâm phạm quyền sở hữu trí tuệ của người khác hoặc vi phạm thỏa thuận của nhà sản xuất thiết bị. Nhà phát triển không chịu trách nhiệm về hỏng thiết bị, mất dữ liệu và các vấn đề khác do sử dụng công cụ.

<a name="screenshots"></a>
## Ảnh chụp màn hình

Giao diện PyQt6 mới (2.0.0.002):

<img width="1250" alt="Port hệ thống" src="screenshots/port.png" />
<img width="1250" alt="Gỡ cảnh báo LK" src="screenshots/lk.png" />
<img width="1250" alt="Giải mã OPPO" src="screenshots/oppo.png" />
<img width="1250" alt="Cài đặt · Kiểm tra cập nhật" src="screenshots/settings_update.png" />
<img width="1250" alt="Cài đặt · Thông báo" src="screenshots/settings_notice.png" />
<img width="1250" alt="Cài đặt · Giới thiệu" src="screenshots/settings_about.png" />
<img width="1250" alt="Cài đặt · Ý kiến và phản hồi" src="screenshots/settings_feedback.png" />
<img width="1250" alt="Chế độ tối · Port hệ thống" src="screenshots/port_dark.png" />
<img width="1250" alt="Chế độ tối · Kiểm tra cập nhật" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="Thanh bên · Nút cài đặt bản cập nhật" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## Thay đổi ban đầu

- Sửa lỗi khi xử lý build.prop gặp ký tự không phải UTF-8
- Thêm chức năng port riêng system và boot thành ảnh img
- Tối ưu mô tả nhật ký đầu ra
- Sửa lỗi khi báo lỗi không tự xóa tệp tạm và bỏ sót thư mục base
- Sửa lỗi nhấp lặp "Port một cú nhấp" mở nhiều cửa sổ
- Sửa các lỗi nghiêm trọng: mất liên kết tượng trưng/GDT_CSUM/inode bitmap/biến toàn cục bootimg không reset (nguyên nhân kẹt khởi động); cấu hình driver phần cứng được thích ứng toàn diện cho thiết bị MTK hiện đại (phân vùng vendor)

<a name="recent-updates"></a>
## Cập nhật gần đây

- **2.0.0.002** (làm lại giao diện: PyQt6 + tối ưu hiệu năng)
  - **Trình cài đặt cập nhật**: đã sửa lỗi trình cài đặt tự cập nhật bị treo trên Windows 11. Người dùng `2.0.0.001` và các bản cũ hơn hãy tải xuống và thay thế tệp thủ công, không dùng nút cập nhật trong ứng dụng; nếu trình cài đặt đã bị treo, hãy khởi động lại máy tính. Sau khi nâng cấp lên `2.0.0.002`, tự động cập nhật hoạt động bình thường.
  - **Hiệu năng**: giải nén/đóng gói ZIP và ext4 đa luồng; kết quả giải nén, thứ tự mục, CRC và thuộc tính quyền giống bản đơn luồng.
  - **ZIP**: `ziputil.decompress` giải nén từng mục song song (mỗi luồng có `ZipFile` riêng, mặc định tối đa 4 luồng); `ziputil.compress` tính CRC và dữ liệu deflate song song rồi luồng chính ghi theo thứ tự gốc (mặc định tối đa 8 luồng). Kiểm tra đường dẫn thoát ra ngoài, thông báo lỗi tiếng Trung cho gói hỏng và dọn sản phẩm dở, khôi phục dấu liên kết tượng trưng, dọn tệp tạm đều giữ nguyên.
  - **Giải nén ext4**: `Extractor` đọc/ghi song song các tệp từ 1 MiB trở lên (mỗi luồng một handle ảnh riêng, mặc định 2 luồng); tệp nhỏ, metadata và liên kết tượng trưng vẫn theo thứ tự gốc; kết quả khớp từng byte với bản đơn luồng.
  - **Sửa tương thích**: sửa lỗi `ziputil.compress` nhánh song song bị crash trên Python 3.10–3.12 do `ZipInfo` dùng `_compresslevel` riêng tư; nhánh song song/tuần tự đặt cờ UTF-8 theo việc tên tệp có phải ASCII hay không; giữ mục liên kết tượng trưng trỏ tới thư mục; giải nén trên Linux không root ghi lại quyền thư mục sau khi ghi xong các mục con, tránh `PermissionError` với thư mục chỉ đọc như 0555.
  - **Đo thực tế**: trên `system.img` gốc và tài liệu nguồn port của thiết bị Spotpear IoT SP-S200, nhiều vòng đo xen kẽ cho mức tăng trung vị: giải nén ext4 khoảng 1,46× (2,21s → 1,52s), giải nén ZIP nhiều tệp khoảng 2,16× (3,02s → 1,40s), đóng gói ZIP khoảng 1,64× (11,94s → 7,28s); một mục ZIP lớn duy nhất (như `system.new.dat` 686MB trong nguồn port) bị giới hạn xử lý tuần tự nên thời gian gần như không đổi (khoảng 2,03s).
  - **Giao diện mới**: giao diện chính chuyển sang PyQt6, thanh bên kính lỏng "Port hệ thống / Gỡ cảnh báo LK / Giải mã OPPO / Cài đặt"; nền kính và viên chọn được lưu ảnh tĩnh (không hoạt ảnh thường trực), nhấp điều hướng thì viên chọn trượt trong 200ms và vệt sáng lướt một lần, không vẽ đè khung focus; trang trượt dọc theo hướng thanh bên (270ms), hoạt ảnh rê chuột/chọn, thẻ và phân đoạn mượt mà; nhớ trang trước.
  - **Thống nhất giao diện và chế độ hiển thị**: nền cửa sổ, kính thanh bên, thẻ, ô nhập, bảng nhật ký và màu trạng thái đồng bộ sáng/tối (không còn thanh bên tối đi với nội dung sáng); thêm "Chế độ hiển thị": theo hệ thống / tối / sáng, đổi ngay và lưu lại.
  - **Trang riêng**: Gỡ cảnh báo LK và Giải mã OPPO tách khỏi danh sách preset thành trang riêng; trang Port hệ thống giữ danh sách preset (lọc preset giả LK/OPPO), chọn ba trạng thái, tên mục tiếng Trung, Magisk và định dạng xuất; chế độ chỉ kernel/recovery buộc xuất img, quay lại preset thường thì khôi phục định dạng cũ.
  - **Trung tâm cài đặt**: Kiểm tra cập nhật (Tự động / GitHub / Gitee; cùng phiên bản mặc định Gitee, bên nào cao hơn dùng bên đó), Thông báo (tải `notice.md` của kho), Giới thiệu (phiên bản, tổng quan tính năng, liên kết kho, đường dẫn cấu hình). Khi có bản mới, thẻ phiên bản thanh bên hiện nút "Cài đặt bản cập nhật": "Đang tải x%" → "Đang kiểm tra" → "Đang cài đặt" kèm biểu tượng quay; SHA256 dùng `update_sha256` của kho tải về (Gitee hoặc GitHub), kiểm tra xong tự vào cài đặt.
  - **Mục AI cộng tác**: hộp thoại "Cài đặt → Giới thiệu → Tác giả và người đóng góp" thêm mục "AI cộng tác" liệt kê Doubao (ByteDance), DeepSeek, GLM (Zhipu AI), MiniMax; bên trái dùng ảnh đại diện tròn biểu tượng mô hình chính thức đi kèm, dưới tên ghi nhỏ tên công ty, nhấp mục hoặc nhấn Enter/Space mở trang web; biểu tượng lấy từ LobeHub Icons (MIT), đã cập nhật thông báo bên thứ ba.
  - **Đa ngôn ngữ**: thêm lớp dịch hiển thị (`porttool/translator.py` + bảng ngôn ngữ tĩnh `porttool/translations/*.json`, mã lõi vẫn là tiếng Trung giản thể), dịch văn bản giao diện, khung nhật ký và đầu ra CLI theo ngôn ngữ hiện tại; hỗ trợ Trung giản thể, Trung phồn thể, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย. "Cài đặt chung" thêm danh sách "Ngôn ngữ giao diện" (mục đầu "Theo hệ thống" mặc định, nhận theo ngôn ngữ hệ thống), đổi xong dựng lại cửa sổ chính ngay và lưu lại. CLI thêm `--lang <CODE>` tùy chọn (không phụ thuộc vị trí, không truyền thì giữ tiếng Trung giản thể khớp từng chữ với bản cũ; ngôn ngữ lạ quay về giản thể kèm thông báo) và `--list-languages` (liệt kê 12 mã ngôn ngữ); `--magisk-apk` không còn ngầm bật `--patch-magisk` (không chỉ định thì chỉ in gợi ý).
  - **Khác**: ảnh đại diện Doubao trong mục "AI cộng tác" đổi sang hình ảnh ảo chính thức bản người dùng (biểu tượng ứng dụng chính thức); mục "Cập nhật gần đây" trong README chỉ giữ 5 phiên bản gần nhất, lịch sử cũ chuyển sang [UPDATE_HISTORY.md](UPDATE_HISTORY.md).
  - **Lưu cài đặt**: cài đặt ghi nguyên tử vào JSON trong thư mục người dùng (Windows `%APPDATA%\MTKPortTool\settings.json`; Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` hoặc `~/.config/mtk-porttool/settings.json`), không mất khi cập nhật ghi đè thư mục chương trình; "Khôi phục cài đặt mặc định" có xác nhận, chỉ đặt lại ngôn ngữ giao diện, nguồn cập nhật, tự kiểm tra khi khởi động, trang khởi động và chế độ hiển thị.
  - **Môi trường chạy**: Windows tích hợp Python 3.15.3 + PyQt6 6.12.2, chạy không cần cài đặt; `run.bat` mặc định dùng `pythonw.exe` không console (`run.bat --console` giữ console gỡ lỗi); Linux thiếu PyQt6 tự quay về giao diện Tk cũ; giao diện CLI và tham số giữ nguyên.
- **1.3.7.068** (sửa nhánh p: tăng cường quyền sở hữu bản sao LK + nhóm camera 6582 + mục riêng libcameracustom)
  - **Gỡ cảnh báo LK (#49, #50)**: bản sao/sản phẩm vá ghi metadata sở hữu `.meta.json`; "Kiểm tra"/"Khôi phục" chỉ dùng bản sao và sản phẩm thuộc ảnh hiện tại, từ chối và bỏ qua bản sao cùng tên của ảnh khác; thư mục xuất phân theo thư mục firmware `out/<ngày-giờ>-<mã vân tay thư mục 6 ký tự>/`, bản sao trùng tên lưu `_2`, `_3`…; tắt "Vá A" không còn báo nhầm không khớp dịch ngược.
  - **Tăng cường kiểm tra sở hữu (#53, #54)**: thêm so sánh MD5 nội dung, thay ảnh cùng đường dẫn thì bản sao cũ không được nhận; ghi đè tại chỗ/vá lại dù bật hay tắt sao lưu tự động, khác phiên vẫn nhận bản sao cũ ở thư mục khác và ghi bổ sung MD5 sau vá (danh sách khử trùng); không tìm thấy bản sao ảnh gốc thì không coi ảnh đã vá là bản sao gốc; kiểm tra/khôi phục chỉ đọc không tạo thư mục `out/` rỗng.
  - **Lỗi chuyển đổi vào giao diện (#52)**: lý do chuyển `system.new.dat` thất bại (sai định dạng manifest, lệnh không hỗ trợ, manifest rỗng...) hiện trong nhật ký giao diện, dọn sản phẩm dở, mã thoát CLI không đổi.
  - **Mục camera**: hai preset 6582 (kernel-3.4.67, kernel-3.4.5) bổ sung 14 mục `replace.camera`; thêm mục một tệp `replace_cameracustom` (`libcameracustom.so`), đo thực tế camera bị ngả xanh chỉ cần thay thư viện này, đã đưa vào 5 preset có camera; không gồm dữ liệu `etc/camera`.
  - **Văn bản và tài liệu**: mục HAL âm thanh đổi thành "ưu tiên thử mục này khi loa ngoài/ghi âm không có tiếng"; `TASK_UI_SHELL.md` đồng bộ mục camera, đầu ra LK và quy ước sở hữu.
  - **Kiểm chứng**: 49+42+64 mục mới/hồi quy đều qua (`test_53_fix.py` / `test_54_fix.py` / `test_round.py`); `compileall` qua; `porttool_cli.py --version` in `1.3.7.068`.
  - **Phiên bản**: 063 + 5 module sửa (`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / mục cấu hình) → `1.3.7.068`.
- **1.3.7.063** (sửa tích lũy: an toàn sửa ảnh + luồng xác nhận tự cập nhật + 3 sửa nhỏ quy trình)
  - **Sửa ảnh (#39)**: `fixmoto` chỉ làm trên bản sao, không có dấu hiệu hợp lệ hoặc offset vượt phạm vi thì trả nguyên bản, không xóa/cắt firmware gốc của người dùng; khi khớp dấu hiệu ghi từ offset đến hết tệp (bản cũ chỉ ghi 15.360 byte nên sản phẩm không giải nén được); lỗi thì trả ảnh gốc và dọn sản phẩm tạm.
  - **Tự cập nhật (#40, #43-2, #45)**: tải và kiểm tra xong hiện hộp thoại xác nhận, chỉ chọn "Có" mới chạy script thay thế và thoát; script chờ tiến trình cũ thoát hẳn rồi ghi đè; chọn "Không" hoặc chạy lỗi thì dọn gói cập nhật và thư mục giải nén; thư mục sao lưu cũ không xóa sạch thì dọn cưỡng bức trước, vẫn không được thì dùng tên mới có dấu thời gian.
  - **Hiển thị và khác (#44, #42, #43, #41)**: sửa 9 đặc tả định dạng, khôi phục hiển thị `27.1 MB`, `512.0/2048.0 MB`; ảnh lớn sao chép theo khối 4 MB (đỉnh bộ nhớ khi sao 256 MB khoảng 8,3 MB); `oppo_metadata` giải mã UTF-8 rõ ràng, kiểm tra toàn vẹn luồng brotli và chịu lỗi nhận diện mã hóa; phiên bản tài liệu lấy theo `--version`; dọn định nghĩa trùng, biến/import không dùng, 190 tiền tố f-string không có placeholder.
  - **Sửa nhỏ quy trình (#46)**: ảnh không phải boot chỉ in một dòng tiếng Trung; script thay thế Linux xét trạng thái zombie (Z), không chờ trắng khoảng 60 giây; giải nén brotli dùng tệp tạm `.part` + thay thế nguyên tử.
  - **Kiểm chứng**: chuyên đề 27/27, hồi quy 23/23; toàn bộ `py_compile` và `pyflakes` sạch; `porttool_cli.py --version` in `1.3.7.063`.
  - **Phiên bản**: 045 + 18 module sửa (10 của 055 + 4 của 059 + 4 của 063) → `1.3.7.063`.
- **1.3.7.045** (sửa hồi quy dòng trống của print trần)
  - **Vấn đề**: sau bản sửa #36, hai chỗ `print(file=...)` không tham số (phân cách [Giải mã OPPO] ở `ui.py:840`, [Bắt đầu port] ở `utils.py:3150`) không còn tác dụng — print trần chỉ ghi một ký tự xuống dòng, ở tầng `write` giống hệt ký tự xuống dòng cuối của print có chữ nên bị logic "bỏ ký tự kết thúc dòng" xóa nhầm, làm tiêu đề phân mục mất một dòng trống phía trước.
  - **Cách làm**: theo nguyên tắc "ý định ghi tại nguồn, đầu nhận không đoán", đổi hai chỗ thành `print('', file=...)`; logic `LogLabel` không đổi dòng nào, giữ nguyên hành vi đã kiểm chứng ở #36. Print trần ở `porttool_cli.py:227/264` đi qua `TeeLog` (`write` không có tham số `end`) nên không bị ảnh hưởng, không sửa.
  - **Kiểm chứng**: hồi quy #36/#38 14/14 (thêm quét AST "phía GUI không có print trần" và kiểm tra "hai chỗ đã đổi thành `print('')`"); hồi quy logic 31/31; smoke Tk thật 18/18; `porttool_cli.py --version` in `1.3.7.045`.
  - **Phiên bản**: 043 + 2 module sửa (`ui.py` / `utils.py`) → `1.3.7.045`.
- **1.3.7.043** (sửa dòng trống khung nhật ký + sửa hồi quy tỉ lệ nén gói phát hành)
  - **Vấn đề**: ① `print()` gọi `write` hai lần (nội dung và ký tự xuống dòng), trong khi `LogLabel.write` lần nào cũng thêm `end='\n'`, ký tự xuống dòng thành hai dòng làm chế độ "Tất cả" có dòng trống sau mỗi log; các lệnh `write(x + '\n')` trong `symlink_fix.py`/`utils.py` cũng bị thêm một dòng. ② Khi làm mới ZIP phát hành, mục không đổi cũng bị nén lại, gói 042 lớn hơn 040 723.616 byte (`openssl`/`brotli`/`cygwin1.dll`/`libeay32.dll`... 88 mục phình to).
  - **Cách làm**: ① hàng đợi đổi thành cặp `(nội dung, end)`, luồng chính xử lý theo thứ tự đưa vào — nội dung đã có xuống dòng thì không thêm `end`; nội dung đúng bằng `\n` và khối trước đã kết thúc bằng xuống dòng thì coi là ký tự kết thúc của `print` và bỏ. Dòng trống cố ý (`print('')`) vẫn giữ một dòng, cấu trúc dòng trống trước của `print('\n…')` và traceback nhiều dòng giữ nguyên, bộ lọc không ảnh hưởng. ② script cập nhật chép nguyên dữ liệu đã nén của mục không đổi (ưu tiên dữ liệu gói cũ cùng CRC), chỉ nén lại tệp đã đổi (zlib level 9).
  - **Kiểm chứng**: hồi quy logic 31/31; smoke Tk thật 18/18; hồi quy dòng trống #36 11/11; ZIP phát hành 160 mục / 28.427.006 byte (nhỏ hơn 042 724.373 byte và nhỏ hơn 040 757 byte), 157 mục dùng lại dữ liệu nén 040, 1 mục dùng gói hiện tại, 2 mục nén lại (`ui.py`/`utils.py`); kiểm từng mục CRC/kích thước gốc/phương thức nén/dấu thời gian/thuộc tính trong ngoài/`create_system`, WSL `unzip -t` thật không lỗi, quyền 146×644 + 14×755.
  - **Phiên bản**: 042 + 1 module sửa (`ui.py`) → `1.3.7.043`.

> Lịch sử các bản cũ hơn đã chuyển sang [UPDATE_HISTORY.md](UPDATE_HISTORY.md) (lưu toàn bộ lịch sử).

<a name="performance"></a>
## Tham khảo hiệu năng

> Mốc ước tính: system firmware gốc 2,8GB + system nguồn port 0,94GB, port toàn bộ (boot+system), xuất img.
> Mô hình: tổng thời gian ≈ kích thước gốc (GB)×1,5s + kích thước nguồn (GB)×1,2s + chi phí cố định khoảng 5s, sau đó hiệu chỉnh theo năng lực một nhân CPU và tốc độ ghi ổ đĩa.

| Phân khúc | Ví dụ CPU | Ổ đĩa | Thời gian dự kiến | Nút cổ chai chính |
|---|---|---|---|---|
| Cao cấp | i7-13650HX / i9 HX (8 nhân+, P-core 4,5GHz+) | Gen4 NVMe | ~15s | Không |
| Cao trung | i5 thế hệ 12/13 / R5 thế hệ 5 (6 nhân) | Gen3 NVMe | ~30–45s | Giới hạn ghi ~1,5GB/s |
| Trung | i5 thế hệ 8/10 / R5 thế hệ 3 (4 nhân) | SATA SSD | 1–1,5 phút | Một nhân + ghi SSD ~450MB/s |
| Phổ thông | Celeron/Pentium cũ (2 nhân) | SATA SSD | 2–3 phút | Một nhân |
| Thấp | 2 nhân 2GHz | HDD 7200rpm | 5–10 phút | HDD ~100MB/s |
| Sàn | 2 nhân cũ + HDD + ảnh 5GB+ | HDD | 15–30 phút | HDD gần bão hòa |

**Ảnh hưởng kích thước ảnh** (cùng một máy):

| Kích thước firmware gốc | Cao cấp | Trung | Thấp |
|---|---|---|---|
| ~1 GB (ROM phổ thông) | ~8s | ~40s | 2–4 phút |
| ~3 GB | ~15s | 1–1,5 phút | 5–10 phút |
| ~6 GB (ROM lớn) | ~25s | 2–3 phút | 10–20 phút |

**Quy luật:**
- Ổ đĩa > CPU: ảnh càng lớn tỉ trọng ổ đĩa càng cao; HDD đổi sang SATA SSD thường nhanh hơn 4–6 lần
- Chi phí cố định khoảng 5s (quy trình boot/khởi động/dọn dẹp), ảnh nhỏ thì tỉ lệ càng cao
- Quy trình tuần tự, đa nhân gần như không dùng được, tốc độ một nhân mới quan trọng
- Xuất ZIP thêm phần tính sai khác img2sdat so với img (~+10–20%)

<a name="benchmark"></a>
### Kiểm thử thực tế

Đo ngày 26/09/2026 (firmware gốc: máy không tên hiệu szj 2,8GB + nguồn port: máy quét mã vạch bq 0,94GB, preset mt6572/mt6582/mt6592 kernel-3.4.67, xuất img toàn bộ):

| Hạng mục | Giá trị |
|---|---|
| Máy | Laptop THUNDEROBOT R16 |
| CPU | Intel Core i7-13650HX (14 nhân 20 luồng, tối đa 4,9GHz) |
| RAM | 16GB DDR5 4800MHz |
| Ổ đĩa | Crucial P3 Plus 1TB NVMe (Gen4) |
| Hệ điều hành | Windows 11 Pro |
| Giải nén (gốc + nguồn 3,7GB) | 4,2s |
| Port system (thay driver + build.prop) | 5,9s |
| Đóng gói (make_ext4fs 2,79GB + sửa liên kết + kiểm tra nhất quán) | 2,5s |
| **Tổng thời gian** | **14,8s** |

<a name="contact"></a>
## QQ/Email người cải tiến

3368436451@qq.com

<a name="group"></a>
## Nhóm trao đổi

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
