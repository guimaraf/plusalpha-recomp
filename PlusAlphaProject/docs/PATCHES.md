# Patches de personagens (Character Patches)

Ajustes de equilíbrio e golpes novos em lutadores do próprio jogo. No launcher há um item só, **Mods → Patches → Character Patches**, desligado de início: a descrição de cada lutador, uma caixa por lutador (todas vêm marcadas; a pessoa desmarca o que não quer) e **um** campo para o disco do EX2, que serve a todos. Lutador desmarcado fica original. Tudo só vale no **Versus offline**, nos dois lados. Arcade, os outros modos e as partidas online ficam com o lutador original.

| Lutador | O que muda | Situação |
|---|---|---|
| Pullum | Drill Purrus do chão (236 + chute) | aprovado no teste manual em 2026-12-28 |
| Chun-Li | super novo: Hazan Tenshokyaku (214214 + chute), do EX2 | aprovado no teste manual em 2026-12-29 |
| Chun-Li | especial novo: Tenshoukyaku (carrega baixo, cima + chute), da série Alpha | aprovado no teste manual em 2026-12-29 |
| Chun-Li | nível 3 novo: Kikosho Goku (236236 + 3 socos), do EX2 | aprovado no teste manual em 2026-12-29 |
| Chun-Li | especial novo: Kikoken (41236 + soco), da série Alpha | aprovado no teste manual em 2026-12-29 |
| Pullum | super aéreo novo: Kind Wind (no ar, 236236 + soco), do EX2 | aprovado no teste manual em 2026-12-29 |
| Guile | nível 3 novo: Sonic Boom Typhoon (carrega trás, 6 4 6 + 3 socos), do EX2 | aprovado no teste manual em 2026-12-29 |
| Guile | super novo: Super Sonic Boom (carrega trás, 6 4 6 + soco), do Arcade do EX2; o Opening Gambit passa para 236236 + soco | aprovado no teste manual em 2027-01-02 |
| Ryu | nível 3 novo: Shin Shoryuken (236236 + 3 socos), do EX2 | aprovado no teste manual em 2026-12-29 |
| C. Jack | super novo: Grand Slam Crusher (236236 + soco), do EX2 | aprovado no teste manual em 2026-12-29 |
| C. Jack | nível 3 novo: Home Run King (236236 + 3 socos), do EX2 | aprovado no teste manual em 2026-12-29 |
| Akuma, Shin Akuma e Evil Ryu | Shungoku-Satsu de nível 3 com o dobro da velocidade e 60% de dano | aprovado no teste manual em 2027-01-01 |
| Allen | nível 3 novo: Final Justice Fist (214214 + 3 socos, que podem ficar seguros), criado para o port | golpe aprovado no teste manual em 2027-01-02; faltam o som próprio e o nome definitivo |
| Zangief | golpe novo: Daikaku (soco médio + chute fraco), do Darun do EX2. Rebatia magia (trocado pelo parry) | aprovado no teste manual em 2027-01-01 |
| Zangief | Daikaku como parry: cada aperto defende um acerto de golpe ou de magia | aprovado no teste manual em 2027-01-01 |
| Zangief | super novo: Aerial Russian Slam (214214 + chute), dele no EX2. Agarrão antiaéreo | aprovado no teste manual em 2027-01-02 |

## Pullum: Drill Purrus

Pedido do usuário em 2026-12-28: o golpe era lento, não ligava com nenhum normal e dava punição fácil na defesa. Só ele muda. O Drill Purrus do ar e o resto dela são os originais.

**No teste manual do usuário (2026-12-28):** aprovado sem ajustes. A Pullum ficou mais agressiva e com mais controle no chão; antes ela dependia do alto, onde o pulo a deixava exposta.

### O que mudou

| Medida (quadros a 60 por segundo) | Original | Com o patch |
|---|---|---|
| Encosta | 17 | 10 |
| Acertos e dano (vida 200) | 1, de 24 | 2, de 15 + 8 |
| Vantagem acertando, fraco, médio e forte | +10, +5, +3 | +10, +5, +3 |
| Vantagem defendido, fraco | -25 | -2 |
| Vantagem defendido, médio | -25 | -7 |
| Vantagem defendido, forte | -25 | -13 |
| Agachado LK, MP ou MK, Drill | chega tarde e é defendido | combo, nas três forças |
| 236 + chute depois de encostar | nada | Res Arcana, com uma barra |

- O segundo acerto sai 7 quadros depois do primeiro, também na defesa.
- O atalho não apaga o comando completo (236236 + chute), que continua valendo.
- **Res Arcana defendido termina em -22.** Cancelar um Drill defendido gasta a barra e não deixa a Pullum segura.

### Por que o original era ruim

- A animação de partida (`0x335`, 16 quadros) toca inteira antes de o golpe existir. O adversário se solta do agachado LK no quadro 24 e o Drill chegava no 30; do agachado MP, no 30 contra o 31.
- Defendido, um ramo próprio (estado 4 do golpe, `0x800479F4`) joga a Pullum para cima sem recuo. Eram 39 quadros no ar e mais 9 do pouso (`0x33A`).
- O jogo esquece uma direção depois de cerca de 10 quadros. Por isso o segundo 236 + chute quase nunca virava 236236 + chute.

### Como foi feito

| Parte | Onde |
|---|---|
| Plugin (`explusalpha.patch.pullum`) | `extra_mods/character_patches/character_patches.c` |
| Receita, gerada por `tools/pullum_patch_recipe.py` | `extra_mods/character_patches/pullum_patch_recipe.h` |
| Pacote do launcher | `mods/preloaded/packages/explusalpha.versus.character-patches/` |
| Testes | `tools/tests/test_pullum_patch_recipe.py` e `test_pullum_patch.c` |

O plugin escreve uma vez por carga, no gancho `0x8018ED60`, logo depois da leitura do overlay. Antes confere os CRCs do PAC e as palavras originais; se algo não bate, não escreve nada e conta `patch.pullum_guard`. Quando aplica, conta `patch.pullum_applied`.

- **Partida:** ficam 9 dos 16 quadros (`KEEP`). Os deslocamentos do quadril pulados são somados no quadro seguinte. Os dois empurrões para a frente passam dos quadros 8 e 11 para o 4 e o 6.
- **Dois acertos:** as animações `0x336`, `0x337` e `0x338` são iguais, uma por força. As três forças passam a usar a `0x336`, e a `0x337` fica com o segundo acerto. A rotina `phase` troca de uma para a outra no primeiro contato e limpa as marcas de contato (`+0x70 & 0x18`), e o golpe segue perfurando.
- **Regra do motor:** um golpe só acerta de novo se o grupo do registro mudar (4 bits baixos do byte 4, conferidos em `0x80121AC4`). O registro 44, que estava livre, é a cópia do 43 no grupo 1.
- **Empurrão:** byte 3 dos registros, de `0x99` para `0x33`. Com o original, o segundo acerto afastava o adversário e o Res Arcana errava.
- **Recuperação por força:** tabela `0x80043368`, subida e gravidade do quique.
- **Atalho:** a rotina `allow` fica no lugar da permissão do 236 + chute no chão (`0x800458AC`).

