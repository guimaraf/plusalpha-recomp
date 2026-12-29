#!/usr/bin/env python3
"""Receita do patch do Ryu (mod Character Patches, so no Versus offline): o nivel 3 Shin Shoryuken, do EX2.

Comando pedido pelo usuario: 236236 com os tres socos juntos e tres barras; no EX2 sao tres chutes. Com um ou dois socos, ou sem as
tres barras, sai o Shinku-Hadou-Ken. De perto e com o adversario no chao o primeiro acerto vira a cena (arremesso 2 do EX2); de longe
ou no ar ele segue como golpe comum. As duas rotinas (estado 9 e arremesso 2) vem traduzidas e ocupam as mesmas entradas de tabela que
no alpha sao do Evil Ryu (id 0x12, que tem arquivo proprio): no Ryu ninguem chega nelas.

As 264 poses (20,9 KB) nao cabem na folga. Elas vao para areas mortas do lado: o fim do PAC, que so guarda a textura da terceira roupa
ate ela ir para a memoria de video; as poses do Evil Ryu; e vagas livres da tabela de golpes.

O Sagat usa este mesmo slot. No lado dele o PAC e outro, as guardas do plugin falham e nada e escrito.

  python tools/ryu_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/ryu_patch_recipe.h
  python tools/ryu_patch_recipe.py check               confere guardas, areas livres e o cabecalho gravado
"""
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import ex2_patch as P  # noqa: E402

NAME, PREFIX = "ryu", "ryp"
HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "ryu_patch_recipe.h"
FIGHTER_ID = EX2_ID = 0x0C
FREE = 0x8004C800
ANIMS = {0x32F: 0x339, 0x330: 0x33A, 0x336: 0x33B}          # golpe, subida e a cena vista pelo adversario
ALIASES = {0x334: (0x33C, 0x32F), 0x335: (0x33D, 0x330)}    # os mesmos quadros, com golpes para quem ja estava em combo
ANIM_SAME = {0x304: 0x33A}                                  # no EX2 a 0x304 tem o registro da 0x330
STATE, SCENE = 9, 2
REC_FIRST, SPHERE_FIRST = 240, 230
# registros do EX2: os da cena (12 a 14) e os acertos (71 a 80; 76 a 80 sao os de quem ja estava em combo)
# nivel de dano do primeiro acerto e dos dois da cena (no EX2 16, 5 e 11: 152 de 200 aqui); assim sao 129, dentro do teto de 65%
LEVELS = {71: 13, 12: 4, 13: 10}
RECORDS = [(r, {1: LEVELS[r]} if r in LEVELS else {}) for r in (12, 13, 14, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80)]
_SLOT = {r: REC_FIRST + k for k, (r, _c) in enumerate(RECORDS)}
PAC_TAIL, PAC_END = 0x3BF5C, 0x3E200        # secoes 9 e 10 (textura da terceira roupa) e o comeco do overlay do lado 2
ROOMS = [(P.PAC_BASE + PAC_TAIL, PAC_END - PAC_TAIL, False), (P.PAC_BASE + 0x1B354, 0x1AE8, True),
         (P.PAC_BASE + 0x3A82C - 0x30A0 + 0xA0 + 32 * 72, 32 * 168, True)]
CTR, READER_FIELD, SHINKU_CTR = 0x1364, 0x1368, 0x1354      # os dois primeiros sao contadores do Evil Ryu, que o Ryu nao le
COUNTERS = ()
VOICE_START, VOICE_SCENE = 9, 7             # falas dele no alpha: a do comeco dos supers e a do Shoryuken (no EX2, regravado, 1 e 8)

SHEET = []
CONSTS = {"COMMAND": P.command(READER_FIELD, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x2000, 0x980),
          # do EX2: velocidades de cada subida, roteiros {quadro, velocidade} e a invencibilidade
          "MOVE": [0x80, 0x10, 0x1C0000, 0x20000, 0xC0, 0x10, 0x240000, 0x20000, 0x100, 0x10, 0x2C0000, 0x20000,
                   0x80, 0x10, 0x400000, 0x10000, 0xC0, 0x10, 0x380000, 0x20000, 0x1E0, 0x1C, 0x260000, 0x20000,
                   0xA00000, 0xF0000, 0x800000, 0x1A000, 0x120, 0x2, 0x800000, 0x30000],
          "SCRIPT": [0x63, 0x6A0005, 0x1A000B, 0x63, 0x3, 0x1E00005, 0xFF, 0x14, 0x130045, 0xFF, 0xF00003, 0x63, 0xFF10000F],
          "INVINCIBLE": [0x1D0E0E0E]}
DATA = {0x8002C104: ("MOVE", 0x80), 0x8002C360: ("SCRIPT", 52), 0x8002C1C8: ("INVINCIBLE", 4)}
SYMS = {}
CODE_LABELS = ("decide", "light", "super_fx")
ASM = P.decision([{"state": STATE, "ctr": CTR, "command": "COMMAND", "bars": 3, "three": 0x980, "clear": (SHINKU_CTR,)}], READER_FIELD) + """
light:                              # clarao (EX2 0x8019B7B4, cor 0x16 por 4): a cor 0xA por 8 do alpha tem o mesmo pico
    ori   a1, zero, 0xa
    j     F_LIGHT
    ori   a2, zero, 8
""" + P.ASM_SUPER_FX
ENTRIES = [(0x80043004, "decide", 0x80044A60, "ptr"), (0x800433E8, "shin", 0x8004703C, "ptr"), (0x80043410, "scene", 0x80047D88, "ptr")]
UNITS = [P.Unit("shin", 0x80030AE0, 0x80030FAC), P.Unit("scene", 0x80031398, 0x80031938), P.Unit("spark", 0x80031C38, 0x80031CB8, {5: None})]
TABLES = {0x80038BA0: ("shin", 15)}
CALLS = {0x8017ED14: "super_fx", 0x8019B7B4: "light", 0x801AE9CC: 0x8015F4C8, 0x80031CB8: P.T.ZERO, 0x80152E70: None}
GLOBALS, EXTRA_FIELDS = {}, {0x76: 0x74}                 # 0x76: a pausa de quem voa (0x801A79A8 e a gemea 0x80159FD8)
OVERRIDES = {
    0x80030DF8: (0x24060001, 0x24060000 | VOICE_START, "fala"), 0x800314A0: (0x24060008, 0x24060000 | VOICE_SCENE, "fala da cena"),
    # +0x17FF e um contador que so o EX2 tem
    0x80030D3C: (0x906217FF, 0x24020000, "campo so do EX2"), 0x80030D94: (0xA06217FF, 0, "campo so do EX2"),
    0x800315C0: (0x922317FF, 0x24030000, "campo so do EX2"), 0x800315D0: (0xA22317FF, 0, "campo so do EX2"),
    # a cena usa cortes de camera do EX2 (0x80152E70), que o alpha nao tem: segue a camera da luta
    **{a: (0x90424F03, 0x24020001, "corte de camera") for a in (0x800314BC, 0x800315E4, 0x80031718)},
    0x80031500: (0x34420002, 0x34420000, "camera solta"),
    0x800315AC: (0x2402000C, 0x24020000 | _SLOT[12], "registro da cena"), 0x800316F4: (0x2402000D, 0x24020000 | _SLOT[13], "registro da cena"),
    0x800317D8: (0x2402000E, 0x24020000 | _SLOT[14], "registro da cena"),
}
__file__ = str(Path(__file__).resolve())

if __name__ == "__main__":
    sys.exit(P.main(sys.modules[__name__]))
