#!/usr/bin/env python3
"""Receita da textura propria dos lutadores importados do EX2 Plus (mod Extra Characters): Sagat, Hayate, Blanka e Kairi.

O dono do projeto repintou a textura das tres roupas de cada um e exportou a pagina de cada roupa como PNG composto (256x256, 16 cores):
cada texel aparece com a paleta do poligono que o cobre. Esta ferramenta transforma esses PNGs em diferencas sobre os dados que o jogo
le do disco do proprio jogador (EX2 Plus), do mesmo jeito do retoque do rosto e das cores da Evil Sakura: o repositorio guarda so as
paletas novas e os indices novos dos texels da area do modelo (`tools/<lutador>_texture_edits.json`), nunca a pagina original.

O que muda: so os texels cobertos por poligonos da malha convertida (a mesma rasterizacao do Model View, `raster` em
`tools/model_view/web/app.js`: primeiro poligono que cobre o texel vence a paleta) e as paletas que o modelo usa.
O que fica como no EX2: os texels que nenhum poligono cobre (menos a margem de `margin`, com `pad`; metade de baixo da pagina: sprites e marcas) e as outras paletas.

Dois modos de paleta:
  - por paleta (Sagat e Kairi): cada paleta do modelo recebe as cores dos seus texels, perto dos indices originais;
  - unica (`single`, Hayate e Blanka): o PNG inteiro tem ate 16 cores, entao todas as paletas do modelo recebem as mesmas. Um texel de
    borda, coberto por poligonos de duas paletas, sai igual nas duas. O indice 0 e o transparente. Um texel transparente no PNG que era
    opaco no EX2 (preto pintado com o indice transparente) fica preto opaco: nas paletas sem texel transparente o indice 0 e preto.

Os PNGs do Kairi vieram sem transparencia e com as 16 cores ocupadas: `cutout` mantem transparentes os texels que ja eram no EX2 (as
pontas da franja e a barra rasgada da calca).

O Blanka troca o rosto durante a eletricidade (KAO + 0x8000, um rosto que nao esta na pagina): `rosto` leva cada indice original ao novo
mais usado no lugar dele no rosto pintado; o jogo monta o rosto do choque com isso (blanka_effects.c).

Uso (<lutador> = sagat, hayate, blanka ou kairi):
  python tools/ex2_texture_recipe.py import <lutador> [pasta]    le <lutador>_roupa1.png..3.png (padrao local/<lutador>_texture)
  python tools/ex2_texture_recipe.py check <lutador>             confere o JSON contra o disco do EX2 e a malha
  python tools/ex2_texture_recipe.py header <lutador> [saida.h]  gera extra_mods/extra_characters/<lutador>/<lutador>_texture_recipe.h
  python tools/ex2_texture_recipe.py preview <lutador> <pasta>   PNGs da textura final e comparacao com os de entrada (fora do Git)

O rabo de cavalo do Hayate e montado por codigo (ex2_extra_cloth.py): o Model View nao o mostra e exporta o pedaco dele com a paleta
da pele, entao o PNG nao serve ali. `alike` = (pedaco, modelo): o pedaco fica com o desenho do EX2 nas cores que o dono usou para os
mesmos indices no modelo, o cabelo da cabeca. O cabelo comprido do Kairi e igual: 16x16 texels, com as cores do da cabeca, num canto
vazio da pagina (`moved`), porque os originais tambem sao pele. As pontas da faixa
dele usam um texel so, preto, que nenhum outro poligono cobre (`keep`). A saia dele tem o mesmo problema; a paleta 11 e so dela e fica como no EX2 (`original`).

A aplicacao fica em `tools/model_view2/ex2_texture.py` (Python, usada pelo `ex2_to_alpha.build` e pelo Model View) e em
`extra_mods/extra_characters/ex2/ex2_texture.c` (jogo), com paridade testada.
"""
import argparse
import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS)]

import ex2_extra_cloth as XC  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_texture as TX  # noqa: E402
import ex2_to_alpha as T  # noqa: E402
import formats as F  # noqa: E402

SIZE = 256
FACE = 64                    # rosto do Blanka: canto de cima, a esquerda, da pagina
FACE_AT = 0x8000             # KAO: tira de dois rostos de 64x64, o normal (igual ao da pagina) e o do choque
PADDING = 2                  # texels em volta do modelo que repetem a borda (`pad`)
BLACK = 0x0421               # preto opaco (0x0000 e transparente)
NOPAL = 0xFF
LUMA = (0.3, 0.59, 0.11)


class RecipeError(ValueError):
    pass


