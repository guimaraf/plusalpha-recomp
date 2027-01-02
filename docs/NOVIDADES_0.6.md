# Novidades da versão 0.6

Registro de tudo o que mudou desde a 0.5.0 (31/12/2026), para o vídeo e o comunicado de lançamento. **A 0.6 ainda não foi lançada.**

**Como manter:** toda mudança que o jogador percebe entra aqui no mesmo dia, com o antes, o agora e a situação. Detalhe técnico fica nos guias indicados em cada item.

## Resumo para abrir o vídeo

- **Instale os discos uma vez só.** BIOS, EX Plus Alpha e EX2 Plus são copiados para a pasta do jogo, e nada mais pede disco.
- **O jogo abre quase na hora.** Com os mods do EX2 ligados, a espera depois do Play caiu de 7 segundos para cerca de 0,1.
- **Pasta limpa.** Só quatro arquivos ao lado das pastas do jogo.
- **Shungoku-Satsu de nível 3 mais rápido.** Evil Sakura, Akuma e Evil Ryu agora têm um golpe de três barras que dá para usar numa partida de verdade, com o mesmo dano para todos.

## Instalação e abertura

| Novidade | Antes (0.5.0) | Agora | Situação |
|---|---|---|---|
| Discos e BIOS | cada mod pedia o disco do EX2, e de novo a cada versão nova | uma janela só instala a BIOS e os dois discos nas pastas `bios`, `ex1` e `ex2`; para atualizar, basta copiar as pastas. O EX2 Plus continua opcional | aprovado |
| Tempo entre o Play e o jogo, com os mods do EX2 ligados | 7,0 s | cerca de 0,1 s | aprovado |
| Memória usada, com os mods do EX2 ligados | cerca de 1,1 GB | cerca de 350 MB | aprovado |
| Pasta do jogo | configurações, saves e registros misturados ao lado do executável | quatro arquivos; o resto vai para as pastas `config`, `saves` e `logs`. Os arquivos antigos são movidos sozinhos, sem sobrescrever nada | aprovado |
| Moldura da tela (bezel) | era preciso escolher a imagem | basta ligar. Para trocar, substitua `assets/bezel.png` | pronto; falta conferir no pacote |
| Lista de bloqueados do online | perdida ao copiar só as configurações para a versão nova | fica junto das configurações | pronto |
| Pasta com acento no nome | podia impedir a abertura de arquivos | funciona | pronto |

**Mostrar no vídeo:** a janela de instalação e o clique no Play, lado a lado com a 0.5.0.

## Evil Sakura

| Novidade | Antes (0.5.0) | Agora | Situação |
|---|---|---|---|
| Haru-Ichiban depois do Shouoken (`214 + chute`) | podia sair com ela no ar | só sai no chão, a partir do primeiro acerto | aprovado |
| Midare-Sakura | a folha mostrava `236 23 + chute`, e com `236 236` o golpe quase nunca saía | a folha mostra `236 236 + chute`, e o comando sai em velocidade normal; o antigo continua valendo | aprovado |
| Shungoku-Satsu (`LP LP → LK HP`) | 1 barra, 27% da vida, ela corria até o adversário | **nível 3**: 3 barras, 60% da vida, e ela desliza com a animação do teleporte, 25% mais rápida que a corrida | aprovado |

**Mostrar no vídeo:** o Shungoku-Satsu novo, com a barra cheia, de perto e de longe; a folha de golpes com "Lv3 only".

## Akuma, Shin Akuma e Evil Ryu

| Novidade | Antes | Agora | Situação |
|---|---|---|---|
| Velocidade do Shungoku-Satsu de nível 3 | 20 por quadro | 40, o dobro | aprovado |
| Dano do mesmo golpe | 75% da vida | 60%, igual ao da Evil Sakura | aprovado |

