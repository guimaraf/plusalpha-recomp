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
- **Ordem:** primeiro mapear todas as animações do EX2 (nomes, como no [Model View](MODEL_VIEW.md) do α); depois importar.

## Etapas

| Etapa | O quê | Estado |
|---|---|---|
| 1 | Comparar as animações dos lutadores repetidos com as do α e herdar os nomes | feita (2026-12-16) |
| 2 | Gravar no EX2 as ações de todos os lutadores, para nomear as animações novas | em andamento: build do EX2 com o nosso psxrecomp |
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
