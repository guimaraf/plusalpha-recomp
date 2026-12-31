#!/usr/bin/env python3
"""Monta os pacotes portateis do Model View em PlusAlphaProject/model_view_build/: ModelView Ex Plus (o 1, lutadores
do EX Plus Alpha) e ModelView Ex2 Plus (o 2, lutadores do EX2 Plus).

  python tools/model_view_build.py             monta a pasta "ModelView Ex Plus" e o zip ModelView-Ex-Plus-<data>.zip
  python tools/model_view_build.py --tool 2    o ModelView Ex2 Plus (zip ModelView-Ex2-Plus-<data>.zip)
  python tools/model_view_build.py --no-zip    so a pasta

O pacote tem o Python enxuto (copia de tools/python na raiz do repositorio), so os modulos que o Model View importa,
a interface web e as acoes gravadas (local/model_view/clips ou local/model_view2/clips, so numeros e nomes de golpes). Nada do jogo vai junto:
os discos sao pedidos na primeira abertura e o cache fica em dados/ do proprio usuario.
"""
import argparse
import ast
import datetime
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
REPO = PROJECT.parent
PY_SRC = REPO / "tools" / "python"
OUT = PROJECT / "model_view_build"
NAME = "ModelView Ex Plus"
ZIP_PREFIX = "ModelView-Ex-Plus"

# Arquivos do programa (relativos a tools/): so o que o Model View importa de verdade
PROGRAM = [
    "extract_psx_exe.py", "evil_sakura_recipe.py", "evil_sakura_face_edits.json", "evil_sakura_palette_edits.json",
    "sagat_texture_edits.json", "hayate_texture_edits.json", "blanka_texture_edits.json", "kairi_texture_edits.json", "model_view2/ex2_texture.py",
    "model_view/model_view.py", "model_view/formats.py",
    "model_view2/ex2_to_alpha.py", "model_view2/ex2_anims.py", "model_view2/ex2_formats.py",
    "model_view2/ex2_hits.py", "model_view2/ex2_cloth.py", "model_view2/ex2_extra_cloth.py", "model_view2/formats.py",
]
WEB = ["index.html", "app.js", "view3d.js", "style.css", "setup.html", "setup.js", "i18n.js"]

# Python: o que fica da biblioteca padrao e das DLLs (o resto do tools/python e de terceiros ou de desenvolvimento)
LIB_DROP = {"site-packages", "test", "idlelib", "tkinter", "turtledemo", "ensurepip", "__pycache__", "pydoc_data",
            "lib2to3", "msilib", "venv", "distutils", "curses", "dbm", "sqlite3", "multiprocessing", "concurrent",
            "asyncio", "unittest", "xmlrpc", "wsgiref", "ctypes", "_pyrepl", "zipapp.py", "pydoc.py", "doctest.py",
            "pdb.py", "profile.py", "cProfile.py", "pstats.py", "turtle.py", "this.py", "antigravity.py", "__phello__"}
DLL_KEEP = {"_socket.pyd", "select.pyd", "unicodedata.pyd", "_overlapped.pyd", "_queue.pyd", "_hashlib.pyd",
            "libcrypto-3.dll", "_bz2.pyd", "_lzma.pyd", "pyexpat.pyd", "_elementtree.pyd", "_decimal.pyd", "_uuid.pyd",
            "_zoneinfo.pyd", "_wmi.pyd", "_ctypes.pyd", "libffi-8.dll"}
PY_FILES = ["python.exe", "pythonw.exe", "python313.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll",
            "LICENSE.txt"]

BAT = ('@echo off\r\nrem ModelView Ex Plus: abre o programa (nada e instalado).\r\nsetlocal\r\n'
       'title ModelView Ex Plus\r\ncd /d "%~dp0"\r\n'
       'echo ModelView Ex Plus - esta janela pode ficar aberta; ela fecha sozinha depois que a janela do programa for fechada.\r\n'
       '"%~dp0python\\python.exe" -E "%~dp0programa\\tools\\model_view\\model_view.py" --portable %*\r\n'
       'if errorlevel 1 pause\r\n')

