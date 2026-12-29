#!/usr/bin/env python3
"""Objeto da magia 41236+soco da Chun-Li (Kikoken): o Hadou-Ken comum do Ryu (handler 0x8004B154 do overlay PL0C_1,
objeto tipo 0) reescrito em codigo que chama rotinas do executavel (e o comeco do Kiko-Sho do overlay dela), para rodar no objeto
tipo 4 dela.

`kikoken_ball(base, syms)` devolve (palavras, rotulos). Entrada `kikoken`: a0 = objeto, convencao de chamada normal; faz
os estagios (obj+4), a animacao e o desenho. `syms` precisa de K_REC (registro de golpe da forca LP; MP = +1, HP = +2); no
lado 2, tambem de KK_INIT = 0x800491E4 + 0x49A00 (o comeco do Kiko-Sho no overlay dela, que o codigo reaproveita).
As tabelas de forca (`rows`, 3 x 8 bytes, o mesmo formato das linhas do jogo) vao no fim do proprio codigo.

Estagios iguais aos do Hadou-Ken: 0 comeco, 1 ativa (presa as maos ate dono+0x13A0 != 0, depois voa), 2 acertou,
3 explosao, 4 colisao com outra magia, 5 some, 6 libera o objeto.

Quem cria o objeto precisa: 0x8014E3C4(slot, dono, 4, 3); zerar dono+0x13A0; manter dono+0x1512 = 0x13 enquanto a bola
esta presa as maos e gravar 1 em dono+0x13A0 no quadro do lancamento; ler dono+0x1518 (forca 0..2) e feito no comeco.
Nao usa o +0x10B8 que a criacao grava (aponta para lixo do tipo 4); o comeco o troca pela linha propria.

Diferencas para o Hadou-Ken: velocidade SPEEDS e vida proporcional; quadros do Kiko-Sho dela (24, pagina e paleta que o
efeito dela carrega); rastro com a paleta azul comum (0x100,0x1F9) em vez do ciclo de paletas do lado (a Chun-Li so
carrega 6 linhas, 0x1F0..0x1F5); sem a variante dourada sorteada (1 em 64); explosao sempre com a paleta do lado; o
comeco zera velocidade e aceleracao herdadas do ocupante anterior do objeto.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chunli_goku_ball as GB  # noqa: E402  (instrucoes do GTE, multiplicacao e HI/LO)
import sagat_special_recipe as SP  # noqa: E402  (montador)

# ---- forca (LP, MP, HP) ----
RYU_SPEEDS = (0x100, 0x120, 0x140)
RYU_LIFE = 96
RYU_RECORDS = (26, 27, 28)                      # secao 6 do PL/P0C.PAC, para o coordenador copiar
SPEEDS = (0xB0, 0xD0, 0xF0)                     # 11, 13 e 15 por quadro (o Ryu tem 16, 18 e 20): valores do usuario (2026-12-29)
LIVES = tuple(round(RYU_LIFE * r / s) for r, s in zip(RYU_SPEEDS, SPEEDS))      # mesmo alcance
RADIUS = 0x20                                   # obj+0x10C0 (linha do Hadou-Ken): colisao e tamanho

# ---- nascimento ----
FORWARD = 0x0A00                                # deslocamento a frente no lancamento (seno * FORWARD, 16.16)
UP = 0x120                                      # altura acima da origem do dono no lancamento
HAND_A, HAND_B = 0x784, 0xA84                   # matrizes das maos no dono (enquanto presa)
HAND_X = 0x40                                   # ponto (HAND_X, 0, 0) em cada mao

# ---- visual ----
FRAMES = 24                                     # quadros do Kiko-Sho (3 linhas de 8, celulas de 32)
ANIM_PERIOD = 1                                 # quadros do jogo por quadro do sprite (potencia de 2)
SCALE_ADD = 0x2C                                # obj+0xB4 = obj+0x10C0 + SCALE_ADD (0x4C, como o Hadou-Ken)
SPRITE_CLUT = None                              # None = paleta do Kiko-Sho (0x110/0x120, 0x1F0); 0x7E50 = azul puro
TRAIL_CLUT = 0x7E50                             # (0x100, 0x1F9), TEX/EFFT.PAC

SYMS = {
    "PAUSE": 0x801C2E22, "FLASH": 0x801EBBF8, "FRAME": 0x801D3BEC, "CENTER": 0x801D350E, "WIDTH": 0x801D3518,
    "BUFFER": 0x801D7974,
    "DRAW": 0x8014E460, "TRAIL_INIT": 0x8014F218, "TRAIL_DRAW": 0x8014F518, "SPARK_INIT": 0x8014FD54,
    "SPARK_DRAW": 0x8014FE30,
    "VEL": 0x80159E90, "STOP": 0x80159F18, "MOVE": 0x80159FD8, "HOMING": 0x8015A180, "NOTIFY": 0x80150318,
    "SQRT": 0x8019CA30, "ATAN": 0x8019EFD0, "EFFECT": 0x80123BA8,
    "KK_INIT": 0x800491E4,          # overlay da Chun-Li, lado 1; no lado 2 o chamador soma 0x49A00
}


def _source():
    sprite_clut = "" if SPRITE_CLUT is None else f"""
    ori   v0, zero, {SPRITE_CLUT}
    sh    v0, 0xce(s0)
    sh    v0, 0xf6(s0)
