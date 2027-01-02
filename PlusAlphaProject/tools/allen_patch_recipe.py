#!/usr/bin/env python3
"""Receita do patch do Allen (mod Character Patches, so no Versus offline): o nivel 3 Justice Fist concentrado, criado para o port.

Ele nao existe em nenhum jogo: pedido do usuario em 2027-01-02, no estilo dos socos do Ralf e do Yashiro do KOF. Comando 214214 com os
tres socos juntos e tres barras; com um ou dois socos, ou sem as tres barras, sai o Justice Fist (421 + soco). Segurando os tres socos
ele fica concentrando por ate HOLD_MAX quadros; a espera nao muda o golpe, so da ao jogador a hora de soltar.

Nada vem do disco do EX2 (EX2_ID = None): as poses sao as do Justice Fist dele, com uma entrada de colisao e um registro de golpe
proprios (OWN, RECORDS). Estado 9, com estes passos em +5:
  0 comeco; 1 preparo (quadros 0 a 10), com o clarao no HOLD; 3 a espera, parado no HOLD, que o usuario escolheu no Model View (la, o
  quadro 3: os dois pes no chao); 2 o soco, a partir do quadro 11, que e a rotina original do Justice Fist forte

O dano fixo e o de quem defende sao do gancho allen_fist.h; o brilho no punho, de allen_fist.c. Nenhum dos dois guarda estado.

  python tools/allen_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/allen_patch_recipe.h
  python tools/allen_patch_recipe.py check               confere guardas, areas livres e o cabecalho gravado
"""
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import ex2_patch as P  # noqa: E402

NAME, PREFIX = "allen", "alp"
HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "allen_patch_recipe.h"
FIGHTER_ID, EX2_ID = 0x07, None
FREE = 0x80049000
STATE, ANIM, JUSTICE = 9, 0x31F, 0x309
REC_FIRST, SPHERE_FIRST = 240, 240
REACH = (0x0D, 0x12)                        # o soco vale do quadro 13 ao 31 (no Justice Fist forte, ate o 27)
# registro 27, o do Justice Fist. 0x1000 em +0xC joga a magia para longe, como o bastao do C. Jack; ele ja tinha
RECORDS = [(27, {1: 0x18,                   # nivel de dano: so para os pontos; quem decide o dano e allen_fist.h
                 3: 0xA9,                   # forca com que o adversario voa: 48 por quadro (0x99 no Justice Fist, 32; com 0xF9, 64, ele saia da tela)
                 7: 5, 8: 0x34,             # faisca dos supers e uma pausa maior no acerto
                 9: 0x40,                   # nao devolve barra
                 12: 0x05, 13: 0x58})]      # defendido tira vida, fim de luta de nivel 3, rebate magia, mesma forca contra qualquer peso
GLOW_BYTES = 2 * 8 * 0x28                   # dois buffers de oito quadrados, para allen_fist.c
# {animacao nova: (a do jogo com as mesmas poses, entrada de colisao)}: registro, esferas 128 e 129 (as do punho dele) e a janela
OWN = {ANIM: (JUSTICE, bytes([REC_FIRST, 255, 255, 128, 129, *[255] * 8, *REACH, 3, 255, 255, 255]))}
OWN_ROOM = GLOW_BYTES
ANIMS = {}
HOLD, LAUNCH, HOLD_MAX, INVINCIBLE = 2, 11, 300, 7
CREEP, SPEED, BRAKE = 0xC0, 0x400, 0x34     # no preparo, na saida e o freio por quadro (o Justice Fist forte: 0xC0, 0x400 e 0x40)
CTR, READER_FIELD, JUSTICE_CTR = 0x1364, 0x1368, 0x134C
COUNTERS = (CTR, READER_FIELD)
WAIT = 0x139C                               # quadros de espera (rascunho dos golpes dele)
VOICE_START, VOICE_PUNCH = 1, 16            # as falas do Fire Force e do Justice Fist
SHEET = []
CONSTS = {"COMMAND": P.command(READER_FIELD, 0x4000, 0xC000, 0x8000, 0x4000, 0xC000, 0x8000, 0x980)}
SYMS = {"STATE": STATE, "ANIM": ANIM, "HOLD": HOLD, "LAUNCH": LAUNCH, "CREEP": CREEP, "WAIT": WAIT, "F_STEP": 0x80159F3C,
        "F_STOP": 0x8015A080, "F_SPEED": 0x80159E90}
