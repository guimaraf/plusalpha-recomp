# Links de golpes: como medir, como mudar

Guia para melhorar o jogo de um lutador ligando um golpe normal em outro. Os primeiros casos são da Evil Sakura, aprovados no teste manual em 2026-12-27: soco fraco em pé, chute fraco em pé e Shouoken; e Shouoken em Haru-Ichiban. A conferência dos links de um lutador importado do EX2 continua na etapa 9 do [ROTEIRO_PROXIMO_LUTADOR_EX2.md](ROTEIRO_PROXIMO_LUTADOR_EX2.md).

## Os três jeitos de ligar dois golpes

| Jeito | O que muda | Quando usar | Cuidado |
|---|---|---|---|
| **Cadeia** | uma linha de 12 bytes diz que o golpe A pode ser cortado pelo golpe B a partir de um quadro | um golpe rápido em outro; é o caminho mais contido | também sai se o golpe A errar ou for defendido |
| **Mais tempo de dano** | o adversário fica preso por mais quadros | quando o link certo é soltar A inteiro e depois B | abre combo de A com **todos** os golpes, não só com B |
| **Partida mais rápida** | o golpe B encosta antes | faltam 1 ou 2 quadros | muda o golpe B em toda situação, não só no combo |

Comece medindo. A conta é: `quadros que faltam = quadro em que B encosta - quadro em que o adversário se solta`.

## Como o motor decide

### Cadeia de normais (`0x8015D584`)

Cada golpe normal tem um handler no overlay do lutador, numa tabela de 18 ponteiros (`0x800430E0` na Sakura) na ordem LP, MP, HP, LK, MK, HK em pé, os mesmos seis agachado e os seis no ar. O handler que permite cadeia chama `0x8015D584(lutador, linha)` uma vez por linha:

| Bytes | Campo |
|---|---|
| `+0` s16 | quadro mínimo da animação atual (`+0x1DA` do lutador) |
| `+2` u16 | botão nos bits baixos e direção nos bits `0xF000`: `0x4000` = segurando para baixo; 0 = nem para cima nem para baixo |
| `+4` u8 | postura do golpe novo (0 em pé, 1 agachado) |
| `+6` s16, `+8` s16 | animação do golpe novo e quadro inicial |
| `+10` u8 | id do golpe novo (`+0x1517`): 0 LP, 1 MP, 2 HP, 3 LK, 4 MK, 5 HK; agachado soma 6 |

Botões (`+0x14FE`): LP `0x800`, MP `0x100`, HP `0x080`, LK `0x400`, MK `0x200`, HK `0x040`.

- O botão é lido **no quadro em que é apertado**. Não há memória: apertar antes do quadro mínimo não faz nada.
- A função não pergunta se o golpe acertou.
- Ao encadear, o contador de cancelamento (`+0x1521`) volta a 0. Por isso o golpe novo cancela em especial e super como se tivesse saído sozinho.

### Normal em especial ou super (`0x8015D718`)

Aceita enquanto `+0x1521 & 0x7F` for no máximo o limite pedido (6 nos especiais). O contador para durante a pausa do acerto. As regras de especial e super estão na etapa 9 do roteiro.

## O que cada lutador já tem

Lido dos overlays do disco (lado 1). **No elenco inteiro só os golpes fracos encadeiam, e só em golpe do mesmo tipo: soco em soco, chute agachado em chute agachado.** O número é o quadro mínimo.

| Lutador | LP em pé vira | LP agachado vira | LK agachado vira |
|---|---|---|---|
| Kairi, Allen, Garuda EX, Ryu, Ken, Akuma, Shin Akuma, Evil Ryu, Garuda, Sakura | LP e LP agachado (7) | LP e LP agachado (7) | LK agachado (9) |
| C. Jack | LP e LP agachado (7) | LP e LP agachado (7) | nada |
| Darun, Skullomania, Chun-Li, Shin Bison, M. Bison | LP e LP agachado (8) | LP e LP agachado (8) | nada |
| D. Dark, Blair, Cycloid-γ, Cycloid-β | LP e LP agachado (7) | LP agachado (7) | LK agachado (9) |
| Pullum, Guile | LP e LP agachado (7) | LP agachado (7) | nada |
| Hokuto, Bloody Hokuto | LP (6) | nada | LK agachado (9) |
| Zangief | LP agachado (6) | nada | nada |
| Dhalsim | nada | nada | nada |

