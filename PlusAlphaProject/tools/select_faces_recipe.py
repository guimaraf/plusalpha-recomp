#!/usr/bin/env python3
"""Receita do rosto e do nome dos lutadores extras na tela de selecao do Versus.

Com Select segurado na celula de um lutador extra, a tela mostra o rosto e o nome dele no lugar dos do lutador da
celula. O rosto e um sprite de 48x30 pixels e o nome um sprite de 20 linhas na fonte da propria tela; o plugin
(`extra_mods/extra_characters/select_faces/select_faces.c`) aponta os dois para arte enviada a um canto livre da VRAM.

- **Nomes:** montados no jogo com as letras do atlas de nomes do disco do jogador (`SEL2/CS_SEL.TIM`). A receita guarda
  so as posicoes: de onde sai cada letra, linha a linha, e onde ela entra no nome. Q, V, W e X nao existem no atlas:
  sao desenho do dono do projeto e vao inteiras na receita (`DRAWN`).
- **Rostos:** a base vem dos discos do jogador (miniatura do EX2 para Sagat, Hayate, Blanka e Kairi; a Sakura escurecida para a
  Evil Sakura). O dono do projeto edita o PNG exportado e `import` guarda em `tools/select_faces_edits.json` so os
  pixels que mudaram. O rosto deve olhar para a ESQUERDA: o jogo espelha o do lado 1. A tela tem 512 pixels de
  largura, entao os 48x30 aparecem quadrados.

Uso:
  python select_faces_recipe.py export <pasta>         rostos atuais em PNG 48x30 para editar e a folha ampliada
  python select_faces_recipe.py import <pasta>         le os PNGs editados e regrava select_faces_edits.json
  python select_faces_recipe.py header [saida.h]       gera select_faces_recipe.h
  python select_faces_recipe.py check                  confere o cabecalho, os nomes e as edicoes
  python select_faces_recipe.py preview <saida.png>    nomes e rostos ampliados
Todos precisam dos dois discos. PNGs exportados levam arte do jogo: nao os inclua em commit.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PROJECT = TOOLS_DIR.parent
EDITS_FILE = TOOLS_DIR / "select_faces_edits.json"
HEADER = PROJECT / "extra_mods" / "extra_characters" / "select_faces" / "select_faces_recipe.h"

FACE_W, FACE_H = 48, 30
FIGHTERS = ("esaku", "sagat", "hayate", "blanka", "kairi")  # ordem de XC_EVIL_SAKURA.. em extra_characters.h

FONT_FILE = "SEL2/CS_SEL.TIM"
FONT_PIXELS = 0x38 + 8 + 12 + 512 + 12                     # primeiro pixel do atlas 256x256 de 4 bits
FONT_SIZE = 145400
ROW0, ROWS = 1, 16                                         # as letras ocupam as linhas 1..16 de cada celula de 20
INK = 13                                                   # indices 13..15: contorno suave e miolo; 1: sombra
NAME_ROWS = 17                                             # linhas enviadas: 1..17 (a ultima e so sombra)
SAKURA_FILE, SAKURA_SIZE = "SEL2/BO_DEC.TIM", 88300       # atlas de rostos de 4 bits, 120 bytes por linha
SAKURA_CELL, SAKURA_STRIDE, SAKURA_CLUT = 0x9B14, 120, 0x9920
EX2_FILE, EX2_SIZE = "SEL2/SELFACE.TIM", 58144             # grade de celulas 40x40 de 8 bits, 240 por linha
EX2_CLUT, EX2_PIXELS, EX2_STRIDE = 20, 8 + 0x20C + 12, 240
EX2_CELLS = {"sagat": (1, 3), "hayate": (5, 3), "blanka": (4, 2), "kairi": (0, 0)}
NAME_W = 128                                               # largura maxima do nome em pixels

# letra -> (u, v da celula no atlas, corte da esquerda, corte da direita). Os cortes sao colunas aproximadas sem a
# inclinacao da fonte; None = borda da celula. A costura exata, linha a linha, sai de seam().
GLYPHS = {
    "S": (0, 60, None, 19), "A": (0, 60, 19, 35), "G": (100, 40, None, 31), "T": (100, 120, 20, 30),
    "E": (100, 120, 59, None), "H": (100, 0, 20, 35), "Y": (0, 200, 43, 57), "B": (0, 80, None, 32),
    "L": (0, 80, 32, 45), "N": (0, 220, 56, None), "K": (0, 220, None, 41), ".": (0, 20, 24, 28),
    "SAKURA": (0, 60, None, None),
    "C": (100, 0, None, 19), "I": (0, 140, 69, None), "O": (0, 160, 73, None), "R": (0, 200, None, 43),
    "U": (0, 200, 57, None),
}
# Letras que a fonte do jogo nao tem, desenhadas pelo dono do projeto: linhas 1..16, "#" = 15, "+" = 14, "-" = 13.
TONES = {" ": 0, "-": 13, "+": 14, "#": 15}
DRAWN = {
    "Q": (
        "      +#######+",
        "    -##########+",
        "   +############-",
        "   #############+",
        "  +#####   +#####",
        "  #####     #####",
        "  #####     #####",
        "  ####+    -####+",
        " -####-    +####-",
        " +####     #####",
        " ##### +#######+",
        " #####  +######",
        " #####+--#####+",
        " -############",
        "  +#############",
        "   -######+ +#####",
    ),
    "V": (
        "#####      +#####",
        "#####      #####+",
        "#####     +#####",
        "#####     #####-",
        "#####    +#####",
        "#####    #####-",
        "#####+  +#####",
        "+####+  #####-",
        "-####+ +#####",
        " ##### #####-",
        " ##########+",
        " ##########",
        " #########-",
        " ########+",
        " ########",
        " +######-",
    ),
    "W": (
        "#####   #####    #####",
        "#####   #####   +####+",
        "#####  +#####   #####-",
        "#####  ######   #####",
        "#####  ######  +####+",
        "##### +######  #####-",
        "##### ####### -#####",
        "#####-####### +####+",
        "#####+#######-#####",
        "############+#####+",
        "####### ##########",
        "######+ #########+",
        "######- #########",
        "######  +#######+",
        "#####+  +#######",
        "#####   +######-",
    ),
    "X": (
        "   +#####   #####+",
        "    #####  +#####",
        "    #####+ #####-",
        "    -##########+",
        "     #########",
        "     +#######-",
        "      ######+",
        "      ######",
        "      ######",
        "     +######",
        "     #######+",
        "    #########",
        "   +#########-",
        "  +##### #####",
        " -#####  +####+",
        " #####+   #####",
    ),
    "2": (
        "      +######+",
        "    +#########+",
        "   +####++#####",
        "   #####  -####-",
        "   ####-  +####",
        "          #####",
        "         +####+",
        "        +####+",
        "       +####+",
        "     +#####-",
        "    +####+",
        "   #####-",
        "  #####",
        " ############-",
        "#############",
        "############+",
    ),
}
ART_W = 24                                                 # colunas guardadas por letra desenhada
# nome -> [(letra, ajuste em pixels da distancia para a letra anterior)]
NAMES = {
    "esaku": [("E", 0), (".", 1), ("SAKURA", 1)],
    "sagat": [("S", 0), ("A", 0), ("G", 0), ("A", 0), ("T", 0)],
    "hayate": [("H", 0), ("A", 0), ("Y", 0), ("A", 0), ("T", 0), ("E", 1)],
    "blanka": [("B", 0), ("L", 1), ("A", 0), ("N", 1), ("K", 1), ("A", 0)],
    "kairi": [("K", 0), ("A", 0), ("I", 1), ("R", 1), ("I", 1), ("X", 7), ("2", 0)],
}


def slant(y):
    """Deslocamento da inclinacao da fonte na linha y (as letras andam 1 pixel a cada 5 linhas)."""
    return 3 if y < 3 else 2 if y < 8 else 1 if y < 13 else 0


def font_index(font, u, v):
    if not 0 <= u < 256:
        return 0
    b = font[FONT_PIXELS + v * 128 + u // 2]
    return b >> 4 if u & 1 else b & 15


def seam(font, u, v, column):
    """Corte vertical de menor tinta perto de `column` (sem inclinacao): uma coluna por linha 1..16."""
    reach = range(-4, 5)
    ys = range(ROW0, ROW0 + ROWS)

    def cost(y, d):
        x = column + d + slant(y)
        return max(0, font_index(font, u + x, v + y) - INK + 1) ** 2 + max(
            0, font_index(font, u + x - 1, v + y) - INK + 1) * 0.2 + abs(d) * 0.05
    best, back = {d: cost(ys[0], d) for d in reach}, []
    for y in ys[1:]:
        now, frm = {}, {}
        for d in reach:
            p = min((q for q in (d, d - 1, d + 1) if q in best), key=lambda q: best[q] + abs(q - d) * 0.3)
            now[d], frm[d] = best[p] + abs(p - d) * 0.3 + cost(y, d), p
        back.append(frm)
        best = now
    d = min(best, key=best.get)
    out = [d]
    for frm in reversed(back):
        d = frm[d]
        out.append(d)
    out.reverse()
    return [column + d + slant(y) for d, y in zip(out, ys)]


def glyph_index(font, key, x, row):
    """Indice de cor da coluna x da letra na linha `row` (0..15), do atlas do disco ou do desenho."""
    if key in DRAWN:
        line = DRAWN[key][row]
        return TONES[line[x]] if 0 <= x < len(line) else 0
    u, v = GLYPHS[key][:2]
    return font_index(font, u + x, v + ROW0 + row)


def glyph_spans(font, key):
    """Por linha 1..16: (primeira coluna, fim) da tinta da letra dentro da celula; (0, 0) = linha vazia."""
    if key in DRAWN:
        return [(len(line) - len(line.lstrip()), len(line.rstrip())) for line in DRAWN[key]]
    u, v, left, right = GLYPHS[key]
    lo = seam(font, u, v, left) if left is not None else [0] * ROWS
    hi = seam(font, u, v, right) if right is not None else [100] * ROWS
    out = []
    for i, y in enumerate(range(ROW0, ROW0 + ROWS)):
        ink = [x for x in range(lo[i], hi[i]) if font_index(font, u + x, v + y) >= INK]
        out.append((ink[0], ink[-1] + 1) if ink else (0, 0))
    return out


def layout(font, name):
    """[(letra, x)]: x soma-se a coluna de origem; mais a largura do nome (com a margem da sombra)."""
    items, pen = [], 1
    for key, kern in NAMES[name]:
        spans = glyph_spans(font, key)
        flat = [(a - slant(y), b - slant(y)) for (a, b), y in zip(spans, range(ROW0, ROW0 + ROWS)) if b]
        low, high = min(a for a, _ in flat), max(b for _, b in flat)
        items.append((key, pen + kern - low))
        pen += kern + high - low
    width = pen + 3 + 2                                    # inclinacao da primeira linha e sombra
    return items, width + width % 2


def compose(font, name):
    """Pixels (indices de 4 bits) do nome: NAME_ROWS linhas de `width`. Mesma conta de sf_name() no plugin."""
    items, width = layout(font, name)
    px = [[0] * width for _ in range(NAME_ROWS)]
    for key, dx in items:
        for r, (a, b) in enumerate(glyph_spans(font, key)):
            for x in range(a, b):
                k = glyph_index(font, key, x, r)
                if k >= INK and 0 <= x + dx < width:
                    px[r][x + dx] = max(px[r][x + dx], k)
    ink = [[p >= INK for p in row] for row in px]
    for r in range(NAME_ROWS):
        for x in range(width):
            if not ink[r][x] and any(ink[q][s] for q in range(max(0, r - 2), min(NAME_ROWS, r + 2))
                                     for s in range(max(0, x - 2), min(width, x + 2))):
                px[r][x] = 1
    return px, width


class Sources:
    """Arquivos dos discos do jogador."""

    def __init__(self):
        sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view")]
        import model_view
        lib = model_view.Library()
        self.font = lib.read(FONT_FILE)
        self.sakura = lib.read(SAKURA_FILE)
        self.ex2 = lib.read_ex2(EX2_FILE)
        for name, data, size in ((FONT_FILE, self.font, FONT_SIZE), (SAKURA_FILE, self.sakura, SAKURA_SIZE),
                                 (EX2_FILE, self.ex2, EX2_SIZE)):
            if len(data) != size:
                raise ValueError(f"{name}: tamanho {len(data)}, esperado {size}")


def base_face(src, name):
    """Rosto de partida, 1440 cores de 15 bits com o bit 15 ligado. Mesma conta de sf_base() no plugin."""
    out = []
    if name == "esaku":
        pal = struct.unpack_from("<16H", src.sakura, SAKURA_CLUT)
        for y in range(FACE_H):
            for x in range(FACE_W):
                b = src.sakura[SAKURA_CELL + y * SAKURA_STRIDE + x // 2]
                c = pal[b >> 4 if x & 1 else b & 15]
                out.append(0x8000 | (c & 31) * 3 // 4 | (c >> 5 & 31) * 5 // 8 << 5 | (c >> 10 & 31) * 3 // 4 << 10)
        return out
    col, row = EX2_CELLS[name]
    pal = struct.unpack_from("<256H", src.ex2, EX2_CLUT)
    left, top = col * 40 + 2, row * 40 + 2                 # miolo de 36x36 da celula de 40x40
    for y in range(FACE_H):
        for x in range(FACE_W):
            total = [0, 0, 0]
            for sy in range(6 * y, 6 * y + 6):             # 36 linhas em 30: seis quintos de linha cada
                for sx in range(3 * x, 3 * x + 3):         # 36 colunas em 48: tres quartos de coluna cada
                    c = pal[src.ex2[EX2_PIXELS + (top + sy // 5) * EX2_STRIDE + left + sx // 4]]
                    for k in range(3):
                        total[k] += c >> 5 * k & 31
            r, g, b = ((t + 9) // 18 for t in total)
            out.append(0x8000 | r | g << 5 | b << 10)
    return out


def load_edits(path=EDITS_FILE):
    """{lutador: {posicao: cor de 15 bits}}"""
    raw = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else {}
    out = {n: {int(k): int(v, 16) for k, v in raw.get(n, {}).items()} for n in FIGHTERS}
    if set(raw) - set(FIGHTERS) or any(not (0 <= k < FACE_W * FACE_H and 0 <= v < 0x8000)
                                       for e in out.values() for k, v in e.items()):
        raise ValueError("select_faces_edits.json invalido")
    return out


def face(src, name, edits):
    px = base_face(src, name)
    for k, v in edits[name].items():
        px[k] = 0x8000 | v
    return px


def png_name(name):
    return f"rosto_{name}_{FACE_W}x{FACE_H}.png"


def rgb(c):
    return tuple((v << 3 | v >> 2) for v in (c & 31, c >> 5 & 31, c >> 10 & 31))


def read_png(path):
    from PIL import Image
    with Image.open(path) as im:
        if im.size != (FACE_W, FACE_H):
            raise ValueError(f"{path.name}: {im.size[0]}x{im.size[1]}, esperado {FACE_W}x{FACE_H}")
        raw = im.convert("RGBA").tobytes()
    if any(a != 255 for a in raw[3::4]):
        raise ValueError(f"{path.name}: o rosto preenche o quadro todo; tire a transparencia")
    return [raw[i] >> 3 | raw[i + 1] >> 3 << 5 | raw[i + 2] >> 3 << 10 for i in range(0, len(raw), 4)]


def export(src, folder):
    from PIL import Image
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    edits = load_edits()
    for name in FIGHTERS:
        path = folder / png_name(name)
        if path.exists():
            print(f"{path}: ja existe, nao sobrescrevi")
            continue
        im = Image.new("RGB", (FACE_W, FACE_H))
        im.putdata([rgb(c) for c in face(src, name, edits)])
        im.save(path)
        print(path)


def import_faces(src, folder):
    edits = load_edits()
    for name in FIGHTERS:
        path = Path(folder) / png_name(name)
        if not path.is_file():
            print(f"{name}: sem {path.name}, fica como esta")
            continue
        base = base_face(src, name)
        edits[name] = {i: c for i, (c, b) in enumerate(zip(read_png(path), base)) if c != b & 0x7FFF}
        print(f"{name}: {len(edits[name])} pixels alterados")
    text = ",\n".join(f' "{n}": {{' + ", ".join(f'"{k}": "{v:04X}"' for k, v in e.items()) + "}" for n, e in edits.items())
    EDITS_FILE.write_text("{\n" + text + "\n}\n", encoding="utf-8", newline="\n")


def emit_header(src):
    font, edits, keys = src.font, load_edits(), list(GLYPHS) + list(DRAWN)
    out = ["/* Gerado por tools/select_faces_recipe.py: nao editar. */",
           "/* Rosto e nome dos lutadores extras na selecao do Versus: posicoes das letras no atlas do disco do jogador, as",
           " * letras que a fonte nao tem e os pixels dos rostos, desenhados pelo dono do projeto. Sem bytes do jogo. */",
           "#ifndef SELECT_FACES_RECIPE_H", "#define SELECT_FACES_RECIPE_H", "", "#include <stdint.h>", "",
           f"#define SF_FACE_W {FACE_W}", f"#define SF_FACE_H {FACE_H}", f"#define SF_FONT_SIZE {FONT_SIZE}u",
           f"#define SF_FONT_PIXELS {FONT_PIXELS}u", f"#define SF_INK {INK}", f"#define SF_ROW0 {ROW0}",
           f"#define SF_GLYPH_ROWS {ROWS}", f"#define SF_NAME_ROWS {NAME_ROWS}", f"#define SF_NAME_W {NAME_W}",
           f"#define SF_ART_W {ART_W}",
           f'#define SF_FONT_FILE "{FONT_FILE}"', f'#define SF_SAKURA_FILE "{SAKURA_FILE}"',
           f'#define SF_EX2_FILE "{EX2_FILE}"', f"#define SF_SAKURA_SIZE {SAKURA_SIZE}u",
           f"#define SF_SAKURA_CELL {SAKURA_CELL}u", f"#define SF_SAKURA_STRIDE {SAKURA_STRIDE}u",
           f"#define SF_SAKURA_CLUT {SAKURA_CLUT}u", f"#define SF_EX2_SIZE {EX2_SIZE}u", f"#define SF_EX2_CLUT {EX2_CLUT}u",
           f"#define SF_EX2_PIXELS {EX2_PIXELS}u", f"#define SF_EX2_STRIDE {EX2_STRIDE}u",
           f"#define SF_COUNT {len(FIGHTERS)}", f"#define SF_MAX_LETTERS {max(len(n) for n in NAMES.values())}", "",
           "enum { " + ", ".join(f"SF_{k.upper()}" for k in FIGHTERS) + " };", "",
           "/* art: letra desenhada, indices de cor; 0 = a letra sai do atlas, na celula (u, v). */",
           "typedef struct { uint8_t u, v, span[SF_GLYPH_ROWS][2]; const uint8_t (*art)[SF_ART_W]; } SfGlyph;",
           "typedef struct { uint8_t width, count; struct { uint8_t glyph; int8_t dx; } item[SF_MAX_LETTERS]; } SfName;", ""]
    for key in DRAWN:
        out.append(f"static const uint8_t sf_art_{key.lower()}[SF_GLYPH_ROWS][SF_ART_W] = {{")
        out += ["    {" + ",".join(str(TONES[c]) for c in line) + "}," for line in DRAWN[key]]
        out.append("};")
    out += ["", f"static const SfGlyph sf_glyphs[{len(keys)}] = {{"]
    for key in keys:
        u, v = (0, 0) if key in DRAWN else GLYPHS[key][:2]
        art = f"sf_art_{key.lower()}" if key in DRAWN else "0"
        spans = ", ".join(f"{{{a},{b}}}" for a, b in glyph_spans(font, key))
        out.append(f"    /* {key} */ {{{u}, {v}, {{{spans}}}, {art}}},")
    out += ["};", "", "static const SfName sf_names[SF_COUNT] = {"]
    for name in FIGHTERS:
        items, width = layout(font, name)
        out.append(f"    /* {name} */ {{{width}, {len(items)}, {{"
                   + ", ".join(f"{{{keys.index(k)},{dx}}}" for k, dx in items) + "}},")
    out += ["};", ""]
    out.append("/* Miolo de 36x36 da miniatura do EX2: coluna e linha. */")
    out.append("static const uint16_t sf_ex2_cell[SF_COUNT][2] = {" + ", ".join(
        "{%d, %d}" % tuple(40 * c + 2 for c in EX2_CELLS.get(n, (0, 0))) for n in FIGHTERS) + "};")
    out += ["", "typedef struct { uint16_t at, color; } SfEdit;"]
    for name in FIGHTERS:
        items = [f"{{{k},0x{v:04X}}}" for k, v in sorted(edits[name].items())]
        if items:
            out.append(f"static const SfEdit sf_edits_{name}[{len(items)}] = {{")
            out += ["    " + ",".join(items[i:i + 8]) + "," for i in range(0, len(items), 8)]
            out.append("};")
    out += ["static const struct { const SfEdit* edit; uint32_t count; } sf_edits[SF_COUNT] = {"
            + ", ".join(f"{{sf_edits_{n}, {len(edits[n])}}}" if edits[n] else "{0, 0}" for n in FIGHTERS) + "};",
            "", "#endif", ""]
    return "\n".join(out)


def check(src):
    ok, edits = True, load_edits()
    for name in FIGHTERS:
        _, width = compose(src.font, name)
        print(f"{name}: nome com {width} pixels (maximo {NAME_W}), {len(edits[name])} pixels do rosto editados")
        ok &= width <= NAME_W
    if not HEADER.is_file() or HEADER.read_text(encoding="utf-8") != emit_header(src):
        ok = False
        print("select_faces_recipe.h desatualizado: rode `header`")
    return ok


def preview(src, path):
    from PIL import Image
    scale, sheet = 6, Image.new("RGB", ((NAME_W + 52) * 6, len(FIGHTERS) * 32 * 6), (40, 40, 160))
    tone = {1: (0, 0, 0), 13: (170, 170, 170), 14: (210, 210, 210), 15: (255, 255, 255)}
    for i, name in enumerate(FIGHTERS):
        im = Image.new("RGB", (FACE_W, FACE_H))
        im.putdata([rgb(c) for c in face(src, name, load_edits())])
        sheet.paste(im.resize((FACE_W * scale, FACE_H * scale), 0), (0, i * 32 * scale))
        px, _ = compose(src.font, name)
        for y, row in enumerate(px):
            for x, p in enumerate(row):
                if p:
                    left, top = (52 + x) * scale, (i * 32 + 6 + y) * scale
                    sheet.paste(tone[p], (left, top, left + scale, top + scale))
    sheet.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("header").add_argument("out", nargs="?", default=str(HEADER))
    for name in ("preview", "export", "import"):
        sub.add_parser(name).add_argument("path")
    args = ap.parse_args(argv)
    src = Sources()
    if args.cmd == "check":
        ok = check(src)
        print("receita conferida: OK" if ok else "receita com falhas")
        return 0 if ok else 1
    if args.cmd == "header":
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(emit_header(src), encoding="utf-8", newline="\n")
        print(args.out)
    else:
        {"preview": preview, "export": export, "import": import_faces}[args.cmd](src, args.path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
