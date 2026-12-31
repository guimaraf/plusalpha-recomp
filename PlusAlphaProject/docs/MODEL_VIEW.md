# Model View

Visualizador 3D dos lutadores, com animações e editor de paletas. Ele lê os modelos do disco do próprio jogador (`PlusAlphaProject/disc-a`) e não precisa do jogo aberto nem de compilação. Sagat, Hayate e Blanka também precisam do disco do EX2 Plus (`PlusAlphaProject/disc-ex2`).

## Abrir

Dê dois cliques em `PlusAlphaProject/tools/model_view.bat`. A janela abre na Evil Sakura. O programa encerra sozinho cerca de dois minutos e meio depois que a janela é fechada.

Requisitos: Python 3 (o de `tools/python` ou o do sistema, sem pacotes extras) e Edge ou Chrome com WebGL 2.

```
python tools/model_view/model_view.py --check       # decodifica todos os lutadores e mostra um resumo
python tools/model_view/model_view.py --no-window   # só o servidor local, sem abrir janela
python -m unittest discover -s tools/tests -p test_model_view.py
```

## O que dá para fazer

- **Ver** os 26 lutadores, a Evil Sakura, o Sagat, o Hayate, o Blanka e o Kairi X2, nas três roupas, com giro, aproximação, modo arame e luz ligada ou desligada.
- **Ver as ações com nome:** o seletor "Ação" traz o que o lutador faz no jogo, gravado do próprio jogo:
  - grupos: Movimentos, Golpes normais, Golpes únicos, Especiais, Supers, Arremessos, Defesa e dano e Fim de round;
  - os especiais e supers usam o nome oficial da Command List do jogo ("Hado-Ken (forte)", "Shinku-Tatsumaki");
  - a ação toca como no jogo, animação por animação, com a posição do corpo gravada quadro a quadro: o pulo sobe, o Shoryu-Ken sai do chão, o arremesso leva o adversário;
  - "Deslocar" liga ou desliga esse movimento, e "Seguir" faz a câmera acompanhar o lutador;
  - as ações "Recebendo: ..." mostram o lado que apanha, defende ou é arremessado.
- **Animar:** todas as animações do lutador (`0x300` em diante) e as 75 comuns a todos (`0x000` a `0x20E`), com pausa, quadro a quadro e velocidade. Cada animação mostra o nome da primeira ação gravada em que aparece; quando uma ação usa várias, as seguintes ganham "parte 2", "parte 3".
- **Editar paletas:** clique no modelo para achar a cor daquele ponto, ou escolha na lista. Uma cor tem R, G e B de 0 a 31, como no PS1. Com várias cores marcadas, ajuste matiz, saturação e brilho.
  - "Mudar junto as cores iguais desta roupa" evita emendas: a mesma cor de pele, por exemplo, se repete em várias paletas.
  - "Piscar a seleção no modelo" mostra onde a cor aparece. Um ponto cinza na amostra indica cor que não aparece no modelo.
  - "Comparar com a original" mostra os dois modelos lado a lado.
- **Magias e efeitos:** as paletas da seção 4, com prévia só na textura (a magia não é parte do modelo).
- **Predefinições:** salvam só as cores alteradas, por lutador.

## Evil Sakura, Sagat, Hayate, Blanka e Kairi X2

Os cinco são variantes que o jogo escolhe com Select (mod Extra Characters), e o Model View os mostra como lutadores à parte.

- **Evil Sakura (`19E`):** o PAC da Sakura com a receita do mod. Os golpes novos aparecem nas ações: teletransporte (`Asyura-Senku`), Hadouken no ar (`Zankuu-Hado-Ken`), Shakunetsu Hadouken (63214 + soco) e os normais trocados (chute fraco `0x201`, chute médio `0x202`, chute forte `0x304` da Blair e soco fraco no ar `0x20B`). Os combos do mod ([LINKS.md](LINKS.md)) são duas ações: "LP, LK, Shouou-Ken" e "LP, LK, Shouou-Ken, Haru-Ichiban".
- **Lutadores do EX2 Plus:** convertidos na hora por `tools/model_view2/ex2_to_alpha.py`, o mesmo caminho do mod, com a textura repintada das três roupas. Malha, esqueleto e animações são deles; as animações comuns vêm do α. Sem o disco do EX2, eles não aparecem e o `--check` os mostra como "pulado". A primeira abertura de cada um leva alguns segundos (a conversão fica em cache).

