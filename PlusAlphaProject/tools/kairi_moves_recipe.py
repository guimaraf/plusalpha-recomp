#!/usr/bin/env python3
"""Receita dos golpes do Kairi do EX2 Plus (id 00) no slot do Kairi do EX Plus Alpha (id 00, segurando Select).

E o mesmo lutador nos dois jogos, mas quase todas as rotinas mudaram. As do overlay dele no EX2 (OVL/PL00_1.OVL: normais, decisao
dos comandos, Guard Break, especiais, supers, nivel 3, teleporte, arremessos e magias) sao traduzidas palavra por palavra por
ex2_translate.py, com o motor comum de ex2_moves_recipe.py e o tradutor de ex2_patch.py, que entende os objetos.

Onde fica (lado 1; o lado 2 soma 0x49A00): na folga entre o overlay do Kairi do alpha e o PAC (0x8004A000..0x8004E700) e no lugar
das rotinas, tabelas e magias dele que estas substituem. A vitoria continua a do alpha.

    python kairi_moves_recipe.py check            confere contra os discos
    python kairi_moves_recipe.py header [saida]   gera kairi_moves_recipe.h
    python kairi_moves_recipe.py list             posicao e tamanho de cada rotina
"""
import math
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import ex2_moves_recipe as M  # noqa: E402
import ex2_patch as P  # noqa: E402
import ex2_translate as T  # noqa: E402
from ex2_moves_recipe import ASM_COMMON, C, EX2_BASE, EXE, SP, X, RecipeError, u32  # noqa: E402,F401

NAME, PREFIX = "kairi", "km"
TITLE = "Golpes do Kairi do EX2: rotinas e tabelas novas do overlay do Kairi, so no lado dele."
HEADER_PATH = TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "kairi" / "kairi_moves_recipe.h"
EX2_ID, SLOT = 0x00, 0x00
VOICE_AREA = 0x8004E700                    # ate o PAC (0x8004E800): as linhas de voz (kairi_voice.c)
# 0x800498DC a 0x800498F4 e a tabela da vitoria do alpha, que fica; 0x80043060 a 0x8004334C, as tabelas dos golpes que saem
REGIONS = ((0x8004A000, VOICE_AREA), (0x80044458, 0x80047420), (0x80048190, 0x800498DC), (0x80043060, 0x8004334C), (0x800498F4, 0x8004992C),
           (0x80047618, 0x80047970))       # efeitos dos golpes antigos: so as rotinas substituidas os chamavam. Quase tudo livre
EYE_AREA, EYE_BYTES = 0x80047970, 0x500       # no fim deles: pacotes das faiscas do olho (kairi_hands.c)
HANDS_AREA, HANDS_BYTES = 0x80047E70, 0x320   # depois: pacotes das chamas das maos (kairi_hands.c)

ENTRIES = 0x80043000                       # normais, decisao, especiais, arremessos
ENTRIES_OLD = (0x80044458, 0x800448D8, 0x80044F50, 0x800466C0)
MOTION, MOTION_EX2 = 0x800443F0, 0x8002DE28 - 4
ANIM_MAP = False
TABLE_LOCALS = {}
TRANSLATOR = P.Translator
# campos do lutador: contadores de comando que no alpha caem em campos de outra coisa vao para campos livres
READER_D, READER_13, READER_E = 0x1478, 0x147C, 0x1480     # ponteiros dos leitores de comando que o alpha nao tem
AURA_RADIUS = 0x10A8                         # u16 livre no objeto, depois da area de desenho da aura
CLUT_ROW, CLUT_X = 96, 832                   # as 32 paletas das magias, na folha de efeitos dele (kairi_model.c): uma por linha
EXTRA_FIELDS = {**M.EXTRA_FIELDS, 0x15D4: 0x1364, 0x16FC: 0x1368, 0x1700: 0x136C, 0x1704: 0x1360, 0x1708: 0x1470, 0x170C: 0x1468,
                0x1710: 0x146C, 0x171C: 0x1484, 0x15EC: 0x1354, 0x15F4: 0x135C, 0x76: 0x74, 0x77: 0x75,
                # estes tres cairiam em +0x1330..+0x1338, no osso 22: com a camera baixa o jogo desenha os corpos outra vez (0x8010C3F8), le
                # +0x1334 como malha e grava poligonos por cima da BIOS (congelamentos do usuario em 2026-12-29 e 2026-12-31)
                0x15C8: 0x1358, 0x15CC: 0x1464, 0x15D0: 0x148C}