OVL_SYMS = {"PUNCH": 0x8004573C}            # o Justice Fist do jogo (estado 3)
DEFINES = {"ALP_STATE": STATE, "ALP_RECORD": REC_FIRST, "ALP_WAIT": WAIT, "ALP_HOLD_MAX": HOLD_MAX, "ALP_GLOW_BYTES": GLOW_BYTES}
CODE_LABELS = ("decide", "specials", "fist", "face", "held")
ASM = P.decision([{"state": STATE, "ctr": CTR, "command": "COMMAND", "bars": 3, "three": 0x980, "clear": (JUSTICE_CTR,)}],
                 READER_FIELD) + P.dispatch({STATE: "fist"}) + f"""
fist:
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    lbu   v1, 5(s0)
    ori   v0, zero, 2
    beqz  v1, f_start
    nop
    beq   v1, v0, f_punch
    ori   v0, zero, 3
    beq   v1, v0, f_wait
    nop
f_wind:
    lh    v1, 0x1da(s0)
    ori   v0, zero, HOLD
    bne   v1, v0, f_adv             # o clarao saiu no HOLD: segurando, ele espera aqui
    nop
    jal   held
    move  a0, s0
    beqz  v0, f_adv
    ori   v0, zero, 3
    sb    v0, 5(s0)
    sw    zero, WAIT(s0)
    jal   F_ZERO
    move  a0, s0
    b     f_end
    nop
f_adv:
    jal   F_ADV
    move  a0, s0
    jal   F_STEP
    move  a0, s0
    jal   F_STOP
    move  a0, s0
    lh    v1, 0x1da(s0)
    ori   v0, zero, HOLD
    beq   v1, v0, f_flash
    slti  v0, v1, LAUNCH
    bnez  v0, f_end
    nop
f_go:
    ori   v0, zero, 2
    sb    v0, 5(s0)
    ori   v0, zero, {SPEED}
    sw    v0, 0x40(s0)
    addiu v0, zero, {-BRAKE}
    sw    v0, 0x44(s0)
    jal   F_SPEED
    move  a0, s0
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    ori   a2, zero, {VOICE_PUNCH}
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    b     f_end
    nop
f_punch:                            # o passo 2 do Justice Fist forte (+0x1518 = 2)
    jal   PUNCH
    move  a0, s0
    b     f_end
    nop
f_wait:
    lw    v1, WAIT(s0)
    nop
    addiu v1, v1, 1
    sw    v1, WAIT(s0)
    sltiu v0, v1, {HOLD_MAX}
    beqz  v0, f_release
    nop
    jal   held
    move  a0, s0
    beqz  v0, f_release
    nop
    b     f_end                     # parado no quadro HOLD e virado para o mesmo lado, mesmo que o adversario pule por cima
    nop
f_release:
    ori   v0, zero, 1
    sb    v0, 5(s0)
    ori   v0, zero, CREEP
    sw    v0, 0x40(s0)
    jal   F_SPEED
    move  a0, s0
    b     f_adv                     # o resto do golpe comeca neste mesmo quadro
    nop
f_flash:
    lw    v0, 0x68(s0)              # as outras duas barras (o clarao gasta uma), com as condicoes do jogo
    ori   v1, zero, 0xff
    lbu   v0, 0x1514(v0)
    nop
    beq   v0, v1, f_light
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    nop
    beqz  v0, f_light
    lbu   v0, 0x1515(s0)
    nop
    sltiu v1, v0, 0x64
    beqz  v1, f_pay
    addiu v0, v0, -0x64
    move  v0, zero
f_pay:
    sb    v0, 0x1515(s0)
f_light:
    ori   v0, zero, 3               # o clarao do nivel 3 e vermelho
    sb    v0, 0x1516(s0)
    jal   super_fx
    move  a0, s0
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    ori   a2, zero, {VOICE_START}
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
f_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
f_start:
    ori   v0, zero, 1
    sb    v0, 5(s0)
    sb    zero, 0x1513(s0)
    sw    zero, WAIT(s0)
    ori   v0, zero, 2
    sb    v0, 0x1518(s0)
    ori   v0, zero, 0xff
    sb    v0, 0x1519(s0)
    ori   v0, zero, {INVINCIBLE}
    sb    v0, 0x151a(s0)
    sb    v0, 0x151c(s0)
    jal   face
    move  a0, s0
    lhu   v0, 0x70(s0)
    nop
    andi  v0, v0, 0xffe7
    sh    v0, 0x70(s0)
    jal   F_ZERO
    move  a0, s0
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    lhu   v1, 8(v1)
    sh    v0, 0x12(s0)
    sh    v1, 0x1a(s0)
    move  a0, s0
    jal   F_SETANIM
    ori   a1, zero, ANIM
    ori   v0, zero, {CREEP}
    sw    v0, 0x40(s0)
    jal   F_SPEED
    move  a0, s0
    b     f_wind
    nop
face:                               # vira para o adversario, com a marca do lado, como o Fire Force
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    jal   F_TURN
    ori   a1, zero, 0x800
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, c_side
    ori   v0, v1, 4
    andi  v0, v1, 0xfffb
c_side:
    sh    v0, 0x70(s0)
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
held:                               # v0 = 1 com os tres socos seguros; o computador nao espera
    lhu   v0, 0x70(a0)
    lhu   v1, 0x1500(a0)
    andi  v0, v0, 2
    bnez  v0, h_no
    andi  v1, v1, 0x980
    xori  v1, v1, 0x980
    jr    ra
    sltiu v0, v1, 1
h_no:
    jr    ra
    move  v0, zero
""" + P.ASM_SUPER_FX
ENTRIES = [(0x80043004, "decide", 0x80044994, "ptr"), (0x80043008, "specials", 0x80044EDC, "ptr")]
UNITS, TABLES, CALLS, GLOBALS, EXTRA_FIELDS, OVERRIDES = [], {}, {}, {}, {}, {}
__file__ = str(Path(__file__).resolve())

if __name__ == "__main__":
    sys.exit(P.main(sys.modules[__name__]))
