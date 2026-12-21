#!/usr/bin/env python3
"""Receita das texturas de roupa trocadas por um PNG pintado (mod "Costumes", plugin explusalpha.costumes).

Cada entrada troca a pagina de textura de UMA roupa de UM lutador do proprio jogo (PAC do disco do jogador) por um PNG de
256x256 e 16 cores (modo "P", 4 bits, como o jogo guarda). A pagina inteira (65536 indices) e substituida pelos indices do PNG
e a paleta do PNG (BGR555) e gravada em todas as paletas que a malha do lutador usa (calculadas pela malha, nao fixas no
codigo); as paletas que a malha nao usa ficam intactas. O repositorio guarda a pagina nova em `tools/costume_textures/*.json`
(o PNG de origem fica fora do Git; so o sha256 dele e registrado) e os CRC32 da pagina e das paletas antes e depois, que o
plugin confere antes de tocar na RAM.

Entradas: C. Jack (id 0x08, PL/P08.PAC), roupa 3 (secao 10 do PAC) = `cjack3`.

Uso:
  python tools/costume_texture_recipe.py import <png> [--entry cjack3]   grava o JSON da entrada
  python tools/costume_texture_recipe.py check [--entry cjack3]          confere o JSON contra o disco do jogo e a malha
  python tools/costume_texture_recipe.py header [saida.h]                gera extra_mods/costume_textures/costume_textures_recipe.h
  python tools/costume_texture_recipe.py preview <pasta> [--entry ...]   PNG final composto e comparacao (pasta fora do Git)

A aplicacao de referencia em Python e `apply(pac, entry)` (usada pelos testes); a do jogo e
`extra_mods/costume_textures/costume_texture.c`, com paridade testada em `tools/tests/test_costume_texture_recipe.py`.
"""
import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS / "model_view"), str(TOOLS)]

FORMAT = 1
SIZE = 256
JSON_DIR = TOOLS / "costume_textures"
HEADER_PATH = PROJECT / "extra_mods" / "costume_textures" / "costume_textures_recipe.h"

# Layout da TIM de uma roupa (secao do PAC): cabecalho 8 + bloco de paleta (12 + 512) + bloco de imagem (12 + 32768).
CLUT_AT = 20
CLUT_BYTES = 512
PAGE_AT = 8 + 12 + CLUT_BYTES + 12
PAGE_BYTES = 0x8000
TIM_BYTES = PAGE_AT + PAGE_BYTES
STRIDE = 128

ENTRIES = {
    "cjack3": {
        "name": "cjack3",
        "fighter": 0x08,
        "pac": "PL/P08.PAC",
        "costume": 3,
        "json": JSON_DIR / "cjack_costume3.json",
        "png": PROJECT.parent / ".reference" / "c.jack" / "CJack_SeuMadruga_Suave_16cores.png",
    },
}


class RecipeError(ValueError):
    pass


# ------------------------------------------------------------------ cores e CRC

def c5(v):
    """8 bits -> 5 bits como o Model View faz na importacao: round(v * 31 / 255)."""
    return (v * 62 + 255) // 510


def to8(v):
    return (v * 255 + 15) // 31


def pack15(r, g, b):
    return r | g << 5 | b << 10


def rgb5(v):
    return v & 31, v >> 5 & 31, v >> 10 & 31


def crc(data):
    return zlib.crc32(bytes(data)) & 0xFFFFFFFF


def section_of(entry):
    import formats as F
    return F.COSTUMES[entry["costume"] - 1]


# ------------------------------------------------------------------ TIM no PAC

def tim_offset(pac, section):
    """Offset da TIM da secao no PAC, conferindo o cabecalho (4 bpp com paleta, paleta 256x1, imagem 64x256 halfwords)."""
    if len(pac) < 4 * (section + 1):
        raise RecipeError("PAC pequeno demais para a tabela de secoes")
    off = struct.unpack_from("<I", pac, 4 * section)[0]
    if off + TIM_BYTES > len(pac):
        raise RecipeError(f"secao {section}: TIM fora do PAC")
    magic, flags, bnum = struct.unpack_from("<III", pac, off)
    cw, ch = struct.unpack_from("<HH", pac, off + 16)
    ibnum = struct.unpack_from("<I", pac, off + 8 + bnum)[0] if bnum == 12 + CLUT_BYTES else 0
    iw, ih = struct.unpack_from("<HH", pac, off + 8 + 12 + CLUT_BYTES + 8) if ibnum else (0, 0)
    if (magic, flags, bnum) != (0x10, 8, 12 + CLUT_BYTES) or cw * ch != 256 or ibnum != 12 + PAGE_BYTES or (iw, ih) != (64, 256):
        raise RecipeError(f"secao {section}: nao e a TIM 4 bpp esperada (paleta 256, imagem 64x256)")
    return off


