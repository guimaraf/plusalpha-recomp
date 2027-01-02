#!/usr/bin/env python3
"""Receita do Guard Break e dos supers do Sagat no slot do Ryu do EX Plus Alpha (marco 1: Guard Break e Tiger Cannon;
marco 2, ENTREGUE: Tiger Raid e Tiger Cyclone; marco 3, ENTREGUE: Tiger Storm, neste mesmo arquivo). O Ground Tiger Cannon (236236+K do EX2) foi retirado do
Sagat por pedido do usuario: o 236236+K e o Tiger Cyclone (estilo Tiger Genocide da serie Alpha).

Mesmo mecanismo dos arremessos (sagat_throw_recipe.py) e dos especiais (sagat_special_recipe.py): as rotinas do Sagat no
overlay do EX2 (`OVL/PL16_1.OVL`: Guard Break 0x8002ECF8, Tiger Cannon 0x8002F688, Tiger Raid 0x8002F8C4, Tiger Cyclone
0x8002FC4C) sao traduzidas, instrucao por instrucao, para o MIPS do alpha; a ferramenta monta, confere e gera
`sagat_super_recipe.h` (so palavras), e o plugin grava tudo so no lado em que o Sagat foi escolhido, com guarda das palavras
originais. O lado 2 soma 0x49A00 a todo endereco do overlay (as chamadas ao executavel nao mudam). Dois blocos por lado:
  - bloco 1 (AREA, 0x8004DD10): Guard Break, Tiger Cannon e a decisao; depois do bloco dos especiais e antes do PAC (so ~0x530 B);
  - bloco 2 (AREA2, 0x80046C20..0x8004796F): Tiger Raid e Tiger Cyclone com os dados copiados do EX2 e o rascunho deles, na
    AREA MORTA do Evil Ryu (0xD54 B). Ela e morta no lado do Sagat (id 0xC): as unicas referencias do overlay do Ryu e do
    executavel sao as entradas [8..15] do despacho 0x800433C4 (estados 8..15: 9 e a do Tiger Fake, reapontada pelos especiais,
    8 e o "estado 8" neutralizado pelos especiais e 10..15 so existem atras de `f[2] == 0x12`, o Evil) e a jump table do Evil
    (0x8004C55C..0x8004C593); nenhum desvio, `j`, `jal` ou `lui`+`addiu` de codigo vivo entra nela (`check` varre os DOIS
    lados e o executavel). A aplicacao e guardada por um hash FNV-1a das palavras originais da area (a cauda sempre; o trecho
    do bloco, original ou ja o novo, para ser idempotente) e, como o overlay e relido a cada carga, regrava-se na carga.
  - bloco 3 (AREA3, 0x80045480..0x80046C1B): Tiger Storm (`storm`) e a decisao dele (`stdecide`), mais o contador do
    combinador e o rascunho, nos HANDLERS do Ryu que o Sagat nao alcanca: os estados 0..7 do despacho 0x800433C4 (Hadou-Ken/
    Tiger Shot, Shoryu/Tiger Blow, Guard Break, Tatsumaki/Tiger Crush, Shinku-Hado, Shinku-Tatsumaki) sao todos reapontados
    para rotinas do Sagat (as receitas dos especiais e destas supers); nenhum desvio, `j`, `jal`, `lui`+`addiu` nem palavra de
    codigo vivo (overlay e executavel, os dois lados) entra na faixa, e a jump table interna 0x8004C514..0x8004C55B so e lida de
    dentro dela (`check`, `dead3_problems`). Mesma guarda FNV-1a do bloco 2 (idempotente; regrava na carga). O bloco 3 NAO
    contem nenhuma palavra gravada por outra receita (o `check` aplica todas e confere): as chamadas citadas pela auditoria
    de voz (0x80045684, ...) sao as do codigo original morto; a faixa entra nas `OWN_RANGES` da receita de voz.

O que muda no overlay do Ryu (lado do Sagat; o Ryu do outro lado e qualquer outro lutador nao mudam):
  - Guard Break: comando e decisao continuam os do Ryu (estado 2, P+K da mesma forca, barra >= 50); so o despacho
    0x800433C4[2] aponta para `gb`. A animacao e a 0x30A do Sagat (id servido 0x340, ja com a entrada de colisao da secao 1
    do EX2: registro 0x1A, b2 = 0x63, o que torna o golpe indefensavel; o passinho vem da animacao).
  - Tiger Cannon (236236+P): decisao do Ryu (estado 5) mantida; despacho [5] -> `thunk_hi` -> `cannon`.
  - Tiger Raid (214214+K, EX2 estado 7 -> alpha estado 6): decisao e contador do Ryu no chao (0x1358) intactos; despacho [6]
    -> `raid`. A variante AEREA do Ryu (mesma tabela 0x800431E0, contador 0x135C, estado 6 com +0x1518 = 0x1A, o Shinku
    Tatsumaki no ar) e desligada no lado do Sagat: o `jal 0x8015830C` do bloco dela (0x8004516C) vira `move v0, zero` (o
    comando nunca casa; o `sw v0,0x10(sp)` do atraso passa a gravar 0, sem uso). O check prova que e o bloco do 0x135C e que
    nenhum outro bloco grava o estado 6 alem do chao e dele. Animacoes: 0x32D (ids servidos pelo conversor) e, no quadro 69,
    a 0x32E (id extra com a entrada de colisao propria do EX2).
  - Tiger Cyclone (236236+K, EX2 estado 8 -> alpha estado 7): bloco de decisao novo (contador livre +0x136C, estado 7, que o
    Ryu nunca grava; tabela de comando = a do 236236+K do Evil Ryu, 0x800431FC, 5 passos + K, para o K no baixo-frente
    valer), chamado ANTES do teste de 236+K dos especiais E antes da decisao do Ryu: a palavra `jal RYU_DECIDE` da rotina `decide` dos
    especiais (com guarda) passa a chamar `sdecide`, que testa o bloco novo primeiro (se disparar, retorna sem rodar a decisao
    do Ryu, como os supers dela; o fim de 236236 contem 623+K, o Tiger Crush, que vive dentro de RYU_DECIDE) e senao roda a
    decisao do Ryu (mascara 0x0640,
    CYCLONE_MASK; sem o teste de bola livre: o bloco do EX2 so exige nao estar no ar, barra >= 0x32 ou o atalho e a
    permissao); despacho [7] -> `cyclone`. Tres rodadas (0x32F, 0x330, 0x331 -> 0x33A). Se o super disparar, o modo vira 0x13
    e a permissao (0x8015D718) nega os blocos de 236+K e 421+P que vem depois.
  - A decisao do Ryu e o handler da bola ficam intactos; o objeto 0x21 do EX2 NAO e traduzido: a bola e o objeto de bola
    tipo 0 do Hadou-Ken (como o Tiger Shot), com linha propria (velocidade 0x7A0, registro do Sagat 9 em slot novo).

Mapa das chamadas (EX2 -> alpha), alem das dos arremessos e dos especiais:
  0x801AB804 (paga 50, flag +0x70 |= 0x10000, efeito 0x2A) -> `gb_pay` (debito de 50 em +0x1515 com piso 0, mesmas
        condicoes do EX2: adversario vivo e flag de partida; sem o flag 0x10000 nem o efeito 0x2A, que o alpha nao tem)
  0x8017122C (efeito 0x10, a "bolinha": osso 18) -> `trail` (copia de 0x80140CEC que grava o id 10 em obj+3; o byte
        0x801B2394[10] = 18 escolhe o osso do pe sem alterar o executavel)
  0x80031A28(8, lado, 0) (efeito simples tipo 8 que paga os 50 do super) -> criacao inline do mesmo objeto que o Shinku-Hado
        do Ryu faz (0x80123BA8, [2] = 8, +0x3A = osso 3): o efeito do alpha debita 50, nao ha debito em codigo
  0x8019AED4 -> 0x8014E3C4 (objeto de bola tipo 0); 0x801B6488 -> 0x80168788 (voz); demais, as dos especiais.
  Raid e Cyclone (alem das acima): 0x801A7B18 -> 0x8015A0E8 (roteiro x; as duas avancam a animacao e integram, por isso o
  subestado 1 do Raid nao chama o avanco), 0x800319E0 -> `vscript` (sub-rotina local dos especiais), 0x801A776C -> 0x80159E90,
  0x8013DC94 -> 0x80115574, 0x8013DEC8 -> 0x801157A4, 0x8013DC14 -> 0x801154EC, 0x801ABCB4 -> 0x8015D368, 0x801A78B0 ->
  0x80159F3C, 0x801A7AB0 -> 0x8015A080, 0x801A76B4 -> 0x80159E44, 0x8013ECEC -> 0x8011618C, 0x801A80CC -> 0x8015A428,
  0x801A7C64 -> 0x8015A180, 0x801A788C -> 0x80159F18, 0x801A8CF4 -> 0x8015AFEC, 0x801B6488 -> 0x80168788. As tabelas de
  salto do EX2 (Raid 0x800381DC, 69 entradas por quadro-1; Cyclone 0x800382F4, 8 por subestado) viram desvios por comparacao.
Campos do lutador: os da regiao de estado tem deslocamento fixo 0x298 (+0x17AB -> +0x1513 ...); +0x1D9 -> +0x1D5,
+0x1E0 -> +0x1DA (ver sagat_special_recipe.py). Os rascunhos do EX2 (+0x16F4, +0x16F8, +0x1704) ficam num bloco absoluto na area
nova (SCRATCH), NUNCA em +0x1370..+0x13BC (vetor do motor); o Cannon usa +0x13A0 do lutador como o Hadou-Ken (a bola le).
O Raid e o Cyclone tem o proprio rascunho (SCRATCH2, no bloco 2): +0x1634 (indice do roteiro x do Raid e do roteiro vertical
do Cyclone), +0x1638 (roteiro x de partida do Cyclone), +0x16F4 (id da animacao da rodada) e o contador de rodadas +6 do
Cyclone. O +6 do lutador NAO foi usado: o motor (0x8015E188) o zera e nao se provou que nada o le no modo 0x13; o rascunho e
por lado do overlay (um Sagat por lado). +0x17B2/+0x17B4 (Raid: 1, a cada quadro < 16; Cyclone: 8) -> +0x151A/+0x151C.

  - Tiger Storm (236236 + LP+MP+HP juntos, EX2 estado 9 -> alpha estado 8, nivel 3, barra >= 0x96): `stdecide` substitui a
    chamada que a decisao dos especiais fazia a `sdecide` (a palavra `jal` agora vai a `stdecide`, que testa o Storm e, se nao
    disparar, chama `sdecide` e retorna; tudo o mais fica como antes, inclusive o Tiger Cannon com 236236 + um soco so). A
    tabela de comando e a do Shinku-Hado do Ryu (0x800431CC), o contador do combinador fica no bloco 3 (os +0x1340..+0x136C estao
    todos ocupados) e o teste dos tres socos juntos e o `0x801A4E88(f, 0x980)` do EX2 inline (xor de +0x1500/1502/1504). O
    despacho [8] (o "estado 8" neutralizado pelos especiais: mascara 0, nunca casa) aponta para `storm`: subestados 0..6 e o
    resto. Animacoes 0x332 (id servido 0x34F: tres chutes, 3 acertos de juggle) e 0x336 (0x352: o final); vozes 3, 0xA, 9, 0xB,
    8 nos mesmos quadros do EX2. Barra: no quadro 5, `gb_pay` duas vezes (-100 com piso, so fora do modo 5) e o flash tipo 8
    (debita os 50 finais: 150 -> 0, como o EX2). O FINAL e o projetil tipo 6 do Shinku-Hado do Ryu (handler 0x8004BB38, com o
    sprite do Ryu), criado no INICIO da 0x352 (subestado 5) com `+0x13A0 = 0`, posto pela rotina entre as maos (ossos 7 e 11) em
    todo quadro, tambem na pausa dos acertos, e ligado a acertar enquanto segura (`+0x10C1 |= 2`): o adversario que cai sobre a bola
    leva varios acertos com o registro de SEGURAR (HOLD_REC = o 0x0B do EX2, regra 13 de ex2_hits.py; reacao 0x0E, flags 0x3815).
    A cada quadro ate STORM_FIRE (`sm_hold`, objeto nos estagios 1..4) a rotina grava `+7 = 1` (SO com `+7 != 0` o handler,
    0x8004BCDC..0x8004BD04, desenha a esfera 3D e as fagulhas: 0x8014F518/0x8014FE30; o init deixa `+7 = 0` e so o brilho 2D
    aparecia na mao) e o raio `+0x10C0`, que cresce ate STORM_HOLD_RADIUS (raio de acerto e, +0x34, meia largura do brilho 2D), deixa
    o estagio 1 em `+5 = 1` com velocidade zero (com `+5 = 0` o handler o poria na ponta da mao do Ryu), mantem `+0xA` em HOLD_LIFE (o acerto o
    desconta e, a zero, o objeto acabaria) e regrava `+0x72` com o registro de segurar (o fim da pausa soma 1; o par de slots tem
    o mesmo registro). No quadro 0x39 (`sm_fix`) o objeto e solto SEM o sinal `+0x13A0` do dono: o ramo de soltura do handler
    (0x8004BF6C..0x8004BFF8) poria a bola na boca do Ryu (dono + 0x170 a frente, y = dono - 0x130, fixos). `sm_fix` faz o resto do ramo no lugar: `+4 = 1`, `+5 = 1`, `+7 = 1`, bits 1 e 2 de
    +0x10C1, 6 acertos fixos (`+0xA = 6`), `+0x72` = registro inicial do voo (o da linha do tipo 6: o do Ryu), `+8` = vida da linha,
    `+0x10C0` = STORM_FLY_RADIUS, F_ZERO, `+0xB6 = 0`, `+0x40` = STORM_FLY_SPEED e F_VEL (rumo `+0x52` herdado do dono): a bola parte a
    frente do peito, na altura da mao, como no EX2, e voa na horizontal; ninguem cria um segundo objeto. Se o Sagat e interrompido, o proprio objeto acaba (a vida
    `+8` e curta e so a rotina a regrava); se o golpe termina sem soltar, a rotina o encerra. SEM o mini-jogo de timing (decisao do usuario): a contagem de acertos "no
    tempo" e 0 (EX2: +0x16F8 = 0 -> 6 acertos, +0x1708 = 0x5C); o ponto unico onde ela entraria depois e `STORM_HITS` /
    `sm_fix`. Os tres chutes (registros 0x4B/0x4C/0x4D e 0x4E..0x50 da
    variante 0x333) usam os do EX2 traduzidos pelas regras gerais; o 1o (0x4B/0x4E) so encurta o empurrao de chao (regra 14 de ex2_hits.py:
    nibble baixo de b3 = 0, 16 px/quadro, ~65 unidades em vez de ~200); o 2o (0x4C/0x4F, reacao 0x58 que o alpha nao tem) usa
    reacao 0x0E, b5 = 8 e b3 = 0x4n com o bit 0x800 (regra 12 de ex2_hits.py: indice 4 da tabela de ar = 31 px/quadro). O EX2 nao usa roteiros de velocidade no Storm (nada de `vscript` a compartilhar).

O que NAO foi traduzido (decidido):
  - efeito simples 0x19 do GB (raios amarelos, vida 0x40): a tabela de efeitos simples do alpha so tem os tipos 0..0x18;
  - efeito 0x2A (faiscas no pe, `0x801AB804`): no lugar, as particulas do Ryu (0x8015C000, id 0x1C) no osso 18;
  - deslocamento (30, 30, 0) do efeito 0x10 e a fita de 5 segmentos: o rastro do alpha parte do osso;
  - flag +0x70 & 0x10000, +0x17E6 e 0x801AB688 (campos so do EX2); reacao 0x11: a do alpha;
  - escala de tempo +0x15C2; som 0x2A do Cannon; sprites (continuam os do Ryu); vozes: as do Sagat (GB 0xC, Cannon 5);
  - +0x151A/+0x151C do Cannon (14 no EX2): 7, a constante do Shinku-Hado do alpha (o GB nao as grava, nos dois jogos);
  - slots fixos por tipo do EX2 (Shot no 1o, Cannon no 2o): no alpha o Cannon pega o objeto livre do lado direto (0x80123CA8, como o
    Shinku-Hado do Ryu) e o Shot so e recusado quando a OUTRA bola viva e um Tiger Shot (`ball_slot` dos especiais e, na decisao do
    Hadou-Ken do Ryu, a palavra 0x80045100 -> `j gate`). Distingue-se o Shot pela linha de parametros (+0x10B8, dentro de LINES_SHOT);
    nada mais le essa distincao. Dois Cannons ao mesmo tempo (um por slot) continuam possiveis: o EX2 nao os permite, mas e raro;
  - esfera de choque bola x bola do EX2 (+0xD0 = y + 0x20 nas altas, raio 0x30 Shot e 0x50 Cannon): o dono grava +0x10C2 (dy) e
    +0x10C3 (raio) no objeto e o plugin (sagat_ball_shock.h, dois ganchos em 0x80122900/0x80122908) troca y e raio so durante a colisao
    bola x bola;
  - Ground Tiger Cannon (variante baixa, EX2 estado 6, registro 0xA): retirado do Sagat;
  - Tiger Raid: escala de tempo +0x15C2 (200% nos quadros 1..12, que nao existe no alpha: o inicio do golpe e mais lento), o
    efeito de modelo 0x80031AA8(0x53) do quadro 69 e as chamadas no-op 0x801BC944 e 0x801BC94C (`jr ra` no EXE do EX2: os
    quadros 3, 20, 22, 33, 44 e 52 so tem elas); voz do EX2 (VOICE_RAID = 6, quadro 3);
  - Tiger Cyclone: voz do EX2 (VOICE_CYCLONE = 4, quadro 1); o contador de rodadas e do rascunho, nao o +6; o
    comando do EX2 (214214+P, estado 8) virou 236236+K por pedido do usuario (o Ryu nao tem 214214+P);
  - Tiger Raid e Tiger Cyclone: o EX2 usa 0x80031A28(8, lado, 0) com +0x3A = 0xE (Raid) e 2 (Cyclone); o do alpha debita os 50.

  - Tiger Storm: mini-jogo de timing (apertos, marcas, +0x1660..+0x16FC), efeitos de modelo 0x6C/0x49/0x6B, linhas (0x80030158),
    escurecimento (0x801AB8C4/0x801AB960), escala de tempo +0x15C2, flag 0x801EEC74, som 0x16, tremor de tela (0x80152C84),
    a variante 0x333 da animacao (o EX2 troca para ela no quadro 5 se o adversario ja esta no combo, so para outros registros de
    dano: aqui sempre a 0x34F), +0x17AE, e a carga de 20 tiques do quadro 0x3C (so mexe em escala de tempo e no tamanho da bola).

Uso:
  python sagat_super_recipe.py check            confere a receita contra os discos (alpha e EX2)
  python sagat_super_recipe.py header [saida.h] gera sagat_super_recipe.h
  python sagat_super_recipe.py list             imprime a posicao e o tamanho de cada rotina
"""
import argparse
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import evil_sakura_recipe as ES  # noqa: E402  (Mem, j_word)
import formats as F  # noqa: E402
import sagat_special_recipe as SP  # noqa: E402  (montador, ids dos especiais, conferencias comuns)
import sagat_throw_recipe as TR  # noqa: E402

asm = SP.asm
OVL_BASE, PAC_BASE, SIDE_DELTA = TR.OVL_BASE, TR.PAC_BASE, TR.SIDE_DELTA
AREA = 0x8004DD10                          # logo depois do bloco dos especiais (termina em 0x8004DD08), alinhado em 16
AREA_END = PAC_BASE[0]                     # 0x8004E800: o PAC do lutador comeca ai
DISPATCH = SP.DISPATCH                     # 0x800433C4: tabela por +0x1517 (16 palavras)
RYU_DECIDE = SP.RYU_DECIDE
AREA2 = 0x80046C20                         # area morta do Evil Ryu (0x80046C1C..0x8004796F), alinhada em 16
AREA2_END = 0x80047970                     # exclusivo: 0x80047970 e a rotina de arremesso que os arremessos do Sagat usam
DEAD_LO = 0x80046C1C                       # primeiro byte da area morta (o do despacho [8]); AREA2 so a partir de +4
LIVE_CODE = 0x80044664                     # inicio do codigo vivo do overlay do Ryu (antes: tabelas de comando e de golpes)
EVIL_TABLE = (0x8004C55C, 0x8004C594)      # jump table propria do Evil (dentro da area morta como destino)
# Guard Break, Shinku-Hado e Shinku-Tatsumaki do Ryu e, no [8], o "estado 8" neutralizado pelos especiais (area morta do Evil)
DISPATCH_OLD = {2: 0x80045A14, 5: 0x80046394, 6: 0x800465E0, 7: 0x800465E0, 8: 0x80046C1C}
DISPATCH_NEW = {2: "gb", 5: "thunk_hi", 6: "raid", 7: "cyclone", 8: "storm"}   # estado -> rotina nova
GB_STATE, CANNON_STATE, RAID_STATE, CYCLONE_STATE, STORM_STATE = 2, 5, 6, 7, 8  # o 7 e o 8 nunca sao gravados pelo Ryu no Sagat
# Bloco 3 (AREA3): handlers do Ryu dos estados 0..7, todos reapontados no lado do Sagat (despacho 0x800433C4[0..7])
AREA3 = 0x80045480                         # 1o handler do Ryu (estado 0/4, Hadou-Ken); alinhado em 16
AREA3_END = 0x80046C1C                     # exclusivo: o 1o byte da area morta do Evil (DEAD_LO)
HANDLER_JT = (0x8004C514, 0x8004C55C)      # jump table dos handlers 1, 3 e 6/7 (ponteiros para dentro da faixa)
HANDLER_JT_USERS = (0x80045750, 0x80045B88, 0x80046604)   # os tres `lui`+`addiu` que a usam (todos dentro da faixa)
STATE8_WRITER = 0x80044FDC                 # o `sb v0,0x1517(s0)` do bloco B5 (tabela 0x800431F4, neutralizada: mascara 0)
CYCLONE_MASK = 0x00000640                                       # mascara de chutes do 236236+K (a do 214214+K do EX2)
# Variante AEREA do Shinku-Tatsumaki do Ryu (tabela 0x800431E0, contador 0x135C, estado 6 com +0x1518 = 0x1A): o `jal 0x8015830C`
# do bloco dela vira `move v0, zero` (nunca casa); os vizinhos conferidos no check (addiu a1 = &0x135C, ori v0,7, jal)
AIR_SITE, AIR_NEW = 0x8004516C, 0x00001021
AIR_CONTEXT = {0x80045154: 0x2605135C, 0x80045164: 0x34020007, 0x80045170: 0xAFA20010, 0x80045174: 0x3042FFFF}
STATE6_STORES = (0x80044B30, 0x800451F0)   # os dois `sb v0,0x1517(s0)` que gravam o estado 6 (chao e ar)
DECIDE_CALL_INDEX = 3                      # `jal RYU_DECIDE` e a 4a palavra de SP.ASM_DECIDE (decide + 0xC)
# O projetil do final do Storm e o do Shinku-Hado do Ryu (tipo 6): palavras do Ryu que a traducao copia ou sobrepoe
RYU_HADO_NEW = (0x8004651C, 0x34060006)    # ori a2,zero,6 (tipo) antes de `jal 0x8014E3C4`, no handler do estado 5
RYU_T6_HITS = (0x8004BDA4, 0xA622000A)     # sh v0,0xa(s1): init do tipo 6 grava +0xA = 8 (ou 5): contagem de acertos
RYU_T6_WAIT = (0x8004BF5C, 0x8E0213A0)     # lw v0,0x13a0(s0): o objeto espera o sinal de soltar do dono
RYU_T6_REG = (0x8004C444, 0x90820072)      # lbu v0,0x72(a0): +0x72 (registro de golpe) sobe a cada acerto
EX2_STORM_ANIMS = ("ANIM_STORM", "ANIM_STORM_END")

