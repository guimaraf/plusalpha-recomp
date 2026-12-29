#!/usr/bin/env python3
"""Receita do patch do C. Jack (mod Character Patches, so no Versus offline): dois golpes do EX2, com o comando 236236 + soco.

  Grand Slam Crasher (super, estado 10; no EX2, 214214 + chute)
  Home Run King (nivel 3, estado 12, os tres socos juntos e tres barras; no EX2, tres chutes)

As rotinas vem traduzidas do overlay do EX2. No EX2 o Home Run King tem um jogo de tempo: apertar soco na hora certa manda o adversario
para outro planeta, numa cena com objetos e fundos que o alpha nao tem. Aqui nao ha jogo de tempo (o usuario ja o tinha recusado no
Tiger Storm do Sagat): a tacada sai sempre no mesmo quadro, pelo caminho em que o EX2 a trata como golpe comum (animacao 0x368).

A primeira batida (0x35D) tem as mesmas poses da 0x304 que ele ja tem no alpha. As outras vao para a folga e para areas mortas do lado:
o fim do PAC, que so guarda a textura da terceira roupa ate ela ir para a memoria de video, e vagas livres da tabela de golpes.

O Blanka usa este mesmo slot. No lado dele o PAC e outro, as guardas do plugin falham e nada e escrito.

  python tools/cjack_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/cjack_patch_recipe.h
  python tools/cjack_patch_recipe.py check               confere guardas, areas livres e o cabecalho gravado
"""
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import ex2_patch as P  # noqa: E402

NAME, PREFIX = "cjack", "cjp"
HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "cjack_patch_recipe.h"
FIGHTER_ID = EX2_ID = 0x08
FREE = 0x8004A000
# Grand Slam: preparo, batida (repete) e tacada. Home Run King: o adversario no ar, a espera, o erro e a tacada
ANIMS = {0x354: 0x353, 0x355: 0x354, 0x356: 0x355, 0x35E: 0x356, 0x35F: 0x357, 0x363: 0x358, 0x368: 0x359}
ALIASES = {0x35D: (0x35A, 0x304), 0x364: (0x35B, 0x304), 0x369: (0x35C, 0x368)}     # 0x364 e 0x369: para quem ja estava em combo
ANIM_SAME = {i: 0x359 for i in (0x360, 0x361, 0x362, 0x365, 0x366)}                 # so nos caminhos que daqui nao se alcancam
SLAM, KING = 10, 12
REC_FIRST, SPHERE_FIRST = 240, 230
# A primeira batida do Home Run King joga o adversario para o alto com a reacao 0x59 do EX2, que o alpha nao tem: aqui, a 0x0E, vertical
# e com a maior forca; `lift` acerta a subida e a queda pelas do EX2 (medidas la), para ele voltar na hora da tacada
UP = {0: 0x0E, 3: 0xF9, 5: 8, 13: 0x28}
LIFT_SPEED, LIFT_FALL = 0x271A00, -0x14000  # 39,1 por quadro para cima, perdendo 1,25 a cada quadro
RECORDS = [(r, UP if r in (89, 94) else {}) for r in (86, 87, 88, 89, 94, 99, 100, 101, 102)]
PAC_TAIL, PAC_END = 0x3B79C, 0x3E200        # secao 9 em diante (textura da terceira roupa) e o comeco do overlay do lado 2
ROOMS = [(P.PAC_BASE + PAC_TAIL, PAC_END - PAC_TAIL, False), (P.PAC_BASE + 0x36F1C + 160 + 32 * 56, 32 * 180, True)]
SLAM_CTR, KING_CTR, READER_FIELD = 0x1368, 0x136C, 0x1370
COUNTERS = (SLAM_CTR, KING_CTR, READER_FIELD)
SWING = 0x14                                # quadros de espera ate a tacada (no EX2 a janela do botao e 0x13 e 0x14)
# falas dele no alpha: a dos supers, a do fim do Crazy Jack e a das corridas com o taco (no EX2, regravado, outras)
VOICE_SUPER, VOICE_LAST, VOICE_SWING = 21, 18, 17

SHEET = []
CONSTS = {"COMMAND": P.command(READER_FIELD, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x2000, 0x980),
          # do EX2: roteiros {quadro, velocidade}
          "KING_IN": [0x1A00003, 0x1CC0008, 0xC80011, 0x19, 0x63], "SLAM_IN": [0xC00009, 0x63], "SLAM_OUT": [0x600009, 0x63]}
