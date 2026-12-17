#!/usr/bin/env python3
"""Receita do Guard Break e dos supers do Sagat no slot do Ryu do EX Plus Alpha (marco 1: Guard Break e Tiger Cannon;
o marco 2, Tiger Raid e Tiger Cyclone, entra neste mesmo arquivo). O Ground Tiger Cannon (236236+K do EX2) foi retirado do
Sagat por pedido do usuario: o 236236+K passa a ser o Tiger Cyclone (estilo Tiger Genocide da serie Alpha).

Mesmo mecanismo dos arremessos (sagat_throw_recipe.py) e dos especiais (sagat_special_recipe.py): as rotinas do Sagat no
overlay do EX2 (`OVL/PL16_1.OVL`: Guard Break 0x8002ECF8, Tiger Cannon 0x8002F688) sao traduzidas,
instrucao por instrucao, para o MIPS do alpha; a ferramenta monta, confere e gera `sagat_super_recipe.h` (so palavras), e o
plugin grava tudo so no lado em que o Sagat foi escolhido, depois do bloco dos especiais e antes do PAC, com guarda das
palavras originais. O lado 2 soma 0x49A00 a todo endereco do overlay (as chamadas ao executavel nao mudam).

O que muda no overlay do Ryu (lado do Sagat; o Ryu do outro lado e qualquer outro lutador nao mudam):
  - Guard Break: comando e decisao continuam os do Ryu (estado 2, P+K da mesma forca, barra >= 50); so o despacho
    0x800433C4[2] aponta para `gb`. A animacao e a 0x30A do Sagat (id servido 0x340, ja com a entrada de colisao da secao 1
    do EX2: registro 0x1A, b2 = 0x63, o que torna o golpe indefensavel; o passinho vem da animacao).
  - Tiger Cannon (236236+P): decisao do Ryu (estado 5) mantida; despacho [5] -> `thunk_hi` -> `cannon`.
  - Tiger Cyclone (236236+K, ligado no marco 2): bloco de decisao novo (contador livre +0x136C, estado 7, que o Ryu nunca
    grava), chamado ANTES do teste de 236+K dos especiais: a palavra `jal RYU_DECIDE` da rotina `decide` dos especiais (com
    guarda) passa a chamar `sdecide`, que roda a decisao do Ryu e depois o bloco novo. NESTE MARCO O BLOCO FICA DESLIGADO: a
    mascara de botoes da tabela de comando e 0 (`CMD_236236K[4]`, nunca casa, como em 0x800431F8), entao 236236+K nao leva ao
    estado 7 (o despacho [7] continua o do Ryu, nao alcancado). No marco 2: mascara 0x0640 (CYCLONE_MASK) e despacho [7].
    Se o super disparar, o modo vira 0x13 e a permissao (0x8015D718) nega os blocos de 236+K e 421+P que vem depois.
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
Campos do lutador: os da regiao de estado tem deslocamento fixo 0x298 (+0x17AB -> +0x1513 ...); +0x1D9 -> +0x1D5,
+0x1E0 -> +0x1DA (ver sagat_special_recipe.py). Os rascunhos do EX2 (+0x16F4, +0x16F8, +0x1704) ficam num bloco absoluto na area
nova (SCRATCH), NUNCA em +0x1370..+0x13BC (vetor do motor); o Cannon usa +0x13A0 do lutador como o Hadou-Ken (a bola le).

O que NAO foi traduzido (decidido):
  - efeito simples 0x19 do GB (raios amarelos, vida 0x40): a tabela de efeitos simples do alpha so tem os tipos 0..0x18;
  - efeito 0x2A (faiscas no pe, `0x801AB804`): no lugar, as particulas do Ryu (0x8015C000, id 0x1C) no osso 18;
  - deslocamento (30, 30, 0) do efeito 0x10 e a fita de 5 segmentos: o rastro do alpha parte do osso;
  - flag +0x70 & 0x10000, +0x17E6 e 0x801AB688 (campos so do EX2); reacao 0x11: a do alpha;
  - escala de tempo +0x15C2; som 0x2A do Cannon; sprites (continuam os do Ryu); vozes pelos indices do Ryu (GB 0x10, Cannon 0xB);
  - +0x151A/+0x151C do Cannon (14 no EX2): 7, a constante do Shinku-Hado do alpha (o GB nao as grava, nos dois jogos);
  - slots fixos por tipo do EX2 (Shot no 1o, Cannon no 2o): no alpha o Cannon pega o objeto livre do lado direto (0x80123CA8, como o
    Shinku-Hado do Ryu) e o Shot so e recusado quando a OUTRA bola viva e um Tiger Shot (`ball_slot` dos especiais e, na decisao do
    Hadou-Ken do Ryu, a palavra 0x80045100 -> `j gate`). Distingue-se o Shot pela linha de parametros (+0x10B8, dentro de LINES_SHOT);
    nada mais le essa distincao. Dois Cannons ao mesmo tempo (um por slot) continuam possiveis: o EX2 nao os permite, mas e raro;
  - esfera de choque bola x bola do EX2 (+0xD0 = y + 0x20 nas altas, raio 0x30 Shot e 0x50 Cannon): o dono grava +0x10C2 (dy) e
    +0x10C3 (raio) no objeto e o plugin (sagat_ball_shock.h, dois ganchos em 0x80122900/0x80122908) troca y e raio so durante a colisao
    bola x bola;
  - Ground Tiger Cannon (variante baixa, EX2 estado 6, registro 0xA): retirado do Sagat.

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
AREA = 0x8004DCF0                          # logo depois do bloco dos especiais (termina em 0x8004DCE4), alinhado em 16
AREA_END = PAC_BASE[0]                     # 0x8004E800: o PAC do lutador comeca ai
DISPATCH = SP.DISPATCH                     # 0x800433C4: tabela por +0x1517 (16 palavras)
RYU_DECIDE = SP.RYU_DECIDE
DISPATCH_OLD = {2: 0x80045A14, 5: 0x80046394}                  # Guard Break e Shinku-Hado do Ryu
DISPATCH_NEW = {2: "gb", 5: "thunk_hi"}                         # estado -> rotina nova (o 7 e o do Tiger Cyclone, marco 2)
GB_STATE, CANNON_STATE, CYCLONE_STATE = 2, 5, 7                 # o 7 nunca e gravado pelo Ryu (so existe no despacho)
CYCLONE_MASK = 0x00000640                                       # mascara de chutes que o marco 2 liga (hoje 0)
DECIDE_CALL_INDEX = 3                      # `jal RYU_DECIDE` e a 4a palavra de SP.ASM_DECIDE (decide + 0xC)

# --- Chamadas ao executavel do alpha (alem das dos especiais) ----------------------------------------------------------
F_FLASH, F_POOL2, F_PART = 0x80123BA8, 0x80123A94, 0x8015C000   # efeito do pool 1, efeito do pool 2, particulas no osso
F_SLOT = SP.F_SLOT                          # 0x80123CA8: o objeto de bola livre do lado (o Cannon o chama direto)
EXE_EXTRA = {F_FLASH, F_POOL2, F_PART, F_SLOT}
# Decisao do Hadouken do Ryu (estado 0, 236+P): `beqz v0,0x80045158` em 0x80045100 (a regra da dupla), o ponto onde segue a
# criacao (0x80045108) e o da recusa (0x80045158). A palavra vira `j gate` no lado do Sagat.
GATE_SITE, GATE_OK, GATE_NO, GATE_OLD = 0x80045100, 0x80045108, 0x80045158, 0x10400015
EX2_FLASH_ALLOC = 0x80144470               # alocador de efeito simples do EX2 (o de F_FLASH)
# (alpha, EX2, palavras do alpha, palavras do EX2, semelhanca minima): os alocadores de efeito simples tem uma saida antecipada
# (jr ra) no meio; compara-se o corpo inteiro (19 e 14 palavras)
CALL_PAIRS = ((F_FLASH, EX2_FLASH_ALLOC, 19, 14, 0.5),)

# --- Posicoes no overlay do EX2 (0x8002C000) ------------------------------------------------------------------------
EX2_OVL_BASE = TR.EX2_OVL_BASE
EX2_GB, EX2_CANNON = 0x8002ECF8, 0x8002F688
EX2_ENDS = {EX2_GB: 0x8002EE80, EX2_CANNON: 0x8002F8C4}
EX2_CMD_236236K = 0x8002C0B8               # {0x6000D, 0x60004000, 0x40002000, 0x20006000, 0x640}
EX2_CMD_236236P = 0x8002C0A4
EX2_BALL_ROWS = 0x801D4C20                 # EXE do EX2: linhas do objeto 0x21 (vel, vida, registro, flags)
EX2_BALL_INIT = (0x80031EA4, 0x80031F34)   # inicializacao do objeto 0x21: grava a velocidade 0x7A0 nas variantes 2 e 3
EX2_HEIGHT_TAB = 0x8002DD3C                # halfwords {-40, 112, -40, 112}: altura do objeto por variante
RYU_CMD_SHINKU = 0x800431CC                # tabela do Shinku-Hado do Ryu: {0x60000, 0x60004000, 0x40002000, 0x20006000, 0x980}

# --- Constantes da traducao --------------------------------------------------------------------------------------------
CMD_236236K = (0x00060000, 0x60004000, 0x40002000, 0x20006000, 0x00000000)    # a do Shinku-Hado do Ryu; mascara 0 = desligado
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
VOICES = {"VOICE_GB": 0x10, "VOICE_CANNON": 0xB}   # indices de voz do Ryu (GB 0x10 no quadro 0x19; Hado 0xB)
SUPER_CALLS = {"CANNON_LEVEL": CANNON_LEVEL, "FLASH_BONE": FLASH_BONE, "FOOT_OFFSET": FOOT_OFFSET, "TRAIL_ID": TRAIL_ID,
               "PARTICLE_ID": PARTICLE_ID}

# --- Layout do bloco (relativo a base; lado 2 +SIDE_DELTA) -------------------------------------------------------------
OFF = {"LINES_CANNON": 0x00, "CMD_236236K": 0x10, "SCRATCH": 0x30}
DATA_BYTES = 0x40
# rascunho: SC_FLAG baixo/alto (EX2 +0x16F8), SC_ANIM id da animacao (EX2 +0x16F4), SC_HOLD pausa do quadro 6 (EX2 +0x1704)
SCRATCH_FIELDS = {"SC_FLAG": 0x00, "SC_ANIM": 0x04, "SC_HOLD": 0x08}
SCRATCH_BYTES = 0x10
VECTOR_RANGE = TR.VECTOR_RANGE
ALLOWED_VECTOR = {"cannon": (0x13A0,)}     # o Cannon usa +0x13A0 como o Hadou-Ken do Ryu (a bola le o sinal de soltar do dono)

# ordem das rotinas no bloco de codigo (o marco 2 acrescenta as de Tiger Raid e Tiger Cyclone no fim)
ROUTINES = ("sdecide", "gb_pay", "trail", "gb", "thunk_hi", "cannon", "gate")
LOCAL_JAL = {"gb_pay", "trail"}

# --- Rotinas (texto MIPS; comentarios: o que o EX2 faz no mesmo ponto) ---------------------------------------------
# decisao: a do Ryu (supers, Guard Break, Hado, Shoryu, Tatsumaki) roda primeiro; depois o bloco novo de 236236+K
ASM_SDECIDE = """
sdecide:                            # no lugar de `jal RYU_DECIDE` da decisao dos especiais (a0 = lutador)
    addiu sp, sp, -0x28
    sw    ra, 0x24(sp)
    sw    s0, 0x20(sp)
    jal   RYU_DECIDE
    move  s0, a0
    ori   v0, zero, 7               # bloco TIGER CYCLONE (236236+K, desligado no marco 1): contador +0x136C, prioridade = estado 7
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, 0x136c
    lui   a2, %hi(CMD_236236K)
    addiu a2, a2, %lo(CMD_236236K)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, sd_end
    ori   v0, zero, 3
    lbu   v1, 0x1513(s0)            # no ar: descarta
    nop
    beq   v1, v0, sd_end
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
    beqz  v0, sd_end
    nop