# --- Chamadas ao executavel do alpha (alem das dos especiais) ----------------------------------------------------------
F_FLASH, F_POOL2, F_PART = 0x80123BA8, 0x80123A94, 0x8015C000   # efeito do pool 1, efeito do pool 2, particulas no osso
F_SLOT = SP.F_SLOT                          # 0x80123CA8: o objeto de bola livre do lado (o Cannon o chama direto)
F_SETANIM = TR.F_SETANIM                    # 0x801154EC (EX2 0x8013DC14): troca de animacao (o Cyclone troca de rodada)
EXE_EXTRA = {F_FLASH, F_POOL2, F_PART, F_SLOT, F_SETANIM}
# Decisao do Hadouken do Ryu (estado 0, 236+P): `beqz v0,0x80045158` em 0x80045100 (a regra da dupla), o ponto onde segue a
# criacao (0x80045108) e o da recusa (0x80045158). A palavra vira `j gate` no lado do Sagat.
GATE_SITE, GATE_OK, GATE_NO, GATE_OLD = 0x80045100, 0x80045108, 0x80045158, 0x10400015
EX2_FLASH_ALLOC = 0x80144470               # alocador de efeito simples do EX2 (o de F_FLASH)
# (alpha, EX2, palavras do alpha, palavras do EX2, semelhanca minima): os alocadores de efeito simples tem uma saida antecipada
# (jr ra) no meio; compara-se o corpo inteiro (19 e 14 palavras); None = ate o `jr ra` (TR.exe_function)
CALL_PAIRS = ((F_FLASH, EX2_FLASH_ALLOC, 19, 14, 0.5), (F_SETANIM, 0x8013DC14, None, None, 0.9))

# --- Posicoes no overlay do EX2 (0x8002C000) ------------------------------------------------------------------------
EX2_OVL_BASE = TR.EX2_OVL_BASE
EX2_GB, EX2_CANNON, EX2_RAID, EX2_CYCLONE = 0x8002ECF8, 0x8002F688, 0x8002F8C4, 0x8002FC4C
EX2_STORM = 0x800301C4                     # Tiger Storm (estado 9): jump tables 0x80038314 (7 subestados) e 0x80038334 (28, quadro-6)
EX2_ENDS = {EX2_GB: 0x8002EE80, EX2_CANNON: 0x8002F8C4, EX2_RAID: 0x8002FC4C, EX2_CYCLONE: 0x80030158, EX2_STORM: 0x80030B24}
EX2_STORM_JT = (0x80038314, (0x800302A0, 0x800303B4, 0x800304C4, 0x800305B4, 0x800306AC, 0x80030798, 0x80030950))
EX2_STORM_JT2, EX2_STORM_JT2_N, EX2_STORM_DEFAULT = 0x80038334, 28, 0x80030B24    # indice = quadro - 6; padrao = fim
EX2_STORM_CASES = {0: 0x8003054C, 6: 0x80030584, 19: 0x80030684, 20: 0x800305A0, 27: 0x800305A8}   # linhas, voz 0xA, limpa, 0, +5++
EX2_STORM_DECIDE = 0x8002E270              # decisao do Tiger Storm (antes do Cannon): comando, barra, 3 socos, permissao
EX2_STORM_VOICES = {"VOICE_ST_START": 0x80030338, "VOICE_ST_Q12": 0x80030584, "VOICE_ST_Q40": 0x80030624,
                    "VOICE_ST_Q79": 0x80030768, "VOICE_ST_END": 0x80030928}   # endereco do `addiu a2,zero,indice` no EX2
EX2_DISPATCH = 0x8002C3E0                  # tabela por +0x17AF do EX2: [7] = Raid, [8] = Cyclone
EX2_RAID_JT, EX2_RAID_JT_N, EX2_RAID_DEFAULT = 0x800381DC, 69, 0x8002FC3C      # indice = quadro - 1; padrao = fim
EX2_RAID_CASES = {0: 0x8002FA44, 2: 0x8002FA7C, 19: 0x8002FACC, 21: 0x8002FA9C, 32: 0x8002FACC, 43: 0x8002FAAC,
                  51: 0x8002FACC, 68: 0x8002FAE0}                              # quadro 1 flash, 3 voz, 69 salto, o resto no-ops
EX2_CYCLONE_JT = (0x800382F4, (0x8002FC8C, 0x8002FD28, 0x8002FD38, 0x8002FE1C, 0x8002FE84, 0x8002FEF8, 0x8002FFB0, 0x8003004C))
EX2_NOOPS = (0x801BC944, 0x801BC94C)       # `jr ra` no EXE do EX2: as chamadas dos quadros 3/20/22/33/44/52 do Raid
EX2_CMD_214214K = 0x8002C0CC               # {0x6000D, 0xC0004000, 0x40008000, 0x8000C000, 0x640}
RYU_CMD_TATSU2 = 0x800431E0                # tabela do 214214+K do Ryu: {0x60000, ...}
EX2_CMD_236236K = 0x8002C0B8               # {0x6000D, 0x60004000, 0x40002000, 0x20006000, 0x640}
EX2_CMD_236236P = 0x8002C0A4
EX2_BALL_ROWS = 0x801D4C20                 # EXE do EX2: linhas do objeto 0x21 (vel, vida, registro, flags)
EX2_BALL_INIT = (0x80031EA4, 0x80031F34)   # inicializacao do objeto 0x21: grava a velocidade 0x7A0 nas variantes 2 e 3
EX2_HEIGHT_TAB = 0x8002DD3C                # halfwords {-40, 112, -40, 112}: altura do objeto por variante
RYU_CMD_SHINKU = 0x800431CC                # tabela do Shinku-Hado do Ryu: {0x60000, 0x60004000, 0x40002000, 0x20006000, 0x980}

# --- Constantes da traducao --------------------------------------------------------------------------------------------
EVIL_CMD_236236K = 0x800431FC              # tabela do 236236+K do Evil Ryu (mesmo overlay): 5 passos 4000,6000,2000,4000,6000 + 0x640
# Tabela do combinador 0x8015830C: u16 tipo, u16 n, n halfwords de direcao, depois o halfword da mascara (+4+2n); n = 5 ->
# 16 bytes. Os 5 passos (o K no baixo-frente da 2a meia-volta, sem esperar o ultimo "frente") fazem o Cyclone sair antes do
# 236+K do Ground Tiger Shot, que aceitaria o mesmo K. O EX2 usa o tipo 0xD com 6 passos, que o alpha nao tem para isso.
CMD_236236K = (0x00050000, 0x60004000, 0x40002000, (CYCLONE_MASK << 16) | 0x6000)
CANNON_SPEED = 0x7A0                       # EX2: o init do objeto 0x21 grava +0x40 = 0x7A0 nas variantes do Cannon (244/quadro)
CANNON_LIFE, CANNON_FLAGS = 0x80, 0x20      # linha 0x801D4C20 do EX2: vida 128, flags 0x20 (o alpha le os mesmos campos)
CANNON_COLLISION_Y = {"CHEIGHT_HIGH": -424}   # y do objeto (relativo ao y do dono): -0x160 + tab - 0x20
CANNON_HEIGHT = {k: v + 0x130 for k, v in CANNON_COLLISION_Y.items()}   # u16 de 0x80044654: y = dono - 0x130 + u16 (-120, +32)
CANNON_LEVEL = 7                           # +0x151A/+0x151C: constante do Shinku-Hado do alpha (o EX2 usa 14)
FLASH_BONE = 3                             # +0x3A do efeito tipo 8 no Cannon do EX2 (0x8002F7D8)
FOOT_BONE = 18                             # osso do pe do Sagat (mesmo indice nos dois esqueletos)
FOOT_OFFSET = 0x1FC + 0xC0 * FOOT_BONE     # registro do osso 18 em +0x1FC + 0xC0*n (0xF7C), como o Ryu faz com o osso 7 (0x73C)
TRAIL_ID = 10                              # BYTE[0x801B2394 + 10] = 18: o osso que o rastro do alpha usa
TRAIL_TABLE = 0x801B2394
PARTICLE_ID = 0x1C                         # id de forma/cor das particulas do GB do Ryu
# Indices de voz do Sagat nas linhas do EX2 (0x8002EE20 Guard Break = 0xC, 0x8002F80C Tiger Cannon = 5, 0x8002FA8C Tiger Raid = 6,
# 0x8002FD9C Tiger Cyclone = 4); o plugin troca as linhas do Ryu pelas dele (docs/IMPORTAR_LUTADOR_EX2.md, etapa 6).
VOICES = {"VOICE_GB": 0xC, "VOICE_CANNON": 5, "VOICE_RAID": 6, "VOICE_CYCLONE": 4}
# Tiger Storm (EX2 0x800301C4): voz 3 no quadro 0, 0xA no 12, 9 no 40, 0xB no 79 e 8 no inicio do final (conferidas no `check`
# contra o `addiu a2` do overlay do EX2); nao entram em VOICES porque a auditoria de voz so cobre os golpes que ja tinham chamada
STORM_VOICES = {"VOICE_ST_START": 3, "VOICE_ST_Q12": 0xA, "VOICE_ST_Q40": 9, "VOICE_ST_Q79": 0xB, "VOICE_ST_END": 8}
STORM_LEVEL = 7                            # +0x151A/+0x151C: o EX2 grava 0x13; aqui a constante do Shinku-Hado do alpha (como o Cannon)
STORM_HITS = 6                             # acertos do final (EX2: 5 + 0 acertos "no tempo" * ... = 6; ver `sm_fix`)
STORM_HOLD_LIFE = 2                        # `+0xA` enquanto a bola segura: cada acerto o desconta 1 e o codigo o regrava a cada quadro (nunca chega a 0)
STORM_HOLD_RADIUS = 0x68                   # `+0x10C0` enquanto a bola segura: o raio de acerto (e, +0x34, o tamanho do brilho 2D)
                                           # (5a rodada, 2026-12-18: 0x50 -> 0x68, pedido do usuario: a bola ainda falhava a pegada as vezes)
STORM_GROW = 8                             # quanto o raio cresce por quadro ate STORM_HOLD_RADIUS (cheio em 9 quadros, antes de o adversario cair)
# Medido no EX2 (2026-12-27): a camera lenta da carga atrasa os DOIS lutadores; a bola da 10 acertos, o ultimo no quadro 37, e solta com o
# adversario a 19 quadros de voo dele. Aqui so o Sagat atrasa: 6 de cada 8 tiques ate o fim dos acertos e depois 1 por tique dao o mesmo.
STORM_SLOW, STORM_SLOW_END = 6, 39
STORM_HOLD_DIST, STORM_HOLD_END = 280, 38  # distancia maxima (x) do adversario preso ate a bola, ate este quadro (EX2: 300 nos ultimos acertos)
STORM_FLY_Y = -90                          # y (pes) em que o corpo do adversario lancado (~360 acima dos pes) fica na altura da bola que sai (-391)
STORM_FLY_SPEED, STORM_FLY_RADIUS = 0x1A0, 0x5C   # voo do EX2: +0x40 = 0x1A0 (0x800341F8) e +0xC2 = 0x20 + 3 * 20 (0x8003098C)
BONE_CHEST, BONE_HAND_A, BONE_HAND_B = (0x1FC + 0x5C + 0xC0 * n for n in (3, 7, 11))   # x, y, z (s32) dos ossos (EX2: +0x4E8/+0x848/+0xBA8)
# Aproximacao do adversario lancado (5a rodada, 2026-12-18, ideia do usuario): entre o 2o chute (quadro 46, que o lanca para o alto, fora
# da tela) e o 3o (quadro 79), a cada quadro em que o adversario esta acima de STORM_PULL_Y, o x dele e regravado a STORM_PULL_DIST do x
# do Sagat, do lado em que ja esta (so +0x10/+0x12; y, z, velocidades e estado intactos; a reacao do 2o chute e vertical pura). Assim a
# distancia em que ele cai sobre o 3o chute e sobre a bola na mao (x +133..+222 do Sagat) deixa de depender de onde a luta comecou.
STORM_PULL_FROM, STORM_PULL_TO = 47, 79    # quadros da 0x332 (o 2o chute acerta em 46..50; o 3o em 79..85)
STORM_PULL_Y = -128                        # y (cima = negativo) acima do qual o adversario conta como lancado (o pulo dele nao chega aqui nesta janela)
STORM_PULL_DIST = 0xA0                     # 160 unidades a frente do Sagat: perto do meio da faixa da mao
# Tempo: os do EX2 (teste manual de 2026-12-17: com 90/0x30 a bola saia antes de o adversario voltar do ultimo chute). O EX2 espera a
# 0x332 ate o quadro 124 (0x7C: o tempo do mini-jogo) e solta o final no quadro 0x39 da 0x336. O 3o chute acerta nos quadros 79..85
# (lista de colisao da 0x332: {15,6},{46,5},{79,7}); do 3o acerto a bola: (STORM_S4_END - 79) + STORM_FIRE = 102 quadros, como o EX2.
STORM_S4_END = 124
STORM_FIRE = 0x39
STORM_FLASH_BONE = 2                       # +0x3A do efeito tipo 8 (osso 2 = +0x410 do EX2, como o Cyclone)
RAID_FLASH_BONE, CYCLONE_FLASH_BONE = 0xE, 2        # +0x3A do efeito tipo 8 (EX2 0x8002FA68 e 0x8002FD6C)
SUPER_CALLS = {"CANNON_LEVEL": CANNON_LEVEL, "FLASH_BONE": FLASH_BONE, "FOOT_OFFSET": FOOT_OFFSET, "TRAIL_ID": TRAIL_ID,
               "PARTICLE_ID": PARTICLE_ID, "RAID_FLASH_BONE": RAID_FLASH_BONE, "CYCLONE_FLASH_BONE": CYCLONE_FLASH_BONE,
               "STORM_LEVEL": STORM_LEVEL, "STORM_HITS": STORM_HITS, "STORM_S4_END": STORM_S4_END, "STORM_FIRE": STORM_FIRE,
               "STORM_FIRE1": STORM_FIRE + 1, "STORM_FLASH_BONE": STORM_FLASH_BONE, "STORM_HOLD_LIFE": STORM_HOLD_LIFE,
               "STORM_HOLD_RADIUS": STORM_HOLD_RADIUS, "STORM_PULL_FROM": STORM_PULL_FROM, "STORM_PULL_TO": STORM_PULL_TO,
               "STORM_PULL_Y": STORM_PULL_Y, "STORM_PULL_DIST": STORM_PULL_DIST, "STORM_GROW": STORM_GROW, "STORM_FLY_Y": STORM_FLY_Y,
               "STORM_HOLD_DIST": STORM_HOLD_DIST, "STORM_HOLD_BACK": -STORM_HOLD_DIST, "STORM_HOLD_END": STORM_HOLD_END,
               "STORM_SLOW": STORM_SLOW, "STORM_SLOW_END": STORM_SLOW_END, "STORM_FLY_SPEED": STORM_FLY_SPEED,
               "STORM_FLY_RADIUS": STORM_FLY_RADIUS, "BONE_CHEST": BONE_CHEST, "BONE_HAND_A": BONE_HAND_A, "BONE_HAND_B": BONE_HAND_B}

# --- Dados do Raid e do Cyclone, copiados do overlay do EX2 (o check compara cada tabela com o disco) -----------------
RAID_X = ((15, 224), (24, 0), (34, 240), (38, 0), (54, 210), (64, 0), (77, 406), (86, 533), (94, 360), (99, 96), (200, 0))
CYC_X0 = SP.X_CRUSH                          # 0x8002C200: roteiro x de partida (a mesma tabela do Tiger Crush)
CYC_X1 = SP.SLIDE_BLOW                       # 0x8002C1F4: roteiro x da rodada 1 (a do Tiger Blow)
CYC_LINES = ((640, 28, 0, 0), (320, 28, 0x1D0000, 0x20000), (864, 28, 0x2D0000, 0x20000))   # 0x8002C324, por rodada
CYC_Y = ((1, 0), (2, 0x5A0000), (3, 0x5A0000), (4, 0x5A0000), (6, 0x78000), (11, 0), (15, -0x24000), (18, -0x40000),
         (21, -0x550000), (99, 0))           # 0x8002C354: roteiro vertical s32 (para `vscript`)
EX2_TABLES2 = (("RAID_X", 0x8002C264, "pairs16", RAID_X), ("CYC_X0", 0x8002C200, "pairs16", CYC_X0),
               ("CYC_X1", 0x8002C1F4, "pairs16", CYC_X1), ("CYC_LINES", 0x8002C324, "rows", CYC_LINES),
               ("CYC_Y", 0x8002C354, "pairs32", CYC_Y))
# Ids de animacao do EX2 que o Raid e o Cyclone citam e que o conversor serve (os ultimos quatro sao ids extras novos)
SUPER_EX2_ANIMS = (("ANIM_GB", 0x30A), ("ANIM_RAID", 0x32D), ("ANIM_RAID2", 0x32E), ("ANIM_CYC0", 0x32F),
                   ("ANIM_CYC1", 0x330), ("ANIM_CYC2", 0x331), ("ANIM_CYC3", 0x33A), ("ANIM_STORM", 0x332),
                   ("ANIM_STORM_END", 0x336))
SUPER_EXPECT_ANIM = {"ANIM_GB": 0x340, "ANIM_RAID": 0x34D, "ANIM_RAID2": 0x35C, "ANIM_CYC0": 0x34E, "ANIM_CYC1": 0x35D,
                     "ANIM_CYC2": 0x35E, "ANIM_CYC3": 0x35F, "ANIM_STORM": 0x34F, "ANIM_STORM_END": 0x352}
# Palavras do overlay do Ryu (os dois lados; o handler do objeto tipo 6 do Shinku-Hado, 0x8004BB38) de que a bola na mao depende:
# estagio 1 com +5 != 0 voa (0x8004BF30), o modo 0x13 do dono (0x8004BF38/3C), sem o sinal +0x13A0 segue a mao (0x8004BF64), o init
# (+5 = 0, bit 0 de +0x10C1, +0xA, +0x72) e o fim da pausa de acerto (+4 = 1, +5 = 1, bit 1 de +0x10C1, +0x72 + 1). Mais: o desenho
# do handler (0x8004BCB0..0x8004BCFC: tamanho do brilho 2D = +0x10C0 + 0x34 e, SO com +7 != 0, a esfera 3D e as fagulhas 0x8014F518 e
# 0x8014FE30: e por isso que a bola na mao (+7 = 0 no init) so mostrava o brilho) e o ramo de soltura (0x8004BF6C..0x8004BFF8) cujo
# efeito `sm_fix` refaz sem o teleporte: +7 = 1, `ori +0x10C1, 6`, velocidade da linha em +0x40 e +0xB6 = 0
HOLD_DEPS = {0x8004BF30: 0x14400099, 0x8004BF38: 0x92031512, 0x8004BF3C: 0x34020013, 0x8004BF64: 0x10400026,
             0x8004BD5C: 0xA2200005, 0x8004BD70: 0xA22310C1, 0x8004BDA4: 0xA622000A, 0x8004BDBC: 0xA2220072,
             0x8004C428: 0x908210C1, 0x8004C430: 0xA0830004, 0x8004C434: 0xA0830005, 0x8004C43C: 0x34420002,
             0x8004C440: 0xA08210C1, 0x8004C444: 0x90820072, 0x8004C450: 0x24420001, 0x8004C454: 0xA0820072,
             0x8004C50C: 0x03E00008, 0x8004C510: 0xAC800000,
             0x8004BCB0: 0x920210C0, 0x8004BCB8: 0x24420034, 0x8004BCBC: 0xA6220000, 0x8004BCC0: 0x920210C1, 0x8004BCC8: 0x30420001,
             0x8004BCDC: 0x92020007, 0x8004BCE4: 0x10400007, 0x8004BCEC: 0x0C053D46, 0x8004BCFC: 0x0C053F8C,
             0x8004BF70: 0xA2220007, 0x8004BF74: 0x2402E900, 0x8004BF78: 0xAE220040, 0x8004BF88: 0x34630006, 0x8004BF90: 0x0C0567A4,
             0x8004BFE8: 0xAE220040, 0x8004BFF4: 0xA48000B6}
# registros do EX2 das entradas dos ids extras (0x32E, 0x330, 0x331, 0x33A): ganham slot DEPOIS do registro do Cannon (101)
SUPER_EX2_RECS2 = (0x41, 0x42, 0x43, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x55, 0x56, 0x57)

# --- Layout do bloco (relativo a base; lado 2 +SIDE_DELTA) -------------------------------------------------------------
OFF = {"LINES_CANNON": 0x00, "CMD_236236K": 0x10, "SCRATCH": 0x30}
DATA_BYTES = 0x40
# rascunho: SC_FLAG baixo/alto (EX2 +0x16F8), SC_ANIM id da animacao (EX2 +0x16F4), SC_HOLD pausa do quadro 6 (EX2 +0x1704)
SCRATCH_FIELDS = {"SC_FLAG": 0x00, "SC_ANIM": 0x04, "SC_HOLD": 0x08}
SCRATCH_BYTES = 0x10
VECTOR_RANGE = TR.VECTOR_RANGE
ALLOWED_VECTOR = {"cannon": (0x13A0,), "storm": (0x13A0,)}     # o Cannon usa +0x13A0 como o Hadou-Ken do Ryu (a bola le o sinal de soltar do dono)

# Bloco 2 (AREA2): dados do Raid e do Cyclone, o rascunho deles e as duas rotinas
OFF2 = {"RAID_X": 0x00, "CYC_X0": 0x2C, "CYC_X1": 0x40, "CYC_LINES": 0x4C, "CYC_Y": 0x7C, "SCRATCH2": 0xCC}
DATA2_BYTES = 0xE0
# rascunho 2: S2_A indice do roteiro (EX2 +0x1634), S2_B (+0x1638), S2_ANIM id da animacao da rodada (+0x16F4), S2_ROUND rodada (+6)
SCRATCH2_FIELDS = {"S2_A": 0x00, "S2_B": 0x04, "S2_ANIM": 0x08, "S2_ROUND": 0x0C}
SCRATCH2_BYTES = 0x10

# Bloco 3 (AREA3): rascunho (contador do combinador do Storm e o objeto do final) e as duas rotinas
OFF3 = {"SCRATCH3": 0x00}
DATA3_BYTES = 0x10
# rascunho 3: S3_CMD = contador do combinador (4 bytes: o `jal 0x8015830C` recebe um ponteiro; tem de ser o offset 0),
# S3_OBJ = o objeto do final (a bola na mao: criado no inicio da 0x352, mantido ate STORM_FIRE e solto ali; 0 = nenhum)
# S3_TICK = o resto da camera lenta da carga (subestado 6, em oitavos de quadro)
SCRATCH3_FIELDS = {"S3_CMD": 0x00, "S3_OBJ": 0x04, "S3_TICK": 0x08}
SCRATCH3_BYTES = 0x10

# ordem das rotinas no bloco de codigo 1 e no bloco 2
ROUTINES = ("sdecide", "gb_pay", "trail", "gb", "thunk_hi", "cannon", "gate")
ROUTINES2 = ("raid", "cyclone")
ROUTINES3 = ("stdecide", "storm")
LOCAL_JAL = {"gb_pay", "trail"}

