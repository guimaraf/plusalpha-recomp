# Hayate no EX Plus Alpha

> **Concluído em 2026-12-25.** Golpes, links, supers, nível 3, dano e arremessos (chão e ar) aprovados no teste manual do usuário.

Segundo lutador importado do Street Fighter EX2 Plus (id `0x1E`). Entra no slot da **Hokuto normal** (`0x01`), segurando
Select, só no Versus offline e com o disco do EX2 do próprio jogador (mesmo recurso `ex2-disc` do Sagat). A Hokuto normal e
a Bloody Hokuto (`0x13`) não mudam.

O processo geral está em [IMPORTAR_LUTADOR_EX2.md](IMPORTAR_LUTADOR_EX2.md) e em
[ROTEIRO_PROXIMO_LUTADOR_EX2.md](ROTEIRO_PROXIMO_LUTADOR_EX2.md). Aqui fica só o que é dele.

## Golpes e comandos

A folha da pausa (Command List) mostra estes golpes; ao mudar um comando, atualize-a ([FOLHA_DE_GOLPES.md](FOLHA_DE_GOLPES.md)).

| Golpe | Comando | Barra |
|---|---|---|
| Guard Break | soco + chute | 50 |
| Enrakushishou | frente + HP (fora do alcance do arremesso) | |
| Kamaitachi | 236 + soco | |
| Oborozuki (continua segurando frente e apertando chute) | 236 + chute | |
| Hisen-Zan | 623 + soco | |
| Shiraha-Tenjin (contra-ataque) | 421 + soco | |
| Resshin-Kamaitachi | 236236 + soco | 50 |
| Raizan-Sho (socar botões rearma o acerto) | 236236 + chute | 50 |
| Tsumujikagero-Kyoku | 214214 + soco, no ar | 50 |
| Orochi-Fujin | 214214 + os três socos | 150 |
| Kagura-Houzan (arremesso aéreo) | MP ou HP no ar com direção, adversário no ar e perto | |

O Shiraha-Tenjin e o Orochi-Fujin atacam sozinhos no fim da espera mesmo sem pegar nada, como no EX2. A sequência longa do
Orochi-Fujin só sai quando ele pega um ataque.

## Kagura-Houzan (arremesso aéreo)

As condições são as do EX2 (`0x8002DAB4..0x8002DB44`): MP ou HP no ar com frente, trás, baixo ou diagonal; adversário no ar;
Hayate a mais de 256 unidades do chão; e o adversário à frente dele, a até cerca de 128 unidades do ponto de agarre
(`0x8015DE60`, alcance `0x120, 0x80, 0x80`).

Medido no jogo (2026-12-25, 22 acertos em 32 tentativas): pega com distância horizontal de cerca de 210 a 300 e alturas parecidas, do meio da
subida até logo depois do topo do pulo (quadros 14 a 32 de uns 45), nos dois lados, com os dois subindo quase juntos (até 6
quadros de atraso ou 12 de avanço do adversário). Sai o soco comum quando o adversário está no chão, quando o Hayate está em cima
dele (o adversário pulou 12 quadros depois), no fim da descida, sem direção ou só com cima.

## Cancelamentos

As regras são as do EX2; a janela e a marca de acerto são do motor. Aprovado no teste manual do usuário
(2026-12-25), junto com o dano do Orochi-Fujin.

| De | Para | Quando |
|---|---|---|
| normal | especial | até 6 quadros do começo do golpe, sem contar a pausa do acerto |
| normal | super | até 17 quadros (`0x11`), idem |
| especial | super | depois de acertar (ou ser defendido) e a partir do 11º quadro do especial |
| super | outro super | idem; nunca o mesmo super |
| Orochi-Fujin | nada | os acertos dele não têm a marca de cancelável (`0x4000` no registro), como no EX2 |

