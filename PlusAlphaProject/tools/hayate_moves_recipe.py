#!/usr/bin/env python3
"""Receita dos golpes do Hayate (EX2 Plus, id 1E) no slot da Hokuto do EX Plus Alpha.

As rotinas do overlay dele no EX2 (OVL/PL1E_1.OVL: normais, Guard Break, especiais, supers e arremessos) sao traduzidas
palavra por palavra por ex2_translate.py para o codigo do alpha; as tabelas vao junto. O que o alpha nao tem e escrito
aqui: a decisao dos comandos, a escala de tempo (+0x15C2 do EX2, percentual de velocidade de cada golpe) e os efeitos.

Onde fica (lado 1; o lado 2 soma 0x49A00): nos golpes especiais da Hokuto, que ele nao alcanca (0x80045644..0x8004778C),
na rotina do projetil dela (0x8004A6EC..0x8004BA44) e na folga entre os setores lidos do overlay e o PAC
(0x8004C000..0x8004E800). A troca que liga tudo e pequena: as entradas 0 a 3 da tabela do overlay e as tabelas de
despacho dos especiais e dos arremessos, gravadas por ultimo e com guarda.

Campos novos no lutador (livres: so os especiais da Hokuto usavam): +0x1474 escala de tempo, +0x1476 resto do
acumulador, +0x1477 passos deste quadro, +0x1478 dano do Orochi-Fujin em curso (teto em hayate_moves.c).

    python hayate_moves_recipe.py check            confere contra os discos
    python hayate_moves_recipe.py header [saida]   gera hayate_moves_recipe.h
    python hayate_moves_recipe.py list             posicao e tamanho de cada rotina
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import ex2_anims as A  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_hits as H  # noqa: E402
import ex2_to_alpha as C  # noqa: E402
import ex2_translate as T  # noqa: E402
import sagat_special_recipe as SP  # noqa: E402  (montador)

HEADER_PATH = TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "hayate" / "hayate_moves_recipe.h"
EX2_ID, SLOT = 0x1E, 0x01
OVL_BASE = (0x80043000, 0x8008CA00)
SIDE_DELTA = 0x49A00
EX2_BASE = 0x8002C000
WAVES_AREA, WAVES_BYTES = 0x8004AD00, 0xD00   # pacotes dos efeitos (hayate_effects.c), na rotina do projetil dela
REGIONS = ((0x8004C000, 0x8004E700), (0x80045644, 0x8004778C), (0x8004A6EC, WAVES_AREA))
VOICE_AREA = 0x8004E700                    # ate o PAC (0x8004E800): as linhas de voz (hayate_voice.c)

# --- Overlay da Hokuto: o que a receita troca -------------------------------------------------------------------------
ENTRIES = 0x80043000                       # normais, decisao, especiais, arremessos
ENTRIES_OLD = (0x80044884, 0x80044D98, 0x80045604, 0x8004798C)
SPECIALS = 0x8004345C                      # despacho por +0x1517 (14 estados)
SPECIALS_OLD = (0x80045644, 0x80045AE8, 0x80045D94, 0x800461D0, 0x80045644, 0x8004660C, 0x800467EC, 0x800467EC, 0x80046964)
THROWS = 0x80043494                        # despacho dos arremessos (4)
THROWS_OLD = (0x800479CC, 0x80047C60, 0x80047EE0, 0x80048064)
CMD = {"236P": 0x80043188, "421P": 0x80043194, "214214K": 0x800431C4, "214214P": 0x800431F4, "PK": 0x800431D8}

# --- Executavel do alpha ----------------------------------------------------------------------------------------------
EXE = {
    "F_SETANIM": 0x801154EC, "F_SETANIM2": 0x80115524, "F_ANIM": 0x80115574, "F_ANIMAT": 0x801157A4, "F_ADV": 0x8011618C,
    "F_POSTURE": 0x80159E44, "F_VEL": 0x80159E90, "F_ZERO": 0x80159F18, "F_INTEG": 0x80159F3C, "F_CLAMP": 0x8015A080,
    "F_SCRIPT": 0x8015A0E8, "F_TURN": 0x8015A180, "F_FACE": 0x8015A428, "F_POS": 0x8015AFEC, "F_DAMAGE": 0x8015C054,
    "F_FX": 0x8015CF38, "F_LAND": 0x8015D040, "F_CROUCH": 0x8015D238, "F_WALK": 0x8015D2BC, "F_JUMP": 0x8015D30C,
    "F_LAND2": 0x8015D368, "F_LANDED": 0x8015D3A8, "F_LANDBONE": 0x8015D3F0, "F_WRONGSIDE": 0x8015D474,
    "F_ATTACK": 0x8015D494, "F_CHAIN": 0x8015D584, "F_PERM": 0x8015D718, "F_NEAR": 0x8015DAB8, "F_REACH": 0x8015DE60,
    "F_SETMODE": 0x8015E12C, "F_RECOVER": 0x8015E188, "F_MATCH": 0x8015830C, "F_MASH": 0x80158194,
    "F_VOICE": 0x80168788, "F_SFX": 0x801690D4, "F_SHAKE": 0x8012C288, "F_SIN": 0x8019C0B8, "F_COS": 0x8019C184,
    "F_EFFECT": 0x80123BA8,
}
CALLS = {                                   # EX2 -> alpha
    0x8013DC14: "F_SETANIM", 0x8013DC48: "F_SETANIM2", 0x8013DC94: "F_ANIM", 0x8013DEC8: "F_ANIMAT",
    0x8013ECEC: "adv", 0x801A78B0: "integ", 0x801A7B18: "script",               # com a escala de tempo
    0x801A76B4: "F_POSTURE", 0x801A776C: "F_VEL", 0x801A788C: "F_ZERO", 0x801A7AB0: "F_CLAMP", 0x801A7C64: "F_TURN",
    0x801A80CC: "F_FACE", 0x801A8CF4: "F_POS", 0x801AB434: "F_LAND", 0x801ABB60: "F_CROUCH", 0x801ABC0C: "F_WALK",
    0x801ABC5C: "F_JUMP", 0x801ABCB4: "F_LAND2", 0x801ABCF0: "F_LANDED", 0x801ABD30: "F_LANDBONE",
    0x801ABDB8: "F_WRONGSIDE", 0x801ABDD8: "F_ATTACK", 0x801ABF00: "F_CHAIN", 0x801AC5B4: "F_NEAR",
    0x801ACA50: "F_REACH", 0x801AD180: "F_SETMODE", 0x801AD1D4: "F_RECOVER", 0x801B6488: "F_VOICE",
    0x801B6B04: "sfx", 0x80152C84: "F_SHAKE", 0x801C7298: "F_SIN", 0x801C7368: "F_COS",
    0x801A9ED4: "damage", 0x801AB804: "gb_pay", 0x8017ED14: "super_fx", 0x80031BAC: "effect", 0x80031CA0: "spark",
    0x80144470: "F_EFFECT",                  # o clarao dos supers, criado direto (tipo 8)
    0x80031C2C: T.ZERO,                      # corte em tela do Orochi (objeto 0x42, desenhado pelo overlay do EX2)
    0x80133170: T.ZERO,                      # modo de partida do EX2 (dupla)
    0x8017122C: None,                        # rastro de bola do Guard Break
    0x801AB6E4: None, 0x801B63A0: None,      # marca do combo Excel; cala o adversario
    0x801AB8C4: None, 0x801AB960: None,      # escurece e clareia a tela
    0x801BC944: None, 0x801BC94C: None,      # vazias no EX2
}
GLOBALS = {0x801E6670 + k: 0x801D39B8 + k for k in range(0, 0x78)}
GLOBALS[0x801E5FBA] = 0x801D1FD2             # distancia entre os lutadores
# Movimentacao: 11 palavras do bloco da entrada 0x30 (andar, pulos), nos dois jogos na mesma ordem
MOTION, MOTION_EX2, MOTION_WORDS = 0x80044838, 0x8002D9B4, 11
EXTRA_FIELDS = {0x15C2: 0x1474, 0x1E2: 0x1476}
OROCHI_DONE = 0x1478                         # u16: dano ja tirado pelo Orochi-Fujin em curso; zera a cada comando

U = T.Unit
UNITS = (
    U("normals", 0x8002DA48, 0x8002DC68), U("normal_common", 0x8002DC68, 0x8002DCE0), U("normal_lp", 0x8002DCE0, 0x8002DD6C),
    U("normal_clp", 0x8002DD6C, 0x8002DDF8), U("normal_fhp", 0x8002DDF8, 0x8002DFD0),
    U("guard_break", 0x8002E870, 0x8002EA94), U("kamaitachi", 0x8002EA94, 0x8002EF6C), U("oborozuki", 0x8002EF6C, 0x8002F550),
    U("hisen", 0x8002F550, 0x8002F920), U("shiraha", 0x8002F920, 0x8002FC74), U("resshin", 0x8002FC74, 0x8002FE58),
    U("raizan", 0x8002FE58, 0x800301E4), U("tsumuji", 0x800301E4, 0x800305C0), U("orochi", 0x800305C0, 0x80030D98),
    U("throw_ground", 0x80030DD4, 0x800310AC), U("throw_air", 0x800310AC, 0x80031428), U("throw_orochi", 0x80031428, 0x80031948),
)
SPECIAL_UNITS = ("guard_break", "kamaitachi", "oborozuki", "hisen", "shiraha", "resshin", "raizan", "tsumuji", "orochi")
THROW_UNITS = ("throw_ground", "throw_ground", "throw_air", "throw_orochi")
# endereco: (bytes, tipo). "code" = ponteiros de rotinas (unit = a dona da tabela de saltos), "anim" = ids de animacao
TABLES = {
    0x8002C06C: (0x40, "data", None), 0x8002C130: (0x4C, "code", None), 0x8002C17C: (0x26, "anim", None),
    0x8002C1A4: (0x0C, "data", None), 0x8002C1B0: (0x28, "data", None), 0x8002C1D8: (0x30, "chain", None),
    0x8002C23C: (0x4C, "data", None), 0x8002C288: (0x03, "data", None), 0x8002C28C: (0x06, "data", None),
    0x8002C294: (0x04, "data", None),
    0x80035D24: (0x14, "code", "oborozuki"), 0x80035D3C: (0x18, "code", "hisen"), 0x80035D54: (0x14, "code", "raizan"),
    0x80035D6C: (0x20, "code", "orochi"), 0x80035D8C: (0x14, "code", "throw_air"), 0x80035DA4: (0x3C, "code", "throw_orochi"),
}
HIT_RECORDS = H.HAYATE_RECORDS              # registros dos arremessos: +0x74 do EX2 -> vaga no PAC convertido

# Comandos na ordem do EX2 (0x8002DFD0): estado, contador do combinador no lutador, tabela, limite da permissao, barra
# exigida, ganho de barra, bits (1 = no ar, 2 = tres socos, 4 = direcoes espelhadas quando virado para o outro lado),
# contador que zera ao disparar (0 = nenhum). Como no EX2, so o Resshin e o Raizan zeram, um o do outro: um especial nao
# apaga o meio 236 ja feito, e 236+P, 236+K emenda no Raizan.
#
# Limite dos supers: o EX2 usa 0x11 para tudo. No alpha a permissao (0x8015D718) so deixa um especial ou super (modo
# 0x13) virar super com o limite 0xF ou 0x63; com 0x11 ela recusa sempre. Por isso a decisao pede 0x11 a partir de um
# normal (a janela do EX2) e SUPER_FROM_SPECIAL a partir do modo 0x13.
SUPER_LIMIT, SUPER_FROM_SPECIAL = 0x11, 0xF
CMD_3P, CMD_AIR, CMD_MIRROR = 2, 1, 4
ASM_CONSTS = {"SUPER_LIMIT": SUPER_LIMIT, "SUPER_FROM_SPECIAL": SUPER_FROM_SPECIAL, "OROCHI_DONE": OROCHI_DONE}
COMMANDS = (
    (8, 0x1364, "TAB_214214P", SUPER_LIMIT, 150, 0, CMD_3P, 0),
    (5, 0x1354, "TAB_236236P", SUPER_LIMIT, 50, 0, 0, 0x1358),
    (6, 0x1358, "TAB_236236K", SUPER_LIMIT, 50, 0, 0, 0x1354),
    (7, 0x1360, "TAB_214214P", SUPER_LIMIT, 50, 0, CMD_AIR | CMD_MIRROR, 0),
    (3, 0x134C, "TAB_623P", 6, 0, 6, 0, 0),
    (1, 0x1344, "TAB_236P", 6, 0, 3, 0, 0),
    (2, 0x1348, "TAB_236K", 6, 0, 5, 0, 0),
    (4, 0x135C, "TAB_421P", 6, 0, 2, 0, 0),
    (0, 0x1340, "TAB_PK", 3, 50, 0, 0, 0),
)
# tabelas do combinador 0x8015830C: {tipo, n, passos, botoes}; 2000 frente, 4000 baixo, 8000 tras
P, K = 0x0980, 0x0640
TABS = {
    "TAB_236P": (0, 3, 0x4000, 0x6000, 0x2000, P), "TAB_236K": (0, 3, 0x4000, 0x6000, 0x2000, K),
    "TAB_623P": (0, 3, 0x2000, 0x4000, 0x6000, P), "TAB_421P": (0, 3, 0x8000, 0x4000, 0xC000, P),
    "TAB_236236P": (0, 6, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x2000, P),
    "TAB_236236K": (0, 6, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x2000, K),
    "TAB_214214P": (0, 6, 0x4000, 0xC000, 0x8000, 0x4000, 0xC000, 0x8000, P),
    "TAB_PK": (8, 3, 0x4000, 0x6000, 0x2000, P),
}

ASM = """
ndispatch:                          # entrada 0: normais, com a escala de tempo em 100 no comeco
    lbu   v0, 5(a0)
    addiu v1, zero, 100
    bnez  v0, nd_go
    addiu v0, zero, 1
    sh    v1, 0x1474(a0)
    sb    zero, 0x1476(a0)
    sb    v0, 0x1477(a0)
