#!/usr/bin/env python3
"""Desenho da bola do Kiko-Sho-Goku (nivel 3 da Chun-Li no EX2 Plus) traduzido para o motor do alpha.

Origem (overlay da Chun-Li do EX2): tick 0x80032920 (animacao 0x800329D4..0x80032B5C), primitivas 0x80032CF0..0x80033034
e desenho 0x800332D0..0x80033D34. So o caso strength = 1 (0x10 faiscas). O codigo e reescrito (compactado), com as
mesmas primitivas, as mesmas operacoes do GTE e os mesmos consumos do rand.

`goku_ball(base)` devolve (palavras, rotulos). Entradas, todas com a0 = objeto e convencao de chamada normal:
  ball_init  raio (+0xEC0) = RADIUS, primitivas e fases;
  ball_tick  animacao aleatoria de um quadro (nao desenha; quem chama decide se chama ball_draw);
  ball_draw  monta os vertices e encadeia na OT.
So escreve na pilha, no scratchpad 0x1F800000..0x1F800107, no objeto (+0xB4..+0xEC1) e, pelo AddPrim/rand, na OT e na
semente. Diferencas para o EX2: profundidade na convencao do alpha (z = SZ3 >> 3, faixa 0x31..0x3FF, entrada
OT + 0x80 + 4z, faiscas em OT - 4); RotMatrix do alpha no lugar de identidade + RotMatrixZ (o alpha nao tem RotMatrixZ,
e a tabela rcossin dele difere em 1 em parte dos cossenos); raio <= 2 zera a faisca (o EX2 cairia em divisao por zero).
Nao faz o que o trecho do EX2 faz fora do desenho: obj+0x70 &= ~0x19 e o campo area+0 (+0xB4), que sao do estado do
objeto.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sagat_special_recipe as SP  # noqa: E402  (montador)

RADIUS = 0x200                  # u16 em obj+0xEC0 (EX2: obj+0xC2)
AREA, AREA_RADIUS = 0xB4, 0xEC0  # area de desenho (0xE0C bytes; EX2: obj+0xD8) e o raio logo depois

# Texturas no alpha (medidas na VRAM do jogo) e as originais do EX2 (so para o teste diferencial).
TPAGE = 0x002B                  # pagina (704,0), 4 bits, abr = 1 (aditivo)
GLOW_UV = (0xEF, 0xCF)          # GT3: texel unico (indice 15)
GLOW_CLUT = 0x7F10              # (256,508)
SPARK_UV = (0xE4, 0xC4)         # FT4: canto
SPARK_SIDE = 23
SPARK_CLUT = 0x7C50             # (256,497)
ALPHA_TEX = {"tpage": TPAGE, "glow_uv": GLOW_UV, "glow_clut": GLOW_CLUT, "spark_uv": SPARK_UV,
             "spark_side": SPARK_SIDE, "spark_clut": SPARK_CLUT}
EX2_TEX = {"tpage": 0x003C, "glow_uv": (0x20, 0x90), "glow_clut": 0x7A1D, "spark_uv": (0x40, 0x80),
           "spark_side": 7, "spark_clut": 0x7A19}

# Enderecos do alpha (SLUS_005.48)
SYMS = {
    "BILLBOARD": 0x801D1A04, "CAMERA": 0x801D19B4, "BUFFER": 0x801D7974, "OT_PTR": 0x801D78F8,
    "ADDPRIM": 0x8010C72C, "RAND": 0x801938B0, "RSIN": 0x8019C0B8, "RCOS": 0x8019C184,
    "ROTMATRIX": 0x8019E440, "APPLYMATRIX": 0x8019D5C0, "SETSEMI": 0x801948DC,
    "SETG3": 0x80194954, "SETGT3": 0x80194968, "SETFT4": 0x80194990,
}

_GTE = {"rtps": 0x4A180001, "rtpt": 0x4A280030,
        "mvmva_ir": 0x4A49E012,     # rotacao x IR, sem translacao, sf = 1
        "mvmva_v0": 0x4A480012}     # rotacao x V0 + translacao, sf = 1
_COP2_MOVE = {"mfc2": 0, "mtc2": 4, "ctc2": 6}


def _special(line):
    """Palavra de uma instrucao que o montador nao conhece (GTE, multiplicacao e divisao), ou None."""
    op, _, rest = line.partition(" ")
    a = [x.strip() for x in rest.split(",")] if rest else []
    if op in _GTE:
        return _GTE[op]
    if op in _COP2_MOVE:            # mtc2 rt, numero
        return (0x12 << 26) | (_COP2_MOVE[op] << 21) | (SP.REGS[a[0]] << 16) | (int(a[1], 0) << 11)
    if op in ("lwc2", "swc2"):      # lwc2 numero, desloc(base)
        off, _, base = a[1].partition("(")
        return ((0x32 if op == "lwc2" else 0x3A) << 26) | (SP.REGS[base[:-1]] << 21) | (int(a[0], 0) << 16) | (
            int(off, 0) & 0xFFFF)
    if op in ("mult", "divu"):
        return (SP.REGS[a[0]] << 21) | (SP.REGS[a[1]] << 16) | (0x18 if op == "mult" else 0x1B)
    if op in ("mfhi", "mflo"):
        return (SP.REGS[a[0]] << 11) | (0x10 if op == "mfhi" else 0x12)
    return None


_SAVED = ("s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "fp", "ra")
_PROLOGUE = "addiu sp, sp, -0x40\n" + "".join(f"sw {r}, {0x18 + 4 * i}(sp)\n" for i, r in enumerate(_SAVED))
_EPILOGUE = "".join(f"lw {r}, {0x18 + 4 * i}(sp)\n" for i, r in reversed(list(enumerate(_SAVED)))) + "jr ra\naddiu sp, sp, 0x40\n"


def _trunc12(tag):
    """v0 = v0 / 4096 com truncamento para zero."""
    return f"""
    bgez v0, {tag}
    nop
    addiu v0, v0, 0xfff
{tag}:
    sra v0, v0, 12
