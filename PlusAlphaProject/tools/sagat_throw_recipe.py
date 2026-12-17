#!/usr/bin/env python3
"""Receita dos arremessos do Sagat (soco e chute) no slot do Ryu do EX Plus Alpha.

O que o Sagat importado do EX2 Plus (docs/IMPORTAR_LUTADOR_EX2.md) faz nos arremessos e o que esta receita muda:

  - As animacoes ja sao as do Sagat, mas quem conduz o arremesso (velocidades, quadros de soltura, registros de golpe)
    era o codigo do Ryu no overlay, e o resultado nao batia com as animacoes. Esta receita traduz para MIPS do alpha,
    instrucao por instrucao, as duas rotinas do Sagat no overlay do EX2 (`OVL/PL16_1.OVL`: soco em 0x80030DB8, chute
    em 0x80031018), grava as duas na area livre do overlay do Ryu e troca so as duas primeiras entradas da tabela de
    despacho do arremesso (0x80043408: soco e chute; a terceira e do Evil Ryu). O lado 2 soma 0x49A00 a todos os
    enderecos do overlay (as chamadas ao executavel nao mudam).
  - A traducao e feita por esta ferramenta (texto em MIPS abaixo, `ASM_PUNCH` e `ASM_KICK`): nenhum byte do jogo e
    copiado. O repositorio guarda so as palavras calculadas (como a Evil Sakura) e um punhado de numeros dos roteiros
    de velocidade do EX2 (28 numeros de 16 bits: o `check` os compara com o disco do EX2).
  - Ela e aplicada pelo plugin (`extra_mods/extra_characters/sagat/sagat_moves.c`) logo depois da leitura do overlay, so no lado em que o Sagat foi
    escolhido, com guarda por palavra original: se o overlay nao for o do Ryu de sempre, nada e gravado.

Mapa das chamadas (EX2 -> alpha; `check` compara a forma de cada par nos dois executaveis):
  0x8013DC14/0x8013DC48 -> 0x801154EC/0x80115524  troca de animacao (lutador / adversario preso, com o bit 8)
  0x8013ECEC            -> 0x8011618C             avanco do quadro da animacao
  0x801A776C            -> 0x80159E90             velocidade para a frente -> componentes x e z
  0x801A788C            -> 0x80159F18             zera velocidades
  0x801A78B0/0x801A7AB0 -> 0x80159F3C/0x8015A080  integracao e trava da velocidade para a frente
  0x801A7B18            -> 0x8015A0E8             roteiro de velocidade por quadro ({quadro, velocidade} de 4 bytes)
  0x801A76B4            -> 0x80159E44             volta a postura
  0x801AD180            -> 0x8015E12C             muda o estado do lutador
  0x801AB434            -> 0x8015D040             poeira do chao e som
  0x80152C84            -> 0x8012C288             tremor de tela (amplitude, duracao)
  0x801B6488 / 0x801B6B04 -> 0x80168788 / 0x801690D4   voz do lutador / som de golpe
  0x801A4D14            -> 0x80158194             contador de botoes socados (as joelhadas)
  0x80031A28 (overlay)  -> 0x8015CF38             cria o objeto de efeito numa posicao de osso
  0x801A9ED4            -> 0x8015C054             aplica o registro de golpe do arremessador (dano)
Campos do lutador (EX2 -> alpha): +0x1D9 -> +0x1D5 (flags da animacao), +0x1E0 -> +0x1DA (quadro), +0x74 -> +0x72
(registro de golpe), +0x17AF/+0x17B0 -> +0x1517/+0x1518, +0x70 (so o bit 0 e o bit 2). Osso n do EX2 em
+0x24C + 0xD8 * n -> alpha +0x244 + 0xC0 * n. Os rascunhos do arremesso (EX2 +0x1634.. +0x1704) NAO ficam na
estrutura do lutador: +0x1370..+0x1393 do alpha e um vetor de 6 entradas de 6 bytes que o motor reinicia
(0x80120E44..0x80120E6C grava 0x0800 em +0x1372, +0x1378, +0x137E, +0x1384, +0x138A, +0x1390, a cada troca de animacao
via 0x80115574) e grava (0x801216F4..0x801218FC, laco com passo 6 a partir de +0x1370). Ficam num bloco absoluto na area
nova (SCRATCH, 0x20 bytes depois das tabelas); o soco o enderecam por s2 e o chute por s3 (registros salvos no quadro).

O que NAO foi traduzido (decidido, documentado em docs/IMPORTAR_LUTADOR_EX2.md):
  - a camera dos arremessos (0x801530B8 com tabelas do overlay do EX2): o alpha tem outro sistema de camera;
  - a escala de tempo +0x15C2 (as joelhadas aceleram de 130% a 200% conforme os botoes): o alpha nao tem o campo;
  - som de golpe: o indice posicional 7 (o mesmo das joelhadas do EX2); as vozes sao as do Sagat (banco PLSND/P16S.PAC do
    EX2 no lugar do banco do Ryu, so no lado dele; ver docs/IMPORTAR_LUTADOR_EX2.md, etapa 6), nos indices do EX2 (VOICES);
  - o toque no chao da reacao 0x56 do EX2 (o registro 0 do Sagat vira a reacao 0x45 do alpha; a velocidade que a
    partida da 0x56 dava e dada pelo proprio soco).

Uso:
  python sagat_throw_recipe.py check            confere a receita contra os discos (alpha e EX2)
  python sagat_throw_recipe.py header [saida.h] gera sagat_throw_recipe.h
  python sagat_throw_recipe.py list             imprime a posicao das rotinas e das tabelas
"""
import argparse
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import evil_sakura_recipe as ES  # noqa: E402  (montador, Mem, hi_lo, j_word)

# --- Posicoes (overlay do Ryu, PL0C_1.OVL, carga 0x80043000; lado 2 = +0x49A00) -------------------------------
OVL_BASE = ES.OVL_BASE
PAC_BASE = ES.PAC_BASE
SIDE_DELTA = ES.SIDE_DELTA
RYU_OVL_SIZE = 0x95F0                       # tamanho do arquivo; o jogo le setores inteiros (ate +0x9800)
AREA = 0x8004C800                           # area nova (lado 1): fim do ultimo setor lido do overlay do Ryu
AREA_END = PAC_BASE[0]                      # 0x8004E800: o PAC do lutador comeca ai
DISPATCH = 0x80043408                       # tabela por +0x1517: {soco, chute, Evil Ryu}
DISPATCH_OLD = (0x800479B0, 0x80047B68)     # soco e chute do Ryu (palavras originais)
DISPATCH_FN = 0x80047970                    # despachante: lbu +0x1517 ; tabela ; jalr
THROW_STATE_SLOTS = (0, 1)                  # entradas trocadas