nd_go:
    j     normals
    nop
sdispatch:                          # entradas 2 e 3: especiais e arremessos (tabelas do overlay)
    lui   v1, %hi(SPECIALS)
    j     sd_go
    addiu v1, v1, %lo(SPECIALS)
tdispatch:
    lui   v1, %hi(THROWS)
    addiu v1, v1, %lo(THROWS)
sd_go:
    lbu   v0, 5(a0)
    addiu t0, zero, 100
    bnez  v0, sd_run
    addiu t1, zero, 1
    sh    t0, 0x1474(a0)
    sb    zero, 0x1476(a0)
    sb    t1, 0x1477(a0)
sd_run:
    lbu   v0, 0x1517(a0)
    nop
    sll   v0, v0, 2
    addu  v0, v0, v1
    lw    v0, 0(v0)
    nop
    jr    v0
    nop
steps:                              # a0 = lutador; v0 = passos deste quadro (EX2 0x8013ED7C)
    lbu   v0, 0x1512(a0)            # agarrado (modo 0x1D) = o adversario: os campos da escala nao sao dele
    addiu v1, zero, 0x1d
    beq   v0, v1, st_other
    addiu t0, zero, 1
    lh    v0, 0x1da(a0)
    addiu v1, zero, -1
    beq   v0, v1, st_end            # o primeiro quadro de uma animacao sempre anda um
    addiu t0, zero, 1
    lhu   v0, 0x1474(a0)
    lbu   v1, 0x1476(a0)
    move  t0, zero
    addu  v0, v0, v1
