#!/usr/bin/env python3
"""Receita do patch do Guile (mod Character Patches, so no Versus offline): o nivel 3 Sonic Boom Typhoon, do EX2.

Comando pedido pelo usuario: o do Opening Gambit (carrega 4, 6 4 6) com os tres socos juntos e tres barras; no EX2 sao tres chutes. Com
um ou dois socos, ou sem as tres barras, sai o Opening Gambit; sem o segundo 4 6, o Sonic Boom. A rotina (estado 4, vazio no alpha)
e o objeto do EX2 (tipo 0x12) vem traduzidos; a animacao 0x32E, os registros de golpe e o anel do vento saem do disco do jogador.

  python tools/guile_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/guile_patch_recipe.h
  python tools/guile_patch_recipe.py check               confere guardas, area livre e o cabecalho gravado
"""
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import ex2_patch as P  # noqa: E402

NAME, PREFIX = "guile", "glp"
HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "guile_patch_recipe.h"
FIGHTER_ID = EX2_ID = 0x09
FREE = 0x80049000
ANIMS = {0x32E: 0x329}
STATE = 4                                   # no alpha, rotina vazia (0x80045454)
REC_FIRST, SPHERE_FIRST, BODY_FIRST = 240, 248, 248
HITS = 10
# registros do EX2 dos acertos; o que vale depende de quantos faltam (tabelas 0x8002D670 e, se o adversario ja estava em combo, 0x8002D67C)
RECORDS = [(1, {}), (5, {}), (6, {}), (7, {}), (65, {})]    # 65: o do corpo dele, sem dano
_SLOT = {r: REC_FIRST + k for k, (r, _c) in enumerate(RECORDS)}
_BY_LEFT = ((6, 6, 6, 5, 5, 5, 1, 1, 1, 1, 1, 0), (6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 36))    # do EX2; so 1 a 9 sao lidos
CTR, OPENING_CTR = 0x1358, 0x134C
COUNTERS = (CTR,)
SPEED, LIFE, RADIUS = 0x140, 0x80, 0xF0     # do EX2 (parametro do objeto 0x12); a velocidade e refeita no comeco (0x1A0)
VOICE_START, VOICE_THROW = 1, 17            # falas dele no alpha: a dos supers e a do Sonic Boom (no EX2, regravado, 10 e 16)
RING_V = 64                                 # o anel vai na metade vazia da folha de efeitos dele
CLUT = RING_V << 6 | (832 + 16) // 16       # a folha dele so tem uma paleta: a do anel vai na imagem, ao lado do anel
IMAGE = 64                                  # comeco da imagem na folha


def _bytes(row):
    b = bytes(_SLOT.get(r, 0) for r in row)
    return struct.unpack("<3I", b)


SHEET = [("PLTEX/KAO_09.DP", 0x6000, 128, IMAGE + 128 * RING_V, 128, 32, 64),
         ("PLTEX/KAO_09.DP", 0xA660, 32, IMAGE + 128 * RING_V + 32, 32, 32, 1)]
CONSTS = {"PARAM": [SPEED, LIFE | REC_FIRST << 16 | RADIUS << 24], "HITS_A": _bytes(_BY_LEFT[0]), "HITS_B": _bytes(_BY_LEFT[1])}
DATA = {0x8002D670: ("HITS_A", 12), 0x8002D67C: ("HITS_B", 12)}
SYMS = {}
OVL_SYMS = {"GAMBIT": 0x80043084}           # comando do Opening Gambit no overlay dele
CODE_LABELS = ("decide", "specials", "free_slot", "ball", "super_fx")
USE_READER = False
ASM = P.decision([{"state": STATE, "ctr": CTR, "command": "GAMBIT", "bars": 3, "three": 0x980, "check": "free_slot",
                   "clear": (OPENING_CTR,)}]) + P.dispatch({STATE: "move"}) + """
free_slot:                          # o Typhoon usa a segunda vaga de bola do lado, como no EX2
    lhu   v0, 0x70(a0)
    lui   v1, 0x801e
    andi  v0, v0, 1
    negu  v0, v0
    andi  v0, v0, 0x2188
    addu  v0, v0, v1
    lbu   v0, 0x21c(v0)
    jr    ra
    sltiu v0, v0, 1
ball:
    lui   v0, %hi(PARAM)
    addiu v0, v0, %lo(PARAM)
    j     object
    sw    v0, 0x10b8(a0)
""" + P.ASM_SUPER_FX
ENTRIES = [(0x80043004, "decide", 0x8004485C, "ptr"), (0x80043008, "specials", 0x80044BF0, "ptr"),
           (0x80043040, 4, 0xFFFFFFFF, "set"), (0x80043044, "ball", 0xFFFFFFFF, "set")]
_OBJ = {4: "O"}
UNITS = [P.Unit("move", 0x8002E9A4, 0x8002ECE4), P.Unit("slow", 0x8002E984, 0x8002E9A4), P.Unit("object", 0x80030FE4, 0x8003119C, _OBJ),
         P.Unit("start", 0x800315F4, 0x800319F4, _OBJ), P.Unit("fly", 0x80031E48, 0x80032230, _OBJ), P.Unit("touch", 0x80032230, 0x800322FC, _OBJ),
         P.Unit("rearm", 0x800322FC, 0x80032744, _OBJ), P.Unit("clash", 0x80032744, 0x80032810, _OBJ), P.Unit("fade", 0x80032810, 0x800328A0, _OBJ),
         P.Unit("off", 0x800328A0, 0x800328B8, _OBJ), P.Unit("over", 0x800328B8, 0x800328F4, _OBJ), P.Unit("draw", 0x8003351C, 0x80033950, _OBJ)]
