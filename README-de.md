# ROM-Porting-Tool für MTK-Einsteigergeräte

> **Sprache / Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> Aktuelle Version: **2.0.0.002**

> **Repositorys:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Gitee-Spiegel** (Ausweichzugang für China): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## Inhaltsverzeichnis

- [Projektvorstellung](#project)
- [Danksagung](#credits)
- [KI-Assistenten](#ai)
- [Funktionen](#features)
- [Mehrsprachigkeit](#languages)
- [Unterstützte Voreinstellungen](#presets)
- [Portierungsoptionen](#items)
- [CLI-Brückenschnittstelle](#cli)
- [Systemvoraussetzungen](#env)
- [Anwendung](#usage)
- [Kernablauf der Portierung](#process)
- [Hinweise](#notes)
- [Häufige Fragen](#faq)
- [Haftungsausschluss](#disclaimer)
- [Screenshots](#screenshots)
- [Frühere Änderungen](#early-changes)
- [Letzte Änderungen](#recent-updates)
- [Leistungsreferenz](#performance)
  - [Test auf echtem Gerät](#benchmark)
- [QQ/E-Mail des Verbesserers](#contact)
- [Zugehörige Gruppe](#group)


<a name="project"></a>
## Projektvorstellung

Dieses Tool unterstützt das ROM-Porting für **MTK-Einsteiger-Chips (wie MT65xx und einfache MT67xx)**. Es vereinfacht die Anpassung der boot/system-Images zwischen „Basis-Firmware“ (offizielle ROM des aktuellen Geräts) und „Port-Quelle“ (Ziel-ROM): Dateien werden automatisch ersetzt, Einstellungen synchronisiert und Images neu gepackt. Dadurch sinkt die technische Hürde für ROM-Porting auf Einsteigergeräten.

<a name="credits"></a>
## Danksagung

Vielen Dank an [@affggh](https://github.com/affggh) für die Bereitstellung der Originaldateien; dieses Tool ist eine Weiterentwicklung des ursprünglichen Tools.

Ursprünglicher Autor: [@affggh](https://github.com/affggh)

Ursprung: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- Das reine Recovery-Porting basiert auf dem Branch von [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool).
- Das Werkzeug zum Entfernen von LK-Warnungen wurde aus [@justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch) übernommen.
- Die OPPO-Firmware-Entschlüsselung basiert auf der TIK-Implementierung von [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) (MIT-Basis von bkerler; GPL-3.0-Kompatibilität geprüft und in den Drittanbieterhinweisen vermerkt).
- Ressourcen für Portierungspakete und Hilfe bei Gerätetests: [@KoCleo](https://github.com/KoCleo) ([KoCleo-Ressourcenseite](https://kc.fuquan.moe/)).

<a name="ai"></a>
## KI-Assistenten

Bei UI-Neugestaltung, Funktionsentwicklung, Übersetzung und Qualitätsprüfung arbeiteten folgende KI-Assistenten mit:

| Assistent | Unternehmen | Website |
|---|---|---|
| Doubao | ByteDance | https://www.doubao.com/ |
| DeepSeek | DeepSeek | https://www.deepseek.com/ |
| GLM | Zhipu AI | https://www.zhipuai.cn/ |
| MiniMax | MiniMax | https://www.minimaxi.com/ |

Die offiziellen Symbole sind unter „Einstellungen → Über → Autoren und Mitwirkende → KI-Assistenten“ zu sehen; ein Klick auf einen Eintrag öffnet die Website. Die Symbole stammen von LobeHub Icons (MIT), die Drittanbieterhinweise stehen in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<a name="features"></a>
## Funktionen

- **1. Mehrere Quellen:**
- Port-Quelle: ZIP-Flash-Paket / einzelne boot.img + system.img
- Ausgabeformat: ZIP-Flash-Paket (nur bei ZIP-Quelle) / boot.img + system.img (alle Quellen)

- **2. Automatisiertes Porting:**
- Automatische boot-Image-Bearbeitung: Kernel-Ersatz, Anpassung der fstab-Partitionstabelle, SELinux-Permissive-Modus, ADB-Debugging aktivieren
- Automatische system-Image-Bearbeitung: Treiberdateien ersetzen, Bildschirm-DPI und Rotationsrichtung (`ro.sf.hwrotation`) synchronisieren, Gerätemodell/Zeitzone/Sprache übernehmen
- Optionales Patchen der boot.img mit Magisk
- Liest und zeigt beim Portieren automatisch Basis-/Quellinformationen an (Kernelversion, Android-Version, Chipplattform, Architektur usw.)

- **3. Benutzererfahrung:**
- Schutz vor Doppelklicks: Die Schaltfläche „Portierung mit einem Klick“ wird während der Ausführung deaktiviert, um Konflikte zwischen mehreren Prozessen/Fenstern zu vermeiden
- Optionen unterstützen „Alle auswählen“ / drei Zustände (Teilauswahl zeigt „-“) und flüssiges Scrollen
- Strukturiertes Protokoll: jeder Schritt (boot.img entpacken, Kerneldateien ersetzen usw.) wird übersichtlich angezeigt
- Einzelinstanzschutz: Pro Verzeichnis ist nur eine Instanz erlaubt; beim erneuten Start kann man zum laufenden Fenster wechseln oder eine übrig gebliebene Zustandssperre löschen (nach erzwungenem Beenden wird automatisch übernommen, keine dauerhafte Sperre)
- Ausgabeverzeichnisse mit Zeitstempel: Ergebnisse von Portierung/Patching landen in `out/<Zeitstempel>/` (bei jedem Start neu erzeugt, z. B. `out/20260926-10：26：45/`); die Schaltfläche „Ausgabeverzeichnis öffnen“ unten in jedem Modus öffnet das neueste Verzeichnis

- **4. Voreinstellungen und Automatikerkennung:**
- 7 integrierte Voreinstellungen: mt6572/mt6582/mt6592, G79 (mt6735/mt6737), mt6580/mt8321, Tablet mt8163, **mt6797 (Helio X20/X25)** usw.
- **Unbekannter Chip (Automatik, gleiche Plattform)**: durchsucht die Basis-Firmware und ersetzt Hardwaredateien (firmware/HAL/GPU/Audio/Wi‑Fi/RIL usw.), ohne System-Framework-Bibliotheken anzutasten
- **Nur Kernel (Ausgabe nur boot)**: überspringt die system-Bearbeitung und gibt nur boot.img aus
- **Nur Recovery (Ausgabe nur recovery)**: eigener Ablauf für recovery.img, nur img-Ausgabe ([Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool))
- **LK-Warnungsentfernung (für die meisten Android-Versionen)**: entfernt Orange/Red-Warnungen und die 5-Sekunden-Verzögerung; unterstützt Scannen/Patchen/Prüfen/Wiederherstellen/automatische Sicherung (integriert aus [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch))
- **OPPO-Firmware-Entschlüsselung (für die meisten Android-Versionen)**: erkennt und entschlüsselt die offiziellen Formate OFP / OZIP / OPS; übernimmt das Ausgabeformat (ZIP nutzt direkt die OZIP, img entpackt in Partitions-Images); erkennt unverschlüsselte OZIP (alte realmeUI-1.0-Pakete als .ozip getarnt); enthält openssl / brotli zur Beschleunigung ([ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK))

- **5. Dateisystemreparatur und Selbstprüfung:**
- Symlink-Reparatur (beim Entpacken unter Windows verlorene `!<symlink>`-Markierungen werden in echte Symlinks zurückverwandelt; raw/sparse unterstützt)
- GDT_CSUM-Prüfsummen berechnen (behebt „Structure needs cleaning“ beim Installieren über TWRP)
- `inode bitmap`-Reparatur und automatische Dateisystem-Konsistenzprüfung mit 5 Punkten nach dem Packen

- **6. Cache-Optimierung:**
- Basis-Cache: Entpackergebnis der Basis-system wird per MD5 (blockweise) zwischengespeichert; bei gleichem MD5 und vorhandenem Verzeichnis wird nicht erneut entpackt; Option „Basisverzeichnis nach Abschluss löschen“

- **7. Update-Prüfung:**
- „Nach Updates suchen“ in den Einstellungen unterstützt „Automatisch / GitHub / Gitee“: Automatik fragt beide Repositorys ab, bevorzugt bei gleicher Version Gitee und bei unterschiedlicher Version die Seite mit der höheren Version
- Manuelle Prüfung, Anzeige der Änderungsnotizen als Markdown, Download mit Fortschrittsbalken und SHA256-Prüfung vor der Installation (Bestätigung erforderlich; während laufender Aufgaben gesperrt)
- Bei neuer Version erscheint in der Versionskarte der Seitenleiste die blaue Kapselschaltfläche „Update installieren“: nach Klick „Wird heruntergeladen x%“ → „Wird geprüft“ → „Wird installiert“, jeweils mit drehender Ladeanimation; SHA256 wird gegen `update_sha256` des Download-Repositorys geprüft (Gitee für Gitee-Download, GitHub für GitHub-Download), nach erfolgreicher Prüfung beginnt die Installation automatisch
- Beim Start wird still nach Updates gesucht; ist eine neue Version da, öffnet sich das Update-Fenster; „Ankündigungen“ in den Einstellungen lädt die `notice.md` des Repositorys

- **8. Versionserkennung und Warnungen:**
- Erkennt automatisch die Android-Version (API) von Basis und Port-Quelle; warnt bei Android 8.0+ (mögliches Treble/VNDK) und bei Portierungen über Hauptversionen hinweg

- **9. Neue PyQt6-Oberfläche:**
- Flüssigglas-Seitenleiste links wechselt zwischen „Systemportierung / LK-Warnungsentfernung / OPPO-Entschlüsselung / Einstellungen“; Seiten gleiten vertikal in Richtung der Seitenleiste (270 ms); Glas-Hintergrund und Auswahlkapsel werden als statische Bitmaps zwischengespeichert (keine dauerhafte Animation); beim Klick gleitet die Kapsel in 200 ms zum Ziel und ein Lichtstreifen läuft einmal durch; die letzte Seite wird gemerkt
- Das ganze Fenster nutzt ein einheitliches helles oder dunkles Theme (keine dunkle Leiste mit hellem Inhalt); „Anzeigemodus“ in den Einstellungen: Dem System folgen / Dunkel / Hell, sofort wirksam und gespeichert
- Einstellungen enthalten Update-Suche, Ankündigungen und Über; Einstellungen werden automatisch im Benutzerverzeichnis gespeichert (bleiben bei Programmupdates erhalten); „Standardeinstellungen wiederherstellen“ mit Bestätigung
- Segmentsteuerungen, Zeilenschalter und Log-Filterkapseln werden im Flüssigglas-Stil mit Gleit-/Hover-/Glanzeffekten gezeichnet; „Alle auswählen“ auf der Portierungsseite ist eine Glas-Checkbox mit drei Zuständen, die Liste passt sich der Inhaltshöhe an (kein großer Leerraum unten); Markdown-Farben von Änderungsnotizen und Ankündigungen folgen dem Theme (keine weißen Flächen im Dunkelmodus); das Protokoll gliedert Überschriften, Listen, Zitate, Fett und Inline-Code (Warnungen gelb, Fehler rot)
- Hoher DPI: Der Qt6-Pfad setzt vor dem Erzeugen von QApplication explizit PassThrough für fraktionale Skalierung; unter Windows aktiviert Qt automatisch PerMonitorV2 (bei 150 % gemessen: DPR=1,5)
- Adaptive Fenstergröße: Start- und Mindestgröße passen sich beim Start an den verfügbaren Bildschirmbereich an (Standard 1250×830 / Minimum 1080×720; 1080p@150 % auf 1248×616, Untergrenze 960×600); bei schmalen Fenstern bricht der Anzeigemodus um und der Update-Bereich scrollt, statt Steuerelemente zu quetschen
- Die alte Tk-Oberfläche bleibt als Rückfalllösung für Linux ohne PyQt6 erhalten; die CLI-Schnittstelle bleibt unverändert

- **10. Mehrsprachigkeit:**
- Oberfläche, Protokolle, Dialoge und CLI unterstützen 12 Sprachen: Vereinfachtes Chinesisch, Traditionelles Chinesisch, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย
- Standardmäßig wird die Systemsprache verwendet; unter „Einstellungen → Allgemeine Einstellungen → Oberflächensprache“ kann man sie manuell wählen; das Fenster wird sofort neu aufgebaut und die Wahl gespeichert
- Die CLI unterstützt `--lang <CODE>` für die Ausgabesprache und `--list-languages` zum Auflisten der unterstützten Sprachcodes

<a name="languages"></a>
## Mehrsprachigkeit

Das Tool enthält 12 Oberflächen- und Protokollsprachen. Standardmäßig folgt es der Systemsprache, kann aber unter „Einstellungen → Allgemeine Einstellungen → Oberflächensprache“ manuell eingestellt werden. Nach dem Wechsel wird das Hauptfenster sofort mit aktueller Seite und Fensterposition neu aufgebaut; während einer laufenden Aufgabe ist der Wechsel gesperrt. Ohne `--lang` bleibt die CLI-Ausgabe auf Vereinfachtem Chinesisch und damit zu bisherigen Aufrufen kompatibel.

| Sprache | Code | README |
|---|---|---|
| Vereinfachtes Chinesisch | `zh-CN` | [README.md](README.md) |
| Traditionelles Chinesisch | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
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

- `--lang <CODE>`: optionales Argument auf oberster Ebene, unabhängig von der Position, unterstützt gängige Sprach-Aliase; unbekannte Sprachen fallen auf Vereinfachtes Chinesisch zurück und melden dies in der aktiven Sprache.
- `--list-languages`: Gibt die 12 kanonischen Sprachcodes zeilenweise aus und beendet das Programm.
- Änderungsnotizen und die `notice.md`-Ankündigung aus dem Remote-Repository werden im Original angezeigt und nicht automatisch in die Oberflächensprache übersetzt.

<a name="presets"></a>
## Unterstützte Voreinstellungen

11 integrierte Voreinstellungen (Auswahl in der Liste „Chiptyp“):

| Voreinstellung | Beschreibung |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | Klassische Altplattform (Android-4.x–7.x-Einsteigergeräte; hohe Kompatibilität, auch mit Kernel 3.10.35 getestet) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | 3.4.5-Generation ohne SELinux (MT6572/82/92: Binder-Patch im Kernel + cmdline disabled + Modulreihenfolge/fstab) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | Häufige Einsteigergeräte (auch Barcode-Scanner/Terminals) |
| `mt6580/mt8321 (universal, Android 5.1-7.1.2)` | Universelle Einstiegsplattform |
| `mt8163/mt8127/mt8167 (Tablet, Android 5.1-7.1.2)` | Lern-Tablet-Voreinstellung |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | Deka-Core im oberen Einsteigersegment (mit Treibern beider Architekturen) |
| `Unbekannter Chip (Automatik, gleiche Plattform)` | Auto-Modus: durchsucht die Basis-Firmware und erkennt Hardware präzise über die Konfigurationstabelle, ohne das System-Framework anzutasten |
| `LK-Warnungsentfernung (die meisten Android-Versionen, Orange/Red + 5 s Verzögerung)` | Eigenständige Funktion: LK-Warnungspatch (Scannen/Patchen/Prüfen/Wiederherstellen/automatische Sicherung) |
| `OPPO-Firmware-Entschlüsselung (OFP/OZIP/OPS, die meisten Android-Versionen)` | Eigenständige Funktion: Entschlüsselung offizieller OPPO-Firmware (OFP/OZIP/OPS, Ausgabe ZIP oder img) |
| `Nur Recovery (Ausgabe nur recovery)` | Portiert nur recovery.img (eigener Ablauf, nur img-Ausgabe) |
| `Nur Kernel (Ausgabe nur boot)` | Portiert nur boot.img, überspringt die system-Bearbeitung |

<a name="items"></a>
## Portierungsoptionen

In jeder Voreinstellung auswählbare Optionen (unterstützt „Alle auswählen“ / drei Zustände, Teilauswahl zeigt „-“), nach Funktion gruppiert:

**System und Start:**

| Option | Beschreibung |
|---|---|
| Kernel ersetzen kernel | Ersetzt den Kernel der Basis-Firmware durch den der Port-Quelle |
| fstab-Mounttabelle | Passt die Partitionseinbindungen an |
| init-Startskripte | Ersetzt Plattform-init-Skripte (einige Voreinstellungen) |
| SELinux-Permissive-Modus | Deaktiviert SELinux-Enforcing (erhöht die Startwahrscheinlichkeit) |
| ADB-Debugging aktivieren | Setzt `ro.secure=0` / `ro.debuggable=1` / adb |
| Flash-Skript erzeugen | Erzeugt updater-script bei ZIP-Ausgabe |
| Eigenes update-binary | Verwendet das mitgelieferte update-binary |

**Hardware-Treiber:**

| Option | Beschreibung |
|---|---|
| Audio-HAL (hohes Risiko) | Ersetzt audio.primary usw.; zwischen Herstellern sehr unverträglich, standardmäßig aus |
| Audio-Engine/Klangkonfiguration | Sound-Bibliotheken und Konfigurationsdateien |
| TFA-Smart-Verstärker | Verstärkertreiber (bei stummem Lautsprecher relevant) |
| Bluetooth-Herstellerbibliotheken | Bluetooth-HAL/Bibliotheken |
| Kamera-HAL/Bibliotheken | camera HAL |
| Hardware-Firmware | Diverse Hardware-Firmwaredateien |
| GPS-HAL | gps HAL |
| Display-Kompositions-HAL (gralloc) | Zusammen mit hwcomposer tauschen |
| Display-Kompositions-HAL (hwcomposer) | Zusammen mit gralloc tauschen |
| GPU-Treiber Mali | Mali-Grafiktreiber |
| mddb-Sensorkoordinaten | Sensorkoordinatendaten |
| Tastenlayout mtk-kpd | Tastenzuordnung |
| Lautstärketasten-Korrektur | Mappt key2/key4 in Generic.kl auf VOLUME_DOWN/VOLUME_UP (ältere MTK; standardmäßig aus) |
| Energie-HAL | power HAL |
| Basisband-RIL | Mobilfunk-HAL |
| Sensor-HAL | sensors |
| Temperaturkonfiguration .tp | Thermische Tabellen der Basis `system/etc/.tp`, `vendor/etc/.tp` (standardmäßig aktiv, verhindert Startabstürze durch `thermal_manager` mit höheren Temperaturzonen) |
| Vibrations-HAL | vibrator |
| WLAN | WLAN-Dateien |
| Boot-Logo | Startlogo-Bild |
| Automatische Hardwareerkennung gleicher Plattform | Auto-Modus: gezieltes Scannen und Ersetzen nach Konfigurationstabelle |

**Geräteinformationen:**

| Option | Beschreibung |
|---|---|
| Gerätemodell synchronisieren | Gerätemodell (build.prop) |
| Plattform-/Chipinfo synchronisieren | Plattform-/Chipinformationen |
| Zeitzone synchronisieren | Zeitzoneneinstellung |
| Sprache/Region synchronisieren | Sprach-/Regioneinstellung |
| Bildschirm-DPI/Rotation synchronisieren | Bildschirmdichte und Panel-Einbaurichtung (`ro.sf.hwrotation`), verhindert versetzte Anzeige/Touch bei gedrehten Panels |
| China-Netzwerk-/Zeitserver | WLAN-Konnektivitätsprüfung + NTP-Server für China |
| Speicherreparatur Startseite | Behebt Einbindung externen Speichers (nur Voreinstellungen 6572/6582/6592, standardmäßig aktiv) |
| Speicherreparatur Systemseite | Rückfall: ersetzt sdcard/vold, wenn die Startreparatur nicht wirkt (nur Voreinstellungen 6572/6582/6592, standardmäßig aus) |
| Ein-SIM-Konfiguration | Ein-SIM-Konfiguration |
| Zwei-SIM-Konfiguration | Dual-SIM-Konfiguration |

<a name="cli"></a>
## CLI-Brückenschnittstelle

Das Tool enthält eine reine CLI-Brücke `porttool_cli.py` (im selben Verzeichnis wie main.py), damit UI-Hüllen auf anderen Plattformen (**Java / C / C++ / Rust** usw.) die Funktionen wiederverwenden können: Parameter (Voreinstellung, Pfade, Optionsschalter, Ausgabeformat), Protokoll und Ergebnis über stdout (optional `--log-file`), Exit-Codes **0=Erfolg / 1=Argument-/Validierungsfehler / 2=Ausführungsfehler**.

- Unterbefehle: `port` (normal / kernel-only / recovery-only, Ausgabe img oder zip), `lk` (LK-Warnungsentfernung: scan/patch/verify/restore), `fscheck` (Dateisystem-Selbstprüfung), `decrypt` (OPPO-Firmware-Entschlüsselung: OFP/OZIP/OPS), `check-update`; Abfragen auf oberster Ebene: `--chipsets` / `--items` / `--version`
- Sprachen und Abfragen: `--lang <CODE>` wählt die Ausgabesprache, `--list-languages` listet die unterstützten Sprachcodes; ohne `--lang` bleibt die Ausgabe auf Vereinfachtem Chinesisch.

Die vollständige Spezifikation steht in [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md) im selben Verzeichnis (das Handbuch liegt auch im Release-ZIP, sodass es auch beim reinen Release-Download verfügbar ist).

<a name="env"></a>
## Systemvoraussetzungen

- **Windows-Paket ohne Installation**: `bin/win/python315/` enthält Python 3.15.3 embeddable, PyQt6 6.12.2 (Qt 6.12.1, QtWidgets/Svg/Network-Laufzeit) und Tcl/Tk 9.0 (Rückfall für die alte Oberfläche). Doppelklick auf `run.bat` genügt, Python muss nicht separat installiert werden; standardmäßig startet es über `pythonw.exe` ohne Konsole, das Terminalfenster bleibt nicht offen (für Konsolenausgabe `run.bat --console`).
- **Linux / Start aus dem Quellcode**: Python 3.10 oder neuer; die Standardoberfläche benötigt PyQt6 (`pip install PyQt6`), ohne PyQt6 wird automatisch auf die Tk-Oberfläche zurückgefallen, die tkinter voraussetzt.

<a name="usage"></a>
## Anwendung

- **1. Dateien vorbereiten:**
- Basis-Firmware: boot.img + system.img des aktuellen Geräts (aus der offiziellen ROM extrahiert)
- Port-Quelle: ZIP-Flash-Paket der Ziel-ROM oder boot.img + system.img

- **2. Tool starten:**
- Projekt herunterladen oder klonen
- Terminal öffnen, ins Projektverzeichnis wechseln und ausführen:
  ```bash
  python main.py
  ```
  oder `run.bat` doppelklicken.

- **3. Portierung einstellen:**
- Chiptyp wählen (muss zum Chip der Basis-Firmware passen)
- Benötigte Optionen ankreuzen (Standardoptionen des Chips werden automatisch geladen; „Alle auswählen“ möglich)
- Ausgabeformat wählen: ZIP-Flash-Paket / img-Images
- (Optional) „Magisk patchen“ ankreuzen, Magisk-APK und Architektur (z. B. arm64) wählen

- **4. Portierung ausführen:**
- Auf „Portierung mit einem Klick“ klicken und im Dialog wählen:
- boot.img und system.img der Basis-Firmware
- ZIP-Flash-Paket oder boot.img + system.img der Port-Quelle
- Auf Abschluss warten; Ausgabedateien liegen im Verzeichnis `out`

<a name="process"></a>
## Kernablauf der Portierung

Das Tool führt automatisch folgende Schritte aus:

- Dateien der Port-Quelle in ein temporäres Verzeichnis entpacken/kopieren
- boot.img von Basis und Port-Quelle entpacken, Kernelinformationen beider Seiten anzeigen, Kernel/Partitionstabelle ersetzen, SELinux/ADB konfigurieren
- boot.img neu packen
- system.img beider Seiten entpacken, Systeminformationen anzeigen, Treiber ersetzen und Geräteeinstellungen synchronisieren
- Ausgabe packen (ZIP-Flash-Paket oder img-Images)
- Temporäre Dateien löschen (Basis-Cache bleibt standardmäßig; Löschen nach Abschluss kann angekreuzt werden)
- Modus „Nur Kernel“ (kernel-only): führt nur Schritte 1–3 aus und gibt boot.img aus, ohne system-Bearbeitung.

<a name="notes"></a>
## Hinweise

- **1. Kompatibilitätsvoraussetzungen:**
- Chiparchitektur von Basis und Port-Quelle muss übereinstimmen, möglichst gleiche Plattform/Chipfamilie (z. B. beide MT6739, MT6737), damit Treiber kompatibel sind
- Größe der system-Partition sollte bei beiden Seiten ähnlich sein, um Fehler beim Image-Erstellen zu vermeiden

- **2. Versionsgrenzen:**
- Das Tool richtet sich an ältere Geräte mit Android 7.1.2 oder älter (ohne VNDK); für Android 8.0+ (mit VNDK/Treble) empfiehlt sich direkt ein GSI
- Bei Unterschied der Android-Hauptversion ≥3 wird gewarnt; HAL-Schnittstellen können unverträglich sein

- **3. Risikohinweis:**
- Flashen birgt Risiken; vorher Daten sichern
- Nur auf Testgeräten verwenden, nicht für kommerzielle oder illegale Zwecke

- **4. Sonstiges:**
- Für ZIP-Flash-Ausgabe muss auch die Port-Quelle ein ZIP-Flash-Paket sein
- Stellen Sie sicher, dass Verschlüsselung/Signaturprüfung der Basis-boot entfernt wurde; das Tool übernimmt das nicht

<a name="faq"></a>
## Häufige Fragen

- **Q:** Nach Klick auf „Portierung mit einem Klick“ wird die Schaltfläche grau, sonst passiert nichts?
- **A:** Das ist der Schutz vor Doppelausführung; das Tool arbeitet im Hintergrund, den Fortschritt sehen Sie im Protokoll.

- **Q:** ADB-Debugging wirkt nicht?
- **A:** Das Tool ändert zuerst `ro.debuggable` und verwandte Einstellungen in `system/build.prop`; falls es weiterhin nicht wirkt, die Datei manuell prüfen.

- **Q:** Image-Erstellung schlägt fehl?
- **A:** Prüfen, ob die Werkzeuge in `bin` zur aktuellen Plattform passen (Windows: `win/x86_64`).

- **Q:** Nach dem Portieren hängt das Gerät beim ersten Startbildschirm oder der Lautsprecher bleibt stumm?
- **A:** Meist sind Treiber wegen unterschiedlicher Plattformen unverträglich. Gleiche Chipfamilie prüfen und zuerst Auto-Modus oder passende Voreinstellung nutzen; bei Audio prüfen, ob Audiotreiber/-parameter aus der Basis-Firmware übernommen wurden.

<a name="disclaimer"></a>
## Haftungsausschluss

Dieses Tool dient ausschließlich dem Lernen und Austausch über ROM-Porting. Verwenden Sie es nicht zur Verletzung geistigen Eigentums Dritter oder zur Verletzung von Geräteherstellervereinbarungen. Der Entwickler übernimmt keine Haftung für Geräteschäden, Datenverlust oder andere Folgen der Nutzung.

<a name="screenshots"></a>
## Screenshots

Neue PyQt6-Oberfläche (2.0.0.002):

<img width="1250" alt="Systemportierung" src="screenshots/port.png" />
<img width="1250" alt="LK-Warnungsentfernung" src="screenshots/lk.png" />
<img width="1250" alt="OPPO-Entschlüsselung" src="screenshots/oppo.png" />
<img width="1250" alt="Einstellungen · Nach Updates suchen" src="screenshots/settings_update.png" />
<img width="1250" alt="Einstellungen · Ankündigungen" src="screenshots/settings_notice.png" />
<img width="1250" alt="Einstellungen · Über" src="screenshots/settings_about.png" />
<img width="1250" alt="Einstellungen · Feedback & Anregungen" src="screenshots/settings_feedback.png" />
<img width="1250" alt="Dunkler Modus · Systemportierung" src="screenshots/port_dark.png" />
<img width="1250" alt="Dunkler Modus · Nach Updates suchen" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="Seitenleiste · Update installieren-Schaltfläche" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## Frühere Änderungen

- Fehler bei build.prop mit Nicht-UTF-8-Zeichen behoben
- Portieren einzelner system- und boot-Images in img-Images ergänzt
- Beschreibungen im Ausgabeprotokoll verbessert
- Problem behoben, dass temporäre Dateien bei Fehlern nicht automatisch gelöscht und der base-Ordner übersehen wurde
- Problem behoben, dass wiederholte Klicks auf „Portierung mit einem Klick“ mehrere Fenster öffneten
- Kritische Fehler behoben: verlorene Symlinks, GDT_CSUM-Prüfsumme, `inode bitmap`, nicht zurückgesetzte bootimg-Globals (Ursache für Boot-Hänger); Hardware-Treiberkonfigurationen umfassend an moderne MTK-Geräte (vendor-Partition) angepasst

<a name="recent-updates"></a>
## Letzte Änderungen

- **2.0.0.002** (neue PyQt6-Oberfläche + Leistungsoptimierung)
  - **Update-Installer**: Das Hängenbleiben des Auto-Update-Installers unter Windows 11 wurde behoben. Benutzer von `2.0.0.001` und älteren Versionen müssen die Dateien manuell herunterladen und ersetzen, statt die Update-Schaltfläche in der App zu verwenden; falls der Installer bereits hängt, starten Sie den Computer neu. Nach dem Update auf `2.0.0.002` funktioniert die automatische Aktualisierung wieder normal.
  - **Leistung**: ZIP- und ext4-Entpacken/Packen multithreaded; Ergebnisse, Eintragsreihenfolge, CRC und Berechtigungsattribute identisch zur Einzelthread-Version.
  - **ZIP**: `ziputil.decompress` entpackt Einträge parallel (jeder Thread mit eigenem `ZipFile`-Handle, standardmäßig bis 4 Threads); `ziputil.compress` berechnet CRC und Deflate-Daten parallel, der Hauptthread schreibt in Originalreihenfolge (standardmäßig bis 8 Threads). Pfad-Traversal-Prüfung, lokalisierte Fehler bei beschädigten Archiven samt Aufräumen halber Dateien, Symlink-Markierungen und Temp-Dateibereinigung bleiben erhalten.
  - **ext4-Entpacken**: `Extractor` liest/schreibt Dateien ≥1 MiB parallel (eigenes Image-Handle pro Thread, standardmäßig 2 Threads); kleine Dateien, Metadaten und Symlinks bleiben in Originalreihenfolge; Ergebnis bytegleich zur Einzelthread-Version.
  - **Kompatibilitätskorrekturen**: Absturz von `ziputil.compress` im Parallelpfad auf Python 3.10–3.12 wegen privatem `_compresslevel` von `ZipInfo` behoben; paralleler/sequenzieller Pfad setzt das UTF-8-Flag je nach ASCII-Dateiname; Symlink-Einträge auf Verzeichnisse bleiben erhalten; Entpacken unter Linux ohne root schreibt Verzeichnisrechte erst nach den Kindeinträgen zurück, um `PermissionError` bei Nur-Lese-Verzeichnissen wie 0555 zu vermeiden.
  - **Messungen**: Auf dem Original-`system.img` des IoT-Geräts Spotpear SP-S200 und Material der Port-Quelle ergaben abwechselnde Messreihen median etwa 1,46× beim ext4-Entpacken (2,21s → 1,52s), 2,16× beim Entpacken vieler ZIP-Dateien (3,02s → 1,40s) und 1,64× beim ZIP-Packen (11,94s → 7,28s); ein einzelner großer ZIP-Eintrag (wie `system.new.dat` mit 686MB in der Quelle) ist durch serielle Verarbeitung begrenzt und bleibt praktisch gleich (ca. 2,03s).
  - **Neue Oberfläche**: Haupt-UI auf PyQt6 umgestellt, links eine Flüssigglas-Seitenleiste „Systemportierung / LK-Warnungsentfernung / OPPO-Entschlüsselung / Einstellungen“. Glas-Hintergrund und Auswahlkapsel als statische Bitmaps zwischengespeichert (keine Daueranimation); bei Navigationsklick gleitet die Kapsel in 200ms, ein Lichtstreifen läuft einmal durch, kein überlagertes Fokus-Rechteck; Seiten gleiten vertikal in Richtung der Leiste (270ms), Hover-/Auswahl-, Karten- und Segmentanimationen sind weich; letzte Seite wird gemerkt.
  - **Einheitliches Theme und Anzeigemodus**: Fensterhintergrund, Seitenleisten-Glas, Karten, Eingabefelder, Log-Panel und Statusfarben in Hell/Dunkel abgestimmt (keine dunkle Leiste mit hellem Inhalt); Einstellungen ergänzen „Anzeigemodus“: Dem System folgen / Dunkel / Hell, sofortige Umstellung und Speicherung.
  - **Eigene Seiten**: LK-Warnungsentfernung und OPPO-Entschlüsselung aus der Voreinstellungsliste in eigene Seiten ausgelagert; die Portierungsseite behält die Voreinstellungsliste (ohne LK/OPPO-Pseudoeinstellungen), Drei-Zustände-Auswahl, chinesische Optionsnamen, Magisk und Ausgabeformat; Nur-Kernel/Nur-Recovery erzwingen img-Ausgabe, beim Zurückwechseln wird das vorherige Ausgabeformat wiederhergestellt.
  - **Einstellungszentrum**: Nach Updates suchen (Automatik / GitHub / Gitee; bei gleicher Version Gitee, bei unterschiedlicher die höhere Seite), Ankündigungen (lädt `notice.md` des Repositorys), Über (Version, Funktionsübersicht, Repository-Links, Konfigurationspfad). Bei neuer Version erscheint in der Versionskarte der Seitenleiste die Kapsel „Update installieren“: „Wird heruntergeladen x%“ → „Wird geprüft“ → „Wird installiert“ mit drehender Animation; SHA256 gegen `update_sha256` des Download-Repositorys (Gitee oder GitHub), nach erfolgreicher Prüfung automatische Installation.
  - **Bereich KI-Assistenten**: Dialog „Einstellungen → Über → Autoren und Mitwirkende“ enthält nun „KI-Assistenten“ mit Doubao (ByteDance), DeepSeek, GLM (Zhipu AI), MiniMax; links runde Symbole der offiziellen Modelle aus dem Paket, unter dem Namen klein der Firmenname; Klick auf den Eintrag oder Enter/Leertaste öffnet die Website; Symbole von LobeHub Icons (MIT), Drittanbieterhinweise aktualisiert.
  - **Mehrsprachigkeit**: Übersetzungsschicht in der Darstellung ergänzt (`porttool/translator.py` + statische Tabellen `porttool/translations/*.json`, Kern bleibt auf Vereinfachtem Chinesisch), UI-Texte, Log-Feld und CLI-Ausgabe werden nach aktiver Sprache übersetzt; unterstützt Vereinfachtes/Traditionelles Chinesisch, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย. „Allgemeine Einstellungen“ ergänzt Liste „Oberflächensprache“ (erster Punkt „Dem System folgen“ als Standard, aus System-Locale erkannt); Wechsel baut das Hauptfenster sofort neu auf und speichert. CLI ergänzt optional `--lang <CODE>` (positionsunabhängig; ohne Angabe bleibt die Ausgabe wie bisher zeichengleich auf Vereinfachtem Chinesisch; unbekannte Sprache fällt mit Hinweis darauf zurück) und `--list-languages` (listet 12 Sprachcodes); `--magisk-apk` aktiviert `--patch-magisk` nicht mehr stillschweigend (ohne Angabe nur Hinweis).
  - **Sonstiges**: Doubao-Avatar im Bereich „KI-Assistenten“ auf offizielle Consumer-Darstellung (offizielles App-Symbol) umgestellt; „Letzte Änderungen“ im README enthält nur die letzten 5 Versionen, ältere Einträge liegen in [UPDATE_HISTORY.md](UPDATE_HISTORY.md).
  - **Einstellungsspeicherung**: Einstellungen werden atomar als JSON im Benutzerverzeichnis gespeichert (Windows `%APPDATA%\MTKPortTool\settings.json`; Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` oder `~/.config/mtk-porttool/settings.json`) und gehen bei Programmupdates nicht verloren; „Standardeinstellungen wiederherstellen“ fragt nach und setzt nur Oberflächensprache, Update-Quelle, automatische Prüfung beim Start, Startseite und Anzeigemodus zurück.
  - **Laufzeitumgebung**: Windows enthält Python 3.15.3 + PyQt6 6.12.2, keine Installation nötig; `run.bat` startet standardmäßig über `pythonw.exe` ohne Konsole (`run.bat --console` behält Debug-Konsole); Linux ohne PyQt6 fällt auf alte Tk-Oberfläche zurück; CLI-Schnittstelle und Argumente bleiben unverändert.
- **1.3.7.068** (p-Serie: Zuordnungssicherung für LK-Backups + 6582-Kameragruppe + Einzeloption libcameracustom)
  - **LK-Warnungsentfernung (#49, #50)**: Backups/Patch-Ergebnisse schreiben Eigentums-Metadaten `.meta.json`; „Prüfen“/„Wiederherstellen“ nutzen nur Backups und Ergebnisse des aktuellen Images, gleichnamige Backups anderer Images werden abgelehnt und übersprungen; Ausgabeverzeichnis je Firmware-Verzeichnis `out/<Datum-Uhrzeit>-<6-stelliger Verzeichnis-Fingerabdruck>/`, gleichnamige Backups als `_2`, `_3`…; Deaktivieren von „Patch A“ erzeugt keine falsche Disassembly-Abweichungsmeldung mehr.
  - **Zuordnungssicherung (#53, #54)**: Prüfung vergleicht zusätzlich Inhalts-MD5, daher werden alte Backups nach Bildwechsel am selben Pfad nicht übernommen; Überschreiben an Ort und Stelle/erneutes Patchen übernimmt alte Backups aus anderen Verzeichnissen unabhängig von Auto-Backup und Sitzung und ergänzt den MD5 nach dem Patch (Liste ohne Duplikate); fehlt das Backup des Original-Images, wird ein gepatchtes Image nicht als Original-Backup verwechselt; schreibgeschütztes Prüfen/Wiederherstellen erzeugt kein leeres `out/`.
  - **Konvertierungsfehler in der UI (#52)**: Gründe für Fehler bei `system.new.dat` (Manifestformat, nicht unterstützter Befehl, leeres Manifest usw.) erscheinen im UI-Protokoll, halbe Dateien werden aufgeräumt, CLI-Exit-Codes bleiben gleich.
  - **Kameraoptionen**: Beide 6582-Voreinstellungen (kernel-3.4.67, kernel-3.4.5) erhalten 14 `replace.camera`-Optionen; neue Einzeldatei-Option `replace_cameracustom` (`libcameracustom.so`): In Tests genügte der Tausch dieser Bibliothek bei grünstichiger Kamera, daher in 5 Kamera-Voreinstellungen aufgenommen; `etc/camera`-Daten nicht enthalten.
  - **Texte und Handbuch**: Audio-HAL-Beschreibung nun „bei stummem Lautsprecher/Aufnahme zuerst versuchen“; `TASK_UI_SHELL.md` synchronisiert Kamerapunkte, LK-Ausgabe und Zuordnungsregeln.
  - **Prüfung**: Neue/Regressionsprüfungen 49+42+64 bestanden (`test_53_fix.py` / `test_54_fix.py` / `test_round.py`); `compileall` bestanden; `porttool_cli.py --version` gibt `1.3.7.068` aus.
  - **Version**: 063 + 5 Korrekturmodule (`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / Konfigurationsoptionen) → `1.3.7.068`.
- **1.3.7.063** (Sammelkorrekturen: Sicherheit der Image-Reparatur + Bestätigungsablauf der Selbstaktualisierung + 3 kleine Ablaufkorrekturen)
  - **Image-Reparatur (#39)**: `fixmoto` arbeitet nur auf einer Kopie; ohne gültige Signatur oder mit Offset außerhalb des Bereichs wird das Original unverändert zurückgegeben, die Basis-Firmware des Nutzers also weder gelöscht noch abgeschnitten; bei Treffer wird vom Offset bis zum Dateiende geschrieben (alte Implementierung schrieb nur 15.360 Bytes, Ergebnis nicht entpackbar); bei Fehler Rückgabe des Original-Images und Aufräumen der Temp-Dateien.
  - **Selbstaktualisierung (#40, #43-2, #45)**: nach Download und Prüfung erscheint ein Bestätigungsdialog; nur „Ja“ startet das Ersetzungsskript und beendet sich; das Skript wartet auf das echte Ende des alten Prozesses; „Nein“ oder Startfehler räumt Updatepaket und Entpackverzeichnis auf; lässt sich das alte Backup-Verzeichnis nicht sauber löschen, wird es zuerst erzwungen geleert, andernfalls ein neuer Name mit Zeitstempel verwendet.
  - **Anzeige und Sonstiges (#44, #42, #43, #41)**: 9 Formatbezeichner korrigiert, Anzeige von `27.1 MB` und `512.0/2048.0 MB` wiederhergestellt; große Images in 4-MB-Blöcken kopiert (Speicherspitze bei 256 MB Kopie ca. 8,3 MB); `oppo_metadata` dekodiert explizit UTF-8, prüft brotli-Stream-Integrität und toleriert Kodierungserkennung; Handbuchversion aus `--version`; doppelte Definitionen, ungenutzte Variablen/Importe und 190 f-string-Präfixe ohne Platzhalter bereinigt.
  - **Ablaufkorrekturen (#46)**: Nicht-Boot-Images zeigen nur eine chinesische Zeile; Linux-Ersetzungsskript prüft Zombie-Zustand (Z), wartet nicht mehr ca. 60 Sekunden umsonst; brotli-Entpacken nutzt `.part`-Temp-Datei + atomaren Austausch.
  - **Prüfung**: Fachprüfungen 27/27, Regression 23/23; vollständiges `py_compile` und `pyflakes` sauber; `porttool_cli.py --version` gibt `1.3.7.063` aus.
  - **Version**: 045 + 18 Korrekturmodule (10 aus 055 + 4 aus 059 + 4 aus 063) → `1.3.7.063`.
- **1.3.7.045** (Behebung der Leerzeilen-Regression bei nacktem print)
  - **Problem**: Nach Korrektur #36 funktionierten zwei argumentlose `print(file=...)` nicht mehr (Trenner [OPPO-Entschlüsselung] in `ui.py:840`, [Portierung starten] in `utils.py:3150`) — ein nackter `print` schreibt nur einen Zeilenumbruch, der auf `write`-Ebene identisch mit dem abschließenden Umbruch eines Text-prints ist, und wurde von der Logik „Zeilenende verwerfen“ fälschlich entfernt; vor der Abschnittsüberschrift fehlte eine Leerzeile.
  - **Lösung**: Nach dem Prinzip „Absicht an der Quelle ausdrücken, Empfänger rät nicht“ wurden beide Stellen zu `print('', file=...)` geändert; die `LogLabel`-Logik blieb unverändert, das in #36 geprüfte Verhalten bleibt. Nackte `print` in `porttool_cli.py:227/264` laufen über `TeeLog` (`write` ohne `end`-Parameter), sind nicht betroffen und blieben unverändert.
  - **Prüfung**: Regression #36/#38 14/14 (AST-Scan „kein nackter print auf GUI-Seite“ und Prüfung „beide Stellen auf `print('')` geändert“ ergänzt); Logik-Regression 31/31; echter Tk-Smoke-Test 18/18; `porttool_cli.py --version` gibt `1.3.7.045` aus.
  - **Version**: 043 + 2 Korrekturmodule (`ui.py` / `utils.py`) → `1.3.7.045`.
- **1.3.7.043** (Leerzeilen im Logfeld + Kompressionsraten-Regression des Release-ZIP)
  - **Problem**: ① `print()` ruft `write` zweimal auf (Text und Zeilenende), `LogLabel.write` hängte aber immer `end='\n'` an, sodass der Umbruch doppelt wurde und in der Ansicht „Alle“ nach jeder Zeile eine Leerzeile stand; `write(x + '\n')` in `symlink_fix.py`/`utils.py` bekam ebenfalls einen zusätzlichen Umbruch. ② Beim Aktualisieren des Release-ZIP wurden auch unveränderte Einträge neu komprimiert, Paket 042 wurde 723.616 Bytes größer als 040 (`openssl`/`brotli`/`cygwin1.dll`/`libeay32.dll` und weitere 88 Einträge wuchsen).
  - **Lösung**: ① Warteschlange speichert Paare `(Text, end)`, der Hauptthread verarbeitet sie in Eingabereihenfolge: endet der Text bereits mit Umbruch, wird kein `end` angehängt; ist der Text genau `\n` und der vorige Block endete mit Umbruch, gilt er als Zeilenende des `print` und wird verworfen. Beabsichtigte Leerzeilen (`print('')`) bleiben, führende Leerzeile von `print('\n…')` und mehrzeilige Tracebacks bleiben unverändert, Filteransichten sind nicht betroffen. ② Aktualisierungsskript kopiert bereits komprimierte Daten unveränderter Einträge (bevorzugt alte Paketdaten mit gleicher CRC) und komprimiert nur geänderte Dateien neu (zlib level 9).
  - **Prüfung**: Logik-Regression 31/31; echter Tk-Smoke 18/18; Leerzeilen-Regression #36 11/11; Release-ZIP 160 Einträge / 28.427.006 Bytes (724.373 Bytes kleiner als 042 und 757 Bytes kleiner als 040), 157 Einträge nutzten 040-Kompressionsdaten, 1 aktuelle Paketdaten, 2 neu komprimiert (`ui.py`/`utils.py`); prüfen je Eintrag CRC/Originalgröße/Kompressionsmethode/Zeitstempel/interne und externe Attribute/`create_system`; echtes WSL-`unzip -t` fehlerfrei; Rechte 146×644 + 14×755.
  - **Version**: 042 + 1 Korrekturmodul (`ui.py`) → `1.3.7.043`.

> Ältere Versionshinweise wurden nach [UPDATE_HISTORY.md](UPDATE_HISTORY.md) verschoben (enthält die gesamte Historie).

<a name="performance"></a>
## Leistungsreferenz

> Schätzbasis: system der Basis-Firmware 2,8 GB + system der Quelle 0,94 GB, vollständiges Porting (boot+system), img-Ausgabe.
> Modell: Gesamtzeit ≈ Größe Basis (GB)×1,5 s + Größe Quelle (GB)×1,2 s + fester Aufwand ca. 5 s, angepasst nach Einzelkernleistung und Festplattenschreibgeschwindigkeit.

| Klasse | CPU-Beispiel | Datenträger | Geschätzte Zeit | Hauptengpass |
|---|---|---|---|---|
| Oberklasse | i7-13650HX / i9 HX (8+ Kerne, P-Kerne 4,5 GHz+) | Gen4 NVMe | ~15 s | keiner |
| Obere Mittelklasse | i5 12./13. Gen / R5 5. Gen (6 Kerne) | Gen3 NVMe | ~30–45 s | Schreibgrenze ~1,5 GB/s |
| Mittelklasse | i5 8./10. Gen / R5 3. Gen (4 Kerne) | SATA SSD | 1–1,5 min | Einzelkern + SSD-Schreiben ~450 MB/s |
| Einstieg | Celeron/alter Pentium (2 Kerne) | SATA SSD | 2–3 min | Einzelkern |
| Niedrig | 2 Kerne 2 GHz | HDD 7200 rpm | 5–10 min | HDD ~100 MB/s |
| Untergrenze | alte 2 Kerne + HDD + 5-GB+-Image | HDD | 15–30 min | HDD fast ausgelastet |

**Einfluss der Imagegröße** (gleiche Maschine):

| Größe der Basis-Firmware | Oberklasse | Mittelklasse | Niedrig |
|---|---|---|---|
| ~1 GB (Einsteiger-ROM) | ~8 s | ~40 s | 2–4 min |
| ~3 GB | ~15 s | 1–1,5 min | 5–10 min |
| ~6 GB (große ROM) | ~25 s | 2–3 min | 10–20 min |

**Muster:**
- Datenträger > CPU: je größer das Image, desto höher der Datenträgeranteil; HDD auf SATA SSD bringt meist 4–6×
- Fester Aufwand ca. 5 s (Boot-Ablauf/Start/Aufräumen), bei kleinen Images anteilig höher
- Der Ablauf ist seriell, mehrere Kerne werden kaum genutzt; Einzelkerntempo ist entscheidend
- ZIP-Ausgabe fügt die img2sdat-Differenzberechnung gegenüber img hinzu (~+10–20 %)

<a name="benchmark"></a>
### Test auf echtem Gerät

Gemessen am 26.09.2026 (Basis: no-name szj 2,8 GB + Port-Quelle: Barcode-Terminal bq 0,94 GB, Voreinstellung mt6572/mt6582/mt6592 kernel-3.4.67, vollständige img-Ausgabe):

| Punkt | Wert |
|---|---|
| Maschine | THUNDEROBOT R16 Notebook |
| CPU | Intel Core i7-13650HX (14 Kerne / 20 Threads, bis 4,9 GHz) |
| Speicher | 16 GB DDR5 4800 MHz |
| Datenträger | Crucial P3 Plus 1 TB NVMe (Gen4) |
| System | Windows 11 Pro |
| Entpacken (Basis + Quelle 3,7 GB) | 4,2 s |
| system-Portierung (Treibertausch + build.prop) | 5,9 s |
| Packen (make_ext4fs 2,79 GB + Symlink-Reparatur + Konsistenzprüfung) | 2,5 s |
| **Gesamt** | **14,8 s** |

<a name="contact"></a>
## QQ/E-Mail des Verbesserers

3368436451@qq.com

<a name="group"></a>
## Zugehörige Gruppe

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