GLOBALS = {**M.GLOBALS, **P.GLOBALS}
CALLS = {**P.CALLS, **M.CALLS, 0x801AC0C8: "perm", 0x801A4EF4: "F_MATCH", 0x801A4E88: "three", 0x80144548: "F_SLOT",
         0x8019AED4: "F_BALL", 0x801A4D14: "F_MASH", 0x8014402C: "F_RAND", 0x801ABF00: "F_CHAIN",
         0x80032BA0: "effect", 0x8002F8F8: "dive", 0x8002F9EC: "mouryo", 0x801AC9B4: "F_BEHIND", 0x801AB340: "F_FX", 0x801A7D8C: 0x8015A1D0,
         0x80032C20: T.ZERO, 0x801442C0: T.ZERO, 0x801AB560: None, 0x80152E70: None, 0x801530B8: None, 0x80130D30: None}   # telas e cameras do EX2
CALLS = {k: P.EXE.get(v, v) if isinstance(v, str) and v not in M.EXE else v for k, v in CALLS.items()}
U, _O = T.Unit, {4: "O"}
UNITS = (
    U("normals", 0x8002DF40, 0x8002E15C), U("n_common", 0x8002E15C, 0x8002E1D4), U("n_lp", 0x8002E1D4, 0x8002E240),
    U("n_clp", 0x8002E240, 0x8002E2AC), U("n_clk", 0x8002E2AC, 0x8002E304), U("n_ryobu", 0x8002E304, 0x8002E42C),
    U("n_dive", 0x8002E42C, 0x8002E73C), U("decide_ex2", 0x8002E73C, 0x8002F1E0), U("specials", 0x8002F1E0, 0x8002F21C),
    U("shinki", 0x8002F21C, 0x8002F4BC), U("maryu", 0x8002F4BC, 0x8002F7BC), U("guard_break", 0x8002F7BC, 0x8002F8F8),
    U("dive", 0x8002F8F8, 0x8002F9EC), U("mouryo", 0x8002F9EC, 0x80030344), U("shinki_kai", 0x80030344, 0x80030608),
    U("sairou", 0x80030608, 0x80030A60), U("kyouja", 0x80030A60, 0x80030DDC), U("garyu", 0x80030DDC, 0x800310B0),
    U("shouki", 0x800310B0, 0x800315AC), U("maku", 0x800315AC, 0x8003190C), U("s11", 0x8003190C, 0x80031958),
    U("throws", 0x80031958, 0x80031994), U("throw_p", 0x80031994, 0x80031DF8), U("throw_k", 0x80031DF8, 0x8003222C),
    U("throw_kyouja", 0x8003222C, 0x80032604), U("throw_4", 0x80032604, 0x800328E4),
    # objeto das magias (0x1D no chao, 0x1E no ar) e o do nivel 3 (0x1F)
    U("ball", 0x8003715C, 0x80037390, _O), U("ball_start", 0x80037390, 0x80037584, _O), U("ball_fly", 0x80037584, 0x80037B00, _O),
    U("ball_touch", 0x80037B00, 0x80037BDC, _O), U("ball_fade", 0x80037BDC, 0x80037CB0, {**_O, 9: "R"}), U("ball_over", 0x80037CB0, 0x80037CB8, _O),
    U("ball_make", 0x80037CB8, 0x80037EF8, {4: "O", 5: "R"}), U("ball_sphere", 0x80037EF8, 0x80038738, {4: "O", 5: "R"}),
    U("trail", 0x80036348, 0x8003715C, {4: "O", 5: "R"}),
    U("aura", 0x80038738, 0x80038860, _O), U("aura_start", 0x80038860, 0x80038A84, _O), U("aura_fly", 0x80038A84, 0x800390B0, _O),
    U("aura_touch", 0x800390B0, 0x800391A8, _O), U("aura_blow", 0x800391A8, 0x800391CC, _O), U("aura_end", 0x800391CC, 0x80039204, _O),
    U("aura_over", 0x80039204, 0x8003920C, _O), U("aura_draw", 0x8003920C, 0x80039A90, _O),
)
# objetos: chamadas entre as rotinas, a rotacao e a escala; o alpha nao tem os efeitos de luz 0x2C, 0x45 e 0x72 (0x801442C0)
# a fala 0x12 da aura toca em laco: o objeto guarda a voz da SPU (voice_next) e a desliga no fim (SsUtKeyOffV, 0x801A34E8)
CALLS.update({u.start: u.name for u in UNITS if u.start >= 0x80036348})
CALLS.update({0x80037CB8: "make_in", 0x801C8A58: 0x8019E1B0, 0x801C8448: 0x8019D610, 0x801B6444: "voice_next", 0x801B6424: 0x801A34E8})
GLOBALS.update({0x801E5F18 + k: 0x801D19A8 + k for k in range(0, 0x7C, 4)})
GLOBALS.update({0x801EECA8: 0x801DF158})
# balao (arremesso de soco): quando comeca o chute que joga longe, o golpe encurta para 1 o tempo da camera (+2 do bloco dela) e ela volta,
# como o do Kairi do alpha em 0x80046984. Sem isso ela so voltava no fim do tempo da tabela (retorno do usuario, 2026-12-29)
GLOBALS.update({0x801E6540: 0x801D3520, 0x801E6542: 0x801D3522, 0x801F4F03: 0x801E9603})
TABLES = {
    0x8002C070: (0xEC, "data", None), 0x8002C15C: (0xD0, "cmd", None), 0x8002C22C: (0x54, "code", None),
    0x8002C280: (0x2C, "anim", None), 0x8002C2AC: (0xFC, "data", None), 0x8002C3A8: (0x30, "data", None),
    0x8002C3D8: (0x30, "code", None), 0x8002C408: (0x10, "code", None), 0x8002C418: (0x8C, "data", None),
    0x8003B838: (0x54, "code", "n_dive"), 0x8003B890: (0x14, "code", "maryu"), 0x8003B8A8: (0x1C, "code", "mouryo"),
    0x8003B8C8: (0x2C, "code", "sairou"), 0x8003B8F8: (0x18, "code", "garyu"), 0x8003B910: (0x14, "code", "shouki"),
    0x8003B928: (0x14, "code", "throw_k"), 0x8003B940: (0x14, "code", "throw_4"),
    0x8003B954: (0x20, "code", "ball"), 0x8003B974: (0x20, "code", "aura"), 0x8002DE9C: (0xA4, "data", None),
}
# parametros das magias (EXE do EX2, 0x801D4C70): {velocidade (u32), duracao, registro | raio << 8}; 0 a 3 as bolas, 4 e 5 a aura
TABS = {"BALL_PARAM": (0xC00, 0, 8, 0x2000, 0x1800, 0, 8, 0x2000, 0x2400, 0, 8, 0x2000, 0xE00, 0, 0x80, 0x6001,
                       0x480, 0, 0xC, 0x2006, 0x480, 0, 0xC, 0x200D)}
