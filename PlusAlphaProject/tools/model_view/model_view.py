#!/usr/bin/env python3
"""Model View: visualizador 3D e editor de paletas dos lutadores de SFEX Plus Alpha.

Le os modelos do disco do proprio jogador (PlusAlphaProject/disc-a) e abre a interface numa janela.
Nada do jogo e gravado no repositorio: predefinicoes e exportacoes ficam em PlusAlphaProject/local.

Uso:
  python model_view.py                 abre o programa
  python model_view.py --no-window     so o servidor (mostra o endereco)
  python model_view.py --check         decodifica os 26 lutadores e a Evil Sakura e sai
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
KEYS = [f"{i:02x}" for i in NAMES] + [EVIL_KEY]
EVIL_EDITS = TOOLS / "evil_sakura_palette_edits.json"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/view3d.js": ("view3d.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
MAX_BODY = 1 << 20
IDLE_SECONDS = 150                                # sem sinal da janela, encerra (minimizada, ela avisa 1x/min)


class Library:
    """Arquivos do disco, lidos sob demanda."""

    def __init__(self, disc=DISC):
        self.disc = Path(disc)
        self.lock = threading.Lock()
        self.files, self.payloads = {}, {}
        self.recipe_files = None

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
            out = {"key": key, "id": char_id, "name": "Evil Sakura" if key == EVIL_KEY else NAMES[char_id],
                   "bones": F.decode_skeleton(self.read("SLUS_005.48"), char_id),
                   "parts": F.decode_parts(pac), 
                   "anims": F.decode_anims(anim_mem, anim_base) + F.decode_common(self.read("STG2/S00D.PAC")),
                   "textures": textures, "edits": edits,
                   "cloth": F.decode_cloth(self.read("SLUS_005.48"), char_id)}
            self.payloads[key] = out
            return out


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
    """Acoes gravadas no jogo por record_moves.py (sem a gravacao propria, a Evil Sakura usa a da Sakura)."""
    path = DATA / "clips" / f"PL{key.upper()}.json"
    if not path.is_file():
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
                return self.send(200, [{"key": k, "name": "Evil Sakura" if k == EVIL_KEY else NAMES[int(k, 16)]}
                                       for k in KEYS])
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
        try:
            p = lib.payload(key)
            polys = sum(map(len, p["parts"]))
            anims = [a for a in p["anims"] if a["same"] is None]
            print(f"{key:>3} {p['name']:<14} {len(p['bones'])} ossos  {len(p['parts'])} partes  {polys:4d} poligonos  "
                  f"{len(anims)} animacoes  {sum(len(a['frames']) for a in anims)} poses")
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
