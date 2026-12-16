#!/usr/bin/env python3
"""Receita da Evil Sakura (variante da Sakura, id 0x19, com o teleporte do Evil Ryu).

A receita e uma lista de operacoes sobre a RAM do jogo, aplicada por lado depois que o jogo
carrega o PAC e o overlay da Sakura. Ela nao carrega bytes do jogo: as copias vem dos arquivos
do disco do proprio jogador (overlay e PAC do Ryu, PAC da Sakura) e o repositorio guarda so
posicoes, tamanhos, CRCs e as palavras novas (saltos e enderecos calculados por esta ferramenta).

O que a receita faz (lado 1; o lado 2 soma 0x49A00 aos enderecos de overlay e usa a base do PAC
do lado 2):
  - grava, na area livre depois do overlay da Sakura (o overlay tem 0x8000 bytes numa janela de
    0xB800), as tabelas de comando, os parametros, o trecho de decisao e o handler do teleporte
    copiados do overlay do Ryu, com os enderecos ajustados;
  - desvia a rotina de decisao da Sakura para esse trecho, antes do teste do 623+soco (mesma
    posicao do Evil Ryu), e troca a tabela de handlers do estado 0x13 por uma de 14 entradas;
  - acrescenta ao PAC da Sakura as tres animacoes do teleporte (indices 0x30..0x32), copiadas do
    PAC do Ryu, e zera as entradas de caixas de colisao desses ids (como no Ryu);
  - acrescenta quatro animacoes de pose (indices 0x33..0x36): braco cruzado e final do especial
    secreto (Ryu, 0x24 e 0x38 de P0C) e a vitoria de round em duas partes (Kairi, 0x2D e 0x2E de
    P00); remenda os ids que o codigo da Sakura usa nessas cenas e troca o sorteio da pose de
    vitoria por um teste de partida decidida (rotina curta na area livre).

Cores (aplicadas ao PAC logo depois da leitura, antes de a textura ir para a VRAM): a paleta 1 da
secao 4 (efeito do hadouken) e a paleta 0 (Hadouken normal) passam para roxo escuro; as paletas das
tres roupas sao trocadas por versoes mais escuras, com a pele no tom do Evil Ryu, e o interior dos
olhos passa a usar uma cor vermelha, como o Evil Ryu. As cores novas sao calculadas aqui a partir
das paletas da Sakura e gravadas no cabecalho.

Uso:
  python evil_sakura_recipe.py check                 confere a receita contra os arquivos do disco
  python evil_sakura_recipe.py header [saida.h]      gera evil_sakura_recipe.h
  python evil_sakura_recipe.py preview saida.PAC     grava o PAC da Sakura com as cores novas
  python evil_sakura_recipe.py export-face pasta     exporta a textura do rosto para retoque (PNG)
  python evil_sakura_recipe.py import-face arquivo.png   le o retoque e grava evil_sakura_face_edits.json
  python evil_sakura_recipe.py live --port P --side N   aplica pela porta de debug (jogo em luta)
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

OVL_BASE = (0x80043000, 0x8008CA00)        # overlay do lutador, lado 1 / lado 2
PAC_BASE = (0x8004E800, 0x80098200)        # PAC do lutador, lado 1 / lado 2
SIDE_DELTA = OVL_BASE[1] - OVL_BASE[0]     # 0x49A00
OVL_WINDOW = 0xB800                         # 0x8004E800 - 0x80043000
SAKURA_OVL_SIZE = 0x8000

# Arquivos de origem (caminho no disco).
SRC_FILES = {
    "ryu_ovl": "OVL/PL0C_1.OVL",
    "ryu_pac": "PL/P0C.PAC",
    "sak_pac": "PL/P19.PAC",
    "kairi_pac": "PL/P00.PAC",
}
SRC_ORDER = ["ryu_ovl", "ryu_pac", "sak_pac", "kairi_pac"]
SAK_OVL = ("OVL/PL19_1.OVL", "OVL2/PL19_2.OVL")
RYU_OVL2 = "OVL2/PL0C_2.OVL"

# --- Ryu (PL0C_1.OVL, base 0x80043000) -------------------------------------------------------
R_CMD = 0x8004320C          # 4 tabelas de comando do teleporte, 12 bytes cada
R_CMD_LEN = 0x30
R_PARAMS = 0x80043060       # 4 x 16 bytes: duracao, angulo, passo do angulo, velocidade
R_PARAMS_LEN = 0x40
R_SCRIPT = 0x8004336C       # roteiro de velocidade da fase 1: {3, 0xF0}, {0x63, 0}
R_SCRIPT_LEN = 8
R_DECISION = 0x80044D24     # quatro blocos de teste (ids 0xA..0xD), ate 0x80044ED0
R_DECISION_LEN = 0x1AC
R_DECISION_EXIT = 0x80045424
R_HANDLER = 0x80047400      # handler por quadro do teleporte, ate 0x800476C8
R_HANDLER_LEN = 0x2C8
R_SPAWN = 0x800486B4        # cria o objeto de efeito (tipo 0x18 = rastro do teleporte)
R_ANIMS = (0x331, 0x332, 0x333)
R_REC_OFF, R_REC_LEN = 0x2A60, 0x1F8   # registros das animacoes 0x31..0x33 (relativo ao banco)
R_REC = ((0x000, 6), (0x048, 33), (0x168, 15))   # (offset no bloco, quadros)
R_POSE_OFF, R_POSE_LEN = 0x1B327, 0x11A4   # 54 poses de 79 bytes + folga, multiplo de 4

# --- Sakura (PL19_1.OVL) ---------------------------------------------------------------------
S_HOOK = 0x80044BD8         # sw v0,0x10(sp) ; move a0,s0   (inicio do bloco do 623+soco)
S_HOOK_RESUME = 0x80044BE0
S_EXIT = 0x80044ED4         # epilogo da rotina de decisao
S_DISPATCH = 0x80044F00     # lui at ; addiu at,at,lo(tabela de handlers do estado 0x13)
S_HANDLERS = 0x80043224     # 9 entradas (ids 0..8)
S_HANDLERS_N = 9
S_SPAWN = 0x800478B0        # mesma rotina de R_SPAWN
S_ANIMS = (0x330, 0x331, 0x332)
S_ANIM_COUNT = 0x30         # indices 0..0x2F, depois o sentinela 0x08000000
S_REC0_OFF, S_REC0_LEN = 0xC4, 0x100
S_BOX_OLD = (0x1536, 0x154F, 0x1568)   # entradas 0x330..0x332 da tabela de caixas (sem animacao)
PAC_BANK = 0x2C             # indice do banco 3 de animacoes
PAC_W_BOX = 0x1C            # palavra 7 do cabecalho: tabela de caixas por id de animacao
SENTINEL = 0x08000000

# --- Area livre (deslocamento a partir do fim do overlay da Sakura) --------------------------
G_HANDLERS = 0x000          # 14 palavras
G_HANDLERS_N = 14
G_CMD = 0x040
G_PARAMS = 0x070
G_SCRIPT = 0x0B0
G_DECISION = 0x0C0
G_STUB = G_DECISION + R_DECISION_LEN        # 0x26C
G_HANDLER = 0x280
G_REC0 = 0x550
G_RECS = 0x650
G_POSES = 0x850
G_END = G_POSES + R_POSE_LEN

# --- Animacoes de pose novas (indices 0x33..0x36 do banco 3; ids 0x333..0x336) ---------------
# (id novo, fonte, indice na fonte, quadros esperados). Um registro que termina em "salta"
# (0x08000002) tem o operando remapeado para o id novo do registro de destino.
NEW_ANIMS = ((0x333, "ryu_pac", 0x24, 40), (0x334, "ryu_pac", 0x38, 29),
             (0x335, "kairi_pac", 0x2D, 6), (0x336, "kairi_pac", 0x2E, 4))
NEW_FIRST = S_ANIM_COUNT + 3            # indice 0x33
NEW_TOTAL = NEW_FIRST + len(NEW_ANIMS)  # 0x37 = posicao do sentinela
POSE_LEN = 79                           # bytes de uma pose
TERM_STOP, TERM_REPEAT, TERM_JUMP = 0x08000000, 0x08000001, 0x08000002
BOX_WORDS = (0x333, 0x334, 0x335, 0x336)

# Remendos no codigo da Sakura (enderecos do lado 1): (endereco, palavra original, descricao).
# A palavra nova e calculada em _build; `jal` do sorteio passa a chamar a rotina curta.
PATCH_FLASH = 0x800472F4        # ori a1,zero,0x324  -> 0x333
PATCH_FINAL = 0x800475F4        # ori a1,zero,0x325  -> 0x334
PATCH_RAND = 0x800476C8         # jal rand           -> jal rotina curta
PATCH_WIN_FIGHT = 0x800476E4    # ori a1,zero,0x315  -> 0x333
PATCH_WIN_ROUND = 0x800476FC    # ori a1,zero,0x316  -> 0x335
PATCH_WIN_TRIGGER = 0x800477D8  # ori v0,zero,0x32E  -> 0x336
RAND_FUNC = 0x801938B0
PATCHES_OLD = {PATCH_FLASH: 0x34050324, PATCH_FINAL: 0x34050325, PATCH_RAND: 0x0C064E2C,
               PATCH_WIN_FIGHT: 0x34050315, PATCH_WIN_ROUND: 0x34050316,
               PATCH_WIN_TRIGGER: 0x3402032E}
MATCH_STATE = 0x801D39E4        # lhu: bit 0x400 = partida decidida
MATCH_DECIDED_SHIFT = 10

TELEPORT_IDS = (0xA, 0xB, 0xC, 0xD)

# --- Cores --------------------------------------------------------------------------------------
PAL_SECTIONS = (3, 9, 10)   # uma secao TIM por cor de roupa
PAL_COUNT = 6               # paletas 0..5 de 16 cores; as outras estao zeradas
# Rampa de pele: Ryu -> Evil Ryu (P0C x P12), estendida um passo em cada ponta para a Sakura.
SKIN_MAP = {0x3EDF: 0x261F, 0x329F: 0x1DDF, 0x2A5F: 0x159D, 0x221F: 0x0D5B, 0x1DDD: 0x0938,
            0x159B: 0x0915, 0x0D59: 0x08D2, 0x0913: 0x0490, 0x048C: 0x004B}
EYE_INDEX = 15              # paleta 0, indice 15: repete a cor do indice 10 e nao aparece no rosto
EYE_RED = 0x001D            # vermelho dos olhos do Evil Ryu
EYE_ROWS = range(38, 48)
EYE_COLUMNS = ((7, 34), (62, 91))
EYE_FILL = (0, 10)          # branco do olho e iris: o trecho entre o primeiro e o ultimo vira vermelho
SCALE_HEADBAND = 0.14       # faixa da testa: preta, como a do Evil Ryu
SCALE_WHITE = 0.30          # blusa branca: cinza escuro, como o gi do Evil Ryu
SCALE_HAIR = 0.75
SCALE_OTHER = 0.55
# Retoque manual do rosto: texels trocados a mao, [linha, x0, x1, indice], sobre a pagina ja com os
# olhos preenchidos. Gravado por `import-face`; so posicoes e indices de paleta.
FACE_EDITS_PATH = TOOLS_DIR / "evil_sakura_face_edits.json"
FACE_BOX = (104, 72)        # largura e altura da regiao do rosto na pagina (igual nas tres roupas)
# Efeito do hadouken: secao 4 do PAC (TIM 4 bpp). A paleta 0 e a do Hadouken normal e a paleta 1 (azul)
# e a do Super (236236+P); as duas (16 cores cada) recebem as mesmas cores roxo escuro, derivadas
# indice a indice da paleta 1 azul.
FX_SECTION = 4
FX_PALS = (0, 1)
FX_BASE_PAL = 1             # paleta azul usada como base de luminancia
FX_CRCS = {0: 0xD9738A8C, 1: 0xA7998CFC}   # CRC32 das 16 cores originais de cada paleta
# Ancoras do degrade roxo: (luminancia 0..1, (R, G, B) em 5 bits). Ajuste aqui o tom.
FX_STOPS = ((0.00, (2, 0, 4)), (0.30, (6, 0, 12)), (0.62, (11, 1, 20)), (0.85, (14, 3, 24)), (1.00, (18, 6, 28)))
FX_LUM_WEIGHTS = (0.3, 0.59, 0.11)
FX_LUM_MAX = 26.2           # luminancia da cor mais clara da paleta azul (normaliza para 0..1)
# Calculado a partir da paleta 1 da Sakura com FX_STOPS (conferido no `check`).
FX_EXPECTED = (0x0000, 0x9803, 0x9C03, 0xA004, 0xA004, 0xA805, 0xAC06, 0xB807, 0xB807, 0xBC08,
               0xC008, 0xC429, 0xD42C, 0xDC4D, 0xE890, 0xF0D2)
EVIL_RYU_PAC = "PL/P12.PAC"
EVIL_RYU_SECTION = 9        # roupa em que o jogo mostra o Evil Ryu


def tim_layout(pac, sec):
    """(offset da CLUT, offset dos pixels, bytes por linha) de uma secao TIM 4 bpp do PAC."""
    off = u32(pac, 4 * sec)
    if u32(pac, off) != 0x10 or u32(pac, off + 4) != 8:
        raise ValueError(f"secao {sec} nao e TIM 4 bpp com CLUT")
    clut_len = u32(pac, off + 8)
    img = off + 8 + clut_len
    width_words = struct.unpack_from("<H", pac, img + 8)[0]
    return off + 20, img + 12, width_words * 2


def evil_color(pal, idx, v):
    if v == 0:
        return 0
    stp, c = v & 0x8000, v & 0x7FFF
    if pal == 0 and idx == EYE_INDEX:
        return EYE_RED
    if c in SKIN_MAP:
        return SKIN_MAP[c] | stp
    rgb = [c & 31, c >> 5 & 31, c >> 10 & 31]
    mx, mn = max(rgb), min(rgb)
    if pal == 0 and idx in (0, 11, 12):
        k = SCALE_HEADBAND
    elif mx >= 20 and (mx - mn) / mx < 0.25:
        k = SCALE_WHITE
    elif pal == 4 and idx < 10:
        k = SCALE_HAIR
    else:
        k = SCALE_OTHER
    r, g, b = (int(x * k + 0.5) for x in rgb)
    out = r | g << 5 | b << 10
    if out == 0 and not stp:
        out = 0x0421                       # 0x0000 seria transparente
    return out | stp


def fx_color(v):
    """Hadouken roxo escuro: a luminancia da cor azul `v` e mapeada no degrade FX_STOPS;
    transparente (0) e bit STP preservados."""
    if v == 0:
        return 0
    stp = v & 0x8000
    r, g, b = v & 31, v >> 5 & 31, v >> 10 & 31
    wr, wg, wb = FX_LUM_WEIGHTS
    lum = (wr * r + wg * g + wb * b) / FX_LUM_MAX
    out = FX_STOPS[-1][1]
    for (t0, c0), (t1, c1) in zip(FX_STOPS, FX_STOPS[1:]):
        if lum <= t1:
            f = (lum - t0) / (t1 - t0)
            out = tuple(round(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
            break
    return stp | out[0] | out[1] << 5 | out[2] << 10


def eye_spans(pac):
    """[(linha, x0, x1)] do interior dos olhos na pagina de textura (igual nas tres roupas)."""
    _clut, pix, stride = tim_layout(pac, PAL_SECTIONS[0])
    spans = []
    for y in EYE_ROWS:
        row = pac[pix + y * stride:pix + (y + 1) * stride]
        texel = lambda x: (row[x >> 1] >> 4) if x & 1 else (row[x >> 1] & 15)   # noqa: E731
        for lo, hi in EYE_COLUMNS:
            xs = [x for x in range(lo, hi + 1) if texel(x) in EYE_FILL]
            if xs:
                spans.append((y, xs[0], xs[-1]))
    return spans


def face_edits():
    import json
    if not FACE_EDITS_PATH.is_file():
        return []
    return [tuple(e) for e in json.loads(FACE_EDITS_PATH.read_text(encoding="utf-8"))["edits"]]


def pac_ops(files):
    """Operacoes sobre o PAC (deslocamentos a partir da base do PAC, iguais nos dois lados):
       ("pal", offset, quantidade, primeira cor em `colors`, crc32 das cores originais)
       ("nib", offset da linha, x0, x1, indice)"""
    pac = files["sak_pac"]
    ops, colors = [], []
    spans = eye_spans(pac)
    for sec in PAL_SECTIONS:
        clut, pix, stride = tim_layout(pac, sec)
        n = PAL_COUNT * 16
        old = struct.unpack_from(f"<{n}H", pac, clut)
        ops.append(("pal", clut, n, len(colors), zlib.crc32(pac[clut:clut + 2 * n]) & 0xFFFFFFFF))
        colors += [evil_color(i // 16, i % 16, v) for i, v in enumerate(old)]
        for y, x0, x1 in spans:
            ops.append(("nib", pix + y * stride, x0, x1, EYE_INDEX))
        for y, x0, x1, idx in face_edits():
            ops.append(("nib", pix + y * stride, x0, x1, idx))
    clut, _pix, _stride = tim_layout(pac, FX_SECTION)
    base = struct.unpack_from("<16H", pac, clut + 32 * FX_BASE_PAL)
    for pal in FX_PALS:
        off = clut + 32 * pal
        ops.append(("pal", off, 16, len(colors), zlib.crc32(pac[off:off + 32]) & 0xFFFFFFFF))
        colors += [fx_color(v) for v in base]
    return ops, colors


def rgb888(v):
    return tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10))


def page_indices(pac, sec):
    _clut, pix, stride = tim_layout(pac, sec)
    rows = []
    for y in range(256):
        row = pac[pix + y * stride:pix + (y + 1) * stride]
        rows.append([(b >> 4) if x & 1 else (b & 15) for x in range(256) for b in (row[x >> 1],)])
    return rows


def palette0(pac, sec):
    clut, _pix, _stride = tim_layout(pac, sec)
    return [rgb888(v) for v in struct.unpack_from("<16H", pac, clut)]


def export_face(files, out_dir):
    """PNGs indexados (256x256, 16 cores da paleta 0) para retoque do rosto, mais uma comparacao
    ampliada. A pagina inteira sai com a paleta do rosto; fora do rosto as cores nao valem."""
    from PIL import Image
    import bloco_b_collector as BC
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    iso = BC.build_iso()
    evil_ryu = iso.read_file(EVIL_RYU_PAC)
    sources = (("evil_sakura_rosto_EDITAR.png", apply_pac_ops(files, files["sak_pac"]), PAL_SECTIONS[0]),
               ("evil_ryu_referencia.png", evil_ryu, EVIL_RYU_SECTION),
               ("sakura_original.png", files["sak_pac"], PAL_SECTIONS[0]))
    images = []
    for name, pac, sec in sources:
        im = Image.new("P", (256, 256))
        pal = palette0(pac, sec)
        im.putpalette([c for rgb in pal for c in rgb] + [0] * (768 - 48))
        im.putdata([v for row in page_indices(pac, sec) for v in row])
        im.save(out / name)
        images.append(im.convert("RGB").crop((0, 0) + FACE_BOX).resize((FACE_BOX[0] * 8, FACE_BOX[1] * 8), Image.NEAREST))
        print(f"gerado {out / name}")
    sheet = Image.new("RGB", (images[0].width * 3 + 40, images[0].height), (40, 40, 40))
    for i, im in enumerate(images):
        sheet.paste(im, (i * (im.width + 20), 0))
    sheet.save(out / "comparacao_x8_evil_sakura__evil_ryu__sakura.png")
    print(f"gerado {out / 'comparacao_x8_evil_sakura__evil_ryu__sakura.png'}")


def import_face(files, png):
    """Compara o PNG retocado com a pagina Evil sem retoque e grava os texels trocados."""
    from PIL import Image
    import json
    FACE_EDITS_PATH.unlink(missing_ok=True)                 # a base e a pagina sem retoque
    base_pac = apply_pac_ops(files, files["sak_pac"])
    base, pal = page_indices(base_pac, PAL_SECTIONS[0]), palette0(base_pac, PAL_SECTIONS[0])
    im = Image.open(png)
    if im.size != (256, 256):
        raise SystemExit(f"o PNG precisa ter 256x256 (veio {im.size}); nao redimensione a imagem")
    rgb = im.convert("RGB").load()
    w, h = FACE_BOX
    edits, unknown = [], []
    for y in range(h):
        x = 0
        while x < w:
            color = rgb[x, y]
            if color == pal[base[y][x]]:                     # texel igual (vale tambem para cores repetidas)
                x += 1
                continue
            if color not in pal:
                unknown.append((x, y, color))
                x += 1
                continue
            idx, x0 = pal.index(color), x
            while x + 1 < w and rgb[x + 1, y] == color and rgb[x + 1, y] != pal[base[y][x + 1]]:
                x += 1
            edits.append([y, x0, x, idx])
            x += 1
    if unknown:
        for x, y, color in unknown[:12]:
            print(f"cor fora da paleta em x={x} y={y}: {color}")
        raise SystemExit(f"{len(unknown)} texels com cor que nao esta nas 16 da paleta do rosto; use so essas cores")
    outside = sum(1 for y in range(256) for x in range(256)
                  if (x >= w or y >= h) and rgb[x, y] != pal[base[y][x]])
    if edits:
        FACE_EDITS_PATH.write_text(json.dumps({"edits": edits}, separators=(",", ":")) + "\n", encoding="utf-8")
    texels = sum(e[2] - e[1] + 1 for e in edits)
    print(f"{texels} texels retocados em {len(edits)} trechos" + (f"; {outside} mudancas fora do rosto ignoradas" if outside else ""))
    return edits


def apply_pac_ops(files, pac):
    ops, colors = pac_ops(files)
    out = bytearray(pac)
    for op in ops:
        if op[0] == "pal":
            _, off, n, first, _crc = op
            struct.pack_into(f"<{n}H", out, off, *colors[first:first + n])
        else:
            _, row, x0, x1, idx = op
            for x in range(x0, x1 + 1):
                b = out[row + (x >> 1)]
                out[row + (x >> 1)] = (b & 0x0F | idx << 4) if x & 1 else (b & 0xF0 | idx)
    return bytes(out)


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def hi_lo(addr):
    lo = addr & 0xFFFF
    hi = (addr >> 16) + (1 if lo & 0x8000 else 0)
    return hi & 0xFFFF, lo


def j_word(target, link=False):
    return (0x0C000000 if link else 0x08000000) | ((target >> 2) & 0x03FFFFFF)


def lui(rt, imm):
    return 0x3C000000 | (rt << 16) | imm


def addiu(rt, rs, imm):
    return 0x24000000 | (rs << 21) | (rt << 16) | imm


def ori(rt, rs, imm):
    return 0x34000000 | (rs << 21) | (rt << 16) | imm


AT, V0, A0, A1, A2, SP, S0 = 1, 2, 4, 5, 6, 29, 16


def bank_offsets(pac):
    """Entradas do indice do banco 3 (relativas ao banco), ate o sentinela."""
    out, i = [], 0
    while True:
        v = u32(pac, PAC_BANK + 4 * i)
        if v >= SENTINEL:
            return out
        out.append(v)
        i += 1


def anim_geometry(pac, idx):
    """Registro de animacao `idx` de um PAC: posicao no arquivo, quadros, terminador, bloco de poses."""
    rec = PAC_BANK + bank_offsets(pac)[idx]
    n = struct.unpack_from("<H", pac, rec)[0]
    term = u32(pac, rec + 8 + 8 * (n + 1) + 4)
    jump = term == TERM_JUMP
    length = 8 + 8 * (n + 2) + (8 if jump else 0)
    poses = [u32(pac, rec + 8 + 8 * k + 4) for k in range(n + 1)]
    lo = min(poses)
    plen = (max(poses) + POSE_LEN - lo + 3) & ~3
    if PAC_BANK + lo + plen > len(pac) or rec + length > len(pac):
        raise ValueError(f"animacao 0x{idx:X} passa do fim do arquivo")
    return {"rec": rec, "n": n, "term": term, "jump": jump, "len": length, "lo": lo, "plen": plen,
            "target": (u32(pac, rec + 8 + 8 * (n + 2) + 4) if jump else None)}


def new_layout(files):
    """Posicao (a partir do fim do overlay) de cada bloco novo: poses, registro e rotina curta."""
    off, out = G_END, []
    for aid, src, sidx, frames in NEW_ANIMS:
        g = anim_geometry(files[src], sidx)
        if g["n"] != frames:
            raise ValueError(f"animacao 0x{aid:X}: {g['n']} quadros em vez de {frames}")
        g = dict(g, id=aid, src=src, sidx=sidx, poses_at=off)
        off += g["plen"]
        g["rec_at"] = off
        off += (g["len"] + 3) & ~3
        out.append(g)
    return out, off, off + 20           # (blocos, inicio da rotina curta, fim)


def win_stub():
    """v0 = 1 se a partida nao esta decidida (vitoria de round), 0 se esta (vitoria da luta)."""
    hi, lo = hi_lo(MATCH_STATE)
    return (lui(V0, hi),
            0x94000000 | (V0 << 21) | (V0 << 16) | lo,              # lhu v0,lo(v0)
            (V0 << 16) | (V0 << 11) | (MATCH_DECIDED_SHIFT << 6) | 2,  # srl v0,v0,10
            0x03E00008,                                              # jr ra
            0x38000000 | (V0 << 21) | (V0 << 16) | 1)               # xori v0,v0,1 (delay slot)


class Recipe:
    """Operacoes de um lado. Cada op e uma tupla:
       ("copy", fonte, offset, tamanho, destino, crc32)
       ("ramcopy", origem, tamanho, destino)            copia RAM -> RAM (palavras)
       ("w32", endereco, novo, antigo|None)             antigo confere o estado sem o mod
       ("rebase", endereco, quantidade, delta)          soma delta a `quantidade` palavras, passo 8
    """

    def __init__(self, side, files):
        self.side = side
        self.files = files
        self.ops = []
        self.d = SIDE_DELTA * side
        self.gap = OVL_BASE[side] + SAKURA_OVL_SIZE
        self.pac = PAC_BASE[side]
        self.bank = self.pac + PAC_BANK
        self._build()

    # helpers ------------------------------------------------------------------------------
    def g(self, off):
        return self.gap + off

    def copy(self, src, off, length, dst):
        data = self.files[src][off:off + length]
        if len(data) != length:
            raise ValueError(f"copia fora do arquivo {src}: 0x{off:X}+0x{length:X}")
        self.ops.append(("copy", src, off, length, dst, zlib.crc32(data) & 0xFFFFFFFF))

    def w32(self, addr, new, old=None):
        self.ops.append(("w32", addr, new & 0xFFFFFFFF, old))

    def pair(self, addr, reg, target, src_reg=None):
        """lui reg,hi ; addiu reg,reg,lo em addr e addr+4."""
        h, lo = hi_lo(target)
        self.w32(addr, lui(reg, h))
        self.w32(addr + 4, addiu(reg, reg, lo))

    # receita ------------------------------------------------------------------------------
    def _build(self):
        ro = lambda a: a - OVL_BASE[0]          # endereco do Ryu -> offset no arquivo  # noqa: E731
        sak = self.files["sak_ovl"][self.side]

        # 1. Dados do teleporte.
        self.copy("ryu_ovl", ro(R_CMD), R_CMD_LEN, self.g(G_CMD))
        self.copy("ryu_ovl", ro(R_PARAMS), R_PARAMS_LEN, self.g(G_PARAMS))
        self.copy("ryu_ovl", ro(R_SCRIPT), R_SCRIPT_LEN, self.g(G_SCRIPT))

        # 2. Trecho de decisao (quatro blocos) + volta para a rotina da Sakura.
        dec = self.g(G_DECISION)
        self.copy("ryu_ovl", ro(R_DECISION), R_DECISION_LEN, dec)
        for k, pos in enumerate((0x10, 0x78, 0xE4, 0x150)):
            self.pair(dec + pos, A2, self.g(G_CMD) + 12 * k)
        for pos in (0x60, 0xCC, 0x138, 0x1A4):
            self.w32(dec + pos, j_word(S_EXIT + self.d))
        stub = self.g(G_STUB)
        self.w32(stub + 0, ori(V0, 0, 2))                    # ori v0,zero,2
        self.w32(stub + 4, 0xAFA20010)                       # sw v0,0x10(sp)
        self.w32(stub + 8, j_word(S_HOOK_RESUME + self.d))
        self.w32(stub + 12, 0x02002021)                      # move a0,s0

        # 3. Handler por quadro.
        h = self.g(G_HANDLER)
        self.copy("ryu_ovl", ro(R_HANDLER), R_HANDLER_LEN, h)
        for pos in (0x30, 0x44):
            self.w32(h + pos, j_word(h + 0x278))
        for pos in (0x1E8, 0x270):
            self.w32(h + pos, j_word(h + 0x2B4))
        self.pair(h + 0xE0, A1, self.g(G_SCRIPT))
        for k, pos in enumerate((0x138, 0x15C, 0x188, 0x1A0)):
            self.pair(h + pos, AT, self.g(G_PARAMS) + 4 * k)
        self.w32(h + 0x1E0, j_word(S_SPAWN + self.d, link=True))
        for pos, anim in ((0xD0, S_ANIMS[0]), (0x104, S_ANIMS[0]), (0x1C8, S_ANIMS[1]),
                          (0x260, S_ANIMS[2])):
            self.w32(h + pos, ori(A1, 0, anim))

        # 4. Tabela de handlers do estado 0x13: 9 da Sakura + teleporte nos ids 0xA..0xD.
        tab = self.g(G_HANDLERS)
        self.ops.append(("ramcopy", S_HANDLERS + self.d, S_HANDLERS_N * 4, tab))
        self.w32(tab + 9 * 4, u32(sak, S_HANDLERS - OVL_BASE[0]))      # id 9: sem uso
        for i in TELEPORT_IDS:
            self.w32(tab + i * 4, h)

        # 5. Animacoes: registro 0 da Sakura sai do lugar para o indice crescer tres entradas.
        self.copy("sak_pac", PAC_BANK + S_REC0_OFF, S_REC0_LEN, self.g(G_REC0))
        self.copy("ryu_pac", PAC_BANK + R_REC_OFF, R_REC_LEN, self.g(G_RECS))
        self.copy("ryu_pac", PAC_BANK + R_POSE_OFF, R_POSE_LEN, self.g(G_POSES))
        delta = (self.g(G_POSES) - self.bank - R_POSE_OFF) & 0xFFFFFFFF
        for off, frames in R_REC:
            self.ops.append(("rebase", self.g(G_RECS) + off + 8 + 4, frames + 1, delta))

        # 5b. Quatro animacoes de pose (Ryu e Kairi): poses, registro com terminador (e operando
        # de salto), ponteiros das poses rebaseados.
        layout, stub_off, _end = new_layout(self.files)
        new_idx = {(a["src"], a["sidx"]): NEW_FIRST + k for k, a in enumerate(layout)}
        for a in layout:
            dst_poses, dst_rec = self.g(a["poses_at"]), self.g(a["rec_at"])
            self.copy(a["src"], PAC_BANK + a["lo"], a["plen"], dst_poses)
            self.copy(a["src"], a["rec"], a["len"], dst_rec)
            delta = (dst_poses - self.bank - a["lo"]) & 0xFFFFFFFF
            self.ops.append(("rebase", dst_rec + 8 + 4, a["n"] + 1, delta))
            if a["jump"]:
                tgt = (a["src"], a["target"] & 0xFF)
                self.w32(dst_rec + 8 + 8 * (a["n"] + 2) + 4, 0x300 | new_idx[tgt], None)
        for k, word in enumerate(win_stub()):
            self.w32(self.g(stub_off) + 4 * k, word)

        # 6. Remendos no que o jogo carregou (so depois de a area livre estar pronta).
        rel = lambda a: (a - self.bank) & 0xFFFFFFFF   # noqa: E731
        box = self.pac + u32(self.files["sak_pac"], PAC_W_BOX)
        for k in range(3):
            self.w32(box + (S_ANIMS[k] & 0x3FF) * 4, 0, S_BOX_OLD[k])
        sak_pac = self.files["sak_pac"]
        for bid in BOX_WORDS:               # ids novos sem caixas, como no Ryu (guarda: valor do disco)
            self.w32(box + (bid & 0x3FF) * 4, 0, u32(sak_pac, u32(sak_pac, PAC_W_BOX) + (bid & 0x3FF) * 4))
        for k, a in enumerate(layout):
            self.w32(self.bank + (NEW_FIRST + k) * 4, rel(self.g(a["rec_at"])), None)
        self.w32(self.bank + NEW_TOTAL * 4, SENTINEL, None)
        for k, (off, _frames) in enumerate(R_REC):
            self.w32(self.bank + (S_ANIM_COUNT + k) * 4, rel(self.g(G_RECS) + off), None)
        self.w32(self.bank, rel(self.g(G_REC0)), S_REC0_OFF)
        o = S_DISPATCH - OVL_BASE[0]
        hh, lo = hi_lo(tab)
        self.w32(S_DISPATCH + self.d, lui(AT, hh), u32(sak, o))
        self.w32(S_DISPATCH + self.d + 4, addiu(AT, AT, lo), u32(sak, o + 4))
        o = S_HOOK - OVL_BASE[0]
        self.w32(S_HOOK + self.d + 4, 0, u32(sak, o + 4))                  # nop no delay slot
        self.w32(S_HOOK + self.d, j_word(dec), u32(sak, o))
        # Cenas de pose: ids novos e o teste de partida decidida no lugar do sorteio.
        for addr, anim_id in ((PATCH_FLASH, 0x333), (PATCH_FINAL, 0x334), (PATCH_WIN_FIGHT, 0x333),
                              (PATCH_WIN_ROUND, 0x335)):
            old = u32(sak, addr - OVL_BASE[0])
            self.w32(addr + self.d, ori(A1, 0, anim_id), old)
        old = u32(sak, PATCH_WIN_TRIGGER - OVL_BASE[0])
        self.w32(PATCH_WIN_TRIGGER + self.d, ori(V0, 0, 0x336), old)
        old = u32(sak, PATCH_RAND - OVL_BASE[0])
        self.w32(PATCH_RAND + self.d, j_word(self.g(stub_off), link=True), old)

    # aplicacao sobre uma imagem de memoria (dict endereco -> bytearray) ---------------------
    def apply(self, mem):
        for op in self.ops:
            if op[0] == "copy":
                _, src, off, length, dst, crc = op
                data = self.files[src][off:off + length]
                assert zlib.crc32(data) & 0xFFFFFFFF == crc
                mem.write(dst, data)
            elif op[0] == "ramcopy":
                _, src, length, dst = op
                mem.write(dst, mem.read(src, length))
            elif op[0] == "w32":
                _, addr, new, old = op
                cur = mem.r32(addr)
                if old is not None and cur not in (old, new):
                    raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{cur:08X}, esperado 0x{old:08X}")
                mem.w32(addr, new)
            elif op[0] == "rebase":
                _, addr, count, delta = op
                for k in range(count):
                    mem.w32(addr + 8 * k, (mem.r32(addr + 8 * k) + delta) & 0xFFFFFFFF)


class Mem:
    """Imagem esparsa: regioes (base, bytearray)."""

    def __init__(self):
        self.regions = []

    def map(self, base, data):
        self.regions.append((base, bytearray(data)))

    def _find(self, addr, length):
        for base, buf in self.regions:
            if base <= addr and addr + length <= base + len(buf):
                return base, buf
        raise KeyError(f"endereco fora da imagem: 0x{addr:08X}+0x{length:X}")

    def read(self, addr, length):
        base, buf = self._find(addr, length)
        return bytes(buf[addr - base:addr - base + length])

    def write(self, addr, data):
        base, buf = self._find(addr, len(data))
        buf[addr - base:addr - base + len(data)] = data

    def r32(self, addr):
        return struct.unpack("<I", self.read(addr, 4))[0]

    def w32(self, addr, value):
        self.write(addr, struct.pack("<I", value))


def dir_size(iso, path):
    """Tamanho do arquivo no diretorio ISO (o plugin le o arquivo por esse tamanho exato)."""
    with open(iso.bin_path, "rb") as f:
        def sector(lba):
            f.seek(lba * iso.sector + iso.user_off)
            return f.read(2048)
        pvd = sector(16)
        lba, size = u32(pvd, 156 + 2), u32(pvd, 156 + 10)
        for want in path.upper().split("/"):
            found = None
            for i in range((size + 2047) // 2048):
                s, p = sector(lba + i), 0
                while p < 2048 and s[p]:
                    name = s[p + 33:p + 33 + s[p + 32]].decode("latin1").split(";")[0].upper()
                    if name == want:
                        found = (u32(s, p + 2), u32(s, p + 10))
                    p += s[p]
            if found is None:
                raise SystemExit(f"arquivo nao encontrado no disco: {path}")
            lba, size = found
    return size


def load_files():
    import bloco_b_collector as BC
    iso = BC.build_iso()
    if iso is None:
        raise SystemExit("disco nao encontrado em PlusAlphaProject/disc-a")
    # read_file devolve setores inteiros; os arquivos de origem ficam no tamanho do diretorio.
    files = {k: iso.read_file(p)[:dir_size(iso, p)] for k, p in SRC_FILES.items()}
    files["sak_ovl"] = [iso.read_file(p) for p in SAK_OVL]
    files["ryu_ovl2"] = iso.read_file(RYU_OVL2)
    return files


def stock_mem(side, files):
    mem = Mem()
    mem.map(OVL_BASE[side], files["sak_ovl"][side] + bytes(OVL_WINDOW - SAKURA_OVL_SIZE))
    mem.map(PAC_BASE[side], files["sak_pac"])
    return mem


# --- conferencias estaticas --------------------------------------------------------------------
def check(files):
    from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    ryu, ryu2 = files["ryu_ovl"], files["ryu_ovl2"]
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    need(len(files["sak_ovl"][0]) == SAKURA_OVL_SIZE == len(files["sak_ovl"][1]), "tamanho do overlay da Sakura")
    layout, stub_off, new_end = new_layout(files)
    need(new_end <= OVL_WINDOW - SAKURA_OVL_SIZE, f"area livre insuficiente: fim 0x{new_end:X} > 0x{OVL_WINDOW - SAKURA_OVL_SIZE:X}")
    need(G_END <= layout[0]["poses_at"], "blocos novos invadem o teleporte")
    need(NEW_TOTAL * 4 + 4 <= S_REC0_OFF + S_REC0_LEN, "indice do banco invade o primeiro registro")
    for side in (0, 1):
        for addr, word in PATCHES_OLD.items():
            need(u32(files["sak_ovl"][side], addr - OVL_BASE[0]) == word, f"lado {side + 1}: palavra original em 0x{addr:08X}")

    # Toda palavra que muda entre os arquivos do lado 1 e do lado 2 do Ryu, dentro dos trechos
    # copiados, tem de ser uma palavra que a receita reescreve.
    for side in (0, 1):
        rec = Recipe(side, files)
        written = {op[1] for op in rec.ops if op[0] == "w32"}
        for src_addr, length, dst in ((R_DECISION, R_DECISION_LEN, rec.g(G_DECISION)),
                                      (R_HANDLER, R_HANDLER_LEN, rec.g(G_HANDLER)),
                                      (R_CMD, R_CMD_LEN, rec.g(G_CMD)),
                                      (R_PARAMS, R_PARAMS_LEN, rec.g(G_PARAMS)),
                                      (R_SCRIPT, R_SCRIPT_LEN, rec.g(G_SCRIPT))):
            for o in range(0, length, 4):
                f = src_addr - OVL_BASE[0] + o
                if u32(ryu, f) != u32(ryu2, f):
                    need(dst + o in written, f"lado {side + 1}: palavra relocada sem ajuste em 0x{src_addr + o:08X}")

        mem = stock_mem(side, files)
        rec.apply(mem)
        rec.apply(mem)                       # idempotente
        lo_ovl, hi_ovl = OVL_BASE[side], OVL_BASE[side] + OVL_WINDOW

        # Desvios e chamadas do codigo novo: alvo dentro do proprio trecho, do overlay ou do EXE.
        for name, start, length in (("decisao", rec.g(G_DECISION), R_DECISION_LEN + 16),
                                    ("handler", rec.g(G_HANDLER), R_HANDLER_LEN)):
            code = mem.read(start, length)
            for ins in md.disasm(code, start):
                w = u32(code, ins.address - start)
                op = w >> 26
                if op in (2, 3):
                    tgt = (ins.address & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                    ok = lo_ovl <= tgt < hi_ovl or 0x80101000 <= tgt < 0x801C0000
                    need(ok, f"lado {side + 1} {name}: salto para 0x{tgt:08X} em 0x{ins.address:08X}")
                    if lo_ovl <= tgt < hi_ovl and op == 2:
                        inside = start <= tgt < start + length
                        known = tgt in (S_EXIT + rec.d, S_HOOK_RESUME + rec.d)
                        need(inside or known, f"lado {side + 1} {name}: j para 0x{tgt:08X}")
                elif op in (1, 4, 5, 6, 7):
                    off = w & 0xFFFF
                    off = off - 0x10000 if off & 0x8000 else off
                    tgt = ins.address + 4 + (off << 2)
                    need(start <= tgt < start + length, f"lado {side + 1} {name}: desvio para fora em 0x{ins.address:08X}")
                elif op == 15 and (w & 0xFFFF) in (0x8004, 0x8005, 0x8009, 0x800A):
                    nxt = u32(code, ins.address - start + 4)
                    lo = nxt & 0xFFFF
                    tgt = ((w & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)
                    need(rec.gap <= tgt < rec.gap + G_END, f"lado {side + 1} {name}: endereco 0x{tgt:08X} fora da area nova")

        # Animacoes: as tres novas resolvem para os mesmos bytes do Ryu; as 48 antigas nao mudam.
        stock = stock_mem(side, files)
        bank = rec.bank

        def anim(m, i):
            r = (bank + m.r32(bank + 4 * i)) & 0xFFFFFFFF
            n = struct.unpack("<H", m.read(r, 2))[0]
            poses = [(bank + m.r32(r + 8 + 8 * k + 4)) & 0xFFFFFFFF for k in range(n + 1)]
            return m.read(r, 8), [m.r32(r + 8 + 8 * k) for k in range(n + 2)], [m.read(p, 79) for p in poses]

        for i in range(S_ANIM_COUNT):
            need(anim(mem, i) == anim(stock, i), f"lado {side + 1}: animacao 0x{i:X} mudou")
        rp = files["ryu_pac"]
        for k, (off, frames) in enumerate(R_REC):
            hdr, durs, poses = anim(mem, S_ANIM_COUNT + k)
            r = PAC_BANK + R_REC_OFF + off
            need(hdr == rp[r:r + 8] and struct.unpack("<H", hdr[:2])[0] == frames, f"lado {side + 1}: registro {k}")
            want = [rp[PAC_BANK + u32(rp, r + 8 + 8 * q + 4):][:79] for q in range(frames + 1)]
            need(poses == want, f"lado {side + 1}: poses da animacao nova {k}")
            rec_addr = (bank + mem.r32(bank + 4 * (S_ANIM_COUNT + k))) & 0xFFFFFFFF
            need(durs[-1] == 0 and mem.r32(rec_addr + 8 + 8 * (frames + 1) + 4) == SENTINEL,
                 f"lado {side + 1}: terminador do registro {k}")
        need(mem.r32(bank + 4 * NEW_TOTAL) == SENTINEL, f"lado {side + 1}: sentinela do indice em 0x{NEW_TOTAL:X}")

        # Quatro animacoes de pose novas: mesmos bytes de pose e duracoes da origem, terminador
        # correto, operando de salto remapeado para um id novo existente.
        ids_new = {(a["src"], a["sidx"]): 0x300 | (NEW_FIRST + k) for k, a in enumerate(layout)}
        for k, a in enumerate(layout):
            pac_src, n = files[a["src"]], a["n"]
            i = NEW_FIRST + k
            rec_addr = (bank + mem.r32(bank + 4 * i)) & 0xFFFFFFFF
            need(rec_addr == rec.g(a["rec_at"]), f"lado {side + 1}: indice 0x{i:X} aponta fora do bloco novo")
            hdr, durs, poses = anim(mem, i)
            need(hdr == pac_src[a["rec"]:a["rec"] + 8], f"lado {side + 1}: cabecalho da animacao 0x{a['id']:X}")
            need(durs == [u32(pac_src, a["rec"] + 8 + 8 * q) for q in range(n + 2)], f"lado {side + 1}: duracoes da animacao 0x{a['id']:X}")
            want = [pac_src[PAC_BANK + u32(pac_src, a["rec"] + 8 + 8 * q + 4):][:POSE_LEN] for q in range(n + 1)]
            need(poses == want, f"lado {side + 1}: poses da animacao 0x{a['id']:X}")
            need(mem.r32(rec_addr + 8 + 8 * (n + 1) + 4) == a["term"], f"lado {side + 1}: terminador da animacao 0x{a['id']:X}")
            if a["jump"]:
                operand = mem.r32(rec_addr + 8 + 8 * (n + 2) + 4)
                need(operand == ids_new.get((a["src"], a["target"] & 0xFF)) and 0x300 <= operand < 0x300 + NEW_TOTAL,
                     f"lado {side + 1}: operando de salto da animacao 0x{a['id']:X}")
            else:
                need(a["term"] in (TERM_STOP, TERM_REPEAT), f"lado {side + 1}: terminador desconhecido 0x{a['id']:X}")
            for q in range(n + 1):           # ponteiros das poses dentro do bloco novo
                ptr = (bank + mem.r32(rec_addr + 8 + 8 * q + 4)) & 0xFFFFFFFF
                need(rec.g(a["poses_at"]) <= ptr and ptr + POSE_LEN <= rec.g(a["poses_at"]) + a["plen"],
                     f"lado {side + 1}: ponteiro de pose fora do bloco (0x{a['id']:X}, quadro {q})")
        box_addr = rec.pac + u32(files["sak_pac"], PAC_W_BOX)
        for bid in BOX_WORDS + tuple(S_ANIMS):
            need(mem.r32(box_addr + (bid & 0x3FF) * 4) == 0, f"lado {side + 1}: caixas do id 0x{bid:X} nao zeradas")
        # O codigo remendado (cenas de pose) e a rotina curta do lugar do sorteio.
        for addr, anim_id in ((PATCH_FLASH, 0x333), (PATCH_FINAL, 0x334), (PATCH_WIN_FIGHT, 0x333),
                              (PATCH_WIN_ROUND, 0x335)):
            need(mem.r32(addr + rec.d) == ori(A1, 0, anim_id), f"lado {side + 1}: remendo 0x{addr:08X}")
        need(mem.r32(PATCH_WIN_TRIGGER + rec.d) == ori(V0, 0, 0x336), f"lado {side + 1}: gatilho 0x{PATCH_WIN_TRIGGER:08X}")
        need(mem.r32(PATCH_RAND + rec.d) == j_word(rec.g(stub_off), link=True), f"lado {side + 1}: jal da rotina curta")
        need(rec.g(stub_off) >= rec.g(layout[-1]["rec_at"]) and rec.g(stub_off) + 20 <= rec.gap + OVL_WINDOW - SAKURA_OVL_SIZE,
             f"lado {side + 1}: rotina curta fora da area nova")
        stub = [mem.r32(rec.g(stub_off) + 4 * q) for q in range(5)]
        need(tuple(stub) == win_stub() and stub[3] == 0x03E00008, f"lado {side + 1}: rotina curta")
        for q, ins in enumerate(md.disasm(b"".join(struct.pack("<I", w) for w in stub), rec.g(stub_off))):
            need(q > 4 or ins.mnemonic in ("lui", "lhu", "srl", "jr", "xori"), f"lado {side + 1}: rotina curta decodifica {ins.mnemonic}")

        # Tabela de handlers e despacho.
        tab = rec.g(G_HANDLERS)
        for i in range(S_HANDLERS_N):
            need(mem.r32(tab + 4 * i) == stock.r32(S_HANDLERS + rec.d + 4 * i), f"lado {side + 1}: handler {i}")
        for i in TELEPORT_IDS:
            need(mem.r32(tab + 4 * i) == rec.g(G_HANDLER), f"lado {side + 1}: handler do id 0x{i:X}")
        w0, w1 = mem.r32(S_DISPATCH + rec.d), mem.r32(S_DISPATCH + rec.d + 4)
        lo = w1 & 0xFFFF
        need(((w0 & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo) == tab, f"lado {side + 1}: despacho")

    # Cores: nada fica mais claro (fora o vermelho dos olhos), nada vira transparente, e os olhos
    # das tres roupas ocupam os mesmos texels.
    pac = files["sak_pac"]
    ops, colors = pac_ops(files)
    lum = lambda v: (v & 31) + (v >> 5 & 31) + (v >> 10 & 31)   # noqa: E731
    sec_cluts = {tim_layout(pac, sec)[0] for sec in PAL_SECTIONS}
    for op in ops:
        if op[0] != "pal":
            continue
        _, off, n, first, _crc = op
        for i in range(n):
            old, new = u32(pac, off + 2 * i) & 0xFFFF, colors[first + i]
            eye = off in sec_cluts and i // 16 == 0 and i % 16 == EYE_INDEX
            need((old == 0) == (new == 0), f"cor 0x{off + 2 * i:X}: transparencia mudou")
            need((old & 0x8000) == (new & 0x8000) or eye, f"cor 0x{off + 2 * i:X}: bit STP mudou")
            need(eye or off not in sec_cluts or lum(new) <= lum(old), f"cor 0x{off + 2 * i:X}: ficou mais clara")
    # Hadouken roxo escuro: paletas 0 e 1 da secao 4, cores esperadas, CRC das originais, transparencia
    # e STP preservados; nenhuma cor mais clara que a da mesma posicao na paleta 1 azul.
    fx_clut = tim_layout(pac, FX_SECTION)[0]
    fx_ops = [op for op in ops if op[0] == "pal" and op[1] not in sec_cluts]
    need(len(fx_ops) == len(FX_PALS), "hadouken: operacoes de paleta")
    blue = struct.unpack_from("<16H", pac, fx_clut + 32 * FX_BASE_PAL)
    for pal, op in zip(FX_PALS, fx_ops):
        need(op[1] == fx_clut + 32 * pal and op[2] == 16, "hadouken: posicao da paleta")
        need(op[4] == FX_CRCS[pal], f"hadouken: CRC das cores originais 0x{op[4]:08X}")
        new = tuple(colors[op[3]:op[3] + 16])
        need(new == FX_EXPECTED, "hadouken: cores diferentes das esperadas")
        orig = struct.unpack_from("<16H", pac, op[1])
        for i, (o, n, b) in enumerate(zip(orig, new, blue)):
            need((o == 0) == (n == 0) and (b == 0) == (n == 0), f"hadouken pal {pal}[{i}]: transparencia mudou")
            need((o & 0x8000) == (n & 0x8000), f"hadouken pal {pal}[{i}]: bit STP mudou")
            need(lum(n) <= lum(b), f"hadouken pal {pal}[{i}]: mais clara que a azul")
    patched = apply_pac_ops(files, pac)
    diff_fx = [i for i in range(0, 32 * 16, 2) if pac[fx_clut + i:fx_clut + i + 2] != patched[fx_clut + i:fx_clut + i + 2]]
    need(all(i // 32 in FX_PALS for i in diff_fx), "hadouken: mudou fora das paletas escolhidas")
    need(apply_pac_ops(files, patched) == patched, "hadouken: nao idempotente")
    spans = eye_spans(pac)
    need(len(spans) == 2 * len(EYE_ROWS), "olhos: linhas sem interior")
    for sec in PAL_SECTIONS:
        _c, pix, stride = tim_layout(pac, sec)
        _c0, pix0, _s = tim_layout(pac, PAL_SECTIONS[0])
        need(pac[pix + 30 * stride:pix + 56 * stride] == pac[pix0 + 30 * stride:pix0 + 56 * stride],
             f"olhos: textura do rosto difere na secao {sec}")
        for y in range(256):
            row = pac[pix + y * stride:pix + (y + 1) * stride]
            if y < 72:
                need(all((b & 15) != EYE_INDEX for b in row[:48]) and all((b >> 4) != EYE_INDEX for b in row[:48]),
                     f"olhos: indice {EYE_INDEX} ja usado no rosto (linha {y})")
    need(apply_pac_ops(files, apply_pac_ops(files, pac)) == apply_pac_ops(files, pac), "cores: nao idempotente")
    for y, x0, x1, idx in face_edits():
        need(0 <= y < FACE_BOX[1] and 0 <= x0 <= x1 < FACE_BOX[0] and 0 <= idx < 16,
             f"retoque fora do rosto ou indice invalido: {(y, x0, x1, idx)}")

    for p in problems:
        print("FALHA:", p)
    return not problems


# --- cabecalho C -------------------------------------------------------------------------------
def emit_header(files):
    out = ["/* Gerado por tools/evil_sakura_recipe.py: nao editar. */",
           "/* Receita da Evil Sakura: posicoes, tamanhos, CRCs e palavras novas. Sem bytes do jogo. */",
           "#ifndef EVIL_SAKURA_RECIPE_H", "#define EVIL_SAKURA_RECIPE_H", "", "#include <stdint.h>", "",
           "enum { ES_OP_COPY, ES_OP_RAMCOPY, ES_OP_W32, ES_OP_W32_GUARD, ES_OP_REBASE, ES_OP_PAL, ES_OP_NIB };",
           "enum { " + ", ".join(f"ES_SRC_{k.upper()}" for k in SRC_ORDER) + ", ES_SRC_COUNT };",
           "", "typedef struct { uint8_t op; uint8_t src; uint32_t a, b, c, d; } EsOp;", "",
           "static const char* const es_src_path[ES_SRC_COUNT] = {"]
    out += [f'    "{SRC_FILES[k]}",' for k in SRC_ORDER]
    out += ["};", "static const uint32_t es_src_size[ES_SRC_COUNT] = {"]
    out += [f"    {len(files[k])}u," for k in SRC_ORDER]
    out += ["};", ""]
    for side in (0, 1):
        rec = Recipe(side, files)
        out.append(f"/* Lado {side + 1}: area livre em 0x{rec.gap:08X}, PAC em 0x{rec.pac:08X}. */")
        out.append(f"static const EsOp es_ops_side{side + 1}[] = {{")
        for op in rec.ops:
            if op[0] == "copy":
                _, src, off, length, dst, crc = op
                out.append(f"    {{ES_OP_COPY, ES_SRC_{src.upper()}, 0x{off:X}u, 0x{length:X}u, 0x{dst:08X}u, 0x{crc:08X}u}},")
            elif op[0] == "ramcopy":
                _, src, length, dst = op
                out.append(f"    {{ES_OP_RAMCOPY, 0, 0x{src:08X}u, 0x{length:X}u, 0x{dst:08X}u, 0}},")
            elif op[0] == "w32":
                _, addr, new, old = op
                if old is None:
                    out.append(f"    {{ES_OP_W32, 0, 0x{addr:08X}u, 0x{new:08X}u, 0, 0}},")
                else:
                    out.append(f"    {{ES_OP_W32_GUARD, 0, 0x{addr:08X}u, 0x{new:08X}u, 0x{old:08X}u, 0}},")
            elif op[0] == "rebase":
                _, addr, count, delta = op
                out.append(f"    {{ES_OP_REBASE, 0, 0x{addr:08X}u, {count}u, 0x{delta:08X}u, 0}},")
        out += ["};", ""]
    ops, colors = pac_ops(files)
    out.append("/* Cores: paletas novas das tres roupas e o interior dos olhos (deslocamentos no PAC). */")
    out.append(f"static const uint16_t es_colors[{len(colors)}] = {{")
    for i in range(0, len(colors), 16):
        out.append("    " + ", ".join(f"0x{v:04X}" for v in colors[i:i + 16]) + ",")
    out += ["};", "static const EsOp es_pac_ops[] = {"]
    for op in ops:
        if op[0] == "pal":
            _, off, n, first, crc = op
            out.append(f"    {{ES_OP_PAL, 0, 0x{off:X}u, {n}u, {first}u, 0x{crc:08X}u}},")
        else:
            _, row, x0, x1, idx = op
            out.append(f"    {{ES_OP_NIB, 0, 0x{row:X}u, {x0}u, {x1}u, {idx}u}},")
    out += ["};", "", "#endif", ""]
    return "\n".join(out)


# --- aplicacao pela porta de debug ---------------------------------------------------------------
def apply_live(files, side, port):
    import auto_session as AS

    def cmd(name, **kw):
        req = {"id": 1, "cmd": name}
        req.update(kw)
        return AS.send_command(port, req)

    def rd(addr, length):
        out = b""
        while len(out) < length:
            n = min(256, length - len(out))
            r = cmd("read_ram", addr=f"0x{addr + len(out):08X}", len=n)
            if not r.get("ok"):
                raise SystemExit(f"read_ram falhou: {r}")
            out += bytes.fromhex(r["hex"])
        return out

    rec = Recipe(side, files)
    mem = Mem()
    mem.map(OVL_BASE[side], rd(OVL_BASE[side], OVL_WINDOW))
    head = 0x1000
    box = u32(files["sak_pac"], PAC_W_BOX)
    mem.map(PAC_BASE[side], rd(PAC_BASE[side], head))
    mem.map(PAC_BASE[side] + box + 0xC00, rd(PAC_BASE[side] + box + 0xC00, 0x100))
    before = [(b, bytes(buf)) for b, buf in mem.regions]
    if mem.read(OVL_BASE[side], SAKURA_OVL_SIZE) != files["sak_ovl"][side] and mem.r32(S_HOOK + rec.d) != j_word(rec.g(G_DECISION)):
        raise SystemExit("o overlay em RAM nao e o da Sakura (lado errado ou luta nao carregada)")
    rec.apply(mem)
    writes = 0
    for (base, old), (_b, new) in zip(before, mem.regions):
        # codigo remendado por ultimo e de tras para frente (o desvio so apos o destino existir)
        idx = [i for i in range(len(old)) if old[i] != new[i]]
        for i in (reversed(idx) if base == OVL_BASE[side] else idx):
            r = cmd("write_ram", addr=f"0x{base + i:08X}", val=f"0x{new[i]:02X}")
            if not r.get("ok"):
                raise SystemExit(f"write_ram falhou: {r}")
            writes += 1
    print(f"lado {side + 1}: {writes} bytes gravados")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    pv = sub.add_parser("preview", help="grava o PAC com as cores novas (para ver fora do jogo)")
    pv.add_argument("out")
    ef = sub.add_parser("export-face", help="exporta a textura do rosto para retoque")
    ef.add_argument("out")
    imf = sub.add_parser("import-face", help="le o PNG retocado e grava evil_sakura_face_edits.json")
    imf.add_argument("png")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "evil_sakura_recipe.h"))
    lv = sub.add_parser("live")
    lv.add_argument("--port", type=int, required=True)
    lv.add_argument("--side", type=int, choices=(1, 2), required=True)
    args = ap.parse_args(argv)
    files = load_files()
    if args.cmd == "check":
        ok = check(files)
        print("receita conferida: OK" if ok else "receita com falhas")
        return 0 if ok else 1
    if not check(files):
        return 1
    if args.cmd == "export-face":
        export_face(files, args.out)
        return 0
    if args.cmd == "import-face":
        import_face(files, args.png)
        return 0 if check(files) else 1
    if args.cmd == "preview":
        Path(args.out).write_bytes(apply_pac_ops(files, files["sak_pac"]))
        print(f"gerado {args.out}")
        return 0
    if args.cmd == "header":
        Path(args.out).write_text(emit_header(files), encoding="utf-8", newline="\n")
        print(f"gerado {args.out}")
        return 0
    apply_live(files, args.side - 1, args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