class Fighter:
    def __init__(self, name, ex2_id, slot, single, face=False, alike=(), original=(), cutout=False, keep=()):
        self.name, self.ex2_id, self.slot, self.single, self.face = name, ex2_id, slot, single, face
        self.original = original          # paletas que ficam como no EX2, com os texels delas
        self.keep = keep                  # texels que ficam com a cor do EX2 (pecas de uma cor so, que o PNG nao mostra)
        self.cutout = cutout              # o PNG nao traz a transparencia: vale a do EX2
        self.pad = single or cutout       # repete a borda em volta do modelo (`margin`)
        self.alike = alike                # [((x, y, largura, altura) do pedaco, o mesmo do modelo)]
        self.moved = {}                   # {texel do canto novo: texel original} das pecas que o conversor muda de lugar
        if ex2_id in XC.MOVED:
            (x0, y0), side, (x1, y1) = XC.MOVED[ex2_id]
            self.moved = {(x1 + i, y1 + j): (x0 + i, y0 + j) for i in range(side) for j in range(side)}
        self.src_dir = PROJECT / "local" / f"{name}_texture"
        self.png_names = tuple(f"{name}_roupa{k}.png" for k in (1, 2, 3))
        self.header_path = PROJECT / "extra_mods" / "extra_characters" / name / f"{name}_texture_recipe.h"
        self.edits_path = TX.EDITS[(ex2_id, slot)]


FIGHTERS = {f.name: f for f in (Fighter("sagat", 0x16, 0x0C, single=False), Fighter("hayate", 0x1E, 0x01, single=True,
                                        alike=(((224, 80, 32, 32), (32, 64, 32, 32)),), original=(11,)),
                                Fighter("blanka", 0x10, 0x08, single=True, face=True),
                                Fighter("kairi", 0x00, 0x00, single=False, cutout=True, alike=(((212, 132, 16, 16), (0, 64, 64, 64)),),
                                        keep=((64, 111),)))}


# ------------------------------------------------------------------ dados do disco e malha

def load_stock(fighter):
    """{"tims": [TIM da roupa k sem a textura propria], "polys": [(uvs, paleta)] na ordem da malha, "pacs": [...], "kao": ...}."""
    exe_a, exe_e = T.read_disc(T.DISC_A, T.EXE_A), T.read_disc(T.DISC_E, T.EXE_E)
    slot_pac = T.read_disc(T.DISC_A, f"PL/P{fighter.slot:02X}.PAC")
    ex2_pac = T.read_disc(T.DISC_E, X.pac_path(fighter.ex2_id))
    kao = T.read_disc(T.DISC_E, X.kao_name(exe_e, fighter.ex2_id).replace("\\", "/").lstrip("/").split(";")[0])
    common = T.read_disc(T.DISC_E, T.COMMON_BANK)
    overlay = T.read_disc(T.DISC_E, f"OVL/PL{fighter.ex2_id:02X}_1.OVL")
    pacs = [T.build(slot_pac, exe_a, fighter.slot, ex2_pac, kao, exe_e, fighter.ex2_id, c, texture=None, common=common,
                    overlay=overlay)[0] for c in range(3)]
    tims = [bytes(pac[struct.unpack_from("<I", pac, 12)[0]:][:TX.PAGE_AT + TX.PAGE_BYTES]) for pac in pacs]   # secao 3
    return {"tims": tims, "polys": mesh_polygons(pacs[0]), "pacs": pacs, "kao": kao}


def mesh_polygons(pac):
    """[(uvs, paleta)] de todos os poligonos texturizados, na ordem em que o Model View os recebe (partes e grupos do PAC)."""
    table = struct.unpack_from(f"<{F.SECTIONS}I", pac)
    d = pac[table[1]:table[2]]
    total = len(d) // 4
    count = F.u32(d, 0)
    offs = [F.u32(d, 4 * i) for i in range(count)] + [total]
    out = []
    for i in range(count):
        prims, stop = F.decode_part(d, offs[i], offs[i + 1])
        if stop != offs[i + 1]:
            raise RecipeError(f"parte {i}: sobraram {offs[i + 1] - stop} palavras")
        out += [(uvs, pal) for _code, uvs, pal, _cols, _verts, _norms in prims if pal is not None]
    return out


def raster(polys):
    """(mapa {(x, y): paleta do primeiro poligono que cobre}, {(x, y): {paletas que cobrem}}): a rasterizacao do app.js."""
    first, every = {}, defaultdict(set)

    def tri(a, b, c, pal):
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

        def e(p, q, x, y):
            return ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) / area

        for y in range(min(a[1], b[1], c[1]), max(a[1], b[1], c[1]) + 1):
            for x in range(min(a[0], b[0], c[0]), max(a[0], b[0], c[0]) + 1):
                if not (0 <= x < SIZE and 0 <= y < SIZE):
                    continue
                if area and (e(a, b, x, y) < -.02 or e(b, c, x, y) < -.02 or e(c, a, x, y) < -.02):
                    continue
                first.setdefault((x, y), pal)
                every[(x, y)].add(pal)

    for uvs, pal in polys:
        tri(uvs[0], uvs[1], uvs[2], pal)
        if len(uvs) > 3:
            tri(uvs[1], uvs[3], uvs[2], pal)
    return first, every


