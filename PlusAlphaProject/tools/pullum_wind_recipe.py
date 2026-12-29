#!/usr/bin/env python3
"""Receita do Kind Wind da Pullum (mod Character Patches, so no Versus offline): o super aereo do EX2 (no ar, 236236 + soco).

A rotina do golpe (estado 10 do overlay do EX2) e o vento (objeto 0x29) vem traduzidos instrucao por instrucao; a animacao 0x34D, os
registros de golpe 9 e 10 e o anel do vento saem do disco do EX2 do jogador. O comando e o do EX2, lido tambem com o lado trocado,
quando ela passa por cima do adversario. O Drill Purrus (pullum_patch_recipe.py) e outra receita: as duas nao se tocam.

  python tools/pullum_wind_recipe.py header [saida.h]    grava extra_mods/character_patches/pullum_wind_recipe.h
  python tools/pullum_wind_recipe.py check               confere guardas, area livre e o cabecalho gravado
"""
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import ex2_patch as P  # noqa: E402

NAME, PREFIX = "pullum_wind", "pwd"
HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "pullum_wind_recipe.h"
FIGHTER_ID = EX2_ID = 0x04
FREE = 0x8004A000
ANIMS = {0x34D: 0x33E}
STATE = 10                                  # o do EX2; no alpha a tabela dela para no 8
REC_FIRST, SPHERE_FIRST = 240, 248
LEVELS = (None, None)                       # nivel de dano dos quatro primeiros acertos e do ultimo; None = o do EX2
RECORDS = [(r, {} if level is None else {1: level}) for r, level in zip((9, 10), LEVELS)] + [(82, {})]     # 82: o do corpo dela, sem dano
CTR, READER_FIELD = 0x1368, 0x136C
COUNTERS = (CTR, READER_FIELD)
SPEED, LIFE, RADIUS = 0x180, 0x30, 0xA0     # do EX2 (parametro do objeto 0x29)
VOICE = 1                                   # fala dela no alpha (a do Res Arcana); no EX2, regravado, e a 10
PALETTE = 2                                 # linha livre das 16 paletas da folha de efeitos dela
RING_V = 64                                 # metade de baixo da folha, vazia

SHEET = [("PLTEX/KAO_04.DP", 0x6000, 128, 20 + 512 + 12 + 128 * RING_V, 128, 32, 64),
         ("PLTEX/KAO_04.DP", 0xA620, 32, 20 + 32 * PALETTE, 32, 32, 1)]
CONSTS = {"COMMAND": P.command(READER_FIELD, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x980),
          "PARAM": [SPEED, LIFE | REC_FIRST << 16 | RADIUS << 24],
          "IDENTITY": [0x1000, 0, 0x1000, 0, 0x1000, 0, 0, 0]}
DATA = {0x801F73C8: ("IDENTITY", 32)}
SYMS = {"STATE": STATE, "CTR": CTR, "READER_FIELD": READER_FIELD}
CODE_LABELS = ("decide", "specials", "queued", "slot", "wind")
ASM = """
# Entrada 1 do overlay: o comando e lido em todos os quadros, no lado de verdade (ela pode passar por cima e ficar de costas).
decide:
    addiu sp, sp, -0x28
    sw    ra, 0x24(sp)
    sw    s0, 0x20(sp)
    sw    s1, 0x1c(sp)
    move  s0, a0
    lui   v0, %hi(reader)
    addiu v0, v0, %lo(reader)
    sw    v0, READER_FIELD(s0)
    lhu   s1, 0x1500(s0)
    lhu   v0, 0x70(s0)
    nop
    andi  v1, v0, 4
    andi  v0, v0, 0x80
    srl   v0, v0, 5
    beq   v0, v1, read
    andi  v0, s1, 0xa000
    beqz  v0, read
    xori  v0, s1, 0xa000
    sh    v0, 0x1500(s0)
read:
    ori   v0, zero, STATE
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, CTR
    lui   a2, %hi(COMMAND)
    addiu a2, a2, %lo(COMMAND)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, stock
    sh    s1, 0x1500(s0)
    lbu   v1, 0x1513(s0)            # so no ar, a pelo menos 0x40 do chao
    ori   v0, zero, 3
    bne   v1, v0, stock
    lh    v0, 0x16(s0)
    nop
    slti  v0, v0, -0x3f
    beqz  v0, stock
    lbu   v0, 0x1515(s0)            # uma barra, ou o atalho de depuracao do jogo
    nop
    sltiu v0, v0, 0x32
    beqz  v0, allowed
    lui   v0, 0x801d
    lhu   v0, 0x7894(v0)
    nop
    andi  v0, v0, 0x2000
    beqz  v0, stock
    nop
allowed:
    move  a0, s0                    # a vaga da bola tem de estar livre
    jal   slot
    nop
    beqz  v0, stock
    move  a0, s0
    ori   a1, zero, 0xF             # cancela normal, especial e super que acertaram, como os supers dela
    jal   F_PERM
    ori   a2, zero, STATE
    beqz  v0, keep
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, STATE
    sb    v0, 0x1517(s0)
    sw    zero, CTR(s0)
    b     leave
    nop
keep:                               # durante o giro da parede (estado 6): sai quando ele termina, como no EX2
    ori   v0, zero, 1
    sw    v0, 0x148c(s0)
    ori   v0, zero, STATE
    sw    v0, 0x1490(s0)
stock:
    jal   OLD_DECIDE
    move  a0, s0
leave:
    lw    ra, 0x24(sp)
    lw    s0, 0x20(sp)
    lw    s1, 0x1c(sp)
    jr    ra
    addiu sp, sp, 0x28
# Entrada 2: o estado novo; os outros seguem o despacho dela.
specials:
    lbu   v0, 0x1517(a0)
    ori   v1, zero, STATE
    beq   v0, v1, new_state
    nop
    j     OLD_SPECIALS
    nop
new_state:
    j     move
    nop
# Fim do estado 6 com um golpe guardado (0x80046F8C): o Kind Wind ou o que ela ja tinha.
queued:
    lw    v0, 0x1490(a0)
    ori   v1, zero, STATE
    beq   v0, v1, q_wind
    nop
    j     OLD_QUEUED
    nop
q_wind:
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    sw    s0, 0x10(sp)
    move  s0, a0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, STATE
    sb    v0, 0x1517(s0)
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
slot:
    lhu   a0, 0x70(a0)
    j     F_SLOT
    andi  a0, a0, 1
# Objeto do vento (tipo 4): os numeros sao os do EX2.
wind:
    lui   v0, %hi(PARAM)
    addiu v0, v0, %lo(PARAM)
    j     object
    sw    v0, 0x10b8(a0)
"""
OVL_SYMS = {"OLD_QUEUED": 0x80047060}
ENTRIES = [(0x80043004, "decide", 0x800453A8, "ptr"), (0x80043008, "specials", 0x800459E0, "ptr"),
           (0x80046F8C, "queued", 0x80047060, "jal"), (0x80043038, 4, 0xFFFFFFFF, "set"), (0x8004303C, "wind", 0xFFFFFFFF, "set")]

