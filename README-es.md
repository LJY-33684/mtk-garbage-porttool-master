# Herramienta de port de ROM para dispositivos MTK de gama baja

> **Idioma / Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> Versión actual: **2.0.0.002**

> **Repositorios:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Espejo en Gitee** (alternativa para China): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## Índice

- [Presentación del proyecto](#project)
- [Agradecimientos](#credits)
- [IA colaborativa](#ai)
- [Características](#features)
- [Compatibilidad con varios idiomas](#languages)
- [Ajustes predefinidos compatibles](#presets)
- [Elementos del port](#items)
- [Interfaz CLI de puente](#cli)
- [Requisitos de entorno](#env)
- [Pasos de uso](#usage)
- [Proceso básico del port](#process)
- [Notas](#notes)
- [Preguntas frecuentes](#faq)
- [Descargo de responsabilidad](#disclaimer)
- [Capturas de pantalla](#screenshots)
- [Cambios iniciales](#early-changes)
- [Actualizaciones recientes](#recent-updates)
- [Referencia de rendimiento](#performance)
  - [Prueba en dispositivo real](#benchmark)
- [QQ/correo del autor de mejoras](#contact)
- [Grupo relacionado](#group)


<a name="project"></a>
## Presentación del proyecto

Esta es una herramienta de apoyo al port de ROM para **chips MTK de gama baja (como MT65xx y MT67xx básicos)**. Simplifica la adaptación de las imágenes boot/system entre el "firmware base (ROM oficial del dispositivo actual)" y la "fuente del port (ROM de destino)": automatiza la sustitución de archivos, la sincronización de ajustes, el reempaquetado de imágenes y otras tareas tediosas, reduciendo la barrera técnica del port de ROM en dispositivos de gama baja.

<a name="credits"></a>
## Agradecimientos

Gracias a [@affggh](https://github.com/affggh) por compartir los archivos originales; esta herramienta es una mejora de la herramienta original.

Autor original: [@affggh](https://github.com/affggh)

Origen inicial: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- El port solo de recovery se basa en la rama de [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool).
- La herramienta de eliminación de avisos de LK se integró desde [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch).
- El descifrado de firmware OPPO se basa en la implementación TIK de [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) (base MIT de bkerler; compatibilidad con GPL-3.0 evaluada y registrada en los avisos de terceros).
- Recursos de los paquetes de port y apoyo en pruebas reales: [@KoCleo](https://github.com/KoCleo) ([sitio de recursos KoCleo](https://kc.fuquan.moe/)).

<a name="ai"></a>
## IA colaborativa

Los siguientes asistentes de IA colaboraron en la reforma de la interfaz, el desarrollo de funciones, la traducción y la revisión de calidad de esta herramienta:

| Asistente | Empresa | Sitio web |
|---|---|---|
| Doubao | ByteDance | https://www.doubao.com/ |
| DeepSeek | DeepSeek | https://www.deepseek.com/ |
| GLM | Zhipu AI | https://www.zhipuai.cn/ |
| MiniMax | MiniMax | https://www.minimaxi.com/ |

Los iconos oficiales se muestran en "Ajustes → Acerca de → Autores y colaboradores → IA colaborativa"; al hacer clic en el elemento se abre su sitio web. Los iconos provienen de LobeHub Icons (MIT) y los avisos de terceros están en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<a name="features"></a>
## Características

- **1. Compatibilidad con varias fuentes:**
- Fuente del port: paquete ZIP para flashear / boot.img + system.img por separado
- Tipo de salida: paquete ZIP para flashear (solo fuente ZIP) / boot.img + system.img (todas las fuentes)

- **2. Port automatizado:**
- Procesamiento automático de la imagen boot: sustitución del kernel, adaptación de la tabla de particiones fstab, modo permisivo de SELinux, activación de depuración ADB
- Procesamiento automático de la imagen system: sustitución de archivos de controladores, sincronización de DPI de pantalla y orientación de rotación (`ro.sf.hwrotation`), modelo/zona horaria/idioma del dispositivo
- Parcheo opcional de boot.img con Magisk
- Lee e imprime automáticamente la información del firmware base y de la fuente del port (versión del kernel, versión de Android, plataforma del chip, arquitectura, etc.)

- **3. Experiencia de uso:**
- Evita clics repetidos: el botón "Port con un clic" se desactiva mientras se ejecuta para evitar conflictos de varios procesos/ventanas
- Los elementos del port admiten seleccionar todo / selección en tres estados (la selección parcial muestra "-") y desplazamiento suave
- Registro estructurado: muestra con claridad cada paso (descomprimir boot.img, sustituir archivos del kernel, etc.) para facilitar la resolución de problemas
- Protección de instancia única: solo se permite una instancia por directorio; al volver a abrir se puede cambiar a la ventana en ejecución o limpiar el bloqueo de estado restante (toma el control automáticamente tras un cierre forzado, sin quedarse bloqueado)
- Directorios de salida con marca de tiempo: los resultados del port/parcheo se guardan en `out/<marca de tiempo>/` (creado en cada inicio con la hora actual, p. ej. `out/20260926-10：26：45/`); el botón "Abrir directorio de salida" al pie de cada modo abre el directorio más reciente

- **4. Ajustes predefinidos y detección automática:**
- 7 ajustes integrados: mt6572/mt6582/mt6592, G79 (mt6735/mt6737), mt6580/mt8321, tableta mt8163, **mt6797 (Helio X20/X25)**, etc.
- **Chip no listado (detección automática de la misma plataforma)**: analiza el firmware base y sustituye archivos de hardware (firmware/HAL/GPU/audio/Wi-Fi/RIL, etc.) sin tocar las bibliotecas del framework del sistema
- **Solo kernel (salida solo boot)**: omite el procesamiento de system y genera solo boot.img
- **Solo Recovery (salida solo recovery)**: flujo independiente para recovery.img, solo salida img (referencia: [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool))
- **Eliminación de avisos de LK (compatible con la mayoría de versiones de Android)**: elimina los avisos Orange/Red y la espera de 5 segundos; admite escanear/aplicar parche/verificar/restaurar/copia de seguridad automática (integrado desde [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch))
- **Descifrado de firmware OPPO (compatible con la mayoría de versiones de Android)**: reconoce y descifra los tres formatos oficiales OFP / OZIP / OPS; reutiliza el tipo de salida (ZIP toma el OZIP directamente / img expande en imágenes de partición); detecta OZIP en texto plano (paquetes antiguos de realmeUI 1.0 disfrazados de .ozip); incluye componentes openssl / brotli para acelerar (referencia: [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK))

- **5. Reparación del sistema de archivos y autoverificación:**
- Reparación de enlaces simbólicos (los marcadores `!<symlink>` perdidos al extraer en Windows vuelven a ser enlaces reales; compatible con raw/sparse)
- Recálculo de la suma de comprobación GDT_CSUM (corrige "Structure needs cleaning" al instalar con TWRP)
- Reparación de `inode bitmap` + autoverificación automática de 5 puntos de consistencia del sistema de archivos después de empaquetar

- **6. Optimización de caché:**
- Caché base: el resultado de extraer system del firmware base se guarda por MD5 (cálculo por bloques); si el MD5 coincide y el directorio existe, se omite volver a extraer; hay opción "Eliminar directorio base al terminar"

- **7. Comprobación de actualizaciones:**
- "Buscar actualizaciones" en Ajustes admite las fuentes "Automático / GitHub / Gitee": el modo automático consulta ambos repositorios y prefiere Gitee si las versiones son iguales, o usa el lado con la versión más alta si difieren
- Comprobación manual, visualización de notas de versión en Markdown, descarga con barra de progreso y verificación SHA256 antes de instalar (requiere confirmación; se bloquea mientras hay una tarea en curso)
- Cuando hay una versión nueva, la tarjeta de versión de la barra lateral muestra el botón cápsula azul "Instalar actualizaciones": al pulsarlo pasa por "Descargando x%" → "Verificando" → "Instalando", con animación giratoria en cada fase; el SHA256 usa `update_sha256` del repositorio origen de la descarga (Gitee si descarga de Gitee, GitHub si descarga de GitHub), y tras verificar pasa automáticamente a la instalación
- Al arrancar comprueba actualizaciones en silencio y, si hay versión nueva, abre la ventana de actualización; "Avisos" en Ajustes obtiene el `notice.md` del repositorio

- **8. Detección de versión y avisos:**
- Detecta automáticamente la versión de Android (API) del firmware base y de la fuente del port; avisa de Android 8.0+ (posible Treble/VNDK) y de ports entre versiones principales distintas

- **9. Nueva interfaz PyQt6:**
- Barra lateral de vidrio líquido a la izquierda que cambia entre "Port del sistema / Eliminación de avisos de LK / Descifrado de OPPO / Ajustes"; las páginas se deslizan en vertical según la dirección de la barra (270 ms); el fondo de vidrio y la cápsula de selección se guardan como mapa de bits estático (sin animación permanente); al pulsar la navegación, la cápsula se desliza en 200 ms hasta el elemento y un brillo recorre una sola vez; recuerda la última página
- Toda la ventana usa un tema claro u oscuro unificado (sin barra oscura mezclada con contenido claro); "Modo de visualización" en Ajustes permite seguir el sistema / oscuro / claro, se aplica al instante y se guarda
- Ajustes incluye buscar actualizaciones, avisos y acerca de; los ajustes se guardan automáticamente en el directorio del usuario (no se pierden al actualizar el directorio del programa) y "Restaurar ajustes predeterminados" pide confirmación
- Los controles segmentados, los interruptores de fila y las cápsulas de filtro de registro se dibujan al estilo de vidrio líquido con animaciones de deslizamiento/ratón/brillo; "Seleccionar todo" en la página del port es una casilla de vidrio de tres estados y la lista de elementos se ajusta a la altura del contenido, sin un gran espacio vacío al final; los colores Markdown de notas de versión y avisos siguen el tema, sin fondos blancos en modo oscuro; el registro muestra títulos, listas, citas, negrita y código en línea por niveles (avisos en amarillo, errores en rojo)
- Compatibilidad con DPI alto: la ruta Qt6 declara explícitamente PassThrough para escalado fraccionario antes de crear QApplication; en Windows Qt activa PerMonitorV2 automáticamente (medido DPR=1,5 al 150 %)
- Ventana adaptativa: al iniciar, los tamaños inicial y mínimo se reducen según el área disponible de la pantalla (predeterminado 1250×830 / mínimo 1080×720; 1080p@150 % baja a 1248×616, límite inferior 960×600); en ventanas estrechas el modo de visualización salta de línea y el área de actualización se desplaza, sin comprimir controles
- La interfaz Tk antigua se mantiene como respaldo en Linux sin PyQt6; la interfaz CLI no cambia

- **10. Compatibilidad con varios idiomas:**
- Interfaz, registros, diálogos y CLI compatibles con 12 idiomas: chino simplificado, chino tradicional, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย
- Por defecto sigue el idioma del sistema, también se puede cambiar en "Ajustes → Ajustes generales → Idioma de la interfaz"; al cambiarlo la ventana se reconstruye de inmediato y el ajuste se guarda
- La CLI admite `--lang <CODE>` para elegir el idioma de salida y `--list-languages` para listar los códigos de idioma compatibles

<a name="languages"></a>
## Compatibilidad con varios idiomas

La herramienta incluye 12 idiomas de interfaz y registro; por defecto sigue el idioma del sistema, pero se puede elegir manualmente en "Ajustes → Ajustes generales → Idioma de la interfaz". Al cambiar, la ventana principal se reconstruye al instante manteniendo la página actual y la posición de la ventana; el cambio se bloquea mientras hay una tarea en ejecución. Si la CLI no recibe `--lang`, la salida sigue en chino simplificado, compatible con las llamadas anteriores.

| Idioma | Código | README |
|---|---|---|
| Chino simplificado | `zh-CN` | [README.md](README.md) |
| Chino tradicional | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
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

- `--lang <CODE>`: argumento opcional de nivel superior, independiente de la posición, acepta alias comunes de idioma; un idioma desconocido vuelve a chino simplificado con un aviso en el idioma actual.
- `--list-languages`: imprime los 12 códigos canónicos de idioma, uno por línea, y termina.
- Las notas de versión y el aviso `notice.md` del repositorio remoto se muestran tal cual y no se traducen automáticamente según el idioma de la interfaz.

<a name="presets"></a>
## Ajustes predefinidos compatibles

La herramienta incluye 11 ajustes (se eligen en la lista "Tipo de chip" de la interfaz):

| Ajuste | Descripción |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | Plataforma antigua clásica (dispositivos Android 4.x–7.x; gran compatibilidad, probada también con kernel 3.10.35) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | Generación 3.4.5 sin SELinux (MT6572/82/92: parche Binder en el kernel + cmdline disabled + orden de módulos/fstab) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | Ajuste común (incluye dispositivos con lector de código de barras/terminales) |
| `mt6580/mt8321 (universal, Android 5.1-7.1.2)` | Plataforma inicial universal |
| `mt8163/mt8127/mt8167 (tableta, Android 5.1-7.1.2)` | Ajuste para tabletas de estudio |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | Diez núcleos de gama alta básica (con controladores de dos arquitecturas) |
| `Chip no listado (detección automática misma plataforma)` | Modo auto: analiza el firmware base e identifica el hardware con precisión mediante la tabla de configuración, sin tocar el framework del sistema |
| `Eliminación de avisos de LK (mayoría de versiones Android, Orange/Red + espera de 5s)` | Función independiente: parche de avisos de LK (escanear/aplicar/verificar/restaurar/copia automática) |
| `Descifrado de firmware OPPO (OFP/OZIP/OPS, mayoría de versiones Android)` | Función independiente: descifrado de firmware oficial OPPO (OFP/OZIP/OPS, salida ZIP o img) |
| `Solo Recovery (salida solo recovery)` | Porta solo recovery.img (flujo independiente, solo salida img) |
| `Solo kernel (salida solo boot)` | Porta solo boot.img, omitiendo el procesamiento de system |

<a name="items"></a>
## Elementos del port

Elementos seleccionables en cada ajuste (admite seleccionar todo / tres estados, la selección parcial muestra "-"), agrupados por función:

**Sistema y arranque:**

| Elemento | Descripción |
|---|---|
| Sustituir kernel | Sustituye el kernel del firmware base por el de la fuente del port |
| Tabla de montaje fstab | Adapta la tabla de montaje de particiones |
| Scripts de inicio init | Sustituye los scripts init de la plataforma (algunos ajustes) |
| Modo permisivo de SELinux | Desactiva SELinux enforcing (mejora la probabilidad de arranque) |
| Activar depuración ADB | Configura `ro.secure=0` / `ro.debuggable=1` / adb |
| Generar script de flasheo | Genera updater-script al producir ZIP |
| update-binary personalizado | Usa el update-binary incluido |

**Controladores de hardware:**

| Elemento | Descripción |
|---|---|
| HAL de audio (alto riesgo) | Sustituye audio.primary, etc.; muy incompatible entre fabricantes, desactivado por defecto |
| Motor de audio/efectos de sonido | Bibliotecas de sonido y archivos de configuración |
| Amplificador inteligente TFA | Controlador del amplificador (relacionado con altavoz sin sonido) |
| Bibliotecas vendor de Bluetooth | HAL/bibliotecas de Bluetooth |
| HAL/bibliotecas de cámara | camera HAL |
| Firmware de hardware | Archivos de firmware de varios componentes |
| GPS HAL | gps HAL |
| HAL de composición de pantalla (gralloc) | Cambiar junto con hwcomposer |
| HAL de composición de pantalla (hwcomposer) | Cambiar junto con gralloc |
| Controlador GPU Mali | Controlador gráfico Mali |
| Coordenadas de sensores mddb | Datos de coordenadas de sensores |
| Diseño de teclas mtk-kpd | Mapa de teclas |
| Corrección de teclas de volumen | Asigna key2/key4 de Generic.kl a VOLUME_DOWN/VOLUME_UP (MTK antiguos; desactivado por defecto) |
| HAL de energía | power HAL |
| RIL de banda base | HAL de red celular |
| HAL de sensores | sensors |
| Configuración térmica .tp | Tablas térmicas `system/etc/.tp` y `vendor/etc/.tp` del firmware base (activado por defecto, evita que `thermal_manager` registre zonas térmicas de versión superior y haga fallar el arranque) |
| HAL de vibración | vibrator |
| Wi-Fi | Archivos relacionados con Wi-Fi |
| Logo de arranque | Imagen del logo de inicio |
| Detección automática de hardware de la misma plataforma | Modo auto: escanea y sustituye con precisión según la tabla de configuración |

**Información del dispositivo:**

| Elemento | Descripción |
|---|---|
| Sincronizar modelo del dispositivo | Modelo del dispositivo (build.prop) |
| Sincronizar plataforma/chip | Información de plataforma/chip |
| Sincronizar zona horaria | Configuración de zona horaria |
| Sincronizar idioma/región | Configuración de idioma/región |
| Sincronizar DPI/rotación de pantalla | Densidad de pantalla y orientación de montaje del panel (`ro.sf.hwrotation`), evita desajustes entre visualización y táctil en paneles girados |
| Servidores de red/hora de China | Prueba de conectividad Wi-Fi + servidores NTP de China |
| Reparación de almacenamiento lado boot | Corrige el montaje del almacenamiento externo (solo ajustes 6572/6582/6592, activado por defecto) |
| Reparación de almacenamiento lado system | Alternativa: sustituye sdcard/vold si la reparación del lado boot no funciona (solo ajustes 6572/6582/6592, desactivado por defecto) |
| Configuración de una SIM | Configuración de una SIM |
| Configuración de dos SIM | Configuración de dos SIM |

<a name="cli"></a>
## Interfaz CLI de puente

La herramienta incluye un puente CLI puro `porttool_cli.py` (en el mismo directorio que main.py) para que interfaces de otras plataformas (**Java / C / C++ / Rust**, etc.) reutilicen sus capacidades: parámetros de entrada (ajuste, rutas, interruptores de elementos, tipo de salida), registros y resultados por stdout (opcionalmente `--log-file`), códigos de salida **0=éxito / 1=error de argumentos·validación / 2=fallo de ejecución**.

- Subcomandos: `port` (normal / kernel-only / recovery-only, salida img o zip), `lk` (eliminación de avisos de LK: scan/patch/verify/restore), `fscheck` (autoverificación del sistema de archivos), `decrypt` (descifrado OPPO: OFP/OZIP/OPS), `check-update`; consultas de nivel superior: `--chipsets` / `--items` / `--version`
- Varios idiomas y consultas: `--lang <CODE>` elige el idioma de salida, `--list-languages` lista los códigos de idioma compatibles; sin `--lang` la salida sigue en chino simplificado.

La especificación completa está en [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md), en el mismo directorio (el manual también se incluye en el ZIP de lanzamiento, por lo que se puede consultar aunque solo se descargue la versión publicada).

<a name="env"></a>
## Requisitos de entorno

- **Paquete de Windows sin instalación**: `bin/win/python315/` ya incluye Python 3.15.3 embeddable, PyQt6 6.12.2 (Qt 6.12.1, componentes QtWidgets/Svg/Network) y Tcl/Tk 9.0 (respaldo de interfaz antigua). Basta con hacer doble clic en `run.bat`, sin instalar Python aparte; por defecto se ejecuta con `pythonw.exe` sin consola, de modo que la ventana del terminal no queda abierta (para ver la salida de consola usa `run.bat --console`).
- **Linux / ejecución desde código fuente**: Python 3.10 o superior; la interfaz predeterminada requiere PyQt6 (`pip install PyQt6`); si falta, vuelve automáticamente a la interfaz Tk, que necesita tkinter.

<a name="usage"></a>
## Pasos de uso

- **1. Preparar archivos:**
- Firmware base: boot.img + system.img del dispositivo actual (extraídos de la ROM oficial)
- Fuente del port: paquete ZIP para flashear de la ROM de destino o boot.img + system.img

- **2. Iniciar la herramienta:**
- Descarga o clona el proyecto en local
- Abre un terminal, entra en el directorio del proyecto y ejecuta:
  ```bash
  python main.py
  ```
  o haz doble clic en `run.bat`.

- **3. Configurar el port:**
- Elige el tipo de chip (debe coincidir con el chip del firmware base)
- Marca los elementos del port necesarios (la herramienta carga los elementos predeterminados del chip; admite seleccionar todo)
- Elige el tipo de salida: paquete ZIP para flashear / imágenes img
- (Opcional) Marca "Aplicar parche Magisk", elige el APK de Magisk y la arquitectura (p. ej. arm64)

- **4. Ejecutar el port:**
- Pulsa "Port con un clic" y selecciona en el diálogo:
- boot.img y system.img del firmware base
- Paquete ZIP para flashear o boot.img + system.img de la fuente del port
- Espera a que termine; los archivos de salida quedan en el directorio `out`

<a name="process"></a>
## Proceso básico del port

La herramienta ejecuta automáticamente estos pasos:

- Descomprime/copia los archivos de la fuente del port a un directorio temporal
- Descomprime el boot.img del firmware base y de la fuente, imprime la información del kernel de ambos lados, sustituye kernel/tabla de particiones y configura SELinux/ADB
- Reempaqueta boot.img
- Descomprime el system.img de ambos lados, imprime la información del sistema, sustituye controladores y sincroniza la configuración del dispositivo
- Empaqueta la salida (paquete ZIP para flashear o imágenes img)
- Limpia archivos temporales (la caché base se conserva por defecto; se puede marcar para borrar al terminar)
- Modo solo kernel (kernel-only): ejecuta solo los pasos 1–3 y genera boot.img, omitiendo el procesamiento de system.

<a name="notes"></a>
## Notas

- **1. Requisitos de compatibilidad:**
- La arquitectura del chip del firmware base y de la fuente del port debe coincidir, preferiblemente la misma plataforma/familia (p. ej. ambos MT6739 o MT6737) para que los controladores sean compatibles
- El tamaño de la partición system de ambos lados debe ser parecido para evitar fallos al generar la imagen

- **2. Límites de versión:**
- La herramienta está pensada para dispositivos antiguos con Android 7.1.2 o inferior (sin VNDK); en Android 8.0+ (con VNDK/Treble) se recomienda instalar GSI directamente
- Si las versiones principales de Android de ambos lados difieren en ≥3, la herramienta avisa; las interfaces HAL pueden ser incompatibles

- **3. Riesgos:**
- Flashear conlleva riesgos; haz copia de seguridad de los datos antes
- Úsala solo en dispositivos de prueba; no para fines comerciales o ilegales

- **4. Otros:**
- Para generar un paquete ZIP para flashear, la fuente del port también debe ser un paquete ZIP para flashear
- Asegúrate de que el boot del firmware base ya tenga eliminada la encriptación/verificación de firma; esta herramienta no lo hace

<a name="faq"></a>
## Preguntas frecuentes

- **Q:** Tras pulsar "Port con un clic", el botón se pone gris y no pasa nada más.
- **A:** Es la protección contra clics repetidos; la herramienta está procesando en segundo plano, consulta el progreso en el registro.

- **Q:** La depuración ADB no surte efecto.
- **A:** La herramienta modifica primero `ro.debuggable` y ajustes relacionados en `system/build.prop`; si no funciona, revisa ese archivo manualmente.

- **Q:** Falla la generación de la imagen.
- **A:** Comprueba que las herramientas de `bin` correspondan a la plataforma actual (Windows usa `win/x86_64`).

- **Q:** Después del port se queda en la primera pantalla o el altavoz no suena.
- **A:** Suele ser incompatibilidad de controladores por plataformas distintas. Confirma que son de la misma familia de chips y usa primero el modo auto o un ajuste compatible; para problemas de audio comprueba si se sustituyeron los controladores/parámetros de audio del firmware base.

<a name="disclaimer"></a>
## Descargo de responsabilidad

Esta herramienta es solo para el aprendizaje e intercambio técnico sobre port de ROM. No la uses para infringir derechos de propiedad intelectual de terceros ni para incumplir acuerdos de fabricantes. El desarrollador no asume responsabilidad por daños al dispositivo, pérdida de datos u otros problemas derivados del uso.

<a name="screenshots"></a>
## Capturas de pantalla

Nueva interfaz PyQt6 (2.0.0.002):

<img width="1250" alt="Port del sistema" src="screenshots/port.png" />
<img width="1250" alt="Eliminación de avisos de LK" src="screenshots/lk.png" />
<img width="1250" alt="Descifrado de OPPO" src="screenshots/oppo.png" />
<img width="1250" alt="Ajustes · Buscar actualizaciones" src="screenshots/settings_update.png" />
<img width="1250" alt="Ajustes · Avisos" src="screenshots/settings_notice.png" />
<img width="1250" alt="Ajustes · Acerca de" src="screenshots/settings_about.png" />
<img width="1250" alt="Ajustes · Comentarios y sugerencias" src="screenshots/settings_feedback.png" />
<img width="1250" alt="Modo oscuro · Port del sistema" src="screenshots/port_dark.png" />
<img width="1250" alt="Modo oscuro · Buscar actualizaciones" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="Barra lateral · Botón de instalar actualización" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## Cambios iniciales

- Corregido el error al procesar build.prop con caracteres que no son UTF-8
- Añadida la función de portar system y boot por separado a imágenes img
- Mejorada la descripción del registro de salida
- Corregido el problema de que los archivos temporales no se borraban automáticamente y la carpeta base quedaba sin borrar al producirse un error
- Corregido el problema de que pulsar repetidamente "Port con un clic" abría varias ventanas
- Corregidos errores graves: pérdida de enlaces simbólicos, suma de comprobación GDT_CSUM, `inode bitmap`, variables globales del bootimg sin restablecer (causa raíz de fallo de arranque); configuración de controladores de hardware adaptada por completo a dispositivos MTK modernos (partición vendor)

<a name="recent-updates"></a>
## Actualizaciones recientes

- **2.0.0.002** (interfaz reformada en PyQt6 + optimización de rendimiento)
  - **Instalador de actualización**: corregido el bloqueo del instalador de actualización automática en Windows 11. Los usuarios de `2.0.0.001` y versiones anteriores deben descargar y reemplazar los archivos manualmente, sin usar el botón de actualización de la aplicación; si el instalador ya se ha bloqueado, reinicie el equipo. Tras actualizar a `2.0.0.002`, la actualización automática vuelve a funcionar con normalidad.
  - **Rendimiento**: descompresión/empaquetado de ZIP y ext4 multihilo; resultados, orden de elementos, CRC y atributos de permisos iguales a la versión de un solo hilo.
  - **ZIP**: `ziputil.decompress` descomprime elementos en paralelo (cada hilo tiene su propio manejador `ZipFile`, por defecto hasta 4 hilos); `ziputil.compress` calcula CRC y datos deflate en paralelo y el hilo principal escribe en el orden original (por defecto hasta 8 hilos). Se mantienen la validación de traversal de rutas, los errores localizados de archivos corruptos y la limpieza de productos parciales, el ida y vuelta de marcadores de enlace simbólico y la limpieza de temporales.
  - **Extracción ext4**: `Extractor` lee y escribe en paralelo archivos ≥1 MiB (un manejador de imagen por hilo, por defecto 2 hilos); archivos pequeños, metadatos y enlaces simbólicos conservan el orden original; el resultado coincide byte a byte con la versión de un solo hilo.
  - **Correcciones de compatibilidad**: corregido el fallo de `ziputil.compress` en la ruta paralela en Python 3.10–3.12 por el `_compresslevel` privado de `ZipInfo`; las rutas paralela/secuencial escriben el flag UTF-8 según si el nombre es ASCII o no; se conservan los elementos de enlace simbólico a directorios; la extracción en Linux sin root reescribe los permisos del directorio después de escribir los hijos, evitando `PermissionError` en directorios de solo lectura como 0555.
  - **Mediciones**: en el `system.img` original del dispositivo IoT Spotpear SP-S200 y materiales de la fuente del port, varias rondas alternas dieron un aumento mediano de unas 1,46× en extracción ext4 (2,21s → 1,52s), 2,16× en extracción de ZIP con muchos archivos (3,02s → 1,40s) y 1,64× en empaquetado ZIP (11,94s → 7,28s); un único elemento ZIP grande (como `system.new.dat` de 686MB en la fuente) está limitado por el procesamiento serial y tarda prácticamente lo mismo (unos 2,03s).
  - **Nueva interfaz**: la interfaz principal usa PyQt6, con barra lateral de vidrio líquido "Port del sistema / Eliminación de avisos de LK / Descifrado de OPPO / Ajustes". El fondo de vidrio y la cápsula de selección se guardan como bitmap estático (sin animación permanente); al pulsar la navegación la cápsula se desliza en 200ms y un brillo pasa una sola vez, sin dibujar caja de foco encima; las páginas se deslizan en vertical según la barra (270ms), con animaciones suaves de hover/selección, tarjetas y segmentos; recuerda la última página.
  - **Tema y modo de visualización unificados**: fondo de ventana, vidrio de barra lateral, tarjetas, campos, panel de registro y colores de estado coordinados en claro/oscuro (sin barra oscura con contenido claro); Ajustes añade "Modo de visualización": seguir el sistema / oscuro / claro, cambio inmediato y persistente.
  - **Páginas dedicadas**: Eliminación de avisos de LK y Descifrado de OPPO pasan de la lista de ajustes a páginas propias; la página de port conserva la lista de ajustes (filtrando los pseudoajustes LK/OPPO), selección en tres estados, nombres de elementos en chino, Magisk y tipo de salida; los modos solo kernel/recovery fuerzan salida img y al volver a un ajuste normal se restaura el tipo de salida anterior.
  - **Centro de ajustes**: Buscar actualizaciones (automático / GitHub / Gitee; Gitee por defecto con versiones iguales, el lado con versión mayor si difieren), Avisos (obtiene `notice.md` del repositorio), Acerca de (versión, resumen de funciones, enlaces de repositorios, ruta de ajustes). Con versión nueva, la tarjeta de versión de la barra lateral muestra la cápsula "Instalar actualizaciones": "Descargando x%" → "Verificando" → "Instalando" con animación giratoria; el SHA256 usa `update_sha256` del repositorio origen de la descarga (Gitee o GitHub), y tras verificar entra automáticamente en la instalación.
  - **Sección IA colaborativa**: el diálogo "Ajustes → Acerca de → Autores y colaboradores" añade la sección "IA colaborativa" con Doubao (ByteDance), DeepSeek, GLM (Zhipu AI) y MiniMax; a la izquierda, avatares circulares con los iconos oficiales de modelo incluidos, debajo del nombre se indica la empresa en letra pequeña; al hacer clic en el elemento o pulsar Enter/Espacio se abre su sitio web; iconos de LobeHub Icons (MIT), avisos de terceros actualizados.
  - **Varios idiomas**: añadida capa de traducción en la renderización (`porttool/translator.py` + tablas estáticas `porttool/translations/*.json`, el núcleo sigue en chino simplificado), que traduce textos de interfaz, panel de registro y salida CLI según el idioma activo; compatible con chino simplificado, chino tradicional, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย. "Ajustes generales" añade la lista "Idioma de la interfaz" (primer elemento "Seguir el sistema" por defecto, reconocido por el locale del sistema); al cambiar se reconstruye de inmediato la ventana principal y se guarda. La CLI añade `--lang <CODE>` opcional (independiente de la posición; si se omite, la salida sigue en chino simplificado idéntica a la versión anterior; idioma desconocido vuelve a chino simplificado con aviso) y `--list-languages` (lista los 12 códigos de idioma); `--magisk-apk` ya no implica `--patch-magisk` (sin él solo muestra una sugerencia).
  - **Otros**: el avatar de Doubao en "IA colaborativa" pasa a la imagen virtual oficial de consumidor (icono oficial de la app); "Actualizaciones recientes" del README solo conserva las 5 últimas versiones, con el historial anterior en [UPDATE_HISTORY.md](UPDATE_HISTORY.md).
  - **Persistencia de ajustes**: los ajustes se escriben de forma atómica en JSON en el directorio del usuario (Windows `%APPDATA%\MTKPortTool\settings.json`; Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` o `~/.config/mtk-porttool/settings.json`), sin perderse al actualizar el directorio del programa; "Restaurar ajustes predeterminados" pide confirmación y solo restablece idioma de la interfaz, fuente de actualización, comprobación automática al inicio, página inicial y modo de visualización.
  - **Entorno de ejecución**: Windows incluye Python 3.15.3 + PyQt6 6.12.2, sin instalación; `run.bat` usa `pythonw.exe` sin consola por defecto (`run.bat --console` conserva la consola de depuración); Linux sin PyQt6 vuelve a la interfaz Tk antigua; la interfaz y los argumentos CLI no cambian.
- **1.3.7.068** (serie p: refuerzo de propiedad de copias LK + grupo de cámara para 6582 + elemento único libcameracustom)
  - **Eliminación de avisos de LK (#49, #50)**: las copias/productos del parche escriben metadatos de propiedad `.meta.json`; "Verificar"/"Restaurar" solo usan copias y productos de la imagen actual, rechazando y omitiendo copias del mismo nombre de otra imagen; el directorio de salida se separa por directorio de firmware `out/<fecha-hora>-<huella de 6 caracteres del directorio>/`, las copias con el mismo nombre se guardan como `_2`, `_3`…; desactivar "Parche A" ya no genera un falso aviso de discrepancia de desmontaje.
  - **Refuerzo de verificación de propiedad (#53, #54)**: la comprobación añade comparación de MD5 del contenido, por lo que tras cambiar la imagen en la misma ruta no se reclama la copia antigua; al sobrescribir en el sitio/reaplicar el parche, con o sin copia automática y entre sesiones, se reclama la copia antigua de otro directorio y se registra el MD5 posterior al parche (lista sin duplicados); si falta la copia de la imagen original, una imagen ya parcheada no se confunde con copia original; verificar/restaurar en solo lectura no crea un directorio `out/` vacío.
  - **Errores de conversión en la interfaz (#52)**: los motivos de fallo de conversión de `system.new.dat` (manifiesto incorrecto, comando no compatible, manifiesto vacío, etc.) se muestran en el registro de la interfaz, se limpian productos parciales y los códigos de salida del CLI no cambian.
  - **Elementos de cámara**: los dos ajustes 6582 (kernel-3.4.67, kernel-3.4.5) añaden 14 elementos `replace.camera`; se crea el elemento de un archivo `replace_cameracustom` (`libcameracustom.so`), ya que en las pruebas la cámara verdosa se corrigió cambiando solo esa biblioteca, incluido en los 5 ajustes con cámara; no incluye datos de `etc/camera`.
  - **Textos y manual**: la descripción del HAL de audio pasa a "prueba primero este elemento si el altavoz/grabación no tiene sonido"; `TASK_UI_SHELL.md` sincroniza elementos de cámara, salida de LK y reglas de propiedad.
  - **Validación**: elementos nuevos/regresión 49+42+64 aprobados (`test_53_fix.py` / `test_54_fix.py` / `test_round.py`); `compileall` aprobado; `porttool_cli.py --version` imprime `1.3.7.068`.
  - **Versión**: 063 + 5 módulos corregidos (`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / elementos de configuración) → `1.3.7.068`.
- **1.3.7.063** (correcciones acumuladas: seguridad del reparo de imágenes + flujo de confirmación de autoactualización + 3 ajustes menores de flujo)
  - **Reparo de imagen (#39)**: `fixmoto` trabaja solo sobre una copia; sin firma válida o con desplazamiento fuera de rango devuelve el original sin borrar/recortar el firmware base del usuario; si coincide, escribe desde el desplazamiento hasta el final del archivo (la implementación antigua solo escribía 15.360 bytes, dejando un resultado que no se puede descomprimir); en fallo vuelve a la imagen original y limpia temporales.
  - **Autoactualización (#40, #43-2, #45)**: tras descargar y verificar muestra un diálogo de confirmación; solo "Sí" inicia el script de reemplazo y cierra; el script espera a que el proceso antiguo salga de verdad antes de sobrescribir; "No" o fallo al iniciar limpia el paquete y el directorio extraído; si el directorio de copia antiguo no se limpia por completo, se fuerza primero y, si aún falla, se usa un directorio nuevo con marca de tiempo.
  - **Visualización y otros (#44, #42, #43, #41)**: corregidos 9 especificadores de formato, restaurando la visualización de `27.1 MB` y `512.0/2048.0 MB`; imágenes grandes copiadas en bloques de 4 MB (pico de memoria de unos 8,3 MB al copiar 256 MB); `oppo_metadata` usa decodificación UTF-8 explícita, verificación de integridad del flujo brotli y tolerancia en la detección de codificación; la versión del manual se obtiene de `--version`; eliminadas definiciones duplicadas, variables/imports sin uso y 190 prefijos f-string sin marcadores.
  - **Ajustes de flujo (#46)**: las imágenes que no son de arranque muestran solo una línea en chino; el script de reemplazo en Linux evalúa el estado zombi (Z), sin esperar unos 60 segundos en vano; la extracción brotli usa archivo temporal `.part` + reemplazo atómico.
  - **Validación**: pruebas específicas 27/27, regresión 23/23; `py_compile` y `pyflakes` completos sin avisos; `porttool_cli.py --version` imprime `1.3.7.063`.
  - **Versión**: 045 + 18 módulos corregidos (10 de 055 + 4 de 059 + 4 de 063) → `1.3.7.063`.
- **1.3.7.045** (corrección de regresión de línea en blanco de print desnudo)
  - **Problema**: tras la corrección #36, dos `print(file=...)` sin argumentos (separador [Descifrado de OPPO] en `ui.py:840`, [Inicio del port] en `utils.py:3150`) dejaron de funcionar: el print desnudo escribe solo un salto de línea, indistinguible en el nivel de `write` del salto final de un print con texto, por lo que la lógica de "descartar terminador de línea" lo eliminó por error y dejó el título de sección sin una línea en blanco delante.
  - **Solución**: siguiendo el principio "la intención se escribe en el origen, el receptor no adivina", ambos lugares pasan a `print('', file=...)`; la lógica de `LogLabel` no cambia ni una línea y se mantiene el comportamiento verificado en #36. Los prints desnudos de `porttool_cli.py:227/264` pasan por `TeeLog` (`write` sin parámetro `end`), así que no se ven afectados y no se tocaron.
  - **Validación**: regresión #36/#38 14/14 (añadidos el escaneo AST "sin print desnudo en el lado GUI" y la comprobación "dos lugares cambiados a `print('')`"); regresión de lógica 31/31; prueba real con Tk 18/18; `porttool_cli.py --version` imprime `1.3.7.045`.
  - **Versión**: 043 + 2 módulos corregidos (`ui.py` / `utils.py`) → `1.3.7.045`.
- **1.3.7.043** (corrección de líneas en blanco del registro + regresión de tasa de compresión del ZIP de lanzamiento)
  - **Problema**: ① `print()` llama a `write` dos veces (texto y fin de línea), pero `LogLabel.write` siempre añadía `end='\n'`, duplicando el salto y dejando una línea en blanco tras cada registro en la vista "Todo"; los `write(x + '\n')` en `symlink_fix.py`/`utils.py` también recibían un salto extra. ② Al actualizar el ZIP de lanzamiento se recompilaban también los elementos sin cambios, dejando el paquete 042 723.616 bytes más grande que el 040 (`openssl`/`brotli`/`cygwin1.dll`/`libeay32.dll` y otros 88 elementos crecieron).
  - **Solución**: ① la cola guarda pares `(texto, end)` que el hilo principal procesa en orden de entrada: si el texto ya termina en salto no se añade `end`; si el texto es exactamente `\n` y el bloque anterior acabó en salto, se trata como fin de línea del `print` y se descarta. Las líneas en blanco intencionales (`print('')`) se mantienen, la línea inicial de `print('\n…')` y la estructura del traceback multilínea no cambian, los filtros no se ven afectados. ② el script de actualización copia los datos ya comprimidos de los elementos sin cambios (prefiriendo los del paquete antiguo con el mismo CRC) y solo recompila los archivos modificados (zlib level 9).
  - **Validación**: regresión de lógica 31/31; prueba real con Tk 18/18; regresión de línea en blanco #36 11/11; ZIP de lanzamiento con 160 elementos / 28.427.006 bytes (724.373 bytes menos que el 042 y 757 bytes menos que el 040), 157 elementos reutilizaron datos del 040, 1 del paquete actual y 2 recompilados (`ui.py`/`utils.py`); verificación elemento a elemento de CRC/tamaño original/método de compresión/marca de tiempo/atributos internos y externos/`create_system`; `unzip -t` real en WSL sin errores; permisos 146×644 + 14×755.
  - **Versión**: 042 + 1 módulo corregido (`ui.py`) → `1.3.7.043`.

> El historial de versiones anteriores se trasladó a [UPDATE_HISTORY.md](UPDATE_HISTORY.md) (guarda todo el historial).

<a name="performance"></a>
## Referencia de rendimiento

> Base estimada: system del firmware base 2,8GB + system de la fuente 0,94GB, port completo (boot+system), salida img.
> Modelo: tiempo total ≈ tamaño base (GB)×1,5s + tamaño de la fuente (GB)×1,2s + coste fijo de unos 5s, ajustado por la capacidad de un núcleo de CPU y la velocidad de escritura del disco.

| Clase | Ejemplo de CPU | Disco | Tiempo estimado | Principal cuello de botella |
|---|---|---|---|---|
| Alta | i7-13650HX / i9 HX (8+ núcleos, P-core 4,5GHz+) | Gen4 NVMe | ~15s | Ninguno |
| Media-alta | i5 12.ª/13.ª gen / R5 5.ª gen (6 núcleos) | Gen3 NVMe | ~30–45s | Límite de escritura ~1,5GB/s |
| Media | i5 8.ª/10.ª gen / R5 3.ª gen (4 núcleos) | SATA SSD | 1–1,5 min | Un núcleo + escritura SSD ~450MB/s |
| Básica | Celeron/Pentium antiguo (2 núcleos) | SATA SSD | 2–3 min | Un núcleo |
| Baja | 2 núcleos 2GHz | HDD 7200rpm | 5–10 min | HDD ~100MB/s |
| Límite inferior | 2 núcleos antiguos + HDD + imagen 5GB+ | HDD | 15–30 min | HDD casi saturado |

**Efecto del tamaño de la imagen** (misma máquina):

| Tamaño del firmware base | Alta | Media | Baja |
|---|---|---|---|
| ~1 GB (ROM básica) | ~8s | ~40s | 2–4 min |
| ~3 GB | ~15s | 1–1,5 min | 5–10 min |
| ~6 GB (ROM grande) | ~25s | 2–3 min | 10–20 min |

**Patrones:**
- Disco > CPU: cuanto mayor la imagen, más peso tiene el disco; cambiar HDD por SATA SSD suele dar 4–6× de mejora
- Coste fijo de ~5s (flujo de arranque/inicio/limpieza), proporcionalmente mayor en imágenes pequeñas
- El flujo es secuencial, los varios núcleos casi no se aprovechan; la velocidad de un núcleo es la clave
- La salida ZIP añade el cálculo de diferencias img2sdat respecto a img (~+10–20%)

<a name="benchmark"></a>
### Prueba en dispositivo real

Medido el 26/09/2026 (firmware base: dispositivo sin marca szj 2,8GB + fuente del port: terminal de código de barras bq 0,94GB, ajuste mt6572/mt6582/mt6592 kernel-3.4.67, salida img completa):

| Elemento | Valor |
|---|---|
| Máquina | Portátil THUNDEROBOT R16 |
| CPU | Intel Core i7-13650HX (14 núcleos / 20 hilos, hasta 4,9GHz) |
| Memoria | 16GB DDR5 4800MHz |
| Disco | Crucial P3 Plus 1TB NVMe (Gen4) |
| Sistema | Windows 11 Pro |
| Extracción (base + fuente 3,7GB) | 4,2s |
| Port de system (cambio de controladores + build.prop) | 5,9s |
| Empaquetado (make_ext4fs 2,79GB + reparo de enlaces + verificación de consistencia) | 2,5s |
| **Total** | **14,8s** |

<a name="contact"></a>
## QQ/correo del autor de mejoras

3368436451@qq.com

<a name="group"></a>
## Grupo relacionado

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
