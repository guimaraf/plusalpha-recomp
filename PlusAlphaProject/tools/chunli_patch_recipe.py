#!/usr/bin/env python3
"""Receita do patch da Chun-Li (mod Character Patches, so no Versus offline): o super Hazan Tenshokyaku (214214 + chute), do EX2.

O que entra (docs/PATCHES.md):
  - a rotina do golpe (estado 6 do overlay do EX2) e o leitor do comando (executavel do EX2), traduzidos instrucao por
    instrucao para o motor do alpha;
  - as animacoes 0x32E, 0x32F e 0x330 do EX2, com os mesmos ids (o banco da Chun-Li no alpha termina na 0x32D);
  - os quatro registros de golpe (com o dano de HAZAN_LEVEL) e as oito esferas que elas usam, em vagas livres da secao 6;
  - o Tenshoukyaku (28 + chute, especial sem barra), que nao existe no EX2: tres animacoes com as poses do Hazan e golpes proprios;
  - o Kiko-Sho-Goku (236236 + tres socos, nivel 3), do EX2: rotina, bola (chunli_goku_ball.py) e oito registros de golpe;
  - o Kikoken (41236 + soco), da serie Alpha: a bola do Hadou-Ken do Ryu refeita (chunli_kikoken_ball.py), com a animacao 0x30E;
  - o ultimo acerto do Kiko-Sho dela (KIKOSHO), que deixa o adversario perto e acertavel no ar, para o Hazan ligar.
Codigo, comando, registros de animacao, poses e entradas de colisao ficam na folga entre o overlay dela e o PAC. No overlay so
mudam tres palavras: as entradas da decisao de comando e do despacho dos especiais e a rotina do objeto do Kiko-Sho. O resto dela nao muda.

Nada dos discos e guardado: as animacoes e os golpes sao lidos do disco do EX2 do jogador pelo plugin (ex2_move_build). O
cabecalho tem as palavras novas, posicoes, CRCs e as palavras originais que servem de guarda.

  python tools/chunli_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/chunli_patch_recipe.h
  python tools/chunli_patch_recipe.py check               confere guardas, area livre e o cabecalho gravado
"""
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view"), str(TOOLS_DIR / "model_view2")]
import ex2_anims as A  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_hits as H  # noqa: E402
import ex2_moves_recipe as M  # noqa: E402
import ex2_to_alpha as C  # noqa: E402
import ex2_translate as T  # noqa: E402
import formats as F  # noqa: E402
import sagat_special_recipe as SP  # noqa: E402  (montador)
import chunli_goku_ball as B  # noqa: E402  (desenho da bola do Kiko-Sho-Goku)
import chunli_kikoken_ball as K  # noqa: E402  (magia do Kikoken)

HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "chunli_patch_recipe.h"
FIGHTER_ID = EX2_ID = 0x0E
OVL_BASE, SIDE_DELTA, PAC_BASE = 0x80043000, 0x49A00, 0x8004E800
FREE = 0x80049800                           # fim do ultimo setor lido do overlay; a folga vai ate o PAC
E_DECIDE, E_SPECIALS = OVL_BASE + 4, OVL_BASE + 8           # entradas 1 e 2 do overlay
OLD_DECIDE, OLD_SPECIALS = 0x80044A30, 0x80044E0C

STATE = 6                                   # estado do golpe (o do EX2; a tabela do alpha usa 0 a 5)
ANIMS = (0x32E, 0x32F, 0x330)
ANIM_FIRST_FREE = 0x32E
UNIT = T.Unit("hazan", 0x8002F6E4, 0x8002F9AC)
JUMP_TABLE = 0x80033D38                     # cinco subestados
GOKU_RECS = (1, 9, 10, 11, 12, 13, 14, 15)  # registros do EX2 dos oito acertos do Kiko-Sho-Goku, nesta ordem
HAZAN_RECS = (76, 77, 78, 79)
REC_FIRST = 232                             # vagas seguidas: as oito do Goku e as quatro do Hazan (240 a 243)
REC_SLOTS = (240, 241, 242, 243)            # as do Hazan
SPHERE_FIRST = 240                          # vagas das esferas 129 a 136

# 214214 + chute: 6 passos e a mascara dos chutes. A primeira metade da tabela e o tipo do leitor, um indice da tabela de
# rotinas do executavel (0x801B30F0). O EX2 le este comando com o tipo 0x0D, que o alpha nao tem: aceita o chute uma direcao antes
# e da um quadro a mais por direcao. A rotina dele vem traduzida (reader); o ponteiro para ela fica num campo do lutador
# (READER_FIELD, o contador de um comando que ela nao tem) e o tipo e o indice que cai nele.
COMMAND = (0x00060000, 0xC0004000, 0x40008000, 0x8000C000, 0x00000640)
READERS, READER_FIELD = 0x801B30F0, 0x1360
PLAYER, PLAYER_STEP = 0x801D4EA0, 0x1528
READER = T.Unit("reader", 0x801A5E84, 0x801A6058, {4: "F", 5: "P", 6: "P"})
READER_CALLS = {0x801A63B4: 0x80158F58, 0x801A6870: 0x801592AC}      # direcao e botao do passo atual
READER_TIME = {a: (0x24020009, 0x2402000B, "tempo do tipo 0x0D") for a in (0x801A5F10, 0x801A5F50, 0x801A5FC4)}
EX2_EXE, EX2_EXE_LOAD = "SLUS_011.05", 0x80130000
HAZAN_LEVEL = 1                             # nivel de dano de cada acerto (no EX2, 2): 39 no total em vez de 56 (2026-12-29)

# Kiko-Sho-Goku (236236 + tres socos, tres barras), do EX2 (estado 0 com +0x17B0 = 1): estado proprio, com a animacao do Kiko-Sho, que
# e a mesma nos dois jogos, e a bola do EX2 no objeto do Kiko-Sho (tipo 4) marcado com GOKU_MARK em +0x10BF.
GOKU_STATE, GOKU_MARK = 8, 2
GOKU_COMMAND = (0x00060000, 0x60004000, 0x40002000, 0x20006000, 0x00000980)     # como o COMMAND, com o leitor do EX2
E_BALL, OLD_BALL = OVL_BASE + 0x3C, 0x800490B8               # par (tipo 4, rotina) do cabecalho do overlay
GOKU = {"G_RADIUS": 0x200, "G_FADE": -0x10, "G_LIFE": 0x1F, "G_HITS": 8, "G_REARM": 4, "G_UP": -0x120, "G_SLOW": 0x26, "G_INV": 0x14,
        "G_FLASH": 0xA, "G_BALL": 0xE, "RADIUS": 0xEC0, "VOICE_CHARGE": 3, "VOICE_BALL": 4}
GOKU_LEVELS = (5, 4, 4, 4, 4, 4, 4, 5)      # nivel de dano de cada acerto (no EX2, 5 5 4 4 4 4 4 6): 129 de 200, ate 65% como no Hayate
LEVELS = GOKU_LEVELS + (HAZAN_LEVEL,) * 4