# --- Executavel do alpha (0x80101000) e do EX2 (0x80130000) ----------------------------------------------------
F_SETANIM, F_SETANIM2 = 0x801154EC, 0x80115524
F_ADV, F_VEL, F_ZERO = 0x8011618C, 0x80159E90, 0x80159F18
F_INTEG, F_CLAMP, F_SCRIPT = 0x80159F3C, 0x8015A080, 0x8015A0E8
F_POSTURE, F_SETSTATE, F_LAND = 0x80159E44, 0x8015E12C, 0x8015D040
F_SHAKE, F_VOICE, F_SFX = 0x8012C288, 0x80168788, 0x801690D4
F_MASH, F_FX, F_DAMAGE = 0x80158194, 0x8015CF38, 0x8015C054

# (alpha, EX2, similaridade minima das instrucoes) conferida por `check`
CALL_PAIRS = (
    (F_SETANIM, 0x8013DC14, 0.9), (F_SETANIM2, 0x8013DC48, 0.9), (F_ADV, 0x8013ECEC, 0.3),
    (F_VEL, 0x801A776C, 0.9), (F_ZERO, 0x801A788C, 0.9), (F_INTEG, 0x801A78B0, 0.5),
    (F_CLAMP, 0x801A7AB0, 0.9), (F_SCRIPT, 0x801A7B18, 0.9), (F_POSTURE, 0x801A76B4, 0.7),
    (F_SETSTATE, 0x801AD180, 0.9), (F_LAND, 0x801AB434, 0.7), (F_VOICE, 0x801B6488, 0.5),
    (F_SFX, 0x801B6B04, 0.5), (F_MASH, 0x801A4D14, 0.9), (F_FX, 0x801AB340, 0.9), (F_DAMAGE, 0x801A9ED4, 0.6),
)
F_SHAKE_EX2 = 0x80152C84

# --- Rascunho do arremesso: bloco absoluto na area nova (NAO na estrutura do lutador) -------------------------------
# Deslocamentos relativos ao bloco SCRATCH (base + OFF_SCR); ver o vetor +0x1370..+0x1393 do alpha na doc do modulo.
SCR_A, SCR_B = 0x00, 0x04                   # indices dos roteiros (EX2 +0x1634 e +0x1638)
SCR_CNT, SCR_ACC, SCR_IDX = 0x08, 0x0C, 0x10   # EX2 +0x16F4, +0x16F8, +0x16FC
SCR_FLAG, SCR_ACC2 = 0x14, 0x18             # EX2 +0x1700, +0x1704
SCR_BYTES = 0x20
VECTOR_RANGE = (0x1370, 0x13BC)             # vetor reiniciado pelo motor (+0x1370..+0x1393) e vizinhanca conferida

# --- Ids de animacao do alpha que o codigo do Ryu ja pede (mapeamento do Sagat) -------------------------------
ANIM_FROM_EX2 = {   # id do alpha <- animacao do EX2 (ex2_anims.MAPPINGS)
    "ANIM_PT": 0x323, "ANIM_PV": 0x324, "ANIM_KT": 0x325, "ANIM_KV": 0x328,
    "ANIM_KLOOP_T": 0x326, "ANIM_KFIN_T": 0x327, "ANIM_KLOOP_V": 0x329, "ANIM_KFIN_V": 0x32A,
}
THROW_ANIM_EX2 = (0x326, 0x327, 0x329, 0x32A)    # os ids extras servidos (Ex2Pac.throw_anim)
THROW_REC_EX2 = (0, 1, 2, 0x11)                  # registros copiados (Ex2Pac.throw_rec)
# Indices de voz do Sagat nas linhas do EX2 (a tabela `0x801D7CF8[0x16]` do SLUS_011.05; o plugin poe essas linhas no lugar das
# do Ryu so no lado do Sagat): soco = pega 0xA e arremessa 9; chute = pega 0xA e, no fim de cada joelhada, 0xB (menos de 2
# rodadas de botoes) ou 0xA (senao). Chamadas do EX2: 0x80030EC4/0x80030EE8 (soco), 0x80031124, 0x800311C0 e 0x80031244 (chute).
VOICES = {"VOICE_GRAB": 0xA, "VOICE_THROW": 9, "VOICE_KNEE": 0xB}
SFX_HIT = 7                                      # som de golpe: indice que o EX2 usa nas joelhadas
BONES = {"BONE2": 2, "BONE3": 3, "BONE12": 12}   # ossos onde nascem os efeitos (EX2 +0x3FC, +0x4D4, +0xC6C)
BONE_ALPHA = (0x244, 0xC0)

# --- Roteiros de velocidade do EX2 (overlay 0x8002C000), {quadro, velocidade} -----------------------------------
EX2_OVL_BASE = 0x8002C000
TAB_PT = ((61, 0), (85, -150), (200, 0))                      # 0x8002C290: arremessador do soco
TAB_PV = ((30, 0), (44, 209), (49, 470), (52, 2464), (68, 798), (71, 0), (77, 400), (93, 720), (99, 80), (200, 0))
TAB_KNEE = (30, 60, 80, 6000)                                 # 0x8002C4F4: limites de botoes das joelhadas
EX2_TABLES = (("TAB_PT", 0x8002C290, TAB_PT), ("TAB_PV", 0x8002C29C, TAB_PV))
EX2_KNEE = 0x8002C4F4

# Constantes de quadro e de comparacao que a traducao mantem do EX2 (conferidas contra o codigo do EX2 no `check`).
KEEP_CONSTANTS = (0x1D, 0x32, 0x34, 0x44, 0x2D, 0x2F, 0x20, 0x25, 0x4B, 0x26, 0x2EE, -0x19, 0x800, 0x400, 0x15, 0x1C,
                  0x1A)
