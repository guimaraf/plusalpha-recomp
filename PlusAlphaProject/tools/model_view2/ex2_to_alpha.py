#!/usr/bin/env python3
"""Converte um lutador do EX2 Plus para o formato de PAC do EX Plus Alpha (referencia do plugin Extra Characters).

Primeira etapa (prova visual): malha, texturas e esqueleto do lutador do EX2 sobre o PAC do lutador do slot no alpha;
animacoes, golpes, caixas e efeitos continuam os do slot. Le os discos do proprio jogador; a saida contem dados do jogo
e so pode ir para pastas ignoradas pelo Git.

    python tools/model_view2/ex2_to_alpha.py --out <pasta fora do Git>          # Sagat (16) no slot do Ryu (0C)
    python tools/model_view2/ex2_to_alpha.py --check                             # so converte e confere

Desenho:
- Partes: a parte k do alpha (1..19) e a parte k + 2 do EX2 (a tabela osso -> parte e comum aos dois jogos, com o
  deslocamento de 2). A parte 0 do alpha (osso 1) nao tem malha no EX2 e recebe a pele das juntas do quadril.
- Pele das juntas (parte 0 do EX2): cada poligono tem vertices em dois ossos. O alpha so tem partes rigidas, entao cada
  bloco vai para um osso (o pai, ou o outro se o pai nao tem parte) e os vertices do outro osso sao levados para o
  espaco dele na pose de postura do proprio lutador.
- Ordem dos vertices e normais: no alpha todos os poligonos tem cross(v1 - v0, v2 - v0) . normal < 0. No EX2 a ordem
  ja segue essa convencao, mas as normais gravadas nao (metade aponta para dentro); elas sao recalculadas pela
  geometria (media das faces que tocam a mesma posicao, na parte).
- Codigos: poligono de normal por vertice do EX2 vira 0x34/0x3C; plano vira 0x24/0x2C com a media das normais.
- Textura: a pagina do KAO ja esta no formato da VRAM; cada roupa recebe o TIM do slot com a pagina e as 16 paletas
  daquele conjunto. Pagina 0x28 e CLUT 0x7800 | paleta, como nos lutadores do alpha.
- Textura propria (Sagat, Hayate, Blanka e Kairi): quando existe `tools/<lutador>_texture_edits.json`, `build` aplica as diferencas
  (paletas novas e indices novos na area do modelo) sobre essa TIM, em `ex2_texture.apply_to_tim`; `texture=None` desliga
  (conversao pura do EX2) e o estado fica em `info["textura"]` ("aplicada", "guarda" ou None). O plugin faz o mesmo em C.
- Arranjo do PAC: secoes usadas depois da carga (0, 1, 2, 6, 7, 8) primeiro, o esqueleto logo depois, e as texturas
  (3, 4, 5, 9, 10), que o jogo manda para a VRAM logo apos a leitura, no fim. O overlay do lado 2 e carregado depois,
  por cima do fim do PAC do lado 1. A montagem do lutador (0x80163CB0) usa a secao 3, ja enviada a VRAM, como area
  de desenho do tamanho da distancia entre as secoes 3 e 6 do slot (0x10660 no Ryu): ela tambem precisa caber antes
  do overlay do lado 2 (RESIDENT_MAX).
- Pares de triangulos vizinhos viram um quadrilatero (merge_pairs), o que a GPU desenha igual e economiza 44 bytes
  por par; sem isso a parte residente do Sagat nao deixaria espaco para a area de desenho.
"""
import argparse
import math
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]

import ex2_anims as A  # noqa: E402
import ex2_extra_cloth as EC  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_hits as H  # noqa: E402
import ex2_texture as TX  # noqa: E402
import formats as F  # noqa: E402