"""
    return f"""
kikoken:
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    ra, 0x18(sp)
    move  s0, a0
    lui   v0, %hi(PAUSE)            # jogo parado ou clarao de super: so desenha
    lbu   v0, %lo(PAUSE)(v0)
    lui   v1, %hi(FLASH)
    bnez  v0, draw
    lbu   v1, %lo(FLASH)(v1)
    lbu   v0, 4(s0)
    andi  v1, v1, 0x20
    bnez  v1, draw
    ori   v1, zero, 1
    beqz  v0, start
    nop
    beq   v0, v1, active
    ori   v1, zero, 2
    beq   v0, v1, hit
    ori   v1, zero, 3
    beq   v0, v1, burst
    ori   v1, zero, 4
    beq   v0, v1, clash
    ori   v1, zero, 5
    beq   v0, v1, fade
    ori   v1, zero, 6
    bne   v0, v1, anim
    nop
    b     anim
    sw    zero, 0(s0)

# ---- estagio 0 (Ryu 0x8004B35C): o sprite e montado pelo comeco do Kiko-Sho dela ----
start:
    lui   v1, %hi(ROWS)             # linha propria, pela forca do dono
    addiu v1, v1, %lo(ROWS)
    lw    v0, 0x10b4(s0)
    sb    zero, 3(s0)               # explosao com a paleta do lado (3 pediria 0x1FE, que ela nao carrega)
    lbu   v0, 0x1518(v0)
    sb    zero, 5(s0)
    sll   v0, v0, 3
    addu  v1, v1, v0
    sw    v1, 0x10b8(s0)
    jal   KK_INIT                   # obj+4 = 1, quads, pagina, paleta, registro, vida, raio
    move  a0, s0
    jal   STOP                      # ele deixa a velocidade do Kiko-Sho; o Hadou-Ken comeca parado
    move  a0, s0
    lbu   v0, 0x10c1(s0)
    sb    zero, 7(s0)
    andi  v0, v0, 0xf9              # ainda sem atacar
    sb    v0, 0x10c1(s0)
    sh    zero, 0x48(s0)
{sprite_clut}    move  a0, s0
    jal   TRAIL_INIT
    addiu a1, s0, 0x118
    lhu   v0, 0x70(s0)              # sem a variante dourada: azul sempre
    addiu v1, s0, 0x124             # 48 quads (2 buffers) a partir de obj+0x118+0xC
    andi  v0, v0, 0x7fff
    sh    v0, 0x70(s0)
    ori   a1, zero, 48
