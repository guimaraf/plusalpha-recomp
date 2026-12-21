# Extra Skins (texturas de roupa pintadas)

Mod **Extra Skins** do próprio port (pacote `explusalpha.extra-skins`, aba de mods do launcher, grupo "Extra Skins", onde cada skin tem a própria caixa de ligar e desligar; o plugin interno continua `explusalpha.costumes`). Vem desligado por padrão. Cada feature troca a **textura de uma roupa** de um lutador por uma textura pintada pelo dono do projeto. A primeira é **C. Jack Skin 3: Seu Madruga** (`cjack-seu-madruga`): substitui a terceira roupa do C. Jack (id `0x08`, `PL/P08.PAC`).

Vale em todos os modos **offline** (Arcade, Versus, Survival etc.). Nas partidas **online** o framework limpa o plano de mods e fica a roupa original. O modelo, as animações e as outras duas roupas não mudam.

## Como funciona

- **Receita** (`tools/costume_texture_recipe.py`): lê o PNG (modo "P", 256×256, no máximo 16 cores, sem transparência) e o `PL/P08.PAC` do disco do jogador. A **página inteira** (65536 índices de 4 bits) é substituída pelos índices do PNG, e a paleta do PNG (BGR555, conversão 8→5 bits igual à do Model View, sem bit STP) é gravada em **todas as paletas que a malha usa** (calculadas pelos polígonos texturizados do PAC; no C. Jack, as paletas 0 a 5). As demais paletas ficam intactas. Cor que viraria `0x0000` (transparente no PS1) é recusada.
- **Dados** (`tools/costume_textures/cjack_costume3.json`): a página nova (256 fileiras de 256 dígitos hex), as cores, as paletas alvo, os CRC32 da página e das 512 bytes de paletas **antes e depois** e o sha256 do PNG de origem. O PNG fica **fora do Git** (hoje em `.reference/c.jack/`, pasta ignorada).
- **Cabeçalho gerado** (`extra_mods/costume_textures/costume_textures_recipe.h`): os mesmos dados em C. Não edite à mão.
- **Plugin** (`extra_mods/costume_textures/costume_textures.c`, id `explusalpha.costumes`): usa os dois ganchos "primeira instrução depois da leitura do PAC" (`0x8018E4F0`, lado 1, e `0x8018E5D0`, lado 2; palavra `0x3C03801D`), os mesmos do Extra Characters. O runtime aceita plugins diferentes no mesmo endereço. Nesse instante o PAC inteiro está na RAM (`0x8004E800` no lado 1, `0x80098200` no lado 2). O plugin lê o offset da seção 10 na tabela do PAC, confere os limites, copia a TIM para um buffer, chama `costume_texture_apply` e grava de volta só as palavras que mudaram. Não guarda estado entre chamadas.
- **Aplicação** (`costume_texture.c`, C puro): confere o cabeçalho da TIM (4 bpp com paleta, imagem 64×256 halfwords) e o CRC da página e das paletas originais; aplica; confere o CRC depois; se algo falhar, restaura e recusa.

## Guarda

A guarda por CRC identifica a página; o plugin não depende do id do lutador para aplicar. Resultados de `costume_texture_apply`: aplicada (`1`), já aplicada (`2`, os CRCs "depois" já batem: nada é tocado, por isso é idempotente), guarda (`0`, TIM válida mas não é a original esperada: nada é tocado) e inválida (`-1`, cabeçalho de TIM inesperado). Contadores do plugin: `costumes.cjack3_applied`, `costumes.cjack3_already` e `costumes.cjack3_guard` (este só quando o lutador do lado, em `0x801D4EA0 + lado*0x1528 + 2`, é `0x08`).

## Comandos

Em `PlusAlphaProject/`:

```
python tools/costume_texture_recipe.py import ../.reference/c.jack/CJack_SeuMadruga_Suave_16cores.png   grava o JSON
python tools/costume_texture_recipe.py check                  confere o JSON contra o disco, a malha e o cabeçalho gerado
python tools/costume_texture_recipe.py header                 regenera extra_mods/costume_textures/costume_textures_recipe.h
python tools/costume_texture_recipe.py preview <pasta>        PNG final composto + comparação com o PNG de origem (pasta fora do Git)
python -m unittest tools.tests.test_costume_texture_recipe    testes (paridade C x Python com gcc e disco; pulam sem eles)
```

## Quem faz as skins (decisão do usuário, 2026-12-20)

Só entram skins preparadas pelo dono do projeto. Não haverá importação de skins pelo jogador nem um sistema para trocar skin com facilidade. O usuário entrega o PNG já pronto (16 cores, 4 bits, conferido no Model View); o agente faz a adaptação abaixo. Ideia registrada para depois: a roupa 3 do Skullomania repete a roupa 1 e pode virar uma skin de homenagem (ver [`docs/PROXIMA_RELEASE.md`](../../docs/PROXIMA_RELEASE.md)).

## Trocar a textura ou adicionar outra roupa

- **Trocar a pintura**: refaça o PNG (mesmo formato), rode `import`, `check` e `header`, e recompile o jogo (o cabeçalho entra no executável).
- **Outra roupa ou outro lutador**: acrescente uma entrada em `ENTRIES` (`tools/costume_texture_recipe.py`: nome, id do lutador, `PL/Pxx.PAC`, roupa 1 a 3, JSON e PNG), em `k_swaps` (`costume_textures.c`), uma feature no `manifest.toml` e os contadores. O cabeçalho gerado cobre todas as entradas com JSON.

## Limites

- Vale só offline; online fica a roupa original.
- A página inteira é trocada, inclusive a metade de baixo (sprites e marcas que a malha não cobre): o que estiver no PNG é o que o jogo usa ali. As paletas que a malha não usa não são tocadas.
- O `P08.PAC` (310236 bytes) é maior que a distância entre as bases dos dois lados (`0x49A00`); o plugin usa um limite próprio de sanidade (`0x60000`) em vez dessa distância.
- Depende do disco original do jogo (CRCs da página e das paletas): outra versão do PAC cai na guarda e fica sem a troca.
- Só o teste manual no jogo confirma o visual; a verificação feita aqui é por CRC, paridade C x Python e pré-visualização (0 texels diferentes do PNG depois dos 5 bits).
