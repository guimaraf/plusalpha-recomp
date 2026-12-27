#!/usr/bin/env python3
"""Receita das vozes do Sagat no slot do Ryu do EX Plus Alpha (docs/IMPORTAR_LUTADOR_EX2.md, etapa 6).

O que o plugin (`extra_mods/extra_characters/sagat/sagat_voice.c`) faz, e o que esta receita gera e confere:

  - O banco de som do lado do Sagat e o do EX2 (`PLSND/P16S.PAC`), no lugar de `SND/P0CS.PAC`: o gancho em 0x801683D8 (logo
    depois da leitura do arquivo em 0x8008CA00, na funcao 0x80168348 que carrega o banco de cada lutador) troca o
    conteudo lido; o cabecalho (VAB) e o corpo (VB) sao tratados pelo proprio jogo.
  - As linhas de voz do Sagat (as do EX2, `0x801D7CF8[0x16]` e `0x801D7E24[0x16]` do SLUS_011.05, lidas do disco do jogador na
    hora) ficam no fim livre da janela do overlay (esta receita reserva `DATA_BYTES` bytes, `DATA_OFF` depois do bloco de
    codigo); dois ganchos de instrucao as usam so quando o lutador e o Sagat: 0x801687A8 (`lw a0,($at)` da funcao de voz
    0x80168788) aponta o $at para uma celula com o ponteiro das linhas do Sagat, e 0x80168A4C (o `addiu a1,a1,0x4E64` da funcao
    de dor 0x80168A28) aponta a tabela de dor para as quatro linhas dele. O Ryu do outro lado nao muda.
  - Receita (so palavras novas): o Sagat dos normais em pe e no ar fala como no EX2. A tabela de normais do EX2 (6 bytes por
    estado, `0x8002C180`) acrescenta aos 4 bytes do alpha (`0x800432D8`) o quadro e o indice da voz: estados 2 e 5 (soco forte e
    chute forte em pe) quadro 6, indice 0xD; estado 16 (chute medio no ar) quadro 3, indice 0xE. A rotina dos normais do Ryu
    (`0x800446C0`..`0x80044790`) nao tem voz; o `lbu v0,0x1517(s0)` de 0x8004477C (depois do som) vira um `j` para um bloco novo,
    que faz a conta e volta a 0x80044784. So o lado do Sagat recebe essa troca (a palavra e conferida).
  - Todas as chamadas a voz que o codigo do Ryu ainda faz e o Sagat alcanca (a rotina de vitoria do overlay e tres rotinas do
    executavel) passam por uma tabela `(endereco de retorno, indice do alpha) -> indice do Sagat` que o plugin consulta no
    gancho de 0x801687A8 (`REMAP`; as da vitoria ficam todas mudas). As chamadas das receitas dos golpes (que ja usam indices
    do EX2) passam sem mudar; qualquer outra vira silencio (indice 0x13).
  - Vitoria: cada pose fala UMA vez (a 0x306 da perna no quadro 0x1A, a 0x307 dos bracos no 0x3C) e so no fim da PARTIDA, com as
    falas de vitoria do EX2 (banco PLWSND/P16W.PAC, tocado pelo plugin fora da SPU do jogo); no fim do round ele fica mudo. As
    trocas de palavra do tratador 0x8004823C (`win_leg`, estados 1/2; `win_a`, 3/4; `win_b`, 5) chamam a voz com os codigos
    SV_ROUND e SV_FIGHT, que o plugin sorteia, e pulam as falas e os sons do gesto do Ryu.

Auditoria das chamadas `jal 0x80168788` (voz) do overlay do Ryu (`OVL/PL0C_1.OVL`, 23) e do executavel (5) e das de dor
(0x80168A28, 2): ver `REMAP`, `DEAD_OVERLAY`, `DEAD_EXE` e docs/IMPORTAR_LUTADOR_EX2.md; o `check` exige que cada chamada
encontrada no disco esteja em exatamente uma das tres tabelas.

Nenhum byte do EX2 vai para o repositorio: esta receita guarda so numeros (indices e enderecos) e as palavras novas.

Uso:
  python sagat_voice_recipe.py check            confere a receita contra os discos (alpha e EX2)
  python sagat_voice_recipe.py header [saida.h] gera sagat_voice_recipe.h
  python sagat_voice_recipe.py list             imprime a posicao e o tamanho do bloco e a tabela de auditoria
"""
import argparse
import re
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import evil_sakura_recipe as ES  # noqa: E402  (Mem)
import sagat_special_recipe as SP  # noqa: E402  (montador)
import sagat_super_recipe as SU  # noqa: E402  (VOICES das supers)
import sagat_throw_recipe as TR  # noqa: E402  (chamadas do executavel, arquivos, VOICES dos arremessos)

asm = SP.asm
OVL_BASE, PAC_BASE, SIDE_DELTA = TR.OVL_BASE, TR.PAC_BASE, TR.SIDE_DELTA
F_VOICE = TR.F_VOICE
F_PAIN = 0x80168A28
EXE_A_LOAD = 0x80101000                    # endereco de carga do SLUS_005.48 (alpha)

