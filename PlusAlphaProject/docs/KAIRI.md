# Kairi do EX2 no EX Plus Alpha

> **Estado em 2026-12-29:** golpes, arremessos, supers, níveis 3 e ligações medidos com o robô nos dois jogos; ajustes, resistência e tela do
> Kyouja-Renbu aprovados pelo dono do projeto. O rosto da seleção e as texturas das três roupas, artes dele, entraram no mesmo dia e
> foram aprovadas por ele.

Quarto lutador importado do Street Fighter EX2 Plus (id `0x00`). Entra na própria célula do **Kairi** (`0x00`), segurando Select,
só no Versus offline e com o disco do EX2 do jogador (recurso `ex2-disc`). O Kairi normal não muda.

O processo geral está em [IMPORTAR_LUTADOR_EX2.md](IMPORTAR_LUTADOR_EX2.md) e em
[ROTEIRO_PROXIMO_LUTADOR_EX2.md](ROTEIRO_PROXIMO_LUTADOR_EX2.md). Aqui fica só o que é dele.

Na seleção, na barra de vida e na folha de golpes ele aparece como **Kairi X2** (pedido do usuário em 2026-12-29), para não se confundir com o
Kairi do jogo. O rosto da seleção é arte do dono.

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

## Chamas nas mãos

Com uma barra ou mais (`+0x1515` ≥ 50) as duas mãos ficam em chamas azuis, como no EX2. Pedido do usuário em 2027-01-01, aprovado
por ele no mesmo dia, comparando com o EX2. O efeito é só imagem.

- **No EX2:** objeto do overlay (`0x800355AC`, passo `0x8003585C`, 3.484 bytes). A cada 3 quadros nasce uma chama por mão (ossos 7 e 11, `0x23` à
  frente). Ela vive 18 quadros: desce um pouco, sobe, estica, fica para trás da mão e escurece. São até 5 por mão, cada uma um retângulo aditivo de 76
  unidades de largura, que nasce com 83 de altura e cresce, com um de 7 desenhos de 18x24. O brilho dobra a cada barra.
- **Aqui:** `kairi_hands.h` tem os números e `kairi_hands.c` desenha, porque a rotina do EX2 não cabe nos 2.552 bytes que sobravam.
- **Textura:** os 7 desenhos (`MOG16/GEF2.D`, `0x5080`) vão para uma faixa vazia da página do corpo dele, texels (0, 226) a (125, 249), que nenhum
  polígono usa. A paleta (`MOG16/GAME.PAL`, linha 9) vai para a linha 125 da folha de efeitos. As duas vêm com o PAC dele, então não dependem do
  adversário nem do cenário. **Uma repintura do corpo não pode usar essa faixa** (`test_kairi_hands.py` confere).
- **Quando apagam:** sem barra, durante a aura do Shouki-Hatsudou e nos modos `0x1A`, `0x1C` e `0x1D`, como no EX2. Lá a aura as apaga até o fim do
  round, porque só pode ser usada uma vez; aqui ela pode ser repetida, e as chamas voltam com a próxima barra.
- **Medido nos dois jogos:** com 49 de barra, nenhuma; com 50, 100 e 150, 10 quadrados por lutador.
- **Contadores:** `kairi.hands_texture` (uma vez por roupa montada); `kairi.hands_no_texture` deve ficar ausente.

## Sem faíscas no olho

O EX2 solta faíscas vermelhas do olho dele (objeto `0x80032D50`, desenho em `0x80034E84`). Elas entraram em 2027-01-02 (`5d9da33`) e **saíram no mesmo
dia, por escolha do usuário**: aqui pareciam um olho vermelho o tempo todo, e as chamas das mãos bastam. Não recolocar sem pedido.

## Cabelo comprido

Ele tem um cabelo longo que balança nas costas, como no EX2. Faltava desde a importação: no EX2 a peça não está no modelo, é montada pelo código, e
não foi notada. Não era falta de espaço. Pedido do usuário em 2027-01-02. O cabelo é só imagem: não acerta nem é acertado.

