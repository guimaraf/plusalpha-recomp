# Importar lutadores do EX2 Plus para o EX Plus Alpha

> **Sagat concluído (2026-12-17).** O usuário declarou o Sagat concluído: modelo, animações, normais, colisores, combos, arremessos, especiais, supers, Tiger Storm (nível 3), movimentação, vozes e nome na luta. O mini-jogo de timing do Tiger Storm foi **descartado** em definitivo. Para importar o próximo lutador do EX2, siga o [roteiro do próximo lutador](ROTEIRO_PROXIMO_LUTADOR_EX2.md); este documento fica como registro detalhado do que foi feito no Sagat. Todas as entregas abaixo foram aprovadas no teste manual do usuário (2026-12-17); alguns textos de pontos que "só o teste confirma" ficam como registro histórico.

> **Pendência resolvida (2026-12-18):** no Tiger Storm (nível 3) a magia às vezes não pegava o adversário (relato de 2026-12-17). Corrigido na 5ª rodada (aproximação do adversário lançado entre o 2º e o 3º chute + raio 0x68 da bola na mão; seção Tiger Storm) e **aprovado no teste manual do usuário em 2026-12-18**: com personagens pequenos e grandes, várias vezes, todos os acertos entraram (joelhadas e magia).

Guia do processo, escrito durante a importação do primeiro lutador (Sagat). O objetivo é **expandir o EX Plus Alpha**: o EX2 Plus serve só de fonte de material (modelo, texturas, animações e dados dos golpes). O jeito de jogar continua o do α.

Nada do jogo entra no repositório: as ferramentas leem o disco do próprio jogador (`PlusAlphaProject/disc-a/` e `PlusAlphaProject/disc-ex2/`), e o resultado fica em pastas ignoradas pelo Git.

## Decisões (2026-12-16)

- **Entrada por variante com Select**, como a [Evil Sakura](EVIL_SAKURA.md): a grade não muda; o painel do lado mostra o rosto e o nome do extra ([ROSTO_E_NOME_NA_SELECAO.md](ROSTO_E_NOME_NA_SELECAO.md)). No jogo original, só Akuma, M. Bison e Garuda têm variante com Select; a Evil Sakura é a quarta.
- **Slots:**
  - Sagat entra no slot do **Ryu** (Select sobre o Ryu). O Ryu já tem duas versões no α (Ryu e Evil Ryu, que tem slot próprio), e o Ryu do EX2 não será importado.
  - A Kairi do EX2 entra no slot da **Kairi**. Ela precisa do modelo do EX2: o cabelo, a roupa e o próprio modelo são diferentes, então não basta repintar a Kairi do α.
  - Slots que ficam para o futuro: Blanka, Vega, Vulcano Rosso, Shadow e outros.
- **Sem a mecânica Excel.** O EX2 tem animações e código para ela; nada disso é importado, o que também economiza espaço.
- **Super de nível 3:** só se sobrar espaço, como bônus.
- **Voz:** no começo ficou a do lutador do slot (Ryu, no caso do Sagat); as vozes próprias do Sagat entraram na etapa 6 (2026-12-17): banco de som e linhas do EX2, só no lado dele.
- **Um mod só, "Extra Characters"** (decisão de 2026-12-16): em vez de um mod por lutador, o mod da Evil Sakura passa a se chamar Extra Characters e reúne todos os lutadores extras (Evil Sakura, Sagat e os próximos). A descrição no launcher lista os lutadores incluídos e como escolher cada um, no mesmo estilo da descrição atual da Evil Sakura. Um único interruptor no launcher.
- **Ordem:** primeiro mapear todas as animações do EX2 (nomes, como no [Model View](MODEL_VIEW.md) do α); depois importar.

## Etapas

| Etapa | O quê | Estado |
|---|---|---|
| 1 | Comparar as animações dos lutadores repetidos com as do α e herdar os nomes | feita (2026-12-16) |
| 2 | Gravar no EX2 as ações de todos os lutadores, para nomear as animações novas | gravador pronto (`record_moves2.py`) e validado no Sagat e no Ryu (2026-12-16); falta gravar os demais lutadores |
| 3 | Classificar as animações do lutador escolhido: o que vem do α, o que é novo, o que fica de fora (Excel, nível 3) | feita na prática dentro da etapa 4 para o Sagat (tabela `MAPPINGS`, apelidos e ids extras em `ex2_anims.py`); não houve um passo separado |
| 4 | Converter modelo, textura e animações para o formato do α | modelo, textura e esqueleto do Sagat no jogo (2026-12-16); banco de animações do Sagat convertido e ligado à postura, ao andar, aos normais, aos arremessos e à vitória (2026-12-16, aprovado no teste manual); poses de vitória `0x327`/`0x328`/`0x32A` do Ryu trocadas pela `0x307` do Sagat (2026-12-16; em 2026-12-17 o laço passou a ser só a parte final e o soco forte agachado ganhou o colisor do Sagat; aguardando teste manual) |
| 5 | Golpes: montar sobre o código do lutador do slot, com os números do EX2 | fase 1 (colisores e dano) e arremessos (soco e chute) implementados em 2026-12-16; especiais (Tiger Shot, Ground Tiger Shot, Tiger Blow, Tiger Crush, Tiger Fake) implementados e aprovados no teste manual em 2026-12-17; Guard Break, supers e Tiger Storm (nível 3, sem o mini-jogo, descartado) e movimentação (caminhada e pulo, `sagat_apply_motion`) implementados em 2026-12-17; tudo aprovado no teste manual (2026-12-17) |
| 6 | Vozes e sons | vozes e nome na luta do Sagat implementados e aprovados no teste manual (2026-12-17; ver a seção da etapa 6) |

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

- **Pré-requisitos:** a build de análise (`ex2plus-recomp/build-debug`), o disco do EX2 (`disc-ex2`), a BIOS (`E:\GamesRecompsPorts\PS1\SCPH1001.BIN` ou `gameFiles/bios`) e um memory card do EX2 com tudo liberado (`--card`; padrão: `local/model_view2/ex2_card1.mcd`, ou `E:\GamesRecompsPorts\PS1\street-fighter-ex2-plus.23006.mcd`; um card sem o save `BASLUS-01105` é recusado, porque Kairi, Shadow, Garuda e Hayate ficariam bloqueados; o jogo não lê o save sozinho, então o gravador o carrega em Option > Memory Card). O card é copiado para a pasta da evidência; o original não é tocado. Porta de debug 4370 (`--port`), uma instância por vez. O jogo abre oculto e é fechado pelo próprio script.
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

## Etapa 4: o Sagat no jogo (prova visual, 2026-12-16)

Primeiro lutador importado de outro jogo. Nesta etapa ele tem o **corpo, a textura e o esqueleto** do Sagat do EX2, com as animações, golpes, caixas, efeitos e voz do Ryu. Fica no mod **Extra Characters** (antes "Evil Sakura"), só no Versus offline: segure Select sobre o Ryu (o cursor fica amarelo) e confirme; o botão escolhe a roupa, como sempre.

### Arquivos

| Arquivo | Papel |
|---|---|
| `tools/model_view2/ex2_to_alpha.py` | Conversor de referência (Python): documenta cada decisão, gera o PAC para conferência (`--check`, `--out`) |
| `PlusAlphaProject/extra_mods/extra_characters/ex2/ex2_fighter.c` / `.h` | O mesmo conversor em C, usado pelo plugin no jogo; leitor de ISO 9660 sobre o disco doador |
| `PlusAlphaProject/extra_mods/extra_characters/extra_characters.c` / `.h` | Plugin `explusalpha.extra-characters` (antes `evil_sakura.c`): núcleo com a seleção comum e o despacho dos passos de carga; o `.h` é a interface interna |
| `PlusAlphaProject/extra_mods/extra_characters/sagat/` | `sagat_model.c` (PAC, esqueleto, pele, animações), `sagat_moves.c` (arremessos, especiais, supers, esfera de choque), `sagat_voice.c` (voz), `sagat.h` e as receitas `sagat_*_recipe.h` |
| `PlusAlphaProject/extra_mods/extra_characters/evil_sakura/`, `fighter_names/` | Evil Sakura (`evil_sakura.c`) e nomes da HUD (`fighter_names.c`), cada um com a sua receita |
| `mods/preloaded/packages/explusalpha.versus.extra-characters/1.0.0/manifest.toml` | Feature `extra-characters` e o recurso opcional `ex2-disc` |
| `tools/tests/test_ex2_to_alpha.py` | Testes do conversor (os de disco real são pulados sem `disc-a` e `disc-ex2`) |

O conversor recebe o id do lutador do EX2 e o slot do α como parâmetros; nada nele é próprio do Sagat. O C e o Python geram os mesmos bytes (conferido nas três roupas, 251.264 bytes cada).

Os arquivos de um lutador novo ficam numa pasta própria em `PlusAlphaProject/extra_mods/extra_characters/<lutador>/` (código, receitas `.h` e um `.h` interno), ligada ao núcleo e ao `CMakeLists.txt`; o passo a passo está em `PlusAlphaProject/extra_mods/README.md`.

### Disco do EX2 como mídia doadora

O manifesto (formato 8) declara o recurso `ex2-disc` com `format = "psx-disc"`, tamanho `389332992` e o SHA-256 do conteúdo canônico (setores de 2048 bytes da faixa de dados): `98727291028b114f9577d352c27c5fcb4f7dfc0aff60e337e0f83090dba1f4a5`. Com `installed = "ex2"`, o disco vem da pasta `ex2` que o jogador instala uma única vez pelo launcher (`psxrecomp/docs/DISC_INSTALL.md`); o motor confere a identidade antes de ativar. O plugin abre o disco com `ex2_disc_open` (`ex2/ex2_disc.h`) e lê cada arquivo com `ex2_find_file`. Sem o disco, o Ryu não oferece variante e a Evil Sakura continua funcionando. Nenhum byte do EX2 vai para o repositório.

### Conversão (o que foi preciso adaptar)

- **Esqueleto:** o Sagat tem os mesmos 19 ossos e a mesma hierarquia do Ryu; só mudam os comprimentos. A tabela osso → parte é comum aos dois jogos, com deslocamento de 2 no EX2.
- **Partes:** a parte k do α (1 a 19) é a parte k + 2 do EX2. A parte 0 do α (osso 1) não tem malha no EX2.
- **Pele das juntas:** a parte 0 do EX2 tem 176 triângulos com vértices em dois ossos; o α só tem partes rígidas. Cada bloco vai para o osso pai (ou para o outro, se o pai não tem parte), e os vértices do outro osso são levados para o espaço dele na postura do Sagat (`0x300`, quadro 0). A cada quadro, antes do desenho do corpo (gancho em `0x8010C1E0`), o plugin recalcula esses vértices com as matrizes de osso que o jogo vai usar (`inv(G_parte) · G_osso · p`). Entre os pontos inteiros perto da posição exata, escolhe o que a GTE leva ao mesmo IR do vértice rígido vizinho (97,4% exatos; o resto, o mais próximo). Isso fecha as frestas de 1 pixel que o arredondamento abria. Contadores: `sagat.skin_frames`, `sagat.seam_vertices`, `sagat.seam_exact`.
- **Normais:** a ordem dos vértices do EX2 já segue a convenção do α (cerca de 90% das faces apontam para fora, como no Ryu), mas as normais gravadas não: metade aponta para dentro. A ordem é mantida e as normais são recalculadas pela geometria (média das faces que tocam a mesma posição, na parte; quina viva fica com a da face). Antes dessa correção o modelo aparecia com buracos.
- **Textura:** a página do `PLTEX/KAO_16.DP` já está no formato da VRAM. Cada roupa usa o TIM do Ryu (mesma posição na VRAM) com a página do KAO e as 16 paletas do conjunto da roupa (`0xA000`, `0xA200`, `0xA400`). Página `0x28`, CLUT `0x7800 | paleta`.
- **Pares de triângulos viram quadriláteros:** a GPU desenha o quadrilátero (p, q, r, s) como (p, q, r) e (q, s, r). Dois triângulos com a mesma aresta, UV e normal iguais nos vértices comuns e faces a menos de ~37° viram um só (52 pares no Sagat). Isso economiza 44 bytes por par. Triângulos da pele com vértice em outro osso **não** se unem: o desenho descarta o quadrilátero só pela orientação de (p, q, r), e com a junta dobrada as metades deixam de ser coplanares, o que fazia o quadrilátero sumir (buraco) ou aparecer do avesso (triângulo escuro). Pacotes da malha: `0xED80` de `0xF180`.
- **Faixa e cinto do Ryu:** as pontas da faixa da cabeça e a ponta do cinto são objetos do lutador (lista `0x801D2040`, 4 × `0x514`: `+0` ativo, `+2` tipo, `+0x10` lutador). O laço `0x80167E34` chama, para o tipo 0 (cinto), a entrada 10 da tabela do overlay (`0x8004922C` no lado 1) e, para os demais (tipo 1, faixa), a entrada 11 (`0x80049500`); cada uma move a corrente e a desenha. O gancho em `0x80167E58` desliga os dois objetos no lado do Sagat antes da primeira chamada (`sagat.belt_removed`, `sagat.headband_removed`); o overlay não muda e continua compilado. Até 2026-12-17 só o tipo 1 era desligado, e a ponta preta do cinto aparecia sobre a calça do Sagat. A seção 2 do PAC (16 caixas por osso, iguais em todos os lutadores) não é a faixa e fica.

### Memória do lutador (medido no jogo)

| O quê | Onde | Regra |
|---|---|---|
| PAC do lado 1 / lado 2 | `0x8004E800` / `0x80098200` | lido inteiro de uma vez; o gancho troca o conteúdo logo depois da leitura (`0x8018E4F0`, `0x8018E5D0`) |
| Ordem da carga | `0x8018E3C0`… | PAC 1 → texturas 1 → PAC 2 → texturas 2 → overlays (`0x8018ECF8`) → montagem dos lutadores (`0x80163CB0`) |
| Janela de cada lado | `0x3E200` | do PAC do lado 1 até o overlay do lado 2 (`0x8008CA00`); o overlay é lido por cima do fim do PAC |
| Seções residentes | 0, 1, 2, 6, 7, 8 | 0 animações, 1 malha, 2 malha secundária (16 partes), 6 a 8 dados que `0x8016345C` aponta e copia |
| Texturas | 3, 4, 5, 9, 10 | vão para a VRAM logo após a leitura; só a da roupa escolhida (3, 9 ou 10) é usada |
| Área de desenho | início da seção 3 | depois do envio à VRAM, a montagem (`0x80163CB0`) usa a seção 3 como área de pacotes de GPU: tabela de partes, pacotes da malha até `+0xF180`, depois a tabela e os pacotes da seção 2. Precisa de tanto espaço quanto o slot deixa entre as seções 3 e 6 (`0x10660` no Ryu) e tem de acabar antes do overlay do lado 2 |
| Pacotes da malha | `0x801643EC` | um grupo por código, nesta ordem: `0x20, 0x28, 0x30, 0x38, 0x24, 0x2C, 0x34, 0x3C`; o montador para no primeiro fora de ordem. Dois pacotes por polígono: `0x24` 64 B, `0x2C` 80 B, `0x34` 80 B, `0x3C` 104 B |
| Comprimentos dos ossos | `0x80163DD4` (`lw fp`) | lidos da tabela `0x801B4230` pelo id do lutador e copiados para a estrutura do lado; o gancho em `0x80163DDC` aponta `fp` para os do Sagat, guardados na parte residente do PAC |

Arranjo do PAC do Sagat: tabela, seções 0, 1, 2, 6, 7, 8, comprimentos dos ossos (parte residente, `0x2D7B8` bytes), depois a TIM da roupa (seções 3, 9 e 10 apontam para ela) e as seções 4 e 5. Total `0x3DE18`, menor que o PAC do Ryu (`0x4C39C`). As animações (seção 0) ficam no mesmo lugar do PAC do Ryu. Pacotes da malha: `0xED80` de `0xF180`.

Dois defeitos encontrados no caminho, ambos no código do jogo, não no runtime:
1. com a parte residente maior, a área de desenho passava `0x510` bytes da janela e os pacotes da GPU sobrescreviam o cabeçalho do overlay do lado 2 (o jogo parava ao chamar `[0x8008CA04]`);
2. com os grupos da malha fora da ordem do montador, o Sagat aparecia em pedaços.

### Validação (2026-12-16)

- Build incremental `build-auto-20261215-152207`; o gancho `0x80163DDC` foi emitido no código gerado.
- Rotas no monitor 1 (`relatorios/sagat/v3/`): Sagat (P1) contra Ryu (P2): o P1 fica com os comprimentos do Sagat (osso 2: 48) e o P2 com os do Ryu (39); Sagat contra Sagat, roupas 1 e 2; Evil Sakura (P1) contra Sagat (P2): cores e teleporte da Evil Sakura e o Sagat ao mesmo tempo; Sakura e Ryu sem Select: nenhum contador do mod e o Ryu normal. Saves intactos em todas.
- Contadores (`mod_counters`): `sagat.selected`, `sagat.built`, `sagat.pac_applied`, `sagat.skeleton_applied`; em falha, `sagat.build_failed` (o Ryu fica normal e a variante deixa de ser oferecida) e `sagat.write_failed`.

### Animações (2026-12-16)

Arquivos: `tools/model_view2/ex2_anims.py` (referência, documenta o formato), a parte "animation bank" de `extra_mods/extra_characters/ex2/ex2_fighter.c` (o mesmo em C, conferido byte a byte com o Python nas três roupas) e os ganchos em `extra_characters.c`.