def tim_parts(pac, section):
    off = tim_offset(pac, section)
    return off + CLUT_AT, off + PAGE_AT


def get_texel(page, x, y):
    b = page[y * STRIDE + (x >> 1)]
    return b >> 4 if x & 1 else b & 15


def page_from_rows(rows):
    out = bytearray(PAGE_BYTES)
    for y, row in enumerate(rows):
        for x in range(0, SIZE, 2):
            out[y * STRIDE + (x >> 1)] = int(row[x], 16) | int(row[x + 1], 16) << 4
    return bytes(out)


def rows_from_page(page):
    return ["".join("%X" % get_texel(page, x, y) for x in range(SIZE)) for y in range(SIZE)]


# ------------------------------------------------------------------ disco e malha

def read_pac(entry):
    import model_view as M
    return M.Library().read(entry["pac"])


def mesh_palettes(pac):
    """Paletas usadas por qualquer poligono texturizado da malha do PAC (calculadas, nao fixas)."""
    import sagat_texture_recipe as S
    return sorted({p for _uvs, p in S.mesh_polygons(pac)})


# ------------------------------------------------------------------ PNG

def png_load(path):
    """(indices[65536], cores[16] BGR555) de um PNG modo P 256x256 com ate 16 cores e sem transparencia."""
    from PIL import Image
    with Image.open(path) as src:
        im = src.copy()
        im.info = dict(src.info)
    if im.mode != "P":
        raise RecipeError(f"{Path(path).name}: o PNG precisa ser indexado (modo P, 16 cores); veio {im.mode}")
    if im.size != (SIZE, SIZE):
        raise RecipeError(f"{Path(path).name}: o PNG precisa ter {SIZE}x{SIZE} (veio {im.size})")
    if "transparency" in im.info:
        raise RecipeError(f"{Path(path).name}: o PNG tem transparencia; a roupa tem de ser opaca")
    idx = bytes(im.tobytes())
    used = sorted(set(idx))
    if len(used) > 16 or used[-1] > 15:
        raise RecipeError(f"{Path(path).name}: o PNG usa {len(used)} cores/indices (maximo 16, indices 0..15); reduza as cores")
    pal = im.getpalette() or []
    colors = []
    for i in range(16):
        if 3 * i + 2 < len(pal):
            r, g, b = pal[3 * i:3 * i + 3]
            colors.append(pack15(c5(r), c5(g), c5(b)))
        else:
            colors.append(0)
    for i in used:
        if colors[i] == 0:
            raise RecipeError(f"{Path(path).name}: a cor do indice {i} vira 0x0000 em 15 bits (transparente no PS1); clareie-a um pouco")
    return idx, colors


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ entrada (dados) e aplicacao de referencia

def build_entry(entry, pac, png_path):
    """Dicionario do JSON a partir do PNG e do PAC do disco."""
    idx, colors = png_load(png_path)
    section = section_of(entry)
    clut_at, page_at = tim_parts(pac, section)
    pals = mesh_palettes(pac)
    if not pals:
        raise RecipeError("a malha nao usa nenhuma paleta")
    page = bytearray(PAGE_BYTES)
    for y in range(SIZE):
        for x in range(0, SIZE, 2):
            page[y * STRIDE + (x >> 1)] = idx[y * SIZE + x] | idx[y * SIZE + x + 1] << 4
    data = {
        "formato": FORMAT, "id": entry["name"], "lutador": entry["fighter"], "pac": entry["pac"],
        "roupa": entry["costume"], "secao": section, "paletas": pals, "cores": colors,
        "pagina_crc32": crc(pac[page_at:page_at + PAGE_BYTES]), "paletas_crc32": crc(pac[clut_at:clut_at + CLUT_BYTES]),
        "resultado": {}, "png_sha256": sha256_file(png_path), "pagina": rows_from_page(bytes(page)),
    }
    out, state = apply_state(pac, data)
    if state != "aplicada":
        raise RecipeError(f"a aplicacao de teste deu {state}")
    clut_at, page_at = tim_parts(out, section)
    data["resultado"] = {"pagina_crc32": crc(out[page_at:page_at + PAGE_BYTES]),
                         "paletas_crc32": crc(out[clut_at:clut_at + CLUT_BYTES])}
    return data


