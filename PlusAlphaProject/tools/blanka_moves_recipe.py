#!/usr/bin/env python3
"""Receita dos golpes do Blanka (EX2 Plus, id 10) no slot do C. Jack do EX Plus Alpha.

As rotinas do overlay dele no EX2 (OVL/PL10_1.OVL: normais, Guard Break, especiais, supers e arremessos) sao traduzidas
palavra por palavra por ex2_translate.py, com o motor comum de ex2_moves_recipe.py. Aqui fica o que e dele: as rotinas, as
tabelas, a decisao dos comandos (de carregar, de socar e de tres chutes) e as trocas do que o alpha nao tem.

Onde fica (lado 1; o lado 2 soma 0x49A00): na folga entre o fim do overlay do C. Jack e o PAC (0x8004A000..0x8004E700) e nos
golpes do C. Jack, que ele nao alcanca (0x800444C0..0x80047808, e as tabelas deles, 0x80043060..0x80043428). As trocas que ligam tudo sao as quatro primeiras palavras da
tabela do overlay, gravadas por ultimo e com guarda; as tabelas de despacho dos especiais e dos arremessos sao as dele.

    python blanka_moves_recipe.py check            confere contra os discos
    python blanka_moves_recipe.py header [saida]   gera blanka_moves_recipe.h
    python blanka_moves_recipe.py list             posicao e tamanho de cada rotina
"""
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import ex2_moves_recipe as M  # noqa: E402
import ex2_translate as T  # noqa: E402
from ex2_moves_recipe import ASM_COMMON, C, EX2_BASE, EXE, SP, X, RecipeError, u32  # noqa: E402,F401

NAME, PREFIX = "blanka", "bm"
TITLE = "Golpes do Blanka: rotinas e tabelas novas do overlay do C. Jack, so no lado dele."
HEADER_PATH = TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "blanka" / "blanka_moves_recipe.h"
EX2_ID, SLOT = 0x10, 0x08
VOICE_AREA = 0x8004E700                    # ate o PAC (0x8004E800): as linhas de voz (blanka_voice.c)
WAVES_AREA, WAVES_BYTES = 0x80044A00, 0x2E00   # pacotes dos efeitos (blanka_effects.c), nos especiais do C. Jack
SHOCK_AREA, SHOCK_BYTES = 0x80047A80, 0x900    # paletas da vitima do choque (idem), nos objetos do C. Jack, desligados abaixo
# a segunda faixa sao as tabelas de golpes do C. Jack, lidas so pelas rotinas que a terceira e os pacotes cobrem
# a quarta e codigo dos objetos do C. Jack, desligados (OBJECTS) e que mais ninguem chama
REGIONS = ((0x8004A000, VOICE_AREA), (0x80043060, 0x80043428), (0x800444C0, WAVES_AREA), (0x80048380, 0x80048B80))

# --- Overlay do C. Jack: o que a receita troca -------------------------------------------------------------------------
ENTRIES = 0x80043000                       # normais, decisao, especiais, arremessos
ENTRIES_OLD = (0x800444C0, 0x80044978, 0x80044FC4, 0x80046C28)
OBJECTS, OBJECTS_OLD = 0x80043028, (0x80047A80, 0x80049550)  # corrente do C. Jack: com zero o jogo nem a cria (0x80167F10)
MOTION, MOTION_EX2 = 0x80044474, 0x8002D958

