#!/usr/bin/env python3
"""Receita do patch do Zangief (mod Character Patches, so no Versus offline): a Daikaku, do Darun do EX2, com soco medio + chute fraco.

Golpe especial (estado 9), no chao, sem gastar barra. A animacao 0x329 do Darun entra sem o avanco do corpo (STILL): os dois tem o mesmo esqueleto. Ela
tem 30 quadros: o golpe vale nos 11 primeiros, e os 19 restantes sao a recuperacao.

O registro de golpe e o do EX2 (63), com dois bits que o motor do alpha ja conhece (campo +0xC):
  0x1000  apaga a magia que encostar nos pontos de ataque, como o Lariat do Darun (tirado: a magia se desfaz no peito dele)
  0x0080  nao acerta o corpo, so o golpe do adversario (o do contragolpe da Hokuto; 0x8012254C)

O contragolpe do motor interromperia o adversario, e nao e isso que o golpe faz: o grupo do registro ja comeca marcado como usado
(+0x1519 = BLIND), e o motor pula esse contato. Quem defende e o gancho zangief_daikaku.h, antes do dano. E um parry: cada aperto defende
um acerto, de golpe ou de magia. Com USED = 1 ele fica livre assim que a pausa acaba, e a decisao ja aceita outro aperto na pausa.

  python tools/zangief_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/zangief_patch_recipe.h
  python tools/zangief_patch_recipe.py check               confere guardas, areas livres e o cabecalho gravado
"""
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import ex2_patch as P  # noqa: E402

NAME, PREFIX = "zangief", "zgp"
HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "zangief_patch_recipe.h"
FIGHTER_ID, EX2_ID = 0x0F, 0x17             # o golpe vem do Darun do EX2
FREE = 0x80047800
ANIMS = {0x329: 0x331}
STILL = True                                # o Darun avanca 120 com o quadril nos dois primeiros quadros; aqui ele fica no lugar
STATE = 9
REC_FIRST, SPHERE_FIRST, BODY_FIRST = 240, 240, 240
REACTION = 0x00                             # a 0x57 do EX2 nao existe no alpha; nunca e usada aqui
RECORDS = [(63, {0: REACTION, 13: 0x40})]    # sem o bit 0x1000: a magia chega ao corpo, e quem a desfaz e a defesa
BLIND = 0                                   # grupo do registro 63 (4 bits baixos do byte 4)
BUTTONS, OTHERS = 0x500, 0xFC0              # soco medio + chute fraco, e mais nenhum dos seis botoes
ACTIVE = 11                                 # quadros em que ele defende: os mesmos dos pontos de ataque (entrada de colisao do EX2)
USED = 0x148C                               # campo do lutador: 1 = este aperto ja defendeu
PARRY = USED + 1                            # 1 = a pausa de agora e de um parry (a magia de varios acertos espera)
BALL = USED + 2                             # 1 = ele aparou uma magia que ainda esta viva (ela nao anda)
VOICE = 8                                   # a fala dele no Double Lariat (no EX2, outra)
COUNTERS = (USED, PARRY, BALL)
USE_READER = False

SHEET, CONSTS, DATA, UNITS, TABLES, CALLS, GLOBALS, EXTRA_FIELDS, OVERRIDES = [], {}, {}, [], {}, {}, {}, {}, {}
SYMS = {"STATE": STATE, "ANIM": ANIMS[0x329], "BLIND": BLIND, "BUTTONS": BUTTONS, "OTHERS": OTHERS, "VOICE": VOICE, "USED": USED, "PARRY": PARRY}
DEFINES = {"ZGP_STATE": STATE, "ZGP_ACTIVE": ACTIVE, "ZGP_USED": USED, "ZGP_PARRY": PARRY, "ZGP_BALL": BALL}     # para zangief_daikaku.h
CODE_LABELS = ("decide", "specials", "daikaku")
# A decisao: os dois botoes apertados com ate um quadro de diferenca (a folga do Guard Break, 0x80158E74). O computador nao usa o golpe.
ASM = """
decide:
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    sw    s0, 0x10(sp)
    move  s0, a0
    lhu   v0, 0x70(s0)
    lhu   v1, 0x1500(s0)
    andi  v0, v0, 2
    bnez  v0, d_old
    lhu   a0, 0x1502(s0)
    lhu   a1, 0x1504(s0)
    xor   v0, v1, a0
    and   v0, v0, v1
    xor   a2, a0, a1
    and   a2, a2, a0
    or    v0, v0, a2
    andi  v0, v0, OTHERS
    xori  v0, v0, BUTTONS
    bnez  v0, d_old
    lbu   v1, 0x1513(s0)
    ori   v0, zero, 3
    beq   v1, v0, d_old
    lhu   v0, 0x1512(s0)            # modo e postura
    lbu   v1, 0x1517(s0)
    andi  v0, v0, 0xff
    xori  v0, v0, 0x13
    xori  v1, v1, STATE
    or    v0, v0, v1
    bnez  v0, d_ask
    lbu   v0, USED(s0)
    nop
    bnez  v0, d_go                  # acabou de defender: outro parry, sem esperar a pausa
    nop
d_ask:
    move  a0, s0
    ori   a1, zero, 6
    jal   F_PERM
    ori   a2, zero, STATE
    beqz  v0, d_old
    nop
d_go:
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    sb    zero, USED(s0)
    ori   v0, zero, STATE
    sb    v0, 0x1517(s0)
    b     d_leave
    sb    zero, 0x1518(s0)
d_old:
    jal   OLD_DECIDE
    move  a0, s0
d_leave:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
""" + P.dispatch({STATE: "daikaku"}) + """
daikaku:                            # o estado 9 do Darun do EX2 (0x80030004), com a partida do Guard Break dele no alpha
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    move  s0, a0
    sw    ra, 0x14(sp)
    lbu   v0, USED(s0)
    ori   v1, zero, 1
    beq   v0, v1, dk_free           # defendeu: livre
    lbu   v0, 5(s0)
    nop
    bnez  v0, dk_run
    nop
    sb    v1, 5(s0)
    sb    zero, 0x1513(s0)
    sb    zero, PARRY(s0)           # a pausa do parry anterior acabou
    jal   F_TURN
    ori   a1, zero, 0x800
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, dk_side
    ori   v0, v1, 4
    andi  v0, v1, 0xfffb
dk_side:
    andi  v0, v0, 0xffe7
    sh    v0, 0x70(s0)
    ori   v1, zero, BLIND
    sb    v1, 0x1519(s0)
    jal   F_ZERO
    move  a0, s0
    move  a0, s0
    jal   F_SETANIM
    ori   a1, zero, ANIM
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    lhu   v1, 8(v1)
    sh    v0, 0x12(s0)
    sh    v1, 0x1a(s0)
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    ori   a2, zero, VOICE
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    b     dk_end
    nop
dk_run:
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, dk_end
    nop
dk_free:
    sb    zero, PARRY(s0)
    jal   F_POSTURE
    move  a0, s0
dk_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
"""
ENTRIES = [(0x80043004, "decide", 0x80044614, "ptr"), (0x80043008, "specials", 0x80044C1C, "ptr")]
__file__ = str(Path(__file__).resolve())

if __name__ == "__main__":
    sys.exit(P.main(sys.modules[__name__]))