- **Por que as poses ficam fora da RAM:** no formato do α cada pose tem de 79 a 88 bytes; o banco do Sagat ocuparia `0x253E1` bytes mesmo sem as animações não usadas, contra `0x1CE10` do Ryu, e a janela do lutador só tinha ~1 KB livre. A conversão em si não perde nada: os dois jogos guardam os ângulos com a mesma precisão (X e Y em passos de 2, Z em passos de 4); o EX2 só comprime.
- **Seção 0 do PAC:** só o índice, os registros e os quadros (`0x6650` bytes desde a divisão da vitória; `0x6634` só com os apelidos; antes `0x692C`). O u32 de cada quadro é `0x04000000 | índice` numa tabela de 2.991 poses (`0x39FAE` bytes; 2.990 e `0x39F5C` só com os apelidos; antes 3.080 e `0x3BB28`) que fica no plugin. O jogo só testa o bit 27 desse u32 (terminadores), e nenhum deslocamento real chega ao bit 26. A parte residente do PAC caiu de `0x2D7B8` para `0x172D4` (`0x16FE8` só com os apelidos de vitória; `0x17004` com a divisão da `0x307`).
- **Leitores de pose:** só quatro pontos leem bytes de pose, todos no módulo de animação e com o lutador em `s0` (levantado por leitura do código): `0x80115A5C` e `0x80115BD8` (ponteiro em `a3`, em `0x801157A4`) e `0x80116334` e `0x801168F4` (ponteiro em `s1`, em `0x8011618C` e `0x80116764`). Os quatro montam o ponteiro como `tabela[byte de banco de +0x1D6] + u32 do quadro em +0x1F8`; por isso o gancho lê o token no próprio registro de quadro (que precisa estar no banco do Sagat de algum lado), e não pela diferença para a base: num id comum desviado a base é a do banco comum (o primeiro teste manual mostrou o andar e o soco e o chute fracos com poses de lixo por causa disso). O gancho copia a pose do token para uma área de `0x60` bytes no fim da seção 0 do lado e aponta o registrador para ela. O leitor decide entre posição em s16 e em s8 por `+0x1DA == -1`, que só acontece no quadro 0, e a tabela já guarda o quadro 0 em s16 e os demais em s8. Contadores: `sagat.poses_served`, `sagat.pose_missing`.
- **Índice do banco 3:** os ids do Ryu (`0x300`–`0x338`) recebem a animação do Sagat que faz a mesma ação (tabela `MAPPINGS`, tirada das gravações dos dois jogos com as mesmas chaves) ou continuam com a do Ryu (os especiais, até a etapa 5). As outras animações do Sagat ficam em ids extras (`0x339` em diante).
- **Apelidos (vários ids do Ryu para uma animação do Sagat):** o Sagat do EX2 só tem duas poses de vitória, `0x306` (termina em parada, a do fim de round) e `0x307` (laço de 167 quadros, a da luta). O Ryu sorteia a pose no overlay `OVL/PL0C_1.OVL` (tratador da vitória em `0x80048280`): `rand() & 3 + 1` com 1–2 em `0x324` (mapeada para a `0x306`) e 3–4 em `0x327` (parada de 43 quadros); quando ela termina (bit 2 de `+0x1D5`, que só liga com terminador de parada) o código pede `0x328`, que salta para `0x329` em laço; outro ramo usa `0x32A`, que no índice do Ryu é a mesma entrada de `0x328`. Como o Sagat não tem essas poses, `0x327` e `0x328` passam a mostrar a `0x307` (`MAPPINGS`: `0x327: 0x307`, `0x328: 0x307`) e a `0x32A` a segue por ser repetida no slot. Como a `0x307` é laço, o Ryu fica nela até o fim da tela (só a parte final dela, ver o item seguinte). O conversor aceitava um id do slot por animação do EX2; a regra nova: o primeiro id na ordem do `MAPPINGS` (`0x327`) é o dono do registro (`servido`), os demais ids ≥ `0x300` que apontam para a mesma animação (`0x328`) são **apelidos**: não geram registro, e a entrada deles no índice da seção 0 aponta para o registro do dono (`animacoes.apelidos`, `{"0x328": "0x327"}`). Ids repetidos no slot (`0x32A` = `0x328`) seguem a entrada final do original, inclusive quando ele virou apelido. O id extra que a `0x307` tinha continua reservado (só repete o registro de `0x327`), para que os ids extras das demais animações, citados por número em `sagat_throw_recipe.h`, não se desloquem. Em C (`ex2_fighter.c`) a regra é a mesma, byte a byte (conferido: seção 0, poses e `src_of` iguais aos do Python).
- **Vitória da luta dividida (a `0x307` laça só a risada):** no teste manual a `0x307` inteira (167 quadros, terminador de laço) repetia do começo: levantar os braços, cruzá-los e recomeçar. No EX2 não é assim: a rotina da vitória do Sagat (`OVL/PL16_1.OVL`, `0x80031830`) testa o fim da animação (`lbu 0x1D9; andi 1`) e chama `0x8013DEC8(f, 0x307, 0x73)`; o 3º argumento (`a2` → `s5`) é o **índice do quadro** em que a animação recomeça: a rotina `0x8013DEC8` percorre os quadros `0..s5` acumulando posição e ossos (laço em `0x8013E148`–`0x8013EB9C`, contador `s2` contra `s5`; `s5 < 0` pula essa fase) e continua dali. O cabeçalho do registro (u16 baixo em `+0x1DE`) é o **último índice de quadro** (`n − 1`; `0x1DE < s5` faz a rotina sair sem fazer nada). O laço visível é, portanto, só a risada balançando o tronco (quadros `0x73..0xA6`). A `0x306` tem o mesmo mecanismo (`0x8013DEC8(f, 0x306, 0x28)` em `0x800316D0`), mas foi aprovada como está e não foi alterada. Implementação genérica: `ex2_anims.SPLITS = {(0x16, 0x0C): {0x307: 0x73}}` (animação canônica do EX2 → quadro do recomeço; em C, `k_split_sagat_ryu`). O registro servido da `0x307` (`0x327`; `0x328` e `0x32A` o repetem) fica com os quadros `[0:0x73]` (115) e cabeçalho `0x72`, e termina em **salto** (`0x08000002`) para um id extra novo, alocado depois de TODOS os extras (`0x358`; `animacoes.divididos = {"0x307": "0x358"}`), de modo que `0x349`–`0x34C` de `sagat_throw_recipe.h` e os demais ids não se deslocam. O id novo leva os quadros `[0x73:]` (52, cabeçalho `0x33`) com o terminador original (laço), e o primeiro quadro dele é codificado como primeiro de registro: posição em s16 = soma das posições dos quadros `0..0x73` (os ossos já são absolutos). Os dois pedaços concatenados dão os 167 quadros originais (duração e mãos idênticas). A `0x307` não tem entrada de golpe no EX2; o id novo também fica sem entrada na seção 7. O salto grava o id novo em `+0x1D6`, como os demais saltos. Em C a regra é a mesma, byte a byte.
- **Ids dos bancos comuns:** o Ryu usa animações comuns para alguns golpes (soco fraco `0x200`, chute fraco `0x201`, soco forte agachado `0x207` (para a `0x206` comum; ver a seção 7 abaixo), soco fraco e chute médio no ar `0x20B` e `0x20E`) e para o andar (`0x104`–`0x107`); o Sagat tem os dele. O gancho da troca de animação (`0x8011562C` em `0x80115574` e `0x80115870` em `0x801157A4`) troca o banco e o índice quando a tabela de bancos é a do Sagat, sem mudar o id gravado em `+0x1D6`, que o código do Ryu compara. Um adversário arremessado lê a tabela de quem arremessa; por isso o gancho segue a tabela, não o lutador. Os saltos (`0x08000002`) gravam o id que o Ryu pede, e o gancho resolve de novo. Contador: `sagat.anim_redirects`.
- **O que ainda é do Ryu:** a tabela por animação da seção 7 (quais regiões de golpe e de corpo ficam ativas em cada quadro, `{início, duração, máscara}` em índices de quadro), as constantes de quadro do overlay do Ryu e a consulta `0x801160D0` (número de quadros pelo id, que para os ids desviados ainda lê a animação comum). Os normais do Sagat têm quase o mesmo número de quadros dos do Ryu (13↔14, 25↔31, 31↔30, 43↔43 nos aéreos); andar e arremessos diferem bastante (no Ryu são interpolados).

### Próximos passos

1. Teste manual (2026-12-16): andar para a frente e para trás e todos os golpes normais (em pé, agachado e no ar) com as animações do Sagat, aprovado pelo usuário depois da correção do gancho de pose. Os especiais continuam os do Ryu.
2. Golpes (etapa 5): os do próprio Sagat, cada um com comando, animação, trajetória, colisores e dano do EX2, não os do Ryu com outra cara:

   | Golpe | Comando | Animação | Observação |
   |---|---|---|---|
   | Tiger Shot | 236 + soco | `0x317` | magia alta |
   | Ground Tiger Shot | 236 + chute | `0x31A` | magia baixa; o Ryu não tem esse comando |
   | Tiger Blow | 623 + soco | `0x31D` (forte acrescenta `0x339`) | sobe mais reto que o Shoryu-Ken e termina com uma cambalhota para trás (observação do usuário); a trajetória vem do EX2 |
   | Tiger Crush (Tiger Knee) | 623 + chute | `0x320` | o Ryu não tem |
   | Tiger Fake | 421 + soco | `0x338` | o Ryu não tem |
   | Tiger Cannon / Ground Tiger Cannon | 236236 + soco / chute | `0x32B` / `0x32C` | |
   | Tiger Cyclone / Tiger Raid | 214214 + soco / chute | `0x32F` / `0x32D` | |
   | Tiger Storm (nível 3) | 236236 + 3 socos | `0x332` / `0x336` | **entregue (2026-12-17, sem o mini-jogo, descartado por decisão do usuário; ver a seção própria)** |

   Os colisores vêm da tabela equivalente do EX2 (formato ainda não levantado), convertida para os índices de quadro das animações do Sagat. Também falta conferir se a cambalhota do Tiger Blow está toda nas rotações da animação ou se parte vem do código.
3. Voz (etapa 6): feita em 2026-12-17, ver a seção própria.

## Etapa 5: golpes do Sagat (levantamento, 2026-12-16)

Levantamento por leitura de código nos dois jogos, mais uma sessão ao vivo na build de análise do EX2. Nada implementado ainda. Detalhes (fora do Git): `.tmp/claude/sagat/moves/alpha/especiais_ryu.md` e `.tmp/claude/sagat/moves/ex2/golpes_sagat_ex2.md` (com `tabelas.txt` e os disassemblies `ovl16.txt` e `exe_e.txt`). Rótulos: [código] lido no código, [hip] hipótese.

### Mesmo formato nos dois jogos

- **Colisores por animação** [código]: a seção 1 do `P16X.PAC` corresponde à seção 7 do α. É uma tabela de 1024 u32 indexada pelo id da animação; cada entrada tem 13 bytes de cabeçalho e três listas `{início, duração, máscara}` em índice de quadro, terminadas por `0xFF`. Lista A = esferas de ataque (bits 0..5 escolhem `cabeçalho[3+i]`, bits 6..7 o registro de golpe `cabeçalho[máscara>>6]`); B = esferas de corpo extras; C = grupos do corpo a desligar. Carga `0x80140D5C` (EX2) = `0x80120E44` (α).
- **Dados de golpe** [código]: a seção 0 do Sagat corresponde à seção 6 do α (`0x30A0` bytes nos dois): 20 esferas do corpo, 256 registros de golpe de 32 bytes em `+0xA0`, 256 esferas de ataque de 8 bytes (`u8 osso, u8 raio, s16 x, y, z`) em `+0x20A0` e 256 esferas de corpo extras em `+0x28A0`. Registro: b0 = reação do defensor, b1 = nível de dano (índice numa tabela do EXE), b3 & 0xF = velocidade do empurrão, b6 = ângulo, u16 `+0xA` alcance, u16 `+0xC` flags.
- **A tabela de dano difere** (EX2 `0x801D83E8`, α `0x801B53D0`): o b1 precisa ser traduzido. O α só tem reações até `0x52`; o Sagat usa `0x1C` (Tiger Shot), `0x1D` (Ground Tiger Shot) e `0x58` (Tiger Storm), que não existem no α.
- **Comandos** [código]: `{u16 tipo, u16 n, passos[n], máscara de botões}`, mesmo combinador nos dois jogos. Direções `0x2000` frente, `0x4000` baixo, `0x8000` trás; botões `0x0980` socos, `0x0640` chutes; força: bits `0xC00` = fraco, `0x300` = médio, o resto = forte; animação = base + força.

### Sagat no EX2 (overlay `OVL/PL16_1.OVL`, carga `0x8002C000`)

- Estados e manipuladores (tabela `0x8002C3E0`): 1 Tiger Shot e 2 Ground Tiger Shot (`0x8002EE80`, alto/baixo por `+0x16F8`/`+0x16FC`), 3 Tiger Blow (`0x8002F0EC`), 4 Tiger Crush (`0x8002F40C`), 5 e 6 Tiger Cannon e Ground Tiger Cannon (`0x8002F688`), 7 Tiger Raid (`0x8002F8C4`), 8 Tiger Cyclone (`0x8002FC4C`), 9 Tiger Storm (`0x800301C4`), 10 Tiger Fake (`0x80030C64`). Tabelas de comando a partir de `0x8002C074`.
- **Tiger Shot**: objeto tipo `0x20` criado no quadro 6; velocidades 224/320/384 (÷16 por quadro); altura y = −408 (alto) e −245 (baixo), observadas.
- **Tiger Blow**: trajetória toda no código (as animações não têm deslocamento do corpo). Deslize inicial, salto no quadro 11, vx 20/21/22, vy 29/37/45 para cima, gravidade 2; altura máxima 225/361/529 (bate com as gravações). **A cambalhota do forte é a `0x339`**, emendada pelo código no quadro 16 da `0x31F`.
- **Tiger Crush**: vx 25/27/29, subida por roteiro, ápice −280; duas janelas de acerto.
- **Supers**: Tiger Cannon e Ground Tiger Cannon criam o objeto tipo `0x21` no quadro 7; Raid tem 3+3 acertos, Cyclone 2+2+3+3, Storm 3+1. Custo de barra e endereço da barra **não confirmados**.

### Ryu no α (overlay `PL0C_1.OVL`, carga `0x80043000`; lado 2 em `OVL2/PL0C_2.OVL`, relocado +`0x49A00`)

- `+0x1524` aponta a tabela do overlay: entrada 1 (`0x80044A60`) decide o golpe (`0x8015830C` com a tabela de comando, depois `0x8015E12C(f, 0x13)`); entrada 2 (`0x80045440`) despacha os especiais por `0x800433C4[+0x1517]`; força em `+0x1518`, barra em `+0x1515` (50 por nível).
- Hadou-Ken: estado 0, animação `0x301 + força`, projétil no quadro 6 (`0x8014E3C4`, tipo 0, tabela `0x801B2990`); Shoryu-Ken: estado 1, trajetória em `0x80043100` (16 bytes por força); Shinku-Hadou-Ken: estado 5; Shinku-Tatsumaki: estado 6/7. Muitas constantes de quadro são imediatas no código.
- Área livre do overlay do Ryu: `0x8004C5F0`–`0x8004E800` no lado 1 (não conferido se nada mais a usa).

### Plano (proposto ao usuário, 2026-12-16)

| Fase | O quê | Como |
|---|---|---|
| 1 | Colisores, dano e empurrão dos normais e arremessos | só dados no PAC: seções 0 e 1 do Sagat no lugar das 6 e 7 do Ryu, chaveadas pelos ids do Ryu; tradução de b1; nas reações que faltam no α, a do Hadou-Ken |
| 2 | Overlay modificado rodando compilado (nativo) | variante gerada na build a partir da receita; destrava também a Evil Sakura. **Feito em 2026-12-18:** ver [NATIVO_VARIANTES.md](NATIVO_VARIANTES.md) |
| 3 | Tiger Shot, Tiger Blow, Tiger Cannon, Tiger Raid sobre os estados do Ryu | animações, números do EX2 e constantes de quadro |
| 4 | Ground Tiger Shot, Tiger Crush, Tiger Fake, Tiger Cyclone, Ground Tiger Cannon (Tiger Storm só se sobrar espaço) | rotinas novas na variante do overlay |

Reação dos tiros: a do Hadou-Ken (`0x08`), padrão aplicado na fase 1; pode ser revista na fase 3.

#### Fase 1 (colisores e dano), implementada (2026-12-16)

Só dados no PAC convertido: `tools/model_view2/ex2_hits.py` (referência, documenta as regras), o bloco "hit data" de `extra_mods/extra_characters/ex2/ex2_fighter.c` (o mesmo em C; mesmos bytes nas três roupas, `161.380` bytes cada desde a divisão da vitória; `162.112` antes) e a chamada em `ex2_to_alpha.build()` (`info["golpes"]`). Nenhum código do jogo mudou. Os especiais continuam os do Ryu.