def _patched(pac, data):
    out = bytearray(pac)
    clut_at, page_at = tim_parts(pac, data["secao"])
    out[page_at:page_at + PAGE_BYTES] = page_from_rows(data["pagina"])
    for p in data["paletas"]:
        for k, v in enumerate(data["cores"]):
            struct.pack_into("<H", out, clut_at + 32 * p + 2 * k, v)
    return out


def apply_state(pac, data):
    """(pac, estado): "aplicada", "ja_aplicada" (os CRC de depois ja batem) ou "guarda" (a TIM nao e a original esperada)."""
    section = data["secao"]
    clut_at, page_at = tim_parts(pac, section)
    now = (crc(pac[page_at:page_at + PAGE_BYTES]), crc(pac[clut_at:clut_at + CLUT_BYTES]))
    res = data["resultado"]
    after = (res["pagina_crc32"], res["paletas_crc32"]) if res else None
    if after and now == after:
        return bytes(pac), "ja_aplicada"
    if now != (data["pagina_crc32"], data["paletas_crc32"]):
        return bytes(pac), "guarda"
    out = _patched(pac, data)
    if after and (crc(out[page_at:page_at + PAGE_BYTES]), crc(out[clut_at:clut_at + CLUT_BYTES])) != after:
        return bytes(pac), "guarda"
    return bytes(out), "aplicada"


def apply(pac, data):
    """Referencia em Python da aplicacao do jogo: devolve o PAC com a roupa trocada (ou igual se a guarda recusar)."""
    return apply_state(pac, data)[0]


# ------------------------------------------------------------------ JSON

def dump_json(data):
    """Texto estavel: um campo por linha e uma linha por fileira da pagina."""
    j = lambda o: json.dumps(o, separators=(",", ":"))  # noqa: E731
    keys = ("formato", "id", "lutador", "pac", "roupa", "secao", "paletas", "cores", "pagina_crc32", "paletas_crc32",
            "resultado", "png_sha256")
    lines = ["{" + ",\n".join(f'"{k}":{j(data[k])}' for k in keys) + ',\n"pagina":[']
    lines.append(",\n".join(j(r) for r in data["pagina"]))
    lines.append("]}")
    return "\n".join(lines) + "\n"


def load_json(entry):
    path = entry["json"]
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def entries_for(name):
    if name is None:
        return list(ENTRIES.values())
    if name not in ENTRIES:
        raise RecipeError(f"entrada desconhecida: {name} (conhecidas: {', '.join(ENTRIES)})")
    return [ENTRIES[name]]


def cmd_import(png, name):
    entry = entries_for(name or "cjack3")[0]
    pac = read_pac(entry)
    data = build_entry(entry, pac, png)
    entry["json"].parent.mkdir(parents=True, exist_ok=True)
    entry["json"].write_text(dump_json(data), encoding="utf-8", newline="\n")
    print(f"gravado {entry['json']} ({entry['json'].stat().st_size} bytes)")
    print(f"paletas da malha: {data['paletas']}; cores: {len(set(data['cores']))} distintas")
    print(f"pagina antes {data['pagina_crc32']:08X} / depois {data['resultado']['pagina_crc32']:08X}; "
          f"paletas antes {data['paletas_crc32']:08X} / depois {data['resultado']['paletas_crc32']:08X}")
    bad = check_entry(entry, data, pac)
    for b in bad:
        print("FALHA:", b)
    return 0 if not bad else 1