AREA = 0x8004E300                          # depois do bloco das supers (termina em 0x8004E2CC), antes do PAC (0x8004E800)
DATA_OFF = 0x120                           # do inicio do bloco: celula (4), dor (0x10 em +0x10) e linhas (em +0x20)
DATA_BYTES = 0x70                          # celula, folga, 4 linhas de dor e 0x14 linhas de voz (as 19 do EX2 e uma muda)
CELL_OFF, PAIN_OFF, LINES_OFF, LINES_MAX = 0x00, 0x10, 0x20, 0x14
AREA_END = AREA + DATA_OFF + DATA_BYTES    # sem o delta do lado

# --- Voz dos normais (EX2: tabela de 6 bytes por estado em 0x8002C180; alpha: estados do modo 0x12, tabela 0x800432D8) --------
EX2_OVL_BASE = 0x8002C000
EX2_NORMALS_ROWS = 0x8002C180
EX2_NORMALS_ANIMS = 0x8002C15C             # ids de animacao por estado (halfwords), 18 estados
NORMAL_STATES = 18
VOICE_HI, FRAME_HI, STATES_HI = 0xD, 6, (2, 5)    # soco forte e chute forte em pe
VOICE_AIR, FRAME_AIR, STATE_AIR = 0xE, 3, 16      # chute medio no ar
HOOK_SITE, HOOK_OLD, HOOK_RETURN = 0x8004477C, 0x92021517, 0x80044784   # lbu v0,0x1517(s0) ; (nop) ; sll v0,v0,2
HOOK_GUARDS = ((0x80044780, 0x00000000), (0x80044784, 0x00021080))
# Vitoria: UMA fala por pose, como no EX2: a 0x306 (0x324 do alpha) no quadro 0x1A (0x8003178C, sorteio {0,1,3}) e a 0x307 (0x327)
# no quadro 0x3C (0x80031938, sorteio {1..5}). Os indices valem na lista de falas de VITORIA (banco PLWSND/P16W.PAC), que o EX2 so usa
# no fim da partida (fase 8); no fim do round (fase 7) a funcao de voz dele sai muda. Quem decide isso e o plugin.
# O tratador do alpha (0x8004823C) e do Ryu: nos estados 3/4 toca o som 0x0A nos quadros 1 e 0x17 (o gesto da faixa), e a pose do Sagat,
# que repete, passava por eles a cada volta. `win_a` entra antes dos dois sons e volta depois deles; `win_leg` faz o mesmo nos estados
# 1 e 2, cujas falas sao do Ryu. O estado 5 (0x32A, mesmo registro da 0x327) so tem o `jal` de atualizacao em 0x80048610.
WIN_FRAME, WIN_LEG_FRAME = 0x3C, 0x1A
WIN_A_SITE, WIN_A_OLD, WIN_A_RETURN = 0x80048544, 0x860301DA, 0x80048590     # lh v1,0x1da(s0) ; ... ; lbu v0,0x1d5(s0) (fim da pose)
WIN_LEG_SITES, WIN_LEG_OLD, WIN_END = (0x80048370, 0x800483DC), 0x8E02139C, 0x80048618   # lw v0,0x139c(s0) dos estados 1 e 2 ; epilogo
WIN_B_SITE, WIN_B_OLD, WIN_B_RETURN = 0x80048610, 0x0C045863, 0x80048618     # jal 0x8011618c ; move a0,s0 ; (epilogo)
WIN_GUARDS = ((0x80048548, 0x34020001), (0x80048590, 0x920201D5), (0x80048614, 0x02002021),      # ori v0,1 ; lbu v0,0x1d5 ; move a0,s0
              (0x80048374, 0x00000000), (0x800483E0, 0x92040002), (0x80048618, 0x8FBF0018))      # nop ; lbu a0,2(s0) ; lw ra,0x18(sp)
F_ANIM_TICK = 0x8011618C
ALPHA_ANIM_TABLE = 0x800432B0              # alpha: id de animacao por estado (halfwords)

# --- Sorteios e tabela das chamadas que o Sagat ainda recebe do codigo do Ryu ------------------------------------------
WIN_ROUND_EX2, WIN_FIGHT_EX2 = 0x8002C64C, 0x8002C654     # EX2: sorteio {0,1,3} (quadro 26) e {1..5} (quadro 60)
WIN_ROUND, WIN_FIGHT = (0, 1, 3), (1, 2, 3, 4, 5)
TAUNT = 0x12                               # EX2 0x800315B4: 0x801B6488(id, lado, 0x12, 0)
SILENT = 0x13                              # primeira linha muda do bloco de dados
SV_ROUND, SV_FIGHT = 0xF0, 0xF1            # codigos da tabela: sorteio da vitoria de round / de luta

