# Ferramenta de port de ROM para dispositivos MTK de entrada

> **Idioma / Language**: [简体中文](README.md) · [繁體中文](README-zh-TW.md) · [English](README-en.md) · [日本語](README-ja.md) · [한국어](README-ko.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vi.md) · [Bahasa Indonesia](README-id.md) · [Português (Brasil)](README-pt-BR.md) · [Español](README-es.md) · [Deutsch](README-de.md) · [ไทย](README-th.md)

> Versão atual: **2.0.0.002**

> **Repositórios:**
> - **GitHub**: https://github.com/LJY-33684/mtk-garbage-porttool-master
> - **Espelho no Gitee** (alternativa para a China): https://gitee.com/Q3368436451/mtk-garbage-porttool-master

## Sumário

- [Apresentação do projeto](#project)
- [Agradecimentos](#credits)
- [IA colaborativa](#ai)
- [Recursos](#features)
- [Suporte a vários idiomas](#languages)
- [Presets suportados](#presets)
- [Itens de port](#items)
- [Interface CLI de ponte](#cli)
- [Requisitos de ambiente](#env)
- [Passos de uso](#usage)
- [Processo básico de port](#process)
- [Observações](#notes)
- [Perguntas frequentes](#faq)
- [Aviso legal](#disclaimer)
- [Capturas de tela](#screenshots)
- [Alterações iniciais](#early-changes)
- [Atualizações recentes](#recent-updates)
- [Referência de desempenho](#performance)
  - [Teste em dispositivo real](#benchmark)
- [QQ/e-mail do autor das melhorias](#contact)
- [Grupo relacionado](#group)


<a name="project"></a>
## Apresentação do projeto

Esta é uma ferramenta de apoio ao port de ROM para **chips MTK de entrada (como MT65xx e MT67xx básicos)**. Ela simplifica a adaptação das imagens boot/system entre o "firmware base (ROM oficial do aparelho atual)" e a "fonte de port (ROM de destino)", automatizando troca de arquivos, sincronização de configurações, reempacotamento de imagens e outras tarefas manuais, o que reduz a barreira técnica do port de ROM em aparelhos de entrada.

<a name="credits"></a>
## Agradecimentos

Agradecemos a [@affggh](https://github.com/affggh) por compartilhar os arquivos originais; esta ferramenta é uma melhoria da ferramenta original.

Autor original: [@affggh](https://github.com/affggh)

Origem inicial: [ColdWindScholar/mtk-garbage-porttool](https://github.com/ColdWindScholar/mtk-garbage-porttool)

- O port somente recovery segue o branch de [@Xxinn034](https://github.com/Xxinn034/mtk-legacy-porttool).
- A ferramenta de remoção de avisos do LK foi integrada de [@justistab3-bot](https://github.com/justistab3-bot/mtk-lk-warning-patch).
- A descriptografia de firmware OPPO segue a implementação do TIK de [@ColdWindScholar](https://github.com/ColdWindScholar/TIK) (base MIT do bkerler; compatibilidade com GPL-3.0 avaliada e registrada nos avisos de terceiros).
- Recursos dos pacotes de port e apoio em testes reais: [@KoCleo](https://github.com/KoCleo) ([site de recursos KoCleo](https://kc.fuquan.moe/)).

<a name="ai"></a>
## IA colaborativa

Os assistentes de IA abaixo colaboraram na reformulação da interface, no desenvolvimento de recursos, na tradução e na verificação de qualidade desta ferramenta:

| Assistente | Empresa | Site |
|---|---|---|
| Doubao | ByteDance | https://www.doubao.com/ |
| DeepSeek | DeepSeek | https://www.deepseek.com/ |
| GLM | Zhipu AI | https://www.zhipuai.cn/ |
| MiniMax | MiniMax | https://www.minimaxi.com/ |

Os ícones oficiais aparecem em "Configurações → Sobre → Autores e Colaboradores → IA colaborativa"; clicar no item abre o site correspondente. Os ícones vêm do LobeHub Icons (MIT), e os avisos de terceiros estão em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<a name="features"></a>
## Recursos

- **1. Várias fontes de entrada:**
- Fonte de port: pacote ZIP para flash / boot.img + system.img separados
- Tipo de saída: pacote ZIP para flash (somente fonte ZIP) / boot.img + system.img (todas as fontes)

- **2. Port automatizado:**
- Tratamento automático da imagem boot: troca do kernel, adaptação da tabela de partições fstab, modo permissivo do SELinux, depuração ADB ativada
- Tratamento automático da imagem system: troca de arquivos de driver, sincronização de DPI da tela e orientação de rotação (`ro.sf.hwrotation`), sincronização de modelo/fuso horário/idioma
- Patch de boot.img com Magisk (opcional)
- Lê e imprime automaticamente informações do firmware base e da fonte de port (versão do kernel, versão do Android, plataforma do chip, arquitetura etc.)

- **3. Experiência de uso:**
- Evita cliques repetidos: o botão "Port com um clique" é desativado durante a execução para evitar conflitos de processos/janelas
- Itens de port com selecionar tudo / seleção em três estados (seleção parcial mostra "-") e rolagem suave
- Log estruturado: exibe cada etapa com clareza (descompactar boot.img, trocar arquivos do kernel etc.) para facilitar a solução de problemas
- Proteção de instância única: apenas uma instância por diretório; ao reabrir, é possível alternar para a janela em execução ou limpar o bloqueio de estado restante (assume automaticamente após encerramento forçado, sem travar para sempre)
- Diretórios de saída com carimbo de tempo: resultados de port/patch ficam em `out/<carimbo de tempo>/` (criado na hora em cada início, ex.: `out/20260926-10：26：45/`); o botão "Abrir diretório de saída" no rodapé de cada modo abre o diretório mais recente

- **4. Presets e detecção automática:**
- 7 presets embutidos: mt6572/mt6582/mt6592, G79 (mt6735/mt6737), mt6580/mt8321, tablet mt8163, **mt6797 (Helio X20/X25)** etc.
- **Chip não listado (detecção automática na mesma plataforma)**: analisa o firmware base e substitui arquivos de hardware (firmware/HAL/GPU/áudio/Wi-Fi/RIL etc.) sem mexer nas bibliotecas do framework do sistema
- **Somente kernel (saída apenas boot)**: ignora o tratamento do system e gera apenas boot.img
- **Somente Recovery (saída apenas recovery)**: fluxo dedicado para recovery.img, somente saída img (referência: [Xxinn034/mtk-legacy-porttool](https://github.com/Xxinn034/mtk-legacy-porttool))
- **Remoção de avisos do LK (compatível com a maioria das versões do Android)**: remove avisos Orange/Red e o atraso de 5 segundos; suporta varrer/aplicar patch/verificar/restaurar/backup automático (integrado de [justistab3-bot/mtk-lk-warning-patch](https://github.com/justistab3-bot/mtk-lk-warning-patch))
- **Descriptografia de firmware OPPO (compatível com a maioria das versões do Android)**: reconhece e descriptografa os três formatos oficiais OFP / OZIP / OPS; reaproveita o tipo de saída (ZIP usa o OZIP direto / img expande em imagens de partição); detecta OZIP em texto claro (pacotes antigos do realmeUI 1.0 disfarçados de .ozip); inclui componentes openssl / brotli para acelerar (referência: [ColdWindScholar/TIK](https://github.com/ColdWindScholar/TIK))

- **5. Reparo do sistema de arquivos e autoverificação:**
- Reparo de symlinks (marcadores `!<symlink>` perdidos na extração no Windows viram symlinks reais; suporta raw/sparse)
- Recálculo de checksum GDT_CSUM (corrige "Structure needs cleaning" ao instalar via TWRP)
- Reparo de `inode bitmap` + autoverificação automática de 5 itens de consistência do sistema de arquivos após empacotar

- **6. Otimização de cache:**
- Cache base: o resultado da extração do system base é guardado por MD5 (cálculo em blocos); se o MD5 bater e o diretório existir, a extração é pulada; há a opção "Excluir diretório base após concluir"

- **7. Verificação de atualizações:**
- "Verificar atualizações" em Configurações aceita as fontes "Automático / GitHub / Gitee": o automático consulta os dois repositórios e prefere o Gitee quando as versões são iguais, ou usa o lado com versão mais alta quando diferem
- Verificação manual, exibição das notas de versão em Markdown, download com barra de progresso e verificação SHA256 antes de instalar (exige confirmação; bloqueado enquanto houver tarefa em execução)
- Quando há nova versão, o cartão de versão na parte inferior da barra lateral mostra o botão cápsula azul "Instalar atualizações": ao clicar, exibe "Baixando x%" → "Verificando" → "Instalando", com animação de carregamento giratória em cada etapa; o SHA256 usa `update_sha256` do repositório de onde o download veio (Gitee para download do Gitee, GitHub para download do GitHub), e após aprovar a verificação a instalação começa automaticamente
- Na inicialização, verifica atualizações em silêncio e abre a janela de atualização se houver versão nova; "Avisos" em Configurações busca o `notice.md` do repositório

- **8. Detecção de versão e avisos:**
- Detecta automaticamente a versão do Android (API) do firmware base e da fonte de port; avisa sobre Android 8.0+ (possível Treble/VNDK) e port entre versões principais diferentes

- **9. Nova interface PyQt6:**
- Barra lateral de vidro líquido à esquerda alterna "Port do sistema / Remoção de avisos do LK / Descriptografia OPPO / Configurações"; as páginas deslizam verticalmente no sentido da barra (270ms); o fundo de vidro e a cápsula de seleção são guardados como bitmap estático (sem animação constante); ao clicar na navegação, a cápsula desliza em 200ms até o item e um brilho passa uma única vez; lembra a última página aberta
- Toda a janela usa um tema claro ou escuro unificado (sem barra escura misturada com conteúdo claro); "Modo de exibição" em Configurações permite seguir o sistema / escuro / claro, com efeito imediato e persistência
- Configurações inclui verificação de atualizações, avisos e sobre; as configurações são salvas automaticamente no diretório do usuário (não se perdem ao atualizar o diretório do programa) e há "Restaurar configurações padrão" com confirmação
- Controles segmentados, chaves nas linhas de item e cápsulas de filtro de log usam pintura de vidro líquido com transições de deslize/hover/brilho; "Selecionar tudo" na página de port é uma caixa de seleção de vidro de três estados, e a lista de itens se ajusta à altura do conteúdo, sem grande espaço vazio no final; as cores Markdown das notas de versão e avisos seguem o tema, sem fundos brancos no modo escuro; o log renderiza títulos, listas, citações, negrito e código inline em níveis (avisos em amarelo, erros em vermelho)
- Suporte a DPI alto: o caminho Qt6 declara explicitamente PassThrough para escala fracionária antes de criar o QApplication; no Windows, o Qt ativa automaticamente o PerMonitorV2 (medido DPR=1.5 em 150%)
- Janela adaptativa: ao iniciar, os tamanhos inicial e mínimo se ajustam à área disponível da tela (padrão 1250×830 / mínimo 1080×720; em 1080p@150% cai para 1248×616, piso 960×600); em janelas estreitas o modo de exibição quebra linha e a área de atualização rola, sem comprimir controles
- A interface Tk antiga permanece como fallback no Linux sem PyQt6; a interface CLI não mudou

- **10. Suporte a vários idiomas:**
- Interface, logs, diálogos e CLI suportam 12 idiomas: chinês simplificado, chinês tradicional, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย
- Por padrão segue o idioma do sistema, podendo ser alterado em "Configurações → Configurações gerais → Idioma da interface"; ao trocar, a janela é reconstruída imediatamente e a escolha é salva
- O CLI aceita `--lang <CODE>` para definir o idioma da saída e `--list-languages` para listar os códigos de idioma suportados

<a name="languages"></a>
## Suporte a vários idiomas

A ferramenta inclui 12 idiomas de interface e log, seguindo por padrão o idioma do sistema, mas com escolha manual em "Configurações → Configurações gerais → Idioma da interface". Ao trocar, a janela principal é reconstruída na hora mantendo a página atual e a posição da janela; a troca é bloqueada durante a execução de uma tarefa. Se o CLI não receber `--lang`, a saída continua em chinês simplificado, compatível com chamadas antigas.

| Idioma | Código | README |
|---|---|---|
| Chinês simplificado | `zh-CN` | [README.md](README.md) |
| Chinês tradicional | `zh-TW` | [README-zh-TW.md](README-zh-TW.md) |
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

- `--lang <CODE>`: argumento opcional de nível superior, independente da posição, aceita aliases comuns de idioma; idiomas desconhecidos voltam para chinês simplificado com um aviso no idioma atual.
- `--list-languages`: imprime os 12 códigos canônicos de idioma, um por linha, e encerra.
- As notas de versão e o aviso `notice.md` do repositório remoto são exibidos como estão e não são traduzidos automaticamente conforme o idioma da interface.

<a name="presets"></a>
## Presets suportados

A ferramenta possui 11 presets (selecionados na lista "Tipo de chip" da interface):

| Preset | Descrição |
|---|---|
| `mt6572/mt6582/mt6592 kernel-3.4.67` | Plataforma antiga clássica (aparelhos Android 4.x–7.x; ampla compatibilidade, testada também com kernel 3.10.35) |
| `mt6572/mt6582/mt6592 kernel-3.4.5 (Android 4.x-7.x)` | Geração 3.4.5 sem SELinux (MT6572/82/92: patch Binder no kernel + cmdline disabled + ordem dos módulos/fstab) |
| `G79 (mt6735/mt6735m/mt6737) kernel-3.18.19` | Preset comum (inclui dispositivos com leitor de código de barras/terminais) |
| `mt6580/mt8321 (universal, Android 5.1-7.1.2)` | Plataforma inicial universal |
| `mt8163/mt8127/mt8167 (tablet, Android 5.1-7.1.2)` | Preset para tablets de estudo |
| `mt6797 (Helio X20/X25) kernel-3.18 (Android 5.1-7.1.2)` | Deca-core de entrada alta (com drivers de duas arquiteturas) |
| `Chip não listado (detecção automática na mesma plataforma)` | Modo auto: analisa o firmware base e identifica hardware com precisão pela tabela de configuração, sem mexer no framework do sistema |
| `Remoção de avisos do LK (maioria das versões Android, Orange/Red + atraso de 5s)` | Recurso independente: patch de avisos do LK (varrer/aplicar/verificar/restaurar/backup automático) |
| `Descriptografia de firmware OPPO (OFP/OZIP/OPS, maioria das versões Android)` | Recurso independente: descriptografia de firmware oficial OPPO (OFP/OZIP/OPS, saída ZIP ou img) |
| `Somente Recovery (saída apenas recovery)` | Porta apenas recovery.img (fluxo dedicado, somente saída img) |
| `Somente kernel (saída apenas boot)` | Porta apenas boot.img, ignorando o tratamento do system |

<a name="items"></a>
## Itens de port

Itens selecionáveis em cada preset (suporta selecionar tudo / três estados, seleção parcial mostra "-"), agrupados por função:

**Sistema e inicialização:**

| Item | Descrição |
|---|---|
| Trocar kernel | Troca o kernel do firmware base pelo kernel da fonte de port |
| Tabela de montagem fstab | Adapta a tabela de montagem de partições |
| Scripts de início init | Troca os scripts init da plataforma (alguns presets) |
| Modo permissivo do SELinux | Desativa o SELinux enforcing (aumenta a chance de boot) |
| Ativar depuração ADB | Define `ro.secure=0` / `ro.debuggable=1` / adb |
| Gerar script de flash | Gera updater-script na saída ZIP |
| update-binary personalizado | Usa o update-binary incluído |

**Drivers de hardware:**

| Item | Descrição |
|---|---|
| HAL de áudio (alto risco) | Troca audio.primary etc.; muito incompatível entre fabricantes, desativado por padrão |
| Engine de áudio/efeitos sonoros | Bibliotecas de som e arquivos de configuração |
| Amplificador inteligente TFA | Driver do amplificador (relacionado a alto-falante sem som) |
| Bibliotecas vendor de Bluetooth | HAL/bibliotecas de Bluetooth |
| HAL/bibliotecas da câmera | camera HAL |
| Firmware de hardware | Arquivos de firmware de hardware |
| GPS HAL | gps HAL |
| HAL de composição de tela (gralloc) | Trocar junto com o hwcomposer |
| HAL de composição de tela (hwcomposer) | Trocar junto com o gralloc |
| Driver GPU Mali | Driver gráfico Mali |
| Coordenadas de sensores mddb | Dados de coordenadas de sensores |
| Layout de teclas mtk-kpd | Mapeamento de teclas |
| Correção das teclas de volume | Mapeia key2/key4 no Generic.kl para VOLUME_DOWN/VOLUME_UP (MTK antigos; desativado por padrão) |
| HAL de energia | power HAL |
| RIL de banda base | HAL de rede celular |
| HAL de sensores | sensors |
| Configuração térmica .tp | Tabelas térmicas `system/etc/.tp` e `vendor/etc/.tp` do firmware base (ativado por padrão, evita o `thermal_manager` registrar zonas térmicas de versão superior e derrubar o boot) |
| HAL de vibração | vibrator |
| Wi‑Fi | Arquivos ligados ao Wi‑Fi |
| Logo de boot | Imagem do logo de inicialização |
| Detecção automática de hardware na mesma plataforma | Modo auto: varre e substitui com precisão pela tabela de configuração |

**Informações do dispositivo:**

| Item | Descrição |
|---|---|
| Sincronizar modelo do aparelho | Modelo do aparelho (build.prop) |
| Sincronizar plataforma/chip | Informações de plataforma/chip |
| Sincronizar fuso horário | Configuração de fuso horário |
| Sincronizar idioma/região | Configuração de idioma/região |
| Sincronizar DPI/rotação da tela | Densidade da tela e orientação de montagem do painel (`ro.sf.hwrotation`), evitando desalinhamento entre exibição e toque em painéis girados |
| Servidores de rede/hora da China | Teste de conectividade Wi‑Fi + servidores NTP da China |
| Reparo de armazenamento lado boot | Corrige a montagem do armazenamento externo (somente presets 6572/6582/6592, ativado por padrão) |
| Reparo de armazenamento lado system | Alternativa: troca sdcard/vold quando o reparo no boot não funciona (somente presets 6572/6582/6592, desativado por padrão) |
| Configuração de um SIM | Configuração de um SIM |
| Configuração de dois SIMs | Configuração de dois SIMs |

<a name="cli"></a>
## Interface CLI de ponte

A ferramenta inclui uma ponte CLI pura `porttool_cli.py` (no mesmo diretório do main.py) para que interfaces de outras plataformas (**Java / C / C++ / Rust** etc.) reutilizem os recursos: parâmetros de entrada (preset, caminhos, chaves de itens, tipo de saída), logs e resultado em stdout (opcionalmente `--log-file`), códigos de saída **0=sucesso / 1=erro de argumento/validação / 2=falha de execução**.

- Subcomandos: `port` (normal / kernel-only / recovery-only, saída img ou zip), `lk` (remoção de avisos do LK: scan/patch/verify/restore), `fscheck` (autoverificação do sistema de arquivos), `decrypt` (descriptografia OPPO: OFP/OZIP/OPS), `check-update`; consultas de topo: `--chipsets` / `--items` / `--version`
- Idiomas e consultas: `--lang <CODE>` define o idioma da saída, `--list-languages` lista os códigos de idioma suportados; sem `--lang`, a saída continua em chinês simplificado.

A especificação completa está em [TASK_UI_SHELL.md](mtk-garbage-porttool-master/TASK_UI_SHELL.md), no mesmo diretório (o manual também vai no ZIP de lançamento, então pode ser consultado mesmo baixando apenas a versão lançada).

<a name="env"></a>
## Requisitos de ambiente

- **Pacote Windows sem instalação**: `bin/win/python315/` já inclui Python 3.15.3 embeddable, PyQt6 6.12.2 (Qt 6.12.1, componentes QtWidgets/Svg/Network) e Tcl/Tk 9.0 (fallback da interface antiga). Basta dar dois cliques em `run.bat`, sem instalar Python à parte; por padrão roda via `pythonw.exe`, sem console, e a janela do terminal não fica aberta (para ver a saída do console use `run.bat --console`).
- **Linux / execução pelo código-fonte**: Python 3.10 ou superior; a interface padrão precisa do PyQt6 (`pip install PyQt6`); sem ele, volta automaticamente para a interface Tk, que exige tkinter.

<a name="usage"></a>
## Passos de uso

- **1. Preparar arquivos:**
- Firmware base: boot.img + system.img do aparelho atual (extraídos da ROM oficial)
- Fonte de port: pacote ZIP para flash da ROM de destino ou boot.img + system.img

- **2. Iniciar a ferramenta:**
- Baixe ou clone o projeto localmente
- Abra o terminal, entre no diretório do projeto e execute:
  ```bash
  python main.py
  ```
  ou dê dois cliques em `run.bat`.

- **3. Configurar o port:**
- Selecione o tipo de chip (deve corresponder ao chip do firmware base)
- Marque os itens de port necessários (a ferramenta carrega os itens padrão do chip; suporta selecionar tudo)
- Escolha o tipo de saída: pacote ZIP para flash / imagens img
- (Opcional) Marque "Aplicar patch Magisk", selecione o APK do Magisk e a arquitetura (ex.: arm64)

- **4. Executar o port:**
- Clique em "Port com um clique" e selecione na janela:
- boot.img e system.img do firmware base
- Pacote ZIP para flash ou boot.img + system.img da fonte de port
- Aguarde a conclusão; os arquivos de saída ficam no diretório `out`

<a name="process"></a>
## Processo básico de port

A ferramenta executa automaticamente as etapas abaixo:

- Descompacta/copia os arquivos da fonte de port para um diretório temporário
- Descompacta o boot.img do firmware base e da fonte de port, imprime informações dos kernels dos dois lados, troca kernel/tabela de partições e configura SELinux/ADB
- Reempacota o boot.img
- Descompacta o system.img dos dois lados, imprime informações dos sistemas, troca drivers e sincroniza configurações do aparelho
- Empacota a saída (pacote ZIP para flash ou imagens img)
- Limpa arquivos temporários (o cache base é mantido por padrão; pode ser marcado para excluir ao concluir)
- Modo somente kernel (kernel-only): executa apenas as etapas 1–3 e gera boot.img, ignorando o tratamento do system.

<a name="notes"></a>
## Observações

- **1. Pré-requisitos de compatibilidade:**
- A arquitetura do chip do firmware base e da fonte de port deve ser a mesma, de preferência a mesma plataforma/família (ex.: ambos MT6739 ou MT6737), para os drivers serem compatíveis
- O tamanho da partição system dos dois lados deve ser próximo, para evitar falha na geração da imagem

- **2. Limites de versão:**
- A ferramenta é voltada a aparelhos antigos com Android 7.1.2 ou inferior (sem VNDK); para Android 8.0+ (com VNDK/Treble), recomenda-se instalar GSI diretamente
- Se as versões principais do Android dos dois lados diferirem em ≥3, a ferramenta avisa; interfaces HAL podem ser incompatíveis

- **3. Riscos:**
- Fazer flash tem riscos; faça backup dos dados antes
- Use apenas em aparelhos de teste; não use para fins comerciais ou ilegais

- **4. Outros:**
- Ao gerar pacote ZIP para flash, a fonte de port também precisa ser um pacote ZIP para flash
- Certifique-se de que o boot do firmware base já tenha criptografia/verificação de assinatura removida; a ferramenta não faz isso

<a name="faq"></a>
## Perguntas frequentes

- **Q:** Depois de clicar em "Port com um clique", o botão fica cinza e nada mais acontece?
- **A:** É a proteção contra cliques repetidos; a ferramenta está processando em segundo plano, acompanhe pelo log.

- **Q:** A depuração ADB não funciona?
- **A:** A ferramenta altera primeiro `ro.debuggable` e configurações relacionadas em `system/build.prop`; se não funcionar, verifique o arquivo manualmente.

- **Q:** Falha ao gerar a imagem?
- **A:** Verifique se as ferramentas em `bin` correspondem à plataforma atual (Windows usa `win/x86_64`).

- **Q:** Depois do port, trava na primeira tela ou o alto-falante fica sem som?
- **A:** Geralmente é incompatibilidade de drivers por plataformas diferentes. Confirme se são da mesma família de chip e prefira o modo auto ou um preset compatível; para áudio, verifique se o driver/parâmetros de áudio foram trocados a partir do firmware base.

<a name="disclaimer"></a>
## Aviso legal

A ferramenta destina-se apenas ao aprendizado e troca de conhecimento sobre port de ROM. Não a use para violar direitos de propriedade intelectual de terceiros ou acordos de fabricantes. O desenvolvedor não se responsabiliza por danos ao aparelho, perda de dados ou outros problemas decorrentes do uso.

<a name="screenshots"></a>
## Capturas de tela

Nova interface PyQt6 (2.0.0.002):

<img width="1250" alt="Port do sistema" src="screenshots/port.png" />
<img width="1250" alt="Remoção de avisos do LK" src="screenshots/lk.png" />
<img width="1250" alt="Descriptografia OPPO" src="screenshots/oppo.png" />
<img width="1250" alt="Configurações · Verificar atualizações" src="screenshots/settings_update.png" />
<img width="1250" alt="Configurações · Avisos" src="screenshots/settings_notice.png" />
<img width="1250" alt="Configurações · Sobre" src="screenshots/settings_about.png" />
<img width="1250" alt="Configurações · Feedback e sugestões" src="screenshots/settings_feedback.png" />
<img width="1250" alt="Modo escuro · Port do sistema" src="screenshots/port_dark.png" />
<img width="1250" alt="Modo escuro · Verificar atualizações" src="screenshots/settings_update_dark.png" />
<img width="1250" alt="Barra lateral · Botão de instalar atualização" src="screenshots/update_button.png" />

<a name="early-changes"></a>
## Alterações iniciais

- Corrigido erro ao processar build.prop com caracteres fora de UTF-8
- Adicionada a função de portar system e boot separados em imagens img
- Melhorada a descrição dos logs de saída
- Corrigido o problema de arquivos temporários não serem apagados automaticamente e da pasta base sobrar em erros
- Corrigido o problema de cliques repetidos em "Port com um clique" abrirem várias janelas
- Corrigidos bugs graves: perda de symlinks, checksum GDT_CSUM, `inode bitmap`, variáveis globais do bootimg não zeradas (causa raiz de travamento no boot); configurações de drivers de hardware totalmente adaptadas a aparelhos MTK modernos (partição vendor)

<a name="recent-updates"></a>
## Atualizações recentes

- **2.0.0.002** (interface reformulada em PyQt6 + otimização de desempenho)
  - **Instalador de atualização**: corrigido o travamento do instalador de atualização automática no Windows 11. Usuários da versão `2.0.0.001` e anteriores devem baixar e substituir os arquivos manualmente, sem usar o botão de atualização do aplicativo; se o instalador já travou, reinicie o computador. Após atualizar para `2.0.0.002`, a atualização automática volta a funcionar normalmente.
  - **Desempenho**: descompactação/empacotamento de ZIP e ext4 multithread; resultados, ordem dos itens, CRC e atributos de permissão iguais à versão single-thread.
  - **ZIP**: `ziputil.decompress` descompacta itens em paralelo (cada thread tem seu próprio handle `ZipFile`, padrão até 4 threads); `ziputil.compress` calcula CRC e dados deflate em paralelo e a thread principal grava na ordem original (padrão até 8 threads). Validação de traversal de caminho, mensagens de erro para arquivo corrompido e limpeza de parcialmente escritos, ida e volta dos marcadores de symlink e limpeza de temporários foram mantidas.
  - **Descompactação ext4**: `Extractor` lê e grava arquivos ≥1 MiB em paralelo (um handle de imagem por thread, padrão 2 threads); arquivos pequenos, metadados e symlinks seguem a ordem original; o resultado é idêntico byte a byte à versão single-thread.
  - **Correções de compatibilidade**: corrigido o crash de `ziputil.compress` no caminho paralelo no Python 3.10–3.12 por causa do `_compresslevel` privado do `ZipInfo`; os caminhos paralelo/sequencial gravam o flag UTF-8 conforme o nome do arquivo ser ASCII ou não; itens de symlink para diretórios são preservados; na extração no Linux sem root, as permissões de diretório são regravadas depois de escrever os filhos, evitando `PermissionError` em diretórios somente leitura como 0555.
  - **Medições**: no `system.img` original do dispositivo IoT Spotpear SP-S200 e nos materiais da fonte de port, várias rodadas alternadas deram ganho mediano de aproximadamente 1,46× na extração ext4 (2,21s → 1,52s), 2,16× na extração de ZIP com muitos arquivos (3,02s → 1,40s) e 1,64× no empacotamento ZIP (11,94s → 7,28s); um único item grande de ZIP (como `system.new.dat` de 686MB na fonte) tem limite serial e o tempo fica praticamente igual (cerca de 2,03s).
  - **Nova interface**: a UI principal passou a usar PyQt6, com barra lateral de vidro líquido "Port do sistema / Remoção de avisos do LK / Descriptografia OPPO / Configurações". O fundo de vidro e a cápsula de seleção são armazenados em cache como bitmaps estáticos (sem animação contínua); ao clicar na navegação, a cápsula desliza em 200ms e um brilho passa uma única vez, sem desenhar caixa de foco sobreposta; as páginas deslizam verticalmente no sentido da barra (270ms), com animações suaves de hover/seleção, cartões e segmentos; lembra a última página.
  - **Tema e modo de exibição unificados**: fundo da janela, vidro da barra lateral, cartões, campos, painel de log e cores de status sincronizados no claro/escuro (sem barra escura com conteúdo claro); Configurações ganhou "Modo de exibição": seguir o sistema / escuro / claro, troca imediata e persistente.
  - **Páginas dedicadas**: Remoção de avisos do LK e Descriptografia OPPO saíram do menu de presets para páginas próprias; a página de port mantém a lista de presets (filtrando os pseudo-presets LK/OPPO), seleção em três estados, nomes de itens em chinês, Magisk e tipo de saída; modos somente kernel/recovery forçam saída img e, ao voltar para um preset normal, o tipo de saída anterior é restaurado.
  - **Central de configurações**: Verificar atualizações (automático / GitHub / Gitee; Gitee por padrão em versões iguais, lado com versão maior quando diferente), Avisos (busca `notice.md` do repositório), Sobre (versão, visão geral dos recursos, links dos repositórios, caminho das configurações). Com nova versão, o cartão de versão da barra lateral exibe a cápsula "Instalar atualizações": "Baixando x%" → "Verificando" → "Instalando" com spinner; o SHA256 usa `update_sha256` do repositório de origem do download (Gitee ou GitHub) e, após verificar, entra automaticamente na instalação.
  - **Seção IA colaborativa**: a janela "Configurações → Sobre → Autores e Colaboradores" ganhou a seção "IA colaborativa" com Doubao (ByteDance), DeepSeek, GLM (Zhipu AI) e MiniMax; à esquerda, avatares circulares com os ícones oficiais dos modelos incluídos no pacote, com o nome da empresa em letra pequena abaixo do nome; clicar no item ou pressionar Enter/Espaço abre o site oficial; ícones do LobeHub Icons (MIT), avisos de terceiros atualizados.
  - **Idiomas**: adicionada camada de tradução na renderização (`porttool/translator.py` + tabelas estáticas `porttool/translations/*.json`, núcleo continua em chinês simplificado), traduzindo textos da UI, painel de log e saída CLI conforme o idioma ativo; suporta chinês simplificado, chinês tradicional, English, 日本語, 한국어, Русский, Tiếng Việt, Bahasa Indonesia, Português (Brasil), Español, Deutsch, ไทย. "Configurações gerais" ganhou a lista "Idioma da interface" (primeiro item "Seguir o sistema", padrão, reconhecido pelo locale do sistema); ao trocar, a janela principal é reconstruída imediatamente e salva. O CLI ganhou `--lang <CODE>` opcional (independente da posição; sem ele, a saída continua em chinês simplificado idêntica à versão antiga; idioma desconhecido volta para chinês simplificado com aviso) e `--list-languages` (lista os 12 códigos de idioma); `--magisk-apk` não implica mais `--patch-magisk` (sem ele, apenas mostra uma dica).
  - **Outros**: o avatar do Doubao em "IA colaborativa" passou a usar a imagem virtual oficial da versão de consumidor (ícone oficial do app); "Atualizações recentes" do README mantém só as 5 versões mais recentes, com o histórico anterior em [UPDATE_HISTORY.md](UPDATE_HISTORY.md).
  - **Persistência de configurações**: as configurações são gravadas de forma atômica em JSON no diretório do usuário (Windows `%APPDATA%\MTKPortTool\settings.json`; Linux `$XDG_CONFIG_HOME/mtk-porttool/settings.json` ou `~/.config/mtk-porttool/settings.json`), sem se perderem ao atualizar o diretório do programa; "Restaurar configurações padrão" pede confirmação e redefine apenas idioma da interface, fonte de atualização, verificação automática ao iniciar, página inicial e modo de exibição.
  - **Ambiente de execução**: Windows inclui Python 3.15.3 + PyQt6 6.12.2, sem instalação; `run.bat` usa `pythonw.exe` sem console por padrão (`run.bat --console` mantém o console de depuração); Linux sem PyQt6 volta para a interface Tk antiga; a interface e os argumentos CLI não mudaram.
- **1.3.7.068** (série p: reforço de propriedade dos backups do LK + grupo de câmera para 6582 + item único libcameracustom)
  - **Remoção de avisos do LK (#49, #50)**: backups/produtos do patch gravam metadados de propriedade `.meta.json`; "Verificar"/"Restaurar" usam apenas backups e produtos da imagem atual, recusando e ignorando backups de mesmo nome de outra imagem; o diretório de saída é separado por diretório de firmware `out/<data-hora>-<impressão de 6 caracteres do diretório>/`, backups de mesmo nome são salvos como `_2`, `_3`…; desativar o "Patch A" não gera mais falso aviso de divergência de desmontagem.
  - **Reforço da verificação de propriedade (#53, #54)**: a checagem passou a comparar MD5 do conteúdo, então trocar a imagem no mesmo caminho não faz o backup antigo ser reutilizado; sobrescrita no local/reaplicação do patch, com ou sem backup automático e entre sessões, reaproveita o backup antigo de outro diretório e registra o MD5 após o patch (lista sem duplicados); sem backup da imagem original, uma imagem já patcheada não é confundida com backup original; verificação/restauração somente leitura não cria diretório `out/` vazio.
  - **Erros de conversão na UI (#52)**: motivos de falha na conversão de `system.new.dat` (manifesto inválido, comando sem suporte, manifesto vazio etc.) aparecem no log da UI, produtos parciais são limpos e os códigos de saída do CLI não mudam.
  - **Itens de câmera**: os dois presets 6582 (kernel-3.4.67, kernel-3.4.5) ganharam 14 itens `replace.camera`; foi criado o item de arquivo único `replace_cameracustom` (`libcameracustom.so`), pois nos testes a câmera esverdeada foi corrigida só com a troca dessa biblioteca, já incluído nos 5 presets com câmera; não inclui dados de `etc/camera`.
  - **Textos e manual**: a descrição do HAL de áudio virou "tente este item primeiro se o alto-falante/gravação ficar sem som"; `TASK_UI_SHELL.md` sincroniza itens de câmera, saída do LK e regras de propriedade.
  - **Validação**: itens novos/regressão 49+42+64 aprovados (`test_53_fix.py` / `test_54_fix.py` / `test_round.py`); `compileall` aprovado; `porttool_cli.py --version` imprime `1.3.7.068`.
  - **Versão**: 063 + 5 módulos corrigidos (`LKPatch.py` / `sdat2img.py` / `utils.py` / `ui.py` / itens de configuração) → `1.3.7.068`.
- **1.3.7.063** (correções acumuladas: segurança no reparo de imagem + fluxo de confirmação da autoatualização + 3 ajustes pequenos de fluxo)
  - **Reparo de imagem (#39)**: `fixmoto` opera apenas numa cópia; sem assinatura válida ou com deslocamento fora do intervalo, devolve o original sem apagar/cortar o firmware base do usuário; quando casa, grava do deslocamento até o fim do arquivo (a implementação antiga gravava só 15.360 bytes, deixando o resultado impossível de extrair); em falha, volta à imagem original e limpa temporários.
  - **Autoatualização (#40, #43-2, #45)**: após baixar e verificar, mostra diálogo de confirmação; só a opção "Sim" inicia o script de substituição e encerra; o script espera o processo antigo realmente sair antes de sobrescrever; "Não" ou falha ao iniciar limpa o pacote e o diretório extraído; se o diretório de backup antigo não limpar por completo, força a limpeza e, se ainda falhar, usa um novo diretório com carimbo de tempo.
  - **Exibição e outros (#44, #42, #43, #41)**: corrigidos 9 especificadores de formato, restaurando a exibição de `27.1 MB` e `512.0/2048.0 MB`; imagens grandes copiadas em blocos de 4 MB (pico de memória de cerca de 8,3 MB ao copiar 256 MB); `oppo_metadata` usa decodificação UTF-8 explícita, verificação de integridade do fluxo brotli e tolerância na detecção de codificação; versão do manual obtida via `--version`; removidas definições duplicadas, variáveis/imports sem uso e prefixo f-string sem placeholder em 190 lugares.
  - **Ajustes de fluxo (#46)**: imagens que não são de boot mostram só uma linha em chinês; o script de substituição no Linux avalia estado zumbi (Z), sem esperar uns 60 segundos à toa; a extração brotli usa arquivo temporário `.part` + troca atômica.
  - **Validação**: específicos 27/27, regressão 23/23; `py_compile` e `pyflakes` completos sem alertas; `porttool_cli.py --version` imprime `1.3.7.063`.
  - **Versão**: 045 + 18 módulos corrigidos (10 do 055 + 4 do 059 + 4 do 063) → `1.3.7.063`.
- **1.3.7.045** (correção da regressão de linha em branco de print nu)
  - **Problema**: após a correção #36, dois `print(file=...)` sem argumentos (separador [Descriptografia OPPO] em `ui.py:840`, [Início do port] em `utils.py:3150`) pararam de funcionar — o print nu escreve só uma quebra de linha, indistinguível no nível de `write` da quebra final de um print com texto, então foi removido por engano pela lógica de "descartar terminador de linha", deixando o título da seção sem uma linha em branco antes.
  - **Solução**: seguindo o princípio "a intenção fica na origem, o receptor não adivinha", os dois locais viraram `print('', file=...)`; a lógica de `LogLabel` não foi alterada em nenhuma linha, mantendo o comportamento verificado no #36. Os prints nus em `porttool_cli.py:227/264` passam pelo `TeeLog` (`write` sem parâmetro `end`), então não são afetados e não foram alterados.
  - **Validação**: regressão #36/#38 14/14 (adicionados a varredura AST "sem print nu no lado da GUI" e a checagem "dois locais trocados para `print('')`"); regressão de lógica 31/31; smoke real no Tk 18/18; `porttool_cli.py --version` imprime `1.3.7.045`.
  - **Versão**: 043 + 2 módulos corrigidos (`ui.py` / `utils.py`) → `1.3.7.045`.
- **1.3.7.043** (correção de linhas em branco no log + regressão da taxa de compressão do ZIP de lançamento)
  - **Problema**: ① `print()` chama `write` duas vezes (texto e fim de linha), mas `LogLabel.write` sempre acrescentava `end='\n'`, duplicando a quebra e deixando uma linha em branco após cada log na visão "Tudo"; os `write(x + '\n')` em `symlink_fix.py`/`utils.py` também ganhavam uma quebra extra. ② Ao atualizar o ZIP de lançamento, itens inalterados eram recompactados, deixando o pacote 042 723.616 bytes maior que o 040 (`openssl`/`brotli`/`cygwin1.dll`/`libeay32.dll` e outros 88 itens crescendo).
  - **Solução**: ① a fila passou a guardar pares `(texto, end)`, processados pela thread principal na ordem de entrada — texto já terminado em quebra não recebe `end`; texto exatamente `\n` com o bloco anterior terminado em quebra é tratado como fim de linha do `print` e descartado. Linhas em branco intencionais (`print('')`) continuam, a linha em branco inicial de `print('\n…')` e a estrutura de traceback multilinha não mudam, filtros não são afetados. ② o script de atualização copia os dados já comprimidos dos itens inalterados (preferindo os do pacote antigo com mesmo CRC) e recompacta só os arquivos alterados (zlib level 9).
  - **Validação**: regressão de lógica 31/31; smoke real no Tk 18/18; regressão de linha em branco #36 11/11; ZIP de lançamento com 160 itens / 28.427.006 bytes (724.373 bytes menor que o 042 e 757 bytes menor que o 040), 157 itens reutilizaram dados do 040, 1 do pacote atual, 2 recompactados (`ui.py`/`utils.py`); verificação item a item de CRC/tamanho original/método de compressão/carimbo de tempo/atributos internos e externos/`create_system`; `unzip -t` real no WSL sem erros; permissões 146×644 + 14×755.
  - **Versão**: 042 + 1 módulo corrigido (`ui.py`) → `1.3.7.043`.

> O histórico de versões anteriores foi movido para [UPDATE_HISTORY.md](UPDATE_HISTORY.md) (guarda todo o histórico).

<a name="performance"></a>
## Referência de desempenho

> Base estimada: system do firmware base 2,8GB + system da fonte 0,94GB, port completo (boot+system), saída img.
> Modelo: tempo total ≈ tamanho base (GB)×1,5s + tamanho da fonte (GB)×1,2s + custo fixo de cerca de 5s, ajustado pela capacidade de um núcleo da CPU e pela velocidade de gravação do disco.

| Classe | Exemplo de CPU | Disco | Tempo estimado | Principal gargalo |
|---|---|---|---|---|
| Alta | i7-13650HX / i9 HX (8+ núcleos, P-core 4,5GHz+) | Gen4 NVMe | ~15s | Nenhum |
| Média-alta | i5 12ª/13ª geração / R5 5ª geração (6 núcleos) | Gen3 NVMe | ~30–45s | Limite de gravação ~1,5GB/s |
| Média | i5 8ª/10ª geração / R5 3ª geração (4 núcleos) | SATA SSD | 1–1,5 min | Um núcleo + gravação SSD ~450MB/s |
| Entrada | Celeron/Pentium antigo (2 núcleos) | SATA SSD | 2–3 min | Um núcleo |
| Baixa | 2 núcleos 2GHz | HDD 7200rpm | 5–10 min | HDD ~100MB/s |
| Piso | 2 núcleos antigos + HDD + imagem 5GB+ | HDD | 15–30 min | HDD quase saturado |

**Efeito do tamanho da imagem** (mesma máquina):

| Tamanho do firmware base | Alta | Média | Baixa |
|---|---|---|---|
| ~1 GB (ROM de entrada) | ~8s | ~40s | 2–4 min |
| ~3 GB | ~15s | 1–1,5 min | 5–10 min |
| ~6 GB (ROM grande) | ~25s | 2–3 min | 10–20 min |

**Padrões:**
- Disco > CPU: quanto maior a imagem, maior o peso do disco; trocar HDD por SATA SSD costuma dar 4–6× de ganho
- Custo fixo de ~5s (fluxo de boot/inicialização/limpeza), proporcionalmente maior em imagens pequenas
- O fluxo é serial, multicore quase não é usado; velocidade de um núcleo é o que importa
- A saída ZIP adiciona o cálculo de diferença img2sdat em relação ao img (~+10–20%)

<a name="benchmark"></a>
### Teste em dispositivo real

Medido em 26/09/2026 (firmware base: aparelho sem marca szj 2,8GB + fonte de port: terminal de código de barras bq 0,94GB, preset mt6572/mt6582/mt6592 kernel-3.4.67, saída img completa):

| Item | Valor |
|---|---|
| Máquina | Notebook THUNDEROBOT R16 |
| CPU | Intel Core i7-13650HX (14 núcleos / 20 threads, até 4,9GHz) |
| Memória | 16GB DDR5 4800MHz |
| Disco | Crucial P3 Plus 1TB NVMe (Gen4) |
| Sistema | Windows 11 Pro |
| Extração (base + fonte 3,7GB) | 4,2s |
| Port do system (troca de drivers + build.prop) | 5,9s |
| Empacotamento (make_ext4fs 2,79GB + reparo de symlinks + checagem de consistência) | 2,5s |
| **Total** | **14,8s** |

<a name="contact"></a>
## QQ/e-mail do autor das melhorias

3368436451@qq.com

<a name="group"></a>
## Grupo relacionado

<img width="1284" height="2280" alt="qrcode_1790395495264" src="https://github.com/user-attachments/assets/60010279-d11e-4c42-8148-3f69d9283a9a" />

<img width="1284" height="2280" alt="qrcode_1790395471488" src="https://github.com/user-attachments/assets/4e67f913-927e-4108-8fad-6470730f57e1" />