def check_entry(entry, data, pac):
    """Lista de falhas (vazia = ok)."""
    bad = []
    if data.get("formato") != FORMAT:
        bad.append("formato desconhecido")
    if (data["lutador"], data["pac"], data["roupa"], data["secao"]) != (entry["fighter"], entry["pac"], entry["costume"], section_of(entry)):
        bad.append("lutador/PAC/roupa/secao do JSON diferentes da entrada")
    if len(data["pagina"]) != SIZE or any(len(r) != SIZE or set(r) - set("0123456789ABCDEF") for r in data["pagina"]):
        bad.append("pagina malformada (esperadas 256 fileiras de 256 digitos hex)")
        return bad
    if len(data["cores"]) != 16 or any(not 0 < c < 0x8000 for c in data["cores"] if c) or \
            any(data["cores"][i] == 0 for i in {int(ch, 16) for r in data["pagina"] for ch in set(r)}):
        bad.append("cores invalidas (16 cores de 15 bits; as usadas pela pagina nao podem ser 0x0000)")
    clut_at, page_at = tim_parts(pac, data["secao"])
    if data["pagina_crc32"] != crc(pac[page_at:page_at + PAGE_BYTES]):
        bad.append("a pagina original do disco nao bate com o CRC do JSON (disco diferente?)")
    if data["paletas_crc32"] != crc(pac[clut_at:clut_at + CLUT_BYTES]):
        bad.append("as paletas originais do disco nao batem com o CRC do JSON")
    mesh = mesh_palettes(pac)
    if data["paletas"] != mesh:
        bad.append(f"paletas do JSON {data['paletas']} diferentes das usadas pela malha {mesh}")
    out, state = apply_state(pac, data)
    if state != "aplicada":
        bad.append(f"a aplicacao deu {state}")
        return bad
    c2, p2 = tim_parts(out, data["secao"])
    if (crc(out[p2:p2 + PAGE_BYTES]), crc(out[c2:c2 + CLUT_BYTES])) != (data["resultado"]["pagina_crc32"], data["resultado"]["paletas_crc32"]):
        bad.append("os CRC de depois do JSON nao batem com o resultado da aplicacao")
    if apply_state(out, data) != (out, "ja_aplicada"):
        bad.append("aplicar duas vezes nao e idempotente")
    if out[p2:p2 + PAGE_BYTES] != page_from_rows(data["pagina"]):
        bad.append("a pagina aplicada difere da pagina do JSON")
    want = b"".join(struct.pack("<H", v) for v in data["cores"])
    for p in range(16):
        got, orig = out[c2 + 32 * p:c2 + 32 * p + 32], pac[clut_at + 32 * p:clut_at + 32 * p + 32]
        if got != (want if p in data["paletas"] else orig):
            bad.append(f"paleta {p}: {'nao tem as cores novas' if p in data['paletas'] else 'mudou sem a malha usar'}")
    diff = [i for i in range(len(pac)) if pac[i] != out[i]]
    if diff and not (min(diff) >= clut_at and max(diff) < page_at + PAGE_BYTES):
        bad.append("a aplicacao tocou bytes fora das paletas e da pagina da TIM")
    return bad


def cmd_check(name):
    status = 0
    for entry in entries_for(name):
        data = load_json(entry)
        if data is None:
            print(f"{entry['name']}: sem {entry['json'].name} (rode `import`)")
            status = 1
            continue
        pac = read_pac(entry)
        bad = check_entry(entry, data, pac)
        print(f"{entry['name']}: paletas {data['paletas']}, pagina {data['pagina_crc32']:08X} -> {data['resultado']['pagina_crc32']:08X}, "
              f"paletas {data['paletas_crc32']:08X} -> {data['resultado']['paletas_crc32']:08X}")
        if HEADER_PATH.is_file():
            if HEADER_PATH.read_text(encoding="utf-8") != emit_header([d for d in loaded()]):
                bad.append(f"{HEADER_PATH.name} esta desatualizado (rode `header`)")
            else:
                print(f"{HEADER_PATH.name}: em dia com o JSON")
        else:
            bad.append(f"falta {HEADER_PATH.name} (rode `header`)")
        for b in bad:
            print("FALHA:", b)
        print(f"{entry['name']}: conferida: OK" if not bad else f"{entry['name']}: {len(bad)} falha(s)")
        status |= 1 if bad else 0
    return status


# ------------------------------------------------------------------ cabecalho C

def loaded():
    return [d for d in (load_json(e) for e in ENTRIES.values()) if d is not None]


