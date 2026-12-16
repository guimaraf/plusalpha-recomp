# Model View 2 (EX2 Plus)

Cópia do [Model View](MODEL_VIEW.md) adaptada para os lutadores de Street Fighter EX2 Plus. Lê o disco do próprio jogador (`PlusAlphaProject/disc-ex2/Street Fighter EX2 Plus (USA).bin`); nada do jogo é gravado no repositório. O Model View original não foi alterado.

## Abrir

Dê dois cliques em `PlusAlphaProject/tools/model_view2.bat` (abre no Ryu).

```
python tools/model_view2/model_view2.py --check       # decodifica os 30 lutadores e mostra um resumo
python tools/model_view2/model_view2.py --no-window   # só o servidor local
python -m unittest discover -s tools/tests -p test_model_view2.py
```

A comparação das animações com as do α e o processo de importação de lutadores estão em [Importar lutadores do EX2](IMPORTAR_LUTADOR_EX2.md) (`tools/model_view2/alpha_map.py`).

## Diferenças para o Model View

- Elenco: ids `00`–`1E`, sem o `1D` (Extra, em `PL2/P1DX.PAC`, com textura embutida ainda não decodificada). Os ids alternativos `12`, `13`, `14`, `1A`, `1B` e `1C` não têm nome no EXE e aparecem como "<lutador da textura> (alt.)".
- Sem Evil Sakura, "Usar estas cores no mod", "Exportar PAC", ações gravadas e "Magias e efeitos" (a paleta de efeitos do KAO não foi identificada). O seletor traz só as animações cruas.
- Predefinições continuam, em `PlusAlphaProject/local/model_view2/presets/` (fora do Git).
- Sem culling: no EX2 a ordem dos vértices não concorda com a normal (cerca de 50%), então os dois lados de cada polígono são desenhados. O Model View original usa culling.
- Pele das juntas: a parte 0 da malha cobre as juntas com polígonos cujos vértices seguem dois ossos; o visualizador os calcula a cada quadro.

## Formato dos dados (EXE `SLUS_011.05`, carga em `0x80130000`)

| O quê | Onde |
|---|---|
| Esqueleto (mesmo formato do alpha) | `0x801D6CA8` |
| Osso → parte | `0x801D6E3C`; no EX2 a parte é o valor **+ 2** |
| Nome do lutador | `0x801DC250` (vazio nos ids alternativos) |
| Arquivo de textura por id | `0x801D9548` (`PLTEX/KAO_xx.DP`; o id `12` usa `KAO_00`) |

- `PL/PxxX.PAC`: seção 3 = banco de animações do lutador (ids `0x300` em diante); seção 4 = malha.
- Malha: partes `u32 deslocamento de UV` + vértices de 12 bytes (`s16` x, y, z, nx, ny, nz) + polígonos (`0x34`/`0x3C` e `0x24`/`0x2C`); UVs numa área própria (12 bytes por polígono). A parte 0 (pele) traz blocos de dois anéis; o osso de cada anel é o deslocamento `A` ou `B` do bloco dividido por 216. A parte 1 (unidades) não é desenhada.
- Animações: registro de quadro com máscara de ossos; cada osso vem absoluto (4 bytes), igual ao quadro anterior (1 byte) ou em diferença (2 bytes, 5 bits por eixo).
- Textura: `KAO_xx.DP` (43520 bytes) com página 4 bpp 256×256 e três conjuntos de 16 paletas em `0xA000`, `0xA200` e `0xA400` (roupas 1, 2 e 3, chaves `3`, `9` e `10` do frontend).
- Comuns a todos: `PL2/BAS.PAC` seções 0, 1 e 2 (ids `0x000`, `0x100`, `0x200`): 27, 34 e 15 animações. O alpha tem 26, 34 e 15; as 70 animações em comum são idênticas e o EX2 acrescenta a `0x01A`.

### Mãos

O osso 7 (mão esquerda) tem a parte 7 e o 11 tem a parte 12; as partes 8 e 9, e 13 e 14, são as outras mãos (24, 28 e 25 polígonos). Logo a base dos valores 1 a 3 é 6 e 11 (no alpha, 4 e 9): `HANDS = [[7, 6], [11, 11]]` em `web/view3d.js`. Os valores de mão dos 30 lutadores só vão de 0 a 3.

### Limites conhecidos

- **Peças de golpe** ficam escondidas; a opção "Peças de golpe" as mostra numa posição aproximada, porque é o código do lutador que as posiciona no jogo:
  - Skullomania, ossos 19 e 20: um disco de 312 de largura e uma coluna de 291 de altura (efeitos);
  - Shadow, osso 19: a espada (382 de comprimento). A versão alt. não tem esse osso, e a parte fica sem uso;
  - Vega, osso 20: a cabeça sem máscara (mesma caixa da cabeça); osso 21: a máscara na mão. O osso 19 dele é a garra, que continua visível.
  
  Os ossos 19 e 20 do Skullomania e do Shadow não aparecem na árvore de filhos do jogo; ficam presos ao quadril (osso 12). O osso 20 do Shadow aponta para uma parte inexistente (sem malha). A escolha do Vega é por medida e pela conferência visual do usuário (2026-12-16), não pelo código do jogo.
- **Peças montadas pelo código do lutador** (`tools/model_view2/ex2_cloth.py`): algumas partes da malha têm só 4 bytes e guardam, na área de UV, moldes de pacotes da GPU que o overlay do lutador (`OVL/PLxx_1.OVL`, carregado em `0x8002C000`) preenche a cada quadro. O Model View 2 monta duas delas na posição de repouso, com as tabelas do próprio overlay, e as desenha junto com a pele das juntas (cada vértice num osso):
  - **calça da Hokuto** (parte 26, 30 quadriláteros, paleta 7): anéis de 6 pontos no tornozelo (ossos 14 e 17), no joelho (13 e 16) e no quadril, este preso à pelve (osso 12) pelas tabelas `0x8002D900` e `0x8002D930`; virilha pela média dos pontos 12 e 23 e pontos intermediários a 85% (`0x800345AC`, `0x80034398`); ligação dos pontos pela tabela `0x8002D978`. As coxas dela (partes 16 e 19) não têm malha;
  - **nuca do Vega** (parte 25, pacotes 0 a 11, paleta 2): o anel de baixo (`0x8002DA64`) fica na cabeça (osso 3) e fecha a borda aberta da nuca; o anel de cima e a ponta (`0x8002DC54`) ficam, no jogo, no referencial da corrente do cabelo, e aqui foram postos no da cabeça (aproximação). Os pacotes 12 a 15 (fitas do rabo) são desenhados na tela e não entram.
  
  As partes 25 (leque nas mãos) e 27 (anéis girando) da Hokuto são efeitos de golpe e não são desenhadas. Outros lutadores também têm peças desse tipo (Kairi, Nanase, Sharon, Skullomania, Jack, Guile, Garuda, Chun-Li, Hayate), cada um com código próprio no overlay; ainda não são desenhadas.
- Como no alpha, ossos de 19 em diante ficam na posição de repouso.
