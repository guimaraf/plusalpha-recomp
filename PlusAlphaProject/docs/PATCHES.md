# Patches de personagens (Character Patches)

Ajustes de equilíbrio em lutadores do próprio jogo. No launcher, cada lutador tem um liga e desliga: **Mods → Patches**. Tudo vem desligado e só vale no **Versus offline**, nos dois lados. Arcade, os outros modos e as partidas online ficam com o lutador original.

| Lutador | O que muda | Situação |
|---|---|---|
| Pullum | Drill Purrus do chão (236 + chute) | aprovado no teste manual em 2026-12-28 |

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

## Outro lutador

O usuário quer ajustar outros lutadores no mesmo sentido: golpes bonitos, mas pouco úteis, e personagens com poucos recursos. Mude um golpe por vez e deixe o resto como está.

1. Meça a frame data e combine o ajuste com o usuário. O método está em [LINKS.md](LINKS.md), "Como medir".
2. Crie `tools/<lutador>_patch_recipe.py` e o cabeçalho, seguindo os da Pullum.
3. Registre um plugin próprio (`explusalpha.patch.<lutador>`) em `character_patches.c`, para ele ter o seu liga e desliga.
4. Acrescente uma `[[feature]]` com `group = "Patches"` e o `[[plugin]]` no manifesto, e a opção em `recomplauncher.json`.
5. Se o código do overlay mudar, acrescente a imagem em `tools/xc_variant_images.py`, atualize `expected_records` e rode `aot/gen_profile.py`.
