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
    ex2/ex2_fighter.c / .h             conversor de um lutador do EX2 em PAC do alpha (usado pelo Sagat, pelo Hayate, pelo Blanka e pelo Kairi)
    ex2/ex2_side.c / .h                o que os lutadores do EX2 têm em comum em tempo de execução (esqueleto, pele, animações, poses)
    sagat/                             sagat_model.c (PAC, esqueleto, pele, animações), sagat_moves.c (arremessos,
                                       especiais, supers, esfera de choque), sagat_voice.c (voz), sagat.h (interno)
                                       e as receitas sagat_*_recipe.h + sagat_ball_shock.h + sagat_damage.h
    hayate/                            hayate_model.c (PAC, esqueleto, espadas), hayate_moves.c + hayate_moves_recipe.h (golpes,
                                       teto do Orochi-Fujin), hayate_effects.c (ondas e rastro), hayate_voice.c (voz), hayate.h; docs/HAYATE.md
    blanka/                            blanka_model.c (PAC, esqueleto, taco desligado), blanka_moves.c + blanka_moves_recipe.h (golpes, dano e
                                       pausa de acerto), blanka_effects.c (raios e vítima do choque), blanka_voice.c (voz), blanka.h; docs/BLANKA.md
    kairi/                             Kairi do EX2, na célula do Kairi: kairi_model.c (modelo e folha de efeitos), kairi_moves.c (golpes),
                                       kairi_voice.c (voz e fala de vitória), kairi.h; docs/KAIRI.md
    evil_sakura/                       evil_sakura.c e evil_sakura_recipe.h; evil_sakura_growl.h e evil_sakura_growl_recipe.h (rosnado do Shakunetsu)
    fighter_names/                     fighter_names.c e fighter_names_recipe.h (nomes da HUD de luta)
    command_list/                      command_list.c e command_list_recipe.h (folha de golpes da pausa); docs/FOLHA_DE_GOLPES.md
  costume_textures/                    plugin explusalpha.costumes (pacote Extra Skins): troca a textura de uma roupa por um PNG pintado (hoje: C. Jack, roupa 3)
    costume_texture.c / .h             aplicação sobre a TIM (guarda de CRC, restauração, idempotente), C puro
    costume_textures.c                 plugin: ganchos de PAC dos dois lados; costume_textures_recipe.h é gerado (docs/COSTUME_TEXTURES.md)
  character_patches/                   pacote Character Patches: ajustes em lutadores do jogo, um plugin por lutador (explusalpha.patch.<lutador>)
    character_patches.c                a Pullum (Drill Purrus do chão e o super Kind Wind do EX2); pullum_patch_recipe.h e pullum_wind_recipe.h são gerados (docs/PATCHES.md)
    secret_speed.c                     Akuma, Shin Akuma e Evil Ryu: Shungoku-Satsu de nível 3 mais rápido e com 60% de dano; palavras em secret_speed_recipe.h
    chunli_patch.c                     Chun-Li: super Hazan Tenshokyaku do EX2 (precisa do disco do EX2) com o nível 3 Kikosho Goku e os especiais Tenshoukyaku e Kikoken; chunli_patch_recipe.h é gerado
    ex2_fighters.c                     golpes do EX2 em lutadores do jogo, um plugin cada: Guile (Super Sonic Boom e Sonic Boom Typhoon), Ryu (Shin Shoryuken) e C. Jack (Grand Slam Crusher e Home Run King); os <lutador>_patch_recipe.h são gerados
    ex2_patch.c / .h                   motor comum desses golpes: guardas, leitura do disco do EX2, escrita no overlay e no PAC, folha de golpes
  player_nameplates/                   placas de nome e placar do Versus (online e nomes offline, ex.: torneio)
    player_nameplates.cpp              provedor dos nomes e do placar para o runtime (psx_host_nameplates_register), lendo a RAM do jogo
    player_nameplates_text.h           texto das placas (UTF-8, limite de caracteres)
    versus_score_state.h               estado do placar do versus
```

As placas não são um plugin de ganchos: o desenho em SDL3 fica no runtime do psxrecomp (`host_nameplates.h`,
`host_overlay.c`), que é genérico; aqui fica só a parte própria deste jogo. Documentação em `docs/VERSUS_NAMEPLATES.md`
e `docs/VERSUS_SCORE.md`.

Os `*_recipe.h` são gerados e conferidos por `tools/*_recipe.py` (o destino padrão de `header` já aponta para estas pastas).

## Como adicionar um personagem novo

Roteiro completo para importar um lutador do EX2 (ordem do trabalho, genérico x próprio, lições do Sagat, do Hayate e do Blanka): `docs/ROTEIRO_PROXIMO_LUTADOR_EX2.md`. A conferência dos links (golpe em golpe, golpe em super,
super em super) é etapa obrigatória dele.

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
