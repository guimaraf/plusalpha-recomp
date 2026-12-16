# Importar lutadores do EX2 Plus para o EX Plus Alpha

Guia do processo, escrito durante a importação do primeiro lutador (Sagat). O objetivo é **expandir o EX Plus Alpha**: o EX2 Plus serve só de fonte de material (modelo, texturas, animações e dados dos golpes). O jeito de jogar continua o do α.

Nada do jogo entra no repositório: as ferramentas leem o disco do próprio jogador (`PlusAlphaProject/disc-a/` e `PlusAlphaProject/disc-ex2/`), e o resultado fica em pastas ignoradas pelo Git.

## Decisões (2026-12-16)

- **Entrada por variante com Select**, como a [Evil Sakura](EVIL_SAKURA.md): nenhum desenho novo na tela de seleção. No jogo original, só Akuma, M. Bison e Garuda têm variante com Select; a Evil Sakura é a quarta.
- **Slots:**
  - Sagat entra no slot do **Ryu** (Select sobre o Ryu). O Ryu já tem duas versões no α (Ryu e Evil Ryu, que tem slot próprio), e o Ryu do EX2 não será importado.
  - A Kairi do EX2 entra no slot da **Kairi**. Ela precisa do modelo do EX2: o cabelo, a roupa e o próprio modelo são diferentes, então não basta repintar a Kairi do α.
  - Slots que ficam para o futuro: Blanka, Vega, Vulcano Rosso, Shadow e outros.
- **Sem a mecânica Excel.** O EX2 tem animações e código para ela; nada disso é importado, o que também economiza espaço.
- **Super de nível 3:** só se sobrar espaço, como bônus.
- **Voz:** no começo fica a do lutador do slot (Ryu, no caso do Sagat). As vozes próprias entram depois que as animações estiverem acertadas.
- **Um mod só, "Extra Characters"** (decisão de 2026-12-16): em vez de um mod por lutador, o mod da Evil Sakura passa a se chamar Extra Characters e reúne todos os lutadores extras (Evil Sakura, Sagat e os próximos). A descrição no launcher lista os lutadores incluídos e como escolher cada um, no mesmo estilo da descrição atual da Evil Sakura. Um único interruptor no launcher.
- **Ordem:** primeiro mapear todas as animações do EX2 (nomes, como no [Model View](MODEL_VIEW.md) do α); depois importar.

## Etapas

| Etapa | O quê | Estado |
|---|---|---|
| 1 | Comparar as animações dos lutadores repetidos com as do α e herdar os nomes | feita (2026-12-16) |
| 2 | Gravar no EX2 as ações de todos os lutadores, para nomear as animações novas | gravador pronto (`record_moves2.py`) e validado no Sagat e no Ryu (2026-12-16); falta gravar os demais lutadores |
| 3 | Classificar as animações do lutador escolhido: o que vem do α, o que é novo, o que fica de fora (Excel, nível 3) | a fazer |
| 4 | Converter modelo, textura e animações para o formato do α | a fazer |
| 5 | Golpes: montar sobre o código do lutador do slot, com os números do EX2 | a fazer |
| 6 | Vozes e sons | a fazer |

## Etapa 1: comparação com o α

Ferramenta: `tools/model_view2/alpha_map.py` (testes em `tools/tests/test_alpha_map.py`).

```
cd PlusAlphaProject
python tools/model_view2/alpha_map.py                 # os 15 pares
python tools/model_view2/alpha_map.py --pairs 0C:0C   # só o Ryu
```

Ela precisa das gravações do α (`local/model_view/clips/PLxx.json`, feitas por `tools/model_view/record_moves.py`).

### Como compara

- Para cada animação do banco do lutador no EX2 (ids `0x300` em diante), procura no banco do mesmo personagem no α a mais próxima. A medida é a diferença média dos ângulos dos ossos, quadro a quadro (4096 = uma volta), com as duas animações reamostradas no tamanho da maior.
- Classes:
  - **igual**: mesma quantidade de quadros e diferença menor que 1;
  - **parecida**: diferença menor que 60;
  - **exclusiva**: o resto, animação nova do EX2.