gray:
    lbu   v0, 5(v1)
    addiu a1, a1, -1
    sb    v0, 4(v1)
    bnez  a1, gray
    addiu v1, v1, 0x28
    jal   SPARK_INIT
    addiu a0, s0, 0x8a4

# ---- estagio 1 (Ryu 0x8004B528) ----
active:
    lbu   v0, 5(s0)
    lw    s1, 0x10b4(s0)
    bnez  v0, fly
    ori   v0, zero, 0x13
    lbu   v1, 0x1512(s1)
    nop
    beq   v1, v0, holding
    ori   v0, zero, 6
    lbu   v1, 0x10c1(s0)            # o dono saiu do golpe antes do lancamento
    sb    v0, 4(s0)
    andi  v1, v1, 0xfe
    b     anim
    sb    v1, 0x10c1(s0)
holding:
    lw    v0, 0x13a0(s1)
    nop
    bnez  v0, release
    nop
    jal   hand
    addiu a0, s1, {HAND_A}
    move  t3, t0
    move  t4, t1
    move  t5, t2
    jal   hand
    addiu a0, s1, {HAND_B}
    addu  t0, t0, t3                # media das maos, truncando para zero
    addu  t1, t1, t4
    addu  t2, t2, t5
    srl   v0, t0, 31
    addu  t0, t0, v0
    sra   t0, t0, 1
    sh    t0, 0x12(s0)
    srl   v0, t1, 31
    addu  t1, t1, v0
    sra   t1, t1, 1
    sh    t1, 0x16(s0)
    srl   v0, t2, 31
    addu  t2, t2, v0
    sra   t2, t2, 1
    b     anim
    sh    t2, 0x1a(s0)
release:
    ori   v0, zero, 1
    sb    v0, 7(s0)
    sb    v0, 5(s0)
    addiu v0, zero, -{FORWARD}
    sw    v0, 0x40(s0)
    lbu   v1, 0x10c1(s0)
    move  a0, s0
    ori   v1, v1, 6
    jal   VEL
    sb    v1, 0x10c1(s0)
    lw    v0, 0x10(s1)
    lw    v1, 0x28(s0)
    lw    a0, 0x18(s1)
    lw    a1, 0x30(s0)
    addu  v0, v0, v1
    sw    v0, 0x10(s0)
    addu  a0, a0, a1
    sw    a0, 0x18(s0)
    lhu   v0, 0x16(s1)
    sh    zero, 0xae(s0)
    addiu v0, v0, -{UP}
    sh    v0, 0x16(s0)
    jal   STOP
    move  a0, s0
    lw    v0, 0x10b8(s0)
    nop
    lw    v0, 0(v0)
    move  a0, s0
    jal   VEL
    sw    v0, 0x40(s0)
    jal   NOTIFY
    move  a0, s0
    b     anim
    sh    zero, 0xb6(s0)
fly:
    lui   v0, %hi(CENTER)           # fora do alcance da camera ou vida no fim: some
    lh    v0, %lo(CENTER)(v0)
    lh    v1, 0x12(s0)
    lui   a0, %hi(CENTER+8)
    lh    a0, %lo(CENTER+8)(a0)
    subu  v0, v0, v1
    mult  v0, v0
    lh    v1, 0x1a(s0)
    mflo  a1
    subu  a0, a0, v1
    lui   s1, %hi(WIDTH)
    mult  a0, a0
    lh    s1, %lo(WIDTH)(s1)
    mflo  a0
    sra   s1, s1, 1
    addiu s1, s1, -0x160
    jal   SQRT
    addu  a0, a1, a0
    slt   v0, s1, v0
    bnez  v0, vanish
    nop
    lhu   v0, 8(s0)
    nop
    addiu v0, v0, -1
    sh    v0, 8(s0)
    sll   v0, v0, 16
    bnez  v0, homing
    nop
vanish:
    lbu   v1, 0x10c1(s0)
    ori   v0, zero, 5
    sb    v0, 4(s0)
    sb    zero, 5(s0)
    sb    zero, 7(s0)
    andi  v1, v1, 0xf9
    sb    v1, 0x10c1(s0)