As duas rotinas ficam na cauda zerada do arquivo do overlay (`0x80049E80`). O código roda nativo: `tools/xc_variant_images.py` gera as imagens `PULLUM_1` e `PULLUM_2`.

### Para ajustar

Os números ficam no começo de `tools/pullum_patch_recipe.py`: `KEEP` (partida), `BLOCKED` (recuperação por força), `LEVELS` (dano) e `PUSH_BACK` (empurrão). Depois de mudar:

```
python tools/pullum_patch_recipe.py header
python aot/gen_profile.py
python -m unittest tools.tests.test_pullum_patch_recipe tools.tests.test_xc_variant_images
```

Compile e meça de novo no jogo. Valores já medidos para `BLOCKED`:

| Subida, gravidade | Vantagem defendido |
|---|---|
| `0xC0`, `-0x28` | 0 |
| `0xD8`, `-0x28` | -1 |
| `0xE0`, `-0x28` | -2 |
| `0x100`, `-0x28` | -7 |
| `0x100`, `-0x24` | -9 |
| `0x180`, `-0x28` | -11 |
| `0x1A0`, `-0x26` | -13 |

## Frame data da Pullum (original)

Contra o Ryu, Pullum no lado 1. "Encosta" conta do começo do golpe. O dano varia até 3 pontos por acerto.

| Golpe | Encosta | Ativos | Total no vazio | Dano | Acertando | Defendido |
|---|---|---|---|---|---|---|
| LP | 3 | 5 | 14 | 5 | +2 | não medido |
| MP | 6 | 4 | 21 | 15 | +3 | +1 |
| HP | 8 | 11 | 34 | 24 | +3 | +1 |
| LK | 4 | 5 | 20 | 11 | -3 | não medido |
| MK | 5 | 7 | 26 | 15 | -3 | -5 |
| HK | 10 | 6 | 32 | 24 | +7 | +5 |
| 6 + MP | 22 | 11 | 57 | não medido | não medido | -8 |
| agachado LP | 4 | 6 | 13 | 5 | +4 | +2 |
| agachado MP | 5 | 7 | 17 | 15 | +6 | +4 |
| agachado HP | 7 | 5 | 33 | 24 | +3 | não medido |
| agachado LK | 4 | 6 | 16 | 11 | +1 | não medido |
| agachado MK | 5 | 7 | 20 | 15 | +3 | não medido |
| agachado HK | 9 | 6 | 37 | 24 | derruba | não medido |
| 623 + LK, MK, HK | 6 | 4 + 4 | 59, 63, 66 | 15 + 8 | derruba | -23, -30, -30 |
| 214 + LK, MK, HK | 21, 29 a 33, 35 | 6 | 44, 48, 52 | 24 | derruba | não medido, +12, +10 |
| Res Arcana | 52, com a pausa do super | 6 acertos | não medido | 53 | não medido | -22 |
| Praec Larum | 44, com a pausa do super | 6 acertos | 133 | 60 | não medido | não medido |

O pulo dela dura cerca de 37 quadros (o do Ryu, 40), mas anda menos: 208 contra 256 por quadro.

## Chun-Li: Hazan Tenshokyaku

Pedido do usuário em 2026-12-28: levar golpes do EX2 aos lutadores do jogo. Este é o primeiro. Do resto dela, só muda o último acerto do Kikosho (abaixo).

- **Comando:** 214214 + chute, no chão, com uma barra. As três forças são iguais, como no EX2.
- **Disco do EX2:** as animações e os golpes são lidos do disco do jogador (recurso `ex2-disc` do item Character Patches). Sem o disco, ela fica original.
- **Folha de golpes:** a lista da pausa ganha a linha do golpe, só no lado que o tem.
- **Falas:** as vozes dela foram regravadas no EX2. O golpe usa falas que ela já tem no jogo: a 10 no começo, a do clarão dos supers (7) e a 2 no último chute.

**Medido no jogo em 2026-12-28** (robô, contra o Ryu, a 130 de distância, vida 200):

| Medida | Valor |
|---|---|
| Trajeto no vazio, contra a gravação do EX2 | igual nos 127 quadros |
| Primeiro acerto | 49 quadros depois do comando, com a pausa do clarão |
| Acertos e dano | 6 em combo, 39 no total (56 com o nível de dano do EX2; reduzido em 30% a pedido do usuário em 2026-12-29) |
| Barra | de 150 para 100 no vazio |
| Defendido agachado | 1 contato, 2 de dano, -33 |

| De | Para | Sai? |
|---|---|---|
| MP, agachado LK, agachado MK | Hazan | sim |
| Senretsu | Hazan | sim, do segundo acerto até o fim; o que é feito durante o clarão do super não conta (igual ao EX2) |
| Hienshu | Hazan | sim; ela pode trocar de lado, e o comando inverte |
| Kikosho | Hazan | sim, com os 6 acertos (82 no total), desde o ajuste do Kikosho |
| Spinning Air Kick | Hazan | não: ela está no ar |
| Hazan | Kikosho ou Senretsu | não: ela está no ar desde o primeiro acerto |
| Hazan sem barra | - | sai o Hienshu, como no jogo original |

**Ajuste do Kikosho (2026-12-29, pedido do usuário):** o Hazan saía depois do Kikosho, mas não acertava, porque o último acerto jogava o adversário longe. O registro 61 é igual no EX2, onde o link também não acerta com folga. No patch, o byte 0 (reação) vai de `0x14` para `0x0E`, o 3 (força) de `0xC9` para `0xA9` e o 5 (subida) de `6` para `7`. Medido na build, os 6 acertos pegam a 120 e a 300 de distância, com o Hazan começado até cerca de 22 quadros depois do último acerto (antes, cerca de 5). Contra a Chun-Li, que fica menos tempo no ar que o Ryu, a janela é cerca de 6 quadros menor. O dano do Kikosho sozinho não muda (61).

### Como foi feito

| Parte | Onde |
|---|---|
| Plugin (`explusalpha.patch.chunli`) | `extra_mods/character_patches/chunli_patch.c` |
| Receita, gerada por `tools/chunli_patch_recipe.py` | `extra_mods/character_patches/chunli_patch_recipe.h` |
| Leitura do disco do EX2 (animações, colisores e registros) | `ex2_move_build`, em `extra_mods/extra_characters/ex2/ex2_fighter.c` |
| Testes | `tools/tests/test_chunli_patch_recipe.py` e `test_chunli_patch.c` |

