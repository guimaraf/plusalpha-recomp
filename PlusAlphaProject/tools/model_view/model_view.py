#!/usr/bin/env python3
"""Model View: visualizador 3D e editor de paletas dos lutadores de SFEX Plus Alpha.

Le os modelos do disco do proprio jogador (PlusAlphaProject/disc-a) e abre a interface numa janela.
Nada do jogo e gravado no repositorio: predefinicoes e exportacoes ficam em PlusAlphaProject/local.

Uso:
  python model_view.py                 abre o programa
  python model_view.py --no-window     so o servidor (mostra o endereco)
  python model_view.py --check         decodifica os 26 lutadores, a Evil Sakura e o Sagat e sai
  python model_view.py --portable      modo pacote (ModelView Ex Plus): discos pedidos na primeira vez, cache em dados/

O Sagat (chave 0cs) vem do disco do EX2 Plus (PlusAlphaProject/disc-ex2), convertido para o PAC do slot do Ryu
por tools/model_view2/ex2_to_alpha.py; sem esse disco ele nao aparece.
"""
import argparse
import base64
import datetime
import gzip
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import webbrowser
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
PROJECT = TOOLS.parent
WEB = HERE / "web"
DATA = PROJECT / "local" / "model_view"         # ignorado pelo Git
DISC = PROJECT / "disc-a" / "Street Fighter EX Plus Alpha (USA).bin"
DISC_EX2 = PROJECT / "disc-ex2" / "Street Fighter EX2 Plus (USA).bin"   # o mesmo de ex2_to_alpha.DISC_E
sys.path[:0] = [str(HERE), str(TOOLS)]

import extract_psx_exe as disc_reader  # noqa: E402
import formats as F  # noqa: E402

NAMES = {
    0x00: "Kairi", 0x01: "Hokuto", 0x02: "Darun", 0x03: "D. Dark", 0x04: "Pullum", 0x05: "Blair",
    0x06: "Skullomania", 0x07: "Allen", 0x08: "C. Jack", 0x09: "Guile", 0x0A: "Shin Bison",
    0x0B: "Garuda EX", 0x0C: "Ryu", 0x0D: "Ken", 0x0E: "Chun-Li", 0x0F: "Zangief", 0x10: "Akuma",
    0x11: "Shin Akuma", 0x12: "Evil Ryu", 0x13: "Bloody Hokuto", 0x14: "M. Bison", 0x15: "Garuda",
    0x16: "Cycloid-γ", 0x17: "Cycloid-β", 0x18: "Dhalsim", 0x19: "Sakura",
}
EVIL_KEY = "19e"                                  # Evil Sakura: PAC da Sakura com a receita do mod
SAGAT_KEY = "0cs"                                 # Sagat do EX2 Plus convertido para o slot do Ryu (0x0C)
SAGAT_EX2_ID, SAGAT_SLOT = 0x16, 0x0C
KEYS = [f"{i:02x}" for i in NAMES] + [EVIL_KEY, SAGAT_KEY]
EXTRA_NAMES = {EVIL_KEY: "Evil Sakura", SAGAT_KEY: "Sagat"}
EVIL_EDITS = TOOLS / "evil_sakura_palette_edits.json"
CLIPS = None                                      # pasta das acoes gravadas; sem ela, DATA/clips (no pacote: programa/clips)
APP_NAME = "Model View"
PORTABLE_NAME = "ModelView Ex Plus"               # nome da ferramenta no pacote portatil
PORTABLE_MARK = "portable.json"                   # marcador na raiz do programa dentro do pacote
CACHE_VERSION = 2                                 # muda quando o conteudo do cache (payload) muda: pede nova importacao
# Executavel de cada disco e o SHA-256 dele (qualquer dump do mesmo jogo serve; nada do disco e gravado aqui)
DISC_SPECS = {
    "alpha": {"exe": "SLUS_005.48", "title": "Street Fighter EX Plus Alpha",
              "sha256": "4ffe98eb4f246b4d455392e537e8d9f029d34f2e95e301aef2cb61f5e3e99820"},
    "ex2": {"exe": "SLUS_011.05", "title": "Street Fighter EX2 Plus",
            "sha256": "8b0f5b5c56e05db5ab9ced44c742887608a2ede0c1891894ad237f49913e13e8"},
}
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/i18n.js": ("i18n.js", "text/javascript"),
          "/view3d.js": ("view3d.js", "text/javascript"), "/style.css": ("style.css", "text/css"),
          "/setup": ("setup.html", "text/html"), "/setup.js": ("setup.js", "text/javascript")}
LANGS = ("pt", "en")                              # idiomas da interface (a traducao e feita na pagina: web/i18n.js)
MAX_BODY = 1 << 20
IDLE_SECONDS = 150                                # sem sinal da janela, encerra (minimizada, ela avisa 1x/min)


