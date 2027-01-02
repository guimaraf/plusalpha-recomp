#!/usr/bin/env python3
"""Imagens de codigo das variantes Sagat, Evil Sakura, Hayate, Blanka e Kairi, e dos lutadores do jogo com um patch, para o AOT (build estatico).

O plugin `extra_mods/extra_characters` reescreve a janela de codigo do overlay do lutador
(base .. base+0xB800) uma vez por carga, no gancho 0x8018ED60. Os bytes finais sao
deterministicos a partir do disco alpha e das receitas (`*_recipe.h`): este gerador refaz, na mesma
ordem e com as mesmas palavras do C, o conteudo da janela e grava, por variante e por lado:

    <dir>/<NOME>.bin    corpo da imagem (base do overlay ate o ultimo byte escrito ou do arquivo)
    <dir>/<NOME>.json   manifesto: load_addr, sha256, entries e excluded_ranges (sha256, reason)

Duas imagens por lutador: SAGAT_1, SAGAT_2 (OVL/PL0C_1.OVL em 0x80043000, OVL2/PL0C_2.OVL em 0x8008CA00),
EVIL_SAKURA_1 e EVIL_SAKURA_2 (OVL/PL19_1.OVL e OVL2/PL19_2.OVL), HAYATE_1 e HAYATE_2 (OVL/PL01_1.OVL e
OVL2/PL01_2.OVL), BLANKA_1 e BLANKA_2 (OVL/PL08_1.OVL e OVL2/PL08_2.OVL), KAIRI_1 e KAIRI_2 (OVL/PL00_1.OVL e OVL2/PL00_2.OVL), PULLUM_1 e PULLUM_2 (OVL/PL04_1.OVL e
OVL2/PL04_2.OVL; plugin `extra_mods/character_patches`, mesmo gancho), CHUNLI_1 e CHUNLI_2 (OVL/PL0E_1.OVL e
OVL2/PL0E_2.OVL, mesmo plugin) e os lutadores com golpes do EX2 pela receita comum (EX2_PATCHES). O pipeline AOT
(`aot_overlay_pipeline.py`, metodo `generated_image_files`) le esses arquivos por `--generated-dir`;
`aot/gen_profile.py` usa o manifesto para declarar `entries`/`excluded_ranges` no perfil.

Regras de cada imagem:
  - bytes do arquivo de estoque (setores inteiros, como o jogo le) ficam como estao;
  - bytes que o plugin escreve vem das palavras dos `*_recipe.h` (nenhum disco do EX2 e preciso);
  - bytes que nem o arquivo nem o plugin tocam (RAM antiga de outro overlay) ficam zero e entram em
    `excluded_ranges` ("unwritten tail: stale RAM");
  - dados dentro dos blocos novos (tabelas, rascunho, animacoes) e os 0x70 bytes de voz que dependem
    do disco EX2 em tempo de execucao tambem entram em `excluded_ranges`, para nao virarem funcoes;
  - `entries`: inicios das rotinas novas, alvos de j/jal gravados pelo plugin para dentro do codigo novo
    e alvos de ponteiros gravados em tabelas de despacho.

Uso:
  python xc_variant_images.py --disc <cue> --out-dir <pasta>     grava .bin e .json
  python xc_variant_images.py check --disc <cue>                 determinismo e guardas das receitas
"""
import argparse
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PROJECT = TOOLS_DIR.parent
FRAMEWORK = PROJECT.parent / "psxrecomp"
sys.path[:0] = [str(TOOLS_DIR), str(FRAMEWORK / "tools")]

OVL_BASE = (0x80043000, 0x8008CA00)       # overlay do lutador, lado 1 / lado 2
PAC_BASE = (0x8004E800, 0x80098200)
SIDE_DELTA = OVL_BASE[1] - OVL_BASE[0]    # 0x49A00
WINDOW = 0xB800                           # ES_OVL_WINDOW: base do overlay ate o PAC
SG_OVL_READ = 0x9800                      # sagat.h: overlay do Ryu em setores inteiros
SAKURA_OVL_SIZE = 0x8000                  # evil_sakura.c: ES_OVL_SIZE

EXTRA = PROJECT / "extra_mods" / "extra_characters"
HEADERS = {
    "es": EXTRA / "evil_sakura" / "evil_sakura_recipe.h",
    "throw": EXTRA / "sagat" / "sagat_throw_recipe.h",
    "special": EXTRA / "sagat" / "sagat_special_recipe.h",
    "super": EXTRA / "sagat" / "sagat_super_recipe.h",
    "voice": EXTRA / "sagat" / "sagat_voice_recipe.h",
    "hayate": EXTRA / "hayate" / "hayate_moves_recipe.h",
    "blanka": EXTRA / "blanka" / "blanka_moves_recipe.h",
    "kairi": EXTRA / "kairi" / "kairi_moves_recipe.h",
    "pullum": PROJECT / "extra_mods" / "character_patches" / "pullum_patch_recipe.h",
    "chunli": PROJECT / "extra_mods" / "character_patches" / "chunli_patch_recipe.h",
    "pullum_wind": PROJECT / "extra_mods" / "character_patches" / "pullum_wind_recipe.h",
    "guile": PROJECT / "extra_mods" / "character_patches" / "guile_patch_recipe.h",
    "allen": PROJECT / "extra_mods" / "character_patches" / "allen_patch_recipe.h",
    "ryu": PROJECT / "extra_mods" / "character_patches" / "ryu_patch_recipe.h",
    "cjack": PROJECT / "extra_mods" / "character_patches" / "cjack_patch_recipe.h",
    "zangief": PROJECT / "extra_mods" / "character_patches" / "zangief_patch_recipe.h",
    "secret_speed": PROJECT / "extra_mods" / "character_patches" / "secret_speed_recipe.h",
}