# ------------------------------------------------------------------ cores

def c5(v):
    """8 bits -> 5 bits como o Model View faz na importacao: round(v * 31 / 255)."""
    return (v * 62 + 255) // 510


def to8(v):
    return (v * 255 + 15) // 31


def pack15(r, g, b):
    return r | g << 5 | b << 10


def rgb5(v):
    return v & 31, v >> 5 & 31, v >> 10 & 31


def luma(v):
    return sum(w * c for w, c in zip(LUMA, rgb5(v)))


def png_colors(path):
    """{(x, y): cor de 15 bits, ou None se transparente}; preto opaco vira 0x0421 (0x0000 seria transparente)."""
    from PIL import Image
    im = Image.open(path)
    if im.size != (SIZE, SIZE):
        raise RecipeError(f"{Path(path).name}: o PNG precisa ter {SIZE}x{SIZE} (veio {im.size})")
    px = im.convert("RGBA").load()
    out = {}
    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = px[x, y]
            out[(x, y)] = None if a < 128 else (pack15(c5(r), c5(g), c5(b)) or BLACK)
    return out


def repaint(fighter, stock, k, png):
    """O PNG da roupa `k` com os pedacos de `fighter.alike` refeitos (o resto igual)."""
    if not (fighter.alike or fighter.original or fighter.cutout):
        return png
    out = dict(png)
    first, _every = raster(stock["polys"])
    page, pals = TX.page_of(stock["tims"][k]), struct.unpack_from("<256H", stock["tims"][k], TX.CLUT_AT)
    for t, p in first.items():
        if p in fighter.original:
            out[t] = pals[16 * p + TX.get_texel(page, *t)] & 0x7FFF or None
        elif t in fighter.keep:
            out[t] = pals[16 * p + TX.get_texel(page, *t)] & 0x7FFF or None
        elif fighter.cutout and pals[16 * p + TX.get_texel(page, *t)] == 0:
            out[t] = None
    for part, model in fighter.alike:
        area, source = ([(x, y) for y in range(y0, y0 + h) for x in range(x0, x0 + w) if (x, y) in first] for x0, y0, w, h in (part, model))
        p = first[area[0]]
        used = defaultdict(Counter)
        for t in source:
            if first[t] == p and png[t] is not None:
                used[TX.get_texel(page, *t)][png[t]] += 1
        if any(first[t] != p for t in area) or not used:
            raise RecipeError(f"roupa {k + 1}: o pedaco {part} e o modelo {model} precisam usar a mesma paleta")
        tone = lambda i: luma(pals[16 * p + i])  # noqa: E731
        for t in area:
            i = TX.get_texel(page, *fighter.moved.get(t, t))
            near = i if i in used else min(used, key=lambda j: (abs(tone(j) - tone(i)), j))
            out[t] = min(used[near], key=lambda c: (-used[near][c], c)) if pals[16 * p + i] else None
    return out


def plan_palette(orig, counts, colors, name):
    """Paleta nova (16 cores) e {cor: indice} para as `colors` (cores de 15 bits, None = transparente) de uma paleta.

    `orig` e a paleta original, `counts` {(indice original, cor): texels}. Cada cor vai para o indice onde mais texels ja a
    tinham como cor-alvo (menos texels trocados no JSON); as sobras vao para o indice livre de brilho original mais proximo.
    Os indices que nenhuma cor usa ficam com a cor original (sprites que usem a mesma paleta fora do modelo mudam o minimo).
    O indice 0 fica transparente quando o original e 0x0000. O bit STP e o do indice original."""
    if len(colors) > 16:
        raise RecipeError(f"{name}: {len(colors)} cores na mesma paleta (o maximo e 16); reduza as cores do PNG")
    reserved0 = orig[0] == 0
    if reserved0 and len([c for c in colors if c is not None]) > 15:
        raise RecipeError(f"{name}: o indice 0 e transparente nesta paleta e sobram so 15 cores opacas")
    key = lambda c: -1 if c is None else c  # noqa: E731
    assign, taken = {}, set()

    def allowed(color, i):
        return (i == 0) == (color is None) if reserved0 else True

    for (i, color), _n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], key(kv[0][1]))):
        if color not in assign and i not in taken and allowed(color, i):
            assign[color] = i
            taken.add(i)
    left = sorted((c for c in colors if c not in assign), key=lambda c: (-1, 0) if c is None else (0, -luma(c), c))
    for color in left:
        free = [i for i in range(16) if i not in taken and allowed(color, i)]
        i = min(free, key=lambda k: (abs(luma(orig[k]) - (0 if color is None else luma(color))), k))
        assign[color] = i
        taken.add(i)
    new = list(orig)
    for color, i in assign.items():
        new[i] = 0 if color is None else color | (orig[i] & 0x8000)
    return new, assign


