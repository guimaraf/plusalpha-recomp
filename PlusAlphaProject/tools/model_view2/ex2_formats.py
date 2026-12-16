"""Decodificador dos lutadores de Street Fighter EX2 Plus (USA, SLUS-01105) para o Model View 2.

Somente leitura, sem dependencias alem de formats.py (copia do Model View). Cada funcao devolve a mesma forma
das de formats.py, para o frontend nao notar a diferenca. Enderecos citados sao do EXE SLUS_011.05
(carga em 0x80130000, dados a partir de 0x800 do arquivo). Formato descrito em docs/MODEL_VIEW2.md.

  PL/PxxX.PAC   secao 3 = banco de animacoes do lutador (ids 0x300+), secao 4 = malha
  PLTEX/KAO_xx.DP   textura 4 bpp 256x256 e 3 conjuntos de paletas (roupas 1, 2 e 3)
  PL2/BAS.PAC   secoes 0 a 2 = bancos de animacoes comuns (ids 0x000, 0x100, 0x200)
"""
import struct

import formats as F

EXE_LOAD = 0x80130000
EXE_HEADER = 0x800
SKELETONS = 0x801D6CA8          # 12 bytes por lutador (ids 00..1E): deslocamentos, filhos, quantidade de ossos
BONE_PARTS = 0x801D6E3C         # osso -> parte da malha (0xFF = sem malha); no EX2 a parte e o valor + 2
PART_SHIFT = 2                  # partes 0 (pele das juntas), 1 (unidades) e 2 (vazia) vem antes das partes dos ossos
KAO_TABLE = 0x801D9548          # id -> ponteiro do nome do arquivo de textura
ROSTER = 0x801DC250             # id -> ponteiro do nome do lutador (vazio nos ids alternativos)
KAO_SETS = (0xA000, 0xA200, 0xA400)       # paletas das roupas 1, 2 e 3 dentro do KAO (16 paletas x 16 cores)
KAO_SIZE = 43520
HANDS = ((7, 6), (11, 11))      # osso da mao e base da malha: valores 1..3 -> partes 7..9 e 12..14
ORPHAN_PARENT = 12              # ossos 19+ sem pai na arvore do jogo (Skullomania e Shadow): ficam presos ao quadril
# Pecas de golpe com pai na arvore, escondidas por padrao. Vega: 20 = cabeca sem mascara (mesma caixa da cabeca),
# 21 = mascara na mao. O osso 19 dele e a garra (116 de comprimento na mao), que fica visivel.
PROP_BONES = {0x11: (20, 21)}
BONE_STRIDE = 216               # bytes por matriz de osso na tabela do jogo: as juntas citam osso * 216
ALT_IDS = (0x12, 0x13, 0x14, 0x1A, 0x1B, 0x1C)
SKIPPED_IDS = (0x1D,)           # Extra: PL2/P1DX.PAC com textura embutida, ainda nao decodificada
PRETTY = {"SKULLO": "Skullomania", "D.DARK": "D. Dark", "V.ROSSO": "V. Rosso"}


class FormatError(ValueError):
    pass


def fighter_ids():
    return [i for i in range(0x1F) if i not in SKIPPED_IDS]


def pac_path(char_id):
    return f"PL/P{char_id:02X}X.PAC"


def exe_at(exe, addr, fmt):
    return struct.unpack_from("<" + fmt, exe, addr - EXE_LOAD + EXE_HEADER)


def exe_str(exe, addr):
    o = addr - EXE_LOAD + EXE_HEADER
    return exe[o:exe.index(b"\0", o)].decode("latin1")


# ------------------------------------------------------------------ elenco e texturas (executavel)

def kao_name(exe, char_id):
    return exe_str(exe, exe_at(exe, KAO_TABLE + 4 * char_id, "I")[0])


def roster_names(exe):
    """{id: nome}. Os ids alternativos nao tem nome proprio: usam o do lutador da textura, com '(alt.)'."""
    raw = {i: exe_str(exe, exe_at(exe, ROSTER + 4 * i, "I")[0]) for i in range(0x1F)}
    names = {i: PRETTY.get(n, n.title()) for i, n in raw.items() if n}
    for i in range(0x1F):
        if i not in names:
            base = int(kao_name(exe, i).rsplit("KAO_", 1)[1].split(".")[0], 16)
            names[i] = f"{names[base]} (alt.)"
    return names