- **Rotina:** o estado 6 do overlay do EX2 (`0x8002F6E4`), traduzido instrução por instrução com `ex2_translate.py`. O teste compara as duas versões em 240 situações de cada lado.
- **Leitura do comando:** o EX2 lê o 214214 com um leitor próprio (tipo `0x0D`, `0x801A5E84`), que o α não tem. Ele aceita o chute uma direção antes, já no baixo-trás, e dá um quadro a mais por direção. A primeira versão usava o leitor comum do α, e o usuário não conseguia ligar o Senretsu-Kyaku no Hazan (2026-12-29). Com comandos sorteados de gente, o leitor comum aceitou 0 de 60 no ritmo lento e com o chute no baixo-trás; o do EX2, 24 e 60. O leitor foi traduzido junto, e o teste compara os dois.
  - Como chamar: o tipo da tabela de comando é um índice de `0x801B30F0`. O ponteiro da rotina nova fica no campo `+0x1360` da lutadora (contador que ela não usa), e o tipo é o índice que cai nele.
  - **Para os próximos golpes do EX2:** confira o tipo da tabela de comando antes de trocar pela do α.
- **Entrada:** só três palavras do overlay dela mudam: as entradas 1 (decisão) e 2 (despacho dos especiais) e a rotina do objeto do Kikosho, que veio com o Kikosho Goku. A decisão nova lê o 214214 + chute em todos os quadros e, se ele não sair, segue para a original.
- **Memória:** 17.328 dos 20.480 bytes da folga entre o overlay e o PAC (`0x80049800..0x8004E800`; o lado 2 soma `0x49A00`), com os quatro golpes novos. Sobram 3.152.
- **Animações `0x32E` a `0x330`:** têm os ids do EX2. O índice dela terminava na `0x32D`; para ele crescer, o registro da `0x300` foi copiado para a folga.
- **Poses abaixo do banco:** o deslocamento fica negativo e tem o bit 27 ligado. Isso é aceito, porque o jogo só encerra a animação com os valores exatos `0x08000000`, `0x08000001` e `0x08000002` (`0x80116224`).
- **Registros e esferas do Hazan:** vagas 240 a 243 e 240 a 247 da seção 6.
- **Guardas:** se alguma palavra trocada, vaga ou registro não for o do jogo nem o do patch, nada é escrito e conta `patch.chunli_guard`. A folga entre o overlay e o PAC não é conferida: nada do jogo a usa, e ela pode ter restos de outra carga. Os outros contadores são `patch.chunli_applied`, `patch.chunli_no_disc` e `patch.chunli_build_failed`.

## Chun-Li: Tenshoukyaku

Pedido do usuário em 2026-12-29: ela não tinha antiaéreo. É o golpe da série Alpha, com uma pernada só. Entra e sai com a mesma caixa do Hazan.

- **Comando:** carrega baixo por cerca de 49 quadros e depois cima + chute, no chão, sem gastar barra. É o mesmo leitor de carga do Flash Kick do Guile (tipo 3, contador `+0x135C`).
- **Acertos:** dois, sempre: a perna que sobe do chão e a segunda no ar.
- **Cancelar:** nada o cancela, nem na queda (pedido do usuário). A decisão dela apaga a marca de acerto (`+0x70 & 0x4000` e `+0x1521 & 0x80`) antes de ler os comandos.
- **Invencível** no começo da subida: valor 9 em `+0x151A` e `+0x151C`; o Flash Kick usa 7.
- **Barra:** dá 5, como a do Lightning Kick dela.

**Medido no jogo em 2026-12-29** (robô, contra o Ryu, vida 200):

| Medida | Fraco | Médio | Forte |
|---|---|---|---|
| Primeiro acerto (quadros depois do começo) | 6 | 6 | 6 |
| Altura da subida | 306 | 366 | 431, com a cabeça na barra de vida |
| Livre no vazio (quadros depois do começo) | 53 | 56 | 60 |
| Dano, a 90, 130 e 170 de distância | 19 | 24 | 28 |

- **Altura:** a primeira versão subia 182, 240 e 306. O usuário pediu para ela subir mais, para ser punida sempre que errar: o fraco sobe agora o que o forte subia (2026-12-29).
- **Antiaéreo:** ganhou os pulos testados do Ryu com chute forte caindo de frente, com os dois acertos e sem ela apanhar. Se o Ryu passa por cima da cabeça dela, erra.
- **Defendido agachado (médio):** um contato, 2 de dano; ela só fica livre 58 quadros depois do começo.
- **Links:** sai depois de LP, LK, MP e MK agachados, durante a carga (32 a 42 no total, com o forte).
- **Depois dele:** o adversário cai deitado, e os supers, os normais e o Hienshu não o alcançam no ar.

**Como foi feito** (`tensho` em `tools/chunli_patch_recipe.py`):

- O golpe não vem de disco nenhum: a rotina é nova, com a estrutura do Flash Kick do alpha (`0x80044D98`), e as poses são as do Hazan, sem cópia. Por isso ele ocupa só 1.216 bytes.
- As animações `0x331` a `0x333` (fraco, médio e forte) dividem um registro só, com 44 quadros. Cada uma tem a sua entrada de colisão e dois registros de golpe, nas vagas 244 a 249.
- Para mudar os números: `TENSHO_RISE` (altura), `TENSHO_DRIFT` (avanço), `TENSHO_LEVELS` (dano) e `TENSHO` (invencibilidade, gravidade, queda). `T_LAND` não passa de 13, porque a animação da queda acaba nesse quadro e ela ficaria presa.

## Chun-Li: Kikosho Goku

Pedido do usuário em 2026-12-28. Usa a mesma caixa dos outros golpes novos dela.

- **Comando:** 236236 + os três socos juntos, no chão, com três barras. Com um ou dois socos, ou sem as três barras, sai o Kikosho de sempre: é a regra do Tiger Storm do Sagat, em que o nível 3 é testado antes do super comum.
- **Dano:** 129 de 200 (64,5%). Com os níveis de dano do EX2 daria 135. O usuário aprovou o teto de 65%, o mesmo do Orochi-Fujin do Hayate.
- **Diferenças do EX2:** o clarão é o dos supers do jogo, a tela não fica escura durante a bola e não há os riscos coloridos que caem. Por isso a bola, que soma a cor dela à do fundo, muda de tom conforme o cenário.
- **Falas:** as do Kikosho dela (3 e 4).

**Medido no jogo em 2026-12-29** (robô, contra o Ryu, vida 200):

| Medida | Valor |
|---|---|
| Acertos | 8; o adversário sobe pelas mesmas alturas do EX2 (0, 65, 166, 274, 381, 489, 596 e 704) |
| Primeiro acerto e fim do golpe | 49 e 110 quadros depois do começo (58 e 119 no EX2, que tem um clarão mais longo) |
| Alcance | 8 acertos até 480 de distância; 7 a 760 |
| Barra | de 150 para 0 |
| Defendido | 16 de dano em pé e 26 agachado |
| Depois de MP, agachado LK ou agachado MK | sai e liga |

**Como foi feito:**