"""


def _source(tex):
    u, v = tex["glow_uv"]
    su, sv = tex["spark_uv"]
    su2, sv2 = su + tex["spark_side"], sv + tex["spark_side"]
    init = f"""
ball_init:                          # EX2 0x80032CF0..0x80033034
{_PROLOGUE}
    move s0, a0
    addiu v0, zero, {RADIUS}
    sh v0, {AREA_RADIUS}(s0)
    addiu s7, s0, {AREA}
    addiu s2, s7, 0x28              # 16 GT3 do brilho (area+0x28, dois buffers de 0x280)
    addiu s3, zero, 16
i_glow:
    jal SETGT3
    move a0, s2
    move a0, s2
    jal SETSEMI
    addiu a1, zero, 1
    addiu v0, zero, 0x90
    sb v0, 4(s2)
    addiu v0, zero, 0x50
    sb v0, 5(s2)
    addiu v0, zero, 0xf0
    sb v0, 6(s2)
    sb zero, 0x10(s2)
    sb zero, 0x11(s2)
    sb zero, 0x12(s2)
    sb zero, 0x1c(s2)
    sb zero, 0x1d(s2)
    sb zero, 0x1e(s2)
    addiu v0, zero, {u}
    sb v0, 0xc(s2)
    sb v0, 0x18(s2)
    sb v0, 0x24(s2)
    addiu v0, zero, {v}
    sb v0, 0xd(s2)
    sb v0, 0x19(s2)
    sb v0, 0x25(s2)
    addiu v0, zero, {tex["glow_clut"]}
    sh v0, 0xe(s2)
    addiu v0, zero, {tex["tpage"]}
    sh v0, 0x1a(s2)
    addiu a1, s2, 0x280
    jal copy
    addiu a2, zero, 0x28
    addiu s3, s3, -1
    bnez s3, i_glow
    addiu s2, s2, 0x28
    addiu s2, s7, 0x528             # 16 G3 (dois buffers de 0x1C0) e as fases em area+4
    move s4, s7
    addiu s3, zero, 16