# a tela do Kyouja-Renbu (as rotinas 0x3F e 0x42 do overlay do EX2, refeitas em `screen_in`): 512x240, fundo preto e seis kanjis de
# 32x32 da folha dele em volta do centro. Cada linha: seno e cosseno do angulo (Q12), u | v << 8 na folha do alpha
KANJI = ((2048, 0xC0, 0x40), (1408, 0xE0, 0x40), (640, 0x80, 0x60), (0, 0xA0, 0x60), (3456, 0xC0, 0x60), (2688, 0xE0, 0x60))
TABS["KANJI"] = tuple(w for a, u, v in KANJI for w in (
    round(4096 * math.sin(a * math.pi / 2048)) & 0xFFFF, round(4096 * math.cos(a * math.pi / 2048)) & 0xFFFF, u | v << 8, 0))
KYOUJA_FRAMES = 0x4E                         # valor de +0x139C no quadro 0 da tela: dai para baixo ate 0
COMMANDS, HIT_RECORDS = (), tuple(range(0x14))
NEW_READERS = {0x8002C18C: READER_13, 0x8002C194: READER_E, **{a: READER_D for a in (0x8002C19C, 0x8002C1B0, 0x8002C1D4, 0x8002C1E8)}}


def COMMAND_TYPES(side):
    """Os comandos dos tipos que o alpha nao tem passam a cair no ponteiro do leitor, guardado num campo do lutador."""
    return {a: P.reader_kind(field, side) for a, field in NEW_READERS.items()}


_ARGS = {4: "F", 5: "P", 6: "P"}
EXE_UNITS = (U("reader_d", P.READER.start, P.READER.end, _ARGS), U("reader_13", 0x801A6160, 0x801A61F8, _ARGS), U("reader_e", 0x801A6058, 0x801A6160, _ARGS),
             U("match_new", 0x801A68A8, 0x801A68D8, _ARGS), U("match_held", 0x801A6418, 0x801A6448, _ARGS))
EXE_CALLS = {**P.READER_CALLS, 0x801A5E84: "reader_d", 0x801A6160: "reader_13", 0x801A6058: "reader_e", 0x801A68A8: "match_new", 0x801A6418: "match_held"}
SUPER_STEP, SUPER_LIMIT_HIT = 16, 0x1C       # a folga dos supers do Blanka: tempo entre direcoes e janela do normal que acertou
# (o tipo do comando muda na tabela, entao o leitor do 0x0D cai sempre no tempo comum: sao os 9 que valem, nao os 0xB)
EXE_OVERRIDES = {a: (0x24020009, 0x24020000 | SUPER_STEP, "tempo do tipo 0x0D") for a in P.READER_TIME}
ASM_CONSTS = {**M.gb_ball(15, 0x00), **{k: v for k, v in P.EXE.items() if k not in M.EXE}, "READER_D": READER_D, "READER_13": READER_13, "READER_E": READER_E, "AURA_RADIUS": AURA_RADIUS,
              "SUPER_LIMIT_HIT": SUPER_LIMIT_HIT, "F_DARK_ON": 0x8010EF64, "F_DARK_OFF": 0x8010EFE0, "KYOUJA_FRAMES": KYOUJA_FRAMES,
              "KANJI_CLUT": (CLUT_ROW + 17) << 6 | CLUT_X >> 4}