EX2_REACTION_56 = 0x801B31DC               # partida da reacao 0x56 do EX2: velocidade 0x1AC, desaceleracao -5, F_VEL
EX2_PUNCH, EX2_PUNCH_END = 0x80030DB8, 0x80031018
EX2_KICK, EX2_KICK_END = 0x80031018, 0x80031488


# --- Rotinas (texto MIPS; comentarios: o que o EX2 faz no mesmo ponto) --------------------------------------------
ASM_PUNCH = """
punch:                              # EX2 0x80030DB8
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    move  s0, a0
    addiu a2, zero, 1
    sw    ra, 0x18(sp)
    sw    s1, 0x14(sp)
    sw    s2, 0x1c(sp)              # s2 = bloco de rascunho (fora da estrutura do lutador)
    lui   s2, %hi(SCRATCH)
    addiu s2, s2, %lo(SCRATCH)
    lbu   v1, 5(s0)                 # subestado
    lw    s1, 0x68(s0)              # adversario
    beq   v1, a2, p_s1
    slti  v0, v1, 2
    beqz  v0, p_ge2
    nop
    beqz  v1, p_s0
    move  a0, s0
    j     p_end
    nop
p_ge2:
    addiu v0, zero, 2
    beq   v1, v0, p_s2
    addiu v0, zero, 3
    beq   v1, v0, p_s3
    move  a0, s0
    j     p_end
    nop
p_s0:                               # subestado 0: animacoes e giro do adversario (sem a camera, 0x80030E4C..0x80030E6C)
    addiu a1, zero, ANIM_PT
    sb    a2, 5(s0)
    sw    zero, SCR_A(s2)
    jal   F_SETANIM
    sw    zero, SCR_B(s2)
    move  a0, s1
    jal   F_SETANIM2
    addiu a1, zero, ANIM_PV
    lhu   v0, 0x4a(s0)
    nop
    addiu v0, v0, 0x800
    andi  v0, v0, 0xfff
    sh    v0, 0x4a(s1)
    sh    v0, 0x52(s1)
p_s1:                               # subestado 1: roteiros de velocidade dos dois, voz nos quadros 0x1D e 0x32
    move  a0, s0
    lui   a1, %hi(TAB_PT)
    addiu a1, a1, %lo(TAB_PT)
    jal   F_SCRIPT
    addiu a2, s2, SCR_A
    move  a0, s1
    lui   a1, %hi(TAB_PV)
    addiu a1, a1, %lo(TAB_PV)
    lbu   v0, 0x1d5(s1)
    addiu a2, s2, SCR_B
    ori   v0, v0, 8
    jal   F_SCRIPT
    sb    v0, 0x1d5(s1)
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x1d
    bne   v1, v0, p_c1
    addiu v0, zero, 0x32
    addiu a2, zero, VOICE_GRAB
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x32
p_c1:
    bne   v1, v0, p_c2
    addiu a2, zero, VOICE_THROW
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
p_c2:
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x34
    bnez  v0, p_end
    move  a0, s1
    lbu   v0, 5(s0)                 # quadro 0x34: adversario sai com velocidade 0x2EE, desaceleracao -0x19
    nop
    addiu v0, v0, 1
    jal   F_ZERO
    sb    v0, 5(s0)
    move  a0, s1
    addiu v0, zero, 0x2ee
    sw    v0, 0x40(a0)
    addiu v0, zero, -0x19
    jal   F_VEL
    sw    v0, 0x44(a0)
    j     p_end
    nop
p_s2:                               # subestado 2: ate o quadro 0x44 (batida no chao)
    move  a0, s0
    lui   a1, %hi(TAB_PT)
    addiu a1, a1, %lo(TAB_PT)
    jal   F_SCRIPT
    addiu a2, s2, SCR_A
    lbu   v0, 0x1d5(s1)
    move  a0, s1
    ori   v0, v0, 8
    jal   F_ADV
    sb    v0, 0x1d5(s1)
    jal   F_INTEG
    move  a0, s1
    jal   F_CLAMP
    move  a0, s1
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x44
    bne   v1, v0, p_end
    move  a0, s1
    lbu   v0, 5(s0)                 # quadro 0x44: registro 0, vinculo, estado 0x1C do adversario (reacao 0x45 do alpha:
    nop                             # poeira, tremor e dano no toque no chao) e a velocidade que a partida da 0x56 dava
    addiu v0, v0, 1
    sb    v0, 5(s0)
    addiu v0, zero, REC0
    sb    v0, 0x72(s0)
    move  a0, s1
    addiu a1, zero, 0x1c
    jal   F_SETSTATE
    sw    s0, 0x6c(s1)
    move  a0, s1
    addiu v0, zero, 0x1ac
    sw    v0, 0x40(a0)
    addiu v0, zero, -5
    jal   F_VEL
    sw    v0, 0x44(a0)
    j     p_end
    nop
p_s3:                               # subestado 3: espera o fim da animacao, gira 0x800 e volta a postura
    lui   a1, %hi(TAB_PT)
    addiu a1, a1, %lo(TAB_PT)
    jal   F_SCRIPT
    addiu a2, s2, SCR_A
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, p_end
    move  a0, s0
    lhu   v0, 0x4a(s0)
    nop
    addiu v0, v0, 0x800
    andi  v0, v0, 0xfff
    sh    v0, 0x4a(a0)
    jal   F_POSTURE
    sh    v0, 0x52(a0)
p_end:
    lw    ra, 0x18(sp)
    lw    s2, 0x1c(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

ASM_KICK = """
kick:                               # EX2 0x80031018
    addiu sp, sp, -0x28
    sw    s0, 0x10(sp)
    move  s0, a0
    addiu v1, zero, 1
    sw    ra, 0x24(sp)
    sw    s2, 0x18(sp)
    sw    s1, 0x14(sp)
    sw    s3, 0x1c(sp)              # s3 = bloco de rascunho (fora da estrutura do lutador)
    lui   s3, %hi(SCRATCH)
    addiu s3, s3, %lo(SCRATCH)
    lbu   s2, 5(s0)                 # subestado
    lw    s1, 0x68(s0)              # adversario
    beq   s2, v1, k_s1
    slti  v0, s2, 2
    beqz  v0, k_ge2
    addiu v0, zero, 2
    beqz  s2, k_s0
    move  a0, s0
    j     k_fin
    nop