- Cada ação gravada no α (por exemplo "Chute forte em pé (perto)") passa para o EX2 quando todas as animações do lutador que ela usa são "iguais". Os ids são trocados pelos do EX2, e a trajetória gravada no α é mantida.
- Pares de lutadores (id do EX2 ← id do α): Kairi 00←00, Hokuto 01←01, D. Dark 03←03, Pullum 04←04, Skullomania 06←06, Jack 08←08, Guile 09←09, Dhalsim 0A←18, Garuda 0B←15, Ryu 0C←0C, Ken 0D←0D, Chun-Li 0E←0E, Zangief 0F←0F, M. Bison 15←14, Darun 17←02.

Saída (ignorada pelo Git): `local/model_view2/alpha_map/PLxx.json` por lutador do EX2 (classe de cada animação, ações herdadas e ações sem herança) e `resumo.json`.

### Resultado (2026-12-16)

- **Animações comuns** (ids abaixo de `0x300`: andar, pular, levar golpe, cair etc.): as 70 do α são iguais às do EX2, com os mesmos ids.
- **Não houve nenhuma "parecida":** cada animação ou é idêntica à do α ou é nova. Quando a Arika reaproveitou uma animação, copiou sem mudar.
- Nos 15 lutadores repetidos, **580 animações são iguais** às do α e **236 são novas**.

| Lutador (EX2) | Iguais | Novas | Ações herdadas do α |
|---|---|---|---|
| Kairi | 32 | 15 | 91 de 96 |
| Hokuto | 40 | 11 | 76 de 91 |
| D. Dark | 40 | 15 | 77 de 88 |
| Pullum | 42 | 22 | 80 de 90 |
| Skullomania | 58 | 34 | 81 de 98 |
| Jack | 37 | 17 | 77 de 91 |
| Guile | 34 | 7 | 72 de 82 |
| Dhalsim | 50 | 15 | 75 de 91 |
| Garuda | 32 | 13 | 71 de 92 |
| Ryu | 28 | 13 | 72 de 86 |
| Ken | 28 | 16 | 70 de 87 |
| Chun-Li | 37 | 10 | 81 de 88 |
| Zangief | 46 | 22 | 91 de 94 |
| M. Bison | 41 | 2 | 80 de 87 |
| Darun | 35 | 24 | 91 de 100 |

- Os lutadores que só existem no EX2 não têm com o que comparar. Eles somam 536 animações próprias: Nanase 58, Sharon 57, Shadow 94, Blanka 63, Vega 61, **Sagat 46**, V. Rosso 52, Area 65 e Hayate 40 (contadas sem as entradas repetidas do índice).
- **Kairi:** 91 das 96 ações do α existem iguais no EX2. As que faltam são o especial secreto, dois Shinki-Hatsudo e as duas poses de vitória. A importação da Kairi do EX2 deve aproveitar quase todas as animações da Kairi do α e trocar principalmente o modelo e a textura.

### O que fica para a etapa 2

As 236 animações novas dos lutadores repetidos e as 536 dos lutadores só do EX2 precisam ser nomeadas pela gravação no próprio EX2.

## Etapa 2: gravação no EX2

O gravador do α (`tools/model_view/record_moves.py`) controla uma luta pela porta de debug e lê, a cada quadro, a animação e a posição dos dois lutadores (comando `read_frame_ram_range`).

- O EX2 instalado pelo launcher usa uma versão antiga do psxrecomp, sem esse comando. O EX2 é compilado com o nosso psxrecomp dentro de `ex2plus-recomp/` (checkout de referência, ignorado pelo Git), e essa build fica no disco como ferramenta permanente de análise.
- O port do EX2 depende de duas correções do agendador de tarefas do psxrecomp feitas pelo autor do port (`09ff2311` e `36e124d3`, no fork `strider973/psxrecomp`, branch `sfex2p-v032`), que o nosso fork não tem.

### Build de análise do EX2 (2026-12-16)

