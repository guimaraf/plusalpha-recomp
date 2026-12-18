#!/usr/bin/env python3
"""Model View: visualizador 3D e editor de paletas dos lutadores de SFEX Plus Alpha.

Le os modelos do disco do proprio jogador (PlusAlphaProject/disc-a) e abre a interface numa janela.
Nada do jogo e gravado no repositorio: predefinicoes e exportacoes ficam em PlusAlphaProject/local.

Uso:
  python model_view.py                 abre o programa
  python model_view.py --no-window     so o servidor (mostra o endereco)
  python model_view.py --check         decodifica os 26 lutadores, a Evil Sakura e o Sagat e sai

O Sagat (chave 0cs) vem do disco do EX2 Plus (PlusAlphaProject/disc-ex2), convertido para o PAC do slot do Ryu
por tools/model_view2/ex2_to_alpha.py; sem esse disco ele nao aparece.
"""
import argparse
import base64
import json
import os
import re
import struct
import subprocess
import sys
import threading
import time
import webbrowser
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
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/view3d.js": ("view3d.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
MAX_BODY = 1 << 20
IDLE_SECONDS = 150                                # sem sinal da janela, encerra (minimizada, ela avisa 1x/min)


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
            self.recipe_files = R.load_files()
        files = self.recipe_files
        mem = R.stock_mem(0, files)
        R.Recipe(0, files).apply(mem)
        size = len(files["sak_pac"])
        buf = mem.read(R.OVL_BASE[0], R.OVL_WINDOW) + mem.read(R.PAC_BASE[0], size)
        base = R.apply_pac_ops(files, files["sak_pac"], use_edits=False)
        return buf, R.OVL_WINDOW, base, R.palette_edits()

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
            raise ValueError(f"seção {sec} não é editável")
        row = {int(i): int(c) for i, c in dict(colors).items()}
        if any(not (0 <= i < 256 and 0 <= c <= 0xFFFF) for i, c in row.items()):
            raise ValueError("cor fora do intervalo")
        if row:
            out[sec] = row
    return out


def load_clips(key):
    """Acoes gravadas no jogo por record_moves.py (sem a gravacao propria, a Evil Sakura usa a da Sakura; o Sagat
    so tem a propria: PL0CS.json, nunca a do Ryu, que traria os nomes dos especiais dele)."""
    path = DATA / "clips" / f"PL{key.upper()}.json"
    if key == EVIL_KEY and not path.is_file():
        path = DATA / "clips" / f"PL{int(key[:2], 16):02X}.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"clips": data["clips"], "rest": data.get("postura", [])}


def need_key(key):
    if key not in KEYS:
        raise ValueError("lutador desconhecido")
    return key


def preset_path(key, name):
    name = " ".join(str(name).split())
    if not re.fullmatch(r"[\w \-().+]{1,48}", name) or name.strip(". ") != name:
        raise ValueError("Use até 48 letras, números, espaços, pontos, hífens ou parênteses no nome.")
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
        raise ValueError(f"a receita só cobre as paletas 0 a {R.PAL_COUNT - 1}")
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
        base = lib.evil()[2] if key == EVIL_KEY else lib.pac(key)
        out = DATA / "export" / ("P19_evil_sakura.PAC" if key == EVIL_KEY else f"P{key.upper()}.PAC")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(F.patch_palettes(base, edits))
        return {"path": str(out)}
    if route == "/api/apply-evil":
        if key != EVIL_KEY:
            raise ValueError("só a Evil Sakura usa a receita")
        return {"count": apply_evil(clean_edits(body["edits"]))}
    raise LookupError(route)


# ------------------------------------------------------------------ servidor

class Handler(BaseHTTPRequestHandler):
    lib, last_seen, hosts = None, 0.0, ()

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
            return self.send(403, {"error": "origem recusada"})
        try:
            return fn()
        except LookupError as exc:
            return self.send(404, {"error": f"não encontrado: {exc}"})
        except (ValueError, TypeError, OSError, SystemExit, struct.error) as exc:
            return self.send(400, {"error": str(exc)})

    def do_GET(self):
        def run():
            path = self.path.split("?")[0]
            if path in STATIC:
                name, ctype = STATIC[path]
                return self.send(200, (WEB / name).read_bytes(), ctype)
            if path == "/api/ping":
                return self.send(200, {"ok": True})
            if path == "/api/chars":
                keys = self.lib.keys() if self.lib else [k for k in KEYS if k != SAGAT_KEY]
                return self.send(200, [{"key": k, "name": char_name(k)} for k in keys])
            m = re.fullmatch(r"/api/char/(\w+)", path)
            if m:
                key = need_key(m[1])
                return self.send(200, {**self.lib.payload(key), "presets": list_presets(key), "clips": load_clips(key)})
            return self.send(404, {"error": "não encontrado"})
        self.guard(run)

    def do_POST(self):
        def run():
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY or self.headers.get("Content-Type") != "application/json":
                raise ValueError("pedido inválido")
            return self.send(200, post(self.lib, self.path, json.loads(self.rfile.read(size))))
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


def make_server(lib, port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    Handler.lib = lib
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
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    lib = Library()
    if args.check:
        return check(lib)
    if not lib.disc.is_file():
        print(f"Disco não encontrado: {lib.disc}")
        return 1
    server = make_server(lib, args.port)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Model View em {url}", flush=True)
    if args.no_window:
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
