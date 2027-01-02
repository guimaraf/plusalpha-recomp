"""Panos/cabelo desenhados por codigo no EX2 Plus, na posicao de repouso (somente leitura do disco).

cloth_meshes(lib, char_id) -> {nome: [(paleta, [(u, v), ...], [(osso, x, y, z), ...])]}

Cada peca usa os UV/paleta do MOLDE de pacote da GPU guardado na secao 4 do PAC (partes de 4 bytes), e a ordem de
vertices da tabela de conectividade do overlay do lutador (OVL/PLxx_1.OVL, carregado em 0x8002C000). As posicoes
vem das rotinas do overlay (aneis de pontos presos aos ossos); os pontos derivados por interpolacao sao postos no
osso do lado dominante, com a coordenada de repouso (rotacoes dos ossos = identidade).

Hokuto (id 01), parte 26 (calca, 30 quadrilateros): overlay 0x80034000 (inicializacao dos aneis),
  0x800345AC (transforma os aneis pelos ossos 14/17/13/16/12, funde a virilha e interpola), 0x80034398
  (interpolacao 85%), tabela de conectividade 0x8002D978, aneis do quadril 0x8002D900/0x8002D930 (osso 12).
Vega (id 11), parte 25, pacotes 0..11 (12 quadrilateros): overlay 0x80036944 (desenho), tabela 0x8002DBF0,
  aneis 0x8002DA64 (preso ao osso 3, a cabeca; coincide com a borda do buraco da nuca) e 0x8002DC54 (+apice) no
  referencial da corrente do cabelo. Pacotes 12..15 (fitas do rabo) sao billboards no espaco da tela: nao incluidos.
"""
import math
import struct

import ex2_formats as X
import formats as F

OVL_BASE = 0x8002C000


# ------------------------------------------------------------------ molde (secao 4 do PAC)

def mold(pac, part):
    """Pacotes do molde da parte (4 bytes na secao 4): [(cmd, [(u, v, clut, tpage)])] na ordem do molde."""
    offs = X.split_sections(pac)
    sec = pac[offs[4][0]:offs[4][1]]
    uv_base = F.u32(sec, 0)
    first = F.u32(sec, 8)
    n = (first - 8) // 4
    table = list(struct.unpack_from("<%dI" % n, sec, 8)) + [uv_base]
    p = sec[table[part]:table[part + 1]]
    if len(p) != 4:
        raise X.FormatError(f"parte {part} nao e molde (len {len(p)})")
    uvo = F.u32(p, 0)
    end = F.u32(sec[table[part + 1]:], 0) if part + 1 < n else len(sec) - uv_base
    blob = sec[uv_base + uvo:uv_base + end]
    out, o = [], 0
    while o + 4 <= len(blob):
        tag = struct.unpack_from("<I", blob, o)[0]
        nw = tag >> 24
        if nw == 0 or o + 4 + 4 * nw > len(blob):
            break
        w = struct.unpack_from("<%dI" % nw, blob, o + 4)
        cmd = w[0] >> 24
        nv, step = 4 if cmd & 8 else 3, 3 if cmd & 0x10 else 2              # com uma cor por canto, mais uma palavra
        verts = [(w[2 + step * k] & 255, w[2 + step * k] >> 8 & 255, w[2 + step * k] >> 16 & 0xFFFF, 0) for k in range(nv)]
        out.append((cmd, [(u, v, c) for u, v, c, _ in verts]))
        o += 4 + 4 * nw
    return out


def _pal(clut):
    return clut & 0x3F


# ------------------------------------------------------------------ esqueleto em repouso

def rest_origins(exe, char_id):
    """Origem de cada osso no referencial do osso 0, com todas as rotacoes = identidade (deslocamentos x15/128)."""
    bones = X.decode_skeleton(exe, char_id)
    org = []
    for b in bones:
        p = b["parent"]
        base = org[p] if p >= 0 else (0, 0, 0)
        org.append(tuple(base[i] + b["offset"][i] for i in range(3)))
    return org


def _trig(a):
    """seno/cosseno da PSX (4096 = volta) como inteiros 1.12."""
    r = 2 * math.pi * a / 4096
    return round(4096 * math.cos(r)), round(4096 * math.sin(r))


def _tdiv(a, b=4096):
    return int(a / b)                       # divisao truncando para zero, como `addiu 0xFFF; sra 12`


def _ring_angles():
    """Angulo de cada um dos 6 pontos dos aneis (0x80034000): -(i+1)*4096/6 com a conta do `mult 0x2AAAAAAB`."""
    out = []
    for i in range(6):
        v1 = -((i + 1) << 12)
        hi = (v1 * 0x2AAAAAAB) >> 32
        out.append(hi - (-1 if v1 < 0 else 0))
    return out


# ------------------------------------------------------------------ Hokuto: calca (parte 26)

