"""Bola do super Sonic Boom do Guile (receita em guile_patch_recipe.py): o do Arcade do EX2, com a regra do Shinku-Hadou-Ken do Ryu.

O EX2 de PS1 nao tem o golpe, mas guarda restos dele no objeto do Sonic Boom (marca +3): a velocidade e o freio (0x8003126C), o giro
(0x80031E08), a troca para a lamina amarela (0x80031AD8), o rastro de 8 pares de laminas e os seus brilhos (0x800313D0) e o historico
de posicoes (0x80031B94). A rotina que desenhava sumiu; o desenho daqui foi refeito pelo video do Arcade do usuario: duas laminas
cruzadas que giram em volta do eixo do voo, com a ponta sempre para a frente, e copias atrasadas que vao apagando.

Os acertos, a pausa entre eles e os registros sao os do Shinku-Hadou-Ken (0x8004BB38 do overlay do Ryu), nos mesmos campos do objeto:
+0xA acertos que faltam, +0xC pausa, +0x72 registro. Assim os dois se anulam quando se chocam.

Rotinas: `boom` (a0 = objeto tipo 4 com +0x10BF = 1), `boom_trail` e `boom_blades`. Estagios (+4): 0 comeco, 1 presa (+5 = 0) ou voando,
2 acertou, 3 e 4 pausa do acerto ou do choque, 5 apaga, 6 libera."""

import struct

HITS, PAUSE = 5, 3                          # Shinku-Hadou-Ken: 0x8004BDA0 e 0x8004C350
SPEED, BRAKE, SPIN = 0x1A0, -2, 0x80        # Arcade (restos no EX2)
LIFE, RADIUS = 0x60, 0x20                   # Shinku-Hadou-Ken: linha do tipo 6 no executavel
HOLD = 1                                    # a bola sai no quadro em que nasce (no Typhoon, 6 depois): a partida do Shinku-Hadou-Ken
SHADES = (0x80, 0x70, 0x50, 0x28)           # a lamina e as copias, uma a cada dois quadros: acertado pelo video (os restos tem 8, e o
                                            # rastro ficava bem mais comprido que o do Arcade)
FADE = 8                                    # quadros para apagar
SIZE_SHIFT = 5                              # meia lamina = 4096 >> 5 = 128
ANGLE, DIM, TRAIL, PRIMS = 0xB4, 0xB6, 0xC0, 0x150     # no objeto: giro, apagado, 7 x {x, y, z, giro}, 2 x 8 poligonos
STEPS = 2 * len(SHADES) - 1                 # entradas do historico
PRIM_BYTES = 2 * len(SHADES) * 40
SYMS = {"B_PAUSE": 0x801C2E22, "B_FLASH": 0x801EBBF8, "B_CENTER": 0x801D350E, "B_CENTERZ": 0x801D3516, "B_WIDTH": 0x801D3518,
        "B_CAMERA": 0x801D19B4, "B_BUFFER": 0x801D7974, "B_OT": 0x801D78F8, "RSIN": 0x8019C0B8, "RCOS": 0x8019C184,
        "B_STOP": 0x80159F18, "B_VEL": 0x80159E90, "B_MOVE": 0x80159FD8, "B_HOMING": 0x8015A180, "B_NOTIFY": 0x80150318,
        "B_EFFECT": 0x80123BA8}


def consts():
    """CONSTS da receita: os brilhos."""
    return {"B_SHADES": struct.unpack("<I", bytes(SHADES))}