- **O motivo, para explicar no vídeo:** um golpe que gasta as três barras e deixa o lutador exposto quando o adversário pula quase nunca era usado. Agora ele chega a tempo de punir, mas tira menos vida. Os três ficam justos entre si.
- **O que não mudou:** comando, custo, partida e recuperação. Os golpes parecidos de uma barra (Sakura, Kairi, Skullomania e Bloody Hokuto) continuam como no jogo original.
- **Onde ligar:** mod **Character Patches**, caixas **Akuma** e **Evil Ryu**. Só no Versus offline; os outros modos e o online ficam com o golpe original.

**Mostrar no vídeo:** o golpe original e o novo lado a lado, da mesma distância.

## Guile

| Novidade | Antes | Agora | Situação |
|---|---|---|---|
| Super Sonic Boom (`carrega trás, → ← → + soco`, uma barra) | só existia no EX2 de fliperama, nem a versão de PlayStation tinha | um Sonic Boom amarelo de 5 acertos, com a mesma força do Shinku-Hadou-Ken do Ryu | aprovado |
| Opening Gambit | `carrega trás, → ← → + soco` | `236 236 + soco`; o golpe é o mesmo | aprovado |

- **Contra o Ryu:** os dois supers têm o mesmo número de acertos. Quando se encontram, se anulam, e ninguém leva dano.
- **Com três barras:** o mesmo comando com os três socos continua sendo o Sonic Boom Typhoon.
- **Onde ligar:** mod **Character Patches**, caixa **Guile**. Precisa do disco do EX2 Plus; só no Versus offline.

**Mostrar no vídeo:** o Super Sonic Boom e o Shinku-Hadou-Ken batendo um no outro no meio da tela até os dois sumirem (escolha do usuário); e o golpe lado a lado com o do fliperama.

## Allen

| Novidade | Antes | Agora | Situação |
|---|---|---|---|
| Final Justice Fist (`214214 + 3 socos`) | não tinha nível 3 | soco concentrado criado para o port: dá para segurar os três socos por até 5 segundos e soltar na hora certa. Tira 50% da vida (10% na defesa), rebate magia e joga o adversário longe | golpe aprovado; faltam o som próprio e o nome definitivo |

- **Onde ligar:** mod **Character Patches**, caixa **Allen**. Não precisa do disco do EX2 Plus; só no Versus offline.

**Mostrar no vídeo:** ele segurando o soco e soltando quando o adversário cai do pulo; e um Hadou-Ken rebatido com o soco acertando o Ryu.

## Zangief

| Novidade | Antes | Agora | Situação |
|---|---|---|---|
| Parry, a Daikaku (`soco médio + chute fraco`) | não tinha resposta contra magia nem pressão além de pular ou defender | cada aperto certo anula um acerto de golpe, super ou magia, sem dano e sem gastar barra, e ele fica livre na hora | aprovado |
| Aerial Russian Slam (`214214 + chute`, uma barra) | só existia no EX2; ele não tinha resposta boa contra quem pula | agarrão antiaéreo: ele salta na direção do adversário, pega no ar e crava no chão; 30% da vida | aprovado |

- **A regra, para explicar no vídeo:** um aperto, um acerto. Golpe de três acertos pede três parries; errou um, leva o resto.
- **O risco:** quem aperta fora do tempo fica exposto, e agarrão passa.
- **O super antiaéreo:** só pega quem está no alto. Contra quem está no chão ele passa direto e fica exposto.
- **Onde ligar:** mod **Character Patches**, caixa **Zangief**. Precisa do disco do EX2 Plus; só no Versus offline.

**Mostrar no vídeo:** o Zangief aparando os 11 chutes do Senretsu-Kyaku da Chun-Li e fechando com o super de nível 3, a sequência mais difícil dele (feita no teste manual de 2027-01-01; também dá para punir com o pilão normal ou o super de nível 1); o super de chão do Akuma, de 8 acertos, batendo parado no peito dele até acabar; e o Aerial Russian Slam tirando um adversário do pulo e cravando no chão.

## Kairi X2