# Kikoken (41236 + soco), da serie Alpha: magia sem barra. A bola e a do Hadou-Ken do Ryu refeita (chunli_kikoken_ball.py) com a cor do
# Kiko-Sho, no mesmo objeto tipo 4 com outra marca. A animacao e a 0x30E dela sem a pausa: as poses sao as dela, sem copia.
KIKOKEN_STATE, KIKOKEN_MARK, KIKOKEN_ANIM = 9, 3, 0x334
KIKOKEN_COMMAND = (0x00050000, 0xC0008000, 0x60004000, 0x09802000)              # como o COMMAND, com o leitor do EX2
KIKOKEN_FRAMES = (0, 1, 2, 3, 4, *range(6, 56))      # da 0x30E; o lancamento e o 14, aqui o 13. Com 44 quadros o usuario achou rapida
KIKOKEN_REC_FIRST = 250
KIKOKEN_HIT = bytes.fromhex("08049099900600050143000313400608")                 # registros 26 a 28 do Ryu (iguais): o Hadou-Ken
KIKOKEN = {"K_HANDS": 9, "K_THROW": 13, "K_BAR": 3, "VOICE_KIKOKEN": 10}

# Ultimo acerto do Kiko-Sho (registro 61 do alpha): {byte: (original, novo)}. O original e igual ao do EX2, onde o link tambem nao
# acerta: a reacao 0x14 quase nao pode ser acertada no ar e o adversario voa a 21 por quadro. A 0x0E e a dos golpes que seguem
# acertando; o byte 3 e a forca do lancamento e o 5, a subida (8 = vertical).
KIKOSHO_REC = 61
KIKOSHO = {0: (0x14, 0x0E), 3: (0xC9, 0xA9), 5: (0x06, 0x07)}

# Tenshoukyaku (28 + chute), da serie Alpha: especial antiaereo, sem barra. Nao existe no EX2: e uma volta so do Hazan (dois chutes),
# com as poses dele, e a subida do Flash Kick do Guile do alpha (0x80044D98). Comando: o leitor de carga do jogo (tipo 3).
TENSHO_STATE = 7
TENSHO_COMMAND = (0x00020003, 0x10004000, 0x00310640)        # tipo 3, dois passos: baixo por 0x31 quadros, cima + chute
TENSHO_ANIMS = (0x331, 0x332, 0x333)        # fraco, medio e forte: o mesmo registro de animacao, com golpes diferentes
TENSHO_FRAMES = [(0x32E, k) for k in (0, 1, 2, 3, 4, *range(13, 21))] + [(0x330, k) for k in (*range(1, 11), *range(12, 54, 2))]
TENSHO_WINDOWS = ((5, 5, 0x03), (14, 4, 0x4C))                # (quadro, duracao, esferas | registro << 6) de cada chute
TENSHO_SPHERES = (129, 130, 135, 136)       # do EX2; as mesmas vagas do Hazan
TENSHO_REC_FIRST = 244                      # dois registros por forca, 244 a 249
TENSHO_LEVELS = ((2, 2), (2, 3), (3, 3))    # nivel de dano de cada chute, por forca
# Os 16 numeros de cada chute partem dos do primeiro chute do Hazan (registro 76 do EX2), ajustados: nao saem do disco do jogador.
TENSHO_KICKS = (bytes.fromhex("0d003090000700056101c80205680700"), bytes.fromhex("0e003099010600056101000405680700"))
TENSHO = {"T_INV": 9, "T_TAKEOFF": 4, "T_AIR": 6, "T_GRAVITY": 0xFFFE, "T_BAR": 5, "T_LAND": 13}   # T_LAND: ate 13, o ultimo quadro da queda (0x10C); mais que isso a prende no chao
TENSHO_RISE = (0x220, 0x254, 0x288)         # velocidade de subida por forca, em 1/16 por quadro; no forte a cabeca encosta na barra de vida
TENSHO_DRIFT = (0xC0, 0xCC, 0xD8)           # para a frente; perde 8 por quadro no ar, entao quem sobe mais parte com mais
VOICE_START, VOICE_KICK = 10, 2             # falas da Chun-Li do alpha (as do chute do Senretsu-Kyaku); no EX2 a do comeco e a 9

SYMS = {**M.EXE, "OLD_DECIDE": OLD_DECIDE, "OLD_SPECIALS": OLD_SPECIALS, "OLD_BALL": OLD_BALL, "CTR": 0x1358, "STATE": STATE,
        "READER_FIELD": READER_FIELD, "VOICE_KICK": VOICE_KICK, "ANIM_KICK": 0x330, "T_STATE": TENSHO_STATE, "T_CTR": 0x135C,
        "T_ANIM": TENSHO_ANIMS[0], **TENSHO, "G_STATE": GOKU_STATE, "G_MARK": GOKU_MARK, "G_CTR": 0x1364, "G_REC": REC_FIRST, **GOKU,
        "K_STATE": KIKOKEN_STATE, "K_MARK": KIKOKEN_MARK, "K_ANIM": KIKOKEN_ANIM, "K_CTR": 0x1368, **KIKOKEN,
        "F_SLOT": 0x80123CA8, "F_BALL": 0x8014E3C4}