homing:                             # curva leve para o adversario dentro de 90 graus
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
    beqz  v0, advance
    move  a0, s0
    jal   HOMING
    ori   a1, zero, 4
advance:
    jal   MOVE
    move  a0, s0
    b     anim
    nop

# ---- estagios 2 a 4 (Ryu 0x8004B8C8, B934, B9E4) ----
hit:
    lw    a0, 0x10b4(s0)
    lh    v1, 0x10bc(s0)
    ori   v0, zero, 3
    lh    a1, 0x1d6(a0)
    sb    v0, 4(s0)
    bne   v1, a1, burst
    nop
    lbu   v0, 0x1521(a0)
    lhu   v1, 0x70(a0)
    ori   v0, v0, 0x80
    ori   v1, v1, 0x4000
    sb    v0, 0x1521(a0)
    sh    v1, 0x70(a0)
burst:
    ori   s1, zero, 0xa             # explosao do acerto
    b     effect
    nop
clash:
    ori   s1, zero, 0xe             # colisao de magias
effect:
    jal   EFFECT
    nop
    beqz  v0, spent
    ori   v1, zero, 1
    sb    v1, 0(v0)
    sb    s1, 2(v0)
    lbu   v1, 0x70(s0)
    lhu   a0, 0x12(s0)
    andi  v1, v1, 1
    sb    v1, 3(v0)
    sh    a0, 0x3a(v0)
    lhu   a0, 0x16(s0)
    lhu   a1, 0x1a(s0)
    sh    a0, 0x3e(v0)
    sh    a1, 0x42(v0)
spent:
    lbu   v0, 0x10c1(s0)
    ori   v1, zero, 6
    sb    v1, 4(s0)
    ori   v1, zero, 0xe
    bne   s1, v1, spent_end
    andi  v0, v0, 0xfe
    ori   v0, v0, 8
spent_end:
    b     anim
    sb    v0, 0x10c1(s0)

# ---- estagio 5 (Ryu 0x8004BA98) ----
fade:
    lbu   v1, 5(s0)
    ori   v0, zero, 1
    beqz  v1, fade_first
    nop
    bne   v1, v0, anim
    nop
    b     fade_move
    nop
fade_first:
    sb    v0, 5(s0)
    lw    v1, 0x40(s0)
    move  a0, s0
    sra   v1, v1, 3
    jal   VEL
    sw    v1, 0x40(s0)
fade_move:
    jal   MOVE
    move  a0, s0
    lbu   v0, 0x10c0(s0)
    nop
    addiu v0, v0, 0xfc
    sb    v0, 0x10c0(s0)
    andi  v0, v0, 0x80
    beqz  v0, anim
    ori   v1, zero, 6
    lbu   v0, 0x10c1(s0)
    sb    v1, 4(s0)
    andi  v0, v0, 0xfe
    sb    v0, 0x10c1(s0)

# ---- animacao e desenho ----
anim:                               # so chega aqui sem pausa nem clarao
    lui   a0, %hi(FRAME)
    lbu   a0, %lo(FRAME)(a0)
    nop
    andi  v0, a0, 1                 # giro do rastro a cada 2 quadros, como no Hadou-Ken
    bnez  v0, turn
    lhu   v0, 0x118(s0)
    nop
    addiu v0, v0, 1
    sh    v0, 0x118(s0)
turn:
    lhu   v0, 0xb6(s0)
    andi  v1, a0, {ANIM_PERIOD - 1}
    bnez  v1, size
    nop
    addiu v0, v0, 1
    sltiu v1, v0, {FRAMES}
    bnez  v1, frame_ok
    nop
    move  v0, zero
frame_ok:
    sh    v0, 0xb6(s0)
size:
    lbu   v0, 0x10c0(s0)
    nop
    addiu v0, v0, {SCALE_ADD}
    sh    v0, 0xb4(s0)