- **Seção 6 mesclada:** a do Ryu inteira, menos os `0xA0` bytes iniciais (20 esferas do corpo), que são do Sagat. Nenhum índice do Ryu muda (a bola do Hadou-Ken usa os registros `0x1A..0x1C` por índice fixo no EXE).
- **Slots livres do Ryu:** registro livre = igual ao registro de preenchimento (o que mais se repete, 198 cópias) e não referenciado por entrada do Ryu; esfera livre = 8 bytes zero e não referenciada (198 registros, 176 esferas de ataque e 246 de corpo livres). Cada índice do Sagat citado pelas entradas novas recebe o primeiro slot livre, em ordem crescente, por tipo, sem deduplicar. Usados: **30 registros** (`0x33..0x3F`, `0x47..0x56` e `0x5B`), **73 esferas de ataque** e **11 de corpo extras**; sobram 168, 103 e 235. Os índices que só a entrada de uma animação comum pede (a `0x206` do Sagat, que a `0x207` do Ryu passou a exibir: registro `0x16`, esferas de ataque `6`, `7` e `8`) são alocados **depois de tudo**, inclusive dos registros de arremesso (`ex2_hits.build_hits`; `hit_allocate_more` em C), para que nenhum índice já distribuído mude de lugar: o registro `0x16` ficou em `0x5B` e as esferas em `150`..`152` (`0x96`..`0x98`), sem deslocar o resto (`sagat_throw_recipe.h` continua igual).
- **Tradução do registro:** b0 em `{0x1C, 0x1D}` ou `> 0x52` vira `0x08` (3 registros copiados: Tiger Shot `0x28`, Ground Tiger Shot `0x2B` e o `0x4C` do Tiger Storm). b1 `0x00..0x1F` fica; b1 `>= 0x20` vira a linha `0x00..0x17` do α com menor soma de |dano EX2 − dano α| nos 32 ranks (`B1_MAP`, calculado das tabelas de dano `0x801D83E8` e `0x801B53D0` e conferido por teste). Usados nesta fase: `0x22→0x01`, `0x24→0x02`, `0x25→0x02`, `0x29→0x03`, `0x2A→0x04`, `0x2B→0x04`, `0x2E→0x05`, `0x30→0x06`; o mapa completo `0x20..0x3F` está em `ex2_hits.B1_MAP`. Observação: as linhas `0x00..0x07` das duas tabelas diferem um pouco (atordoamento e dano dos ranks altos, no máximo 2); ficam como estão, conforme a regra.
- **Seção 7 nova (74 ids com entrada, 62 entradas distintas, `0x153C` bytes na seção, contra `0x1530` do Ryu):** 15 ids do Ryu passam a ter a entrada do Sagat da animação exibida (`0x200`←`0x30B`, `0x201`←`0x30E`, `0x207`←`0x206`, `0x20B`←`0x312`, `0x20E`←`0x315`, `0x315`←`0x313`, `0x316`←`0x314`, `0x317`←`0x316`, `0x319`←`0x30C`, `0x31A`←`0x30D`, `0x31B`←`0x30F`, `0x31C`←`0x310`, `0x31E`←`0x311`, `0x32C`←`0x300`, `0x32D`←`0x301`) e 13 ids extras do banco 3 recebem a entrada do id canônico (`0x340..0x348`, `0x34D..0x34F`, `0x352`). **Id de banco comum que exibe animação comum (`0x207`→`0x206`):** o Sagat usa a `0x206` comum no soco forte agachado, e o α tem a mesma (a `0x206` tem 30 quadros, duração 1, mãos iguais e terminador de parada nos dois bancos comuns, `STG2/S00D.PAC` e `PL2/BAS.PAC`; a entrada é indexada por quadro, então vale). Antes a `0x207` ficava com a entrada do Ryu (2 esferas curtas: `08ffff2021ff… 050603…`); agora recebe a do Sagat da `0x206` (`16ffff060708ff… 060607…`: 3 esferas até o punho), com os registros e esferas remapeados como nas demais. Regra (`ex2_hits.sagat_sources`): id do slot < `0x300` mapeado para animação comum (origem < `0x300`) recebe a entrada do EX2 da origem **quando o EX2 a tem**; senão fica a do slot. Os especiais ficam com a entrada do Ryu. Sem entrada no Sagat, o id fica sem entrada: andar (`0x104..0x107`), arremessos (`0x31F`, `0x320`, `0x322`, `0x323`; o Ryu também não tem entrada para eles) e vitória (`0x324`, `0x327` e `0x328`: as poses `0x306` e `0x307` do Sagat não têm registro de golpe; os apelidos recebem a mesma entrada que o dono receberia, isto é, nenhuma) já não tinham entrada no Ryu, e 18 ids extras. Entradas iguais compartilham o deslocamento; tabela de `0x1000` bytes e depois as entradas em ordem crescente de id, sem alinhamento (como a do Ryu).
- **Memória:** parte residente `0x172E0` (antes `0x172D4`; `0x16FE8` com as poses de vitória, que deixaram de guardar as poses do Ryu `0x327` e `0x328`; `0x17004` com a divisão da `0x307`); as conferências de `A_RESIDENT_MAX` e da área de desenho continuam no código e passam.
- **Testes:** `tools/tests/test_ex2_to_alpha.py` (unidade: tradução de b0/b1, alocação, reescrita do cabeçalho; disco real: índices do Ryu intactos, listas e índices das entradas novas iguais aos do Sagat, mapa de b1 recalculado dos EXEs).

#### Arremessos (soco e chute), implementados (2026-12-16; aprovados no teste manual, 2026-12-17)

**Problema.** Só as animações dos dois arremessos eram do Sagat; quem os conduzia era o código do Ryu no overlay (velocidades, quadros de soltura, registros de golpe), e o resultado não batia com as animações (o adversário caía de um lado e saía lançado para o outro).

**Mecanismo.** `tools/sagat_throw_recipe.py` traduz para MIPS do α, instrução por instrução, as duas rotinas do Sagat no overlay do EX2 (`OVL/PL16_1.OVL`: soco em `0x80030DB8`, chute em `0x80031018`). O texto da tradução (`ASM_PUNCH` e `ASM_KICK`) está na ferramenta, com os endereços do EX2 nos comentários; a ferramenta monta e calcula as palavras, e o repositório guarda só elas (`sagat_throw_recipe.h`, gerado), sem bytes do jogo. O plugin (`extra_characters.c`, `sagat_apply_throws`) grava, logo depois da leitura do overlay (o mesmo ponto da Evil Sakura, `0x8018ED60`) e só no lado em que o Sagat foi escolhido:

- o bloco novo (0x6CC bytes: tabelas de números, rascunho de 0x20 bytes, soco, chute) em `0x8004C800` no lado 1 (`0x80096200` no lado 2, +`0x49A00`): é o fim do último setor que o jogo lê do overlay do Ryu (`0x95F0` bytes, setores até `0x9800`), antes do PAC do lutador em `0x8004E800` (restam `0x1934` bytes);
- as duas primeiras entradas da tabela de despacho do arremesso (`0x80043408`, índice por `+0x1517`: soco e chute) passam a apontar para as rotinas novas, por último, depois do bloco; a terceira (Evil Ryu) não muda.

Guardas: as duas palavras da tabela têm de ser as originais do Ryu (ou as novas, numa segunda aplicação); o PAC convertido tem de ter servido os mesmos ids de animação e os mesmos índices de registro com que o código foi montado (`Ex2Pac.throw_anim` e `throw_rec` contra `sg_expect_anim` e `sg_expect_rec`); a área tem de caber entre o overlay e o PAC. Se qualquer uma falhar, nada é gravado e o Ryu fica com o comportamento anterior. Contadores: `sagat.throw_patched`, `sagat.throw_guard`, `sagat.throw_mismatch`. Aplicação offline (Versus) apenas, como o resto do mod; sem estado fora da RAM do jogo e sem acaso.

**O que foi traduzido** (cada chamada ao executável tem equivalente confirmado; `check` compara a forma de cada par nos dois executáveis, e o teste `test_translation_keeps_the_ex2_branch_structure_and_calls` alinha a tradução ao EX2 e confere os destinos dos desvios e o conjunto de chamadas):

| EX2 | α | O que faz |
|---|---|---|
| `0x8013DC14` / `0x8013DC48` | `0x801154EC` / `0x80115524` | troca de animação (quem arremessa / adversário preso, com o bit 8) |
| `0x8013ECEC` | `0x8011618C` | avanço do quadro da animação |
| `0x801A776C` | `0x80159E90` | velocidade para a frente em componentes x e z |
| `0x801A788C` | `0x80159F18` | zera as velocidades |
| `0x801A78B0` + `0x801A7AB0` | `0x80159F3C` + `0x8015A080` | integração e trava da velocidade |
| `0x801A7B18` | `0x8015A0E8` | roteiro de velocidade por quadro (pares `{quadro, velocidade}`) |
| `0x801A76B4` | `0x80159E44` | volta à postura |
| `0x801AD180` | `0x8015E12C` | muda o estado do lutador |
| `0x801AB434` | `0x8015D040` | poeira do chão e som |
| `0x80152C84` | `0x8012C288` | tremor de tela |
| `0x801B6488` / `0x801B6B04` | `0x80168788` / `0x801690D4` | voz do lutador / som de golpe |
| `0x801A4D14` | `0x80158194` | contagem de botões socados (as joelhadas) |
| `0x80031A28` (overlay do EX2) | `0x8015CF38` | cria o objeto de efeito na posição de um osso |
| `0x801A9ED4` | `0x8015C054` | aplica o registro de golpe do arremessador (dano) |

Campos do lutador: `+0x1D9`→`+0x1D5` (flags da animação), `+0x1E0`→`+0x1DA` (quadro), `+0x74`→`+0x72` (registro de golpe), `+0x17AF`/`+0x17B0`→`+0x1517`/`+0x1518`, `+0x70` (lido como meia palavra: só os bits 0 e 2). O osso `n` do EX2 (`+0x24C + 0xD8·n`) é o `+0x244 + 0xC0·n` do α (os esqueletos têm a mesma hierarquia; efeitos nos ossos 3, 12 e 2). Os rascunhos do arremesso (`+0x1634`, `+0x1638`, `+0x16F4`..`+0x1704`) **não** ficam na estrutura do lutador. A primeira versão os pôs em `+0x1378`..`+0x1390` por achar que nada os usava, mas a varredura só via acessos com imediato literal: `+0x1370`..`+0x1393` do α é um vetor de 6 entradas de 6 bytes que o motor reinicia (`0x80120E44`..`0x80120E6C` grava `0x0800` em `+0x1372`, `+0x1378`, `+0x137E`, `+0x1384`, `+0x138A`, `+0x1390`, a cada troca ou volta de animação, via `0x80115574`) e grava (`0x801216F4`..`0x801218FC`, laço por ponteiro com passo 6 a partir de `addiu a0,s5,0x1370` em `0x8012180C`). Com isso o contador de joelhadas era zerado ou sobrescrito durante o laço do chute e a contagem nunca chegava a zero (joelhadas infinitas). Agora o rascunho é um bloco absoluto (`SCRATCH`, `OFF_SCR = 0x40` dentro do bloco novo, 0x20 bytes; `SCR_A=0`, `SCR_B=4`, `SCR_CNT=8`, `SCR_ACC=0xC`, `SCR_IDX=0x10`, `SCR_FLAG=0x14`, `SCR_ACC2=0x18`), endereçado pelo `s2` no soco e pelo `s3` no chute (salvos e restaurados no quadro de pilha; o chute passou de `0x20` para `0x28` bytes). O `check` confere que nenhum acesso da receita cai em `+0x1370`..`+0x13BC` (nenhum, e o EX2 original também não tem equivalente ali: os campos dele vão todos para o bloco) e que os registros salvos, o quadro e as posições de salvamento fecham. Como defesa (não é tradução), o teste de repetição do laço de joelhadas é `contagem > 0` (`slti`+`beqz`) em vez do `bnez` do EX2: uma contagem que chegue a zero ou negativa nunca repete.

- **Soco:** animações `0x31F` (quem arremessa) e `0x320` (adversário), servidas pelo mapeamento; roteiros de velocidade `{61,0},{85,-150},{200,0}` (arremessador) e `{30,0},{44,209},{49,470},{52,2464},{68,798},{71,0},{77,400},{93,720},{99,80},{200,0}` (adversário); no quadro `0x34` o adversário recebe `+0x40 = 0x2EE` e `+0x44 = -0x19`; no `0x44` entram o vínculo, o registro e o estado `0x1C` do adversário, e, no lugar da partida da reação `0x56` do EX2, o soco dá `+0x40 = 0x1AC` e `+0x44 = -5`. No fim, quem arremessa gira `0x800` e volta à postura.
- **Chute:** `0x322`/`0x323` na pega, com o primeiro golpe (registro 1) no quadro `0x2F`; laço de joelhadas `0x349` (quem arremessa) e `0x34B` (adversário) com registro 2 no quadro `0x25`, contagem de botões (limites `30, 60, 80, 6000`) e uma volta por animação completa; no fim `0x34A`/`0x34C` com o registro `0x11`, poeira e tremor no quadro `0x26`, e o adversário é solto no estado `0x1A` com `+0x1517 = 1`, `+0x1518 = 0x15` e giro de `0x400`. Os ids `0x349`..`0x34C` são os servidos para as animações `0x326`, `0x327`, `0x329` e `0x32A` do EX2 (calculados pelo mesmo código do conversor).
- **Roteiros e limites:** os 28 números de 16 bits foram escolhidos como dados documentados na receita, e não copiados do disco do EX2 em tempo de execução: são poucos, evitam uma dependência a mais na hora da aplicação e o `check` os compara com o overlay do EX2.

**Registros de golpe** (`ex2_hits.THROW_RECORDS`, `extra_mods/extra_characters/ex2/ex2_fighter.c`): os registros `0`, `1`, `2` e `0x11` da seção 0 do Sagat (o código os cita por índice; nenhuma animação os referencia) recebem os próximos slots livres, em ordem crescente, **depois** dos 29 já alocados para as entradas da seção 7: `0x57`, `0x58`, `0x59` e `0x5A` (os índices anteriores não mudam; o `0x5B`, da `0x207`, vem depois deles). Tradução: a reação `0x56` do registro 0 (só os arremessos do EX2 a usam) vira a `0x45` do α, a do arremesso do Ryu, cuja partida é vazia (`0x801B3408`); o `b1` do registro 0 é `8` (dano do α, sem tradução). O C confere que deu os mesmos slots e ids que a receita (`throw_rec` e `throw_anim`).

**Diferenças em relação ao EX2** (todas deliberadas, nenhuma inventa lógica):

1. **Camera dos arremessos** (`0x801530B8` com tabelas do overlay: no soco e no começo do chute quando o byte de modo `0x801E6671` é 4, e na batida final do chute quando não é 6): sem equivalente, o α tem outro sistema de câmera. Não traduzida.
2. **Escala de tempo `+0x15C2`** (as joelhadas aceleram de 130% a 200% conforme os botões, e o fim volta a 100%): o α não tem o campo, e o avanço de quadro dele (`0x8011618C`) não escala. As joelhadas rodam sempre a 100%; a contagem de botões e o número de joelhadas seguem o EX2. É a diferença que mais pode ser sentida no chute.
3. **Reação do soco:** o EX2 usa a `0x56` (desliza e deita sem teste de chão); o α, a `0x45`, que testa o toque no chão, toca a poeira e o tremor e aplica o dano **no toque** (`0x8015C054`), e depois toca a animação comum `0x13`. Por isso o soco não chama dano, poeira nem tremor por conta própria no quadro `0x44` (o EX2 chamava): sairiam em dobro. A queda depois da batida fica a da `0x45`.
4. **Vozes e sons:** na etapa 5 o soco e o chute usavam índices do Ryu; desde a etapa 6 usam os do Sagat no banco do EX2 (pega `0xA`, arremessa 9, joelhada `0xB`/`0xA`). O som das joelhadas segue o índice 7 do banco global, o mesmo do EX2 por posição.
5. O subestado é o `+5` nos dois golpes (o Ryu usa o `+6` no chute).

**Verificação.** `python tools/sagat_throw_recipe.py check` (alvos de desvio e de chamada, atraso de carga do R3000A, área e PAC, nada alterado fora do bloco e da tabela, idempotência, roteiros contra o EX2, equivalência das chamadas, constantes de quadro, nenhum acesso da receita ao vetor do motor `+0x1370`..`+0x13BC`, registros salvos e quadro de pilha coerentes, nenhuma referência do executável ou do overlay à área nova); `python tools/sagat_throw_recipe.py header` regenera `sagat_throw_recipe.h`; `python tools/sagat_throw_recipe.py list` mostra posições e tamanhos. Testes: `tools/tests/test_sagat_throw_recipe.py` (unidade sem disco; com os dois discos: `check`, cabeçalho em dia, registros e ids, alinhamento da tradução com o EX2) e `test_ex2_to_alpha.py` (alocação dos registros dos arremessos). Paridade C × Python do PAC (`cmp_test` com `ex2_fighter.c`): zero diferenças nas três roupas, e os mesmos slots e ids. **Ainda não rodado no jogo:** o teste manual (soco e chute do Sagat, lados 1 e 2, contra vários adversários) decide o ajuste fino (principalmente os itens 2 e 3 acima).

#### Especiais, implementados (2026-12-17, aprovados no teste manual)

Mesmo mecanismo dos arremessos: `tools/sagat_special_recipe.py` traduz, instrução por instrução, as rotinas do Sagat no overlay do EX2 (Tiger Shot `0x8002EE80`, Tiger Blow `0x8002F0EC`, Tiger Crush `0x8002F40C` com o roteiro vertical `0x800319E0` como sub-rotina local, Tiger Fake `0x80030C64`), gera `sagat_special_recipe.h` e o plugin (`sagat_apply_specials`, logo depois de `sagat_apply_throws`) grava tudo só no lado em que o Sagat foi escolhido, com guarda das palavras originais. Contadores: `sagat.specials_patched`, `sagat.specials_guard`, `sagat.specials_mismatch`.

