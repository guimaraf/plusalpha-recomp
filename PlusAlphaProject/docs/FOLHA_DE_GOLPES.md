# Folha de golpes dos lutadores extras (Command List)

A folha de golpes da pausa (Start → **Command List**) mostra os golpes do Sagat, da Evil Sakura, do Hayate, do Blanka e do Kairi do EX2 quando
eles estão em jogo. Antes ela mostrava a do dono da casa: Ryu, Sakura, Hokuto e C. Jack. Vale por lado: um Ryu normal contra o
Sagat vê a folha do Ryu, e o Sagat a dele. Faz parte do mod **Extra Characters** (só no Versus offline).

## Receita: dar a folha a um lutador novo

Não é preciso desenhar nada. A tela é montada pelo jogo a partir de texto e de códigos de ícone. Os comandos rodam na pasta
`PlusAlphaProject/`.

1. **Levante os golpes que existem no port.** A fonte é a tabela "Golpes e comandos" do guia do lutador (ex.:
   [BLANKA.md](BLANKA.md)), não a folha do jogo de origem: um comando pode ter mudado na adaptação (o Tiger Cyclone é
   236236 + chute aqui e 214214 + soco no EX2). Os nomes oficiais do EX2 saem de `tools/model_view2/ex2_moves.py`.
2. **Escreva o bloco** em `FIGHTERS`, no arquivo `tools/command_list_recipe.py`, na ordem golpes únicos, especiais e supers:

   ```python
   "blanka": ("BLANKA", [
       (MOVE, "Rock Rush", "6 + M P"),
       (SPECIAL, "Rolling Attack", "4 charge 6 + P"),
       (SUPER, "Super Electricity", "236 236 + K K K lv3"),
   ]),
   ```

   O bloco acima é um trecho; a lista precisa de pelo menos 4 linhas. O primeiro texto é o título grande. Cada linha é o tipo, o nome e o comando, com as palavras da tabela abaixo.
3. **Gere e confira:**

   ```
   python tools/command_list_recipe.py header
   python tools/command_list_recipe.py check
   python tools/command_list_recipe.py show
   ```

   A ferramenta recusa o que não cabe na tela e diz qual linha corrigir.
4. **Ligue o lutador** em `extra_mods/extra_characters/command_list/command_list.c`:
   - uma linha em `cl_fighter`: `if (<lutador>_side_live[side]) return CL_<LUTADOR>;`. Uma variante que não troca o modelo,
     como a Evil Sakura, usa `xc_loading(side, XC_<VARIANTE>)`, depois das outras;
   - o contador `"cl.<lutador>"` em `cl_counter`, na mesma ordem de `FIGHTERS`.
5. **Teste:** `python -m unittest tools.tests.test_command_list_recipe`. Ele acusa cabeçalho velho, lutador não ligado e contador
   fora de ordem.
6. **Compile e veja no jogo:** `python tools/auto_session.py build --reuse-build <build-auto-...>`, Versus com o lutador, pausa, Command List. Role até o fim, nos dois lados, e
   repita com o dono da casa normal do outro lado. O contador `cl.<lutador>` (`mod_counters`) tem de subir.

Os ganchos são os mesmos para todos: `game.toml` e `CMakeLists.txt` não mudam com um lutador novo.

### Palavras do comando

Direções como no teclado numérico, com o lutador olhando para a direita.

| Palavra | O que aparece | Largura |
|---|---|---:|
| `P` `K` | soco, chute (`P P P` são os três) | 16 |
| `L` `M` `H` | fraco, médio, forte; vem antes do botão: `H P` | 16 |
| `+` `(` `)` | os próprios sinais | 16 |
| `2` `3` `4` `6` `8` | baixo, baixo-frente, trás, frente, cima | 16 |
| `236` `214` `623` `421` | magia, magia para trás, Shoryuken, Shoryuken invertido | 16 |
| `63214` `41236` `360` | meia-lua para trás, meia-lua para a frente, giro | 16 |
| `23` | baixo, baixo-frente (fim de `236 23`, como nas folhas originais; hoje nenhum extra usa) | 15 |
| `64` | trás, frente (fim da carga dupla: `4 charge 6 64 + P`) | 16 |
| `or` | OR | 32 |
| `press` … `rapidly` | "Press P rapidly" | 40 e 48 |
| `charge` | "Charge" | 48 |
| `air` | "In the air" | 64 |
| `lv3` | "Lv3 only", no fim da linha | 64 |
| `airthrow` | "Air Throw", entre parênteses | 64 |
| `multiple` | "Multiple Commands", entre parênteses | 80 |