- `ex2plus-recomp/psxrecomp` é um clone local do nosso fork, na branch local `ex2-analysis`, com as duas correções aplicadas por cherry-pick, sem conflito (`58f53e41` e `ff46ddaa`, sem push). `ex2plus-recomp/recomp-ui` é um clone do nosso recomp-ui.
- Executável: `ex2plus-recomp/build-debug/Street_Fighter_EX2_Plus.exe` (RelWithDebInfo, `PSX_DEBUG_TOOLS=ON`, netplay desligado). Fica no disco como ferramenta permanente.
- Os comandos abaixo rodam no PowerShell, a partir de `ex2plus-recomp`.
- Gerar o código:

  ```
  . ..\tools\env.ps1
  & $env:PLUSALPHA_PYTHON psxrecomp\psxrecomp_cli.py generate --config game.toml --project-root . --disc "<disco do EX2>.cue" --bios <SCPH1001.BIN> --no-toolchain-download
  ```

- Configurar a build: `cmake -S . -B build-debug -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo -DPSX_DEBUG_TOOLS=ON -DPSX_RECOMP_UI=ON -DPSX_NETPLAY=OFF`, com os compiladores do toolchain portátil (`$env:PLUSALPHA_UCRT_BIN`: `gcc.exe`, `c++.exe`, `windres.exe`, `ninja.exe`) e `-DPSX_PYTHON` apontando para `$env:PLUSALPHA_PYTHON`.
- Compilar: `cmake --build build-debug --target psx-runtime --parallel 6` (cerca de 7 min).
- Abrir direto, sem o launcher, com a porta de debug. O comando roda a partir de `ex2plus-recomp/build-debug`, com `tools\msys64\ucrt64\bin` no `PATH`, porque a build não é estática e, sem isso, o programa fecha sem mensagem:

  ```
  .\Street_Fighter_EX2_Plus.exe --no-launcher --game game.toml --memcard-dir saves --bios <SCPH1001.BIN> --disc "<disco do EX2>.cue" --debug-port 4370 [--hidden-window]
  ```

  A porta responde depois de cerca de 20 s. `read_frame_ram_range` só devolve dados depois de um `set_snapshot` no endereço desejado (4 regiões).
- Conferido: chega à tela de título, e `ping`, `frame` e `read_frame_ram_range` respondem. Ainda não foi conferido o retorno ao Mode Select, a tela preta que as duas correções resolvem.

### Endereços do EX2 para o gravador (medidos ao vivo, 2026-12-16)

Medidos na build de análise, com Ryu e Sagat nos dois lados. O lutador do EX2 tem a mesma organização do α, mas com outros deslocamentos.

| O quê | α | EX2 |
|---|---|---|
| Lutador do lado 1 | `0x801D4EA0` | `0x801E7FD0` |
| Distância até o lado 2 | `+0x1528` | `+0x187C` (`0x801E984C`) |
| Id do lutador | `+2` (u8) | `+2` (u8) |
| x, y, z, rotação y (s16) | `+0x12`, `+0x16`, `+0x1A`, `+0x4A` | iguais; y negativo é para cima; z ficou sempre 0 |
| Id da animação (u16) | `+0x1D6` | `+0x1DA` |
| Quadro da animação (s16) | `+0x1DA` | `+0x1E0` (−1 na troca, depois 0, 1, 2…) |
| Tique (s32) | `+0x1DC` | não há; usar o quadro |
| Ponteiro do oponente | — | `+0x68` (lido pela função que troca a animação, `0x8013DC94`) |
| Cena | `0x801D39B8` (1 = luta, 7 = Mode Select) | `0x801E6670` (7 = Mode Select, 0 = seleção). Vale 1 já na tela de carregamento |
| Estado da partida | `0x801D39E4` (`0x200` = round, `0x400` = partida) | `0x801E669C`; nas primeiras medições os dois bits ligaram juntos no primeiro nocaute. Na gravação do gravador (três rounds) eles se separam: `0x383` no fim do round e `0x783` no decisivo, e é isso que o `record_moves2.py` usa |
| Lutador sob o cursor | `0x801DC9D1 + lado` (célula) | `0x801E6680 + lado` (já é o id do lutador) |
| Controle (u16, ativo em 0) | `0x801E9970 + 2 × controle`, Select = `0x0100` | `0x801EEB3A + 0x22 × controle`; Select = `0x0001`, Start = `0x0008`, quadrado = `0x8000` |
| Modo Versus | `0x801DC9D0` | não encontrado; não é necessário, porque o roteiro entra no Versus pelo menu |