- **Bloco:** `0x8004CED0..0x8004DC70` no lado 1 (+`0x49A00` no lado 2), depois do bloco dos arremessos e antes do PAC; dados (linhas da bola, linhas do Blow e do Crush, roteiros, comandos 236+K e 421+P, rascunho absoluto) e código (decisão, thunks alto/baixo, shot, blow, crush, fake).
- **Comandos e estados:** a entrada 1 da tabela do overlay (`0x80043004`) aponta para uma rotina nova que chama a decisão original do Ryu (`0x80044A60`, intacta: supers primeiro) e depois testa 236+K (estado 4, contador `+0x1364`) e 421+P (estado 9, contador `+0x1368`). Os blocos do Hado (236+P, estado 0) e do Shoryu (623+P, estado 1) ficam; a tabela do Tatsumaki (`0x800431B8/BC`) passa a ser 623+K (estado 3); o bloco do estado 8 recebe máscara 0 (`0x800431F8`; máscara 0 nunca casa, `0x801592AC`). O despacho `0x800433C4[0,1,3,4,9]` aponta para thunk alto, blow, crush, thunk baixo e fake. Ganho de barra como o do Ryu.
- **Animações e colisores:** ids extras já servidos (Shot `0x345`, Ground `0x346`, Blow fraco `0x347`, Crush `0x348`, Fake `0x354`); o Blow médio, o forte e a cambalhota ganharam ids novos `0x359`, `0x35A`, `0x35B` (EX2 `0x31E`, `0x31F`, `0x339`), alocados depois de todos, com 9 registros (slots 92..100) e 15 esferas novos, também depois de tudo (`ex2_anims.EXTRA_ALIASES`, `ex2_hits` regra 8); nenhum índice citado pelos arremessos mudou. A cambalhota entra com `0x801157A4(f, 0x35B, 0x10)` no quadro 16 do forte.
- **Bola:** o mesmo objeto do Hadou-Ken (tipo 0, `0x8014E3C4`), com o ponteiro `obj+0x10B8` trocado por linhas próprias (velocidade 224/320/384, registros `0x1A..0x1C` do Ryu). Colisão: halfword `0x80044654` do overlay do lado = −104 (alto, y −408) ou +59 (baixo, −245). Desenho no punho do Sagat (calculado pelo esqueleto no quadro de soltura: −367 alto, −230 baixo; o mesmo método dá −305,6 para o Ryu, onde o Hadou-Ken aparece em −304): `obj+0xAE` = 41 / 15, gravado na criação. Para a bola não nascer no peito (média das mãos, regravada a cada quadro em `0x8004B798`) nem passar 1 quadro em −304 no lançamento (`0x8004B5F0`), essas duas gravações do código da bola recebem `nop` no lado do Sagat (com guarda); essa rotina rodava no interpretador quando a bola era do Sagat; desde 2026-12-18 ela roda compilada (variante nativa, [NATIVO_VARIANTES.md](NATIVO_VARIANTES.md)). Sprite: a seção 4 do PAC de cada lado (TIM 4 bpp, 256x128) tem os 8 quadros 32x32 do Hadou-Ken nas 32 primeiras linhas, na paleta 0 do CLUT; o conversor os troca pela célula 32x32 do EX2 em u 0, v 128 da página do KAO (`PLTEX/KAO_16.DP`, 128 bytes por linha), repetida nos 8 quadros, com a paleta dos 32 bytes em `KAO+0xA600` gravada na paleta 0 (índice 0 transparente nos dois). As outras linhas (v 32 e 64) e as outras paletas da seção ficam as do Ryu; tamanho do PAC inalterado. Feito nos dois lados (cada PAC de lado tem a própria seção 4), em `ball_sprite_section` (`ex2_fighter.c`) e na referência `ex2_to_alpha.py`. Tamanho e rotação da bola no jogo ficam por conferir.
- **Sempuu-Kyaku desligado:** no modo 0x12 o Ryu troca o chute médio em pé (estado 4) pelo estado 0x12 com → (`0x800446A4..0x800446B0`). No lado do Sagat o estado 0x12 vira cópia do 4 (`0x800432AC` → `0x800447F8`, `0x800432D4` → `0x31B`, `0x80043320` → `0x0A040000`): →+MK dá o chute médio normal. O Ryu não tem outro golpe de comando no α.
- **Diferenças em relação ao EX2:** `+0x151A/+0x151C` do Blow = `0x0E` (constante do Shoryu do α; o EX2 usa 9 em outra escala); vozes: as do Sagat (Shot 4, Blow 0, Crush 2, Fake `0xE`); o som `0x2A` do Shot foi omitido; `+0x15C2` (sempre 100 nos especiais) não faz falta.
- **Ainda do Ryu no lado do Sagat:** supers (próxima etapa, com o espaço morto do Evil Ryu `0x80046C1C..0x8004796F` reservado), o contra-ataque (estado 2) e o golpe que quebra a defesa (Guard Break, próximo item).
- **Verificação:** `python tools/sagat_special_recipe.py check`; `header`; testes `tools/tests/test_sagat_special_recipe.py` (diferencial EX2 × tradução no simulador `tools/tests/mips_sim.py`, Sempuu-Kyaku, altura da bola quadro a quadro nos dois lados) e `test_ex2_to_alpha.py`. Paridade C × Python do PAC nas 3 roupas (161.476 bytes).

#### Guard Break e supers (marco 1, 2026-12-17; marco 2, Tiger Raid e Tiger Cyclone, 2026-12-17; aprovados no teste manual, 2026-12-17)

Mesmo mecanismo dos arremessos e dos especiais: `tools/sagat_super_recipe.py` traduz, instrução por instrução, o Guard Break (`0x8002ECF8`), o Tiger Cannon (`0x8002F688`), o Tiger Raid (`0x8002F8C4`) e o Tiger Cyclone (`0x8002FC4C`) do overlay do EX2, gera `sagat_super_recipe.h` (só palavras) e o plugin (`sagat_apply_supers`, logo depois de `sagat_apply_specials`) grava só no lado do Sagat, com guarda das palavras originais. Contadores: `sagat.supers_patched`, `sagat.supers_guard`, `sagat.supers_mismatch`. Escopo definido pelo usuário: **o Ground Tiger Cannon (236236+K do EX2, estado 6) saiu do Sagat**; o 236236+K é o **Tiger Cyclone** (estilo Tiger Genocide da série Alpha; no EX2 ele é 214214+P, que o Ryu não tem) e o **Tiger Raid** é o 214214+K (o mesmo comando do EX2). Supers de nível 3 (Tiger Storm) ficam de fora. A barra tem 3 níveis de 50 (150), nos dois jogos.

- **Blocos (dois por lado):** o bloco 1 vai em `0x8004DD10..0x8004E2E0` no lado 1 (0x5D0 bytes; +`0x49A00` no lado 2), logo depois dos especiais e antes do PAC (restam `0x520` bytes até `0x8004E800`): dados (linha da bola, tabela de comando 236236+K, rascunho absoluto, nunca em `+0x1370..+0x13BC`; o Cannon usa só `+0x13A0`, como o Hado-Ken) e as rotinas `sdecide`, `gb_pay`, `trail`, `gb`, `thunk_hi`, `cannon`, `gate` (ver os defeitos do Cannon abaixo). O **bloco 2** (marco 2) vai na **área morta do Evil Ryu**, `0x80046C20..0x80047550` no lado 1 (0x930 de `0xD50` bytes; livre `0x420` até `0x8004796F`; lado 2 `0x80090620..0x80090F50`): os dados copiados do EX2 (roteiro x do Raid, `0x8002C264`; linhas de salto, roteiro vertical e os dois roteiros x do Cyclone, `0x8002C324`, `0x8002C354`, `0x8002C200`, `0x8002C1F4`, conferidos byte a byte contra o overlay do EX2 no `check`), o rascunho 2 (`SCRATCH2`) e as rotinas `raid` (`0x80046D00`, 196 palavras) e `cyclone` (`0x80047010`, 336). A área termina antes de `0x80047970`, a rotina de arremesso que os arremessos do Sagat usam.
- **A área morta do Evil Ryu é morta no lado do Sagat (id `0xC`)**, provado pelo `check` nos dois lados e no executável: as únicas palavras do overlay do Ryu e do EXE que apontam para ela são as entradas `[8..15]` do despacho `0x800433C4` (o `[9]` é o do Tiger Fake, reapontado pelos especiais; o `[8]` é o "estado 8" do Ryu, atrás de `[0x801E9603]`, neutralizado pelos especiais; os `[10..15]` só são gravados em `+0x1517` pelos blocos do Evil, atrás de `lbu v1,2(s0) == 0x12`) e a jump table do Evil (`0x8004C55C..0x8004C593`, lida só de dentro da área); nenhum `j`, `jal`, desvio ou par `lui`+`addiu` de código vivo (a partir de `0x80044664`, antes são tabelas) nem do executável entra nela. A guarda do plugin é um FNV-1a de 32 bits das palavras originais (a cauda depois do bloco tem de ser sempre a original; o trecho do bloco, o original ou já o novo, para a gravação ser idempotente: o overlay é relido a cada carga). Hashes: lado 1 `0x0FA604AA` (trecho) e `0xD15F19F7` (cauda); lado 2 `0x50908E3D` e `0x1D10E773`.
- **Guard Break:** comando e decisão continuam os do Ryu (estado 2, P+K da mesma força, barra >= 50); só o despacho `0x800433CC` aponta para `gb`. Animação `0x30A` do EX2, id servido `0x340` (já tinha a entrada de colisão da seção 1: registro `0x1A` do EX2 no slot 51, `b2 = 0x63`, nibble baixo 3 = indefensável; 4 esferas de ataque no osso 17, janela quadros 25..30). Sem roteiro de velocidade (o passinho vem da animação). Quadro 0: paga 50 (`gb_pay`: `+0x1515 -= 50` com piso 0, só com adversário vivo e `[0x801D39C4] != 0`, o equivalente de `+0x17AC != 0xFF` e `[0x801E667C]` do `0x801AB804`), anima, cria as partículas do Ryu (`0x8015C000`, id `0x1C`) no **osso 18** (`+0xF7C`); quadro `0x14`: a "bolinha" = `trail`, cópia de `0x80140CEC` que grava o id 10 em `obj+3` (`BYTE[0x801B2394+10] = 18`: o rastro do alpha segue o osso 18 sem mexer no executável); quadro `0x1B`: voz (índice `0x10`, o do GB do Ryu).
- **Tiger Cannon (236236+P):** decisão do Ryu mantida (estado 5); despacho `0x800433D8` -> `thunk_hi` -> `cannon`. Quadro 5: flash (o efeito tipo 8 do Shinku-Hado do Ryu, `0x80123BA8`, `+0x3A` = osso 3 como no EX2), que **debita os 50**; nenhum débito em código. Pausa de 4 tiques no quadro 6; no 7 cria a bola. Bola = objeto tipo 0 do Hadou-Ken (o objeto `0x21` do EX2 não foi traduzido) com linha própria: velocidade `0x7A0` (244/quadro, o `0x7A0` que o init do EX2 grava), vida `0x80`, flags `0x20`, **registro 9 do EX2** (reação `0x13`, dano nível 7) no slot novo **101** da seção 6 (`ex2_hits.CANNON_RECORDS`, regra 9; nenhum índice anterior muda; o registro `0xA` não foi alocado). Altura: colisão e desenho em −424 (u16 de `0x80044654` = −120, `+0xAE` = 0), a do objeto do EX2 (`dono − 0x160 − 40 − 0x20`). Voo desde a criação (o objeto do EX2 não espera sinal): o dono liga `+0x13A0` no mesmo quadro. O Cannon pega o objeto de bola livre do lado direto (`0x80123CA8(lado)`, como o Shinku-Hado do Ryu em `0x80046520`), sem a regra "uma bola por vez" do Tiger Shot (ver abaixo).
- **Tiger Raid (214214+K; EX2 estado 7, alpha estado 6):** a decisão do Ryu no chão (214214+K, contador `+0x1358`) fica como está; despacho `[6]` (`0x800433DC`, palavra antiga `0x800465E0`) -> `raid`. A **variante aérea** do Ryu (mesma tabela `0x800431E0`, contador `+0x135C`, estado 6 com `+0x1518 = 0x1A`: o Shinku Tatsumaki no ar) é desligada no lado do Sagat por uma palavra: o `jal 0x8015830C` do bloco dela (`0x8004516C`, `0x0C0560C3`) vira `move v0, zero` (`0x00001021`): o comando nunca casa, o `sw v0,0x10(sp)` do atraso passa a gravar 0 (sem uso) e `beqz v0` pula o bloco. O `check` prova que esse é o bloco do `0x135C` (as palavras vizinhas ficam como guardas de leitura) e que só dois `sb ..,0x1517` gravam o estado 6, o do chão (`0x80044B30`) e o do ar. Subestados 0..3 (o resto avança e termina): 0 vira e anima a `0x32D` (id servido `0x34D`) e cai no 1; 1 vira, roteiro x do EX2 (`0x8015A0E8`, que avança e integra) e três eventos: quadro 1 flash (efeito tipo 8, `+0x3A = 0xE`, que **debita os 50**), quadro 3 voz, quadro 69 salto (`+0x40 = 0x380`, `+0x44 = -0x13`, vy +28, gravidade -4,44) trocando para a **`0x32E` (id extra `0x35C`, com a entrada de colisão própria do EX2)** no quadro 69; 2 sobe até o ápice; 3 paira, no quadro 82 desce e ao pousar continua a `0x32E` no quadro 99. A jump table do EX2 (`0x800381DC`, 69 entradas por quadro-1) virou comparações: o `check` confere que só os quadros 1, 3 e 69 fazem algo (20/22/33/44/52 só chamam as funções `0x801BC944`/`0x801BC94C`, que são `jr ra` no EXE do EX2).
- **Tiger Cyclone (236236+K; EX2 estado 8, alpha estado 7):** `sdecide` substitui a chamada `jal RYU_DECIDE` da rotina `decide` dos especiais (uma palavra, com guarda; sem o bloco dos especiais nada é gravado) e testa **primeiro** o 236236+K; **se o Cyclone disparar, retorna sem rodar a decisão do Ryu** (como os supers do próprio Ryu, que saltam ao fim dela, `j 0x80045424`) e, se não disparar, chama `RYU_DECIDE` como antes (motivo, medido no jogo: o fim de 236236 contém 623+K, o Tiger Crush, que vive dentro de `RYU_DECIDE`; rodando depois, o Crush disparava no mesmo quadro, o modo virava `0x13` e a permissão negava o Cyclone). O bloco testa 236236+K (contador `+0x136C`, estado **7**, que o Ryu nunca grava; tabela de comando igual, palavra a palavra, à do 236236+K do Evil Ryu no overlay do Ryu (`0x800431FC`, tipo 0, **5 passos** `4000,6000,2000,4000,6000` e máscara de chutes `0x0640`, `CYCLONE_MASK`; os dois lados conferidos pelo `check`; o K no baixo-frente da 2ª meia-volta já vale e o Cyclone vence o 236+K do Ground Tiger Shot no mesmo quadro; o EX2 usa o tipo `0xD` com 6 passos, que o alpha não tem para isso), e as mesmas checagens de barra/permissão do estado 5, **sem** o teste de bola livre: o bloco do Cyclone no EX2 só exige não estar no ar, barra >= `0x32` ou o atalho e a permissão) **antes** do 236+K do Ground Tiger Shot. Despacho `[7]` (`0x800433E0`) -> `cyclone`. Três rodadas: anima a `0x32F` (id `0x34E`) com flash no quadro 0 (`+0x3A = 2`, que debita os 50) e voz no 1; roteiros vertical e x de partida; salto no quadro 3 (linha da rodada 0), no chão no quadro 21; no quadro 24 troca para a `0x330` (**id extra `0x35D`**) e entra na rodada 1 (salto no quadro 11, linha da rodada, apogeu, volta no quadro 64 de novo na mesma animação); depois a `0x331` (**`0x35E`**) e, no quadro 16, a `0x33A` (**`0x35F`**); 3 rodadas no total, termina na postura. A contagem de rodadas, o id da animação da rodada e os dois índices dos roteiros (o do vertical e o x de partida; o do x da rodada reaproveita o do vertical, zerado) ficam no rascunho 2 (`S2_ROUND`, `S2_ANIM`, `S2_A`, `S2_B`): o `+6` do lutador (que o EX2 usa) **não** foi usado, porque o motor (`0x8015E188`) o zera e não se provou que nada o lê no modo `0x13`.
- **Ids e registros novos (marco 2, regra 10 de `ex2_hits.py`):** os ids do EX2 `0x32E`, `0x330`, `0x331` e `0x33A` ganharam ids extras novos `0x35C..0x35F` (`ex2_anims.EXTRA_ALIASES_LAST`, alocados depois dos de `0x359..0x35B`), cada um repetindo o registro de animação do dono (`0x34D` do Raid; `0x347` do Tiger Blow, de que `0x330`, `0x331` e `0x33A` são apelidos) e com a **entrada de colisão própria do EX2**. Seus 11 registros de golpe (EX2 `0x41..0x43`, `0x46..0x4A`, `0x55..0x57`: reações `0x08..0x15`, níveis de dano com tradução) vão para os slots `102..112` e as 18 esferas de ataque novas para `168..185`, todos **depois do registro 101 do Cannon** e de tudo que já estava distribuído (diff do `info` do conversor antes/depois: só adições; o arquivo está em `.tmp/claude/sagat/m2/info_diff.txt`). Em C (`ex2_fighter.c`, `EX2_EXTRA_IDS` 8, `Ex2Pac.super_anim[7]`) o mesmo, com paridade byte a byte nas 3 roupas (161.604 bytes).
- **Velocidade de lançamento (regra 11 de `ex2_hits.py`):** a rodada 1 do Cyclone (`0x330`) acerta com os registros `0x46` e `0x47` do EX2 (`rec[3] = 0x19`, flags `0x6015` e `0x6005`). A rotina de velocidade (EX2 `0x801AF634`, alpha `0x8015FD78`) usa o nibble alto de `rec[3]` como índice de tabela: no EX2 o 1 vale 42, na do alpha (`0x801B5298`, linear) vale 27 e o adversário sobe pouco, cai deitado e a rodada 2 erra. A regra (registro com nibble alto 1 e bit `0x800` do halfword em `rec+0xC` desligado: nibble alto vira `0xA` e liga o bit `0x800`, ou seja `0x19 -> 0xA9`, `0x6015 -> 0x6815`, `0x6005 -> 0x6805`) dá velocidade 48, a mais próxima do 42 que a tabela oferece, e o alpha não soma o deslocamento por defensor com o bit ligado. No Sagat só `0x46` e `0x47` mudam; os slots não mudam. Espelhada em `ex2_fighter.c` (paridade em `tools/tests/test_ex2_fighter_parity.py`).
- **Defeitos do primeiro teste e correção (2026-12-17):**
  1. *Com um Tiger Shot na tela o Cannon saía (animação, flash e voz, 50 de barra) mas a bola era invisível e sem colisão; no EX2 os dois coexistem (Shot e logo depois Cannon = 2 hits) e o Cannon sai sempre que houver barra.* Causa: a regra da dupla do Hadou-Ken do Ryu (`0x80045068..0x80045154`, copiada em `ball_slot`): se a outra bola do lado está viva e o bit 7 de `obj+3` está desligado (nada o liga), recusa. O Cannon chamava `ball_slot`, que recusava, e a rotina pulava a criação (`beqz v0, cn_end`) depois de já ter animado, mostrado o flash e pago a barra. O EX2 não tem a regra: slots fixos por tipo (Shot no 1º, Cannon no 2º). Correção: o `cannon` chama `0x80123CA8(lado)` direto (primeiro objeto livre, A ou B). Para os dois sentidos ficarem como no EX2, `ball_slot` (decisão de 236+K e criação do Shot) só recusa quando a OUTRA bola viva é um Tiger Shot (a linha de parâmetros `obj+0x10B8` cai dentro de `LINES_SHOT`; o Cannon tem a própria linha `LINES_CANNON`; nada mais lê essa distinção, o handler da bola só usa a linha para velocidade, vida e registro). A decisão do Hadou-Ken do Ryu (236+P, estado 0) faz a mesma conta em `0x80045100` (`beqz v0,0x80045158`, palavra `0x10400015`); no lado do Sagat vira `j gate` (rotina nova no bloco dos supers, que chama `ball_slot` e volta a `0x80045108` ou `0x80045158`; o atraso `addiu a1,s0,0x135c` roda como antes). Resultado: Shot vivo + Cannon sai; Cannon vivo + Shot sai; dois Shots, não. Dois Cannons de uma vez (um por slot) passam a ser possíveis, ao contrário do EX2 (raro, aceito). A diferença aceita antes ("o Cannon divide o slot com o Tiger Shot") deixou de existir.
  2. *O Tiger Shot alto passava por cima das magias dos outros personagens; no EX2 não acerta agachado mas colide com projéteis.* Causa: o objeto `0x20/0x21` do EX2 tem duas esferas: a de acerto no corpo (centro `+0x12/+0x16/+0x1A`, raio `+0xC2` = `0x20`) e a de choque com outra bola (centro `+0xCE/+0xD0/+0xD2`, raio `+0xD4`: `0x30` no Shot e `0x50` no Cannon; `+0xD0` = y do corpo + `0x20` nas variantes altas e = y do corpo nas baixas, `0x800329B8..0x800329DC`). No alpha as duas colisões leem o mesmo y (`+0x16`) e o mesmo raio (`+0x10C0`); subir o Shot para −408 o afastou da bola do Ryu (−304) além do alcance. Correção, sem tocar em acerto e desenho: o código do Sagat grava dois bytes por bola nas sobras do stride do objeto (`+0x10C2` = deslocamento y do choque, s8: `+0x20` nas altas e no Cannon, 0 no Shot baixo; `+0x10C3` = raio de choque: `0x30` Shot, `0x50` Cannon; nada no EXE nem no overlay do Ryu lê esses dois bytes) e o plugin tem dois ganchos de instrução em torno da passagem bola × bola (`0x80122900`, o `jal 0x80122404`, palavra `0x0C048901`, e `0x80122908`, o `lui a0,0x1F80` seguinte, `0x3C041F80`; `[recompiler] mod_instruction_sites` em `game.toml`). O primeiro soma o deslocamento ao `+0x16` e troca `+0x10C0` pelo raio de choque; o segundo devolve os valores exatos (y módulo 2^16, raio guardado). Só atinge as duas bolas dos lados em que o Sagat foi escolhido, vivas, com o bit 1 de `+0x10C1` e `+0x10C3` != 0; bolas do Ryu e de outros lutadores ficam intactas (exceção desde 2026-12-27: o Hadouken da Sakura, no fim deste item) e nada fica alterado fora da janela (`sagat_ball_shock.h`; contador `sagat.ball_shock`). O Shot baixo continua precisando do gancho só pelo raio (dy = 0; `0x30` em vez de `0x20`). Cálculo esperado contra o Hadou-Ken do Ryu (−304): Shot alto 72 de distância vertical < `0x30` + `0x20` = 80 (colide); Cannon 88 < `0x50` + `0x20` = 112. Se o choque ficar alto demais, os valores são dois parâmetros da receita (`SHOCK` em `sagat_special_recipe.py`). **Hadouken da Sakura (2026-12-27, aprovado no teste manual com as duas Sakuras):** ele voa na mesma altura (−304), mas é a única magia do α com raio menor que `0x20` (`0x14`, tipo `0xE` sem carga na tabela `0x801B2990`), e o Shot alto passava por cima por 4 unidades (72 de distância, alcance `0x30` + `0x14` = 68). Dentro da mesma janela, a bola dela do outro lado passa a valer `0x20`, como a do Ryu; fora dela nada muda, inclusive o acerto no corpo. Subir a bola em vez de aumentar o raio tiraria o choque com o Shot baixo (59 de distância hoje).