### Limites da tela

| Item | Limite |
|---|---|
| Comando | 11 ícones e 216 pixels de largura |
| Nome do golpe | 27 caracteres, sem acento |
| Título | 12 letras |
| Lista | pelo menos 4 linhas (a tela mostra 4 por vez e rola); até 512 bytes no total (a maior de hoje usa 411) |

### Convenções

- **Cores:** `MOVE` é azul (golpe único), `SPECIAL` é verde e `SUPER` é vermelho. Super que só sai com três barras
  termina com `lv3`, como o Shungoku-Satsu do Akuma na folha original. Confira o gasto no jogo antes de marcar: o Shungoku-Satsu da
  Sakura gasta uma barra e não leva o aviso; o da Evil Sakura é de nível 3 desde 2027-01-01 e leva.
- **Guard Break não entra**, como nas folhas originais.
- Para ver como uma folha original escreve um comando, olhe no jogo ou leia os 11 ícones da linha. `movelist` (`tools/model_view/moves.py`)
  lê só os 7 primeiros, e comandos longos, como o Shungoku-Satsu, saem cortados.
- Continuação opcional que não cabe na linha fica de fora (o soco no ar do Back Step Rolling) e continua no guia do lutador.

## Como o jogo monta a folha

- `0x8018B360` desenha um lado por quadro. O lado chega em `a0`, e o id do lutador sai de `0x801D4EA2 + lado * 0x1528`.
- **Lista:** `0x801B7CCC + 4 * id` tem o ponteiro. Cada linha tem 16 bytes: tipo (0 especial, 1 super, 2 golpe único), até 11
  ícones terminados em `0xFF` e o ponteiro do nome. Uma linha com tipo `0xFF` encerra. Este é o único leitor da tabela.
- **Título:** `0x801B6AAC + 8 * id`, texto na fonte de 18 pixels (`0x801252A8`). A escolha de missões do Expert Mode também lê esta
  tabela (`0x8018AC84`); o mod não mexe nela, porque o Expert não tem os lutadores extras.
- **Ícones:** `0x801B7D34 + 8 * código`: u, v, largura e altura no atlas. Largura ou altura negativa espelha.
- **Garuda e Garuda EX** têm ids e listas próprios (`0x15`, 11 golpes; `0x0B`, 12). O golpe a mais é o "Gen", três socos.

## Como o mod troca a folha

O lutador extra usa o id do dono da casa, então a troca é feita no índice somado às tabelas, e só no lado dele:

| Gancho | O que faz |
|---|---|
| `0x8018B3E8` | grava a folha na parte livre da pilha, abaixo da rotina, e aponta a leitura da lista para ela |
| `0x8018BF34`, `0x8018BFCC` | título: medida e desenho; só trocam se a lista em uso for a nossa |

- **Por que na pilha:** a folha só é lida enquanto a rotina roda, e o que está abaixo de `sp` não é de ninguém. Não há o que devolver, o
  mod não guarda estado e os savestates não mudam de formato. As rotinas chamadas usam até 120 bytes; o mod pula 256. A luta roda
  numa pilha com topo em `0x801FE400` (criada em `0x801014DC`), e a rotina da folha, em `0x801FE2D0`; se um dia ela rodar em outra pilha, o
  mod não grava, mostra a folha do dono da casa e conta em `cl.write_failed`.
- **O que foi descartado:** emprestar o buffer `0x80020800` e devolver no fim da rotina. O quadro às vezes termina no meio do
  desenho, e um savestate desse instante guardaria a folha no buffer do jogo.
- Os outros modos e o online continuam com as folhas do jogo.
- Contadores: `cl.sagat`, `cl.esaku`, `cl.hayate`, `cl.blanka` e `cl.write_failed`.

Depois de abrir o jogo de novo e carregar um savestate de luta, a folha da Evil Sakura volta a ser a da Sakura, como já acontece com
o nome na HUD: a variante dela só é conhecida pela escolha na seleção. Os outros três são reconhecidos pelo modelo na RAM.