- **Botões do EX2:** LP = quadrado, MP = triângulo, HP = R1, LK = X, MK = círculo, HK = R2. No α, HP = L1 e HK = R1. Os atalhos de três botões, Excel e Guard Break vêm sem botão.
- **Grade de seleção:** duas linhas de 10, que dão a volta nas bordas: `0C 0D 0E 0F 0A 10 09 11 15 16` e `04 17 06 05 03 01 02 08 18 19`. A escolha é feita apertando para o lado até o id sob o cursor ser o desejado.
- **Roteiro testado** (scripts de teste em `.tmp/claude/ex2/scripts/`: `dbg.py`, `boot.py`, `nav.py` e `fightready.py`):
  1. com memory card que libera todos os lutadores, apertar Start a cada ~90 quadros até a cena ser 7 (o número de toques varia por causa da abertura e do ranking);
  2. no Mode Select: baixo, X (Battle Mode), X (Player Select), Start no controle 2 (sem isso o lado 2 fica com a CPU);
  3. em cada lado, direita até o id certo; X no lado 1 e X no lado 2; não há escolha de cenário nem de cor, e o jogo vai direto ao carregamento;
  4. a luta começa quando o lado 1 está em x = −352 na postura; o controle só responde cerca de 90 quadros depois (abertura "ROUND 1"). Salvar e carregar savestate pela porta funciona.
- **Postura:** cada lutador tem duas animações de postura, a de volta e a parada (Ryu `0x32C`/`0x32D`, Sagat `0x300`/`0x301`).
- **Fim da partida:** depois do nocaute decisivo aparece o menu CONTINUE / CHARACTER CHANGE / EXIT; EXIT volta ao Mode Select.

### Gravador do EX2 (`record_moves2.py`, 2026-12-16)

