"""Pecas que o overlay do lutador do EX2 monta por codigo, desenhadas como pele (cada vertice num osso).

Hayate (EX2 1E): saia de 4 abas na cintura (8 quadrilateros, 0x80032470) e rabo de cavalo (12, 0x8003390C e 0x80034310).
UV e paleta vem dos moldes de pacote da parte 24 do PAC; pontos e ligacoes, das tabelas do OVL/PL1E_1.OVL.

- Saia: a borda de cima fica na pelve (osso 12) e a barra segue a coxa do mesmo lado (ossos 13 e 16). No EX2 so os lados
  sao empurrados pelas coxas e o resto balanca; assim a saia fica fechada sem fisica.
- Rabo: o primeiro anel fica na cabeca (osso 3); os dois seguintes ficam em dois elos proprios, os "ossos" virtuais 24 e
  25 (VIRTUAL), que nao existem no esqueleto do jogo. TAIL_REST e a posicao de repouso deles no espaco da cabeca (o
  equilibrio da corrente do EX2 na postura). O Model View 2 os deixa parados nessa posicao (viewer_pieces).

A versao em C (hayate_cloth) e conferida contra esta em test_ex2_pair_parity.
"""
import math
import struct

import ex2_cloth as EC
import ex2_formats as X

OVL_BASE = 0x8002C000
HAYATE = 0x1E
PART = 24                                          # moldes: 0..7 saia, 8..19 rabo
HEAD, PELVIS, THIGHS = 3, 12, (13, 16)             # coxas: a do lado z > 0 e a do lado z < 0
HINGES = 0x8002D874                                # 4 dobradicas da saia
SKIRT = ((0x8002D894, 4), (0x8002D8B4, 8), (0x8002D8F4, 4), (0x8002D914, 8))
SKIRT_QUADS = (0x8002D618, 8)
HEM_X = 60                                         # a borda de cima tem x = 23 e a barra x = 103
TAIL_RINGS = (0x8002D65C, 0x8002D954, 0x8002D984)  # 6 pontos cada
TAIL_QUADS = (0x8002D810, 12)
TAIL_LINKS = (24, 25)
# elo -> (angulos x, y, z; posicao), no espaco do osso da cabeca
TAIL_REST = ((467, 4, -636, -47, -21, -7), (166, 29, -562, -56, -32, 47))


def _points(ovl, addr, n):
    return [struct.unpack_from("<3h", ovl, addr - OVL_BASE + 8 * k) for k in range(n)]


def _quads(ovl, addr, count):
    n, code = struct.unpack_from("<HH", ovl, addr - OVL_BASE)
    if (n, code) != (count, 0x2C):
        raise X.FormatError(f"ligacao em 0x{addr:08X}: ({n}, 0x{code:X})")
    return [[v // 8 for v in struct.unpack_from("<4H", ovl, addr - OVL_BASE + 4 + 8 * k)] for k in range(n)]


def hayate(pac, ovl, bones):
    """[(paleta, uvs, osso dono, [(osso, x, y, z)])], 20 quadrilateros."""
    mold = EC.mold(pac, PART)
    if len(mold) != 20:
        raise X.FormatError(f"molde com {len(mold)} pacotes")
    skirt = []
    for hinge, (addr, n) in zip(_points(ovl, HINGES, 4), SKIRT):
        for p in _points(ovl, addr, n):
            v = [a + b for a, b in zip(hinge, p)]
            bone = PELVIS
            if v[0] > HEM_X:
                bone = THIGHS[0] if v[2] > 0 else THIGHS[1]
                v = [a - b for a, b in zip(v, bones[bone]["offset"])]
            skirt.append((bone, *v))
    tail = [(b, *p) for b, addr in zip((HEAD, *TAIL_LINKS), TAIL_RINGS) for p in _points(ovl, addr, 6)]
    rows = [(PELVIS, [skirt[i] for i in q]) for q in _quads(ovl, *SKIRT_QUADS)]
    rows += [(HEAD, [tail[i] for i in q]) for q in _quads(ovl, *TAIL_QUADS)]
    return [(uv[0][2] & 0x3F, [(u, v) for u, v, _c in uv], target, verts)
            for (_cmd, uv), (target, verts) in zip(mold, rows)]


CLOTH = {HAYATE: hayate}
VIRTUAL = {HAYATE: {b: (HEAD, rest) for b, rest in zip(TAIL_LINKS, TAIL_REST)}}


def _rest_point(rest, p):
    """Ponto do elo no espaco do osso pai: Rz * Ry * Rx (4096 por volta) e a posicao do elo."""
    x, y, z = p
    (cx, sx), (cy, sy), (cz, sz) = ((math.cos(a * math.pi / 2048), math.sin(a * math.pi / 2048)) for a in rest[:3])
    y, z = cx * y - sx * z, sx * y + cx * z
    x, z = cy * x + sy * z, cy * z - sy * x
    x, y = cz * x - sz * y, sz * x + cz * y
    return [round(a + b) for a, b in zip((x, y, z), rest[3:])]


def viewer_pieces(lib, char_id, bones):
    """{nome: [(paleta, uvs, [(osso, x, y, z)])]}, como ex2_cloth.cloth_meshes: so ossos do esqueleto do jogo, com o
    rabo de cavalo inteiro preso a cabeca na posicao de repouso."""
    if char_id != HAYATE:
        return {}
    out = {"saia": [], "rabo": []}
    for pal, uvs, owner, verts in hayate(lib.read(X.pac_path(char_id)), lib.read(f"OVL/PL{char_id:02X}_1.OVL"), bones):
        fixed = [(VIRTUAL[char_id][b][0], *_rest_point(VIRTUAL[char_id][b][1], p)) if b in VIRTUAL[char_id] else (b, *p)
                 for b, *p in verts]
        out["saia" if owner == PELVIS else "rabo"].append((pal, uvs, fixed))
    return out
