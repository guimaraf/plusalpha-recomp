# Model View

Visualizador 3D dos lutadores, com animações e editor de paletas. Ele lê os modelos do disco do próprio jogador (`PlusAlphaProject/disc-a`) e não precisa do jogo aberto nem de compilação.

## Abrir

Dê dois cliques em `PlusAlphaProject/tools/model_view.bat`. A janela abre na Evil Sakura. O programa encerra sozinho cerca de dois minutos e meio depois que a janela é fechada.

Requisitos: Python 3 (o de `tools/python` ou o do sistema, sem pacotes extras) e Edge ou Chrome com WebGL 2.

```
python tools/model_view/model_view.py --check       # decodifica todos os lutadores e mostra um resumo
python tools/model_view/model_view.py --no-window   # só o servidor local, sem abrir janela
python -m unittest discover -s tools/tests -p test_model_view.py
```

## O que dá para fazer

- **Ver** os 26 lutadores e a Evil Sakura, nas três roupas, com giro, aproximação, modo arame e luz ligada ou desligada.
- **Animar:** todas as animações do lutador (`0x300` em diante) e as 75 comuns a todos (`0x000` a `0x20E`), com pausa, quadro a quadro e velocidade.
- **Editar paletas:** clique no modelo para achar a cor daquele ponto, ou escolha na lista. Uma cor tem R, G e B de 0 a 31, como no PS1. Com várias cores marcadas, ajuste matiz, saturação e brilho.
  - "Mudar junto as cores iguais desta roupa" evita emendas: a mesma cor de pele, por exemplo, se repete em várias paletas.
  - "Piscar a seleção no modelo" mostra onde a cor aparece. Um ponto cinza na amostra indica cor que não aparece no modelo.
  - "Comparar com a original" mostra os dois modelos lado a lado.
- **Magias e efeitos:** as paletas da seção 4, com prévia só na textura (a magia não é parte do modelo).
- **Predefinições:** salvam só as cores alteradas, por lutador.

## Para onde vão os arquivos

| Ação | Destino |
|---|---|
| Salvar predefinição | `PlusAlphaProject/local/model_view/presets/` (fora do Git) |
| Exportar PAC | `PlusAlphaProject/local/model_view/export/` (fora do Git; contém dados do jogo) |
| Usar estas cores no mod (só Evil Sakura) | `PlusAlphaProject/tools/evil_sakura_palette_edits.json` |

As cores da Evil Sakura entram no jogo assim:

```
cd PlusAlphaProject
python tools/evil_sakura_recipe.py check
python tools/evil_sakura_recipe.py header     # regenera evil_sakura_recipe.h
```

Depois, recompile. Sem o arquivo de cores, a receita gera o mesmo cabeçalho de antes. As cores da magia não passam por esse caminho: elas continuam em `FX_STOPS`, na receita. Para os outros lutadores ainda não há entrega no jogo; use a predefinição ou o PAC exportado.

## Formato dos dados

Levantado por leitura do executável (SLUS-00548) e conferido pela decodificação completa dos 26 `PL/Pxx.PAC`: nenhuma palavra sobra nas partes da malha, e a ordem dos vértices concorda com a normal gravada em 17.977 de 17.981 polígonos.

### Malha (seção 1 do PAC)

- Tabela de deslocamentos em palavras de 32 bits; a primeira entrada é também a quantidade de partes.
- Cada parte é uma sequência de grupos `u16 quantidade, u16 código`, terminada por `0xFFFFFFFF`. O código é o do polígono na GPU:

| Código | Polígono | Palavras |
|---|---|---|
| `0x20` / `0x28` | triângulo / quadrilátero de cor única | 9 / 11 |
| `0x24` / `0x2C` | idem, com textura | 11 / 13 |
| `0x30` / `0x38` | cor por vértice | 15 / 20 |
| `0x34` / `0x3C` | textura e normal por vértice | 15 / 19 |

- Ordem: página e CLUT (uma palavra) e UVs, ou as cores; vértices `s16 x, y, z, 0`; uma normal por polígono ou por vértice (4096 = 1). Os triângulos com textura guardam a última UV repetida.
- A paleta é `CLUT & 0x3F`. A página é a da roupa: seções 3, 9 e 10.

### Esqueleto (executável)

- `0x801B4230`: 12 bytes por lutador, com ponteiros para deslocamentos e filhos e a quantidade de ossos (19 a 23). O jogo multiplica os deslocamentos por 15/128 (`0x801641B8`).
- `0x801B4368`: osso → parte da malha (`0xFF` = sem malha).
- Os ossos de 19 em diante (cabelo, fitas, taco) têm física própria no jogo. Aqui ficam na posição de repouso.

### Animações (seção 0 do PAC e `STG2/SxxD.PAC`)

- O id é `banco << 8 | índice`. O banco 3 é do lutador; os bancos 0 a 2 são as seções 2 a 4 do PAC de cenário, iguais em todos os cenários (`0x80115450`).
- Registro: `u16 quadros, u16, u32 opções`; depois, por quadro, `u16 duração, u8 mãos, u8, u32 pose`; no fim, `0x08000000` (para), `0x08000001` (repete) ou `0x08000002` (salta para o id do par seguinte).
- Opções: bit 0 = há deslocamento do corpo antes da pose; bit 1 = interpola durante a duração (sem ele, cada pose dura um tick); bits 2 e 3 = escala do movimento na interpolação.
- Mãos: nibble alto para o osso 7, baixo para o 11. Zero mantém; 1 a 3 escolhem as partes 5 a 7 ou 10 a 12; de 4 em diante é o número da parte.
- Pose: posição (3 × `s16` big-endian no primeiro quadro; 3 × `s8` de diferença nos demais) e 19 ossos de 4 bytes. O primeiro byte guarda os bits altos: 3 de X, 3 de Y e 2 de Z. X e Y têm 11 bits (passo 2) e Z tem 10 (passo 4), com 4096 por volta.
- Rotação de cada osso: `Rz · Ry · Rx` (`0x8019E440`).

### Panos desenhados por código

A saia da Sakura (`0x80166170`) e a calça da Hokuto (`0x80165558`) não estão no PAC: o jogo as monta com física. O Model View as desenha com a medida, a paleta e a textura originais, mas paradas na posição de repouso.

## Limites

- Outras peças soltas com física, como as pontas da faixa da Sakura, não aparecem.
- Os Cycloids não usam textura: a cor vem do código do jogo, então não há paleta para editar. As cores deles na tela são só ilustrativas.
- A luz é aproximada. Desligue "Luz" para ver a cor exata da paleta.
- O programa mostra as animações, mas não as edita.
- O retoque de pixels da textura continua no fluxo do rosto, em [EVIL_SAKURA.md](EVIL_SAKURA.md).