# --- Rotinas (texto MIPS; comentarios: o que o EX2 faz no mesmo ponto) ---------------------------------------------
# decisao: o bloco novo de 236236+K roda PRIMEIRO; se disparar, retorna sem rodar a decisao do Ryu (como os supers do Ryu, que
# saltam ao fim dela); senao a decisao do Ryu roda normalmente. Motivo: o fim de 236236 contem 623+K (Tiger Crush, que vive
# dentro de RYU_DECIDE) e, rodando depois, o Crush disparava no mesmo quadro e a permissao do Cyclone era negada.
ASM_SDECIDE = """
sdecide:                            # no lugar de `jal RYU_DECIDE` da decisao dos especiais (a0 = lutador)
    addiu sp, sp, -0x28
    sw    ra, 0x24(sp)
    sw    s0, 0x20(sp)
    move  s0, a0
    ori   v0, zero, 7               # bloco TIGER CYCLONE (236236+K): contador +0x136C, prioridade = estado 7
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, 0x136c
    lui   a2, %hi(CMD_236236K)
    addiu a2, a2, %lo(CMD_236236K)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, sd_ryu
    ori   v0, zero, 3
    lbu   v1, 0x1513(s0)            # no ar: descarta
    nop
    beq   v1, v0, sd_ryu
    nop
    lbu   v0, 0x1515(s0)            # barra >= 0x32 ou o atalho de depuracao (como o bloco do Shinku-Hado do Ryu)
    nop
    sltiu v0, v0, 0x32
    beqz  v0, sd_bar
    nop
    lui   v0, 0x801d
    lhu   v0, 0x7894(v0)
    nop
    andi  v0, v0, 0x2000
    beqz  v0, sd_ryu
    nop
sd_bar:
    move  a0, s0
    ori   a1, zero, 0xf             # permissao (limiar 0xF) para o estado 7
    jal   F_PERM
    ori   a2, zero, 7
    beqz  v0, sd_ryu
    move  a0, s0                    # (sem teste de bola livre: o Cyclone do EX2 nao cria bola)
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, 7
    sb    v0, 0x1517(s0)
    lbu   v0, 0x18(sp)
    sw    zero, 0x136c(s0)          # como o Ryu: zera o contador do bloco e o de 236+K (+0x1364)
    sw    zero, 0x1364(s0)
    sb    v0, 0x1518(s0)
    beq   zero, zero, sd_end        # disparou: NAO roda a decisao do Ryu
    nop
sd_ryu:
    jal   RYU_DECIDE                # nao disparou: a decisao do Ryu (supers, Guard Break, Hado, Shoryu, Tatsumaki) como antes
    move  a0, s0
sd_end:
    lw    ra, 0x24(sp)
    lw    s0, 0x20(sp)
    jr    ra
    addiu sp, sp, 0x28
"""

# EX2 0x801AB804 (so o pagamento): se o adversario existe e [flag de partida] != 0: +0x17AD -= 0x32 com piso 0
ASM_GB_PAY = """
gb_pay:                             # EX2 0x801AB804; alpha: +0x17AC -> +0x1514, +0x17AD -> +0x1515, 0x801E667C -> 0x801D39C4
    lw    v0, 0x68(a0)
    nop
    lbu   v1, 0x1514(v0)
    addiu v0, zero, 0xff
    beq   v1, v0, gp_end
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    nop
    beqz  v0, gp_end
    nop
    lbu   v1, 0x1515(a0)
    nop
    sltiu v0, v1, 0x32
    bnez  v0, gp_zero
    addiu v0, v1, -0x32
    j     gp_end
    sb    v0, 0x1515(a0)
gp_zero:
    sb    zero, 0x1515(a0)
gp_end:
    jr    ra
    nop
"""

# alpha 0x80140CEC (efeito de rastro tipo 0x10, osso = BYTE[0x801B2394 + obj[3]]) com obj[3] = TRAIL_ID no lugar do id do lutador
ASM_TRAIL = """
trail:                              # EX2 0x8017122C (efeito de modelo 0x10, osso 18)
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    jal   F_POOL2
    move  s0, a0
    move  v1, v0
    beqz  v1, tr_end
    addiu v0, zero, 1
    sb    v0, 0(v1)
    addiu v0, zero, 0x10
    sb    v0, 2(v1)
    addiu v0, zero, TRAIL_ID
    sw    s0, 0xb8(v1)
    sb    v0, 3(v1)
tr_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
"""

ASM_GB = """
gb:                                 # EX2 0x8002ECF8 (s0 = lutador)
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    move  s0, a0
    sw    ra, 0x14(sp)
    lbu   v1, 5(s0)                 # subestado
    nop
    beqz  v1, gb_s0
    addiu v0, zero, 1
    beq   v1, v0, gb_s1
    move  a0, s0
    j     gb_s2
    nop
gb_s0:                              # subestado 0: postura, vira, paga 50, anima, particulas no pe
    lbu   v1, 0x1513(s0)
    sb    v0, 5(s0)
    addiu v0, zero, 3
    beq   v1, v0, gb_0b
    move  a0, s0
    jal   F_TURN
    addiu a1, zero, 0x800
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, gb_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
gb_0a:
    sh    v0, 0x70(s0)
    move  a0, s0
gb_0b:
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    nop
    sh    v0, 0x12(s0)
    lhu   v0, 8(v1)
    move  a0, s0
    jal   gb_pay                    # EX2 0x801AB804: paga 50 da barra
    sh    v0, 0x1a(s0)
    move  a0, s0
    addiu a1, zero, ANIM_GB
    jal   F_ANIM
    sb    zero, 0x1513(s0)
    addiu a0, s0, FOOT_OFFSET       # (alpha) as particulas que o GB do Ryu cria no osso 7, aqui no osso 18 (o pe)
    jal   F_PART
    addiu a1, zero, PARTICLE_ID
gb_s1:                              # subestado 1: vira; no quadro 0x1B a voz e o subestado 2
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x1b
    bnez  v0, gb_1x
    addiu a2, zero, VOICE_GB
    move  a3, zero
    lbu   a0, 2(s0)
    lhu   a1, 0x70(s0)
    lbu   v0, 5(s0)
    andi  a1, a1, 1
    addiu v0, v0, 1
    jal   F_VOICE
    sb    v0, 5(s0)
gb_1x:
    move  a0, s0
gb_s2:                              # subestados 1 e 2: vira (de novo), avanca o quadro, no 0x14 o rastro, no fim a postura
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x14
    bne   v1, v0, gb_2a
    nop
    jal   trail                     # EX2 0x8017122C: a "bolinha" no osso 18
    move  a0, s0
gb_2a:
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, gb_end
    nop
    jal   F_POSTURE
    move  a0, s0
gb_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
"""

ASM_THUNKS = """
thunk_hi:                           # estado 5 (236236+P): Tiger Cannon alto
    lui   t0, %hi(SCRATCH)
    addiu t0, t0, %lo(SCRATCH)
    sw    zero, SC_FLAG(t0)
    addiu t1, zero, ANIM_SHOT_HI
    j     cannon
    sw    t1, SC_ANIM(t0)
"""

ASM_CANNON = """
cannon:                             # EX2 0x8002F688 (s1 = lutador, s2 = rascunho)
    addiu sp, sp, -0x20
    sw    s1, 0x14(sp)
    move  s1, a0
    sw    ra, 0x18(sp)
    sw    s0, 0x10(sp)
    sw    s2, 0x1c(sp)
    lui   s2, %hi(SCRATCH)
    addiu s2, s2, %lo(SCRATCH)
    lbu   v1, 5(s1)                 # subestado
    addiu a2, zero, 1
    beq   v1, a2, cn_s1
    slti  v0, v1, 2
    beqz  v0, cn_ge2
    addiu v0, zero, 2
    beqz  v1, cn_s0
    addiu v0, zero, 3
    j     cn_def
    nop
cn_ge2:
    beq   v1, v0, cn_s2
    nop
    j     cn_def
    nop
cn_s0:                              # subestado 0: postura (0 alto, 1 baixo), vira, anima; nivel do ataque; sem bola ainda
    lw    v1, SC_FLAG(s2)           # EX2 +0x16F8
    sb    a2, 5(s1)
    sb    v1, 0x1513(s1)
    andi  v1, v1, 0xff
    beq   v1, v0, cn_s0b
    move  a0, s1
    jal   F_TURN
    addiu a1, zero, 0x800
    lhu   v1, 0x70(s1)
    nop
    andi  v0, v1, 0x80
    bnez  v0, cn_s0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
cn_s0a:
    sh    v0, 0x70(s1)
cn_s0b:
    move  a0, s1
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s1)
    lhu   v0, 0x70(s1)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s1)
    move  a0, s1
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    lw    a1, SC_ANIM(s2)           # EX2 +0x16F4
    sh    v0, 0x12(s1)
    lhu   v1, 8(v1)
    addiu v0, zero, CANNON_LEVEL    # +0x151A/+0x151C (EX2: 0xE; alpha: a constante do Shinku-Hado)
    sb    v0, 0x151c(s1)
    sb    v0, 0x151a(s1)
    addiu v0, zero, 4               # pausa do quadro 6 (EX2 +0x1704)
    sw    zero, 0x13a0(s1)          # EX2 +0x1700: sinal de soltar (a bola do alpha le +0x13A0 do dono)
    sw    v0, SC_HOLD(s2)
    move  a0, s1
    jal   F_ANIM
    sh    v1, 0x1a(s1)
cn_s1:                              # subestado 1: pausa no quadro 6; flash e debito no 5; no quadro 7 a voz e a bola
    lh    v1, 0x1da(s1)
    addiu v0, zero, 6
    bne   v1, v0, cn_1a
    nop
    lw    v0, SC_HOLD(s2)
    nop
    addiu v0, v0, -1
    bnez  v0, cn_end
    sw    v0, SC_HOLD(s2)
cn_1a:
    jal   F_ADV
    move  a0, s1
    lh    v1, 0x1da(s1)
    addiu v0, zero, 5
    bne   v1, v0, cn_1c
    nop
    jal   F_FLASH                   # EX2 0x80031A28(8, lado, 0): o efeito tipo 8 (flash do super) que paga os 50
    nop
    move  a0, v0
    beqz  a0, cn_1c
    addiu v0, zero, 1
    sb    v0, 0(a0)
    addiu v0, zero, 8
    sb    v0, 2(a0)
    lbu   v1, 0x70(s1)
    addiu v0, zero, FLASH_BONE
    sh    zero, 0xa(a0)
    sh    v0, 0x3a(a0)
    sh    zero, 8(a0)
    andi  v1, v1, 1
    sb    v1, 3(a0)
cn_1c:
    lh    v0, 0x1da(s1)
    nop
    slti  v0, v0, 7
    bnez  v0, cn_end
    nop
    lbu   a0, 2(s1)
    lhu   a1, 0x70(s1)
    lbu   v0, 5(s1)
    andi  a1, a1, 1
    addiu v0, v0, 1
    addiu a2, zero, VOICE_CANNON
    move  a3, zero
    jal   F_VOICE
    sb    v0, 5(s1)
    lhu   a0, 0x70(s1)              # (alpha) objeto livre do lado, DIRETO como o Shinku-Hado do Ryu (0x80046520): sem a regra
    jal   F_SLOT                    # de "uma bola por vez" do Tiger Shot, o Cannon sai com um Shot no ar (slot proprio no EX2)
    andi  a0, a0, 1
    beqz  v0, cn_end
    move  s0, v0
    addiu v1, zero, CHEIGHT_HIGH    # altura: halfword 0x80044654 do overlay do lado (lido no lancamento da bola)
    lui   a0, %hi(HEIGHT_HW)
    addiu a0, a0, %lo(HEIGHT_HW)
    sh    v1, 0(a0)
    move  a0, s0
    move  a1, s1
    move  a2, zero
    jal   F_NEWOBJ                  # EX2 0x8019AED4(slot, f, tipo 0x21, forca 0) -> alpha 0x8014E3C4 (tipo 0)
    move  a3, zero
    sb    zero, 3(s0)               # linha de sprite 0, como o Hadouken
    lui   v1, %hi(LINES_CANNON)
    addiu v1, v1, %lo(LINES_CANNON)
    sw    v1, 0x10b8(s0)            # linha propria do Cannon: velocidade 0x7A0 e registro do Sagat 9
    sh    zero, 0xae(s0)            # desenho no mesmo y da colisao (o objeto do EX2 e desenhado onde esta)
    lui   a1, %hi(HEIGHT_HW)
    addiu a1, a1, %lo(HEIGHT_HW)
    lh    a1, 0(a1)
    lhu   v0, 0x16(s1)
    nop
    addu  v0, v0, a1
    addiu v0, v0, -0x130            # y do dono - 0x130 + u16: o mesmo valor que o lancamento regrava (colisao)
    sh    v0, 0x16(s0)
    addiu v0, zero, SHOCK_DY_HIGH   # esfera de choque bola x bola do EX2 (+0xD0 = y + 0x20, +0xD4 = 0x50): ver sagat_ball_shock.h
    sb    v0, 0x10c2(s0)
    addiu v0, zero, SHOCK_R_CANNON
    sb    v0, 0x10c3(s0)
    addiu v0, zero, 1
    sw    v0, 0x13a0(s1)            # a bola do EX2 voa desde a criacao: solta ja (a do alpha espera este sinal)
    j     cn_end
    nop
cn_s2:                              # subestado 2: no quadro 12 o subestado 3 (o som 0x2A do EX2 nao tem equivalente)
    lh    v0, 0x1da(s1)
    nop
    slti  v0, v0, 0xc
    bnez  v0, cn_def
    move  a0, s1
    addiu v0, zero, 3
    sb    v0, 5(s1)
cn_def:                             # termina a animacao e volta a postura
    jal   F_ADV
    move  a0, s1
    lbu   v0, 0x1d5(s1)
    nop
    andi  v0, v0, 1
    beqz  v0, cn_end
    nop
    jal   F_POSTURE
    move  a0, s1
cn_end:
    lw    ra, 0x18(sp)
    lw    s2, 0x1c(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

# Troca da palavra 0x80045100 do bloco do Hadouken do Ryu (`beqz v0,0x80045158`, depois de "o outro da dupla esta ativo e o bit 7
# de +3 esta desligado" -> recusa): vira `j gate`. A palavra seguinte (atraso, `addiu a1,s0,0x135c`) roda como antes; a0 = s0.
# Aqui vale a regra de `ball_slot` (so um Tiger Shot recusa o novo Shot), e nao a do Ryu: com o Tiger Cannon vivo o Shot sai.
ASM_GATE = """
gate:
    jal   BALL_SLOT                 # v0 = objeto livre ou 0 (recusa); preserva s0
    move  a0, s0
    beqz  v0, ga_no
    move  a0, s0
    j     GATE_OK                   # 0x80045108: segue a criacao do estado 0 (setmode 0x13)
    nop
ga_no:
    j     GATE_NO                   # 0x80045158: recusa, como a palavra original
    addiu a1, s0, 0x135c
"""

ASM_RAID = """
raid:                               # EX2 0x8002F8C4 (s0 = lutador, s1 = rascunho 2); estado 6 do alpha (EX2: 7)
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    ra, 0x18(sp)
    move  s0, a0
    lui   s1, %hi(SCRATCH2)
    addiu s1, s1, %lo(SCRATCH2)
    lbu   v1, 5(s0)                 # subestado (0..3; o resto avanca e termina)
    addiu a2, zero, 1
    beq   v1, a2, rd_s1
    slti  v0, v1, 2
    beqz  v0, rd_ge2
    addiu v0, zero, 2
    beqz  v1, rd_s0
    move  a0, s0
    j     rd_def
    nop
rd_ge2:
    beq   v1, v0, rd_s2
    addiu v0, zero, 3
    beq   v1, v0, rd_s3
    nop
    j     rd_def
    nop
