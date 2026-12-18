#!/usr/bin/env python3
"""Monta o pacote portatil do Model View (ModelView Ex Plus) em PlusAlphaProject/model_view_build/.

  python tools/model_view_build.py             monta a pasta "ModelView Ex Plus" e o zip ModelView-Ex-Plus-<data>.zip
  python tools/model_view_build.py --no-zip    so a pasta

O pacote tem o Python enxuto (copia de tools/python na raiz do repositorio), so os modulos que o Model View importa,
a interface web e as acoes gravadas (local/model_view/clips, so numeros e nomes de golpes). Nada do jogo vai junto:
os discos sao pedidos na primeira abertura e o cache fica em dados/ do proprio usuario.
"""
import argparse
import datetime
import json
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
    "sagat_texture_edits.json", "model_view2/ex2_texture.py",
    "model_view/model_view.py", "model_view/formats.py",
    "model_view2/ex2_to_alpha.py", "model_view2/ex2_anims.py", "model_view2/ex2_formats.py",
    "model_view2/ex2_hits.py", "model_view2/formats.py",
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
       - Street Fighter EX2 Plus (USA)       - opcional, só para o Sagat.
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
       - Street Fighter EX2 Plus (USA)       - optional, only for Sagat.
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


def copy_python(dest):
    dest.mkdir(parents=True)
    for name in PY_FILES:
        shutil.copy2(PY_SRC / name, dest / name)
    (dest / "DLLs").mkdir()
    for name in DLL_KEEP:
        if (PY_SRC / "DLLs" / name).is_file():
            shutil.copy2(PY_SRC / "DLLs" / name, dest / "DLLs" / name)
    shutil.copytree(PY_SRC / "Lib", dest / "Lib", ignore=shutil.ignore_patterns(*LIB_DROP, "*.pyc"))


def build(zip_it=True):
    tools = HERE
    root = OUT / NAME
    if OUT.exists() and root.exists():
        shutil.rmtree(root)
    OUT.mkdir(exist_ok=True)
    copy_python(root / "python")
    prog = root / "programa"
    for rel in PROGRAM:
        dst = prog / "tools" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tools / rel, dst)
    for name in WEB:
        dst = prog / "tools" / "model_view" / "web" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tools / "model_view" / "web" / name, dst)
    clips = PROJECT / "local" / "model_view" / "clips"
    (prog / "clips").mkdir(parents=True)
    for f in sorted(clips.glob("PL*.json")):
        shutil.copy2(f, prog / "clips" / f.name)
    (prog / "portable.json").write_text(json.dumps({"name": NAME}) + "\n", encoding="utf-8")
    (root / f"{NAME}.bat").write_bytes(BAT.encode("ascii"))
    (root / "LEIA-ME.txt").write_text(README_PT, encoding="utf-8-sig", newline="\r\n")
    (root / "README.txt").write_text(README_EN, encoding="utf-8-sig", newline="\r\n")
    # bytecode (verificado pelo hash do fonte, entao o zip pode mudar a data dos arquivos)
    subprocess.run([str(root / "python" / "python.exe"), "-E", "-m", "compileall", "-q", "--invalidation-mode",
                    "checked-hash", str(root / "python" / "Lib"), str(prog)], check=True)
    scan(root)
    out_zip = None
    if zip_it:
        out_zip = OUT / f"{ZIP_PREFIX}-{datetime.date.today():%Y%m%d}.zip"
        out_zip.unlink(missing_ok=True)
        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(root.rglob("*")):
                if f.is_file():
                    z.write(f, Path(NAME) / f.relative_to(root))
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
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root, out_zip = build(not args.no_zip)
    print(f"pasta: {root} ({size_of(root) / 1e6:.1f} MB)")
    if out_zip:
        print(f"zip: {out_zip} ({out_zip.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