ASM = """
# Entrada 1 do overlay. O comando do Hazan e lido antes dos outros, em todos os quadros; se nao sair, segue a decisao dela.
decide:
    addiu sp, sp, -0x28
    sw    ra, 0x24(sp)
    sw    s0, 0x20(sp)
    move  s0, a0
    lbu   v0, 0x1512(s0)            # o Tenshoukyaku nao cancela em nada, nem na queda: a marca de acerto sai antes das decisoes
    ori   v1, zero, 0x13
    bne   v0, v1, read
    lbu   v0, 0x1517(s0)
    ori   v1, zero, T_STATE
    bne   v0, v1, read
    lhu   v0, 0x70(s0)
    nop
    andi  v0, v0, 0xBFFF
    sh    v0, 0x70(s0)
    lbu   v0, 0x1521(s0)
    nop
    andi  v0, v0, 0x7f
    sb    v0, 0x1521(s0)
read:
    lui   v0, %hi(reader)
    addiu v0, v0, %lo(reader)
    sw    v0, READER_FIELD(s0)
    ori   v0, zero, G_STATE         # Goku antes do Kiko-Sho: com tres barras e os tres socos juntos (regra do Tiger Storm do Sagat)
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, G_CTR
    lui   a2, %hi(G_COMMAND)
    addiu a2, a2, %lo(G_COMMAND)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, hazan_cmd
    lbu   v1, 0x1513(s0)
    ori   v0, zero, 3
    beq   v1, v0, hazan_cmd
    lbu   v0, 0x1515(s0)
    nop
    sltiu v0, v0, 0x96
    beqz  v0, three
    lui   v0, 0x801d
    lhu   v0, 0x7894(v0)
    nop
    andi  v0, v0, 0x2000
    beqz  v0, hazan_cmd
    nop
three:
    lhu   v0, 0x70(s0)              # lutador do computador: o combinador ja decidiu
    nop
    andi  v0, v0, 2
    bnez  v0, goku_go
    lhu   v0, 0x1504(s0)
    lhu   v1, 0x1502(s0)
    lhu   a0, 0x1500(s0)
    xor   v0, v0, v1
    xor   v1, v1, a0
    or    v0, v0, v1
    andi  v0, v0, 0x980
    xori  v0, v0, 0x980
    bnez  v0, hazan_cmd
    nop
goku_go:
    move  a0, s0
    ori   a1, zero, 0xF
    jal   F_PERM
    ori   a2, zero, G_STATE
    beqz  v0, hazan_cmd
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, G_STATE
    sb    v0, 0x1517(s0)
    sw    zero, G_CTR(s0)
    sw    zero, 0x1340(s0)          # os contadores dos 236236 dela
    b     strength
    sw    zero, 0x1350(s0)
hazan_cmd:
    ori   v0, zero, STATE
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, CTR
    lui   a2, %hi(COMMAND)
    addiu a2, a2, %lo(COMMAND)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, charge
    lbu   v1, 0x1513(s0)            # no ar: nao sai
    ori   v0, zero, 3
    beq   v1, v0, charge
    lbu   v0, 0x1515(s0)            # uma barra, ou o atalho de depuracao do jogo
    nop
    sltiu v0, v0, 0x32
    beqz  v0, allowed
    lui   v0, 0x801d
    lhu   v0, 0x7894(v0)
    nop
    andi  v0, v0, 0x2000
    beqz  v0, charge
    nop
allowed:
    move  a0, s0                    # 0xF: cancela normal, especial e super que acertaram, como os supers dela
    ori   a1, zero, 0xF
    jal   F_PERM
    ori   a2, zero, STATE
    beqz  v0, charge
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, STATE
    sb    v0, 0x1517(s0)
    sw    zero, CTR(s0)
strength:
    lbu   v0, 0x18(sp)
    nop
    sb    v0, 0x1518(s0)
    lw    ra, 0x24(sp)
    lw    s0, 0x20(sp)
    jr    ra
    addiu sp, sp, 0x28
charge:                             # o Tenshoukyaku, lido tambem em todos os quadros, por causa da carga
    ori   v0, zero, T_STATE
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, T_CTR
    lui   a2, %hi(T_COMMAND)
    addiu a2, a2, %lo(T_COMMAND)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, stock
    lbu   v1, 0x1513(s0)
    ori   v0, zero, 3
    beq   v1, v0, stock
    move  a0, s0                    # 6: a permissao dos especiais dela
    ori   a1, zero, 6
    jal   F_PERM
    ori   a2, zero, T_STATE
    beqz  v0, stock
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, T_STATE
    sb    v0, 0x1517(s0)
    ori   a0, zero, T_BAR
reward:                             # a0 = a barra que os especiais dela dao
    lw    v0, 0x68(s0)
    ori   v1, zero, 0xff
    lbu   v0, 0x1514(v0)
    nop
    beq   v0, v1, strength
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    nop
    beqz  v0, strength
    lbu   v0, 0x1515(s0)
    nop
    addu  v0, v0, a0
    sltiu v1, v0, 0x97
    bnez  v1, gain
    nop
    ori   v0, zero, 0x96
gain:
    b     strength
    sb    v0, 0x1515(s0)
stock:                              # a decisao dela vem antes do Kikoken: um 236236 com o 4 antes tem de dar o Kiko-Sho
    jal   OLD_DECIDE
    move  a0, s0
    ori   v0, zero, K_STATE
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, K_CTR
    lui   a2, %hi(K_COMMAND)
    addiu a2, a2, %lo(K_COMMAND)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, leave
    lbu   v1, 0x1513(s0)
    ori   v0, zero, 3
    beq   v1, v0, leave
    lhu   v0, 0x70(s0)              # uma magia por vez: as duas vagas do lado tem de estar livres
    nop
    andi  v0, v0, 1
    sll   v1, v0, 4                 # 0x2188 por lado: ((lado * 67) * 16 + lado) * 8
    addu  v1, v1, v0
    sll   v1, v1, 2
    subu  v1, v1, v0
    sll   v1, v1, 4
    addu  v1, v1, v0
    sll   v1, v1, 3
    lui   v0, 0x801e
    addu  v1, v1, v0
    lbu   v0, -0xea8(v1)
    lbu   v1, 0x21c(v1)
    nop
    or    v0, v0, v1
    bnez  v0, leave
    move  a0, s0
    ori   a1, zero, 6
    jal   F_PERM
    ori   a2, zero, K_STATE
    beqz  v0, leave
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, K_STATE
    sb    v0, 0x1517(s0)
    sw    zero, K_CTR(s0)
    b     reward
    ori   a0, zero, K_BAR
leave:
    lw    ra, 0x24(sp)
    lw    s0, 0x20(sp)
    jr    ra
    addiu sp, sp, 0x28
# Entrada 2: o estado novo; os outros seguem o despacho dela.
specials:
    lbu   v0, 0x1517(a0)
    ori   v1, zero, STATE
    beq   v0, v1, new_state
    ori   v1, zero, T_STATE
    beq   v0, v1, tensho
    ori   v1, zero, G_STATE
    beq   v0, v1, goku
    ori   v1, zero, K_STATE
    beq   v0, v1, throw
    nop
    j     OLD_SPECIALS
    nop
new_state:
    j     hazan
    nop
# Troca de animacao com a fala do ultimo chute.
setanim:
    ori   v0, zero, ANIM_KICK
    bne   a1, v0, plain
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    a0, 0x14(sp)
    lhu   a1, 0x70(a0)
    lbu   a0, 2(a0)
    ori   a2, zero, VOICE_KICK
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    lw    ra, 0x1c(sp)
    lw    a0, 0x14(sp)
    ori   a1, zero, ANIM_KICK
plain:
    j     F_SETANIM
    addiu sp, sp, 0x20
# Tenshoukyaku: sai do chao, sobe com os dois chutes e cai; subestados 0 a 3, como o Flash Kick.
tensho:
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    lbu   v1, 5(s0)
    ori   v0, zero, 1
    beqz  v1, t_start
    nop
    beq   v1, v0, t_ground
    ori   v0, zero, 2
    beq   v1, v0, t_air
    ori   v0, zero, 3
    beq   v1, v0, t_land
    nop
t_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
t_start:
    sb    v0, 5(s0)
    ori   v0, zero, 0xff
    sb    v0, 0x1519(s0)
    ori   v0, zero, T_INV
    sb    v0, 0x151a(s0)
    sb    v0, 0x151c(s0)
    sb    zero, 0x1513(s0)
    sw    zero, 0x145c(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v1, v1, 0xffe7
    jal   F_ZERO
    sh    v1, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    lhu   v1, 8(v1)
    sh    v0, 0x12(s0)
    sh    v1, 0x1a(s0)
    move  a0, s0
    jal   F_TURN
    ori   a1, zero, 0x800
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, t_face
    ori   v0, v1, 4
    andi  v0, v1, 0xfffb
t_face:
    sh    v0, 0x70(s0)
    lbu   v0, 0x1518(s0)
    lui   v1, %hi(T_DRIFT)
    addiu v1, v1, %lo(T_DRIFT)
    sll   v0, v0, 2
    addu  v1, v1, v0
    lw    v0, 0(v1)
    addiu v1, zero, -8
    sw    v1, 0x44(s0)
    move  a0, s0
    jal   F_VEL
    sw    v0, 0x40(s0)
    lbu   a1, 0x1518(s0)
    move  a0, s0
    jal   F_SETANIM
    addiu a1, a1, T_ANIM
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    ori   a2, zero, VOICE_KICK
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    b     t_end
    nop
t_ground:
    lh    v1, 0x1da(s0)
    ori   v0, zero, T_TAKEOFF
    bne   v1, v0, t_move
    ori   v0, zero, 2
    sb    v0, 5(s0)
    lbu   v0, 0x1518(s0)
    lui   v1, %hi(T_RISE)
    addiu v1, v1, %lo(T_RISE)
    sll   v0, v0, 2
    addu  v1, v1, v0
    lw    v0, 0(v1)
    lui   v1, T_GRAVITY
    sw    v0, 0x2c(s0)
    sw    v1, 0x38(s0)
t_move:
    jal   F_INTEG
    move  a0, s0
    jal   F_ADV
    move  a0, s0
    b     t_end
    nop
t_air:
    lh    v1, 0x1da(s0)
    ori   v0, zero, T_AIR
    bne   v1, v0, t_fly
    ori   v0, zero, 3
    sb    v0, 0x1513(s0)
t_fly:
    jal   F_INTEG
    move  a0, s0
    jal   F_ADV
    move  a0, s0
    move  a0, s0
    ori   a1, zero, 0x12
    jal   F_LANDBONE
    addiu a2, zero, -0x60
    beqz  v0, t_end
    ori   v0, zero, 3
    sb    v0, 5(s0)
    jal   F_ZERO
    move  a0, s0
    move  a0, s0
    jal   F_SETANIM
    ori   a1, zero, 0x10c
    b     t_end
    nop
t_land:
    jal   F_ADV
    move  a0, s0
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, T_LAND
    bnez  v0, t_end
    move  a0, s0
    jal   F_RECOVER
    ori   a1, zero, 0x11
    b     t_end
    nop
# Kiko-Sho-Goku: a rotina do Kiko-Sho dela (0x80044E44) com a preparacao mais lenta depois da bola e o gasto de tres barras.
goku:
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    lbu   v1, 5(s0)
    ori   v0, zero, 1
    beqz  v1, g_start
    nop
    bne   v1, v0, g_hold
    nop
g_charge:
    jal   F_ADV
    move  a0, s0
    lh    v1, 0x1da(s0)
    ori   v0, zero, G_FLASH
    bne   v1, v0, g_release
    lw    v0, 0x68(s0)              # as outras duas barras (o clarao gasta uma), com as condicoes do jogo
    ori   v1, zero, 0xff
    lbu   v0, 0x1514(v0)
    nop
    beq   v0, v1, g_flash
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    nop
    beqz  v0, g_flash
    lbu   v0, 0x1515(s0)
    nop
    sltiu v1, v0, 0x64
    beqz  v1, g_pay
    addiu v0, v0, -0x64
    move  v0, zero
g_pay:
    sb    v0, 0x1515(s0)
g_flash:
    ori   v0, zero, 3               # o clarao do nivel 3 e vermelho
    jal   F_EFFECT
    sb    v0, 0x1516(s0)
    beqz  v0, g_end
    ori   v1, zero, 1
    sb    v1, 0(v0)
    ori   v1, zero, 8
    sb    v1, 2(v0)
    ori   v1, zero, 0xb
    sh    v1, 0x3a(v0)
    sh    zero, 0xa(v0)
    sh    zero, 8(v0)
    lbu   v1, 0x70(s0)
    nop
    andi  v1, v1, 1
    b     g_end
    sb    v1, 3(v0)
g_release:
    slti  v0, v1, G_BALL
    bnez  v0, g_end
    ori   v0, zero, 2
    sb    v0, 5(s0)
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    ori   a2, zero, VOICE_BALL
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    lhu   a0, 0x70(s0)
    jal   F_SLOT
    andi  a0, a0, 1
    beqz  v0, g_end
    move  a0, v0
    move  a1, s0
    ori   a2, zero, 4
    jal   F_BALL
    ori   a3, zero, G_MARK
    b     g_end
    nop
g_hold:                             # a mesma pose por dois quadros enquanto a bola esta ativa
    lw    v1, 0x139c(s0)
    nop
    blez  v1, g_adv
    addiu v0, v1, -1
    sw    v0, 0x139c(s0)
    andi  v0, v1, 1
    beqz  v0, g_done
    nop
g_adv:
    jal   F_ADV
    move  a0, s0
g_done:
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, g_end
    nop
    jal   F_POSTURE
    move  a0, s0
g_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
g_start:
    sb    v0, 5(s0)
    sb    zero, 0x1513(s0)
    ori   v0, zero, G_SLOW
    sw    v0, 0x139c(s0)
    ori   v0, zero, 0xff
    sb    v0, 0x1519(s0)
    ori   v0, zero, G_INV
    sb    v0, 0x151a(s0)
    sb    v0, 0x151c(s0)
    move  a0, s0
    jal   F_TURN
    ori   a1, zero, 0x800
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, g_face
    ori   v0, v1, 4
    andi  v0, v1, 0xfffb
g_face:
    andi  v0, v0, 0xffe7
    sh    v0, 0x70(s0)
    jal   F_ZERO
    move  a0, s0
    move  a0, s0
    jal   F_ANIM
    ori   a1, zero, 0x30e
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
    ori   a2, zero, VOICE_CHARGE
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    b     g_charge
    nop
# Kikoken: a rotina do Hadou-Ken do Ryu (0x80045480), com a bola nas maos no quadro K_HANDS e solta no K_THROW.
throw:
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    lbu   v1, 5(s0)
    ori   v0, zero, 1
    beqz  v1, k_start
    nop
    jal   F_ADV
    move  a0, s0
    lh    v0, 0x1da(s0)
    lbu   v1, 5(s0)
    slti  a0, v0, K_THROW
    bnez  a0, k_hands
    ori   a0, zero, 1
    sw    a0, 0x13a0(s0)            # solta a bola
k_hands:
    addiu v1, v1, -1
    bnez  v1, k_over
    slti  v0, v0, K_HANDS
    bnez  v0, k_end
    ori   v0, zero, 2
    sb    v0, 5(s0)
    lhu   a0, 0x70(s0)
    jal   F_SLOT
    andi  a0, a0, 1
    beqz  v0, k_end
    move  a0, v0
    move  a1, s0
    ori   a2, zero, 4
    jal   F_BALL
    ori   a3, zero, K_MARK
    b     k_end
    nop
k_over:
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, k_end
    nop
    jal   F_POSTURE
    move  a0, s0
k_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
k_start:
    sb    v0, 5(s0)
    sb    zero, 0x1513(s0)
    sw    zero, 0x13a0(s0)
    ori   v0, zero, 0xff
    sb    v0, 0x1519(s0)
    move  a0, s0
    jal   F_TURN
    ori   a1, zero, 0x800
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, k_face
    ori   v0, v1, 4
    andi  v0, v1, 0xfffb
k_face:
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
    jal   F_ANIM
    ori   a1, zero, K_ANIM
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    ori   a2, zero, VOICE_KIKOKEN
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    b     k_end
    nop
# Objeto da bola: o Kiko-Sho comum segue a rotina dela. Estagios do EX2: 0 comeco, 1 ativa, 2 a 4 depois de um acerto, 5 some, 6 acaba.
ball:
    lbu   v0, 0x10bf(a0)
    ori   v1, zero, G_MARK
    beq   v0, v1, b_goku
    ori   v1, zero, K_MARK
    beq   v0, v1, b_kikoken
    nop
    j     OLD_BALL
    nop
b_kikoken:
    j     kikoken
    nop
b_goku:
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    lui   v0, 0x801c                # jogo parado ou clarao de super: so desenha
    lbu   v0, 0x2e22(v0)
    nop
    bnez  v0, b_draw
    lui   v0, 0x801f
    lbu   v0, -0x4408(v0)
    nop
    andi  v0, v0, 0x20
    bnez  v0, b_draw
    lbu   v1, 4(s0)
    nop
    beqz  v1, b_start
    ori   v0, zero, 1
    beq   v1, v0, b_active
    sltiu v0, v1, 5
    bnez  v0, b_hit
    ori   v0, zero, 5
    bne   v1, v0, b_over
    lbu   v1, 5(s0)
    ori   v0, zero, 1
    bnez  v1, b_shrink
    lw    v1, 0x40(s0)
    sb    v0, 5(s0)
    sra   v1, v1, 1
    sw    v1, 0x40(s0)
    jal   F_VEL
    move  a0, s0
b_shrink:
    lhu   v0, RADIUS(s0)
    nop
    addiu v0, v0, G_FADE
    bgtz  v0, b_tick
    sh    v0, RADIUS(s0)
    sh    zero, RADIUS(s0)
    lbu   v1, 0x10c1(s0)
    ori   v0, zero, 6
    sb    v0, 4(s0)
    andi  v1, v1, 0xfe
    b     b_end
    sb    v1, 0x10c1(s0)
b_over:
    b     b_end
    sw    zero, 0(s0)
b_start:
    ori   v0, zero, 1
    sb    v0, 4(s0)
    ori   v0, zero, 7
    sb    v0, 0x10c1(s0)
    jal   F_ZERO
    move  a0, s0
    addiu v0, zero, -0x1000
    sw    v0, 0x40(s0)
    jal   F_VEL
    move  a0, s0
    lw    v0, 0x10(s0)
    lw    v1, 0x28(s0)
    lw    a0, 0x18(s0)
    lw    a1, 0x30(s0)
    addu  v0, v0, v1
    sw    v0, 0x10(s0)
    addu  a0, a0, a1
    sw    a0, 0x18(s0)
    lhu   v0, 0x16(s0)
    ori   v1, zero, G_REC
    addiu v0, v0, G_UP
    sh    v0, 0x16(s0)
    sb    v1, 0x72(s0)
    ori   v0, zero, G_LIFE
    sh    v0, 8(s0)
    sh    zero, 0xa(s0)
    ori   v0, zero, G_HITS
    sh    v0, 0xe(s0)
    ori   v0, zero, G_RADIUS
    sh    v0, RADIUS(s0)
    ori   v0, zero, 0xff
    sb    v0, 0x10c0(s0)
    sh    zero, 0xb6(s0)            # angulo do anel: o EX2 nao zera
    lhu   v0, 0x70(s0)
    nop
    andi  v0, v0, 0xffe7
    sh    v0, 0x70(s0)
    jal   ball_init
    move  a0, s0
    b     b_tick
    nop
b_hit:
    ori   v0, zero, 1
    sb    v0, 4(s0)
    ori   v0, zero, G_REARM
    sh    v0, 0xa(s0)
b_active:
    lh    v0, 0xa(s0)
    nop
    beqz  v0, b_life
    addiu v0, v0, -1
    bnez  v0, b_life
    sh    v0, 0xa(s0)
    lhu   v1, 0xe(s0)               # o proximo acerto; depois do oitavo ela nao acerta mais
    nop
    addiu v1, v1, -1
    blez  v1, b_life
    sh    v1, 0xe(s0)
    lbu   v0, 0x72(s0)
    lbu   v1, 0x10c1(s0)
    addiu v0, v0, 1
    sb    v0, 0x72(s0)
    ori   v1, v1, 2
    sb    v1, 0x10c1(s0)
b_life:
    lhu   v0, 8(s0)
    lw    v1, 0x10b4(s0)
    addiu v0, v0, -1
    beqz  v0, b_fade
    sh    v0, 8(s0)
    lbu   v1, 0x1512(v1)            # a dona apanhou
    ori   v0, zero, 0x1c
    bne   v1, v0, b_tick
    nop
b_fade:
    lbu   v1, 0x10c1(s0)
    ori   v0, zero, 5
    sb    v0, 4(s0)
    sb    zero, 5(s0)
    andi  v1, v1, 0xf9
    sb    v1, 0x10c1(s0)
b_tick:
    jal   ball_tick
    move  a0, s0
b_draw:
    lbu   v0, 0x10c1(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, b_end
    nop
    jal   ball_draw
    move  a0, s0
b_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
"""
CALLS = {**M.CALLS, 0x8013ECEC: "F_ADV", 0x801A78B0: "F_INTEG", 0x8013DC14: "setanim"}     # ela nao usa a escala de tempo do EX2
OVERRIDES = {0x8002F838: (0x24060009, 0x24060000 | VOICE_START, "fala do comeco")}