def decode_texture(kao, costume):
    """Pagina 4 bpp 256x256 (nibble baixo primeiro) e as 16 paletas da roupa 0, 1 ou 2."""
    if len(kao) != KAO_SIZE:
        raise FormatError(f"KAO com {len(kao)} bytes")
    texels = bytearray()
    for b in kao[:0x8000]:
        texels += bytes((b & 15, b >> 4))
    return {"width": 256, "height": 256, "texels": bytes(texels),
            "palettes": list(struct.unpack_from("<256H", kao, KAO_SETS[costume]))}


# ------------------------------------------------------------------ esqueleto (executavel)

def decode_skeleton(exe, char_id):
    """Ossos: pai, deslocamento (x15/128) e parte da malha (None = sem malha); parte = valor + 2."""
    offs, kids, count = exe_at(exe, SKELETONS + 12 * char_id, "III")
    count &= 0xFF
    if not F.ANIM_BONES <= count <= F.MAX_BONES:
        raise FormatError(f"lutador 0x{char_id:02X}: {count} ossos")
    parent = [-1] * count
    for b in range(count):
        row = exe_at(exe, kids + 8 * b, "8B")
        for c in row[1:1 + row[0]]:
            if c < count:
                parent[c] = b
    # Skullomania e Shadow: os ossos 19 e 20 nao constam da arvore de filhos. Sao pecas de golpe que o codigo do
    # lutador posiciona (efeitos do Skullomania, espada do Shadow): ficam presas ao quadril e escondidas (prop).
    orphan = [p < 0 and b >= F.ANIM_BONES for b, p in enumerate(parent)]
    parent = [ORPHAN_PARENT if o else p for o, p in zip(orphan, parent)]
    props = PROP_BONES.get(char_id, ())
    bones = []
    for b in range(count):
        part = exe_at(exe, BONE_PARTS + b, "B")[0]
        bones.append({"parent": parent[b], "part": None if part == 0xFF else part + PART_SHIFT,
                      "offset": [v * 15 >> 7 for v in exe_at(exe, offs + 6 * b, "3h")],
                      "prop": orphan[b] or b in props})
    if [b for b in range(count) if parent[b] < 0] != [0] or any(p >= b for b, p in enumerate(parent)):
        raise FormatError("hierarquia de ossos inesperada")
    return bones


# ------------------------------------------------------------------ malha (secao 4 do PAC)

# codigo (byte alto) -> quadrilatero?; 0x34/0x3C = textura com normal por vertice, 0x24/0x2C = textura plana
POLY = {0x3400: False, 0x3C00: True, 0x2400: False, 0x2C00: True}


def split_sections(pac):
    """[(inicio, fim)] de cada secao; 0xFFFFFFFF = secao ausente (None)."""
    n = F.u32(pac, 0) // 4
    offs = [F.u32(pac, 4 * i) for i in range(n)]
    valid = [o for o in offs if o != 0xFFFFFFFF]
    if any(a >= b for a, b in zip(valid, valid[1:] + [len(pac)])):
        raise FormatError("tabela de secoes fora de ordem")
    return [None if o == 0xFFFFFFFF else (o, min([v for v in valid if v > o] + [len(pac)])) for o in offs]