| Lutador | Chave | Slot no α | O que tem de próprio aqui |
|---|---|---|---|
| Sagat | `0CS` | Ryu (`0x0C`) | |
| Hayate | `01H` | Hokuto (`0x01`) | as duas espadas (ossos 19 e 20), a saia, que segue as coxas, e o rabo de cavalo, parado em relação à cabeça |
| Blanka | `08B` | C. Jack (`0x08`) | sem o taco do C. Jack |
| Kairi X2 | `00K` | Kairi (`0x00`) | o mesmo esqueleto e os mesmos ids do Kairi do α, com o modelo, as texturas e as animações do EX2 |

- Os ids comuns que o lutador não tem (por exemplo, o andar do Ryu) são trocados por outros na hora, e a lista vai no dado do lutador como `redirects`, uma lista de pares `[pedido, tocado]`.
- Ações e golpes: só os que o lutador tem no α (`IMPORT_MOVES` em `moves.py`), com os nomes da Command List do EX2, mais o Guard Break. Os especiais do dono do slot não entram.
- O Sagat tem o "Tiger Storm (acertando)", com os chutes, a bola subindo nas mãos e o adversário preso a ela.
- O Hayate tem ações a mais para o que depende do adversário ou de continuação: "Oborozuki (com continuação)", "Shiraha-Tenjin (pegando um golpe)", "Orochi-Fujin (pegando um golpe)" e o arremesso aéreo Kagura-Houzan, em "Golpes únicos".
- O Kairi X2 tem o "Mouryo-Kasen (com continuação)" e o "Kyouja-Renbu (acertando)". A tela preta e os kanjis são do jogo e não aparecem aqui.
- "Exportar PAC" grava um PAC convertido por roupa editada (`P0C_sagat_roupa1.PAC` a `roupa3`; `P01_hayate_...`, `P08_blanka_...`), com as cores dessa roupa e as da magia; sem edição, grava só o da roupa 1. O mod não usa esse arquivo: a textura desses lutadores entra no jogo por [IMPORTAR_LUTADOR_EX2.md](IMPORTAR_LUTADOR_EX2.md).

### Acrescentar um lutador do EX2