class RecipeError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise RecipeError(message)


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def crc(d):
    return zlib.crc32(d) & 0xFFFFFFFF


def align(n, k=4):
    return n + -n % k


def load_files():
    return {"ovl": [C.read_disc(C.DISC_A, "OVL/PL0E_1.OVL"), C.read_disc(C.DISC_A, "OVL2/PL0E_2.OVL")],
            "pac": C.read_disc(C.DISC_A, "PL/P0E.PAC"), "ex2_ovl": C.read_disc(C.DISC_E, "OVL/PL0E_1.OVL"),
            "ex2_pac": C.read_disc(C.DISC_E, X.pac_path(EX2_ID)), "ex2_exe": C.read_disc(C.DISC_E, EX2_EXE)}


def layout(pac):
    """Posicoes no PAC e o registro da animacao 0x300, que sai do lugar para o indice crescer."""
    so = F.sections(pac)
    bank = so[0]
    k = ANIM_FIRST_FREE - 0x300
    first = 4 * (k + 1)                                      # o indice, a sentinela e logo depois o registro da 0x300
    need(u32(pac, bank + 4 * k) == 0x08000000 and u32(pac, bank) == first, "indice de animacoes da Chun-Li mudou")
    offs = sorted({u32(pac, bank + 4 * i) for i in range(k)})
    need(sum(u32(pac, bank + 4 * i) == first for i in range(k)) == 1, "o registro da 0x300 e dividido com outra animacao")
    return {"bank": bank, "index": bank + 4 * k, "rec0": bank + first, "rec0_size": offs[1] - first,
            "sec6": so[6], "sec7": so[7], "end": so[1]}