def plan_single(page, pals, first, every, png, name):
    """({paleta: 16 cores}, {paleta: {cor: indice}}) com as mesmas cores em todas as paletas do modelo.

    Indice 0 = transparente (0x0000); as cores opacas, do escuro ao claro, em 1..15 (e no 0, se forem 16 e nada for transparente).
    Numa paleta em que nenhum texel do modelo era transparente no EX2, o transparente do PNG e preto pintado: indice 0 preto opaco.
    Texel transparente de uma paleta coberto tambem por um poligono de outra, onde era opaco: o indice 0 desta fica com a cor mais
    comum em volta, para a emenda nao virar furo."""
    used = sorted(set(first.values()))
    colors = sorted({png[t] for t in first} - {None}, key=lambda c: (luma(c), c))
    clear = any(png[t] is None for t in first)
    if len(colors) + clear > 16:
        raise RecipeError(f"{name}: {len(colors)} cores opacas{' e a transparente' if clear else ''} (o maximo e 16); reduza as cores do PNG")
    base = 0 if len(colors) == 16 else 1
    assign = {c: base + i for i, c in enumerate(colors)}
    row = [0] * 16
    for c, i in assign.items():
        row[i] = c
    new_pals = {}
    for p in used:
        was = {t for t, q in first.items() if q == p and pals[16 * p + TX.get_texel(page, *t)] == 0}
        now = {t for t, q in first.items() if q == p and png[t] is None}
        if was - now:
            raise RecipeError(f"{name}, paleta {p}: {len(was - now)} texels transparentes no EX2 foram pintados, ex.: {min(was - now)}")
        if was and now - was:
            raise RecipeError(f"{name}, paleta {p}: {len(now - was)} texels opacos no EX2 ficaram transparentes, ex.: {min(now - was)}")
        seam = {t for t, ps in every.items() if p in ps and first[t] != p and png[t] is None and pals[16 * p + TX.get_texel(page, *t)]}
        if seam and (was or now):
            raise RecipeError(f"{name}, paleta {p}: {len(seam)} texels de emenda seriam furos, ex.: {min(seam)}")
        new_pals[p] = [BLACK] + row[1:] if now and not was else list(row)
        if seam:
            around = Counter(png[t] for t, q in first.items() if q == p and png[t] is not None
                             and any(abs(t[0] - x) <= 2 and abs(t[1] - y) <= 2 for x, y in seam))
            new_pals[p][0] = min(around, key=lambda c: (-around[c], c)) if around else BLACK
    return new_pals, {p: {**assign, None: 0} if clear else assign for p in used}


def border(moved):
    """{texel em volta do canto novo: texel da borda dele}, ate PADDING de distancia."""
    if not moved:
        return {}
    x0, y0, x1, y1 = (f(t[i] for t in moved) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1)))
    around = [(x, y) for x in range(x0 - PADDING, x1 + PADDING + 1) for y in range(y0 - PADDING, y1 + PADDING + 1)]
    return {t: (min(max(t[0], x0), x1), min(max(t[1], y0), y1)) for t in around if t not in moved}


def margin(first):
    """{texel fora do modelo: texel do modelo que ele copia}, ate PADDING de distancia e sem descer das linhas do modelo.

    Com a paleta trocada, o vizinho que nenhum poligono cobre teria uma cor qualquer; copiando a borda, um filtro de textura ou o
    arredondamento da resolucao aumentada nao traz essa cor para dentro."""
    last = max(y for _x, y in first)
    near = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1))
    source, edge = {t: t for t in first}, sorted(first)
    for _ in range(PADDING):
        ring = {}
        for dx, dy in near:
            for x, y in edge:
                t = (x + dx, y + dy)
                if 0 <= t[0] < SIZE and 0 <= t[1] <= last and t not in source:
                    ring.setdefault(t, source[(x, y)])
        source.update(ring)
        edge = sorted(ring)
    return {t: o for t, o in source.items() if t not in first}