def decode_mesh(pac):
    """(partes, pele): partes como em formats.decode_parts [(codigo, uvs, paleta, cores, vertices, normais)].

    A parte 0 e a pele das juntas: blocos de dois aneis de vertices, cada anel no espaco de um osso (os ossos vem
    como deslocamento na tabela de matrizes do jogo, osso * 216). Ela fica em partes[0], sem osso proprio, e `pele`
    traz os mesmos poligonos com o osso de cada vertice: [(paleta, uvs, [(osso, x, y, z, nx, ny, nz)])]."""
    offs = split_sections(pac)
    if len(offs) < 5 or offs[4] is None:
        raise FormatError("PAC sem secao 4")
    sec = pac[offs[4][0]:offs[4][1]]
    uv_base, total = struct.unpack_from("<II", sec, 0)
    if total != len(sec):
        raise FormatError("tamanho da secao 4 nao confere")
    first = F.u32(sec, 8)
    nparts = (first - 8) // 4
    table = list(struct.unpack_from("<%dI" % nparts, sec, 8)) + [uv_base]
    uv = sec[uv_base:]
    parts, skin = [], []
    for pi in range(nparts):
        p = sec[table[pi]:table[pi + 1]]
        uvo = F.u32(p, 0)
        polys = []

        def take(idx_rows, quad, vs, bone_of=None, code=None):
            nonlocal uvo
            n = 4 if quad else 3
            for idx in idx_rows:
                if max(idx[:n]) // 12 >= len(vs) or any(i % 12 for i in idx[:n]):
                    raise FormatError(f"parte {pi}: indice fora da lista de vertices")
                u0, v0, clut, u1, v1, _tpage, u2, v2, u3, v3 = struct.unpack("<BBHBBHBBBB", uv[uvo:uvo + 12])
                uvs = [(u0, v0), (u1, v1), (u2, v2), (u3, v3)][:n]
                sel = [vs[i // 12] for i in idx[:n]]
                polys.append((code or (0x3C if quad else 0x34), uvs, clut & 0x3F, [],
                              [tuple(v[:3]) for v in sel], [tuple(v[3:]) for v in sel]))
                if bone_of:
                    skin.append((clut & 0x3F, uvs, [(bone_of(i // 12), *v) for i, v in zip(idx[:n], sel)]))
                uvo += 12

        special = len(p) >= 8 and struct.unpack_from("<H", p, 6)[0] != 0     # (n, A!=0) = pele/unidades; (nv, 0) = comum
        kind = "comum"
        if pi == 1 and special:                      # unidades (nao desenhadas)
            kind, q = "unidades", 4
            while True:
                n = struct.unpack_from("<H", p, q)[0]
                if n == 0:
                    q += 4
                    break
                if n != 9 or q + 64 > len(p):
                    raise FormatError("parte 1: unidade invalida")
                q += 64
            if q != len(p):
                raise FormatError(f"parte 1: sobraram {len(p) - q} bytes")
        elif pi == 0 and special:
            kind, q = "pele", 4
            while True:
                n, a, n2, b = struct.unpack_from("<4H", p, q)
                if n == 0:
                    q += 8
                    break
                if not (0 < n < 40 and 0 < n2 < 40) or a % BONE_STRIDE or b % BONE_STRIDE:
                    raise FormatError(f"parte 0: bloco invalido em {q}")
                q += 8
                vs = [struct.unpack_from("<6h", p, q + 12 * k) for k in range(n + n2)]
                q += 12 * (n + n2)
                cnt, code = struct.unpack_from("<HH", p, q)
                if code != 0x34:
                    raise FormatError(f"parte 0: codigo 0x{code:X}")
                q += 4
                rows = [struct.unpack_from("<4H", p, q + 8 * k) for k in range(cnt)]
                q += 8 * cnt
                take(rows, False, vs, bone_of=lambda i, n=n, a=a, b=b: a // BONE_STRIDE if i < n else b // BONE_STRIDE)
            if q != len(p):
                raise FormatError(f"parte 0: sobraram {len(p) - q} bytes")
        elif len(p) == 4 or (len(p) == 8 and struct.unpack_from("<HH", p, 4) == (0, 0xFFFF)):
            kind = "vazia"
        else:
            nv, z = struct.unpack_from("<HH", p, 4)
            if z != 0:
                raise FormatError(f"parte {pi}: cabecalho inesperado")
            q = 8 + 12 * nv
            vs = [struct.unpack_from("<6h", p, 8 + 12 * k) for k in range(nv)]     # buffer de vertices
            while True:
                cnt, code = struct.unpack_from("<HH", p, q)
                q += 4
                if code == 0xFFFF and cnt == 0:
                    break
                if code not in POLY and code < 0x2000:   # novo bloco de vertices: sobrescreve o inicio do buffer
                    vs = [struct.unpack_from("<6h", p, q + 12 * k) for k in range(cnt)] + vs[cnt:]
                    q += 12 * cnt
                    continue
                if code not in POLY:
                    raise FormatError(f"parte {pi}: codigo 0x{code:X}")
                rows = [struct.unpack_from("<4H", p, q + 8 * k) for k in range(cnt)]
                q += 8 * cnt
                take(rows, POLY[code], vs, code=code >> 8)
            if q != len(p):
                raise FormatError(f"parte {pi}: sobraram {len(p) - q} bytes")
        parts.append(polys)
        nxt = F.u32(sec[table[pi + 1]:], 0) if pi + 1 < nparts else len(uv)
        if kind == "vazia" and len(p) == 4 and uvo < nxt:
            uvo = nxt                                 # UV de pano desenhado por codigo: sobra nao e poligono
        if uvo != nxt:
            raise FormatError(f"parte {pi}: UV consumido ate {uvo}, proxima parte em {nxt}")
    return parts, skin


def decode_parts(pac):
    return decode_mesh(pac)[0]


# ------------------------------------------------------------------ animacoes

def _s8(b):
    return b - 256 if b > 127 else b


def decode_anim(d, bank, offset):
    """Registro de animacao: u16 quadros, u16, u32 opcoes (bit 0 = move, bit 1 = interpola, bits 2-3 = escala).

    Quadro de 8 bytes: u8 duracao, u8 maos, u16 mascara baixa, u32 ponteiro; no ponteiro o bit 27 e o terminador
    (0x08000000 para, +1 repete, +2 salta) e os bits 31..29 completam a mascara dos ossos 16..18. A pose traz a
    posicao e, por osso: bit 0 da mascara = 4 bytes absolutos; bit 1 = 1 byte (osso igual ao quadro anterior) ou
    2 bytes de diferenca (5 bits por eixo). O primeiro quadro e sempre absoluto."""
    rec = bank + offset
    frames, flags = struct.unpack_from("<HxxI", d, rec)
    move, interp, shift = bool(flags & 1), bool(flags & 2), flags >> 2 & 3
    out, p = [], rec + 8
    state = [0] * (3 * F.ANIM_BONES)
    while True:
        dur, hands, mlo2, mlo3, ptr = struct.unpack_from("<BBBBI", d, p)
        if ptr & 0x08000000:
            break
        pose = bank + (ptr & 0x0FFFFFFF)
        mask = mlo3 << 24 | mlo2 << 16 | (ptr >> 16)         # bit 31-i = osso i
        first = not out
        if pose < bank or pose + 6 > len(d):
            raise FormatError("pose fora do arquivo")
        q = pose
        if first:
            root = list(struct.unpack_from(">3h", d, q)) if move else [0, 0, 0]
            q += 6 if move else 0
            pos = list(struct.unpack_from(">3h", d, q))
            q += 6
        else:
            root = [_s8(x) for x in d[q:q + 3]] if move else [0, 0, 0]
            q += 3 if move else 0
            pos = [_s8(x) for x in d[q:q + 3]]
            q += 3
        for i in range(F.ANIM_BONES):
            if mask >> (31 - i) & 1 and not first:
                if d[q] & 0x80:
                    v = d[q] << 8 | d[q + 1]
                    q += 2
                    state[3 * i] = (state[3 * i] + ((v >> 10 & 31) * 2 - 32)) & 0xFFF
                    state[3 * i + 1] = (state[3 * i + 1] + ((v >> 5 & 31) * 2 - 32)) & 0xFFF
                    state[3 * i + 2] = (state[3 * i + 2] + ((v & 31) * 4 - 64)) & 0xFFF
                else:
                    q += 1
            else:
                state[3 * i:3 * i + 3] = F.decode_angles(d[q:q + 4] + bytes(76), 0)[:3]
                q += 4
        if q > len(d):
            raise FormatError("pose estoura o arquivo")
        out.append({"t": dur if interp else 1, "h": [hands >> 4, hands & 15], "root": root, "pos": pos,
                    "rot": list(state)})
        p += 8
        if len(out) > 1024:
            raise FormatError("animacao sem terminador")
    if len(out) != frames + 1 and len(out) != frames:
        raise FormatError(f"animacao com {len(out)} quadros (cabecalho diz {frames})")
    end = {0: "stop", 1: "loop", 2: "jump"}.get(ptr & 3)
    if end is None:
        raise FormatError(f"terminador desconhecido {ptr:08x}")
    return {"interp": interp, "shift": shift, "move": move, "end": end,
            "target": F.u32(d, p + 12) if end == "jump" else None, "frames": out}


def decode_bank(d, bank, first):
    """Entradas repetidas do indice viram `same` (id da primeira)."""
    seen, out, i = {}, [], 0
    while True:
        off = F.u32(d, bank + 4 * i)
        if off & 0x08000000 and off < 0x10000000:
            return out
        if off in seen:
            out.append({"id": first + i, "same": seen[off]})
        else:
            seen[off] = first + i
            out.append({"id": first + i, "same": None,
                        **decode_anim(d, bank, off if off < 0x80000000 else off - 0x100000000)})
        i += 1
        if i > 0xFF:
            raise FormatError("indice de animacoes sem sentinela")


def decode_anims(pac):
    """Banco do lutador: secao 3 do PL/PxxX.PAC (ids 0x300 em diante)."""
    sec = split_sections(pac)[3]
    if sec is None:
        raise FormatError("PAC sem secao 3")
    return decode_bank(pac, sec[0], 0x300)


def decode_common(bas):
    """Bancos 0 a 2 (ids 0x000, 0x100 e 0x200): secoes 0 a 2 de PL2/BAS.PAC."""
    return [a for b in range(3) for a in decode_bank(bas, F.u32(bas, 4 * b), b << 8)]