i_g3:
    jal RAND
    nop
    andi v0, v0, 0xfff
    sh v0, 4(s4)
    jal SETG3
    move a0, s2
    move a0, s2
    jal SETSEMI
    addiu a1, zero, 1
    addiu v0, zero, 0x80
    sb v0, 4(s2)
    addiu v0, zero, 0x60
    sb v0, 5(s2)
    addiu v0, zero, 0xf0
    sb v0, 6(s2)
    addiu v0, zero, 1
    sb v0, 0xc(s2)
    sb zero, 0xd(s2)
    sb v0, 0x14(s2)
    sb zero, 0x15(s2)
    addiu v0, zero, 4
    sb v0, 0xe(s2)
    sb v0, 0x16(s2)
    addiu a1, s2, 0x1c0
    jal copy
    addiu a2, zero, 0x1c
    addiu s4, s4, 2
    addiu s3, s3, -1
    bnez s3, i_g3
    addiu s2, s2, 0x1c
    addiu v0, zero, 16              # nivel 3: 16 faiscas
    sw v0, 0x8a8(s7)
    addiu s2, s7, 0x8ac             # 16 FT4 (dois buffers de 0x280)
    move s4, s7
    addiu s3, zero, 16
i_ft4:
    jal SETFT4
    move a0, s2
    move a0, s2
    jal SETSEMI
    addiu a1, zero, 2
    addiu v0, zero, {tex["spark_clut"]}
    sh v0, 0xe(s2)
    addiu v0, zero, {tex["tpage"]}
    sh v0, 0x16(s2)
    addiu v0, zero, {su}
    sb v0, 0xc(s2)
    sb v0, 0x1c(s2)
    addiu v0, zero, {su2}
    sb v0, 0x14(s2)
    sb v0, 0x24(s2)
    addiu v0, zero, {sv}
    sb v0, 0xd(s2)
    sb v0, 0x15(s2)
    addiu v0, zero, {sv2}
    sb v0, 0x1d(s2)
    sb v0, 0x25(s2)
    addiu a1, s2, 0x280
    jal copy
    addiu a2, zero, 0x28
    jal RAND                        # angulo
    nop
    andi v0, v0, 0xfff
    jal RAND                        # raio inicial: rand % (raio >> 1)
    sh v0, 0xdac(s4)
    lhu v1, {AREA_RADIUS}(s0)
    nop
    srl v1, v1, 1
    divu v0, v1
    mfhi v1
    sh zero, 0xdec(s4)
    sh v1, 0xdcc(s4)
    addiu s4, s4, 2
    addiu s3, s3, -1
    bnez s3, i_ft4
    addiu s2, s2, 0x28
{_EPILOGUE}
copy:                               # a0 -> a1, a2 bytes (palavras)
    lw v0, 0(a0)
    addiu a0, a0, 4
    sw v0, 0(a1)
    addiu a2, a2, -4
    bnez a2, copy
    addiu a1, a1, 4
    jr ra
    nop
"""
    tick = f"""
ball_tick:                          # EX2 0x800329D4..0x80032B5C
{_PROLOGUE}
    move s0, a0
    addiu s7, s0, {AREA}
    lhu v0, 2(s7)
    nop
    andi v0, v0, 0xfff
    jal RAND
    sh v0, 2(s7)
    andi v0, v0, 0xf
    sh v0, 0x24(s7)
    move v1, s7
    addiu a0, s7, 0x20
t_phase:
    lhu v0, 4(v1)
    addiu v1, v1, 2
    addiu v0, v0, 0x80
    andi v0, v0, 0xfff
    bne v1, a0, t_phase
    sh v0, 2(v1)
    lw s2, 0x8a8(s7)
    move s1, zero
    blez s2, t_end
    move s3, s7
t_spark:
    lh v0, 0xdcc(s3)
    lhu s4, 0xdcc(s3)
    slti v0, v0, 0x1f
    beqz v0, t_fade
    nop
    jal RAND                        # renasce: angulo = (0x1000/n)*i + rand%512 - 0x100
    nop
    addiu v1, zero, 0x1000
    divu v1, s2
    mflo v1
    andi v0, v0, 0x1ff
    nop
    mult v1, s1
    mflo v1
    addu v0, v0, v1
    addiu v0, v0, -0x100
    sh v0, 0xdac(s3)
    sh zero, 0xdec(s3)
    lhu v0, {AREA_RADIUS}(s0)
    addiu v1, zero, 5
    sll v0, v0, 1                   # raio*40/100 = 2*raio/5
    divu v0, v1
    mflo s4
    nop
    beqz s4, t_next
    sh zero, 0xdcc(s3)
    jal RAND
    nop
    divu v0, s4
    mfhi v0
    b t_next
    sh v0, 0xdcc(s3)