# arquivo do overlay de estoque de cada variante, por lado
STOCK_FILE = {
    "SAGAT": ("OVL/PL0C_1.OVL", "OVL2/PL0C_2.OVL"),
    "EVIL_SAKURA": ("OVL/PL19_1.OVL", "OVL2/PL19_2.OVL"),
    "HAYATE": ("OVL/PL01_1.OVL", "OVL2/PL01_2.OVL"),
    "BLANKA": ("OVL/PL08_1.OVL", "OVL2/PL08_2.OVL"),
    "KAIRI": ("OVL/PL00_1.OVL", "OVL2/PL00_2.OVL"),
    "PULLUM": ("OVL/PL04_1.OVL", "OVL2/PL04_2.OVL"),
    "CHUNLI": ("OVL/PL0E_1.OVL", "OVL2/PL0E_2.OVL"),
    "GUILE": ("OVL/PL09_1.OVL", "OVL2/PL09_2.OVL"),
    "ALLEN": ("OVL/PL07_1.OVL", "OVL2/PL07_2.OVL"),
    "RYU": ("OVL/PL0C_1.OVL", "OVL2/PL0C_2.OVL"),
    "CJACK": ("OVL/PL08_1.OVL", "OVL2/PL08_2.OVL"),
    "ZANGIEF": ("OVL/PL0F_1.OVL", "OVL2/PL0F_2.OVL"),
    "AKUMA": ("OVL/PL10_1.OVL", "OVL2/PL10_2.OVL"),
    "SHIN_AKUMA": ("OVL/PL11_1.OVL", "OVL2/PL11_2.OVL"),
    "EVIL_RYU": ("OVL/PL12_1.OVL", "OVL2/PL12_2.OVL"),
}
VARIANTS = [(name, side) for name in ("SAGAT", "EVIL_SAKURA", "HAYATE", "BLANKA", "KAIRI", "PULLUM", "CHUNLI", "GUILE", "RYU", "CJACK", "ZANGIEF", "ALLEN", "AKUMA", "SHIN_AKUMA", "EVIL_RYU") for side in (0, 1)]

REASON_STALE = "unwritten tail: stale RAM"
REASON_DATA = "plugin-written data table inside the generated block (not code)"
# Entradas que a derivacao nao alcanca (enderecos do lado 1). Um ponto de volta de desvio no meio de uma rotina de estoque vira raiz
# e corta a rotina antes do `jr ra`: o compilador a descarta e o que sobra roda no interpretador. Na vitoria do Ryu (0x8004823C, com os
# desvios win_leg, win_a e win_b do Sagat) entram o comeco e os alvos da tabela de estados (0x8004C594); 0x80045A7C e um ramo do Tiger
# Storm, depois de outra raiz. 0x80045158 e a recusa do Hadouken do Ryu, para onde o portao da magia do Sagat salta (GATE_NO).
EXTRA_ENTRIES = {"SAGAT": (0x80045158, 0x80045A7C, 0x8004823C, 0x80048280, 0x80048368, 0x800483D4, 0x80048444, 0x80048514, 0x80048590,
                           0x80048610, 0x80048618),
                 # links da Evil Sakura (evil_sakura_recipe.py, LINK_LABELS e HARU_START): rotinas novas em cima dos handlers
                 # de estoque, alcancadas so por `j`, os tres handlers que saltam para elas, o fim do teste do Haru-Ichiban e
                 # o fim comum da decisao, para onde ele salta; e o fim do teste do Hadouken, para onde o do ar salta
                 "EVIL_SAKURA": (0x80044618, 0x80044624, 0x8004468C, 0x80044698, 0x800446E4, 0x80044700, 0x8004470C, 0x80044A84, 0x80044D6C, 0x80044ECC,
                                 0x800469B0, 0x800469EC),      # Shungoku-Satsu de nivel 3 (SECRET_ASM): pay3 e hit2
                 # fim comum dos passos do Grand Slam Crasher: cada passo e uma raiz (tabela de estados) e chega la por desvio
                 "CJACK": (0x8004B0AC,),
                 # o handler e a cena do Shungoku-Satsu, onde o plugin troca palavras (SECRET_SPEED)
                 "AKUMA": (0x80047DF8, 0x800488FC), "SHIN_AKUMA": (0x80047DF8, 0x800488FC), "EVIL_RYU": (0x800476C8, 0x80047D88)}
REASON_RUNTIME = "depends on the EX2 disc at run time (voice lines, animations or effect packets); zero placeholder"