DISC_A = PROJECT / "disc-a" / "Street Fighter EX Plus Alpha (USA).bin"
DISC_E = PROJECT / "disc-ex2" / "Street Fighter EX2 Plus (USA).bin"
EXE_A, EXE_E = "SLUS_005.48", "SLUS_011.05"
RESIDENT_MAX = 0x8008CA00 - 0x8004E800        # do PAC do lado 1 ate o overlay do lado 2
BALL_KAO_V, BALL_KAO_PAL = 128, 0xA600          # celula (0, 128) da bola do Tiger Shot/Cannon no KAO e sua paleta
PAC_MAX = 0x4D0A4                               # maior PAC de lutador do alpha (Garuda): o fim do lado 2 cabe
TPAGE = 0x28
CLUT_BASE = 0x7800
RESIDENT = (0, 1, 2, 6, 7, 8)
TRANSIENT = (3, 4, 5, 9, 10)
STANCE = 0x300                                  # postura do lutador do EX2 (pose de referencia da pele)
STANCES = {0x1E: 0x30A, 0x10: 0x301}                         # lutadores cuja postura nao e a 0x300
PART_COUNTS = 0x801B3510                        # alpha: quantidade de partes da malha principal, por lutador
COMMON_PAIRS = {(0x1E, 0x01)}                   # pares que copiam animacoes comuns do EX2 para ids do slot
# pacotes a mais para a malha principal (as constantes 0xF180 e 0xF1C0 de 0x80163CB0 crescem isso no lado do lutador)
PACKET_EXTRA = {(0x1E, 0x01): 0x2000, (0x10, 0x08): 0x400}
COMMON_BANK = "PL2/BAS.PAC"
BALL_PAIRS = {(0x16, 0x0C)}                     # pares cuja bola do EX2 troca os quadros da secao 4 (ball_sprite_section)


class ConvertError(ValueError):
    pass


# ------------------------------------------------------------------ matrizes (como o Model View 2)

def bone_matrix(rx, ry, rz, t):
    """Rz * Ry * Rx (4096 por volta) com translacao; 3x4 por linhas."""
    k = math.pi / 2048
    sx, cx, sy, cy, sz, cz = (math.sin(rx * k), math.cos(rx * k), math.sin(ry * k), math.cos(ry * k),
                              math.sin(rz * k), math.cos(rz * k))
    return [[cy * cz, sx * sy * cz - sz * cx, sy * cx * cz + sx * sz, t[0]],
            [sz * cy, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz, t[1]],
            [-sy, sx * cy, cx * cy, t[2]]]


def mul(a, b):
    out = []
    for r in range(3):
        row = [sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)]
        out.append(row + [sum(a[r][k] * b[k][3] for k in range(3)) + a[r][3]])
    return out


def inverse(m):
    rt = [[m[c][r] for c in range(3)] for r in range(3)]                  # rotacao pura: inversa = transposta
    t = [-sum(rt[r][k] * m[k][3] for k in range(3)) for r in range(3)]
    return [rt[r] + [t[r]] for r in range(3)]


def apply(m, v, translate=True):
    return [sum(m[r][k] * v[k] for k in range(3)) + (m[r][3] if translate else 0) for r in range(3)]


def pose_matrices(bones, frame):
    out = []
    for i, b in enumerate(bones):
        r = frame["rot"][3 * i:3 * i + 3] if i < F.ANIM_BONES else [0, 0, 0]
        t = b["offset"] if i else [0, 0, 0]
        m = bone_matrix(*r, t)
        out.append(mul(out[b["parent"]], m) if i else m)
    return out


# ------------------------------------------------------------------ malha