t_fade:
    lhu v0, 0xdec(s3)
    lh v1, 0xdec(s3)
    subu s4, s4, v0
    slti v1, v1, 0x1e
    beqz v1, t_next
    sh s4, 0xdcc(s3)
    addiu v0, v0, 2
    sh v0, 0xdec(s3)
t_next:
    addiu s1, s1, 1
    slt v0, s1, s2
    bnez v0, t_spark
    addiu s3, s3, 2
t_end:
{_EPILOGUE}
"""
    draw = f"""
ball_draw:                          # EX2 0x800332D0
{_PROLOGUE}
    move s0, a0
    addiu s7, s0, {AREA}
    lui s3, 0x1f80
    jal xform                       # billboard x camera na matriz do scratch+0
    move a0, s3
    jal loadrt
    move a1, s3
    sw zero, 0x20(s3)
    sw zero, 0x24(s3)
    lwc2 0, 0x20(s3)
    lwc2 1, 0x24(s3)
    nop
    nop
    rtps
    swc2 14, 0x7c(s3)               # centro
    mfc2 v0, 19                     # SZ3
    nop
    srl v0, v0, 3
    addiu v1, v0, -0x31
    sltiu v1, v1, 0x3cf
    beqz v1, d_end
    sll v0, v0, 2
    lui v1, %hi(OT_PTR)
    lw v1, %lo(OT_PTR)(v1)
    addiu v0, v0, 0x80
    addu fp, v0, v1                 # entrada da OT
    jal RAND
    nop
    andi v0, v0, 7
    lhu v1, {AREA_RADIUS}(s0)
    lh s2, 2(s7)
    addu s1, v0, v1
    addiu s1, s1, 0x7c              # raio do anel de fora
    addiu s4, s3, 0x38
    addiu s5, s3, 0x78
d_ring1:
    jal ringpt
    nop
    addiu s4, s4, 4
    bne s4, s5, d_ring1
    addiu s2, s2, 0x100
    lw v0, 0x38(s3)
    nop
    sw v0, 0x78(s3)
    lhu v0, {AREA_RADIUS}(s0)
    lh s2, 2(s7)
    srl s6, v0, 3                   # amplitude do anel de dentro
    srl v0, v0, 2
    sw v0, 0x10(sp)
    addiu s4, s3, 0x80
    move s5, s7
d_ring2:
    lh a0, 4(s5)                    # fase
    jal RSIN
    nop
    mult s6, v0
    mflo v0
{_trunc12("d_wave")}
    bgez v0, d_abs
    nop
    negu v0, v0
d_abs:
    lw s1, 0x10(sp)
    nop
    jal ringpt
    addu s1, s1, v0
    addiu s5, s5, 2
    addiu s4, s4, 4
    addiu v0, s3, 0xc0
    bne s4, v0, d_ring2
    addiu s2, s2, 0x100
    lw v0, 0x80(s3)
    nop
    sw v0, 0xc0(s3)
    lui v1, %hi(BUFFER)             # brilho: GT3 = centro + dois pontos do anel
    lw v1, %lo(BUFFER)(v1)
    nop
    sll v0, v1, 2
    addu v0, v0, v1
    sll v0, v0, 7
    addu s1, s7, v0
    addiu s1, s1, 0x28
    addiu s2, s3, 0x38
    addiu s5, zero, 0xc
    jal addring
    addiu s6, zero, 0x28
    lui v1, %hi(BUFFER)             # G3
    lw v1, %lo(BUFFER)(v1)
    nop
    sll v0, v1, 3
    subu v0, v0, v1
    sll v0, v0, 6
    addu s1, s7, v0
    addiu s1, s1, 0x528
    addiu s2, s3, 0x80
    addiu s5, zero, 8
    jal addring
    addiu s6, zero, 0x1c
    jal xform                       # billboard x camera das faiscas em scratch+0xE8
    addiu a0, s3, 0xe8
    lw v0, 0x8a8(s7)
    move s4, zero                   # i
    blez v0, d_end
    move s5, zero                   # i * 0x28
    move s6, s7                     # area + 2i