ANIM_MAP = True
# Super Electricity: rearma o acerto; arremesso 1 (chute, que o EX2 nega a ele): a mordida, com a troca de lados (ver o ASM)
TABLE_LOCALS = {0x8002C510: {14: "super_tick"}, 0x8002C54C: {1: "kick_bite"}}
EXTRA_FIELDS = {**M.EXTRA_FIELDS, 0x76: 0x74, 0x77: 0x75}     # +0x76/+0x77: o acerto em curso (indice e tabela)
GLOBALS = {**M.GLOBALS, 0x801D4EA4: 0x801B2AF4}              # tabelas de reacao, [+0x77] -> {.., +1 = golpe que empurra}
CALLS = {
    **M.CALLS,
    0x8013DC14: "setanim", 0x8013DC48: "setanim2", 0x8013DC94: "anim", 0x8013DEC8: "animat",      # ids do EX2 -> servidos
    0x800315AC: "spin_start", 0x80031600: "spin_step", 0x80031674: "rebound_start", 0x80032728: "effect",
    0x8002FE3C: None,                        # poeira do Ground Shave (efeito 0x1B do EX2)
    0x8019B7B4: "light",                     # clarao branco no osso 3
    0x80187008: None, 0x80187064: None,      # raios entre os ossos: blanka_effects.c
    0x801AB560: None,                        # troca de textura durante a eletricidade
    0x80144548: T.ZERO, 0x8019AED4: None,    # pos-imagem: sem vaga, o codigo dele pula o resto
    0x801669A4: None,                        # vazia no EX2
    0x80140B34: "F_HANDS", 0x801A81A8: "F_PIVOT", 0x801A829C: "F_SPIN", 0x801AC9B4: "F_BEHIND", 0x8014402C: "F_RAND",
    0x801A4D14: "F_MASH",
}
U = T.Unit
UNITS = (
    U("normals", 0x8002DA24, 0x8002DBB4), U("normal_common", 0x8002DBB4, 0x8002DC2C), U("normal_river", 0x8002DC2C, 0x8002DCEC),
    U("normal_clp", 0x8002DCEC, 0x8002DDFC), U("normal_ahp", 0x8002DDFC, 0x8002DF54), U("normal_hp", 0x8002DF54, 0x8002E074),
    U("normal_ap", 0x8002E074, 0x8002E0EC), U("normal_clk", 0x8002E0EC, 0x8002E144), U("normal_rush", 0x8002E144, 0x8002E1A8),
    U("guard_break", 0x8002EC60, 0x8002EDBC), U("rolling", 0x8002EDBC, 0x8002F104), U("electricity", 0x8002F104, 0x8002F494),
    U("back_step", 0x8002F494, 0x8002FA20), U("vertical", 0x8002FA20, 0x8002FE3C), U("ground_shave", 0x8002FF00, 0x800307BC),
    U("hurricane", 0x800307BC, 0x80030D14), U("jungle_beat", 0x80030D14, 0x80031028), U("surprise_fwd", 0x80031028, 0x80031170),
    U("surprise_back", 0x80031170, 0x800312C0), U("jungle_end", 0x800312C0, 0x800315AC), U("spin_start", 0x800315AC, 0x80031600),
    U("spin_step", 0x80031600, 0x80031674), U("rebound_start", 0x80031674, 0x80031750, {4: "F"}),
    U("rebound", 0x80031750, 0x80031824), U("super_elec", 0x80031824, 0x80031BF8),
    U("throw_bite", 0x80031C34, 0x80032154), U("throw_jungle", 0x80032154, 0x800325D0),
)
SPECIAL_TABLE, THROW_TABLE = 0x8002C510, 0x8002C54C
# endereco: (bytes, tipo, dona da tabela de saltos)
TABLES = {
    0x8002C070: (0x284, "data", None),                      # velocidades e tempos de todos os golpes
    0x8002C384: (0x50, "code", None), 0x8002C3D4: (0x28, "anim", None), 0x8002C3FC: (0x50, "data", None),
    0x8002C44C: (0xB8, "data", None),                       # roteiros de velocidade
    0x8002C504: (0x0C, "chain", None),
    SPECIAL_TABLE: (0x3C, "code", None), THROW_TABLE: (0x0C, "code", None), 0x8002C558: (0x08, "data", None),
    0x80034FE8: (0x18, "code", "ground_shave"), 0x80035000: (0x20, "code", "hurricane"),
    0x80035020: (0x14, "code", "jungle_end"), 0x80035038: (0x14, "code", "throw_bite"),
}
HIT_RECORDS = (0, 1, 2)                                     # +0x74 do EX2 nos arremessos: mordida, soltura, Jungle Beat