def cross(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    return [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]


def face_normal(verts):
    """Normal para fora na convencao do alpha: cross(v1 - v0, v2 - v0) . normal < 0."""
    n = [-c for c in cross(*verts[:3])]
    if len(verts) == 4:
        n = [a - b for a, b in zip(n, cross(verts[1], verts[3], verts[2]))]
    size = math.sqrt(sum(c * c for c in n)) or 1.0
    return [c / size for c in n]


def smooth_normals(polys):
    """Normais por vertice: media das normais das faces que tocam a mesma posicao, dentro da parte."""
    acc = {}
    for _code, _uvs, _pal, verts in polys:
        fn = face_normal(verts)
        for v in verts:
            a = acc.setdefault(tuple(int(round(c)) for c in v), [0.0, 0.0, 0.0])
            for i in range(3):
                a[i] += fn[i]
    out = []
    for code, uvs, pal, verts in polys:
        fn = face_normal(verts)
        norms = []
        for v in verts:
            a = acc[tuple(int(round(c)) for c in v)]
            size = math.sqrt(sum(c * c for c in a))
            n = [c / size for c in a] if size > 1e-6 else fn
            if sum(x * y for x, y in zip(n, fn)) < 0.3:       # quina viva: fica a normal da face
                n = fn
            norms.append([c * 4096 for c in n])
        out.append((code, uvs, pal, verts, norms))
    return out


def clamp16(v):
    v = int(round(v))
    if not -0x8000 <= v <= 0x7FFF:
        raise ConvertError(f"coordenada fora de s16: {v}")
    return v


def alpha_parts(ex2_pac, bones, stance, bone_parts, count=20, cloth=(), virtual=None):
    """Lista de `count` partes do alpha (20, mais as dos ossos extras do slot): [(codigo, uvs, paleta, verts, normais)]; e estatisticas.

    A ordem dos vertices do EX2 ja segue a convencao do alpha (medido: cerca de 90% das faces apontam para fora pelo
    centro da parte, como no Ryu), mas as normais gravadas nao (metade aponta para dentro). Por isso a ordem e mantida
    e as normais sao recalculadas pela geometria."""
    parts, skin = X.decode_mesh(ex2_pac)
    raw = [[] for _ in range(count)]
    moving = [[] for _ in range(count)]               # poligono com vertice que segue outro osso (pele das juntas)
    stats = {"pele": 0, "pele_por_osso": {}}
    for k in range(1, count):
        for code, uvs, pal, _cols, verts, _norms in (parts[k + X.PART_SHIFT] if k + X.PART_SHIFT < len(parts) else []):
            raw[k].append((code, list(uvs), pal, [list(v) for v in verts]))
            moving[k].append(False)
    if bone_parts[1] != 0:
        raise ConvertError("tabela osso -> parte do alpha inesperada")
    mats = pose_matrices(bones, stance)
    for pal, uvs, verts in skin:
        used = sorted({v[0] for v in verts})
        # o pai (menor profundidade na hierarquia) recebe o bloco; ossos sem parte (clavicula) cedem para o outro
        order = sorted(used, key=lambda b: (bone_parts[b] == 0xFF, depth(bones, b)))
        target = order[0]
        if bone_parts[target] == 0xFF:
            raise ConvertError(f"pele sem osso com parte: {used}")
        to_t = inverse(mats[target])
        pv = [apply(mul(to_t, mats[b]), (x, y, z)) for b, x, y, z, *_n in verts]
        raw[bone_parts[target]].append((0x34, list(uvs), pal, pv))
        moving[bone_parts[target]].append(any(v[0] != target for v in verts))
        stats["pele"] += 1
        stats["pele_por_osso"][target] = stats["pele_por_osso"].get(target, 0) + 1
    links = dict(enumerate(mats))                  # ossos do lutador mais os elos proprios das pecas (ex2_extra_cloth)
    for b, (head, (rx, ry, rz, *t)) in (virtual or {}).items():
        links[b] = mul(mats[head], bone_matrix(rx, ry, rz, t))
    for pal, uvs, target, verts in cloth:
        to_t = inverse(links[target])
        pv = [apply(mul(to_t, links[b]), p) for b, *p in verts]
        raw[bone_parts[target]].append((0x3C, list(uvs), pal, pv))
        moving[bone_parts[target]].append(True)
    if cloth:
        stats["pano"] = len(cloth)
    out = []
    for polys, mov in zip(raw, moving):
        rounded = [(code, uvs, pal, [[clamp16(c) for c in v] for v in verts], [[clamp16(c) for c in n] for n in norms])
                   for code, uvs, pal, verts, norms in smooth_normals(polys)]
        merged = merge_pairs(rounded, mov)
        stats["pares_unidos"] = stats.get("pares_unidos", 0) + len(rounded) - len(merged)
        out.append(merged)
    return out, stats


def merge_pairs(polys, moving=None):
    """Dois triangulos com a mesma aresta (em sentidos opostos), mesma paleta e codigo, e UV e normal iguais nos
    vertices comuns viram um quadrilatero: a GPU desenha o quadrilatero (p, q, r, s) como (p, q, r) e (q, s, r),
    que sao os mesmos dois triangulos. So entre faces com normais a menos de ~37 graus, para o descarte por
    orientacao (feito no quadrilatero inteiro) nao mudar perceptivelmente.

    moving[i] marca triangulos da pele com vertice em outro osso: esses nao se unem, porque as duas metades se
    dobram com a junta e o jogo descarta o quadrilatero so pelo primeiro triangulo (buraco ou face do avesso)."""
    moving = moving or [False] * len(polys)
    out, used = [], [False] * len(polys)
    for i, (code, uvs, pal, verts, norms) in enumerate(polys):
        if used[i]:
            continue
        used[i] = True
        if len(verts) != 3 or moving[i]:
            out.append((code, uvs, pal, verts, norms))
            continue
        fi = face_normal(verts)
        done = False
        for rot in range(3):                                  # A = (p, q, r), aresta comum q -> r
            a = [(rot + k) % 3 for k in range(3)]
            p_, q_, r_ = a
            for j in range(i + 1, len(polys)):
                c2, uv2, pal2, v2, n2 = polys[j]
                if used[j] or moving[j] or len(v2) != 3 or c2 != code or pal2 != pal:
                    continue
                for k in range(3):                            # B tem a aresta r -> q: B = (r, q, s)
                    if v2[k] == verts[r_] and v2[(k + 1) % 3] == verts[q_]:
                        rk, qk, sk = k, (k + 1) % 3, (k + 2) % 3
                        if (uv2[rk], uv2[qk], n2[rk], n2[qk]) != (uvs[r_], uvs[q_], norms[r_], norms[q_]):
                            continue
                        if sum(x * y for x, y in zip(fi, face_normal(v2))) < 0.8:
                            continue
                        used[j] = done = True
                        quad = (0x3C if code == 0x34 else 0x2C if code == 0x24 else code,
                                [uvs[p_], uvs[q_], uvs[r_], uv2[sk]], pal,
                                [verts[p_], verts[q_], verts[r_], v2[sk]], [norms[p_], norms[q_], norms[r_], n2[sk]])
                        out.append(quad)
                        break
                if done:
                    break
            if done:
                break
        if not done:
            out.append((code, uvs, pal, verts, norms))
    return out


def depth(bones, b):
    d = 0
    while bones[b]["parent"] >= 0:
        b = bones[b]["parent"]
        d += 1
    return d


def encode_poly(code, uvs, pal, verts, norms):
    quad = len(verts) == 4
    smooth = code in (0x34, 0x3C)
    code = (0x3C if quad else 0x34) if smooth else (0x2C if quad else 0x24)
    uv4 = list(uvs) + ([uvs[-1]] if not quad else [])
    d = struct.pack("<HH", TPAGE, CLUT_BASE | pal) + b"".join(struct.pack("<BB", *uv) for uv in uv4)
    d += b"".join(struct.pack("<4h", *v, 0) for v in verts)
    if smooth:
        d += b"".join(struct.pack("<4h", *n, 0) for n in norms)
    else:
        n = [sum(x[i] for x in norms) for i in range(3)]
        size = math.sqrt(sum(c * c for c in n)) or 1
        d += struct.pack("<4h", *[clamp16(c * 4096 / size) for c in n], 0)
    return code, d


GROUP_ORDER = (0x20, 0x28, 0x30, 0x38, 0x24, 0x2C, 0x34, 0x3C)  # ordem fixa do montador de pacotes (0x801643EC)
PACKET_BYTES = {0x20: 40, 0x28: 48, 0x30: 56, 0x38: 72, 0x24: 64, 0x2C: 80, 0x34: 80, 0x3C: 104}  # dois por poligono
PACKET_ROOM = 0xF180                            # area de pacotes da malha principal; depois vem a da secao 2


def encode_parts(parts):
    """Um grupo por codigo, na ordem em que o montador de pacotes do jogo os le (0x801643EC); ele para no primeiro
    codigo fora dessa ordem. Devolve (bytes, uso da area de pacotes)."""
    blobs, packets = [], 4 * len(parts)
    for polys in parts:
        enc = [encode_poly(*p) for p in polys]
        b = b""
        for code in GROUP_ORDER:
            ds = [d for c, d in enc if c == code]
            if ds:
                b += struct.pack("<HH", len(ds), code) + b"".join(ds)
                packets += PACKET_BYTES[code] * len(ds)
        blobs.append(b + b"\xff\xff\xff\xff")
    table, pos = [], 4 * len(blobs)
    for b in blobs:
        table.append(pos // 4)
        pos += len(b)
    return struct.pack(f"<{len(table)}I", *table) + b"".join(blobs), packets


# ------------------------------------------------------------------ textura

def ball_sprite_section(sec, kao):
    """Secao 4 do slot com a bola do EX2 no lugar dos 8 quadros do Hadou-Ken (32 primeiras linhas) e da paleta 0.

    A bola do Sagat e a celula 32x32 em (0, 128) da pagina do KAO (4 bpp, 128 bytes por linha), com a paleta em
    KAO+0xA600; repetida nos 8 quadros. O resto da secao (outras linhas e paletas) fica como esta."""
    if len(sec) < 20 + 512 + 12 or struct.unpack_from("<I", sec, 8)[0] != 12 + 512:
        raise ConvertError("secao 4 do slot com formato inesperado")
    img = 8 + 12 + 512
    w, h = struct.unpack_from("<HH", sec, img + 8)
    stride = w * 2
    if stride != 128 or h < 32 or len(sec) < img + 12 + 32 * stride:
        raise ConvertError("secao 4 do slot com formato inesperado")
    out = bytearray(sec)
    out[20:52] = kao[BALL_KAO_PAL:BALL_KAO_PAL + 32]
    for row in range(32):
        cell = kao[(BALL_KAO_V + row) * 128:(BALL_KAO_V + row) * 128 + 16]
        for frame in range(8):
            o = img + 12 + row * stride + 16 * frame
            out[o:o + 16] = cell
    return bytes(out)


def costume_tim(template_tim, kao, costume):
    """TIM do slot com a pagina do KAO e as paletas do conjunto `costume` (0, 1 ou 2)."""
    clut_len = struct.unpack_from("<I", template_tim, 8)[0]
    img = 8 + clut_len
    w, h = struct.unpack_from("<HH", template_tim, img + 8)
    if (clut_len, w * 2 * h) != (12 + 512, 0x8000):
        raise ConvertError("TIM do slot com formato inesperado")
    tim = bytearray(template_tim[:img + 12 + 0x8000])
    tim[20:20 + 512] = kao[X.KAO_SETS[costume]:X.KAO_SETS[costume] + 512]
    tim[img + 12:img + 12 + 0x8000] = kao[:0x8000]
    return bytes(tim)


# ------------------------------------------------------------------ PAC

def skeleton_raw(exe, char_id, count, own_tree=False):
    """Comprimentos dos ossos (6 bytes cada). `own_tree`: a hierarquia nao e a do slot; ate `count` ossos com zeros e,
    alinhada em 4, a tabela de filhos do lutador (8 bytes por osso: quantidade e ate 7 indices). Um osso do slot que o
    lutador nao tem fica sem pai: o jogo percorre a arvore pelos filhos (0x80164308) e nunca chega nele."""
    offs, kids, n = X.exe_at(exe, X.SKELETONS + 12 * char_id, "III")
    n &= 0xFF
    if n != count and not (own_tree and n < count):
        raise ConvertError(f"esqueleto com {n} ossos (slot tem {count})")
    o = offs - X.EXE_LOAD + X.EXE_HEADER
    out = exe[o:o + 6 * n]
    if own_tree:
        k = kids - X.EXE_LOAD + X.EXE_HEADER
        out += bytes(6 * (count - n))
        out += bytes(-len(out) % 4)
        for b in range(count):
            row = exe[k + 8 * b:k + 8 * b + 8] if b < n else bytes(8)
            if row[0] > 7 or any(c >= n for c in row[1:1 + row[0]]):
                raise ConvertError(f"tabela de filhos do osso {b} inesperada")
            out += row[:1 + row[0]] + bytes(7 - row[0])       # o que passa da quantidade e lixo no EXE
    return out


def build(slot_pac, exe_a, slot_id, ex2_pac, kao, exe_e, ex2_id, costume=0, texture="auto", common=None, overlay=None):
    """(pac, info): PAC do slot com malha, textura da roupa `costume` (0, 1 ou 2) e esqueleto do lutador do EX2.

    O jogo so manda para a VRAM a TIM da roupa escolhida (secao 3, 9 ou 10), e a roupa ja esta definida quando o PAC
    e lido; por isso as tres entradas apontam para a mesma TIM, e o arquivo fica menor que o maior PAC do alpha.

    common: PL2/BAS.PAC do EX2, so para pares que copiam animacoes comuns (COMMON_PAIRS).
    overlay: OVL/PLxx_1.OVL do EX2, para os lutadores com pecas montadas por codigo (ex2_extra_cloth.CLOTH)."""
    offs = F.sections(slot_pac)
    sec = [slot_pac[offs[i]:offs[i + 1]] for i in range(F.SECTIONS)]
    bones_a = F.decode_skeleton(exe_a, slot_id)
    bones = X.decode_skeleton(exe_e, ex2_id)
    tree, tree_a = [b["parent"] for b in bones], [b["parent"] for b in bones_a]
    # os 19 ossos animados sao os mesmos em todo o elenco; so os extras (armas, cabelo) mudam de lutador para lutador
    own_tree = tree != tree_a
    if tree[:F.ANIM_BONES] != tree_a[:F.ANIM_BONES] or len(tree) > len(tree_a) or any(b["prop"] for b in bones):
        raise ConvertError("hierarquia de ossos diferente da do slot")
    bone_parts = list(F.exe_at(exe_a, F.BONE_PARTS, f"{len(bones)}B"))
    count = max(20, F.exe_at(exe_a, PART_COUNTS + slot_id, "B")[0]) if own_tree else 20
    stance = next(a for a in X.decode_anims(ex2_pac) if a["id"] == STANCES.get(ex2_id, STANCE))["frames"][0]
    cloth = EC.CLOTH[ex2_id](ex2_pac, overlay, bones) if ex2_id in EC.CLOTH else ()
    cloth = [(pal, EC.moved_uvs(ex2_id, uvs), target, verts) for pal, uvs, target, verts in cloth]
    parts, stats = alpha_parts(ex2_pac, bones, stance, bone_parts, count, cloth, EC.VIRTUAL.get(ex2_id))
    sec[1], packets = encode_parts(parts)
    spare = PACKET_EXTRA.get((ex2_id, slot_id), 0)
    if packets > PACKET_ROOM + spare:
        raise ConvertError(f"pacotes da malha com {packets} bytes (limite {PACKET_ROOM + spare})")
    mapping = A.MAPPINGS.get((ex2_id, slot_id))
    poses, redirects, anim_info, hit_info = [], {}, None, None
    if mapping is not None:
        sec[0], poses, redirects, anim_info = A.build_bank(slot_pac, ex2_pac, mapping, A.SPLITS.get((ex2_id, slot_id)),
                                                           A.EXTRA_ALIASES.get((ex2_id, slot_id)), common,
                                                           A.EXTRA_ALIASES_LAST.get((ex2_id, slot_id), ()))
        sec[6], sec[7], hit_info = H.build_hits(slot_pac, ex2_pac, mapping, anim_info, redirects,
                                                H.rules_for(ex2_id, slot_id))
    tim, texture_state = TX.apply_to_tim(costume_tim(sec[F.COSTUMES[0]], kao, costume), ex2_id, slot_id, costume, texture)
    if (ex2_id, slot_id) in BALL_PAIRS:
        sec[4] = ball_sprite_section(sec[4], kao)
    skel = skeleton_raw(exe_e, ex2_id, len(bones_a), own_tree)
    table, body, pos = [0] * F.SECTIONS, bytearray(), 4 * F.SECTIONS
    for i in RESIDENT:
        table[i] = pos + len(body)
        body += sec[i] + bytes(-len(sec[i]) % 4)
    skel_off = pos + len(body)
    body += skel + bytes(-len(skel) % 4)
    resident = pos + len(body)
    for i in TRANSIENT:
        if i in F.COSTUMES:
            if i != F.COSTUMES[0]:
                table[i] = table[F.COSTUMES[0]]
                continue
            sec[i] = tim
        table[i] = pos + len(body)
        body += sec[i] + bytes(-len(sec[i]) % 4)
    pac = struct.pack(f"<{F.SECTIONS}I", *table) + bytes(body)
    if len(pac) > PAC_MAX:
        raise ConvertError(f"PAC com 0x{len(pac):X} bytes (maior PAC do alpha: 0x{PAC_MAX:X})")
    work = offs[6] - offs[3] + spare          # o jogo usa a secao 3, ja enviada a VRAM, como area de desenho
    if table[3] + work > RESIDENT_MAX:
        raise ConvertError(f"area de desenho ate 0x{table[3] + work:X} (limite 0x{RESIDENT_MAX:X})")
    if anim_info is not None:
        anim_info["stage"] += table[0]           # area da pose, a partir do inicio do PAC
    info = {"animacoes": anim_info, "golpes": hit_info, "poses": poses, "redirects": redirects, "tamanho": len(pac), "residente": resident, "pacotes": packets, "esqueleto": skel_off, "arvore_propria": own_tree, "malha": len(sec[1]),
            "poligonos": sum(len(p) for p in parts), "textura": texture_state, **stats}
    return pac, info


def check_mesh(pac):
    """A malha nova precisa ler no decodificador do alpha, sem sobra."""
    start = F.u32(pac, 4)
    d = pac[start:]
    count = F.u32(d, 0)
    table = [F.u32(d, 4 * i) for i in range(count)]
    end = table[1:] + [None]
    for i in range(count):
        stop = end[i] if end[i] is not None else F.decode_part(d, table[i], len(d) // 4)[1]
        prims, at = F.decode_part(d, table[i], stop)
        if at != stop:
            raise ConvertError(f"parte {i}: sobraram {stop - at} palavras")
    return count


def read_disc(disc, path):
    import extract_psx_exe as dr
    with open(disc, "rb") as h:
        lba, size = dr.find_file(h, path)
        return b"".join(dr.read_user_sector(h, lba + i) for i in range((size + 2047) // 2048))[:size]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ex2-id", default="16", help="lutador do EX2 (hexa), padrao 16 = Sagat")
    ap.add_argument("--slot", default="0C", help="slot do alpha (hexa), padrao 0C = Ryu")
    ap.add_argument("--out", type=Path, help="pasta de saida (fora do Git)")
    ap.add_argument("--costume", type=int, default=0, choices=(0, 1, 2), help="roupa (0, 1 ou 2)")
    ap.add_argument("--check", action="store_true", help="so converte e mostra o resumo")
    args = ap.parse_args()
    ex2_id, slot = int(args.ex2_id, 16), int(args.slot, 16)
    exe_a, exe_e = read_disc(DISC_A, EXE_A), read_disc(DISC_E, EXE_E)
    slot_pac = read_disc(DISC_A, f"PL/P{slot:02X}.PAC")
    ex2_pac = read_disc(DISC_E, X.pac_path(ex2_id))
    kao = read_disc(DISC_E, X.kao_name(exe_e, ex2_id).replace("\\", "/").lstrip("/").split(";")[0])
    common = read_disc(DISC_E, COMMON_BANK) if (ex2_id, slot) in COMMON_PAIRS else None
    pac, info = build(slot_pac, exe_a, slot, ex2_pac, kao, exe_e, ex2_id, args.costume, common=common,
                      overlay=read_disc(DISC_E, f"OVL/PL{ex2_id:02X}_1.OVL"))
    check_mesh(pac)
    for k, v in info.items():
        if k in ("poses", "redirects", "animacoes", "golpes"):
            continue
        print(f"{k}: {hex(v) if isinstance(v, int) and k != 'poligonos' and k != 'pele' and k != 'desvirados' else v}")
    print(f"PAC do slot: 0x{len(slot_pac):X}")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"P{slot:02X}_EX2_{ex2_id:02X}_{args.costume}.PAC").write_bytes(pac)
        print("gravado em", args.out)


if __name__ == "__main__":
    main()