def source(record, voice, u, v, clut_x, clut_v, page):
    """ASM. `record`: vaga do primeiro dos HITS registros; `voice`: fala da saida; (u, v) da lamina e paleta na folha do lado 1."""
    camera = "".join(f"    lw    t{k}, {4 * k}(v0)\n" for k in range(8)) + "".join(f"    ctc2  t{k}, {k}\n" for k in range(8))
    saved = ("s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "fp", "ra")
    corners = ""
    for k, (x, z, op) in enumerate((("t6", "t7", "subu"), ("t8", "t9", "subu"), ("t6", "t7", "addu"), ("t8", "t9", "addu"))):
        corners += f"""
    {op}  v0, {x}, t3
    sh    v0, {8 * k}(a0)
    {op}  v0, t1, s6
    sh    v0, {8 * k + 2}(a0)
    {op}  v0, {z}, t5
    sh    v0, {8 * k + 4}(a0)"""
    return f"""
boom:
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    ra, 0x18(sp)
    move  s0, a0
    lui   v0, %hi(B_PAUSE)          # jogo parado ou clarao de super: so desenha
    lbu   v0, %lo(B_PAUSE)(v0)
    lui   v1, %hi(B_FLASH)
    bnez  v0, bm_draw
    lbu   v1, %lo(B_FLASH)(v1)
    lbu   v0, 4(s0)
    andi  v1, v1, 0x20
    bnez  v1, bm_draw
    ori   v1, zero, 1
    beqz  v0, bm_start
    nop
    beq   v0, v1, bm_active
    ori   v1, zero, 2
    beq   v0, v1, bm_hit
    ori   v1, zero, 5
    beq   v0, v1, bm_fade
    ori   v1, zero, 6
    bne   v0, v1, bm_rearm          # 3 e 4
    nop
    b     bm_end
    sw    zero, 0(s0)

bm_start:
    jal   B_STOP                    # zera o que o ocupante anterior deixou
    move  a0, s0
    ori   v0, zero, 1
    sb    v0, 4(s0)
    sb    zero, 5(s0)
    ori   v0, zero, {HITS}
    sh    v0, 0xa(s0)
    ori   v0, zero, {HOLD}
    sh    v0, 0xc(s0)
    ori   v0, zero, {LIFE}
    sh    v0, 8(s0)
    ori   v0, zero, {record}
    sb    v0, 0x72(s0)
    ori   v0, zero, {RADIUS}
    sb    v0, 0x10c0(s0)
    lhu   v0, 0x70(s0)
    sw    zero, {ANGLE}(s0)         # giro e apagado
    andi  v0, v0, 0xffe7
    sh    v0, 0x70(s0)

bm_active:
    lbu   v0, 5(s0)
    lw    s1, 0x10b4(s0)
    bnez  v0, bm_fly
    ori   v0, zero, 0x13
    lbu   v1, 0x1512(s1)
    nop
    beq   v1, v0, bm_holding
    ori   v0, zero, 6
    b     bm_end                    # ele saiu do golpe antes da bola
    sb    v0, 4(s0)
bm_holding:
    lhu   v0, 0xc(s0)
    nop
    addiu v0, v0, -1
    bnez  v0, bm_end
    sh    v0, 0xc(s0)
    ori   v0, zero, 1               # a saida: da mao dele, como o Sonic Boom (0x800476C0)
    sb    v0, 5(s0)
    sb    v0, 7(s0)
    ori   v0, zero, 7               # desenha, acerta e guia a camera
    sb    v0, 0x10c1(s0)
    jal   RSIN
    lh    a0, 0x4a(s0)
    sll   v1, v0, 3
    subu  v1, v1, v0
    sra   v1, v1, 7                 # seno * 0xE0
    lhu   v0, 0x3d8(s1)
    nop
    subu  v0, v0, v1
    sh    v0, 0x12(s0)
    jal   RCOS
    lh    a0, 0x4a(s0)
    sll   v1, v0, 3
    subu  v1, v1, v0
    sra   v1, v1, 7
    lhu   v0, 0x3e0(s1)
    nop
    subu  v0, v0, v1
    sh    v0, 0x1a(s0)
    lhu   v0, 0x16(s1)
    nop
    addiu v0, v0, -0x130
    sh    v0, 0x16(s0)
    ori   v0, zero, {SPEED}
    sw    v0, 0x40(s0)
    addiu v0, zero, {BRAKE}
    sw    v0, 0x44(s0)
    jal   B_VEL
    move  a0, s0
    lbu   a0, 2(s1)
    lhu   a1, 0x70(s1)
    ori   a2, zero, {voice}
    move  a3, zero
    jal   F_VOICE
    andi  a1, a1, 1
    jal   B_NOTIFY
    move  a0, s0
    ori   s1, zero, {STEPS}         # o rastro nasce todo no mesmo lugar
bm_fill:
    jal   boom_trail
    move  a0, s0
    addiu s1, s1, -1
    bnez  s1, bm_fill
    nop
    b     bm_draw
    nop

bm_fly:
    lui   v0, %hi(B_CENTER)         # fora do alcance da camera ou no fim da vida: apaga
    lh    v0, %lo(B_CENTER)(v0)
    lh    v1, 0x12(s0)
    lui   a0, %hi(B_CENTERZ)
    lh    a0, %lo(B_CENTERZ)(a0)
    subu  v0, v0, v1
    mult  v0, v0
    lh    v1, 0x1a(s0)
    mflo  a1
    subu  a0, a0, v1
    lui   s1, %hi(B_WIDTH)
    mult  a0, a0
    lh    s1, %lo(B_WIDTH)(s1)
    mflo  a0
    sra   s1, s1, 1
    addiu s1, s1, -0x160
    jal   SQRT
    addu  a0, a1, a0
    slt   v0, s1, v0
    bnez  v0, bm_vanish
    nop
    lhu   v0, 8(s0)
    nop
    addiu v0, v0, -1
    sll   v1, v0, 16
    bnez  v1, bm_homing
    sh    v0, 8(s0)
bm_vanish:
    jal   boom_off
    move  a0, s0
bm_homing:                          # curva leve para o adversario dentro de 90 graus, como as outras magias
    lw    v0, 0x68(s0)
    lh    a0, 0x12(s0)
    lh    a1, 0x1a(s0)
    lh    v1, 0x12(v0)
    lh    v0, 0x1a(v0)
    subu  a0, a0, v1
    jal   ATAN
    subu  a1, a1, v0
    lh    v1, 0x4a(s0)
    nop
    subu  v0, v0, v1
    addiu v0, v0, 0x200
    andi  v0, v0, 0xfff
    slti  v0, v0, 0x400
    beqz  v0, bm_move
    move  a0, s0
    jal   B_HOMING
    ori   a1, zero, 4
bm_move:
    jal   B_MOVE
    move  a0, s0
    b     bm_anim
    nop

bm_hit:                             # Ryu 0x8004C298: o golpe dele acertou, e pode ser cancelado
    lw    a0, 0x10b4(s0)
    lh    v1, 0x10bc(s0)
    ori   v0, zero, 3
    lh    a1, 0x1d6(a0)
    sb    v0, 4(s0)
    bne   v1, a1, bm_rearm
    nop
    lbu   v0, 0x1521(a0)
    lhu   v1, 0x70(a0)
    ori   v0, v0, 0x80
    ori   v1, v1, 0x4000
    sb    v0, 0x1521(a0)
    sh    v1, 0x70(a0)
bm_rearm:                           # Ryu 0x8004C304
    lbu   v0, 5(s0)
    nop
    bnez  v0, bm_wait
    lhu   v0, 0xa(s0)
    nop
    addiu v0, v0, -1
    beqz  v0, bm_burst
    sh    v0, 0xa(s0)
    ori   v0, zero, 1
    sb    v0, 5(s0)
    ori   v0, zero, {PAUSE}
    sh    v0, 0xc(s0)
    lw    v0, 0x40(s0)
    move  a0, s0
    sra   v0, v0, 3
    jal   B_VEL
    sw    v0, 0x40(s0)
    b     bm_anim
    nop
bm_wait:
    jal   B_MOVE
    move  a0, s0
    lhu   v0, 0xc(s0)
    nop
    addiu v0, v0, -1
    bnez  v0, bm_anim
    sh    v0, 0xc(s0)
    ori   v0, zero, 1
    sb    v0, 4(s0)
    lbu   v1, 0x10c1(s0)
    lbu   v0, 0x72(s0)
    ori   v1, v1, 2
    sb    v1, 0x10c1(s0)
    addiu v0, v0, 1
    sb    v0, 0x72(s0)
    lw    v0, 0x40(s0)
    move  a0, s0
    sll   v0, v0, 3
    jal   B_VEL
    sw    v0, 0x40(s0)
    b     bm_anim
    nop
bm_burst:                           # o ultimo acerto: a explosao do Sonic Boom (0x80047A0C), e as laminas apagam
    jal   B_EFFECT
    nop
    beqz  v0, bm_spent
    ori   v1, zero, 1
    sb    v1, 0(v0)
    ori   v1, zero, 0xa
    sb    v1, 2(v0)
    lhu   v1, 0x70(s0)
    lhu   a0, 0x12(s0)
    andi  v1, v1, 1
    sb    v1, 3(v0)
    sh    a0, 0x3a(v0)
    lhu   a0, 0x16(s0)
    lhu   a1, 0x1a(s0)
    addiu a0, a0, -0x20
    sh    a0, 0x3e(v0)
    sh    a1, 0x42(v0)
bm_spent:
    jal   boom_off
    move  a0, s0
    b     bm_anim
    nop

bm_fade:
    lbu   v0, 5(s0)
    ori   v1, zero, 1
    bnez  v0, bm_fading
    lw    v0, 0x40(s0)
    sb    v1, 5(s0)
    move  a0, s0
    sra   v0, v0, 3
    jal   B_VEL
    sw    v0, 0x40(s0)
bm_fading:
    jal   B_MOVE
    move  a0, s0
    lhu   v0, {DIM}(s0)
    nop
    addiu v0, v0, 1
    sltiu v1, v0, {FADE}
    bnez  v1, bm_anim
    sh    v0, {DIM}(s0)
    ori   v0, zero, 6
    sb    v0, 4(s0)
    b     bm_end
    sb    zero, 0x10c1(s0)

bm_anim:
    lhu   v0, {ANGLE}(s0)
    nop
    addiu v0, v0, {SPIN}
    andi  v0, v0, 0xfff
    sh    v0, {ANGLE}(s0)
    jal   boom_trail
    move  a0, s0
bm_draw:
    lbu   v0, 0x10c1(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, bm_end
    nop
    jal   boom_blades
    move  a0, s0
bm_end:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20

boom_off:                           # a0 = objeto: nao acerta mais, e comeca a apagar
    ori   v0, zero, 5
    sb    v0, 4(a0)
    sb    zero, 5(a0)
    ori   v0, zero, 9
    jr    ra
    sb    v0, 0x10c1(a0)

boom_trail:                         # a0 = objeto: a posicao de agora entra na frente do historico
    addiu v1, a0, {TRAIL + 8 * (STEPS - 1)}
    addiu a1, a0, {TRAIL}
bt_shift:
    lw    v0, -8(v1)
    lw    a2, -4(v1)
    sw    v0, 0(v1)
    sw    a2, 4(v1)
    addiu v1, v1, -8
    bne   v1, a1, bt_shift
    nop
    lhu   v0, 0x12(a0)
    lhu   v1, 0x16(a0)
    sh    v0, 0(a1)
    sh    v1, 2(a1)
    lhu   v0, 0x1a(a0)
    lhu   v1, {ANGLE}(a0)
    sh    v0, 4(a1)
    jr    ra
    sh    v1, 6(a1)

boom_blades:                        # a0 = objeto: a lamina e as copias, cada uma um par de poligonos cruzados
    addiu sp, sp, -0x48
{"".join(f"    sw    {r}, {0x18 + 4 * k}(sp)" + chr(10) for k, r in enumerate(saved))}    move  s0, a0
    lui   v0, %hi(B_CAMERA)
    addiu v0, v0, %lo(B_CAMERA)
{camera}    jal   RSIN                      # (s1, s2) = direcao do voo, no chao, com 128 de comprimento
    lh    a0, 0x4a(s0)
    negu  v0, v0
    sra   s1, v0, {SIZE_SHIFT}
    jal   RCOS
    lh    a0, 0x4a(s0)
    negu  v0, v0
    sra   s2, v0, {SIZE_SHIFT}
    lui   v0, %hi(B_BUFFER)
    lw    v0, %lo(B_BUFFER)(v0)
    lhu   v1, 0x70(s0)
    negu  v0, v0
    andi  v0, v0, {PRIM_BYTES}
    addu  s3, s0, v0
    addiu s3, s3, {PRIMS}
    andi  v1, v1, 1
    sll   v1, v1, 7                 # a folha do lado 2 fica 128 linhas abaixo
    addiu v0, v1, {clut_v}
    sll   v0, v0, 6
    ori   v0, v0, {clut_x // 16}
    sll   v0, v0, 16
    addiu v1, v1, {v}
    sll   v1, v1, 8
    ori   v1, v1, {u}
    or    v0, v0, v1
    sw    v0, 0x40(sp)
    move  s4, zero
    addiu s7, s0, {TRAIL}
bb_row:
    lui   v0, %hi(B_SHADES)
    addiu v0, v0, %lo(B_SHADES)
    addu  v0, v0, s4
    lbu   v1, 0(v0)
    lhu   a0, {DIM}(s0)
    nop
    sll   a0, a0, 4
    subu  v1, v1, a0
    blez  v1, bb_next
    sll   v0, v1, 8
    or    v0, v0, v1
    sll   a0, v1, 16
    or    v0, v0, a0
    lui   fp, 0x2e00                # poligono de 4 pontos com textura, somado ao fundo
    or    fp, fp, v0
    jal   RSIN
    lh    a0, 6(s7)
    sra   s5, v0, {SIZE_SHIFT}
    jal   RCOS
    lh    a0, 6(s7)
    sra   s6, v0, {SIZE_SHIFT}
    sw    zero, 0x10(sp)
bb_blade:                           # (t3, s6, t5) = a largura da lamina, de pe (s6) ou deitada (t3, t5)
    mult  s2, s5
    mflo  t3
    sra   t3, t3, 7
    nop
    mult  s1, s5
    mflo  t5
    negu  t5, t5
    sra   t5, t5, 7
    lh    t0, 0(s7)
    lh    t1, 2(s7)
    lh    t2, 4(s7)
    sra   v0, s1, 1                 # a ponta fica 64 a frente do centro da magia
    subu  t0, t0, v0
    sra   v0, s2, 1
    subu  t2, t2, v0
    addiu t1, t1, -0x20
    subu  t6, t0, s1
    subu  t7, t2, s2
    addu  t8, t0, s1
    addu  t9, t2, s2
    lui   a0, 0x1f80{corners}
    lwc2  0, 0(a0)
    lwc2  1, 4(a0)
    lwc2  2, 8(a0)
    lwc2  3, 0xc(a0)
    lwc2  4, 0x10(a0)
    lwc2  5, 0x14(a0)
    nop
    nop
    rtpt
    swc2  12, 8(s3)
    swc2  13, 0x10(s3)
    swc2  14, 0x18(s3)
    lwc2  0, 0x18(a0)
    lwc2  1, 0x1c(a0)
    nop
    nop
    rtps
    swc2  14, 0x20(s3)
    mfc2  t0, 19
    nop
    sra   t0, t0, 3
    addiu v0, t0, -0x31
    sltiu v0, v0, 0x3cf
    beqz  v0, bb_skip
    lui   v0, 0x0900
    sw    v0, 0(s3)
    sw    fp, 4(s3)
    lw    v0, 0x40(sp)
    lui   v1, {page}
    sw    v0, 0xc(s3)
    andi  v0, v0, 0xffff
    addiu t1, v0, 0x3f
    or    v1, v1, t1
    sw    v1, 0x14(s3)
    addiu v0, v0, 0x3f00
    sw    v0, 0x1c(s3)
    addiu t1, t1, 0x3f00
    sw    t1, 0x24(s3)
    lui   a0, %hi(B_OT)
    lw    a0, %lo(B_OT)(a0)
    sll   t0, t0, 2
    addu  a0, a0, t0
    addiu a0, a0, 0x80
    jal   ADDPRIM
    move  a1, s3
bb_skip:
    addiu s3, s3, 40
    lw    v0, 0x10(sp)
    ori   v1, zero, 1
    bnez  v0, bb_next
    sw    v1, 0x10(sp)
    move  v0, s5                    # a outra lamina: um quarto de volta
    move  s5, s6
    b     bb_blade
    negu  s6, v0
bb_next:
    addiu s4, s4, 1
    slti  v0, s4, {len(SHADES)}
    bnez  v0, bb_row
    addiu s7, s7, 16
{"".join(f"    lw    {r}, {0x18 + 4 * k}(sp)" + chr(10) for k, r in reversed(list(enumerate(saved))))}    jr    ra
    addiu sp, sp, 0x48
"""