- A rotina (`goku`, estado 8) é a do Kikosho dela com a pose presa por mais tempo, como no EX2. A animação `0x30E` é a mesma nos dois jogos.
- A bola é o objeto do Kikosho (tipo 4) com a marca 2 em `+0x10BF`. O cabeçalho do overlay aponta para `ball`, que manda o Kikosho comum para a rotina original.
- O desenho (`tools/chunli_goku_ball.py`, 2.316 bytes) é o do EX2 traduzido, com as texturas de brilho da página de efeitos do jogo. O teste compara os dois quadro a quadro no simulador.
- O raio de acerto é 512, e o campo do jogo só vai até 255. O raio de verdade fica em `+0xEC0`, e o plugin o entrega à colisão no gancho `0x801222B0` (`chunli_ball_reach.h`).
- Os oito registros de golpe são os do EX2 (1 e 9 a 15), lidos do disco do jogador, nas vagas 232 a 239.

## Chun-Li: Kikoken

Pedido do usuário em 2026-12-29: a magia dela na série Alpha. Usa a mesma caixa dos outros golpes novos dela.

- **Comando:** 41236 + soco, no chão, sem gastar barra. A decisão dela roda antes, para que um 236236 feito depois de andar para trás dê o Kikosho, e não a magia.
- **Dano:** os números do Hadou-Ken do Ryu (registros 26 a 28 dele, iguais nas três forças).
- **Velocidade:** 11, 13 e 15 por quadro nas três forças (o Hadou-Ken tem 16, 18 e 20), com a vida maior para manter o alcance. A primeira versão tinha 85% e uma animação de 44 quadros; o usuário achou rápidas demais e chegou a estes valores testando.
- **Visual:** a imagem e a paleta do Kikosho dela em tamanho pequeno, com o voo, o rastro e a explosão do Hadou-Ken. A imagem do Ryu só fica na memória de vídeo quando ele está na luta.
- **Contra a magia do Sagat:** ela sai das mãos, a 288 de altura, e a magia alta dele passava 8 unidades por cima. No choque entre magias, e só contra ele, a dela conta 16 mais alta e com raio 48 em vez de 32 (`sagat_ball_shock.h`, a mesma solução do Hadouken da Sakura). O acerto no corpo não muda.
- **Uma por vez:** não sai enquanto houver outra bola dela na tela.
- **Fala:** a 10 dela, a mesma do começo do Hazan. O jogo não tem uma fala de Kikoken.

**Medido no jogo em 2026-12-29** (robô, contra o Ryu, vida 200): a bola sai das mãos no quadro 13 e ela fica livre no 56; o dano é 19 de perto e de 16 a 18 de longe. O comando sai com 2 a 9 quadros por direção. Ele serve para controlar espaço: por decisão do usuário, não precisa ligar em combo com os normais.

**Como foi feito:** a rotina (`throw`, estado 9) é a do Hadou-Ken do Ryu, e a animação `0x334` usa as poses da `0x30E` dela sem a pausa do super. A bola (`tools/chunli_kikoken_ball.py`, 1.412 bytes) é o objeto do Kikosho (tipo 4) com a marca 3; o teste a compara com a rotina do Hadou-Ken lida do disco. Os registros de golpe ficam nas vagas 250 a 252.

## Golpes do EX2 em outros lutadores: o motor comum

Pedido do usuário em 2026-12-29. A Chun-Li tem receita própria; os lutadores daqui em diante usam um motor só.

| Parte | Onde |
|---|---|
| Motor da receita (formato no começo do arquivo) | `tools/ex2_patch.py` |
| O que é de cada lutador | `tools/pullum_wind_recipe.py`, `tools/<lutador>_patch_recipe.py` |
| Cabeçalho gerado | `extra_mods/character_patches/<nome>_recipe.h` |
| O que escreve na memória e na folha de golpes | `extra_mods/character_patches/ex2_patch.c` |
| Plugins (`explusalpha.patch.<lutador>`) | `extra_mods/character_patches/ex2_fighters.c`; o da Pullum, em `character_patches.c` |
| Testes | `tools/tests/test_ex2_patch.py` e `test_ex2_patch.c` |

- **Disco do EX2:** poses, registros de golpe e imagens são lidos do disco do jogador. Sem ele, o lutador fica original (a Pullum fica só com o Drill Purrus novo).
- **Tabelas do EX2** (velocidades, roteiros e invencibilidade das rotinas novas; hoje no Ryu, no C. Jack e no Zangief): também não vão para o repositório. Na receita, a constante vale `P.DISC` e `DATA` dá o endereço dela no overlay do EX2; o cabeçalho leva zeros no lugar, mais arquivo, posição, tamanho e CRC, e o plugin as lê do disco. Se o CRC não bater, nada é escrito e conta `patch.<nome>_build_failed`. `tools/xc_variant_images.py` as lê do disco do EX2 para montar as imagens nativas.
- **Campos do lutador:** nunca use `+0x1370..+0x1393`. O motor guarda ali a posição anterior dos pontos de acerto; o leitor de comando do C. Jack ficou nessa área até 2026-12-29. A ferramenta recusa de `+0x1370` a `+0x13BB`.
- **Guardas:** se o overlay, o PAC, as vagas ou a folha de efeitos não forem os do jogo, nada é escrito e conta `patch.<nome>_guard`. O Sagat usa o lugar do Ryu, e o Blanka, o do C. Jack: o PAC deles não passa nas guardas, e o lado deles não muda.
- **Dois doadores:** `GUEST` traz animações e registros de um segundo lutador do EX2 (no Zangief, a Daikaku do Darun). As rotinas e tabelas vêm sempre do primeiro.
- **Poses de duração variável** (marca 2 no registro da animação): o motor toma o bit 27 da posição da pose por "fim da animação" (`0x80117084`), e uma pose guardada antes do banco tem esse bit. Ela tocava uma pose por quadro e o golpe travava. O construtor aponta essas poses pelo espelho da RAM, 2 MB acima (`pose_word` na receita e `ex2_move_build` no C).
- **Giro pelo lado errado** (mesmas animações, achado no teste manual de 2027-01-02): entre duas poses os dois motores andam cada ângulo em separado, mas um mesmo giro pode ser escrito de duas formas (x + 180, 180 − y, z + 180). O EX2 escolhe antes, por osso, a forma mais perto (`0x8013F280`); o nosso motor não, e o Zangief torcia o tronco ao se levantar do Aerial Russian Slam. O construtor faz a mesma escolha nas poses (`short_turns`). Nas seis animações do golpe, a maior distância entre a pose do meio do caminho e o giro mais curto caiu de 180 para 9 graus; o que sobra é da interpolação ângulo por ângulo, que o EX2 também faz.
- **Três botões:** o nível 3 é lido antes do super comum. Vale com os três seguros ou apertados com até três leituras de diferença; senão, sai o super de uma barra.
- **Onde cabem as poses:** primeiro na folga entre o overlay e o PAC. Se não couber, em áreas mortas (`ROOMS`): o fim do PAC, que só guarda a textura da terceira roupa até ela ir para a memória de vídeo, poses que ninguém pede e vagas livres da tabela de golpes.
- **`j` dentro de uma rotina traduzida** vira desvio (`beq`): o alvo de um `j` seria uma raiz de código nativo no meio da rotina, e o laço que passa por ele cairia no interpretador.
- **Falas:** as vozes foram regravadas no EX2. Os golpes usam falas que o lutador já tem no jogo.