sd_bar:
    move  a0, s0
    ori   a1, zero, 0xf             # permissao (limiar 0xF) para o estado 7
    jal   F_PERM
    ori   a2, zero, 7
    beqz  v0, sd_end
    nop
    jal   BALL_SLOT                 # o mesmo teste de "bola livre" do Tiger Shot (dos especiais)
    move  a0, s0
    beqz  v0, sd_end
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, 7
    sb    v0, 0x1517(s0)
    lbu   v0, 0x18(sp)
    sw    zero, 0x136c(s0)          # como o Ryu: zera o contador do bloco e o de 236+K (+0x1364)
    sw    zero, 0x1364(s0)
    sb    v0, 0x1518(s0)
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

ASM_CODE = ASM_SDECIDE + ASM_GB_PAY + ASM_TRAIL + ASM_GB + ASM_THUNKS + ASM_CANNON + ASM_GATE


class SuperError(ValueError):
    pass


def pack_cannon_lines(recs):
    """Uma linha (alta) de 8 bytes: velocidade, vida, registro, flags (a forma de 0x801B2820 do alpha)."""
    return b"".join(struct.pack("<IHBB", CANNON_SPEED, CANNON_LIFE, r, CANNON_FLAGS) for r in recs)


def super_inputs(ryu_pac, sag_pac):
    """({"ANIM_GB": id servido da 0x30A}, [slot do registro 9]) calculados pelo mesmo codigo do
    conversor (ex2_anims.build_bank, ex2_hits.build_hits)."""
    import ex2_anims as A
    import ex2_formats as X
    import ex2_hits as H
    key = (0x16, 0x0C)
    mapping = A.MAPPINGS[key]
    _s0, _poses, redirects, info = A.build_bank(ryu_pac, sag_pac, mapping, A.SPLITS.get(key), A.EXTRA_ALIASES.get(key))
    _s6, _s7, hit = H.build_hits(ryu_pac, sag_pac, mapping, info, redirects)
    served = {int(k, 16): int(v, 16) for k, v in info["servido"].items()}
    anims = {a["id"]: a for a in X.decode_anims(sag_pac)}
    gb = 0x30A
    while anims[gb]["same"] is not None:
        gb = anims[gb]["same"]
    return {"ANIM_GB": served[gb]}, [hit["registros_cannon"][r] for r in H.CANNON_RECORDS]