# --- Comandos (EX2 0x8002E1A8), na ordem dele ------------------------------------------------------------------------------
# estado, contador, tabela, limite da permissao, barra exigida, ganho de barra, bits, estado que a permissao recusa: um golpe
# nao sai dele mesmo, menos os dois supers em que o EX2 pergunta por outro (o Jungle Beat, pela saida dele, o estado 12)
SUPER_LIMIT, SUPER_FROM_SPECIAL = 0x11, 0xF                 # ver hayate_moves_recipe.py: o alpha recusa 0x11 a partir do modo 0x13
SUPER_LIMIT_HIT = 0x1C                                      # normal que ja acertou: o super ainda cancela a recuperacao
B_AIR, B_3K, B_MIRROR, B_BACK, B_REBOUND, B_ELEC, B_PRESS, B_EASY = 1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80
# Folga dos supers (B_EASY), que o EX2 nao tem: na mao do usuario os de uma barra nao saiam (2026-12-25). Quadros para a
# proxima direcao e para o botao (o motor da 10), para o botao do golpe aereo (da para comecar o comando no chao e pular),
# quanto tempo vale um botao apertado antes da ultima direcao, e um super de chao pedido no ar, na volta de um especial que
# acertou (sai ao pousar); carga de 30, a do super do Guile, no lugar de 49.
SUPER_STEP, SUPER_JUMP, SUPER_EARLY, SUPER_LAND, SUPER_CHARGE = 16, 26, 8, 48, 0x1E
SHAVE_CTR, JUNGLE_CTR = 0x1354, 0x134C
S_ELEC, S_REBOUND = 2, 13
REBOUND_FROM = T.field(0x163C)                              # golpe que bateu e voltou
ELEC_NEXT = T.field(0x16F4)                                 # forca pedida durante a Electricity (-1 = nenhuma)
BACK_PUNCH = T.field(0x16FC)                                # soco durante o Back Step
ELEC_HELD = T.field(0x16F8)                                 # quem foi acertado por ultimo
SUPER_HITS = 0x1478                                         # u16 livre no lutador: acertos da Super Electricity em curso
COMMANDS = (
    (14, 0x1340, "TAB_236236K", SUPER_LIMIT, 150, 0, B_3K | B_EASY, 6),
    (10, 0x1344, "TAB_KKK", 6, 0, 0, B_BACK, 10),
    (9, 0x1348, "TAB_KKK", 6, 0, 0, 0, 9),
    (8, JUNGLE_CTR, "TAB_BFBFK", SUPER_LIMIT, 50, 0, B_EASY, 12),
    (7, 0x1350, "TAB_236236P", SUPER_LIMIT, 50, 0, B_MIRROR | B_AIR | B_EASY, 7),
    (5, SHAVE_CTR, "TAB_BFBFP", SUPER_LIMIT, 50, 0, B_REBOUND | B_EASY, 5),
    (1, 0x1358, "TAB_BFP", 6, 0, 3, 0, 1),
    (4, 0x135C, "TAB_DUK", 6, 0, 4, 0, 4),
    (3, 0x1360, "TAB_BFK", 6, 0, 0, B_PRESS, 3),
    (2, 0x1364, "TAB_MASH", 6, 0, 3, B_ELEC, 2),
    (0, 0x1368, "TAB_PK", 3, 50, 0, 0, 0),
)
P, K = 0x0980, 0x0640
# tabelas do combinador 0x8015830C: {tipo, n, passos, botoes, tempo de carga}; 2000 frente, 4000 baixo, 8000 tras, 1000 cima
TABS = {
    # o EX2 (tipo 13) ja aceita o botao antes da ultima direcao: o tipo 0 sem ela faz o mesmo
    "TAB_236236K": (0, 5, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, K), "TAB_236236P": (0, 5, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, P),
    "TAB_KKK": (1, 0, K, 0),
    "TAB_BFBFK": (3, 4, 0x8000, 0x2000, 0x8000, 0x2000, K, SUPER_CHARGE),
    "TAB_BFBFP": (3, 4, 0x8000, 0x2000, 0x8000, 0x2000, P, SUPER_CHARGE),
    "TAB_BFP": (10, 2, 0x8000, 0x2000, P, 0x28), "TAB_BFK": (10, 2, 0x8000, 0x2000, K, 0x31),
    "TAB_DUK": (3, 2, 0x4000, 0x1000, K, 0x31),
    "TAB_MASH": (5, 0, P, 0),
    "TAB_PK": (8, 3, 0x4000, 0x6000, 0x2000, P),
}

NOP, V0_ZERO, V0_ONE, V1_ZERO = 0, 0x00001021, 0x24020001, 0x00001821
OVERRIDES = {
    # Rolling: marca de dano aumentado do EX2 no bit 25 de +0x70, que no alpha cairia na pausa do acerto (+0x73)
    0x8002EEEC: (0x3C030200, 0x3C030000, "bit 25 de +0x70"), 0x8002F090: (0x3C03FDFF, 0x3C03FFFF, "bit 25 de +0x70"),
    # ganho de barra do Back Step: marca do combo Excel e modo de partida que so o EX2 tem
    0x8002F760: (0x960217E6, V0_ZERO, "sem combo Excel"), 0x8002F794: (0x9043EAB0, V1_ZERO, "modo de partida do EX2"),
    0x8002F7A8: (0x24847FB8, NOP, "tabela de treino do EX2"),
    # Super Electricity: cena de fundo e o objeto do raio grande
    0x8003183C: (0xA062EC74, NOP, "fundo do EX2"), 0x800319B4: (0x24A5ECA8, NOP, "objeto do EX2"),
    0x800319B8: (0x90C200BE, NOP, "objeto do EX2"),
    # cameras de arremesso do EX2: ficam as do alpha
    0x8003200C: (0x90424F03, V0_ONE, "camera"), 0x80032034: (0xA4626542, NOP, "camera"),
    0x80032540: (0x90424F03, V0_ONE, "camera"), 0x80032564: (0xA06264E0, NOP, "camera"), 0x80032568: (0x246364E0, NOP, "camera"),
    0x8003256C: (0xA0600001, NOP, "camera"), 0x80032580: (0xAC620060, NOP, "camera"),
    0x8003139C: (0x24447FD0, NOP, "camera"), 0x800313A0: (0x8C820070, NOP, "camera"), 0x800313AC: (0xAC820070, NOP, "camera"),
    0x800313C4: (0x8C8218EC, NOP, "camera"), 0x800313D0: (0x8C8218EC, NOP, "camera"), 0x800313DC: (0xAC8218EC, NOP, "camera"),
    # choque no Jungle Beat: contadores de brilho depois do fim da estrutura do alpha
    0x80032394: (0x92221802, NOP, "brilho"), 0x800323A4: (0xA2221802, NOP, "brilho"), 0x800323AC: (0x92021802, NOP, "brilho"),
    0x800323BC: (0xA2021802, NOP, "brilho"), 0x800323C8: (0xA21217FE, NOP, "brilho"), 0x8003244C: (0xA20217FE, NOP, "brilho"),
    0x800324B0: (0xA20017FE, NOP, "brilho"),
}

