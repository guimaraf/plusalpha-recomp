#!/usr/bin/env python3
"""Model View 2 - EX2 Plus: visualizador 3D e editor de paletas dos lutadores de Street Fighter EX2 Plus.

Copia adaptada do Model View: le os modelos do disco do proprio jogador (PlusAlphaProject/disc-ex2) e abre a
interface numa janela. Nada do jogo e gravado no repositorio: predefinicoes ficam em PlusAlphaProject/local/model_view2.

Uso:
  python model_view2.py                 abre o programa
  python model_view2.py --no-window     so o servidor (mostra o endereco)
  python model_view2.py --check         decodifica todos os lutadores e sai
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
DATA = PROJECT / "local" / "model_view2"        # ignorado pelo Git
DISC = PROJECT / "disc-ex2" / "Street Fighter EX2 Plus (USA).bin"
EXE = "SLUS_011.05"
START = "0c"                                     # Ryu
sys.path[:0] = [str(HERE), str(TOOLS)]

import ex2_cloth as C  # noqa: E402
import ex2_formats as X  # noqa: E402
import extract_psx_exe as disc_reader  # noqa: E402
import formats as F  # noqa: E402

KEYS = [f"{i:02x}" for i in X.fighter_ids()]
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/view3d.js": ("view3d.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
MAX_BODY = 1 << 20
IDLE_SECONDS = 150                                # sem sinal da janela, encerra (minimizada, ela avisa 1x/min)


class Library:
    """Arquivos do disco, lidos sob demanda."""

    def __init__(self, disc=DISC):
        self.disc = Path(disc)
        self.lock = threading.Lock()
        self.files, self.payloads, self._names = {}, {}, None

    def read(self, path):
        if path not in self.files:
            if not self.disc.is_file():
                raise FileNotFoundError(f"Disco não encontrado: {self.disc}")
            with open(self.disc, "rb") as h:
                lba, size = disc_reader.find_file(h, path)
                data = b"".join(disc_reader.read_user_sector(h, lba + i) for i in range((size + 2047) // 2048))
            self.files[path] = data[:size]
        return self.files[path]

    def names(self):
        if self._names is None:
            self._names = X.roster_names(self.read(EXE))
        return self._names

    def payload(self, key):
        with self.lock:
            if key in self.payloads:
                return self.payloads[key]
            char_id = int(key[:2], 16)
            exe, pac = self.read(EXE), self.read(X.pac_path(char_id))
            kao = self.read(X.kao_name(exe, char_id))
            textures = {}
            for n, sec in enumerate(F.COSTUMES):      # as 3 roupas do KAO ocupam as chaves 3, 9 e 10 do frontend
                t = X.decode_texture(kao, n)
                textures[sec] = {**t, "texels": base64.b64encode(t["texels"]).decode()}
            parts, skin = X.decode_mesh(pac)
            # pecas montadas pelo codigo do lutador (calca da Hokuto, nuca do Vega): entram como pele, osso por vertice
            pieces = C.cloth_meshes(self, char_id)
            for polys in pieces.values():
                skin = skin + C.as_skin(polys)
            out = {"key": key, "id": char_id, "name": self.names()[char_id],
                   "bones": X.decode_skeleton(exe, char_id), "parts": parts, "skin": skin,
                   "anims": X.decode_anims(pac) + X.decode_common(self.read("PL2/BAS.PAC")),
                   "textures": textures, "edits": {}, "cloth": None,
                   "pieces": {name: len(polys) for name, polys in pieces.items()}}
            self.payloads[key] = out
            return out


# ------------------------------------------------------------------ predefinicoes e exportacao

def clean_edits(raw):
    """{secao: {indice: cor}} validado; as chaves chegam como texto no JSON. So as 3 roupas (3, 9 e 10) existem."""
    out = {}
    for sec, colors in dict(raw).items():
        sec = int(sec)
        if sec not in F.COSTUMES:
            raise ValueError(f"seção {sec} não é editável")
        row = {int(i): int(c) for i, c in dict(colors).items()}
        if any(not (0 <= i < 256 and 0 <= c <= 0xFFFF) for i, c in row.items()):
            raise ValueError("cor fora do intervalo")
        if row:
            out[sec] = row
    return out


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
        raise ValueError("O Model View 2 não exporta PAC do EX2: use as predefinições.")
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
                names = self.lib.names()
                return self.send(200, [{"key": k, "name": names[int(k, 16)]} for k in KEYS])
            m = re.fullmatch(r"/api/char/(\w+)", path)
            if m:
                key = need_key(m[1])
                return self.send(200, {**self.lib.payload(key), "presets": list_presets(key), "clips": None, "start": START})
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
    bad, common = 0, None
    for key in KEYS:
        try:
            p = lib.payload(key)
            polys = sum(map(len, p["parts"]))
            own = [a for a in p["anims"] if a["id"] >= 0x300]
            com = [a for a in p["anims"] if a["id"] < 0x300]
            common = len(com)
            poses = sum(len(a["frames"]) for a in own if a["same"] is None)
            print(f"{key:>3} {p['name']:<18} {len(p['bones'])} ossos  {len(p['parts']):2d} partes  {polys:4d} poligonos "
                  f"({len(p['skin'])} de pele)  {len(own)} animacoes proprias ({poses} poses)  {len(com)} comuns")
        except (ValueError, OSError, struct.error, LookupError) as exc:
            bad += 1
            print(f"{key:>3} FALHOU: {exc!r}")
    print(f"{len(KEYS)} lutadores; {common} animacoes comuns")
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
    print(f"Model View 2 em {url}", flush=True)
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