## Pullum: Kind Wind

- **Comando:** no ar, 236236 + soco, com uma barra, a pelo menos 64 de altura. As três forças são iguais. O comando é lido no lado de verdade, para valer também quando ela passa por cima do adversário.
- **O golpe:** ela para no ar e solta um anel de vento para baixo e para a frente (objeto `0x29` do EX2, com a imagem dele na metade vazia da folha de efeitos dela).
- **Fala:** a 1, do Res Arcana.

**Medido no jogo em 2026-12-29** (robô, contra o Ryu, vida 200):

| Medida | Valor |
|---|---|
| O vento sai | 47 quadros depois do comando (45 a 46 no EX2), no mesmo lugar |
| Acertos e dano | 5, de 35 no total |
| Barra | de 150 para 100 |
| Adversário em pé | acerta com o golpe feito baixo, na descida do pulo |
| LP, MK ou HK no ar, Kind Wind | combo: 44, 48 e 57 no total |
| Drill Purrus do ar, Kind Wind | sai, mas o vento passa por cima do adversário no chão |
| No chão ou sem barra | não sai |

## Guile: Sonic Boom Typhoon

- **Comando:** carrega trás, frente, trás, frente + os três socos, no chão, com três barras. No EX2 são três chutes. Com um ou dois socos, ou sem as três barras, sai o Super Sonic Boom; sem barra ou sem a segunda volta, o Sonic Boom.
- **O golpe:** uma bola grande que anda devagar. Usa a segunda vaga de bola do lado, então sai mesmo com um Sonic Boom na tela.
- **Falas:** a 1 (supers) e a 17 (Sonic Boom).

**Medido no jogo em 2026-12-29** (robô, contra a Pullum e o Ryu, nos dois lados, vida 200):

| Medida | Valor |
|---|---|
| Acertos e dano | 10, de 126 no total (63%), a 150, 300 e 500 de distância |
| Barra | de 150 para 0 |
| Defendido | 29 de dano |
| Agachado LP, MP, LK ou MK, Typhoon | combo |

Não vieram a poeira do chão e o clarão que segue só alguns objetos: o jogo não tem esses efeitos.

## Guile: Super Sonic Boom

Pedido do usuário em 2027-01-02, com um vídeo do Arcade: o super só existe no EX2 de fliperama.

**No teste manual do usuário (2027-01-02):** aprovado sem ajustes. Com ele o Guile fica mais completo; antes era difícil para ele responder aos adversários.

- **Comando:** carrega trás, frente, trás, frente + soco, no chão, com uma barra. As três forças são iguais. Era o comando do Opening Gambit, que passa a ser **236236 + soco** e não muda em mais nada.
- **Acertos:** cinco, a mesma conta e a mesma pausa do Shinku-Hadou-Ken do Ryu. Quando as duas magias se chocam, as duas acabam juntas e ninguém leva dano.
- **Corpo:** a animação e a rotina do Typhoon, a pedido do usuário.
- **Partida:** a do Shinku-Hadou-Ken: clarão 3 quadros depois do começo, bola no 6 e invencível por 7. A animação do Typhoon só chega ao clarão no quadro 9; aqui essa parte toca mais rápido, sem pular quadro (`RUSH`, em `tools/guile_patch_recipe.py`). Com a partida do Typhoon, dava para defender o super depois dos agachados LP, MP, LK e MK.
- **Sem o rastro no chão** do vídeo, também a pedido: é um efeito dos supers do EX2.
- **Falas:** a 1 (supers) e a 17 (Sonic Boom).
- **Com um Sonic Boom na tela, sai:** usa a segunda vaga de bola do lado, a mesma do Typhoon. Com a vaga ocupada, sai o Sonic Boom.
- **Computador:** não usa o super; segue usando o Opening Gambit.

**Medido no jogo em 2027-01-02** (robô, contra o Ryu, nos dois lados, vida 200):

| Medida | Valor |
|---|---|
| Acertos e dano | 5, de 51 a 53 (26%), a 150, 300, 500, 700 e 900 de distância |
| Barra | de 150 para 100; o primeiro ataque do round devolve os 25 de sempre |
| Defendido, em pé e agachado | 5 contatos, 9 de dano |
| Choque com o Shinku-Hadou-Ken | 5 batidas de cada lado, e as duas bolas acabam no mesmo quadro, sem dano. Encostado no corpo do Ryu, o último acerto pode passar |
| Os seis normais agachados, super | combo, com o adversário tentando defender: 56 a 79 de dano |
| LP, LK, MP, HP e HK em pé, super | combo. MP, HP e HK com trás, de perto, são agarrão. O MK não alcançou a 300 |
| Sonic Boom, super | combo, de perto: 71 de dano |
| Super, Opening Gambit | o cancelamento sai, mas de perto o Gambit não acertou |
| Super, Double Flash Kick | não sai: a carga para baixo não cabe no tempo do super |
| Sem barra | sai o Sonic Boom |
| Código interpretado | nada a mais: 3.952 instruções em 200 quadros, contra 3.856 a 3.984 parado |

### Como foi feito

- **O que o disco do EX2 tem:** o EX2 de PS1 não tem o golpe, mas guarda restos dele no objeto do Sonic Boom (marca `+3`): a velocidade e o freio (`0x8003126C`), o giro (`0x80031E08`), a troca para a lâmina amarela (`0x80031AD8`) e o histórico de posições do rastro (`0x80031B94`). A rotina que desenhava não existe mais.
- **A bola** (`tools/guile_boom_ball.py`) é nova: usa esses números, a lógica de acertos do Shinku-Hadou-Ken (`0x8004BB38` do overlay do Ryu) e um desenho refeito pelo vídeo. São duas lâminas cruzadas que giram em volta do eixo do voo, com a ponta sempre para a frente, e três cópias atrasadas que vão apagando (`SHADES`).
- **Objeto:** o tipo 4 do Typhoon, com a marca 1 em `+0x10BF`. Os acertos que faltam ficam em `+0xA`, a pausa em `+0xC` e o registro em `+0x72`, como no Ryu. O parry do Zangief depende desses campos.
- **Registros de golpe:** vagas 245 a 249, com os valores dos registros 29 a 33 do Ryu. O teste compara os bytes com os do disco.
- **Imagem:** a lâmina e a paleta amarela vêm do disco do EX2 (`PLTEX/KAO_09.DP`) para a metade vazia da folha de efeitos dele, ao lado do anel do Typhoon.
- **Opening Gambit:** o teste original do jogo lê a tabela de comando nova, por duas palavras trocadas em `0x80044910` (tipos `hi` e `lo` de `ENTRIES`). O leitor é o do EX2, o mesmo do Shin Shoryuken.
- **Folha de golpes:** uma linha nova com o nome de um golpe que já está na folha troca o comando dele no lugar (`ep_same_name`, em `ex2_patch.c`).