def emit_header(datas):
    L = ["/* Gerado por tools/costume_texture_recipe.py: nao editar. */",
         "/* Texturas de roupa trocadas: a pagina nova (indices de 4 bits, uma fileira de 256 digitos hex por linha), as cores e as",
         "   paletas que a malha usa, mais os CRC32 que guardam a pagina e as paletas originais do disco e o resultado. Aplicadas por",
         "   costume_texture.c. */",
         "#ifndef COSTUME_TEXTURES_RECIPE_H",
         "#define COSTUME_TEXTURES_RECIPE_H",
         "",
         '#include "costume_texture.h"',
         ""]
    for d in datas:
        n = d["id"]
        L += [f"#define CTX_{n.upper()}_FIGHTER 0x{d['lutador']:02X}u",
              f"#define CTX_{n.upper()}_SECTION {d['secao']}u    /* PAC section of the costume's TIM */",
              "",
              f"static const uint8_t ctx_{n}_pals[] = {{" + ", ".join(str(p) for p in d["paletas"]) + "};",
              f"static const uint16_t ctx_{n}_colors[16] = {{" + ", ".join(f"0x{c:04X}" for c in d["cores"]) + "};",
              f"static const char ctx_{n}_page[256][257] = {{"]
        L += [f'    "{r}",' for r in d["pagina"]]
        L += ["};",
              f"static const CostumeTextureEntry ctx_{n} = {{",
              f"    0x{d['pagina_crc32']:08X}u, 0x{d['paletas_crc32']:08X}u,       /* original page, original 16 palettes */",
              f"    0x{d['resultado']['pagina_crc32']:08X}u, 0x{d['resultado']['paletas_crc32']:08X}u,       /* page and palettes after */",
              f"    ctx_{n}_pals, (uint32_t)sizeof(ctx_{n}_pals), ctx_{n}_colors, ctx_{n}_page,",
              "};",
              ""]
    L += ["#endif", ""]
    return "\n".join(L)


def cmd_header(out):
    datas = loaded()
    if not datas:
        raise RecipeError("nenhum JSON em tools/costume_textures (rode `import`)")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(emit_header(datas), encoding="utf-8", newline="\n")
    print(f"gerado {out} ({Path(out).stat().st_size} bytes)")
    return 0


# ------------------------------------------------------------------ previa

def composite(pac, data):
    """RGBA 256x256 como o jogo mostra a pagina (qualquer paleta usada pela malha: todas iguais)."""
    out = apply(pac, data)
    clut_at, page_at = tim_parts(out, data["secao"])
    page = out[page_at:page_at + PAGE_BYTES]
    pal = struct.unpack_from("<16H", out, clut_at + 32 * data["paletas"][0])
    return [(0, 0, 0, 0) if pal[get_texel(page, x, y)] == 0 else (*[to8(c) for c in rgb5(pal[get_texel(page, x, y)])], 255)
            for y in range(SIZE) for x in range(SIZE)]


def cmd_preview(folder, name):
    from PIL import Image
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for entry in entries_for(name):
        data = load_json(entry)
        if data is None:
            print(f"{entry['name']}: sem JSON")
            return 1
        pac = read_pac(entry)
        px = composite(pac, data)
        final = Image.new("RGBA", (SIZE, SIZE))
        final.putdata(px)
        final.save(folder / f"{entry['name']}_final.png")
        print(f"gerado {folder / (entry['name'] + '_final.png')}")
        if entry["png"].is_file():
            ref = Image.open(entry["png"]).convert("RGB")
            ref_px = list(ref.tobytes()) and [ref.getpixel((x, y)) for y in range(SIZE) for x in range(SIZE)]
            bad = sum(1 for want, got in zip(ref_px, px) if tuple(to8(c5(v)) for v in want) != got[:3])
            print(f"{entry['name']}: texels diferentes do PNG de origem depois dos 5 bits: {bad} de {SIZE * SIZE}")
            if bad:
                return 1
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    im = sub.add_parser("import")
    im.add_argument("png")
    im.add_argument("--entry", default=None)
    ck = sub.add_parser("check")
    ck.add_argument("--entry", default=None)
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(HEADER_PATH))
    pv = sub.add_parser("preview")
    pv.add_argument("folder")
    pv.add_argument("--entry", default=None)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "import":
            return cmd_import(args.png, args.entry)
        if args.cmd == "check":
            return cmd_check(args.entry)
        if args.cmd == "header":
            return cmd_header(args.out)
        return cmd_preview(args.folder, args.entry)
    except (RecipeError, FileNotFoundError) as e:
        print("erro:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