Onde o LP em pé e o LP agachado viram os mesmos dois golpes, veja se o overlay tem duas cópias das linhas: é o espaço que a Evil Sakura aproveitou.

Os lutadores extras do EX2 usam o overlay de um lutador do disco, com partes trocadas. Meça no jogo antes de confiar na linha do hospedeiro.

## Como medir

Use o jogo oculto, com o lutador contra o Ryu, e leia os dois lados quadro a quadro pela porta de debug.

1. Abra o par com `tools/xc_probe.py` e `--keep-open`. Só comece quando o script disser que o jogo foi mantido aberto. Mandar comandos antes disso estraga a abertura.
2. Marque as janelas com `set_snapshot` e leia com `read_frame_ram_range`. **São só 4 janelas de 128 bytes.** As que bastam: `+0x14C0` e `+0x1D0` de cada lutador (`0x801D4EA0`; o lado 2 soma `0x1528`).
3. Campos: modo `+0x1512` (`0x12` normal, `0x13` especial ou super, `0x1C` tomando dano, `0x14` e `0x16` **defendendo**), golpe `+0x1517`, vida `+0x1514`, contador `+0x1521`, animação `+0x1D6` e quadro `+0x1DA`.
4. Meça cada golpe sozinho: quando encosta, quando o atacante se solta e quando o adversário sai do modo `0x1C`.
5. Meça a sequência com **o adversário defendendo logo depois do primeiro acerto**. Se o segundo golpe tira vida mesmo assim, o combo é verdadeiro. Sem a defesa, um buraco de poucos quadros passa por combo. **Olhe o modo, e não só a vida:** especial defendido também tira vida, pelo desgaste. Só vale como combo o acerto em que o adversário está no modo `0x1C`.
6. Varie o quadro do aperto, um a um, para saber a folga do jogador.
7. Varie a distância até o alcance máximo do primeiro golpe.
8. Teste a continuação (especiais por força, super), o golpe no vazio, o golpe defendido e o adversário agachado.
9. Repita com o lutador no lado 2. O robô de rota só move o lado 1; no lado 2 os botões vão por `press`, e iniciar uma rota apaga o que o `press` do lado 2 estava segurando.

**Protótipo sem compilar:** carregue o savestate da luta e grave a linha e o código novos na RAM com `write_ram`. O savestate desfaz tudo, então grave de novo a cada carga. Só passe para a receita depois que o protótipo funcionar.

## Evil Sakura: soco fraco, chute fraco, especial

### O que se mediu no jogo original

| Medida (quadros) | Valor |
|---|---|
| soco fraco encosta depois de começar | 2 |
| ela se solta antes do Ryu | 2 |
| chute fraco encosta depois de começar | 4 |
| melhor caso do chute depois do soco inteiro (contando do início da captura) | o Ryu se solta no 24, o chute encosta no 27 |

O chute precisaria encostar até o 23. Faltavam 4 quadros, o tamanho da partida dele, então acelerar o chute não resolvia. Aumentar o tempo de dano do soco ligaria o soco em tudo. A escolha foi a cadeia.

### O que mudou

- **Linha nova:** quadro mínimo 5, LK sem segurar para baixo, animação `0x201`, golpe 3. Dano, velocidade e tempo de dano não mudaram.
- **Quadro mínimo 5, e não 7:** com 7 o aperto tinha 4 quadros de folga; com 5, cerca de 6. O soco acerta no quadro 2, então ele sempre aparece.
- **Sem gastar espaço:** uma rotina extra não cabia, porque faltava lugar para as poses do chute forte. O overlay tinha duas cópias das mesmas duas linhas, e três handlers vizinhos quase iguais: soco fraco em pé, soco fraco agachado e chute fraco agachado. Agora os três dividem uma rotina (`walk`), que percorre as linhas a partir da que cada um indica. Sobrou lugar para a linha do chute e para o atalho do Haru-Ichiban, abaixo.
- **Só a Evil Sakura:** a receita é aplicada no lado que confirmou a variante, com guarda da palavra original em cada escrita. A Sakura normal não muda.