## Ryu: Shin Shoryuken

- **Comando:** 236236 + os três socos, no chão, com três barras. No EX2 são três chutes. Com um ou dois socos, ou sem as três barras, sai o Shinku-Hadou-Ken; com um 236 só, o Hadou-Ken.
- **O golpe:** com o adversário no chão, o primeiro acerto vira a cena de três golpes. Com ele no ar, segue como golpe comum, de até quatro acertos.
- **Lugar na memória:** a rotina e a cena ocupam as entradas de tabela que no jogo são do Evil Ryu, que tem arquivo próprio.
- **Falas:** a 9 (começo dos supers) e a 7 (Shoryu-Ken).

**Medido no jogo em 2026-12-29** (robô, contra o Guile e a Pullum, nos dois lados, vida 200):

| Medida | Valor |
|---|---|
| Cena | 129 de dano (59 + 20 + 50), 64,5%. Com os níveis de dano do EX2 seriam 152; ajuste em `LEVELS` |
| Alcance | vira a cena até 500 de distância, porque ele avança |
| Barra | de 150 para 0 |
| Adversário no ar | 4 acertos, de 40 no total |
| Defendido agachado | 10 de dano |
| Agachado LK, MP ou MK, ou MP e HP em pé, Shin | combo, com a cena |

**Diferença do EX2:** lá a cena troca de câmera. Aqui a câmera é a da luta, e os dois saem por cima da tela por menos de um segundo na subida.

## C. Jack: Grand Slam Crusher e Home Run King

- **Grand Slam Crusher:** 236236 + soco, no chão, com uma barra (no EX2, 214214 + chute). Três batidas que mantêm o adversário no ar e uma que o manda longe.
- **Home Run King:** o mesmo comando com os três socos juntos e três barras (no EX2, três chutes). Com um ou dois socos, ou sem as três barras, sai o Grand Slam. A primeira batida joga o adversário para o alto; ele volta, e a segunda é a tacada. Se a primeira errar ou for defendida, o golpe acaba ali.
- **Sem jogo de tempo:** no EX2, apertar soco na hora certa manda o adversário para outro planeta. A cena usa objetos e fundos que o jogo não tem, e o jogo de tempo já tinha sido recusado pelo usuário no Tiger Storm. Aqui a tacada sai sempre no mesmo quadro, pelo caminho que o EX2 trata como golpe comum (animação `0x368`).
- **Falas:** 21 (supers), 17 (corridas com o taco) e 18 (fim do Crazy Jack).

**Medido no jogo em 2026-12-29** (robô, contra o Ryu, vida 200):

| Medida | Grand Slam Crusher | Home Run King |
|---|---|---|
| Acertos e dano | 4, de 63 | 2, de 111 (15 + 96), 55,5% |
| Alcance | os 4 acertos a 110, 200, 320 e 450 de distância | igual |
| Barra | de 150 para 100 | de 150 para 0 |
| Agachado LP, MP, LK ou MK, ou MP em pé | combo | combo, com a tacada valendo 57 |
| Defendido agachado | 2 contatos, 6 de dano | 1 contato, 3 de dano |
| Adversário pulando | acerta | não acerta |

**Como foi feito:**

- **A subida:** a primeira batida usa a reação `0x59` do EX2, que o jogo não tem. No lugar dela vai a `0x0E`, vertical, e a rotina `lift` dá ao adversário a velocidade e a queda medidas no EX2 (`LIFT_SPEED`, `LIFT_FALL`), para ele voltar na hora da tacada (`SWING`).
- **O taco:** o objeto do C. Jack que conta as rebatidas (`0x80049550`) esconde o taco fora do Batting Hero. O teste dele agora aceita também os dois golpes novos (`bat`).
- **A primeira batida (`0x35D`)** tem as mesmas poses da `0x304` do jogo, então só a entrada de colisão é nova.
- **Terceira roupa:** as poses que não cabem na folga vão para o fim do PAC, onde fica a textura dela, depois que o jogo já a enviou para a memória de vídeo. O pacote Extra Skins não é afetado.

## Zangief: Daikaku

Pedido do usuário em 2027-01-01: o Zangief é lento e só tem agarrões e os lariats, sem resposta contra magia nem contra pressão. A primeira versão rebatia magia e a segunda defendia só o primeiro acerto de cada golpe. No teste manual ele quis um parry de verdade, e a regra mudou no mesmo dia.

- **Comando:** soco médio + chute fraco juntos, em pé ou agachado, no chão, sem gastar barra. Aceita um quadro de diferença entre os botões, a mesma folga do Guard Break. Com mais algum botão apertado junto, saem os lariats ou o Guard Break de sempre; um botão que já estava seguro não atrapalha.
- **Visual:** a animação `0x329` do Darun do EX2, lida do disco do jogador. Os dois têm o mesmo esqueleto. Só o avanço do corpo foi tirado: o Zangief faz o gesto sem sair do lugar. **Fala:** a 8, do Double Lariat. **Computador:** não usa o golpe.

### A regra

- **Cada aperto defende um acerto**, de golpe, super ou magia, sem dano. Para o próximo acerto, é preciso apertar de novo.
- **Ativa no quadro em que o comando é aceito** e vale por 11 quadros. Errou: mais 19 de recuperação, e o resto do golpe pega.
- **Defendeu:** ele e quem o golpeou param 10 quadros, e o Zangief fica livre no quadro seguinte. O próximo aperto já é lido durante a pausa. O adversário não é interrompido.
- **Magia:** se desfaz no peito dele. A de vários acertos fica parada onde encostou e bate de novo 16 a 19 quadros depois, até gastar todos e se destruir. Quem soltou a magia não para.
- **Agarrão passa.** Ele só usa no chão. **Não dá barra.**

**Medido no jogo em 2027-01-01** (robô que aprende o ritmo, Zangief no lado 1, vida 200):

| Ataque | Sem defesa | Com o parry | Quadros entre as defesas |
|---|---|---|---|
| Chun-Li: Senretsu-Kyaku | 11 acertos, 57 | 11 defesas, 0 | 25, 29 e depois 15 a 16 |
| Ryu: Shinku-Hadou-Ken | 5 acertos, 46 a 49 | 5 defesas, 0 | 17 a 19 |
| Akuma: Messatsu-Gou-Hado, no chão | 8 acertos, 57 | 8 defesas, 0 | 16 a 17 |
| Akuma: Shakunetsu | 3 acertos, 25 | 3 defesas, 0 | 16 |
| Ken: Shoryu-Ken forte | 3 acertos, 39 | 3 defesas, 0 | 13 e 12 |

No Shoryu-Ken forte do Akuma e no Shinryu-Ken do Ken, depois da primeira defesa os outros acertos não alcançaram o Zangief.

**Ainda sem limite, a combinar depois do teste (ideia do usuário):** não valer contra golpe de quem está pulando.

### Como foi feito