- **Diferenças em relação ao EX2 (aceitas):** efeito simples `0x19` (raios amarelos do GB; a tabela do alpha só vai até `0x18`) e efeito `0x2A` (faíscas) omitidos, as partículas do Ryu fazem o papel; flag `+0x70 & 0x10000`, `+0x17E6` e `0x801AB688` (campos só do EX2) omitidos; deslocamento (30,30,0) e a fita de 5 segmentos do efeito `0x10` (o rastro do alpha parte do osso); escala `+0x15C2` (no Raid o EX2 roda os quadros 1..12 a 200%: no alpha o início do golpe é mais lento); som `0x2A` do Cannon; efeito de modelo `0x80031AA8(0x53)` do quadro 69 do Raid (aparência não estudada); sprites (a bola é a do EX2; os efeitos de impacto e o flash seguem os do Ryu); vozes: as do Sagat desde a etapa 6 (GB `0xC`, Cannon 5, Raid 6 no quadro 3, Cyclone 4 no quadro 1); `+0x151A/+0x151C` do Cannon = 7 (constante do Shinku-Hado; o EX2 usa 14) e do Raid (1) e do Cyclone (8) iguais aos do EX2; raio crescente da bola no acerto; reação `0x11` do GB é a do alpha; o comando do Cyclone (236236+K em vez de 214214+P do EX2) e o Tatsumaki aéreo do Ryu desligado no Sagat; contador de rodadas do Cyclone no rascunho (não no `+6`).
- **Verificação:** `python tools/sagat_super_recipe.py check` (alvos de desvio e chamada, atraso de carga, os dois blocos e a área morta do Evil nos dois lados, guardas por palavra e por hash, idempotência, nenhuma referência do EXE/overlay à área nova do bloco 1, nenhum acesso ao vetor do motor, pilha, tabelas 236236+K e 214214+K contra o EX2 e o Ryu, os dados do Raid e do Cyclone byte a byte contra o EX2, as jump tables eliminadas e os no-ops, os estados 6/7/8..15 do Ryu, a palavra do Tatsumaki aéreo, linhas e altura do objeto `0x21`, rastro/osso 18); `header` regenera o `.h`; `list`. Testes `tools/tests/test_sagat_super_recipe.py` (Cannon com o slot real e Shot vivo, `gate`, bytes de choque; diferencial EX2 × tradução no `mips_sim` para o GB, o Cannon, **o Raid e o Cyclone** (as mesmas chamadas, ids, lojas nos campos e objeto do flash, até a postura, 3 rodadas); `gb_pay` contra o `0x801AB804` do disco; a bola do Cannon no handler do Ryu nos dois lados; decisão `sdecide` com a máscara e sem teste de bola, o Cyclone antes da decisão do Ryu (disparou: `RYU_DECIDE` não roda; não disparou: roda com a0 = lutador); a decisão do Ryu com o bloco aéreo desligado; a guarda por hash da área morta), `test_ex2_to_alpha.py` (registro 101 e a regra 10) e `test_ex2_fighter_parity.py` (compila `ex2_fighter.c` com o gcc e compara o PAC e os ids/slots citados com os do Python nas 3 roupas); `tools/tests/test_sagat_ball_shock.py` compila `sagat_ball_shock.h` com o gcc contra uma memória falsa (janela aplicar/desfazer, lados, bolas sem marca, giro de 16 bits) e confere sítios, palavras do EXE e o registro no plugin. Paridade C × Python do PAC nas 3 roupas: zero diferenças (161.604 bytes; só se acrescentaram os ids `0x35C..0x35F`, os registros `102..112` e as esferas `168..185`) e os mesmos ids/slots.

#### Tiger Storm (supernível 3, marco 3, 2026-12-17; aprovado no teste manual, 2026-12-17, incluindo a bola na mão)

> **Pendência resolvida (2026-12-18):** a magia deste golpe às vezes não pegava o adversário (teste do usuário de 2026-12-17); a 5ª rodada (item abaixo) corrigiu e foi aprovada no teste manual de 2026-12-18.

- **A bola sobe com a mão e o final sai como no EX2 (6ª rodada, 2026-12-27; aprovada no teste manual de 2026-12-27).** Relato do usuário: parecia sair uma magia no chão e outra no alto, e o adversário nocauteado pela primeira caía sem levar a segunda. Medido quadro a quadro nos dois jogos (porta de depuração, 200 de distância):

  | | EX2 | Antes | Agora |
  |---|---|---|---|
  | Bola durante os acertos | sobe com a mão (altura 157 a 640) | parada em 90, salto para 244, salto para 413 | sobe com a mão |
  | Acertos (chutes, segurando, final) | 3, 10, 6 | 3, 11, 6 | 3, 10, 6 |
  | Primeiro acerto depois da soltura | 2 quadros | 29 quadros | no mesmo quadro ou no seguinte |
  | Tamanho e velocidade no voo | `0x5C`, 26 por quadro | `0x20`, 20 por quadro | `0x5C`, 26 por quadro |
  | Último acerto | arremessa longe (59 por quadro) | queda curta (12 por quadro) | arremessa longe (59 por quadro) |

  **Causa:** o handler do Ryu (`0x8004BB38`) só segue a mão no estágio 1 com `+5 = 0`. Na pausa de cada acerto (estágios 2 a 4) a bola ficava parada e, como os acertos se emendam, ela só alcançava a mão entre um grupo e outro. No EX2 a pausa também segue a mão (`0x800348FC` chama `0x80034428`). **Correção (`storm`, subestado 6):**
  - *Posição:* a cada quadro, em qualquer estágio, a rotina põe a bola no ponto médio dos ossos 7 e 11 (`+0x798` e `+0xA98`; no EX2, `+0x848` e `+0xBA8`). O estágio 1 roda com `+5 = 1` e velocidade zero, para o handler não regravar a posição. A vida `+8` é curta e regravada: se o Sagat é interrompido, a bola acaba sozinha.
  - *Tamanho e ritmo:* a bola nasce com `0x20` e cresce até `0x68`. A câmera lenta da carga (`+0x15C2`, que o α não tem) vira 6 quadros de animação a cada 8 tiques até o quadro 39.
  - *Adversário preso:* na pausa do acerto ele não se afasta da bola mais que `STORM_HOLD_DIST` (280) em x; sem isso escapava no 6º acerto. Do quadro 38 em diante a bola não acerta (a mão passa por trás do Sagat) e ele fica suspenso, descendo até `STORM_FLY_Y` (−90), onde o corpo está na altura da bola que vai sair. No EX2 quem o suspende é a câmera lenta.
  - *Soltura:* como em `0x8003453C`: x e z do osso 3 mais 10 passos de voo (11 no código, porque os ossos lidos são os do quadro anterior), y da mão, `0x1A0` e `0x5C`. A posição anda contra o sinal de `+0x28`.
  - *Registros do voo (regra 15 de `ex2_hits.py`, espelhada em `ex2_fighter.c`):* os slots 29..34 recebem o `0x0C` do EX2 (cinco vezes) e o `0x0D` (o último). Os do Ryu não têm o bit `0x1000` das flags e só acertavam o adversário já no fim da queda. O dano (`b1`) continua o que era.
  - *Diferenças que ficam:* a distância e a altura do adversário são ajustadas só em x e y (o mesmo limite da 5ª rodada para um plano fora do eixo x), e a colisão do EX2 aceita uma diferença de altura maior que a do α.
- **Aproximação do adversário e raio maior (5ª rodada, 2026-12-18, ideia do usuário; aprovada no teste manual de 2026-12-18 com personagens pequenos e grandes: todos os acertos entraram):** (1) entre o 2º chute (quadro 46, que lança o adversário para o alto, fora da tela) e o 3º (quadro 79), a `storm` regrava a cada quadro o x do adversário (`fighter+0x68`, palavra `+0x10` = x 16.16) a `STORM_PULL_DIST` (`0xA0` = 160) do x do Sagat, do lado em que ele já está, enquanto o y dele (`+0x16`) está acima de `STORM_PULL_Y` (−128). Janela: subestados 3 e 4, quadro (lido antes do `F_ADV`) em `STORM_PULL_FROM..STORM_PULL_TO−1` (47..78). y, z, velocidades e estado do adversário não são tocados (a reação do 2º chute é vertical pura). A distância em que ele cai sobre o 3º chute e sobre a bola na mão (`+133..+222` do Sagat) deixa de depender de onde a luta começou. Inline no início da `storm` (sem `jal`, para o `check` das chamadas continuar igual ao EX2). Limite: só x; se o plano da luta não for o eixo x (z diferente), o adversário não é alinhado em z. (2) `STORM_HOLD_RADIUS` 0x50 → **0x68** (104; o brilho 2D cresce junto: 156 de meia largura). Ajustes finos: os quatro `STORM_PULL_*` e `STORM_HOLD_RADIUS` em `tools/sagat_super_recipe.py`. Teste: `test_the_launched_opponent_is_pulled_to_the_pull_distance_only_between_the_second_and_third_kicks`.

Entregue pelo mesmo mecanismo de receita (`tools/sagat_super_recipe.py`, mesmo `sagat_super_recipe.h`; contadores `sagat.supers_*`). **Sem o mini-jogo de timing** (decisão do usuário: orçamento): a animação corre direto e o final tem a força de "0 acertos no tempo". O mini-jogo foi **descartado (decisão do usuário, 2026-12-17)**; o texto técnico abaixo de como ele entraria fica só como registro.