README_PT = f"""{NAME}
{'=' * len(NAME)}

Visualizador 3D dos lutadores de Street Fighter EX Plus Alpha, com animações e editor de paletas.

Idiomas: português (PT-BR) e inglês (EN). Escolha no topo da tela de discos ou ao lado do botão "Discos..."
(a escolha fica em dados\\config.json). Há também o README.txt, em inglês.

Como usar
  1. Descompacte a pasta inteira onde quiser (nada é instalado).
  2. Dê dois cliques em "{NAME}.bat".
  3. Na primeira vez, o programa pede os discos do jogo:
       - Street Fighter EX Plus Alpha (USA)  - obrigatório;
       - Street Fighter EX2 Plus (USA)       - opcional, para Sagat, Hayate, Blanka e Kairi X2.
     Use "Procurar..." (ou cole o caminho do .cue ou .bin). Imagens .bin/.cue com 2352 bytes por setor.
  4. Espere a importação terminar e clique em Start.
  Nas próximas vezes ele abre direto, sem precisar dos discos. O botão "Discos..." (na lista de lutadores)
  importa de novo ou acrescenta o disco do EX2 depois.

Requisitos
  Windows 10 ou 11 com Microsoft Edge ou Google Chrome (WebGL 2).

Onde ficam as coisas
  dados\\cache        os modelos importados dos seus discos (gerados no seu computador)
  dados\\config.json  os caminhos e a conferência dos discos
  dados\\presets      as predefinições de cores que você salvar
  dados\\export       os PAC que você exportar
  Para mudar de computador, leve a pasta inteira (com dados\\) ou importe de novo.

Este pacote não contém nenhum arquivo do jogo: tudo é lido dos seus discos.
"""


README_EN = f"""{NAME}
{'=' * len(NAME)}

3D viewer for the Street Fighter EX Plus Alpha fighters, with animations and a palette editor.

Languages: English (EN) and Portuguese (PT-BR). Pick one at the top of the discs screen or next to the "Discs..." button
(the choice is kept in dados\\config.json). The LEIA-ME.txt file is the Portuguese version of this text.

How to use
  1. Unzip the whole folder anywhere (nothing is installed).
  2. Double-click "{NAME}.bat".
  3. The first time, the program asks for the game discs:
       - Street Fighter EX Plus Alpha (USA)  - required;
       - Street Fighter EX2 Plus (USA)       - optional, for Sagat, Hayate, Blanka and Kairi X2.
     Use "Browse..." (or paste the path of the .cue or .bin). Images must be .bin/.cue with 2352 bytes per sector.
  4. Wait for the import to finish and click Start.
  Next times it opens straight away, without the discs. The "Discs..." button (in the fighter list)
  imports again or adds the EX2 disc later.

Requirements
  Windows 10 or 11 with Microsoft Edge or Google Chrome (WebGL 2).

Where things are
  dados\\cache        the models imported from your discs (generated on your computer)
  dados\\config.json  the disc paths, their check and the language
  dados\\presets      the color presets you save
  dados\\export       the PAC files you export
  To move to another computer, take the whole folder (with dados\\) or import again.

This package contains no game file: everything is read from your discs.
"""


# ------------------------------------------------------------------ ModelView Ex2 Plus (Model View 2)

NAME2 = "ModelView Ex2 Plus"
PROGRAM2 = [
    "extract_psx_exe.py",
    "model_view2/model_view2.py", "model_view2/ex2_formats.py", "model_view2/ex2_cloth.py",
    "model_view2/ex2_extra_cloth.py", "model_view2/formats.py",
]
WEB2 = ["index.html", "app.js", "view3d.js", "style.css", "setup.html", "setup.js", "i18n2.js"]

README2_PT = f"""{NAME2}
{'=' * len(NAME2)}

Visualizador 3D dos lutadores de Street Fighter EX2 Plus, com animações e editor de paletas.

Idiomas: português (PT-BR) e inglês (EN). Escolha no topo da tela do disco ou no topo da lista de lutadores
(a escolha fica em dados\\config.json). Há também o README.txt, em inglês.

Como usar
  1. Descompacte a pasta inteira onde quiser (nada é instalado).
  2. Dê dois cliques em "{NAME2}.bat".
  3. Na primeira vez, o programa pede o disco do Street Fighter EX2 Plus (USA).
     Use "Procurar..." (ou cole o caminho do .cue ou .bin). Imagens .bin/.cue com 2352 bytes por setor.
  4. Espere a importação terminar e clique em Start.
  Nas próximas vezes ele abre direto, sem precisar do disco. O botão "Disco..." (na lista de lutadores)
  importa de novo.

Requisitos
  Windows 10 ou 11 com Microsoft Edge ou Google Chrome (WebGL 2).

Onde ficam as coisas
  dados\\cache        os modelos importados do seu disco (gerados no seu computador)
  dados\\config.json  o caminho e a conferência do disco, e o idioma
  dados\\presets      as predefinições de cores que você salvar
  Para mudar de computador, leve a pasta inteira (com dados\\) ou importe de novo.

Este pacote não contém nenhum arquivo do jogo: tudo é lido do seu disco.
"""

