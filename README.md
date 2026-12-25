# GTA6 Custom Radio — Edição em Português do Brasil (Fork)

Adicione suas próprias estações à roda de rádios do GTA VI com interface totalmente em **português do Brasil**. Toque músicas locais, playlists do YouTube, Plex, servidores Subsonic (Navidrome, Gonic) ou Spotify. Com o áudio integrado ao jogo ativado, o som sai direto do carro ou das caixas de som do mapa, fica abafado com as portas fechadas e diminui conforme você se afasta.

![Roda de rádios do GTA VI em português do Brasil com barra de progresso, capa da faixa e caixa de controles](docs/pt-br-roda-controles.jpg)

![Menu nativo de Configurações da rádio em português do Brasil, com as sete abas traduzidas e descrições enumeradas](docs/pt-br-menu.jpg)

[Sobre este fork](#sobre-este-fork) · [Novidades desta versão](#o-que-muda-nesta-versão) · [Passo a passo de instalação](#passo-a-passo-de-instalação) · [Fontes de música](#fontes-de-música) · [Múltiplas estações e grupos](#suas-próprias-estações-e-grupos) · [Controles](#controles) · [Solução de problemas](#solução-de-problemas) · [Créditos e licença](#licença-e-créditos)

---

## Sobre este fork

Este repositório é mantido por **Matheus Estrela ([theVyke](https://github.com/theVyke/GTA-6-Custom-Radio-Station-PT_BR))** e trata-se de um **fork próprio** baseado na versão `2.0.4` do mod original **[GTA6 Custom Radio](https://github.com/kunaiss/GTA-6-Custom-Radio-Station)** (desenvolvido por `kunaiss` e colaboradores sobre o [GTA6-FM](https://github.com/mastersword64/GTA6-FM) de `mastersword64` e o [VISE](https://github.com/letilav0/VISE) de `letilav0`).

O objetivo deste fork é entregar uma experiência nativa em português brasileiro para jogadores no PC, com descrições claras no menu de configurações, automação segura de instalação/atualização para quem já usa o mod e correções pontuais de comportamento, preservando 100% da compatibilidade com os arquivos `radio.ini`, `station.ini`, músicas, logos e atalhos do projeto original.

---

## O que muda nesta versão

- **Interface 100% localizada em PT-BR (713 textos mapeados):** tradução completa da entrada no menu de pausa nativo (`Configurações da rádio` e `Sair do jogo`), das 7 abas (*Reprodução*, *Fontes*, *Estações*, *Mundo*, *Aparência*, *Controles* e *Avançado*), dos cabeçalhos de seção, avisos de dependência, painel alternativo (`F7`), menu desenhado e avisos do *HUD / Tocando agora*.
- **Descrições revisadas e enumeradas por parâmetro:** os textos de ajuda do menu foram reescritos em português natural para jogos (sem tradução literal 1:1) e organizados em listas numeradas (`1.`, `2.`, `3.`) e faixas de valor (`- 0 = ...`, `- 100% = ...`), deixando claro o efeito prático de cada opção antes de alterar.
- **Motor `fm::i18n` com catálogo externo (`locales/pt-BR.json`):** seletor `language=pt-BR` ou `language=en` no `radio.ini`, fallback automático por chave para inglês, tratamento de maiúsculas acentuadas em UTF-8 (`ESTAÇÕES`, `CONFIGURAÇÕES DA RÁDIO`), concordância singular/plural e proteção dos nomes personalizados das suas estações.
- **Atualizador inteligente com backup (`Instalar-Traducao-PT-BR.bat`):** script dedicado para quem já tem o mod instalado. Faz varredura automática da pasta do jogo, guarda um backup intocado da instalação original antes do PT-BR (`backup-pt-br-original`), realiza upgrades copiando só o que mudou e restaura a versão anterior ou o mod original em inglês quando você quiser.
- **Correção no cartão *Tocando agora* (`now_playing=2` / *A cada música*):** corrigido o comportamento em que a troca automática de faixa não exibia o cartão da próxima música quando o jogador estava **a pé** (ouvindo por caixas de som ou fones).

---

## Passo a passo de instalação

Compatível com **GTA VI 1.0.2.1 no Windows** usando um runner compatível com VISE (Larp, Vodka, Vesper, Frontier, etc.). **Feche o jogo antes de começar.**

Escolha abaixo o cenário que corresponde ao seu caso:

### Cenário 1 — Já tenho o mod Custom Radio instalado (recomendado)

Use o script `Instalar-Traducao-PT-BR.bat` incluído no pacote. Ele atualiza a `.asi`, instala o catálogo `locales\pt-BR.json` e ativa `language=pt-BR` sem apagar suas músicas, links do YouTube, estações nem configurações do `radio.ini`.

1. Baixe o pacote `GTA6-Custom-Radio.zip` desta versão e **extraia a pasta inteira fora da pasta do jogo** (por exemplo, na Área de Trabalho ou em `Downloads`).
2. Abra a pasta extraída `GTA6-Custom-Radio` e dê dois cliques em **`Instalar-Traducao-PT-BR.bat`**.
   - Se o Windows exibir um aviso do SmartScreen, clique em **Mais informações** e depois em **Executar assim mesmo**.
3. O script fará uma **varredura automática** procurando sua instalação existente (`plugins\`, `bin\plugins\`, `script-host\` ou `bin\script-host\`).
   - Se encontrar mais de uma instalação, escolha o número correspondente.
   - Se a sua pasta estiver em um caminho personalizado não detectado, basta colar o caminho da pasta do jogo (ex.: `E:\Ports\Grand Theft Auto VI`) e pressionar `Enter`.
4. Escolha a opção **`[1]`** no menu do script:
   - **Primeira instalação da tradução:** cria automaticamente o backup original em `plugins\gta6-custom-radio\backup-pt-br-original\`, copia a nova `gta6-custom-radio.asi` e `locales\pt-BR.json`, ajusta `language=pt-BR` no `radio.ini` e confere os hashes SHA-256.
   - **Atualizações futuras (upgrade):** basta rodar o mesmo `Instalar-Traducao-PT-BR.bat` da versão nova e escolher `[1]`. Ele detecta que o PT-BR já está instalado, preserva o `backup-pt-br-original`, cria um backup datado (`backup-pt-br-AAAAMMDD-HHMMSS\`) e atualiza apenas os arquivos que mudaram.
5. Inicie o jogo, abra o menu de pausa e entre em **Configurações da rádio**.

#### Como reverter ou usar via linha de comando

Ao abrir o `Instalar-Traducao-PT-BR.bat`, você também pode escolher:
- **`[2]` Restaurar último backup de atualização:** desfaz o último upgrade e volta para a revisão anterior.
- **`[3]` Voltar para o backup original (antes do PT-BR):** restaura a `.asi` e o `radio.ini` originais que você usava antes da tradução e remove o `pt-BR.json`.

Se preferir automatizar por terminal (`cmd` ou PowerShell):

```bat
Instalar-Traducao-PT-BR.bat /install "E:\Ports\Grand Theft Auto VI"
Instalar-Traducao-PT-BR.bat /upgrade "E:\Ports\Grand Theft Auto VI"
Instalar-Traducao-PT-BR.bat /restore "E:\Ports\Grand Theft Auto VI"
Instalar-Traducao-PT-BR.bat /original "E:\Ports\Grand Theft Auto VI"
```

---

### Cenário 2 — Primeira instalação do mod (ainda não tenho o Custom Radio)

Se você nunca instalou o Custom Radio (ou precisa instalar o VISE junto):

1. Extraia o `GTA6-Custom-Radio.zip` deste fork **fora da pasta do jogo**.
2. Na pasta extraída, execute primeiro o instalador base **`Install-GTA6-Custom-Radio.cmd`**:
   - Escolha **`[1] Install / Update`** e informe a pasta onde fica o executável do seu runner (ex.: `bin` no Larp, ou a pasta principal no Vodka). Se usar **Frontier**, desative o Custom Radio interno no launcher antes e selecione a pasta raiz do runner (não selecione `script-host`).
   - Na pergunta sobre o **VISE**, escolha **`1`** se ainda não tiver o VISE instalado (recomendado: VISE `0.9.10`), ou **`2`** se já tiver um VISE funcionando e quiser instalar apenas o rádio.
3. Em seguida, execute o **`Instalar-Traducao-PT-BR.bat`** na mesma pasta extraída e escolha **`[1]`** para ativar automaticamente `language=pt-BR` no `radio.ini` (o instalador base mantém inglês por padrão para compatibilidade).
4. Coloque suas músicas em `plugins\gta6-custom-radio\music` (ou adicione links/apps pelo menu) e inicie o jogo.

---

### Cenário 3 — Instalação manual ou troca de idioma

Se preferir copiar os arquivos manualmente em uma instalação já funcional com VISE:

1. Faça backup de `plugins\gta6-custom-radio.asi` e de `plugins\gta6-custom-radio\radio.ini`.
2. Copie `plugins\gta6-custom-radio.asi` do pacote para a pasta `plugins\` do seu jogo.
3. Copie `plugins\gta6-custom-radio\locales\pt-BR.json` para `plugins\gta6-custom-radio\locales\pt-BR.json`.
4. Abra `plugins\gta6-custom-radio\radio.ini` em um editor de texto (UTF-8) e defina:
   ```ini
   language=pt-BR
   ```
   *(Para voltar a interface para inglês a qualquer momento, mude para `language=en` e reinicie o jogo. O idioma é carregado na inicialização da sessão.)*

---

## Como usar no jogo

- **Menu de configurações:** abra o menu de pausa do GTA VI e selecione **Configurações da rádio** (logo abaixo de *Configurações*). Se o seu runner não exibir a linha nativa na pausa, pressione **F7** com o jogo pausado para abrir o painel de compatibilidade.
- **Voltar rápido para sua estação:** dentro de um carro, dê **dois toques em Direcional Direita** para voltar à última estação sua que estava ouvindo (um único toque continua funcionando como seta do veículo).
- **Caixas de som a pé:** aproxime-se de uma caixa de som ou aparelho compatível no mapa e sintonize na **Custom** ou em uma das suas estações.
- **Pausa automática:** a música pausa junto com o menu de pausa do jogo. Para pausar também ao dar `Alt+Tab`, ative **Reprodução → Pausar em segundo plano**.
- **Intervalos comerciais:** em **Reprodução → Intervalos comerciais**, ajuste de `0%` (nunca) a `100%` (após cada música) para intercalar comerciais e boletins de notícia originais do GTA VI entre suas faixas.

---

## Fontes de música

### Arquivos locais (`music`)

Coloque arquivos de áudio ou pastas inteiras dentro de `plugins\gta6-custom-radio\music` (ou abra a pasta pelo menu em **Fontes → Arquivos locais → Abrir pasta music**). O mod lê subpastas automaticamente em poucos segundos, mesmo com o jogo aberto.

- **Formatos aceitos:** MP3, FLAC, WAV, OGG, MP4, M4A, AAC e WMA (vídeos MP4 tocam apenas o áudio).
- **Remoção segura pelo menu:** ao remover uma faixa em **Fontes → Arquivos locais**, ela não é apagada do disco; o mod move o arquivo para `removed-music` caso queira recuperar depois.
- **Atalhos de pasta:** você pode colocar um atalho do Windows (`.lnk`) dentro de `music` apontando para outra pasta de músicas no PC sem precisar duplicar arquivos.

### YouTube, YouTube Music e SoundCloud

Vídeos e playlists precisam ser **públicos ou não listados** (links privados não tocam).

1. Copie o link do vídeo, música ou playlist no navegador.
2. No jogo, abra **Fontes → Links do YouTube → Adicionar link copiado** (ou adicione um link por linha em `youtube.txt`, usando opcionalmente `Nome da Playlist=https://...`).
3. Aguarde o status mudar para pronto e alterne a fonte na roda de rádios (`Page Down`, `X` no Xbox ou `Quadrado` no PlayStation).

Na primeira vez que usar links online, o mod baixa automaticamente `yt-dlp`, `Deno` e `FFmpeg` para a subpasta `tools` (~150 MB). O cache padrão é de **2 GiB** e pode ser ajustado junto com o **Pré-carregamento** em **Avançado → YouTube**.

### Rádios online ao vivo (`streams.txt`)

Adicione links HTTP(S) de streams AAC ou HLS (`.m3u8`) em `plugins\gta6-custom-radio\streams.txt` (um por linha, ou `Nome=https://...`) e reinicie o jogo. Transmissões ao vivo não permitem avançar/retroceder nem repetir faixa.

### Spotify, Apple Music, TIDAL e App de mídia

Inicie a reprodução no aplicativo (o login é feito no próprio player, nunca no mod) e ative a fonte correspondente na aba **Fontes**:

- **App desktop (recomendado):** com **Usar áudio do jogo** ligado, o som do player entra nos alto-falantes do carro e das caixas de som com áudio 3D e abafamento, reduzindo a saída duplicada do Windows automaticamente.
- **Navegador web:** toca direto pelo navegador, sem efeitos 3D do jogo.
- **Spotify no carro parado e em diálogos:** na aba **Reprodução**, você pode ajustar o volume do Spotify durante falas, ligações e cutscenes, além de permitir que a música continue tocando perto do carro estacionado ao sair com dois toques em `Y` / `Triângulo`.
- **Spotifast / Soloist (Vodka):** opções dedicadas disponíveis em **Avançado → Spotifast / Soloist** ([detalhes técnicos](soloist/README.md)).

### Plex e Subsonic (Navidrome, Gonic)

- **Plex:** inicie o jogo uma vez para gerar `plex.txt`, preencha `server=http://127.0.0.1:32400` e `token=SEU_TOKEN`, escolha `*` (todas as playlists), `library` ou nomes específicos por linha e reinicie.
- **Subsonic:** preencha `server=`, `username=` e `password=` em `subsonic.ini` e reinicie. **Mantenha `plex.txt` e `subsonic.ini` privados** e nunca publique esses arquivos ao enviar logs.

---

## Suas próprias estações e grupos

Quer várias rádios separadas na roda em vez de concentrar tudo na Custom?

1. Com **Usar áudio do jogo** ativado, abra **Configurações da rádio → Estações**, ligue **Múltiplas estações** e reinicie o jogo.
2. A estação **Custom** passa a tocar apenas a pasta `music`, enquanto cada pasta dentro de `stations\` (com músicas e um `logo.png` quadrado opcional) e cada fonte ativa (Spotify, Apple Music, TIDAL, links do YouTube, streams e playlists) ganha **um espaço próprio na roda de rádios** (até 89 estações extras).
3. Selecione qualquer estação na aba **Estações** para editar:
   - **Nome** (pelo teclado ou pelo seletor de caracteres no controle), **Volume** e **Ordem aleatória** (aplicados na hora).
   - **Exibir na roda de rádios**, **Posição** e **Grupo** (aplicados no próximo início do jogo).
   - **Rádios do mundo...** (define qual gênero de carros e lojas do mapa pode sintonizar aquela estação e com qual chance).

### Grupos de estações

Para não poluir a roda quando tiver muitas pastas, crie um **Grupo** em **Avançado → Grupos → Novo grupo...**, entre na página de cada estação na aba **Estações**, defina o campo **Grupo** e reinicie o jogo. O grupo ocupa um único ícone na roda, e o botão de trocar fonte alterna apenas entre as estações daquele grupo.

---

## Controles

Atalhos padrão em instalações limpas (`Predefinição de controles: Personalizado`). Atualizações mantêm seus atalhos salvos.

| Ação | Teclado | Xbox (roda aberta) | PlayStation (roda aberta) |
| :--- | :--- | :--- | :--- |
| Próxima música / Música anterior | `End` / `Home` | Direcional `↑` / `↓` | Direcional `↑` / `↓` |
| Tocar / pausar | `Pause` | — | — |
| Retroceder / Avançar na faixa | `U` / `O` | `LT` / `RT` | `L2` / `R2` |
| Diminuir / Aumentar volume | `-` / `=` | `B` / `Y` | `Bola` / `Triângulo` |
| Próxima fonte | `Page Down` | `X` | `Quadrado` |
| Fonte anterior | `Page Up` | — | — |

### Predefinições prontas (`Predefinição de controles`)

No topo da aba **Controles**, você pode trocar **Predefinição de controles** de *Personalizado* para **Automático** (teclado + controle juntos), **Xbox**, **DualSense** ou **Teclado** e reiniciar o jogo. Com uma predefinição ativa, os atalhos de teclado passam a caber até em teclados compactos 60% (`=` / `-` para músicas, `.` / `,` para fontes, `P` para pausar, `[` para repetir, `0` / `9` para volume e `O` / `U` para buscar). Para voltar a editar teclas individualmente, mude a predefinição de volta para **Personalizado**.

---

## Onde ficam seus arquivos

| Tipo de instalação | Pasta de dados do mod |
| :--- | :--- |
| Runners standalone (Larp, Vodka, etc.) | `<pasta do EXE do runner>\plugins\gta6-custom-radio\` |
| Frontier | `<pasta do runner>\bin\script-host\gta6-custom-radio\` |

Arquivos principais dentro dessa pasta:
- `radio.ini` — configurações gerais do mod (incluindo `language=pt-BR`).
- `locales\pt-BR.json` — catálogo completo da tradução para português do Brasil.
- `backup-pt-br-original\` e `backup-pt-br-*` — backups automáticos criados pelo `Instalar-Traducao-PT-BR.bat`.
- `music\` e `stations\` — suas músicas locais, estações extras e grupos (`station.ini` / `group.ini`).
- `youtube.txt`, `streams.txt`, `plex.txt`, `subsonic.ini` — links e servidores configurados.
- `radio.log` e `radio.log.1` — registros da sessão atual e da sessão anterior para diagnóstico.

Referência completa de parâmetros de arquivo: [SETTINGS.md](SETTINGS.md).

---

## Solução de problemas

| Sintoma | O que verificar |
| :--- | :--- |
| Menu continua em inglês | Confira se `locales\pt-BR.json` existe dentro de `plugins\gta6-custom-radio\locales\` e se `radio.ini` contém `language=pt-BR` sem `;` no início da linha. Reinicie o jogo após alterar. Veja linhas `i18n:` no `radio.log`. |
| Linha **Configurações da rádio** não aparece na pausa | Aguarde o save terminar de carregar. Em runners sem suporte aos widgets nativos da pausa, pause o jogo e pressione **F7** (ou clique no canto inferior esquerdo). |
| Sem som na estação Custom | Verifique a fonte ativa, o volume da Custom na aba **Reprodução** e o volume de Mídia do próprio jogo. Se houver um `gta6-fm.asi` antigo na pasta `plugins`, remova-o. |
| Estação ou grupo novo não apareceu na roda | Mudanças de pasta, grupo, posição e visibilidade na roda exigem **reiniciar o jogo** (o topo da aba **Estações** avisa quando há alterações pendentes). |
| Cartão *Tocando agora* ou barra de progresso não aparecem | Em **Aparência**, confira **Tocando agora** (`Ao mudar a rádio` ou `A cada música`) e **Exibir barra de progresso**. Verifique também se `enable_overlay=true` está ativo no `vise.ini` (ou teste modo janela sem bordas). |
| Não consigo redefinir teclas ou botões no menu | Uma predefinição pronta bloqueia a edição individual. Mude **Controles → Predefinição de controles** para **Personalizado** e reinicie. |
| Comandos de teclado duplicados no Larp / Vodka | Feche o jogo e renomeie `plugins\vise-mnk.asi` para `vise-mnk.asi.off`. |

Para checar automaticamente se houve erros na última sessão do jogo:

```powershell
python tools/check_log.py "<pasta-do-runner>\plugins\gta6-custom-radio\radio.log" --last
```

---

## Compilando e validando a partir do código-fonte

Requisitos no Windows x64: **Visual Studio 2022** (Desktop C++ `v143` + Windows SDK), **CMake 3.24+**, **Python 3.12+** e **Rust estável** (`x86_64-pc-windows-msvc`).

```powershell
# 1. Validar inventário de chaves e catálogo PT-BR (limites estritos de largura e placeholders)
python tools/export_i18n_inventory.py --check
python tools/check_i18n.py --self-test
python tools/check_i18n.py --strict-length --audit-sources

# 2. Compilar plugin, biblioteca nativa Rust e executar todas as 24 etapas da suíte de testes
python tools/check_all.py
```

---

## Licença e créditos

O código do GTA6 Custom Radio (incluindo as alterações deste fork) é software livre distribuído sob a licença **GNU General Public License v3.0 ou posterior** ([LICENSE](LICENSE)). Você pode usar, modificar e redistribuir desde que mantenha a mesma licença, disponibilize o código-fonte e preserve os créditos.

A licença cobre exclusivamente o código do mod — nenhum arquivo, marca, áudio ou dado do GTA VI (propriedade da Rockstar Games e Take-Two Interactive) faz parte deste repositório. Componentes de terceiros mantêm suas próprias licenças: MinHook ([BSD 2-clause](third_party/minhook/LICENSE.txt)), `dr_mp3` / `dr_flac` / `dr_wav` / `stb_vorbis` (domínio público / MIT) e VISE SDK (MIT).

### Créditos

- **Fork PT-BR, motor de localização `fm::i18n`, polimento de interface e automação de upgrade:** [Matheus Estrela (theVyke)](https://github.com/theVyke/GTA-6-Custom-Radio-Station-PT_BR)
- **GTA6 Custom Radio (projeto original PC/VISE):** [kunaiss](https://github.com/kunaiss/GTA-6-Custom-Radio-Station), [Switchbladd](https://github.com/Switchbladd), [gcardoso93](https://github.com/gcardoso93), [JaredWogan](https://github.com/JaredWogan), [Mbappinho](https://github.com/Mbappinho) e demais contribuidores do repositório upstream
- **GTA6-FM (conceito original e mod base de PS5):** [mastersword64](https://github.com/mastersword64/GTA6-FM)
- **VISE (Script Extender e SDK):** [letilav0](https://github.com/letilav0/VISE)