d_spark:
    lh s0, 0xdcc(s6)                # raio da faisca
    lbu s1, 0xdec(s6)               # brilho
    move v0, s0
    bgez s0, d_p8
    nop
    addiu v0, s0, 7
d_p8:
    sra a0, v0, 3                   # raio/8
    negu a3, a0
    bgez s0, d_p4
    move v0, s0
    addiu v0, s0, 3
d_p4:
    sra v0, v0, 2
    addu a1, s0, v0                 # raio + raio/4
    subu v0, s0, v0                 # raio - raio/4
    sh a0, 0xc8(s3)
    sh a1, 0xca(s3)
    sh zero, 0xcc(s3)
    sh a0, 0xd0(s3)
    sh v0, 0xd2(s3)
    sh zero, 0xd4(s3)
    sh a3, 0xd8(s3)
    sh a1, 0xda(s3)
    sh zero, 0xdc(s3)
    sh a3, 0xe0(s3)
    sh v0, 0xe2(s3)
    sh zero, 0xe4(s3)
    lhu v0, 0xdac(s6)
    sw zero, 0x20(s3)               # SVECTOR (0, 0, angulo)
    sh v0, 0x24(s3)
    addiu a0, s3, 0x20
    jal ROTMATRIX
    move a1, s3
    addiu s2, s3, 0xc8
d_turn:
    move a0, s3
    move a1, s2
    jal APPLYMATRIX
    addiu a2, s3, 0x28
    lhu v0, 0x28(s3)
    lhu v1, 0x2c(s3)
    sh v0, 0(s2)
    lhu v0, 0x30(s3)
    sh v1, 2(s2)
    sh v0, 4(s2)
    addiu s2, s2, 8
    addiu v0, s3, 0xe8
    bne s2, v0, d_turn
    nop
    jal loadrt
    addiu a1, s3, 0xe8
    lui v1, %hi(BUFFER)
    lw v1, %lo(BUFFER)(v1)
    nop
    sll v0, v1, 2
    addu v0, v0, v1
    sll v0, v0, 7
    addiu v0, v0, 0x8ac
    addu v0, s7, v0
    addu s2, v0, s5                 # FT4
    lwc2 0, 0xc8(s3)
    lwc2 1, 0xcc(s3)
    lwc2 2, 0xd0(s3)
    lwc2 3, 0xd4(s3)
    lwc2 4, 0xd8(s3)
    lwc2 5, 0xdc(s3)
    nop
    nop
    rtpt
    swc2 12, 8(s2)
    swc2 13, 0x10(s2)
    swc2 14, 0x18(s2)
    lwc2 0, 0xe0(s3)
    lwc2 1, 0xe4(s3)
    nop
    nop
    rtps
    swc2 14, 0x20(s2)
    sll v0, s1, 1
    sb v0, 4(s2)
    sb v0, 5(s2)
    sll v0, s1, 2
    sb v0, 6(s2)
    addiu a0, fp, -4                # faiscas uma posicao a frente
    jal ADDPRIM
    move a1, s2
    lw v0, 0x8a8(s7)
    addiu s4, s4, 1
    addiu s6, s6, 2
    slt v0, s4, v0
    bnez v0, d_spark
    addiu s5, s5, 0x28
d_end:
{_EPILOGUE}

ringpt:                             # ponto s1*(sen, cos)(s2), projetado, em 0(s4)
    addiu sp, sp, -0x18
    sw ra, 0x10(sp)
    jal RSIN
    move a0, s2
    mult s1, v0
    mflo v0
{_trunc12("p_sin")}
    sh v0, 0x20(s3)
    jal RCOS
    move a0, s2
    mult s1, v0
    mflo v0
{_trunc12("p_cos")}
    sh v0, 0x22(s3)
    sh zero, 0x24(s3)
    lwc2 0, 0x20(s3)
    lwc2 1, 0x24(s3)
    lw ra, 0x10(sp)
    nop
    rtps
    swc2 14, 0(s4)
    jr ra
    addiu sp, sp, 0x18

addring:                            # 16 triangulos: centro, anel[i], anel[i+1]; s1 = prim, s5 = passo dos vertices
    addiu sp, sp, -0x18
    sw ra, 0x10(sp)
    addiu s4, zero, 16