class GeneratorError(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise GeneratorError(message)


# --- Cabecalhos *_recipe.h -------------------------------------------------------------------------------------
def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _tokens(body, enums):
    """Texto entre chaves -> listas aninhadas de inteiros/strings."""
    out, stack, pos = [], [], 0
    token = re.compile(r'\s*(?:(\{)|(\})|(,)|"([^"]*)"|(0x[0-9A-Fa-f]+|\d+)[uU]?|([A-Za-z_]\w*))')
    current = out
    while pos < len(body):
        m = token.match(body, pos)
        if not m:
            if body[pos:].strip():
                raise GeneratorError(f"cabecalho: token inesperado perto de {body[pos:pos + 30]!r}")
            break
        pos = m.end()
        if m.group(1):
            new = []
            current.append(new)
            stack.append(current)
            current = new
        elif m.group(2):
            current = stack.pop()
        elif m.group(3):
            continue
        elif m.group(4) is not None:
            current.append(m.group(4))
        elif m.group(5):
            current.append(int(m.group(5), 0))
        else:
            current.append(enums[m.group(6)] if m.group(6) in enums else m.group(6))
    return out


def parse_header(path):
    """{nome: valor} de arrays/structs `static const ... nome[...] = {...};` e de `#define NOME 0x..u`."""
    raw = Path(path).read_text(encoding="utf-8")
    text = _strip_comments(raw)
    enums = {}
    for m in re.finditer(r"enum\s*\{([^}]*)\}", text):
        for index, name in enumerate(n.strip() for n in m.group(1).split(",") if n.strip()):
            enums[name] = index
    values = {}
    for m in re.finditer(r"^#define\s+(\w+)\s+(0x[0-9A-Fa-f]+|\d+)[uU]?\s*$", text, flags=re.M):
        values[m.group(1)] = int(m.group(2), 0)
    for m in re.finditer(r"static\s+const\s+(?!Ex2Patch\b)[\w\s\*]+?\b(\w+)\s*(?:\[[^\]]*\]\s*)*=\s*\{", text):
        start, depth, i = m.end() - 1, 0, m.end() - 1
        while True:
            depth += (text[i] == "{") - (text[i] == "}")
            i += 1
            if depth == 0:
                break
        values[m.group(1)] = _tokens(text[start:i], enums)[0]
    return values


def load_headers():
    return {key: parse_header(path) for key, path in HEADERS.items()}


# --- Imagem ------------------------------------------------------------------------------------------------------
# classe de cada byte da janela
STOCK, CODE, DATA, UNWRITTEN, RUNTIME = range(5)


class Window:
    """RAM da janela do overlay (base .. +0xB800) depois do que o jogo leu e do que o plugin escreveu."""

    def __init__(self, side, stock_bytes, segments):
        self.side = side
        self.base = OVL_BASE[side]
        self.ram = bytearray(WINDOW)
        self.cls = bytearray([UNWRITTEN]) * WINDOW
        self.ram[:len(stock_bytes)] = stock_bytes
        self.cls[:len(stock_bytes)] = bytes([STOCK]) * len(stock_bytes)
        self.stock_end = self.base + len(stock_bytes)
        self.segments = segments            # [(lo, hi, CODE|DATA|RUNTIME)] de blocos novos
        self.written = set()                # enderecos de palavras escritas pelo plugin
        self.outside = 0                    # escritas fora da janela (PAC etc.), so contadas
        self.pointers = []                  # (endereco, valor) das palavras escritas, em ordem
        self.strays = []                    # escritas sem bloco declarado, alem do fim do arquivo
        self.starts = []                    # inicios de rotinas novas (entradas)

    def inside(self, addr, size=4):
        return 0 <= addr - self.base and addr - self.base + size <= WINDOW

    def r32(self, addr):
        need(self.inside(addr), f"leitura fora da janela: 0x{addr:08X}")
        return struct.unpack_from("<I", self.ram, addr - self.base)[0]

    def kind(self, addr):
        for lo, hi, kind in self.segments:
            if lo <= addr < hi:
                return kind
        return None

    def w32(self, addr, value):
        """es_store: dentro da janela vai ao RAM; fora (PAC etc.) so conta."""
        value &= 0xFFFFFFFF
        if not self.inside(addr):
            self.outside += 1
            return
        need(addr % 4 == 0, f"escrita desalinhada: 0x{addr:08X}")
        offset = addr - self.base
        struct.pack_into("<I", self.ram, offset, value)
        kind = self.kind(addr)
        if kind is None:                    # troca de uma palavra do arquivo de estoque
            if self.cls[offset] != STOCK:
                self.strays.append(addr)
            kind = STOCK if self.cls[offset] == STOCK else CODE
        self.cls[offset:offset + 4] = bytes([kind]) * 4
        self.written.add(addr)
        self.pointers.append((addr, value))

    def mark_runtime(self, lo, hi):
        for addr in range(lo, hi, 4):
            offset = addr - self.base
            self.ram[offset:offset + 4] = bytes(4)
            self.cls[offset:offset + 4] = bytes([RUNTIME]) * 4

    def end(self):
        """Fim do corpo: o maior entre o fim do arquivo (setores) e o ultimo byte escrito."""
        return max([self.stock_end] + [a + 4 for a in self.written])


def fnv32(words):
    h = 2166136261
    for w in words:
        for shift in (0, 8, 16, 24):
            h = ((h ^ ((w >> shift) & 0xFF)) * 16777619) & 0xFFFFFFFF
    return h


# --- Disco ---------------------------------------------------------------------------------------------------------
def open_disc(cue):
    import aot_overlay_pipeline as pipeline
    return pipeline.Disc(cue)


def read_sectors(disc, name):
    """Arquivo em setores inteiros (como o jogo o le para a RAM)."""
    lba, size = disc.files[name.upper()]
    return disc.reader.read_file_bytes(lba, (size + 2047) // 2048 * 2048)


def stock_window_bytes(disc, name, side):
    data = read_sectors(disc, STOCK_FILE[name][side])
    need(len(data) <= WINDOW, f"{STOCK_FILE[name][side]} maior que a janela")
    return data


# --- Sagat -------------------------------------------------------------------------------------------------------
def sagat_window(disc, side, H, layouts):
    """Janela do overlay do Ryu depois dos cinco passos do Sagat, na ordem de evil_sakura_overlay (C)."""
    th, sp, su, vo = (layouts[side][k] for k in ("throw", "special", "super", "voice"))
    for name, rec, header, prefix in (("throw", th, H["throw"], "sg_block_side"),
                                      ("special", sp, H["special"], "sp_block_side"),
                                      ("super", su, H["super"], "su_block_side"),
                                      ("voice", vo, H["voice"], "sv_block_side")):
        block = header[f"{prefix}{side + 1}"]
        words = rec.code if name == "voice" else rec.words
        need(len(block) == len(words), f"{name} lado {side + 1}: {len(block)} palavras no cabecalho, "
                                       f"{len(words)} na ferramenta")
    segments = [
        (th.base, th.base + TH_TABLES(th), DATA), (th.base + TH_TABLES(th), th.end, CODE),
        (sp.base, sp.base + SP_DATA(), DATA), (sp.base + SP_DATA(), sp.end, CODE),
        (su.base, su.base + SU_DATA(), DATA), (su.base + SU_DATA(), su.end, CODE),
        (su.base2, su.base2 + SU_DATA2(), DATA), (su.base2 + SU_DATA2(), su.end2, CODE),
        (su.base3, su.base3 + SU_DATA3(), DATA), (su.base3 + SU_DATA3(), su.end3, CODE),
        (vo.base, vo.data, CODE), (vo.data, vo.end, RUNTIME),
    ]
    win = Window(side, stock_window_bytes(disc, "SAGAT", side), segments)
    n = side + 1
    # 1. arremessos (sagat_apply_throws)
    base = H["throw"][f"SG_BLOCK_BASE_SIDE{n}"]
    block = H["throw"][f"sg_block_side{n}"]
    patches = H["throw"][f"sg_patches_side{n}"]
    need(base >= win.base + SG_OVL_READ and base + 4 * len(block) <= PAC_BASE[side], "arremessos fora da area")
    for addr, value, old in patches:
        need(win.r32(addr) in (old, value), f"guarda dos arremessos falhou em 0x{addr:08X}")
    for k, w in enumerate(block):
        win.w32(base + 4 * k, w)
    for addr, value, _old in patches:
        win.w32(addr, value)
    # 2. especiais (sagat_apply_specials)
    base = H["special"][f"SP_BLOCK_BASE_SIDE{n}"]
    block = H["special"][f"sp_block_side{n}"]
    guards, patches = H["special"][f"sp_guards_side{n}"], H["special"][f"sp_patches_side{n}"]
    need(base >= win.base + SG_OVL_READ and base + 4 * len(block) <= PAC_BASE[side], "especiais fora da area")
    need(base >= H["throw"][f"SG_BLOCK_BASE_SIDE{n}"] + 4 * len(H["throw"][f"sg_block_side{n}"]),
         "o bloco dos especiais invade o dos arremessos")
    for addr, value in guards:
        need(win.r32(addr) == value, f"guarda dos especiais falhou em 0x{addr:08X}")
    for addr, value, old in patches:
        need(win.r32(addr) in (old, value), f"guarda dos especiais falhou em 0x{addr:08X}")
    for k, w in enumerate(block):
        win.w32(base + 4 * k, w)
    for addr, value, _old in patches:
        win.w32(addr, value)
    # 3. supers (sagat_apply_supers)
    base = H["super"][f"SU_BLOCK_BASE_SIDE{n}"]
    block = H["super"][f"su_block_side{n}"]
    block2, block3 = H["super"][f"su_block2_side{n}"], H["super"][f"su_block3_side{n}"]
    area2, area3 = H["super"][f"su_area2_side{n}"], H["super"][f"su_area3_side{n}"]
    guards, patches = H["super"][f"su_guards_side{n}"], H["super"][f"su_patches_side{n}"]
    need(base >= H["special"][f"SP_BLOCK_BASE_SIDE{n}"] + 4 * len(H["special"][f"sp_block_side{n}"]),
         "o bloco dos supers invade o dos especiais")
    need(base >= win.base + SG_OVL_READ and base + 4 * len(block) <= PAC_BASE[side], "supers fora da area")
    for (a_base, a_nwords, a_end, old_head, old_tail), blk in ((area2, block2), (area3, block3)):
        words = (a_end - a_base) // 4
        stock = [win.r32(a_base + 4 * k) for k in range(words)]
        need(a_base % 16 == 0 and a_base >= win.base and a_end <= win.base + SG_OVL_READ and
             0 < a_nwords <= words and a_nwords == len(blk), f"area morta 0x{a_base:08X} invalida")
        need(fnv32(stock[a_nwords:]) == old_tail and fnv32(stock[:a_nwords]) == old_head,
             f"area morta 0x{a_base:08X}: o hash nao e o do arquivo de estoque")
    for addr, value in guards:
        need(win.r32(addr) == value, f"guarda dos supers falhou em 0x{addr:08X}")
    for addr, value, old in patches:
        need(win.r32(addr) in (old, value), f"guarda dos supers falhou em 0x{addr:08X}")
    for k, w in enumerate(block):
        win.w32(base + 4 * k, w)
    for k, w in enumerate(block2):
        win.w32(area2[0] + 4 * k, w)
    for k, w in enumerate(block3):
        win.w32(area3[0] + 4 * k, w)
    for addr, value, _old in patches:
        win.w32(addr, value)
    # 4. voz (sagat_apply_voice): dados em SV_DATA_OFF dependem do EX2 em tempo de execucao
    base = H["voice"][f"SV_BLOCK_BASE_SIDE{n}"]
    data = base + H["voice"]["SV_DATA_OFF"]
    block = H["voice"][f"sv_block_side{n}"]
    need(base >= win.base + SG_OVL_READ and data + H["voice"]["SV_DATA_BYTES"] <= PAC_BASE[side], "voz fora da area")
    need(base >= H["super"][f"SU_BLOCK_BASE_SIDE{n}"] + 4 * len(H["super"][f"su_block_side{n}"]),
         "o bloco da voz invade o dos supers")
    win.mark_runtime(data, data + H["voice"]["SV_DATA_BYTES"])
    win.written.update(range(data, data + H["voice"]["SV_DATA_BYTES"], 4))
    guards, patches = H["voice"][f"sv_guards_side{n}"], H["voice"][f"sv_patches_side{n}"]
    for addr, value in guards:
        need(win.r32(addr) == value, f"guarda da voz falhou em 0x{addr:08X}")
    for addr, value, old in patches:
        need(win.r32(addr) in (old, value), f"guarda da voz falhou em 0x{addr:08X}")
    for k, w in enumerate(block):
        win.w32(base + 4 * k, w)
    for addr, value, _old in patches:
        win.w32(addr, value)
    # 5. andar e pular (sagat_apply_motion): sagat_moves.c, sg_motion_*
    motion_base = (0x800445F0, 0x8008DFF0)[side]
    old = [256, -168, 0x280000, -0x20000, 0, 0x270000, -0x20000, 256, 0x290000, -0x20000, -272]
    new = [192, -152, 0x200000, -0x20000, 0, 0x1F0000, -0x20000, 256, 0x210000, -0x20000, -272]
    for k, (o, v) in enumerate(zip(old, new)):
        need(win.r32(motion_base + 4 * k) == o & 0xFFFFFFFF, "guarda do movimento falhou")
    for k, (o, v) in enumerate(zip(old, new)):
        if o != v:
            win.w32(motion_base + 4 * k, v)
    # rotulos (inicios de rotina) do codigo novo
    starts = [th.labels["punch"], th.labels["kick"], th.base + TH_TABLES(th)]
    starts += [sp.labels[n_] for n_ in sp.ranges]
    starts += [su.labels[n_] for n_ in su.ranges]
    starts += [vo.base]
    win.starts = starts
    return win


def TH_TABLES(_rec):
    import sagat_throw_recipe as TH
    return TH.TABLES_BYTES


def SP_DATA():
    import sagat_special_recipe as SP
    return SP.DATA_BYTES


def SU_DATA():
    import sagat_super_recipe as SU
    return SU.DATA_BYTES


def SU_DATA2():
    import sagat_super_recipe as SU
    return SU.DATA2_BYTES


def SU_DATA3():
    import sagat_super_recipe as SU
    return SU.DATA3_BYTES


def solve_throw_ids(H):
    """Os quatro ids de animacao do bloco dos arremessos que o cabecalho nao guarda (sg_expect_anim so tem os
    quatro ids extras): procurados ate as palavras montadas baterem com as do cabecalho."""
    import sagat_throw_recipe as TH
    fixed = dict(zip(("ANIM_KLOOP_T", "ANIM_KFIN_T", "ANIM_KLOOP_V", "ANIM_KFIN_V"), H["throw"]["sg_expect_anim"]))
    recs = dict(zip(TH.THROW_REC_EX2, H["throw"]["sg_expect_rec"]))
    ids = {k: 0 for k in TH.ANIM_FROM_EX2}
    ids.update(fixed)

    def mismatches(candidate):
        rec = TH.Recipe(0, candidate, recs)
        block = H["throw"]["sg_block_side1"]
        return sum(a != b for a, b in zip(block, rec.words)) + abs(len(block) - len(rec.words))

    for name in ("ANIM_PT", "ANIM_PV", "ANIM_KT", "ANIM_KV"):
        best = min(range(0x300, 0x400), key=lambda v: mismatches({**ids, name: v}))
        ids[name] = best
    need(mismatches(ids) == 0, "nao achei os ids do bloco dos arremessos que reproduzem o cabecalho")
    return ids, recs


def verify_tools_match_headers(H, layouts):
    """As palavras que as ferramentas Python remontam sao as dos cabecalhos (o que o plugin aplica)."""
    for side in (0, 1):
        n = side + 1
        rec = layouts[side]
        for key, group, attr, name in (("throw", "throw", "words", "sg_block_side"),
                                       ("special", "special", "words", "sp_block_side"),
                                       ("super", "super", "words", "su_block_side"),
                                       ("super", "super", "words2", "su_block2_side"),
                                       ("super", "super", "words3", "su_block3_side"),
                                       ("voice", "voice", "code", "sv_block_side")):
            need(list(getattr(rec[group], attr)) == list(H[key][f"{name}{n}"]),
                 f"{name}{n}: o cabecalho difere da ferramenta Python")


def python_layouts(H):
    import sagat_special_recipe as SP
    import sagat_super_recipe as SU
    import sagat_throw_recipe as TH
    import sagat_voice_recipe as VO
    sp_ids = dict(zip(SP.SPECIAL_ANIM_ORDER, H["special"]["sp_expect_anim"]))
    su_ids = {n: v for (n, _e), v in zip(SU.SUPER_EX2_ANIMS, H["super"]["su_expect_anim"])}
    recs = list(H["super"]["su_expect_rec"])
    th_ids, th_recs = solve_throw_ids(H)
    return [dict(throw=TH.Recipe(side, th_ids, th_recs), special=SP.Recipe(side, sp_ids),
                 super=SU.Recipe(side, sp_ids, su_ids, recs), voice=VO.Recipe(side)) for side in (0, 1)]


# --- Evil Sakura -------------------------------------------------------------------------------------------------
def es_files(disc):
    import evil_sakura_recipe as ES
    files = {key: disc.read(path) for key, path in ES.SRC_FILES.items()}
    files["sak_ovl"] = [read_sectors(disc, path) for path in ES.SAK_OVL]
    files["ryu_ovl2"] = read_sectors(disc, ES.RYU_OVL2)
    files["exe"] = read_sectors(disc, ES.EXE_FILE)
    return files


def es_tool_matches_header(H, side, rec):
    """As operacoes que a ferramenta Python remonta sao exatamente as do cabecalho (o que o plugin aplica)."""
    names = {"copy": 0, "ramcopy": 1, "w32": 2, "rebase": 4, "crc": 7, "patch": 8, "w8": 9}
    rows = []
    for op in rec.ops:
        if op[0] == "copy":
            _, src, off, length, dst, crc = op
            rows.append([0, ES_SRC[src], off, length, dst, crc])
        elif op[0] == "ramcopy":
            _, src, length, dst = op
            rows.append([1, 0, src, length, dst, 0])
        elif op[0] == "w32":
            _, addr, new, old = op
            rows.append([2, 0, addr, new, 0, 0] if old is None else [3, 0, addr, new, old, 0])
        elif op[0] == "rebase":
            _, addr, count, delta = op
            rows.append([4, 0, addr, count, delta, 0])
        elif op[0] == "crc":
            _, addr, length, old, new = op
            rows.append([7, 0, addr, length, old, new])
        elif op[0] == "patch":
            _, src, off, length, dst, crc = op
            rows.append([8, ES_SRC[src], off, length, dst, crc])
        elif op[0] == "w8":
            _, addr, val = op
            rows.append([9, 0, addr, val, 0, 0])
    return rows == [list(r) for r in H["es"][f"es_ops_side{side + 1}"]]


ES_SRC = {"ryu_ovl": 0, "ryu_pac": 1, "sak_pac": 2, "kairi_pac": 3, "aku_ovl": 4, "aku_pac": 5, "blair_pac": 6}
(ES_COPY, ES_RAMCOPY, ES_W32, ES_W32_GUARD, ES_REBASE, ES_PAL, ES_NIB, ES_CRC, ES_PATCH, ES_W8) = range(10)


def es_segments(side, rec):
    """Dados x codigo da area livre depois do overlay da Sakura (evil_sakura_recipe.py: G_*, code_layout)."""
    import evil_sakura_recipe as ES
    gap, code = rec.gap, rec.code
    window_end = OVL_BASE[side] + WINDOW
    return [
        (gap - ES.OVL_TAIL, gap + ES.G_DECISION, DATA),            # cauda do arquivo, tabelas de comando e handlers
        (gap + ES.G_DECISION, gap + ES.G_REC0, CODE),              # decisao, remendo e handler do teleporte
        (gap + ES.G_REC0, code["win_stub"], DATA),                 # registros e poses das animacoes
        (code["win_stub"], code["air_proj"], CODE),                # rotina da vitoria e rotinas montadas
        (code["air_proj"], code["air_handler"], DATA),             # tabelas da magia no ar e do Shakunetsu
        (code["air_handler"], gap + rec_code_end(rec), CODE),      # handlers copiados do Akuma
        (gap + rec_code_end(rec), window_end, DATA),               # animacoes novas na area que sobrou
    ]


def rec_code_end(rec):
    return rec.code_end


def es_window(disc, side, H, rec):
    """Janela do overlay da Sakura depois de es_apply_teleport (C): guardas, depois as operacoes na ordem."""
    ops = H["es"][f"es_ops_side{side + 1}"]
    sizes, paths = H["es"]["es_src_size"], H["es"]["es_src_path"]
    sources = [disc.read(p) for p in paths]
    need([len(s) for s in sources] == list(sizes), "arquivos de origem da Evil Sakura mudaram de tamanho")
    win = Window(side, stock_window_bytes(disc, "EVIL_SAKURA", side), es_segments(side, rec))
    win.written_by_op = 0
    # es_recipe_ok: tudo conferido contra a RAM de antes de qualquer escrita
    for op, src, a, b, c, d in ops:
        if op == ES_COPY:
            need(src < len(sources) and not (b & 3) and not (c & 3) and a <= sizes[src] and b <= sizes[src] - a,
                 "copia da Evil Sakura fora da origem")
            need(zlib.crc32(sources[src][a:a + b]) & 0xFFFFFFFF == d, "CRC da origem da Evil Sakura mudou")
        elif op == ES_W32_GUARD:        # as guardas no PAC (fora da janela) nao entram na imagem
            need(not win.inside(a) or win.r32(a) in (b, c), f"guarda da Evil Sakura falhou em 0x{a:08X}")
        elif op == ES_PATCH:
            need(zlib.crc32(sources[src][a:a + b]) & 0xFFFFFFFF == d, "CRC do remendo da Evil Sakura mudou")
        elif op == ES_CRC and win.inside(a, b):
            now = zlib.crc32(bytes(win.ram[a - win.base:a - win.base + b])) & 0xFFFFFFFF
            need(now in (c, d), f"guarda de CRC da Evil Sakura falhou em 0x{a:08X}")
    for op, src, a, b, c, d in ops:
        if op == ES_COPY:
            for k in range(0, b, 4):
                win.w32(c + k, struct.unpack_from("<I", sources[src], a + k)[0])
        elif op == ES_RAMCOPY:
            for k in range(0, b, 4):
                win.w32(c + k, win.r32(a + k))
        elif op in (ES_W32, ES_W32_GUARD):
            win.w32(a, b)
        elif op == ES_REBASE:
            for k in range(b):
                win.w32(a + 8 * k, win.r32(a + 8 * k) + c)
        elif op in (ES_PATCH, ES_W8):
            need(not win.inside(c if op == ES_PATCH else a), "remendo de bytes dentro da janela de codigo")
    code = rec.code
    win.starts = [rec.gap + __import__("evil_sakura_recipe").G_DECISION, rec.gap + __import__("evil_sakura_recipe").G_HANDLER,
                  rec.gap + __import__("evil_sakura_recipe").G_STUB]
    win.starts += [v for k, v in code.items() if k not in DATA_LABELS]
    return win


DATA_LABELS = ("air_proj", "a_vel", "air_tilt", "shk_proj", "shk_len", "shk_cmd", "midare_tab")


# --- Hayate, Blanka e Kairi (lutadores do EX2 com receita de golpes) ----------------------------------------------------
IMPORTED = {"HAYATE": ("hayate", "hm", "HM"), "BLANKA": ("blanka", "bm", "BM"), "KAIRI": ("kairi", "km", "KM")}   # cabecalho, prefixos


def imported_window(disc, side, H, name):
    """Janela do overlay do slot depois de <nome>_apply_moves e <nome>_apply_voice (C). As linhas de voz e, se o
    cabecalho as declarar, as areas dos pacotes de efeitos (*_WAVES_AREA, *_SHOCK_AREA) so existem em tempo de execucao."""
    key, p, up = IMPORTED[name]
    n, h = side + 1, H[key]
    stock = stock_window_bytes(disc, name, side)
    voice = h[f"{up}_VOICE_AREA"] + SIDE_DELTA * side
    runtime = [(voice, PAC_BASE[side])]
    for area in ("WAVES", "SHOCK"):
        if f"{up}_{area}_AREA" in h:
            at = h[f"{up}_{area}_AREA"] + SIDE_DELTA * side
            runtime.append((at, at + h[f"{up}_{area}_BYTES"]))
    segments = [(lo, hi, RUNTIME) for lo, hi in runtime]
    segments += [(at, at + 4 * words, CODE if code else DATA) for at, words, code in h[f"{p}_blocks_side{n}"]]
    win = Window(side, stock, segments)
    patches, motion, runs = h[f"{p}_patches_side{n}"], h[f"{p}_motion_side{n}"], h[f"{p}_runs_side{n}"]
    for addr, value, old in patches + motion:
        need(win.r32(addr) in (old, value), f"guarda do {name} falhou em 0x{addr:08X}")
    for k, (base, words, _name) in enumerate(runs):
        block = h[f"{p}_run{n}_{k}"]
        need(len(block) == words and win.base <= base and base + 4 * words <= PAC_BASE[side],
             f"bloco do {name} invalido")
        for j, w in enumerate(block):
            win.w32(base + 4 * j, w)
    for addr, value, _old in motion + patches:
        win.w32(addr, value)
    for lo, hi in runtime:
        win.mark_runtime(lo, hi)
        win.written.update(range(lo, hi, 4))
    win.starts = [at for at, _words, code in h[f"{p}_blocks_side{n}"] if code == 1]
    return win


# --- Pullum com o patch (Character Patches) -----------------------------------------------------------------------
def pullum_window(disc, side, H, more=()):
    """Janela do overlay da Pullum depois de pullum_overlay (C): as rotinas novas ficam na cauda zerada do arquivo."""
    h, n = H["pullum"], side + 1
    base, block, patches = h[f"PUL_BLOCK_SIDE{n}"], h[f"pul_block_side{n}"], h[f"pul_patches_side{n}"]
    win = Window(side, stock_window_bytes(disc, "PULLUM", side), [(base, base + 4 * len(block), CODE), *more])
    need(base + 4 * len(block) <= win.stock_end and all(win.r32(base + 4 * k) == 0 for k in range(len(block))),
         "a area livre da Pullum nao esta zerada")
    for addr, value, old in patches:
        need(win.r32(addr) == old, f"guarda da Pullum falhou em 0x{addr:08X}")
    for k, w in enumerate(block):
        win.w32(base + 4 * k, w)
    for addr, value, _old in patches:
        win.w32(addr, value)
    win.starts = [base]
    return win


# --- Shungoku-Satsu mais rapido (secret_speed.c) -------------------------------------------------------------------
SECRET_SPEED = {"AKUMA": "ssp_akuma", "SHIN_AKUMA": "ssp_akuma", "EVIL_RYU": "ssp_evil_ryu"}


def secret_speed_window(disc, side, H, name):
    """Janela do overlay com as palavras do plugin e a rotina hit2, na cauda zerada do arquivo; a linha do PAC fica fora."""
    d = SIDE_DELTA * side
    rows = [r for r in H["secret_speed"][SECRET_SPEED[name]] if r[0] < PAC_BASE[0]]
    stub = [a + d for a, _new, old in rows if old == 0]
    win = Window(side, stock_window_bytes(disc, name, side), [(stub[0], stub[-1] + 4, CODE)])
    for addr, value, old in rows:
        need(win.r32(addr + d) == old, f"guarda do {name} falhou em 0x{addr:08X}")
        if value >> 24 == 0x0C and (value & 0x3FFFFFF) << 2 < 0x101000:     # jal para o proprio overlay
            value += d >> 2
        win.w32(addr + d, value)
    win.starts = [stub[0]]
    return win


# --- Golpes do EX2 pela receita comum (ex2_patch.py) ----------------------------------------------------------------
EX2_PATCHES = {"PULLUM": ("pullum_wind", "pwd"), "GUILE": ("guile", "glp"), "RYU": ("ryu", "ryp"), "CJACK": ("cjack", "cjp"), "ZANGIEF": ("zangief", "zgp"), "ALLEN": ("allen", "alp")}   # variante: (cabecalho, prefixo)
EX2_PATCHES_BY_PREFIX = {prefix: key for key, prefix in EX2_PATCHES.values()}


def ex2_patch_words(h, p, n):
    """As palavras do bloco como o plugin as escreve: as tabelas do EX2 (zeradas no cabecalho) lidas do disco do EX2."""
    words, data = list(h[f"{p}_words_side{n}"]), b""
    if f"{p}_fill" not in h:
        return words
    import ex2_patch as P
    for path, src, size, word in h[f"{p}_fill"]:
        table = P.C.read_disc(P.C.DISC_E, path)[src:src + size]
        need(len(table) == size and word + size // 4 <= len(words), f"tabela {path}+0x{src:X} fora do arquivo ou do bloco")
        words[word:word + size // 4] = struct.unpack(f"<{size // 4}I", table)
        data += table
    text = Path(HEADERS[EX2_PATCHES_BY_PREFIX[p]]).read_text(encoding="utf-8")
    need(f".fill_crc = 0x{zlib.crc32(data) & 0xFFFFFFFF:08X}u" in text, f"as tabelas do disco do EX2 nao sao as da receita ({p})")
    return words


def ex2_patch_window(disc, side, H, name):
    """Janela do overlay depois de ex2_patch_overlay (C): dados e codigo novos na folga depois do arquivo; a copia do registro da
    0x300 e os dados do EX2 so existem em tempo de execucao."""
    key, p = EX2_PATCHES[name]
    h, n, d = H[key], side + 1, SIDE_DELTA * side
    base, code, end, copy, last = (a + d for a in h[f"{p}_layout"])
    words = ex2_patch_words(h, p, n)
    if name == "PULLUM":                                    # o Drill Purrus vem antes, no mesmo plugin
        win = pullum_window(disc, side, H, [(base, code, DATA), (code, end, CODE), (end, last, RUNTIME)])
    else:
        win = Window(side, stock_window_bytes(disc, name, side), [(base, code, DATA), (code, end, CODE), (end, last, RUNTIME)])
        win.starts = []
    need(win.stock_end <= base and base + 4 * len(words) == end <= copy < last <= PAC_BASE[side], f"bloco do {name} invalido")
    for k, w in enumerate(words):
        win.w32(base + 4 * k, w)
    for addr, value, old in h[f"{p}_patches_side{n}"]:
        if win.inside(addr):                                # as do PAC ficam fora da janela
            need(win.r32(addr) == old, f"guarda do {name} falhou em 0x{addr:08X}")
            win.w32(addr, value)
    win.mark_runtime(end, last)
    win.written.update(range(end, last, 4))
    win.starts = win.starts + [a + d for a in h[f"{p}_entries"]]
    return win


# --- Chun-Li com o patch (Character Patches) ---------------------------------------------------------------------
def chunli_window(disc, side, H):
    """Janela do overlay da Chun-Li depois de chunli_overlay (C): o comando e as rotinas novas ficam na folga depois do
    arquivo; as animacoes do EX2 (e a copia do registro da 0x300) so existem em tempo de execucao."""
    h, n, d = H["chunli"], side + 1, SIDE_DELTA * side
    base, words, patches = h[f"CHL_BASE_SIDE{n}"], h[f"chl_words_side{n}"], h[f"chl_patches_side{n}"]
    copy, data = h[f"CHL_REC0_SIDE{n}"], h[f"CHL_DATA_SIDE{n}"]
    end = base + 4 * len(words)
    code = [(lo + d, hi + d) for lo, hi in h["chl_code"]]
    segments = [(lo, hi, CODE) for lo, hi in code] + [(base, code[0][0], DATA), (code[0][1], code[1][0], DATA), (code[1][1], end, DATA)]
    runtime = [(end, data + h["CHL_DATA_BYTES"])]           # com o alinhamento entre os blocos
    win = Window(side, stock_window_bytes(disc, "CHUNLI", side), segments + [(lo, hi, RUNTIME) for lo, hi in runtime])
    need(win.stock_end <= base and end <= copy and data + h["CHL_DATA_BYTES"] <= PAC_BASE[side], "bloco da Chun-Li invalido")
    for k, w in enumerate(words):
        win.w32(base + 4 * k, w)
    for addr, value, old in patches:
        if win.inside(addr):                                # as do PAC ficam fora da janela
            need(win.r32(addr) == old, f"guarda da Chun-Li falhou em 0x{addr:08X}")
            win.w32(addr, value)
    for lo, hi in runtime:
        win.mark_runtime(lo, hi)
        win.written.update(range(lo, hi, 4))
    win.starts = [a + d for a in h["chl_entries"]]
    return win


# --- Imagem final -------------------------------------------------------------------------------------------------
def build_image(name, side, disc, headers, layouts):
    """(win, body, entries, excluded) de uma variante e lado."""
    if name == "SAGAT":
        win = sagat_window(disc, side, headers, layouts)
    elif name in IMPORTED:
        win = imported_window(disc, side, headers, name)
    elif name in EX2_PATCHES:
        win = ex2_patch_window(disc, side, headers, name)
    elif name in SECRET_SPEED:
        win = secret_speed_window(disc, side, headers, name)
    elif name == "CHUNLI":
        win = chunli_window(disc, side, headers)
    else:
        win = es_window(disc, side, headers, layouts[side])
    end = win.end()
    body = bytes(win.ram[:end - win.base])
    cls = bytes(win.cls[:end - win.base])
    return win, body, cls


def derive_entries(win, body, cls):
    """Inicios de rotina, alvos de j/jal gravados pelo plugin e alvos de ponteiros gravados em tabelas, tudo dentro
    de codigo novo (classe CODE) e alinhado."""
    base = win.base

    def is_code(addr):
        off = addr - base
        return addr % 4 == 0 and 0 <= off < len(cls) and cls[off] == CODE

    entries = {a for a in win.starts if is_code(a)}
    need(all(is_code(a) for a in win.starts), "inicio de rotina fora do codigo novo")
    for addr in sorted(win.written):
        off = addr - base
        if off + 4 > len(body):
            continue
        word = struct.unpack_from("<I", body, off)[0]
        kind = cls[off]
        if kind in (CODE, STOCK) and word >> 26 in (2, 3):
            target = ((addr + 4) & 0xF0000000) | ((word & 0x3FFFFFF) << 2)
            if is_code(target):
                entries.add(target)
        if kind in (DATA, STOCK) and is_code(word):
            entries.add(word)
    # Return points of detours: a plugin-written `j` into new code replaces stock code at A, so the stock
    # instruction at A+8 is no longer reached by fall-through; when new code jumps back there (e.g. Sagat's
    # voice hook 0x8004477C -> 0x8004E300 -> j 0x80044784), A+8 is an orphan continuation and must be an
    # entry of its own, or it runs in the interpreter.
    def j_target(addr, word):
        return ((addr + 4) & 0xF0000000) | ((word & 0x3FFFFFF) << 2)

    back = set()
    for off in range(0, len(body) - 3, 4):
        word = struct.unpack_from("<I", body, off)[0]
        if cls[off] == CODE and word >> 26 == 2:
            back.add(j_target(base + off, word))
    for addr in sorted(win.written):
        off = addr - base
        if off + 12 > len(body) or cls[off] != STOCK:
            continue
        word = struct.unpack_from("<I", body, off)[0]
        cont = addr + 8
        if (word >> 26 == 2 and is_code(j_target(addr, word)) and cont in back
                and cls[cont - base] == STOCK):
            entries.add(cont)
    return sorted(entries)


def derive_excluded(win, body, cls):
    """Intervalos alinhados de bytes que nao sao codigo gerado: cauda nao escrita, dados e voz do EX2."""
    reasons = {UNWRITTEN: REASON_STALE, DATA: REASON_DATA, RUNTIME: REASON_RUNTIME}
    out, i = [], 0
    while i < len(cls):
        if cls[i] in reasons:
            j = i
            while j < len(cls) and cls[j] == cls[i]:
                j += 1
            need(i % 4 == 0 and j % 4 == 0, "intervalo excluido desalinhado")
            out.append(dict(start=win.base + i, end=win.base + j, reason=reasons[cls[i]],
                            sha256=hashlib.sha256(body[i:j]).hexdigest()))
            i = j
        else:
            i += 1
    return out


def generate(disc, headers=None, layouts=None):
    """{nome do arquivo: (corpo, manifesto)} de todas as imagens."""
    headers = headers or load_headers()
    sagat_layouts = python_layouts(headers)
    verify_tools_match_headers(headers, sagat_layouts)
    import evil_sakura_recipe as ES
    files = es_files(disc)
    es_layouts = [ES.Recipe(side, files) for side in (0, 1)]
    results = {}
    for name, side in VARIANTS:
        layout = {"SAGAT": sagat_layouts, "EVIL_SAKURA": es_layouts}.get(name, (None, None))
        if name == "EVIL_SAKURA":
            need(es_tool_matches_header(headers, side, layout[side]),
                 f"Evil Sakura lado {side + 1}: o cabecalho nao e a saida da ferramenta Python")
        win, body, cls = build_image(name, side, disc, headers, layout)
        need(not win.strays, f"{name} lado {side + 1}: escrita fora de qualquer bloco declarado: "
                             f"{[hex(a) for a in win.strays[:4]]}")
        entries = sorted({*derive_entries(win, body, cls), *(a + SIDE_DELTA * side for a in EXTRA_ENTRIES.get(name, ()))})
        excluded = derive_excluded(win, body, cls)
        need(all(not any(e["start"] <= a < e["end"] for e in excluded) for a in entries),
             "entrada dentro de intervalo excluido")
        need(body[:0] == b"" and len(body) % 4 == 0, "corpo desalinhado")
        stock_name = STOCK_FILE[name][side]
        manifest = dict(
            name=f"{name}_{side + 1}", stock_file=stock_name, load_addr=hex(win.base), size=len(body),
            sha256=hashlib.sha256(body).hexdigest(), entries=[hex(a) for a in entries],
            excluded_ranges=[dict(start=hex(e["start"]), end=hex(e["end"]), reason=e["reason"], sha256=e["sha256"])
                             for e in excluded])
        results[f"{name}_{side + 1}.bin"] = (body, manifest, win, cls)
    return results


def write_images(results, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, (body, manifest, _win, _cls) in results.items():
        (out_dir / filename).write_bytes(body)
        manifest = dict(manifest, file=filename)
        (out_dir / filename.replace(".bin", ".json")).write_text(json.dumps(manifest, indent=2) + "\n",
                                                                encoding="utf-8", newline="\n")


def check(disc):
    """Duas geracoes iguais, guardas das receitas passando (a propria geracao os confere)."""
    first, second = generate(disc), generate(disc)
    need(first.keys() == second.keys(), "conjuntos de imagens diferentes")
    for key in first:
        need(first[key][0] == second[key][0] and first[key][1] == second[key][1], f"{key} nao e deterministico")
    return first


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", nargs="?", choices=["generate", "check"], default="generate")
    parser.add_argument("--disc", type=Path,
                        default=PROJECT / "disc-a" / "Street Fighter EX Plus Alpha (USA).cue")
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        disc = open_disc(args.disc)
        if args.action == "check":
            results = check(disc)
            for key, (body, manifest, _w, _c) in results.items():
                print(f"{key}: {len(body):#x} bytes, {len(manifest['entries'])} entries, "
                      f"{len(manifest['excluded_ranges'])} excluded, sha256 {manifest['sha256'][:16]}")
            print("xc_variant_images check: OK")
            if args.out_dir:
                write_images(results, args.out_dir)
            return 0
        need(args.out_dir is not None, "generate requires --out-dir")
        results = generate(disc)
        write_images(results, args.out_dir)
        for key, (body, manifest, _w, _c) in results.items():
            print(f"{key}: {len(body):#x} bytes, {len(manifest['entries'])} entries, "
                  f"{len(manifest['excluded_ranges'])} excluded")
        return 0
    except (GeneratorError, ValueError, KeyError) as exc:
        print(f"xc_variant_images: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