def _hokuto_pants(lib, char_id):
    exe = lib.read("SLUS_011.05")
    ovl = lib.read("OVL/PL%02X_1.OVL" % char_id)
    org = rest_origins(exe, char_id)

    def tab(addr, n):
        o = addr - OVL_BASE
        return [struct.unpack_from("<3h", ovl, o + 8 * k) for k in range(n)]

    ang = _ring_angles()
    cs = [_trig(a) for a in ang]            # (cos, sin) 1.12
    knee = [(90 + _tdiv(30 * c), _tdiv(45 * c) - 10, _tdiv(50 * s)) for c, s in cs]      # 0x80034000, linha +0x30
    ankle = [(150, _tdiv(65 * c) - 10, _tdiv(75 * s)) for c, s in cs]                      # linha +0x90
    hip_r, hip_l = tab(0x8002D900, 6), tab(0x8002D930, 6)

    # pontos do arranjo de rascunho (indice = deslocamento / 8): (osso, coordenada local)
    P = {}
    for i in range(6):
        P[0 + i] = (14, ankle[i])
        P[6 + i] = (17, ankle[i])
        P[12 + i] = (13, knee[i])
        P[20 + i] = (16, knee[i])
        P[28 + i] = (12, hip_r[i])
        P[34 + i] = (12, hip_l[i])

    def world(k):
        b, l = P[k]
        return [org[b][j] + l[j] for j in range(3)]

    W = {k: world(k) for k in P}
    # 0x800346AC: o ponto 12 e o 23 viram a media (virilha); todos os 3 eixos
    mid = [_tdiv(W[12][j] + W[23][j], 2) for j in range(3)]
    W[12], W[23] = list(mid), list(mid)

    def lerp(A, B, C, dst_b, dst_a):
        """0x80034398: W[dst_a] = A + 85% (B - A); W[B] = C + 85% (B - C), truncando para zero (/100)."""
        a, b, c = W[A], W[B], W[C]
        W[dst_a] = [a[j] + _tdiv(85 * (b[j] - a[j]), 100) for j in range(3)]
        W[dst_b] = [c[j] + _tdiv(85 * (b[j] - c[j]), 100) for j in range(3)]

    lerp(16, 4, 32, 16, 18)
    lerp(17, 5, 33, 17, 19)
    lerp(24, 10, 38, 24, 26)
    lerp(25, 11, 39, 25, 27)

    bone_of = {k: P[k][0] for k in P}
    for k, b in ((18, 13), (19, 13), (26, 16), (27, 16)):
        bone_of[k] = b                       # 85% do caminho em direcao ao anel do joelho: osso da coxa

    def vert(k):
        b = bone_of[k]
        return (b, *[W[k][j] - org[b][j] for j in range(3)])

    # conectividade (0x8002D978): 30 quadrilateros, 4 indices (deslocamento/8)
    o = 0x8002D978 - OVL_BASE
    n, code = struct.unpack_from("<HH", ovl, o)
    assert code == 0x2C
    rows = [[v // 8 for v in struct.unpack_from("<4H", ovl, o + 4 + 8 * r)] for r in range(n)]
    pk = mold(lib.read(X.pac_path(char_id)), 26)
    if len(pk) != n:
        raise X.FormatError("molde e tabela com tamanhos diferentes")
    polys = []
    for (cmd, uvs), row in zip(pk, rows):
        polys.append((_pal(uvs[0][2]), [(u, v) for u, v, _ in uvs], [vert(k) for k in row]))
    return polys


# ------------------------------------------------------------------ Vega: nuca (parte 25, pacotes 0..11)

def _vega_nape(lib, char_id):
    ovl = lib.read("OVL/PL%02X_1.OVL" % char_id)

    def tab(addr, n):
        o = addr - OVL_BASE
        return [struct.unpack_from("<3h", ovl, o + 8 * k) for k in range(n)]

    ring_a = tab(0x8002DA64, 6)             # osso 3 (cabeca), exato
    ring_b = tab(0x8002DC54, 7)             # 6 pontos + apice, no referencial da corrente (aqui: = cabeca)
    pts = [(3, *p) for p in ring_a + ring_b]
    o = 0x8002DBF0 - OVL_BASE
    n, code = struct.unpack_from("<HH", ovl, o)
    assert code == 0x2C and n == 12
    rows = [[v // 8 for v in struct.unpack_from("<4H", ovl, o + 4 + 8 * r)] for r in range(n)]
    pk = mold(lib.read(X.pac_path(char_id)), 25)
    polys = []
    for (cmd, uvs), row in zip(pk[:12], rows):
        polys.append((_pal(uvs[0][2]), [(u, v) for u, v, _ in uvs], [pts[k] for k in row]))
    return polys


def cloth_meshes(lib, char_id):
    if char_id == 0x01:
        return {"calca": _hokuto_pants(lib, char_id)}
    if char_id == 0x11:
        return {"nuca": _vega_nape(lib, char_id)}
    return {}


def as_skin(polys, origins):
    """Poligonos de cloth_meshes no formato da pele das juntas: (paleta, uvs, [(osso, x, y, z, nx, ny, nz)]).

    A normal e a da face (4096 = 1), calculada com os vertices em repouso, cada um somado a origem do osso dele
    (`origins`, de rest_origins), e aponta para fora: na ordem dos vertices do jogo, e o contrario do produto vetorial."""
    out = []
    for pal, uvs, verts in polys:
        a, b, c = ([p + o for p, o in zip(v[1:], origins[v[0]])] for v in verts[:3])
        u = [b[i] - a[i] for i in range(3)]
        w = [c[i] - a[i] for i in range(3)]
        n = [u[2] * w[1] - u[1] * w[2], u[0] * w[2] - u[2] * w[0], u[1] * w[0] - u[0] * w[1]]
        size = math.sqrt(sum(x * x for x in n)) or 1.0
        n = [round(4096 * x / size) for x in n]
        out.append((pal, [tuple(t) for t in uvs], [(v[0], *v[1:], *n) for v in verts]))
    return out
