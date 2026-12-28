#!/usr/bin/env python3
"""Model View 2 - EX2 Plus: visualizador 3D e editor de paletas dos lutadores de Street Fighter EX2 Plus.

Copia adaptada do Model View: le os modelos do disco do proprio jogador (PlusAlphaProject/disc-ex2) e abre a
interface numa janela. Nada do jogo e gravado no repositorio: predefinicoes ficam em PlusAlphaProject/local/model_view2.

Uso:
  python model_view2.py                 abre o programa
  python model_view2.py --no-window     so o servidor (mostra o endereco)
  python model_view2.py --check         decodifica todos os lutadores e sai
  python model_view2.py --portable      modo pacote (ModelView Ex2 Plus): disco pedido na primeira vez, cache em dados/

O que e igual no Model View (conferencia do disco, seletor de arquivos, erros com codigo, janela e os textos da
interface em web/i18n.js) vem de tools/model_view; aqui fica so o que e do EX2.
"""
import argparse
import base64
import datetime
import gzip
import json
import os
import re
import shutil
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
PROJECT = TOOLS.parent
WEB = HERE / "web"
DATA = PROJECT / "local" / "model_view2"        # ignorado pelo Git
DISC = PROJECT / "disc-ex2" / "Street Fighter EX2 Plus (USA).bin"
EXE = "SLUS_011.05"
sys.path[:0] = [str(HERE), str(TOOLS), str(TOOLS / "model_view")]

import ex2_cloth as C  # noqa: E402
import ex2_extra_cloth as XC  # noqa: E402
import ex2_formats as X  # noqa: E402
import extract_psx_exe as disc_reader  # noqa: E402
import formats as F  # noqa: E402
import model_view as MV  # noqa: E402  (so as funcoes comuns)