class MVError(ValueError):
    """Erro que chega a pagina: `str` e o texto em portugues (o que o console e os testes veem); `code` e `vars`
    deixam a pagina traduzir (web/i18n.js, chaves err.<code>)."""

    def __init__(self, code, text, **vars):
        super().__init__(text)
        self.code, self.vars = code, vars


class Library:
    """Arquivos do disco, lidos sob demanda."""

    def __init__(self, disc=DISC, disc_ex2=DISC_EX2):
        self.disc = Path(disc)
        self.disc_ex2 = Path(disc_ex2)
        self.lock = threading.RLock()
        self.files, self.payloads = {}, {}
        self.recipe_files = None
        self._sagat = None

    def has_ex2(self):
        return self.disc_ex2.is_file()

    def keys(self):
        """Chaves disponiveis: o Sagat so aparece com o disco do EX2."""
        return [k for k in KEYS if k != SAGAT_KEY or self.has_ex2()]

    def read_ex2(self, path):
        """Arquivo do disco do EX2 (com cache)."""
        key = "ex2:" + path
        if key not in self.files:
            if not self.has_ex2():
                raise FileNotFoundError(f"Disco do EX2 não encontrado: {self.disc_ex2}")
            self.files[key] = ex2_to_alpha().read_disc(self.disc_ex2, path)
        return self.files[key]

    def sagat(self):
        """Sagat convertido: {pacs: [PAC das roupas 0, 1 e 2], infos, anims, bones} (com cache)."""
        with self.lock:
            if self._sagat is None:
                self._sagat = build_sagat(self)
            return self._sagat

    def read(self, path):
        if path not in self.files:
            if not self.disc.is_file():
                raise FileNotFoundError(f"Disco não encontrado: {self.disc}")
            with open(self.disc, "rb") as h:
                lba, size = disc_reader.find_file(h, path)
                data = b"".join(disc_reader.read_user_sector(h, lba + i) for i in range((size + 2047) // 2048))
            self.files[path] = data[:size]
        return self.files[path]

    def pac(self, key):
        return self.read(f"PL/P{int(key[:2], 16):02X}.PAC")

    def evil(self):
        """(memoria da Evil Sakura, inicio do PAC nela, PAC com as cores em uso)."""
        import evil_sakura_recipe as R
        if self.recipe_files is None:
            self.recipe_files = evil_source_files(self.disc)
        files = self.recipe_files
        mem = R.stock_mem(0, files)
        R.Recipe(0, files).apply(mem)
        size = len(files["sak_pac"])
        buf = mem.read(R.OVL_BASE[0], R.OVL_WINDOW) + mem.read(R.PAC_BASE[0], size)
        base = R.apply_pac_ops(files, files["sak_pac"], use_edits=False)
        return buf, R.OVL_WINDOW, base, R.palette_edits()

    def export_base(self, key):
        """PAC de partida da exportacao: o da Evil Sakura com a receita, ou o do disco."""
        return self.evil()[2] if key == EVIL_KEY else self.pac(key)

    def payload(self, key):
        with self.lock:
            if key != EVIL_KEY and key in self.payloads:
                return self.payloads[key]
            if key == SAGAT_KEY:
                self.payloads[key] = out = sagat_payload(self.sagat())
                return out
            edits = {}
            if key == EVIL_KEY:
                anim_mem, anim_base, pac, saved = self.evil()
                for (sec, pal, idx), color in saved.items():
                    edits.setdefault(sec, {})[pal * 16 + idx] = color
            else:
                pac = self.pac(key)
                anim_mem, anim_base = pac, 0
            char_id = int(key[:2], 16)
            textures = {}
            for sec in (*F.COSTUMES, F.FX_SECTION):
                t = F.decode_texture(pac, sec)
                textures[sec] = {**t, "texels": base64.b64encode(t["texels"]).decode()}
            out = {"key": key, "id": char_id, "name": char_name(key), "redirects": [],
                   "bones": F.decode_skeleton(self.read("SLUS_005.48"), char_id),
                   "parts": F.decode_parts(pac), 
                   "anims": F.decode_anims(anim_mem, anim_base) + F.decode_common(self.read("STG2/S00D.PAC")),
                   "textures": textures, "edits": edits,
                   "cloth": F.decode_cloth(self.read("SLUS_005.48"), char_id)}
            self.payloads[key] = out
            return out

# ------------------------------------------------------------------ Sagat do EX2 (slot do Ryu)

_EX2 = None


def ex2_to_alpha():
    """Modulo tools/model_view2/ex2_to_alpha.py (importado so quando o Sagat e pedido)."""
    global _EX2
    if _EX2 is None:
        sys.path.append(str(TOOLS / "model_view2"))
        import ex2_to_alpha as module
        _EX2 = module
    return _EX2


def evil_source_files(disc):
    """Arquivos de origem da receita da Evil Sakura (o mesmo que evil_sakura_recipe.load_files, so com o leitor
    ISO do Model View: o da receita puxa o coletor de rotas, que o pacote nao leva)."""
    import evil_sakura_recipe as R
    files = {}
    with open(disc, "rb") as h:
        def read(path, exact=False):
            lba, size = disc_reader.find_file(h, path)
            data = b"".join(disc_reader.read_user_sector(h, lba + i) for i in range(max(1, (size + 2047) // 2048)))
            return data[:size] if exact else data
        for k, path in R.SRC_FILES.items():
            files[k] = read(path, True)
        files["sak_ovl"] = [read(p) for p in R.SAK_OVL]
        files["ryu_ovl2"] = read(R.RYU_OVL2)
        files["exe"] = read(R.EXE_FILE)
    return files


def char_name(key):
    return EXTRA_NAMES.get(key) or NAMES[int(key[:2], 16)]


def pac_sections(pac):
    """Tabela de secoes de um PAC convertido: fora de ordem e com secoes repetidas (as tres roupas dividem a TIM)."""
    return [F.u32(pac, 4 * i) for i in range(F.SECTIONS)]


def converted_parts(pac):
    """Partes da malha de um PAC convertido (formats.decode_parts exige a tabela de secoes em ordem)."""
    table = pac_sections(pac)
    d = pac[table[1]:table[2]]
    total = len(d) // 4
    count = F.u32(d, 0)
    offs = [F.u32(d, 4 * i) for i in range(count)] + [total]
    parts = []
    for i in range(count):
        prims, stop = F.decode_part(d, offs[i], offs[i + 1])
        if stop != offs[i + 1]:
            raise F.FormatError(f"parte {i}: sobraram {offs[i + 1] - stop} palavras")
        parts.append(prims)
    return parts


def materialize_bank(sec0, poses):
    """Secao 0 com tokens de pose (ex2_anims) -> banco no formato do alpha: cada pose real e anexada depois da
    secao e o ponteiro do quadro passa a ser relativo ao banco, como o formats.decode_bank le."""
    A = ex2_to_alpha().A
    buf, where = bytearray(sec0), {}
    seen, i = set(), 0
    while True:
        off = F.u32(sec0, 4 * i)
        if off == A.INDEX_END:
            return bytes(buf)
        i += 1
        if off in seen:
            continue
        seen.add(off)
        p = off + 8
        while True:
            ptr = F.u32(sec0, p + 4)
            if ptr & 0x08000000:
                break
            if ptr & 0xFC000000 != A.POSE_TOKEN:
                raise F.FormatError("quadro sem token de pose")
            ix = ptr & 0xFFFF
            if ix not in where:
                where[ix] = len(buf)
                buf += poses[ix] + bytes(-len(poses[ix]) % 4)
            struct.pack_into("<I", buf, p + 4, where[ix])
            p += 8


def sagat_bones(exe_a, pac, info):
    """Ossos do alpha (hierarquia e partes do slot) com os deslocamentos do esqueleto do Sagat gravado no PAC."""
    bones = F.decode_skeleton(exe_a, SAGAT_SLOT)
    for b, bone in enumerate(bones):
        raw = struct.unpack_from("<3h", pac, info["esqueleto"] + 6 * b)
        bone["offset"] = [v * 15 >> 7 for v in raw]
    return bones


def build_skin(ex2_pac, bones, bone_parts, parts):
    """Pele das juntas do EX2 como o plugin Extra Characters a registra (ex2_fighter.c, skin_add): cada vertice de
    um triangulo da pele que segue outro osso que nao o do bloco (`target`) e dinamico, e o jogo o recalcula a cada
    quadro com a matriz desse osso. Devolve linhas [parte, poligono, vertice, alvo, osso, x, y, z, nx, ny, nz]: o
    poligono e o indice dele em `parts` (a malha estatica convertida), (x, y, z) a posicao no espaco do osso `osso`
    e (nx, ny, nz) a normal de ligacao, tambem no espaco dele (a normal estatica, levada do alvo para o osso)."""
    T = ex2_to_alpha()
    stance = next(a for a in T.X.decode_anims(ex2_pac) if a["id"] == T.STANCE)["frames"][0]
    mats = T.pose_matrices(bones, stance)
    where = {}
    for pi, prims in enumerate(parts):
        for i, (code, uvs, pal, _cols, verts, _norms) in enumerate(prims):
            if code == 0x34:
                where.setdefault((pi, tuple(map(tuple, verts)), tuple(map(tuple, uvs)), pal), []).append(i)
    rows = []
    for pal, uvs, verts in T.X.decode_mesh(ex2_pac)[1]:
        used = sorted({v[0] for v in verts})
        target = sorted(used, key=lambda b: (bone_parts[b] == 0xFF, T.depth(bones, b)))[0]    # igual a alpha_parts
        to_t = T.inverse(mats[target])
        pv = [tuple(T.clamp16(c) for c in T.apply(T.mul(to_t, mats[v[0]]), v[1:4])) for v in verts]
        part = bone_parts[target]
        slots = where.get((part, tuple(pv), tuple(map(tuple, uvs)), pal))
        if not slots:
            raise F.FormatError(f"pele sem poligono na parte {part} (osso {target})")
        poly = slots.pop(0)
        norms = parts[part][poly][5]
        for k, v in enumerate(verts):
            if v[0] == target:
                continue
            link = T.mul(T.inverse(mats[v[0]]), mats[target])
            n = T.apply(link, norms[k], translate=False)
            rows.append([part, poly, k, target, v[0], *v[1:4], *(round(c, 2) for c in n)])
    return rows


def build_sagat(lib):
    """Converte o Sagat (EX2 0x16) para o slot do Ryu nas tres roupas, como o plugin Extra Characters faz no jogo."""
    T = ex2_to_alpha()
    exe_a, exe_e = lib.read("SLUS_005.48"), lib.read_ex2(T.EXE_E)
    slot_pac = lib.read(f"PL/P{SAGAT_SLOT:02X}.PAC")
    ex2_pac = lib.read_ex2(T.X.pac_path(SAGAT_EX2_ID))
    kao = lib.read_ex2(T.X.kao_name(exe_e, SAGAT_EX2_ID).replace("\\", "/").lstrip("/").split(";")[0])
    built = [T.build(slot_pac, exe_a, SAGAT_SLOT, ex2_pac, kao, exe_e, SAGAT_EX2_ID, c) for c in range(3)]
    pacs, infos = [b[0] for b in built], [b[1] for b in built]
    sec0 = pacs[0][pac_sections(pacs[0])[0]:pac_sections(pacs[0])[1]]
    bank = materialize_bank(sec0, infos[0]["poses"])
    bones, parts = sagat_bones(exe_a, pacs[0], infos[0]), converted_parts(pacs[0])
    bone_parts = list(F.exe_at(exe_a, F.BONE_PARTS, f"{len(bones)}B"))
    return {"pacs": pacs, "infos": infos, "bank": bank, "anims": F.decode_bank(bank, 0, 0x300),
            "common": F.decode_common(lib.read("STG2/S00D.PAC")), "bones": bones, "parts": parts,
            "skin": build_skin(ex2_pac, bones, bone_parts, parts)}


def sagat_payload(sg):
    pacs, info = sg["pacs"], sg["infos"][0]
    textures = {}
    for sec, pac, src in ((3, pacs[0], 3), (9, pacs[1], 3), (10, pacs[2], 3), (F.FX_SECTION, pacs[0], F.FX_SECTION)):
        t = F.decode_texture(pac, src)
        textures[sec] = {**t, "texels": base64.b64encode(t["texels"]).decode()}
    return {"key": SAGAT_KEY, "id": SAGAT_SLOT, "name": "Sagat", "bones": sg["bones"],
            "parts": sg["parts"], "anims": sg["anims"] + sg["common"],
            "textures": textures, "edits": {}, "cloth": None, "skin": sg["skin"],
            "redirects": sorted([a, b] for a, b in info["redirects"].items())}


def export_sagat(sg, edits, folder):
    """Um PAC convertido por roupa com cor editada (ou o da roupa 1, sem edicao), cada um com as cores da roupa
    dele e as da magia; as tres secoes de roupa do PAC convertido dividem a mesma TIM."""
    costumes = [c for c in range(3) if edits.get(F.COSTUMES[c])] or [0]
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for c in costumes:
        part = {3: edits.get(F.COSTUMES[c], {}), F.FX_SECTION: edits.get(F.FX_SECTION, {})}
        out = folder / f"P{SAGAT_SLOT:02X}_sagat_roupa{c + 1}.PAC"
        out.write_bytes(F.patch_palettes(sg["pacs"][c], {s: e for s, e in part.items() if e}))
        paths.append(str(out))
    return paths


# ------------------------------------------------------------------ predefinicoes e exportacao

def clean_edits(raw):
    """{secao: {indice: cor}} validado; as chaves chegam como texto no JSON."""
    out = {}
    for sec, colors in dict(raw).items():
        sec = int(sec)
        if sec not in (*F.COSTUMES, F.FX_SECTION):
            raise MVError("section_not_editable", f"seção {sec} não é editável", sec=sec)
        row = {int(i): int(c) for i, c in dict(colors).items()}
        if any(not (0 <= i < 256 and 0 <= c <= 0xFFFF) for i, c in row.items()):
            raise MVError("color_range", "cor fora do intervalo")
        if row:
            out[sec] = row
    return out


def load_clips(key):
    """Acoes gravadas no jogo por record_moves.py (sem a gravacao propria, a Evil Sakura usa a da Sakura; o Sagat
    so tem a propria: PL0CS.json, nunca a do Ryu, que traria os nomes dos especiais dele)."""
    folder = CLIPS or DATA / "clips"
    path = folder / f"PL{key.upper()}.json"
    if key == EVIL_KEY and not path.is_file():
        path = folder / f"PL{int(key[:2], 16):02X}.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"clips": data["clips"], "rest": data.get("postura", [])}


def need_key(key):
    if key not in KEYS:
        raise MVError("unknown_fighter", "lutador desconhecido")
    return key


def preset_path(key, name):
    name = " ".join(str(name).split())
    if not re.fullmatch(r"[\w \-().+]{1,48}", name) or name.strip(". ") != name:
        raise MVError("preset_name", "Use até 48 letras, números, espaços, pontos, hífens ou parênteses no nome.")
    return DATA / "presets" / need_key(key) / f"{name}.json"


def list_presets(key):
    folder = DATA / "presets" / need_key(key)
    return sorted((p.stem for p in folder.glob("*.json")), key=str.lower) if folder.is_dir() else []


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def apply_evil(edits):
    """Grava as cores das roupas para a receita da Evil Sakura (so o que difere da receita)."""
    import evil_sakura_recipe as R
    rows = [[sec, i // 16, i % 16, c] for sec in F.COSTUMES for i, c in sorted(edits.get(sec, {}).items())]
    if any(pal >= R.PAL_COUNT for _s, pal, _i, _c in rows):
        raise MVError("evil_palettes", f"a receita só cobre as paletas 0 a {R.PAL_COUNT - 1}", max=R.PAL_COUNT - 1)
    if rows:
        write_text(EVIL_EDITS, json.dumps({"edits": rows}, separators=(",", ":")) + "\n")
    elif EVIL_EDITS.is_file():
        EVIL_EDITS.unlink()
    return len(rows)


def post(lib, route, body):
    key = need_key(body.get("key"))
    if route == "/api/preset/save":
        edits = clean_edits(body["edits"])
        write_text(preset_path(key, body["name"]), json.dumps({"key": key, "edits": edits}, indent=1) + "\n")
        return {"presets": list_presets(key)}
    if route == "/api/preset/load":
        return {"edits": clean_edits(json.loads(preset_path(key, body["name"]).read_text(encoding="utf-8"))["edits"])}
    if route == "/api/preset/delete":
        preset_path(key, body["name"]).unlink()
        return {"presets": list_presets(key)}
    if route == "/api/export-pac":
        edits = clean_edits(body["edits"])
        if key == SAGAT_KEY:
            paths = export_sagat(lib.sagat(), edits, DATA / "export")
            return {"path": paths[0], "paths": paths}
        base = lib.export_base(key)
        out = DATA / "export" / ("P19_evil_sakura.PAC" if key == EVIL_KEY else f"P{key.upper()}.PAC")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(F.patch_palettes(base, edits))
        return {"path": str(out)}
    if route == "/api/apply-evil":
        if Handler.portable:
            raise MVError("no_mod_in_pack", "Não há mod no pacote: use a predefinição ou o PAC exportado.")
        if key != EVIL_KEY:
            raise MVError("evil_only", "só a Evil Sakura usa a receita")
        return {"count": apply_evil(clean_edits(body["edits"]))}
    raise LookupError(route)


# ------------------------------------------------------------------ pacote portatil (ModelView Ex Plus)

def verify_disc(kind, path):
    """Confere um disco pelo SHA-256 do executavel (aceita qualquer dump do mesmo jogo). Devolve {bin, sha256}."""
    spec = DISC_SPECS[kind]
    title = spec["title"]
    wrong = f"Este não é o disco do {title} (USA)."
    text = str(path or "").strip().strip('"')
    if not text:
        raise MVError("disc_path_empty", "Informe o caminho do disco.")
    p = Path(text)
    if not p.is_file():
        raise MVError("disc_not_found", "Arquivo não encontrado.")
    try:
        track = disc_reader.resolve_data_track(p).resolve()
    except (ValueError, OSError):
        raise MVError("disc_cue_no_bin", "Não consegui achar o arquivo .bin dentro deste .cue.")
    if not track.is_file():
        raise MVError("disc_cue_missing", f"O .cue aponta para {track.name}, que não está na mesma pasta.", name=track.name)
    if track.stat().st_size % 2352:
        raise MVError("disc_wrong_sector", wrong + " A imagem precisa ser .bin (ou .cue) com 2352 bytes por setor.", title=title)
    try:
        with open(track, "rb") as h:
            lba, size = disc_reader.find_file(h, spec["exe"])
            data = b"".join(disc_reader.read_user_sector(h, lba + i) for i in range((size + 2047) // 2048))[:size]
    except (ValueError, LookupError, OSError, struct.error):
        raise MVError("disc_wrong", wrong, title=title)
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec["sha256"]:
        raise MVError("disc_wrong_version", wrong + " O executável é de outra versão do jogo.", title=title)
    return {"bin": str(track), "sha256": digest}


def browse_disc(kind):
    """Seletor de arquivos nativo do Windows (PowerShell + OpenFileDialog em STA); devolve o caminho ou ''."""
    if os.name != "nt":
        raise MVError("browse_windows_only", "O seletor de arquivos só existe no Windows: cole o caminho do disco.")
    title = f"Escolha a imagem do disco do {DISC_SPECS[kind]['title']} (USA)"
    script = ("$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "Add-Type -AssemblyName System.Windows.Forms;"
              "$top=New-Object System.Windows.Forms.Form;$top.TopMost=$true;$top.ShowInTaskbar=$false;"
              "$top.StartPosition='CenterScreen';$top.Size=New-Object System.Drawing.Size(1,1);$top.Show();$top.Activate();"
              "$d=New-Object System.Windows.Forms.OpenFileDialog;"
              f"$d.Title='{title}';"
              "$d.Filter='Imagens de disco (*.cue;*.bin;*.img;*.iso)|*.cue;*.bin;*.img;*.iso|Todos os arquivos (*.*)|*.*';"
              "$d.CheckFileExists=$true;"
              "if($d.ShowDialog($top) -eq 'OK'){[Console]::Out.Write($d.FileName)};$top.Close()")
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    run = subprocess.run([str(exe if exe.is_file() else "powershell"), "-NoProfile", "-STA", "-NonInteractive",
                          "-ExecutionPolicy", "Bypass", "-EncodedCommand",
                          base64.b64encode(script.encode("utf-16-le")).decode()],
                         capture_output=True, timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if run.returncode:
        raise MVError("browse_failed", "Não consegui abrir o seletor de arquivos: cole o caminho do disco.")
    return run.stdout.decode("utf-8", "replace").strip()


def pack_pacs(pacs):
    """PACs de partida da exportacao (um, ou os tres do Sagat) -> bytes comprimidos."""
    raw = struct.pack("<I", len(pacs)) + b"".join(struct.pack("<I", len(p)) + bytes(p) for p in pacs)
    return zlib.compress(raw, 6)


def unpack_pacs(blob):
    raw = zlib.decompress(blob)
    n, at, out = struct.unpack_from("<I", raw, 0)[0], 4, []
    for _ in range(n):
        size = struct.unpack_from("<I", raw, at)[0]
        out.append(raw[at + 4:at + 4 + size])
        at += 4 + size
    return out


class PackLibrary:
    """Lutadores do pacote: so le o cache em dados/cache (os discos nao sao mais abertos)."""

    def __init__(self, data):
        self.data = Path(data)

    def config(self):
        try:
            return json.loads((self.data / "config.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}

    def stale(self):
        cfg = self.config()
        return "version" in cfg and cfg["version"] != CACHE_VERSION     # (config so com "lang" nao e versao velha)

    def keys(self):
        cfg = self.config()
        if cfg.get("version") != CACHE_VERSION:
            return []
        return [k for k in KEYS if k in cfg.get("keys", []) and (self.data / "cache" / f"{k}.json.gz").is_file()]

    def ready(self):
        return bool(self.keys())

    def payload(self, key):
        if key not in self.keys():
            raise LookupError(key)
        return json.loads(gzip.decompress((self.data / "cache" / f"{key}.json.gz").read_bytes()))

    def export_pacs(self, key):
        if key not in self.keys():
            raise LookupError(key)
        return unpack_pacs((self.data / "cache" / f"{key}.pac.z").read_bytes())

    def export_base(self, key):
        return self.export_pacs(key)[0]

    def sagat(self):
        return {"pacs": self.export_pacs(SAGAT_KEY)}


def cache_write(folder, key, payload, pacs):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{key}.json.gz").write_bytes(gzip.compress(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6, mtime=0))
    (folder / f"{key}.pac.z").write_bytes(pack_pacs(pacs))


class Setup:
    """Importacao dos discos para dados/cache, em uma thread; a pagina consulta o progresso."""

    def __init__(self, data):
        self.data = Path(data)
        self.pack = PackLibrary(data)
        self.lock = threading.Lock()
        self.progress = {"state": "idle", "done": 0, "total": 0, "current": "", "errors": {}}

    def state(self):
        cfg = self.pack.config()
        return {"name": PORTABLE_NAME, "ready": self.pack.ready(), "stale": self.pack.stale(),
                "alpha": (cfg.get("alpha") or {}).get("path", ""), "ex2": (cfg.get("ex2") or {}).get("path", ""),
                "sagat": SAGAT_KEY in self.pack.keys(), "count": len(self.pack.keys()),
                "progress": dict(self.progress)}

    def start(self, alpha, ex2):
        with self.lock:
            if self.progress["state"] == "running":
                raise MVError("import_running", "Já existe uma importação em andamento.")
            a = verify_disc("alpha", alpha)
            e = verify_disc("ex2", ex2) if str(ex2 or "").strip() else None
            lib = Library(a["bin"], e["bin"] if e else self.data / "sem-ex2.bin")
            total = len(lib.keys())
            self.progress = {"state": "running", "done": 0, "total": total, "current": "", "errors": {}}
        paths = {"alpha": {"path": str(alpha).strip().strip('"'), **a},
                 "ex2": {"path": str(ex2).strip().strip('"'), **e} if e else None}
        threading.Thread(target=self.run, args=(lib, paths), daemon=True).start()

    def run(self, lib, paths):
        new = self.data / "cache.novo"
        shutil.rmtree(new, ignore_errors=True)
        errors, keys = {}, []
        try:
            for i, key in enumerate(lib.keys()):
                self.progress.update(done=i, current=char_name(key))
                try:
                    payload = lib.payload(key)
                    pacs = lib.sagat()["pacs"] if key == SAGAT_KEY else [lib.export_base(key)]
                    cache_write(new, key, payload, pacs)
                    keys.append(key)
                except Exception as exc:     # um lutador com erro nao derruba os outros
                    errors[char_name(key)] = f"{type(exc).__name__}: {exc}"
                lib.payloads.pop(key, None)
            self.progress.update(done=len(keys) + len(errors), current="", errors=errors)
            if errors:
                shutil.rmtree(new, ignore_errors=True)
                self.progress["state"] = "error"
                return
            shutil.rmtree(self.data / "cache", ignore_errors=True)
            os.replace(new, self.data / "cache")
            write_text(self.data / "config.json", json.dumps({
                "version": CACHE_VERSION, "keys": keys, **paths, "lang": self.pack.config().get("lang"),
                "imported_at": datetime.datetime.now().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False) + "\n")
            self.progress["state"] = "done"
        except Exception as exc:
            shutil.rmtree(new, ignore_errors=True)
            self.progress.update(state="error", errors={**errors, "Importação": f"{type(exc).__name__}: {exc}"})


def lang_file():
    """Onde fica o idioma escolhido: no pacote, `lang` em dados/config.json; no repositorio, local/model_view/lang.json
    (a porta do servidor muda a cada abertura, entao o localStorage da pagina nao serviria)."""
    return Handler.portable.data / "config.json" if Handler.portable else DATA / "lang.json"


def get_lang():
    try:
        lang = json.loads(lang_file().read_text(encoding="utf-8-sig")).get("lang")
    except (OSError, ValueError, AttributeError):
        return None
    return lang if lang in LANGS else None


def set_lang(lang):
    if lang not in LANGS:
        raise MVError("lang_invalid", "idioma desconhecido")
    path = lang_file()
    try:
        cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    write_text(path, json.dumps({**cfg, "lang": lang}, indent=1, ensure_ascii=False) + "\n")
    return {"lang": lang}


def setup_post(setup, route, body):
    if route == "/api/setup/browse":
        kind = body.get("kind")
        if kind not in DISC_SPECS:
            raise MVError("disc_unknown", "disco desconhecido")
        return {"path": browse_disc(kind)}
    if route == "/api/setup/check":
        kind = body.get("kind")
        if kind not in DISC_SPECS:
            raise MVError("disc_unknown", "disco desconhecido")
        return {"ok": bool(verify_disc(kind, body.get("path")))}
    if route == "/api/setup/import":
        setup.start(body.get("alpha"), body.get("ex2"))
        return {"started": True}
    raise LookupError(route)


# ------------------------------------------------------------------ servidor

class Handler(BaseHTTPRequestHandler):
    lib, last_seen, hosts, portable = None, 0.0, (), None

    def log_message(self, *_a):
        pass

    def send(self, code, body, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def guard(self, fn):
        Handler.last_seen = time.monotonic()
        # so a propria janela conversa com o servidor (outro site aberto no navegador nao)
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in self.hosts or (origin and origin.split("//")[-1] not in self.hosts):
            return self.send(403, {"error": "origem recusada", "code": "origin_refused"})
        try:
            return fn()
        except LookupError as exc:
            return self.send(404, {"error": f"não encontrado: {exc}", "code": "not_found", "vars": {"what": str(exc)}})
        except MVError as exc:
            return self.send(400, {"error": str(exc), "code": exc.code, "vars": exc.vars})
        except (ValueError, TypeError, OSError, SystemExit, struct.error) as exc:
            return self.send(400, {"error": str(exc)})

    def do_GET(self):
        def run():
            path = self.path.split("?")[0]
            if self.portable and path == "/" and not self.portable.pack.ready():
                path = "/setup"                                  # primeira vez (ou versao nova): pede os discos
            if path in STATIC and (self.portable or path not in ("/setup", "/setup.js")):
                name, ctype = STATIC[path]
                body = (WEB / name).read_bytes()
                if self.portable and name.endswith(".html"):
                    body = body.replace(b"<title>Model View</title>", f"<title>{PORTABLE_NAME}</title>".encode())
                return self.send(200, body, ctype)
            if path == "/api/ping":
                return self.send(200, {"ok": True})
            if path == "/api/info":
                return self.send(200, {"portable": bool(self.portable), "name": PORTABLE_NAME if self.portable else APP_NAME})
            if self.portable and path == "/api/setup/state":
                return self.send(200, self.portable.state())
            if path == "/api/lang":
                return self.send(200, {"lang": get_lang()})
            if path == "/api/chars":
                keys = self.lib.keys() if self.lib else [k for k in KEYS if k != SAGAT_KEY]
                return self.send(200, [{"key": k, "name": char_name(k)} for k in keys])
            m = re.fullmatch(r"/api/char/(\w+)", path)
            if m:
                key = need_key(m[1])
                return self.send(200, {**self.lib.payload(key), "presets": list_presets(key), "clips": load_clips(key)})
            return self.send(404, {"error": "não encontrado", "code": "not_found", "vars": {"what": path}})
        self.guard(run)

    def do_POST(self):
        def run():
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY or self.headers.get("Content-Type") != "application/json":
                raise MVError("bad_request", "pedido inválido")
            body = json.loads(self.rfile.read(size))
            if self.path == "/api/lang":
                return self.send(200, set_lang(body.get("lang")))
            if self.path.startswith("/api/setup/"):
                if not self.portable:
                    raise LookupError(self.path)
                return self.send(200, setup_post(self.portable, self.path, body))
            return self.send(200, post(self.lib, self.path, body))
        self.guard(run)


def open_window(url):
    """Janela propria (modo aplicativo do Edge ou do Chrome); sem eles, o navegador padrao."""
    for env, tail in (("ProgramFiles(x86)", r"Microsoft\Edge\Application\msedge.exe"),
                      ("ProgramFiles", r"Microsoft\Edge\Application\msedge.exe"),
                      ("ProgramFiles", r"Google\Chrome\Application\chrome.exe")):
        exe = Path(os.environ.get(env, "")) / tail
        if exe.is_file():
            subprocess.Popen([str(exe), f"--app={url}", "--window-size=1440,900"])
            return
    webbrowser.open(url)


def make_server(lib, port=0, setup=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    Handler.lib, Handler.portable = lib, setup
    Handler.hosts = tuple(f"{h}:{server.server_port}" for h in ("127.0.0.1", "localhost"))
    Handler.last_seen = time.monotonic()
    return server


def check(lib):
    bad = 0
    for key in KEYS:
        if key not in lib.keys():
            print(f"{key:>3} {char_name(key):<14} pulado: disco do EX2 ausente ({lib.disc_ex2})")
            continue
        try:
            p = lib.payload(key)
            polys = sum(map(len, p["parts"]))
            anims = [a for a in p["anims"] if a["same"] is None]
            print(f"{key:>3} {p['name']:<14} {len(p['bones'])} ossos  {len(p['parts'])} partes  {polys:4d} poligonos  "
                  f"{len(anims)} animacoes  {sum(len(a['frames']) for a in anims)} poses"
                  + (f"  {len(p['redirects'])} redirecionamentos" if p["redirects"] else ""))
        except (ValueError, OSError, struct.error, LookupError) as exc:
            bad += 1
            print(f"{key:>3} FALHOU: {exc!r}")
    print("tudo decodificado" if not bad else f"{bad} com falha")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="decodifica tudo e sai")
    ap.add_argument("--no-window", action="store_true", help="nao abre janela nem encerra sozinho")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--portable", action="store_true", help="modo pacote: le o cache de dados/ (a pasta do pacote)")
    ap.add_argument("--data-dir", type=Path, help="pasta dados/ do modo pacote (padrao: ao lado de programa/)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.portable or (PROJECT / PORTABLE_MARK).is_file():
        return run_portable(args)
    lib = Library()
    if args.check:
        return check(lib)
    if not lib.disc.is_file():
        print(f"Disco não encontrado: {lib.disc}")
        return 1
    return serve(make_server(lib, args.port), APP_NAME, args.no_window)


def run_portable(args):
    """Pacote: dados/ (config, cache, predefinicoes, exportacao) fica ao lado de programa/; as acoes gravadas vao
    junto do programa. A tela de discos aparece na primeira vez; depois so o cache e lido."""
    global DATA, CLIPS
    DATA = Path(args.data_dir) if args.data_dir else PROJECT.parent / "dados"
    CLIPS = PROJECT / "clips"
    DATA.mkdir(parents=True, exist_ok=True)
    setup = Setup(DATA)
    return serve(make_server(setup.pack, args.port, setup), PORTABLE_NAME, args.no_window)


def serve(server, name, no_window):
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"{name} em {url}", flush=True)
    if no_window:
        server.serve_forever()
        return 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    open_window(url)
    tick = time.monotonic()
    while time.monotonic() - Handler.last_seen < IDLE_SECONDS:
        time.sleep(1)
        if time.monotonic() - tick > 10:            # o PC dormiu: da tempo de a janela voltar
            Handler.last_seen = time.monotonic()
        tick = time.monotonic()
    return 0


if __name__ == "__main__":
    sys.exit(main())
