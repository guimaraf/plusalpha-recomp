#!/usr/bin/env python3
"""Receita do patch da Pullum (mod Character Patches, so no Versus offline): o Drill Purrus do chao (236 + chute).

O que muda (docs/PATCHES.md):
  - partida: a animacao 0x335 toca KEEP em vez dos 16 quadros; os dois empurroes para a frente saem mais cedo;
  - dois acertos: o primeiro contato troca a animacao para a 0x337 (as mesmas poses da 0x336) e o golpe continua
    perfurando; ela acerta com o registro novo REC_2, do grupo 1. O segundo contato, ou o fim da contagem, segue para o
    fim original (acertou ou foi defendido);
  - defendido: a altura do quique depende da forca (BLOCKED);
  - depois do contato, 236 + chute vale como o Res Arcana, se houver uma barra.
O Drill Purrus do ar (id 1) e o resto dela nao mudam.

Nada do disco e guardado: o cabecalho tem posicoes, CRCs, palavras novas e as palavras de instrucao que servem de guarda.

  python tools/pullum_patch_recipe.py header [saida.h]    grava extra_mods/character_patches/pullum_patch_recipe.h
  python tools/pullum_patch_recipe.py check               confere guardas, area livre e o cabecalho gravado
"""
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view")]
import evil_sakura_recipe as ES  # noqa: E402  (montador MIPS)
import formats as F  # noqa: E402

HEADER = TOOLS_DIR.parent / "extra_mods" / "character_patches" / "pullum_patch_recipe.h"
FIGHTER_ID = 0x04
OVL_FILES = ("OVL/PL04_1.OVL", "OVL2/PL04_2.OVL")
PAC_FILE = "PL/P04.PAC"
OVL_BASE = 0x80043000
SIDE_DELTA = 0x49A00
OVL_SIZE = 0x7000

# --- ajustes do golpe -------------------------------------------------------------------------------------------
KEEP = (0, 2, 4, 6, 8, 9, 11, 13, 15)       # quadros da 0x335 que ficam
PUSH_FRAMES = (4, 6)                        # quadros dos dois empurroes (originais: 8 e 11)
SECOND_FRAMES = 8                           # quadros que o golpe espera pelo segundo contato
BLOCKED = ((0xE0, -0x28), (0x100, -0x28), (0x1A0, -0x26))    # (subida, gravidade) do quique por forca; original (0x200, -0x1F)
LEVELS = (3, 2)                             # nivel de dano de cada acerto (original: 5, num acerto so)
PUSH_BACK = 0x33                            # empurrao de cada acerto (original: 0x99)

ANIM_START, ANIM_1, ANIM_2 = 0x335, 0x336, 0x337
REC_1, REC_2 = 43, 44                       # registro de golpe do Drill do chao e o livre que recebe a copia
GROUP_2 = 0x91                              # byte 4 do registro: grupo 1, o motor aceita outro acerto (0x80121AC4)

# --- enderecos (lado 1) -----------------------------------------------------------------------------------------
BLOCK = 0x80049E80                          # cauda zerada do arquivo do overlay (0x80049E60..0x8004A000)
T_BLOCKED = 0x80043368                      # 3 x (s16 subida, s16 gravidade)
T_ANIMS = 0x80043374                        # 3 x animacao do golpe por forca
S_PHASE = 0x8004792C                        # lhu v0,0x70(s0): comeco do quadro do golpe (estado 3 do id 8); nop depois
S_ALLOW = 0x800458AC                        # jal 0x8015D718: permissao do 236 + chute no chao
F_ALLOW, F_STATE, F_SETANIM = 0x8015D718, 0x8015E12C, 0x801154EC

