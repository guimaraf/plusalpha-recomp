"""Decodificador dos modelos, esqueletos, poses e texturas de SFEX Plus Alpha (USA, SLUS-00548).

Somente leitura, sem dependencias. O formato esta descrito em docs/MODEL_VIEW.md; os enderecos do
executavel citados aqui sao os das rotinas do jogo que leem cada estrutura.
"""
import math
import struct

EXE_LOAD = 0x80101000
EXE_HEADER = 0x800
SKELETONS = 0x801B4230          # 12 bytes por lutador: deslocamentos, filhos, quantidade de ossos
SKIRT_DIVISORS = 0x801B4438
BONE_PARTS = 0x801B4368         # osso -> parte da malha (0xFF = sem malha)
MAX_BONES = 0x17
ANIM_BONES = 19                 # ossos gravados em cada pose; os demais sao fisica (cabelo, fitas)
HAND_BONES = (7, 11)            # ossos com troca de malha (nibble alto, nibble baixo)
HAND_BASE = (4, 9)              # valores 1..3 somam esta base; de 4 em diante o valor e a parte
ANIM_END = 0x08000000
TERMS = {0x08000000: "stop", 0x08000001: "loop", 0x08000002: "jump"}
COSTUMES = (3, 9, 10)           # secoes TIM das roupas 1, 2 e 3
FX_SECTION = 4
SECTIONS = 11

# codigo GPU do poligono -> (vertices, tem textura, tem cor por vertice, normal por vertice, palavras)
PRIMS = {
    0x20: (3, False, False, False, 9), 0x24: (3, True, False, False, 11),
    0x28: (4, False, False, False, 11), 0x2C: (4, True, False, False, 13),
    0x30: (3, False, True, True, 15), 0x34: (3, True, False, True, 15),
    0x38: (4, False, True, True, 20), 0x3C: (4, True, False, True, 19),
}


class FormatError(ValueError):
    pass


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def sections(pac, base=0):
    n = u32(pac, base) // 4
    if n != SECTIONS:
        raise FormatError(f"PAC com {n} secoes (esperado {SECTIONS})")
    offs = [u32(pac, base + 4 * i) for i in range(n)] + [len(pac) - base]
    if any(a >= b for a, b in zip(offs, offs[1:])):
        raise FormatError("tabela de secoes fora de ordem")
    return offs


# ------------------------------------------------------------------ malha (secao 1)

def decode_part(d, word, end):
    """Poligonos de uma parte: [(codigo, uvs, paleta, cores, vertices, normais)]."""
    out, p = [], word
    while True:
        if p >= end:
            raise FormatError("parte sem terminador")
        count, code = struct.unpack_from("<HH", d, p * 4)
        p += 1
        if count == 0xFFFF:
            return out, p
        if code not in PRIMS:
            raise FormatError(f"poligono de codigo 0x{code:X} desconhecido")
        nv, tex, vcol, vnorm, size = PRIMS[code]
        if p + count * size > end:
            raise FormatError("poligonos passam do fim da parte")
        for _ in range(count):
            q = p * 4
            uvs, pal, cols = [], None, []
            if tex:
                clut = struct.unpack_from("<H", d, q + 2)[0]
                pal = clut & 0x3F
                uvs = [tuple(d[q + 4 + 2 * i:q + 6 + 2 * i]) for i in range(nv)]
                q += 12
            elif vcol:
                cols = [tuple(d[q + 4 * i:q + 4 * i + 3]) for i in range(nv)]
                q += 4 * nv
            else:
                cols = [tuple(d[q:q + 3])] * nv
                q += 4
            verts = [struct.unpack_from("<3h", d, q + 8 * i) for i in range(nv)]
            q += 8 * nv
            norms = [struct.unpack_from("<3h", d, q + 8 * i) for i in range(nv if vnorm else 1)]
            q += 8 * len(norms)
            if q != (p + size) * 4:
                raise FormatError("tamanho de poligono inconsistente")
            out.append((code, uvs, pal, cols, verts, norms if vnorm else norms * nv))
            p += size