def side_code(side, files):
    """(palavras do comando e das rotinas, rotulos, endereco) de um lado."""
    d = SIDE_DELTA * side
    base = FREE + d
    syms = {**SYMS, "OLD_DECIDE": OLD_DECIDE + d, "OLD_SPECIALS": OLD_SPECIALS + d, "OLD_BALL": OLD_BALL + d, "COMMAND": base}
    tensho = base + 4 * len(COMMAND)                        # comando e tabelas do Tenshoukyaku
    extra = [*TENSHO_COMMAND, *(v << 12 for v in TENSHO_RISE), *TENSHO_DRIFT, *GOKU_COMMAND, *KIKOKEN_COMMAND]
    syms.update({"T_COMMAND": tensho, "T_RISE": tensho + 4 * len(TENSHO_COMMAND)})
    syms["T_DRIFT"] = syms["T_RISE"] + 4 * len(TENSHO_RISE)
    syms["G_COMMAND"] = syms["T_DRIFT"] + 4 * len(TENSHO_DRIFT)
    syms["K_COMMAND"] = syms["G_COMMAND"] + 4 * len(GOKU_COMMAND)
    code = tensho + 4 * len(extra)
    later = ("hazan", "reader", "ball_init", "ball_tick", "ball_draw", "kikoken")
    words, _ = SP.asm(ASM, code, {**syms, **dict.fromkeys(later, code)})
    table = code + 4 * len(words)
    routine = table + 4 * 5
    reader = routine + UNIT.end - UNIT.start
    drawing = reader + READER.end - READER.start
    ball, ball_at = B.goku_ball(drawing)
    magic, magic_at = K.kikoken_ball(drawing + 4 * len(ball), {"K_REC": KIKOKEN_REC_FIRST, "KK_INIT": 0x800491E4 + d})
    ball_at = {**ball_at, "kikoken": magic_at["kikoken"]}
    words, labels = SP.asm(ASM, code, {**syms, "hazan": routine, "reader": reader, **{k: ball_at[k] for k in later[2:]}})
    ovl = files["ex2_ovl"]
    targets = [u32(ovl, JUMP_TABLE - M.EX2_BASE + 4 * k) for k in range(5)]
    need(all(UNIT.start <= t < UNIT.end for t in targets), "tabela de subestados do EX2")
    calls = {k: v if v in (None, T.ZERO) else M.EXE.get(v) or labels.get(v) for k, v in CALLS.items()}
    tables = {JUMP_TABLE: {"size": 20, "dest": table, "code": True, "unit": "hazan", "targets": targets}}
    tr = T.Translator(ovl, M.EX2_BASE, {k: v for k, v in calls.items() if v is not None or CALLS[k] is None}, tables, M.GLOBALS,
                      {i: i for i in ANIMS}, M.EXTRA_FIELDS, OVERRIDES)
    body = tr.translate(UNIT, routine)
    jumps = [routine + t - UNIT.start for t in targets]
    exe = files["ex2_exe"][0x800:]
    tr = T.Translator(exe, EX2_EXE_LOAD, {**READER_CALLS, READER.start: reader}, {}, {}, {}, overrides=READER_TIME)
    body += tr.translate(READER, reader)
    body += ball + magic
    labels = {**labels, "table": table, "hazan": routine, "reader": reader, **{k: ball_at[k] for k in later[2:]}}
    kind, rest = divmod(PLAYER + PLAYER_STEP * side + READER_FIELD - READERS, 4)
    need(rest == 0 and kind < 0x10000, "tipo do leitor fora do alcance")
    extra[-len(GOKU_COMMAND + KIKOKEN_COMMAND)] |= kind
    extra[-len(KIKOKEN_COMMAND)] |= kind
    return [COMMAND[0] | kind, *COMMAND[1:], *extra] + words + jumps + body, labels, base