| Parte | Onde |
|---|---|
| Receita (animação, registro, comando e rotina) | `tools/zangief_patch_recipe.py` |
| Parry | `extra_mods/character_patches/zangief_daikaku.h`, ligado em `ex2_fighters.c` |
| Gancho | entrada da função `0x8015201C`, em `mod_function_entry_funcs` do `game.toml` |
| Testes | `test_ex2_patch.Zangief` e `test_zangief_daikaku.py` (golpes reais do disco) |

- **Motor comum com outro doador:** a animação e o registro vêm do Darun, o segundo doador da receita (`GUEST`; o primeiro é o Zangief do EX2, do Aerial Russian Slam).
- **Onde age:** `0x8015201C` trata, uma vez por lado e por quadro, o acerto que a colisão deixou em `+0x6C`. O gancho roda antes, tira o acerto e deixa no atacante as marcas de um golpe defendido.
- **Campos:** `+0x148C` = 1 quando o aperto já defendeu; a rotina do golpe solta o Zangief, e a decisão aceita outro. `+0x148D` = 1 enquanto a pausa é de um parry. Tudo fica na memória do jogo.
- **Registro de golpe (EX2 63), campo `+0xC`:** sem o `0x1000`, que apagava a magia antes de ela chegar ao corpo. O `0x80` faz o golpe não acertar o corpo do adversário, e `+0x1519` igual ao grupo do registro (`BLIND`) faz o motor pular o contragolpe, que o interromperia.
- **Magia de vários acertos:** depois de cada acerto ela conta `+0xC` até voltar, e enquanto isso segue andando devagar. Na defesa comum o recuo do lutador compensa; no parry não há recuo, e ela atravessava o Zangief. O gancho segura a conta durante a pausa e desfaz o passo de cada quadro (`+0x148E` marca que há uma magia aparada viva).
- **Sem sair do lugar:** no Darun o quadril avança 120 nos dois primeiros quadros, e cada parry seguido somava mais um avanço. `STILL`, no motor comum (`tools/ex2_patch.py` e `ep_still` em `ex2_patch.c`), zera esse eixo nas poses novas.
- **Super solto de perto:** o clarão congela o Zangief, mas o parry aceito durante ele já vale.

## Zangief: Aerial Russian Slam

Terceira parte do pedido do usuário de 2027-01-01: um antiaéreo para ele. Na definição dele, "esse super só deve acertar quem está no alto".

- **Comando:** 214214 + qualquer chute, no chão, uma barra, o mesmo do EX2. O botão não muda nada, também como no EX2.
- **O que faz:** depois do clarão ele salta na direção do adversário, com a força conforme a distância. Se encostar em quem está no ar, agarra, cai com ele e o crava no chão.
- **Só pega no ar:** contra quem está no chão ele passa direto e fica exposto. Agarra do quadro 4 ao 23 do salto.
- **Invencível** por 23 quadros a partir da partida, como no EX2.
- **Fala:** a 11 dele, a mesma dos outros agarrões. **Computador:** não usa o golpe.

**Medido no jogo em 2027-01-02:**

| Medida | Valor |
|---|---|
| Dano, vida de 200 | 60 (30%) |
| Barra | uma (50); o primeiro ataque do round devolve os 25 de sempre |
| Alcance do salto com o adversário a 200, 700 e 1.000 | 556, 1.049 e 1.370 a 1.391 |
| Contra o Ryu no chão (parado, atacando, ou apanhando de qualquer normal) | nunca agarra |
| Lados e adversários | os dois lados; Ryu, C. Jack, Hayate, Blanka, Sagat e Evil Sakura |
| Código interpretado | nada a mais: 4.320 instruções em 200 quadros, contra 4.032 parado |

**Links:** sai cancelando os 12 normais, os dois lariats, o Guard Break e o parry. Como o adversário atingido no chão não está no ar, ele não agarra em combo nesses casos. Quem é derrubado pelos lariats ou pela rasteira também não foi agarrado: o motor só aceita três reações de queda (`0x11`, `0x16` e `0x42`). Depois de um parry num ataque aéreo ele sai logo que a pausa acaba; no caso medido (chute forte do Ryu perto do chão) o adversário já tinha pousado e escapou.

### Como foi feito

- **Rotinas do EX2, traduzidas:** o salto (estado 8 de lá, `0x8002FC74`; aqui 10) e a cena (arremesso 8, `0x800329F0`, um número que o jogo não usa), mais duas auxiliares. A entrada 3 do overlay (arremessos) passou a ser da receita.
- **Dados:** seis animações (`0x33F` a `0x344`, duas delas do adversário) e os registros 17 (dano) e 56, do disco do jogador. Com a Daikaku, ocupa 11.416 dos 28.672 bytes da folga.
- **Testes:** `test_ex2_patch.Zangief` confere barra, chão, cancelamentos, o número da cena e a regra de só agarrar quem está no ar.

## Allen: Final Justice Fist

Pedido do usuário em 2027-01-02: um soco concentrado no estilo do Ralf e do Yashiro do KOF. O Allen não está no EX2, então o golpe foi criado aqui. O nome é provisório.

- **Comando:** 214214 + os três socos, no chão, com três barras. Com um ou dois socos, ou sem as três barras, sai o Justice Fist (421 + soco).
- **Segurar:** com os três socos seguros ele espera até 300 quadros (5 segundos) e solta sozinho no fim. A espera não muda o golpe: serve para o jogador escolher a hora. Ele fica parado e virado para o mesmo lado, mesmo que o adversário passe para trás dele (pedidos do usuário no teste de 2027-01-02), e perde o golpe e as barras se apanhar.
- **Dano, regra do usuário:** sempre 50% da vida cheia; defendido, 10%. Não diminui em combo. Eram 65%; ele baixou no mesmo dia, porque pulo com forte, forte e nível 3 tirava 85% (no Akuma, 90 a 95%).
- **Magia:** o soco a joga para longe, sem devolver, pelo mesmo bit do bastão do C. Jack e do Lariat do Darun (`0x1000`). Super de vários acertos perde só parte deles.
- **Computador:** não usa o golpe. **Disco do EX2:** não precisa.

**Medido no jogo em 2027-01-02** (robô, contra o Ryu, vida 200):

| Medida | Final Justice Fist | Justice Fist forte |
|---|---|---|
| Velocidade na saída | 64 por quadro | 64 por quadro |
| Alcance | acerta a 950 | forte até 700, fraco a 800 |
| Dano | 100; defendido, 20 | 42; defendido, 8 |
| Distância que o adversário voa | cerca de 2.600 | cerca de 1.050 |
| Depois de soltar os botões | acerta em 11 quadros: falta o resto do preparo | - |
| Hadou-Ken | rebatido, e o soco ainda acerta o Ryu | não medido |
| Shinku-Hadou-Ken | passam de 13 a 33 de dano, em vez de 50 | não medido |

