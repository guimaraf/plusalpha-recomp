# Rosto e nome dos lutadores extras na seleção do Versus

Com **Select** segurado na célula de um lutador extra, o painel do lado mostra o rosto e o nome dele (E.SAKURA, SAGAT, HAYATE, BLANKA, KAIRI X2), além da moldura amarela. Depois da confirmação eles continuam até a tela de carregamento. A célula da grade continua com o rosto do lutador original. Faz parte do mod **Extra Characters** e só existe no Versus offline.

## Trocar um rosto

```
cd PlusAlphaProject
python tools/select_faces_recipe.py export ../docs/textures/selecao   # PNGs 48x30 para editar (não sobrescreve)
python tools/select_faces_recipe.py import ../docs/textures/selecao   # guarda só os pixels que mudaram
python tools/select_faces_recipe.py header                            # regenera select_faces_recipe.h; depois, recompilar
python tools/select_faces_recipe.py check
```

- O PNG tem **48x30 pixels**, sem transparência, mas o quadro aparece na tela como **30x30**: o jogo desenha 512 pixels de largura em 4:3, e cada pixel fica com 62,5% da largura. Por isso o rosto certo parece **esticado na horizontal** no arquivo. Recorte a arte num quadrado e só então redimensione para 48x30, sem manter a proporção. Uma arte que parece normal em 48x30 sai espremida no jogo.
- O rosto olha para a **esquerda**; o jogo espelha o do lado 1.
- Não há limite de cores além dos 15 bits do PS1 (32 tons por canal).
- Os PNGs exportados levam arte dos jogos: **não os inclua em commit** (`docs/textures/` fica dentro da pasta do projeto e o Git não a ignora). `tools/select_faces_edits.json` guarda só as diferenças em relação à base.

## Como funciona

O painel de cada lado é refeito a cada quadro por `0x8017A79C` (`s2` = painel, `s6` = lado):

| Pacote (POLY_FT4 de 40 bytes, um por buffer) | Montado em | Onde | Gancho do plugin |
|---|---|---|---|
| Rosto, 48x30, atlas de 4 bits | `0x8017AD40` | painel `+0x74` | `0x8017AC60` (o mesmo da cor do cursor) |
| Nome, 100x20 (Skullomania 152), atlas (704,256) de 4 bits | `0x8017AFE0` | painel `+0x24` | `0x8017ACDC` |

`extra_mods/extra_characters/select_faces/select_faces.c` envia a arte à VRAM e troca página de textura, u/v e, no nome, a largura. O jogo só escreve a página de textura ao montar a tela; por isso o plugin a devolve quando o lado volta a um lutador comum.

- **VRAM:** um canto de 64x48 por lado, que a seleção não lê: `(832,464)`, logo abaixo do atlas da HUD, e `(960,464)`, na seção 7 de `TEX/EFFT.PAC`, reenviada antes de cada luta. Rosto em 15 bits (sem paleta), 50x30 com uma coluna de folga de cada lado; nome em 4 bits, 17 linhas, com a paleta da fonte.
- **Nomes:** montados na hora com as letras da fonte da própria tela, lida de `SEL2/CS_SEL.TIM` no disco do jogador. A receita guarda só a posição de cada letra, linha a linha. As que a fonte não tem (`Q V W X`) são desenho do dono do projeto e vão inteiras na receita (`DRAWN`, `sf_art_*`). Largura máxima de 128 pixels.
- **Base dos rostos:** a miniatura 36x36 de `SEL2/SELFACE.TIM` do disco do EX2 (Sagat, Hayate, Blanka, Kairi; o do Kairi ainda é essa miniatura, sem arte do dono) e a Sakura de `SEL2/BO_DEC.TIM`, escurecida, para a Evil Sakura. Python e C fazem a mesma conta, inteira.
- **Envio:** quando o lado passa a mostrar outra variante, quando a tela volta a ser montada e depois de carregar um savestate.
- **Contadores:** `faces.sent`, `faces.names_sent`, `faces.failed` (deve ficar ausente). Se um arquivo não puder ser lido, a parte correspondente fica com a arte original.

## Lutador novo: passo a passo