def decode_parts(pac, base=0):
    offs = sections(pac, base)
    d = pac[base + offs[1]:base + offs[2]]
    total = len(d) // 4
    count = u32(d, 0)
    table = [u32(d, 4 * i) for i in range(count)] + [total]
    parts = []
    for i in range(count):
        prims, stop = decode_part(d, table[i], table[i + 1])
        if stop != table[i + 1]:
            raise FormatError(f"parte {i}: sobraram {table[i + 1] - stop} palavras")
        parts.append(prims)
    return parts


# ------------------------------------------------------------------ esqueleto (executavel)

def exe_at(exe, addr, fmt):
    return struct.unpack_from("<" + fmt, exe, addr - EXE_LOAD + EXE_HEADER)


def decode_skeleton(exe, char_id):
    """Ossos: pai, deslocamento (x15/128, como em 0x801641B8) e parte da malha (None = sem malha)."""
    offs, kids, count = exe_at(exe, SKELETONS + 12 * char_id, "III")
    count &= 0xFF
    if not ANIM_BONES <= count <= MAX_BONES:
        raise FormatError(f"lutador 0x{char_id:02X}: {count} ossos")
    parent = [-1] * count
    for b in range(count):
        row = exe_at(exe, kids + 8 * b, "8B")
        for c in row[1:1 + row[0]]:
            if c < count:          # Guile e Bison usam uma tabela feita para mais ossos
                parent[c] = b
    bones = []
    for b in range(count):
        part = exe_at(exe, BONE_PARTS + b, "B")[0]
        bones.append({"parent": parent[b], "part": None if part == 0xFF else part,
                      "offset": [v * 15 >> 7 for v in exe_at(exe, offs + 6 * b, "3h")]})
    if [b for b in range(count) if parent[b] < 0] != [0] or any(p >= b for b, p in enumerate(parent)):
        raise FormatError("hierarquia de ossos inesperada")
    return bones


# ------------------------------------------------------------------ panos desenhados por codigo (executavel)

def ring(bone, count, point):
    return [[bone, *point(math.cos(a), math.sin(a))] for a in (2 * math.pi * i / count for i in range(count))]


def decode_cloth(exe, char_id):
    """Saia da Sakura e calca da Hokuto, que nao estao no PAC: o jogo as monta com fisica propria.

    Aqui ficam na posicao de repouso. Cada faixa liga dois aneis de pontos [osso, x, y, z]."""
    if char_id == 0x19:                            # 0x80166170 e 0x80165DAC
        div = exe_at(exe, SKIRT_DIVISORS, "16h")
        rings = [ring(12, 8, lambda c, s: (0, 28 * c, 34 * s))]
        for n, (base, swing) in enumerate(((40, -5), (80, 5))):
            low = []
            for i, (bone, *top) in enumerate(rings[-1]):
                c, s = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
                v = (40, 4096 * c / div[n * 8 + i], 4096 * s / div[n * 8 + i])
                k = (base + swing * c) / math.hypot(*v)
                low.append([bone] + [a + b * k for a, b in zip(top, v)])
            rings.append(low)
        return {"pal": 1, "uv": [128, 0, 143, 15], "push": True, "strips": [rings[:2], rings[1:]], "name": "saia"}
    if char_id in (0x01, 0x13):                    # 0x80165558 e 0x80165130
        strips = []
        for thigh, shin in ((13, 14), (16, 17)):
            hip = ring(thigh, 6, lambda c, s: (-20, 38 * c - 8, 28 * s))
            knee = ring(thigh, 6, lambda c, s: (90 + 30 * c, 45 * c - 10, 50 * s))
            strips += [[hip, knee], [knee, ring(shin, 6, lambda c, s: (150, 65 * c - 10, 75 * s))]]
        return {"pal": 3, "uv": [0, 224, 63, 239], "push": False, "strips": strips, "name": "calça"}
    return None


# ------------------------------------------------------------------ animacoes (secao 0, banco 3)

def decode_angles(d, o):
    """19 ossos de 4 bytes: 3 + 3 + 2 bits altos no primeiro byte (0x80115E14)."""
    out = []
    for i in range(ANIM_BONES):
        h, a, b, c = d[o + 4 * i:o + 4 * i + 4]
        out += [((h >> 5) << 8 | a) << 1, ((h >> 2 & 7) << 8 | b) << 1, ((h & 3) << 8 | c) << 2]
    return out