# (endereco de retorno do jal no alpha, indice que o codigo do Ryu pede, destino, rotina e uso)
# Overlay: endereco do lado 1 (o lado 2 soma SIDE_DELTA; o plugin normaliza).
REMAP = (
    (0x80048414, 0x13, SILENT, "overlay 0x8004823C estado 2 (pose 0x324 -> 0x306), contador 1: fala do Ryu, desviada por win_leg"),
    (0x80048608, 0x15, SILENT, "overlay 0x8004823C estado 1 (pose 0x324 -> 0x306), contador 0xA: fala do Ryu, desviada por win_leg"),
    (0x80048608, 0x14, SILENT, "overlay 0x8004823C estado 2, contador 0x3C: 2a fala do Ryu, desviada por win_leg"),
    (0x80048608, 0x13, SILENT, "overlay 0x8004823C estado 2, outro lutador (id != 0xC): inalcancavel para o Sagat"),
    (0x80048608, 0x11, SILENT, "overlay 0x8004823C estado 1, outro lutador (id != 0xC): inalcancavel para o Sagat"),
    (0x80048608, 0x08, SILENT, "overlay 0x8004823C estados 3/4, fim da 0x328: 2a fala (o EX2 tem uma so)"),
    (0x80048590, 0x05, SILENT, "overlay 0x8004823C estados 3/4 (pose 0x327 -> 0x307), quadro 0x17: fala do Ryu, desviada por win_a"),
    (0x80048590, 0x12, SILENT, "overlay 0x8004823C estado 8, contador 0x25: 2a fala"),
    (0x800484C8, 0x11, SILENT, "overlay 0x8004823C estado 8, contador 1: muda"),
    (0x801428C8, 0x07, SILENT, "executavel 0x801427EC objeto de efeito do super (+0xB8 = lutador): grito do super"),
    (0x80162EC0, 0x07, SILENT, "executavel 0x80162D68 objeto de corte do super (modo 0x13): grito do super"),
    (0x80155508, 0x11, TAUNT, "executavel 0x8015547C estado 16 do modo 0x13 (anim 0x324, 80 quadros): provocacao"),
)

# Chamadas do overlay do Ryu que o Sagat nao alcanca: endereco do `jal` (lado 1) -> motivo
DEAD_OVERLAY = {
    0x80044A28: "estado 0x12 dos normais (Sempuu-Kyaku): 0x800432AC aponta para a rotina comum (sagat_special_recipe, SEMPU_NEW)",
    0x80045684: "estado 0/4 (Hadouken do Ryu): despacho -> thunk -> Tiger Shot (sagat_special_recipe)",
    0x8004583C: "estado 1 (Shoryuken do Ryu): despacho -> Tiger Blow",
    0x80045B2C: "estado 2 (Guard Break do Ryu): despacho -> Guard Break do Sagat (sagat_super_recipe)",
    0x80045D6C: "estado 3 (Tatsumaki do Ryu): despacho -> Tiger Crush",
    0x80045EC4: "estado 3 (Tatsumaki do Ryu): idem",
    0x8004616C: "estado 3 (Tatsumaki do Ryu): idem",
    0x800462F8: "estado 3 (Tatsumaki do Ryu): idem",
    0x800464D4: "estado 5 (Shinku-Hadou-Ken): despacho -> Tiger Cannon",
    0x80046548: "estado 5 (Shinku-Hadou-Ken, id 0x12 = Evil Ryu): idem",
    0x800465A4: "estado 5 (Shinku-Hadou-Ken): idem",
    0x80046810: "estados 6/7 (Shinku-Tatsumaki): despacho -> Tiger Raid / Tiger Cyclone",
    0x80046948: "estados 6/7 (Shinku-Tatsumaki): idem",
    0x80046D14: "estado 8 (so o Evil Ryu: comando neutralizado, area reescrita pelo bloco 2 das supers)",
    0x80046F94: "estado 8: idem",
    0x80047020: "estado 8: idem",
    0x80047190: "estado 9 (Shoryuken EX do Ryu): despacho -> Tiger Fake",
    0x80047A60: "arremesso de soco do Ryu: 0x80043408 -> arremesso do Sagat (sagat_throw_recipe)",
    0x80047CE0: "arremesso de chute do Ryu: 0x8004340C -> arremesso do Sagat",
}
# Chamadas do executavel que so a Sakura (id 0x19) faz
DEAD_EXE = {
    0x80153EE8: "executavel 0x80153E00: so o id 0x19 chega a 0x80153ED8 (tabela por id em 0x801ABEE4)",
    0x80154024: "executavel 0x80153E00: teste `id == 0x19` antes",
}
EXE_JT_SAKURA = (0x801ABEE4, 15, 0x80153ED8)    # tabela de 16 palavras por (id - 0xA); so a entrada 15 vai a 0x80153ED8
OVL_WIN_FN = (0x8004823C, 0x80048630)           # rotina da vitoria (para procurar os `ori a2`)

