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
    "aku_ovl": "OVL/PL10_1.OVL",
    "aku_pac": "PL/P10.PAC",
}
SRC_ORDER = ["ryu_ovl", "ryu_pac", "sak_pac", "kairi_pac", "aku_ovl", "aku_pac"]
EXE_FILE = "SLUS_005.48"    # so para a ferramenta calcular as velocidades da magia no ar
EXE_BASE = 0x80101000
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

# --- Animacoes novas (indices 0x33..0x37 do banco 3; ids 0x333..0x337) -----------------------
# (id novo, fonte, indice na fonte, quadros esperados, quadros copiados). Um registro que termina
# em "salta" (0x08000002) tem o operando remapeado para o id novo do registro de destino. A
# animacao do Zanku do Akuma (0x337) e copiada so ate o quadro AIR_FRAMES - 1 e termina em "para":
# o golpe aterrissa antes (medido: quadro ~70 com o golpe no alto do pulo).
AIR_ANIM = 0x337
AIR_FRAMES = 80
NEW_ANIMS = ((0x333, "ryu_pac", 0x24, 40, None), (0x334, "ryu_pac", 0x38, 29, None),
             (0x335, "kairi_pac", 0x2D, 6, None), (0x336, "kairi_pac", 0x2E, 4, None),
             (AIR_ANIM, "aku_pac", 0x16, 88, AIR_FRAMES))
NEW_FIRST = S_ANIM_COUNT + 3            # indice 0x33
NEW_TOTAL = NEW_FIRST + len(NEW_ANIMS)  # 0x38 = posicao do sentinela
POSE_LEN = 79                           # bytes de uma pose
POSE_MAX = 82                           # a primeira pose de um bloco pode ter 3 bytes a mais
TERM_STOP, TERM_REPEAT, TERM_JUMP = 0x08000000, 0x08000001, 0x08000002
BOX_WORDS = (0x333, 0x334, 0x335, 0x336, AIR_ANIM)

# Animacoes da Sakura que a Evil Sakura deixou de usar (indice no banco 3 -> id que passa a tocar,
# caso algum caminho ainda as chame). As poses e os registros delas viram area livre para dados.
# A 0x316 fica: o executavel a usa em agarroes (estado 0x1C, com o banco de quem agarra).
FREED_ANIMS = {0x15: 0x333, 0x2E: 0x336, 0x24: 0x333, 0x25: 0x334}

# --- Hadouken no ar (Zanku Hadouken do Akuma, PL10_1.OVL) -------------------------------------
AIR_ID = 0xE                # id do especial (estado 0x13) da Evil Sakura
AIR_SLOT = 0x1364           # registro de comando livre na Sakura (o teleporte usa 0x1464..0x1470)
AIR_VOICE = 0x18            # voz "Hadouken" da Sakura (a do Akuma no Zanku e 0x14)
S_HADOUKEN_CMD = 0x80043064 # 236+P da Sakura (identico ao do Zanku, 0x800431A0 no Akuma)
S_HADOUKEN_TAIL = 0x80044D6C  # sb v0,0x1517(s0): fim do teste do Hadouken (forca e ganho de barra)
S_PROJ_TYPE = 0xE           # tipo da magia da Sakura
S_PROJ_RELEASE = 0x80049BB8 # jal 0x80159e90: velocidade da magia ao soltar
S_PROJ_MOVE = 0x80049E5C    # jal 0x80159fd8: movimento da magia em voo
S_PROJ_INIT = 0x80049934    # jal 0x80194990 na criacao da magia (a0 = magia + 0xC0), logo depois de 0x48 = 0
F_INIT_SPRITE = 0x80194990
A_TILT = 0x80044A58         # inclinacao (0x48) da magia do Zanku por forca: 0x2B0, 0x278, 0x240
A_HANDLER = ((0x80046E44, 0x800470F8), (0x800471D0, 0x800471FC))   # sem o cancelamento em golpe no ar
A_VEL = 0x80043130          # 3 x (velocidade para tras, vy) do Akuma depois de soltar a magia
A_PROJ_VY = 0x80044A4C      # vy da magia do Zanku por forca
EXE_PROJ_PARAMS = 0x801B2990  # executavel: ponteiro dos parametros por tipo de magia (8 bytes por nivel)
A_PROJ_TYPE = 1             # tipo da magia do Zanku
GROUND_Y = -0x20            # a magia do Zanku explode ao chegar aqui; a do ar da Evil Sakura some
# Velocidade da magia no ar por forca (LP, MP, HP): direcao do Zanku, rapidez e duracao do Hadouken
# sem carga da Sakura, entao o percurso e o mesmo da magia do chao. (velocidade 0x40, vy 16.16 como
# no Zanku: negativa, porque a posicao anda y -= vy)
AIR_TILT_EXPECTED = (0x2B0, 0x278, 0x240)   # 60,5, 55,5 e 50,6 graus (4096 = volta)
AIR_PROJ_EXPECTED = ((113, -0x11A41C), (148, -0x109BE7), (182, -0xF3333))
F_CMD, F_CAN_SPECIAL, F_SET_STATE = 0x8015830C, 0x8015D718, 0x8015E12C
F_PROJ_SLOT, F_SPAWN, F_SET_ANIM = 0x80123CA8, 0x8014E3C4, 0x80115574
F_VEL, F_MOVE = 0x80159E90, 0x80159FD8
PROJ_SLOTS = 0x801DF158     # 2 magias por lado, 0x10C4 bytes cada; o lado soma 0x2188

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
PALETTE_EDITS_PATH = TOOLS_DIR / "evil_sakura_palette_edits.json"   # gravado pelo Model View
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


def palette_edits():
    """{(secao, paleta, indice): cor} escolhidas a mao no Model View (tools/model_view); vazio sem o arquivo."""
    import json
    if not PALETTE_EDITS_PATH.is_file():
        return {}
    rows = json.loads(PALETTE_EDITS_PATH.read_text(encoding="utf-8"))["edits"]
    out = {(sec, pal, idx): color for sec, pal, idx, color in rows}
    for (sec, pal, idx), color in out.items():
        if sec not in PAL_SECTIONS or not (0 <= pal < PAL_COUNT and 0 <= idx < 16 and 0 <= color <= 0xFFFF):
            raise ValueError(f"{PALETTE_EDITS_PATH.name}: entrada invalida {[sec, pal, idx, color]}")
    return out