ASM = ASM_COMMON + """
decide:
    lui   v0, %hi(reader_d)
    addiu v0, v0, %lo(reader_d)
    sw    v0, READER_D(a0)
    lui   v0, %hi(reader_13)
    addiu v0, v0, %lo(reader_13)
    sw    v0, READER_13(a0)
    lui   v0, %hi(reader_e)
    addiu v0, v0, %lo(reader_e)
    j     decide_ex2
    sw    v0, READER_E(a0)
special_in:                         # como ndispatch: a escala de tempo em 100 no comeco de cada golpe
    lui   t2, %hi(specials)
    j     in_go
    addiu t2, t2, %lo(specials)
throw_in:
    lui   t2, %hi(throws)
    addiu t2, t2, %lo(throws)
in_go:
    lbu   v0, 5(a0)
    addiu v1, zero, 100
    bnez  v0, in_run
    addiu v0, zero, 1
    sh    v1, 0x1474(a0)
    sb    zero, 0x1476(a0)
    sb    v0, 0x1477(a0)
in_run:
    jr    t2
    nop
voice_next:                         # a voz da SPU que F_VOICE vai usar para o lado a0: 4 a 7 no lado 1, 8 a 11 no 2
    lui   v1, 0x801c
    addu  v1, v1, a0
    lbu   v1, 0x5a8(v1)
    sll   a0, a0, 2
    addiu v1, v1, 1
    andi  v1, v1, 3
    addu  v0, v1, a0
    jr    ra
    addiu v0, v0, 4
perm:                               # o EX2 pede 0x11 nos supers, que o alpha recusa a partir de especial (modo 0x13): la o limite e 0xF
    ori   v0, zero, 0x11
    bne   a1, v0, pe_go
    lbu   v1, 0x1512(a0)
    ori   v0, zero, 0x13
    bne   v1, v0, pe_hit
    lw    v0, 0x68(a0)
    b     pe_go
    ori   a1, zero, 0xf
pe_hit:                             # normal que ja acertou (o adversario ainda sente o golpe): janela maior
    lbu   v0, 0x1512(v0)
    ori   v1, zero, 0x1c
    bne   v0, v1, pe_go
    nop
    ori   a1, zero, SUPER_LIMIT_HIT
pe_go:
    j     F_PERM
    nop
ball_in:                            # magias (tipos 0 no chao e 2 no ar): os parametros sao os do EX2
    lui   v0, %hi(BALL_PARAM)
    addiu v0, v0, %lo(BALL_PARAM)
    lbu   v1, 0x10bf(a0)
    lui   t0, %hi(ball)
    addiu t0, t0, %lo(ball)
ob_go:
    sll   v1, v1, 3
    addu  v0, v0, v1
    lbu   v1, 4(a0)
    sw    v0, 0x10b8(a0)
    bnez  v1, ob_run
    nop
    sb    zero, 3(a0)
ob_run:
    jr    t0
    nop
aura_in:                            # aura do nivel 3 (tipo 4): o raio passa de 255, que e o maximo do campo do alpha
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    sw    a0, 0x10(sp)
    lui   v0, %hi(BALL_PARAM)
    addiu v0, v0, %lo(BALL_PARAM)
    addiu v0, v0, 0x20
    lbu   v1, 0x10bf(a0)
    lui   t0, %hi(aura)
    addiu t0, t0, %lo(aura)
    jal   ob_go
    nop
    lw    a0, 0x10(sp)
    lw    ra, 0x14(sp)
    addiu sp, sp, 0x18
    lhu   v0, AURA_RADIUS(a0)
    ori   v1, zero, 0xff
    sltu  t0, v1, v0
    beqz  t0, au_set
    nop
    addu  v0, v1, zero
au_set:
    jr    ra
    sb    v0, 0x10c0(a0)
make_in:                            # a textura da esfera (pagina comum no EX2) mora na folha de efeitos dele, em (224, 0)
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    sw    a0, 0x10(sp)
    jal   ball_make
    sw    a1, 0xc(sp)
    lw    a0, 0x10(sp)
    lw    a1, 0xc(sp)
    lbu   v0, 0x70(a0)
    ori   t0, zero, 0x60
    andi  v0, v0, 1
    sll   v0, v0, 15
    addiu v0, v0, -0x3f60           # u + 0xA0, v - 0x40 (+ 0x80 no lado 2)
mk_poly:
    ori   t1, zero, 4
mk_corner:
    lhu   v1, 0x18(a1)
    addiu t1, t1, -1
    addu  v1, v1, v0
    sh    v1, 0x18(a1)
    bnez  t1, mk_corner
    addiu a1, a1, 8
    addiu t0, t0, -1
    bnez  t0, mk_poly
    addiu a1, a1, 8
    lw    ra, 0x14(sp)
    addiu sp, sp, 0x18
    jr    ra
    nop
screen_in:                          # objeto do lutador (0x514 bytes, todo quadro; +0x10 = lutador): a tela preta com kanjis do Kyouja-Renbu
    lw    a1, 0x10(a0)
    ori   v1, zero, 0x19            # arremesso 2 em curso, segundo passo: os golpes no escuro
    lbu   v0, 0x1512(a1)
    nop
    bne   v0, v1, ks_off
    lbu   v0, 0x1517(a1)
    ori   v1, zero, 2
    bne   v0, v1, ks_off
    lbu   v0, 5(a1)
    ori   v1, zero, 1
    bne   v0, v1, ks_off
    lbu   v0, 8(a0)
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    bnez  v0, ks_draw
    sw    a0, 0x10(sp)
    jal   F_DARK_ON                 # a do Akuma: esconde o cenario e os dois lutadores
    sb    v1, 8(a0)
ks_draw:
    lw    a0, 0x10(sp)
    lui   t0, 0x801f
    lw    a1, 0x10(a0)
    ori   v0, zero, KYOUJA_FRAMES
    lw    v1, 0x139c(a1)
    addiu t5, a0, 0x20              # t5 = pacotes: 6 x 0x28 para cada um dos dois quadros de video
    subu  t9, v0, v1                # t9 = quadro da tela
    ori   v0, zero, 0x36
    bne   t9, v0, ks_back           # um quadro vermelho, como no EX2
    addu  v1, zero, zero
    ori   v1, zero, 0xf0
ks_back:
    sb    v1, -0x183(t0)            # cor de fundo dos dois quadros de video
    sb    zero, -0x182(t0)
    sb    zero, -0x181(t0)
    sb    v1, 0xf55(t0)
    sb    zero, 0xf56(t0)
    sb    zero, 0xf57(t0)
    addiu a3, t9, -0x31             # a partir do quadro 0x31 os kanjis se afastam
    bgtz  a3, ks_far
    lui   v0, 0x801d
    addu  a3, zero, zero
ks_far:
    addiu a3, a3, 0x48              # a3 = raio vertical, a2 = horizontal (1,6 vez)
    ori   v1, zero, 0x199a
    mult  a3, v1
    lw    v1, 0x7974(v0)            # quadro de video
    lbu   t7, 0x70(a1)
    beqz  v1, ks_side
    mflo  a2
    addiu t5, t5, 0xf0
ks_side:
    sra   a2, a2, 12
    andi  t7, t7, 1
    sll   t8, t7, 15                # t8 = v da folha do lado
    sll   t7, t7, 13
    addiu t7, t7, KANJI_CLUT        # t7 = paleta do lado
    lui   t4, %hi(KANJI)
    addiu t4, t4, %lo(KANJI)
    ori   t6, zero, 8               # t6 = quadro em que o kanji aparece: 8, 12, ... 28
ks_kanji:
    slt   v0, t9, t6
    bnez  v0, ks_end
    ori   v1, zero, 0xff            # v1 = brilho: 0xFF, cai para 0x30 e depois para 0
    addu  t0, t6, zero
ks_glow:
    slti  v0, t0, 0x31
    beqz  v0, ks_fade
    addiu t0, t0, 1
    ori   v0, zero, 0x30
    subu  v0, v0, v1
    b     ks_step
    sra   v0, v0, 2
ks_fade:
    negu  v0, v1
    sra   v0, v0, 4
ks_step:
    addu  v1, v1, v0
    slt   v0, t9, t0
    beqz  v0, ks_glow
    slti  v0, v1, 4
    bnez  v0, ks_next
    lui   v0, 0x2e00                # quadrado com textura, aditivo
    or    v0, v0, v1
    sll   v1, v1, 8
    or    v0, v0, v1
    sll   v1, v1, 8
    or    v0, v0, v1
    sw    v0, 4(t5)
    lui   v0, 0x900
    sw    v0, 0(t5)
    lh    v0, 0(t4)
    lh    v1, 2(t4)
    mult  v0, a2
    mflo  v0
    sra   v0, v0, 12
    addiu v0, v0, 0xcd              # centro (0x100, 0x78), meio kanji de 0x33 x 0x20
    mult  v1, a3
    sh    v0, 8(t5)
    sh    v0, 0x18(t5)
    addiu v0, v0, 0x66
    mflo  v1
    sra   v1, v1, 12
    addiu v1, v1, 0x58
    sh    v0, 0x10(t5)
    sh    v0, 0x20(t5)
    sh    v1, 0xa(t5)
    sh    v1, 0x12(t5)
    addiu v1, v1, 0x40
    sh    v1, 0x1a(t5)
    sh    v1, 0x22(t5)
    lhu   v0, 4(t4)
    ori   v1, zero, 0x2d            # pagina (832, 0), aditiva
    addu  v0, v0, t8
    sh    v0, 0xc(t5)
    sh    t7, 0xe(t5)
    addiu v0, v0, 0x1f
    sh    v0, 0x14(t5)
    sh    v1, 0x16(t5)
    addiu v0, v0, 0x1f00
    sh    v0, 0x24(t5)
    addiu v0, v0, -0x1f
    sh    v0, 0x1c(t5)
    lui   a0, 0x801d
    lw    a0, 0x78f8(a0)
    addu  a1, t5, zero
    jal   ADDPRIM
    addiu a0, a0, 0x80
ks_next:
    addiu t6, t6, 4
    addiu t5, t5, 0x28
    slti  v0, t6, 0x20
    bnez  v0, ks_kanji
    addiu t4, t4, 8
ks_end:
    lw    ra, 0x14(sp)
    addiu sp, sp, 0x18
    jr    ra
    nop
ks_off:
    lbu   v0, 8(a0)
    nop
    beqz  v0, ks_ret
    nop
    j     F_DARK_OFF                # devolve o cenario, a cor de fundo e os lutadores
    sb    zero, 8(a0)
ks_ret:
    jr    ra
    nop
three:                              # os tres botoes de a1 apertados em ate tres leituras, ou seguros
    lui   v0, 0x801d                # como no EX2 (0x801A4E88): o computador nao precisa deles; fora da luta, nunca
    lhu   v1, 0x70(a0)
    lbu   v0, 0x39b9(v0)
    andi  v1, v1, 2
    bnez  v1, th_yes
    addiu v0, v0, -4
    sltiu v0, v0, 3
    beqz  v0, th_no
    lhu   v0, 0x1500(a0)
    lhu   v1, 0x1502(a0)
    lhu   t0, 0x1504(a0)
    and   t1, v0, a1
    beq   t1, a1, th_yes
    xor   v0, v0, v1
    xor   v1, v1, t0
    or    v0, v0, v1
    and   v0, v0, a1
    xor   v0, v0, a1
    jr    ra
    sltiu v0, v0, 1
th_yes:
    jr    ra
    ori   v0, zero, 1
th_no:
    jr    ra
    addu  v0, zero, zero
"""
OVERRIDES = {
    0x8002EBA0: (0x960217E6, 0x00001021, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002EF00: (0x960217E6, 0x00001021, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002F054: (0x960217E6, 0x00001021, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002FD04: (0x960217E6, 0x00001021, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002FF50: (0x960217E6, 0x00001021, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x800301C8: (0x960217E6, 0x00001021, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002EBD4: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002EF34: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002F08C: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002FD3C: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x8002FF88: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x80030200: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x800312B0: (0x9043EAB0, 0x00001821, "combo Excel ou modo de partida, que so o EX2 tem"),
    0x80031844: (0x90427992, 0x00001021, "camera"),
    0x8002EBE8: (0x24847FB8, 0, "tabela de treino do EX2"),
    0x8002EF48: (0x24847FB8, 0, "tabela de treino do EX2"),
    0x8002F0A0: (0x24847FB8, 0, "tabela de treino do EX2"),
    0x8002FD50: (0x24847FB8, 0, "tabela de treino do EX2"),
    0x8002FF9C: (0x24847FB8, 0, "tabela de treino do EX2"),
    0x80030214: (0x24847FB8, 0, "tabela de treino do EX2"),
    0x800310CC: (0xA043EC74, 0, "fundo do EX2"),
    0x8003178C: (0xA0627992, 0, "camera"),
    0x800323C8: (0xA6430002, 0, "camera"),
    0x80032544: (0xA46200AA, 0, "objeto do EX2"),
    0x80032550: (0xA46200AE, 0, "objeto do EX2"),
    0x8003255C: (0xA46200B2, 0, "objeto do EX2"),
    # Kyouja-Renbu: a tela preta e o sumico dos dois lutadores ficam com `screen_in`, que usa as rotinas do Shungoku-Satsu do alpha
    # (retorno do usuario, 2026-12-29). O golpe em si nao mexe neles, e o campo do fundo do EX2 (0x801E6698) nao existe aqui.
    0x800322D8: (0x34420001, 0x34420000, "nao esconde o Kairi"), 0x800322EC: (0x34420001, 0x34420000, "nao esconde o adversario"),
    **{a: (0xA4620028, 0, "fundo do EX2") for a in (0x800322CC, 0x800323F4, 0x800325A4)},
    0x80032238: (0x3C02801E, 0x3C02801D, "camera do alpha"), 0x80032258: (0x24526540, 0x24523520, "camera do alpha"),
    **{a: (0x3C030020, 0x24030000, "barra livre do EX2: no alpha o bit 0x200000 de +0x70 e parte do registro do golpe (+0x72)")
       for a in (0x8002E804, 0x8002E8A0, 0x8002E960, 0x8002ED80, 0x8002EE1C, 0x8002F178)},
    **{a: (0x8E021718, 0x00001021, "o nivel 3 so uma vez por round, como no EX2: aqui a barra ja limita") for a in (0x8002E75C, 0x8002E870)},
    0x800312D0: (0xAE021718, 0, "o nivel 3 so uma vez por round, como no EX2: aqui a barra ja limita"),
}


def _clut(row):
    return (CLUT_ROW + row) << 6 | CLUT_X >> 4


def _off(note, *pairs):
    return {a: (old, 0, note) for a, old in pairs}


OVERRIDES.update({
    # com a barra cheia o EX2 troca o som dos normais pelo 0x2A dele, que no alpha e a agua do cenario do D. Dark: fica o som comum
    # (retorno e escolha do usuario, 2027-01-02)
    0x8002E0D0: (0x2405002A, 0x2405000A, "som dos normais com a barra cheia"),
    0x8002F3F0: (0x2406001D, 0x24060000, "tipo do objeto"), 0x80030494: (0x2406001E, 0x24060002, "tipo do objeto"),
    0x800312F4: (0x2406001F, 0x24060004, "tipo do objeto"), 0x80037F48: (0x2402001D, 0x24020000, "tipo do objeto"),
    0x80037B98: (0x3C030001, 0x24030000, "marca de 32 bits que o alpha nao tem"),
    # os efeitos de luz que o alpha nao tem: os campos deles
    **_off("efeito do EX2",
         (0x800378D8, 0xA48200AA), (0x800378E4, 0xA48200B2), (0x800378F0, 0xA48200AE), (0x80037904, 0xA88B00A3), (0x80037908, 0xB88B00A0),
         (0x8003790C, 0xA88800A7), (0x80037910, 0xB88800A4), (0x80037950, 0xA48200AA), (0x80037970, 0xA48200B2), (0x80037980, 0xA48200AE),
         (0x80037994, 0xA88B00A3), (0x80037998, 0xB88B00A0), (0x8003799C, 0xA88800A7), (0x800379A0, 0xB88800A4), (0x80038D2C, 0x8E0300B8),
         (0x80038D3C, 0x8E0200B8), (0x80038E88, 0xA60300AA), (0x80038EA8, 0xA60300B2), (0x80038EB4, 0xA60200AE), (0x80038EC8, 0xAA0B00A3),
         (0x80038ECC, 0xBA0B00A0), (0x80038ED0, 0xAA0800A7), (0x80038ED4, 0xBA0800A4)),
    # a segunda esfera de acerto da aura: o objeto do alpha so tem uma, que ja passa por todas as posicoes
    **_off("segunda esfera", (0x80038FB8, 0xA62200C6), (0x80038FDC, 0xA62200CA), (0x80038FEC, 0xA62300CC), (0x80038FF8, 0xA62400C8)),
    # o raio da aura num campo de 16 bits
    **{a: (old, old & 0xFFFF0000 | AURA_RADIUS, "raio da aura") for a, old in (
         (0x800388E4, 0xA64400C2), (0x80038CE8, 0xA62000C2), (0x80038DFC, 0x962200C2), (0x80038E0C, 0xA62200C2), (0x80038E28, 0x962300C2),
         (0x80038E3C, 0xA62200C2), (0x80038EFC, 0x962300C2), (0x80038F80, 0x962300C2), (0x80038FD8, 0x962300C2), (0x80038FFC, 0x962200C2),
         (0x8003900C, 0xA62200C2), (0x80039034, 0x962200C2), (0x80039070, 0x962200C2), (0x800392D8, 0x952200C2), (0x80039694, 0x952200C2))},
    # aura contra magia: as vagas de bola do outro lado, 0x801DF158 + 0x2188 * lado
    0x800390C8: (0x8C830070, 0x8C830070, "campo de objeto"),
    0x800390D4: (0x00031100, 0x00031823, "negu v1, v1"), 0x800390D8: (0x00431021, 0x30632188, "andi v1, v1, 0x2188"),
    **_off("conta do lado, refeita", (0x800390DC, 0x000210C0), (0x800390E0, 0x00431023), (0x800390E4, 0x00021080), (0x800390E8, 0x00431023), (0x800390EC, 0x00021900)),
    0x80039120: (0x24020007, 0x24020006, "a magia apagada: o estado 7 do EX2 nao existe nas do alpha, em que o 6 a libera"),
    0x80039100: (0x24A210D8, 0x24A210C4, "vaga de bola"), 0x80039110: (0x948200C4, 0x908210C1, "marcas do objeto"),
    # textura: folha de efeitos dele, (832, 0) no lado 1 e (832, 128) no 2, com as paletas nela
    0x800374BC: (0x24420080, 0x24420000, "v da folha"), 0x800374D0: (0x00021180, 0x000211C0, "v = lado * 128"),
    0x800374D4: (0x24420200, 0xA6420008, "sh v0, 8(s2)"), 0x800374D8: (0x304203FF, 0x2402002D, "pagina (832, 0), aditiva"),
    **_off("pagina", (0x800374DC, 0x00021182), (0x800374E0, 0x34420020)),
    0x800374F4: (0x00021040, 0x00021340, "paleta"), 0x800374F8: (0x244201F3, 0x24420000 | _clut(1), "paleta"),
    **_off("paleta", (0x800374FC, 0x00021180), (0x80037500, 0x34420011)),
    0x80037CD8: (0x2416003C, 0x2416002D, "pagina (832, 0), aditiva"),
    0x80038568: (0x00063040, 0x00063340, "paleta"), 0x8003856C: (0x24C601F3, 0x24C60000 | _clut(2), "paleta"),
    **_off("paleta", (0x80038570, 0x00063180), (0x8003859C, 0x24840120), (0x800385A4, 0x3084003F)),
    0x800385A0: (0x00042103, 0x00042080, "paleta"), 0x800385A8: (0x00C43025, 0x00C43021, "paleta"),
    0x8003894C: (0x00021180, 0x000279C0, "sll t7, v0, 7"), 0x80038950: (0x24420200, 0x2402002D, "pagina (832, 0), aditiva"),
    **_off("pagina", (0x80038954, 0x304203FF), (0x80038958, 0x00021182), (0x8003895C, 0x34420020)),
    0x800389BC: (0x2483FF80, 0x008F1821, "addu v1, a0, t7"), 0x800389C0: (0x2484FF8F, 0x2464000F, "v de baixo"),
    0x8003929C: (0x00021040, 0x000211C0, "paleta"), 0x800392A0: (0x244201F4, 0x24630002, "paleta"), 0x800392A4: (0x00021180, 0x30630007, "paleta"),
    0x800392A8: (0x24630002, 0x00431021, "paleta"), 0x800392AC: (0x30630007, 0x00021180, "paleta"),
    0x800392B0: (0x34630010, 0x24420000 | _clut(16), "paleta"), 0x800392B4: (0x00431025, 0, "paleta"),
    # profundidade: indice = z / 4 no EX2 e z / 8 no alpha
    0x80036718: (0x00021083, 0x000210C3, "profundidade"), 0x80036724: (0x2C42054F, 0x2C4203CF, "profundidade"),
    0x800384FC: (0x00023083, 0x000230C3, "profundidade"), 0x80038500: (0x28C20580, 0x28C20400, "profundidade"),
    0x800399E4: (0x00029103, 0x00029143, "profundidade"), 0x800399E8: (0x2A420580, 0x2A420400, "profundidade"),
})
DEFINES = [f"#define KM_VOICE_AREA 0x{VOICE_AREA:08X}u",
           f"#define KM_HANDS_AREA 0x{HANDS_AREA:08X}u   /* pacotes das chamas das maos (kairi_hands.c) */",
           f"#define KM_HANDS_BYTES 0x{HANDS_BYTES:X}u",
           f"#define KM_EYE_AREA 0x{EYE_AREA:08X}u     /* pacotes das faiscas do olho (kairi_hands.c) */",
           f"#define KM_EYE_BYTES 0x{EYE_BYTES:X}u"]


def symbols(d):
    return {"decide_ex2": "decide_ex2", "SPECIALS": 0x80043318 + d, "THROWS": 0x8004333C + d}     # os dois ultimos: despacho comum, sem uso aqui


OBJECT, OBJECT_OLD = 0x80043028, 0x80048190  # objeto do lutador no alpha (0x80167F10): o dele desenha a tela do Kyouja-Renbu

# Resistencia (pedido do usuario, 2026-12-29): a vida inicial e igual para todos, e o que faz o Akuma aguentar menos e a tabela que
# alivia o dano sofrido (entrada +0x34 do overlay, lida em 0x8015C548: dano -= dano * tab[+0x150F] / 32). O Kairi X2 usa a do Akuma
# (PL10_1.OVL, 0x80044A10), como a Evil Sakura. No EX2 a dele e a comum, igual a do Ryu.
DEFENSE = 0x8004441C
DEFENSE_OLD = bytes((0, 1, 2, 3, 4, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9, 10, 10, 10, 11, 11, 11, 12, 12, 13))
DEFENSE_NEW = bytes((0, 0, 0, 0, 0, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 10))


def patches(where, labels):
    balls = [(0x8004303C + 4 * k, new, old) for k, (new, old) in enumerate(
        ((labels["ball_in"], 0x80048464), (2, 2), (labels["ball_in"], 0x80048E48), (4, 0xFFFFFFFF), (labels["aura_in"], 0xFFFFFFFF)))]
    defense = [(DEFENSE + k, u32(DEFENSE_NEW, k), u32(DEFENSE_OLD, k)) for k in range(0, 32, 4)]
    return [(OBJECT, labels["screen_in"], OBJECT_OLD)] + defense + balls + [(ENTRIES + 4 * k, a, ENTRIES_OLD[k]) for k, a in ((0, labels["ndispatch"]), (2, labels["special_in"]), (3, labels["throw_in"]), (1, labels["decide"]))]


S = sys.modules[__name__]

if __name__ == "__main__":
    sys.exit(M.main(S))
