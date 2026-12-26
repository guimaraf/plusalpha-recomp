# Rosto e nome dos lutadores extras na seleção do Versus

Com **Select** segurado na célula de um lutador extra, o painel do lado mostra o rosto e o nome dele (E.SAKURA, SAGAT, HAYATE, BLANKA), além da moldura amarela. Depois da confirmação eles continuam até a tela de carregamento. A célula da grade continua com o rosto do lutador original. Faz parte do mod **Extra Characters** e só existe no Versus offline.

## Trocar um rosto

```
cd PlusAlphaProject
python tools/select_faces_recipe.py export ../docs/textures/selecao   # PNGs 48x30 para editar (não sobrescreve)
python tools/select_faces_recipe.py import ../docs/textures/selecao   # guarda só os pixels que mudaram
python tools/select_faces_recipe.py header                            # regenera select_faces_recipe.h; depois, recompilar
python tools/select_faces_recipe.py check
```

- O PNG tem **48x30 pixels**, sem transparência. A tela tem 512 pixels de largura, então o rosto aparece **quadrado**: desenhe num quadrado e reduza para 48x30.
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
- **Nomes:** montados na hora com as letras da fonte da própria tela, lida de `SEL2/CS_SEL.TIM` no disco do jogador. A receita guarda só a posição de cada letra, linha a linha. Largura máxima de 128 pixels.
- **Base dos rostos:** a miniatura 36x36 de `SEL2/SELFACE.TIM` do disco do EX2 (Sagat, Hayate, Blanka) e a Sakura de `SEL2/BO_DEC.TIM`, escurecida, para a Evil Sakura. Python e C fazem a mesma conta, inteira.
- **Envio:** quando o lado passa a mostrar outra variante, quando a tela volta a ser montada e depois de carregar um savestate.
- **Contadores:** `faces.sent`, `faces.names_sent`, `faces.failed` (deve ficar ausente). Se um arquivo não puder ser lido, a parte correspondente fica com a arte original.

## Lutador novo

Some o lutador, na ordem de `XC_*`, em `FIGHTERS`, `NAMES` e `EX2_CELLS` de `tools/select_faces_recipe.py`; se faltar uma letra, em `GLYPHS`. Depois, `header` e `preview` para conferir o espaçamento.