DATA = {0x8002C410: ("KING_IN", 20), 0x8002C450: ("SLAM_IN", 8), 0x8002C458: ("SLAM_OUT", 8)}
SYMS = {"SLAM": SLAM, "KING": KING, "LIFT_HI": LIFT_SPEED >> 16, "LIFT_LO": LIFT_SPEED & 0xFFFF, "FALL_HI": LIFT_FALL >> 16 & 0xFFFF, "FALL_LO": LIFT_FALL & 0xFFFF}
CODE_LABELS = ("decide", "specials", "super_fx", "lift", "bat")
ASM = P.decision([{"state": KING, "ctr": KING_CTR, "command": "COMMAND", "bars": 3, "three": 0x980, "clear": (SLAM_CTR,)},
                  {"state": SLAM, "ctr": SLAM_CTR, "command": "COMMAND", "bars": 1, "clear": (KING_CTR,)}],
                 READER_FIELD) + P.dispatch({SLAM: "slam", KING: "king"}) + P.ASM_SUPER_FX + """
lift:                               # a0 = lutador: o adversario que ele acabou de jogar para o alto
    lw    a0, 0x68(a0)
    ori   v1, zero, 0x1c
    lbu   v0, 0x1512(a0)
    lui   a1, LIFT_HI
    bne   v0, v1, li_end
    ori   a1, a1, LIFT_LO
    lui   a2, FALL_HI
    ori   a2, a2, FALL_LO
    sw    a1, 0x2c(a0)
    sw    a2, 0x38(a0)
li_end:
    jr    ra
    nop
bat:                                # o objeto dele que conta as rebatidas esconde o taco fora do Batting Hero (estado 5); s4 = lutador
    lbu   v1, 0x1517(s4)
    ori   v0, zero, SLAM
    beq   v1, v0, ba_keep
    ori   v0, zero, KING
    beq   v1, v0, ba_keep
    ori   v0, zero, 5
    jr    ra
    nop
ba_keep:
    ori   v0, zero, 5
    jr    ra
    ori   v1, zero, 5
"""
ENTRIES = [(0x80043004, "decide", 0x80044978, "ptr"), (0x80043008, "specials", 0x80044FC4, "ptr"), (0x80049C08, "bat", 0x92831517, "call")]
UNITS = [P.Unit("slam", 0x80030BF4, 0x80030F14), P.Unit("king", 0x80030F14, 0x80031954), P.Unit("arms", 0x800343F8, 0x80034580)]
TABLES = {0x80038930: ("king", 42)}
CALLS = {0x8017ED14: "super_fx", 0x801530B8: "lift", 0x801442C0: P.T.ZERO}   # no lugar da camera do EX2; o alvo do jogo de tempo (objeto 0x6F), nada
GLOBALS, EXTRA_FIELDS = {}, {0x12CC: 0x10EC}             # o taco: o modelo do osso 19
OVERRIDES = {
    0x80030DEC: (0x24060002, 0x24060000 | VOICE_SWING, "fala da batida"), 0x80030E48: (0x00003021, 0x24060000 | VOICE_LAST, "fala da tacada"),
    0x80030E4C: (0x00C03821, 0x00003821, "fala da tacada"), 0x80031118: (0x2406000A, 0x24060000 | VOICE_SUPER, "fala do comeco"),
    0x800313AC: (0x2406000B, 0x24060000 | VOICE_LAST, "fala da tacada"), 0x80031470: (0x0C06D922, 0, "a torcida, que o alpha nao tem"),
    0x80030F30: (0xA043EC74, 0, "fundo da cena, que o alpha nao tem"), 0x8003119C: (0x24A5C4E0, 0, "camera do EX2"),
    0x80031190: (0x14620006, 0, "camera so em alguns modos: a subida vale sempre"),
    # sem jogo de tempo: o botao nao conta, e a tacada comum (estado 10) sai depois de SWING quadros
    0x800312D4: (0x8E031708, 0x24030000, "botao do jogo de tempo"), 0x8003130C: (0x28420018, 0x28420000 | SWING, "espera"),
    0x80031314: (0x24020014, 0x2402000A, "tacada comum"),
    **{a: (old, 0, "alvo do jogo de tempo") for a, old in ((0x80031240, 0xA48200AA), (0x8003124C, 0xA48200AE), (0x80031258, 0xA48200B2))},
}
__file__ = str(Path(__file__).resolve())

if __name__ == "__main__":
    sys.exit(P.main(sys.modules[__name__]))