def pac_ops(files, use_edits=True):
    """Operacoes sobre o PAC (deslocamentos a partir da base do PAC, iguais nos dois lados):
       ("pal", offset, quantidade, primeira cor em `colors`, crc32 das cores originais)
       ("nib", offset da linha, x0, x1, indice)"""
    pac = files["sak_pac"]
    ops, colors = [], []
    spans = eye_spans(pac)
    edits = palette_edits() if use_edits else {}
    for sec in PAL_SECTIONS:
        clut, pix, stride = tim_layout(pac, sec)
        n = PAL_COUNT * 16
        old = struct.unpack_from(f"<{n}H", pac, clut)
        ops.append(("pal", clut, n, len(colors), zlib.crc32(pac[clut:clut + 2 * n]) & 0xFFFFFFFF))
        colors += [edits.get((sec, i // 16, i % 16), evil_color(i // 16, i % 16, v)) for i, v in enumerate(old)]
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


def apply_pac_ops(files, pac, use_edits=True):
    ops, colors = pac_ops(files, use_edits)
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


def anim_poses(pac, idx, frames=None):
    """[(quadro, deslocamento da pose no banco, bytes a copiar)] dos `frames` primeiros quadros. Uma
    pose ocupa ate a proxima (79 ou 82 bytes); a ultima leva POSE_MAX."""
    g = anim_geometry(pac, idx)
    n = g["n"] + 1 if frames is None else frames
    offs = [u32(pac, g["rec"] + 8 + 8 * k + 4) for k in range(n)]
    out = []
    for k, o in enumerate(offs):
        nxt = offs[k + 1] - o if k + 1 < n else POSE_MAX
        if not POSE_LEN <= nxt <= POSE_MAX:
            nxt = POSE_MAX if k + 1 == n else nxt
        if nxt < POSE_LEN:
            raise ValueError(f"poses sobrepostas na animacao 0x{idx:X}, quadro {k}")
        out.append((k, o, min(nxt, POSE_MAX)))
    return out


def freed_regions(pac):
    """Trechos do PAC (deslocamento no arquivo) que as animacoes de FREED_ANIMS ocupavam: poses e
    registros, sem tocar em byte de outra animacao. [(inicio, fim)] ordenado."""
    used = set()
    for i in range(len(bank_offsets(pac))):
        if i in FREED_ANIMS:
            continue
        g = anim_geometry(pac, i)
        used.update(range(g["rec"], g["rec"] + g["len"]))
        for _k, o, _n in anim_poses(pac, i):
            used.update(range(PAC_BANK + o, PAC_BANK + o + POSE_LEN))
    free = set()
    for i in FREED_ANIMS:
        g = anim_geometry(pac, i)
        free.update(range(g["rec"], g["rec"] + g["len"]))
        poses = anim_poses(pac, i)
        lo, hi = PAC_BANK + poses[0][1], PAC_BANK + max(o + n for _k, o, n in poses)
        free.update(range(min(lo, min(PAC_BANK + o for _k, o, _n in poses)), hi))
    free -= used
    runs, cur = [], None
    for b in sorted(free):
        if cur and b == cur[1]:
            cur[1] = b + 1
        else:
            cur = [b, b + 1]
            runs.append(cur)
    return [tuple(r) for r in runs if r[1] - r[0] >= 64]


class Alloc:
    """Distribui blocos em regioes [(tipo, inicio, fim)]; tipo "gap" (a partir do fim do overlay) ou
    "pac" (deslocamento no PAC). Tudo alinhado em 4 (a copia do plugin e por palavra)."""

    def __init__(self, regions):
        self.free = [[kind, (lo + 3) & ~3, hi & ~3] for kind, lo, hi in regions]

    def take(self, size, need_whole=True):
        size = (size + 3) & ~3
        for r in self.free:
            if r[2] - r[1] >= size:
                at = r[1]
                r[1] += size
                return r[0], at
        raise ValueError(f"sem espaco para {size} bytes")

    def room(self):
        return [(r[0], r[1], r[2] - r[1]) for r in self.free if r[2] - r[1] >= 4]


def data_layout(files, code_end):
    """Posicao de cada animacao nova: registro e pedacos de poses (quadros consecutivos copiados
    juntos). Devolve (lista de animacoes, regioes que sobraram)."""
    sak = files["sak_pac"]
    regions = [("gap", code_end, OVL_WINDOW - SAKURA_OVL_SIZE)] + [("pac", lo, hi) for lo, hi in freed_regions(sak)]
    al = Alloc(regions)
    out = []
    for aid, src, sidx, frames, keep in NEW_ANIMS:
        pac = files[src]
        g = anim_geometry(pac, sidx)
        if g["n"] != frames:
            raise ValueError(f"animacao 0x{aid:X}: {g['n']} quadros em vez de {frames}")
        n = g["n"] + 1 if keep is None else keep
        rec_len = g["len"] if keep is None else 8 + 8 * (keep + 1)    # cortada: n pares + terminador "para"
        a = dict(g, id=aid, src=src, sidx=sidx, keep=keep, frames_out=n, rec_len=rec_len)
        a["rec_at"] = al.take(rec_len)
        poses = anim_poses(pac, sidx, n)
        runs = []                          # quadros com poses contiguas na origem
        for p in poses:
            if runs and p[1] == runs[-1][-1][1] + runs[-1][-1][2]:
                runs[-1].append(p)
            else:
                runs.append([p])
        chunks = []
        for run in runs:
            while run:
                r = max(al.free, key=lambda x: x[2] - x[1])     # maior trecho livre
                room, used, cnt = r[2] - r[1], 0, 0
                for _k, _o, ln in run:
                    if ((used + ln + 3) & ~3) > room:
                        break
                    used += ln
                    cnt += 1
                if not cnt:
                    raise ValueError(f"sem espaco para as poses da animacao 0x{aid:X}")
                chunks.append({"first": run[0][0], "count": cnt, "src": run[0][1], "len": used,
                               "dst": (r[0], r[1])})
                r[1] += (used + 3) & ~3
                run = run[cnt:]
        a["chunks"] = chunks
        out.append(a)
    return out, al


# --- Montador MIPS (subconjunto) para as rotinas novas -------------------------------------------
REGS = {n: i for i, n in enumerate("zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 "
                                   "s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split())}
_I_OPS = {"addiu": 9, "slti": 10, "sltiu": 11, "andi": 12, "ori": 13, "xori": 14}
_MEM_OPS = {"lb": 0x20, "lh": 0x21, "lw": 0x23, "lbu": 0x24, "lhu": 0x25, "sb": 0x28, "sh": 0x29, "sw": 0x2B}
_R_OPS = {"addu": 0x21, "subu": 0x23, "and": 0x24, "or": 0x25, "slt": 0x2A, "sltu": 0x2B}
_SHIFTS = {"sll": 0, "srl": 2, "sra": 3}


def asm(src, base, syms):
    """Monta o texto `src` a partir de `base`. `syms`: nomes -> enderecos. Aceita rotulos "nome:",
    %hi(x)/%lo(x), x+n e as pseudo-instrucoes nop, move, b, beqz e bnez. Devolve (palavras, rotulos)."""
    items, labels, pc = [], {}, base
    for raw in src.strip().splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if line.endswith(":"):
            labels[line[:-1]] = pc
            continue
        items.append((pc, line))
        pc += 4
    env = dict(syms)
    env.update(labels)

    def val(t):
        t = t.strip()
        if t.startswith("%hi("):
            a = val(t[4:-1])
            return ((a >> 16) + (1 if a & 0x8000 else 0)) & 0xFFFF
        if t.startswith("%lo("):
            return val(t[4:-1]) & 0xFFFF
        if t in env:
            return env[t]
        if "+" in t[1:]:
            a, b = t.rsplit("+", 1)
            return val(a) + val(b)
        return int(t, 0)

    def reg(t):
        return REGS[t.strip()]

    def imm16(v, signed):
        if signed and not -0x8000 <= v <= 0x7FFF and not 0 <= v <= 0xFFFF:
            raise ValueError(f"imediato fora do alcance: {v}")
        if not signed and not 0 <= v <= 0xFFFF:
            raise ValueError(f"imediato sem sinal fora do alcance: {v}")
        return v & 0xFFFF

    def branch(pc, target):
        off = (target - (pc + 4)) >> 2
        if target & 3 or not -0x8000 <= off <= 0x7FFF:
            raise ValueError(f"desvio fora do alcance em 0x{pc:08X}")
        return off & 0xFFFF

    words = []
    for pc, line in items:
        op, _, rest = line.partition(" ")
        a = [x.strip() for x in rest.split(",")] if rest else []
        if op == "nop":
            w = 0
        elif op == "move":
            w = (reg(a[1]) << 21) | (reg(a[0]) << 11) | 0x21
        elif op in _R_OPS:
            w = (reg(a[1]) << 21) | (reg(a[2]) << 16) | (reg(a[0]) << 11) | _R_OPS[op]
        elif op in _SHIFTS:
            w = (reg(a[1]) << 16) | (reg(a[0]) << 11) | ((val(a[2]) & 31) << 6) | _SHIFTS[op]
        elif op == "jr":
            w = (reg(a[0]) << 21) | 8
        elif op in _I_OPS:
            w = (_I_OPS[op] << 26) | (reg(a[1]) << 21) | (reg(a[0]) << 16) | imm16(val(a[2]), op in ("addiu", "slti", "sltiu"))
        elif op == "lui":
            w = (15 << 26) | (reg(a[0]) << 16) | imm16(val(a[1]), False)
        elif op in _MEM_OPS:
            off, _, base_r = a[1].partition("(")
            w = (_MEM_OPS[op] << 26) | (reg(base_r[:-1]) << 21) | (reg(a[0]) << 16) | imm16(val(off or "0"), True)
        elif op in ("beq", "bne"):
            w = ((4 if op == "beq" else 5) << 26) | (reg(a[0]) << 21) | (reg(a[1]) << 16) | branch(pc, val(a[2]))
        elif op in ("beqz", "bnez"):
            w = ((4 if op == "beqz" else 5) << 26) | (reg(a[0]) << 21) | branch(pc, val(a[1]))
        elif op == "b":
            w = (4 << 26) | branch(pc, val(a[0]))
        elif op in ("j", "jal"):
            t = val(a[0])
            if (t ^ pc) & 0xF0000000 or t & 3:
                raise ValueError(f"salto invalido para 0x{t:08X}")
            w = j_word(t, link=op == "jal")
        else:
            raise ValueError(f"instrucao nao suportada: {line}")
        words.append(w & 0xFFFFFFFF)
    return words, labels


# Rotinas novas do Hadouken no ar. Simbolos: ver Recipe._air_code.
AIR_ASM = """
# Teste do comando no ar, encadeado depois dos quatro blocos do teleporte (que caem aqui).
air_block:
    ori   v0, zero, AIR_ID          # numero do golpe para a CPU (a da Sakura nunca escolhe 0xE)
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, AIR_SLOT
    lui   a2, %hi(CMD)
    addiu a2, a2, %lo(CMD)
    jal   F_CMD
    addiu a3, sp, 0x18
    andi  v0, v0, 0xFFFF
    beqz  v0, air_resume
    ori   v1, zero, 3
    lbu   v0, 0x1513(s0)            # 3 = no ar
    nop
    bne   v0, v1, air_resume
    move  a0, s0
    ori   a1, zero, 6
    jal   F_CAN_SPECIAL
    ori   a2, zero, AIR_ID
    beqz  v0, air_resume
    nop
    jal   can_fire
    move  a0, s0
    beqz  v0, air_resume
    move  a0, s0
    jal   F_SET_STATE
    ori   a1, zero, 0x13
    j     HADOUKEN_TAIL             # grava o id, a forca e o ganho de barra como no Hadouken
    ori   v0, zero, AIR_ID
air_resume:
    ori   v0, zero, 2               # instrucoes trocadas pelo desvio em 0x80044BD8
    sw    v0, 0x10(sp)
    j     HOOK_RESUME
    move  a0, s0

# v0 = 1 se ha lugar para uma magia do lado de a0 e a outra magia do lado nao esta ativa.
can_fire:
    addiu sp, sp, -0x18
    sw    ra, 0x10(sp)
    sw    s0, 0x14(sp)
    move  s0, a0
    lhu   a0, 0x70(s0)
    jal   F_PROJ_SLOT
    andi  a0, a0, 1
    beqz  v0, cf_out
    nop
    lbu   v0, 0x10BE(v0)
    lhu   a0, 0x70(s0)
    addiu v0, v0, 1
    andi  v0, v0, 1
    sll   v1, v0, 4
    addu  v1, v1, v0
    sll   v1, v1, 2
    subu  v1, v1, v0
    sll   v1, v1, 4
    addu  v1, v1, v0
    sll   v1, v1, 2                 # outra magia * 0x10C4
    andi  a0, a0, 1
    sll   v0, a0, 4
    addu  v0, v0, a0
    sll   v0, v0, 2
    subu  v0, v0, a0
    sll   v0, v0, 4
    addu  v0, v0, a0
    sll   v0, v0, 3                 # lado * 0x2188
    addu  v1, v1, v0
    lui   at, %hi(PROJ_SLOTS)
    addiu at, at, %lo(PROJ_SLOTS)
    addu  at, at, v1
    lbu   v0, 0(at)
    nop
    beqz  v0, cf_yes
    nop
    lbu   v0, 3(at)
    nop
    andi  v0, v0, 0x80
    beqz  v0, cf_out
    move  v0, zero
cf_yes:
    ori   v0, zero, 1
cf_out:
    lw    ra, 0x10(sp)
    lw    s0, 0x14(sp)
    jr    ra
    addiu sp, sp, 0x18

# No lugar de jal F_VEL quando a magia e solta (a0 = magia; 0x40 ja tem a velocidade do Hadouken).
# Magia do ar: direcao do Zanku por forca; a do chao fica sem velocidade vertical.
proj_release:
    lw    t0, 0x10B4(a0)
    sw    zero, 0x2C(a0)
    sw    zero, 0x38(a0)
    lbu   t1, 0x1517(t0)
    ori   t2, zero, AIR_ID
    bne   t1, t2, pr_go
    nop
    lw    t1, 0x10(t0)              # a Sakura solta a magia 0x1700 a frente; o Zanku, 0xE00 (a mao da
    lw    t3, 0x10(a0)              # pose do Akuma): x e z do ponto de saida * 0.609
    nop                             # R3000A: o valor carregado so vale uma instrucao depois
    subu  t3, t3, t1
    sra   t4, t3, 1
    sra   t5, t3, 3
    addu  t4, t4, t5
    sra   t5, t3, 6
    subu  t4, t4, t5
    addu  t4, t4, t1
    sw    t4, 0x10(a0)
    lw    t1, 0x18(t0)
    lw    t3, 0x18(a0)
    nop
    subu  t3, t3, t1
    sra   t4, t3, 1
    sra   t5, t3, 3
    addu  t4, t4, t5
    sra   t5, t3, 6
    subu  t4, t4, t5
    addu  t4, t4, t1
    sw    t4, 0x18(a0)
    lbu   t1, 0x1518(t0)
    nop
    andi  t1, t1, 3
    sll   t1, t1, 3
    lui   t2, %hi(AIR_PROJ)
    addiu t2, t2, %lo(AIR_PROJ)
    addu  t2, t2, t1
    lw    t1, 0(t2)
    lw    t3, 4(t2)
    sw    t1, 0x40(a0)
    sw    t3, 0x2C(a0)
pr_go:
    j     F_VEL
    nop

# No lugar de jal F_MOVE na magia em voo: a magia do ar some ao chegar ao chao.
proj_move:
    addiu sp, sp, -0x18
    sw    ra, 0x10(sp)
    sw    s0, 0x14(sp)
    jal   F_MOVE
    move  s0, a0
    lw    v0, 0x2C(s0)
    nop
    beqz  v0, pm_out
    nop
    lh    v0, 0x16(s0)
    nop
    slti  v0, v0, GROUND_Y
    bnez  v0, pm_out
    nop
    lbu   v1, 0x10C1(s0)            # como no fim da duracao (estado 5: some aos poucos)
    ori   v0, zero, 5
    sb    v0, 4(s0)
    sb    zero, 5(s0)
    sb    zero, 7(s0)
    andi  v1, v1, 0xF9
    sb    v1, 0x10C1(s0)
    sw    zero, 0x2C(s0)
    addiu v0, zero, GROUND_Y
    sh    v0, 0x16(s0)
pm_out:
    lw    ra, 0x10(sp)
    lw    s0, 0x14(sp)
    jr    ra
    addiu sp, sp, 0x18

# Chamadas do handler do Akuma desviadas para cá (a0 = lutador ou magia, como na chamada original).
# No lugar de jal F_INIT_SPRITE na criacao da magia (a0 = magia + 0xC0, 0x48 acabou de ser zerado):
# a magia do ar fica inclinada na direcao em que desce, com o angulo que o Akuma usa para aquela
# forca; a do chao continua reta.
proj_tilt:
    lw    t0, 0xFF4(a0)             # dono (0x10B4 - 0xC0)
    move  t2, zero
    lbu   t1, 0x1517(t0)
    ori   t3, zero, AIR_ID
    bne   t1, t3, pt_set
    nop
    lbu   t1, 0x1518(t0)
    nop
    andi  t1, t1, 3
    sll   t1, t1, 1
    lui   t3, %hi(AIR_TILT)
    addiu t3, t3, %lo(AIR_TILT)
    addu  t3, t3, t1
    lh    t2, 0(t3)
    nop
pt_set:
    j     F_INIT_SPRITE
    sh    t2, -0x78(a0)             # 0x48 - 0xC0

w_init:                             # inicio do golpe: sem carga e sem sinal de soltar
    sw    zero, 0x13A0(a0)
    sw    zero, 0x13A4(a0)
    j     F_SET_ANIM
    sw    zero, 0x13A8(a0)
w_spawn:                            # magia nova (a0) com o indice de imagem zerado, como a Sakura faz
    j     F_SPAWN
    sb    zero, 3(a0)
w_release:                          # quadro 10: a magia da Sakura sai quando 0x13A0 != 0
    ori   t0, zero, 1
    j     F_VEL
    sw    t0, 0x13A0(a0)
"""
# (endereco no Akuma, palavra original, palavra nova ou simbolo) para o handler copiado.
A_HANDLER_PATCHES = (
    (0x80046EF4, 0x24A50316, ("ori", "a1", AIR_ANIM)),       # addiu a1,a1,0x316 (animacao por forca)
    (0x80046EF8, 0x0C04555D, ("jal", "w_init")),              # jal 0x80115574
    (0x80046FF8, 0x92071518, 0x00003821),                     # lbu a3,0x1518(s0) -> move a3,zero
    (0x80046FFC, 0x0C0538F1, ("jal", "w_spawn")),             # jal 0x8014e3c4
    (0x80047000, 0x34060001, ("ori", "a2", S_PROJ_TYPE)),     # tipo 1 (Zanku) -> 0xE (Sakura)
    (0x80047030, 0x3C018004, ("hi", "A_VEL")),
    (0x80047034, 0x24213130, ("lo", "A_VEL")),
    (0x80047058, 0x3C018004, ("hi", "A_VEL+4")),
    (0x8004705C, 0x24213134, ("lo", "A_VEL+4")),
    (0x80047074, 0x0C0567A4, ("jal", "w_release")),           # jal 0x80159e90
    (0x8004707C, 0x34060014, ("ori", "a2", AIR_VOICE)),       # voz 0x14 -> 0x18
    (0x800470C0, 0x24A50319, ("ori", "a1", AIR_ANIM)),        # addiu a1,a1,0x319
    (0x800470EC, 0x2842000B, 0x00001021),                     # sem cancelamento em golpe no ar
)


def a_handler_map(addr):
    """Endereco no handler do Akuma -> deslocamento na copia (os dois trechos ficam juntos)."""
    off = 0
    for lo, hi in A_HANDLER:
        if lo <= addr < hi:
            return off + addr - lo
        off += hi - lo
    return None


A_HANDLER_LEN = sum(hi - lo for lo, hi in A_HANDLER)


def code_layout(files):
    """Posicao (a partir do fim do overlay) de cada rotina nova, logo depois do teleporte:
    rotina da vitoria, rotinas montadas, tabela da magia no ar, velocidades do Akuma e handler."""
    dummy = {k: 0 for k in ("AIR_ID", "AIR_SLOT", "CMD", "HADOUKEN_TAIL", "HOOK_RESUME", "PROJ_SLOTS",
                            "AIR_PROJ", "AIR_TILT", "F_INIT_SPRITE", "F_CMD", "F_CAN_SPECIAL", "F_SET_STATE", "F_PROJ_SLOT",
                            "F_SPAWN", "F_SET_ANIM", "F_VEL", "F_MOVE")}
    dummy["GROUND_Y"] = GROUND_Y
    words, labels = asm(AIR_ASM, 0, dummy)
    off = G_END
    code = {"win_stub": off}
    off += 4 * len(win_stub())
    code["air_asm"] = off
    code.update({k: off + v for k, v in labels.items() if not k.startswith(("cf_", "pr_", "pm_", "pt_", "air_resume"))})
    off += 4 * len(words)
    code["air_proj"] = off
    off += 32
    code["a_vel"] = off
    off += 24
    code["air_tilt"] = off
    off += 8
    code["air_handler"] = off
    off += A_HANDLER_LEN
    return code, off


def air_proj_table(files):
    """Velocidade (0x40) e vy da magia no ar por forca: direcao do Zanku com a rapidez do Hadouken
    sem carga da Sakura (mesma duracao, entao o mesmo percurso)."""
    import math
    exe, aku = files["exe"], files["aku_ovl"]
    e32 = lambda a: u32(exe, 0x800 + a - EXE_BASE)                      # noqa: E731
    zanku = e32(EXE_PROJ_PARAMS + 4 * A_PROJ_TYPE)
    sak = e32(EXE_PROJ_PARAMS + 4 * S_PROJ_TYPE)
    sak_speed = struct.unpack("<i", struct.pack("<I", e32(sak)))[0]
    out = []
    for k in range(3):
        sp = struct.unpack("<i", struct.pack("<I", e32(zanku + 8 * k)))[0]
        vy = struct.unpack_from("<i", aku, A_PROJ_VY - OVL_BASE[0] + 4 * k)[0]
        vx_px, vy_px = sp / 16.0, vy / 65536.0
        scale = (sak_speed / 16.0) / math.hypot(vx_px, vy_px)
        out.append((round(sp * scale), -round(vy * scale)))     # vy < 0: desce (y cresce para baixo)
    return tuple(out)


def win_stub():
    """v0 = 1 se a partida nao esta decidida (vitoria de round), 0 se esta (vitoria da luta)."""
    hi, lo = hi_lo(MATCH_STATE)
    return (lui(V0, hi),
            0x94000000 | (V0 << 21) | (V0 << 16) | lo,              # lhu v0,lo(v0)
            0,                                                       # nop (atraso da carga no R3000A)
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
        self.code, self.code_end = code_layout(files)
        self.code = {k: self.g(v) for k, v in self.code.items()}
        self.layout, self.alloc = data_layout(files, self.code_end)
        self._build()

    # helpers ------------------------------------------------------------------------------
    def g(self, off):
        return self.gap + off

    def at(self, loc):
        """("gap", deslocamento) ou ("pac", deslocamento no PAC) -> endereco deste lado."""
        kind, off = loc
        return (self.gap if kind == "gap" else self.pac) + off

    def air_syms(self):
        return {"AIR_ID": AIR_ID, "AIR_SLOT": AIR_SLOT, "CMD": S_HADOUKEN_CMD + self.d,
                "HADOUKEN_TAIL": S_HADOUKEN_TAIL + self.d, "HOOK_RESUME": S_HOOK_RESUME + self.d,
                "PROJ_SLOTS": PROJ_SLOTS, "AIR_PROJ": self.code["air_proj"], "GROUND_Y": GROUND_Y,
                "AIR_TILT": self.code["air_tilt"], "F_INIT_SPRITE": F_INIT_SPRITE,
                "F_CMD": F_CMD, "F_CAN_SPECIAL": F_CAN_SPECIAL, "F_SET_STATE": F_SET_STATE,
                "F_PROJ_SLOT": F_PROJ_SLOT, "F_SPAWN": F_SPAWN, "F_SET_ANIM": F_SET_ANIM,
                "F_VEL": F_VEL, "F_MOVE": F_MOVE}

    def _air_code(self):
        """Rotinas montadas, tabelas e o handler do Zanku copiado do Akuma com os ajustes."""
        words, labels = asm(AIR_ASM, self.code["air_asm"], self.air_syms())
        for k, w in enumerate(words):
            self.w32(self.code["air_asm"] + 4 * k, w)
        for name in ("air_block", "can_fire", "proj_release", "proj_move", "proj_tilt", "w_init", "w_spawn", "w_release"):
            if labels[name] != self.code[name]:
                raise ValueError(f"rotulo {name} fora do lugar")
        table = air_proj_table(self.files)
        for k, (speed, vy) in enumerate(table + table[-1:]):          # 4a entrada = forte
            self.w32(self.code["air_proj"] + 8 * k, speed)
            self.w32(self.code["air_proj"] + 8 * k + 4, vy)
        self.copy("aku_ovl", A_VEL - OVL_BASE[0], 24, self.code["a_vel"])
        self.copy("aku_ovl", A_TILT - OVL_BASE[0], 8, self.code["air_tilt"])

        aku = self.files["aku_ovl"]
        h = self.code["air_handler"]
        for lo, hi in A_HANDLER:
            self.copy("aku_ovl", lo - OVL_BASE[0], hi - lo, h + a_handler_map(lo))
        patched = {}
        for addr, old, new in A_HANDLER_PATCHES:
            if u32(aku, addr - OVL_BASE[0]) != old:
                raise ValueError(f"Akuma: palavra inesperada em 0x{addr:08X}")
            if isinstance(new, int):
                word = new
            elif new[0] == "ori":
                word = ori(REGS[new[1]], 0, new[2])
            elif new[0] == "jal":
                word = j_word(self.code[new[1]], link=True)
            else:
                target = self.code["a_vel"] + (4 if new[1].endswith("+4") else 0)
                hh, ll = hi_lo(target)
                word = lui(AT, hh) if new[0] == "hi" else addiu(AT, AT, ll)
            patched[addr] = word
        for lo, hi in A_HANDLER:
            for a in range(lo, hi, 4):
                w = u32(aku, a - OVL_BASE[0])
                dst = h + a_handler_map(a)
                op = w >> 26
                if a in patched:
                    word = patched[a]
                elif op in (2, 3):
                    tgt = (a & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                    if a_handler_map(tgt) is not None:
                        word = j_word(h + a_handler_map(tgt), link=op == 3)
                    elif EXE_BASE <= tgt < 0x801C0000:
                        continue
                    else:
                        raise ValueError(f"Akuma: salto sem destino conhecido em 0x{a:08X}")
                elif op in (1, 4, 5, 6, 7):
                    off = w & 0xFFFF
                    tgt = a + 4 + ((off - 0x10000 if off & 0x8000 else off) << 2)
                    m = a_handler_map(tgt)
                    if m is None:
                        raise ValueError(f"Akuma: desvio para fora da copia em 0x{a:08X}")
                    new_off = ((h + m) - (dst + 4)) >> 2
                    word = (w & 0xFFFF0000) | (new_off & 0xFFFF)
                elif op == 15 and (w & 0xFFFF) in (0x8004, 0x8005):
                    raise ValueError(f"Akuma: endereco do overlay sem ajuste em 0x{a:08X}")
                else:
                    continue
                if word != w:
                    self.w32(dst, word)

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
        stub = self.g(G_STUB)                                # segue para o teste do Hadouken no ar,
        self.w32(stub + 0, j_word(self.code["air_block"]))   # que devolve o controle a 0x80044BE0
        self.w32(stub + 4, 0)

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
        self.w32(tab + AIR_ID * 4, self.code["air_handler"])          # Hadouken no ar

        # 5. Animacoes: registro 0 da Sakura sai do lugar para o indice crescer tres entradas.
        self.copy("sak_pac", PAC_BANK + S_REC0_OFF, S_REC0_LEN, self.g(G_REC0))
        self.copy("ryu_pac", PAC_BANK + R_REC_OFF, R_REC_LEN, self.g(G_RECS))
        self.copy("ryu_pac", PAC_BANK + R_POSE_OFF, R_POSE_LEN, self.g(G_POSES))
        delta = (self.g(G_POSES) - self.bank - R_POSE_OFF) & 0xFFFFFFFF
        for off, frames in R_REC:
            self.ops.append(("rebase", self.g(G_RECS) + off + 8 + 4, frames + 1, delta))

        # 5b. Codigo novo (rotina da vitoria e Hadouken no ar) e as cinco animacoes novas (Ryu,
        # Kairi e o Zanku do Akuma): registro com terminador (e operando de salto), poses em pedacos
        # na area livre e nos trechos liberados do PAC, ponteiros das poses rebaseados.
        for k, word in enumerate(win_stub()):
            self.w32(self.code["win_stub"] + 4 * k, word)
        self._air_code()
        new_idx = {(a["src"], a["sidx"]): NEW_FIRST + k for k, a in enumerate(self.layout)}
        for a in self.layout:
            dst_rec = self.at(a["rec_at"])
            if a["keep"] is None:
                self.copy(a["src"], a["rec"], a["len"], dst_rec)
            else:                           # cortada: os primeiros pares e um terminador "para"
                self.copy(a["src"], a["rec"], 8 + 8 * a["keep"], dst_rec)
                self.w32(dst_rec, (u32(self.files[a["src"]], a["rec"]) & 0xFFFF0000) | (a["keep"] - 1))
                self.w32(dst_rec + 8 + 8 * a["keep"], 0)
                self.w32(dst_rec + 8 + 8 * a["keep"] + 4, TERM_STOP)
            for c in a["chunks"]:
                dst = self.at(c["dst"])
                self.copy(a["src"], PAC_BANK + c["src"], (c["len"] + 3) & ~3, dst)
                delta = (dst - self.bank - c["src"]) & 0xFFFFFFFF
                self.ops.append(("rebase", dst_rec + 8 + 8 * c["first"] + 4, c["count"], delta))
            if a["jump"]:
                tgt = (a["src"], a["target"] & 0xFF)
                self.w32(dst_rec + 8 + 8 * (a["n"] + 2) + 4, 0x300 | new_idx[tgt], None)

        # 6. Remendos no que o jogo carregou (so depois de a area livre estar pronta).
        rel = lambda a: (a - self.bank) & 0xFFFFFFFF   # noqa: E731
        box = self.pac + u32(self.files["sak_pac"], PAC_W_BOX)
        for k in range(3):
            self.w32(box + (S_ANIMS[k] & 0x3FF) * 4, 0, S_BOX_OLD[k])
        sak_pac = self.files["sak_pac"]
        for bid in BOX_WORDS:               # ids novos sem caixas, como no Ryu (guarda: valor do disco)
            self.w32(box + (bid & 0x3FF) * 4, 0, u32(sak_pac, u32(sak_pac, PAC_W_BOX) + (bid & 0x3FF) * 4))
        for k, a in enumerate(self.layout):
            self.w32(self.bank + (NEW_FIRST + k) * 4, rel(self.at(a["rec_at"])), None)
        self.w32(self.bank + NEW_TOTAL * 4, SENTINEL, None)
        # Animacoes liberadas: o indice passa a apontar para uma animacao nova valida.
        by_id = {a["id"]: a for a in self.layout}
        for idx, target in FREED_ANIMS.items():
            self.w32(self.bank + idx * 4, rel(self.at(by_id[target]["rec_at"])), bank_offsets(sak_pac)[idx])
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
        self.w32(PATCH_RAND + self.d, j_word(self.code["win_stub"], link=True), old)
        # Magia da Sakura: velocidade ao soltar (direcao do Zanku no ar) e chegada ao chao.
        for addr, name, target in ((S_PROJ_RELEASE, "proj_release", F_VEL), (S_PROJ_MOVE, "proj_move", F_MOVE),
                                   (S_PROJ_INIT, "proj_tilt", F_INIT_SPRITE)):
            self.w32(addr + self.d, j_word(self.code[name], link=True), j_word(target, link=True))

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
    files["exe"] = iso.read_file(EXE_FILE)
    return files


def stock_mem(side, files):
    mem = Mem()
    mem.map(OVL_BASE[side], files["sak_ovl"][side] + bytes(OVL_WINDOW - SAKURA_OVL_SIZE))
    mem.map(PAC_BASE[side], files["sak_pac"])
    return mem


# --- conferencias estaticas --------------------------------------------------------------------
def check_air(rec, mem, files, md, need, side):
    """Hadouken no ar: desvio do teste de comando, tabela da magia, codigo novo, ganchos e copias."""
    tag = f"lado {side + 1}"
    c = rec.code
    stub = rec.g(G_STUB)
    need(mem.r32(stub) == j_word(c["air_block"]) and mem.r32(stub + 4) == 0, f"{tag}: desvio para o teste no ar")
    table = air_proj_table(files)
    for k, (speed, vy) in enumerate(table + table[-1:]):
        need(mem.r32(c["air_proj"] + 8 * k) == speed and mem.r32(c["air_proj"] + 8 * k + 4) == vy & 0xFFFFFFFF,
             f"{tag}: tabela da magia no ar, forca {k}")
    need(mem.read(c["a_vel"], 24) == files["aku_ovl"][A_VEL - OVL_BASE[0]:][:24], f"{tag}: velocidades do Akuma")
    tilt = struct.unpack("<3h", mem.read(c["air_tilt"], 6))
    need(tilt == AIR_TILT_EXPECTED, f"{tag}: inclinacao da magia no ar {tilt}")
    for addr, name in ((S_PROJ_RELEASE, "proj_release"), (S_PROJ_MOVE, "proj_move"), (S_PROJ_INIT, "proj_tilt")):
        need(mem.r32(addr + rec.d) == j_word(c[name], link=True), f"{tag}: gancho da magia em 0x{addr:08X}")

    # Codigo novo: tudo decodifica; desvios ficam na propria regiao; saltos para o executavel, para
    # o proprio codigo ou para os pontos de volta conhecidos da Sakura.
    known = {S_HOOK_RESUME + rec.d, S_HADOUKEN_TAIL + rec.d}
    own = set(c[k] for k in ("air_block", "can_fire", "proj_release", "proj_move", "proj_tilt", "w_init", "w_spawn", "w_release"))
    for name, start, end in (("rotinas", c["air_asm"], c["air_proj"]),
                             ("handler", c["air_handler"], c["air_handler"] + A_HANDLER_LEN)):
        code = mem.read(start, end - start)
        decoded = list(md.disasm(code, start))
        need(len(decoded) == (end - start) // 4, f"{tag} {name}: instrucao que nao decodifica")
        for ins in decoded:
            w = u32(code, ins.address - start)
            op = w >> 26
            if op in (2, 3):
                tgt = (ins.address & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                ok = EXE_BASE <= tgt < 0x801C0000 or tgt in known or tgt in own or (op == 2 and start <= tgt < end)
                need(ok, f"{tag} {name}: salto para 0x{tgt:08X} em 0x{ins.address:08X}")
            elif op in (1, 4, 5, 6, 7):
                off = w & 0xFFFF
                tgt = ins.address + 4 + ((off - 0x10000 if off & 0x8000 else off) << 2)
                need(start <= tgt < end, f"{tag} {name}: desvio para fora em 0x{ins.address:08X}")
            elif op == 15 and (w & 0xFFFF) in (0x8004, 0x8005, 0x8009, 0x800A):
                nxt = u32(code, ins.address - start + 4)
                lo = nxt & 0xFFFF
                tgt = ((w & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)
                need(c["air_proj"] <= tgt < c["air_handler"] or tgt == S_HADOUKEN_CMD + rec.d,
                     f"{tag} {name}: endereco 0x{tgt:08X} fora das tabelas novas")
    # R3000A sem interlock: o registro de um load nao pode ser lido na instrucao seguinte.
    def reads(w):
        op = w >> 26
        if op == 0:
            return {(w >> 21) & 31, (w >> 16) & 31}
        if op in (2, 3, 15):
            return set()
        if op in (0x28, 0x29, 0x2B, 4, 5):
            return {(w >> 21) & 31, (w >> 16) & 31}
        return {(w >> 21) & 31}
    for start, end in ((c["win_stub"], c["air_proj"]), (c["air_handler"], c["air_handler"] + A_HANDLER_LEN)):
        for a in range(start, end - 4, 4):
            w = mem.r32(a)
            if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25) and (w >> 16) & 31 in reads(mem.r32(a + 4)) - {0}:
                need(False, f"{tag}: uso do registro carregado logo depois do load em 0x{a:08X}")
    # O handler copiado: as palavras que nao foram remendadas sao as do Akuma.
    aku = files["aku_ovl"]
    changed = 0
    for lo, hi in A_HANDLER:
        for a in range(lo, hi, 4):
            if mem.r32(c["air_handler"] + a_handler_map(a)) != u32(aku, a - OVL_BASE[0]):
                changed += 1
    need(changed <= len(A_HANDLER_PATCHES) + 12, f"{tag}: handler do Akuma com {changed} palavras trocadas")

    # Copias: destino na area livre ou nos trechos liberados do PAC, sem sobreposicao.
    free = [(rec.pac + lo, rec.pac + hi) for lo, hi in freed_regions(files["sak_pac"])]
    gap = (rec.gap, rec.gap + OVL_WINDOW - SAKURA_OVL_SIZE)
    spans = []
    for op in rec.ops:
        if op[0] == "copy":
            _, _src, _off, length, dst, _crc = op
            inside = gap[0] <= dst and dst + length <= gap[1] or any(lo <= dst and dst + length <= hi for lo, hi in free)
            need(inside and dst % 4 == 0 and length % 4 == 0, f"{tag}: copia fora das areas livres em 0x{dst:08X}")
            spans.append((dst, dst + length))
    spans.sort()
    for (a0, a1), (b0, _b1) in zip(spans, spans[1:]):
        need(a1 <= b0, f"{tag}: copias sobrepostas em 0x{b0:08X}")


def check(files):
    from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    ryu, ryu2 = files["ryu_ovl"], files["ryu_ovl2"]
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    need(len(files["sak_ovl"][0]) == SAKURA_OVL_SIZE == len(files["sak_ovl"][1]), "tamanho do overlay da Sakura")
    code, code_end = code_layout(files)
    layout, _alloc = data_layout(files, code_end)
    need(code_end <= OVL_WINDOW - SAKURA_OVL_SIZE, f"area livre insuficiente para o codigo: fim 0x{code_end:X}")
    need(NEW_TOTAL * 4 + 4 <= S_REC0_OFF + S_REC0_LEN, "indice do banco invade o primeiro registro")
    need(air_proj_table(files) == AIR_PROJ_EXPECTED, f"magia no ar: velocidades {air_proj_table(files)}")
    aku = files["aku_ovl"]
    need(aku[0x1A0:0x1AC] == files["sak_ovl"][0][S_HADOUKEN_CMD - OVL_BASE[0]:][:12], "comando 236+P difere do Zanku")
    for side in (0, 1):
        so = files["sak_ovl"][side]
        for addr, word in ((S_PROJ_RELEASE, j_word(F_VEL, True)), (S_PROJ_MOVE, j_word(F_MOVE, True)),
                           (S_PROJ_INIT, j_word(F_INIT_SPRITE, True)),
                           (S_HADOUKEN_TAIL, 0xA2021517)):
            need(u32(so, addr - OVL_BASE[0]) == word, f"lado {side + 1}: palavra original em 0x{addr:08X}")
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
        for name, start, length in (("decisao", rec.g(G_DECISION), R_DECISION_LEN + 8),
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
                        known = tgt in (S_EXIT + rec.d, S_HOOK_RESUME + rec.d, rec.code["air_block"])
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
            if i in FREED_ANIMS:
                k = [a["id"] for a in layout].index(FREED_ANIMS[i])
                need(mem.r32(bank + 4 * i) == mem.r32(bank + 4 * (NEW_FIRST + k)), f"lado {side + 1}: indice liberado 0x{i:X}")
            else:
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

        # Animacoes novas: mesmos bytes de pose e duracoes da origem (a do Zanku ate AIR_FRAMES),
        # terminador correto, operando de salto remapeado para um id novo existente.
        ids_new = {(a["src"], a["sidx"]): 0x300 | (NEW_FIRST + k) for k, a in enumerate(layout)}
        for k, a in enumerate(layout):
            pac_src, n = files[a["src"]], a["frames_out"] - 1
            i = NEW_FIRST + k
            rec_addr = (bank + mem.r32(bank + 4 * i)) & 0xFFFFFFFF
            need(rec_addr == rec.at(a["rec_at"]), f"lado {side + 1}: indice 0x{i:X} aponta fora do bloco novo")
            hdr, durs, poses = anim(mem, i)
            want_hdr = struct.pack("<H", n) + pac_src[a["rec"] + 2:a["rec"] + 8]
            need(hdr == want_hdr, f"lado {side + 1}: cabecalho da animacao 0x{a['id']:X}")
            need(durs == [u32(pac_src, a["rec"] + 8 + 8 * q) for q in range(n + 1)] + [0], f"lado {side + 1}: duracoes da animacao 0x{a['id']:X}")
            want = [pac_src[PAC_BANK + u32(pac_src, a["rec"] + 8 + 8 * q + 4):][:POSE_LEN] for q in range(n + 1)]
            need(poses == want, f"lado {side + 1}: poses da animacao 0x{a['id']:X}")
            term = TERM_STOP if a["keep"] is not None else a["term"]
            need(mem.r32(rec_addr + 8 + 8 * (n + 1) + 4) == term, f"lado {side + 1}: terminador da animacao 0x{a['id']:X}")
            if a["jump"]:
                operand = mem.r32(rec_addr + 8 + 8 * (n + 2) + 4)
                need(operand == ids_new.get((a["src"], a["target"] & 0xFF)) and 0x300 <= operand < 0x300 + NEW_TOTAL,
                     f"lado {side + 1}: operando de salto da animacao 0x{a['id']:X}")
            else:
                need(a["term"] in (TERM_STOP, TERM_REPEAT), f"lado {side + 1}: terminador desconhecido 0x{a['id']:X}")
            spans = [(rec.at(c["dst"]), rec.at(c["dst"]) + c["len"]) for c in a["chunks"]]
            for q in range(n + 1):           # ponteiros das poses dentro de um pedaco copiado
                ptr = (bank + mem.r32(rec_addr + 8 + 8 * q + 4)) & 0xFFFFFFFF
                need(any(lo <= ptr and ptr + POSE_LEN <= hi for lo, hi in spans),
                     f"lado {side + 1}: ponteiro de pose fora do bloco (0x{a['id']:X}, quadro {q})")
        box_addr = rec.pac + u32(files["sak_pac"], PAC_W_BOX)
        for bid in BOX_WORDS + tuple(S_ANIMS):
            need(mem.r32(box_addr + (bid & 0x3FF) * 4) == 0, f"lado {side + 1}: caixas do id 0x{bid:X} nao zeradas")
        # O codigo remendado (cenas de pose) e a rotina curta do lugar do sorteio.
        for addr, anim_id in ((PATCH_FLASH, 0x333), (PATCH_FINAL, 0x334), (PATCH_WIN_FIGHT, 0x333),
                              (PATCH_WIN_ROUND, 0x335)):
            need(mem.r32(addr + rec.d) == ori(A1, 0, anim_id), f"lado {side + 1}: remendo 0x{addr:08X}")
        need(mem.r32(PATCH_WIN_TRIGGER + rec.d) == ori(V0, 0, 0x336), f"lado {side + 1}: gatilho 0x{PATCH_WIN_TRIGGER:08X}")
        stub_at = rec.code["win_stub"]
        need(mem.r32(PATCH_RAND + rec.d) == j_word(stub_at, link=True), f"lado {side + 1}: jal da rotina curta")
        stub = [mem.r32(stub_at + 4 * q) for q in range(len(win_stub()))]
        need(tuple(stub) == win_stub() and stub[-2] == 0x03E00008, f"lado {side + 1}: rotina curta")
        for q, ins in enumerate(md.disasm(b"".join(struct.pack("<I", w) for w in stub), stub_at)):
            need(ins.mnemonic in ("lui", "lhu", "nop", "srl", "jr", "xori"), f"lado {side + 1}: rotina curta decodifica {ins.mnemonic}")

        # Tabela de handlers e despacho.
        tab = rec.g(G_HANDLERS)
        for i in range(S_HANDLERS_N):
            need(mem.r32(tab + 4 * i) == stock.r32(S_HANDLERS + rec.d + 4 * i), f"lado {side + 1}: handler {i}")
        for i in TELEPORT_IDS:
            need(mem.r32(tab + 4 * i) == rec.g(G_HANDLER), f"lado {side + 1}: handler do id 0x{i:X}")
        need(mem.r32(tab + 4 * AIR_ID) == rec.code["air_handler"], f"lado {side + 1}: handler do Hadouken no ar")
        check_air(rec, mem, files, md, need, side)
        w0, w1 = mem.r32(S_DISPATCH + rec.d), mem.r32(S_DISPATCH + rec.d + 4)
        lo = w1 & 0xFFFF
        need(((w0 & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo) == tab, f"lado {side + 1}: despacho")

    # Cores: nada fica mais claro (fora o vermelho dos olhos), nada vira transparente, e os olhos
    # das tres roupas ocupam os mesmos texels.
    pac = files["sak_pac"]
    ops, colors = pac_ops(files)
    lum = lambda v: (v & 31) + (v >> 5 & 31) + (v >> 10 & 31)   # noqa: E731
    sec_cluts = {tim_layout(pac, sec)[0] for sec in PAL_SECTIONS}
    # cores escolhidas a mao podem ser mais claras que a original; as outras regras continuam valendo
    by_hand = {tim_layout(pac, sec)[0] + 2 * (pal * 16 + idx) for sec, pal, idx in palette_edits()}
    for op in ops:
        if op[0] != "pal":
            continue
        _, off, n, first, _crc = op
        for i in range(n):
            old, new = u32(pac, off + 2 * i) & 0xFFFF, colors[first + i]
            eye = off in sec_cluts and i // 16 == 0 and i % 16 == EYE_INDEX
            need((old == 0) == (new == 0), f"cor 0x{off + 2 * i:X}: transparencia mudou")
            need((old & 0x8000) == (new & 0x8000) or eye, f"cor 0x{off + 2 * i:X}: bit STP mudou")
            need(eye or off not in sec_cluts or off + 2 * i in by_hand or lum(new) <= lum(old), f"cor 0x{off + 2 * i:X}: ficou mais clara")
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
    out += ["};", "",
            "/* Trechos do PAC da Sakura (deslocamento a partir da base do PAC) liberados pelas animacoes",
            "   que a Evil Sakura deixou de usar: destino permitido para copias, alem da area livre. */",
            "static const uint32_t es_pac_free[][2] = {"]
    out += [f"    {{0x{lo:X}u, 0x{hi:X}u}}," for lo, hi in freed_regions(files["sak_pac"])]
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
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "evil_sakura" / "evil_sakura_recipe.h"))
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