def kao_face(kao, cell, x, y):
    """Indice do texel (x, y) do rosto `cell` (0 normal, 1 choque) da tira do KAO."""
    b = kao[FACE_AT + FACE * y + FACE // 2 * cell + (x >> 1)]
    return b >> 4 if x & 1 else b & 15


def face_map(kao, page, out_page, first, colors, pals, name):
    """[indice novo de cada indice original] no rosto: o mais usado no lugar dele no rosto pintado; sem uso, a cor mais proxima."""
    counts = defaultdict(Counter)
    for y in range(FACE):
        for x in range(FACE):
            if kao_face(kao, 0, x, y) != TX.get_texel(page, x, y):
                raise RecipeError(f"{name}: o rosto normal do KAO nao e o da pagina em ({x}, {y})")
            if (x, y) in first:
                counts[TX.get_texel(page, x, y)][TX.get_texel(out_page, x, y)] += 1
    far = lambda a, b: sum((m - n) ** 2 for m, n in zip(rgb5(a), rgb5(b)))  # noqa: E731
    return [min(counts[i], key=lambda n: (-counts[i][n], n)) if counts[i] else min(range(16), key=lambda n: (far(colors[n], pals[i]), n))
            for i in range(16)]


def shock_face(kao, page, out_page, table):
    """O rosto do choque como o jogo o monta: o texel pintado onde ele e igual ao rosto normal, `table` no resto."""
    return [[TX.get_texel(out_page, x, y) if kao_face(kao, 1, x, y) == TX.get_texel(page, x, y) else table[kao_face(kao, 1, x, y)]
             for x in range(FACE)] for y in range(FACE)]


def padding(fighter, first):
    """{texel fora do modelo: texel do modelo que ele copia} do lutador."""
    if not fighter.pad:
        return {}
    body = [t for t in first if t not in fighter.moved and t not in fighter.keep]
    return {t: o for t, o in {**margin(body), **border(fighter.moved)}.items() if t not in fighter.keep}


# ------------------------------------------------------------------ import

def plan_each(page, pals, first, every, png, name):
    """O mesmo resultado de `plan_single`, uma paleta de cada vez (modo do Sagat e do Kairi)."""
    counts, colors = defaultdict(Counter), defaultdict(set)
    for (x, y), p in first.items():
        counts[p][(TX.get_texel(page, x, y), png[(x, y)])] += 1
        colors[p].add(png[(x, y)])
    new_pals, assign = {}, {}
    for p in sorted(colors):
        new_pals[p], assign[p] = plan_palette(list(pals[16 * p:16 * p + 16]), counts[p], colors[p], f"{name}, paleta {p}")
    # Texel de borda coberto por poligonos de outra paleta (q) alem da que decide (p): se o indice escolhido esta livre em
    # q (nenhum texel do modelo de q o usa), q passa a ter ali a mesma cor; senao a borda fica com a cor de q naquele indice.
    busy = {p: set(a.values()) for p, a in assign.items()}
    for (x, y) in sorted(every, key=lambda t: (t[1], t[0])):
        p, others = first[(x, y)], every[(x, y)] - {first[(x, y)]}
        if p not in assign or not others:
            continue
        idx = assign[p][png[(x, y)]]
        want = new_pals[p][idx]
        for q in sorted(others & set(new_pals)):
            if (new_pals[q][idx] & 0x7FFF) != (want & 0x7FFF) and idx not in busy[q] and not (pals[16 * q] == 0 and idx == 0):
                new_pals[q][idx] = (want & 0x7FFF) | (pals[16 * q + idx] & 0x8000)
                busy[q].add(idx)
    return new_pals, assign


def build_edits(fighter, stock, pngs):
    """Dicionario do JSON a partir dos PNGs (lista de {(x, y): cor}) e dos dados do disco."""
    first, every = raster(stock["polys"])
    page_crcs = {TX.crc(TX.page_of(t)) for t in stock["tims"]}
    if len(page_crcs) != 1:
        raise RecipeError("as tres roupas deveriam ter a mesma pagina original")
    roupas = []
    for k, png in enumerate(pngs):
        tim = stock["tims"][k]
        page = TX.page_of(tim)
        pals = struct.unpack_from("<256H", tim, TX.CLUT_AT)
        if fighter.single:
            mine = {t: p for t, p in first.items() if p not in fighter.original}
            mixed = [t for t, ps in every.items() if len(ps) > 1 and ps & set(fighter.original)]
            if mixed:
                raise RecipeError(f"roupa {k + 1}: {len(mixed)} texels de paleta original divididos com outra, ex.: {min(mixed)}")
            new_pals, assign = plan_single(page, pals, mine, {t: every[t] for t in mine}, png, f"roupa {k + 1}")
        else:
            new_pals, assign = plan_each(page, pals, first, every, png, f"roupa {k + 1}")
        rows = defaultdict(dict)
        target = {t: assign[p][png[t]] if p in assign else TX.get_texel(page, *t) for t, p in first.items()}
        if fighter.pad:
            target.update({t: target[o] for t, o in padding(fighter, first).items()})
        for (x, y), idx in target.items():
            if idx != TX.get_texel(page, x, y):
                rows[y][x] = idx
        runs = []
        for y in sorted(rows):
            xs = sorted(rows[y])
            start = 0
            for j in range(1, len(xs) + 1):
                if j == len(xs) or xs[j] != xs[j - 1] + 1:
                    runs.append([y, xs[start], "".join("%X" % rows[y][x] for x in xs[start:j])])
                    start = j
        roupa = {"paletas_crc32": TX.crc(TX.palettes_of(tim)), "paletas": {str(p): new_pals[p] for p in sorted(new_pals)},
                 "resultado": {}, "trechos": runs}
        out = TX.patch(tim, roupa)
        roupa["resultado"] = {"pagina_crc32": TX.crc(TX.page_of(out)), "paletas_crc32": TX.crc(TX.palettes_of(out))}
        if fighter.face:
            p = first[(FACE // 2, FACE // 2)]
            roupa["rosto"] = face_map(stock["kao"], page, TX.page_of(out), first, new_pals[p], pals[16 * p:16 * p + 16], f"roupa {k + 1}")
        roupas.append(roupa)
    return {"formato": TX.FORMAT, "ex2_id": fighter.ex2_id, "slot": fighter.slot, "pagina_crc32": page_crcs.pop(), "roupas": roupas}


def dump_json(edits):
    """Texto estavel: um trecho por linha (diferencas pequenas no git), tudo em ordem fixa."""
    j = lambda o: json.dumps(o, separators=(",", ":"))  # noqa: E731
    lines = [f'{{"formato":{edits["formato"]},"ex2_id":{edits["ex2_id"]},"slot":{edits["slot"]},"pagina_crc32":{edits["pagina_crc32"]},"roupas":[']
    for n, r in enumerate(edits["roupas"]):
        head = {k: r[k] for k in ("paletas_crc32", "paletas", "resultado", "rosto") if k in r}
        lines.append(j(head)[:-1] + ',"trechos":[')
        lines.append(",\n".join(j(t) for t in r["trechos"]))
        lines.append("]}" + ("," if n < len(edits["roupas"]) - 1 else ""))
    lines.append("]}")
    return "\n".join(lines) + "\n"


def cmd_import(fighter, folder=None):
    folder = Path(folder or fighter.src_dir)
    paths = [folder / n for n in fighter.png_names]
    for p in paths:
        if not p.is_file():
            raise RecipeError(f"falta {p}")
    stock = load_stock(fighter)
    edits = build_edits(fighter, stock, [repaint(fighter, stock, k, png_colors(p)) for k, p in enumerate(paths)])
    fighter.edits_path.write_text(dump_json(edits), encoding="utf-8", newline="\n")
    print(f"gravado {fighter.edits_path} ({fighter.edits_path.stat().st_size} bytes)")
    summary(stock, edits)
    bad = check_edits(fighter, stock, TX.load(fighter.edits_path))
    for b in bad:
        print("FALHA:", b)
    return 0 if not bad else 1


# ------------------------------------------------------------------ resumo e conferencia

def summary(stock, edits):
    first, every = raster(stock["polys"])
    print(f"texels cobertos por poligonos: {len(first)} (de {SIZE * SIZE}); em mais de uma paleta: "
          f"{sum(1 for v in every.values() if len(v) > 1)}")
    for k, r in enumerate(edits["roupas"]):
        n = sum(len(t[2]) for t in r["trechos"])
        out, _state = TX.apply_edits(stock["tims"][k], edits, k)
        page = TX.page_of(out)
        used = defaultdict(set)
        for (x, y), p in first.items():
            used[p].add(TX.get_texel(page, x, y))
        cols = ", ".join(f"{p}: {len(v)}" for p, v in sorted(used.items()))
        print(f"roupa {k + 1}: {n} texels trocados em {len(r['trechos'])} trechos; paletas novas {sorted(map(int, r['paletas']))}; "
              f"cores usadas por paleta ({cols})")
    return 0


def check_edits(fighter, stock, edits):
    """Lista de falhas (vazia = ok)."""
    bad = []
    first, every = raster(stock["polys"])
    used = set(first.values())
    area = set(first) | set(padding(fighter, first))
    if (edits["ex2_id"], edits["slot"]) != (fighter.ex2_id, fighter.slot):
        bad.append(f"par lutador/slot diferente de (0x{fighter.ex2_id:02X}, 0x{fighter.slot:02X})")
    if edits["pagina_crc32"] != TX.crc(TX.page_of(stock["tims"][0])):
        bad.append("a pagina original do KAO nao bate com o CRC do JSON (disco diferente?)")
    for k, r in enumerate(edits["roupas"]):
        name = f"roupa {k + 1}"
        tim = stock["tims"][k]
        page, pals = TX.page_of(tim), struct.unpack_from("<256H", tim, TX.CLUT_AT)
        if r["paletas_crc32"] != TX.crc(TX.palettes_of(tim)):
            bad.append(f"{name}: as paletas originais nao batem com o CRC do JSON")
        if {int(p) for p in r["paletas"]} - used:
            bad.append(f"{name}: paleta nova que nenhum poligono usa: {sorted({int(p) for p in r['paletas']} - used)}")
        for p, colors in r["paletas"].items():
            if len(colors) != 16:
                bad.append(f"{name}: paleta {p} sem 16 cores")
            for i, v in enumerate(colors):
                o = pals[16 * int(p) + i]
                if not fighter.single and (v & 0x8000) != (o & 0x8000):
                    bad.append(f"{name}: paleta {p}[{i}]: o bit STP mudou")
        try:
            out, state = TX.apply_edits(tim, edits, k)
        except TX.TextureError as e:
            bad.append(f"{name}: {e}")
            continue
        if state != "aplicada":
            bad.append(f"{name}: a aplicacao deu {state}")
            continue
        for y, x0, digits in r["trechos"]:
            for j, d in enumerate(digits):
                if (x0 + j, y) not in area:
                    bad.append(f"{name}: texel ({x0 + j}, {y}) trocado fora da area do modelo")
                    break
        after_page, after_pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
        if any(after_pals[i] != pals[i] for i in range(256) if i // 16 not in used):
            bad.append(f"{name}: mudou paleta que o modelo nao usa")
        holes = sum((after_pals[16 * p + TX.get_texel(after_page, *t)] == 0) != (pals[16 * p + TX.get_texel(page, *fighter.moved.get(t, t))] == 0)
                    for t, ps in every.items() for p in ps)
        if holes:
            bad.append(f"{name}: {holes} texels do modelo mudaram entre opaco e transparente")
        if fighter.face and (len(r.get("rosto", ())) != 16 or not all(0 <= v < 16 for v in r["rosto"])):
            bad.append(f"{name}: falta o mapa de indices do rosto")
        for y in range(SIZE):
            for x in range(SIZE):
                if (x, y) not in area and TX.get_texel(after_page, x, y) != TX.get_texel(page, x, y):
                    bad.append(f"{name}: texel fora do modelo mudou ({x}, {y})")
                    break
        extra = sum(1 for (x, y), ps in every.items() if len(ps) > 1 and len(
            {after_pals[16 * q + TX.get_texel(after_page, x, y)] for q in ps}) > 1)
        print(f"{name}: borda com mais de uma paleta e cor diferente entre elas: {extra} texels")
    return bad


def cmd_check(fighter):
    if not fighter.edits_path.is_file():
        print(f"sem {fighter.edits_path.name}: nada a conferir")
        return 1
    stock, edits, header = load_stock(fighter), TX.load(fighter.edits_path), fighter.header_path
    summary(stock, edits)
    bad = check_edits(fighter, stock, edits)
    if header.is_file():
        if header.read_text(encoding="utf-8") != emit_header(fighter, edits):
            bad.append(f"{header.name} esta desatualizado (rode `header`)")
        else:
            print(f"{header.name}: em dia com o JSON")
    else:
        bad.append(f"falta {header.name} (rode `header`)")
    for b in bad:
        print("FALHA:", b)
    print("textura conferida: OK" if not bad else f"textura com {len(bad)} falha(s)")
    return 0 if not bad else 1


# ------------------------------------------------------------------ cabecalho C

def emit_header(fighter, edits):
    n = fighter.name
    crcs = lambda key, part: "{" + ", ".join(f"0x{(r[part] if part else r)[key]:08X}u" for r in edits["roupas"]) + "}"  # noqa: E731
    L = ["/* Gerado por tools/ex2_texture_recipe.py: nao editar. */",
         f"/* Textura propria ({n}): paletas novas e indices novos dos texels da area do modelo, mais os CRCs que guardam a pagina e",
         "   as paletas originais do EX2 (so numeros; nenhum byte do jogo). Aplicada por ex2_texture.c. */",
         f"#ifndef {n.upper()}_TEXTURE_RECIPE_H",
         f"#define {n.upper()}_TEXTURE_RECIPE_H",
         "",
         '#include "../ex2/ex2_texture.h"',
         ""]
    pals = [(k, int(p), c) for k, r in enumerate(edits["roupas"]) for p, c in sorted(r["paletas"].items(), key=lambda kv: int(kv[0]))]
    L.append(f"static const Ex2TexPal {n}_tex_pals[] = {{")
    L += [f"    {{{k}, {p}, {{" + ", ".join(f"0x{v:04X}" for v in c) + "}}," for k, p, c in pals]
    L += ["};", ""]
    runs = [(k, y, x0, len(d)) for k, r in enumerate(edits["roupas"]) for y, x0, d in r["trechos"]]
    L.append(f"static const Ex2TexRun {n}_tex_runs[] = {{")
    for i in range(0, len(runs), 8):
        L.append("    " + ", ".join("{%d,%d,%d,%d}" % r for r in runs[i:i + 8]) + ",")
    L += ["};", ""]
    for k, r in enumerate(edits["roupas"]):
        digits = "".join(t[2] for t in r["trechos"])
        L.append(f"static const char {n}_tex_hex_{k}[] =")
        L += [f'    "{digits[i:i + 120]}"' for i in range(0, len(digits), 120)]
        L[-1] += ";"
    if fighter.face:
        L += ["", "/* shock face: original index -> new one, per costume */", f"static const uint8_t {n}_tex_face[3][16] = {{"]
        L += ["    {" + ", ".join(map(str, r["rosto"])) + "}," for r in edits["roupas"]]
        L.append("};")
    L += ["", f"static const Ex2Texture {n}_texture = {{",
          f"    .page_crc = 0x{edits['pagina_crc32']:08X}u,",
          f"    .pals_crc = {crcs('paletas_crc32', None)},",
          f"    .page_crc_after = {crcs('pagina_crc32', 'resultado')},",
          f"    .pals_crc_after = {crcs('paletas_crc32', 'resultado')},",
          f"    .pals = {n}_tex_pals, .npals = {len(pals)}u, .runs = {n}_tex_runs, .nruns = {len(runs)}u,",
          f"    .hex = {{{n}_tex_hex_0, {n}_tex_hex_1, {n}_tex_hex_2}},",
          "};", "", "#endif", ""]
    return "\n".join(L)


def cmd_header(fighter, out=None):
    out, edits = out or fighter.header_path, TX.load(fighter.edits_path)
    if edits is None:
        raise RecipeError(f"sem {fighter.edits_path.name} (rode `import`)")
    Path(out).write_text(emit_header(fighter, edits), encoding="utf-8", newline="\n")
    print(f"gerado {out} ({Path(out).stat().st_size} bytes)")
    return 0


# ------------------------------------------------------------------ previa

def final_composite(stock, edits, k):
    """RGBA 256x256 como o jogo terao a roupa: cada texel com a paleta do poligono que o cobre (paleta 0 fora do modelo)."""
    first, _every = raster(stock["polys"])
    out, _state = TX.apply_edits(stock["tims"][k], edits, k)
    page, pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
    px = {}
    for y in range(SIZE):
        for x in range(SIZE):
            v = pals[16 * first.get((x, y), 0) + TX.get_texel(page, x, y)]
            px[(x, y)] = (0, 0, 0, 0) if v == 0 else (*[to8(c) for c in rgb5(v)], 255)
    return px, first


def cmd_preview(fighter, folder, src=None):
    from PIL import Image
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stock, edits, src = load_stock(fighter), TX.load(fighter.edits_path), src or fighter.src_dir
    for k in range(3):
        px, first = final_composite(stock, edits, k)
        final = Image.new("RGBA", (SIZE, SIZE))
        final.putdata([px[(x, y)] for y in range(SIZE) for x in range(SIZE)])
        final.save(folder / f"roupa{k + 1}_final.png")
        def dimmed(im):                              # fora da area do modelo (nenhum poligono usa): escurecido na comparacao
            out = im.convert("RGB")
            for y in range(SIZE):
                for x in range(SIZE):
                    if (x, y) not in first:
                        out.putpixel((x, y), tuple(c // 3 for c in out.getpixel((x, y))))
            return out

        panels = [dimmed(final)]
        src_png = Path(src) / fighter.png_names[k]
        diff = Image.new("RGB", (SIZE, SIZE), (30, 30, 30))
        bad = 0
        if src_png.is_file():
            ref = Image.open(src_png).convert("RGB")
            panels.insert(0, dimmed(ref))
            asked = repaint(fighter, stock, k, png_colors(src_png))
            for (x, y), p in first.items():
                want = tuple(to8(c) for c in rgb5(asked[(x, y)] or 0))
                got = px[(x, y)]
                same = want == got[:3] or (want == (0, 0, 0) and got[:3] == (to8(1),) * 3)
                diff.putpixel((x, y), (60, 160, 60) if same else (255, 0, 0))
                bad += 0 if same else 1
            print(f"roupa {k + 1}: texels do modelo diferentes da entrada (5 bits): {bad} de {len(first)}")
        panels.append(diff)
        sheet = Image.new("RGB", (SIZE * 2 * len(panels) + 10 * (len(panels) - 1), SIZE * 2), (80, 80, 80))
        for i, im in enumerate(panels):
            sheet.paste(im.resize((SIZE * 2, SIZE * 2), Image.NEAREST), (i * (SIZE * 2 + 10), 0))
        sheet.save(folder / f"roupa{k + 1}_comparacao.png")
        print(f"gerado {folder / f'roupa{k + 1}_comparacao.png'} (entrada | final | diferenca; verde = igual, vermelho = diferente; fora do modelo escurecido/preto)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    im, ck, h, pv = (sub.add_parser(n) for n in ("import", "check", "header", "preview"))
    for parser in (im, ck, h, pv):
        parser.add_argument("fighter", choices=sorted(FIGHTERS))
    im.add_argument("folder", nargs="?")
    h.add_argument("out", nargs="?")
    pv.add_argument("folder")
    pv.add_argument("--src", help="pasta dos PNGs de entrada (para a comparacao)")
    args = ap.parse_args(argv)
    fighter = FIGHTERS[args.fighter]
    try:
        if args.cmd == "import":
            return cmd_import(fighter, args.folder)
        if args.cmd == "check":
            return cmd_check(fighter)
        if args.cmd == "header":
            return cmd_header(fighter, args.out)
        return cmd_preview(fighter, args.folder, args.src)
    except (RecipeError, TX.TextureError) as e:
        print("erro:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