1. `model_view.py`: uma linha em `IMPORTS` (chave, nome, id no EX2 e slot) e `CACHE_VERSION` + 1, para o pacote pedir nova importação.
2. `moves.py`: os golpes em `IMPORT_MOVES`; se preciso, os botões de arremesso em `IMPORT_THROWS` e as ações que a lista não descreve em `IMPORT_EXTRAS`. Nome com sufixo novo em português pede um molde em `web/i18n.js`.
3. `model_view_build.py`: o `<lutador>_texture_edits.json` em `PROGRAM` e o nome nos textos do LEIA-ME; os mesmos textos de disco em `web/i18n.js` e `setup.html`.
4. `test_model_view.py`: uma subclasse de `ImportedFighter`.
5. Grave as ações (seção [Gravar as ações](#gravar-as-ações)) numa build com o mod.

## Pacote portátil (ModelView Ex Plus)

Para passar a ferramenta a outra pessoa sem instalar nada. O nome que ela vê é **ModelView Ex Plus** (janela, telas, `.bat` e zip); dentro do repositório o programa continua se chamando Model View, com `tools/model_view.bat`.

Gerar (o Python do pacote é uma cópia enxuta de `tools/python`):

```
cd PlusAlphaProject
python tools/model_view_build.py          # pasta model_view_build/ModelView Ex Plus/ e model_view_build/ModelView-Ex-Plus-<data>.zip
```

`model_view_build/` é saída de build e fica fora do Git. O pacote leva o Python, só os módulos que o programa importa, a interface web e as ações gravadas (`local/model_view/clips`, só números e nomes de golpes). **Não leva nada do jogo** (sem PAC, EXE, texturas ou discos): o script confere que não há assinatura `PS-X EXE`, nem arquivo de disco ou arquivo grande fora do Python.

Como a pessoa usa:

1. Descompacta o zip e dá dois cliques em `ModelView Ex Plus.bat` (requer Windows com Edge ou Chrome).
2. Na primeira vez, a janela pede o disco do Street Fighter EX Plus Alpha (obrigatório) e o do EX2 Plus (opcional, para Sagat, Hayate, Blanka e Kairi X2). Cada campo aceita o caminho colado ou o botão "Procurar...", que abre o seletor nativo do Windows. O disco é aceito se o executável (`SLUS_005.48` no α, `SLUS_011.05` no EX2) tiver o SHA-256 conhecido (constantes `DISC_SPECS` em `model_view.py`), então qualquer dump `.bin`/`.cue` (2352 bytes por setor) do mesmo jogo serve.
3. A importação mostra o progresso por lutador ("Importando Ryu... 12/30") e termina num botão **Start**. Se um lutador falhar, aparece o erro e "Tentar de novo". Sem o disco do EX2, os três não entram na lista.
4. Nas próximas vezes abre direto na tela dos lutadores, lendo só o cache: os discos podem ter sido movidos. O botão "Discos..." (embaixo da lista) importa de novo ou acrescenta o EX2.

Onde ficam os dados, em `dados/` ao lado do `.bat`:

| Pasta | Conteúdo |
|---|---|
| `dados/config.json` | caminhos dos discos, SHA-256 conferidos, `version` do cache e `lang` (idioma) |
| `dados/cache/` | por lutador, `<chave>.json.gz` (o que `/api/char/<chave>` devolve, sem predefinições e ações) e `<chave>.pac.z` (PAC de partida da exportação; nos lutadores do EX2, os três PAC convertidos) |
| `dados/presets/`, `dados/export/` | predefinições e PAC exportados |

Decisões: o PAC de partida fica no cache (cerca de 10 MB no total) para que "Exportar PAC" funcione sem o disco; "Usar estas cores no mod" fica escondido, porque o pacote não tem mod. O cache tem versão (`CACHE_VERSION`): se o programa mudar o conteúdo do cache, ele pede nova importação. O pacote traz `LEIA-ME.txt` (pt) e `README.txt` (en). O pacote é detectado por `programa/portable.json` (ou `--portable`; `--data-dir` troca a pasta `dados`); `--no-window` sobe só o servidor.

## Idiomas

A interface fala **pt-BR e en**. A escolha é um seletor "PT-BR | EN": no topo da tela de discos (antes dos campos) e, na tela principal, no fim da lista de lutadores (junto do botão "Discos..." no pacote). Sem escolha salva, vale o idioma do navegador (`pt*` → pt; o resto → en). Onde fica salva: no pacote, `lang` em `dados/config.json` (também antes da importação); no repositório, `local/model_view/lang.json` (o localStorage não serve: a porta do servidor muda a cada abertura). A página troca de idioma sem recarregar. Rotas: `GET /api/lang` e `POST /api/lang {"lang": "pt"|"en"}`.

Tudo fica em `tools/model_view/web/i18n.js` (carregado também no node pelo teste):

- **Texto novo**: uma chave nos dois dicionários (`DICT.pt` e `DICT.en`). No HTML, `data-i18n="chave"` (texto) ou `data-i18n-title`, `data-i18n-aria-label`, `data-i18n-placeholder`; no JS, `t("chave", {variável})`. O que o código monta (listas, paletas, status) deve ser refeito no `relocalize()` de `app.js` (ou `repaint()` de `setup.js`). O teste `Languages` falha se os dicionários divergirem ou se uma chave usada não existir.
- **Erros do servidor**: lance `MVError(código, texto_pt, **variáveis)` em `model_view.py`; a resposta leva `{"error": texto_pt, "code": código, "vars": {...}}` e a página traduz pela chave `err.<código>` (o texto em pt segue como reserva). Mensagens de console e do `--check` ficam em pt.
- **Nomes das ações**: os JSON gravados (`record_moves.py`, `moves.py`) continuam em pt; a tradução é só na exibição, por `tAction({chave, grupo, nome})`: primeiro a chave estável (`parado`, `longe_LP`, `arremesso6_MP`, com `_p2` = "Hit by: ..."), depois os moldes do nome (" (fraco|médio|forte)" → light|medium|heavy, "(socos|chutes)", "Recebendo: X", "Golpe <comando>" → "Move ...", " · parte N" → " · part N"). Nome oficial em inglês (Tiger Shot, Zankuu-Hado-Ken) passa sem mudança; o que nenhum molde cobre aparece com o nome original, nunca vazio. O teste roda `i18n.js` no node sobre as gravações reais e exige que nenhum nome em en tenha palavras do português (fraco, médio, forte, Recebendo, Golpe, Vitória, Nocaute, Soco, Chute, pé, agachado, Arremesso, parte...).
- **Model View 2**: usa este mesmo `i18n.js` e acrescenta `model_view2/web/i18n2.js` (ver [MODEL_VIEW2.md](MODEL_VIEW2.md)). Mudar ou remover uma chave aqui afeta os dois; rode os dois testes.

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
python tools/evil_sakura_recipe.py header     # regenera extra_mods/extra_characters/evil_sakura/evil_sakura_recipe.h
```

Depois, recompile. Sem o arquivo de cores, a receita gera o mesmo cabeçalho de antes. As cores da magia não passam por esse caminho: elas continuam em `FX_STOPS`, na receita. Para os outros lutadores ainda não há entrega no jogo; use a predefinição ou o PAC exportado.

## Gravar as ações

As ações vêm de uma gravação feita no jogo, uma vez, por um robô:

```
cd PlusAlphaProject
python tools/model_view/record_moves.py --build-dir <build> --chars all
python tools/model_view/record_moves.py --build-dir <build> --chars "0C,19E"
python tools/model_view/record_moves.py --build-dir <build> --chars "19E,0CS,01H,08B,00K"
python tools/model_view/record_moves.py --build-dir <build> --chars 08B --only cmd16     # regrava só essa ação
```

No PowerShell, passe a lista **entre aspas**: sem elas, `07` vira `7`, `0D` vira `0` (sufixo decimal) e `19E` vira `19` (notação científica).

- Ele abre o jogo oculto no monitor 1, entra no Versus com o mesmo lutador dos dois lados e executa o plano de `tools/model_view/moves.py`.
- Usa só entrada de controle e savestates da sessão. O memory card é uma cópia, e os saves ficam intactos.
- Leva cerca de 4 minutos por lutador, e 2 horas para todos (`all` inclui os do EX2 se o disco existir). `19E` é a Evil Sakura, `0CS` o Sagat, `01H` o Hayate, `08B` o Blanka e `00K` o Kairi X2: entram no Versus com Select segurado na célula do dono do slot, mais X; o mod precisa estar ligado no build (a gravação confere o contador `<lutador>.selected`). O resultado vai para `PL<chave>.json`, e um lutador do EX2 nunca usa a gravação do dono do slot.
- O plano dos lutadores do EX2 é o comum do α mais os golpes de cada um (comandos da Command List do EX2: Tiger Cyclone é 236236 + chute no α, e o Ground Tiger Cannon não existe); o da Evil Sakura acrescenta o teletransporte, o Hadouken no ar e o Shakunetsu Hadouken (63214 + soco, três forças).
- O resultado fica em `PlusAlphaProject/local/model_view/clips/` (fora do Git), e o Model View o lê ao abrir o lutador.
- Comandos que o código do lutador testa mas que só repetem um golpe normal (no Ryu, "24 + chute" e "456 + soco") são descartados. A lista do que foi descartado fica no próprio arquivo.
- `--only` recebe as chaves das ações (campo `chave` do JSON), troca só elas na gravação existente e pula o fim de round.
- Especiais e supers partem de um estado com a barra cheia (as três, escritas na RAM), salvo só quando os dois lutadores voltaram à postura. Se o estado fosse salvo no meio de um golpe (lutador caído ou em dano), nenhum especial sairia daquela sessão. Se nenhum momento assim aparecer, o estado parte do começo da luta.
- Confira o que saiu: uma ação que não termina na postura foi cortada pela espera (`espera` em `moves.py`), e um nível 3 com a animação de outro super não saiu. Até 2026-12-28, o "Tiger Storm" gravado era o Tiger Cannon.
- Não grave com o PC ocupado (renderização de vídeo, por exemplo): o jogo fica lento e o robô desiste.
- Um golpe com nome que não mostra animação nova é repetido até 3 vezes antes de ir para os descartados. Os que ainda ficam de fora dependem de situação: contra-ataque (Ryusui), arremesso perto (Dance Wind, Flying Buster Drop, Shuki, Jigoku-Fusya) e adversário caído (Ryusei-Raku).
- Golpes cuja Command List pede o adversário perto, como o Vaulting Kick e o Spinning Pile Driver, são feitos depois de andar até encostar nele.
- Os clips crus, sem descarte, ficam junto das evidências da gravação (`relatorios/model_view/gravacao/<data>/PLxx_bruto.json`). Em falha, o traceback completo vai para a saída.
- A gravação lê o histórico de quadros da porta de debug com `read_frame_ram_range`, um comando do runtime que devolve vários quadros de uma vez.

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

### Lista de golpes (executável)

- `0x801B7CCC`: um ponteiro por lutador para a lista que a Command List mostra.
- Cada entrada tem 16 bytes:
  - o tipo: 0 especial, 1 super, 2 golpe único;
  - o comando, em códigos de ícone: `07` = 236, `09` = 623, `06` = 214, `08` = 421, `14` = 63214, `15` = 41236, `16` = giro, `0B` = 23, `0C`/`0D`/`0E`/`0F` = 4/6/8/2, `27` = segure, `13` = no ar, `05` = "+", `00` soco, `01` chute, `03` médio, `00 00 00` três socos;
  - o ponteiro do nome.

### Lutador em jogo (RAM)

- Lado 1 em `0x801D4EA0`; o lado 2 vem `0x1528` bytes depois.
- Posição em `+0x12`, `+0x16` e `+0x1A` (Y negativo é para cima), na mesma unidade do modelo. Rotação em torno do eixo vertical em `+0x4A` (4096 por volta).
- O jogo soma o deslocamento do corpo da animação (`root`) nessa posição a cada quadro; por isso a ação gravada usa só a posição, e a animação crua usa o `root` (medido em 2026-12-28 no Sagat, no Hayate, no Skullomania e no Garuda).
- Animação atual em `+0x1D6` (o id, banco × 256 + índice) e ticks desde o início dela em `+0x1DA`. A troca de animação é feita por `0x80115574`.

### Panos desenhados por código

A saia da Sakura (`0x80166170`) e a calça da Hokuto (`0x80165558`) não estão no PAC: o jogo as monta com física. O Model View as desenha com a medida, a paleta e a textura originais, mas paradas na posição de repouso.

## Limites

- Outras peças soltas com física, como as pontas da faixa da Sakura, não aparecem.
- O rabo de cavalo do Hayate fica na posição de repouso, sem balançar, e o rosto de choque do Blanka não aparece.
- Os Cycloids não usam textura: a cor vem do código do jogo, então não há paleta para editar. As cores deles na tela são só ilustrativas.
- A luz é aproximada. Desligue "Luz" para ver a cor exata da paleta.
- O programa mostra as animações, mas não as edita.
- Algumas animações nunca aparecem na gravação e ficam sem nome: as entradas antes da luta, poses que o jogo sorteia, golpes da CPU e situações que o robô não provoca (atordoado, contragolpes).
- A magia (a bola do Hado-Ken) e os efeitos não aparecem, só o corpo.
- O retoque de pixels da textura continua no fluxo do rosto, em [EVIL_SAKURA.md](EVIL_SAKURA.md).