ASM_CONSTS = {**M.gb_ball(11, 0x01), "SUPER_LIMIT": SUPER_LIMIT, "SUPER_FROM_SPECIAL": SUPER_FROM_SPECIAL, "REBOUND_FROM": REBOUND_FROM,
              "ELEC_NEXT": ELEC_NEXT, "ELEC_HELD": ELEC_HELD, "BACK_PUNCH": BACK_PUNCH, "S_ELEC": S_ELEC, "SUPER_HITS": SUPER_HITS, "S_REBOUND": S_REBOUND,
              "SUPER_LIMIT_HIT": SUPER_LIMIT_HIT, "SUPER_STEP": SUPER_STEP, "SUPER_JUMP": SUPER_JUMP, "SUPER_EARLY": SUPER_EARLY, "SUPER_LAND": SUPER_LAND,
              "SHAVE_CTR": SHAVE_CTR, "JUNGLE_CTR": JUNGLE_CTR}
ASM = ASM_COMMON + """
setanim:                            # pedem a animacao pelo id do EX2 (a1); a tabela da o id servido no PAC (j, e nao beq: a cauda vira entrada nativa)
    lui   t0, %hi(F_SETANIM)
    j     an_map
    addiu t0, t0, %lo(F_SETANIM)
setanim2:
    lui   t0, %hi(F_SETANIM2)
    j     an_map
    addiu t0, t0, %lo(F_SETANIM2)
anim:
    lui   t0, %hi(F_ANIM)
    j     an_map
    addiu t0, t0, %lo(F_ANIM)
animat:
    lui   t0, %hi(F_ANIMAT)
    addiu t0, t0, %lo(F_ANIMAT)
an_map:
    addiu v0, a1, -0x300
    bltz  v0, an_go
    sll   v0, v0, 1
    lui   v1, %hi(ANIM_MAP)
    addiu v1, v1, %lo(ANIM_MAP)
    addu  v0, v0, v1
    lhu   a1, 0(v0)
an_go:
    jr    t0
    nop
light:                              # clarao (EX2 0x8019B7B4, cor 0x16 por 4): a cor 0xA por 8 do alpha tem o mesmo pico
    addiu a1, zero, 0xa
    j     F_LIGHT
    addiu a2, zero, 8
super_tick:                         # Super Electricity: um acerto novo a cada 4 quadros, do 6 ao 0x69, ate 25
    lbu   v0, 5(a0)
    addiu v1, zero, 2
    bnez  v0, su_step
    nop
    sh    zero, SUPER_HITS(a0)      # acertos deste golpe, para o dano (blanka_moves.c)
su_step:
    bne   v0, v1, su_go
    lhu   t0, SUPER_HITS(a0)
    lh    v0, 0x1da(a0)
    sltiu v1, t0, 25
    beqz  v1, su_go
    andi  v1, v0, 3
    addiu v0, v0, -6
    sltiu t1, v0, 0x64
    beqz  t1, su_go
    nop
    bnez  v1, su_hold
    addiu v1, zero, 0xff
    sb    v1, 0x1519(a0)
su_hold:                            # quem ja levou o choque fica preso no ar, ao alcance, ate os ultimos acertos
    beqz  t0, su_go
    sltiu v0, v0, 0x58
    beqz  v0, su_go
    lw    t0, 0x68(a0)
    addiu v1, zero, 3
    lbu   v0, 0x1513(t0)
    nop
    bne   v0, v1, su_go
    lh    v0, 0x16(t0)
    sw    zero, 0x28(t0)            # sem deriva para o lado
    sw    zero, 0x30(t0)
    slti  v0, v0, -0x120
    beqz  v0, su_go
    addiu v0, zero, -0x120
    sh    v0, 0x16(t0)
    sw    zero, 0x2c(t0)
su_go:
    j     super_elec
    nop
kick_bite:                          # arremesso de chute: a dupla da meia volta (16 quadros de 0x80) antes da primeira mordida
    lbu   v0, 5(a0)
    addiu v1, zero, 1
    bne   v0, v1, kb_go
    lhu   v0, 0x1da(a0)
    nop
    addiu v0, v0, -2
    sltiu v0, v0, 16
    beqz  v0, kb_go
    lw    t0, 0x68(a0)
    lw    t1, 0x10(a0)
    lw    t2, 0x10(t0)
    lw    t3, 0x18(a0)
    lw    t4, 0x18(t0)
    sra   t1, t1, 1
    sra   t2, t2, 1
    sra   t3, t3, 1
    sra   t4, t4, 1
    addu  t5, t1, t2                # meio da dupla
    addu  t6, t3, t4
    subu  t1, t1, t2                # dele ate o meio
    subu  t3, t3, t4
    sra   v0, t1, 6                 # x * cos(0x80): 4017/4096 = 1 - 1/64 - 1/256 + 1/4096
    subu  t2, t1, v0
    sra   v0, t1, 8
    subu  t2, t2, v0
    sra   v0, t1, 12
    addu  t2, t2, v0
    sra   v0, t3, 3                 # + z * sen(0x80): 799/4096 = 1/8 + 1/16 + 1/128 - 1/4096
    addu  t2, t2, v0
    sra   v0, t3, 4
    addu  t2, t2, v0
    sra   v0, t3, 7
    addu  t2, t2, v0
    sra   v0, t3, 12
    subu  t2, t2, v0
    sra   v0, t3, 6                 # z * cos - x * sen
    subu  t4, t3, v0
    sra   v0, t3, 8
    subu  t4, t4, v0
    sra   v0, t3, 12
    addu  t4, t4, v0
    sra   v0, t1, 3
    subu  t4, t4, v0
    sra   v0, t1, 4
    subu  t4, t4, v0
    sra   v0, t1, 7
    subu  t4, t4, v0
    sra   v0, t1, 12
    addu  t4, t4, v0
    addu  v0, t5, t2
    sw    v0, 0x10(a0)
    subu  v0, t5, t2
    sw    v0, 0x10(t0)
    addu  v0, t6, t4
    sw    v0, 0x18(a0)
    subu  v0, t6, t4
    sw    v0, 0x18(t0)
    lhu   v0, 0x4a(a0)
    lhu   v1, 0x4a(t0)
    addiu v0, v0, 0x80
    andi  v0, v0, 0xfff
    sh    v0, 0x4a(a0)
    sh    v0, 0x52(a0)
    addiu v1, v1, 0x80
    andi  v1, v1, 0xfff
    sh    v1, 0x4a(t0)
    sh    v1, 0x52(t0)
kb_go:
    j     throw_bite
    nop
decide:                             # entrada 1: comandos (EX2 0x8002E1A8)
    addiu sp, sp, -0x38
    sw    ra, 0x34(sp)
    sw    s0, 0x20(sp)
    sw    s1, 0x24(sp)
    sw    s2, 0x28(sp)
    sw    s3, 0x2c(sp)
    sw    s4, 0x30(sp)
    move  s0, a0
    lw    v0, 0x68(s0)              # quem acertou o adversario por ultimo
    move  s4, zero
    lw    v0, 0x6c(v0)
    nop
    beqz  v0, de_start
    nop
    sw    v0, ELEC_HELD(s0)
de_start:
    lhu   v0, 0x1506(s0)            # soco apertado: no pulo do Back Step, vira recuo (EX2 0x8002E9CC)
    addiu v1, zero, 0x80
    andi  v0, v0, 0x980
    beqz  v0, de_input
    nop
    sw    v1, BACK_PUNCH(s0)
de_input:
    lhu   s2, 0x1500(s0)            # entrada do quadro, para restaurar
    lui   s1, %hi(COMMAND_ROWS)
    addiu s1, s1, %lo(COMMAND_ROWS)
de_loop:
    lw    s3, 0(s1)                 # tabela do comando; 0 = fim
    nop
    beqz  s3, de_end
    lbu   t0, 0xa(s1)               # bits
    nop
    andi  v0, t0, 0x10              # daqui ate a Electricity a volta de um golpe conta como o golpe que bateu
    beqz  v0, de_unmask
    lbu   v1, 0x1517(s0)
    addiu v0, zero, S_REBOUND
    bne   v1, v0, de_unmask
    lbu   v0, REBOUND_FROM(s0)
    addiu s4, zero, 1
    sb    v0, 0x1517(s0)
de_unmask:
    andi  v0, t0, 0x20
    beqz  v0, de_mirror
    nop
    beqz  s4, de_mirror
    addiu v0, zero, S_REBOUND
    sb    v0, 0x1517(s0)
de_mirror:
    andi  v0, t0, 4
    beqz  v0, de_match
    lhu   v1, 0x70(s0)              # virado para o outro lado: esquerda e direita trocadas
    nop
    andi  v0, v1, 0x80
    srl   v0, v0, 5
    andi  v1, v1, 4
    beq   v0, v1, de_match
    andi  v0, s2, 0xa000
    beqz  v0, de_match
    xori  v0, s2, 0xa000
    sh    v0, 0x1500(s0)
de_match:
    lbu   v0, 4(s1)                 # estado
    lhu   a1, 6(s1)                 # contador
    move  a0, s0
    addu  a1, s0, a1
    lbu   v1, 0(a1)                 # passo em que o comando estava
    move  a2, s3
    sw    v0, 0x10(sp)
    sw    v1, 0x1c(sp)
    jal   F_MATCH
    addiu a3, sp, 0x18
    sh    s2, 0x1500(s0)
    lbu   t0, 0xa(s1)
    andi  v0, v0, 0xffff
    andi  v1, t0, 0x80              # supers: folga (SUPER_STEP e as outras)
    beqz  v1, de_matched
    lhu   t1, 6(s1)
    nop
    addu  t1, s0, t1                # contador: +0 passo, +1 quadros que faltam, +2 botao adiantado | quadros (6 bits)
    lhu   t4, 2(t1)
    bnez  v0, de_matched
    sh    zero, 2(t1)               # saiu: esquece o botao guardado (se nao, de_wait o regrava)
    lbu   t2, 0(t1)
    addiu v1, zero, 0xff
    beq   t2, v1, de_paused         # pronto, a espera do fim da pausa do acerto
    lw    t3, 0x1c(sp)
    lhu   v0, 0(s3)                 # 236236: segurar o primeiro "baixo" nao gasta o tempo (no motor o contador recomeca a
    lhu   v1, 2(s3)                 # cada 10 quadros, e o comando se perdia quando a diagonal vinha bem nesse quadro)
    bnez  v0, de_moved
    addiu v1, v1, -1
    bne   t2, v1, de_moved
    lhu   v1, 4(s3)
    andi  v0, s2, 0xf000
    beq   v0, v1, de_step
    addiu v1, zero, SUPER_STEP
de_moved:
    lhu   v1, 2(s3)                 # "tras" segurado depois de um especial de carga conta como passo do super; vencido o tempo,
    andi  v0, s2, 0x8000            # passa a valer como carga, e nao do zero
    beq   t3, v1, de_stepped
    nop
    beqz  t3, de_stepped
    nop
    bne   t2, v1, de_stepped
    addiu v1, zero, SUPER_STEP
    beqz  v0, de_stepped
    nop
    sb    v1, 1(t1)
de_stepped:
    sltu  v0, t2, t3
    beqz  v0, de_early              # nao andou neste quadro
    addiu v1, zero, SUPER_STEP
    bnez  t2, de_step
    andi  v0, t0, 1
    beqz  v0, de_step
    nop
    addiu v1, zero, SUPER_JUMP
de_step:
    sb    v1, 1(t1)
de_early:
    andi  v0, t4, 0x3f
    beqz  v0, de_press
    lhu   v1, 2(s3)                 # mascara de botoes da tabela
    addiu t4, t4, -1
de_press:
    nop
    sll   v1, v1, 1
    addu  v1, v1, s3
    lhu   v1, 4(v1)
    lhu   v0, 0x1506(s0)
    nop
    and   v0, v0, v1
    beqz  v0, de_ready
    addiu v1, zero, 1
    bne   t2, v1, de_ready          # apertou quando so faltava a ultima direcao: guarda
    andi  v1, t0, 2
    beqz  v1, de_guard
    andi  v1, s2, 0x640             # o nivel 3, so com os tres chutes
    xori  v1, v1, 0x640
    bnez  v1, de_ready
    nop
de_guard:
    ori   t4, v0, SUPER_EARLY
de_ready:
    bnez  t2, de_wait
    andi  v0, t4, 0x3f
    beqz  v0, de_wait               # a ultima direcao chegou com o botao ja apertado
    lbu   v1, 0x73(s0)
    lui   v0, 0x801d
    bnez  v1, de_pause
    lbu   v0, 0x39b9(v0)            # so com a luta valendo (4..6), como no combinador
    nop
    addiu v0, v0, -4
    sltiu v0, v0, 3
    beqz  v0, de_wait
    andi  v0, t4, 0xc00             # forca do botao (0x801582E4)
    bnez  v0, de_power
    move  v1, zero
    andi  v0, t4, 0x300
    bnez  v0, de_power
    addiu v1, zero, 1
    addiu v1, zero, 2
de_power:
    sb    v1, 0x18(sp)
    beq   zero, zero, de_matched
    addiu v0, zero, 1
de_paused:                          # os tres chutes do nivel 3 sao conferidos aqui: no fim da pausa ja nao sao novos
    nop
    beq   t3, v1, de_three
    andi  v0, s2, 0x640
    andi  t4, t4, 0xffc0
de_three:
    addiu v1, zero, 0x640
    bne   v0, v1, de_wait
    nop
    beq   zero, zero, de_wait
    ori   t4, t4, 1
de_pause:                           # na pausa do acerto: o combinador solta no fim dela
    addiu v1, zero, 0xff
    sb    v1, 0(t1)
de_wait:
    beq   zero, zero, de_next
    sh    t4, 2(t1)
de_matched:
    beqz  v0, de_next
    nop
    lbu   v0, 0x1513(s0)            # chao ou ar: depois do combinador, que tem de ver todos os quadros
    addiu v1, zero, 3
    xor   v0, v0, v1
    sltiu v0, v0, 1
    andi  v1, t0, 1
    bne   v0, v1, de_land
    lbu   v1, 4(s1)                 # Rolling e Back Step esperam enquanto ao super so falta o ultimo "frente"
    addiu v0, zero, 1
    beq   v1, v0, de_roll
    addiu t1, s0, SHAVE_CTR
    addiu v0, zero, 3
    bne   v1, v0, de_rolled
    addiu t1, s0, JUNGLE_CTR
de_roll:
    lbu   v0, 0(t1)
    addiu v1, zero, 1
    bne   v0, v1, de_rolled
    lbu   v0, 0x1515(s0)
    nop
    sltiu v0, v0, 50
    beqz  v0, de_next
    nop
de_rolled:
    andi  v0, t0, 8                 # Surprise Back: com tras apertado
    beqz  v0, de_elec
    andi  v0, s2, 0x8000
    beqz  v0, de_next
    nop
de_elec:
    andi  v0, t0, 0x40              # Back Step: so ao apertar o chute (o combinador do alpha tambem aceita ao soltar)
    beqz  v0, de_going
    lhu   v0, 0x1506(s0)
    nop
    andi  v0, v0, 0x640
    beqz  v0, de_next
    nop
de_going:
    andi  v0, t0, 0x20              # Electricity ja em curso: continua, com a forca do soco novo
    beqz  v0, de_cost
    lbu   v0, 0x1512(s0)
    addiu v1, zero, 0x13
    bne   v0, v1, de_cost
    lbu   v0, 0x1517(s0)
    addiu v1, zero, S_ELEC
    bne   v0, v1, de_cost
    lbu   v0, 0x18(sp)
    beq   zero, zero, de_end
    sw    v0, ELEC_NEXT(s0)
de_cost:
    lbu   v1, 8(s1)                 # barra exigida
    lbu   v0, 0x1515(s0)
    nop
    sltu  v0, v0, v1
    beqz  v0, de_bar
    lui   v0, 0x801d
    lhu   v0, 0x7894(v0)            # atalho de depuracao do jogo
    nop
    andi  v0, v0, 0x2000
    beqz  v0, de_next
    nop
de_bar:
    andi  v0, t0, 2
    beqz  v0, de_perm
    andi  v0, t4, 0x3f              # guardado: os tres chutes ja foram conferidos
    bnez  v0, de_perm
    nop
    lhu   v0, 0x1504(s0)            # tres chutes juntos (EX2 0x801A4E88)
    lhu   v1, 0x1502(s0)
    lhu   a0, 0x1500(s0)
    xor   v0, v0, v1
    xor   v1, v1, a0
    or    v0, v0, v1
    andi  v0, v0, 0x640
    xori  v0, v0, 0x640
    bnez  v0, de_next
    nop
de_perm:
    lbu   a1, 5(s1)                 # limite do cancelamento
    addiu v1, zero, SUPER_LIMIT
    bne   a1, v1, de_ask
    lbu   v0, 0x1512(s0)
    addiu v1, zero, 0x13
    beq   v0, v1, de_ask            # especial ou super em super: o limite que o alpha aceita
    addiu a1, zero, SUPER_FROM_SPECIAL
    lw    v0, 0x68(s0)              # normal que ja acertou (o adversario ainda sente o golpe): janela maior
    addiu a1, zero, SUPER_LIMIT
    lbu   v0, 0x1512(v0)
    addiu v1, zero, 0x1c
    bne   v0, v1, de_ask
    nop
    addiu a1, zero, SUPER_LIMIT_HIT
de_ask:
    lbu   a2, 0xb(s1)
    jal   F_PERM
    move  a0, s0
    beqz  v0, de_next
    lbu   v0, 4(s1)
    lbu   v1, 0x18(sp)
    sb    v0, 0x1517(s0)
    sb    v1, 0x1518(s0)
    lw    v1, 0x68(s0)              # sem ganho de barra nos modos em que o jogo nao a enche
    lbu   a0, 9(s1)
    lbu   v0, 0x1514(v1)
    addiu v1, zero, 0xff
    beq   v0, v1, de_mode
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    lbu   v1, 0x1515(s0)
    beqz  v0, de_mode
    addu  v0, v1, a0
    sltiu v1, v0, 0x97
    bnez  v1, de_gain
    nop
    addiu v0, zero, 0x96
de_gain:
    sb    v0, 0x1515(s0)
de_mode:
    move  a0, s0
    jal   F_SETMODE
    addiu a1, zero, 0x13
    beq   zero, zero, de_end
    nop
de_land:                            # super de chao pedido na volta de um especial: guardado ate pousar
    andi  v0, t0, 0x81
    addiu v1, zero, 0x80
    bne   v0, v1, de_next
    lbu   v0, 0x1512(s0)
    addiu v1, zero, 0x13
    bne   v0, v1, de_next
    lhu   v0, 0x70(s0)
    nop
    andi  v0, v0, 0x4000            # ainda nao acertou: nao guarda
    beqz  v0, de_next
    lhu   v0, 0x1506(s0)
    andi  v1, t4, 0x3f
    bnez  v1, de_keep
    andi  v0, v0, 0xfc0
    beqz  v0, de_next
    andi  v1, t0, 2
    beqz  v1, de_later
    andi  v1, s2, 0x640
    xori  v1, v1, 0x640
    bnez  v1, de_next
    nop
de_later:
    ori   t4, v0, SUPER_LAND
de_keep:
    addiu v1, zero, 2
    sb    v1, 1(t1)
    sh    t4, 2(t1)
de_next:
    beq   zero, zero, de_loop
    addiu s1, s1, 12
de_end:
    lw    ra, 0x34(sp)
    lw    s0, 0x20(sp)
    lw    s1, 0x24(sp)
    lw    s2, 0x28(sp)
    lw    s3, 0x2c(sp)
    lw    s4, 0x30(sp)
    jr    ra
    addiu sp, sp, 0x38
"""
DEFINES = [f"#define BM_SUPER_HITS 0x{SUPER_HITS:X}u   /* u16 no lutador: acertos da Super Electricity em curso */",
           f"#define BM_SHAVE_CTR 0x{SHAVE_CTR:X}u   /* contadores dos comandos (u8 passo) */",
           f"#define BM_JUNGLE_CTR 0x{JUNGLE_CTR:X}u", f"#define BM_SUPER_CTR 0x{COMMANDS[0][1]:X}u",
           f"#define BM_VOICE_AREA 0x{VOICE_AREA:08X}u",
           f"#define BM_WAVES_AREA 0x{WAVES_AREA:08X}u   /* pacotes dos efeitos (blanka_effects.c) */",
           f"#define BM_WAVES_BYTES 0x{WAVES_BYTES:X}u",
           f"#define BM_SHOCK_AREA 0x{SHOCK_AREA:08X}u   /* paletas da vitima do choque (idem) */",
           f"#define BM_SHOCK_BYTES 0x{SHOCK_BYTES:X}u"]


def symbols(d):
    """O despacho dos especiais e dos arremessos usa as tabelas dele, colocadas pela receita (nada do slot)."""
    return {"SPECIALS": f"tab_{SPECIAL_TABLE:08X}", "THROWS": f"tab_{THROW_TABLE:08X}"}


def patches(where, labels):
    """[(endereco no lado 1, palavra nova, palavra original no lado 1)]."""
    out = [(OBJECTS + 4 * k, 0, old) for k, old in enumerate(OBJECTS_OLD)]
    return out + [(ENTRIES + 4 * k, labels[n], ENTRIES_OLD[k])
                  for k, n in ((0, "ndispatch"), (2, "sdispatch"), (3, "tdispatch"), (1, "decide"))]


S = sys.modules[__name__]


def load_files():
    return M.load_files(S)


def served_sources(files):
    return M.served_sources(S, files)


def build(files):
    return M.build(S, files)


def check(files):
    return M.check(S, files)


def emit_header(files):
    return M.emit_header(S, files)


if __name__ == "__main__":
    sys.exit(M.main(S))
