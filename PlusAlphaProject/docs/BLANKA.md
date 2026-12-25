# Blanka no EX Plus Alpha

> **Primeiro teste manual em 2026-12-25.** Normais e especiais aprovados. Faltam os arremessos e os supers de uma barra:
> ver "Pendências".

## Pendências (teste manual do usuário, 2026-12-25; ainda não corrigidas)

1. **Falta o arremesso com chute.** Hoje só o soco forte arremessa. Tem de haver os dois no chão, como no Hayate: com soco,
   os lutadores ficam nos lados em que estão; com chute, trocam de lado. No EX2 ele só arremessa com soco
   (`0x801AC894`), e o gancho `0x8015DD28` recusa o resto; a regra do usuário prevalece.
2. **O adversário atravessa o chão no fim do arremesso.** Depois que o Blanka solta o Ryu, ele passa pelo chão e volta.
   Causa não investigada.
3. **Os supers de uma barra não saem na mão:** Ground Shave, Jungle Beat e Beast Hurricane. Só a Super Electricity (nível 3)
   saiu. No robô os três saem, com o comando exato e a barra cheia; falta descobrir a diferença para o comando de uma pessoa
   (carga, tempo entre as direções, botão).

Terceiro lutador importado do Street Fighter EX2 Plus (id `0x10`). Entra no slot do **C. Jack** (`0x08`), segurando
Select, só no Versus offline e com o disco do EX2 do próprio jogador (recurso `ex2-disc`, o mesmo do Sagat e do Hayate).
O C. Jack normal não muda.

O processo geral está em [IMPORTAR_LUTADOR_EX2.md](IMPORTAR_LUTADOR_EX2.md) e em
[ROTEIRO_PROXIMO_LUTADOR_EX2.md](ROTEIRO_PROXIMO_LUTADOR_EX2.md). Aqui fica só o que é dele.

## Golpes e comandos

| Golpe | Comando | Barra |
|---|---|---|
| Rock Rush | frente + MP | |
| Amazon River Run | baixo-frente + HP | |
| Surprise Forward / Back | três chutes / trás + três chutes | |
| Electricity | socar 5 vezes; continua enquanto ele soca | |
| Rolling Attack | segurar trás, frente + soco | |
| Back Step Rolling | segurar trás, frente + chute; um soco no ar faz ele voltar | |
| Vertical Rolling | segurar baixo, cima + chute | |
| Guard Break | soco + chute | 50 |
| Ground Shave Rolling | segurar trás, frente, trás, frente + soco (segurar o soco adia a saída) | 50 |
| Jungle Beat | segurar trás, frente, trás, frente + chute | 50 |
| Beast Hurricane | 236236 + soco, no ar | 50 |
| Super Electricity | 236236 + os três chutes | 150 |
| Arremesso (mordida) | frente ou trás + HP, perto | |

- Carga: 40 quadros no Rolling e 49 nos outros (metade no modo em que o jogo já reduz a do C. Jack e a do Guile).
  Baixo-trás carrega as duas direções. São os leitores de carga do próprio alpha.
- Só o HP arremessa: no EX2 a regra é só para ele (`0x801AC894`), porque o MP é o Rock Rush. Gancho `0x8015DD28`.

## Cancelamentos

As regras são as do EX2; a janela e a marca de acerto são do motor (ver o roteiro, etapa 9). "Visto" = saiu no jogo com o
robô, em 2026-12-25.

| De | Para | Quando | Visto |
|---|---|---|---|
| agachado LK | agachado LK | a partir do 9º quadro | sim |
| normal | especial | até 6 quadros do começo do golpe | LK, Rolling; MK, Vertical; MP, Electricity |
| normal | super | até 17 quadros (`0x11`) | LP, Super Electricity; LK, Jungle Beat |
| especial | super | depois de acertar e a partir do 11º quadro | Rolling e Vertical, Beast Hurricane; Rolling e Electricity, Super Electricity |
| super | outro super | idem | Ground Shave, Beast Hurricane (14 acertos) |
| golpe no vazio | super | não cancela | sim |
| golpe defendido | super | cancela | Rolling, Beast Hurricane |

- A volta de um golpe que bateu (estado 13) entra na permissão como o golpe que bateu, como no EX2. É dela que saem os
  supers depois do Rolling, do Vertical e do Ground Shave: no ar, a Beast Hurricane; ao tocar o chão, os outros.
- Ground Shave seguida de Super Electricity não existe em nenhum dos dois jogos: a barra cheia (150) fica em 125 depois da
  primeira, e o super custa 150.
- Medidos no EX2 com os mesmos comandos (2026-12-25): LK em Rolling, MK em Vertical, LP em Super Electricity, Rolling e Vertical
  em Beast Hurricane, Rolling em Super Electricity (120 em 25) e golpe no vazio sem cancelar. Todos iguais aqui.
- O Rolling aceita o soco também ao soltar o botão, como no EX2; por isso um normal de soco seguido de frente já sai
  Rolling. Para emendar o Ground Shave, comece por um chute.

## Dano: EX2 x Plus Alpha

Ryu parado, vida cheia = 200, dano no padrão. EX2 medido na build de análise dele; Plus Alpha, com `tools/xc_probe.py`.