ASM = """
# v0 = as marcas de contato que o codigo original deve ver neste quadro.
phase:
    lhu   v0, 0x70(s0)
    lh    v1, 0x1D6(s0)
    ori   a1, zero, ANIM_2
    beq   v1, a1, second
    andi  v1, v0, 0x18
    beqz  v1, none
    nop
    addiu sp, sp, -0x18             # primeiro contato: guarda o tipo, limpa as marcas e continua perfurando
    sw    ra, 0x10(sp)
    sh    v1, 0xA(s0)
    andi  v0, v0, 0xFFE7
    sh    v0, 0x70(s0)
    jal   F_SETANIM
    move  a0, s0
    ori   v0, zero, SECOND
    sh    v0, 8(s0)
    lw    ra, 0x10(sp)
    nop
    addiu sp, sp, 0x18
none:
    jr    ra
    move  v0, zero
second:
    bnez  v1, back                  # segundo contato: o original decide
    lhu   a1, 8(s0)
    ori   a0, zero, 1
    bne   a1, a0, back
    move  v0, zero
    lhu   v0, 0xA(s0)               # sem segundo contato: termina como o primeiro
back:
    jr    ra
    nop
# 236 + chute no chao. Recusado durante o Drill que encostou: comeca o Res Arcana e devolve 0 (nada mais a fazer).
allow:
    addiu sp, sp, -0x18
    sw    ra, 0x10(sp)
    jal   F_ALLOW
    ori   a2, zero, 8
    bnez  v0, done
    lbu   v1, 0x1512(s0)
    ori   v0, zero, 0x13
    bne   v1, v0, no
    lbu   v1, 0x1517(s0)
    ori   v0, zero, 8
    bne   v1, v0, no
    lbu   v1, 0x1515(s0)
    nop
    sltiu v1, v1, 0x32
    bnez  v1, no
    move  a0, s0
    ori   a1, zero, 0xF
    jal   F_ALLOW
    ori   a2, zero, 7
    beqz  v0, no
    move  a0, s0
    jal   F_STATE
    ori   a1, zero, 0x13
    ori   v0, zero, 7
    sb    v0, 0x1517(s0)
no:
    move  v0, zero
done:
    lw    ra, 0x10(sp)
    nop
    jr    ra
    addiu sp, sp, 0x18
"""


class RecipeError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise RecipeError(message)


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def crc(d):
    return zlib.crc32(d) & 0xFFFFFFFF


def load_files():
    import bloco_b_collector as BC
    iso = BC.build_iso()
    return {"ovl": [iso.read_file(p) for p in OVL_FILES], "pac": iso.read_file(PAC_FILE)}


def ori(rt, imm):
    return ES.ori(ES.REGS[rt], 0, imm)


def side_words(side):
    """(bloco, rotulos, [(endereco, palavra nova)]) de um lado."""
    d = SIDE_DELTA * side
    syms = {"F_ALLOW": F_ALLOW, "F_STATE": F_STATE, "F_SETANIM": F_SETANIM, "ANIM_2": ANIM_2, "SECOND": SECOND_FRAMES + 1}
    block, labels = ES.asm(ASM, BLOCK + d, syms)
    patches = [(T_BLOCKED + 4 * k, (g & 0xFFFF) << 16 | vy & 0xFFFF) for k, (vy, g) in enumerate(BLOCKED)]
    patches += [(T_ANIMS + 4 * k, ANIM_1) for k in (1, 2)]
    patches += [(0x80047800, ori("v0", PUSH_FRAMES[0])), (0x80047808, ori("v0", PUSH_FRAMES[1])),
                (0x8004781C, ori("v0", PUSH_FRAMES[1]))]
    patches = [(a + d, w) for a, w in patches]
    patches += [(S_PHASE + d, ES.j_word(labels["phase"], link=True)), (S_ALLOW + d, ES.j_word(labels["allow"], link=True))]
    return block, labels, patches


def pac_layout(pac):
    """Posicoes no PAC do que a receita toca."""
    so = F.sections(pac)
    bank = so[0]
    anim = bank + u32(pac, bank + 4 * (ANIM_START - 0x300))
    count = struct.unpack_from("<H", pac, anim)[0] + 1
    poses = [bank + u32(pac, anim + 12 + 8 * k) for k in range(count)]
    entry = so[7] + u32(pac, so[7] + 4 * ANIM_2)
    return {"bank": bank, "anim": anim, "count": count, "poses": poses, "recs": so[6] + 0xA0 + 32 * REC_1, "entry": entry}


