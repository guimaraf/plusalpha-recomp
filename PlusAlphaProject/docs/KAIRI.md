# Kairi do EX2 no EX Plus Alpha

> **Estado em 2026-12-29:** golpes, arremessos, supers, níveis 3 e ligações medidos com o robô nos dois jogos. **Falta o teste
> manual do dono do projeto** e a arte dele para o rosto na seleção.

Quarto lutador importado do Street Fighter EX2 Plus (id `0x00`). Entra na própria célula do **Kairi** (`0x00`), segurando Select,
só no Versus offline e com o disco do EX2 do jogador (recurso `ex2-disc`). O Kairi normal não muda.

O processo geral está em [IMPORTAR_LUTADOR_EX2.md](IMPORTAR_LUTADOR_EX2.md) e em
[ROTEIRO_PROXIMO_LUTADOR_EX2.md](ROTEIRO_PROXIMO_LUTADOR_EX2.md). Aqui fica só o que é dele.

## Golpes e comandos

Os nomes são os da lista de golpes do EX2. A folha da pausa mostra estes golpes; ao mudar um comando, atualize-a
([FOLHA_DE_GOLPES.md](FOLHA_DE_GOLPES.md)).

| Golpe | Comando | Barra |
|---|---|---|
| Ryobu | frente + MK, de longe (de perto é arremesso) | |
| Ryujin-Kyaku | baixo + MK ou HK, no ar | |
| Maku-Shihai (teleporte) | 623 (para a frente) ou 421 (para trás) + os três socos ou os três chutes | |
| Shinki-Hatsudou | 236 + soco; a força escolhe a distância da explosão (LP perto, HP longe) | |
| Maryu-Rekkou | 623 + soco | |
| Mouryo-Kasen | 214 + chute, depois trás + chute, duas vezes | |
| Guard Break | soco + chute | 50 |
| Sairou-Kyoushu | 214214 + soco | 50 |
| Shinki-Hatsudou-Kai | 236236 + soco, no ar | 50 |
| Garyu-Messhu | 236236 + chute, no ar | 50 |
| Kyouja-Renbu | LP, LP, frente, LK, HP | 150 |
| Shouki-Hatsudou | 236236 + os três socos | 150 |
| Arremesso com soco / com chute | frente ou trás + MP ou HP / MK ou HK, perto | |

- No chão, 236236 + um soco sai como Maryu-Rekkou (o 623 está dentro do comando), como no EX2.
- O Shouki-Hatsudou gasta a vida do próprio Kairi enquanto dura, como no EX2. Lá ele só sai uma vez por round; aqui não há esse
  limite, porque a barra já limita.

## Cancelamentos

"Visto" = saiu no jogo com o robô em 2026-12-29. As mesmas passagens foram medidas no EX2.

| De | Para | Quando | Visto |
|---|---|---|---|
| normal fraco ou médio | especial | até 6 quadros do começo do golpe | LP, LK, MP e MK em pé ou agachado |
| normal que acertou | super | até 28 quadros (`SUPER_LIMIT_HIT`, a folga do Blanka) | todos os de chão testados, com 2, 3 e 4 quadros por direção |
| normal no vazio ou defendido | super | até 17 quadros, como no EX2 | - |
| Shinki-Hatsudou | Sairou-Kyoushu, Shouki-Hatsudou | depois do acerto | sim |
| Maryu-Rekkou, Mouryo-Kasen | supers aéreos | depois do acerto, no ar | sim |
| Sairou-Kyoushu | supers aéreos | depois do acerto, no ar | sim |

- Os fortes (HP, HK) e o MK em pé só cancelam em super, como no EX2.
- Um normal fraco cancelado no Shouki-Hatsudou não combina: o adversário se recupera antes do primeiro acerto da aura.
- Com 4 quadros por direção, os médios cancelam mas o super chega tarde para combinar; os fortes combinam.
- Os supers esperam até 16 quadros pela próxima direção (`SUPER_STEP`), como os do Blanka.

## Dano

Ryu parado, vida cheia = 200. Plus Alpha no dano padrão; o robô do EX2 joga com a opção de dano "LIGHT", que tira menos.

