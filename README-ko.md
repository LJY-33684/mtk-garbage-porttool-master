# MTK 저가형 기기 ROM 포팅 도구

> **언어 / Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> 현재 버전: **2.0.0.002**

> **저장소:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Gitee 미러** (중국 내 대체): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## 목차

- [프로젝트 소개](#project)
- [감사의 말](#credits)
- [협업 AI](#ai)
- [주요 기능](#features)
- [다국어 지원](#languages)
- [지원 프리셋](#presets)
- [포팅 항목](#items)
- [CLI 브리지 인터페이스](#cli)
- [환경 요구 사항](#env)
- [사용 방법](#usage)
- [포팅 기본 흐름](#process)
- [주의 사항](#notes)
- [자주 묻는 질문](#faq)
- [면책 조항](#disclaimer)
- [스크린샷](#screenshots)
- [초기 변경 사항](#early-changes)
- [최근 업데이트](#recent-updates)
- [성능 참고](#performance)
  - [실기 테스트](#benchmark)
- [개선자 QQ/이메일](#contact)
- [관련 그룹](#group)


<a name="project"></a>
## 프로젝트 소개

이 도구는 **MTK 저가형 칩 시리즈(MT65xx, MT67xx 보급형 등)** 기기의 ROM 포팅을 돕는 도구입니다. "베이스 펌웨어(현재 기기의 공식 ROM)"와 "포팅 소스(대상 ROM)" 사이의 boot/system 이미지 적응 과정을 간소화하여 파일 교체, 설정 동기화, 이미지 재패키징 같은 번거로운 작업을 자동으로 처리하고 저가형 기기의 ROM 포팅 진입 장벽을 낮춥니다.

<a name="credits"></a>
## 감사의 말

원본 파일을 공유해 주신 [@affggh](https://github.com/affggh) 님께 감사드립니다. 이 포팅 도구는 원본 도구를 개선한 것입니다.

원저자: [@affggh](https://github.com/affggh)

최초 출처: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- Recovery 전용 포팅은 [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool) 님의 브랜치를 참고했습니다.
- LK 경고 제거 도구는 [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch)에서 통합했습니다.
- OPPO 펌웨어 복호화는 [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) 님의 TIK 구현을 참고했습니다(bkerler MIT 기반, GPL-3.0 호환성 검토 후 제3자 고지에 등록).
- 포팅 패키지 자료와 실기 테스트 지원: [@KoCleo](https://github.com/KoCleo) ([KoCleo 자료실](https://kc.fuquan.moe/)).

<a name="ai"></a>
## 협업 AI

이 도구의 UI 개편, 기능 개발, 번역, 품질 검사에는 아래 AI 어시스턴트가 함께했습니다.

| 어시스턴트 | 회사 | 공식 웹사이트 |
|---|---|---|
| 도바오 | 바이트댄스 | https://www.doubao.com/ |
| DeepSeek | 딥시크 | https://www.deepseek.com/ |
| GLM | 지푸 AI | https://www.zhipuai.cn/ |
| MiniMax | 미니맥스 | https://www.minimaxi.com/ |

공식 아이콘은 "설정 → 정보 → 저자 및 기여자 → 협업 AI"에서 확인할 수 있으며, 항목을 클릭하면 공식 웹사이트가 열립니다. 아이콘은 LobeHub Icons(MIT)에서 가져왔고 제3자 고지는 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)에 있습니다.

<a name="features"></a>
## 주요 기능

- **1. 다양한 소스 지원:**
- 포팅 소스: ZIP 플래시 패키지 / 개별 boot.img + system.img
- 출력 형식: ZIP 플래시 패키지(ZIP 소스만 지원) / boot.img + system.img(모든 소스 지원)

- **2. 자동화된 포팅:**
- boot 이미지 자동 처리: 커널 교체, fstab 파티션 테이블 적응, SELinux 허용 모드, ADB 디버깅 활성화
- system 이미지 자동 처리: 드라이버 파일 교체, 화면 DPI와 회전 방향(`ro.sf.hwrotation`) 동기화, 기기 모델/시간대/언어 동기화
- Magisk boot.img 패치(선택)
- 포팅 중 베이스/소스 정보(커널 버전, Android 버전, 칩 플랫폼, 아키텍처 등)를 자동으로 읽어 출력

- **3. 사용성 최적화:**
- 중복 클릭 방지: "원클릭 포팅" 버튼은 실행 중 비활성화되어 다중 프로세스/창 충돌을 막습니다
- 포팅 항목은 전체 선택/삼상태 전체 선택(일부 선택 시 "-")과 부드러운 스크롤을 지원합니다
- 구조화된 로그로 각 단계(boot.img 풀기, 커널 파일 교체 등)를 명확하게 표시해 문제 해결이 쉽습니다
- 단일 인스턴스 보호: 같은 디렉터리에서 하나의 인스턴스만 실행됩니다. 다시 실행하면 실행 중인 창으로 전환하거나 남은 상태 잠금을 해제할 수 있습니다(강제 종료 후에도 자동 인수, 잠금이 계속 남지 않음)
- 타임스탬프 출력 디렉터리: 포팅/패치 결과는 `out/<타임스탬프>/`에 저장(시작 시 현재 시각으로 생성, 예: `out/20260926-10：26：45/`). 각 모드 하단의 "출력 디렉터리 열기" 버튼으로 바로 이동할 수 있습니다

- **4. 프리셋과 자동 인식:**
- 기본 프리셋 7종: mt6572/mt6582/mt6592, G79(mt6735/mt6737), mt6580/mt8321, mt8163 태블릿, **mt6797(Helio X20/X25)** 등
- **미등록 칩(동일 플랫폼 자동 인식)**: 베이스 펌웨어를 자동 스캔해 하드웨어 파일(firmware/HAL/GPU/오디오/Wi-Fi/RIL 등)을 교체하며 시스템 프레임워크 라이브러리는 건드리지 않습니다
- **커널만 포팅(boot만 출력)**: system 처리를 건너뛰고 boot.img만 출력
- **Recovery만 포팅(recovery만 출력)**: 독립된 recovery.img 포팅 흐름, img 출력만 지원([Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool) 참고)
- **LK 경고 제거(대부분의 Android 버전 호환)**: Orange/Red 경고와 5초 지연 제거. 스캔/패치/검증/복원/자동 백업 지원([justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch)에서 통합)
- **OPPO 펌웨어 복호화(대부분의 Android 버전 호환)**: 공식 OFP/OZIP/OPS 3가지 형식 인식 및 복호화. 출력 형식 재사용(ZIP이면 OZIP 그대로, img면 파티션 이미지로 전개). 평문 OZIP(realmeUI 1.0 구형 패키지가 .ozip로 위장한 경우) 자동 인식. openssl/brotli 내장([ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK) 참고)

- **5. 파일 시스템 복구와 자체 점검:**
- 심볼릭 링크 복구(Windows에서 풀 때 사라지는 `!<symlink>` 표식을 실제 링크로 되돌림, raw/sparse 지원)
- GDT_CSUM 체크섬 재계산(TWRP 설치 시 "Structure needs cleaning" 오류 수정)
- inode bitmap 복구 및 패키징 후 파일 시스템 일관성 5개 항목 자동 점검

- **6. 캐시 최적화:**
- base 캐시: 베이스 system 풀기 결과를 MD5(분할 계산)로 캐시. MD5가 같고 디렉터리가 있으면 다시 풀지 않음. "완료 후 base 디렉터리 삭제" 선택 가능

- **7. 업데이트 확인:**
- 설정의 "업데이트 확인"은 "자동 감지/GitHub/Gitee" 소스를 지원합니다. 자동 감지는 양쪽 저장소의 버전을 조회해 같으면 Gitee를 우선하고, 한쪽이 더 높으면 그쪽을 사용합니다
- 수동 업데이트 확인, Markdown 업데이트 내역 표시, 진행 막대 다운로드와 SHA256 검증 후 설치(설치 전 확인 창, 작업 실행 중에는 업데이트 금지)
- 새 버전이 발견되면 사이드바 하단 버전 카드에 파란 "업데이트 설치" 캡슐 버튼이 나타납니다. 클릭하면 "다운로드 중 x% → 검증 중 → 설치 중" 순서로 진행하며 각 단계 옆에 회전 로딩 애니메이션이 표시됩니다. SHA256은 다운로드한 저장소가 제공하는 `update_sha256`을 사용하며(Gitee에서 받으면 Gitee, GitHub에서 받으면 GitHub), 검증을 통과하면 자동으로 설치로 넘어갑니다
- 시작 시 조용히 업데이트를 확인하고 새 버전이 있으면 업데이트 창을 띄웁니다. 설정의 "공지"는 저장소의 `notice.md`를 가져옵니다

- **8. 버전 감지와 경고:**
- 베이스/소스의 Android 버전(API)을 자동 감지하고 Android 8.0 이상(Treble/VNDK 가능) 및 메이저 버전 간 포팅에 경고를 표시합니다

- **9. 새로운 PyQt6 인터페이스:**
- 왼쪽 리퀴드 글래스 사이드바로 "시스템 포팅/LK 경고 제거/OPPO 복호화/설정"을 전환합니다. 페이지는 사이드바 방향에 맞춰 세로로 슬라이드(270ms)되고, 선택 캡슐은 200ms 동안 해당 항목으로 이동하며 전환 시 빛줄기가 한 번 지나갑니다(정적 유리 캐시, 상시 다시 그리기 없음). 마지막 페이지를 기억합니다
- 창 전체를 라이트/다크 테마로 통일(어두운 사이드바와 밝은 콘텐츠 혼용 없음). 설정의 "표시 모드"는 시스템 따르기/다크/라이트를 즉시 적용하고 저장합니다
- 설정에는 업데이트 확인, 공지, 정보가 있으며 설정은 사용자 디렉터리에 자동 저장되어 프로그램을 업데이트해도 유지됩니다. 확인 절차가 있는 "기본 설정 복원"도 제공합니다
- 세그먼트 컨트롤, 체크 행 스위치, 로그 필터 캡슐은 리퀴드 글래스로 그려지며 슬라이드/호버/광택 전환이 있습니다. 시스템 포팅 페이지의 "전체 선택"은 삼상태 유리 체크박스이고 항목 목록은 내용 높이에 맞춰 조정되어 맨 아래에 큰 빈 공간이 생기지 않습니다. 업데이트 내역과 공지 Markdown 색상은 테마를 따르며 다크 모드에서 흰 배경이 나타나지 않습니다. 실행 로그는 제목, 목록, 인용, 굵게, 인라인 코드를 구분해 표시합니다(경고 노랑, 오류 빨강)
- 고DPI: Qt6 경로는 QApplication 생성 전에 PassThrough 소수 스케일링을 명시하고, Windows에서는 Qt가 PerMonitorV2를 자동 활성화합니다(150%에서 DPR=1.5 확인)
- 창 자동 조정: 시작 시 현재 화면의 사용 가능 영역에 맞춰 초기/최소 크기를 줄입니다(기본 1250×830 / 최소 1080×720, 1080p@150%에서는 1248×616, 하한 960×600). 좁은 창에서는 표시 모드가 줄바꿈되고 업데이트 확인 영역이 스크롤되어 컨트롤을 압축하지 않습니다
- PyQt6가 없는 Linux에서는 기존 Tk UI로 폴백합니다. CLI 인터페이스는 그대로 유지됩니다

- **10. 다국어 지원:**
- UI, 로그, 대화상자, CLI에서 간체 중국어, 번체 중국어, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย 총 12개 언어를 지원합니다
- 기본값은 시스템 언어를 따르며 "설정 → 일반 설정 → 인터페이스 언어"에서 수동으로 바꿀 수 있습니다. 변경하면 창이 즉시 재구성되고 설정이 저장됩니다
- CLI는 `--lang <CODE>`로 출력 언어를 지정하고 `--list-languages`로 지원 언어 코드를 나열합니다

<a name="languages"></a>
## 다국어 지원

12개 UI/로그 언어를 내장하고 있으며 기본적으로 시스템 언어를 따릅니다. "설정 → 일반 설정 → 인터페이스 언어"에서 직접 지정할 수도 있고, 변경 시 현재 페이지와 창 위치를 유지한 채 메인 창을 즉시 다시 만듭니다. 작업 실행 중에는 전환이 차단됩니다. CLI에서 `--lang`을 생략하면 간체 중국어로 출력해 이전 호출과 호환됩니다.

| 언어 | 코드 | README |
|---|---|---|
| 간체 중국어 | `zh-CN` | [README.md](README.md) |
| 번체 중국어 | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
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

- `--lang <CODE>`: 최상위 선택 인수이며 위치와 무관하고 일반적인 언어 별칭을 지원합니다. 알 수 없는 언어는 간체 중국어로 폴백하며 현재 언어로 안내합니다.
- `--list-languages`: 정규 언어 코드 12개를 한 줄에 하나씩 출력하고 종료합니다.
- 원격 저장소의 업데이트 내역과 `notice.md` 공지는 원문 그대로 표시되며 UI 언어에 맞춰 자동 번역되지 않습니다.

<a name="presets"></a>
## 지원 프리셋

내장 프리셋은 11개이며 UI의 "칩 종류" 드롭다운에서 선택합니다.

| 프리셋 | 설명 |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | 고전 레거시 플랫폼(Android 4.x~7.x 보급형. 범용성이 높고 3.10.35 커널에서도 실기 호환 확인) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | SELinux 없는 3.4.5 세대(MT6572/82/92. 커널 Binder 패치 + cmdline disabled + 모듈 순서/fstab 정렬) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | 일반 보급형 프리셋(바코드 스캐너 기기 포함) |
| `mt6580/mt8321 (범용, Android 5.1-7.1.2)` | 범용 보급형 플랫폼 |
| `mt8163/mt8127/mt8167 (태블릿, Android 5.1-7.1.2)` | 학습용 태블릿 프리셋 |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | 데카코어 상위 보급형(듀얼 아키텍처 드라이버 포함) |
| `미등록 칩 (동일 플랫폼 자동 인식)` | auto 모드: 베이스를 자동 스캔하고 설정 표로 하드웨어를 정밀 인식, 시스템 프레임워크는 건드리지 않음 |
| `LK 경고 제거 (대부분의 Android 버전, Orange/Red 경고 + 5초 지연 제거)` | 독립 기능: LK 경고 패치(스캔/패치/검증/복원/자동 백업) |
| `OPPO 펌웨어 복호화 (OFP/OZIP/OPS, 대부분의 Android 버전)` | 독립 기능: OPPO 공식 펌웨어 복호화(OFP/OZIP/OPS, ZIP 또는 img 출력) |
| `Recovery만 포팅 (recovery만 출력)` | recovery.img만 포팅(독립 흐름, img 출력만 지원) |
| `커널만 포팅 (boot만 출력)` | boot.img만 포팅하고 system 처리 생략 |

<a name="items"></a>
## 포팅 항목

각 프리셋에서 선택할 수 있는 항목입니다(전체 선택/삼상태 전체 선택 지원, 일부 선택 시 "-"). 기능별로 묶었습니다.

**시스템 및 부팅:**

| 항목 | 설명 |
|---|---|
| 커널 교체 kernel | 포팅 소스의 커널로 베이스 커널 교체 |
| fstab 마운트 테이블 | 파티션 마운트 테이블 적응 |
| init 시작 스크립트 | 플랫폼 init 스크립트 교체(일부 프리셋) |
| SELinux 허용 모드 | SELinux 강제 비활성화(부팅 성공률 향상) |
| ADB 디버깅 활성화 | `ro.secure=0`/`ro.debuggable=1`/adb 설정 |
| 플래시 스크립트 생성 | ZIP 출력 시 updater-script 생성 |
| 사용자 정의 update-binary | 내장 update-binary 사용 |

**하드웨어 드라이버:**

| 항목 | 설명 |
|---|---|
| 오디오 HAL(고위험) | audio.primary 등 교체. 벤더 간 호환성이 매우 낮아 기본 비활성화 |
| 오디오 엔진/효과 설정 | 사운드 라이브러리와 설정 파일 |
| TFA 스마트 앰프 | 앰프 드라이버(스피커 무음과 관련) |
| Bluetooth 벤더 라이브러리 | Bluetooth HAL/라이브러리 |
| 카메라 HAL/라이브러리 | camera HAL |
| 하드웨어 펌웨어 | 각종 하드웨어 펌웨어 파일 |
| GPS HAL | gps HAL |
| 디스플레이 합성 HAL(gralloc) | hwcomposer와 함께 교체 |
| 디스플레이 합성 HAL(hwcomposer) | gralloc과 함께 교체 |
| GPU Mali 드라이버 | Mali 그래픽 드라이버 |
| mddb 센서 좌표 | 센서 좌표 데이터 |
| 키 레이아웃 mtk-kpd | 키 매핑 레이아웃 |
| 볼륨 키 수정 | Generic.kl의 key2/key4를 VOLUME_DOWN/VOLUME_UP으로 매핑(구형 MTK 기기용, 기본 비활성화) |
| 전원 HAL | power HAL |
| 베이스밴드 RIL | 통신 베이스밴드 HAL |
| 센서 HAL | sensors |
| 온도 제어 설정 .tp | 베이스의 `system/etc/.tp`, `vendor/etc/.tp` 열 테이블(기본 활성화, `thermal_manager`가 상위 온도 구역을 등록해 부팅이 깨지는 것을 방지) |
| 진동 HAL | vibrator |
| Wi-Fi | Wi-Fi 관련 파일 |
| 부팅 로고 | 부팅 로고 이미지 |
| 동일 플랫폼 하드웨어 자동 인식 | auto 모드: 설정 표에 따라 정밀 스캔 후 교체 |

**기기 정보:**

| 항목 | 설명 |
|---|---|
| 기기 모델 동기화 | 기기 모델(build.prop) |
| 플랫폼/칩 정보 동기화 | 플랫폼/칩 정보 |
| 시간대 동기화 | 시간대 설정 |
| 언어/지역 동기화 | 언어/지역 설정 |
| 화면 DPI/회전 방향 동기화 | 화면 밀도와 패널 장착 방향(`ro.sf.hwrotation`), 회전 패널의 표시 방향과 터치 불일치 방지 |
| 중국 내륙 네트워크/시간 서버 | Wi-Fi 연결 확인 + 중국 NTP 서버 |
| 저장소 수정·boot 측 | 외부 저장소 마운트 수정(6572/6582/6592 프리셋 전용, 기본 활성화) |
| 저장소 수정·system 측 | 대비책: boot 측 수정이 안 될 때 sdcard/vold 교체(6572/6582/6592 프리셋 전용, 기본 비활성화) |
| 단일 SIM 설정 | 단일 SIM 구성 |
| 듀얼 SIM 설정 | 듀얼 SIM 구성 |

<a name="cli"></a>
## CLI 브리지 인터페이스

이 도구에는 순수 CLI 브리지 `porttool_cli.py`(main.py와 같은 디렉터리)가 포함되어 있어 **Java / C / C++ / Rust** 등 다른 플랫폼의 UI 셸에서 기능을 재사용할 수 있습니다. 인수로 프리셋, 경로, 항목 온/오프, 출력 형식을 전달하고 로그와 결과는 stdout으로 출력(선택적으로 `--log-file` 저장). 종료 코드는 **0=성공 / 1=인수·검증 오류 / 2=실행 실패**입니다.

- 하위 명령: `port`(일반/kernel-only/recovery-only, img 또는 zip 출력), `lk`(LK 경고 제거: scan/patch/verify/restore), `fscheck`(파일 시스템 자체 점검), `decrypt`(OPPO 펌웨어 복호화: OFP/OZIP/OPS), `check-update`. 최상위 조회: `--chipsets`/`--items`/`--version`
- 다국어와 조회: `--lang <CODE>`로 출력 언어를 지정하고 `--list-languages`로 지원 언어 코드를 나열합니다. `--lang`을 생략하면 간체 중국어로 출력합니다.

전체 사양은 같은 디렉터리의 [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md)를 참고하세요(이 매뉴얼은 릴리스 ZIP에도 포함되어 릴리스만 받아도 확인할 수 있습니다).

<a name="env"></a>
## 환경 요구 사항

- **Windows 배포판은 설치 없이 실행**: `bin/win/python315/`에 Python 3.15.3 embeddable, PyQt6 6.12.2(Qt 6.12.1, QtWidgets/Svg/Network 런타임 포함), Tcl/Tk 9.0(구 UI 폴백)이 내장되어 있어 `run.bat`을 더블 클릭하면 바로 실행됩니다. Python을 따로 설치할 필요가 없습니다. 기본적으로 `pythonw.exe`로 콘솔 없이 실행되어 터미널 창이 남지 않습니다(콘솔 출력을 보려면 `run.bat --console`).
- **Linux/소스 실행**: Python 3.10 이상. 기본 UI에는 PyQt6가 필요하며(`pip install PyQt6`), 없으면 자동으로 Tk UI로 폴백하고 tkinter가 필요합니다.

<a name="usage"></a>
## 사용 방법

- **1. 파일 준비:**
- 베이스: 현재 기기의 boot.img + system.img(공식 ROM에서 추출)
- 포팅 소스: 대상 ROM의 ZIP 플래시 패키지 또는 boot.img + system.img

- **2. 도구 실행:**
- 프로젝트를 로컬에 다운로드/클론
- 터미널에서 프로젝트 디렉터리로 이동해 실행:
  ```bash
  python main.py
  ```
  또는 `run.bat`을 더블 클릭.

- **3. 포팅 설정:**
- 칩 종류 선택(베이스 칩과 일치해야 함)
- 필요한 포팅 항목 선택(해당 칩의 기본 항목이 자동 로드되며 전체 선택 가능)
- 출력 형식 선택: ZIP 플래시 패키지 / img 이미지
- (선택) "Magisk 패치"를 체크하고 Magisk APK와 아키텍처(예: arm64) 지정

- **4. 포팅 실행:**
- "원클릭 포팅"을 클릭하고 대화상자에서 선택:
- 베이스의 boot.img와 system.img
- 포팅 소스의 ZIP 플래시 패키지 또는 boot.img + system.img
- 완료될 때까지 기다리면 출력 파일이 `out` 디렉터리에 저장됩니다

<a name="process"></a>
## 포팅 기본 흐름

도구는 다음 단계를 자동으로 수행합니다.

- 포팅 소스 파일을 임시 디렉터리에 풀거나 복사
- 베이스와 소스의 boot.img를 풀고 양쪽 커널 정보를 출력한 뒤 커널/파티션 테이블 교체, SELinux/ADB 설정
- boot.img 재패키징
- 베이스와 소스의 system.img를 풀고 양쪽 시스템 정보를 출력한 뒤 드라이버 교체와 기기 설정 동기화
- 패키지 출력(ZIP 플래시 패키지 또는 img 이미지)
- 임시 파일 정리(base 캐시는 기본 유지, 완료 후 삭제 선택 가능)
- 커널만 포팅(kernel-only) 모드: 1~3단계만 수행하고 boot.img를 출력하며 system 처리는 생략합니다.

<a name="notes"></a>
## 주의 사항

- **1. 호환성 전제:**
- 베이스와 포팅 소스의 칩 아키텍처가 반드시 같아야 하며, 같은 플랫폼/칩 계열(예: 둘 다 MT6739, MT6737)이어야 드라이버가 호환됩니다
- 베이스와 소스의 system 파티션 크기는 비슷한 것이 좋습니다(이미지 생성 실패 방지)

- **2. 버전 제한:**
- 이 도구는 Android 7.1.2 이하(VNDK 없음) 구형 기기를 대상으로 합니다. Android 8.0 이상(VNDK/Treble 있음)은 GSI를 바로 설치하는 것을 권장합니다
- 베이스와 소스의 Android 메이저 버전 차이가 3 이상이면 경고가 표시되며 HAL 인터페이스가 호환되지 않을 수 있습니다

- **3. 위험 안내:**
- 플래싱에는 위험이 따르므로 기기 데이터를 미리 백업하세요
- 테스트 기기에서만 사용하고 상업적 또는 불법 용도로 사용하지 마세요

- **4. 기타:**
- ZIP 플래시 패키지로 출력할 때는 포팅 소스도 ZIP 플래시 패키지만 지원합니다
- 베이스 boot에서 암호화/서명 검증을 제거해 두세요. 이 도구는 제거하지 않습니다

<a name="faq"></a>
## 자주 묻는 질문

- **Q:** "원클릭 포팅"을 클릭하면 버튼만 회색이 되고 다른 반응이 없습니다.
- **A:** 중복 실행 방지 기능이며 백그라운드에서 처리 중입니다. 로그 출력에서 진행 상황을 확인하세요.

- **Q:** ADB 디버깅이 적용되지 않습니다.
- **A:** 도구는 `system/build.prop`의 `ro.debuggable` 등을 우선 수정합니다. 적용되지 않으면 해당 파일을 직접 확인하세요.

- **Q:** 이미지 생성에 실패합니다.
- **A:** `bin` 디렉터리의 도구가 현재 플랫폼과 맞는지 확인하세요(Windows는 `win/x86_64`).

- **Q:** 포팅 후 첫 부팅 화면에서 멈추거나 스피커 소리가 나지 않습니다.
- **A:** 주로 베이스와 소스가 다른 플랫폼이라 드라이버가 호환되지 않는 경우입니다. 같은 칩 계열인지 확인하고 auto 모드나 맞는 프리셋을 우선 사용하세요. 오디오 이상은 오디오 드라이버/파라미터가 베이스에서 교체되었는지 확인하세요.

<a name="disclaimer"></a>
## 면책 조항

이 도구는 ROM 포팅 기술의 학습과 교류 목적에만 사용합니다. 타인의 지식재산권을 침해하거나 기기 제조사 약관을 위반하는 용도로 사용하지 마세요. 이 도구 사용으로 인한 기기 손상, 데이터 손실 등에 대해 개발자는 어떠한 책임도 지지 않습니다.

<a name="screenshots"></a>
## 스크린샷

새 PyQt6 인터페이스(2.0.0.002):

<img width="1250" alt="시스템 포팅" src="screenshots/port.png" />
<img width="1250" alt="LK 경고 제거" src="screenshots/lk.png" />
<img width="1250" alt="OPPO 복호화" src="screenshots/oppo.png" />
<img width="1250" alt="설정 · 업데이트 확인" src="screenshots/settings_update.png" />
<img width="1250" alt="설정 · 공지" src="screenshots/settings_notice.png" />
<img width="1250" alt="설정 · 정보" src="screenshots/settings_about.png" />
<img width="1250" alt="설정 · 의견 및 피드백" src="screenshots/settings_feedback.png" />
<img width="1250" alt="다크 모드 · 시스템 포팅" src="screenshots/port_dark.png" />
<img width="1250" alt="다크 모드 · 업데이트 확인" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="사이드바 · 업데이트 설치 버튼" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## 초기 변경 사항

- build.prop 처리 중 UTF-8이 아닌 문자로 인한 오류 수정
- 별도의 system과 boot 이미지를 img 이미지로 포팅하는 기능 추가
- 출력 로그 설명 개선
- 오류 시 임시 파일이 자동 삭제되지 않고 base 폴더가 남는 문제 수정
- "원클릭 포팅" 버튼을 반복 클릭하면 여러 창이 열리는 문제 수정
- 심볼릭 링크 유실, GDT_CSUM 체크섬, inode bitmap, bootimg 전역 변수 초기화 누락(부팅 불가의 근본 원인) 등 치명적 버그 수정. 하드웨어 드라이버 설정을 최신 MTK 기기(vendor 파티션)에 전면 대응

<a name="recent-updates"></a>
## 최근 업데이트

- **2.0.0.002**(UI 개편: PyQt6 + 성능 최적화)
  - **업데이트 설치 프로그램**: Windows 11에서 자동 업데이트 설치 프로그램이 멈추는 문제를 수정했습니다. `2.0.0.001` 및 이전 버전에서는 앱 내 업데이트 버튼을 사용하지 말고 수동으로 다운로드해 파일을 교체하세요. 설치 프로그램이 이미 멈춘 경우 컴퓨터를 다시 시작하세요. `2.0.0.002`로 업그레이드하면 자동 업데이트가 정상적으로 동작합니다.
  - **성능 최적화**: ZIP과 ext4 풀기/패키징을 멀티스레드로 가속. 풀기 결과, 항목 순서, CRC, 권한 속성은 단일 스레드 버전과 일치합니다.
  - **ZIP 압축 해제/패키징**: `ziputil.decompress`는 항목별 병렬 압축 해제(스레드마다 독립된 `ZipFile` 핸들, 기본 최대 4스레드). `ziputil.compress`는 CRC와 deflate 데이터를 병렬 계산하고 메인 스레드가 원래 순서대로 기록(기본 최대 8스레드). 경로 이탈 검사, 손상된 아카이브 오류 메시지와 미완성 산출물 정리, 심볼릭 링크 표식 왕복, 임시 파일 정리는 그대로 유지됩니다.
  - **ext4 풀기**: `Extractor`는 1MiB 이상 큰 파일을 병렬로 읽고 씁니다(스레드마다 독립 이미지 핸들, 기본 2스레드). 작은 파일, 메타데이터, 심볼릭 링크는 원래 순서대로 처리하며 결과는 단일 스레드 버전과 바이트 단위로 일치합니다.
  - **호환성 수정**: Python 3.10–3.12에서 `ziputil.compress` 병렬 경로가 `ZipInfo`의 비공개 `_compresslevel` 때문에 충돌하는 문제 수정. 병렬/순차 모두 파일명 ASCII 여부에 따라 UTF-8 플래그 설정. 디렉터리를 가리키는 심볼릭 링크 항목 보존. 비root Linux 풀기는 자식 항목을 모두 쓴 뒤 디렉터리 권한을 일괄 기록해 0555 같은 읽기 전용 디렉터리에서 `PermissionError`가 발생하지 않도록 변경.
  - **실측**: Spotpear IoT 도어캠 SP-S200 순정 `system.img`와 포팅 소스 자료에서 여러 번 교차 측정한 중앙값 가속률은 ext4 풀기 약 1.46배(2.21s → 1.52s), 다중 파일 ZIP 압축 해제 약 2.16배(3.02s → 1.40s), ZIP 패키징 약 1.64배(11.94s → 7.28s). 단일 대형 ZIP 항목(소스 내 686MB `system.new.dat` 등)은 항목 단위 직렬 처리의 한계로 풀기 시간이 거의 그대로입니다(약 2.03s).
  - **새 인터페이스**: 메인 UI를 PyQt6로 변경. 왼쪽 리퀴드 글래스 사이드바는 "시스템 포팅/LK 경고 제거/OPPO 복호화/설정". 유리 배경과 선택 캡슐은 정적 비트맵으로 캐시(상시 애니메이션 없음), 탐색 클릭 시 캡슐이 200ms 동안 이동하며 빛줄기가 한 번 지나가고 포커스 사각형은 겹쳐 그리지 않습니다. 페이지는 사이드바 방향으로 세로 슬라이드(270ms), 탐색 호버/선택, 카드, 세그먼트 애니메이션은 부드럽습니다. 마지막 페이지를 기억합니다.
  - **테마와 표시 모드 통일**: 창 배경, 사이드바 유리, 카드, 입력 상자, 로그 패널, 상태 색을 라이트/다크로 통일(어두운 사이드바 + 밝은 콘텐츠 혼합 제거). 설정에 "표시 모드"(시스템 따르기/다크/라이트)를 추가해 즉시 전환하고 저장합니다.
  - **독립 페이지**: LK 경고 제거와 OPPO 복호화를 프리셋 드롭다운에서 독립 페이지로 분리. 시스템 포팅 페이지에는 프리셋 드롭다운(LK/OPPO 가짜 프리셋 제외), 삼상태 전체 선택, 중국어 항목명, Magisk, 출력 형식을 유지합니다. 커널만/Recovery만 모드는 img 출력을 강제하고 일반 프리셋으로 돌아가면 원래 출력 형식을 복원합니다.
  - **설정 센터**: 업데이트 확인(자동 감지/GitHub/Gitee. 버전이 같으면 Gitee, 한쪽이 더 높으면 그쪽 사용), 공지(저장소 `notice.md` 가져오기), 정보(버전, 기능 개요, 저장소 링크, 설정 경로). 새 버전이 있으면 사이드바 버전 카드에 "업데이트 설치" 캡슐이 나타나 "다운로드 중 x% → 검증 중 → 설치 중"으로 진행하며 회전 로딩 애니메이션이 표시됩니다. SHA256은 다운로드한 저장소(Gitee 또는 GitHub)의 `update_sha256`으로 검증하고 통과 후 자동으로 설치합니다.
  - **협업 AI 항목**: "설정 → 정보 → 저자 및 기여자" 대화상자에 "협업 AI" 항목을 추가해 도바오(바이트댄스), DeepSeek(딥시크), GLM(지푸 AI), MiniMax(미니맥스)를 표시합니다. 왼쪽에 동봉된 공식 모델 식별자 원형 아이콘, 이름 아래에 회사명을 작게 표시하며 항목을 클릭하거나 Enter/스페이스로 공식 웹사이트를 엽니다. 아이콘은 LobeHub Icons(MIT)에서 가져왔고 제3자 고지도 갱신했습니다.
  - **다국어**: 렌더링 계층 번역 추가(`porttool/translator.py` + `porttool/translations/*.json` 정적 언어 표, 핵심 코드는 간체 중국어 원문 유지). UI 문구, 로그 상자, CLI 출력을 현재 언어로 표에서 찾아 번역하며 간체 중국어, 번체 중국어, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย를 지원합니다. 설정의 "일반 설정"에 "인터페이스 언어" 드롭다운을 추가(첫 항목 "시스템 따르기"가 기본이며 시스템 로캘로 판별). 변경하면 메인 창을 다시 만들어 즉시 적용하고 저장합니다. CLI에는 선택 인수 `--lang <CODE>`(위치 무관, 생략 시 간체 중국어로 이전 버전과 글자 하나까지 같게 출력, 알 수 없는 언어는 간체로 폴백 후 안내)와 `--list-languages`(지원 12개 언어 코드 나열)를 추가했습니다. `--magisk-apk`는 더 이상 `--patch-magisk`를 암시하지 않습니다(지정하지 않으면 안내만 출력).
  - **기타**: "협업 AI" 항목의 도바오 아이콘을 소비자용 공식 가상 캐릭터(공식 앱 아이콘)로 교체. README "최근 업데이트"는 최근 5개 버전만 유지하고 이전 기록은 [UPDATE_HISTORY.md](UPDATE_HISTORY.md)로 이동했습니다.
  - **설정 저장**: 설정은 사용자 디렉터리 JSON에 원자적으로 기록됩니다(Windows `%APPDATA%\MTKPortTool\settings.json`, Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` 또는 `~/.config/mtk-porttool/settings.json`). 프로그램 디렉터리를 덮어쓰는 업데이트에도 기존 설정이 유지됩니다. "기본 설정 복원"은 확인 절차가 있으며 인터페이스 언어, 업데이트 소스, 시작 시 자동 확인, 시작 페이지, 표시 모드만 초기화합니다.
  - **실행 환경**: Windows는 Python 3.15.3 + PyQt6 6.12.2를 내장해 설치 없이 실행됩니다. `run.bat`은 기본적으로 `pythonw.exe`를 사용해 콘솔 창을 남기지 않습니다(`run.bat --console`은 디버그 콘솔 유지). Linux에서 PyQt6가 없으면 기존 Tk UI로 폴백합니다. CLI 인터페이스와 인수는 그대로 유지됩니다.
- **1.3.7.068**(p 시리즈 수정: LK 백업 소유권 강화 + 6582 카메라 그룹 + libcameracustom 단독 항목)
  - **LK 경고 제거(#49, #50)**: 백업/패치 산출물에 `.meta.json` 소유권 메타데이터를 기록합니다. "검증"/"복원"은 현재 이미지에 속한 백업과 산출물만 사용하고 다른 이미지의 같은 이름 백업은 거부하고 건너뜁니다. 출력 디렉터리는 펌웨어 디렉터리별로 `out/<날짜-시간>-<6자리 디렉터리 지문>/`이 되며 같은 이름 백업은 `_2`, `_3`…으로 저장됩니다. "패치 A"를 꺼도 역어셈블리 불일치 거짓 경고가 나오지 않습니다.
  - **소유권 검증 강화(#53, #54)**: 소유권 판정에 내용 MD5 비교를 추가해 같은 경로의 이미지를 바꾼 뒤에는 이전 백업을 재사용하지 않습니다. 제자리 덮어쓰기/재패치는 자동 백업 여부와 세션을 막론하고 다른 디렉터리의 이전 백업을 인수해 패치 후 MD5를 기록합니다(목록 중복 제거). 원본 이미지 백업이 없을 때 패치된 이미지를 원본 백업으로 오인하지 않습니다. 읽기 전용 검증/복원은 빈 `out/` 디렉터리를 만들지 않습니다.
  - **변환 오류 UI 표시(#52)**: `system.new.dat` 변환 실패 이유(매니페스트 형식 오류, 지원하지 않는 명령, 빈 매니페스트 등)를 UI 로그에 표시하고 미완성 산출물을 정리합니다. CLI 종료 코드는 그대로입니다.
  - **카메라 항목**: 6582 두 프리셋(kernel-3.4.67, kernel-3.4.5)에 `replace.camera` 14개 항목 추가. `replace_cameracustom`(`libcameracustom.so`) 단일 파일 항목을 신설해 실측에서 카메라가 초록으로 치우칠 때 이 라이브러리만 교체하면 해결되므로 카메라가 있는 5개 프리셋에 수록했습니다. `etc/camera` 데이터는 포함하지 않습니다.
  - **문구와 매뉴얼**: 오디오 HAL 항목 설명을 "스피커/녹음이 무음일 때 먼저 시도"로 변경. `TASK_UI_SHELL.md`에 카메라 항목, LK 출력, 소유권 규칙을 동기화했습니다.
  - **검증**: 이번 버전 신규/회귀 49+42+64개 항목 모두 통과(`test_53_fix.py`/`test_54_fix.py`/`test_round.py`). `compileall` 통과. `porttool_cli.py --version`은 `1.3.7.068` 출력.
  - **버전**: 063 + 수정 모듈 5개(`LKPatch.py`/`sdat2img.py`/`utils.py`/`ui.py`/설정 항목) → `1.3.7.068`.
- **1.3.7.063**(누적 수정: 이미지 복구 안전성 + 자동 업데이트 확인 절차 + 흐름 수정 3건)
  - **이미지 복구(#39)**: `fixmoto`는 복사본에서만 동작하며 유효한 특징이 없거나 오프셋이 범위를 벗어나면 원본을 그대로 반환해 사용자의 베이스를 삭제/잘라내지 않습니다. 특징이 일치하면 오프셋부터 파일 끝까지 완전히 씁니다(이전 구현은 15,360바이트만 써서 풀 수 없는 결과물을 만들었습니다). 실패 시 원본 이미지로 되돌리고 임시 산출물을 정리합니다.
  - **자동 업데이트(#40, #43-2, #45)**: 다운로드 검증 후 확인 대화상자를 띄우고 "예"를 선택해야 교체 스크립트를 시작하고 종료합니다. 스크립트는 이전 프로세스가 완전히 끝난 뒤 덮어씁니다. "아니오" 또는 시작 실패 시 업데이트 패키지와 압축 해제 디렉터리를 정리합니다. 이전 백업 디렉터리를 깨끗이 지우지 못하면 먼저 강제 정리하고, 그래도 안 되면 타임스탬프가 붙은 새 디렉터리 이름을 사용합니다.
  - **표시 및 기타(#44, #42, #43, #41)**: 형식 지정자 9곳을 수정해 용량과 진행률이 `27.1 MB`, `512.0/2048.0 MB`로 표시되도록 복원. 큰 이미지는 4MB 청크로 복사(256MB 복사 시 메모리 피크 약 8.3MB). `oppo_metadata`는 명시적 UTF-8 디코딩, brotli 스트림 무결성 검사, 인코딩 탐지 허용 적용. 매뉴얼 버전은 `--version`을 기준으로 함. 중복 정의, 미사용 변수/임포트, 플레이스홀더 없는 f-string 190곳 정리.
  - **흐름 소수정(#46)**: 부팅 이미지가 아니면 중국어 한 줄만 출력. Linux 교체 스크립트는 좀비 상태(Z)로 판정해 약 60초의 불필요한 대기를 제거. brotli 압축 해제는 `.part` 임시 파일 + 원자적 교체로 변경.
  - **검증**: 이번 버전 전용 27/27, 회귀 23/23. 전체 `py_compile`과 `pyflakes` 깨끗함. `porttool_cli.py --version`은 `1.3.7.063` 출력.
  - **버전**: 045 + 수정 모듈 18개(055의 10 + 059의 4 + 063의 4) → `1.3.7.063`.
- **1.3.7.045**(맨 print 빈 줄 회귀 수정)
  - **문제**: #36 수정 후 인자 없는 `print(file=...)` 두 곳(`ui.py:840`의 [OPPO 복호화] 구분선, `utils.py:3150`의 [포팅 시작] 구분선)이 동작하지 않았습니다. 맨 `print`는 줄바꿈만 쓰기 때문에 글자가 있는 `print`가 끝에 쓰는 줄바꿈과 `write` 수준에서 구분되지 않아 "줄 끝 버리기" 로직에 잘못 삭제되었고, 섹션 제목 앞의 빈 줄이 하나 줄었습니다.
  - **방법**: "의도는 발생원에 쓰고 수신 측은 추측하지 않는다" 원칙에 따라 두 곳을 `print('', file=...)`로 변경. `LogLabel` 로직은 한 줄도 바꾸지 않았고 #36에서 검증한 동작을 유지합니다. `porttool_cli.py:227/264`의 맨 `print`는 `TeeLog`(`write`에 `end` 인자 없음)를 거치므로 영향이 없어 수정하지 않았습니다.
  - **검증**: #36/#38 회귀 14/14("GUI 측 맨 print 없음" AST 스캔과 "두 곳이 `print('')`로 변경됨" 2개 항목 추가). 로직 회귀 31/31. 실제 Tk 스모크 18/18. `porttool_cli.py --version`은 `1.3.7.045` 출력.
  - **버전**: 043 + 수정 모듈 2개(`ui.py`/`utils.py`) → `1.3.7.045`.
- **1.3.7.043**(로그 상자 빈 줄 수정 + 릴리스 ZIP 압축률 저하 수정)
  - **문제**: ① `print()`는 두 번 `write`(본문, 줄 끝)하는데 `LogLabel.write`는 매번 무조건 `end='\n'`을 붙여 줄 끝이 두 개의 줄바꿈이 되고 "전체" 보기에서 각 로그 뒤에 빈 줄이 생겼습니다. `symlink_fix.py`/`utils.py`의 `write(x + '\n')`도 마찬가지로 줄바꿈이 하나 더 붙었습니다. ② 릴리스 ZIP을 갱신할 때 변경되지 않은 항목까지 다시 압축해 042 패키지가 040보다 723,616바이트 커졌습니다(`openssl`/`brotli`/`cygwin1.dll`/`libeay32.dll` 등 88개 항목 비대화).
  - **방법**: ① 큐를 `(본문, end)` 짝으로 바꿔 메인 스레드가 넣은 순서대로 처리합니다. 본문이 줄바꿈으로 끝나면 `end`를 추가하지 않고, 본문이 정확히 `\n`이고 앞 조각이 줄바꿈으로 끝났으면 `print`의 줄 끝으로 보고 버립니다. 의도한 빈 줄(`print('')`)은 한 줄 유지하고, `print('\n…')`의 앞 빈 줄과 여러 줄 traceback 구조는 바꾸지 않으며 필터 보기에도 영향이 없습니다. ② 갱신 스크립트는 변경되지 않은 항목의 압축 데이터를 그대로 복사하고(CRC가 같은 이전 패키지 데이터 우선), 변경된 파일만 다시 압축(zlib level 9)합니다.
  - **검증**: 로직 회귀 31/31. 실제 Tk 스모크 18/18. #36 빈 줄 회귀 11/11. 릴리스 ZIP 160개 항목/28,427,006바이트(042보다 724,373바이트 작고 040보다 757바이트 더 작음). 157개 항목은 040 압축 데이터 재사용, 1개는 현재 패키지 재사용, 2개 재압축(`ui.py`/`utils.py`). 항목별 CRC/원본 크기/압축 방식/타임스탬프/내외부 속성/`create_system` 검증, WSL 실제 `unzip -t` 오류 없음, 권한 146×644 + 14×755.
  - **버전**: 042 + 수정 모듈 1개(`ui.py`) → `1.3.7.043`.

> 더 이전 버전의 업데이트 기록은 [UPDATE_HISTORY.md](UPDATE_HISTORY.md)로 옮겼습니다(전체 기록 보관).

<a name="performance"></a>
## 성능 참고

> 기준: 베이스 system 2.8GB + 포팅 소스 system 0.94GB, 전체 포팅(boot+system), img 출력.
> 모델: 총 시간 ≈ 베이스 크기(GB)×1.5s + 포팅 소스 크기(GB)×1.2s + 고정 오버헤드 약 5s. CPU 단일 코어 성능과 디스크 쓰기 속도로 보정합니다.

| 등급 | CPU 예시 | 디스크 | 예상 시간 | 주요 병목 |
|---|---|---|---|---|
| 하이엔드 | i7-13650HX / i9 HX(8코어 이상, P코어 4.5GHz+) | Gen4 NVMe | ~15s | 없음 |
| 상위 미들 | i5-12/13세대 / R5 5세대(6코어) | Gen3 NVMe | ~30~45s | 쓰기 ~1.5GB/s 상한 |
| 미들 | i5-8/10세대 / R5 3세대(4코어) | SATA SSD | 1~1.5분 | 단일 코어 + SSD 쓰기 ~450MB/s |
| 엔트리 | Celeron/구형 Pentium(듀얼 코어) | SATA SSD | 2~3분 | 단일 코어 |
| 로우엔드 | 듀얼 코어 2GHz급 | HDD 7200rpm | 5~10분 | HDD ~100MB/s |
| 하한 | 구형 듀얼 코어 + HDD + 5GB+ 이미지 | HDD | 15~30분 | HDD가 거의 포화 |

**이미지 크기 영향**(같은 기기):

| 베이스 크기 | 하이엔드 | 미들 | 로우엔드 |
|---|---|---|---|
| ~1GB(보급형 ROM) | ~8s | ~40s | 2~4분 |
| ~3GB | ~15s | 1~1.5분 | 5~10분 |
| ~6GB(대형 ROM) | ~25s | 2~3분 | 10~20분 |

**경향:**
- 디스크 > CPU: 이미지가 클수록 디스크 비중이 높아지며 HDD를 SATA SSD로 바꾸면 보통 4~6배 빨라집니다
- 고정 오버헤드 약 5s(boot 흐름/시작/정리)로 작은 이미지일수록 비중이 큼
- 흐름이 순차적이라 멀티 코어를 거의 쓰지 못하며 단일 코어 속도가 핵심
- ZIP 출력은 img보다 img2sdat 차분 계산이 추가됨(약 +10~20%)

<a name="benchmark"></a>
### 실기 테스트

2026-09-26 실측(베이스: 무명 szj 2.8GB + 포팅 소스: 바코드 단말기 bq 0.94GB, 프리셋 mt6572/mt6582/mt6592 kernel-3.4.67, 전체 img 출력):

| 항목 | 값 |
|---|---|
| 기기 | THUNDEROBOT R16 노트북 |
| CPU | Intel Core i7-13650HX(14코어 20스레드, 최대 4.9GHz) |
| 메모리 | 16GB DDR5 4800MHz |
| 디스크 | Crucial P3 Plus 1TB NVMe(Gen4) |
| OS | Windows 11 Pro |
| 풀기(베이스 + 소스 3.7GB) | 4.2s |
| system 포팅(드라이버 교체 + build.prop) | 5.9s |
| 패키징(make_ext4fs 2.79GB + 심볼릭 링크 복구 + 일관성 점검) | 2.5s |
| **총 시간** | **14.8s** |

<a name="contact"></a>
## 개선자 QQ/이메일

3368436451@qq.com

<a name="group"></a>
## 관련 그룹

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