def pac_regions(at):
    """[(posicao, bytes)] guardados por CRC."""
    lo, hi = min(at["poses"]), max(at["poses"]) + 79
    return [(at["anim"], 8 * (at["count"] + 2)), (lo, hi - lo), (at["recs"], 64), (at["entry"], 16)]


def apply_pac(pac):
    """O PAC com o patch (a mesma conta do plugin em C)."""
    at, out = pac_layout(pac), bytearray(pac)
    anim, n = at["anim"], len(KEEP)
    for a, b in zip(KEEP, KEEP[1:]):         # os deslocamentos do quadril sao somados: o quadro que fica leva os pulados
        for axis in range(3):
            total = sum(struct.unpack_from("b", pac, at["poses"][k] + axis)[0] for k in range(a + 1, b + 1))
            struct.pack_into("b", out, at["poses"][b] + axis, max(-128, min(127, total)))
    for k, src in enumerate(KEEP + (at["count"],)):
        out[anim + 8 + 8 * k:anim + 16 + 8 * k] = pac[anim + 8 + 8 * src:anim + 16 + 8 * src]
    struct.pack_into("<H", out, anim, n - 1)
    r1 = at["recs"]
    out[r1 + 1], out[r1 + 3] = LEVELS[0], PUSH_BACK
    out[r1 + 32:r1 + 64] = out[r1:r1 + 32]
    out[r1 + 33], out[r1 + 36] = LEVELS[1], GROUP_2
    out[at["entry"]] = REC_2
    return bytes(out)


def check_sources(files):
    import ex2_hits as H  # model_view2
    pac, at = files["pac"], pac_layout(files["pac"])
    so = F.sections(pac)
    need(at["count"] == 16 and KEEP[0] == 0 and KEEP[-1] == 15 and list(KEEP) == sorted(set(KEEP)), "quadros da partida")
    need(u32(pac, at["anim"] + 12 + 8 * at["count"]) == 0x08000000, "terminador da partida")
    need([b - a for a, b in zip(at["poses"], at["poses"][1:])] == [82] + [79] * 14, "poses da partida fora do lugar")
    others = {a["id"] for a in F.decode_anims(pac)} - {ANIM_START}
    for i in others:
        rec = at["bank"] + u32(pac, at["bank"] + 4 * (i - 0x300))
        for k in range(struct.unpack_from("<H", pac, rec)[0] + 1):
            need(at["bank"] + u32(pac, rec + 12 + 8 * k) not in at["poses"], f"pose da partida usada pela 0x{i:X}")

    def frames(i):
        rec = at["bank"] + u32(pac, at["bank"] + 4 * (i - 0x300))
        return [pac[rec + 8 + 8 * k:rec + 16 + 8 * k] for k in range(struct.unpack_from("<H", pac, rec)[0] + 1)]
    need(frames(ANIM_1) == frames(ANIM_2) == frames(0x338), "as tres animacoes do golpe nao sao iguais")
    table, sec6 = H.entry_table(pac[so[7]:so[8]]), pac[so[6]:so[7]]
    need(table[ANIM_1] == table[ANIM_2] and table[ANIM_2][0] == REC_1, "entrada de caixas do golpe")
    used = set().union(*(H.used_indices(e)[0] for e in table.values()))
    need(REC_2 not in used and sec6[0xA0 + 32 * REC_2:][:32] == H.filler_record(sec6), "o registro novo nao esta livre")
    offsets = [u32(pac, so[7] + 4 * i) for i in range(1024)]
    need(offsets.count(offsets[ANIM_2]) == 1, "entrada de caixas dividida com outra animacao")