a_loop:
    lw v0, 0x7c(s3)
    lw v1, 0(s2)
    sw v0, 8(s1)
    addu t0, s1, s5
    lw v0, 4(s2)
    sw v1, 8(t0)
    addu t0, t0, s5
    sw v0, 8(t0)
    move a0, fp
    jal ADDPRIM
    move a1, s1
    addu s1, s1, s6
    addiu s4, s4, -1
    bnez s4, a_loop
    addiu s2, s2, 4
    lw ra, 0x10(sp)
    nop
    jr ra
    addiu sp, sp, 0x18

loadrt:                             # GTE: rotacao e translacao da MATRIX em a1
    lw t0, 0(a1)
    lw t1, 4(a1)
    lw t2, 8(a1)
    lw t3, 0xc(a1)
    lw t4, 0x10(a1)
    ctc2 t0, 0
    ctc2 t1, 1
    ctc2 t2, 2
    ctc2 t3, 3
    ctc2 t4, 4
    lw t0, 0x14(a1)
    lw t1, 0x18(a1)
    lw t2, 0x1c(a1)
    ctc2 t0, 5
    ctc2 t1, 6
    ctc2 t2, 7
    jr ra
    nop

xform:                              # MATRIX em a0 = camera x (billboard, posicao do objeto s0)
    move t9, ra
    lui t0, %hi(BILLBOARD)
    addiu t0, t0, %lo(BILLBOARD)
    addiu t2, t0, 0x20
    move t3, a0
x_copy:
    lw t1, 0(t0)
    addiu t0, t0, 4
    sw t1, 0(t3)
    bne t0, t2, x_copy
    addiu t3, t3, 4
    lh t0, 0x12(s0)
    lh t1, 0x16(s0)
    lh t2, 0x1a(s0)
    sw t0, 0x14(a0)
    sw t1, 0x18(a0)
    sw t2, 0x1c(a0)
    lui a1, %hi(CAMERA)
    jal loadrt
    addiu a1, a1, %lo(CAMERA)
    move t0, a0                     # tres colunas
    addiu t4, a0, 6
x_col:
    lhu t1, 0(t0)
    lhu t2, 6(t0)
    lhu t3, 0xc(t0)
    mtc2 t1, 9
    mtc2 t2, 10
    mtc2 t3, 11
    nop
    nop
    mvmva_ir
    mfc2 t1, 9
    mfc2 t2, 10
    mfc2 t3, 11
    sh t1, 0(t0)
    sh t2, 6(t0)
    sh t3, 0xc(t0)
    addiu t0, t0, 2
    bne t0, t4, x_col
    nop
    lhu t1, 0x14(a0)                # posicao
    lhu t2, 0x18(a0)
    nop
    sll t2, t2, 16
    or t1, t1, t2
    mtc2 t1, 0
    lwc2 1, 0x1c(a0)
    nop
    nop
    mvmva_v0
    swc2 25, 0x14(a0)
    swc2 26, 0x18(a0)
    swc2 27, 0x1c(a0)
    jr t9
    nop
"""
    return init + tick + draw


def goku_ball(base, tex=None):
    """(palavras, rotulos) do codigo posicionado em `base`. `tex` so existe para o teste (padrao: texturas do alpha)."""
    lines, special = [], []
    count = 0
    # %lo(x)(reg) nao e aceito pelo montador nas cargas: resolve aqui
    for raw in _source(tex or ALPHA_TEX).splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        for name in ("OT_PTR", "BUFFER"):
            line = line.replace(f"%lo({name})(", f"{((SYMS[name] + 0x8000) & 0xFFFF) - 0x8000}(")
        if not line.endswith(":"):
            word = _special(line)
            if word is not None:
                special.append((count, word))
                line = "nop"
            count += 1
        lines.append(line)
    words, labels = SP.asm("\n".join(lines), base, SYMS)
    for i, word in special:
        words[i] = word
    return words, labels


if __name__ == "__main__":
    w, lab = goku_ball(0x80100000)
    print(f"{4 * len(w)} bytes;", ", ".join(f"{k}=+0x{lab[k] - 0x80100000:X}" for k in ("ball_init", "ball_tick", "ball_draw")))