def move_data(files, at):
    """(dados, {animacao: posicao do registro}, {animacao: posicao da entrada}, registros, esferas) como o plugin monta:
    registros de animacao, poses e entradas de colisao, um atras do outro. `at`: posicao do bloco a partir do banco."""
    pac = files["ex2_pac"]
    sec = X.split_sections(pac)
    bank, hits = sec[3][0], [pac[a:b] for a, b in (sec[0], sec[1])]
    anims = {a["id"]: a for a in X.decode_anims(pac)}
    entries = H.entry_table(hits[1])
    out, anim_at, fix = bytearray(), {}, []
    for i in ANIMS:
        a = anims[i]
        need(a["same"] is None and a["end"] != "jump", f"0x{i:X}: registro repetido ou com salto")
        off = u32(pac, bank + 4 * (i - 0x300))
        anim_at[i] = len(out)
        out += pac[bank + off:bank + off + 8]
        for k, (dur, hands) in enumerate(A._ex2_frames(pac, bank, off)):
            fix.append((len(out) + 4, A.encode_pose(a["frames"][k], k == 0, a["move"])))
            out += struct.pack("<HBBI", dur, hands, 0, 0)
        out += struct.pack("<II", 0, 0x08000000 | {"stop": 0, "loop": 1}[a["end"]])
    pose_at = {}
    for (pos, pose), key in zip(fix, ((i, k) for i in ANIMS for k in range(len(anims[i]["frames"])))):
        pose_at[key] = len(out)
        struct.pack_into("<I", out, pos, (at + len(out)) & 0xFFFFFFFF)
        out += pose
    used = [H.used_indices(entries[i]) for i in ANIMS]
    recs = sorted(set().union(*(u[0] for u in used)))
    spheres = sorted(set().union(*(u[1] for u in used)))
    need(not any(u[2] for u in used) and tuple(recs) == HAZAN_RECS, "registros ou esferas inesperados")
    rec_map = {r: REC_FIRST + k for k, r in enumerate(GOKU_RECS + HAZAN_RECS)}
    sphere_map = {s: SPHERE_FIRST + k for k, s in enumerate(spheres)}
    entry_at = {}
    for i in ANIMS:
        entry_at[i] = len(out)
        out += H.rewrite_header(entries[i], rec_map, sphere_map, {})
    out += bytes(-len(out) % 4)
    rec_bytes = bytearray(b"".join(H.translate_record(hits[0][H.REC_OFF + 32 * r:][:32]) for r in rec_map))
    for k, level in enumerate(LEVELS):
        if level != 0xFF:
            rec_bytes[32 * k + 1] = level
    rec_bytes = bytes(rec_bytes)
    sphere_bytes = b"".join(hits[0][H.ATK_OFF + 8 * s:][:8] for s in spheres)
    return bytes(out), anim_at, entry_at, (rec_map, rec_bytes), (sphere_map, sphere_bytes), pose_at