draw:
    lbu   v0, 0x10c1(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, done
    move  a0, s0
    jal   DRAW
    addiu a1, s0, 0xb4
    lbu   v0, 7(s0)
    move  a0, s0
    beqz  v0, done
    nop
    jal   TRAIL_DRAW
    addiu a1, s0, 0x118
    lui   v0, %hi(BUFFER)           # paleta azul comum nos 24 quads do buffer deste quadro
    lw    v0, %lo(BUFFER)(v0)
    ori   a1, zero, 24
    sll   v1, v0, 4
    subu  v1, v1, v0
    sll   v1, v1, 6
    addu  v1, v1, s0
    addiu v1, v1, 0x132             # obj+0x118+0xC+0xE
    ori   v0, zero, {TRAIL_CLUT}
clut:
    addiu a1, a1, -1
    sh    v0, 0(v1)
    bnez  a1, clut
    addiu v1, v1, 0x28
    move  a0, s0
    addiu a1, s0, 0x8a4
    jal   SPARK_DRAW
    move  a2, zero
done:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20

"""


def _hand():
    """Sub-rotina das maos (so usa v0, a0, a1, t0..t2 e t6..t9, para preservar t3..t5 do chamador)."""
    regs = ("t0", "t1", "t2", "t6", "t7", "t8", "t9", "a1")
    load = "".join(f"    lw    {r}, {4 * i}(a0)\n" for i, r in enumerate(regs))
    move = "".join(f"    ctc2  {r}, {i}\n" for i, r in enumerate(regs))
    return f"""
hand:
{load}    ori   v0, zero, {HAND_X}
{move}    mtc2  v0, 0
    mtc2  zero, 1
    nop
    nop
    mvmva_v0
    mfc2  t0, 25
    mfc2  t1, 26
    mfc2  t2, 27
    jr    ra
    nop
"""


def _assemble(base, syms):
    lines, special, count = [], [], 0
    for raw in (_source() + _hand()).splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        # o montador nao aceita %lo(x)(reg): resolve aqui
        if "%lo(" in line and line.endswith(")") and line.split()[0] in ("lb", "lbu", "lh", "lhu", "lw"):
            head, _, tail = line.partition("%lo(")
            name, _, reg = tail.partition(")(")
            sym, _, add = name.partition("+")
            off = ((syms[sym] + int(add or "0") + 0x8000) & 0xFFFF) - 0x8000
            line = f"{head}{off}({reg}"
        line = line.replace("%hi(CENTER+8)", "%hi(CENTER8)")
        if not line.endswith(":"):
            word = GB._special(line)
            if word is not None:
                special.append((count, word))
                line = "nop"
            count += 1
        lines.append(line)
    words, labels = SP.asm("\n".join(lines), base, {**syms, "CENTER8": syms["CENTER"] + 8})
    for i, word in special:
        words[i] = word
    return words, labels


def rows(rec):
    """As 3 linhas de forca no formato do jogo: u32 velocidade, u16 vida, u8 registro, u8 raio."""
    out = []
    for i, (speed, life) in enumerate(zip(SPEEDS, LIVES)):
        out += [speed, life | ((rec + i) << 16) | (RADIUS << 24)]
    return out


def kikoken_ball(base, syms):
    """(palavras, rotulos) do codigo posicionado em `base`. `syms`: K_REC (e, se precisar, outro endereco de SYMS)."""
    rec = syms["K_REC"]
    if not 0 <= rec <= 0xFF - 2:
        raise ValueError(f"K_REC fora do alcance: {rec}")
    env = {**SYMS, **syms}
    words, _ = _assemble(base, {**env, "ROWS": base})
    table = base + 4 * len(words)
    words, labels = _assemble(base, {**env, "ROWS": table})
    labels = {**labels, "rows": table}
    return words + rows(rec), labels


if __name__ == "__main__":
    w, lab = kikoken_ball(0x80100000, {"K_REC": 0x40})
    print(f"{4 * len(w)} bytes; velocidades {SPEEDS}, vidas {LIVES};",
          ", ".join(f"{k}=+0x{lab[k] - 0x80100000:X}" for k in ("kikoken", "hand", "rows")))