- **No EX2:** um objeto do overlay (`0x80032D50`). Cinco pontos em quatro elos de 64 unidades, presos à nuca, o ponto `(-26, 0, -50)` do
  osso 3. A cada quadro (`0x80033240`) cada ponto cai, é empurrado para fora de duas esferas de raio 80 no peito (osso 2) e volta à distância do
  anterior. Para no chão e no clarão dos supers.
- **Aqui:** `kairi_hair.h` tem os números, e `kairi_links` (`kairi_model.c`) move os elos. O desenho é pele do modelo sobre quatro ossos próprios
  (24 a 27), como o rabo de cavalo do Hayate: `kairi_cloth` em `ex2_fighter.c` e `kairi` em `ex2_extra_cloth.py`, com paridade testada.
- **Arredondamento:** o EX2 trabalha com números inteiros e sempre arredonda para baixo. Sem repetir isso, o cabelo parava até 39 unidades fora do lugar.
  Com isso, parado, andando e correndo, ele fica a no máximo 11 das 256 unidades do comprimento. O teste usa uma gravação do EX2
  (`tools/tests/kairi_hair_ex2.txt`).
- **Faces:** o EX2 desenha só as duas de fora, e dos dois lados. O alpha esconde a face que olha para trás, então o lado das costas tem mais quatro.
- **Textura:** os 16x16 texels originais, em (240, 112), também são pele. O desenho vai para o canto vazio (212, 132) da página (`MOVED`), com as cores do
  cabelo da cabeça que o dono pintou. **Uma repintura do corpo não pode usar esse canto.**
- **Espaço:** 12 polígonos, 1.248 bytes dos 6.968 que sobravam na área de desenho.

## Pontas da faixa da cintura

Duas pontas pretas na frente da calça, também montadas pelo mesmo objeto do EX2 (`0x800347B4`). Pedido do usuário em 2027-01-02.

- São duas tiras de três pedaços, de 10 unidades de largura, paradas no quadril (osso 12): acompanham o corpo, sem física própria, como no EX2.
- **Aqui:** são pele do modelo (`BELT` em `ex2_extra_cloth.py`, `kairi_cloth` em `ex2_fighter.c`), cada pedaço nos dois lados: 12 polígonos, 1.248 bytes.
- **Cor:** um texel só, (64, 111), preto no EX2. A textura do dono não o mostrava, e ele fica com a cor original (`keep`). **Uma repintura do corpo não
  pode usar esse texel.**

## Textura do corpo

As três roupas foram repintadas pelo dono (2026-12-29) e passam por `tools/ex2_texture_recipe.py` (lutador `kairi`), no modo por paleta: cada
uma das paletas 0 a 5 recebe só as cores que usa. `kairi_finish` aplica a textura antes da folha de efeitos.

- **Recortes:** os PNGs vieram sem transparência e com as 16 cores ocupadas. Os 380 texels que o EX2 deixa transparentes (327 nas pontas da franja,
  53 na barra rasgada da calça) continuam transparentes (`cutout`); sem isso a franja viraria uma faixa inteira.
- **Cabelo da roupa 3:** no EX2 é preto; na arte do dono é branco, como nas outras.
- **Contadores:** `kairi.texture_applied` (uma vez por roupa montada); `kairi.texture_guard_fail` deve ficar ausente.

## Vozes

- Banco e falas do EX2 (`PLSND/P00S.PAC`). O cabeçalho de três programas tem `0x1020` bytes, o mesmo dos maiores bancos do alpha.
- **Vitória:** como no EX2, silêncio no fim do round e uma fala do segundo banco (`PLWSND/P00W.PAC`) no fim da partida.

- **Contra as magias do jogo:** o Shinki-Hatsudou estoura na altura do Hadouken (-305 contra -304), mas pelas regras do EX2 só choca por
  5 quadros e com raio 40, e a magia do outro passava por dentro (retorno do usuário em 2026-12-29). `kairi_ball_shock.h` faz o estouro
  valer enquanto está na tela, com raio 96 (`KBS_RADIUS`), só na passada de magia contra magia. O acerto no lutador não muda.