| Novidade | Antes (0.5.0) | Agora | Situação |
|---|---|---|---|
| Energia nas mãos | as mãos ficavam sempre sem efeito | com uma barra ou mais, as duas mãos ficam em chamas azuis, como no EX2 Plus; o brilho aumenta com 1, 2 e 3 barras | aprovado |
| Som dos socos e chutes com a barra cheia | tocava a água do cenário do D. Dark | toca o som comum de golpe | aprovado |

- **O que não mudou:** dano, golpes e comandos. É só visual.
- **Quando apaga:** sem barra, e quando ele está caído, como no EX2.
- **Diferença do EX2:** lá as chamas não voltam no round depois do Shouki-Hatsudou; aqui apagam durante a aura e voltam com a próxima barra.

**Mostrar no vídeo:** a barra enchendo até as chamas aparecerem e a diferença entre uma e três barras.

### Cabelo comprido e faixa do Kairi X2

| Novidade | Antes | Agora | Situação |
|---|---|---|---|
| Cabelo | curto; faltava a parte comprida | o cabelo longo balança nas costas, voa quando ele anda e pula e não atravessa o corpo, como no EX2 Plus | aprovado |
| Faixa da cintura | sem as pontas | duas pontas pretas na frente da calça, como no EX2 Plus | aprovado |

**Mostrar no vídeo:** ele andando para a frente e para trás, pulando e no Sairou-Kyoushu, ao lado do EX2.

## Cor dos supers e Guard Break

No jogo original, o super de uma barra tem clarão azul e o de nível 3, vermelho. O Guard Break mostra uma bola de energia no golpe. Alguns golpes e lutadores novos não seguiam isso.

| Novidade | Antes | Agora | Situação |
|---|---|---|---|
| Super Sonic Boom do Guile (uma barra) | clarão vermelho | azul | aprovado |
| Tiger Storm do Sagat, Shungoku-Satsu da Evil Sakura e Kikosho Goku da Chun-Li (nível 3) | clarão azul | vermelho | aprovado |
| Guard Break do Blanka, do Hayate e do Kairi X2 | sem a bola | com a bola e as partículas, no osso que o EX2 usa | aprovado |

**Mostrar no vídeo:** os quatro supers com a cor certa e o Guard Break dos três.

## Números para citar

| Golpe de nível 3 | Velocidade por quadro | Dano |
|---|---:|---:|
| Evil Sakura | 40 | 60% |
| Akuma, Shin Akuma e Evil Ryu | 40 (eram 20) | 60% (era 75%) |
| Kairi X2 | 24 | 60% |

## Não entra no vídeo

- **Congelamento ao fechar pelo X:** só acontecia nas builds internas de teste. Nenhuma versão publicada tinha o problema.

## Ideias registradas, ainda sem fazer

- Dar ao secreto de nível 3 do Kairi X2 a mesma velocidade dos outros.

## Onde está cada mudança

| Mudança | Commits | Guia |
|---|---|---|
| Discos lidos uma vez, instalação única | `d4ed665`, `61d003f` | [DISC_INSTALL.md](../psxrecomp/docs/DISC_INSTALL.md) |
| Pasta limpa e moldura | `19e9c82`, `3e6e6b6` | [PLAYER_FILES.md](../psxrecomp/docs/PLAYER_FILES.md) |
| Evil Sakura: Haru-Ichiban e Midare-Sakura | `23d46b5` | [LINKS.md](../PlusAlphaProject/docs/LINKS.md), [EVIL_SAKURA.md](../PlusAlphaProject/docs/EVIL_SAKURA.md) |
| Evil Sakura: Shungoku-Satsu de nível 3 | `e1b9939` | [EVIL_SAKURA.md](../PlusAlphaProject/docs/EVIL_SAKURA.md) |
| Akuma, Shin Akuma e Evil Ryu | `b26c916` | [PATCHES.md](../PlusAlphaProject/docs/PATCHES.md) |