Pré-requisito: o lutador já tem a sua variante em `extra_characters.h` (`XC_*`) e em `xc_variant_of`/`xc_id_of` de `extra_characters.c`. O índice do rosto é a posição no `enum`, então a ordem de `FIGHTERS` tem que ser a mesma (um teste confere).

**1. Cadastrar em `tools/select_faces_recipe.py`**

| Tabela | O que pôr |
|---|---|
| `FIGHTERS` | a chave do lutador, no fim, na ordem do `enum` |
| `EX2_CELLS` | `(coluna, linha)` dele na grade abaixo, contando do zero |
| `NAMES` | o nome, letra por letra; o número é o ajuste em pixels da distância para a letra anterior |
| `GLYPHS` | só se faltar uma letra (passo 2) |

Grade das miniaturas do EX2 (`SEL2/SELFACE.TIM`):

| Linha | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| 0 | Kairi | Hokuto | Nanase | D. Dark | Pullum | Sharon |
| 1 | Skullomania | Shadow Geist | Jack | Guile | Dhalsim | Garuda |
| 2 | Ryu | Ken | Chun-Li | Zangief | Blanka | Vega |
| 3 | M. Bison | Sagat | Darun | Vulcano | Area | Hayate |

Um lutador que não venha do EX2 precisa de um ramo próprio em `base_face` e em `sf_base`, como o da Evil Sakura.

**2. Letras do nome**

- Já cadastradas da fonte (`GLYPHS`): `A B C E G H I K L N O R S T U Y` e o ponto.
- Já cadastradas como desenho (`DRAWN`): `Q V W X`, que a fonte não tem.
- Existem na fonte e podem ser somadas a `GLYPHS`: `D F J M P Z` e o hífen, tiradas dos nomes do jogo (`DARUN`, `ZANGIEF`, `C.JACK`, `M.BISON`, `PULLUM`...). Informe a célula `(u, v)` do nome e as colunas aproximadas de corte; a ferramenta acha a costura exata. Prefira letras na ponta de um nome, que têm um lado já livre, e olhe o `preview`: um corte errado traz um pedaço da letra vizinha.
- Os nomes dos lutadores da Arika que faltam do EX2 (NANASE, SHARON, VULCANO, AREA, S.GEIST) já podem ser escritos sem letra nova.
- Letra desenhada nova: 16 linhas de texto em `DRAWN`, até 24 colunas, com `#` no miolo e `+` ou `-` para suavizar a borda. Sem sombra, que é calculada na hora. A fonte tem traço vertical de 5 a 6 pixels, letras de 15 a 17 (W com 22) e inclinação de 3 pixels do pé ao topo.
- Largura máxima: 128 pixels, de 7 a 8 letras. Nome maior: abreviar, como em `E.SAKURA`.

**3. Rosto**

1. `export` para uma pasta nova dentro de `docs/textures/selecao/`: sai `rosto_<lutador>_48x30.png`.
2. O dono do projeto faz a arte num **quadrado**, olhando para a esquerda, com o fundo verde-azulado dos rostos do jogo (por volta de RGB 0, 130, 132), e a redimensiona para **48x30 sem manter a proporção**.
3. Salvar com o nome exportado e rodar `import` na pasta. Sem o PNG de um lutador, o rosto dele fica como está. A importação recusa outro tamanho e qualquer transparência, mesmo mínima nas bordas (sobra comum do redimensionamento): salve sem canal alfa.

**4. Gerar e compilar**

```
python tools/select_faces_recipe.py preview ../.tmp/claude/nomes.png   # olhar o espaçamento das letras
python tools/select_faces_recipe.py header
python tools/select_faces_recipe.py check
python -m unittest tools.tests.test_select_faces_recipe
python tools/auto_session.py build --reuse-build <build-auto-em-uso>
```

**5. Conferir no jogo**

- Os dois lados: rosto espelhado no lado 1, nome centralizado, moldura amarela.
- Soltar Select: volta o lutador da célula. Confirmar: rosto e nome ficam até o carregamento.
- Luta, revanche e volta por CHARACTER CHANGE: os nomes da HUD continuam certos.
- `faces.failed` ausente nos contadores.
- Teste manual do dono do projeto antes do commit.