st_loop:
    sltiu v1, v0, 100
    bnez  v1, st_keep
    nop
    addiu v0, v0, -100
    beq   zero, zero, st_loop
    addiu t0, t0, 1
st_keep:
    sb    v0, 0x1476(a0)
st_end:
    sb    t0, 0x1477(a0)
st_other:
    jr    ra
    move  v0, t0
adv:                                # avanca a animacao
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    s0, 0x10(sp)
    jal   steps
    move  s0, a0
    beq   zero, zero, repeat
    addiu v1, zero, F_ADV_LO
integ:                              # integra a velocidade tantas vezes quantas a animacao andou
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    s0, 0x10(sp)
    move  s0, a0
    lbu   t0, 0x1512(s0)
    addiu v1, zero, 0
    addiu t1, zero, 0x1d
    beq   t0, t1, repeat            # o adversario agarrado: uma vez por quadro
    addiu v0, zero, 1
    lbu   v0, 0x1477(s0)
    nop
repeat:                             # v0 = vezes; v1 != 0: F_ADV, senao F_INTEG
    sw    s1, 0x14(sp)
    sw    s2, 0x18(sp)
    move  s1, v0
    move  s2, v1
rp_loop:
    beqz  s1, rp_end
    addiu s1, s1, -1
    beqz  s2, rp_integ
    nop
    jal   F_ADV
    move  a0, s0
    beq   zero, zero, rp_loop
    nop