def tensho_words(files, at, pose_at, sphere_map):
    """(registro de animacao, tres entradas de colisao, [registros de golpe]) do Tenshoukyaku; `at`: posicao das poses do Hazan."""
    pac = files["ex2_pac"]
    bank = X.split_sections(pac)[3][0]
    hands = {i: [h for _d, h in A._ex2_frames(pac, bank, u32(pac, bank + 4 * (i - 0x300)))] for i in ANIMS}
    need(TENSHO_FRAMES[0][1] == 0 and all(k for _i, k in TENSHO_FRAMES[1:]), "so a primeira pose de uma animacao e absoluta")
    need(TENSHO["T_LAND"] <= 13, "a queda (0x10C) termina no quadro 13")
    out = bytearray(struct.pack("<HHI", len(TENSHO_FRAMES) - 1, 0, 0))
    for i, k in TENSHO_FRAMES:
        out += struct.pack("<HBBI", 1, hands[i][k], 0, (at + pose_at[i, k]) & 0xFFFFFFFF)
    out += struct.pack("<II", 0, 0x08000000)
    entries, records = [], []
    for n, levels in enumerate(TENSHO_LEVELS):
        first = TENSHO_REC_FIRST + 2 * n
        head = [first, first + 1, 0xFF, *(sphere_map[s] for s in TENSHO_SPHERES)]
        body = b"".join(bytes(w) for w in TENSHO_WINDOWS)
        entries.append(bytes(head + [0xFF] * (13 - len(head))) + body + b"\xff\xff\xff")
        for kick, level in zip(TENSHO_KICKS, levels):
            records.append(kick[:1] + bytes([level]) + kick[2:] + bytes(32 - len(kick)))
    return bytes(out), entries, records


def kikoken_record(files, at):
    """Registro de animacao do Kikoken: os quadros da 0x30E, com as poses dela no proprio banco."""
    pac, bank = files["pac"], at["bank"]
    stock = bank + u32(pac, bank + 4 * 0xE)
    need(u32(pac, stock) == 55 and u32(pac, stock + 8 + 8 * 56 + 4) == 0x08000000 and KIKOKEN_FRAMES[0] == 0, "a 0x30E dela mudou")
    return struct.pack("<HHI", len(KIKOKEN_FRAMES) - 1, 0, 0) + b"".join(pac[stock + 8 + 8 * k:stock + 16 + 8 * k] for k in KIKOKEN_FRAMES) \
        + struct.pack("<II", 0, 0x08000000)


