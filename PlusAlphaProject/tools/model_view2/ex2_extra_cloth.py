"""Pecas que o overlay do lutador do EX2 monta por codigo, desenhadas como pele (cada vertice num osso).

Hayate (EX2 1E): saia de 4 abas na cintura (8 quadrilateros, 0x80032470) e rabo de cavalo (12, 0x8003390C e 0x80034310).
UV e paleta vem dos moldes de pacote da parte 24 do PAC; pontos e ligacoes, das tabelas do OVL/PL1E_1.OVL.

- Saia: a borda de cima fica na pelve (osso 12) e a barra segue a coxa do mesmo lado (ossos 13 e 16). No EX2 so os lados
  sao empurrados pelas coxas e o resto balanca; assim a saia fica fechada sem fisica.
- Rabo: o primeiro anel fica na cabeca (osso 3); os dois seguintes ficam em dois elos proprios, os "ossos" virtuais 24 e
  25 (VIRTUAL), que nao existem no esqueleto do jogo. TAIL_REST e a posicao de repouso deles no espaco da cabeca (o
  equilibrio da corrente do EX2 na postura). O Model View 2 os deixa parados nessa posicao (viewer_pieces).

Kairi (EX2 00): o cabelo comprido (8 quadrilateros, objeto 0x80032D50 do overlay): cinco aneis de 3 pontos, o primeiro na
cabeca e cada um dos outros na ponta de um de quatro elos de 64 unidades. O EX2 so desenha as duas faces de fora, e dos dois
lados; o alpha esconde a face que olha para tras, entao o lado das costas e fechado com mais 4, na coluna mais escura do desenho.

As pontas da faixa da cintura dele saem do mesmo objeto (0x800347B4): duas tiras de tres pedacos, paradas no quadril. O EX2 as
desenha dos dois lados; aqui cada pedaco vai duas vezes, uma para cada lado.

A versao em C (hayate_cloth e kairi_cloth) e conferida contra esta em test_ex2_pair_parity.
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


KAIRI, HAIR_PART = 0x00, 22
HAIR_RINGS = (0x8002DB9C, *(0x8002DD94 + 24 * k for k in range(4)))      # 3 pontos cada
HAIR_QUADS = (0x8002DC98, 8)
HAIR_LINKS = (24, 25, 26, 27)
# medido no EX2 com ele parado: a raiz na nuca e os elos sobre as costas
HAIR_REST = ((471, 58, -740, -26, 1, -50), (58, 74, -707, -63, -21, -2), (-32, -259, -1508, -65, -30, 61), (26, -285, -1646, -45, -14, 120))


# pontas da faixa: os 4 cortes de cada tira (dois pontos por corte), no osso 12, com os numeros de 0x800347B4: origem (10, 32, +-8),
# giros (+-64, 0, -704) e depois -128 e -64 em z, pedacos de 34, 34 e 36 por 10 de largura
BELT = (((10, 32, 13), (10, 32, 3), (39, 48, 16), (40, 48, 6), (72, 58, 20), (73, 58, 10), (107, 64, 23), (108, 65, 13)),
        ((10, 32, -3), (10, 32, -13), (40, 48, -6), (39, 48, -16), (73, 58, -10), (72, 58, -20), (108, 65, -13), (107, 64, -23)))


def _points(ovl, addr, n):
    return [struct.unpack_from("<3h", ovl, addr - OVL_BASE + 8 * k) for k in range(n)]


def _quads(ovl, addr, count, kind=0x2C):
    n, code = struct.unpack_from("<HH", ovl, addr - OVL_BASE)
    if (n, code) != (count, kind):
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


def kairi(pac, ovl, bones):
    """[(paleta, uvs, osso dono, [(osso, x, y, z)])], 12 quadrilateros: os 8 do EX2 e os 4 do lado das costas; e os
    12 das pontas da faixa."""
    mold = EC.mold(pac, HAIR_PART)
    if [cmd for cmd, _uv in mold[:14]] != [0x3C] * 8 + [0x2C] * 6:
        raise X.FormatError("molde do cabelo inesperado")
    belt, mold = mold[8:14], mold[:8]
    points = [(b, *p) for b, addr in zip((HEAD, *HAIR_LINKS), HAIR_RINGS) for p in _points(ovl, addr, 3)]
    out = [(uv[0][2] & 0x3F, [(u, v) for u, v, _c in uv], HEAD, [points[i] for i in q])
           for (_cmd, uv), q in zip(mold, _quads(ovl, *HAIR_QUADS, 0x3C))]
    pal, uvs = out[0][:2]
    dark = [(uvs[0][0] + 7 * (k & 1), uvs[k][1]) for k in range(4)]
    out += [(pal, dark, HEAD, [points[3 * ring + i] for i in (2, 1, 5, 4)]) for ring in range(4)]
    for k, (_cmd, uv) in enumerate(belt):
        cut = [(PELVIS, *p) for p in BELT[k // 3][2 * (k % 3):2 * (k % 3) + 4]]
        for order in ((0, 1, 2, 3), (1, 0, 3, 2)):
            out.append((uv[0][2] & 0x3F, [(u, v) for u, v, _c in uv], PELVIS, [cut[i] for i in order]))
    return out


CLOTH = {HAYATE: hayate, KAIRI: kairi}
# Pecas cujo desenho o conversor leva para outro canto da pagina: (canto original, lado, canto novo). O cabelo do Kairi divide os
# 16x16 texels com quatro poligonos de pele, e com a textura do dono nao daria para pintar um sem o outro. O canto novo e vazio no
# EX2: quem poe o desenho la e a textura propria (ex2_texture_recipe.py), entao sem ela o cabelo nao aparece.
MOVED = {KAIRI: ((240, 112), 16, (212, 132))}


def moved_uvs(char_id, uvs):
    if char_id not in MOVED:
        return list(uvs)
    (x0, y0), side, (x1, y1) = MOVED[char_id]
    if not all(0 <= u - x0 < side and 0 <= v - y0 < side for u, v in uvs):
        return list(uvs)
    return [(u - x0 + x1, v - y0 + y1) for u, v in uvs]


VIRTUAL = {HAYATE: {b: (HEAD, rest) for b, rest in zip(TAIL_LINKS, TAIL_REST)},
           KAIRI: {b: (HEAD, rest) for b, rest in zip(HAIR_LINKS, HAIR_REST)}}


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
    rabo de cavalo e o cabelo inteiros presos a cabeca na posicao de repouso."""
    if char_id not in CLOTH:
        return {}
    out = {"saia": [], "rabo": []} if char_id == HAYATE else {"cabelo": [], "faixa": []}
    for pal, uvs, owner, verts in CLOTH[char_id](lib.read(X.pac_path(char_id)), lib.read(f"OVL/PL{char_id:02X}_1.OVL"), bones):
        fixed = [(VIRTUAL[char_id][b][0], *_rest_point(VIRTUAL[char_id][b][1], p)) if b in VIRTUAL[char_id] else (b, *p)
                 for b, *p in verts]
        names = ("saia", "rabo") if char_id == HAYATE else ("faixa", "cabelo")
        out[names[owner != PELVIS]].append((pal, uvs, fixed))
    return out