- No ar só existe o Tsumujikagero-Kyoku: é ele que cancela o Hisen-Zan (623 + soco) e a subida do Raizan-Sho.
- Um especial não apaga o meio 236 já feito: 236 + soco, 236 + chute emenda do Kamaitachi no Raizan-Sho.
- **Três supers seguidos** (Resshin-Kamaitachi, Raizan-Sho e, no alto, Tsumujikagero-Kyoku): saem como no EX2, medido nos dois jogos
  e aprovado pelo usuário em 2026-12-25. Pedem cerca de 125 de barra no começo (150 = cheia); com menos, saem só os dois primeiros. O
  soco do Kyoku vale a partir de uns 48 quadros depois do comando do Raizan-Sho. Depois do último golpe do Resshin o adversário voa
  longe, o Raizan-Sho passa no vazio e o Kyoku não sai, também como no EX2.
  Antes disso o usuário relatou que o terceiro não saía, com a barra cheia. Não foi reproduzido, e a causa não foi achada: no teste
  seguinte, sem mudança no código do combo, saiu em 3 de 4 tentativas (a outra perdeu o "baixo" do comando). Se voltar, grave a
  tentativa quadro a quadro e veja se o Raizan-Sho marcou acerto (`+0x70 & 0x4000`) e até onde o comando foi lido (`+0x1360`).

## Dano do Orochi-Fujin

Decisão do usuário (2026-12-25): no máximo 65% da vida cheia (130 de 200). No EX2 a sequência que pega um ataque tirava até
173. O gancho `0x8015C5EC` (valor final do dano) reduz cada acerto dele a 3/4 e corta o que passar de 130 somados; a soma fica
em `+0x1478` do lutador e zera a cada comando.

## Arquivos

| Arquivo | Papel |
|---|---|
| `extra_mods/extra_characters/hayate/hayate_model.c` | esqueleto, espadas, rabo de cavalo, área de pacotes, calça e cabelo da Hokuto desligados |
| `hayate_moves.c`, `hayate_moves_recipe.h` | golpes (cabeçalho gerado por `tools/hayate_moves_recipe.py`) |
| `hayate_effects.c` | ondas do Kamaitachi e rastro das espadas |
| `hayate_voice.c` | banco de voz e falas do EX2 |
| `ex2/ex2_side.c` | o que o Sagat e o Hayate têm em comum em tempo de execução |
| `tools/ex2_translate.py`, `tools/hayate_moves_recipe.py` | tradução das rotinas do overlay do EX2 para o alpha |
| `tools/model_view2/ex2_extra_cloth.py` | saia e rabo de cavalo, que o EX2 desenha por código |
| `extra_mods/extra_characters/hayate/hayate_effects.c` (`hayate_effects_skirt`) | ordem de desenho da saia sobre a calça |
| `tools/xc_probe.py` | robô que entra no Versus, executa golpes, mede dano e tira fotos |

## O que ele tem de diferente do Sagat

- **Esqueleto próprio:** 21 ossos. Os 19 primeiros são os de todo o elenco; os ossos 19 e 20 são as espadas, filhas das mãos
  (7 e 11). O PAC leva a tabela de filhos, e o plugin a coloca na montagem do lutador (`0x80163DDC`).
- **Área de pacotes maior:** as duas constantes `0xF180`/`0xF1C0` da montagem crescem `0x2000` no lado dele.
- **Golpes traduzidos por ferramenta:** 17 rotinas saem do disco do EX2 por análise de tipos dos registradores, e um simulador
  compara cada uma com a original (chamadas, campos e objetos).
- **Escala de tempo:** o EX2 acelera e atrasa a animação por lutador (`+0x15C2`). O alpha não tem isso; as rotinas locais
  `steps`/`adv`/`integ` refazem a conta em `+0x1474`, `+0x1476` e `+0x1477`.
- **Efeitos desenhados pelo plugin:** ondas (efeito `0x1B` do EX2) e rastro (objeto `0x24`) usam a câmera do jogo
  (`0x801D19B4`), o GTE numa cópia do estado da CPU e a tabela de ordenação (`0x801D78F8`). A textura da onda ocupa a primeira
  célula da folha de projétil da Hokuto (seção 4 do PAC).