README2_EN = f"""{NAME2}
{'=' * len(NAME2)}

3D viewer for the Street Fighter EX2 Plus fighters, with animations and a palette editor.

Languages: English (EN) and Portuguese (PT-BR). Pick one at the top of the disc screen or of the fighter list
(the choice is kept in dados\\config.json). The LEIA-ME.txt file is the Portuguese version of this text.

How to use
  1. Unzip the whole folder anywhere (nothing is installed).
  2. Double-click "{NAME2}.bat".
  3. The first time, the program asks for the Street Fighter EX2 Plus (USA) disc.
     Use "Browse..." (or paste the path of the .cue or .bin). Images must be .bin/.cue with 2352 bytes per sector.
  4. Wait for the import to finish and click Start.
  Next times it opens straight away, without the disc. The "Disc..." button (in the fighter list) imports again.

Requirements
  Windows 10 or 11 with Microsoft Edge or Google Chrome (WebGL 2).

Where things are
  dados\\cache        the models imported from your disc (generated on your computer)
  dados\\config.json  the disc path, its check and the language
  dados\\presets      the color presets you save
  To move to another computer, take the whole folder (with dados\\) or import again.

This package contains no game file: everything is read from your disc.
"""

BAT2 = BAT.replace(NAME, NAME2).replace("model_view\\model_view.py", "model_view2\\model_view2.py")
# web: {pasta de origem e destino em tools/: arquivos}; clips: (pasta em local/, pasta em programa/)
TOOLS = {
    1: {"name": NAME, "zip": ZIP_PREFIX, "program": PROGRAM, "web": {"model_view": WEB}, "bat": BAT,
        "clips": ("model_view", "clips"), "mark": "portable.json", "readme": (README_PT, README_EN)},
    2: {"name": NAME2, "zip": "ModelView-Ex2-Plus", "program": PROGRAM2,
        "web": {"model_view2": WEB2, "model_view": ["i18n.js"]}, "bat": BAT2,
        "clips": ("model_view2", "clips2"), "mark": "portable2.json", "readme": (README2_PT, README2_EN)},
}

# O pacote do 2 e publico e nao pode revelar o que so existe no 1 (lutadores dos mods). Do 1 ele leva so um modulo gerado
# com os nomes abaixo e o i18n.js sem as chaves dos mods; public_scan() recusa o pacote se algo escapar.
COMMON_NAMES = ["HERE", "TOOLS", "WEB", "DISC_SPECS", "LANGS", "MVError", "verify_disc", "browse_disc", "write_text",
                "open_window"]
COMMON_DROP_TEXT = re.compile(r'"(?:apply\.evil|evil\.\w+|err\.evil_\w+|err\.no_mod_in_pack|set\.intro\.again|set\.ex2|'
                              r'set\.no\.ex2|set\.done\.no\.ex2)": "(?:[^"\\]|\\.)*",?[ ]?')
PRIVATE = re.compile(rb"evil.{0,3}sakura|sakura.{0,3}evil|apply.evil|err\.evil|sagat|extra.characters|[a-z]:[\\/]+(?:users|gitrevised)|gamesrecomps", re.I)


def common_module(source):
    """Modulo model_view.py do pacote 2: so os imports, sys.path e os nomes de COMMON_NAMES, copiados do Model View 1."""
    tree, parts, found = ast.parse(source), [], set()
    for node in tree.body:
        names = {node.name} if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else \
            {t.id for t in node.targets if isinstance(t, ast.Name)} if isinstance(node, ast.Assign) else set()
        path_setup = isinstance(node, ast.Assign) and ast.unparse(node.targets[0]).startswith("sys.path")
        keep_import = isinstance(node, (ast.Import, ast.ImportFrom)) and node.names[0].name != "formats"
        if names & set(COMMON_NAMES) or path_setup or keep_import:
            found |= names
            parts.append(ast.get_source_segment(source, node))
    missing = set(COMMON_NAMES) - found
    if missing:
        raise SystemExit(f"faltam nomes comuns no Model View 1: {sorted(missing)}")
    return '"""Funcoes comuns do ModelView (gerado por model_view_build.py)."""\n' + "\n\n".join(parts) + "\n"


def common_texts(source):
    """i18n.js do pacote 2: o do Model View 1 sem as chaves dos mods (as de disco sao trocadas pelo i18n2.js)."""
    return COMMON_DROP_TEXT.sub("", source)


