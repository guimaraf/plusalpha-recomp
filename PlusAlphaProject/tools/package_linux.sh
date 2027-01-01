#!/usr/bin/env bash
# Monta o AppImage da build Linux de release, dentro da distro `plusalpha-build` (docs/LINUX_BUILD.md).
# So empacota: nao compila, nao publica e nao le disco, BIOS ou saves.
#
#   wsl -d plusalpha-build -u root -- bash <projeto>/PlusAlphaProject/tools/package_linux.sh [--label teste1]
#
# Usa a build de release da distro (tools/build_linux.sh --release), e nao build-linux/release: quem jogar direto
# daquela pasta deixa saves e configuracoes nela. Saida: build-linux/pacote/<nome>/, sempre uma pasta nova.
set -Eeuo pipefail
# Sem as pastas do Windows que o WSL acrescenta ao PATH: o linuxdeploy percorre todas e aborta nas que nao pode ler.
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
REPO="$(cd "$PROJECT/.." && pwd -P)"
FRAMEWORK="$REPO/psxrecomp"
PACKAGING="$PROJECT/packaging/linux"
LABEL=""
while (($#)); do
    case "$1" in
        --label) LABEL="${2:?}"; shift 2 ;;
        *) echo "Opcao desconhecida: $1" >&2; exit 2 ;;
    esac
done
[[ -z "$LABEL" || "$LABEL" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo 'Rotulo: so letras, numeros, ponto, _ e -.' >&2; exit 2; }

BUILD="${PLUSALPHA_LINUX_BUILD_ROOT:-$HOME/plusalpha}/release"
[[ -x "$BUILD/exPlusAlpha" ]] || { echo 'Falta a build: rode antes tools/build_linux.sh --release.' >&2; exit 1; }
for setting in CMAKE_BUILD_TYPE:STRING=Release PSX_DEBUG_TOOLS:BOOL=OFF PSX_SETUP_WIZARD:BOOL=OFF \
               PSX_NETPLAY:BOOL=ON PSX_RECOMP_UI:BOOL=ON RNET_ENABLE_ICE:BOOL=ON PSX_OVERLAY_SOURCE:STRING=aot; do
    grep -qx "$setting" "$BUILD/CMakeCache.txt" || { echo "Build de release esperada: $setting" >&2; exit 1; }
done

VERSION="$(tr -d '[:space:]' <"$PROJECT/VERSION")"
NAME="exPlusAlpha-v$VERSION-Linux-x86_64${LABEL:+-$LABEL}"
OUT="$REPO/build-linux/pacote/$NAME"
[[ ! -e "$OUT" ]] || { echo "Pacote existente preservado: $OUT. Use outro --label." >&2; exit 1; }

# Fora de /tmp: o systemd limpa /tmp quando o WSL liga a distro, o que pode acontecer com este script ja rodando.
STAGE="$(mktemp -d "$(dirname "$BUILD")/pacote.XXXXXXXX")"
PAYLOAD="$STAGE/payload"
mkdir -p "$PAYLOAD/mods"
for item in exPlusAlpha exPlusAlpha.execution.json game.toml assets; do
    cp -r "$BUILD/$item" "$PAYLOAD/"
done
cp -r "$BUILD/mods/bundled" "$PAYLOAD/mods/"        # so o catalogo do jogo, nunca mods instalados
cp "$PACKAGING/README-LINUX.txt" "$PAYLOAD/"
diff <(ls "$PAYLOAD/mods/bundled" | sort) <(tr -d '\r' <"$BUILD/psx_mod_catalog_psx-runtime.txt" | sed '/^$/d' | sort) \
    || { echo 'Catalogo de mods difere do declarado pela build.' >&2; exit 1; }

# Avisos de terceiros, como no pacote do Windows.
python3 - "$PAYLOAD/licenses" "$FRAMEWORK" "$REPO/recomp-ui" "$BUILD/_deps" <<'PY'
import os, shutil, sys
from pathlib import Path
out = Path(sys.argv[1])
for index, root in enumerate(map(Path, sys.argv[2:])):
    for directory, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__', 'node_modules')]
        for name in names:
            path = Path(directory) / name
            if path.is_symlink() or not any(t in name.lower() for t in ('license', 'copying', 'notice', 'ofl')):
                continue
            target = out / str(index) / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
PY

# Muda quando qualquer arquivo do pacote muda: e o que faz o AppRun atualizar a pasta do jogador.
(cd "$PAYLOAD" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1) >"$STAGE/id"
mv "$STAGE/id" "$PAYLOAD/package-id.txt"

FORBIDDEN="$(find "$PAYLOAD" \( -iname '*.bin' -o -iname '*.cue' -o -iname '*.mcd' -o -iname '*.pst' -o -iname '*.save' \
    -o -iname 'settings.toml' -o -iname 'state.toml' -o -iname 'mods.toml' -o -iname 'netplay_secret' -o -iname 'bios.cfg' -o -iname 'disc.cfg' \) -print)"
[[ -z "$FORBIDDEN" ]] || { echo "Arquivo pessoal ou protegido no pacote: $FORBIDDEN" >&2; exit 1; }

SOURCE_DATE_EPOCH="$(stat -c %Y "$BUILD/exPlusAlpha")" TMPDIR="$STAGE" \
    bash "$FRAMEWORK/tools/package_appimage.sh" \
    --payload "$PAYLOAD" --exe-name exPlusAlpha --payload-name ex-plus-alpha \
    --app-run "$PACKAGING/AppRun" --desktop-file "$PACKAGING/exPlusAlpha.desktop" --icon "$PACKAGING/exPlusAlpha.png" \
    --output "$STAGE/out/$NAME.AppImage" --jobs 4

# Pelo nome, sem o caminho desta maquina: `sha256sum -c` funciona na pasta de quem baixou.
(cd "$STAGE/out" && sha256sum "$NAME.AppImage" >"$NAME.AppImage.sha256")
mkdir -p "$OUT"
cp "$STAGE/out/$NAME.AppImage" "$STAGE/out/$NAME.AppImage.sha256" "$PACKAGING/README-LINUX.txt" "$OUT/"
rm -rf -- "${STAGE:?}"      # em falha a pasta fica, para diagnostico
echo "Pacote: $OUT"
echo "glibc minima: $(objdump -T "$BUILD/exPlusAlpha" | grep -oE 'GLIBC_[0-9.]+' | sort -uV | tail -1)"