rp_integ:
    jal   F_INTEG
    move  a0, s0
    beq   zero, zero, rp_loop
    nop
rp_end:
    lw    ra, 0x1c(sp)
    lw    s0, 0x10(sp)
    lw    s1, 0x14(sp)
    lw    s2, 0x18(sp)
    jr    ra
    addiu sp, sp, 0x20
script:                             # roteiro de velocidade {quadro, v}: anda e integra (a0, a1 tabela, a2 indice)
    addiu sp, sp, -0x28
    sw    ra, 0x20(sp)
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    s2, 0x18(sp)
    sw    s3, 0x1c(sp)
    move  s0, a0
    move  s1, a1
    jal   steps
    move  s2, a2
    move  s3, v0
sc_loop:
    beqz  s3, sc_end
    addiu s3, s3, -1
    move  a0, s0
    move  a1, s1
    jal   F_SCRIPT
    move  a2, s2
    beq   zero, zero, sc_loop
    nop
sc_end:
    lw    ra, 0x20(sp)
    lw    s0, 0x10(sp)
    lw    s1, 0x14(sp)
    lw    s2, 0x18(sp)
    lw    s3, 0x1c(sp)
    jr    ra
    addiu sp, sp, 0x28
sfx:                                # som: o alpha nao tem o 0x3B do EX2 (o corte do Kamaitachi)
    addiu v0, zero, 0x3b
    bne   a1, v0, sf_go
    nop
    addiu a1, zero, 0xa
sf_go:
    j     F_SFX
    nop
damage:                             # a0 = quem apanha; o registro (+0x72 de quem bate) vira a vaga no PAC
    lw    v0, 0x6c(a0)
    lui   v1, %hi(REC_MAP)
    lbu   t0, 0x72(v0)
    addiu v1, v1, %lo(REC_MAP)
    addu  v1, v1, t0
    lbu   v1, 0(v1)
    j     F_DAMAGE
    sb    v1, 0x72(v0)
spark:                              # faisca do arremesso no osso a1 de a0
    sll   v0, a1, 1
    addu  v0, v0, a1
    sll   v0, v0, 6
    addu  a2, a0, v0
    addiu a2, a2, 0x244
    move  a0, zero
    j     F_FX
    move  a1, zero
gb_pay:                             # EX2 0x801AB804: o Guard Break paga 50
    lw    v0, 0x68(a0)
    addiu v1, zero, 0xff
    lbu   v0, 0x1514(v0)
    nop
    beq   v0, v1, gp_end
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    lbu   v1, 0x1515(a0)
    beqz  v0, gp_end
    sltiu v0, v1, 0x32
    beqz  v0, gp_sub
    addiu v1, v1, -0x32
    move  v1, zero
gp_sub:
    sb    v1, 0x1515(a0)
gp_end:
    jr    ra
    nop