def check_sources(files, at):
    pac = files["pac"]
    s6, s7 = pac[at["sec6"]:at["sec6"] + H.SEC6_SIZE], pac[at["sec7"]:]
    used = [set(), set()]
    for e in H.entry_table(s7).values():
        for k in (0, 1):
            used[k] |= H.used_indices(e)[k]
    free = H.free_slots(s6[H.REC_OFF:H.ATK_OFF], 32, used[0], H.filler_record(s6))
    need(set(range(REC_FIRST, KIKOKEN_REC_FIRST + 3)) <= set(free), "vagas de registro ocupadas")
    spheres = H.free_slots(s6[H.ATK_OFF:H.XBODY_OFF], 8, used[1], bytes(8))
    need(set(range(SPHERE_FIRST, SPHERE_FIRST + 8)) <= set(spheres), "vagas de esfera ocupadas")
    need(not any(u32(s7, 4 * i) for i in ANIMS + TENSHO_ANIMS + (KIKOKEN_ANIM,)), "entradas de colisao ocupadas")
    for side, ovl in enumerate(files["ovl"]):
        need(align(len(ovl), 2048) == FREE - OVL_BASE, "tamanho do overlay da Chun-Li mudou")
        words = struct.unpack(f"<{len(ovl) // 4}I", ovl[:len(ovl) & ~3])
        d = SIDE_DELTA * side
        for old, slot in ((OLD_DECIDE, 1), (OLD_SPECIALS, 2), (OLD_BALL, (E_BALL - OVL_BASE) // 4)):
            jump = (old + d) >> 2 & 0x3FFFFFF
            need([k for k, w in enumerate(words) if w in (old + d, 0x08000000 | jump, 0x0C000000 | jump)] == [slot],
                 "a decisao ou o despacho dela tem outro chamador")
        need(not any(w & 0xFFFF in (0x1358, 0x135C, 0x1364, 0x1368, READER_FIELD) and w >> 26 in (9, 0x23, 0x2B) for w in words), "contador em uso")


def kikosho_words(pac, at):
    """[(posicao no PAC, palavra nova)] do ultimo acerto do Kiko-Sho."""
    pos = at["sec6"] + H.REC_OFF + 32 * KIKOSHO_REC
    rec = bytearray(pac[pos:pos + 8])
    need(all(rec[k] == old for k, (old, _new) in KIKOSHO.items()), "registro do Kiko-Sho mudou")
    for k, (_old, new) in KIKOSHO.items():
        rec[k] = new
    return [(pos + 4 * k, u32(rec, 4 * k)) for k in range(2)]


def build(files):
    at = layout(files["pac"])
    check_sources(files, at)
    sides = []
    for side in (0, 1):
        d, pac = SIDE_DELTA * side, PAC_BASE + SIDE_DELTA * side
        words, labels, base = side_code(side, files)
        labels["end"] = base + 4 * len(words)
        magic = kikoken_record(files, at)
        length = align(8 * len(TENSHO_FRAMES) + 16 + 3 * (13 + 3 * len(TENSHO_WINDOWS) + 3)) + len(magic)
        rec0 = align(labels["end"] + length, 16)
        data = align(rec0 + at["rec0_size"], 16)
        bank = pac + at["bank"]
        blob, anim_at, entry_at, recs, spheres, pose_at = move_data(files, (data - bank) & 0xFFFFFFFF)
        record, entries, kicks = tensho_words(files, (data - bank) & 0xFFFFFFFF, pose_at, spheres[0])
        extra = record + b"".join(entries)
        extra += bytes(-len(extra) % 4)
        magic_at = labels["end"] + len(extra)
        extra += magic
        need(len(extra) == length, "tamanho dos dados do Tenshoukyaku e do Kikoken")
        words = words + list(struct.unpack(f"<{length // 4}I", extra))
        need(data + len(blob) <= pac, f"sem espaco: passa {data + len(blob) - pac} bytes do PAC")
        index = [(pac + at["index"] + 4 * k, (data + anim_at[i] - bank) & 0xFFFFFFFF) for k, i in enumerate(ANIMS)]
        index += [(pac + at["index"] + 4 * (i - ANIM_FIRST_FREE), (labels["end"] - bank) & 0xFFFFFFFF) for i in TENSHO_ANIMS]
        index.append((pac + at["index"] + 4 * (KIKOKEN_ANIM - ANIM_FIRST_FREE), (magic_at - bank) & 0xFFFFFFFF))
        index += [(pac + at["index"] + 4 * len(ANIMS + TENSHO_ANIMS + (KIKOKEN_ANIM,)), 0x08000000), (bank, (rec0 - bank) & 0xFFFFFFFF)]
        index += [(pac + at["sec7"] + 4 * i, (data + entry_at[i] - pac - at["sec7"]) & 0xFFFFFFFF) for i in ANIMS]
        where = labels["end"] + len(record)
        for i, entry in zip(TENSHO_ANIMS, entries):
            index.append((pac + at["sec7"] + 4 * i, (where - pac - at["sec7"]) & 0xFFFFFFFF))
            where += len(entry)
        index += [(pac + at["sec6"] + H.REC_OFF + 32 * (TENSHO_REC_FIRST + n) + k, u32(kick, k))
                  for n, kick in enumerate(kicks + [KIKOKEN_HIT] * 3) for k in range(0, 16, 4)]
        index += [(pac + p, v) for p, v in kikosho_words(files["pac"], at)]
        rows = [(a, v, u32(files["pac"], a - pac)) for a, v in index]
        rows += [(a + d, v, old + d) for a, v, old in ((E_DECIDE, labels["decide"], OLD_DECIDE),
                                                      (E_SPECIALS, labels["specials"], OLD_SPECIALS),
                                                      (E_BALL, labels["ball"], OLD_BALL))]
        for a, _v, old in rows[-3:]:
            need(u32(files["ovl"][side], a - OVL_BASE - d) == old, "entrada do overlay mudou")
        sides.append({"base": base, "words": words, "labels": labels, "rec0": rec0, "data": data, "blob": blob, "rows": rows,
                      "end": data + len(blob), "recs": recs, "spheres": spheres})
    need(sides[0]["blob"] == sides[1]["blob"], "os dois lados tem dados diferentes")
    return at, sides


def expected_ram(files, side, built=None):
    """{endereco: bytes} que o plugin deve deixar na RAM de um lado (referencia dos testes)."""
    at, sides = built or build(files)
    s, pac = sides[side], PAC_BASE + SIDE_DELTA * side
    out = {s["base"]: struct.pack(f"<{len(s['words'])}I", *s["words"]),
           s["rec0"]: files["pac"][at["rec0"]:at["rec0"] + at["rec0_size"]], s["data"]: s["blob"],
           pac + at["sec6"] + H.REC_OFF + 32 * REC_FIRST: s["recs"][1],
           pac + at["sec6"] + H.ATK_OFF + 8 * SPHERE_FIRST: s["spheres"][1]}
    out.update({a: struct.pack("<I", v) for a, v, _old in s["rows"]})
    return out


def emit_header(files):
    at, sides = build(files)
    one = sides[0]
    pac = files["pac"]
    recs, spheres = one["recs"], one["spheres"]
    code = one["labels"]
    out = ["/* Gerado por tools/chunli_patch_recipe.py: nao edite. Posicoes, CRCs e palavras; nenhum dado dos discos. */", "#pragma once",
           "", "#include <stdint.h>", "",
           f"#define CHL_WORDS {len(one['words'])}u", f"#define CHL_PATCHES {len(one['rows'])}u",
           f"#define CHL_BANK 0x{at['bank']:X}u            /* no PAC: banco de animacoes */",
           f"#define CHL_REC0 0x{at['rec0']:X}u            /* no PAC: registro da 0x300 */",
           f"#define CHL_REC0_BYTES {at['rec0_size']}u", f"#define CHL_REC0_CRC 0x{crc(pac[at['rec0']:at['rec0'] + at['rec0_size']]):08X}u",
           f"#define CHL_RECORDS 0x{at['sec6'] + H.REC_OFF + 32 * REC_FIRST:X}u         /* no PAC: vagas seguidas dos registros */",
           f"#define CHL_SPHERES 0x{at['sec6'] + H.ATK_OFF + 8 * SPHERE_FIRST:X}u         /* idem, esferas de ataque */",
           f"#define CHL_NRECORDS {len(recs[0])}u", f"#define CHL_NSPHERES {len(spheres[0])}u", f"#define CHL_NANIMS {len(ANIMS)}u",
           f"#define CHL_FILLER 0x{u32(pac, at['sec6'] + H.REC_OFF + 32 * REC_SLOTS[0]):X}u            /* primeira palavra de uma vaga de registro */",
           f"#define CHL_DATA_BYTES {len(one['blob'])}u", f"#define CHL_DATA_CRC 0x{crc(one['blob']):08X}u",
           f"#define CHL_HITS_CRC 0x{crc(recs[1] + spheres[1]):08X}u", "",
           f"static const uint16_t chl_anims[CHL_NANIMS] = {{{', '.join(f'0x{i:X}' for i in ANIMS)}}};",
           "/* registro ou esfera do EX2, vaga no alpha */",
           f"static const uint8_t chl_records[CHL_NRECORDS][2] = {{{', '.join(f'{{{a}, {b}}}' for a, b in recs[0].items())}}};",
           f"static const uint8_t chl_levels[CHL_NRECORDS] = {{{', '.join(map(str, LEVELS))}}};",
           f"static const uint8_t chl_spheres[CHL_NSPHERES][2] = {{{', '.join(f'{{{a}, {b}}}' for a, b in spheres[0].items())}}};"]
    for n, s in enumerate(sides, 1):
        out += [f"#define CHL_BASE_SIDE{n} 0x{s['base']:08X}u", f"#define CHL_REC0_SIDE{n} 0x{s['rec0']:08X}u",
                f"#define CHL_DATA_SIDE{n} 0x{s['data']:08X}u", f"static const uint32_t chl_words_side{n}[CHL_WORDS] = {{"]
        w = s["words"]
        out += ["    " + " ".join(f"0x{v:08X}u," for v in w[k:k + 8]) for k in range(0, len(w), 8)] + ["};"]
        out += ["/* endereco, palavra nova, palavra original; as tres ultimas sao as entradas do overlay */",
                f"static const uint32_t chl_patches_side{n}[CHL_PATCHES][3] = {{"]
        out += [f"    {{0x{a:08X}u, 0x{v:08X}u, 0x{old:08X}u}}," for a, v, old in s["rows"]] + ["};"]
    out += ["#ifdef CHL_BLOCKS   /* so para tools/xc_variant_images.py: comeco e fim de cada trecho de codigo, do lado 1 */",
            f"static const uint32_t chl_code[2][2] = {{{{0x{code['decide']:08X}u, 0x{code['table']:08X}u}}, "
            f"{{0x{code['hazan']:08X}u, 0x{code['end']:08X}u}}}};",
            f"static const uint32_t chl_entries[13] = {{{', '.join(f'0x{code[k]:08X}u' for k in ('decide', 'specials', 'setanim', 'tensho', 'goku', 'throw', 'ball', 'hazan', 'reader', 'ball_init', 'ball_tick', 'ball_draw', 'kikoken'))}}};",
            "#endif"]
    return "\n".join(out) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("header", "check"):
        print(__doc__)
        return 2
    files = load_files()
    text = emit_header(files)
    _at, sides = build(files)
    used = sides[0]["end"] - FREE
    print(f"folga usada: {used} de {PAC_BASE - FREE} bytes (codigo {4 * len(sides[0]['words'])}, dados {len(sides[0]['blob'])})")
    if argv[0] == "header":
        path = Path(argv[1]) if len(argv) > 1 else HEADER
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"gravado: {path}")
        return 0
    need(HEADER.read_text(encoding="utf-8") == text, "o cabecalho gravado esta velho: rode header")
    print("chunli_patch_recipe check: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