**Links:** combo depois de MP, LK, MK e HK em pé e de LP, MP, HP, LK e MK agachados, de Soul Force e de Justice Fist. LP em pé chega tarde; HP em pé não acertou a 110; a rasteira e o Rising Dragon derrubam. Justice Fist fraco e nível 3 somam 142 (71%).

Depois do acerto o Allen corre atrás do adversário sozinho: é regra do jogo quando os dois ficam longe demais (modo `0x1E`).

### Como foi feito

| Parte | Onde |
|---|---|
| Receita (`OWN`: golpe sem nada do EX2 no motor comum) | `tools/allen_patch_recipe.py` |
| Dano fixo (gancho `0x8015C5EC`) e brilho no punho (`0x8010C1E0`) | `extra_mods/character_patches/allen_fist.c` e `allen_fist.h` |
| Testes | `test_ex2_patch.Allen` e `test_allen_fist.py` |

- **Poses:** as do Justice Fist (`0x309`), pela animação nova `0x31F`, que só tem a entrada de colisão própria. Na espera ele fica no quadro 3 do Model View (índice 2, `HOLD`), com os dois pés no chão: escolha do usuário. O clarão sai no mesmo quadro.
- **O soco** é a rotina original do Justice Fist forte (`0x8004573C`), com freio menor (`BRAKE`).
- **Brilho:** os desenhos cinza da página de efeitos do jogo (704, 0), tingidos de vermelho: bola, estrela, anel e os 16 quadros de raios que se fecham. Sai só do passo, do quadro e do contador de espera, sem guardar estado.
- **Para ajustar:** `HOLD_MAX`, `BRAKE`, `REACH` e o byte 3 de `RECORDS` (força) na receita; `AF_DAMAGE` e `AF_GUARDED` em `allen_fist.h`.

## Akuma e Evil Ryu: Shungoku-Satsu de nível 3

Pedido do usuário em 2027-01-01, depois de aprovar o da Evil Sakura: um golpe de três barras precisa ter chance de entrar numa partida de verdade, e quase ninguém o usava. Os de uma barra ficam como estão.

| Medida | Original | Com o patch |
|---|---|---|
| Velocidade por quadro | 20 | 40, constante |
| Quadros de avanço | 41 | 27 |
| Alcance do avanço | 820 | 1.080, o da Evil Sakura |
| Dano (vida de 200) | 150 (75%) | 120 (60%), o da Evil Sakura |

O usuário pediu o dano igual para os três ficarem justos: punem mais, porque chegam antes, e tiram menos vida. Comando, custo, partida e recuperação são os do jogo. Com a velocidade nova e os 41 quadros originais o avanço chegaria a 1.640; por isso a duração também mudou.

**Como foi feito:** poucas palavras (`secret_speed_recipe.h`), escritas por `extra_mods/character_patches/secret_speed.c` no gancho `0x8018ED60`, com guarda da palavra original. A velocidade e a duração são `0x80047F28` e `0x80047F30` no `PL10` (Akuma) e no `PL11` (Shin Akuma), e `0x800477F8` e `0x80047800` no `PL12` (Evil Ryu). O dano é o registro 70 do PAC, que só a cena do golpe usa: passa do nível `0x18` (150) para o `0x1E` (60 fixos), e a rotina `hit2` o aplica duas vezes, como na Evil Sakura. Ela fica na cauda zerada do arquivo do overlay (`0x8004E700` no Akuma, `0x8004C700` no Evil Ryu) e é chamada em `0x80048A3C` e `0x80047F08`. Os plugins são `explusalpha.patch.akuma` e `explusalpha.patch.evilryu`; os contadores, `patch.secret_speed_applied` e `patch.secret_speed_guard`. As imagens nativas são `AKUMA_*`, `SHIN_AKUMA_*` e `EVIL_RYU_*`. Não usa o disco do EX2. Teste: `tools/tests/test_secret_speed.py`, que também confere se os números são os da Evil Sakura.

**Medido no jogo em 2027-01-01**, Akuma, Shin Akuma e Evil Ryu: 27 quadros a 40, vida de 200 para 80, barra de 150 para 0. Nocauteia com 50 e com 90 de vida (na primeira e na segunda parte do dano). Ao medir nocaute pela RAM, lembre que o replay recomeça a cena com a vida de antes.

### Velocidade dos golpes com o comando LP, LP, frente, LK, HP

Lidas no código do jogo:

| Lutador | Barras | Velocidade por quadro | Quadros de avanço | Onde |
|---|---:|---|---:|---|
| Evil Sakura | 3 | 40 | 27 | `SECRET_SPEED` em `tools/evil_sakura_recipe.py` |
| Akuma, Shin Akuma e Evil Ryu com o patch | 3 | 40 | 27 | acima |
| Kairi X2 | 3 | 24 | 31 | `0x180` em `0x80030B38` do overlay do EX2, traduzido por `tools/kairi_moves_recipe.py` |
| Kairi | 1 | 24 | 31 | `0x80046218` (`PL00_1.OVL`) |
| Bloody Hokuto | 1 | 24 | 11 | `0x80046DC0` (`PL13_1.OVL`) |
| Skullomania | 1 | 20 na partida, depois 32 | cerca de 5 e 21 | `0x800479E0` e `0x80047A38` (`PL06_1.OVL`) |
| Sakura | 1 | 32 | 26 | `0x800468CC` (`PL19_1.OVL`) |

## Outro lutador

O usuário quer ajustar outros lutadores no mesmo sentido: golpes bonitos, mas pouco úteis, e personagens com poucos recursos. Mude um golpe por vez e deixe o resto como está.

**Registrado para depois (2027-01-01, não fazer sem pedido):** o Kairi X2 também tem um secreto de nível 3, a 24 por quadro. A tabela está em [Shungoku-Satsu de nível 3](#akuma-e-evil-ryu-shungoku-satsu-de-nível-3).

1. Meça a frame data e combine o ajuste com o usuário. O método está em [LINKS.md](LINKS.md), "Como medir".
2. Golpe do EX2: siga o motor comum (acima), com a receita do Ryu ou a do Guile de molde. Ajuste de um golpe do jogo: siga `tools/pullum_patch_recipe.py`.
3. Registre um plugin próprio (`explusalpha.patch.<lutador>`): `EX2_FIGHTER` em `ex2_fighters.c`, ou `character_patches.c` para ajuste sem o disco do EX2.
4. No manifesto, acrescente uma `[[option]]` (`type = "boolean"`, `default = "true"`, `group = "Fighters"`, em ordem alfabética) e o `[[plugin]]` com `when = { <lutador> = "true" }`, os dois da feature `character-patches`. Não crie outra `[[feature]]` nem outro `[[resource]]`: o disco do EX2 é um só. Some o bloco do lutador à descrição do item (em inglês, até 8191 bytes, o limite do launcher (`RECOMP_LAUNCHER_MOD_FEATURE_DESCRIPTION_MAX`)) e a escolha em `recomplauncher.json`.
5. Se o código do overlay mudar, acrescente a imagem em `tools/xc_variant_images.py`, atualize `expected_records` e rode `aot/gen_profile.py`.