- **Comando:** 236236 + LP+MP+HP juntos, fora do ar, barra `+0x1515 >= 0x96` (ou o atalho de depuração `[0x801D7894] & 0x2000`) e permissão (`0x8015D718(f, 0x63, 8)`). Tabela de comando = a do Shinku-Hado do Ryu (`0x800431CC`, tipo 0, 6 passos, máscara `0x980`; o EX2 usa o tipo `0xD`, que o α não tem). O teste dos "três socos juntos" é o `0x801A4E88(f, 0x980)` do EX2 inline (xor das três últimas leituras de botões `+0x1500/1502/1504`, ou `+0x70 & 2`, e modo de jogo `0x801D39B9` em 4..6). O contador do combinador fica no bloco novo (os `+0x1340..+0x136C` estão todos ocupados). Estado **8** do α (EX2: 9). `stdecide` roda **antes do Cyclone**: a palavra `jal` da decisão dos especiais, que apontava a `sdecide`, passa a apontar a `stdecide`, que chama `sdecide` se o Storm não disparar. 236236 + um soco só continua dando o Tiger Cannon.
- **Despacho `[8]` (`0x800433E4`):** o "estado 8" neutralizado pelos especiais (bloco B5, tabela `0x800431F4` com máscara 0, que nunca casa; é o **único** gravador de `+0x1517 = 8` fora do bloco do Evil, que só grava 9..14, e o `check` prova isso nos dois lados) passa a apontar a `storm`.
- **Onde fica (bloco 3):** `0x80045480..0x80046C1B` (lado 2 +`0x49A00`), os **handlers do Ryu dos estados 0..7** (Hadou-Ken, Shoryu, Guard Break, Tatsumaki, Shinku-Hado e Shinku-Tatsumaki), que o Sagat não alcança porque as receitas dos arremessos, dos especiais e dos supers reapontam as oito entradas do despacho. O `check` (`dead3_problems`, nos dois lados e no executável) prova: só o despacho `[0..7]` e a jump table interna `0x8004C514..0x8004C55B` apontam para a faixa; nenhum desvio, `j`, `jal`, `lui`+`addiu` ou palavra de código vivo entra nela; a jump table só é lida (`lui`+`addiu`) por três pontos **dentro** da faixa (`0x80045750`, `0x80045B88`, `0x80046604`); e, depois de aplicar todas as receitas, nada fora do bloco aponta para ela além do despacho `[8]` (-> `storm`), da chamada `stdecide` e da própria jump table (código morto). Nenhuma outra receita grava palavras ali: as chamadas citadas pela auditoria de voz (`0x80045684` etc.) são só do código original morto; o `check` da receita das vozes confere que suas trocas não tocam a faixa e a faixa entrou em `OWN_RANGES` (as chamadas de voz do bloco passam sem mudar). Guarda FNV-1a como a do bloco 2 (cauda sempre original; trecho do bloco original ou já o novo; idempotente; regravado a cada carga do overlay). Ocupa 0x69C bytes de 0x179C (423 palavras: 4 de dados, 79 da `stdecide` e 340 da `storm`, com a bola na mão e a soltura; eram 404 antes da 4ª rodada, +19; termina em `0x80045B1C`, longe do limite `0x80046C1B`).
- **Sequência (EX2 `0x800301C4`):** subestados 0..6 e o resto. Animação `0x332` (id servido `0x34F`: três chutes, registros `0x4B/0x4C/0x4D`, slots 83-85) com voz 3; quadro 5 custo e flash; quadros 12 (voz `0xA`, no ar), 25, 26 (chão), 33; subestado 3: voz 9 no quadro 40, 70; subestado 4: voz `0xB` no 79 e fim no quadro 124 (`STORM_S4_END`, o do EX2; com 90 a bola saía antes de o adversário voltar do último chute); subestado 5: `0x336` (id `0x352`, o final) e voz 8; subestado 6: projétil no quadro `0x39` (`STORM_FIRE`, o do EX2) e fim no `0x3C`. As jump tables do EX2 (`0x80038314`, 7 subestados, e `0x80038334`, 28 por quadro) viraram comparações e o `check` as confere. A variante `0x333` (adversário já em combo, só outros registros de dano) foi omitida: sempre a `0x34F`.
- **Barra (termina em 0, como no EX2):** no quadro 5, `gb_pay` duas vezes (−100 com piso 0, só fora do modo 5) e depois o efeito tipo 8 (flash do super; bone 2, como o Cyclone), que debita os 50 finais: 150 → 0. Com o atalho de depuração (barra < 150) o flash faz `+= 0xCE` sem piso, como no Cyclone.
- **Reações dos três chutes (3ª versão, 2026-12-17, depois do vídeo do EX2):** registros `0x4B/0x4C/0x4D` (K1/K2/K3) e `0x4E/0x4F/0x50` (variante `0x333`, só muda o dano). K1 e K3 saem como no EX2 (o `b3` do K1 foi depois reduzido pela regra 14, abaixo; regras gerais de `ex2_hits.py`: K1 reação `0x0A`, `b3 = 0x96`, `b5 = 6`; K3 reação `0x0E`, `b3 = 0xF6`, `b5 = 8`, bit `0x800` desligado; as tabelas de chão são idênticas nos dois jogos e a de ar tem o mesmo valor por índice). Só o K2 muda (regra 12): a reação `0x58` do EX2 (grava `vy = 0x1F0000` = 31 px/quadro, teleporta o defensor para `y = -544` e roda a animação `0x337`) não existe no alpha; no lugar, reação `0x0E`, `b5 = 8` (vertical pura), `b3 = 0x46` e o bit `0x800` de `rec+0xC` ligado (o alpha não subtrai a classe do defensor, `0x801B5150`): o índice 4 da tabela de ar `0x801B5298` vale `0x1F0000` = 31,0 px/quadro, o mesmo `vy`. **Não implementados:** o teleporte e o giro por roteiro. Espelhado em `ex2_fighter.c`, com paridade nos testes.
- **Distância do K1 (4ª rodada, 2026-12-17, regra 14 de `ex2_hits.py`, `STORM_K1_RECORDS = (0x4B, 0x4E)`):** só a distância horizontal. Com o defensor em pé a reação `0x0A` o empurra pelo chão com a velocidade `tab[b3 & 0xF]` (tabela `0x801B5258`: 16, 18, 20, ... px/quadro) e atrito de 2,25 px/quadro. O nibble 6 do EX2 (29 px/quadro) o levava ~200 unidades para longe (coleta ao vivo: de `x = 2437` a `2638`, com `Σ (29 − 2,25 k) = 201,5`) e, como o K2 e o K3 são verticais, ele caía ~200 unidades à frente da mão do Sagat e a bola não o alcançava. O nibble baixo de `b3` passa a 0 (`0x96` → `0x90`, índice 0 = 16 px/quadro: `16 + 13,75 + 11,5 + 9,25 + 7 + 4,75 + 2,5 + 0,25 ≈ 65` unidades, ~2437 → ~2502). O nibble alto (9, lançamento no ar), a reação, `b5` e os flags ficam como o EX2; os índices de slot não mudam. A mão fica em `+133..+222` em x do Sagat (em `2306` no fim) na maior parte da espera; o adversário que cai em `x ≈ 2502` fica a ~60..200 dela. É o valor mínimo da tabela de chão (16), por isso não há como ficar mais perto só por este caminho; o raio da bola cobre o resto (abaixo).
- **Final = projétil tipo 6 do Shinku-Hado do Ryu, na mão desde o início (parte 3, 2026-12-17; aprovada no teste manual).** Handler `0x8004BB38` do Ryu (fora da faixa morta), criado no INÍCIO da animação `0x336` (subestado 5, quadro 0) com `0x8014E3C4(slot, f, 6, 0)` (o mesmo do Shinku-Hado do Ryu em `0x80046520`) e `+0x13A0 = 0` do dono. No EX2 o objeto final também nasce cedo, segue os ossos 7/11 e acerta ~10 vezes (registro `0x0B`) até o quadro `0x39`, quando sai e dá 6 acertos; o adversário que o K3 lançou na vertical cai sobre a bola e fica suspenso à frente. Mecanismo no α (achados do handler, jump table `0x8004C5D4`: 0 init+estágio 1, 1 estágio 1, 2/3/4 acerto e pausa, 5 fim, 6 libera): o estágio 1 com `+5 == 0` e `+0x13A0 == 0` segue a mão (ponto médio dos ossos em `dono+0x784`/`+0xA84`) e só vale se `dono+0x1512 == 0x13` (o modo do super; se o Sagat é interrompido o objeto acaba sozinho); a colisão (`0x80121F7C..0x80122120`) só considera o objeto com o bit 1 de `+0x10C1`; o init grava `+0xA = 8`, `+0x72 = linha[6]` (29 do Ryu) e o bit 0; cada acerto grava `+4 = 4`, `+5 = 0` e desliga o bit 1; o estágio 3/4 desconta `+0xA`, pausa `+0xC = 3` e ao fim da pausa grava `+4 = 1`, `+5 = 1`, religa o bit 1 e soma 1 a `+0x72`; com `+5 == 1` o estágio 1 voa. **Segurar (`sm_hold`, a cada quadro do subestado 6 até `STORM_FIRE`, rotina `storm` do bloco 3):** (a) valida o objeto (`+0 != 0` e `+0x10B4 == dono`; senão esquece o ponteiro `S3_OBJ`); (b) com `+4 == 0` (o init ainda não rodou) não escreve nada; (c) com `+4 == 1` devolve `+5 = 0` (a bola volta à mão depois de cada pausa) e liga o bit 1 (teste de acerto); com `+4` em 1..4 (4ª rodada) também grava **`+7 = 1`** e **`+0x10C0 = STORM_HOLD_RADIUS` (0x50)**; estágios 5/6 (esmaecer/fim) não são tocados; (d) mantém `+0xA = STORM_HOLD_LIFE` (2: o acerto desconta 1 e a rotina regrava, então nunca chega a 0 e, se o Sagat for interrompido no meio de uma pausa, sobra no máximo mais um acerto) e (e) regrava `+0x72 = HOLD_REC`. **Soltura (`sm_fix`, quadro `STORM_FIRE` = `0x39`, o ponto único da contagem de acertos; 4ª rodada: sem o sinal `+0x13A0` do dono):** o ramo de soltura do handler (`0x8004BF6C..0x8004BFF8`) TELEPORTA o objeto para a "boca" do Ryu (`dono + 0x170` à frente, `y = dono.y − 0x130`, fixos: o `+0x40 = −0x1700` passa por `0x80159E90` e a soma vai a `+0x10`/`+0x18`; `0x8004BFC0..BFD0` grava `+0x16`) e a bola passava por cima do adversário suspenso à frente da mão (a 368 unidades do Sagat, a 304 acima do pé, fixos). `sm_fix` faz o resto do ramo sem o teleporte, então a bola parte de ONDE ESTÁ (a mão, onde segurava o adversário): `+4 = 1`, `+5 = 1` (o handler segue o ramo de voo, `0x8004BF30`), `+7 = 1`, bits 1 e 2 de `+0x10C1` ligados, `+0xA = STORM_HITS` (6), `+0x72` = registro da linha do tipo 6 (o inicial do voo, o do Ryu; sobe a cada acerto como no Shinku-Hado), `+8` = vida da linha, `+0x10C0` = raio da linha (0x20), `F_ZERO` (zera as velocidades, como o ramo), `+0xB6 = 0`, `+0x40` = velocidade da linha (0x140 = 20 px/quadro) e `F_VEL` (`+0x28/+0x30` a partir de `+0x40` e do rumo `+0x52` que o objeto herdou do dono na criação). A altura é a da mão no quadro `0x39` (não a fixa de −304) e o voo é horizontal. O `+0x13A0` do dono continua 0 (não é gravado). Fora o que o ramo faz, só `0x80150318` (alvo da câmera, só com o modo de câmera `0x1B` do super do Ryu) não é chamado. Se o objeto já está em estágio 5/6, não é ressuscitado (o ponteiro é esquecido). **Ninguém cria um segundo objeto**. O sprite continua o do Ryu (aceito). Se o subestado 7 chega com a bola ainda não solta (objeto sem init, por exemplo), ela é encerrada (estágio 6, bit 0 desligado). O mini-jogo (descartado, decisão do usuário de 2026-12-17; registro de como seria), se um dia entrasse, só trocaria `STORM_HITS` em `sm_fix` (EX2: acertos "no tempo" `n` -> `+0x16FC = (n + 1) * 20` ticks de carga -> tamanho `+0x1708 = 0x20 + 3 * ticks` -> acertos `5 + ((tamanho - 0x20) * 10 * 0.749) / 256`; com `n = 0`: 6).
- **Por que a bola na mão não aparecia, só o brilho (4ª rodada, achado no handler `0x8004BB38`):** o fim do handler (`0x8004BCC0..0x8004BD04`) desenha em duas camadas: com o bit 0 de `+0x10C1` ligado, `0x8014E460` desenha o brilho 2D (sprite de 8 quadros 32×32, meia largura `+0x10C0 + 0x34` gravada a cada quadro em `0x8004BCB0..0x8004BCBC`, o "brilho cor-de-rosa" que o usuário via seguir a mão); **só com `+7 != 0`** (`lbu v0, 7(s0)` em `0x8004BCDC`, `beqz` em `0x8004BCE4`) é que chamam `0x8014F518` (a esfera 3D de 24 polígonos, as faces azuis) e `0x8014FE30` (as fagulhas), e o init (`0x8004BDB0`, `sb zero, 7(s1)`) deixa `+7 = 0` até o ramo de soltura (`0x8004BF70`, `sb 1, 7(s1)`). No Shinku-Hado do Ryu isso é intencional (a mão só brilha ao concentrar). Correção: `sm_hold` grava `+7 = 1` a cada quadro com o objeto nos estágios 1..4. Os acertos (`0x80121FE8..0x80122058`, `0x80122030`) testam só o byte vivo, o bit 1 de `+0x10C1`, a posição e `+0x10C0`: `+7` não interfere neles. A esfera 3D e as fagulhas dependem só da posição e de tabelas do tipo; **`+0x10C0` é ao mesmo tempo o raio de acerto e o tamanho do brilho 2D** (`+0xB4 = +0x10C0 + 0x34`): com 0x50 o brilho vai de 84 a 132 de meia largura enquanto a bola segura (a esfera 3D não muda); a soltura devolve 0x20.
- **Raio de acerto da bola na mão (4ª rodada):** `STORM_HOLD_RADIUS = 0x50` (80; o da linha do Ryu é 0x20). O acerto é "distância centro a centro < raio da bola + raio da esfera de corpo do defensor" (`0x80121338`). Com o K1 curto (acima) o adversário cai ~60..200 unidades da mão; 80 aumenta bastante a chance do primeiro acerto, que inicia a sequência (cada acerto o relança na vertical com a reação `0x0E` do registro de segurar e ele volta à esfera).
- **Registro de segurar (regra 13 de `ex2_hits.py`, espelhada em `ex2_fighter.c`, `HOLD_RECORDS = (0x0B,)`):** o `0x0B` do EX2 (reação `0x0E`, `b1 = 0x32` -> linha `0x00` do α pelo `B1_MAP` (o 2 de dano por acerto), `b3 = 0x09`, `b5 = 6`, flags `0x3815` com o bit `0x800` já ligado; o `0x0C` é o voo e o `0x0D` o fim, que o α cobre com os 29..34 do Ryu). Citado por índice pela receita (`HOLD_REC`) e por nenhuma entrada da seção 7; recebe **dois slots livres consecutivos, 113 e 114**, depois de tudo o que as regras 3, 6, 7, 8, 9 e 10 já alocaram (os índices `0x30..0x35`, 78..112 etc. não mudam: o teste `test_rule_13_...` compara o PAC com e sem a regra: só os slots 113 e 114 mudam), com o mesmo registro traduzido (regra 4 e 11, **sem ajuste de força**) nos dois. O segundo slot cobre o caso em que o fim da pausa soma 1 a `+0x72` e o acerto seguinte ocorre no mesmo quadro, antes de a rotina regravar o índice. Decisão sobre a força: o motor de reação do α é o do EX2 (`0x8015F970` = `0x801AF1AC`, mesmas tabelas de velocidade por índice, e o bit `0x800` ligado nos dois: `b3 = 0x09` dá o índice 0 = 27 px/quadro a `b5 = 6`), então o mesmo registro deve segurar o adversário do mesmo jeito; o menor valor das tabelas do α (ar `0x801B5298` 27; chão `0x801B5258` 16) não permite um "só segure" por força. Se o teste manual mostrar o adversário saindo da mão, o ajuste é só `translate_record` para o `0x0B` (o `ex2_fighter.c` espelha) e os bytes mudam nos slots 113/114. Slot 113: `0E 00 90 09 90 06 00 05 0F 40 00 05 15 38 07 06` + 16 zeros (o mesmo em 114). `su_expect_rec` (cabeçalho gerado) agora tem 2 valores, `{101, 113}`, e o plugin só aplica se `Ex2Pac.hold_rec[0] == 113`.
- **Omitido (sem perda de jogo):** efeitos de modelo `0x6C/0x49/0x6B`, linhas, escurecimento, escala de tempo `+0x15C2`, flag `0x801EEC74`, som `0x16`, tremor de tela (`0x80152C84`; não implementado: seria uma tabela por quadro) e `+0x17AE`; **perda visível:** câmera lenta de carga, aura, escurecimento e o flash de 35 quadros no lugar de 45. `+0x151A/+0x151C` = 7 (a constante do Shinku-Hado do α; o EX2 usa `0x13`).
- **Pendências (resolvidas: a bola na mão foi aprovada no teste manual de 2026-12-17; o texto abaixo é o registro do que se queria confirmar):** (o adversário cai sobre a bola e leva ~10 acertos de 2, suspenso à frente; a bola sai no quadro `0x39` com 6 acertos e o último lança longe). Pontos que só o teste confirma: (1) se o registro `0x0B` traduzido segura mesmo (força do `b3`, ver acima); (2) a ordem real "objeto" x "colisão" dentro do quadro (a rotina funciona nas duas, simuladas em `BallEngine`: o par de slots e o bit 1 desligado na soltura cobrem as duas); (3) a faísca de acerto do final (linha 8 do Ryu na tabela por `+0x1517`), se `STORM_HOLD_RADIUS = 0x50` (e o brilho 2D maior que ele traz) agrada, se a esfera 3D aparece de fato na mão com `+7 = 1` (leitura do código, não observada em execução) e a posição de saída do projétil (agora a da mão, não a do Shinku-Hado do Ryu nem o osso 3 do EX2). Os ajustes de tempo são `STORM_S4_END` e `STORM_FIRE` (os do EX2: 124 e `0x39`); a vida de segurar é `STORM_HOLD_LIFE`.
- **Verificação:** `python tools/sagat_super_recipe.py check`, `python -m unittest discover -s tools/tests -p "test_sagat_*.py"` e `"test_ex2_*.py"`, compilação sintática do plugin e build incremental (`auto_session.py build --reuse-build`).