def public_scan(root):
    """Nada dos mods nem caminhos desta maquina no pacote publico (fontes e bytecode)."""
    for f in root.rglob("*"):
        if f.is_file():
            hit = PRIVATE.search(f.read_bytes()) or PRIVATE.search(f.name.encode("utf-8"))
            if hit:
                raise SystemExit(f"texto que nao pode ser publicado em {f.relative_to(root)}: {hit.group()!r}")


def copy_python(dest):
    dest.mkdir(parents=True)
    for name in PY_FILES:
        shutil.copy2(PY_SRC / name, dest / name)
    (dest / "DLLs").mkdir()
    for name in DLL_KEEP:
        if (PY_SRC / "DLLs" / name).is_file():
            shutil.copy2(PY_SRC / "DLLs" / name, dest / "DLLs" / name)
    shutil.copytree(PY_SRC / "Lib", dest / "Lib", ignore=shutil.ignore_patterns(*LIB_DROP, "*.pyc"))


def build(zip_it=True, tool=1, out=None):
    tools, spec = HERE, TOOLS[tool]
    name = spec["name"]
    out = Path(out or OUT).resolve()
    root = out / name
    if (root / "dados").exists():
        raise SystemExit(f"{root} ja foi usada (tem dados/ com a biblioteca do usuario): use --out com outra pasta")
    if root.exists():
        shutil.rmtree(root)
    out.mkdir(parents=True, exist_ok=True)
    copy_python(root / "python")
    prog = root / "programa"
    for rel in spec["program"]:
        dst = prog / "tools" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tools / rel, dst)
    for folder, names in spec["web"].items():
        for file in names:
            dst = prog / "tools" / folder / "web" / file
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tools / folder / "web" / file, dst)
    if tool == 2:
        one, dst = tools / "model_view", prog / "tools" / "model_view"
        (dst / "model_view.py").write_text(common_module((one / "model_view.py").read_text(encoding="utf-8")),
                                           encoding="utf-8", newline="\n")
        (dst / "web" / "i18n.js").write_text(common_texts((one / "web" / "i18n.js").read_text(encoding="utf-8")),
                                             encoding="utf-8", newline="\n")
    clips, clips_to = spec["clips"]
    (prog / clips_to).mkdir(parents=True)
    for f in sorted((PROJECT / "local" / clips / "clips").glob("PL*.json")):
        shutil.copy2(f, prog / clips_to / f.name)
    (prog / spec["mark"]).write_text(json.dumps({"name": name}) + "\n", encoding="utf-8")
    (root / f"{name}.bat").write_bytes(spec["bat"].encode("ascii"))
    (root / "LEIA-ME.txt").write_text(spec["readme"][0], encoding="utf-8-sig", newline="\r\n")
    (root / "README.txt").write_text(spec["readme"][1], encoding="utf-8-sig", newline="\r\n")
    # bytecode (verificado pelo hash do fonte, entao o zip pode mudar a data dos arquivos)
    subprocess.run([str(root / "python" / "python.exe"), "-E", "-B", "-m", "compileall", "-q", "--invalidation-mode",
                    "checked-hash", "-s", str(root), str(root / "python" / "Lib"), str(prog)], check=True)
    scan(root)
    if tool == 2:
        public_scan(root)
    out_zip = None
    if zip_it:
        out_zip = out / f"{spec['zip']}-{datetime.date.today():%Y%m%d}.zip"
        out_zip.unlink(missing_ok=True)
        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(root.rglob("*")):
                if f.is_file():
                    z.write(f, Path(name) / f.relative_to(root))
    return root, out_zip


def scan(root):
    """Nada do jogo no pacote: sem assinatura PS-X EXE e sem arquivo grande fora do Python."""
    for f in root.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(root)
        if rel.parts[0] != "python" and f.stat().st_size > (1 << 20):
            raise SystemExit(f"arquivo grande fora do Python: {rel}")
        if b"PS-X EXE" in f.read_bytes() and f.suffix not in (".py", ".pyc"):
            raise SystemExit(f"assinatura PS-X EXE em {rel}")
        if f.suffix in (".bin", ".cue", ".exe", ".pac", ".iso") and rel.parts[0] != "python":
            raise SystemExit(f"arquivo do jogo no pacote: {rel}")


def size_of(path):
    return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--tool", type=int, choices=sorted(TOOLS), default=1, help="1 = ModelView Ex Plus; 2 = ModelView Ex2 Plus")
    ap.add_argument("--out", help="pasta de saida (padrao: PlusAlphaProject/model_view_build)")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root, out_zip = build(not args.no_zip, args.tool, args.out)
    print(f"pasta: {root} ({size_of(root) / 1e6:.1f} MB)")
    if out_zip:
        print(f"zip: {out_zip} ({out_zip.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