super_fx:                           # EX2 0x8017ED14 (cena do nivel 3): o clarao dos supers, que debita os 50 finais
    lhu   a1, 0x70(a0)
    addiu a0, zero, 8
    andi  a1, a1, 1
    move  a2, zero
effect:                             # a0 = tipo, a1 = +3, a2 = matriz do osso ou 0. So os tipos que o alpha tem
    addiu v0, zero, 8
    beq   a0, v0, ef_go
    nop
    bnez  a0, ef_none
    nop
ef_go:
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    a0, 0x10(sp)
    sw    a1, 0x14(sp)
    jal   F_EFFECT
    sw    a2, 0x18(sp)
    lw    a0, 0x10(sp)
    lw    a1, 0x14(sp)
    lw    a2, 0x18(sp)
    lw    ra, 0x1c(sp)
    beqz  v0, ef_end
    addiu sp, sp, 0x20
    addiu v1, zero, 1
    sb    v1, 0(v0)
    sb    a0, 2(v0)
    sb    a1, 3(v0)
    sh    zero, 8(v0)
    sh    zero, 0xa(v0)
    addiu v1, zero, 7
    beqz  a2, ef_end
    sh    v1, 0x3a(v0)
    lhu   v1, 0x14(a2)
    lhu   a0, 0x18(a2)
    lhu   a1, 0x1c(a2)
    sh    v1, 0x3a(v0)
    sh    a0, 0x3e(v0)
    sh    a1, 0x42(v0)
ef_end:
    jr    ra
    nop
ef_none:
    jr    ra
    move  v0, zero
decide:                             # entrada 1: comandos (EX2 0x8002DFD0)
    addiu sp, sp, -0x38
    sw    ra, 0x34(sp)
    sw    s0, 0x20(sp)
    sw    s1, 0x24(sp)
    sw    s2, 0x28(sp)
    sw    s3, 0x2c(sp)
    move  s0, a0
    lw    v0, 0x68(s0)              # quem acertou o adversario por ultimo (Tsumujikagero)
    nop
    lw    v0, 0x6c(v0)
    nop
    beqz  v0, de_mash
    nop
    sw    v0, 0x1470(s0)
de_mash:
    addiu a1, s0, 0x1468            # botoes socados (Raizan)
    jal   F_MASH
    addiu a2, zero, 1
    lhu   s2, 0x1500(s0)            # entrada do quadro, para restaurar
    lui   s1, %hi(COMMAND_ROWS)
    addiu s1, s1, %lo(COMMAND_ROWS)
de_loop:
    lw    s3, 0(s1)                 # tabela do comando; 0 = fim
    nop
    beqz  s3, de_end
    lbu   t0, 0xa(s1)               # bits
    nop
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
    move  a2, s3
    sw    v0, 0x10(sp)
    jal   F_MATCH
    addiu a3, sp, 0x18
    sh    s2, 0x1500(s0)
    andi  v0, v0, 0xffff
    beqz  v0, de_next
    lbu   t0, 0xa(s1)
    lbu   v0, 0x1513(s0)            # chao ou ar: so depois do combinador, que tem de ver todos os quadros (como no EX2,
    addiu v1, zero, 3               # o comando pode comecar no chao e acabar no ar, e o contrario)
    xor   v0, v0, v1
    sltiu v0, v0, 1
    andi  v1, t0, 1
    bne   v0, v1, de_next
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
    lbu   v0, 0xa(s1)
    nop
    andi  v0, v0, 2
    beqz  v0, de_perm
    nop
    lhu   v0, 0x1504(s0)            # tres socos juntos (EX2 0x801A4E88)
    lhu   v1, 0x1502(s0)
    lhu   a0, 0x1500(s0)
    xor   v0, v0, v1
    xor   v1, v1, a0
    or    v0, v0, v1
    andi  v0, v0, 0x980
    xori  v0, v0, 0x980
    bnez  v0, de_next
    nop
de_perm:
    lbu   a1, 5(s1)                 # limite do cancelamento
    lbu   v0, 0x1512(s0)
    addiu v1, zero, 0x13
    bne   v0, v1, de_ask
    addiu v1, zero, SUPER_LIMIT
    bne   a1, v1, de_ask            # especial ou super em super: o limite que o alpha aceita
    nop
    addiu a1, zero, SUPER_FROM_SPECIAL
de_ask:
    lbu   a2, 4(s1)
    jal   F_PERM
    move  a0, s0
    beqz  v0, de_next
    lbu   v0, 4(s1)
    lbu   v1, 0x18(sp)
    sb    v0, 0x1517(s0)
    sb    v1, 0x1518(s0)
    lbu   a0, 9(s1)                 # ganho de barra
    lbu   v0, 0x1515(s0)
    beqz  a0, de_mode
    addu  v0, v0, a0
    sltiu v1, v0, 0x97
    bnez  v1, de_gain
    nop
    addiu v0, zero, 0x96
de_gain:
    sb    v0, 0x1515(s0)