k_ge2:
    beq   s2, v0, k_s2
    addiu v0, zero, 3
    beq   s2, v0, k_l3
    nop
    j     k_fin
    nop
k_s0:                               # subestado 0: rascunhos, animacoes, giro do adversario (sem a camera)
    lhu   v0, 0x70(s0)
    addiu a1, zero, ANIM_KT
    sb    v1, 5(s0)
    sw    zero, SCR_A(s3)
    sw    v1, SCR_CNT(s3)
    sw    zero, SCR_ACC(s3)
    sw    zero, SCR_IDX(s3)
    sw    zero, SCR_ACC2(s3)
    andi  v0, v0, 4
    jal   F_SETANIM
    sw    v0, SCR_FLAG(s3)
    move  a0, s1
    jal   F_SETANIM2
    addiu a1, zero, ANIM_KV
    lhu   v0, 0x4a(s0)
    nop
    addiu v0, v0, 0x800
    andi  v0, v0, 0xfff
    sh    v0, 0x4a(s1)
    sh    v0, 0x52(s1)
k_s1:                               # subestado 1: pega; voz no quadro 0x2D, efeito e 1a joelhada (registro 1) no 0x2F
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s1)
    move  a0, s1
    ori   v0, v0, 8
    jal   F_ADV
    sb    v0, 0x1d5(s1)
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x2d
    bne   v1, v0, k_a
    addiu v0, zero, 0x2f
    addiu a2, zero, VOICE_GRAB
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x2f
k_a:
    bne   v1, v0, k_b
    move  a0, zero
    move  a1, a0
    jal   F_FX
    addiu a2, s1, BONE3
    move  a0, s1
    addiu v0, zero, REC1
    sb    v0, 0x72(s0)
    jal   F_DAMAGE
    sw    s0, 0x6c(s1)
    move  a0, s0
    jal   F_SFX
    addiu a1, zero, SFX_HIT
k_b:
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, k_end
    move  a0, s0
    lbu   v0, 5(a0)                 # fim da animacao: subestado 2, animacao do laco de joelhadas
    addiu a1, zero, ANIM_KLOOP_T
    addiu v0, v0, 1
    jal   F_SETANIM
    sb    v0, 5(a0)
    move  a0, s1
    jal   F_SETANIM2
    addiu a1, zero, ANIM_KLOOP_V
    j     k_end
    nop
k_s2:                               # subestado 2: voz no quadro 0x20; no 0x25 efeito e joelhada (registro 2)
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x20
    bne   v1, v0, k_c
    addiu a2, zero, VOICE_GRAB
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
k_c:
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x25
    bnez  v0, k_l3
    move  a0, zero
    move  a1, a0
    lbu   v0, 5(s0)
    addiu a2, s1, BONE12
    addiu v0, v0, 1
    jal   F_FX
    sb    v0, 5(s0)
    move  a0, s1
    addiu v0, zero, REC2
    sb    v0, 0x72(s0)
    jal   F_DAMAGE
    sw    s0, 0x6c(s1)
    move  a0, s0
    jal   F_SFX
    addiu a1, zero, SFX_HIT
k_l3:                               # subestado 3 (e continuacao do 2): contagem de botoes e fim de cada joelhada
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x4b
    bne   v1, v0, k_m
    move  a0, s0
    lw    v0, SCR_CNT(s3)
    nop
    slti  v0, v0, 2
    bnez  v0, k_d
    addiu a2, zero, VOICE_KNEE
    addiu a2, zero, VOICE_GRAB
k_d:
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
    move  a0, s0
k_m:
    addiu a1, s3, SCR_ACC
    jal   F_MASH
    addiu a2, zero, 1
    move  a0, s1
    addiu a1, s3, SCR_ACC2
    jal   F_MASH
    addiu a2, zero, 1
    lui   v0, %hi(TAB_KNEE)
    addiu a1, v0, %lo(TAB_KNEE)
    lw    v1, SCR_IDX(s3)
    lw    v0, SCR_ACC(s3)
    lw    a0, SCR_ACC2(s3)
    sll   v1, v1, 1
    addu  v1, v1, a1
    lh    v1, 0(v1)
    subu  v0, v0, a0
    slt   v0, v0, v1
    bnez  v0, k_skip
    nop
    lw    v0, SCR_CNT(s3)           # limite atingido: mais uma joelhada (sem a escala de tempo +0x15C2 do EX2)
    lw    v1, SCR_IDX(s3)
    addiu v0, v0, 1
    sll   v1, v1, 1
    addu  v1, v1, a1
    sw    v0, SCR_CNT(s3)
    lh    v1, 0(v1)
    lw    v0, SCR_ACC(s3)
    nop
    subu  v0, v0, v1
    sw    v0, SCR_ACC(s3)
    sw    v0, SCR_ACC2(s3)
    lw    v0, SCR_IDX(s3)
    nop
    addiu v0, v0, 1
    sw    v0, SCR_IDX(s3)
k_skip:
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s1)
    move  a0, s1
    ori   v0, v0, 8
    jal   F_ADV
    sb    v0, 0x1d5(s1)
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, k_end
    move  a0, zero
    move  a1, a0
    jal   F_FX
    addiu a2, s1, BONE2
    lw    v0, SCR_CNT(s3)
    nop
    addiu v0, v0, -1
    sw    v0, SCR_CNT(s3)
    slti  v1, v0, 1                 # defesa (nao e traducao): o EX2 usa bnez; aqui repete so se a contagem > 0
    beqz  v1, k_loop                # (o montador nao tem bgtz; slti+beqz e o mesmo teste, v1 e reescrito em k_loop)
    nop
    move  a0, s0                    # acabaram as joelhadas: animacao final, registro 0x11
    addiu a1, zero, ANIM_KFIN_T
    lbu   v0, 5(s0)
    nop
    addiu v0, v0, 1
    sb    v0, 5(s0)
    jal   F_SETANIM
    nop
    move  a0, s1
    jal   F_SETANIM2
    addiu a1, zero, ANIM_KFIN_V
    addiu v0, zero, REC3
    j     k_link
    sb    v0, 0x72(s0)
k_loop:                             # outra volta: volta ao subestado 2 com o registro 2
    lbu   v0, 5(s0)
    addiu v1, zero, REC2
    sb    v1, 0x72(s0)
    addiu v0, v0, -1
    sb    v0, 5(s0)