| Golpe | EX2 | Plus Alpha |
|---|---|---|
| em pé LP / MP / HP | 5 / 16 / 22 | 7 / 20 / 24 |
| em pé LK / MK / HK | 5 / 17 / 22 | 7 / 19 / 24 |
| agachado LP / MP / HP | 5 / 13 / 20 | 7 / 15 / 20 |
| agachado LK / MK / HK | 2 / 14 / 18 | 5 / 15 / 20 |
| Rock Rush / Amazon River Run | 16 / 18 | 19 / 20 |
| Arremesso | 40 | 50 |
| Rolling / Vertical / Back Step | 21 / 26 / 26 | 24 / 28 / 28 |
| Electricity (só o choque) | 26 | 27 |
| Jungle Beat | 59 em 11 acertos | 69 em 10 |
| Super Electricity | 120 em 25 acertos | 120 em 25 (defendida: 12) |
| Ground Shave | 51 em 6 acertos, um a cada 6 quadros | 56 em 6, no mesmo ritmo |
| Guard Break | 17 | 20 |
| Beast Hurricane (de perto / só na descida) | 53 em 8 / 8 em 1 | 65 no máximo / 11 em 1 |

O Plus Alpha dá em geral 2 a 4 pontos a mais por acerto, com qualquer lutador: não é ajuste dele.

## Arquivos

| Arquivo | Papel |
|---|---|
| `extra_mods/extra_characters/blanka/blanka_model.c` | esqueleto de 19 ossos, taco do C. Jack desligado, acertos da Super Electricity |
| `blanka_moves.c`, `blanka_moves_recipe.h` | golpes (cabeçalho gerado por `tools/blanka_moves_recipe.py`), arremesso, dano da Super Electricity |
| `blanka_effects.c` | raios, aura, ondas, vítima em negativo, cara de susto |
| `blanka_voice.c` | banco de voz e falas do EX2 |
| `tools/ex2_moves_recipe.py` | motor comum das receitas, tirado da do Hayate (o cabeçalho dele não mudou) |

## O que ele tem de diferente do Hayate

- **Animações pelo id do EX2:** as rotinas somam a força do golpe ao id (`0x31E` + força), e os ids servidos no PAC não são
  seguidos. As rotinas locais `setanim`, `setanim2`, `anim` e `animat` traduzem o id na tabela `ANIM_MAP`.
- **Super Electricity:** no EX2 quem bate é um objeto (`0x8003281C`) com dois pontos que varrem até 640 unidades para cada
  lado. Aqui são seis esferas no osso 0 durante a animação `0x36D`; `super_tick` rearma o acerto a cada 4 quadros e mantém a
  vítima no ar, ao alcance. O dano de cada acerto é o medido no EX2.
- **Vítima do choque:** pisca 2 quadros em 4 com a paleta invertida em cinza e sem iluminação, com raios entre os membros
  (EX2 `+0x17FE`). A paleta invertida sobe no começo do quadro e a normal volta no fim, dentro da própria lista de desenho:
  a VRAM termina sempre normal, e savestate e fim de luta não precisam de limpeza.
- **Corrida de quatro apoios** (`0x306` a `0x308`), quando os dois se afastam demais e o jogo puxa o lutador.

## Memória (lado 1; o lado 2 soma `0x49A00`)

| Faixa | Uso |
|---|---|
| `0x8004A000..0x8004E700` | rotinas dele |
| `0x8004E700..0x8004E800` | falas |
| `0x80043060..0x80043428`, `0x800444C0..0x80044A00` | tabelas dele, sobre os golpes do C. Jack |
| `0x80044A00..0x80047800` | pacotes de raios, aura e ondas |
| `0x80047808..0x800479FC` | vitória do C. Jack, viva |
| `0x80047A80..0x80048380` | paletas da vítima do choque, sobre os objetos do C. Jack (entradas `+0x28` e `+0x2C` zeradas) |

## Defeitos encontrados e corrigidos

1. **Nenhum efeito aparecia:** o runtime aceita um só retorno de vblank por plugin, e o Hayate já usava o dele. O contador
   agora é do núcleo (`xc_vblanks`).
2. **Sem raios na vítima:** o endereço do gancho (`0x8015F63C`) não estava em `mod_instruction_sites`. O runtime não avisa.
3. **Super Electricity com 3 acertos:** a pausa e a força do registro jogavam a vítima para longe.
4. **Super Electricity defendida com dano cheio:** o gancho de dano também vê o desgaste; o bit `0x10` de `+0x70` separa.
5. **Ground Shave com 81 de dano, um acerto a cada 2 quadros:** a pausa de quem acerta vem da classe no byte 8 do registro, e
   a classe 9 é 5 quadros no EX2 e 0 no alpha. O gancho `0x80152180` devolve os 5 quadros só para ele. A linha de dano do
   registro `0x41` passou de 3 para 2, porque o alpha reduz menos o dano ao longo do combo.
6. **Um trecho interpretado por lado:** a cauda comum das rotinas de animação. Ver [NATIVO_VARIANTES.md](NATIVO_VARIANTES.md).

## Diferenças em relação ao EX2

- As câmeras de arremesso são as do alpha.
- O som do choque (`0x17` do EX2) não existe no alpha; toca o `0x0C`, o mais parecido por espectro.
- Sem o clarão do Guard Break e sem o aumento do dano sofrido durante o Rolling.
- A CPU não tem os golpes dele estudados: o mod é só para o Versus entre duas pessoas.

## Conferido no jogo (2026-12-25)

- Normais, especiais, supers, arremesso e links com o robô, contra o Ryu; sem travar e com os saves intactos.
- Blanka no lado 2 e Blanka contra Blanka: mesmos golpes, arremesso com 50 dos dois lados.
- C. Jack normal (roupa 3) contra o Blanka: golpes, supers e a skin dele continuam certos.
- Nocaute dado e sofrido, pose de vitória e round seguinte.
- Nenhum trecho do overlay interpretado, no lado 1.

## Verificação

```
python tools/blanka_moves_recipe.py check
python -m unittest tools.tests.test_blanka_moves_recipe tools.tests.test_ex2_pair_parity tools.tests.test_xc_variant_images
python tools/xc_probe.py --build-dir <build> --p1 08B --p2 0C --out <pasta> --script <roteiro.json> --mosaic
```