MVError, write_text = MV.MVError, MV.write_text
KEYS = [f"{i:02x}" for i in X.fighter_ids()]
# ids alternativos: as animacoes proprias sao identicas as do lutador de base, entao usam a gravacao dele
CLIPS_FROM = {"12": "00", "13": "07", "14": "0b", "1a": "15", "1b": "15", "1c": "16"}
CLIPS = None                                      # pasta das acoes gravadas; sem ela, DATA/clips (no pacote: programa/clips2)
APP_NAME = "Model View 2"
PORTABLE_NAME = "ModelView Ex2 Plus"              # nome da ferramenta no pacote portatil
PORTABLE_MARK = "portable2.json"                  # marcador na raiz do programa dentro do pacote
HTML_TITLE = "<title>Model View 2 — EX2 Plus</title>"
CACHE_VERSION = 2                                 # muda quando o conteudo do cache (payload) muda: pede nova importacao
STATIC = {"/": (WEB / "index.html", "text/html"), "/app.js": (WEB / "app.js", "text/javascript"),
          "/i18n.js": (MV.WEB / "i18n.js", "text/javascript"),      # textos comuns
          "/i18n2.js": (WEB / "i18n2.js", "text/javascript"),       # textos que so existem aqui ou que mudam
          "/view3d.js": (WEB / "view3d.js", "text/javascript"), "/style.css": (WEB / "style.css", "text/css"),
          "/setup": (WEB / "setup.html", "text/html"), "/setup.js": (WEB / "setup.js", "text/javascript")}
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

    def keys(self):
        return list(KEYS)

    def names(self):
        if self._names is None:
            self._names = X.roster_names(self.read(EXE))
        return self._names

    def roster(self):
        names = self.names()
        return [{"key": k, "name": names[int(k, 16)]} for k in KEYS]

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
            bones = X.decode_skeleton(exe, char_id)
            # pecas montadas pelo codigo do lutador (calca da Hokuto, nuca do Vega, saia e rabo de cavalo do Hayate):
            # entram como pele, osso por vertice
            pieces = {**C.cloth_meshes(self, char_id), **XC.viewer_pieces(self, char_id, bones)}
            for polys in pieces.values():
                skin = skin + C.as_skin(polys, C.rest_origins(exe, char_id))
            out = {"key": key, "id": char_id, "name": self.names()[char_id],
                   "bones": bones, "parts": parts, "skin": skin,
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
            raise MVError("section_not_editable", f"seção {sec} não é editável", sec=sec)
        row = {int(i): int(c) for i, c in dict(colors).items()}
        if any(not (0 <= i < 256 and 0 <= c <= 0xFFFF) for i, c in row.items()):
            raise MVError("color_range", "cor fora do intervalo")
        if row:
            out[sec] = row
    return out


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


def load_clips(key):
    """Acoes gravadas no jogo por record_moves2.py, ou None. `fr` e o tick da animacao (0 = o primeiro)."""
    path = (CLIPS or DATA / "clips") / f"PL{CLIPS_FROM.get(key, key).upper()}.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"clips": data["clips"], "rest": data.get("postura", [])}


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
    raise LookupError(route)


# ------------------------------------------------------------------ pacote portatil (ModelView Ex2 Plus)

class PackLibrary:
    """Lutadores do pacote: so le o cache em dados/cache (o disco nao e mais aberto)."""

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
        return [c["key"] for c in self.roster()]

    def roster(self):
        cfg = self.config()
        if cfg.get("version") != CACHE_VERSION:
            return []
        names = cfg.get("names", {})
        return [{"key": k, "name": names[k]} for k in KEYS
                if k in names and (self.data / "cache" / f"{k}.json.gz").is_file()]

    def ready(self):
        return bool(self.keys())

    def payload(self, key):
        if key not in self.keys():
            raise LookupError(key)
        return json.loads(gzip.decompress((self.data / "cache" / f"{key}.json.gz").read_bytes()))


def cache_write(folder, key, payload):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{key}.json.gz").write_bytes(gzip.compress(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6, mtime=0))


class Setup:
    """Importacao do disco para dados/cache, em uma thread; a pagina consulta o progresso."""

    def __init__(self, data):
        self.data = Path(data)
        self.pack = PackLibrary(data)
        self.lock = threading.Lock()
        self.progress = {"state": "idle", "done": 0, "total": 0, "current": "", "errors": {}}

    def state(self):
        return {"name": PORTABLE_NAME, "ready": self.pack.ready(), "stale": self.pack.stale(),
                "ex2": (self.pack.config().get("ex2") or {}).get("path", ""), "count": len(self.pack.keys()),
                "progress": dict(self.progress)}

    def start(self, path):
        with self.lock:
            if self.progress["state"] == "running":
                raise MVError("import_running", "Já existe uma importação em andamento.")
            disc = MV.verify_disc("ex2", path)
            lib = Library(disc["bin"])
            self.progress = {"state": "running", "done": 0, "total": len(KEYS), "current": "", "errors": {}}
        source = {"path": str(path).strip().strip('"'), **disc}
        threading.Thread(target=self.run, args=(lib, source), daemon=True).start()

    def run(self, lib, source):
        new = self.data / "cache.novo"
        shutil.rmtree(new, ignore_errors=True)
        errors, names = {}, {}
        try:
            for i, c in enumerate(lib.roster()):
                self.progress.update(done=i, current=c["name"])
                try:
                    cache_write(new, c["key"], lib.payload(c["key"]))
                    names[c["key"]] = c["name"]
                except Exception as exc:     # um lutador com erro nao derruba os outros
                    errors[c["name"]] = f"{type(exc).__name__}: {exc}"
                lib.payloads.pop(c["key"], None)
            self.progress.update(done=len(names) + len(errors), current="", errors=errors)
            if errors:
                shutil.rmtree(new, ignore_errors=True)
                self.progress["state"] = "error"
                return
            shutil.rmtree(self.data / "cache", ignore_errors=True)
            os.replace(new, self.data / "cache")
            write_text(self.data / "config.json", json.dumps({
                "version": CACHE_VERSION, "names": names, "ex2": source, "lang": self.pack.config().get("lang"),
                "imported_at": datetime.datetime.now().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False) + "\n")
            self.progress["state"] = "done"
        except Exception as exc:
            shutil.rmtree(new, ignore_errors=True)
            self.progress.update(state="error", errors={**errors, "Importação": f"{type(exc).__name__}: {exc}"})


def setup_post(setup, route, body):
    if route == "/api/setup/browse":
        return {"path": MV.browse_disc("ex2")}
    if route == "/api/setup/check":
        return {"ok": bool(MV.verify_disc("ex2", body.get("path")))}
    if route == "/api/setup/import":
        setup.start(body.get("path"))
        return {"started": True}
    raise LookupError(route)


# ------------------------------------------------------------------ idioma

def lang_file():
    """No pacote, `lang` em dados/config.json; no repositorio, local/model_view2/lang.json."""
    return Handler.portable.data / "config.json" if Handler.portable else DATA / "lang.json"


def get_lang():
    try:
        lang = json.loads(lang_file().read_text(encoding="utf-8-sig")).get("lang")
    except (OSError, ValueError, AttributeError):
        return None
    return lang if lang in MV.LANGS else None


def set_lang(lang):
    if lang not in MV.LANGS:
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
                path = "/setup"                                  # primeira vez (ou versao nova): pede o disco
            if path in STATIC and (self.portable or path not in ("/setup", "/setup.js")):
                file, ctype = STATIC[path]
                body = file.read_bytes()
                if self.portable and file.suffix == ".html":
                    body = body.replace(HTML_TITLE.encode(), f"<title>{PORTABLE_NAME}</title>".encode())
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
                return self.send(200, self.lib.roster())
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


def make_server(lib, port=0, setup=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    Handler.lib, Handler.portable = lib, setup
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
    """Pacote: dados/ (config, cache, predefinicoes) fica ao lado de programa/; as acoes gravadas vao junto do
    programa. A tela do disco aparece na primeira vez; depois so o cache e lido."""
    global DATA, CLIPS
    DATA = Path(args.data_dir) if args.data_dir else PROJECT.parent / "dados"
    CLIPS = PROJECT / "clips2"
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
    MV.open_window(url)
    tick = time.monotonic()
    while time.monotonic() - Handler.last_seen < IDLE_SECONDS:
        time.sleep(1)
        if time.monotonic() - tick > 10:            # o PC dormiu: da tempo de a janela voltar
            Handler.last_seen = time.monotonic()
        tick = time.monotonic()
    return 0


if __name__ == "__main__":
    sys.exit(main())