- **Colisão:** as tabelas de golpe do EX2 entram inteiras (`build_own_hits`). Todo o dano vem das animações; os efeitos são só
  imagem.

## Memória (lado 1; o lado 2 soma `0x49A00`)

| Faixa | Uso |
|---|---|
| `0x80045644..0x8004778C` | especiais da Hokuto, que ele não alcança: rotinas e tabelas dele |
| `0x8004778C` | vitória da Hokuto, viva |
| `0x8004AD00..0x8004BA00` | pacotes das ondas e do rastro (rotina do projétil dela) |
| `0x8004C000..0x8004E700` | rotinas dele |
| `0x8004E700..0x8004E800` | falas |

## Defeitos encontrados no jogo e corrigidos

1. **Corpo desmontado:** o runtime aceita um gancho por endereço para cada mod, e o Sagat já ocupava os mesmos endereços.
   `xc_site` (`extra_characters.c`) registra uma vez e distribui para os lutadores.
2. **Golpes recusados pela guarda:** duas animações do EX2 com o mesmo registro (`0x304` e `0x305`) dividem um id. A guarda
   passou a comparar com o número que o conversor grava; o teste de paridade confere.
3. **Arremesso sem fim e Orochi-Fujin caindo através do chão:** a escala de tempo era lida do adversário, que não tem o campo.
   Quem está agarrado (modo `0x1D`) anda uma vez por quadro.
4. **Supers que não cancelavam nada:** a decisão pedia ao motor o limite `0x11` do EX2, e o alpha só deixa um especial ou super
   virar super com `0xF` ou `0x63` (`0x8015D718`). A partir do modo `0x13` ela agora pede `0xF`. Além disso, todo comando zerava
   os contadores dos supers; no EX2 só o Resshin e o Raizan zeram, um o do outro.
5. **Comando perdido na passagem do chão para o ar:** a decisão pulava o combinador dos comandos de chão com ele no ar, e o do
   Tsumujikagero com ele no chão. O combinador tem de ver todos os quadros; o teste de chão ou ar vem depois, como no EX2.

## Diferenças em relação ao EX2

- O Orochi-Fujin tira no máximo 65% da vida (seção acima).
- Sem os raios do Guard Break e sem o corte de tela do Orochi-Fujin.
- O som `0x3B` do Kamaitachi não existe no alpha; toca o `0x0A`.
- As câmeras de arremesso são as do alpha.

## Verificação

```
python -m unittest tools.tests.test_hayate_moves_recipe tools.tests.test_ex2_pair_parity tools.tests.test_xc_variant_images
python tools/xc_probe.py --build-dir <build> --p1 01H --p2 0C --out <pasta> --moves --mosaic
```

As fotos do robô às vezes mostram um lutador sem uma perna ou ausente: a captura pega o quadro no meio do desenho, e acontece
também sem o mod. Olhe mais de uma foto antes de concluir.

## Saia por cima da calça (2026-12-25)

- **Defeito:** a calça furava a saia, mais visível no lado 2, e no lado 1 a escondia. A geometria estava certa: o PS1 ordena polígonos inteiros pela profundidade média, e os grandes da calça saíam na frente.
- **Correção:** logo depois do desenho da pelve (gancho `0x8010C3BC`, novo em `mod_instruction_sites`), os pacotes dos 8 quadriláteros da saia (paleta 11, só dela) andam 4 posições para perto na tabela de ordenação (32 unidades). Foi o menor valor limpo na simulação de 7 poses vistas dos dois lados; com o dobro, a saia já erra a ordem em algumas.
- **Contador:** `hayate.skirt_lost` deve ficar em 0 (pacote não encontrado na tabela).
- **Fica como estava:** a barra segue as coxas, sem a física de abas do EX2, e o avesso da saia não é desenhado.