de_mode:
    sh    zero, OROCHI_DONE(s0)     # dano que o Orochi-Fujin ja tirou (hayate_moves.c)
    lbu   v0, 0xb(s1)               # contador que este comando zera
    nop
    beqz  v0, de_set
    addu  v0, s0, v0
    sw    zero, 0x1300(v0)
de_set:
    move  a0, s0
    jal   F_SETMODE
    addiu a1, zero, 0x13
    beq   zero, zero, de_end
    nop
de_next:
    beq   zero, zero, de_loop
    addiu s1, s1, 12
de_end:
    lw    ra, 0x34(sp)
    lw    s0, 0x20(sp)
    lw    s1, 0x24(sp)
    lw    s2, 0x28(sp)
    lw    s3, 0x2c(sp)
    jr    ra
    addiu sp, sp, 0x38
"""


class RecipeError(ValueError):
    pass


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def load_files():
    ex2_pac = C.read_disc(C.DISC_E, X.pac_path(EX2_ID))
    slot_pac = C.read_disc(C.DISC_A, f"PL/P{SLOT:02X}.PAC")
    return {"ex2_ovl": C.read_disc(C.DISC_E, f"OVL/PL{EX2_ID:02X}_1.OVL"), "ex2_pac": ex2_pac, "slot_pac": slot_pac,
            "ovl": (C.read_disc(C.DISC_A, "OVL/PL01_1.OVL"), C.read_disc(C.DISC_A, "OVL2/PL01_2.OVL")),
            "common": C.read_disc(C.DISC_E, C.COMMON_BANK), "exe_a": C.read_disc(C.DISC_A, C.EXE_A)}


def served_sources(files):
    """{id servido no PAC: animacao do EX2 que o conversor diz mostrar nele} (Ex2Pac.ex2_of). Duas animacoes do EX2 com o
    mesmo registro (0x304 e 0x305) dividem um id so, e o conversor guarda a do mapa."""
    key = (EX2_ID, SLOT)
    mapping = A.MAPPINGS[key]
    _s0, _poses, _redirects, info = A.build_bank(files["slot_pac"], files["ex2_pac"], mapping, A.SPLITS.get(key),
                                                 A.EXTRA_ALIASES[key], files["common"], A.EXTRA_ALIASES_LAST.get(key, ()))
    out = {int(s, 16): int(c, 16) for c, s in info["servido"].items()}
    out.update({int(i, 16): int(e, 16) for i, e in info["extras"].items()})
    out.update({slot: ex2 for slot, ex2 in mapping.items() if slot >= 0x300})
    return out


def moves_inputs(files):
    """({id de animacao do EX2: id servido no PAC}, {registro do EX2: vaga})."""
    key = (EX2_ID, SLOT)
    mapping = A.MAPPINGS[key]
    _s0, _poses, redirects, info = A.build_bank(files["slot_pac"], files["ex2_pac"], mapping, A.SPLITS.get(key),
                                                A.EXTRA_ALIASES[key], files["common"], A.EXTRA_ALIASES_LAST.get(key, ()))
    _s6, _s7, hit = H.build_hits(files["slot_pac"], files["ex2_pac"], mapping, info, redirects, H.rules_for(*key))
    served = {int(k, 16): int(v, 16) for k, v in info["servido"].items()}
    extras = {int(v, 16): int(k, 16) for k, v in info["extras"].items()}
    ids = {}
    for a in X.decode_anims(files["ex2_pac"]):
        c = a["id"] if a["same"] is None else a["same"]
        ids[a["id"]] = extras.get(a["id"], served[c])
    return ids, hit["registros_arremesso"]


class Recipe:
    """Palavras de um lado: {nome: (endereco, palavras)} e as trocas guardadas."""

    def __init__(self, side, files, ids, recs):
        self.side, self.d = side, SIDE_DELTA * side
        self.ids, self.recs, self.ovl = ids, recs, files["ex2_ovl"]
        self.slot_ovl = files["ovl"][0]
        self._build()

    def _place(self, name, size):
        for r in self.free:
            if r[1] - r[0] >= size:
                at = r[0]
                r[0] += size + (-size % 4)
                self.where[name] = at
                return at
        raise RecipeError(f"{name}: sem espaco para {size} bytes (livres: {[r[1] - r[0] for r in self.free]})")

    def _build(self):
        self.free = [[a + self.d, b + self.d] for a, b in REGIONS]
        self.where, self.blocks, self.logs = {}, {}, {}
        dummy = {**EXE, **ASM_CONSTS, **{k: 0x80040000 for k in ("SPECIALS", "THROWS", "REC_MAP", "COMMAND_ROWS", "normals", "F_ADV_LO")}}
        dummy["F_ADV_LO"] = 1
        local_words, _ = SP.asm(ASM, 0x80040000, dummy)
        local_at = self._place("locais", 4 * len(local_words))
        for u in sorted(UNITS, key=lambda u: u.start - u.end):
            self._place(u.name, u.end - u.start)
        tables = {}
        for start, (size, kind, unit) in TABLES.items():
            tables[start] = {"size": size, "dest": self._place(f"tab_{start:08X}", size), "code": kind == "code", "unit": unit}
            if kind == "code":
                n = size // 4
                tables[start]["targets"] = [u32(self.ovl, start - EX2_BASE + 4 * k) for k in range(n)]
        for name, t in TABS.items():
            self._place(name, 2 * len(t))
        self._place("REC_MAP", 4)
        self._place("COMMAND_ROWS", 12 * (len(COMMANDS) + 1))
        syms = {**EXE, **ASM_CONSTS, **self.where, "SPECIALS": SPECIALS + self.d, "THROWS": THROWS + self.d, "F_ADV_LO": 1}
        words, labels = SP.asm(ASM, local_at, syms)
        self.labels = labels
        self.blocks["locais"] = (local_at, words)
        calls = {k: v if v in (None, T.ZERO) else EXE.get(v) or labels[v] for k, v in CALLS.items()}
        tr = T.Translator(self.ovl, EX2_BASE, calls, tables, GLOBALS, self.ids, EXTRA_FIELDS)
        for u in UNITS:
            tr.log = []
            self.blocks[u.name] = (self.where[u.name], tr.translate(u, self.where[u.name]))
            self.logs[u.name] = tr.log
        for start, (size, kind, _unit) in TABLES.items():
            raw = bytearray(self.ovl[start - EX2_BASE:start - EX2_BASE + size])
            if kind == "code":
                raw = bytearray(b"".join(struct.pack("<I", self._code(t)) for t in tables[start]["targets"]))
            elif kind == "anim":
                for o in range(0, size, 2):
                    i = struct.unpack_from("<H", raw, o)[0]
                    struct.pack_into("<H", raw, o, self.ids[i] if i >= 0x300 else i)
            self._data(f"tab_{start:08X}", raw)
        for name, t in TABS.items():
            self._data(name, struct.pack(f"<{len(t)}H", *t))
        self._data("REC_MAP", bytes(self.recs.get(k, 0) for k in range(4)))
        rows = b"".join(struct.pack("<IBBHBBBB", self.where[tab], state, perm, ctr, bar, gain, bits, zero and zero - 0x1300)
                        for state, ctr, tab, perm, bar, gain, bits, zero in COMMANDS)
        self._data("COMMAND_ROWS", rows + bytes(12))
        d = self.d
        self.used = {int(w.split()[1], 16) for log in self.logs.values() for _p, w in log if w.startswith("animacao")}
        self.used |= {i for o in range(0, 0x26, 2) for i in struct.unpack_from("<H", self.ovl, 0x8002C17C - EX2_BASE + o) if i >= 0x300}
        self.motion = [(MOTION + d + 4 * k, u32(self.ovl, MOTION_EX2 - EX2_BASE + 4 * k), u32(self.slot_ovl, MOTION - OVL_BASE[0] + 4 * k))
                       for k in range(MOTION_WORDS)]
        self.motion = [m for m in self.motion if m[1] != m[2]]
        self.patches = [(SPECIALS + d + 4 * k, self.where[n], SPECIALS_OLD[k] + d) for k, n in enumerate(SPECIAL_UNITS)]
        self.patches += [(THROWS + d + 4 * k, self.where[n], THROWS_OLD[k] + d) for k, n in enumerate(THROW_UNITS)]
        self.patches += [(ENTRIES + d + 4 * k, labels[n], ENTRIES_OLD[k] + d)
                         for k, n in ((0, "ndispatch"), (2, "sdispatch"), (3, "tdispatch"), (1, "decide"))]

    def _data(self, name, raw):
        raw = bytes(raw) + bytes(-len(raw) % 4)
        self.blocks[name] = (self.where[name], list(struct.unpack(f"<{len(raw) // 4}I", raw)))

    def _code(self, t):
        for u in UNITS:
            if u.start <= t < u.end:
                return self.where[u.name] + t - u.start
        if t == 0:
            return 0
        raise RecipeError(f"ponteiro 0x{t:08X} fora das rotinas traduzidas")

    def runs(self):
        """[(endereco, palavras)] em ordem, juntando blocos vizinhos."""
        out = []
        for at, words in sorted(self.blocks.values()):
            if out and out[-1][0] + 4 * len(out[-1][1]) == at:
                out[-1][1].extend(words)
            else:
                out.append((at, list(words)))
        return out


def build(files):
    ids, recs = moves_inputs(files)
    return [Recipe(s, files, ids, recs) for s in (0, 1)], ids, recs


def check(files):
    problems = []
    recipes, _ids, _recs = build(files)
    for r in recipes:
        ovl, base = files["ovl"][r.side], OVL_BASE[r.side]
        for addr, _new, old in r.patches + r.motion:
            if u32(ovl, addr - base) != old:
                problems.append(f"lado {r.side + 1}: 0x{addr:08X} nao tem 0x{old:08X}")
        spans = sorted((at, at + 4 * len(w)) for at, w in r.blocks.values())
        for (a, b), (c, _d) in zip(spans, spans[1:]):
            if b > c:
                problems.append(f"lado {r.side + 1}: blocos sobrepostos em 0x{c:08X}")
        for a, b in spans:
            if not any(x + r.d <= a and b <= y + r.d for x, y in REGIONS):
                problems.append(f"lado {r.side + 1}: bloco 0x{a:08X} fora das areas livres")
    a, b = recipes
    for name in a.blocks:                    # os dois lados so diferem pelos enderecos do overlay
        if b.blocks[name][0] != a.blocks[name][0] + SIDE_DELTA or len(b.blocks[name][1]) != len(a.blocks[name][1]):
            problems.append(f"{name}: lados diferentes")
    return problems


def emit_header(files):
    recipes, ids, recs = build(files)
    out = ["/* Gerado por tools/hayate_moves_recipe.py: nao editar. */",
           "/* Golpes do Hayate: rotinas e tabelas novas do overlay da Hokuto, so no lado dele. */",
           "#ifndef HAYATE_MOVES_RECIPE_H", "#define HAYATE_MOVES_RECIPE_H", "", "#include <stdint.h>", "",
           "typedef struct { uint32_t addr, value, old; } HmPatch;",
           "typedef struct { uint32_t addr, words; const uint32_t* data; } HmRun;",
           "typedef struct { uint16_t ex2, id; } HmAnim;", ""]
    out.append("/* Ids que o codigo cita: o plugin so grava se o PAC convertido os serve do mesmo jeito. */")
    shown = served_sources(files)
    pairs = [f"{{0x{shown[i]:X}u, 0x{i:X}u}}" for i in sorted({i for e, i in ids.items() if e in recipes[0].used})]
    out.append(f"static const HmAnim hm_anims[{len(pairs)}] = {{")
    out += ["    " + ", ".join(pairs[k:k + 6]) + "," for k in range(0, len(pairs), 6)] + ["};", ""]
    out.append(f"static const uint8_t hm_records[4] = {{{', '.join(str(recs.get(k, 0)) for k in range(4))}}};")
    out.append(f"#define HM_OROCHI_DONE 0x{OROCHI_DONE:X}u   /* u16 no lutador: dano ja tirado pelo Orochi-Fujin */")
    out.append(f"#define HM_VOICE_AREA 0x{VOICE_AREA:08X}u")
    out.append(f"#define HM_WAVES_AREA 0x{WAVES_AREA:08X}u   /* pacotes dos efeitos (hayate_effects.c) */")
    out.append(f"#define HM_WAVES_BYTES 0x{WAVES_BYTES:X}u")
    out.append("")
    for r in recipes:
        n = r.side + 1
        runs = r.runs()
        for k, (at, words) in enumerate(runs):
            out.append(f"static const uint32_t hm_run{n}_{k}[{len(words)}] = {{   /* 0x{at:08X} */")
            out += ["    " + ", ".join(f"0x{w:08X}u" for w in words[j:j + 8]) + "," for j in range(0, len(words), 8)]
            out.append("};")
        out.append(f"static const HmRun hm_runs_side{n}[{len(runs)}] = {{")
        out += [f"    {{0x{at:08X}u, {len(w)}u, hm_run{n}_{k}}}," for k, (at, w) in enumerate(runs)] + ["};"]
        out.append(f"static const HmPatch hm_patches_side{n}[{len(r.patches)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{v:08X}u, 0x{o:08X}u}}," for a, v, o in r.patches] + ["};"]
        out.append(f"static const HmPatch hm_motion_side{n}[{len(r.motion)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{v:08X}u, 0x{o:08X}u}}," for a, v, o in r.motion] + ["};", ""]
    out.append("#ifdef HM_BLOCKS   /* so para tools/xc_variant_images.py: {endereco, palavras, 1 = codigo} */")
    for r in recipes:
        code = {"locais"} | {u.name for u in UNITS}
        rows = [(at, len(w), int(name in code)) for name, (at, w) in sorted(r.blocks.items(), key=lambda kv: kv[1][0])]
        out.append(f"static const uint32_t hm_blocks_side{r.side + 1}[{len(rows)}][3] = {{")
        out += [f"    {{0x{at:08X}u, {n}u, {c}u}}," for at, n, c in rows] + ["};"]
    out.append("#endif")
    out.append("#endif")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("check", "header", "list"))
    ap.add_argument("out", nargs="?", type=Path, default=HEADER_PATH)
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    files = load_files()
    if args.mode == "list":
        (r, _), _ids, _recs = build(files)
        for name, (at, words) in sorted(r.blocks.items(), key=lambda kv: kv[1][0]):
            print(f"0x{at:08X} {4 * len(words):5} {name}")
        print("livres:", [hex(b - a) for a, b in r.free])
        for name, log in r.logs.items():
            for p, what in log:
                print(f"  {name} 0x{p:08X}: {what}")
        return 0
    problems = check(files)
    for p in problems:
        print("PROBLEMA:", p)
    if args.mode == "header" and not problems:
        text = emit_header(files)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(f"gravado {args.out} ({len(text)} bytes, crc {zlib.crc32(text.encode()):08X})")
    if not problems:
        print("receita conferida: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