def decode_anim(d, bank, offset):
    rec = bank + offset
    frames, flags = struct.unpack_from("<HxxI", d, rec)
    move, interp, shift = bool(flags & 1), bool(flags & 2), flags >> 2 & 3
    out, p = [], rec + 8
    while True:
        dur, hands, _x, ptr = struct.unpack_from("<HBBI", d, p)
        if ptr in TERMS:
            break
        pose = bank + (ptr if ptr < 0x80000000 else ptr - 0x100000000)
        if pose < 0 or pose + 82 > len(d) + 3:
            raise FormatError("pose fora do arquivo")
        fmt = ">3h" if not out else ">3b"
        size = struct.calcsize(fmt)
        root = list(struct.unpack_from(fmt, d, pose)) if move else [0, 0, 0]
        pose += size if move else 0
        pos = list(struct.unpack_from(fmt, d, pose))
        out.append({"t": dur if interp else 1, "h": [hands >> 4, hands & 15], "root": root, "pos": pos,
                    "rot": decode_angles(d, pose + size)})
        p += 8
        if len(out) > 1024:
            raise FormatError("animacao sem terminador")
    if len(out) != frames + 1 and len(out) != frames:
        raise FormatError(f"animacao com {len(out)} quadros (cabecalho diz {frames})")
    end = TERMS[ptr]
    return {"interp": interp, "shift": shift, "move": move, "end": end,
            "target": u32(d, p + 12) if end == "jump" else None, "frames": out}


def decode_anims(pac, base=0):
    """Banco 3, o do lutador (ids 0x300 em diante)."""
    return decode_bank(pac, base + sections(pac, base)[0], 0x300)


def decode_common(stage):
    """Bancos 0 a 2, comuns a todos: secoes 2 a 4 do PAC de cenario, iguais em todos (0x80115450)."""
    return [a for b in range(3) for a in decode_bank(stage, u32(stage, 4 * (2 + b)), b << 8)]


def decode_bank(pac, bank, first):
    """Entradas repetidas do indice viram `same` (id da primeira)."""
    seen, out, i = {}, [], 0
    while True:
        off = u32(pac, bank + 4 * i)
        if off == ANIM_END:
            return out
        if off in seen:
            out.append({"id": first + i, "same": seen[off]})
        else:
            seen[off] = first + i
            # o mod da Evil Sakura guarda registros antes do PAC: o deslocamento e negativo
            anim = decode_anim(pac, bank, off if off < 0x80000000 else off - 0x100000000)
            out.append({"id": first + i, "same": None, **anim})
        i += 1
        if i > 0xFF:
            raise FormatError("indice de animacoes sem sentinela")


# ------------------------------------------------------------------ texturas (TIM 4 bpp)

def tim_layout(pac, sec, base=0):
    """(offset das paletas, quantidade de paletas, offset dos pixels, largura, altura)."""
    off = base + u32(pac, base + 4 * sec)
    if u32(pac, off) != 0x10 or u32(pac, off + 4) != 8:
        raise FormatError(f"secao {sec} nao e TIM de 4 bits com paleta")
    cw, ch = struct.unpack_from("<HH", pac, off + 16)
    img = off + 8 + u32(pac, off + 8)
    w, h = struct.unpack_from("<HH", pac, img + 8)
    return off + 20, cw * ch // 16, img + 12, w * 4, h


def decode_texture(pac, sec, base=0):
    clut, pals, pix, w, h = tim_layout(pac, sec, base)
    texels = bytearray()
    for b in pac[pix:pix + w * h // 2]:
        texels += bytes((b & 15, b >> 4))
    if len(texels) != w * h:
        raise FormatError(f"secao {sec}: pagina incompleta")
    return {"width": w, "height": h, "texels": bytes(texels),
            "palettes": list(struct.unpack_from(f"<{pals * 16}H", pac, clut))}


def patch_palettes(pac, edits):
    """Copia do PAC com as cores de `edits` = {secao: {indice absoluto: cor BGR555}}."""
    out = bytearray(pac)
    for sec, colors in edits.items():
        clut, pals, *_ = tim_layout(pac, sec)
        for idx, color in colors.items():
            if not (0 <= idx < pals * 16 and 0 <= color <= 0xFFFF):
                raise FormatError(f"cor invalida: secao {sec}, indice {idx}")
            struct.pack_into("<H", out, clut + 2 * idx, color)
    return bytes(out)
