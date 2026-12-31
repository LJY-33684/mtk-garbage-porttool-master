# Alat Porting ROM Perangkat MTK Kelas Bawah

> **Bahasa / Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> Versi saat ini: **2.0.0.002**

> **Repositori:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Cermin Gitee** (cadangan untuk Tiongkok): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## Daftar Isi

- [Pengenalan Proyek](#project)
- [Ucapan Terima Kasih](#credits)
- [AI Kolaboratif](#ai)
- [Fitur](#features)
- [Dukungan Multi-bahasa](#languages)
- [Preset yang Didukung](#presets)
- [Item Porting](#items)
- [Antarmuka Jembatan CLI](#cli)
- [Persyaratan Lingkungan](#env)
- [Langkah Penggunaan](#usage)
- [Alur Inti Porting](#process)
- [Catatan](#notes)
- [Tanya Jawab](#faq)
- [Penafian](#disclaimer)
- [Tangkapan Layar](#screenshots)
- [Perubahan Awal](#early-changes)
- [Pembaruan Terbaru](#recent-updates)
- [Referensi Performa](#performance)
  - [Uji Perangkat Nyata](#benchmark)
- [QQ/Email Pengembang Perbaikan](#contact)
- [Grup Terkait](#group)


<a name="project"></a>
## Pengenalan Proyek

Ini adalah alat bantu porting ROM untuk **lini chip MTK kelas bawah (seperti MT65xx, MT67xx seri awal)**. Alat ini menyederhanakan proses penyesuaian image boot/system antara "firmware dasar (ROM resmi perangkat saat ini)" dan "sumber port (ROM tujuan)", otomatis mengganti file, menyinkronkan konfigurasi, dan mengemas ulang image sehingga ambang teknis porting ROM pada perangkat kelas bawah menjadi lebih rendah.

<a name="credits"></a>
## Ucapan Terima Kasih

Terima kasih kepada [@affggh](https://github.com/affggh) yang telah membagikan file asli; alat porting ini merupakan pengembangan dari alat aslinya.

Penulis asli: [@affggh](https://github.com/affggh)

Sumber awal: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- Proses porting khusus recovery mengacu pada cabang [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool).
- Alat penghapus peringatan LK diintegrasikan dari [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch).
- Dekripsi firmware OPPO mengacu pada implementasi TIK milik [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) (berbasis kode MIT bkerler; kompatibilitas GPL-3.0 sudah dievaluasi dan dicatat di pemberitahuan pihak ketiga).
- Sumber paket porting dan bantuan uji perangkat nyata: [@KoCleo](https://github.com/KoCleo) ([situs sumber KoCleo](https://kc.fuquan.moe/)).

<a name="ai"></a>
## AI Kolaboratif

Asisten AI berikut ikut berkolaborasi dalam perombakan antarmuka, pengembangan fitur, terjemahan, dan pemeriksaan kualitas alat ini:

| Asisten | Perusahaan | Situs web |
|---|---|---|
| Doubao | ByteDance | https://www.doubao.com/ |
| DeepSeek | DeepSeek | https://www.deepseek.com/ |
| GLM | Zhipu AI | https://www.zhipuai.cn/ |
| MiniMax | MiniMax | https://www.minimaxi.com/ |

Ikon resmi ditampilkan di "Pengaturan → Tentang → Penulis dan Kontributor → AI Kolaboratif"; klik item untuk membuka situs webnya. Ikon diambil dari LobeHub Icons (MIT), pemberitahuan pihak ketiga ada di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<a name="features"></a>
## Fitur

- **1. Dukungan banyak sumber:**
- Sumber port: paket flash ZIP / boot.img + system.img terpisah
- Jenis keluaran: paket flash ZIP (hanya untuk sumber ZIP) / boot.img + system.img (semua sumber)

- **2. Porting otomatis:**
- Pemrosesan image boot otomatis: penggantian kernel, penyesuaian tabel partisi fstab, mode permisif SELinux, aktivasi debug ADB
- Pemrosesan image system otomatis: penggantian file driver, sinkronisasi DPI layar dan arah rotasi (`ro.sf.hwrotation`), model perangkat/zona waktu/bahasa
- Patch boot.img Magisk (opsional)
- Otomatis membaca dan menampilkan informasi firmware dasar/sumber port saat porting (versi kernel, versi Android, platform chip, arsitektur, dll.)

- **3. Pengalaman penggunaan:**
- Mencegah klik ganda: tombol "Porting sekali klik" dinonaktifkan saat berjalan untuk menghindari benturan proses/jendela
- Item porting mendukung pilih semua / pilih tiga status (sebagian tampil "-"), gulir halus
- Log terstruktur: menampilkan setiap langkah (membongkar boot.img, mengganti file kernel, dll.) dengan jelas untuk memudahkan penelusuran masalah
- Perlindungan satu instans: hanya satu instans per direktori; saat dijalankan ulang bisa beralih ke jendela yang sedang berjalan atau menghapus kunci status yang tersisa (otomatis mengambil alih setelah dihentikan paksa, tidak terkunci selamanya)
- Direktori keluaran bertanda waktu: hasil porting/patch disimpan di `out/<cap waktu>/` (dibuat sesuai waktu saat mulai, misalnya `out/20260926-10：26：45/`); tombol "Buka direktori keluaran" di bagian bawah setiap mode langsung membuka direktori terbaru

- **4. Preset dan pendeteksian otomatis:**
- 7 preset bawaan: mt6572/mt6582/mt6592, G79 (mt6735/mt6737), mt6580/mt8321, tablet mt8163, **mt6797 (Helio X20/X25)**, dll.
- **Chip tidak terdaftar (deteksi otomatis platform sama)**: memindai firmware dasar dan mengganti file perangkat keras (firmware/HAL/GPU/audio/Wi‑Fi/RIL, dll.) tanpa menyentuh pustaka kerangka sistem
- **Hanya porting kernel (keluaran boot saja)**: melewati pemrosesan system, hanya mengeluarkan boot.img
- **Hanya porting Recovery (keluaran recovery saja)**: alur khusus recovery.img, hanya keluaran img (mengacu [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool))
- **Penghapus peringatan LK (cocok untuk sebagian besar versi Android)**: menghapus peringatan Orange/Red dan jeda 5 detik; mendukung pindai/patch/verifikasi/pulihkan/cadangan otomatis (diintegrasikan dari [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch))
- **Dekripsi firmware OPPO (cocok untuk sebagian besar versi Android)**: mengenali dan mendekripsi tiga format resmi OFP / OZIP / OPS; memakai ulang jenis keluaran (ZIP langsung mengambil OZIP / image img diekstrak menjadi image partisi); mendeteksi OZIP teks biasa (paket realmeUI 1.0 lama yang menyamar .ozip); menyertakan komponen percepatan openssl / brotli (mengacu [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK))

- **5. Perbaikan sistem file dan pemeriksaan mandiri:**
- Perbaikan symlink (penanda `!<symlink>` yang hilang saat ekstrak di Windows dikembalikan menjadi symlink sungguhan; mendukung raw/sparse)
- Perhitungan ulang checksum GDT_CSUM (memperbaiki "Structure needs cleaning" saat flash lewat TWRP)
- Perbaikan `inode bitmap` + pemeriksaan mandiri konsistensi sistem file 5 item otomatis setelah pengemasan

- **6. Optimasi cache:**
- Cache base: hasil ekstrak system firmware dasar disimpan berdasarkan MD5 (perhitungan per blok); jika MD5 cocok dan direktori ada, ekstrak diulang dilewati; tersedia opsi "Hapus direktori base setelah selesai"

- **7. Pemeriksaan pembaruan:**
- "Periksa pembaruan" di Pengaturan mendukung sumber "Otomatis / GitHub / Gitee": mode otomatis menanyakan versi kedua repositori, memilih Gitee bila sama, atau sisi dengan versi lebih tinggi bila berbeda
- Pemeriksaan manual, tampilan catatan rilis Markdown, unduh dengan bilah progres dan verifikasi SHA256 sebelum pemasangan (perlu konfirmasi; dilarang saat tugas sedang berjalan)
- Saat ada versi baru, kartu versi di bawah bilah sisi menampilkan tombol kapsul biru "Instal pembaruan": diklik akan menampilkan "Mengunduh x%" → "Memverifikasi" → "Memasang", masing-masing dengan animasi pemutar; SHA256 memakai `update_sha256` dari repositori sumber unduhan (Gitee untuk unduhan Gitee, GitHub untuk GitHub), setelah lolos verifikasi otomatis masuk pemasangan
- Saat mulai memeriksa pembaruan secara senyap, jika ada versi baru jendela pembaruan muncul otomatis; menu "Pengumuman" di Pengaturan mengambil `notice.md` dari repositori

- **8. Deteksi versi dan peringatan:**
- Otomatis mendeteksi versi Android (API) firmware dasar/sumber port; memberi peringatan untuk Android 8.0+ (kemungkinan Treble/VNDK) dan porting lintas versi utama

- **9. Antarmuka PyQt6 baru:**
- Bilah sisi kaca cair di kiri untuk beralih "Porting sistem / Hapus peringatan LK / Dekripsi OPPO / Pengaturan"; halaman bergeser vertikal mengikuti arah bilah sisi (270ms); latar kaca dan kapsul pilihan disimpan sebagai bitmap statis (tanpa animasi terus-menerus), saat navigasi diklik kapsul bergeser dalam 200ms dan sapuan cahaya lewat sekali; mengingat halaman terakhir
- Seluruh jendela memakai tema terang/gelap yang seragam (tidak lagi bilah gelap dengan konten terang); "Mode tampilan" di Pengaturan mendukung ikuti sistem / gelap / terang, langsung berlaku dan tersimpan
- Pengaturan berisi periksa pembaruan, pengumuman, tentang; pengaturan tersimpan otomatis di direktori pengguna (tidak hilang saat pembaruan menimpa direktori program) dengan "Pulihkan pengaturan bawaan" yang meminta konfirmasi
- Kontrol segmen, sakelar baris centang, dan kapsul filter log digambar dengan gaya kaca cair beranimasi geser/hover/kilau; "Pilih semua" di halaman porting adalah kotak centang kaca tiga status dan daftar item menyesuaikan tinggi konten sehingga tidak ada ruang kosong besar di bawah; warna Markdown catatan pembaruan/pengumuman mengikuti tema, mode gelap tidak menampilkan latar putih; log menampilkan judul, daftar, kutipan, tebal, kode sebaris secara bertingkat (peringatan kuning, kesalahan merah)
- Dukungan DPI tinggi: jalur Qt6 menetapkan PassThrough untuk penskalaan pecahan sebelum membuat QApplication; di Windows Qt otomatis mengaktifkan PerMonitorV2 (pengukuran 150% menunjukkan DPR=1.5)
- Penyesuaian jendela: saat mulai, ukuran awal dan minimum mengecil mengikuti area layar yang tersedia (bawaan 1250×830 / minimum 1080×720, 1080p@150% turun ke 1248×616, batas bawah 960×600); di jendela sempit mode tampilan turun baris dan area pembaruan dapat digulir tanpa memampatkan kontrol
- Antarmuka Tk lama dipertahankan sebagai cadangan di Linux tanpa PyQt6; antarmuka CLI tidak berubah

- **10. Dukungan multi-bahasa:**
- Antarmuka, log, dialog, dan CLI mendukung 12 bahasa: Tionghoa Sederhana, Tionghoa Tradisional, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย
- Bawaan mengikuti bahasa sistem, dapat diubah di "Pengaturan → Pengaturan Umum → Bahasa antarmuka"; setelah diubah jendela dibangun ulang seketika dan pilihan disimpan
- CLI mendukung `--lang <CODE>` untuk bahasa keluaran dan `--list-languages` untuk menampilkan kode bahasa yang didukung

<a name="languages"></a>
## Dukungan Multi-bahasa

Alat ini memiliki 12 bahasa antarmuka dan log, secara bawaan mengikuti bahasa sistem, dan dapat dipilih manual di "Pengaturan → Pengaturan Umum → Bahasa antarmuka". Setelah diubah, jendela utama langsung dibangun ulang dengan mempertahankan halaman dan posisi jendela saat ini; pergantian diblokir saat tugas sedang berjalan. Jika CLI tidak memberikan `--lang`, keluaran tetap Tionghoa Sederhana seperti versi lama.

| Bahasa | Kode | README |
|---|---|---|
| Tionghoa Sederhana | `zh-CN` | [README.md](README.md) |
| Tionghoa Tradisional | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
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

- `--lang <CODE>`: argumen opsional tingkat atas, tidak bergantung posisi, mendukung alias bahasa umum; bahasa tidak dikenal kembali ke Tionghoa Sederhana dengan pemberitahuan dalam bahasa aktif.
- `--list-languages`: mencetak 12 kode bahasa resmi satu per baris lalu keluar.
- Catatan pembaruan dan pengumuman `notice.md` dari repositori jarak jauh ditampilkan apa adanya, tidak diterjemahkan otomatis mengikuti bahasa antarmuka.

<a name="presets"></a>
## Preset yang Didukung

Alat memiliki 11 preset bawaan (dipilih di daftar "Jenis chip" pada antarmuka):

| Preset | Deskripsi |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | Platform lama klasik (perangkat Android 4.x–7.x; kompatibilitas luas, teruji juga dengan kernel 3.10.35) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | Generasi 3.4.5 tanpa SELinux (MT6572/82/92: patch Binder kernel + cmdline disabled + urutan modul/fstab) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | Preset umum (termasuk perangkat pemindai barcode/terminal) |
| `mt6580/mt8321 (universal, Android 5.1-7.1.2)` | Platform awal universal |
| `mt8163/mt8127/mt8167 (tablet, Android 5.1-7.1.2)` | Preset tablet belajar |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | Sepuluh inti kelas atas bawah (dengan driver dua arsitektur) |
| `Chip tidak terdaftar (deteksi otomatis platform sama)` | Mode auto: memindai firmware dasar dan mengenali perangkat keras secara presisi dari tabel konfigurasi, tanpa menyentuh kerangka sistem |
| `Hapus peringatan LK (sebagian besar versi Android, Orange/Red + jeda 5 detik)` | Fitur mandiri: patch peringatan LK (pindai/patch/verifikasi/pulihkan/cadangan otomatis) |
| `Dekripsi firmware OPPO (OFP/OZIP/OPS, sebagian besar versi Android)` | Fitur mandiri: dekripsi firmware resmi OPPO (OFP/OZIP/OPS, keluaran ZIP atau img) |
| `Hanya porting Recovery (keluaran recovery saja)` | Hanya porting recovery.img (alur khusus, hanya keluaran img) |
| `Hanya porting kernel (keluaran boot saja)` | Hanya porting boot.img, melewati pemrosesan system |

<a name="items"></a>
## Item Porting

Item yang dapat dipilih di setiap preset (mendukung pilih semua / tiga status, sebagian tampil "-"), dikelompokkan menurut fungsi:

**Sistem dan boot:**

| Item | Deskripsi |
|---|---|
| Ganti kernel | Ganti kernel firmware dasar dengan kernel sumber port |
| Tabel mount fstab | Sesuaikan tabel mount partisi |
| Skrip start init | Ganti skrip init platform (beberapa preset) |
| Mode permisif SELinux | Matikan SELinux enforcing (meningkatkan peluang boot) |
| Aktifkan debug ADB | Setel `ro.secure=0` / `ro.debuggable=1` / adb |
| Buat skrip flash | Buat updater-script saat keluaran ZIP |
| update-binary kustom | Gunakan update-binary bawaan |

**Driver perangkat keras:**

| Item | Deskripsi |
|---|---|
| HAL audio (risiko tinggi) | Ganti audio.primary dll.; sangat tidak kompatibel antar vendor, bawaan mati |
| Mesin audio/efek suara | Pustaka suara dan file konfigurasi |
| Penguat pintar TFA | Driver penguat (terkait suara speaker tidak keluar) |
| Pustaka vendor Bluetooth | HAL/pustaka Bluetooth |
| HAL/pustaka kamera | camera HAL |
| Firmware perangkat keras | File firmware berbagai perangkat keras |
| GPS HAL | gps HAL |
| HAL komposisi layar (gralloc) | Ganti bersama hwcomposer |
| HAL komposisi layar (hwcomposer) | Ganti bersama gralloc |
| Driver GPU Mali | Driver grafis Mali |
| Koordinat sensor mddb | Data koordinat sensor |
| Tata letak tombol mtk-kpd | Tata letak pemetaan tombol |
| Perbaikan tombol volume | Petakan key2/key4 di Generic.kl ke VOLUME_DOWN/VOLUME_UP (untuk MTK lama, bawaan mati) |
| HAL daya | power HAL |
| RIL baseband | HAL jaringan seluler |
| HAL sensor | sensors |
| Konfigurasi termal .tp | Tabel termal firmware dasar `system/etc/.tp`, `vendor/etc/.tp` (aktif bawaan, mencegah `thermal_manager` mendaftarkan zona suhu versi tinggi sampai boot gagal) |
| HAL getar | vibrator |
| Wi‑Fi | File terkait Wi‑Fi |
| Logo boot | Gambar logo boot |
| Deteksi otomatis perangkat keras platform sama | Mode auto: pindai dan ganti presisi sesuai tabel konfigurasi |

**Informasi perangkat:**

| Item | Deskripsi |
|---|---|
| Sinkronkan model perangkat | Model perangkat (build.prop) |
| Sinkronkan info platform/chip | Info platform/chip |
| Sinkronkan zona waktu | Pengaturan zona waktu |
| Sinkronkan bahasa/wilayah | Pengaturan bahasa/wilayah |
| Sinkronkan DPI/arah rotasi | Kepadatan layar dan arah pemasangan panel (`ro.sf.hwrotation`), mencegah arah tampilan dan sentuhan tidak cocok pada panel berputar |
| Server jaringan/waktu dalam negeri Tiongkok | Pemeriksaan koneksi Wi‑Fi + server NTP Tiongkok |
| Perbaikan penyimpanan sisi boot | Perbaiki mount penyimpanan eksternal (hanya preset 6572/6582/6592, aktif bawaan) |
| Perbaikan penyimpanan sisi system | Cadangan: ganti sdcard/vold bila perbaikan sisi boot tidak berhasil (hanya preset 6572/6582/6592, bawaan mati) |
| Konfigurasi satu SIM | Konfigurasi satu SIM |
| Konfigurasi dua SIM | Konfigurasi dua SIM |

<a name="cli"></a>
## Antarmuka Jembatan CLI

Alat ini menyertakan jembatan CLI murni `porttool_cli.py` (satu direktori dengan main.py) agar shell UI di platform lain (**Java / C / C++ / Rust** dan sebagainya) dapat memakai ulang kemampuan alat: parameter masuk (preset, path, sakelar item, jenis keluaran), log dan hasil keluar lewat stdout (opsional `--log-file`), kode keluar **0=berhasil / 1=kesalahan argumen·validasi / 2=gagal eksekusi**.

- Subperintah: `port` (biasa / kernel-only / recovery-only, keluaran img atau zip), `lk` (hapus peringatan LK: scan/patch/verify/restore), `fscheck` (pemeriksaan sistem file), `decrypt` (dekripsi firmware OPPO: OFP/OZIP/OPS), `check-update`; kueri tingkat atas: `--chipsets` / `--items` / `--version`
- Multi-bahasa dan kueri: `--lang <CODE>` memilih bahasa keluaran, `--list-languages` menampilkan kode bahasa yang didukung; tanpa `--lang` keluaran tetap Tionghoa Sederhana.

Spesifikasi lengkap ada di [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md) satu direktori (dokumen ini juga disertakan dalam ZIP rilis sehingga dapat dibaca bahkan jika hanya mengunduh rilis).

<a name="env"></a>
## Persyaratan Lingkungan

- **Paket Windows tanpa instalasi**: `bin/win/python315/` sudah menyertakan Python 3.15.3 embeddable, PyQt6 6.12.2 (Qt 6.12.1, komponen QtWidgets/Svg/Network) dan Tcl/Tk 9.0 (cadangan UI lama). Klik dua kali `run.bat` untuk menjalankan, tidak perlu memasang Python terpisah; bawaan berjalan dengan `pythonw.exe` tanpa konsol sehingga jendela terminal tidak tersisa (untuk melihat keluaran konsol jalankan `run.bat --console`).
- **Linux / menjalankan dari sumber**: Python 3.10 atau lebih baru; UI bawaan memerlukan PyQt6 (`pip install PyQt6`), bila tidak ada akan otomatis kembali ke UI Tk yang memerlukan tkinter.

<a name="usage"></a>
## Langkah Penggunaan

- **1. Siapkan file:**
- Firmware dasar: boot.img + system.img perangkat saat ini (diekstrak dari ROM resmi)
- Sumber port: paket flash ZIP ROM tujuan atau boot.img + system.img

- **2. Jalankan alat:**
- Unduh atau klon proyek ke lokal
- Buka terminal, masuk direktori proyek, lalu jalankan:
  ```bash
  python main.py
  ```
  atau klik dua kali `run.bat`.

- **3. Atur porting:**
- Pilih jenis chip (harus cocok dengan chip firmware dasar)
- Centang item porting yang diperlukan (alat memuat item bawaan chip terkait, tersedia pilih semua)
- Pilih jenis keluaran: paket flash ZIP / image img
- (Opsional) Centang "Patch Magisk", pilih APK Magisk dan arsitektur (misalnya arm64)

- **4. Jalankan porting:**
- Klik "Porting sekali klik", lalu pilih di dialog:
- boot.img dan system.img firmware dasar
- Paket flash ZIP atau boot.img + system.img sumber port
- Tunggu selesai; file keluaran disimpan di direktori `out`

<a name="process"></a>
## Alur Inti Porting

Alat otomatis menjalankan langkah berikut:

- Ekstrak/salin file sumber port ke direktori sementara
- Bongkar boot.img firmware dasar dan sumber port, tampilkan info kernel kedua sisi, ganti kernel/tabel partisi, atur SELinux/ADB
- Kemas ulang boot.img
- Bongkar system.img kedua sisi, tampilkan info sistem kedua sisi, ganti driver dan sinkronkan konfigurasi perangkat
- Kemas keluaran (paket flash ZIP atau image img)
- Bersihkan file sementara (cache base disimpan secara bawaan, bisa dihapus setelah selesai lewat centang)
- Mode hanya kernel (kernel-only): hanya menjalankan langkah 1–3 dan mengeluarkan boot.img, melewati pemrosesan system.

<a name="notes"></a>
## Catatan

- **1. Prasyarat kompatibilitas:**
- Arsitektur chip firmware dasar dan sumber port harus sama, sebaiknya satu platform/satu keluarga chip (misalnya keduanya MT6739, MT6737) agar driver kompatibel
- Ukuran partisi system kedua sisi sebaiknya berdekatan untuk menghindari kegagalan pembuatan image

- **2. Batasan versi:**
- Alat ini ditujukan untuk perangkat lama Android 7.1.2 ke bawah (tanpa VNDK); untuk Android 8.0+ (dengan VNDK/Treble) sebaiknya langsung flash GSI
- Jika selisih versi utama Android kedua sisi ≥3, alat memberi peringatan; antarmuka HAL mungkin tidak kompatibel

- **3. Peringatan risiko:**
- Flash perangkat memiliki risiko; cadangkan data perangkat terlebih dahulu
- Hanya gunakan pada perangkat uji, jangan untuk tujuan komersial atau ilegal

- **4. Lain-lain:**
- Saat mengeluarkan paket flash ZIP, sumber port juga hanya mendukung paket flash ZIP
- Pastikan boot firmware dasar sudah menghapus enkripsi/verifikasi tanda tangan; alat ini tidak menanganinya

<a name="faq"></a>
## Tanya Jawab

- **Q:** Setelah mengklik "Porting sekali klik" tombol menjadi abu-abu dan tidak ada reaksi lain?
- **A:** Ini mekanisme pencegahan klik ganda; alat sedang memproses di latar belakang, lihat kemajuan di log.

- **Q:** Debug ADB tidak berlaku?
- **A:** Alat mengutamakan mengubah `ro.debuggable` dan konfigurasi terkait di `system/build.prop`; jika belum berlaku periksa file tersebut secara manual.

- **Q:** Gagal membuat image?
- **A:** Periksa apakah alat di `bin` cocok dengan platform saat ini (Windows memakai `win/x86_64`).

- **Q:** Setelah porting macet di layar pertama atau speaker tidak bersuara?
- **A:** Umumnya karena firmware dasar dan sumber port bukan satu platform sehingga driver tidak kompatibel. Pastikan keduanya satu keluarga chip dan utamakan mode auto atau preset yang cocok; untuk masalah audio periksa apakah driver/parameter audio diganti dari firmware dasar.

<a name="disclaimer"></a>
## Penafian

Alat ini hanya untuk pembelajaran dan pertukaran teknologi porting ROM. Jangan gunakan untuk melanggar hak kekayaan intelektual orang lain atau melanggar perjanjian produsen perangkat. Pengembang tidak bertanggung jawab atas kerusakan perangkat, kehilangan data, dan masalah lain akibat penggunaan alat ini.

<a name="screenshots"></a>
## Tangkapan Layar

Antarmuka PyQt6 baru (2.0.0.002):

<img width="1250" alt="Porting sistem" src="screenshots/port.png" />
<img width="1250" alt="Hapus peringatan LK" src="screenshots/lk.png" />
<img width="1250" alt="Dekripsi OPPO" src="screenshots/oppo.png" />
<img width="1250" alt="Pengaturan · Periksa pembaruan" src="screenshots/settings_update.png" />
<img width="1250" alt="Pengaturan · Pengumuman" src="screenshots/settings_notice.png" />
<img width="1250" alt="Pengaturan · Tentang" src="screenshots/settings_about.png" />
<img width="1250" alt="Pengaturan · Masukan dan umpan balik" src="screenshots/settings_feedback.png" />
<img width="1250" alt="Mode gelap · Porting sistem" src="screenshots/port_dark.png" />
<img width="1250" alt="Mode gelap · Periksa pembaruan" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="Bilah sisi · Tombol instal pembaruan" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## Perubahan Awal

- Memperbaiki error saat memproses build.prop yang mengandung karakter non-UTF-8
- Menambahkan fungsi porting system dan boot terpisah menjadi image img
- Menyempurnakan deskripsi log keluaran
- Memperbaiki masalah file sementara tidak terhapus otomatis dan folder base terlewat saat terjadi error
- Memperbaiki masalah klik berulang "Porting sekali klik" membuka banyak jendela
- Memperbaiki bug fatal seperti symlink hilang, checksum GDT_CSUM, `inode bitmap`, variabel global bootimg tidak direset (penyebab utama gagal boot); konfigurasi driver perangkat keras disesuaikan menyeluruh untuk perangkat MTK modern (partisi vendor)

<a name="recent-updates"></a>
## Pembaruan Terbaru

- **2.0.0.002** (UI baru PyQt6 + optimasi performa)
  - **Program penginstal pembaruan**: memperbaiki pembaruan otomatis yang macet di Windows 11. Pengguna `2.0.0.001` dan versi lebih lama harus mengunduh dan mengganti file secara manual, jangan gunakan tombol pembaruan di aplikasi; jika penginstal sudah macet, mulai ulang komputer. Setelah memperbarui ke `2.0.0.002`, pembaruan otomatis kembali normal.
  - **Performa**: ekstrak/kemas ZIP dan ext4 multi-thread; hasil ekstrak, urutan item, CRC, dan atribut izin sama dengan versi single-thread.
  - **ZIP**: `ziputil.decompress` mengekstrak item secara paralel (tiap thread memiliki handle `ZipFile` sendiri, bawaan maksimal 4 thread); `ziputil.compress` menghitung CRC dan data deflate secara paralel lalu thread utama menulis sesuai urutan asli (bawaan maksimal 8 thread). Pemeriksaan path traversal, pesan error arsip rusak dan pembersihan hasil setengah jadi, pertukaran penanda symlink, pembersihan file sementara tetap dipertahankan.
  - **Ekstrak ext4**: `Extractor` membaca/menulis file ≥1 MiB secara paralel (tiap thread handle image sendiri, bawaan 2 thread); file kecil, metadata, dan symlink tetap berurutan; hasil identik byte demi byte dengan versi single-thread.
  - **Perbaikan kompatibilitas**: memperbaiki crash `ziputil.compress` pada jalur paralel di Python 3.10–3.12 karena `ZipInfo` memakai `_compresslevel` privat; jalur paralel/berurutan menulis flag UTF-8 sesuai nama file ASCII atau bukan; mempertahankan item symlink ke direktori; ekstrak Linux non-root menulis ulang izin direktori setelah item anak selesai ditulis, menghindari `PermissionError` pada direktori hanya-baca seperti 0555.
  - **Pengukuran**: pada `system.img` asli perangkat IoT Spotpear SP-S200 dan bahan sumber porting, beberapa putaran pengukuran berselang-seling memberi percepatan median: ekstrak ext4 sekitar 1,46× (2,21dtk → 1,52dtk), ekstrak ZIP banyak file sekitar 2,16× (3,02dtk → 1,40dtk), kemas ZIP sekitar 1,64× (11,94dtk → 7,28dtk); satu item ZIP besar (seperti `system.new.dat` 686MB di sumber porting) dibatasi pemrosesan berurutan sehingga waktu ekstrak hampir tidak berubah (sekitar 2,03dtk).
  - **Antarmuka baru**: UI utama memakai PyQt6, bilah sisi kaca cair kiri "Porting sistem / Hapus peringatan LK / Dekripsi OPPO / Pengaturan". Latar kaca dan kapsul pilihan di-cache sebagai bitmap statis (tanpa animasi terus-menerus); klik navigasi membuat kapsul bergeser 200ms dan sapuan cahaya lewat sekali, tanpa menggambar kotak fokus; halaman bergeser vertikal mengikuti arah bilah sisi (270ms), animasi hover/pilih, kartu, dan segmen halus; mengingat halaman terakhir.
  - **Tema dan mode tampilan terpadu**: latar jendela, kaca bilah sisi, kartu, kotak input, panel log, dan warna status diselaraskan terang/gelap (tidak lagi bilah gelap dengan konten terang); Pengaturan menambah "Mode tampilan": ikuti sistem / gelap / terang, langsung berlaku dan tersimpan.
  - **Halaman khusus**: Hapus peringatan LK dan Dekripsi OPPO dipisahkan dari daftar preset menjadi halaman sendiri; halaman Porting sistem mempertahankan daftar preset (menyaring preset semu LK/OPPO), pilih semua tiga status, nama item Tionghoa, Magisk, dan jenis keluaran; mode hanya kernel/recovery memaksa keluaran img, kembali ke preset biasa memulihkan jenis keluaran semula.
  - **Pusat pengaturan**: Periksa pembaruan (otomatis / GitHub / Gitee; versi sama memakai Gitee, sisi yang lebih tinggi dipakai bila berbeda), Pengumuman (mengambil `notice.md` repositori), Tentang (versi, ikhtisar fitur, tautan repositori, path konfigurasi). Saat ada versi baru, kartu versi bilah sisi menampilkan kapsul "Instal pembaruan": "Mengunduh x%" → "Memverifikasi" → "Memasang" dengan animasi pemutar; SHA256 memakai `update_sha256` repositori sumber unduhan (Gitee atau GitHub), lolos verifikasi lalu otomatis masuk pemasangan.
  - **Bagian AI Kolaboratif**: dialog "Pengaturan → Tentang → Penulis dan Kontributor" menambah bagian "AI Kolaboratif" berisi Doubao (ByteDance), DeepSeek, GLM (Zhipu AI), MiniMax; di kiri memakai avatar bulat ikon model resmi yang disertakan, di bawah nama tertulis kecil nama perusahaan, klik item atau tekan Enter/Spasi membuka situs resmi; ikon dari LobeHub Icons (MIT), pemberitahuan pihak ketiga sudah diperbarui.
  - **Multi-bahasa**: menambah terjemahan lapisan tampilan (`porttool/translator.py` + tabel statis `porttool/translations/*.json`, kode inti tetap Tionghoa Sederhana), teks UI, kotak log, dan keluaran CLI diterjemahkan sesuai bahasa aktif; mendukung Tionghoa Sederhana, Tionghoa Tradisional, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย. "Pengaturan Umum" menambah daftar "Bahasa antarmuka" (item pertama "Ikuti sistem" bawaan, dikenali dari locale sistem), setelah diubah jendela utama dibangun ulang seketika dan tersimpan. CLI menambah `--lang <CODE>` opsional (tidak bergantung posisi, tanpa itu tetap Tionghoa Sederhana identik dengan versi lama; bahasa tidak dikenal kembali ke Sederhana dengan pemberitahuan) dan `--list-languages` (menampilkan 12 kode bahasa); `--magisk-apk` tidak lagi menyiratkan `--patch-magisk` (tanpa itu hanya mencetak petunjuk).
  - **Lain-lain**: avatar Doubao di bagian "AI Kolaboratif" diganti ke citra virtual resmi versi konsumen (ikon aplikasi resmi); "Pembaruan Terbaru" di README hanya menyimpan 5 versi terakhir, riwayat lama dipindah ke [UPDATE_HISTORY.md](UPDATE_HISTORY.md).
  - **Penyimpanan pengaturan**: pengaturan ditulis secara atomik ke JSON di direktori pengguna (Windows `%APPDATA%\MTKPortTool\settings.json`; Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` atau `~/.config/mtk-porttool/settings.json`), tidak hilang saat pembaruan menimpa direktori program; "Pulihkan pengaturan bawaan" meminta konfirmasi dan hanya mengatur ulang bahasa antarmuka, sumber pembaruan, pemeriksaan otomatis saat mulai, halaman awal, dan mode tampilan.
  - **Lingkungan jalan**: Windows menyertakan Python 3.15.3 + PyQt6 6.12.2, jalan tanpa instalasi; `run.bat` bawaan memakai `pythonw.exe` tanpa konsol (`run.bat --console` mempertahankan konsol debug); Linux tanpa PyQt6 otomatis kembali ke UI Tk lama; antarmuka dan argumen CLI tetap sama.
- **1.3.7.068** (seri p: penguatan kepemilikan cadangan LK + grup kamera 6582 + item tunggal libcameracustom)
  - **Hapus peringatan LK (#49, #50)**: cadangan/hasil patch menulis metadata kepemilikan `.meta.json`; "Verifikasi"/"Pulihkan" hanya memakai cadangan dan hasil milik image saat ini, menolak dan melewati cadangan bernama sama dari image lain; direktori keluaran dipisah per direktori firmware `out/<tanggal-jam>-<sidik jari direktori 6 digit>/`, cadangan bernama sama disimpan `_2`, `_3`…; mematikan "Patch A" tidak lagi memunculkan peringatan palsu ketidakcocokan disassembly.
  - **Penguatan verifikasi kepemilikan (#53, #54)**: ditambahkan perbandingan MD5 isi, mengganti image di path sama membuat cadangan lama tidak diklaim; menimpa di tempat/patch ulang baik dengan maupun tanpa cadangan otomatis, lintas sesi tetap mengklaim cadangan lama di direktori lain dan mencatat MD5 setelah patch (daftar tanpa duplikat); bila cadangan image asli tidak ditemukan, image yang sudah dipatch tidak dianggap cadangan asli; verifikasi/pemulihan hanya-baca tidak membuat direktori `out/` kosong.
  - **Error konversi di UI (#52)**: alasan gagal konversi `system.new.dat` (format manifest salah, perintah tidak didukung, manifest kosong, dll.) ditampilkan di log UI, hasil setengah jadi dibersihkan, kode keluar CLI tetap.
  - **Item kamera**: dua preset 6582 (kernel-3.4.67, kernel-3.4.5) menambah 14 item `replace.camera`; ditambahkan item satu file `replace_cameracustom` (`libcameracustom.so`), hasil uji kamera kebiruan hijau cukup mengganti pustaka ini dan sudah masuk 5 preset berkamera; tidak termasuk data `etc/camera`.
  - **Teks dan manual**: deskripsi HAL audio menjadi "coba item ini dulu bila speaker/rekaman tidak bersuara"; `TASK_UI_SHELL.md` menyinkronkan item kamera, keluaran LK, dan aturan kepemilikan.
  - **Verifikasi**: 49+42+64 item baru/regresi semuanya lulus (`test_53_fix.py` / `test_54_fix.py` / `test_round.py`); `compileall` lulus; `porttool_cli.py --version` mencetak `1.3.7.068`.
  - **Versi**: 063 + 5 modul perbaikan (`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / item konfigurasi) → `1.3.7.068`.
- **1.3.7.063** (perbaikan kumulatif: keamanan perbaikan image + alur konfirmasi pembaruan mandiri + 3 perbaikan kecil alur)
  - **Perbaikan image (#39)**: `fixmoto` hanya bekerja pada salinan; bila tidak ada tanda valid atau offset di luar jangkauan mengembalikan aslinya tanpa menghapus/memotong firmware dasar pengguna; bila tanda cocok menulis dari offset sampai akhir file (implementasi lama hanya menulis 15.360 byte sehingga hasilnya tidak bisa diekstrak); gagal mengembalikan image asli dan membersihkan hasil sementara.
  - **Pembaruan mandiri (#40, #43-2, #45)**: setelah unduh dan verifikasi menampilkan dialog konfirmasi; hanya memilih "Ya" menjalankan skrip pengganti dan keluar; skrip menunggu proses lama benar-benar keluar lalu menimpa; memilih "Tidak" atau gagal jalan membersihkan paket pembaruan dan direktori ekstrak; direktori cadangan lama yang tidak bisa dihapus bersih dibersihkan paksa dulu, bila masih gagal memakai nama direktori baru bertanda waktu.
  - **Tampilan dan lain-lain (#44, #42, #43, #41)**: memperbaiki 9 penentu format sehingga kapasitas dan progres kembali menampilkan `27.1 MB`, `512.0/2048.0 MB`; image besar disalin per blok 4 MB (puncak memori saat menyalin 256 MB sekitar 8,3 MB); `oppo_metadata` mendekode UTF-8 eksplisit, memeriksa integritas aliran brotli dan toleran deteksi encoding; versi manual mengikuti `--version`; membersihkan definisi duplikat, variabel/impor tidak terpakai, 190 prefix f-string tanpa placeholder.
  - **Perbaikan kecil alur (#46)**: image non-boot hanya mencetak satu baris Tionghoa; skrip pengganti Linux menilai status zombie (Z) sehingga tidak menunggu kosong sekitar 60 detik; ekstrak brotli memakai file sementara `.part` + penggantian atomik.
  - **Verifikasi**: khusus 27/27, regresi 23/23; seluruh `py_compile` dan `pyflakes` bersih; `porttool_cli.py --version` mencetak `1.3.7.063`.
  - **Versi**: 045 + 18 modul perbaikan (10 dari 055 + 4 dari 059 + 4 dari 063) → `1.3.7.063`.
- **1.3.7.045** (perbaikan regresi baris kosong print telanjang)
  - **Masalah**: setelah perbaikan #36, dua `print(file=...)` tanpa argumen (pemisah [Dekripsi OPPO] di `ui.py:840`, [Mulai porting] di `utils.py:3150`) tidak lagi berlaku — print telanjang hanya menulis satu baris baru, di lapisan `write` sama persis dengan baris baru penutup print berteks sehingga terhapus keliru oleh logika "buang akhir baris", membuat judul bagian kekurangan satu baris kosong di depan.
  - **Solusi**: mengikuti prinsip "niat ditulis di sumber, penerima tidak menebak", kedua tempat diubah menjadi `print('', file=...)`; logika `LogLabel` tidak diubah satu baris pun, perilaku yang sudah diverifikasi #36 dipertahankan. Print telanjang di `porttool_cli.py:227/264` lewat `TeeLog` (`write` tanpa parameter `end`) sehingga tidak terpengaruh dan tidak diubah.
  - **Verifikasi**: regresi #36/#38 14/14 (menambah pemindaian AST "tidak ada print telanjang di sisi GUI" dan pemeriksaan "dua tempat sudah diubah menjadi `print('')`"); regresi logika 31/31; smoke Tk nyata 18/18; `porttool_cli.py --version` mencetak `1.3.7.045`.
  - **Versi**: 043 + 2 modul perbaikan (`ui.py` / `utils.py`) → `1.3.7.045`.
- **1.3.7.043** (perbaikan baris kosong kotak log + perbaikan regresi rasio kompresi ZIP rilis)
  - **Masalah**: ① `print()` memanggil `write` dua kali (isi dan baris baru), sedangkan `LogLabel.write` selalu menambahkan `end='\n'`, baris baru menjadi dua sehingga tampilan "Semua" punya baris kosong setelah setiap log; `write(x + '\n')` di `symlink_fix.py`/`utils.py` juga mendapat baris baru tambahan. ② Saat memperbarui ZIP rilis, item tidak berubah ikut dikompresi ulang, paket 042 menjadi 723.616 byte lebih besar dari 040 (`openssl`/`brotli`/`cygwin1.dll`/`libeay32.dll` dan 88 item membengkak).
  - **Solusi**: ① antrean diubah menjadi pasangan `(isi, end)`, thread utama memproses sesuai urutan masuk — isi yang sudah berakhir baris baru tidak ditambah `end`; isi tepat `\n` dan blok sebelumnya sudah berakhir baris baru dianggap akhir baris `print` lalu dibuang. Baris kosong sengaja (`print('')`) tetap satu baris, baris kosong depan `print('\n…')` dan struktur traceback multi-baris tidak berubah, tampilan filter tidak terpengaruh. ② skrip pembaruan menyalin data terkompresi item tidak berubah (utamakan data paket lama dengan CRC sama), hanya mengompres ulang file berubah (zlib level 9).
  - **Verifikasi**: regresi logika 31/31; smoke Tk nyata 18/18; regresi baris kosong #36 11/11; ZIP rilis 160 item / 28.427.006 byte (724.373 byte lebih kecil dari 042 dan 757 byte lebih kecil dari 040), 157 item memakai data kompresi 040, 1 dari paket saat ini, 2 dikompres ulang (`ui.py`/`utils.py`); verifikasi tiap item CRC/ukuran asli/metode kompresi/cap waktu/atribut dalam-luar/`create_system`, WSL `unzip -t` nyata tanpa error, izin 146×644 + 14×755.
  - **Versi**: 042 + 1 modul perbaikan (`ui.py`) → `1.3.7.043`.

> Riwayat versi lebih lama dipindahkan ke [UPDATE_HISTORY.md](UPDATE_HISTORY.md) (menyimpan seluruh riwayat).

<a name="performance"></a>
## Referensi Performa

> Acuan perkiraan: system firmware dasar 2,8GB + system sumber port 0,94GB, porting penuh (boot+system), keluaran img.
> Model: total waktu ≈ ukuran firmware dasar (GB)×1,5dtk + ukuran sumber (GB)×1,2dtk + biaya tetap sekitar 5dtk, lalu disesuaikan dengan kemampuan satu inti CPU dan kecepatan tulis disk.

| Kelas | Contoh CPU | Disk | Perkiraan waktu | Hambatan utama |
|---|---|---|---|---|
| Tinggi | i7-13650HX / i9 HX (8 inti+, P-core 4,5GHz+) | Gen4 NVMe | ~15dtk | Tidak ada |
| Menengah atas | i5 gen 12/13 / R5 gen 5 (6 inti) | Gen3 NVMe | ~30–45dtk | Batas tulis ~1,5GB/dtk |
| Menengah | i5 gen 8/10 / R5 gen 3 (4 inti) | SATA SSD | 1–1,5 menit | Satu inti + tulis SSD ~450MB/dtk |
| Pemula | Celeron/Pentium lama (2 inti) | SATA SSD | 2–3 menit | Satu inti |
| Rendah | 2 inti 2GHz | HDD 7200rpm | 5–10 menit | HDD ~100MB/dtk |
| Batas bawah | 2 inti lama + HDD + image 5GB+ | HDD | 15–30 menit | HDD hampir penuh |

**Pengaruh ukuran image** (mesin yang sama):

| Ukuran firmware dasar | Tinggi | Menengah | Rendah |
|---|---|---|---|
| ~1 GB (ROM pemula) | ~8dtk | ~40dtk | 2–4 menit |
| ~3 GB | ~15dtk | 1–1,5 menit | 5–10 menit |
| ~6 GB (ROM besar) | ~25dtk | 2–3 menit | 10–20 menit |

**Pola:**
- Disk > CPU: image makin besar porsi disk makin tinggi; HDD ke SATA SSD biasanya 4–6× lebih cepat
- Biaya tetap sekitar 5dtk (alur boot/start/pembersihan), porsinya tinggi untuk image kecil
- Alur berurutan sehingga multi-inti hampir tidak terpakai; kecepatan satu inti yang penting
- Keluaran ZIP menambah perhitungan selisih img2sdat dibanding img (~+10–20%)

<a name="benchmark"></a>
### Uji Perangkat Nyata

Diukur 26-09-2026 (firmware dasar: perangkat tanpa merek szj 2,8GB + sumber port: terminal barcode bq 0,94GB, preset mt6572/mt6582/mt6592 kernel-3.4.67, keluaran img penuh):

| Item | Nilai |
|---|---|
| Mesin | Laptop THUNDEROBOT R16 |
| CPU | Intel Core i7-13650HX (14 inti 20 thread, hingga 4,9GHz) |
| RAM | 16GB DDR5 4800MHz |
| Disk | Crucial P3 Plus 1TB NVMe (Gen4) |
| OS | Windows 11 Pro |
| Ekstrak (dasar + sumber 3,7GB) | 4,2dtk |
| Porting system (ganti driver + build.prop) | 5,9dtk |
| Kemas (make_ext4fs 2,79GB + perbaikan symlink + pemeriksaan konsistensi) | 2,5dtk |
| **Total** | **14,8dtk** |

<a name="contact"></a>
## QQ/Email Pengembang Perbaikan

3368436451@qq.com

<a name="group"></a>
## Grup Terkait

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