| Golpe | EX2 (LIGHT) | Plus Alpha |
|---|---|---|
| em pé LP / MP / HP | 3 / 12 / 17 | 5 / 20 / 24 |
| em pé LK / MK / HK | 4 / 12 / 17 | 7 / 20 / 24 |
| agachado LP / MP / HP | 3 / 10 / 15 | 5 / 15 / 20 |
| agachado LK / MK / HK | 3 / 10 / 14 | 5 / 15 / 20 |
| Shinki-Hatsudou / Maryu-Rekkou | 16 / 20 | 24 / 28 |
| Sairou-Kyoushu | 37 em 7 acertos | 67 em 7 |
| Arremesso de soco / de chute | 20 em 5 / 23 | 30 em 5 / 35 |
| Kyouja-Renbu | 99 | 115 |
| Shouki-Hatsudou | 89 em 33 | 114 em 32 (seriam 171) |

Nenhum nível 3 passa de 65% da vida. Por isso os registros 6 e 7 da aura usam níveis de dano menores que os do EX2
(`k_levels_kairi` em `ex2_fighter.c`, `KAIRI_LEVELS` em `ex2_hits.py`).

## Magias e textura

- **Objetos:** as explosões (tipos `0x1D` e `0x1E` do EX2) e a aura do nível 3 (`0x1F`) são os tipos 0, 2 e 4 do overlay dele. Os
  parâmetros do EX2 ficam em `BALL_PARAM`.
- **Aura:** o raio passa de 255, que é o máximo do campo do alpha. O valor inteiro fica em `+0x10A8` do objeto, e o acerto usa até 255.
- **Folha de efeitos:** a seção 4 do PAC vai para `(832, 128 * lado)`. `kairi_finish` troca a imagem pela metade de baixo de
  `PLTEX/KAO_00.DP`, guarda num canto vazio o quadro 32x32 da página comum do EX2 (`MOG16/GEF2.D`) e põe as 32 paletas nas linhas
  96 a 127.

## Vozes

- Banco e falas do EX2 (`PLSND/P00S.PAC`). O cabeçalho de três programas tem `0x1020` bytes, o mesmo dos maiores bancos do alpha.
- **Vitória:** como no EX2, silêncio no fim do round e uma fala do segundo banco (`PLWSND/P00W.PAC`) no fim da partida.

## Memória (lado 1; o lado 2 soma `0x49A00`)

| Faixa | Uso |
|---|---|
| `0x8004A000..0x8004E700` | rotinas dele |
| `0x8004E700..0x8004E800` | falas |
| `0x80044458..0x80047420`, `0x80048190..0x800498DC` | rotinas e tabelas, sobre os golpes e as magias do Kairi do alpha |
| `0x80043060..0x8004334C`, `0x800498F4..0x8004992C` | tabelas |
| `0x80047420..0x80048190`, `0x800498DC..0x800498F4` | vitória do alpha, viva |

Campos do lutador usados além dos comuns: `+0x1354..+0x136C` e `+0x1468..+0x1484`; os rascunhos dos golpes ficam em
`+0x1394..+0x13A8`, os mesmos que os golpes do Kairi do alpha usam. **Nunca** `+0x1370..+0x1393`: o motor guarda ali a posição anterior dos
pontos de acerto.

## Diferenças em relação ao EX2

- Sem as luzes `0x2C`, `0x45` e `0x72` do EX2 (o clarão ao soltar a magia e os anéis da aura), que o alpha não tem.
- As câmeras de arremesso e de super são as do alpha.
- A aura tem uma esfera de acerto em vez de duas; ela percorre as mesmas posições, e o número de acertos é o mesmo (32 contra 33).
- A pose de vitória é a rotina do alpha com as animações do EX2.

## Arquivos

| Arquivo | Papel |
|---|---|
| `extra_mods/extra_characters/kairi/kairi_model.c` | modelo, folha de efeitos |
| `kairi_moves.c`, `kairi_moves_recipe.h` | golpes (cabeçalho gerado por `tools/kairi_moves_recipe.py`) |
| `kairi_voice.c` | vozes e fala de vitória |

## Verificação

```
python tools/kairi_moves_recipe.py check
python -m unittest tools.tests.test_kairi_moves_recipe tools.tests.test_ex2_pair_parity tools.tests.test_xc_variant_images
python tools/xc_probe.py --build-dir <build> --p1 00K --p2 0C --out <pasta> --script <roteiro.json> --mosaic
```