| Endereço (lado 1; lado 2 soma `0x49A00`) | Conteúdo |
|---|---|
| `0x800431E8` | linha LK em pé (nova) |
| `0x800431F4` | linha LP agachado (original) |
| `0x80043200` | linha LP em pé (original) |
| `0x80043210` | linha LK agachado (veio de `0x80043218`) |
| `0x80044618..0x8004475C` | os três handlers, a rotina comum e o atalho (`LINK_LABELS` na ferramenta) |

A rotina para na linha cujo endereço termina em 0 (máscara `0xC`), nos dois lados. `link_words` confere isso; se as linhas mudarem de lugar, o teste tem de mudar junto.

### Resultado

Com o Ryu defendendo depois do primeiro acerto, no protótipo:

| Sequência | Resultado |
|---|---|
| LP, LK | combo, 13 de 200 de vida, em todas as distâncias medidas |
| LP, LK, Shouoken fraco, médio e forte | combo |
| LP, LK, Shunpukyaku, nas três forças | **não é combo**: chega cerca de 3 quadros depois de o adversário se soltar; ele pode defender |
| LP, LK, Hadouken | **não é combo**: cerca de 8 quadros depois |
| LP, LK, 236236 + soco | combo |
| LP, LP, LK, Shouoken forte | combo |
| LP, LP, LP, LK | o terceiro soco já não alcança |
| LP defendido ou no vazio, LK | o chute sai |
| LP, LK segurando para baixo | não encadeia |

**Na build compilada**, com o Ryu trocado pela outra Sakura:

| Caso | Evil Sakura (lados 1 e 2) | Sakura normal (lados 1 e 2) |
|---|---|---|
| LP, LK | combo | o chute não sai |
| LP, LK, Shouoken forte | combo, 53 de 200 | o Shouoken sai, sem combo |
| LP, LK, Shunpukyaku forte | o Shunpukyaku sai e é defendido | o Shunpukyaku sai e é defendido |
| LP em LP, LP em LP agachado, LP agachado em LP agachado | continuam | continuam |

Uma ou outra repetição do robô no lado 2 perdeu o segundo soco. Num desses casos o botão caiu 13 quadros depois do primeiro, antes do quadro 7 da animação, e a regra original recusa. Não se achou trecho interpretado nos overlays dos dois lutadores.

**No teste manual do usuário:** o combo sai dos dois lados, sem dificuldade, inclusive entrando com chute forte no ar: chute forte no ar, LP, LK, Shouoken.

**Correção de 2026-12-27:** a primeira versão deste documento dava Shunpukyaku e Hadouken como combo. O medidor contava a vida perdida na defesa como acerto.

## Evil Sakura: Shouoken em Haru-Ichiban

Pedido e aprovado no teste manual em 2026-12-27. Aqui o cancelamento **já existia** e parecia impossível.

### Por que parecia impossível

Quadros contados do começo do Shouoken:

| Força | Acertos | Sai do chão | O Haru precisa começar até |
|---|---|---|---|
| fraco | 4 | 18 | nunca: o único acerto já joga o adversário para cima |
| médio | 9, 14, 18, 22, 27 | 32 | antes do 27 |
| forte | 10, 14, 18, 22, 26, 30 | 34 | antes do 30 |

O último acerto lança o adversário. Se o Haru começa depois dele, ainda no chão, ele sai, gasta a barra e erra. O comando `214214 + chute`, começado logo depois do Shouoken forte, termina assim:

| Quadros por direção | O Haru começa em | Resultado |
|---|---|---|
| 2 e 3 | 17 e 21 | combo |
| 4 | 29 | no limite |
| 5 | 33 | sai e erra |
| 6 | não sai | nada |

### O que mudou

Durante o Shouoken médio ou forte, **`214 + chute` vale como o Haru-Ichiban**. O Shunpukyaku já era recusado nesse momento, então o comando estava livre. As condições:

