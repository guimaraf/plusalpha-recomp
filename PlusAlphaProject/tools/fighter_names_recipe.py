#!/usr/bin/env python3
"""Receita dos nomes de lutador da HUD da luta (Sagat, E.Saku, E.Ryu, Hayate, Blanka, Kairi X2).

Na HUD da luta o nome do lutador e um sprite de 48x8 pixels (4bpp) recortado de um atlas: secao 9 de
TEX/EFFT.PAC, TIM 4bpp 256x72 em VRAM (832,392), CLUT (0,496); as coordenadas (u,v) de cada lutador saem da
tabela 0x801AFAF8 do executavel (4 bytes por id: {u,0,v,0}) e sao copiadas para a HUD por quatro `sb`
(0x80112374/0x80112398 no lado 1, 0x80112C44/0x80112C68 no lado 2).

O plugin (`extra_mods/extra_characters/fighter_names/fighter_names.c`) troca esses u/v por uma celula sem uso e envia a arte nova a essa celula da VRAM.
Esta ferramenta le as imagens dos nomes novos (tools/fighter_names/nome_*_48x8.png, PNG indexado 48x8, paleta
= paleta 1 do atlas, indice 15 transparente) e gera `fighter_names_recipe.h` com os pixels em 4bpp (24 bytes por linha
x 8 linhas; pixel par no nibble baixo, como o atlas). O repositorio guarda so essa arte nova; nenhum byte do jogo.

Uso:
  python fighter_names_recipe.py check            confere as imagens (formato, indices) e, com o disco, a paleta e as celulas
  python fighter_names_recipe.py header [saida.h] gera fighter_names_recipe.h
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PROJECT = TOOLS_DIR.parent
NAMES_DIR = TOOLS_DIR / "fighter_names"

W, H = 48, 8
ROW_BYTES = W // 2
IMG_BYTES = ROW_BYTES * H                 # 192
TRANSPARENT = 15
# Ordem do cabecalho: enum FN_SAGAT, FN_ESAKU, FN_ERYU, FN_HAYATE, FN_BLANKA, FN_KAIRI.
IMAGES = (("sagat", "nome_sagat_48x8.png"), ("esaku", "nome_esaku_48x8.png"), ("eryu", "nome_eryu_48x8.png"),
          ("hayate", "nome_hayate_48x8.png"), ("blanka", "nome_blanka_48x8.png"), ("kairi", "nome_kairi_48x8.png"))

# Atlas no disco (para a conferencia opcional).
EFFT_FILE = "TEX/EFFT.PAC"
ATLAS_TIM = 191308
ATLAS_PIXELS = 191852                     # primeiro pixel da imagem 4bpp (128 bytes por linha)
ATLAS_ROW = 128
ATLAS_V0 = 136                            # v da primeira linha do atlas
CLUT_OFFSET = ATLAS_TIM + 8 + 12          # paleta 0; a paleta 1 vem 32 bytes depois
CELL_RYU = (96, 168)                      # celula do nome do Ryu (e do Evil Ryu) no atlas


def read_png(data):
    """Le um PNG indexado (profundidade 1/2/4/8, sem entrelacamento). Devolve (largura, altura, indices, paleta RGB)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("nao e PNG")
    pos, idat, pal, hdr = 8, b"", None, None
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            pal = [tuple(body[i:i + 3]) for i in range(0, n, 3)]
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if hdr is None or pal is None:
        raise ValueError("PNG sem IHDR/PLTE (precisa ser indexado)")
    w, h, depth, ctype, _, _, interlace = hdr
    if ctype != 3 or depth not in (1, 2, 4, 8) or interlace:
        raise ValueError("PNG precisa ser indexado, sem entrelacamento")
    raw = zlib.decompress(idat)
    stride = (w * depth + 7) // 8
    bpp = 1
    out, prev = [], bytearray(stride)
    for y in range(h):
        base = y * (stride + 1)
        ft, line = raw[base], bytearray(raw[base + 1:base + 1 + stride])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                line[i] = (line[i] + a) & 255
            elif ft == 2:
                line[i] = (line[i] + b) & 255
            elif ft == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 255
            elif ft == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else b if pb <= pc else c
                line[i] = (line[i] + pr) & 255
            elif ft != 0:
                raise ValueError("filtro PNG invalido")
        prev = line
        for x in range(w):
            bit = x * depth
            out.append((line[bit >> 3] >> (8 - depth - (bit & 7))) & ((1 << depth) - 1))
    return w, h, out, pal