- **Som dos normais com a barra cheia:** o EX2 troca o som do golpe (`0x0A`) pelo `0x2A` (`0x8002E0C4`). No alpha o `0x2A` é a água do cenário do
  D. Dark, e era ela que tocava (retorno do usuário em 2027-01-02). Por escolha dele, aqui fica sempre o som comum. Os números de som do EX2
  passam direto para a tabela do alpha: num lutador novo, confira cada um.
- **Fala em laço:** o Shouki-Hatsudou toca a fala `0x12` do EX2, que repete sem parar. O objeto da aura reserva a voz da SPU
  (`voice_next`: 4 a 7 no lado 1, 8 a 11 no 2) e a desliga quando a aura encolhe ou some (`0x801A34E8`, `SsUtKeyOffV`). Se o
  adversário cai dentro da aura, o jogo apaga a magia no começo do replay sem passar por ali; nesse caso `kairi_voice_vblank`
  (`kairi_voice.c`) solta a voz, e conta `kairi.loop_cut`. Sem isso o som seguia pelo replay (retorno do usuário em 2026-12-29).

## Memória (lado 1; o lado 2 soma `0x49A00`)

| Faixa | Uso |
|---|---|
| `0x8004A000..0x8004E700` | rotinas dele |
| `0x8004E700..0x8004E800` | falas |
| `0x80044458..0x80047420`, `0x80048190..0x800498DC` | rotinas e tabelas, sobre os golpes e as magias do Kairi do alpha |
| `0x80043060..0x8004334C`, `0x800498F4..0x8004992C` | tabelas |
| `0x80047618..0x80047970` | efeitos dos golpes antigos do alpha, que ninguém mais chama; sobram 472 bytes a partir de `0x80047798` |
| `0x80047970..0x80047E70` | livre |
| `0x80047E70..0x80048190` | pacotes das chamas das mãos (`KM_HANDS_AREA`) |
| `0x80047420..0x80047618`, `0x800498DC..0x800498F4` | vitória do alpha, viva |
| `0x8004334C..0x80044458` | tabelas do alpha para a CPU jogar com ele, vivas |

Campos do lutador usados além dos comuns: `+0x1354..+0x136C`, `+0x1464..+0x1484` e `+0x148C`; os rascunhos dos golpes ficam em
`+0x1394..+0x13A8`, os mesmos que os golpes do Kairi do alpha usam. **Nunca** `+0x1370..+0x1393`: o motor guarda ali a posição anterior dos
pontos de acerto. **Nunca** `+0x1FC..+0x133B`, a menos que seja mesmo um osso: são as 23 vagas de ossos, e o motor desenha
todas, tenha o lutador 19 ou 23.

## Diferenças em relação ao EX2

- **Resistência do Akuma** (pedido do usuário em 2026-12-29, pelo dano alto e pela variedade de golpes): a vida inicial é a mesma de
  todos, mas ele usa a tabela de alívio do dano do Akuma (`0x8004441C`, entrada `+0x34` do overlay). No Versus o índice é 4, e o alívio de
  4/32 passa a zero. Medido: o Sairou-Kyoushu tira 74 dele, e tirava 67; o Kyouja-Renbu tira o mesmo, 120. No EX2 a
  resistência dele é a comum, igual à do Ryu.
- Sem as luzes `0x2C`, `0x45` e `0x72` do EX2 (o clarão ao soltar a magia e os anéis da aura), que o alpha não tem.
- **Kyouja-Renbu:** durante os golpes a tela fica preta, os dois lutadores somem e os seis kanjis dele (血 継 影 襲 念 傷) aparecem em
  círculo, um a cada 4 quadros, como no EX2. Quem desenha é `screen_in`, no objeto do lutador (`+0x28` do overlay): usa as rotinas do
  Shungoku-Satsu do alpha para apagar e devolver a tela (`0x8010EF64` e `0x8010EFE0`), e os kanjis já estavam na folha de efeitos dele.
  Não foi feito o segundo desenho do EX2 (tipo `0x42`), um símbolo grande que encolhe até o centro, nem a fala `0xD` que sai com ele.