TABLES = {0x80033950: ("move", 5), 0x800339AC: ("object", 8), 0x800339CC: ("object", 8)}
CALLS = {0x8017ED14: "super_fx", 0x801A79A8: "MOVE", 0x801A7AD0: 0x8015A0A0, 0x801C9678: "ATAN", 0x801C8588: 0x8019D740,
         0x801C8618: 0x8019D7D0,
         0x8003119C: None, 0x800319F4: None, 0x80032A3C: None, 0x80032F98: None}      # o Sonic Boom do EX2: aqui +3 e sempre 1
GLOBALS, EXTRA_FIELDS = {}, {}


def _nops(*pairs):
    return {a: (old, 0, "conta do lado, refeita") for a, old in pairs}


OVERRIDES = {
    0x8002EA90: (0x2406000A, 0x24060000 | VOICE_START, "fala do comeco"),
    # a segunda vaga de bola do lado: 0x801E021C + 0x2188 * lado (no EX2, 0x801EFD80 + 0x21B0 * lado)
    0x8002EB98: (0x3C10801F, 0x3C10801E, "vagas de bola"), 0x8002EBA0: (0x2610FD80, 0x2610021C, "vagas de bola"),
    0x8002EBA8: (0x00022100, 0x00022023, "negu a0, v0"), 0x8002EBAC: (0x00822021, 0x30842188, "andi a0, a0, 0x2188"),
    **_nops((0x8002EBB0, 0x000420C0), (0x8002EBB4, 0x00822023), (0x8002EBB8, 0x00042080), (0x8002EBBC, 0x00822023), (0x8002EBC0, 0x00042100)),
    0x8002EBE4: (0x00031100, 0x00031023, "negu v0, v1"), 0x8002EBE8: (0x00431021, 0x30422188, "andi v0, v0, 0x2188"),
    **_nops((0x8002EBEC, 0x000210C0), (0x8002EBF0, 0x00431023), (0x8002EBF4, 0x00021080), (0x8002EBF8, 0x00431023), (0x8002EBFC, 0x00021100)),
    0x8002EB90: (0x24060012, 0x24060004, "tipo do objeto"),
    0x8002EC38: (0x0C05111C, 0x00001021, "poeira (efeito 0x1B): o alpha nao tem"),
    0x80031F68: (0x0C05111C, 0x00001021, "poeira (efeito 0x1B): o alpha nao tem"),
    0x80031F9C: (0x24020320, 0x24020320, "numero da poeira, nao animacao"),
    # clarao que segue so para alguns objetos (0x801F4F06): o alpha nao tem, ela para com o clarao
    **{a: (0x90424F06, 0x24020000, "marca do clarao") for a in (0x8003101C, 0x80031E98, 0x80032260, 0x80032358, 0x8003358C)},
    0x8003242C: (0x24420008, 0x24420000, "cor da explosao"), 0x8003266C: (0x24420006, 0x24420000, "cor da explosao"),
    0x8003265C: (0xA0850003, 0xA0800003, "cor da explosao"),
    0x80031F0C: (0x24060010, 0x24060000 | VOICE_THROW, "fala do lancamento"),
    # textura: folha de efeitos dele, (832, 0) no lado 1 e (832, 128) no 2, com a paleta guardada nela (s6 = lado)
    0x800318C8: (0x00161180, 0x24020000 | 0x2D, "pagina (832, 0), aditiva"),
    **{a: (old, 0, "pagina") for a, old in ((0x800318CC, 0x24420200), (0x800318D0, 0x304203FF), (0x800318D4, 0x00021183), (0x800318D8, 0x34420020))},
    0x80031920: (0x00161040, 0x00161340, "paleta"),                      # sll v0, s6, 13
    0x80031924: (0x244201F3, 0x001631C0, "v = lado * 128"),                       # sll a2, s6, 7
    0x80031928: (0x00021180, 0x24C60000 | RING_V, "v do anel"),                   # addiu a2, a2, RING_V
    0x80031930: (0x34420013, 0x34420000 | CLUT, "paleta"),
    0x80031938: (0x240200C0, 0x24C20000, "v do anel"),                            # addiu v0, a2, 0
    0x80031948: (0x240200FF, 0x24C20000 | 0x3F, "v de baixo"),                    # addiu v0, a2, 0x3F
    0x800326C4: (0x3C030001, 0x24030000, "marca de 32 bits que o alpha nao tem"),
    # profundidade: indice = z / 4 no EX2 e z / 8 no alpha
    0x800338E0: (0x00022083, 0x000220C3, "profundidade"), 0x800338E4: (0x2482FF8F, 0x2482FFCF, "profundidade"),
    0x800338E8: (0x2C42050F, 0x2C4203CF, "profundidade"),
}
__file__ = str(Path(__file__).resolve())

if __name__ == "__main__":
    sys.exit(P.main(sys.modules[__name__]))