_OBJ = {4: "O"}
UNITS = [P.Unit("move", 0x80032214, 0x8003244C), P.Unit("object", 0x800371D8, 0x800372CC, _OBJ), P.Unit("start", 0x800372CC, 0x800376DC, _OBJ),
         P.Unit("fly", 0x800376DC, 0x800377D4, _OBJ), P.Unit("touch", 0x800377D4, 0x80037818, _OBJ), P.Unit("rearm", 0x80037818, 0x8003790C, _OBJ),
         P.Unit("fade", 0x8003790C, 0x80037924, _OBJ), P.Unit("over", 0x80037924, 0x8003792C, _OBJ), P.Unit("draw", 0x8003792C, 0x80037FC0, _OBJ)]
TABLES = {0x80038A8C: ("object", 8)}
CALLS = {0x8002EA44: "slot"}
GLOBALS, EXTRA_FIELDS = {}, {}
V_TOP = RING_V                              # no lado 2 a folha fica 128 linhas abaixo
OVERRIDES = {
    0x80032390: (0x2406000A, 0x24060000 | VOICE, "fala"),
    0x800323B0: (0x24060029, 0x24060004, "tipo do objeto"),
    # textura: folha de efeitos da lutadora, (832, 0) no lado 1 e (832, 128) no 2, com a paleta PALETTE do lado
    0x800374D4: (0x240800C0, 0x001741C0, "v = lado * 128"),                       # sll t0, s7, 7
    0x800374D8: (0x01004821, 0x25080000 | V_TOP, "v do anel"),                    # addiu t0, t0, V_TOP
    0x80037514: (0xA0690015, 0xA0680015, "v do anel"),                            # sb t0, 0x15(v1)
    0x800374E8: (0x240200FF, 0x25020000 | 0x3F, "v de baixo"),                    # addiu v0, t0, 0x3F
    0x800374F4: (0x00171180, 0x24020000 | 0x2D, "pagina (832, 0), aditiva"),
    **{a: (old, 0, "pagina") for a, old in ((0x800374F8, 0x24420200), (0x800374FC, 0x304203FF), (0x80037500, 0x00021183), (0x80037504, 0x34420020))},
    0x80037524: (0x00171040, 0x26E20000 | (0x1F0 + PALETTE) << 6 | 0x11, "paleta"),   # addiu v0, s7, ...
    **{a: (old, 0, "paleta") for a, old in ((0x80037528, 0x244201F3), (0x8003752C, 0x00021180), (0x80037530, 0x34420011))},
    0x800378BC: (0x2402000A, 0x24020000 | REC_FIRST + 1, "registro do ultimo acerto"),
    0x800378D8: (0x3C030001, 0x24030000, "marca de 32 bits que o alpha nao tem"),
    0x80037F3C: (0x2C42054F, 0x2C4203CF, "faixa de profundidade do alpha"),
}
__file__ = str(Path(__file__).resolve())

if __name__ == "__main__":
    sys.exit(P.main(sys.modules[__name__]))