def build(files):
    sys.path.insert(0, str(TOOLS_DIR / "model_view2"))
    check_sources(files)
    sides = []
    for side in (0, 1):
        ovl, base = files["ovl"][side], OVL_BASE + SIDE_DELTA * side
        need(len(ovl) == OVL_SIZE, "tamanho do overlay")
        block, labels, patches = side_words(side)
        lo = labels["phase"] - base
        need(lo % 16 == 0 and lo + 4 * len(block) <= OVL_SIZE and not any(ovl[lo:]), "a area livre do overlay nao esta zerada")
        rows = [(a, w, u32(ovl, a - base)) for a, w in patches]
        need(rows[-2][2] == 0x96020070 and u32(ovl, S_PHASE + 4 - OVL_BASE) == 0, "comeco do quadro do golpe")
        need(rows[-1][2] == ES.j_word(F_ALLOW, link=True), "permissao do 236 + chute")
        need([r[2] for r in rows[:3]] == [0xFFE10200] * 3 and [r[2] for r in rows[3:5]] == [0x337, 0x338], "tabelas do golpe")
        need([r[2] for r in rows[5:8]] == [ori("v0", 8), ori("v0", 11), ori("v0", 11)], "empurroes da partida")
        sides.append((block, labels, rows))
    pac = files["pac"]
    return sides, pac_layout(pac), pac_regions(pac_layout(pac)), apply_pac(pac)


def emit_header(files):
    sides, at, regions, new = build(files)
    pac = files["pac"]
    out = ["/* Gerado por tools/pullum_patch_recipe.py: nao edite. So posicoes, CRCs e palavras; nenhum dado do disco. */",
           "#pragma once", "", "#include <stdint.h>", "",
           f"#define PUL_BLOCK_WORDS {len(sides[0][0])}u", f"#define PUL_PATCHES {len(sides[0][2])}u",
           f"#define PUL_KEEP {len(KEEP)}u", f"#define PUL_FRAMES {at['count']}u",
           f"#define PUL_BANK 0x{at['bank']:X}u", f"#define PUL_ANIM 0x{at['anim']:X}u", f"#define PUL_RECORDS 0x{at['recs']:X}u",
           f"#define PUL_ENTRY 0x{at['entry']:X}u", f"#define PUL_LEVEL_1 {LEVELS[0]}u", f"#define PUL_LEVEL_2 {LEVELS[1]}u",
           f"#define PUL_PUSH_BACK 0x{PUSH_BACK:X}u", f"#define PUL_GROUP_2 0x{GROUP_2:X}u", f"#define PUL_REC_2 {REC_2}u", "",
           "static const uint8_t pul_keep[PUL_KEEP] = {" + ", ".join(map(str, KEEP)) + "};",
           "/* posicao no PAC, bytes, CRC original, CRC com o patch */",
           f"static const uint32_t pul_regions[{len(regions)}][4] = {{"]
    out += [f"    {{0x{o:X}u, {n}u, 0x{crc(pac[o:o + n]):08X}u, 0x{crc(new[o:o + n]):08X}u}}," for o, n in regions] + ["};"]
    for side, (block, labels, rows) in enumerate(sides):
        n = side + 1
        out += [f"#define PUL_BLOCK_SIDE{n} 0x{labels['phase']:08X}u", f"static const uint32_t pul_block_side{n}[PUL_BLOCK_WORDS] = {{"]
        out += ["    " + " ".join(f"0x{w:08X}u," for w in block[k:k + 8]) for k in range(0, len(block), 8)] + ["};"]
        out += ["/* endereco, palavra nova, palavra original */", f"static const uint32_t pul_patches_side{n}[PUL_PATCHES][3] = {{"]
        out += [f"    {{0x{a:08X}u, 0x{w:08X}u, 0x{old:08X}u}}," for a, w, old in rows] + ["};"]
    return "\n".join(out) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("header", "check"):
        print(__doc__)
        return 2
    text = emit_header(load_files())
    if argv[0] == "header":
        path = Path(argv[1]) if len(argv) > 1 else HEADER
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"gravado: {path}")
        return 0
    need(HEADER.read_text(encoding="utf-8") == text, "o cabecalho gravado esta velho: rode header")
    print("pullum_patch_recipe check: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