#### Dano pela regra do EX2 (2026-12-28, aprovado no teste manual no mesmo dia)

O usuário achou o dano alto demais e gravou o Sagat no treino do EX2, que mostra os pontos de cada acerto. Os níveis de dano dos dois jogos são quase iguais; o que muda é a conta em volta deles:

| | EX2 (`0x801AA800`) | α (`0x8015C320..0x8015C5E8`) |
|---|---|---|
| Redução pelo combo | a partir do 2º acerto (2/32, 4/32, 6/32, 8/32...) | só a partir do 5º |
| Sorteio | nenhum | de -3 a +3 por acerto |
| Defesa do adversário no arremesso | conta | não conta |
| Acerto mínimo | 2 | 1 |

O voo da bola do Tiger Storm ainda usava o nível de dano do Shinku-Hado do Ryu (regra 15 de `ex2_hits.py`).

`sagat_damage.h` refaz a conta do EX2 e `sagat_damage` (`sagat_moves.c`, gancho `0x8015C5EC`, contador `sagat.damage`) põe o resultado no lugar do valor do α. Vale para tudo o que o Sagat acerta: normais, especiais, supers, bolas, arremessos e dano na defesa. O nível original de cada registro vai em `Ex2Pac.hit_level` e a tabela de pontos é lida do disco do EX2. Os outros lutadores e o dano que o Sagat **recebe** não mudam.

Contra o Ken parado, vida 200:

| Golpe | EX2 (vídeo) | α antes | α agora |
|---|---|---|---|
| Tiger Storm (nível 3) | 120 (35, 32, 21, 16 de 2) | 145 | 120 |
| Tiger Cannon | 30 | 32 | 30 |
| Voadora HK, MK, Tiger Blow HP | 68 | não medido | 68 |
| Voadora HK, agachado MK, 214214+K | 71 | não medido | 71 |
| Voadora HK, agachado MK, 236236+K | 84, no canto | não medido | 79, fora do canto, com um acerto a menos |
| Tiger Blow HP sozinho | 35, pela conta | 47 | 35 |
| Voadora HK | 22 | 24 | 22 |
| Agachado MK, no combo | 12 | não medido | 12 |
| Arremesso de soco | 35 | 40 | 35 |
| Arremesso de chute, apertando os botões | 23 (13, 5, 5) | não medido | 23 (13, 5, 5) |

Tabela medida com o Sagat no lado 1; no lado 2, conferidos HK em pé, Tiger Blow, Tiger Cannon e Tiger Storm, com os mesmos valores. Os totais são do combo ligado: se o link falha, a contagem recomeça e a soma muda. Agachado MP, agachado MK e o golpe comum `0x20D` usam o registro do Ryu com o nível de dano do Sagat.

Testes: `test_sagat_damage` (os combos do vídeo, acerto por acerto, e as tabelas contra os executáveis) e `test_ex2_fighter_parity` (níveis por registro).

#### Movimentação (caminhada e pulo), implementada (2026-12-17; aprovada no teste manual)

O overlay do Ryu tem um bloco de 11 palavras s32 com a movimentação (`0x800445F0`, `OVL/PL0C_1.OVL` +`0x15F0`; lado 2 `0x8008DFF0`, `OVL2/PL0C_2.OVL` +`0x15F0`), lido em `0x8015E9D8..0x8015EC20` por `fighter+0x1524`, entrada +`0x30`. Original: `[256, -168, 0x280000, -0x20000, 0, 0x270000, -0x20000, 256, 0x290000, -0x20000, -272]`. `sagat_apply_motion` (em `sagat_moves.c`, logo depois de `sagat_apply_voice`) troca cinco palavras pelas do Sagat do EX2; as outras seis ficam. Nada é gravado além de +`0x28` (ali começa outra tabela).

| Offset | Original | Novo | O que é |
|---|---|---|---|
| +0x00 | 256 | 192 | andar para frente |
| +0x04 | -168 | -152 | andar para trás |
| +0x08 | 0x280000 | 0x200000 | vy do pulo neutro |
| +0x14 | 0x270000 | 0x1F0000 | vy do pulo para frente |
| +0x20 | 0x290000 | 0x210000 | vy do pulo para trás |

- Guarda: grava só se as 11 palavras forem as do Ryu, ou se as cinco trocadas já forem as nossas e as outras seis as do Ryu (idempotente). Senão não grava e conta `sagat.motion_guard`; gravou: `sagat.motion_patched`.
- **Controle:** o Ryu do EX2 tem a mesma movimentação do Ryu do α (mesmos valores), então a diferença vem do Sagat, não do motor.
- **Dash:** o dash do EX2 não foi importado; o α não tem dash.
- Teste: `tools/tests/test_sagat_motion.py` (as 11 palavras originais nos dois overlays do disco do α e os valores do código C).

## Etapa 6: vozes do Sagat (2026-12-17)

Implementada, conferida estaticamente (receitas, testes, compilação sintática do plugin) e **aprovada no teste manual (2026-12-17)**; a lista do fim da seção é o roteiro de conferência que foi usado. O Sagat passa a falar com o banco de som do EX2 (`PLSND/P16S.PAC`) e com as linhas de voz e de dor do EX2; o Ryu normal, o Evil Ryu e os demais lutadores não mudam (o banco, as linhas e os índices de cada um continuam os do jogo). Sem o disco do EX2 nada muda.

### Arquivos

| Arquivo | Papel |
|---|---|
| `tools/sagat_voice_recipe.py` / `sagat_voice_recipe.h` | Receita nova: bloco de código dos normais, troca de uma palavra, tabela das chamadas do α que o Sagat ainda recebe, sorteios de vitória e a auditoria (o `check` exige que cada `jal` de voz do disco esteja numa tabela) |
| `tools/sagat_{throw,special,super}_recipe.py` e `.h` | Só os índices de voz (`VOICES`); o `check` da receita das vozes compara cada um com o `addiu a2` do overlay do EX2 |
| `extra_mods/extra_characters/ex2/ex2_fighter.c` / `.h` | `ex2_voice`: lê do disco do EX2 o banco, as linhas de voz e as de dor (nenhum byte do EX2 fica no repositório) |
| `extra_mods/extra_characters/sagat/sagat_voice.c` | Três ganchos de instrução e a gravação do bloco (`sagat_bank_hook`, `sagat_voice_line`, `sagat_pain_line`, `sagat_apply_voice`) |
| `game.toml` | `mod_instruction_sites` ganhou `0x801683D8`, `0x801687A8`, `0x80168A4C` (o código gerado precisa ser regenerado) |
| `tools/tests/test_sagat_voice_recipe.py`, `test_ex2_fighter_parity.{c,py}` | Testes (simulação do bloco, tabela, cabeçalho em dia, paridade do `ex2_voice` com o disco) |

### Como funciona

- **Banco de som.** O carregador de banco do α (`0x80168348(id, slot)`; slot 2 = lado 1, slot 3 = lado 2; chamado de `0x8018E7D8`/`0x8018E7E8` e `0x8018E360`/`0x8018E370`) lê `SND/PxxS.PAC` (`SND/P0CS.PAC` para o Ryu) em `0x8008CA00`, copia o cabeçalho VAB (`[u32 8][u32 deslocamento do corpo][VAB "pBAV"][corpo]`, cabeçalho em `0x801B4464[slot]`, 8 KB), abre com `0x801A6A80` e envia o corpo à SPU com `0x801A71B4`. O gancho em `0x801683D8` (a primeira instrução depois da leitura, `lui s2,0x8008`; `s1` = slot, `s3` = id) troca o conteúdo do buffer pelo arquivo do EX2 quando o lado é o do Sagat (id `0x0C`, escolha confirmada, Versus). O arquivo do Sagat tem `0x1E6F8` bytes (124.664), 61 setores, o mesmo espaço do maior banco do α (`SND/P0AS.PAC`, 124.504, 61 setores); cabeçalho `0xE20` bytes e corpo de 121.040 (o do α chega a 120.368). O buffer `0x8008CA00` é rascunho: o PAC e o overlay do lado 2 (`0x80098200` e `0x8008CA00`) caem dentro dos 61 setores, então o carregamento dos sons vem antes deles (deduzido da disposição da memória; o gancho do overlay, `0x8018ED60`, confere no jogo com o contador `sagat.voice_lines`).
- **Linhas de voz.** `0x80168788(id, lado, índice, 0)` lê `0x801B4DE0 + 4 * id` (ponteiro) e depois 4 bytes por índice `{programa, tom, nota, volume|flag}`; o banco usado é o do `lado`. O Sagat do EX2 tem 19 linhas (índice `i < 16` = programa 0 tom `i`; 16..18 = programa 1 tons 0..2, nota `0x3C`, volume `0xFF`), lidas na hora do `SLUS_011.05` (`0x801D7CF8 + 4 * 0x16`). O gancho em `0x801687A8` (`lw a0,($at)`) só age quando o id é `0x0C` e o lado é um Sagat com banco trocado: aponta `$at` para uma célula que guarda o ponteiro das linhas dele e, se a chamada vem de código do α, troca o índice pela tabela `sv_remap` (abaixo). O Ryu do outro lado lê `0x801B4DE0[0x0C]` como sempre.
- **Dor.** `0x80168A28(lutador, força)` lê `0x801B4E64 + 16 * id + 4 * força` (força 0..2 por golpe, 3 = nocaute). O gancho em `0x80168A4C` (o `addiu a1,a1,0x4E64`) desloca a base para as quatro linhas do Sagat (`0x801D7E24 + 16 * 0x16` do EX2): `{0,0xF,0x3C,0x38}`, `{0,0xF,0x3C,0x50}`, `{1,0,0x3C,0x50}`, `{1,1,0x3C,0x6F}` (leve, médio, forte, nocaute).
- **Onde ficam os dados.** Na cauda livre da janela do overlay, depois do bloco das supers (`0x8004E300`; lado 2 `0x80097D00`): código (70 palavras) e, `0x120` bytes depois, a célula (`+0`), as 4 linhas de dor (`+0x10`) e as linhas de voz (`+0x20`, 20 entradas: as 19 do EX2 e a `0x13` muda, `{0,0,0x3C,0}`, que toca com volume 0). Termina em `0x8004E490`, bem antes do PAC (`0x8004E800`). Gravado no mesmo passo dos golpes (depois da leitura do overlay) e só no lado do Sagat; o `check` confere que não pisa nos blocos das outras receitas.
- **Chamadas do próprio Sagat** (as receitas) já pedem índices do EX2 e passam sem mudar: o gancho reconhece o endereço de retorno dentro das faixas das receitas (`sv_own`: bloco 2 das supers `0x80046C20..0x80047970` e a janela livre `0x8004C800..0x8004E800`, com o lado 2 normalizado por `0x49A00`). Chamadas de outro lugar que não estejam em `sv_remap` tocam o índice `0x13` (mudo), nunca um índice do Ryu sobre as linhas do Sagat.

### Tabela golpe -> índice EX2 (`VOICES` das receitas, conferido com o overlay do EX2)

| Golpe | Índice | Chamada no EX2 (`OVL/PL16_1.OVL`) |
|---|---|---|
| Arremesso de soco: pega / arremessa | `0xA` / `9` | `0x80030EC4` / `0x80030EE8` |
| Arremesso de chute: pega; fim da joelhada (contagem < 2 / senão) | `0xA`; `0xB` / `0xA` | `0x80031124`, `0x800311C0`, `0x80031244` |
| Tiger Shot e Ground Tiger Shot | 4 | `0x8002F00C` |
| Tiger Blow | 0 | `0x8002F1EC` |
| Tiger Crush | 2 | `0x8002F510` |
| Tiger Fake | `0xE` | `0x80030D40` |
| Guard Break | `0xC` | `0x8002EE20` |
| Tiger Cannon | 5 | `0x8002F80C` |
| Tiger Raid | 6 | `0x8002FA8C` |
| Tiger Cyclone | 4 | `0x8002FD9C` |
| Soco forte e chute forte em pé (quadro 6) | `0xD` | tabela de normais |
| Chute médio no ar (quadro 3) | `0xE` | tabela de normais |
| Vitória de round (sorteio `{0,1,3}`) / da luta (`{1..5}`) | | `0x8002C64C` / `0x8002C654` |
| Provocação | `0x12` | `0x800315B4` (o EX2 só fala se o oponente não é o Ryu; aqui fala sempre) |

O arremesso de soco usa `VOICE_GRAB = 0xA` e `VOICE_THROW = 9`; o de chute usa `VOICE_GRAB = 0xA` e, no fim da joelhada, `VOICE_KNEE = 0xB` (contagem < 2) ou `VOICE_GRAB = 0xA`. O Ground Tiger Cannon (índice 8 no EX2) foi retirado do Sagat. Índices sem golpe fixo: 1 e 3 (só nos sorteios de vitória), 7 (o EX2 não o usa no overlay; o executável do α o pede no super, ver a auditoria) e `0xF`, `0x10`, `0x11` (as linhas de dor e de nocaute, tocadas pela função de dor).

### Normais com voz (o α não tem)

A rotina de normais do Ryu (`0x800446C0`..`0x80044790`, modo `0x12`) toca só o som (`0x801690D4`, tabela de 4 bytes em `0x800432D8`). A tabela de normais do EX2 (`0x8002C180`, 6 bytes por estado) acrescenta quadro e índice da voz; só três estados têm voz: 2 e 5 (soco forte e chute forte em pé, `0x31A`/`0x31C` do α = `0x30D`/`0x310` do EX2) no **quadro 6, índice `0xD`**, e 16 (chute médio no ar, `0x20E` = `0x315`) no **quadro 3, índice `0xE`**. Os estados têm o mesmo número nos dois jogos (conferido pelas animações em `MAPPINGS`). No lado do Sagat o `lbu v0,0x1517(s0)` de `0x8004477C` (palavra conferida, depois do som; o `nop` e o `sll` seguintes também) vira um `j` para o bloco novo, que repete o `lbu`, compara estado e quadro (`+0x1DA`), chama a voz uma vez e volta a `0x80044784`.

### Vitória: as falas do banco de vitória, só no fim da partida (revisão de 2026-12-27)

**Problema relatado pelo público:** os sons das poses de vitória soavam estranhos. Eram dois erros da primeira versão:

1. **Som do gesto do Ryu em laço.** O tratador da vitória do Ryu (`0x8004823C`, estados 3/4) toca o efeito `0x0A` nos quadros 1 e `0x17` da pose, para o gesto da faixa. A pose dos braços do Sagat repete, e cada volta passava pelos dois quadros: medido no fim da partida, o som tocava nos quadros 0, 22, 115, 137, 167, 189, 219, 241... sem parar. A auditoria antiga só olhou as chamadas de voz, não as de efeito.
2. **Índices certos na lista errada.** Os sorteios `{0,1,3}` e `{1..5}` do EX2 não valem na lista de falas de luta (onde 0 a 8 são nomes de golpe). A função de voz do EX2 (`0x801B6488`) olha a fase da partida (`0x801E6671`):
   - **7, fim do round:** sai muda;
   - **8, fim da partida:** usa uma **segunda lista** (`id + 0x1F` da tabela `0x801D7CF8`) sobre um **segundo banco**, `PLWSND/PxxW.PAC`. A do Sagat tem 6 falas, entre elas a gargalhada.

**Medido no EX2 rodando** (`spu_events`): 5 fins de round, nenhuma fala; 5 fins de partida, uma fala do segundo banco em cada, na pose da perna perto do quadro `0x1A` e na dos braços no `0x3C`. A observação antiga de que "a pose da perna é muda" vinha dos fins de round.

**Como ficou:**

- **Código (receita):** `win_a` (estados 3/4, `0x80048544`) volta em `0x80048590`, depois dos dois sons do gesto. `win_leg` (estados 1/2, `0x80048370` e `0x800483DC`) fala uma vez no quadro `0x1A` (`+6` marca que já falou) e pula as falas do Ryu. `win_b` (estado 5, `0x80048610`) não mudou. Os blocos chamam a voz com os códigos `SV_ROUND` e `SV_FIGHT`.
- **Plugin:** nesses códigos, `sagat_victory_line` só fala com a fase do α (`0x801D39B9`, a mesma numeração) em 8. O banco de vitória tem 96 KB e não cabe na SPU junto do de luta; ele fica num banco privado do runtime (`psx_mod_spu_sample_bank`) e toca numa voz privada, com o volume que a função de voz do jogo daria à mesma linha.
- **Leitura do disco:** `ex2_victory` e `ex2_effect` (`ex2_fighter.c`), com paridade C x Python nos testes para Sagat, Blanka e Hayate.

### Som de disparo do Tiger Shot e do Tiger Cannon (2026-12-27)

O EX2 toca o efeito `0x2A` quando a bola sai da mão (`0x8002F058`, `0x8002F884`), três quadros depois da fala do Shot. O α não tem esse som. O plugin marca a fala do golpe e, no vblank em que o subestado avança (Shot a partir do 4, Cannon no 3), toca a amostra do disco do EX2 numa voz privada. Se o golpe é interrompido antes, não há som.

### Pente fino dos sons (2026-12-27, aprovado pelo usuário no mesmo dia)

Os mesmos golpes, medidos nos dois jogos (evento de SPU por quadro): seis normais em pé, seis agachados, seis no ar, Tiger Shot (3), Ground Tiger Shot (2), Tiger Blow (2), Tiger Crush (2), Tiger Fake, Guard Break, dois arremessos, Tiger Cannon, Tiger Raid e Tiger Storm.