Adaptação do gravador do α ([Model View](MODEL_VIEW.md#gravar-as-ações)): mesma ideia, mesmo esquema de saída, outro jogo.

```
cd PlusAlphaProject
python tools/model_view2/record_moves2.py --chars "16,0C"        # Sagat e Ryu, ids do EX2 em hexa, entre aspas no PowerShell
python tools/model_view2/record_moves2.py --chars 0C --compare-only   # só confere a gravação contra o alpha_map, sem abrir o jogo
```

- **Pré-requisitos:** a build de análise (`ex2plus-recomp/build-debug`), o disco do EX2 (`disc-ex2`), a BIOS (`E:\GamesRecompsPorts\PS1\SCPH1001.BIN` ou `gameFiles/bios`) e um memory card do EX2 com tudo liberado (`--card`; padrão: `local/model_view2/ex2_card1.mcd`, ou `.tmp/claude/ex2/mc/card1.mcd`). O card é copiado para a pasta da evidência; o original não é tocado. Porta de debug 4370 (`--port`), uma instância por vez. O jogo abre oculto e é fechado pelo próprio script.
- **Arquivos:** `tools/model_view2/record_moves2.py` (jogo, navegação, gravação e conferência), `tools/model_view2/ex2_moves.py` (lista de golpes do EX2 e plano de ações) e `tools/tests/test_record_moves2.py` (22 testes das partes puras). Do α reaproveita `model_view/moves.py` (a parte comum do plano, extraída sem mudar o comportamento para `base_actions()`) e `model_view/record_moves.py` (corte, descarte e rótulos).
- **Roteiro (do boot ao fim, sem intervenção, cerca de 3 min de boot mais 3,5 min por lutador):** Start até a cena 7; Option > Game Option com DAMAGE em LIGHT e TIME STOP em ON; savestate do menu; Versus; Start no controle 2; cursor até o id nos dois lados; espera a luta; barra cheia; plano; fim de round e de luta.
- **Início da luta:** a cena vale 1 já no carregamento e o lado 1 fica numa pose de abertura (no Sagat, `0x317`) por cerca de 500 quadros; o controle só responde quando ele entra na mesma postura do lado 2. O script espera `x = −352` e as duas animações iguais, duas vezes seguidas, antes de salvar o estado da luta.
- **Barra cheia:** no EX2 a barra tem três segmentos e fica toda vermelha com os três níveis. Trocar especiais, como no α, derrubava um dos lados antes de a barra encher. Aqui o lado 1 solta especiais e o lado 2 segura para trás (defende): só a barra do lado 1 enche, sem perder vida. O estado é salvo com os dois na postura, depois de o lado 1 se afastar. O super de nível 3 (Tiger Storm, Shin-Shoryu-Ken) sai desse estado.
- **Plano:** as 51 ações comuns do α (movimentos, normais perto/longe/agachado/no ar, arremessos, defesa e dano) mais um item por golpe da lista do `OVL3/ARCADE.OVL` (carga em `0x80100000`, tabela em `0x1F28`, entradas de 20 bytes). Tipo 0 = golpe único, 1 = especial (três forças), 2 = super, 3 = super de nível 3 (só soco forte ou os três botões). Ícones do comando: os do α mais `0x02/0x03/0x04` (prefixo fraco/médio/forte do botão), `0x12` (alternativa), `0x1E` (repete o movimento) e `0x1A/0x1B/0x1C` (diagonais da carga). Não são gravados: continuações (`@Shin`, que só saem depois de outro golpe), sequências de botões (Renbu, Kyouja-Renbu) e Excel/Guard Break (sem botão); `resumo.json` lista os que ficaram sem comando.
- **Botões:** HP = R1 e HK = R2 (no α, L1 e R1). Não há tique: `tk` repete o quadro da animação (`fr`, em `+0x1E0`). Arremessos cuja animação já aparece num golpe normal (o botão não agarrou e saiu um normal perto) vão para os descartados; nenhum caiu aí no Sagat nem no Ryu.
- **Fim de round e de luta:** o lado 1 ataca até o estado da partida (`0x801E669C`) ligar `0x200` (round) e depois `0x400` (luta). Nesta build, com três rounds, os bits se separaram: `0x383` no fim do round e `0x783` no decisivo. O vencedor começa na primeira pose que ainda não apareceu em nenhum clip; o derrotado, na queda que leva ao corpo no chão (o Sagat usa a mesma animação de corpo no chão `0x118` em arremessos e no nocaute). A pose repetida até o fim é cortada em 90 quadros. As poses de vitória e de queda são sorteadas pelo jogo; cada execução grava uma delas.
- **Saída:** `local/model_view2/clips/PLxx.json` (ignorado pelo Git), no esquema do α: `lutador`, `versao`, `postura`, `descartados`, `clips` (`chave`, `nome`, `grupo`, `lado`, `comando`, `anim`, `fr`, `tk`, `x`, `y`, `z`, `ry`). Evidências em `relatorios/model_view2/gravacao/<data>/`: `PLxx_bruto.json` (clips sem descarte e lista dos golpes sem comando), `PLxx_luta.png`, `game_option.png`, `resumo.json`, logs do jogo e, para lutadores do alpha_map, `PLxx_conferencia_alpha_map.json`.

#### Resultado (2026-12-16, uma execução, `--chars "16,0C"`)

| | Sagat (`16`) | Ryu (`0C`) |
|---|---|---|
| Duração da gravação | 211 s | 200 s |
| Clips (lado 1 e lado 2) | 88 (68 do lado 1) | 87 |
| Golpes da lista gravados | 10 de 10 (Tiger Fake, Tiger Shot, Ground Tiger Shot, Tiger Blow, Tiger Crush, Tiger Cannon, Ground Tiger Cannon, Tiger Raid, Tiger Cyclone, Tiger Storm) | 9 de 9 (Sempuu-Kyaku, Kyubi-Kudaki, Hadou-Ken, Shakunetsu-Hadou-Ken, Shoryu-Ken, Tatsumaki-Sempuu-Kyaku, Shinku-Hadou-Ken, Shinku-Tatsumaki, Shin-Shoryu-Ken) |
| Sem comando, descartados | nenhum | nenhum |
| Animações próprias (≥ `0x300`) do banco | 39 de 46 | 26 de 41 |

- **Sagat:** cada golpe saiu com animação própria: Tiger Fake `0x338`; Tiger Shot `0x317`–`0x319`; Ground Tiger Shot `0x31A`–`0x31C`; Tiger Blow `0x31D`–`0x31F` (o forte acrescenta `0x339`); Tiger Crush `0x320`–`0x322`; Tiger Cannon `0x32B`; Ground Tiger Cannon `0x32C`; Tiger Raid `0x32D`/`0x32E`; Tiger Cyclone `0x32F`–`0x331`; Tiger Storm (nível 3) `0x332`/`0x336`. Os arremessos usam `0x323`/`0x324` (MP e HP) e `0x325`/`0x326` com o corpo do adversário em `0x328`/`0x329` (MK e HK); o fim do round e da luta saiu com as poses `0x306`/`0x307`. **Ficaram sem ação as 7 animações** `0x308`, `0x309`, `0x30A` (11, 12 e 55 quadros), `0x334`, `0x335`, `0x337` e `0x33B` (laço de 80 quadros): nenhuma ação do plano as provoca. Pelo tamanho e pelo que o plano deixa de fora, são candidatas a poses de vitória que o jogo não sorteou, provocação e golpes de Excel ou de situação, mas isso não foi verificado.
- **Ryu, conferência com a etapa 1** (`PL0C_conferencia_alpha_map.json`, `--compare-only` repete a conta): das 72 ações que o alpha_map herdou do α, **55 batem exatamente** na sequência de ids, **9 batem com uma animação a mais no começo ou no fim** (a volta à postura, por exemplo `0x10E` no fim dos arremessos), **3 não batem** (`fim_round1`, `fim_luta0` e `fim_luta1`: poses de vitória e de nocaute sorteadas) e **5 não têm chave comparável** (golpes `cmdN` e `uniN` do α, cuja chave depende da ordem do plano de cada jogo; os nomes saíram do mesmo jeito: Hadou-Ken, Shoryu-Ken etc. com animações `0x301`–`0x309`). Nas ações de base (movimentos, normais, arremessos, defesa e dano), 64 de 64 concordam com o que a etapa 1 previu.
- **Ryu, animações próprias sem ação** (15): `0x300`, `0x30A`, `0x30D`, `0x310`, `0x31D` e `0x325`–`0x329` são "iguais" ao α, e também não aparecem na gravação do α (nenhuma ação alcança essas animações nos dois jogos); `0x32A`, `0x32B`, `0x332`, `0x333` e `0x336` são exclusivas do EX2 (classificação da etapa 1).

## Fatos úteis sobre o EX2

- **Código do EX2 recompilado:** o código C gerado do port do EX2 cobre só o executável (a partir de `0x80130000`), e o arquivo de símbolos tem um único nome. Os golpes ficam nos overlays `OVL/PLxx_1.OVL`, carregados em `0x8002C000`, fora desse código.
- **Formatos:** ver [Model View 2](MODEL_VIEW2.md). Diferenças que pesam na importação:
  - as poses do EX2 são comprimidas (máscara de ossos e diferenças) e as do α têm 79 bytes cada;
  - a malha do EX2 tem vértices indexados e uma parte de pele nas juntas, com polígonos presos a dois ossos; a do α só tem partes rígidas, cada uma presa a um osso.
- **Lista de comandos do Sagat** (tabela de comandos do EX2): Tiger Fake, Tiger Shot, Ground Tiger Shot, Tiger Blow, Tiger Crush, Tiger Cannon, Ground Tiger Cannon, Tiger Raid, Tiger Cyclone e Tiger Storm (nível 3).
- **Tamanhos** (Sagat do EX2 contra o Ryu do α):

| Arquivo | Tamanho |
|---|---|
| overlay do Sagat no EX2 (`OVL/PL16_1.OVL`) | `0xC40F` bytes |
| overlay do Ryu no α (`OVL/PL0C_1.OVL`) | `0x95F0` bytes (na Sakura, a janela do overlay medida é de `0xB800`; ver [Evil Sakura](EVIL_SAKURA.md)) |
| arquivo do Sagat no EX2 (`PL/P16X.PAC`) | `0x29B48` bytes |
| arquivo do Ryu no α (`PL/P0C.PAC`) | `0x4C39C` bytes |
