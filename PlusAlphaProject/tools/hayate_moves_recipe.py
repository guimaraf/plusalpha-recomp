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
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import ex2_hits as H  # noqa: E402
import ex2_moves_recipe as M  # noqa: E402
import ex2_translate as T  # noqa: E402
from ex2_moves_recipe import A, ASM_COMMON, C, CALLS, EX2_BASE, EXE, EXTRA_FIELDS, GLOBALS, SP, X, RecipeError, u32  # noqa: E402,F401

NAME, PREFIX = "hayate", "hm"
TITLE = "Golpes do Hayate: rotinas e tabelas novas do overlay da Hokuto, so no lado dele."
HEADER_PATH = TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "hayate" / "hayate_moves_recipe.h"
EX2_ID, SLOT = 0x1E, 0x01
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

# Movimentacao: 11 palavras do bloco da entrada 0x30 (andar, pulos), nos dois jogos na mesma ordem
MOTION, MOTION_EX2 = 0x80044838, 0x8002D9B4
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
ASM_CONSTS = {**M.gb_ball(7, 0x06), "SUPER_LIMIT": SUPER_LIMIT, "SUPER_FROM_SPECIAL": SUPER_FROM_SPECIAL, "OROCHI_DONE": OROCHI_DONE}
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

ASM = ASM_COMMON + """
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
OVERRIDES, ANIM_MAP, TABLE_LOCALS = {}, False, {}
DEFINES = [f"#define HM_OROCHI_DONE 0x{OROCHI_DONE:X}u   /* u16 no lutador: dano ja tirado pelo Orochi-Fujin */",
           f"#define HM_VOICE_AREA 0x{VOICE_AREA:08X}u",
           f"#define HM_WAVES_AREA 0x{WAVES_AREA:08X}u   /* pacotes dos efeitos (hayate_effects.c) */",
           f"#define HM_WAVES_BYTES 0x{WAVES_BYTES:X}u"]


def symbols(d):
    """Enderecos do overlay do slot que o ASM cita (d = deslocamento do lado)."""
    return {"SPECIALS": SPECIALS + d, "THROWS": THROWS + d}


def patches(where, labels):
    """[(endereco no lado 1, palavra nova, palavra original no lado 1)]: as que ligam tudo vem por ultimo."""
    out = [(SPECIALS + 4 * k, where[n], SPECIALS_OLD[k]) for k, n in enumerate(SPECIAL_UNITS)]
    out += [(THROWS + 4 * k, where[n], THROWS_OLD[k]) for k, n in enumerate(THROW_UNITS)]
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
