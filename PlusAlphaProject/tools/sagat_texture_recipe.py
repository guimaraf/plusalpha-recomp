#!/usr/bin/env python3
"""Receita da textura propria do Sagat (EX2 Plus 0x16 no slot do Ryu, mod Extra Characters).

O dono do projeto repintou a textura das tres roupas do Sagat (cores mais vivas, musculatura mais marcada) e exportou, do Model View, a
pagina de textura de cada roupa como PNG composto (256x256, 16 cores): cada texel aparece com a paleta do poligono que o cobre. Esta
ferramenta transforma esses PNGs em diferencas sobre os dados que o jogo le do disco do proprio jogador (EX2 Plus), do mesmo jeito do
retoque do rosto e das cores da Evil Sakura: o repositorio guarda so as paletas novas e os indices novos dos texels da area do modelo
(`tools/sagat_texture_edits.json`), nunca a pagina original.

O que muda: so os texels cobertos por poligonos da malha convertida (a mesma rasterizacao do Model View, `raster` em
`tools/model_view/web/app.js`: primeiro poligono que cobre o texel vence a paleta) e as paletas 0..4 de cada roupa (as que o modelo usa).
O que fica como no EX2: os texels que nenhum poligono cobre (metade de baixo da pagina: sprites e marcas) e as paletas 5..15.

Uso:
  python tools/sagat_texture_recipe.py import [pasta]    le sagat_roupa1.png..3.png (padrao local/sagat_texture) e grava o JSON
  python tools/sagat_texture_recipe.py check             confere o JSON contra o disco do EX2 e a malha
  python tools/sagat_texture_recipe.py header [saida.h]  gera extra_mods/extra_characters/sagat/sagat_texture_recipe.h
  python tools/sagat_texture_recipe.py preview pasta     PNGs da textura final e comparacao com os de entrada (pasta fora do Git)

A aplicacao fica em `tools/model_view2/ex2_texture.py` (Python, usada pelo `ex2_to_alpha.build` e pelo Model View) e em
`extra_mods/extra_characters/sagat/sagat_texture.c` (jogo), com paridade testada.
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

import ex2_formats as X  # noqa: E402
import ex2_texture as TX  # noqa: E402
import ex2_to_alpha as T  # noqa: E402
import formats as F  # noqa: E402

EX2_ID, SLOT = 0x16, 0x0C
SRC_DIR = PROJECT / "local" / "sagat_texture"
HEADER_PATH = PROJECT / "extra_mods" / "extra_characters" / "sagat" / "sagat_texture_recipe.h"
PNG_NAMES = ("sagat_roupa1.png", "sagat_roupa2.png", "sagat_roupa3.png")
SIZE = 256
NOPAL = 0xFF
LUMA = (0.3, 0.59, 0.11)


class RecipeError(ValueError):
    pass


# ------------------------------------------------------------------ dados do disco e malha

def load_stock():
    """{"tims": [TIM da roupa k sem a textura propria], "polys": [(uvs, paleta)] na ordem da malha, "pacs": [...]}."""
    exe_a, exe_e = T.read_disc(T.DISC_A, T.EXE_A), T.read_disc(T.DISC_E, T.EXE_E)
    slot_pac = T.read_disc(T.DISC_A, f"PL/P{SLOT:02X}.PAC")
    ex2_pac = T.read_disc(T.DISC_E, X.pac_path(EX2_ID))
    kao = T.read_disc(T.DISC_E, X.kao_name(exe_e, EX2_ID).replace("\\", "/").lstrip("/").split(";")[0])
    pacs = [T.build(slot_pac, exe_a, SLOT, ex2_pac, kao, exe_e, EX2_ID, c, texture=None)[0] for c in range(3)]
    tims = [bytes(pac[struct.unpack_from("<I", pac, 12)[0]:][:TX.PAGE_AT + TX.PAGE_BYTES]) for pac in pacs]   # secao 3
    return {"tims": tims, "polys": mesh_polygons(pacs[0]), "pacs": pacs}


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
            out[(x, y)] = None if a < 128 else (pack15(c5(r), c5(g), c5(b)) or 0x0421)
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


# ------------------------------------------------------------------ import

def build_edits(stock, pngs):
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
        counts, colors = defaultdict(Counter), defaultdict(set)
        for (x, y), p in first.items():
            counts[p][(TX.get_texel(page, x, y), png[(x, y)])] += 1
            colors[p].add(png[(x, y)])
        new_pals, assign = {}, {}
        for p in sorted(colors):
            new_pals[p], assign[p] = plan_palette(list(pals[16 * p:16 * p + 16]), counts[p], colors[p], f"roupa {k + 1}, paleta {p}")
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
        rows = defaultdict(dict)
        for (x, y), p in first.items():
            idx = assign[p][png[(x, y)]]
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
        roupas.append(roupa)
    return {"formato": TX.FORMAT, "ex2_id": EX2_ID, "slot": SLOT, "pagina_crc32": page_crcs.pop(), "roupas": roupas}


def dump_json(edits):
    """Texto estavel: um trecho por linha (diferencas pequenas no git), tudo em ordem fixa."""
    j = lambda o: json.dumps(o, separators=(",", ":"))  # noqa: E731
    lines = [f'{{"formato":{edits["formato"]},"ex2_id":{edits["ex2_id"]},"slot":{edits["slot"]},"pagina_crc32":{edits["pagina_crc32"]},"roupas":[']
    for n, r in enumerate(edits["roupas"]):
        head = {k: r[k] for k in ("paletas_crc32", "paletas", "resultado")}
        lines.append(j(head)[:-1] + ',"trechos":[')
        lines.append(",\n".join(j(t) for t in r["trechos"]))
        lines.append("]}" + ("," if n < len(edits["roupas"]) - 1 else ""))
    lines.append("]}")
    return "\n".join(lines) + "\n"


def cmd_import(folder):
    folder = Path(folder)
    paths = [folder / n for n in PNG_NAMES]
    for p in paths:
        if not p.is_file():
            raise RecipeError(f"falta {p}")
    stock = load_stock()
    edits = build_edits(stock, [png_colors(p) for p in paths])
    TX.EDITS_PATH.write_text(dump_json(edits), encoding="utf-8", newline="\n")
    print(f"gravado {TX.EDITS_PATH} ({TX.EDITS_PATH.stat().st_size} bytes)")
    summary(stock, edits)
    bad = check_edits(stock, TX.load())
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


def check_edits(stock, edits):
    """Lista de falhas (vazia = ok)."""
    bad = []
    first, every = raster(stock["polys"])
    used = set(first.values())
    if (edits["ex2_id"], edits["slot"]) != (EX2_ID, SLOT):
        bad.append("par lutador/slot diferente de (0x16, 0x0C)")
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
                if (v & 0x8000) != (o & 0x8000):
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
                if (x0 + j, y) not in first:
                    bad.append(f"{name}: texel ({x0 + j}, {y}) trocado fora da area do modelo")
                    break
        after_page, after_pals = TX.page_of(out), struct.unpack_from("<256H", out, TX.CLUT_AT)
        if any(after_pals[i] != pals[i] for i in range(16 * 5, 256)):
            bad.append(f"{name}: paletas 5..15 mudaram")
        for y in range(SIZE):
            for x in range(SIZE):
                if (x, y) not in first and TX.get_texel(after_page, x, y) != TX.get_texel(page, x, y):
                    bad.append(f"{name}: texel fora do modelo mudou ({x}, {y})")
                    break
        extra = sum(1 for (x, y), ps in every.items() if len(ps) > 1 and len(
            {after_pals[16 * q + TX.get_texel(after_page, x, y)] for q in ps}) > 1)
        print(f"{name}: borda com mais de uma paleta e cor diferente entre elas: {extra} texels")
    return bad


def cmd_check():
    if not TX.EDITS_PATH.is_file():
        print(f"sem {TX.EDITS_PATH.name}: nada a conferir")
        return 1
    stock, edits = load_stock(), TX.load()
    summary(stock, edits)
    bad = check_edits(stock, edits)
    if HEADER_PATH.is_file():
        if HEADER_PATH.read_text(encoding="utf-8") != emit_header(edits):
            bad.append(f"{HEADER_PATH.name} esta desatualizado (rode `header`)")
        else:
            print(f"{HEADER_PATH.name}: em dia com o JSON")
    else:
        bad.append(f"falta {HEADER_PATH.name} (rode `header`)")
    for b in bad:
        print("FALHA:", b)
    print("textura conferida: OK" if not bad else f"textura com {len(bad)} falha(s)")
    return 0 if not bad else 1


# ------------------------------------------------------------------ cabecalho C

def emit_header(edits):
    L = ["/* Gerado por tools/sagat_texture_recipe.py: nao editar. */",
         "/* Textura propria do Sagat: paletas novas e indices novos dos texels da area do modelo, mais os CRCs que guardam a pagina e",
         "   as paletas originais do EX2 (so numeros; nenhum byte do jogo). Aplicada por sagat_texture.c. */",
         "#ifndef SAGAT_TEXTURE_RECIPE_H",
         "#define SAGAT_TEXTURE_RECIPE_H",
         "",
         "#include <stdint.h>",
         "",
         f"#define SG_TEX_EX2_ID {edits['ex2_id']}u",
         f"#define SG_TEX_SLOT {edits['slot']}u",
         "",
         "typedef struct { uint8_t costume, pal; uint16_t color[16]; } SgTexPal;",
         "typedef struct { uint8_t costume, y, x0; uint16_t len; } SgTexRun;   /* len indices (hex digits of sg_tex_hex[costume], in order) */",
         "",
         f"static const uint32_t sg_tex_page_crc = 0x{edits['pagina_crc32']:08X}u;      /* original 256x256 page */",
         "static const uint32_t sg_tex_pals_crc[3] = {"
         + ", ".join(f"0x{r['paletas_crc32']:08X}u" for r in edits["roupas"]) + "};   /* original 16 palettes of each costume */",
         "static const uint32_t sg_tex_page_crc_after[3] = {"
         + ", ".join(f"0x{r['resultado']['pagina_crc32']:08X}u" for r in edits["roupas"]) + "};",
         "static const uint32_t sg_tex_pals_crc_after[3] = {"
         + ", ".join(f"0x{r['resultado']['paletas_crc32']:08X}u" for r in edits["roupas"]) + "};",
         ""]
    pals = [(k, int(p), c) for k, r in enumerate(edits["roupas"]) for p, c in sorted(r["paletas"].items(), key=lambda kv: int(kv[0]))]
    L.append("static const SgTexPal sg_tex_pals[] = {")
    L += [f"    {{{k}, {p}, {{" + ", ".join(f"0x{v:04X}" for v in c) + "}}," for k, p, c in pals]
    L += ["};", ""]
    runs = [(k, y, x0, len(d)) for k, r in enumerate(edits["roupas"]) for y, x0, d in r["trechos"]]
    L.append("static const SgTexRun sg_tex_runs[] = {")
    line = []
    for k, y, x0, n in runs:
        line.append(f"{{{k},{y},{x0},{n}}}")
        if len(line) == 8:
            L.append("    " + ", ".join(line) + ",")
            line = []
    if line:
        L.append("    " + ", ".join(line) + ",")
    L += ["};", ""]
    for k, r in enumerate(edits["roupas"]):
        digits = "".join(t[2] for t in r["trechos"])
        L.append(f"static const char sg_tex_hex_{k}[] =")
        L += [f'    "{digits[i:i + 120]}"' for i in range(0, len(digits), 120)]
        L[-1] += ";"
    L += ["static const char* const sg_tex_hex[3] = {sg_tex_hex_0, sg_tex_hex_1, sg_tex_hex_2};", "", "#endif", ""]
    return "\n".join(L)


def cmd_header(out):
    edits = TX.load()
    if edits is None:
        raise RecipeError(f"sem {TX.EDITS_PATH.name} (rode `import`)")
    Path(out).write_text(emit_header(edits), encoding="utf-8", newline="\n")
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


def cmd_preview(folder, src=SRC_DIR):
    from PIL import Image
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stock, edits = load_stock(), TX.load()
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
        src_png = Path(src) / PNG_NAMES[k]
        diff = Image.new("RGB", (SIZE, SIZE), (30, 30, 30))
        bad = 0
        if src_png.is_file():
            ref = Image.open(src_png).convert("RGB")
            panels.insert(0, dimmed(ref))
            for (x, y), p in first.items():
                want = png_colors_pixel(ref.getpixel((x, y)))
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


def png_colors_pixel(rgb):
    """RGB 8 bits do PNG -> o RGB 8 bits que o jogo mostra depois dos 5 bits."""
    return tuple(to8(c5(v)) for v in rgb)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    im = sub.add_parser("import")
    im.add_argument("folder", nargs="?", default=str(SRC_DIR))
    sub.add_parser("check")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(HEADER_PATH))
    pv = sub.add_parser("preview")
    pv.add_argument("folder")
    pv.add_argument("--src", default=str(SRC_DIR), help="pasta dos PNGs de entrada (para a comparacao)")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "import":
            return cmd_import(args.folder)
        if args.cmd == "check":
            return cmd_check()
        if args.cmd == "header":
            return cmd_header(args.out)
        return cmd_preview(args.folder, args.src)
    except (RecipeError, TX.TextureError) as e:
        print("erro:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