rd_s0:                              # subestado 0: vira, anima 0x32D (EX2 0x8002F914); cai no subestado 1 no mesmo tique
    addiu a1, zero, 0x800
    sb    a2, 5(s0)
    sw    zero, S2_A(s1)            # EX2 +0x1634
    sw    zero, S2_B(s1)            # EX2 +0x1638
    jal   F_TURN
    sb    zero, 0x1513(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, rd_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
rd_0a:
    sh    v0, 0x70(s0)
    move  a0, s0
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    move  a0, s0
    sh    v0, 0x12(s0)
    lhu   v0, 8(v1)
    addiu a1, zero, ANIM_RAID
    jal   F_ANIM
    sh    v0, 0x1a(s0)
    addiu v0, zero, 1               # +0x17B4/+0x17B2 = 1 (EX2 0x8002F998)
    sb    v0, 0x151c(s0)
    sb    v0, 0x151a(s0)
rd_s1:                              # subestado 1: vira, roteiro x (avanca e integra); quadros 1, 3 e 69 tem evento
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    move  a0, s0
    lui   a1, %hi(RAID_X)
    addiu a1, a1, %lo(RAID_X)
    jal   F_SCRIPT                  # EX2 0x801A7B18 (+0x1634): avanca a animacao e integra
    addiu a2, s1, S2_A
    lh    v0, 0x1da(s0)             # [EX2: do quadro 13 em diante +0x15C2 = 100 (escala de tempo): nao traduzido]
    nop
    slti  v0, v0, 0x10              # nos quadros < 16 o nivel +0x151A/+0x151C volta a 1 (EX2 0x8002F9F0)
    beqz  v0, rd_1a
    addiu v0, zero, 1
    sb    v0, 0x151c(s0)
    sb    v0, 0x151a(s0)
rd_1a:
    lh    v1, 0x1da(s0)             # EX2: jump table 0x800381DC, indice = quadro - 1
    addiu v0, zero, 1
    beq   v1, v0, rd_flash          # quadro 1: flash (EX2 0x8002FA44)
    addiu v0, zero, 3
    beq   v1, v0, rd_voice          # quadro 3: voz (EX2 0x8002FA7C)
    addiu v0, zero, 0x45
    beq   v1, v0, rd_jump           # quadro 69: salto (EX2 0x8002FAE0); 20/22/33/44/52 so tem no-ops
    nop
    j     rd_end
    nop
rd_flash:                           # EX2 0x80031A28(8, lado, 0) com +0x3A = 0xE; o efeito do alpha debita os 50
    jal   F_FLASH
    nop
    move  a0, v0
    beqz  a0, rd_end
    addiu v0, zero, 1
    sb    v0, 0(a0)
    addiu v0, zero, 8
    sb    v0, 2(a0)
    lbu   v1, 0x70(s0)
    addiu v0, zero, RAID_FLASH_BONE
    sh    zero, 0xa(a0)
    sh    v0, 0x3a(a0)
    sh    zero, 8(a0)
    andi  v1, v1, 1
    sb    v1, 3(a0)
    j     rd_end
    nop
rd_voice:                           # EX2 0x801B6488(id, lado, 6, 0)
    addiu a2, zero, VOICE_RAID
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
    j     rd_end
    nop
rd_jump:                            # EX2 0x8002FAE0: salto (vx 0x380, arrasto -0x13, vy +28, gravidade -4,44), 0x32E no quadro 69
    lui   v1, 0xfffb
    ori   v1, v1, 0x9000
    move  a0, s0
    addiu a1, zero, ANIM_RAID2
    addiu v0, zero, 0x380
    sw    v0, 0x40(s0)
    addiu v0, zero, -0x13
    sw    v0, 0x44(s0)
    lui   v0, 0x1c
    sw    v0, 0x2c(s0)
    lbu   v0, 5(s0)
    addiu a2, zero, 0x45
    sw    v1, 0x38(s0)
    addiu v1, zero, 3
    sb    v1, 0x1513(s0)
    addiu v0, v0, 1
    jal   F_ANIMAT                  # EX2 0x8013DEC8(f, 0x32E, 0x45); [o efeito de modelo 0x80031AA8(0x53) nao foi traduzido]
    sb    v0, 5(s0)
    j     rd_end
    nop
rd_s2:                              # subestado 2 (EX2 0x8002FB44): sobe ate o apice
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v0, 0x2e(s0)
    nop
    bgtz  v0, rd_end
    nop
    lbu   v0, 5(s0)
    sw    zero, 0x2c(s0)
    sw    zero, 0x38(s0)
    addiu v0, v0, 1
    j     rd_end
    sb    v0, 5(s0)
rd_s3:                              # subestado 3 (EX2 0x8002FB90): paira, desce no quadro 82 e pousa
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x5f
    beqz  v0, rd_3a
    nop
    jal   F_ADV
    move  a0, s0
rd_3a:
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x52
    bne   v1, v0, rd_3b
    lui   v1, 0xfffd
    ori   v1, v1, 0xd000
    addiu v0, zero, -0x7000
    sw    v0, 0x2c(s0)
    sw    v1, 0x38(s0)
rd_3b:
    jal   F_LAND2                   # EX2 0x801ABCB4: teste de pouso
    move  a0, s0
    beqz  v0, rd_end
    addiu a1, zero, ANIM_RAID2
    move  a0, s0
    lbu   v0, 5(a0)
    addiu a2, zero, 0x63
    sb    zero, 0x1513(a0)
    sw    zero, 0x2c(a0)
    sw    zero, 0x38(a0)
    addiu v0, v0, 1
    jal   F_ANIMAT                  # continua a 0x32E no quadro 99
    sb    v0, 5(a0)
    j     rd_end
    nop
rd_def:                             # subestado 4 em diante: termina a animacao e volta a postura
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, rd_end
    nop
    jal   F_POSTURE
    move  a0, s0
rd_end:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

ASM_CYCLONE = """
cyclone:                            # EX2 0x8002FC4C (s0 = lutador, s1 = rascunho 2); estado 7 do alpha (EX2: 8)
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    ra, 0x18(sp)
    move  s0, a0
    lui   s1, %hi(SCRATCH2)
    addiu s1, s1, %lo(SCRATCH2)
    lbu   v1, 5(s0)                 # subestado 0..7 (EX2: jump table 0x800382F4); o resto avanca e termina
    nop
    beqz  v1, cy_s0
    addiu v0, zero, 1
    beq   v1, v0, cy_s1
    addiu v0, zero, 2
    beq   v1, v0, cy_s2
    addiu v0, zero, 3
    beq   v1, v0, cy_s3
    addiu v0, zero, 4
    beq   v1, v0, cy_s4
    addiu v0, zero, 5
    beq   v1, v0, cy_s5
    addiu v0, zero, 6
    beq   v1, v0, cy_s6
    addiu v0, zero, 7
    beq   v1, v0, cy_s7
    nop
    j     cy_def
    nop
cy_s0:                              # subestado 0 (EX2 0x8002FC8C): init, anima 0x32F, e executa o corpo do 2 no mesmo tique
    move  a0, s0
    lbu   v0, 5(s0)
    addiu a1, zero, 0x800
    sw    zero, S2_B(s1)
    sw    zero, S2_A(s1)
    sw    zero, S2_ROUND(s1)        # rodada 0 (o EX2 conta com o +6 zerado pelo modo)
    sb    zero, 0x1513(s0)
    addiu v0, v0, 1
    jal   F_TURN
    sb    v0, 5(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, cy_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
cy_0a:
    sh    v0, 0x70(s0)
    move  a0, s0
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    addiu v0, zero, 8               # +0x17B4/+0x17B2 = 8
    sb    v0, 0x151c(s0)
    sb    v0, 0x151a(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    move  a0, s0
    sh    v0, 0x12(s0)
    lhu   v0, 8(v1)
    addiu a1, zero, ANIM_CYC0
    jal   F_ANIM
    sh    v0, 0x1a(s0)
cy_s1:                              # subestado 1 (EX2 0x8002FD28): so soma 1 e executa o corpo do 2
    lbu   v0, 5(s0)
    nop
    addiu v0, v0, 1
    sb    v0, 5(s0)
cy_s2:                              # subestado 2 (EX2 0x8002FD38): flash no quadro 0, voz no 1, roteiros; no quadro 3 salta
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    lh    v0, 0x1da(s0)
    nop
    bnez  v0, cy_2a
    nop
    jal   F_FLASH                   # EX2 0x80031A28(8, lado, 0) com +0x3A = 2; o efeito do alpha debita os 50
    nop
    move  a0, v0
    beqz  a0, cy_2a
    addiu v0, zero, 1
    sb    v0, 0(a0)
    addiu v0, zero, 8
    sb    v0, 2(a0)
    lbu   v1, 0x70(s0)
    addiu v0, zero, CYCLONE_FLASH_BONE
    sh    zero, 0xa(a0)
    sh    v0, 0x3a(a0)
    sh    zero, 8(a0)
    andi  v1, v1, 1
    sb    v1, 3(a0)
cy_2a:
    lh    v1, 0x1da(s0)
    addiu v0, zero, 1
    bne   v1, v0, cy_2b
    nop
    addiu a2, zero, VOICE_CYCLONE   # EX2 0x801B6488(id, lado, 4, 0)
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
cy_2b:
    move  a0, s0
    lui   a1, %hi(CYC_Y)
    addiu a1, a1, %lo(CYC_Y)
    jal   vscript                   # EX2 0x800319E0 (roteiro vertical s32, +0x1634)
    addiu a2, s1, S2_A
    move  a0, s0
    lui   a1, %hi(CYC_X0)
    addiu a1, a1, %lo(CYC_X0)
    jal   F_SCRIPT                  # EX2 0x801A7B18 (roteiro x de partida, +0x1638)
    addiu a2, s1, S2_B
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 3
    bnez  v0, cy_end
    addiu v1, zero, 3
    lbu   v0, 5(s0)
    sb    v1, 0x1513(s0)            # no ar: linha da rodada 0 (+0x40 = vx, +0x44 = -arrasto) e a velocidade para a frente
    addiu v0, v0, 1
    sb    v0, 5(s0)
    lui   v0, %hi(CYC_LINES)
    addiu v0, v0, %lo(CYC_LINES)
    lw    v1, 0(v0)
    nop
    sw    v1, 0x40(s0)
    lw    v0, 4(v0)
    move  a0, s0
    nop
    negu  v0, v0
    jal   F_VEL                     # EX2 0x801A776C
    sw    v0, 0x44(a0)
    j     cy_end
    nop
cy_s3:                              # subestado 3 (EX2 0x8002FE1C): no ar ate o quadro 21, entao no chao
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    move  a0, s0
    lui   a1, %hi(CYC_Y)
    addiu a1, a1, %lo(CYC_Y)
    jal   vscript
    addiu a2, s1, S2_A
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x15
    bne   v1, v0, cy_end
    nop
    lbu   v0, 5(s0)
    move  a0, s0
    sb    zero, 0x1513(s0)
    addiu v0, v0, 1
    jal   F_ZERO
    sb    v0, 5(a0)
    j     cy_end
    nop
cy_s4:                              # subestado 4 (EX2 0x8002FE84): no quadro 24 troca para a 0x330 (rodada 1)
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x18
    bne   v1, v0, cy_end
    addiu v1, zero, 0xff
    move  a0, s0
    lbu   v0, 5(s0)
    sb    v1, 0x1519(s0)
    addiu v0, v0, 1
    sb    v0, 5(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    sw    zero, S2_A(s1)
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    addiu a1, zero, ANIM_CYC1
    addiu v0, zero, 1
    sw    v0, S2_ROUND(s1)          # EX2 +6 = 1
    sw    a1, S2_ANIM(s1)           # EX2 +0x16F4
    jal   F_SETANIM                 # EX2 0x8013DC14
    nop
    j     cy_end
    nop
cy_s5:                              # subestado 5 (EX2 0x8002FEF8): roteiro x da rodada; no quadro 11 salta com a linha da rodada
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    move  a0, s0
    lui   a1, %hi(CYC_X1)
    addiu a1, a1, %lo(CYC_X1)
    jal   F_SCRIPT
    addiu a2, s1, S2_A
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0xb
    bnez  v0, cy_end
    addiu v1, zero, 3
    lbu   v0, 5(s0)
    lw    a1, S2_ROUND(s1)
    addiu v0, v0, 1
    sb    v0, 5(s0)
    sb    v1, 0x1513(s0)
    sll   a1, a1, 4                 # linha de 16 bytes da rodada: {vx, arrasto, vy, gravidade}
    lui   a0, %hi(CYC_LINES)
    addiu a0, a0, %lo(CYC_LINES)
    addu  a1, a1, a0
    lw    v0, 0(a1)
    nop
    sw    v0, 0x40(s0)
    lw    v0, 4(a1)
    nop
    negu  v0, v0
    sw    v0, 0x44(s0)
    lw    v0, 8(a1)
    nop
    sw    v0, 0x2c(s0)
    lw    v0, 0xc(a1)
    move  a0, s0
    nop
    negu  v0, v0
    jal   F_VEL
    sw    v0, 0x38(a0)
    j     cy_end
    nop
cy_s6:                              # subestado 6 (EX2 0x8002FFB0): voo; na rodada 2 troca para a 0x33A no quadro 16; no apice, +5++
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x10
    bne   v1, v0, cy_6a
    addiu v0, zero, ANIM_CYC2
    lw    v1, S2_ANIM(s1)
    nop
    bne   v1, v0, cy_6a
    addiu v0, zero, ANIM_CYC3
    sw    v0, S2_ANIM(s1)
    move  a0, s0
    move  a1, v0
    jal   F_ANIMAT                  # EX2 0x8013DEC8(f, 0x33A, 0x10)
    addiu a2, zero, 0x10
cy_6a:
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x25
    beqz  v0, cy_6b
    nop
    jal   F_ADV
    move  a0, s0
cy_6b:
    lh    v0, 0x2e(s0)
    nop
    bgez  v0, cy_end
    nop
    lbu   v0, 5(s0)
    lw    a1, S2_ANIM(s1)
    addiu v0, v0, 1
    move  a0, s0
    addiu a2, zero, 0x26
    jal   F_ANIMAT                  # continua a mesma animacao no quadro 38 (como o Tiger Blow)
    sb    v0, 5(s0)
    j     cy_end
    nop
cy_s7:                              # subestado 7 (EX2 0x8003004C): desce; ao pousar, quadro 64 e proxima rodada ou fim
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x3e
    beqz  v0, cy_7a
    nop
    jal   F_ADV
    move  a0, s0
cy_7a:
    jal   F_LAND2
    move  a0, s0
    beqz  v0, cy_end
    nop
    lbu   v0, 5(s0)
    move  a0, s0
    addiu v0, v0, 1
    jal   F_ZERO
    sb    v0, 5(s0)
    move  a0, s0
    lw    a1, S2_ANIM(s1)
    jal   F_ANIMAT
    addiu a2, zero, 0x40
    lw    v0, S2_ROUND(s1)
    addiu v1, zero, 3
    addiu v0, v0, 1
    sw    v0, S2_ROUND(s1)
    bne   v0, v1, cy_7b
    move  a0, s0
    lbu   v0, 5(s0)
    nop
    addiu v0, v0, 1
    j     cy_end
    sb    v0, 5(s0)
cy_7b:                              # rodada 1 ou 2 terminou: volta ao subestado 5 com a 0x331
    addiu a1, zero, ANIM_CYC2
    addiu v0, zero, 5
    sb    v0, 5(a0)
    addiu v0, zero, 0xff
    sb    v0, 0x1519(a0)
    sw    a1, S2_ANIM(s1)
    lhu   v0, 0x70(a0)
    addiu v1, zero, -0x19
    sw    zero, S2_A(s1)
    and   v0, v0, v1
    jal   F_SETANIM
    sh    v0, 0x70(a0)
    j     cy_end
    nop
cy_def:                             # subestado 8 em diante (EX2 0x80030124): termina a animacao e volta a postura
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, cy_end
    nop
    jal   F_POSTURE
    move  a0, s0
cy_end:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

# --- Bloco 3: Tiger Storm ------------------------------------------------------------------------------------------------
# Decisao (EX2 0x8002E270..0x8002E31C, o primeiro bloco da decisao do EX2, antes do Cannon): comando 236236 + soco (tabela do
# Shinku-Hado do Ryu, 6 passos, mascara 0x980; contador no rascunho do bloco 3), fora do ar, barra >= 0x96 (ou o atalho de
# depuracao), os TRES socos juntos (0x801A4E88(f, 0x980) inline: xor das tres ultimas leituras de botoes de +0x1500/1502/1504,
# ou +0x70 & 2, e o modo de jogo 4..6) e a permissao com o limiar 0x63. Se nao disparar, chama `sdecide` (Cyclone e decisao
# do Ryu) como antes: 236236 + um soco so continua dando o Tiger Cannon.
ASM_STDECIDE = """
stdecide:                           # no lugar do `jal sdecide` da decisao dos especiais (a0 = lutador)
    addiu sp, sp, -0x28
    sw    ra, 0x24(sp)
    sw    s0, 0x20(sp)
    move  s0, a0
    ori   v0, zero, STORM_STATE_N   # prioridade = estado 8 (EX2: 9)
    sw    v0, 0x10(sp)
    move  a0, s0
    lui   a1, %hi(SCRATCH3)         # contador do combinador (S3_CMD = +0)
    addiu a1, a1, %lo(SCRATCH3)
    lui   a2, %hi(CMD_SHINKU)
    addiu a2, a2, %lo(CMD_SHINKU)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, st_no
    ori   v0, zero, 3
    lbu   v1, 0x1513(s0)            # no ar: descarta
    nop
    beq   v1, v0, st_no
    nop
    lbu   v0, 0x1515(s0)            # barra >= 0x96 ou o atalho de depuracao (EX2: +0x70 & 0x200000)
    nop
    sltiu v0, v0, 0x96
    beqz  v0, st_bar
    nop
    lui   v0, 0x801d
    lhu   v0, 0x7894(v0)
    nop
    andi  v0, v0, 0x2000
    beqz  v0, st_no
    nop
st_bar:                             # EX2 0x801A4E88(f, 0x980): tres socos juntos
    lhu   v0, 0x70(s0)
    nop
    andi  v0, v0, 2
    bnez  v0, st_three
    lui   v1, 0x801d
    lbu   v1, 0x39b9(v1)            # modo de jogo (EX2 0x801E6671): so 4..6
    nop
    addiu v1, v1, -4
    sltiu v1, v1, 3
    beqz  v1, st_no
    nop
    lhu   v0, 0x1504(s0)
    lhu   v1, 0x1502(s0)
    lhu   a0, 0x1500(s0)
    nop
    xor   v0, v0, v1
    xor   v1, v1, a0
    or    v0, v0, v1
    andi  v0, v0, 0x980
    xori  v0, v0, 0x980
    bnez  v0, st_no
    nop
st_three:
    move  a0, s0
    ori   a1, zero, 0x63            # permissao (EX2 0x801AC0C8(f, 0x63, 9))
    jal   F_PERM
    ori   a2, zero, STORM_STATE_N
    beqz  v0, st_no
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, STORM_STATE_N
    sb    v0, 0x1517(s0)
    lui   v1, %hi(SCRATCH3)
    addiu v1, v1, %lo(SCRATCH3)
    sw    zero, S3_CMD(v1)          # zera o contador do Storm e os do Cyclone e do 236+K, como o Cyclone
    sw    zero, 0x136c(s0)
    sw    zero, 0x1364(s0)
    lbu   v0, 0x18(sp)
    nop
    sb    v0, 0x1518(s0)
    beq   zero, zero, st_end        # disparou: nem o Cyclone nem a decisao do Ryu rodam
    nop
st_no:
    jal   sdecide                   # nao disparou: tudo como antes
    move  a0, s0
st_end:
    lw    ra, 0x24(sp)
    lw    s0, 0x20(sp)
    jr    ra
    addiu sp, sp, 0x28
"""

# Tiger Storm (EX2 0x800301C4, estado 9 -> alpha 8). s0 = lutador, s1 = rascunho 3, s2 = objeto do final.
# EX2: subestado 0 (0x800302A0) init + voz 3 e cai no 1 (0x800303B4); 1 anima ate o quadro 5 (custo, flash); 2 (0x800304C4)
# quadros 12/25/26/33; 3 (0x800305B4) 40/55/70; 4 (0x800306AC) 79/124 (aqui STORM_S4_END); 5 (0x80030798) o final (anim 0x336, voz 8; no EX2 a
# avaliacao do mini-jogo e a criacao do objeto); 6 (0x80030950) carga e, no quadro 0x3C, +5++; 7+ termina a animacao.
# SEM o mini-jogo: nenhuma captura de apertos, nenhuma marca, nenhuma avaliacao; o final vale 6 acertos (STORM_HITS).
ASM_STORM = """
storm:
    addiu sp, sp, -0x28
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    s2, 0x18(sp)
    sw    ra, 0x1c(sp)
    move  s0, a0
    lui   s1, %hi(SCRATCH3)
    addiu s1, s1, %lo(SCRATCH3)
    lbu   v1, 5(s0)                 # subestado 0..6 (EX2: jump table 0x80038314); o resto termina a animacao
    lh    t0, 0x1da(s0)
    addiu v0, v1, -3                # subestados 3 e 4, quadros STORM_PULL_FROM..STORM_PULL_TO-1 (entre o 2o e o 3o chute):
    sltiu v0, v0, 2                 # o adversario lancado (acima de STORM_PULL_Y) fica a STORM_PULL_DIST do Sagat em x
    beqz  v0, sm_go
    nop
    slti  v0, t0, STORM_PULL_FROM
    bnez  v0, sm_go
    slti  v0, t0, STORM_PULL_TO
    beqz  v0, sm_go
    lw    a0, 0x68(s0)              # adversario
    nop
    beqz  a0, sm_go
    nop
    lh    v0, 0x16(a0)              # y do adversario (cima = negativo)
    nop
    slti  v0, v0, STORM_PULL_Y
    beqz  v0, sm_go
    lh    a1, 0x12(s0)              # x do Sagat
    lh    a2, 0x12(a0)              # x do adversario (so para saber de que lado esta)
    addiu a3, zero, STORM_PULL_DIST
    slt   v0, a2, a1
    beqz  v0, sm_px
    nop
    negu  a3, a3                    # adversario a esquerda
sm_px:
    addu  a1, a1, a3
    sll   a1, a1, 16
    sw    a1, 0x10(a0)              # x 16.16 (+0x10 fracao, +0x12 inteiro)
sm_go:
    beqz  v1, sm_s0
    addiu v0, zero, 1
    beq   v1, v0, sm_s1
    addiu v0, zero, 2
    beq   v1, v0, sm_s2
    addiu v0, zero, 3
    beq   v1, v0, sm_s3
    addiu v0, zero, 4
    beq   v1, v0, sm_s4
    addiu v0, zero, 5
    beq   v1, v0, sm_s5
    addiu v0, zero, 6
    beq   v1, v0, sm_s6
    nop
    j     sm_def
    nop
sm_s0:                              # subestado 0 (EX2 0x800302A0): vira, anima a 0x332, voz 3; cai no corpo do 1 no mesmo tique
    sw    zero, S3_OBJ(s1)          # nenhuma bola na mao (um golpe anterior interrompido pode ter deixado o ponteiro)
    move  a0, s0
    lbu   v0, 5(s0)
    addiu a1, zero, 0x800
    sb    zero, 0x1513(s0)
    addiu v0, v0, 1
    jal   F_TURN
    sb    v0, 5(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, sm_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
sm_0a:
    sh    v0, 0x70(s0)
    move  a0, s0
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    addiu v0, zero, STORM_LEVEL     # +0x17B4/+0x17B2 (EX2: 0x13)
    sb    v0, 0x151c(s0)
    sb    v0, 0x151a(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    move  a0, s0
    sh    v0, 0x12(s0)
    lhu   v0, 8(v1)
    addiu a1, zero, ANIM_STORM
    jal   F_ANIM
    sh    v0, 0x1a(s0)
    addiu a2, zero, VOICE_ST_START  # voz 3 (EX2 0x80030338)
    lhu   a1, 0x70(s0)              # EX2 0x801B6488(id, +0x70 & 1, indice, 0)
    lbu   a0, 2(s0)
    andi  a1, a1, 1
    jal   F_VOICE
    move  a3, zero
sm_s1:                              # subestado 1 (EX2 0x800303B4): vira, avanca; no quadro 5 o custo e o flash
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 5
    bne   v1, v0, sm_end
    nop
    lbu   v0, 5(s0)                 # (EX2: aqui trocaria para a 0x333 se o adversario ja esta no combo: omitido)
    nop
    addiu v0, v0, 1
    sb    v0, 5(s0)
    lui   v0, 0x801d
    lbu   v1, 0x39b9(v0)            # modo de jogo != 5: debita 2 x 50 (EX2: -100 com piso 0 em 0x80030484)
    addiu v0, zero, 5
    beq   v1, v0, sm_fl
    nop
    jal   gb_pay
    move  a0, s0
    jal   gb_pay
    move  a0, s0
sm_fl:                              # EX2 0x8017ED14(f, 0): o efeito tipo 8 (flash do super) que debita os 50 finais
    addiu v0, zero, 3               # +0x17AE = 3 no EX2: o flash do nivel 3 e vermelho
    jal   F_FLASH
    sb    v0, 0x1516(s0)
    move  a0, v0
    beqz  a0, sm_end
    addiu v0, zero, 1
    sb    v0, 0(a0)
    addiu v0, zero, 8
    sb    v0, 2(a0)
    lbu   v1, 0x70(s0)
    addiu v0, zero, STORM_FLASH_BONE
    sh    zero, 0xa(a0)
    sh    v0, 0x3a(a0)
    sh    zero, 8(a0)
    andi  v1, v1, 1
    j     sm_end
    sb    v1, 3(a0)
sm_s2:                              # subestado 2 (EX2 0x800304C4): quadros 12 (voz 0xA, no ar), 25 (limpa), 26 (chao), 33 (+5)
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 12
    beq   v1, v0, sm_2v
    addiu v0, zero, 25
    beq   v1, v0, sm_clr
    addiu v0, zero, 26
    beq   v1, v0, sm_2z
    addiu v0, zero, 33
    beq   v1, v0, sm_next
    nop
    j     sm_end
    nop
sm_2v:
    addiu v0, zero, 3
    sb    v0, 0x1513(s0)
    addiu a2, zero, VOICE_ST_Q12
    lhu   a1, 0x70(s0)              # EX2 0x801B6488(id, +0x70 & 1, indice, 0)
    lbu   a0, 2(s0)
    andi  a1, a1, 1
    jal   F_VOICE
    move  a3, zero
    j     sm_end
    nop
sm_2z:
    j     sm_end
    sb    zero, 0x1513(s0)
sm_clr:                             # +0x17B1 = 0xFF, +0x70 &= ~0x19
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    j     sm_end
    sh    v0, 0x70(s0)
sm_next:                            # +5++
    lbu   v0, 5(s0)
    nop
    addiu v0, v0, 1
    j     sm_end
    sb    v0, 5(s0)
sm_s3:                              # subestado 3 (EX2 0x800305B4): quadros 40 (voz 9), 55 (limpa), 70 (+5)
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x28
    beq   v1, v0, sm_3v
    addiu v0, zero, 0x37
    beq   v1, v0, sm_clr
    addiu v0, zero, 0x46
    beq   v1, v0, sm_next
    nop
    j     sm_end
    nop
sm_3v:
    addiu a2, zero, VOICE_ST_Q40
    lhu   a1, 0x70(s0)              # EX2 0x801B6488(id, +0x70 & 1, indice, 0)
    lbu   a0, 2(s0)
    andi  a1, a1, 1
    jal   F_VOICE
    move  a3, zero
    j     sm_end
    nop
sm_s4:                              # subestado 4 (EX2 0x800306AC): quadros 79 (voz 0xB) e 124 (limpa e +5)
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x4f
    beq   v1, v0, sm_4v
    addiu v0, zero, STORM_S4_END   # (EX2: 0x7C)
    bne   v1, v0, sm_end
    nop
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    sh    v0, 0x70(s0)
    j     sm_next
    nop
sm_4v:
    addiu a2, zero, VOICE_ST_Q79
    lhu   a1, 0x70(s0)              # EX2 0x801B6488(id, +0x70 & 1, indice, 0)
    lbu   a0, 2(s0)
    andi  a1, a1, 1
    jal   F_VOICE
    move  a3, zero
    j     sm_end
    nop
sm_s5:                              # subestado 5 (EX2 0x80030798): o final; sem a avaliacao do mini-jogo (0 acertos no tempo)
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    lbu   v0, 5(s0)
    move  a0, s0
    addiu v0, v0, 1
    sb    v0, 5(s0)
    jal   F_ANIM                    # 0x336 do EX2 (id servido 0x352)
    addiu a1, zero, ANIM_STORM_END
    sw    zero, S3_OBJ(s1)
    sw    zero, S3_TICK(s1)
    lhu   a0, 0x70(s0)              # (EX2: o objeto final nasce aqui, na mao) o tipo 6 do Shinku-Hado do Ryu, cedo
    jal   F_SLOT
    andi  a0, a0, 1
    beqz  v0, sm_5v
    move  s2, v0
    sw    zero, 0x13a0(s0)          # sem o sinal de soltar: o estagio 1 do objeto segue a mao
    move  a0, s2
    move  a1, s0
    addiu a2, zero, 6
    jal   F_NEWOBJ
    move  a3, zero
    sb    zero, 3(s2)               # linha de sprite 0, como o Shinku-Hado do Ryu
    sw    s2, S3_OBJ(s1)
sm_5v:
    addiu a2, zero, VOICE_ST_END    # voz 8 (EX2 0x80030928)
    lhu   a1, 0x70(s0)              # EX2 0x801B6488(id, +0x70 & 1, indice, 0)
    lbu   a0, 2(s0)
    andi  a1, a1, 1
    jal   F_VOICE
    move  a3, zero
    j     sm_end
    nop
sm_s6:                              # subestado 6 (EX2 0x80030950): avanca; a bola na mao ate o quadro 0x39 (solta), 0x3C +5
    lh    v1, 0x1da(s0)             # a camera lenta da carga (EX2: +0x15C2): ate STORM_SLOW_END so anda STORM_SLOW de cada 8 tiques
    lw    v0, S3_TICK(s1)
    slti  v1, v1, STORM_SLOW_END
    beqz  v1, sm_6a
    addiu v0, v0, STORM_SLOW
    sltiu v1, v0, 8
    bnez  v1, sm_6b
    sw    v0, S3_TICK(s1)
    addiu v0, v0, -8
sm_6a:
    sw    v0, S3_TICK(s1)
    jal   F_ADV
    move  a0, s0
sm_6b:
    lw    s2, S3_OBJ(s1)
    lh    v1, 0x1da(s0)
    beqz  s2, sm_6c                 # sem bola (nao havia objeto livre, ou ja solta)
    nop
    lbu   v0, 0(s2)                 # o objeto ainda e nosso? (vivo e com este dono; senao o ponteiro e esquecido)
    lw    a0, 0x10b4(s2)
    beqz  v0, sm_6k
    nop
    bne   a0, s0, sm_6k
    nop
    slti  v0, v1, STORM_FIRE
    bnez  v0, sm_hold
    nop
    j     sm_fix                    # quadro >= STORM_FIRE (EX2: 0x39): solta (`j`: o gerador das variantes nativas declara o alvo)
    nop
sm_hold:                            # antes do quadro STORM_FIRE: a bola fica na mao e segura o adversario com acertos
    lbu   v0, 4(s2)
    addiu a1, zero, 1
    beqz  v0, sm_6c                 # o init do objeto ainda nao rodou (ele grava +0xA, +0x72, +0x10C0 e a linha)
    nop
    sltiu v1, v0, 5
    beqz  v1, sm_6c                 # estagio 5/6 (esmaecer/fim): nao mexe
    nop
    sb    a1, 7(s2)                 # +7 = 1: o handler (0x8004BCDC) so desenha a esfera 3D e as fagulhas (0x8014F518/0x8014FE30) com +7 != 0
    lbu   v1, 0x10c0(s2)            # raio de acerto e tamanho: nasce com o da linha (0x20) e cresce ate STORM_HOLD_RADIUS (EX2: +0x1708)
    addiu a0, zero, STORM_HOLD_RADIUS
    addiu v1, v1, STORM_GROW
    slt   a2, a0, v1
    beqz  a2, sm_hg
    nop
    move  v1, a0
sm_hg:
    sb    v1, 0x10c0(s2)
    # A bola fica ENTRE AS MAOS em todo quadro, tambem na pausa de cada acerto, como no EX2 (0x800348FC chama 0x80034428 na pausa).
    # O handler do Ryu so segue a mao no estagio 1 com +5 = 0: a cada acerto a bola parava no lugar e a mao subia sem ela.
    lw    a0, BONE_HAND_A(s0)       # ossos 7 e 11 (EX2 +0x848 e +0xBA8)
    lw    a2, BONE_HAND_B(s0)
    lw    a3, BONE_HAND_A+4(s0)
    addu  a0, a0, a2
    sra   a0, a0, 1
    sh    a0, 0x12(s2)
    lw    a2, BONE_HAND_B+4(s0)
    lw    a0, BONE_HAND_A+8(s0)
    addu  a3, a3, a2
    sra   a3, a3, 1
    sh    a3, 0x16(s2)
    lw    a2, BONE_HAND_B+8(s0)
    nop
    addu  a0, a0, a2
    sra   a0, a0, 1
    bne   v0, a1, sm_hp             # nao e o estagio 1 (o acerto em curso: +4 = 4/3)
    sh    a0, 0x1a(s2)
sm_h1:
    sb    a1, 5(s2)                 # estagio 1: "voo" parado (+5 = 1, +0x40 = 0), que nao reposiciona a bola na ponta da mao do Ryu
    addiu v0, zero, STORM_HOLD_LIFE
    sh    v0, 8(s2)                 # vida curta, regravada a cada quadro: se o Sagat e interrompido, a bola acaba sozinha
    jal   F_ZERO
    move  a0, s2
    sw    zero, 0x40(s2)
    lh    v1, 0x1da(s0)
    lbu   v0, 0x10c1(s2)
    slti  v1, v1, STORM_HOLD_END
    andi  v0, v0, 0xfd              # a partir de STORM_HOLD_END a bola nao acerta: a mao passa por tras do Sagat antes de soltar
    beqz  v1, sm_he
    nop
    ori   v0, v0, 2                 # liga o teste de acerto (o acerto o desliga; o fim da pausa o religa)
    j     sm_hr
    sb    v0, 0x10c1(s2)
sm_he:                              # a mao vai buscar a bola atras: o adversario lancado pela bola fica suspenso (no EX2, a camera lenta) e
    sb    v0, 0x10c1(s2)            # desce ate STORM_FLY_Y, onde o corpo dele esta na altura da bola que vai sair
    lw    a0, 0x68(s0)
    addiu v0, zero, 0x1c
    beqz  a0, sm_hr
    nop
    lbu   v1, 0x1512(a0)
    lbu   a2, 0x1517(a0)
    bne   v1, v0, sm_hr
    addiu v0, zero, 0x18            # a reacao 0x0E (lancado), a dos acertos da bola
    bne   a2, v0, sm_hr
    lh    a1, 0x16(a0)
    addiu v0, zero, STORM_FLY_Y
    slt   v1, a1, zero
    beqz  v1, sm_hr                 # ja no chao
    subu  v0, v0, a1
    sw    zero, 0x2c(a0)            # sem velocidade vertical
    slt   v1, zero, v0
    beqz  v1, sm_hr
    sra   v0, v0, 3
    addu  a1, a1, v0
    j     sm_hr
    sh    a1, 0x16(a0)
sm_hp:                              # na pausa do acerto: o adversario preso nao se afasta da bola mais que STORM_HOLD_DIST em x
    lh    v1, 0x1da(s0)             # (cada acerto o empurra 10 e a mao recua: ele escapava antes de a bola subir)
    lw    a0, 0x68(s0)              # adversario
    slti  v1, v1, STORM_HOLD_END    # depois disso a bola passa por tras do Sagat: nao o arrasta, e a pausa em curso acaba aqui (o fim
    bnez  v1, sm_h2                 # dela, no handler, religaria o teste de acerto no mesmo quadro)
    nop
    j     sm_h1
    sb    a1, 4(s2)
sm_h2:
    beqz  a0, sm_hr
    addiu a1, zero, 0x1c
    lbu   v1, 0x1512(a0)            # so em reacao de golpe (nao na defesa)
    lh    a2, 0x12(s2)
    bne   v1, a1, sm_hr
    lh    a3, 0x12(a0)
    nop
    subu  v1, a3, a2
    slti  a1, v1, STORM_HOLD_DIST
    beqz  a1, sm_hx
    addiu a3, a2, STORM_HOLD_DIST
    slti  a1, v1, STORM_HOLD_BACK
    beqz  a1, sm_hr
    addiu a3, a2, STORM_HOLD_BACK
sm_hx:
    sh    a3, 0x12(a0)
sm_hr:
    addiu v0, zero, STORM_HOLD_LIFE
    sh    v0, 0xa(s2)               # +0xA nunca chega a 0 (o acerto desconta 1)
    addiu v0, zero, HOLD_REC
    j     sm_6c
    sb    v0, 0x72(s2)              # registro de segurar (o fim da pausa soma 1: o slot seguinte e igual)
sm_6k:
    sw    zero, S3_OBJ(s1)
sm_6c:
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x3c
    bne   v1, v0, sm_end
    nop
    j     sm_next
    nop
sm_fix:                             # PONTO UNICO da contagem de acertos: solta a bola com STORM_HITS acertos (como o Shinku-Hado do Ryu)
    lbu   v0, 4(s2)                 # (o mini-jogo, quando entrar, troca STORM_HITS por 5 + o calculo do EX2 sobre os acertos no tempo)
    addiu v1, zero, 1
    beqz  v0, sm_6c                 # ainda nao inicializado: tenta no proximo quadro
    nop
    sltiu a0, v0, 5
    beqz  a0, sm_6k                 # ja esmaecendo/terminada (estagio 5/6): nao ressuscita, esquece
    nop
    # A soltura e feita aqui, SEM o sinal +0x13A0 do dono: o ramo de soltura do handler (0x8004BF6C..0x8004BFF8) poria o objeto na boca
    # do Ryu (dono + 0x170 a frente, y = dono - 0x130, fixos). Como no EX2 (0x8003453C..0x80034604): x e z = osso 3 + 10 passos de voo
    # (11 aqui: os ossos lidos sao os do tique anterior, ~60 unidades atras, e o handler ja anda 1), y = o da mao, velocidade STORM_FLY_SPEED e o tamanho cheio (STORM_FLY_RADIUS). O resto
    # e o do ramo do Ryu: +7 = 1, +5 = 1 (o handler segue o ramo de voo, 0x8004BF30), bits 1 e 2 de +0x10C1 e +0xB6 = 0.
    sb    v1, 4(s2)                 # estagio 1, +5 = 1: voo
    sb    v1, 5(s2)
    sb    v1, 7(s2)
    lbu   v1, 0x10c1(s2)
    nop
    ori   v1, v1, 6
    sb    v1, 0x10c1(s2)
    addiu v1, zero, STORM_HITS
    sh    v1, 0xa(s2)
    lw    v0, 0x10b8(s2)            # a linha de parametros do tipo 6 (a do Ryu)
    nop
    lbu   v1, 6(v0)
    lhu   a1, 4(v0)
    addiu a2, zero, STORM_FLY_RADIUS
    sb    v1, 0x72(s2)              # registro inicial do voo (o do Ryu); sobe a cada acerto, como no Shinku-Hado
    sh    a1, 8(s2)                 # a vida da linha (os acertos de segurar nao a gastam, mas por garantia)
    sb    a2, 0x10c0(s2)            # raio de acerto e tamanho do voo (EX2: +0xC2 = 0x5C; o da linha do Ryu e 0x20)
    jal   F_ZERO                    # zera as velocidades (o ramo de soltura faz o mesmo antes de gravar a velocidade da linha)
    move  a0, s2
    addiu v0, zero, STORM_FLY_SPEED
    sh    zero, 0xb6(s2)            # quadro do sprite 0, como a soltura do Ryu
    sw    v0, 0x40(s2)              # velocidade do EX2 (0x1A0: 26 px/quadro)
    jal   F_VEL                     # +0x28/+0x30 a partir de +0x40 e do rumo +0x52 (o rumo do dono na criacao)
    move  a0, s2
    lw    v0, 0x28(s2)              # x = osso 3 + 11 passos (a posicao anda contra o sinal de +0x28)
    lw    a0, BONE_CHEST(s0)
    sll   v1, v0, 3
    sll   a1, v0, 1
    addu  v0, v0, v1
    addu  v0, v0, a1
    sll   a0, a0, 16
    subu  v0, a0, v0
    sw    v0, 0x10(s2)
    lw    v0, 0x30(s2)              # z idem
    lw    a0, BONE_CHEST+8(s0)
    sll   v1, v0, 3
    sll   a1, v0, 1
    addu  v0, v0, v1
    addu  v0, v0, a1
    sll   a0, a0, 16
    subu  v0, a0, v0
    sw    v0, 0x18(s2)
    lw    v0, BONE_HAND_A+4(s0)     # y = a mao
    nop
    sh    v0, 0x16(s2)
    j     sm_6c
    sw    zero, S3_OBJ(s1)
sm_def:                             # subestado 7 em diante (EX2 0x80030B00): termina a animacao e volta a postura
    jal   F_ADV
    move  a0, s0
    lw    v0, S3_OBJ(s1)            # uma bola que nunca foi solta nao fica na mao: encerra (estagio 6, sem o teste de acerto)
    nop
    beqz  v0, sm_dn
    nop
    lw    v1, 0x10b4(v0)
    lbu   a0, 0(v0)
    bne   v1, s0, sm_dk
    nop
    beqz  a0, sm_dk
    addiu v1, zero, 6
    sb    v1, 4(v0)
    lbu   v1, 0x10c1(v0)
    nop
    andi  v1, v1, 0xfe
    sb    v1, 0x10c1(v0)
sm_dk:
    sw    zero, S3_OBJ(s1)
sm_dn:
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, sm_end
    nop
    jal   F_POSTURE
    move  a0, s0
sm_end:
    lw    ra, 0x1c(sp)
    lw    s2, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x28
"""

ASM_CODE = ASM_SDECIDE + ASM_GB_PAY + ASM_TRAIL + ASM_GB + ASM_THUNKS + ASM_CANNON + ASM_GATE
ASM_CODE2 = ASM_RAID + ASM_CYCLONE
ASM_CODE3 = ASM_STDECIDE + ASM_STORM


class SuperError(ValueError):
    pass


N_CANNON_RECS = 1                          # `recs` = [registros da bola do Cannon..., registros de segurar do Storm...]


def pack_cannon_lines(recs):
    """Uma linha (alta) de 8 bytes: velocidade, vida, registro, flags (a forma de 0x801B2820 do alpha)."""
    return b"".join(struct.pack("<IHBB", CANNON_SPEED, CANNON_LIFE, r, CANNON_FLAGS) for r in recs)


def fnv32(words):
    """FNV-1a de 32 bits sobre os bytes (little-endian) das palavras: a guarda da area morta (o plugin calcula o mesmo)."""
    h = 2166136261
    for w in words:
        for b in struct.pack("<I", w & 0xFFFFFFFF):
            h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def _conversion(ryu_pac, sag_pac, with_sec6=False):
    import ex2_anims as A
    import ex2_hits as H
    key = (0x16, 0x0C)
    mapping = A.MAPPINGS[key]
    _s0, _poses, redirects, info = A.build_bank(ryu_pac, sag_pac, mapping, A.SPLITS.get(key), A.EXTRA_ALIASES.get(key))
    s6, _s7, hit = H.build_hits(ryu_pac, sag_pac, mapping, info, redirects)
    return (s6, hit) if with_sec6 else (info, hit)


def super_inputs(ryu_pac, sag_pac):
    """({nome: id servido} das animacoes que as rotinas citam (SUPER_EX2_ANIMS: a do Guard Break, a do Raid e a do Cyclone;
    as que o conversor serve como id extra novo vem de `extras`), [slot do registro 9 (a bola do Cannon), primeiro slot do par
    de segurar do Storm (registro 0x0B, regra 13)]) calculados pelo mesmo codigo do conversor (ex2_anims.build_bank,
    ex2_hits.build_hits)."""
    import ex2_formats as X
    import ex2_hits as H
    info, hit = _conversion(ryu_pac, sag_pac)
    served = {int(k, 16): int(v, 16) for k, v in info["servido"].items()}
    extras = {int(v, 16): int(k, 16) for k, v in info["extras"].items()}      # id do EX2 -> id novo
    anims = {a["id"]: a for a in X.decode_anims(sag_pac)}

    def canon(i):
        while anims[i]["same"] is not None:
            i = anims[i]["same"]
        return i
    ids = {name: extras[e] if e in extras else served[canon(e)] for name, e in SUPER_EX2_ANIMS}
    return ids, [hit["registros_cannon"][r] for r in H.CANNON_RECORDS] + [hit["registros_segurar"][r] for r in H.HOLD_RECORDS]


def super_records2(ryu_pac, sag_pac):
    """{indice do registro do EX2: slot} dos registros das entradas dos ids da regra 10 (SUPER_EX2_RECS2)."""
    _info, hit = _conversion(ryu_pac, sag_pac)
    return {r: hit["mapa_registros"][r] for r in SUPER_EX2_RECS2}


class Recipe:
    """Palavras novas de um lado: bloco 1 contiguo a partir de AREA e bloco 2 a partir de AREA2 (+0x49A00 no lado 2), trocas e
    guardas. `area2_old` = as palavras originais da AREA2 do lado (de AREA2 a AREA2_END), para a guarda por hash (None: sem
    guarda, so para testes sem disco)."""

    def __init__(self, side, special_ids, super_ids, recs, area2_old=None, area3_old=None):
        self.side = side
        self.d = SIDE_DELTA * side
        self.base = AREA + self.d
        self.base2 = AREA2 + self.d
        self.base3 = AREA3 + self.d
        self.special_ids = dict(special_ids)
        self.ids = dict(special_ids)
        self.ids.update(super_ids)
        self.recs = list(recs)             # [slot da bola do Cannon, primeiro slot do par de segurar do Storm]
        self.area2_old = None if area2_old is None else list(area2_old)
        self.area3_old = None if area3_old is None else list(area3_old)
        self.sp = SP.Recipe(side, special_ids)       # o bloco dos especiais: onde `decide` e `ball_slot` estao
        self._build()

    def syms(self):
        s = self.sp.syms()
        s.update({k: v for k, v in globals().items() if k.startswith("F_") and isinstance(v, int)})
        s.update(self.ids)
        s.update(VOICES)
        s.update(SUPER_CALLS)
        s.update(CANNON_HEIGHT)
        s.update(SCRATCH_FIELDS)
        s.update(SCRATCH2_FIELDS)
        s.update(SCRATCH3_FIELDS)
        s.update(STORM_VOICES)
        s["HOLD_REC"] = self.recs[N_CANNON_RECS]
        s.update({"STORM_STATE_N": STORM_STATE, "CMD_SHINKU": RYU_CMD_SHINKU + self.d})
        s.update({k: self.base3 + v for k, v in OFF3.items()})
        s.update({k: self.base + v for k, v in OFF.items()})
        s.update({k: self.base2 + v for k, v in OFF2.items()})
        s["BALL_SLOT"] = self.sp.labels["ball_slot"]
        s["vscript"] = self.sp.labels["vscript"]
        s.update({"GATE_OK": GATE_OK + self.d, "GATE_NO": GATE_NO + self.d})
        return s

    def _build(self):
        syms = self.syms()
        data = bytearray(DATA_BYTES)
        data[OFF["LINES_CANNON"]:OFF["LINES_CANNON"] + 8] = pack_cannon_lines(self.recs[:N_CANNON_RECS])
        data[OFF["CMD_236236K"]:OFF["CMD_236236K"] + 16] = struct.pack("<4I", *CMD_236236K)
        code_base = self.base + DATA_BYTES
        code, self.labels = asm(ASM_CODE, code_base, syms)
        self.words = list(struct.unpack(f"<{DATA_BYTES // 4}I", bytes(data))) + code
        self.end = self.base + 4 * len(self.words)
        order = list(ROUTINES) + ["__end"]
        self.labels["__end"] = self.end
        self.ranges = {n: (self.labels[n], self.labels[order[i + 1]]) for i, n in enumerate(ROUTINES)}
        # bloco 2: dados (copiados do EX2), rascunho e as duas rotinas
        data2 = bytearray(DATA2_BYTES)
        for name, blob in (("RAID_X", SP.pack_pairs16(RAID_X)), ("CYC_X0", SP.pack_pairs16(CYC_X0)),
                           ("CYC_X1", SP.pack_pairs16(CYC_X1)), ("CYC_LINES", SP.pack_rows(CYC_LINES)),
                           ("CYC_Y", SP.pack_pairs32(CYC_Y))):
            data2[OFF2[name]:OFF2[name] + len(blob)] = blob
        code2, labels2 = asm(ASM_CODE2, self.base2 + DATA2_BYTES, syms)
        self.words2 = list(struct.unpack(f"<{DATA2_BYTES // 4}I", bytes(data2))) + code2
        self.end2 = self.base2 + 4 * len(self.words2)
        order2 = list(ROUTINES2) + ["__end2"]
        labels2["__end2"] = self.end2
        self.labels.update(labels2)
        self.ranges.update({n: (labels2[n], labels2[order2[i + 1]]) for i, n in enumerate(ROUTINES2)})
        # bloco 3: rascunho (zeros) e as duas rotinas do Storm; chama `gb_pay` e `sdecide` do bloco 1
        syms.update({"gb_pay": self.labels["gb_pay"], "sdecide": self.labels["sdecide"]})
        code3, labels3 = asm(ASM_CODE3, self.base3 + DATA3_BYTES, syms)
        self.words3 = [0] * (DATA3_BYTES // 4) + code3
        self.end3 = self.base3 + 4 * len(self.words3)
        order3 = list(ROUTINES3) + ["__end3"]
        labels3["__end3"] = self.end3
        self.labels.update(labels3)
        self.ranges.update({n: (labels3[n], labels3[order3[i + 1]]) for i, n in enumerate(ROUTINES3)})
        d, L = self.d, self.labels
        # trocas: (endereco, palavra nova, palavra original); o despacho primeiro, a chamada da decisao dos especiais por ultimo
        self.patches = [(DISPATCH + d + 4 * st, L[name], DISPATCH_OLD[st] + d) for st, name in sorted(DISPATCH_NEW.items())]
        # o Tatsumaki aereo do Ryu (estado 6 com +0x1518 = 0x1A) fica desligado: o comando nunca casa (a palavra e a mesma nos dois lados)
        self.patches.append((AIR_SITE + d, AIR_NEW, ES.j_word(SP.F_MATCH, link=True)))
        self.decide_call = self.sp.labels["decide"] + 4 * DECIDE_CALL_INDEX
        self.patches.append((self.decide_call, ES.j_word(L["stdecide"], link=True), ES.j_word(RYU_DECIDE + d, link=True)))
        # a regra da dupla do Hadouken do Ryu: com o Tiger Cannon vivo o Tiger Shot sai (palavra relativa, igual nos dois lados)
        self.patches.append((GATE_SITE + d, ES.j_word(L["gate"]), GATE_OLD))
        # guardas so de leitura: as palavras vizinhas da troca do Tatsumaki aereo (o `jal` e a troca; estas ficam como estao)
        self.guards = [(a + d, w) for a, w in sorted(AIR_CONTEXT.items())]
        # area morta: hash das palavras originais (cauda: sempre original; trecho do bloco: original ou ja o novo)
        self.area2_head = (self.end2 - self.base2) // 4
        self.area2_hash = None
        if self.area2_old is not None:
            if len(self.area2_old) != (AREA2_END - AREA2) // 4:
                raise ValueError("area2_old com tamanho errado")
            self.area2_hash = (fnv32(self.area2_old[:self.area2_head]), fnv32(self.area2_old[self.area2_head:]))
        self.area3_head = (self.end3 - self.base3) // 4
        self.area3_hash = None
        if self.area3_old is not None:
            if len(self.area3_old) != (AREA3_END - AREA3) // 4:
                raise ValueError("area3_old com tamanho errado")
            self.area3_hash = (fnv32(self.area3_old[:self.area3_head]), fnv32(self.area3_old[self.area3_head:]))

    def routine_words(self, name):
        a, b = self.ranges[name]
        if name in ROUTINES2:
            return self.words2[(a - self.base2) // 4:(b - self.base2) // 4]
        if name in ROUTINES3:
            return self.words3[(a - self.base3) // 4:(b - self.base3) // 4]
        return self.words[(a - self.base) // 4:(b - self.base) // 4]

    def area2_ok(self, mem):
        """A guarda da area morta: a cauda e a original; o trecho do bloco, o original ou ja o novo. True sem hash (testes)."""
        if self.area2_hash is None:
            return True
        now = [mem.r32(self.base2 + 4 * k) for k in range((AREA2_END - AREA2) // 4)]
        head, tail = now[:self.area2_head], now[self.area2_head:]
        return fnv32(tail) == self.area2_hash[1] and (fnv32(head) == self.area2_hash[0] or head == self.words2)

    def area3_ok(self, mem):
        """A guarda do bloco 3 (os handlers mortos do Ryu): a cauda e a original; o trecho do bloco, o original ou ja o novo."""
        if self.area3_hash is None:
            return True
        now = [mem.r32(self.base3 + 4 * k) for k in range((AREA3_END - AREA3) // 4)]
        head, tail = now[:self.area3_head], now[self.area3_head:]
        return fnv32(tail) == self.area3_hash[1] and (fnv32(head) == self.area3_hash[0] or head == self.words3)

    def apply(self, mem):
        """Mesma ordem do plugin: guardas, os tres blocos novos, depois as trocas (cada uma com guarda); a decisao vai por ultimo."""
        for addr, want in self.guards:
            if mem.r32(addr) != want:
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{want:08X}")
        for addr, new, old in self.patches:
            if mem.r32(addr) not in (old, new):
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{old:08X}")
        if not self.area2_ok(mem):
            raise ValueError(f"guarda da area morta 0x{self.base2:08X} falhou")
        if not self.area3_ok(mem):
            raise ValueError(f"guarda dos handlers mortos 0x{self.base3:08X} falhou")
        for k, w in enumerate(self.words):
            mem.w32(self.base + 4 * k, w)
        for k, w in enumerate(self.words2):
            mem.w32(self.base2 + 4 * k, w)
        for k, w in enumerate(self.words3):
            mem.w32(self.base3 + 4 * k, w)
        for addr, new, _old in self.patches:
            mem.w32(addr, new)


# --- Conferencias estaticas ---------------------------------------------------------------------------------------------
def gate_problems(rec):
    """`gate` nao e uma sub-rotina (entra por `j` no meio da decisao do Ryu e sai por `j` para dois pontos dela): confere que
    so chama `ball_slot`, que os dois unicos `j` vao a GATE_OK/GATE_NO do lado, e os atrasos de desvio e de carga."""
    out = []
    start, end = rec.ranges["gate"]
    words = rec.routine_words("gate")
    exits = {GATE_OK + rec.d, GATE_NO + rec.d}
    seen = set()
    for k, w in enumerate(words):
        pc = start + 4 * k
        op = w >> 26
        t = SP.branch_target(w, pc)
        if op == 3 and t != rec.sp.labels["ball_slot"]:
            out.append(f"gate: jal para 0x{t:08X} em 0x{pc:08X}")
        elif op == 2:
            seen.add(t)
            if t not in exits:
                out.append(f"gate: j para 0x{t:08X} em 0x{pc:08X}")
        elif t is not None and op not in (2, 3) and not start <= t < end:
            out.append(f"gate: desvio para fora em 0x{pc:08X}")
        if SP.is_branch(w) and (k + 1 >= len(words) or SP.is_branch(words[k + 1])):
            out.append(f"gate: desvio sem atraso valido em 0x{pc:08X}")
        if k + 1 < len(words):
            _r, load = TR.regs_read(w)
            nxt, _ = TR.regs_read(words[k + 1])
            if load is not None and load in nxt:
                out.append(f"gate: atraso de carga em 0x{pc:08X}")
        used = {(w >> 21) & 31, (w >> 16) & 31} if op not in (2, 3, 15) else set()
        if op not in (2, 3) and any(16 <= r <= 23 and r != 16 for r in used):
            out.append(f"gate: usa registrador salvo alem de s0 em 0x{pc:08X}")
        if op in (0x28, 0x29, 0x2B) and (w >> 21) & 31 == 29:
            out.append(f"gate: grava na pilha em 0x{pc:08X}")
    if seen != exits:
        out.append(f"gate: saidas {sorted(hex(x) for x in seen)} != {sorted(hex(x) for x in exits)}")
    return out


def routine_problems(rec, name):
    if name == "gate":
        return gate_problems(rec)
    return SP.routine_problems(rec, name, local={rec.labels[x] for x in LOCAL_JAL} | {rec.sp.labels["ball_slot"],
                                                                                         rec.sp.labels["vscript"],
                                                                                         rec.labels["sdecide"]},
                               targets=EXE_EXTRA, vector=ALLOWED_VECTOR, thunk_to=rec.labels["cannon"])


def static_problems(rec):
    out = []
    hi = PAC_BASE[rec.side]
    if rec.end > hi:
        out.append(f"area: fim 0x{rec.end:08X} depois de 0x{hi:08X}")
    if rec.base < rec.sp.end:
        out.append(f"area comeca antes do fim do bloco dos especiais (0x{rec.sp.end:08X})")
    if rec.base & 15:
        out.append("area desalinhada")
    # bloco 2: dentro da area morta do Evil, sem passar do inicio da rotina de arremesso
    lo2, hi2 = AREA2 + rec.d, AREA2_END + rec.d
    if rec.base2 != lo2 or rec.base2 & 15:
        out.append(f"area 2 em 0x{rec.base2:08X} (esperado 0x{lo2:08X}, alinhada em 16)")
    if rec.end2 > hi2:
        out.append(f"area 2: fim 0x{rec.end2:08X} depois de 0x{hi2:08X}")
    # bloco 3: nos handlers mortos do Ryu, sem passar de 0x80046C1C, e o rascunho cabe no trecho de dados
    lo3, hi3 = AREA3 + rec.d, AREA3_END + rec.d
    if rec.base3 != lo3 or rec.base3 & 15:
        out.append(f"area 3 em 0x{rec.base3:08X} (esperado 0x{lo3:08X}, alinhada em 16)")
    if rec.end3 > hi3:
        out.append(f"area 3: fim 0x{rec.end3:08X} depois de 0x{hi3:08X}")
    if SCRATCH3_FIELDS["S3_CMD"] != 0 or max(SCRATCH3_FIELDS.values()) + 4 > SCRATCH3_BYTES or SCRATCH3_BYTES > DATA3_BYTES:
        out.append("rascunho do bloco 3 fora do trecho de dados (S3_CMD tem de ser o offset 0: o combinador recebe o ponteiro)")
    for name in ROUTINES + ROUTINES2 + ROUTINES3:
        if name not in rec.labels:
            out.append(f"rotulo {name} ausente")
            continue
        out += routine_problems(rec, name)
    for names, first, last in ((ROUTINES, rec.base + DATA_BYTES, rec.end), (ROUTINES2, rec.base2 + DATA2_BYTES, rec.end2),
                                (ROUTINES3, rec.base3 + DATA3_BYTES, rec.end3)):
        prev = first
        for name in names:
            a, b = rec.ranges[name]
            if a != prev or b < a:
                out.append(f"rotina {name} fora de ordem")
            prev = b
        if prev != last:
            out.append("codigo nao fecha no fim do bloco")
    # dados do bloco 2 sem sobreposicao e dentro do trecho de dados
    sizes = {"RAID_X": 4 * len(RAID_X), "CYC_X0": 4 * len(CYC_X0), "CYC_X1": 4 * len(CYC_X1), "CYC_LINES": 16 * len(CYC_LINES),
             "CYC_Y": 8 * len(CYC_Y), "SCRATCH2": SCRATCH2_BYTES}
    spans = sorted((OFF2[n], OFF2[n] + sizes[n], n) for n in OFF2)
    for (a0, a1, n0), (b0, _b1, n1) in zip(spans, spans[1:]):
        if a1 > b0:
            out.append(f"dados do bloco 2: {n0} invade {n1}")
    if spans[-1][1] > DATA2_BYTES:
        out.append("dados do bloco 2 passam do trecho de dados")
    return out


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def stores_state(blob, base, lo, hi):
    """{endereco do `sb rt,0x1517(rs)`: valor da ultima carga imediata de rt nas 12 palavras anteriores (None se nao ha)}."""
    out = {}
    for a in range(lo, hi, 4):
        w = u32(blob, a - base)
        if w >> 26 == 0x28 and w & 0xFFFF == 0x1517:
            rt, val = (w >> 16) & 31, None
            for j in range(1, 13):
                x = u32(blob, a - 4 * j - base)
                if x >> 26 in (9, 13) and (x >> 21) & 31 == 0 and (x >> 16) & 31 == rt:
                    val = x & 0xFFFF
                    break
            out[a] = val
    return out


def state_loads(blob, base, lo, hi, value):
    """Enderecos de `ori/addiu rt,zero,value` cujo rt e gravado em +0x1517 nas 4 palavras seguintes ou por um `j` (no atraso
    ou ate 3 palavras depois) para um `sb rt,0x1517`."""
    out = []
    for a in range(lo, hi, 4):
        w = u32(blob, a - base)
        if not (w >> 26 in (9, 13) and (w >> 21) & 31 == 0 and w & 0xFFFF == value):
            continue
        rt = (w >> 16) & 31
        for j in range(1, 5):
            x = u32(blob, a + 4 * j - base)
            hit = x >> 26 == 0x28 and x & 0xFFFF == 0x1517 and (x >> 16) & 31 == rt
            if x >> 26 == 2:
                t = (a & 0xF0000000) | ((x & 0x03FFFFFF) << 2)
                y = u32(blob, t - base) if base <= t < base + len(blob) else 0
                hit = y >> 26 == 0x28 and y & 0xFFFF == 0x1517 and (y >> 16) & 31 == rt
            if hit:
                out.append(a)
                break
    return out


def address_sites(blob, base, lo, hi, first=None):
    """Enderecos (do blob) de pares `lui rX,hi` + `addiu/ori/lw.. rY,lo(rX)` nas 3 palavras seguintes que montam um endereco em
    [lo, hi); `first` limita o varrido ao trecho [first, ...)."""
    out = []
    n = len(blob) // 4 * 4
    for o in range((first - base if first else 0), n - 12, 4):
        w = u32(blob, o)
        if w >> 26 != 15 or (w & 0xFFFF) not in {(lo >> 16) & 0xFFFF, ((lo >> 16) + 1) & 0xFFFF, (hi >> 16) & 0xFFFF}:
            continue
        for j in (1, 2, 3):
            x = u32(blob, o + 4 * j)
            if x >> 26 in (9, 13, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B) and (x >> 21) & 31 == (w >> 16) & 31:
                imm = x & 0xFFFF
                v = ((w & 0xFFFF) << 16) + (imm - 0x10000 if imm & 0x8000 and x >> 26 != 13 else imm)
                if lo <= v < hi:
                    out.append(base + o)
    return out


def address_sites_strict(blob, base, lo, hi, first=None):
    """Como `address_sites`, mas para de seguir o registro assim que uma instrucao intermediaria o reescreve (`lui at,X ; addiu
    at,at,Y ; addu at,at,v0 ; lbu a2,0(at)` nao monta um endereco no `lbu`)."""
    out = []
    n = len(blob) // 4 * 4
    for o in range((first - base if first else 0), n - 12, 4):
        w = u32(blob, o)
        if w >> 26 != 15:
            continue
        r = (w >> 16) & 31
        for j in (1, 2, 3):
            x = u32(blob, o + 4 * j)
            if x >> 26 in (9, 13, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B) and (x >> 21) & 31 == r:
                imm = x & 0xFFFF
                v = ((w & 0xFFFF) << 16) + (imm - 0x10000 if imm & 0x8000 and x >> 26 != 13 else imm)
                if lo <= v < hi:
                    out.append(base + o)
                if x >> 26 in (9, 13) and (x >> 16) & 31 == r:      # reescreve o proprio registro: segue o valor novo so no proximo
                    break
            writes = (x >> 16) & 31 if x >> 26 in (9, 13, 15, 0x20, 0x21, 0x23, 0x24, 0x25) else ((x >> 11) & 31 if x >> 26 == 0 else None)
            if writes == r:
                break
    return out


def dead_area_problems(files):
    """Prova, NOS DOIS LADOS, que a area morta do Evil (0x80046C1C..0x8004796F, +0x49A00 no lado 2) so e referenciada pelo
    despacho [8..15] e pela jump table do Evil, e que nenhum codigo vivo entra nela (palavras, desvios, `j`/`jal` e `lui`+
    `addiu`, no overlay e no executavel)."""
    out = []
    exe_a = files["exe_a"]
    for side in (0, 1):
        d, tag = SIDE_DELTA * side, f"lado {side + 1}"
        o = files["ryu_ovl2" if side else "ryu_ovl"]
        base = OVL_BASE[side]
        lo, hi = DEAD_LO + d, AREA2_END + d
        disp = {DISPATCH + d + 4 * k for k in range(8, 16)}
        table = set(range(EVIL_TABLE[0] + d, EVIL_TABLE[1] + d, 4))
        refs = {base + 4 * k for k in range(len(o) // 4) if lo <= u32(o, 4 * k) < hi}
        if refs - disp - table:
            out.append(f"{tag}: palavras do overlay apontam para a area morta: {sorted(hex(a) for a in refs - disp - table)}")
        if not disp <= refs:
            out.append(f"{tag}: o despacho [8..15] nao aponta so para a area morta (mudou?)")
        exe_refs = [4 * k for k in range((len(exe_a) - 0x800) // 4) if lo <= u32(exe_a, 0x800 + 4 * k) < hi]
        if exe_refs:
            out.append(f"{tag}: o executavel aponta para a area morta: {[hex(x) for x in exe_refs][:6]}")
        # desvios, j e jal do codigo vivo (a partir de LIVE_CODE; antes sao tabelas) e do executavel inteiro
        for k in range((len(o) - (LIVE_CODE - OVL_BASE[0])) // 4):
            a = LIVE_CODE + d + 4 * k
            if lo <= a < hi:
                continue
            t = SP.branch_target(u32(o, a - base), a)
            if t is not None and lo <= t < hi:
                out.append(f"{tag}: 0x{a:08X} desvia para a area morta (0x{t:08X})")
        for k in range((len(exe_a) - 0x800) // 4):
            w = u32(exe_a, 0x800 + 4 * k)
            if w >> 26 in (2, 3) and lo <= (((0x80101000 + 4 * k) & 0xF0000000) | ((w & 0x03FFFFFF) << 2)) < hi:
                out.append(f"{tag}: o executavel (0x{0x80101000 + 4 * k:08X}) salta para a area morta")
        # enderecos montados por lui + addiu/ori/lw: so de dentro da area morta (o proprio Evil) e nenhum no executavel
        for a in address_sites(o, base, lo, hi, first=LIVE_CODE + d):
            if not lo <= a < hi:
                out.append(f"{tag}: 0x{a:08X} monta um endereco da area morta")
        for a in address_sites(exe_a[0x800:], 0x80101000, lo, hi):
            out.append(f"{tag}: o executavel (0x{a:08X}) monta um endereco da area morta")
        # a jump table do Evil so e lida de dentro da area morta
        for a in address_sites(o, base, EVIL_TABLE[0] + d, EVIL_TABLE[1] + d, first=LIVE_CODE + d):
            if not lo <= a < hi:
                out.append(f"{tag}: 0x{a:08X} monta um endereco da jump table do Evil")
        for a in address_sites(exe_a[0x800:], 0x80101000, EVIL_TABLE[0] + d, EVIL_TABLE[1] + d):
            out.append(f"{tag}: o executavel (0x{a:08X}) monta um endereco da jump table do Evil")
    return out


def dead3_problems(files):
    """Prova, NOS DOIS LADOS, que a faixa dos handlers do Ryu dos estados 0..7 (AREA3..AREA3_END) so e alcancada pelo despacho
    0x800433C4[0..7] (que as receitas reapontam todas no lado do Sagat) e pela jump table interna HANDLER_JT, e que a jump table
    so e lida de dentro da faixa: nenhuma palavra, desvio, `j`/`jal` ou `lui`+`addiu` do overlay (codigo vivo) nem do executavel
    entra nela. O bloco 3 pode, portanto, sobrescrever o inicio da faixa."""
    out = []
    exe_a = files["exe_a"]
    for side in (0, 1):
        d, tag = SIDE_DELTA * side, f"lado {side + 1}"
        o = files["ryu_ovl2" if side else "ryu_ovl"]
        base = OVL_BASE[side]
        lo, hi = AREA3 + d, AREA3_END + d
        disp = {DISPATCH + d + 4 * k for k in range(8)}
        table = set(range(HANDLER_JT[0] + d, HANDLER_JT[1] + d, 4))
        refs = {base + 4 * k for k in range(len(o) // 4) if lo <= u32(o, 4 * k) < hi and not lo <= base + 4 * k < hi}
        want = disp | {a for a in table if u32(o, a - base)}            # (uma entrada da tabela e zero)
        if refs != want:
            out.append(f"{tag}: palavras fora da faixa que apontam para ela: sobram {sorted(hex(a) for a in refs - want)}, "
                       f"faltam {sorted(hex(a) for a in want - refs)}")
        if any(lo <= u32(o, a - base) < hi for a in range(lo, hi, 4) if a - base + 4 <= len(o)):
            out.append(f"{tag}: ha ponteiros para a faixa dentro dela (tabelas de dados?)")
        exe_refs = [4 * k for k in range((len(exe_a) - 0x800) // 4) if lo <= u32(exe_a, 0x800 + 4 * k) < hi]
        if exe_refs:
            out.append(f"{tag}: o executavel aponta para a faixa: {[hex(x) for x in exe_refs][:6]}")
        for k in range((len(o) - (LIVE_CODE - OVL_BASE[0])) // 4):
            a = LIVE_CODE + d + 4 * k
            if lo <= a < hi:
                continue
            t = SP.branch_target(u32(o, a - base), a)
            if t is not None and lo <= t < hi:
                out.append(f"{tag}: 0x{a:08X} desvia para a faixa (0x{t:08X})")
        for k in range((len(exe_a) - 0x800) // 4):
            w = u32(exe_a, 0x800 + 4 * k)
            if w >> 26 in (2, 3) and lo <= (((0x80101000 + 4 * k) & 0xF0000000) | ((w & 0x03FFFFFF) << 2)) < hi:
                out.append(f"{tag}: o executavel (0x{0x80101000 + 4 * k:08X}) salta para a faixa")
        for a in address_sites_strict(o, base, lo, hi, first=LIVE_CODE + d):
            if not lo <= a < hi:
                out.append(f"{tag}: 0x{a:08X} monta um endereco da faixa")
        for a in address_sites_strict(exe_a[0x800:], 0x80101000, lo, hi):
            out.append(f"{tag}: o executavel (0x{a:08X}) monta um endereco da faixa")
        # a jump table interna: toda palavra dela (ou zero) cai na faixa, e so e lida (lui+addiu) de dentro da faixa
        for a in sorted(table):
            w = u32(o, a - base)
            if w and not lo <= w < hi:
                out.append(f"{tag}: a jump table 0x{a:08X} tem 0x{w:08X} fora da faixa")
        users = [a for a in address_sites_strict(o, base, HANDLER_JT[0] + d, HANDLER_JT[1] + d, first=LIVE_CODE + d)]
        if users != [x + d for x in HANDLER_JT_USERS]:
            out.append(f"{tag}: usuarios da jump table {[hex(a) for a in users]} != {[hex(x + d) for x in HANDLER_JT_USERS]}")
        for a in users:
            if not lo <= a < hi:
                out.append(f"{tag}: 0x{a:08X} (fora da faixa) monta um endereco da jump table dos handlers")
        for a in address_sites_strict(exe_a[0x800:], 0x80101000, HANDLER_JT[0] + d, HANDLER_JT[1] + d):
            out.append(f"{tag}: o executavel (0x{a:08X}) monta um endereco da jump table dos handlers")
    return out


def check(files):
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    ryu, ryu2, exe_a, exe_e = files["ryu_ovl"], files["ryu_ovl2"], files["exe_a"], files["exe_e"]
    sag_ovl = files["sag_ovl"]
    sp_ids, sp_recs = SP.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = super_inputs(files["ryu_pac"], files["sag_pac"])
    need(super_ids == SUPER_EXPECT_ANIM, f"ids das animacoes dos supers: {super_ids}")
    need(len(recs) == N_CANNON_RECS + 1 and recs[:N_CANNON_RECS] == [101], f"registros do Cannon: {recs}")
    need(recs[0] > max(sp_recs) and recs[0] > max(TR.throw_inputs(files["ryu_pac"], files["sag_pac"])[1].values()),
         f"registros do Cannon devem vir depois dos dos arremessos e dos especiais: {recs}")
    need(sp_ids["ANIM_SHOT_HI"] == 0x345 and sp_ids["ANIM_SHOT_LO"] == 0x346, "animacoes do Tiger Shot mudaram")
    # regra 10: os registros das entradas 0x32E, 0x330, 0x331 e 0x33A vem depois do registro do Cannon, sem repeticao
    rec2 = super_records2(files["ryu_pac"], files["sag_pac"])
    need(sorted(rec2.values()) == list(range(102, 102 + len(SUPER_EX2_RECS2))), f"slots da regra 10: {rec2}")
    need(all(v > recs[0] for v in rec2.values()), f"os registros da regra 10 devem vir depois do Cannon ({recs[0]}): {rec2}")
    import ex2_formats as X
    import ex2_hits as H
    e6 = X.split_sections(files["sag_pac"])[0]
    # regra 13: o par de slots do registro de segurar do Storm vem depois de tudo, com o mesmo registro nos dois
    need(H.HOLD_RECORDS == (0x0B,), f"registros de segurar: {H.HOLD_RECORDS}")
    need(recs[N_CANNON_RECS] > max(rec2.values()), f"o par de segurar ({recs[N_CANNON_RECS]}) deve vir depois da regra 10: {rec2}")
    hold = files["sag_pac"][e6[0] + H.REC_OFF + H.REC_SIZE * 0x0B:e6[0] + H.REC_OFF + H.REC_SIZE * 0x0C]
    need(hold[0] == 0x0E and (hold[0xC] | hold[0xD] << 8) == 0x3815, f"registro 0x0B do EX2 mudou: {hold.hex()}")
    sec6, hit_all = _conversion(files["ryu_pac"], files["sag_pac"], with_sec6=True)
    need(hit_all["registros_segurar"] == {0x0B: recs[N_CANNON_RECS]}, f"registros_segurar: {hit_all['registros_segurar']}")
    for k in (0, 1):                           # os dois slots do par: o 0x0B do EX2 traduzido pela regra 4 (sem ajuste de forca)
        o = H.REC_OFF + H.REC_SIZE * (recs[N_CANNON_RECS] + k)
        need(sec6[o:o + H.REC_SIZE] == H.translate_record(hold), f"slot {recs[N_CANNON_RECS] + k}: diferente da traducao do 0x0B")
    # o que o plano de segurar le do objeto tipo 6 do Ryu (handler 0x8004BB38): as palavras, nos dois lados do overlay
    for side, ov in ((0, ryu), (1, ryu2)):
        for addr, word in HOLD_DEPS.items():
            need(u32(ov, addr + SIDE_DELTA * side - OVL_BASE[side]) == word,
                 f"lado {side + 1}: palavra do objeto tipo 6 em 0x{addr:08X} mudou (esperado 0x{word:08X})")
    for r in SUPER_EX2_RECS2:                  # reacao aceita pelo alpha e nivel de dano com traducao (B1_MAP)
        row = files["sag_pac"][e6[0] + H.REC_OFF + H.REC_SIZE * r:e6[0] + H.REC_OFF + H.REC_SIZE * (r + 1)]
        need(row[0] <= H.MAX_REACTION and row[0] not in H.NEW_REACTIONS, f"registro 0x{r:X}: reacao 0x{row[0]:X} fora do alpha")
        need(row[1] < 0x20 or row[1] in H.B1_MAP, f"registro 0x{r:X}: nivel de dano 0x{row[1]:X} sem traducao")

    def ex2_words(start):
        o = start - EX2_OVL_BASE
        return [u32(sag_ovl, k) for k in range(o, EX2_ENDS[start] - EX2_OVL_BASE, 4)]

    # a tabela de comando 236236+K: a do Evil Ryu (5 passos + K), palavra a palavra, nos dois lados do overlay do Ryu
    for side, ov in ((0, ryu), (1, ryu2)):
        evil = [u32(ov, EVIL_CMD_236236K - OVL_BASE[0] + 4 * k) for k in range(4)]
        need(evil == list(CMD_236236K), f"lado {side + 1}: tabela do Evil 0x{EVIL_CMD_236236K:08X} diferente da do Cyclone: {[hex(w) for w in evil]}")
    need(CMD_236236K[0] == 5 << 16 and CMD_236236K[3] >> 16 == CYCLONE_MASK == 0x640, "a tabela do Cyclone: tipo 0, 5 passos, mascara de chutes 0x640")
    # a do EX2 (e a do Shinku-Hado do Ryu) tem 6 passos: documenta a diferenca (o EX2 usa o tipo 0xD)
    ex2_tab = [u32(sag_ovl, EX2_CMD_236236K - EX2_OVL_BASE + 4 * k) for k in range(5)]
    ryu_tab = [u32(ryu, RYU_CMD_SHINKU - OVL_BASE[0] + 4 * k) for k in range(5)]
    need(ex2_tab[1:4] == [0x60004000, 0x40002000, 0x20006000] and ex2_tab[4] == CYCLONE_MASK and ex2_tab[0] == 0x6000D,
         f"tabela 236236+K do EX2 mudou: {ex2_tab}")
    need(ex2_tab[0] >> 16 == 6 and CMD_236236K[0] >> 16 == 5, "o EX2 usa 6 passos e o Cyclone do alpha 5")
    need(ryu_tab[:4] == [0x00060000, 0x60004000, 0x40002000, 0x20006000] and ryu_tab[4] == 0x980, f"tabela do Shinku-Hado do Ryu mudou: {ryu_tab}")
    ex2_p = [u32(sag_ovl, EX2_CMD_236236P - EX2_OVL_BASE + 4 * k) for k in range(5)]
    need(ex2_p[1:4] == ex2_tab[1:4] and ex2_p[4] == 0x980 and ex2_tab[0] == ex2_p[0], "tabelas 236236+P/+K do EX2 nao batem")
    # o 214214+K do Raid: a do Ryu (estado 6) tem as mesmas sequencias e a mesma mascara de chutes
    ex2_r = [u32(sag_ovl, EX2_CMD_214214K - EX2_OVL_BASE + 4 * k) for k in range(5)]
    ryu_r = [u32(ryu, RYU_CMD_TATSU2 - OVL_BASE[0] + 4 * k) for k in range(5)]
    need(ex2_r[1:] == ryu_r[1:] and ryu_r[4] == 0x640, f"o 214214+K do EX2 e o do Ryu diferem: {ex2_r} x {ryu_r}")
    # despacho do EX2: [7] Raid, [8] Cyclone
    need([u32(sag_ovl, EX2_DISPATCH - EX2_OVL_BASE + 4 * k) for k in (7, 8)] == [EX2_RAID, EX2_CYCLONE],
         "despacho do EX2: o 7 nao e o Raid ou o 8 nao e o Cyclone")
    # constantes das rotinas do EX2 que a traducao mantem
    keep = {EX2_GB: (0x1B, 0x14, 0x800, 0x80, 0xFF, -0x19, -5, 3, 0x30A, 0xC),
            EX2_CANNON: (5, 6, 7, 0xC, 4, 0x800, 0xFF, -0x19, -5, 3, 0xE, 8, 0x21),
            EX2_RAID: (1, 3, 0x45, 0x63, 0x52, 0x5F, 0x10, 0xD, 0x800, 0x380, -0x13, -0x7000, 0x9000, 0xD000, 0xFF, -0x19, -5,
                       0xE, 8, 6, 0x32D, 0x32E),
            EX2_CYCLONE: (8, 2, 3, 0x15, 0x18, 0xB, 0x10, 0x25, 0x3E, 0x40, 0x26, 0x32F, 0x330, 0x331, 0x33A, 0xFF, -0x19,
                          0x800, 4, 1),
            EX2_STORM: (0x332, 0x336, 0x333, 0x800, 0x80, 0xFF, -0x19, -5, 3, 5, 0xA, 9, 0xB, 8, 0x28, 0x37, 0x46, 0x4F,
                        0x7C, 0x3C, 0x64, 0x13)}
    for start, consts in keep.items():
        have = TR.constants(ex2_words(start))
        for c in consts:
            need(c in have, f"constante {c:#x} nao aparece na rotina do EX2 em 0x{start:08X}")
    # 0x801AB804 do EX2: o debito de 50 (0x32) com piso 0, no adversario vivo e com o flag de partida
    pay = TR.exe_function(exe_e, 0x80130000, 0x801AB804, 0x40)
    need(-0x32 in TR.constants(pay) and any(w >> 26 == 0x24 and w & 0xFFFF == 0x17AD for w in pay)
         and any(w >> 26 == 0x24 and w & 0xFFFF == 0x17AC for w in pay), "0x801AB804 do EX2 mudou (debito de 50)")
    # equivalencia das chamadas novas
    for a, e, na, ne, minimum in CALL_PAIRS:
        wa = TR.exe_function(exe_a, 0x80101000, a) if na is None else [u32(exe_a, a - 0x80101000 + 0x800 + 4 * k) for k in range(na)]
        we = TR.exe_function(exe_e, 0x80130000, e) if ne is None else [u32(exe_e, e - 0x80130000 + 0x800 + 4 * k) for k in range(ne)]
        sim = TR.similarity(wa, we)
        need(sim >= minimum, f"chamada 0x{a:08X} (alpha) x 0x{e:08X} (EX2): semelhanca {sim:.2f} < {minimum}")
    # o objeto 0x21 do EX2: linhas (vida 128, flags 0x20), velocidade 0x7A0 no init, altura por variante
    o = EX2_BALL_ROWS - 0x80130000 + 0x800
    rows = [struct.unpack_from("<IHBB", exe_e, o + 8 * k) for k in range(2)]
    need([(h, r, f) for _v, h, r, f in rows][:1] == [(CANNON_LIFE, 9, CANNON_FLAGS)],
         f"linhas do objeto 0x21 do EX2 mudaram: {rows}")
    init = [u32(sag_ovl, k) for k in range(EX2_BALL_INIT[0] - EX2_OVL_BASE, EX2_BALL_INIT[1] - EX2_OVL_BASE, 4)]
    need(CANNON_SPEED in TR.constants(init), "o init do objeto 0x21 do EX2 nao grava 0x7A0")
    # esfera de choque bola x bola do EX2 (+0xD4 = raio; +0xD0 = y + 0x20 nas variantes altas): os valores que a receita grava
    sh_d4 = [k for k in range(EX2_BALL_INIT[0] - EX2_OVL_BASE - 0x80, EX2_BALL_INIT[1] - EX2_OVL_BASE + 0x20, 4)
             if u32(sag_ovl, k) >> 26 == 0x29 and u32(sag_ovl, k) & 0xFFFF == 0xD4 and (u32(sag_ovl, k) >> 21) & 31 == 17]
    radii = []
    for k in sh_d4:
        reg = (u32(sag_ovl, k) >> 16) & 31
        for j in (1, 2, 3):
            w = u32(sag_ovl, k - 4 * j)
            if w >> 26 == 9 and (w >> 21) & 31 == 0 and (w >> 16) & 31 == reg:
                radii.append(w & 0xFFFF)
                break
    need(radii == [SP.SHOCK["SHOCK_R_SHOT"], SP.SHOCK["SHOCK_R_CANNON"], SP.SHOCK["SHOCK_R_CANNON"]],
         f"raios de choque (+0xD4) do EX2: {radii}")
    need(u32(sag_ovl, 0x800329C0 - EX2_OVL_BASE) == 0x24420000 | SP.SHOCK["SHOCK_DY_HIGH"],
         "o y do choque do EX2 nao e o do corpo + 0x20 nas variantes altas (0x800329C0)")
    tab = struct.unpack_from("<4h", sag_ovl, EX2_HEIGHT_TAB - EX2_OVL_BASE)
    need(tab == (-40, 112, -40, 112), f"tabela de altura do objeto 0x21: {tab}")
    ys = {"CHEIGHT_HIGH": -0x160 + tab[2] - 0x20}     # y do objeto = dono - 0x160 + tab - raio
    need(ys == CANNON_COLLISION_Y, f"altura do objeto do Cannon: {ys}")
    need(CANNON_HEIGHT == {"CHEIGHT_HIGH": -120}, f"u16 de altura: {CANNON_HEIGHT}")
    # --- Raid e Cyclone: os dados copiados (byte a byte contra o overlay do EX2), as jump tables eliminadas e os no-ops ---------
    for name, addr, kind, vals in EX2_TABLES2:
        blob = SP.table_blob(kind, vals)
        need(SP.ex2_bytes(files, addr, len(blob)) == blob, f"tabela {name} (0x{addr:08X}) diferente do overlay do EX2")
    need(RAID_X[-1] == (200, 0) and CYC_LINES[0][2:] == (0, 0), "sentinela do roteiro do Raid ou linha 0 do Cyclone")
    rt = [u32(sag_ovl, EX2_RAID_JT - EX2_OVL_BASE + 4 * k) for k in range(EX2_RAID_JT_N)]
    need({i: t for i, t in enumerate(rt) if t != EX2_RAID_DEFAULT} == EX2_RAID_CASES,
         f"jump table do Raid (0x{EX2_RAID_JT:08X}) diferente da traduzida (quadro 1 flash, 3 voz, 69 salto, 20/22/33/44/52 no-ops)")
    need(u32(sag_ovl, EX2_RAID_JT - EX2_OVL_BASE + 4 * EX2_RAID_JT_N) == 0, "a jump table do Raid tem mais de 69 entradas")
    need([u32(sag_ovl, EX2_CYCLONE_JT[0] - EX2_OVL_BASE + 4 * k) for k in range(8)] == list(EX2_CYCLONE_JT[1]),
         "jump table do Cyclone diferente da traduzida")
    rw, cw = ex2_words(EX2_RAID), ex2_words(EX2_CYCLONE)
    need(any(w == 0x2C620045 for w in rw), "o Raid do EX2 nao limita a tabela em 0x45 entradas (sltiu v0,v1,0x45)")
    need(any(w == 0x2C620008 for w in cw), "o Cyclone do EX2 nao limita a tabela em 8 subestados (sltiu v0,v1,8)")
    for a in EX2_NOOPS:                         # as chamadas dos quadros 3/20/22/33/44/52 do Raid nao fazem nada
        need(u32(exe_e, a - 0x80130000 + 0x800) == 0x03E00008, f"0x{a:08X} do EX2 nao e um `jr ra` (no-op)")
    # --- Tiger Storm: a rotina do EX2, as duas jump tables eliminadas, as chamadas, a decisao e as vozes ------------------------
    rec0 = Recipe(0, sp_ids, super_ids, recs)
    stw = ex2_words(EX2_STORM)
    need([u32(sag_ovl, EX2_STORM_JT[0] - EX2_OVL_BASE + 4 * k) for k in range(7)] == list(EX2_STORM_JT[1]),
         "jump table de subestados do Storm (0x80038314) diferente da traduzida")
    need(any(w == 0x2C620007 for w in stw), "o Storm do EX2 nao limita a tabela em 7 subestados (sltiu v0,v1,7)")
    jt2 = [u32(sag_ovl, EX2_STORM_JT2 - EX2_OVL_BASE + 4 * k) for k in range(EX2_STORM_JT2_N)]
    need({i: t for i, t in enumerate(jt2) if t != EX2_STORM_DEFAULT} == EX2_STORM_CASES,
         "jump table por quadro do Storm (0x80038334) diferente da traduzida (12 voz 0xA, 25 limpa, 26 chao, 33 +5; 6 so linhas)")
    need(any(w == 0x2C62001C for w in stw), "o Storm do EX2 nao limita a tabela por quadro em 28 entradas (sltiu v0,v1,0x1c)")
    for name, addr in EX2_STORM_VOICES.items():                    # o `addiu a2,zero,indice` do EX2 de cada voz
        need(u32(sag_ovl, addr - EX2_OVL_BASE) == (0x24060000 | STORM_VOICES[name]),
             f"voz {name}: o EX2 nao tem `addiu a2,zero,{STORM_VOICES[name]:#x}` em 0x{addr:08X}")
    # decisao do EX2 (0x8002E270): estado 9, tabela de 6 passos (a do Ryu e a do tipo 0), 0x96, 0x980, 0x63
    dw = lambda a: u32(sag_ovl, a - EX2_OVL_BASE)
    need(dw(0x8002E280) == 0x24110009 and dw(0x8002E2CC) == 0x2C420096 and dw(0x8002E2F4) == 0x24050980
         and dw(0x8002E300) == 0x24050063 and dw(0x8002E308) == 0x24060009 and dw(0x8002E314) == 0xA21117AF,
         "a decisao do Storm do EX2 (0x8002E270) mudou (estado 9, barra 0x96, mascara 0x980, permissao 0x63)")
    need(dw(0x8002E2F0) == 0x0C000000 | (0x801A4E88 >> 2) & 0x3FFFFFF, "a decisao do Storm do EX2 nao chama 0x801A4E88")
    st_ex2 = [dw(0x8002C0F4 + 4 * k) for k in range(5)]
    need(st_ex2[1:] == ryu_tab[1:] and st_ex2[0] == 0x6000D and ryu_tab[0] == 0x60000,
         f"tabela do Storm do EX2 (0x8002C0F4) {st_ex2} diferente da do Shinku-Hado do Ryu {ryu_tab} alem do tipo (0xD x 0)")
    pd = [u32(exe_e, 0x801A4E88 - 0x80130000 + 0x800 + 4 * k) for k in range(48)]      # EX2: (h179C ^ h179A) | (h179A ^ h1798) & mascara
    need({w & 0xFFFF for w in pd if w >> 26 == 0x25} >= {0x1798, 0x179A, 0x179C},
         "0x801A4E88 do EX2 (tres socos juntos) nao le +0x1798/+0x179A/+0x179C")
    xor_alpha = [u32(exe_a, 0x801587F8 - 0x80101000 + 0x800 + 4 * k) for k in range(6)]     # o mesmo xor no alpha, inline na traducao
    need(xor_alpha == [0x96221504, 0x96231502, 0x96241500, 0x00431026, 0x00641826, 0x00439825],
         f"o xor dos botoes do alpha (0x801587F8) mudou: {[hex(w) for w in xor_alpha]}")
    # as chamadas do Storm do EX2 e as da traducao
    storm_call = {0x801A7C64: SP.F_TURN, 0x801A788C: SP.F_ZERO, 0x801A8CF4: SP.F_POS, 0x8013DC94: SP.F_ANIM,
                  0x801B6488: SP.F_VOICE, 0x801A80CC: SP.F_FACE, 0x8013ECEC: SP.F_ADV, 0x8017ED14: F_FLASH,
                  0x8019AED4: SP.F_NEWOBJ, 0x801A76B4: SP.F_POSTURE}
    storm_untranslated = {0x80031AA8, 0x80030158, 0x801AB8C4, 0x80152C84, 0x801B6B04, 0x8013DEC8}     # efeitos, linhas, escurecimento, tremor, som, variante 0x333
    calls = {((w & 0x03FFFFFF) << 2) | 0x80000000 for w in stw if w >> 26 == 3}
    need(not calls - set(storm_call) - storm_untranslated, f"storm: chamadas do EX2 sem traducao conhecida: {sorted(hex(x) for x in calls - set(storm_call) - storm_untranslated)}")
    mine = {"gb_pay" if t == rec0.labels["gb_pay"] else t for t in
            (SP.branch_target(w, 0x80000000) for w in rec0.routine_words("storm") if w >> 26 == 3)}
    want = {storm_call[c] for c in calls if c in storm_call} | {"gb_pay", SP.F_SLOT, SP.F_VEL}   # F_VEL: a soltura do tipo 6 (sm_fix)
    need(mine == want, f"storm: chamadas da traducao {sorted(map(str, mine))} != as do EX2 mapeadas {sorted(map(str, want))}")
    # o projetil do final: o tipo 6 do Shinku-Hado do Ryu (criacao, contagem de acertos, espera do sinal, registro por acerto)
    for (addr, word), what in ((RYU_HADO_NEW, "criacao do tipo 6 no handler do Shinku-Hado"), (RYU_T6_HITS, "+0xA = 8 ou 5 no init do tipo 6"),
                               (RYU_T6_WAIT, "espera do +0x13A0 do dono"), (RYU_T6_REG, "+0x72++ por acerto")):
        need(u32(ryu, addr - OVL_BASE[0]) == word, f"Ryu: {what} (0x{addr:08X}) mudou")
    need(u32(ryu, 0x80046520 - OVL_BASE[0]) == ES.j_word(SP.F_NEWOBJ, link=True), "Ryu: o `jal 0x8014E3C4` do Shinku-Hado mudou")
    need(STORM_HITS == 5 + 1 and STORM_HITS < 8, "contagem de acertos do final")
    # tempo: o subestado 4 so termina depois do 3o chute (lista de colisao da 0x332: {15,6},{46,5},{79,7}) e a bola sai antes do fim
    need(STORM_S4_END > 79 + 7 and STORM_S4_END <= 0x7C and 0 < STORM_FIRE < 0x3C - 1, "tempo do Storm (STORM_S4_END / STORM_FIRE)")
    e_secs = X.split_sections(files["sag_pac"])
    sag_s7 = files["sag_pac"][e_secs[1][0]:e_secs[1][1]]
    ent = H.entry_table(sag_s7)[0x332]
    need(list(ent[13:13 + 9]) == [15, 6, 3, 46, 5, 76, 79, 7, 176], f"janelas de colisao da 0x332 mudaram: {list(ent[13:13 + 9])}")
    # os registros dos tres chutes (e os da variante 0x333): so servem ao Storm. O 1o e o 3o saem como o EX2 (regras gerais); o 2o
    # (reacao 0x58 do EX2, que o alpha nao tem) recebe a regra 12: reacao 0x0E, b5 = 8, b3 = 0x4n e o bit 0x800 (vy = 31 px/quadro)
    air = u32(exe_a, 0x800 + 0x801B5298 - 0x80101000 + 4 * H.STORM_K2_HI)                    # tabela de ar do alpha (0x801B5298)
    need(air == 0x1F0000, f"indice {H.STORM_K2_HI} da tabela de ar do alpha vale 0x{air:X}, nao 0x1F0000 (31 px/quadro)")
    # o 1o chute (regra 14) so encurta o empurrao de chao: nibble baixo de b3 = 0 (16 px/quadro, tabela 0x801B5258 do alpha; o 6 do EX2 e 29)
    gnd = [u32(exe_a, 0x800 + 0x801B5258 - 0x80101000 + 4 * k) for k in (H.STORM_K1_LO, 6)]
    need(gnd == [0x100000, 0x1D0000], f"tabela de empurrao de chao do alpha (0x801B5258) mudou: {[hex(g) for g in gnd]}")
    need(H.STORM_K1_RECORDS == (0x4B, 0x4E) and H.STORM_K1_LO == 0, f"regra 14: {H.STORM_K1_RECORDS} lo {H.STORM_K1_LO}")
    for r, kick, want in ((0x4B, 1, (0x0A, 0x90, 6)), (0x4E, 1, (0x0A, 0x90, 6)), (0x4D, 3, (0x0E, 0xF6, 8)), (0x50, 3, (0x0E, 0xF6, 8)),
                          (0x4C, 2, (0x0E, 0x46, 8)), (0x4F, 2, (0x0E, 0x46, 8))):
        raw = files["sag_pac"][e6[0] + H.REC_OFF + H.REC_SIZE * r:e6[0] + H.REC_OFF + H.REC_SIZE * (r + 1)]
        tr = H.translate_record(raw, None, r in H.STORM_K2_RECORDS, r in H.STORM_K1_RECORDS)
        need((tr[0], tr[3], tr[5]) == want, f"registro 0x{r:X} do Storm (chute {kick}): {tr[:6].hex()}")
        need(bool(tr[0xD] & 0x08) == (kick == 2) and not raw[0xD] & 0x08, f"registro 0x{r:X} do Storm: bit 0x800 dos flags {tr[0xC:0xE].hex()}")
    # a contagem de acertos 6 do EX2 sem mini-jogo (0 no tempo): 5 + ((0x5C - 0x20) * 10 * 0.749) / 256
    need(int(5 + ((0x20 + 3 * 20 - 0x20) * 10 * 0.7490) / 256) == STORM_HITS, "o EX2 sem apertos no tempo nao da 6 acertos")
    # as chamadas das duas rotinas do EX2 e as da traducao (menos as nao traduzidas e as trocas locais)
    ex2_call = {0x801A7B18: SP.F_SCRIPT, 0x800319E0: "vscript", 0x801A776C: SP.F_VEL, 0x8013DC94: SP.F_ANIM,
                0x8013DEC8: SP.F_ANIMAT, 0x8013DC14: F_SETANIM, 0x801ABCB4: SP.F_LAND2, 0x801A78B0: SP.F_INTEG,
                0x801A7AB0: SP.F_CLAMP, 0x801A76B4: SP.F_POSTURE, 0x8013ECEC: SP.F_ADV, 0x801A80CC: SP.F_FACE,
                0x801A7C64: SP.F_TURN, 0x801A788C: SP.F_ZERO, 0x801A8CF4: SP.F_POS, 0x801B6488: SP.F_VOICE,
                0x80031A28: F_FLASH}
    untranslated = {0x80031AA8, 0x801BC944, 0x801BC94C}
    rec0 = Recipe(0, sp_ids, super_ids, recs)
    vscript = rec0.sp.labels["vscript"]
    for name, words2 in (("raid", rw), ("cyclone", cw)):
        calls = {((w & 0x03FFFFFF) << 2) | 0x80000000 for w in words2 if w >> 26 == 3}
        unknown = calls - set(ex2_call) - untranslated
        need(not unknown, f"{name}: chamadas do EX2 sem traducao conhecida: {sorted(hex(x) for x in unknown)}")
        mapped = {ex2_call[c] for c in calls if c in ex2_call}
        mine = {"vscript" if t == vscript else t for t in
                (SP.branch_target(w, 0x80000000) for w in rec0.routine_words(name) if w >> 26 == 3)}
        need(mine == mapped, f"{name}: chamadas da traducao {sorted(map(str, mine))} != as do EX2 mapeadas {sorted(map(str, mapped))}")
    # o alpha: o rastro e o esqueleto, as particulas e o flash que o Ryu usa
    need(exe_a[TRAIL_TABLE - 0x80101000 + 0x800 + TRAIL_ID] == FOOT_BONE, "BYTE[0x801B2394 + 10] nao e o osso 18")
    need(FOOT_OFFSET == 0xF7C, "deslocamento do osso 18")
    trail_alpha = TR.exe_function(exe_a, 0x80101000, 0x80140CEC, 0x40)
    need(u32(ryu, 0x80045AB8 - OVL_BASE[0]) & 0xFFFF == 0x73C and u32(ryu, 0x80045AC0 - OVL_BASE[0]) & 0xFFFF == PARTICLE_ID,
         "o GB do Ryu nao cria as particulas no osso 7 com o id 0x1C")
    need(u32(ryu, 0x80045ADC - OVL_BASE[0]) & 0xFFFF == 0xCE, "o GB do Ryu nao debita 50 (+0xCE)")
    need(u32(ryu, 0x80046494 - OVL_BASE[0]) & 0xFFFF == 8 and u32(ryu, 0x800464A0 - OVL_BASE[0]) & 0xFFFF == 7,
         "o Shinku-Hado do Ryu nao cria o efeito tipo 8 com o osso 7")
    # estados: o 7 nunca e gravado por nenhum bloco do Ryu (so existe na tabela de despacho); o 6 so pelos dois blocos de 214214+K
    # (chao e ar); do 8 ao 15 so atras de `f[2] == 0x12` (Evil) ou do B5 (neutralizado pelos especiais)
    for side in (0, 1):
        d = SIDE_DELTA * side
        o = ryu2 if side else ryu
        tag = f"lado {side + 1}"
        disp = [u32(o, DISPATCH - OVL_BASE[0] + 4 * k) for k in range(16)]
        for st, old in DISPATCH_OLD.items():
            need(disp[st] == old + d, f"{tag}: despacho [{st}] = 0x{disp[st]:08X}")
        need(disp[7] == disp[6], f"{tag}: o estado 7 do Ryu repete o 6")
        base = RYU_DECIDE + d - OVL_BASE[side]
        # o unico `ori/addiu reg,zero,7` da decisao do Ryu e a prioridade (5o argumento, `sw rt,0x10(sp)`) do bloco 214214+K no ar
        sevens = [RYU_DECIDE + d + 4 * k for k in range(0xA00 // 4)
                  if u32(o, base + 4 * k) >> 26 in (9, 13) and (u32(o, base + 4 * k) >> 21) & 31 == 0
                  and u32(o, base + 4 * k) & 0xFFFF == 7]
        for a in sevens:
            nxt = [u32(o, a - OVL_BASE[side] + 4 * j) for j in range(1, 4)]
            need(any(w >> 26 == 0x2B and (w >> 21) & 31 == 29 and w & 0xFFFF == 0x10 for w in nxt),
                 f"{tag}: 0x{a:08X} carrega 7 sem ser a prioridade (o estado 7 pode ser gravado)")
        need(len(sevens) == 1, f"{tag}: cargas de 7 na decisao do Ryu: {[hex(a) for a in sevens]}")
        sixes = state_loads(o, OVL_BASE[side], 0x80043250 + d, 0x8004C500 + d, 6)
        need(sixes == [a + d - 4 for a in STATE6_STORES], f"{tag}: o estado 6 e gravado em {[hex(a) for a in sixes]}")
        stores = stores_state(o, OVL_BASE[side], 0x80043250 + d, 0x8004C500 + d)
        high = {a - d: v for a, v in stores.items() if v is not None and 8 <= v < 16}
        evil = {a: v for a, v in high.items() if 0x80044BE0 <= a < 0x80044ED4}
        need(set(high) - set(evil) == {0x80044FDC},
             f"{tag}: estados 8..15 gravados fora do bloco do Evil: {sorted(hex(a) for a in set(high) - set(evil))}")
        need(set(evil.values()) == {9, 10, 11, 12, 13, 14}, f"{tag}: estados do bloco do Evil: {evil}")
        # o bloco do Evil so e executado com `lbu v1,2(s0); ori v0,zero,0x12; bne v1,v0,0x80044ED4` antes (f[2] == 0x12)
        gate_words = [u32(o, 0x80044BE0 + d - OVL_BASE[side] + 4 * k) for k in range(3)]
        need(gate_words == [0x92030002, 0x34020012, 0x14620000 | (((0x80044ED4 - 0x80044BE8 - 4) >> 2) & 0xFFFF)],
             f"{tag}: o teste de f[2] == 0x12 do bloco do Evil mudou: {[hex(w) for w in gate_words]}")
        # estado 8 (Storm): o unico `sb ..,0x1517` fora do Evil que o grava e o do bloco B5 (0x80044FDC), cuja tabela de comando
        # (0x800431F4, contador +0x1360) os especiais neutralizam (mascara 0: nunca casa); o Evil grava so 9..14
        need(high.get(STATE8_WRITER) == STORM_STATE, f"{tag}: o unico gravador do estado 8 deveria ser 0x{STATE8_WRITER:08X}: {high}")
        t8 = SP.STATE8_TABLE + d
        t8hi, t8lo = ((t8 >> 16) + (1 if t8 & 0x8000 else 0)) & 0xFFFF, t8 & 0xFFFF
        b5 = {a: u32(o, a + d - OVL_BASE[side]) for a in (0x80044F7C, 0x80044F80, 0x80044FD8, STATE8_WRITER)}
        need(b5 == {0x80044F7C: 0x3C060000 | t8hi, 0x80044F80: 0x24C60000 | t8lo, 0x80044FD8: 0x34020008,
                    STATE8_WRITER: 0xA2021517}, f"{tag}: o bloco B5 (estado 8) nao e o que usa a tabela 0x{t8:08X}: {b5}")
        need(sum(1 for k in range(0xA00 // 4) if u32(o, base + 4 * k) == (0x24C60000 | t8lo)) == 1,
             f"{tag}: a tabela do estado 8 e usada por mais de um bloco da decisao do Ryu")
        # a variante AEREA do Tatsumaki do Ryu: o bloco do contador 0x135C, a palavra trocada e os vizinhos
        for a, w in AIR_CONTEXT.items():
            need(u32(o, a - OVL_BASE[0]) == w, f"{tag}: 0x{a + d:08X} nao e a palavra esperada do bloco aereo (0x{w:08X})")
        need(u32(o, AIR_SITE - OVL_BASE[0]) == ES.j_word(SP.F_MATCH, link=True),
             f"{tag}: 0x{AIR_SITE + d:08X} nao e o `jal 0x8015830C` do bloco aereo")
        need(all(u32(o, a - OVL_BASE[0]) >> 26 == 0x28 and u32(o, a - OVL_BASE[0]) & 0xFFFF == 0x1517 for a in STATE6_STORES),
             f"{tag}: as gravacoes do estado 6 mudaram")
        need(AIR_SITE < STATE6_STORES[1] and STATE6_STORES[1] - AIR_SITE < 0x100 and STATE6_STORES[0] < AIR_SITE - 0x300,
             "o `jal` trocado nao e o do bloco aereo (o do 0x135C, antes da gravacao do estado 6 com +0x1518 = 0x1A)")
        need(u32(o, 0x800451F4 - OVL_BASE[0]) == 0x3402001A and u32(o, 0x800451F8 - OVL_BASE[0]) == 0xA2021518,
             f"{tag}: o bloco aereo nao grava +0x1518 = 0x1A")
    problems += dead_area_problems(files)
    problems += dead3_problems(files)
    # ninguem do executavel nem do overlay do Ryu aponta para a area nova do bloco 1
    for side in (0, 1):
        area_lo, area_hi = AREA + SIDE_DELTA * side, PAC_BASE[side]
        for name, blob, base_off in (("executavel", exe_a, 0x800), ("overlay do Ryu", ryu2 if side else ryu, 0)):
            n = len(blob) // 4 * 4
            for o in range(base_off, n - 12, 4):
                w = u32(blob, o)
                if area_lo <= w < area_hi:
                    need(False, f"lado {side + 1}: palavra 0x{w:08X} em {name}+0x{o:X} aponta para a area nova")
                if w >> 26 == 15 and (w & 0xFFFF) in (area_lo >> 16, (area_lo >> 16) + 1, area_hi >> 16):
                    for j in (1, 2, 3):
                        x = u32(blob, o + 4 * j)
                        if x >> 26 in (9, 13) and (x >> 21) & 31 == (w >> 16) & 31:
                            imm = x & 0xFFFF
                            v = ((w & 0xFFFF) << 16) + (imm - 0x10000 if imm & 0x8000 and x >> 26 == 9 else imm)
                            need(not area_lo <= v < area_hi, f"lado {side + 1}: endereco 0x{v:08X} em {name}+0x{o:X}")
    # por lado: guardas, codigo, area, aplicacao (depois dos especiais, como o plugin)
    for side in (0, 1):
        d = SIDE_DELTA * side
        rec = Recipe(side, sp_ids, super_ids, recs, area2_stock(files, side), area3_stock(files, side))
        tag = f"lado {side + 1}"
        for p in static_problems(rec):
            need(False, f"{tag}: {p}")
        need(rec.base >= rec.sp.end, f"{tag}: bloco dos supers sobrepoe o dos especiais (fim 0x{rec.sp.end:08X})")
        need(rec.end <= PAC_BASE[side], f"{tag}: area passa do PAC (fim 0x{rec.end:08X})")
        need(rec.end2 <= AREA2_END + d, f"{tag}: bloco 2 passa de 0x{AREA2_END + d:08X} (fim 0x{rec.end2:08X})")
        need(rec.end3 <= AREA3_END + d, f"{tag}: bloco 3 passa de 0x{AREA3_END + d:08X} (fim 0x{rec.end3:08X})")
        need(u32(ryu, 0x80045A14 - OVL_BASE[0]) == 0x27BDFFE8 and u32(ryu, 0x80046394 - OVL_BASE[0]) == 0x27BDFFE0
             and u32(ryu, 0x800465E0 - OVL_BASE[0]) == 0x27BDFFE8,
             "os handlers do Guard Break, do Shinku-Hado e do Shinku-Tatsumaki do Ryu mudaram")
        core_a, core_m = trail_alpha[3:14], rec.routine_words("trail")[3:14]
        diff = [(a, m) for a, m in zip(core_a, core_m) if a != m]
        need(len(core_a) == len(core_m) == 11 and len(diff) == 3 and all(a >> 26 in (13, 0x24) and m >> 26 == 9 for a, m in diff),
             f"{tag}: o rastro nao e o 0x80140CEC com o id do osso: {[(hex(a), hex(m)) for a, m in diff]}")
        mem = TR.stock_mem(side, files)
        sp_rec = rec.sp
        try:
            sp_rec.apply(mem)
        except ValueError as e:
            need(False, f"{tag}: especiais: {e}")
            continue
        # os especiais (e as trocas dos supers, fora do bloco 3) nao gravam nada na faixa dos handlers mortos
        lo3, hi3 = AREA3 + d, AREA3_END + d
        stock3 = area3_stock(files, side)
        need([mem.r32(lo3 + 4 * k) for k in range(len(stock3))] == stock3, f"{tag}: os especiais gravam palavras na faixa do bloco 3")
        need(not any(lo3 <= a < hi3 for a, _n, _o in sp_rec.patches + rec.patches), f"{tag}: uma troca cai na faixa do bloco 3")
        for addr, new, old in rec.patches:
            need(mem.r32(addr) == old, f"{tag}: palavra 0x{addr:08X}: 0x{mem.r32(addr):08X} != 0x{old:08X}")
        # o "estado 8" neutralizado pelos especiais (mascara 0) e o Fake no despacho [9]: dos estados 8..15 do Ryu so o dos Evil restam
        need(mem.r32(SP.STATE8_NEW[0] + d) == SP.STATE8_NEW[1], f"{tag}: o estado 8 (B5) nao esta neutralizado pelos especiais")
        need(mem.r32(DISPATCH + d + 4 * 9) == rec.sp.labels["fake"], f"{tag}: o despacho [9] nao e o do Tiger Fake")
        span = PAC_BASE[side] - OVL_BASE[side]
        before = bytes(mem.read(OVL_BASE[side], span))
        rec.apply(mem)
        once = bytes(mem.read(OVL_BASE[side], span))
        rec.apply(mem)
        need(once == bytes(mem.read(OVL_BASE[side], span)), f"{tag}: aplicacao nao idempotente")
        changed = {OVL_BASE[side] + i for i in range(len(before)) if before[i] != once[i]}
        allowed = (set(range(rec.base, rec.end)) | set(range(rec.base2, rec.end2)) | set(range(rec.base3, rec.end3))
                   | {a + k for a, _n, _o in rec.patches for k in range(4)})
        need(changed <= allowed, f"{tag}: bytes alterados fora das duas areas e das trocas")
        # depois de aplicar tudo: nada fora do bloco 3 chega a faixa dos handlers mortos alem do despacho [8] (-> storm), da chamada da
        # decisao (-> stdecide) e da jump table interna (so lida por codigo da propria faixa, ja provada em `dead3_problems`)
        img = bytes(mem.read(OVL_BASE[side], span))
        words_after = {OVL_BASE[side] + 4 * k: u32(img, 4 * k) for k in range(len(img) // 4)}
        outside = {a: w for a, w in words_after.items() if not lo3 <= a < hi3}
        ptr = sorted(a for a, w in outside.items() if lo3 <= w < hi3)
        jt = set(range(HANDLER_JT[0] + d, HANDLER_JT[1] + d, 4))
        need(set(ptr) - jt == {DISPATCH + d + 4 * STORM_STATE},
             f"{tag}: palavras fora da faixa do bloco 3 que apontam para ela: {[hex(a) for a in sorted(set(ptr) - jt)]}")
        need(u32(img, DISPATCH + d + 4 * STORM_STATE - OVL_BASE[side]) == rec.labels["storm"], f"{tag}: despacho [8] nao e o storm")
        jumps = sorted(a for a, w in outside.items() if a >= LIVE_CODE + d and (SP.branch_target(w, a) or 0) in range(lo3, hi3))
        need(jumps == [rec.decide_call], f"{tag}: desvios para a faixa do bloco 3: {[hex(a) for a in jumps]}")
        need(not [a for a in address_sites_strict(img, OVL_BASE[side], lo3, hi3, first=LIVE_CODE + d) if not lo3 <= a < hi3],
             f"{tag}: algum `lui`+`addiu` fora do bloco 3 monta um endereco da faixa")
        for k in range(len(stock3)):               # a cauda do bloco 3 segue original (so as palavras do bloco mudam)
            a = lo3 + 4 * k
            if a >= rec.end3:
                need(words_after[a] == stock3[k], f"{tag}: a cauda da faixa mudou em 0x{a:08X}")
        # a decisao do Ryu: so as palavras do gate e do Tatsumaki aereo mudam (e nenhuma outra)
        dec = RYU_DECIDE - OVL_BASE[0]
        diff_dec = [dec + 4 * k for k in range((AREA3 - RYU_DECIDE) // 4) if once[dec + 4 * k:dec + 4 * k + 4] != before[dec + 4 * k:dec + 4 * k + 4]]
        gate_off = GATE_SITE - OVL_BASE[0]            # o `j gate`; e o `move v0,zero` no lugar do `jal` do Tatsumaki aereo
        need(diff_dec == [gate_off, AIR_SITE - OVL_BASE[0]],
             f"{tag}: a decisao do Ryu mudou alem do gate e do Tatsumaki aereo: {diff_dec}")
        need(u32(once, gate_off) == ES.j_word(rec.labels["gate"]) and u32(before, gate_off) == GATE_OLD,
             f"{tag}: a palavra do gate")
        need(u32(once, AIR_SITE - OVL_BASE[0]) == AIR_NEW and u32(before, AIR_SITE - OVL_BASE[0]) == ES.j_word(SP.F_MATCH, link=True),
             f"{tag}: a palavra do Tatsumaki aereo")
        need(u32(ryu, gate_off + 4) == 0x2605135C and u32(ryu, gate_off + 8) == 0x0C05784B and u32(ryu, gate_off - 4) == 0x30420080
             and u32(ryu, GATE_NO - OVL_BASE[0]) == 0x3C068004,
             f"{tag}: o contexto do gate no Ryu mudou (atraso addiu a1, jal 0x8015E12C, andi 0x80, lui a2)")
        # a area morta: a guarda recusa uma palavra estranha na cauda e aceita o original e o ja gravado
        bad = TR.stock_mem(side, files)
        rec.sp.apply(bad)
        bad.w32(AREA2 + d + 4 * 840, 0x12345678)
        refused = False
        try:
            rec.apply(bad)
        except ValueError:
            refused = True
        need(refused, f"{tag}: a guarda da area morta aceitou uma palavra estranha na cauda")
        bad2 = TR.stock_mem(side, files)
        rec.sp.apply(bad2)
        bad2.w32(AREA2 + d + 8, 0x12345678)
        refused = False
        try:
            rec.apply(bad2)
        except ValueError:
            refused = True
        need(refused, f"{tag}: a guarda da area morta aceitou uma palavra estranha no trecho do bloco")
        # sem os especiais ja gravados, a troca da decisao nao e feita (guarda)
        bare = TR.stock_mem(side, files)
        refused = False
        try:
            rec.apply(bare)
        except ValueError:
            refused = True
        need(refused, f"{tag}: aplicou os supers sem o bloco dos especiais")

    for p in problems:
        print("FALHA:", p)
    return not problems


# --- Cabecalho C ----------------------------------------------------------------------------------------------------
def area2_stock(files, side):
    o = files["ryu_ovl2" if side else "ryu_ovl"]
    d = SIDE_DELTA * side
    return [u32(o, AREA2 + d - OVL_BASE[side] + 4 * k) for k in range((AREA2_END - AREA2) // 4)]


def area3_stock(files, side):
    o = files["ryu_ovl2" if side else "ryu_ovl"]
    d = SIDE_DELTA * side
    return [u32(o, AREA3 + d - OVL_BASE[side] + 4 * k) for k in range((AREA3_END - AREA3) // 4)]


def emit_header(files):
    sp_ids, _sp_recs = SP.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = super_inputs(files["ryu_pac"], files["sag_pac"])
    out = ["/* Gerado por tools/sagat_super_recipe.py: nao editar. */",
           "/* Receita do Guard Break e dos supers do Sagat (Tiger Cannon, Tiger Raid, Tiger Cyclone e Tiger Storm): palavras novas, trocas e",
           "   guardas. Sem bytes do jogo. */",
           "#ifndef SAGAT_SUPER_RECIPE_H", "#define SAGAT_SUPER_RECIPE_H", "", "#include <stdint.h>", "",
           "/* Ids servidos para as animacoes 0x30A (Guard Break), 0x32D (Raid), 0x32E (id extra: a segunda parte do Raid), 0x32F",
           "   (Cyclone, rodada 0), 0x330, 0x331 e 0x33A (ids extras: as rodadas 1 e 2 e o final do Cyclone), 0x332 e 0x336 (Tiger",
           "   Storm: os tres chutes e a pose final) do EX2, e, de novo,",
           "   para as 0x317 e 0x31A (as do Cannon: as do Tiger Shot); e slot do registro 9 do EX2 (a bola do Cannon): o plugin so",
           "   aplica se o PAC convertido deu os mesmos valores (Ex2Pac.super_anim[0..6], special_anim[0..1], super_rec e hold_rec: o 2o valor de",
           "   su_expect_rec e o primeiro slot do par de segurar do Storm, o registro 0x0B do EX2). */",
           f"#define SU_EXPECT_ANIMS {len(SUPER_EX2_ANIMS)}",
           f"static const uint16_t su_expect_anim[{len(SUPER_EX2_ANIMS)}] = {{" +
           ", ".join(f"0x{super_ids[n]:X}u" for n, _e in SUPER_EX2_ANIMS) + "};",
           f"static const uint16_t su_expect_shot_anim[2] = {{0x{sp_ids['ANIM_SHOT_HI']:X}u, 0x{sp_ids['ANIM_SHOT_LO']:X}u}};",
           f"static const uint8_t su_expect_rec[{len(recs)}] = {{" + ", ".join(f"{r}u" for r in recs) + "};", "",
           "typedef struct { uint32_t addr, value, old; } SuPatch;",
           "typedef struct { uint32_t addr, value; } SuGuard;",
           "/* A area morta do Evil Ryu (bloco 2): `old_head`/`old_tail` = FNV-1a de 32 bits (bytes little-endian) das palavras",
           "   originais do trecho do bloco (nwords) e da cauda ate `end`. A cauda tem de estar sempre original; o trecho, original",
           "   ou ja o bloco novo. */",
           "typedef struct { uint32_t base, nwords, end, old_head, old_tail; } SuArea;", ""]
    for side in (0, 1):
        rec = Recipe(side, sp_ids, super_ids, recs, area2_stock(files, side), area3_stock(files, side))
        out.append(f"/* Lado {side + 1}: bloco novo em 0x{rec.base:08X} ({len(rec.words)} palavras, ate 0x{rec.end:08X}; "
                   f"sdecide 0x{rec.labels['sdecide']:08X}). */")
        out.append(f"#define SU_BLOCK_BASE_SIDE{side + 1} 0x{rec.base:08X}u")
        out.append(f"static const uint32_t su_block_side{side + 1}[{len(rec.words)}] = {{")
        for i in range(0, len(rec.words), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.words[i:i + 6]) + ",")
        out.append("};")
        out.append(f"/* Lado {side + 1}: bloco 2 (Tiger Raid 0x{rec.labels['raid']:08X} e Tiger Cyclone 0x{rec.labels['cyclone']:08X}) "
                   f"na area morta do Evil: {len(rec.words2)} palavras, de 0x{rec.base2:08X} ate 0x{rec.end2:08X}; "
                   f"a area vai ate 0x{AREA2_END + rec.d - 1:08X}. */")
        out.append(f"#define SU_BLOCK2_BASE_SIDE{side + 1} 0x{rec.base2:08X}u")
        out.append(f"static const uint32_t su_block2_side{side + 1}[{len(rec.words2)}] = {{")
        for i in range(0, len(rec.words2), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.words2[i:i + 6]) + ",")
        out.append("};")
        out.append(f"static const SuArea su_area2_side{side + 1} = {{0x{rec.base2:08X}u, {len(rec.words2)}u, "
                   f"0x{AREA2_END + rec.d:08X}u, 0x{rec.area2_hash[0]:08X}u, 0x{rec.area2_hash[1]:08X}u}};")
        out.append(f"/* Lado {side + 1}: bloco 3 (Tiger Storm: decisao 0x{rec.labels['stdecide']:08X}, rotina 0x{rec.labels['storm']:08X}) nos "
                   f"handlers mortos do Ryu dos estados 0..7: {len(rec.words3)} palavras, de 0x{rec.base3:08X} ate 0x{rec.end3:08X}; "
                   f"a faixa vai ate 0x{AREA3_END + rec.d - 1:08X}. */")
        out.append(f"#define SU_BLOCK3_BASE_SIDE{side + 1} 0x{rec.base3:08X}u")
        out.append(f"static const uint32_t su_block3_side{side + 1}[{len(rec.words3)}] = {{")
        for i in range(0, len(rec.words3), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.words3[i:i + 6]) + ",")
        out.append("};")
        out.append(f"static const SuArea su_area3_side{side + 1} = {{0x{rec.base3:08X}u, {len(rec.words3)}u, "
                   f"0x{AREA3_END + rec.d:08X}u, 0x{rec.area3_hash[0]:08X}u, 0x{rec.area3_hash[1]:08X}u}};")
        out.append("/* Guardas de leitura (palavras do Ryu que ficam como estao e provam que a troca esta no bloco certo). */")
        out.append(f"static const SuGuard su_guards_side{side + 1}[{len(rec.guards)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{w:08X}u}}," for a, w in rec.guards]
        out.append("};")
        out.append("/* Trocas, na ordem de gravacao: o despacho, o Tatsumaki aereo, a chamada da decisao dos especiais e o gate. */")
        out.append(f"static const SuPatch su_patches_side{side + 1}[{len(rec.patches)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{n:08X}u, 0x{o:08X}u}}," for a, n, o in rec.patches]
        out += ["};", ""]
    out += ["#endif", ""]
    return "\n".join(out)


def listing(files):
    sp_ids, _ = SP.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = super_inputs(files["ryu_pac"], files["sag_pac"])
    print("ids:", {k: hex(v) for k, v in super_ids.items()}, "registros (Cannon EX2 9, par de segurar EX2 0x0B -> slots):", recs)
    print("registros da regra 10 (EX2 -> slot):", {hex(k): v for k, v in super_records2(files["ryu_pac"], files["sag_pac"]).items()})
    for side in (0, 1):
        rec = Recipe(side, sp_ids, super_ids, recs, area2_stock(files, side), area3_stock(files, side))
        print(f"lado {side + 1}: bloco 1 0x{rec.base:08X}..0x{rec.end:08X} ({rec.end - rec.base:#x} bytes de "
              f"{PAC_BASE[side] - rec.base:#x})")
        for name in ROUTINES:
            a, b = rec.ranges[name]
            print(f"   {name:9s} 0x{a:08X} ({(b - a) // 4} palavras)")
        lim = AREA2_END + rec.d
        print(f"lado {side + 1}: bloco 2 0x{rec.base2:08X}..0x{rec.end2:08X} ({rec.end2 - rec.base2:#x} bytes de "
              f"{lim - rec.base2:#x}; livre {lim - rec.end2:#x}; area morta ate 0x{lim - 1:08X})")
        for name in ROUTINES2:
            a, b = rec.ranges[name]
            print(f"   {name:9s} 0x{a:08X} ({(b - a) // 4} palavras)")
        print(f"   hash da area 2: trecho 0x{rec.area2_hash[0]:08X}, cauda 0x{rec.area2_hash[1]:08X}")
        lim3 = AREA3_END + rec.d
        print(f"lado {side + 1}: bloco 3 0x{rec.base3:08X}..0x{rec.end3:08X} ({rec.end3 - rec.base3:#x} bytes de "
              f"{lim3 - rec.base3:#x}; livre {lim3 - rec.end3:#x}; faixa dos handlers mortos ate 0x{lim3 - 1:08X})")
        print(f"   dados     0x{rec.base3:08X} ({DATA3_BYTES // 4} palavras: S3_CMD +0x0 contador do combinador, S3_OBJ +0x4 objeto do final)")
        for name in ROUTINES3:
            a, b = rec.ranges[name]
            print(f"   {name:9s} 0x{a:08X} ({(b - a) // 4} palavras)")
        print(f"   hash da area 3: trecho 0x{rec.area3_hash[0]:08X}, cauda 0x{rec.area3_hash[1]:08X}")
        for a, n, o in rec.patches:
            print(f"   troca 0x{a:08X}: 0x{o:08X} -> 0x{n:08X}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_super_recipe.h"))
    args = ap.parse_args(argv)
    files = TR.load_files()
    if args.cmd == "check":
        ok = check(files)
        print("receita conferida: OK" if ok else "receita com falhas")
        return 0 if ok else 1
    if not check(files):
        return 1
    if args.cmd == "list":
        listing(files)
        return 0
    Path(args.out).write_text(emit_header(files), encoding="utf-8", newline="\n")
    print(f"gerado {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