# Faixas de codigo que sao das receitas (as chamadas de voz delas ja usam indices do EX2 e passam sem mudar): o bloco 2 das
# supers (area morta do Evil Ryu) e a janela livre depois do overlay ate o PAC (arremessos, especiais, supers, esta receita).
# faixas de codigo das receitas do Sagat (as chamadas de voz com endereco de retorno aqui passam sem mudar): a area morta do Evil
# (bloco 2 das supers), a cauda livre da janela (blocos dos arremessos, dos especiais, das supers e desta receita) e os handlers
# mortos do Ryu dos estados 0..7 (bloco 3 das supers: o Tiger Storm chama a voz com os indices do EX2)
OWN_RANGES = ((0x80046C20, 0x80047970), (TR.AREA, PAC_BASE[0]), (SU.AREA3, SU.AREA3_END))
# Chamadas de voz das receitas dos golpes (EX2 -> indice): o `check` compara as constantes com o overlay do EX2
EX2_VOICE_CALLS = (
    ("punch grab", 0x80030EC4, "VOICE_GRAB", TR.VOICES), ("punch throw", 0x80030EE8, "VOICE_THROW", TR.VOICES),
    ("kick grab", 0x80031124, "VOICE_GRAB", TR.VOICES), ("kick grab 2", 0x800311C0, "VOICE_GRAB", TR.VOICES),
    ("kick knee", 0x80031244, "VOICE_KNEE", TR.VOICES), ("kick knee end", 0x80031244, "VOICE_GRAB", TR.VOICES),
    ("tiger shot", 0x8002F00C, "VOICE_SHOT", SP.VOICES), ("tiger blow", 0x8002F1EC, "VOICE_BLOW", SP.VOICES),
    ("tiger crush", 0x8002F510, "VOICE_CRUSH", SP.VOICES), ("tiger fake", 0x80030D40, "VOICE_FAKE", SP.VOICES),
    ("guard break", 0x8002EE20, "VOICE_GB", SU.VOICES), ("tiger cannon", 0x8002F80C, "VOICE_CANNON", SU.VOICES),
    ("tiger raid", 0x8002FA8C, "VOICE_RAID", SU.VOICES), ("tiger cyclone", 0x8002FD9C, "VOICE_CYCLONE", SU.VOICES),
)

ASM_CODE = """
voice_hook:                             # normais do Sagat: voz no quadro do EX2 (a tabela de 6 bytes dele, estados 2, 5 e 16)
    lbu   v0, 0x1517(s0)                # (a palavra que a troca de HOOK_SITE tirou)
    nop
    addiu v1, zero, STATE_HI_A
    beq   v0, v1, vh_hi
    addiu a2, zero, VOICE_HI
    addiu v1, zero, STATE_HI_B
    beq   v0, v1, vh_hi
    nop
    addiu v1, zero, STATE_AIR
    bne   v0, v1, vh_end
    nop
    addiu a2, zero, VOICE_AIR
    j     vh_chk
    addiu v1, zero, FRAME_AIR
vh_hi:
    addiu v1, zero, FRAME_HI
vh_chk:
    lh    v0, 0x1da(s0)                 # quadro da animacao
    nop
    bne   v0, v1, vh_end
    nop
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
vh_end:
    lbu   v0, 0x1517(s0)
    nop
    j     HOOK_RETURN
    nop

win_leg:                                # vitoria, estados 1 e 2 (pose 0x324): a fala no quadro 0x1A, uma vez (+6, livre nesses estados)
    lh    v1, 0x1da(s0)
    addiu v0, zero, WIN_LEG_FRAME
    bne   v1, v0, wl_end
    lbu   v0, 6(s0)
    nop
    bnez  v0, wl_end
    addiu v0, zero, 1
    sb    v0, 6(s0)
    addiu a2, zero, SV_ROUND            # sorteio {0,1,3} feito pelo plugin
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
wl_end:
    j     WIN_END                       # sem o contador nem as falas do Ryu
    nop

win_a:                                  # vitoria, estados 3/4, ramo +6 == 0 (pose 0x327): a unica voz da pose, no quadro 0x3C
    lh    v1, 0x1da(s0)                 # (a palavra que a troca de WIN_A_SITE tirou)
    addiu v0, zero, WIN_FRAME
    bne   v1, v0, wa_end
    nop
    addiu a2, zero, SV_FIGHT            # sorteio {1..5} feito pelo plugin
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
wa_end:
    j     WIN_A_RETURN                  # depois dos dois sons do gesto do Ryu
    nop

win_b:                                  # vitoria, estado 5 (pose 0x32A = 0x327 no Sagat): o `jal` de atualizacao e a voz do quadro 0x3C
    jal   F_ANIM_TICK                   # (o `move a0,s0` do atraso do `j` que trocou WIN_B_SITE ja rodou)
    nop
    lh    v1, 0x1da(s0)
    addiu v0, zero, WIN_FRAME
    bne   v1, v0, wb_end
    nop
    addiu a2, zero, SV_FIGHT
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
wb_end:
    j     WIN_B_RETURN
    nop
"""


class VoiceError(ValueError):
    pass


def j_word(target):
    return 0x08000000 | ((target >> 2) & 0x03FFFFFF)