k_link:
    sw    s0, 0x6c(s1)
    jal   F_DAMAGE
    move  a0, s1
    move  a0, s0
    jal   F_SFX
    addiu a1, zero, SFX_HIT
    j     k_end
    nop
k_fin:                              # subestado 4 (animacoes finais): poeira e tremor no quadro 0x26, solta no fim
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s1)
    move  a0, s1
    ori   v0, v0, 8
    jal   F_ADV
    sb    v0, 0x1d5(s1)
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x26
    bne   v1, v0, k_f2
    move  a0, s1
    jal   F_LAND
    move  a1, zero
    addiu a0, zero, 8
    jal   F_SHAKE
    addiu a1, zero, 0xa
k_f2:
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, k_end
    nop
    jal   F_POSTURE
    move  a0, s0
    move  a0, s1
    addiu a1, zero, 0x1a
    addiu v0, zero, 1
    jal   F_SETSTATE
    sb    v0, 0x1517(s1)
    lhu   v0, 0x4a(s1)
    addiu v1, zero, 0x15
    sb    v1, 0x1518(s1)
    addiu v0, v0, 0x400
    andi  v0, v0, 0xfff
    sh    v0, 0x4a(s1)
    sh    v0, 0x52(s1)
k_end:
    lw    ra, 0x24(sp)
    lw    s3, 0x1c(sp)
    lw    s2, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x28