- o Shouoken acertou (a permissão do motor, com limite `0xF`);
- ainda falta o último acerto: quadro da animação menor que 18 no médio e 20 no forte;
- ela ainda está no chão: postura `+0x1513` igual a 0 (desde 2027-01-01);
- há uma barra (`0x32`). O próprio Shouoken dá barra ao sair e ao acertar, e isso conta.

O comando completo continua igual, e fora do Shouoken `214 + chute` é o Shunpukyaku.

O teste (`haru_cmd`) lê o comando em todos os quadros, no registro livre `+0x136C`, depois do teste do Shakunetsu. As condições vêm depois (`haru_go`), e o começo do golpe é o do próprio jogo (`0x80044A84`).

### Resultado, na build compilada

| Sequência | Resultado |
|---|---|
| Shouoken médio e forte, `214 + chute` com 3, 5 e 7 quadros por direção | 6 acertos do Haru, em combo |
| LP, LK, Shouoken forte, `214 + chute` | combo, 71 de 200, também nas distâncias 180 e 240 |
| LP, LP, LK, Shouoken forte, `214 + chute` | combo, 72 de 200 |
| Shouoken fraco, `214 + chute` | o Haru não sai e a barra não é gasta |
| `214 + chute` parado | Shunpukyaku |
| Evil Sakura no lado 2: LP, LK, Shouoken forte ou só o médio, `214 + chute` | mesmos resultados |
| Sakura normal: Shouoken forte, `214 + chute` | nada muda: só o Shouoken |

**Correção de 2027-01-01:** o Haru-Ichiban saía no ar. No quadro 21 a Sakura sobe (`+0x1513` = 3) e, no alto do pulo, a animação passa para a `0x31A` e o quadro volta a 0. A condição "quadro menor que 18 ou 20" valia de novo na descida, com a permissão do acerto ainda ativa. O teste original do comando completo recusa no ar; o atalho não tinha essa checagem. Agora `haru_cmd` lê modo e postura juntos, em `+0x1512`, e exige modo `0x13` com postura 0. É a troca de uma instrução, sem gastar espaço. **Ao usar o quadro da animação como limite, confira também qual é a animação ou a postura.**

**A lição para os próximos:** antes de criar um cancelamento, veja se ele já existe e se o comando cabe na janela. Compare o quadro em que o comando termina, em velocidade de mão, com o último quadro que ainda combina.

## Roteiro para o próximo lutador

1. Combine com o usuário a sequência, com os botões e a postura de cada golpe.
2. Meça os golpes e faça a conta dos quadros que faltam.
3. Veja se o segundo golpe já cancela em especial. Se não cancela, a cadeia sozinha não completa o combo.
4. Ache o handler do primeiro golpe na tabela de 18 ponteiros e as chamadas a `0x8015D584`.
5. Faça o protótipo na RAM (linhas e tabelas; instrução trocada na RAM é ignorada, porque roda a versão compilada) e repita as medições da seção "Como medir".
6. Ache o espaço, nesta ordem: linha repetida, handlers iguais que podem dividir uma rotina, handler reescrito no mesmo tamanho, área livre da receita.
7. Passe para a receita, com guarda da palavra original. Rode o `header` da ferramenta e `python aot/gen_profile.py`, para o código novo ser compilado. Rotina alcançada só por `j`, e o destino de um salto para o meio de código do jogo, precisam de entrada em `EXTRA_ENTRIES` (`tools/xc_variant_images.py`); senão rodam no interpretador. `test_xc_variant_images.py` guarda o número de escritas da Evil Sakura.
8. Escreva os testes: a cadeia nova sai, as antigas ficam iguais, e o personagem original não muda. Molde: `test_standing_light_punch_chains_into_standing_light_kick` e `test_original_light_chains_stay_as_on_the_disc`, em `tools/tests/test_evil_sakura_recipe.py`, que rodam a `0x8015D584` real do executável.
9. Compile, meça de novo nos dois lados e entregue o jogo aberto para o teste manual.

**Lutador original do disco:** o primeiro é a Pullum, no mod Character Patches ([PATCHES.md](PATCHES.md)), que só vale no Versus offline e tem liga e desliga por lutador no launcher. Levar um patch para Arcade, CPU ou online exige outra decisão: no online, os dois lados precisam ter a mesma mudança.