- **Falas:** mesma fala em todos, no mesmo ponto do golpe.
- **Efeito dos normais:** a tabela é idêntica nos 18 estados (som e quadro).
- **Impacto:** cada jogo usa as próprias amostras; nos especiais, o α toca a dele para o mesmo índice, como em todos os lutadores do jogo.
- **Não reproduzido:** o efeito `0x2A` dos últimos acertos do Tiger Raid e os sons das partículas do Guard Break do EX2 (o α toca os do Guard Break dele).

### Auditoria das chamadas de voz do α (`jal 0x80168788`)

O overlay do Ryu (`OVL/PL0C_1.OVL`, o mesmo código no lado 2 com +`0x49A00`) tem 23 chamadas e o executável tem 5. O `check` de `sagat_voice_recipe.py` falha se alguma chamada do disco não estiver em exatamente uma das três tabelas abaixo.

**Alcançáveis pelo Sagat (consertadas pelo gancho em `0x801687A8`, por endereço de retorno e índice pedido):**

| Chamada (retorno) | Rotina e uso | Pede | Sagat |
|---|---|---|---|
| overlay `0x80048414` | vitória `0x8004823C`, estado 2 (pose `0x324` -> `0x306`, round), contador 1 | `0x13` | não chega mais (`win_leg` desvia antes) |
| overlay `0x80048608` | idem, estado 1, contador `0xA` | `0x15` | não chega mais (`win_leg`) |
| overlay `0x80048608` | idem, estado 2, contador `0x3C` (2ª fala) | `0x14` | mudo (`0x13`) |
| overlay `0x80048608` | idem, estados 3/4, fim da `0x328` (2ª fala) | 8 | mudo |
| overlay `0x80048608` | ramos de outro lutador (`id != 0xC`), inalcançáveis | `0x11`, `0x13` | mudo |
| overlay `0x80048590` | idem, estados 3/4 (pose `0x327` -> `0x307`, luta), quadro `0x17` | 5 | não chega mais (`win_a` volta depois dela) |
| overlay `0x80048590` | idem, estado 8, contador `0x25` (2ª fala) | `0x12` | mudo |
| overlay `0x800484C8` | idem, estado 8, contador 1 | `0x11` | mudo |
| executável `0x801428C8` | objeto de efeito do super (`0x801427EC`, `+0xB8` = lutador) | 7 | mudo (o grito do super já vem da receita) |
| executável `0x80162EC0` | objeto de corte do super (`0x80162D68`, modo `0x13`) | 7 | mudo (idem) |
| executável `0x80155508` | estado 16 do modo `0x13` (`0x8015547C`: anim `0x324`, 80 quadros), provocação | `0x11` | `0x12` (provocação) |

**Não alcançáveis (despacho trocado pelas receitas, comando neutralizado ou só da Sakura), 18 de 23 + 2 de 5:** `0x80044A28` (estado `0x12` dos normais, Sempuu-Kyaku, trocado por cópia do estado 4); `0x80045684` (estado 0/4: Hadouken); `0x8004583C` (estado 1: Shoryuken); `0x80045B2C` (estado 2: Guard Break do Ryu); `0x80045D6C`, `0x80045EC4`, `0x8004616C`, `0x800462F8` (estado 3: Tatsumaki); `0x800464D4`, `0x80046548`, `0x800465A4` (estado 5: Shinku-Hadou-Ken); `0x80046810`, `0x80046948` (estados 6 e 7); `0x80046D14`, `0x80046F94`, `0x80047020` (estado 8: só o Evil Ryu, comando neutralizado e área reescrita); `0x80047190` (estado 9); `0x80047A60` e `0x80047CE0` (arremessos do Ryu). No executável `0x80153EE8` e `0x80154024` só valem para o id `0x19` (Sakura; tabela por id em `0x801ABEE4`). Se algo disso fosse alcançado o gancho tocaria a linha muda e contaria `sagat.voice_unmapped`.

**Dor** (`0x80168A28`): as duas chamadas, `0x801523BC` (força 0..2) e `0x8015C654` (força 3, nocaute), recebem o lutador e passam pelo gancho de `0x80168A4C`. O overlay do Ryu não a chama.

### Diferenças aceitas em relação ao EX2

- Volume: as linhas vêm do EX2 (volume `0xFF` e fator 7), o α usa `0xEF`/fator 6 nas do Ryu; o Sagat fica um pouco mais alto que o Ryu.
- A provocação fala sempre (o EX2 não fala contra o Ryu). Os dois gritos genéricos do α no super (índice 7) ficam mudos: a voz do super é a da receita.
- Os sons de golpe (`0x801690D4`, banco global) continuam os do α; o `0x2A` do disparo entrou em 2026-12-27 (acima).
- A Kairi do EX2 e os outros lutadores ainda não têm voz própria (etapa futura; o processo é o mesmo: banco `PLSND/PxxS.PAC` e linhas de `0x801D7CF8`/`0x801D7E24`).

### O que observar no jogo

Contadores do mod (`mod_counters`): `sagat.victory_played` (uma por partida vencida), `sagat.private_played` (falas de vitória e disparos); em falha, `sagat.victory_failed`, `sagat.launch_failed`; `sagat.voice_bank` (1 por lado com Sagat a cada carga), `sagat.voice_lines`, `sagat.voice_normals_patched`; em falha, `sagat.voice_failed`, `sagat.voice_write_failed`, `sagat.voice_guard`, `sagat.voice_normals_guard`. Durante a luta: `sagat.voice_played` (cada voz do Sagat), `sagat.voice_remapped` (chamadas do α consertadas) e **`sagat.voice_unmapped`** (deve ficar em 0 ou só contar o que a auditoria não previu), `sagat.pain_played`.

Sites para rastrear na porta de debug: `0x80168788` (a0 = `id * 4` depois do `sll`, a1 = lado, a2 = índice, `ra`) e `0x80168A28` (a0 = lutador, a1 = força), no lado do Sagat, e a rotina de vitória `0x8004823C` (`+5`, `+6`, `+0x139C`).

1. Sagat contra Ryu e Sagat contra Sagat: o Ryu continua com a voz dele; o Sagat fala com a do EX2 em cada golpe da tabela acima, nos dois lados.
2. Vitória: no fim do round, nenhuma fala e nenhum som de gesto; no fim da partida, uma fala do banco de vitória, sorteada de `{0,1,3}` na pose da perna (`0x306`, quadro `0x1A`) e de `{1..5}` na dos braços (`0x307`, quadro `0x3C`).
3. Provocação (estado 16): confirmar que é a provocação e que toca uma vez; supers (Cannon, Raid, Cyclone, Guard Break): uma fala só, sem o grito de índice 7 do α.
4. Dor leve, média, forte e nocaute: os quatro sons do Sagat.
5. A SPU: o corpo do Sagat (121.040) é 672 bytes maior que o do maior banco do α; com Sagat contra Sagat a memória de som deve caber (se um lado ficar sem voz, o `vab id` de `0x801C05B0[slot]` ficou `-1`).

### Riscos

- O `lw`/`addiu` ganchados são instruções do executável: o código gerado precisa ser regenerado (`mod_instruction_sites`) antes de testar.
- O estado 8 da rotina de vitória e o estado 16 do modo `0x13` foram classificados pela leitura do código, não por execução; os rótulos "provocação" e "luta" podem estar trocados (mudam só o sorteio).
- A SPU pode não ter 1.344 bytes de folga no Sagat contra Sagat (ver acima).

### Verificação (2026-12-17)

`python tools/sagat_{throw,special,super,voice}_recipe.py check`; `python -m unittest tools/tests/test_sagat_*_recipe.py tools/tests/test_ex2_to_alpha.py tools/tests/test_ex2_fighter_parity.py`; compilação sintática de `extra_characters.c` e `ex2_fighter.c` (`gcc -fsyntax-only -std=gnu11 -Wall -Wextra`). O build pesado e as rotas ficam para o operador.

### Nome na luta (2026-12-17, aprovado no teste manual)

Na HUD da luta o nome do lutador é um sprite de 48x8 pixels do atlas de efeitos (seção 9 de `TEX/EFFT.PAC`, VRAM (832,392)); o u/v de cada id sai da tabela `0x801AFAF8` e é copiado para a HUD por quatro `sb` no início da luta (`0x80112374`/`0x80112398` no lado 1, `0x80112C44`/`0x80112C68` no lado 2). Para o lado do Sagat ("Sagat"), o lado da Evil Sakura ("E.Saku") e o Evil Ryu, id `0x12` ("E.Ryu", sempre que o plugin está ativo) o plugin troca esse u/v pela célula livre do lado, (48,192) no lado 1 e (144,200) no lado 2 (nenhum id de lutador as lê e nenhum overlay lê a tabela), e no `sb` do u envia a arte nova a essa célula da VRAM (`psx_mod_psyq_load_image`, a partir de um buffer emprestado e devolvido). O envio acontece em toda inicialização da HUD, então não depende do byte `0x801E9603`, que faz o jogo pular o reenvio das seções 0 e 9 do atlas. Seleção, tela de VS e vitória mantêm o nome original.

- Arte: `tools/fighter_names/nome_*_48x8.png` (índices 4bpp da paleta 1 do atlas, índice 15 transparente); `tools/fighter_names_recipe.py header` gera `extra_mods/extra_characters/fighter_names/fighter_names_recipe.h` e `check` confere formato e paleta.
- Contadores: `names.sagat`, `names.esaku`, `names.eryu` e `names.upload_failed`.

### Textura própria do Sagat (2026-12-18)

O dono do projeto repintou a textura das três roupas do Sagat (cores mais vivas, musculatura mais marcada, como nos outros lutadores) e testou no Model View. Ela substitui a textura do EX2 no jogo e no Model View, do mesmo jeito do retoque do rosto e das cores da Evil Sakura: o repositório guarda só as diferenças; a página original continua vindo do disco do EX2 do jogador.

- **Origem dos PNGs (fora do Git):** `local/sagat_texture/sagat_roupa1.png`, `sagat_roupa2.png` e `sagat_roupa3.png`, o "Salvar PNG" composto do Model View (256×256, 16 cores; cada texel com a paleta do polígono que o cobre).
- **Comandos** (`cd PlusAlphaProject`):

```
python tools/ex2_texture_recipe.py import sagat [pasta]     # PNGs -> tools/sagat_texture_edits.json (padrão: local/sagat_texture)
python tools/ex2_texture_recipe.py check sagat              # confere o JSON contra o disco do EX2, a malha e o cabeçalho
python tools/ex2_texture_recipe.py header sagat             # gera extra_mods/extra_characters/sagat/sagat_texture_recipe.h
python tools/ex2_texture_recipe.py preview sagat <pasta>    # PNGs da textura final e comparação com os de entrada (pasta fora do Git)
```

- **O que é substituído:** os 21304 texels cobertos por polígonos da malha convertida (mesma rasterização do Model View: o primeiro polígono que cobre o texel decide a paleta) e as paletas 0 a 4 de cada roupa (as que o modelo usa). Cada cor do PNG é arredondada para 5 bits (`round(v * 31 / 255)`, como o Model View faz ao importar); preto opaco vira `0x0421` (`0x0000` é transparente); o bit STP é o da entrada original do índice. Cada cor vai para o índice onde mais texels já a tinham (menos texels no JSON); as entradas de paleta que nenhuma cor usa ficam como no EX2. Mais de 16 cores numa paleta: `import` para com erro claro, sem quantizar. Texels de borda cobertos por polígonos de duas paletas recebem a mesma cor nas duas quando o índice está livre na segunda.
- **O que não é substituído:** os texels que nenhum polígono cobre (metade de baixo da página, sprites e efeitos do KAO do EX2, as marcas com X e um rosto e um torso alternativos no canto direito, que nenhum polígono da malha usa; as páginas do Ryu e da Sakura no α não têm troca de rosto, mas confira no jogo) e as paletas 5 a 15.
- **Formato** (`tools/sagat_texture_edits.json`, 142 KB, um trecho por linha): `{"formato", "ex2_id", "slot", "pagina_crc32", "roupas": [3 × {"paletas_crc32", "paletas": {"n": [16 cores BGR555]}, "resultado": {CRCs após aplicar}, "trechos": [[linha, x0, "um dígito hexa de índice por texel"], ...]}]}`. Os CRCs guardam a página e as paletas originais e o resultado.
- **Aplicação (Python, referência):** `tools/model_view2/ex2_texture.py`, chamado por `ex2_to_alpha.build` (`texture="auto"`; `texture=None` dá a conversão pura; `info["textura"]` = `aplicada`, `guarda` ou `None`). Vale para o par (EX2 `0x16`, slot `0x0C`). O Model View passa a mostrar a textura nova como padrão (o pacote leva `sagat_texture_edits.json` e `ex2_texture.py`).
- **Aplicação (C, jogo):** `extra_mods/extra_characters/ex2/ex2_texture.c` (`ex2_texture_apply`), chamado em `sagat_finish` logo depois de `ex2_build_pac`, só na primeira montagem de cada roupa, com os dados de `sagat_texture_recipe.h` (só números: CRCs, paletas novas, trechos e dígitos de índice; 159 KB). Guarda: só aplica se o CRC da página e o das paletas da TIM recém-montada baterem com os originais do EX2 e se o resultado bater com os CRCs gravados; senão a TIM fica intacta (textura do EX2).
- **Contadores:** `sagat.texture_applied` (uma vez por roupa montada) e `sagat.texture_guard_fail` (deve ficar em 0).
- **Testes:** `tools/tests/test_ex2_texture_recipe.py` (reimport reproduz as cores 5 bits dos PNGs em todo texel coberto, fora do modelo idêntico ao EX2, nenhuma paleta com mais de 16 cores, JSON estável, cabeçalho coerente) e a paridade C × Python em `test_ex2_fighter_parity.py` (a TIM das três roupas com a textura, byte a byte, e a recusa de uma TIM adulterada).
- **Dependentes:** o cabeçalho de textura não entra nas imagens de variantes nativas (`xc_variant_images.py` só lê as receitas de overlay), então `aot/gen_profile.py` não precisa ser refeito. A build precisa recompilar `sagat_model.c` e `ex2_texture.c` (código C do plugin).
- **Pendente:** build e teste no jogo (rostos, torso e as três roupas, contador `sagat.texture_applied`).

### Textura própria do Hayate e do Blanka (2026-12-25)

O dono repintou as três roupas dos dois. A ferramenta e a aplicação são as do Sagat, agora comuns (`<lutador>` = `sagat`, `hayate`, `blanka` ou, desde 2026-12-29, `kairi`, descrito em [KAIRI.md](KAIRI.md)):

```
python tools/ex2_texture_recipe.py import|check|header|preview <lutador>
```

- **PNGs (fora do Git):** `local/<lutador>_texture/<lutador>_roupa1.png` a `3.png`. O repositório guarda só `tools/<lutador>_texture_edits.json` e o cabeçalho gerado.
- **Paleta única:** cada PNG inteiro tem até 16 cores, então todas as paletas do modelo (0 a 14 no Hayate, menos a 11, da saia; 0 a 4 no Blanka) recebem as mesmas 16. As emendas entre partes com paletas diferentes saem iguais. O Sagat continua no modo por paleta, com os mesmos dados de antes.
- **Preto pintado com o índice transparente (Hayate):** 10 texels da roupa 2 eram opacos no EX2 e vieram transparentes no PNG. Entram como preto opaco (`0x0421`); sem isso seriam furos no corpo. (Os 64 que havia em cada roupa eram da saia, que não usa mais o PNG.)
- **Emenda na manga do Hayate:** 16 texels transparentes da paleta 6 também são cobertos por um polígono da paleta 7, onde o EX2 é opaco. O índice 0 da paleta 7 recebe a cor mais comum em volta, para não virar furo.
- **Peças montadas por código (Hayate):** o Model View 2 não desenha o rabo de cavalo nem a saia (por isso o buraco atrás da cabeça lá) e exporta o pedaço da textura delas com a paleta da pele. O rabo é refeito na importação (`alike`): os fios do EX2 com os marrons do cabelo pintado. A saia fica com a textura e a paleta 11 do EX2, que é só dela (`original`), por escolha do dono.
- **Margem:** os 2 texels em volta da área do modelo repetem a borda, para um filtro de textura não trazer cor de fora.
- **Rosto do choque do Blanka:** o EX2 tem um segundo rosto (olhos arregalados) fora da página, no `KAO_10.DP` + `0x8000`, que não aparece no Model View. O jogo o monta com o rosto pintado e troca só os olhos, pelo mapa de índices `rosto` do JSON (`blanka_effects_faces`).
- **Erro corrigido junto:** o rosto do lado 2 ia para a VRAM em x = 576 (página 9, a das faíscas de impacto) em vez de 640 (página 10, a do corpo). A faísca saía com a cara do Blanka e o lado 2 não arregalava os olhos. Os corpos ficam nas páginas 8 e 10.
- **Contadores:** `hayate.texture_applied`, `blanka.texture_applied` (uma vez por roupa montada); `*.texture_guard_fail` e `blanka.faces_missing` devem ficar em 0.
- **Testes:** `test_ex2_texture_recipe.py` (os três) e `test_ex2_pair_parity.py` (C × Python, byte a byte, e a recusa de uma página adulterada).

### Folha de golpes (2026-12-25)

A Command List da pausa mostra o título e os golpes do Sagat, com os comandos do port. Ver [FOLHA_DE_GOLPES.md](FOLHA_DE_GOLPES.md).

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