class Recipe:
    """Bloco de codigo de um lado (a partir de AREA, +0x49A00 no lado 2) e a troca de HOOK_SITE."""

    def __init__(self, side):
        self.side = side
        self.d = SIDE_DELTA * side
        self.base = AREA + self.d
        self._build()

    def syms(self):
        s = {"F_VOICE": F_VOICE, "VOICE_HI": VOICE_HI, "VOICE_AIR": VOICE_AIR, "FRAME_HI": FRAME_HI,
             "FRAME_AIR": FRAME_AIR, "STATE_HI_A": STATES_HI[0], "STATE_HI_B": STATES_HI[1], "STATE_AIR": STATE_AIR,
             "HOOK_RETURN": HOOK_RETURN + self.d, "WIN_FRAME": WIN_FRAME, "SV_FIGHT": SV_FIGHT, "F_ANIM_TICK": F_ANIM_TICK,
             "WIN_LEG_FRAME": WIN_LEG_FRAME, "SV_ROUND": SV_ROUND, "WIN_END": WIN_END + self.d,
             "WIN_A_RETURN": WIN_A_RETURN + self.d, "WIN_B_RETURN": WIN_B_RETURN + self.d}
        return s

    def _build(self):
        code, self.labels = asm(ASM_CODE, self.base, self.syms())
        if 4 * len(code) > DATA_OFF:
            raise VoiceError("o codigo passou do inicio da area de dados")
        self.code = code
        self.words = code + [0] * ((DATA_OFF - 4 * len(code)) // 4)      # o plugin grava so `code`; o resto fica livre
        self.end = self.base + DATA_OFF + DATA_BYTES
        self.data = self.base + DATA_OFF
        self.patches = [(HOOK_SITE + self.d, j_word(self.labels["voice_hook"]), HOOK_OLD),
                        (WIN_A_SITE + self.d, j_word(self.labels["win_a"]), WIN_A_OLD),
                        (WIN_B_SITE + self.d, j_word(self.labels["win_b"]), WIN_B_OLD)]
        self.patches += [(a + self.d, j_word(self.labels["win_leg"]), WIN_LEG_OLD) for a in WIN_LEG_SITES]
        self.guards = [(a + self.d, w) for a, w in HOOK_GUARDS + WIN_GUARDS]

    def apply(self, mem):
        """Mesma ordem do plugin: bloco novo, depois a troca (com guarda)."""
        for addr, want in self.guards:
            if mem.r32(addr) != want:
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{want:08X}")
        for addr, new, old in self.patches:
            if mem.r32(addr) not in (old, new):
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{old:08X}")
        for k, w in enumerate(self.code):
            mem.w32(self.base + 4 * k, w)
        for addr, new, _old in self.patches:
            mem.w32(addr, new)


def normalize(ra):
    """Endereco de overlay do lado 2 -> lado 1 (enderecos do executavel passam iguais)."""
    return ra - SIDE_DELTA if OVL_BASE[1] <= ra < OVL_BASE[1] + 0xB800 else ra


# --- Conferencias -----------------------------------------------------------------------------------------------------
def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def jal_word(target):
    return 0x0C000000 | ((target >> 2) & 0x03FFFFFF)


def a2_values(words):
    """Valores que as instrucoes `ori/addiu a2,zero,N` (e `move a2,zero`) das palavras dadas gravam."""
    out = set()
    for w in words:
        if w >> 26 in (9, 13) and (w >> 21) & 31 == 0 and (w >> 16) & 31 == 6:
            out.add(w & 0xFFFF)
        elif w in (0x00003021, 0x00003025):
            out.add(0)
    return out


def find_calls(data, base, target):
    w = jal_word(target)
    return [base + o for o in range(0, len(data) - 3, 4) if u32(data, o) == w]


def check(files):
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    ryu, ryu2, exe_a, sag_ovl = files["ryu_ovl"], files["ryu_ovl2"], files["exe_a"], files["sag_ovl"]
    # 1. montagem, tamanho e vizinhanca
    for side in (0, 1):
        rec = Recipe(side)
        need(rec.end <= PAC_BASE[side], f"lado {side + 1}: o bloco passa do PAC")
        need(rec.base >= OVL_BASE[side] + 0x9800, f"lado {side + 1}: o bloco invade o overlay lido")
        need(DATA_BYTES >= LINES_OFF + 4 * LINES_MAX, "a area de dados nao cabe as linhas")
        stock = ES.Mem()
        ovl = ryu2 if side else ryu
        stock.map(OVL_BASE[side], ovl + bytes(PAC_BASE[side] - OVL_BASE[side] - len(ovl)))
        for addr, want in rec.guards:
            need(stock.r32(addr) == want, f"lado {side + 1}: palavra original diferente em 0x{addr:08X}")
        for addr, _new, old in rec.patches:
            need(stock.r32(addr) == old, f"lado {side + 1}: palavra original diferente em 0x{addr:08X}")
    # o bloco nao pisa nas outras receitas: ler os cabecalhos gerados
    for tag, name in (("SG", "sagat_throw_recipe.h"), ("SP", "sagat_special_recipe.h"), ("SU", "sagat_super_recipe.h")):
        path = TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "sagat" / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for side in (1, 2):
            for blk in re.finditer(rf"{tag}_BLOCK[23]?_BASE_SIDE{side} 0x([0-9A-F]+)u\s*\nstatic const uint32_t \w+\[(\d+)\]", text):
                lo = int(blk.group(1), 16)
                hi = lo + 4 * int(blk.group(2))
                mine = AREA + SIDE_DELTA * (side - 1)
                need(hi <= mine or lo >= mine + DATA_OFF + DATA_BYTES,
                     f"o bloco de {name} (0x{lo:08X}..0x{hi:08X}) pisa o bloco das vozes")
    # o bloco do Tiger Storm (bloco 3 das supers) fica nos handlers mortos do Ryu: as trocas, as guardas e o bloco desta receita
    # nao tocam essa faixa (as chamadas de voz dele passam sem mudar pelas OWN_RANGES)
    for side in (0, 1):
        rec = Recipe(side)
        lo3, hi3 = SU.AREA3 + SIDE_DELTA * side, SU.AREA3_END + SIDE_DELTA * side
        touched = [a for a, _n, _o in rec.patches] + [a for a, _w in rec.guards] + [rec.base, rec.end - 4]
        need(not any(lo3 <= a < hi3 for a in touched), f"lado {side + 1}: a receita das vozes toca a faixa do bloco 3 das supers")
    need(any(lo <= SU.AREA3 and SU.AREA3_END <= hi for lo, hi in OWN_RANGES), "o bloco 3 das supers (Storm) nao esta nas OWN_RANGES")
    # 2. auditoria das chamadas do alpha: cada `jal F_VOICE` esta em exatamente uma tabela
    ovl_calls = find_calls(ryu, OVL_BASE[0], F_VOICE)
    need(ovl_calls == [normalize(c) for c in find_calls(ryu2, OVL_BASE[1], F_VOICE)], "overlay do lado 2 difere do do lado 1")
    exe_calls = find_calls(exe_a[0x800:], EXE_A_LOAD, F_VOICE)
    need(len(ovl_calls) == 23, f"esperava 23 chamadas de voz no overlay do Ryu, ha {len(ovl_calls)}")
    need(len(exe_calls) == 5, f"esperava 5 chamadas de voz no executavel, ha {len(exe_calls)}")
    remap_sites = {ra - 8 for ra, _i, _o, _w in REMAP}
    for c in ovl_calls + exe_calls:
        where = [n for n, t in (("REMAP", remap_sites), ("DEAD_OVERLAY", DEAD_OVERLAY), ("DEAD_EXE", DEAD_EXE)) if c in t]
        need(len(where) == 1, f"chamada 0x{c:08X} classificada em {where or 'nenhuma tabela'}")
    allsites = set(ovl_calls) | set(exe_calls)
    for c in remap_sites | set(DEAD_OVERLAY) | set(DEAD_EXE):
        need(c in allsites, f"0x{c:08X} (tabela) nao e um `jal F_VOICE` do disco")
    for ra, idx, out, why in REMAP:
        site = ra - 8
        need(out in (SV_ROUND, SV_FIGHT) or 0 <= out < LINES_MAX, f"destino invalido em 0x{ra:08X}")
        if site < EXE_A_LOAD:
            region = [u32(ryu, a - OVL_BASE[0]) for a in range(OVL_WIN_FN[0], OVL_WIN_FN[1], 4)]
            need(idx in a2_values(region), f"0x{ra:08X}: nenhum `a2 = 0x{idx:X}` na rotina da vitoria")
        else:
            win = [u32(exe_a, a - EXE_A_LOAD + 0x800) for a in range(site - 0x100, site + 4, 4)]
            need(idx in a2_values(win), f"0x{ra:08X}: nenhum `a2 = 0x{idx:X}` perto da chamada")
    # a 0x80153ED8 so e alcancada pela entrada do id 0x19
    base, at, target = EXE_JT_SAKURA
    table = [u32(exe_a, base - EXE_A_LOAD + 0x800 + 4 * k) for k in range(16)]
    need([k for k, v in enumerate(table) if v == target] == [at], "a tabela por id do executavel mudou")
    # a dor: duas chamadas, as duas de lutador (a0 = lutador), e as palavras onde os ganchos entram
    pain_calls = find_calls(exe_a[0x800:], EXE_A_LOAD, F_PAIN)
    need(sorted(pain_calls) == [0x801523BC, 0x8015C654], f"chamadas de dor inesperadas: {[hex(c) for c in pain_calls]}")
    need(not find_calls(ryu, OVL_BASE[0], F_PAIN), "o overlay do Ryu passou a chamar a funcao de dor")
    for name, addr, word in (("voz", 0x801687A8, 0x8C240000), ("dor", 0x80168A4C, 0x24A54E64),
                             ("banco", 0x801683D8, 0x3C128008)):
        need(u32(exe_a, addr - EXE_A_LOAD + 0x800) == word, f"palavra do gancho de {name} diferente em 0x{addr:08X}")
    # 3. EX2: tabelas e imediatos
    base_o = EX2_OVL_BASE
    for k in range(NORMAL_STATES):
        row = sag_ovl[EX2_NORMALS_ROWS - base_o + 6 * k:][:6]
        frame, idx = row[4], row[5]
        want = (FRAME_HI, VOICE_HI) if k in STATES_HI else (FRAME_AIR, VOICE_AIR) if k == STATE_AIR else (0xFF, 0x0E)
        if k not in STATES_HI and k != STATE_AIR:
            need(frame == 0xFF, f"estado {k} do EX2 tem voz no quadro {frame}")
        else:
            need((frame, idx) == want, f"estado {k} do EX2: quadro/indice {(frame, idx)}, esperado {want}")
    # pose 0x307 do EX2: voz so no quadro 0x3C (`lh 0x1E0` e `addiu v0,zero,0x3C` em 0x80031938), uma vez (estado +6 vai de 1 para 2)
    need((u32(sag_ovl, 0x80031938 - base_o), u32(sag_ovl, 0x8003193C - base_o)) == (0x862301E0, 0x2402003C | 0),
         "voz do quadro 0x3C da pose 0x307 do EX2 diferente")
    need(WIN_FRAME == 0x3C, "WIN_FRAME diferente do EX2")
    need((u32(sag_ovl, 0x8003178C - base_o), u32(sag_ovl, 0x80031790 - base_o)) == (0x862301E0, 0x24020000 | WIN_LEG_FRAME),
         "voz do quadro 0x1A da pose 0x306 do EX2 diferente")
    # a funcao de voz do EX2 olha a fase da partida (0x801E6671): 7 = muda, 8 = lista de falas de vitoria (id + 0x1F)
    exe_e = files["exe_e"]
    load_e = u32(exe_e, 0x18)
    need([u32(exe_e, a - load_e + 0x800) for a in (0x801B6490, 0x801B6494, 0x801B64A4, 0x801B64BC)] ==
         [0x90436671, 0x24020007, 0x24020008, 0x2442001F], "a funcao de voz do EX2 nao separa as fases 7 e 8")
    # o tratador da vitoria do Ryu: os dois sons do gesto ficam entre a entrada e a volta de win_a
    sfx = [c for c in find_calls(ryu, OVL_BASE[0], TR.F_SFX) if WIN_A_SITE <= c < WIN_A_RETURN]
    need(sfx == [0x80048558, 0x80048570], f"sons do gesto do Ryu na vitoria inesperados: {[hex(c) for c in sfx]}")
    need([struct.unpack_from("<h", sag_ovl, WIN_ROUND_EX2 - base_o + 2 * k)[0] for k in range(3)] == list(WIN_ROUND),
         "sorteio da vitoria de round do EX2 diferente")
    need([struct.unpack_from("<h", sag_ovl, WIN_FIGHT_EX2 - base_o + 2 * k)[0] for k in range(5)] == list(WIN_FIGHT),
         "sorteio da vitoria da luta do EX2 diferente")
    need(TAUNT in a2_values([u32(sag_ovl, a - base_o) for a in range(0x800315B4 - 0x30, 0x800315B4, 4)]),
         "provocacao do EX2 sem o indice 0x12")
    ex2_calls = find_calls(sag_ovl, base_o, 0x801B6488)
    for name, call, const, table_ in EX2_VOICE_CALLS:
        need(call in ex2_calls, f"{name}: 0x{call:08X} nao e uma chamada de voz do EX2")
        window = [u32(sag_ovl, a - base_o) for a in range(call - 0x30, call, 4)]
        need(table_[const] in a2_values(window), f"{name}: o EX2 nao usa o indice {table_[const]:#x} perto de 0x{call:08X}")
    # os estados dos normais batem com os do alpha (mesmo numero, animacao equivalente)
    import ex2_anims as A
    pair = A.MAPPINGS.get((22, 12), {})
    for k in (*STATES_HI, STATE_AIR):
        alpha_id = u16(ryu, ALPHA_ANIM_TABLE - OVL_BASE[0] + 2 * k)
        ex2_id = u16(sag_ovl, EX2_NORMALS_ANIMS - base_o + 2 * k)
        need(pair.get(alpha_id) == ex2_id, f"estado {k}: o alpha 0x{alpha_id:X} nao e o 0x{ex2_id:X} do EX2")
    for p in problems:
        print("FALHA:", p)
    return not problems


# --- Saida -------------------------------------------------------------------------------------------------------------
def emit_header(files=None):
    out = ["/* Gerado por tools/sagat_voice_recipe.py: nao editar. */",
           "/* Receita das vozes do Sagat: bloco de codigo dos normais, trocas e tabela das chamadas. Sem bytes do jogo. */",
           "#ifndef SAGAT_VOICE_RECIPE_H", "#define SAGAT_VOICE_RECIPE_H", "", "#include <stdint.h>", "",
           "typedef struct { uint32_t addr, value, old; } SvPatch;",
           "typedef struct { uint32_t addr, value; } SvGuard;",
           "typedef struct { uint32_t ra; uint8_t in, out; } SvRemap;", "",
           f"#define SV_DATA_OFF 0x{DATA_OFF:X}u      /* celula, dor e linhas depois do codigo do bloco */",
           f"#define SV_CELL_OFF 0x{CELL_OFF:X}u",
           f"#define SV_PAIN_OFF 0x{PAIN_OFF:X}u",
           f"#define SV_LINES_OFF 0x{LINES_OFF:X}u",
           f"#define SV_LINES_MAX {LINES_MAX}u      /* linhas de voz do bloco (as do EX2 e as mudas) */",
           f"#define SV_DATA_BYTES 0x{DATA_BYTES:X}u",
           f"#define SV_SILENT {SILENT}u",
           f"#define SV_ROUND 0x{SV_ROUND:X}u",
           f"#define SV_FIGHT 0x{SV_FIGHT:X}u",
           f"#define SV_VOICE_SHOT {SP.VOICES['VOICE_SHOT']}u",
           f"#define SV_VOICE_CANNON {SU.VOICES['VOICE_CANNON']}u",
           f"#define SV_SITE_VOICE 0x801687A8u    /* lw a0,($at) */",
           f"#define SV_WORD_VOICE 0x8C240000u",
           f"#define SV_SITE_PAIN 0x80168A4Cu     /* addiu a1,a1,0x4E64 */",
           f"#define SV_WORD_PAIN 0x24A54E64u",
           f"#define SV_SITE_BANK 0x801683D8u     /* lui s2,0x8008, logo depois da leitura do banco */",
           f"#define SV_WORD_BANK 0x3C128008u", "",
           "static const uint8_t sv_win_round[" + str(len(WIN_ROUND)) + "] = {" + ", ".join(str(v) for v in WIN_ROUND) + "};",
           "static const uint8_t sv_win_fight[" + str(len(WIN_FIGHT)) + "] = {" + ", ".join(str(v) for v in WIN_FIGHT) + "};", "",
           "/* Faixas de codigo das receitas (lado 1; o lado 2 soma 0x49A00): as chamadas de voz delas passam sem mudar. */",
           "static const uint32_t sv_own[" + str(len(OWN_RANGES)) + "][2] = {"]
    out += [f"    {{0x{lo:08X}u, 0x{hi:08X}u}}," for lo, hi in OWN_RANGES]
    out += ["};", "",
            "/* Chamadas do codigo do alpha que o Sagat alcanca: endereco de retorno do jal (lado 1), indice pedido -> indice dele. */",
            f"static const SvRemap sv_remap[{len(REMAP)}] = {{"]
    out += [f"    {{0x{ra:08X}u, 0x{i:02X}u, 0x{o:02X}u}},   /* {why} */" for ra, i, o, why in REMAP]
    out += ["};", ""]
    for side in (0, 1):
        rec = Recipe(side)
        out.append(f"/* Lado {side + 1}: codigo em 0x{rec.base:08X} ({len(rec.code)} palavras), dados em 0x{rec.data:08X}"
                   f" ate 0x{rec.end:08X}; troca em 0x{HOOK_SITE + rec.d:08X}. */")
        out.append(f"#define SV_BLOCK_BASE_SIDE{side + 1} 0x{rec.base:08X}u")
        out.append(f"static const uint32_t sv_block_side{side + 1}[{len(rec.code)}] = {{")
        for i in range(0, len(rec.code), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.code[i:i + 6]) + ",")
        out.append("};")
        out.append(f"static const SvGuard sv_guards_side{side + 1}[{len(rec.guards)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{w:08X}u}}," for a, w in rec.guards]
        out.append("};")
        out.append(f"static const SvPatch sv_patches_side{side + 1}[{len(rec.patches)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{n:08X}u, 0x{o:08X}u}}," for a, n, o in rec.patches]
        out += ["};", ""]
    out += ["#endif", ""]
    return "\n".join(out)


def listing(files):
    for side in (0, 1):
        rec = Recipe(side)
        print(f"lado {side + 1}: codigo 0x{rec.base:08X} ({len(rec.code)} palavras), dados 0x{rec.data:08X}..0x{rec.end:08X} "
              f"(de {PAC_BASE[side] - rec.base:#x} livres); troca 0x{HOOK_SITE + rec.d:08X}")
    print("remap (retorno do jal, indice do alpha -> Sagat):")
    names = {SV_ROUND: "sorteio {0,1,3}", SV_FIGHT: "sorteio {1..5}", SILENT: "mudo", TAUNT: "0x12 provocacao"}
    for ra, i, o, why in REMAP:
        print(f"  0x{ra:08X} 0x{i:02X} -> {names.get(o, hex(o))}   {why}")
    print("inalcancaveis (overlay):")
    for a, why in sorted(DEAD_OVERLAY.items()):
        print(f"  0x{a:08X}  {why}")
    print("inalcancaveis (executavel):")
    for a, why in sorted(DEAD_EXE.items()):
        print(f"  0x{a:08X}  {why}")


def load_files():
    files = TR.load_files()
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_voice_recipe.h"))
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
