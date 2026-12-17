# extra_mods

Plugins C do port que mexem no jogo por ganchos de instrução (`mod_instruction_sites` em `game.toml`),
organizados por mod e por personagem. Os recipes gerados (`*_recipe.h`) ficam ao lado do código que os usa.

## Mapa

```
extra_mods/
  random_stages/random_stages.c        plugin explusalpha.random-stages
  extra_characters/                    plugin explusalpha.extra-characters
    extra_characters.c / .h            núcleo: seleção (Select + confirmar), variante por lado, despacho dos passos
                                       de carga (PAC e overlay), reset na ativação e o único PSX_MOD_CONSTRUCTOR;
                                       o .h é a interface interna compartilhada
    ex2/ex2_fighter.c / .h             conversor de um lutador do EX2 em PAC do alpha (usado pelo Sagat)
    sagat/                             sagat_model.c (PAC, esqueleto, pele, animações), sagat_moves.c (arremessos,
                                       especiais, supers, esfera de choque), sagat_voice.c (voz), sagat.h (interno)
                                       e as receitas sagat_*_recipe.h + sagat_ball_shock.h
    evil_sakura/                       evil_sakura.c e evil_sakura_recipe.h
    fighter_names/                     fighter_names.c e fighter_names_recipe.h (nomes da HUD de luta)
```

Os `*_recipe.h` são gerados e conferidos por `tools/*_recipe.py` (o destino padrão de `header` já aponta para estas pastas).

## Como adicionar um personagem novo

1. Crie `extra_characters/<lutador>/` com `<lutador>.c` (e `.h` interno e receitas, se precisar). O que fica num só
   arquivo continua `static`; o que cruza arquivos leva o prefixo do personagem e vai declarado no `.h`.
2. Funções de entrada: um `void <lutador>_register(const char* id)` (registra os ganchos com
   `psx_mod_register_instruction_plugin`), um `<lutador>_reset()` (zera o estado na ativação do plugin) e as funções
   que o núcleo chama nos passos de carga (por exemplo `<lutador>_apply_pac(side)` e `<lutador>_apply_overlay(side)`).
3. Declare essas entradas em `extra_characters/extra_characters.h` e acrescente a variante ao `enum` (`XC_NONE`,
   `XC_EVIL_SAKURA`, `XC_SAGAT`, ...).
4. No núcleo (`extra_characters.c`): devolva a variante em `xc_variant_of`/`xc_id_of`, chame o `reset` em
   `evil_sakura_activate`, despache os passos em `xc_pac` e `evil_sakura_overlay`, e chame o `register` no
   `PSX_MOD_CONSTRUCTOR`. A ordem dos registros é a ordem em que os ganchos disparam; acrescente no fim.
5. Liste o `.c` novo em `target_sources` do `PlusAlphaProject/CMakeLists.txt` e os endereços novos em
   `mod_instruction_sites` de `game.toml` (o código gerado precisa ser regenerado).
6. Use includes relativos com aspas (`#include "../extra_characters.h"`); nenhum include dir novo é necessário.