"""

TABLES_BYTES = 0x60            # TAB_PT (12) + TAB_PV (40) + TAB_KNEE (8) + folga + rascunho (0x20)
OFF_TAB_PT, OFF_TAB_PV, OFF_TAB_KNEE = 0x00, 0x0C, 0x34
OFF_SCR = 0x40                 # rascunho: SCR_BYTES bytes zerados (o codigo os inicializa em k_s0 / p_s0)


class ThrowError(ValueError):
    pass


def pack_pairs(pairs):
    return b"".join(struct.pack("<hh", a, b) for a, b in pairs)


def served_ids(ryu_pac, sagat_pac):
    """({id do EX2: id servido no alpha}, {registro do EX2: slot}) calculados pelo mesmo codigo do conversor."""
    import ex2_anims as A
    import ex2_hits as H
    mapping = A.MAPPINGS[(0x16, 0x0C)]
    _sec0, _poses, redirects, info = A.build_bank(ryu_pac, sagat_pac, mapping)
    _s6, _s7, hit = H.build_hits(ryu_pac, sagat_pac, mapping, info, redirects)
    served = {int(k, 16): int(v, 16) for k, v in info["servido"].items()}
    return served, hit["registros_arremesso"], redirects, info


def throw_inputs(ryu_pac, sagat_pac):
    """Ids de animacao e indices de registro que o codigo novo cita."""
    import ex2_formats as X
    anims = {a["id"]: a for a in X.decode_anims(sagat_pac)}

    def canon(i):
        while anims[i]["same"] is not None:
            i = anims[i]["same"]
        return i

    served, recs, _redir, _info = served_ids(ryu_pac, sagat_pac)
    ids = {name: served[canon(src)] for name, src in ANIM_FROM_EX2.items()}
    return ids, {t: recs[t] for t in THROW_REC_EX2}


class Recipe:
    """Palavras novas de um lado: bloco contiguo a partir de AREA (+0x49A00 no lado 2) e as trocas na tabela."""

    def __init__(self, side, ids, recs):
        self.side = side
        self.d = SIDE_DELTA * side
        self.base = AREA + self.d
        self.ids, self.recs = dict(ids), dict(recs)
        self._build()

    def syms(self):
        s = {k: v for k, v in globals().items() if k.startswith(("F_", "SCR_")) and isinstance(v, int)}
        s.update(self.ids)
        s.update(VOICES)
        s.update(SFX_HIT=SFX_HIT)
        s.update({f"BONE{n}": BONE_ALPHA[0] + BONE_ALPHA[1] * n for n in (2, 3, 12)})
        s.update(REC0=self.recs[0], REC1=self.recs[1], REC2=self.recs[2], REC3=self.recs[0x11])
        s.update(TAB_PT=self.base + OFF_TAB_PT, TAB_PV=self.base + OFF_TAB_PV, TAB_KNEE=self.base + OFF_TAB_KNEE,
                 SCRATCH=self.base + OFF_SCR)
        return s

    def _build(self):
        syms = self.syms()
        data = bytearray(TABLES_BYTES)
        data[OFF_TAB_PT:OFF_TAB_PT + 12] = pack_pairs(TAB_PT)
        data[OFF_TAB_PV:OFF_TAB_PV + 40] = pack_pairs(TAB_PV)
        data[OFF_TAB_KNEE:OFF_TAB_KNEE + 8] = struct.pack("<4h", *TAB_KNEE)
        pwords, plabels = ES.asm(ASM_PUNCH, self.base + TABLES_BYTES, syms)
        kbase = self.base + TABLES_BYTES + 4 * len(pwords)
        kwords, klabels = ES.asm(ASM_KICK, kbase, syms)
        self.labels = {**plabels, **klabels}
        self.punch = (self.base + TABLES_BYTES, len(pwords))
        self.kick = (kbase, len(kwords))
        self.words = list(struct.unpack(f"<{TABLES_BYTES // 4}I", bytes(data))) + pwords + kwords
        self.end = self.base + 4 * len(self.words)
        self.patches = [(DISPATCH + self.d + 4 * 0, self.labels["punch"], DISPATCH_OLD[0] + self.d),
                        (DISPATCH + self.d + 4 * 1, self.labels["kick"], DISPATCH_OLD[1] + self.d)]

    def apply(self, mem):
        """Mesma ordem do plugin: bloco novo, depois as trocas da tabela (cada uma com guarda)."""
        for k, w in enumerate(self.words):
            mem.w32(self.base + 4 * k, w)
        for addr, new, old in self.patches:
            cur = mem.r32(addr)
            if cur not in (old, new):
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{cur:08X}, esperado 0x{old:08X}")
            mem.w32(addr, new)


# --- Disco ------------------------------------------------------------------------------------------------------
def load_files():
    import ex2_to_alpha as T
    if not (T.DISC_A.is_file() and T.DISC_E.is_file()):
        raise SystemExit("precisa de disc-a e disc-ex2 em PlusAlphaProject")
    rd = T.read_disc
    return {
        "ryu_ovl": rd(T.DISC_A, "OVL/PL0C_1.OVL"), "ryu_ovl2": rd(T.DISC_A, "OVL2/PL0C_2.OVL"),
        "ryu_pac": rd(T.DISC_A, "PL/P0C.PAC"), "exe_a": rd(T.DISC_A, T.EXE_A),
        "sag_pac": rd(T.DISC_E, "PL/P16X.PAC"), "sag_ovl": rd(T.DISC_E, "OVL/PL16_1.OVL"),
        "exe_e": rd(T.DISC_E, T.EXE_E),
    }


def stock_mem(side, files):
    """Overlay do Ryu do lado `side` e a janela livre ate o PAC (zeros: o conteudo antigo nao importa)."""
    mem = ES.Mem()
    ovl = files["ryu_ovl2" if side else "ryu_ovl"]
    mem.map(OVL_BASE[side], ovl + bytes(PAC_BASE[side] - OVL_BASE[side] - len(ovl)))
    return mem


# --- Montagem sem disco (testes) e conferencias ----------------------------------------------------------------
def regs_read(w):
    """Registradores que a instrucao `w` le (conjunto) e o que ela escreve por load (registrador ou None)."""
    op, rs, rt, funct = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 63
    reads = set()
    if op == 0:
        if funct in (0, 2, 3):
            reads = {rt}
        elif funct in (8, 9, 0x11, 0x13):
            reads = {rs}
        elif funct in (0x10, 0x12, 0x0C, 0x0D):
            reads = set()
        else:
            reads = {rs, rt}
    elif op in (1, 6, 7) or 8 <= op <= 0xE or 0x20 <= op <= 0x26:
        reads = {rs}
    elif op in (4, 5) or 0x28 <= op <= 0x2E:
        reads = {rs, rt}
    reads.discard(0)
    load = rt if (0x20 <= op <= 0x26 and rt) else None
    return reads, load


def static_problems(rec, ryu_ovl=None):
    """Conferencias que so precisam do codigo montado: alvos, atraso de carga, tamanho e area. Lista de textos."""
    out = []
    lo, hi = rec.base, rec.base + (PAC_BASE[rec.side] - AREA - rec.d)
    out.append(f"area: fim 0x{rec.end:08X} depois de 0x{hi:08X}") if rec.end > hi else None
    for name, (start, n) in (("soco", rec.punch), ("chute", rec.kick)):
        words = rec.words[(start - rec.base) // 4:(start - rec.base) // 4 + n]
        for k, w in enumerate(words):
            pc = start + 4 * k
            op = w >> 26
            if op in (2, 3):
                tgt = (pc & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                if op == 2:
                    if not start <= tgt < start + 4 * n:
                        out.append(f"{name}: j para 0x{tgt:08X} fora da rotina em 0x{pc:08X}")
                elif tgt not in EXE_TARGETS:
                    out.append(f"{name}: jal para 0x{tgt:08X} desconhecido em 0x{pc:08X}")
            elif op in (1, 4, 5, 6, 7):
                off = w & 0xFFFF
                off = off - 0x10000 if off & 0x8000 else off
                tgt = pc + 4 + (off << 2)
                if not start <= tgt < start + 4 * n:
                    out.append(f"{name}: desvio para fora da rotina em 0x{pc:08X}")
            if k + 1 < n:
                _r, load = regs_read(w)
                nxt, _ = regs_read(words[k + 1])
                if load is not None and load in nxt:
                    out.append(f"{name}: atraso de carga em 0x{pc:08X} (a instrucao seguinte le o registrador carregado)")
        # registradores salvos: os que o prologo grava em sp sao os mesmos que o epilogo restaura, e a rotina nao usa
        # nenhum outro s0..s7 / ra sem guarda; o quadro (addiu sp) e o mesmo na entrada e na saida
        epi = words[-5:]
        if epi[-2] != 0x03E00008:
            out.append(f"{name}: epilogo sem jr ra")
        saved = {(w >> 16) & 31 for w in words if w >> 26 == 0x2B and (w >> 21) & 31 == 29 and 16 <= (w >> 16) & 31 <= 31}
        restored = {(w >> 16) & 31 for w in words if w >> 26 == 0x23 and (w >> 21) & 31 == 29 and 16 <= (w >> 16) & 31 <= 31}
        if saved != restored:
            out.append(f"{name}: registradores salvos {sorted(saved)} diferentes dos restaurados {sorted(restored)}")
        used = set()
        for w in words:
            op = w >> 26
            if op in (2, 3, 15):
                used |= {(w >> 16) & 31} if op == 15 else set()
                continue
            used |= {(w >> 21) & 31, (w >> 16) & 31}
            if op == 0:
                used.add((w >> 11) & 31)
        extra = {r for r in used if (16 <= r <= 23 or r == 30) and r not in saved}
        if extra:
            out.append(f"{name}: usa registradores salvos sem guarda: {sorted(extra)}")
        frames = [w for w in words if w >> 26 == 9 and (w >> 16) & 31 == 29 and (w >> 21) & 31 == 29]
        if len(frames) != 2 or sum(((w & 0xFFFF) ^ 0x8000) - 0x8000 for w in frames) != 0:
            out.append(f"{name}: quadro de pilha nao fecha")
        slots = [(w & 0xFFFF) for w in words if w >> 26 == 0x2B and (w >> 21) & 31 == 29]
        if len(set(slots)) != len(slots) or any(o >= -(((frames[0] & 0xFFFF) ^ 0x8000) - 0x8000) for o in slots):
            out.append(f"{name}: posicoes de salvamento repetidas ou fora do quadro")
        # nenhum acesso da receita cai no vetor do motor (+0x1370..+0x13BC): o rascunho mora no bloco novo
        for k, w in enumerate(words):
            if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 9):
                off = w & 0xFFFF
                if VECTOR_RANGE[0] <= off < VECTOR_RANGE[1]:
                    out.append(f"{name}: acesso a +0x{off:X} (vetor do motor) em 0x{start + 4 * k:08X}")
    for sym in ("punch", "kick"):
        if sym not in rec.labels:
            out.append(f"rotulo {sym} ausente")
    return out


EXE_TARGETS = {v for k, v in globals().items() if k.startswith("F_") and isinstance(v, int)}


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def op_signature(w):
    """Chave grosseira da instrucao (opcode e, nas do tipo R, o campo de funcao)."""
    return (w >> 26, w & 63 if w >> 26 == 0 else 0)


def exe_function(exe, load, addr, limit=0x600):
    """Palavras de uma funcao a partir de `addr` ate o jr ra (com o delay slot)."""
    o = addr - load + 0x800
    out = []
    while len(out) < limit and o + 4 <= len(exe):
        w = u32(exe, o)
        out.append(w)
        o += 4
        if w == 0x03E00008:
            out.append(u32(exe, o))
            break
    return out


def similarity(a, b):
    from collections import Counter
    ca, cb = Counter(op_signature(w) for w in a if w), Counter(op_signature(w) for w in b if w)
    inter, union = sum((ca & cb).values()), sum((ca | cb).values())
    return inter / union if union else 1.0


def constants(words):
    """Constantes de 16 bits com sinal dos addiu/ori/slti usados como comparacao ou valor (sem enderecos)."""
    out = set()
    for w in words:
        if w >> 26 in (9, 10, 13):
            v = w & 0xFFFF
            out.add(v - 0x10000 if v & 0x8000 and w >> 26 != 13 else v)
    return out


def check(files):
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    ryu, ryu2, exe_a, exe_e = files["ryu_ovl"], files["ryu_ovl2"], files["exe_a"], files["exe_e"]
    sag_ovl = files["sag_ovl"]
    ids, recs = throw_inputs(files["ryu_pac"], files["sag_pac"])
    # ids de animacao: os quatro que o codigo do Ryu ja pede e os extras servidos
    need((ids["ANIM_PT"], ids["ANIM_PV"], ids["ANIM_KT"], ids["ANIM_KV"]) == (0x31F, 0x320, 0x322, 0x323),
         f"ids dos arremessos diferentes dos que o codigo do Ryu pede: {ids}")
    extras = [ids[k] for k in ("ANIM_KLOOP_T", "ANIM_KFIN_T", "ANIM_KLOOP_V", "ANIM_KFIN_V")]
    need(len(set(extras)) == 4 and min(extras) >= 0x300, f"ids extras repetidos: {extras}")
    need(sorted(recs) == sorted(THROW_REC_EX2) and len(set(recs.values())) == 4, f"registros: {recs}")
    need(RYU_OVL_SIZE == len(ryu) == len(ryu2), f"tamanho do overlay do Ryu: {len(ryu):#x}, {len(ryu2):#x}")

    # os roteiros e a tabela das joelhadas sao os do EX2
    for name, addr, pairs in EX2_TABLES:
        o = addr - EX2_OVL_BASE
        need(sag_ovl[o:o + 4 * len(pairs)] == pack_pairs(pairs), f"{name}: numeros diferentes do EX2 em 0x{addr:08X}")
    need(sag_ovl[EX2_KNEE - EX2_OVL_BASE:][:8] == struct.pack("<4h", *TAB_KNEE), "limites das joelhadas diferentes do EX2")
    # a tabela do EX2 e terminada em 0x7FFF? (as duas terminam em quadro 200: nunca alcancado)
    need(TAB_PT[-1][0] == 200 and TAB_PV[-1][0] == 200, "ultimo quadro do roteiro")

    # constantes de quadro e de valores mantidas do EX2
    ex2_words = [u32(sag_ovl, o) for o in range(EX2_PUNCH - EX2_OVL_BASE, EX2_KICK_END - EX2_OVL_BASE, 4)]
    ex2_consts = constants(ex2_words)
    for c in KEEP_CONSTANTS:
        need(c in ex2_consts, f"constante {c:#x} nao aparece nos arremessos do EX2")

    # a partida da reacao 0x56 do EX2 (o que o soco faz por conta propria): 0x1AC, -5 e a chamada de 0x801A776C
    r56 = exe_function(exe_e, 0x80130000, EX2_REACTION_56, 16)
    need({0x1AC, -5} <= constants(r56) and (0x0C000000 | (0x801A776C >> 2 & 0x03FFFFFF)) in r56,
         "partida da reacao 0x56 do EX2 diferente do esperado")
    # equivalencia das chamadas (forma da funcao nos dois executaveis)
    for a, e, minimum in CALL_PAIRS:
        wa, we = exe_function(exe_a, 0x80101000, a), exe_function(exe_e, 0x80130000, e)
        sim = similarity(wa, we)
        need(sim >= minimum, f"chamada 0x{a:08X} (alpha) x 0x{e:08X} (EX2): semelhanca {sim:.2f} < {minimum}")
    # o avanco de quadro (F_ADV): a troca de animacao do alpha o chama logo depois da rotina de troca, como a do EX2
    jals = lambda ws: [(w & 0x03FFFFFF) << 2 | 0x80000000 for w in ws if w >> 26 == 3]   # noqa: E731
    need(jals(exe_function(exe_a, 0x80101000, F_SETANIM))[1:2] == [F_ADV], "troca de animacao do alpha nao chama F_ADV")
    need(jals(exe_function(exe_e, 0x80130000, 0x8013DC14))[1:2] == [0x8013ECEC], "troca de animacao do EX2")
    # o tremor de tela: dois sh nos campos +0x5A/+0x5C da estrutura de camera (EX2) e +0x351A/+0x351C (alpha)
    wa, we = exe_function(exe_a, 0x80101000, F_SHAKE, 8), exe_function(exe_e, 0x80130000, F_SHAKE_EX2, 8)
    need([w & 0xFFFF for w in wa if w >> 26 == 0x29] == [0x351A, 0x351C], "tremor de tela do alpha")
    need([w & 0xFFFF for w in we if w >> 26 == 0x29] == [0x5A, 0x5C], "tremor de tela do EX2")
    # a tabela de ossos: base e passo (0x8015D040 do alpha usa +0x244 e *0xC0; 0x801AB434 do EX2, +0x24C e *0xD8)
    wa, we = exe_function(exe_a, 0x80101000, F_LAND), exe_function(exe_e, 0x80130000, 0x801AB434)
    need(any((w >> 26) == 9 and (w & 0xFFFF) == 0x244 for w in wa), "osso do alpha: +0x244")
    need(any((w >> 26) == 9 and (w & 0xFFFF) == 0x24C for w in we), "osso do EX2: +0x24C")
    need(any((w >> 26) == 0 and (w & 63) == 0 and ((w >> 6) & 31) == 6 for w in wa), "osso do alpha: passo 0xC0 (sll 6)")

    # (o rascunho nao fica mais na estrutura do lutador: ver static_problems, que confere que nenhum acesso da receita cai
    # no vetor reiniciado pelo motor, +0x1370..+0x13BC)

    # area nova: ninguem do executavel nem do overlay do Ryu aponta para ela (lui + addiu/ori e palavras soltas)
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

    # por lado: guardas, codigo, area, aplicacao
    for side in (0, 1):
        rec = Recipe(side, ids, recs)
        tag = f"lado {side + 1}"
        for p in static_problems(rec):
            need(False, f"{tag}: {p}")
        mem = stock_mem(side, files)
        for k in range(2):
            need(mem.r32(DISPATCH + rec.d + 4 * k) == DISPATCH_OLD[k] + rec.d, f"{tag}: palavra original da tabela [{k}]")
        need(rec.base == AREA + rec.d and rec.base >= OVL_BASE[side] + ((RYU_OVL_SIZE + 0x7FF) & ~0x7FF),
             f"{tag}: area antes do fim do ultimo setor do overlay")
        need(rec.end <= PAC_BASE[side], f"{tag}: area passa do PAC (fim 0x{rec.end:08X})")
        before = bytes(mem.read(OVL_BASE[side], PAC_BASE[side] - OVL_BASE[side]))
        rec.apply(mem)
        once = bytes(mem.read(OVL_BASE[side], PAC_BASE[side] - OVL_BASE[side]))
        rec.apply(mem)
        need(once == bytes(mem.read(OVL_BASE[side], PAC_BASE[side] - OVL_BASE[side])), f"{tag}: aplicacao nao idempotente")
        changed = {OVL_BASE[side] + i for i in range(len(before)) if before[i] != once[i]}
        allowed = set(range(rec.base, rec.end)) | {a + k for a, _n, _o in rec.patches for k in range(4)}
        need(changed <= allowed, f"{tag}: bytes alterados fora da area e da tabela")
        # o despachante do overlay (lbu +0x1517 ; tabela ; jalr) muda so nas palavras de endereco do lado 2
        f1, f2 = (DISPATCH_FN - OVL_BASE[0]), (DISPATCH_FN - OVL_BASE[0])
        diff = [k for k in range(0, 0x40, 4) if u32(ryu, f1 + k) != u32(ryu2, f2 + k)]
        need(len(diff) <= 4, f"despachante do lado 2 difere em {len(diff)} palavras")
        # tabela do lado 2 = tabela do lado 1 + delta
        for k in range(3):
            need(u32(ryu2, DISPATCH - OVL_BASE[0] + 4 * k) == u32(ryu, DISPATCH - OVL_BASE[0] + 4 * k) + SIDE_DELTA,
                 f"tabela de despacho [{k}] do lado 2")

    for p in problems:
        print("FALHA:", p)
    return not problems


# --- Cabecalho C ------------------------------------------------------------------------------------------------
def emit_header(files):
    ids, recs = throw_inputs(files["ryu_pac"], files["sag_pac"])
    out = ["/* Gerado por tools/sagat_throw_recipe.py: nao editar. */",
           "/* Receita dos arremessos do Sagat: palavras novas e trocas da tabela. Sem bytes do jogo. */",
           "#ifndef SAGAT_THROW_RECIPE_H", "#define SAGAT_THROW_RECIPE_H", "", "#include <stdint.h>", "",
           "/* Ids servidos para as animacoes 0x326, 0x327, 0x329 e 0x32A do EX2 e slots dos registros 0, 1, 2 e 0x11:",
           "   o plugin so aplica se o PAC convertido deu os mesmos valores (Ex2Pac.throw_anim e throw_rec). */",
           "static const uint16_t sg_expect_anim[4] = {" +
           ", ".join(f"0x{ids[k]:X}u" for k in ("ANIM_KLOOP_T", "ANIM_KFIN_T", "ANIM_KLOOP_V", "ANIM_KFIN_V")) + "};",
           "static const uint8_t sg_expect_rec[4] = {" + ", ".join(f"{recs[t]}u" for t in THROW_REC_EX2) + "};", "",
           "typedef struct { uint32_t addr, value, old; } SgPatch;", ""]
    for side in (0, 1):
        rec = Recipe(side, ids, recs)
        out.append(f"/* Lado {side + 1}: bloco novo em 0x{rec.base:08X} ({len(rec.words)} palavras, ate 0x{rec.end:08X}; "
                   f"soco 0x{rec.labels['punch']:08X}, chute 0x{rec.labels['kick']:08X}). */")
        out.append(f"#define SG_BLOCK_BASE_SIDE{side + 1} 0x{rec.base:08X}u")
        out.append(f"static const uint32_t sg_block_side{side + 1}[{len(rec.words)}] = {{")
        for i in range(0, len(rec.words), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.words[i:i + 6]) + ",")
        out.append("};")
        out.append(f"static const SgPatch sg_patches_side{side + 1}[2] = {{")
        out += [f"    {{0x{a:08X}u, 0x{n:08X}u, 0x{o:08X}u}}," for a, n, o in rec.patches]
        out += ["};", ""]
    out += ["#endif", ""]
    return "\n".join(out)


def listing(files):
    ids, recs = throw_inputs(files["ryu_pac"], files["sag_pac"])
    print("ids:", {k: hex(v) for k, v in ids.items()})
    print("registros (EX2 -> slot):", {hex(k): v for k, v in recs.items()})
    for side in (0, 1):
        rec = Recipe(side, ids, recs)
        print(f"lado {side + 1}: bloco 0x{rec.base:08X}..0x{rec.end:08X} ({rec.end - rec.base:#x} bytes de "
              f"{PAC_BASE[side] - rec.base:#x}); soco 0x{rec.labels['punch']:08X} ({rec.punch[1]} palavras); "
              f"chute 0x{rec.labels['kick']:08X} ({rec.kick[1]} palavras)")
        for a, n, o in rec.patches:
            print(f"   tabela 0x{a:08X}: 0x{o:08X} -> 0x{n:08X}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_throw_recipe.h"))
    args = ap.parse_args(argv)
    files = load_files()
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