class Recipe:
    """Palavras novas de um lado: bloco contiguo a partir de AREA (+0x49A00 no lado 2), trocas e guardas."""

    def __init__(self, side, special_ids, super_ids, recs):
        self.side = side
        self.d = SIDE_DELTA * side
        self.base = AREA + self.d
        self.special_ids = dict(special_ids)
        self.ids = dict(special_ids)
        self.ids.update(super_ids)
        self.recs = list(recs)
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
        s.update({k: self.base + v for k, v in OFF.items()})
        s["BALL_SLOT"] = self.sp.labels["ball_slot"]
        s.update({"GATE_OK": GATE_OK + self.d, "GATE_NO": GATE_NO + self.d})
        return s

    def _build(self):
        syms = self.syms()
        data = bytearray(DATA_BYTES)
        data[OFF["LINES_CANNON"]:OFF["LINES_CANNON"] + 8] = pack_cannon_lines(self.recs)
        data[OFF["CMD_236236K"]:OFF["CMD_236236K"] + 20] = struct.pack("<5I", *CMD_236236K)
        code_base = self.base + DATA_BYTES
        code, self.labels = asm(ASM_CODE, code_base, syms)
        self.words = list(struct.unpack(f"<{DATA_BYTES // 4}I", bytes(data))) + code
        self.end = self.base + 4 * len(self.words)
        order = list(ROUTINES) + ["__end"]
        self.labels["__end"] = self.end
        self.ranges = {n: (self.labels[n], self.labels[order[i + 1]]) for i, n in enumerate(ROUTINES)}
        d, L = self.d, self.labels
        # trocas: (endereco, palavra nova, palavra original); o despacho primeiro, a chamada da decisao dos especiais por ultimo
        self.patches = [(DISPATCH + d + 4 * st, L[name], DISPATCH_OLD[st] + d) for st, name in sorted(DISPATCH_NEW.items())]
        self.decide_call = self.sp.labels["decide"] + 4 * DECIDE_CALL_INDEX
        self.patches.append((self.decide_call, ES.j_word(L["sdecide"], link=True), ES.j_word(RYU_DECIDE + d, link=True)))
        # a regra da dupla do Hadouken do Ryu: com o Tiger Cannon vivo o Tiger Shot sai (palavra relativa, igual nos dois lados)
        self.patches.append((GATE_SITE + d, ES.j_word(L["gate"]), GATE_OLD))
        self.guards = []                              # (endereco, palavra esperada); so leitura

    def routine_words(self, name):
        a, b = self.ranges[name]
        return self.words[(a - self.base) // 4:(b - self.base) // 4]

    def apply(self, mem):
        """Mesma ordem do plugin: bloco novo, depois as trocas (cada uma com guarda); a decisao vai por ultimo."""
        for addr, want in self.guards:
            if mem.r32(addr) != want:
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{want:08X}")
        for addr, new, old in self.patches:
            if mem.r32(addr) not in (old, new):
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{old:08X}")
        for k, w in enumerate(self.words):
            mem.w32(self.base + 4 * k, w)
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
    return SP.routine_problems(rec, name, local={rec.labels[x] for x in LOCAL_JAL} | {rec.sp.labels["ball_slot"]},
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
    for name in ROUTINES:
        if name not in rec.labels:
            out.append(f"rotulo {name} ausente")
            continue
        out += routine_problems(rec, name)
    prev = rec.base + DATA_BYTES
    for name in ROUTINES:
        a, b = rec.ranges[name]
        if a != prev or b < a:
            out.append(f"rotina {name} fora de ordem")
        prev = b
    if prev != rec.end:
        out.append("codigo nao fecha no fim do bloco")
    return out


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def check(files):
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    ryu, ryu2, exe_a, exe_e = files["ryu_ovl"], files["ryu_ovl2"], files["exe_a"], files["exe_e"]
    sag_ovl = files["sag_ovl"]
    sp_ids, sp_recs = SP.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = super_inputs(files["ryu_pac"], files["sag_pac"])
    need(super_ids == {"ANIM_GB": 0x340}, f"id da animacao do Guard Break: {super_ids}")
    need(recs == [101], f"registros do Cannon: {recs}")
    need(recs[0] > max(sp_recs) and recs[0] > max(TR.throw_inputs(files["ryu_pac"], files["sag_pac"])[1].values()),
         f"registros do Cannon devem vir depois dos dos arremessos e dos especiais: {recs}")
    need(sp_ids["ANIM_SHOT_HI"] == 0x345 and sp_ids["ANIM_SHOT_LO"] == 0x346, "animacoes do Tiger Shot mudaram")

    def ex2_words(start):
        o = start - EX2_OVL_BASE
        return [u32(sag_ovl, k) for k in range(o, EX2_ENDS[start] - EX2_OVL_BASE, 4)]

    # a tabela de comando 236236+K: a do Shinku-Hado do Ryu (as sequencias) com a mascara de chutes do EX2
    ex2_tab = [u32(sag_ovl, EX2_CMD_236236K - EX2_OVL_BASE + 4 * k) for k in range(5)]
    ryu_tab = [u32(ryu, RYU_CMD_SHINKU - OVL_BASE[0] + 4 * k) for k in range(5)]
    need(ex2_tab[1:4] == list(CMD_236236K[1:4]) and ex2_tab[4] == CYCLONE_MASK, f"sequencia 236236+K diferente do EX2: {ex2_tab}")
    need(ryu_tab[:4] == list(CMD_236236K[:4]) and ryu_tab[4] == 0x980, f"tabela do Shinku-Hado do Ryu mudou: {ryu_tab}")
    need(CMD_236236K[4] == 0, "o bloco 236236+K deve ficar desligado (mascara 0) no marco 1")
    ex2_p = [u32(sag_ovl, EX2_CMD_236236P - EX2_OVL_BASE + 4 * k) for k in range(5)]
    need(ex2_p[1:4] == ex2_tab[1:4] and ex2_p[4] == 0x980 and ex2_tab[0] == ex2_p[0], "tabelas 236236+P/+K do EX2 nao batem")
    # constantes das rotinas do EX2 que a traducao mantem
    keep = {EX2_GB: (0x1B, 0x14, 0x800, 0x80, 0xFF, -0x19, -5, 3, 0x30A, 0xC),
            EX2_CANNON: (5, 6, 7, 0xC, 4, 0x800, 0xFF, -0x19, -5, 3, 0xE, 8, 0x21)}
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
        wa = [u32(exe_a, a - 0x80101000 + 0x800 + 4 * k) for k in range(na)]
        we = [u32(exe_e, e - 0x80130000 + 0x800 + 4 * k) for k in range(ne)]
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
    # o alpha: o rastro e o esqueleto, as particulas e o flash que o Ryu usa
    need(exe_a[TRAIL_TABLE - 0x80101000 + 0x800 + TRAIL_ID] == FOOT_BONE, "BYTE[0x801B2394 + 10] nao e o osso 18")
    need(FOOT_OFFSET == 0xF7C, "deslocamento do osso 18")
    trail_alpha = TR.exe_function(exe_a, 0x80101000, 0x80140CEC, 0x40)
    need(u32(ryu, 0x80045AB8 - OVL_BASE[0]) & 0xFFFF == 0x73C and u32(ryu, 0x80045AC0 - OVL_BASE[0]) & 0xFFFF == PARTICLE_ID,
         "o GB do Ryu nao cria as particulas no osso 7 com o id 0x1C")
    need(u32(ryu, 0x80045ADC - OVL_BASE[0]) & 0xFFFF == 0xCE, "o GB do Ryu nao debita 50 (+0xCE)")
    need(u32(ryu, 0x80046494 - OVL_BASE[0]) & 0xFFFF == 8 and u32(ryu, 0x800464A0 - OVL_BASE[0]) & 0xFFFF == 7,
         "o Shinku-Hado do Ryu nao cria o efeito tipo 8 com o osso 7")
    # estados: o 7 nunca e gravado por nenhum bloco do Ryu (so existe na tabela de despacho)
    for side in (0, 1):
        d = SIDE_DELTA * side
        o = ryu2 if side else ryu
        disp = [u32(o, DISPATCH - OVL_BASE[0] + 4 * k) for k in range(16)]
        for st, old in DISPATCH_OLD.items():
            need(disp[st] == old + d, f"lado {side + 1}: despacho [{st}] = 0x{disp[st]:08X}")
        need(disp[7] == disp[6], f"lado {side + 1}: o estado 7 do Ryu repete o 6")
        base = RYU_DECIDE + d - OVL_BASE[side]
        # o unico `ori/addiu reg,zero,7` da decisao do Ryu e a prioridade (5o argumento, `sw rt,0x10(sp)`) do bloco 214214+K no ar
        sevens = [RYU_DECIDE + d + 4 * k for k in range(0xA00 // 4)
                  if u32(o, base + 4 * k) >> 26 in (9, 13) and (u32(o, base + 4 * k) >> 21) & 31 == 0
                  and u32(o, base + 4 * k) & 0xFFFF == 7]
        for a in sevens:
            nxt = [u32(o, a - OVL_BASE[side] + 4 * j) for j in range(1, 4)]
            need(any(w >> 26 == 0x2B and (w >> 21) & 31 == 29 and w & 0xFFFF == 0x10 for w in nxt),
                 f"lado {side + 1}: 0x{a:08X} carrega 7 sem ser a prioridade (o estado 7 pode ser gravado)")
        need(len(sevens) == 1, f"lado {side + 1}: cargas de 7 na decisao do Ryu: {[hex(a) for a in sevens]}")
    # ninguem do executavel nem do overlay do Ryu aponta para a area nova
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
        rec = Recipe(side, sp_ids, super_ids, recs)
        d = rec.d
        tag = f"lado {side + 1}"
        for p in static_problems(rec):
            need(False, f"{tag}: {p}")
        need(rec.base >= rec.sp.end, f"{tag}: bloco dos supers sobrepoe o dos especiais (fim 0x{rec.sp.end:08X})")
        need(rec.end <= PAC_BASE[side], f"{tag}: area passa do PAC (fim 0x{rec.end:08X})")
        need(u32(ryu, 0x80045A14 - OVL_BASE[0]) == 0x27BDFFE8 and u32(ryu, 0x80046394 - OVL_BASE[0]) == 0x27BDFFE0,
             "os handlers do Guard Break e do Shinku-Hado do Ryu mudaram")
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
        for addr, new, old in rec.patches:
            need(mem.r32(addr) == old, f"{tag}: palavra 0x{addr:08X}: 0x{mem.r32(addr):08X} != 0x{old:08X}")
        span = PAC_BASE[side] - OVL_BASE[side]
        before = bytes(mem.read(OVL_BASE[side], span))
        rec.apply(mem)
        once = bytes(mem.read(OVL_BASE[side], span))
        rec.apply(mem)
        need(once == bytes(mem.read(OVL_BASE[side], span)), f"{tag}: aplicacao nao idempotente")
        changed = {OVL_BASE[side] + i for i in range(len(before)) if before[i] != once[i]}
        allowed = set(range(rec.base, rec.end)) | {a + k for a, _n, _o in rec.patches for k in range(4)}
        need(changed <= allowed, f"{tag}: bytes alterados fora da area e das trocas")
        gate_off = GATE_SITE - OVL_BASE[0]            # a unica palavra da decisao do Ryu que muda (e a do `j gate`)
        diff_dec = [4 * k for k in range(0x400)
                    if once[RYU_DECIDE - OVL_BASE[0] + 4 * k:RYU_DECIDE - OVL_BASE[0] + 4 * k + 4]
                    != before[RYU_DECIDE - OVL_BASE[0] + 4 * k:RYU_DECIDE - OVL_BASE[0] + 4 * k + 4]]
        need(diff_dec == [gate_off - (RYU_DECIDE - OVL_BASE[0])], f"{tag}: a decisao do Ryu mudou alem do gate: {diff_dec}")
        need(u32(once, gate_off) == ES.j_word(rec.labels["gate"]) and u32(before, gate_off) == GATE_OLD,
             f"{tag}: a palavra do gate")
        need(u32(ryu, gate_off + 4) == 0x2605135C and u32(ryu, gate_off + 8) == 0x0C05784B and u32(ryu, gate_off - 4) == 0x30420080
             and u32(ryu, GATE_NO - OVL_BASE[0]) == 0x3C068004,
             f"{tag}: o contexto do gate no Ryu mudou (atraso addiu a1, jal 0x8015E12C, andi 0x80, lui a2)")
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
def emit_header(files):
    sp_ids, _sp_recs = SP.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = super_inputs(files["ryu_pac"], files["sag_pac"])
    out = ["/* Gerado por tools/sagat_super_recipe.py: nao editar. */",
           "/* Receita do Guard Break e do Tiger Cannon do Sagat: palavras novas, trocas e guardas. Sem bytes do jogo. */",
           "#ifndef SAGAT_SUPER_RECIPE_H", "#define SAGAT_SUPER_RECIPE_H", "", "#include <stdint.h>", "",
           "/* Ids servidos para a animacao 0x30A do EX2 (Guard Break) e, de novo, para as 0x317 e 0x31A (as do Cannon: as do",
           "   Tiger Shot), e slot do registro 9 do EX2 (a bola do Cannon): o plugin so aplica se o PAC convertido",
           "   deu os mesmos valores (Ex2Pac.super_anim, special_anim[0..1] e super_rec). */",
           f"static const uint16_t su_expect_anim[1] = {{0x{super_ids['ANIM_GB']:X}u}};",
           f"static const uint16_t su_expect_shot_anim[2] = {{0x{sp_ids['ANIM_SHOT_HI']:X}u, 0x{sp_ids['ANIM_SHOT_LO']:X}u}};",
           "static const uint8_t su_expect_rec[1] = {" + ", ".join(f"{r}u" for r in recs) + "};", "",
           "typedef struct { uint32_t addr, value, old; } SuPatch;", ""]
    for side in (0, 1):
        rec = Recipe(side, sp_ids, super_ids, recs)
        out.append(f"/* Lado {side + 1}: bloco novo em 0x{rec.base:08X} ({len(rec.words)} palavras, ate 0x{rec.end:08X}; "
                   f"sdecide 0x{rec.labels['sdecide']:08X}). */")
        out.append(f"#define SU_BLOCK_BASE_SIDE{side + 1} 0x{rec.base:08X}u")
        out.append(f"static const uint32_t su_block_side{side + 1}[{len(rec.words)}] = {{")
        for i in range(0, len(rec.words), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.words[i:i + 6]) + ",")
        out.append("};")
        out.append("/* Trocas, na ordem de gravacao: o despacho e, por ultimo, a chamada da decisao dos especiais. */")
        out.append(f"static const SuPatch su_patches_side{side + 1}[{len(rec.patches)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{n:08X}u, 0x{o:08X}u}}," for a, n, o in rec.patches]
        out += ["};", ""]
    out += ["#endif", ""]
    return "\n".join(out)


def listing(files):
    sp_ids, _ = SP.special_inputs(files["ryu_pac"], files["sag_pac"])
    super_ids, recs = super_inputs(files["ryu_pac"], files["sag_pac"])
    print("ids:", {k: hex(v) for k, v in super_ids.items()}, "registro do Cannon (EX2 9 -> slot):", recs)
    for side in (0, 1):
        rec = Recipe(side, sp_ids, super_ids, recs)
        print(f"lado {side + 1}: bloco 0x{rec.base:08X}..0x{rec.end:08X} ({rec.end - rec.base:#x} bytes de "
              f"{PAC_BASE[side] - rec.base:#x})")
        for name in ROUTINES:
            a, b = rec.ranges[name]
            print(f"   {name:9s} 0x{a:08X} ({(b - a) // 4} palavras)")
        for a, n, o in rec.patches:
            print(f"   troca 0x{a:08X}: 0x{o:08X} -> 0x{n:08X}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "sagat_super_recipe.h"))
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