def load_image(name, directory=NAMES_DIR):
    """Indices de pixel (48*8) e paleta (16 cores RGB) da imagem `name`; levanta ValueError se estiver fora do formato."""
    w, h, px, pal = read_png((directory / name).read_bytes())
    if (w, h) != (W, H):
        raise ValueError(f"{name}: tamanho {w}x{h}, esperado {W}x{H}")
    if len(pal) < 16 or max(px) > 15:
        raise ValueError(f"{name}: precisa de paleta de 16 cores e indices 0..15")
    return px, pal[:16]


def pack_4bpp(px):
    """Pixel par no nibble baixo, 24 bytes por linha, 8 linhas (como o atlas)."""
    return bytes((px[i] & 15) | ((px[i + 1] & 15) << 4) for i in range(0, len(px), 2))


def rgb555_to_rgb(v):
    return tuple(round(((v >> s) & 31) * 255 / 31) for s in (0, 5, 10))


def check(directory=NAMES_DIR, disc=True):
    ok = True
    pals = []
    for key, name in IMAGES:
        try:
            px, pal = load_image(name, directory)
        except (OSError, ValueError) as e:
            print(f"FALHA {name}: {e}")
            ok = False
            continue
        pals.append(pal)
        used = sorted(set(px))
        print(f"{name}: 48x8, indices usados {used}")
    if pals and any(p != pals[0] for p in pals):
        print("FALHA: as paletas das imagens diferem entre si")
        ok = False
    if not disc or not ok:
        return ok
    efft = read_atlas()
    if efft is None:
        print("disco ausente: paleta e celulas do atlas nao conferidas")
        return ok
    clut = struct.unpack_from("<16H", efft, CLUT_OFFSET + 32)
    want = [rgb555_to_rgb(v) for v in clut]
    for i, (a, b) in enumerate(zip(pals[0], want)):
        if i != TRANSPARENT and max(abs(x - y) for x, y in zip(a, b)) > 1:
            print(f"FALHA: cor {i} da paleta {a} difere da paleta 1 do atlas {b}")
            ok = False
    print("paleta das imagens = paleta 1 do atlas (CLUT 0,496): " + ("OK" if ok else "falhou"))
    return ok


def read_atlas():
    sys.path.insert(0, str(TOOLS_DIR))
    try:
        import bloco_b_collector as BC
        iso = BC.build_iso()
    except Exception:
        return None
    return iso.read_file(EFFT_FILE) if iso is not None else None


def cell_pixels(efft, u, v):
    """Indices 4bpp da celula (u,v) do atlas lido do disco (48x8)."""
    out = []
    for r in range(H):
        o = ATLAS_PIXELS + (v + r - ATLAS_V0) * ATLAS_ROW + u // 2
        for b in efft[o:o + ROW_BYTES]:
            out += [b & 15, b >> 4]
    return out


def emit_header(directory=NAMES_DIR):
    out = ["/* Gerado por tools/fighter_names_recipe.py: nao editar. */",
           "/* Nomes de lutador da HUD da luta (48x8, 4bpp, paleta 1 do atlas). Arte nova do jogador; sem bytes do jogo. */",
           "#ifndef FIGHTER_NAMES_RECIPE_H", "#define FIGHTER_NAMES_RECIPE_H", "", "#include <stdint.h>", "",
           f"#define FN_W {W}", f"#define FN_H {H}", f"#define FN_ROW_BYTES {ROW_BYTES}",
           f"#define FN_IMAGE_BYTES {IMG_BYTES}", f"#define FN_COUNT {len(IMAGES)}", "",
           "enum { " + ", ".join(f"FN_{k.upper()}" for k, _ in IMAGES) + " };", "",
           "/* Linha a linha: pixel par no nibble baixo, como a textura do atlas. */",
           f"static const uint8_t fn_images[FN_COUNT][FN_IMAGE_BYTES] = {{"]
    for key, name in IMAGES:
        px, _ = load_image(name, directory)
        data = pack_4bpp(px)
        out.append(f"    /* {name} */ {{")
        for r in range(H):
            out.append("        " + ", ".join(f"0x{b:02X}" for b in data[r * ROW_BYTES:(r + 1) * ROW_BYTES]) + ",")
        out.append("    },")
    out += ["};", "", "#endif", ""]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(PROJECT / "extra_mods" / "extra_characters" / "fighter_names" / "fighter_names_recipe.h"))
    args = ap.parse_args(argv)
    if args.cmd == "check":
        ok = check()
        print("receita conferida: OK" if ok else "receita com falhas")
        return 0 if ok else 1
    if not check(disc=False):
        return 1
    Path(args.out).write_text(emit_header(), encoding="utf-8", newline="\n")
    print(f"gerado {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