- As câmeras de arremesso e de super são as do alpha. O arremesso de soco (o balão) manda a câmera voltar quando começa o chute que joga longe,
  gravando 1 no tempo dela (`0x801D3522`), como o Kairi do alpha. Sem isso ela só voltava 33 quadros depois de ele já estar livre (retorno do
  usuário em 2026-12-29).
- A aura tem uma esfera de acerto em vez de duas; ela percorre as mesmas posições, e o número de acertos é o mesmo (32 contra 33).
- A pose de vitória é a rotina do alpha com as animações do EX2.

## Resolvido: a queda de 2026-12-29 e o congelamento de 2026-12-31

O jogo do usuário fechou uma vez em 2026-12-29 e congelou outra em 2026-12-31 (quadro 26615, contra a Skullomania, sem golpe nenhum). A causa
do segundo está provada. O primeiro tem o mesmo sinal, a BIOS em RAM apagada, e só acontecia com ele; é a mesma causa por dedução.

- Três contadores de comando do EX2 (`+0x15C8`, `+0x15CC`, `+0x15D0`) caíam, pela regra geral do tradutor, em `+0x1330..+0x1338` do alpha. Ali
  fica o osso 22, que o Kairi não tem: `+0x1334` é a malha e `+0x1338` o destino dos polígonos no segundo desenho dos corpos (`0x8010C3F8`).
- Com o comando já armado, o contador vale `0x0000NN03`, e `NN` desce um por quadro. Um valor em 256 aponta para algo que passa por malha:
  `0x4B03`, que tem `0x28` em `+2` e 8.448 polígonos.
- O estrago só sai se a matriz do osso 22 (`+0x12A4`) não for zero. Ela é zero numa sessão nova, e por isso o robô não reproduzia; o congelamento
  mostra que ali ela não era. Os lutadores do alpha com 23 ossos são a Pullum e a Chun-Li, prováveis donas da sobra.
- Com isso o desenho grava polígonos a partir do endereço 3, por cima do tratador de exceções da BIOS, e a interrupção seguinte não volta.

Reproduzido na versão com defeito, com a matriz preenchida e ele parado: a BIOS é apagada quando o contador chega a `0x4B`, com `ra =
0x8010C478`, igual ao relatório do usuário. **Correção:** os três contadores foram para `+0x1358`, `+0x1464` e `+0x148C` (`EXTRA_FIELDS` em
`tools/kairi_moves_recipe.py`), e `tools/ex2_translate.py` agora recusa esses três campos para qualquer lutador que não escolha um lugar. O usuário testou o pacote corrigido
em 2026-12-31 e não travou.

## Arquivos

| Arquivo | Papel |
|---|---|
| `extra_mods/extra_characters/kairi/kairi_model.c` | modelo, textura, folha de efeitos |
| `kairi_texture_recipe.h` | textura do corpo (gerado por `tools/ex2_texture_recipe.py` a partir de `tools/kairi_texture_edits.json`) |
| `kairi_moves.c`, `kairi_moves_recipe.h` | golpes (cabeçalho gerado por `tools/kairi_moves_recipe.py`) |
| `kairi_ball_shock.h` | o estouro dele contra as magias do outro lado |
| `kairi_voice.c` | vozes, fala de vitória e o corte da voz em laço |
| `kairi_hands.c`, `kairi_hands.h` | as chamas nas mãos |
| `kairi_hair.h` | a física do cabelo comprido |

## Verificação

```
python tools/kairi_moves_recipe.py check
python tools/ex2_texture_recipe.py check kairi
python -m unittest tools.tests.test_kairi_moves_recipe tools.tests.test_kairi_ball_shock tools.tests.test_kairi_hands tools.tests.test_ex2_pair_parity tools.tests.test_ex2_texture_recipe tools.tests.test_xc_variant_images
python tools/xc_probe.py --build-dir <build> --p1 00K --p2 0C --out <pasta> --script <roteiro.json> --mosaic
```
