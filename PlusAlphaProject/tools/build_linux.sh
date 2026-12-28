#!/usr/bin/env bash
# Build Linux x86_64 do port, dentro da distro WSL dedicada `plusalpha-build` (docs/LINUX_BUILD.md).
#
# Le os fontes direto da pasta do projeto e reaproveita o C ja gerado no Windows (EXE e overlays de
# uma build aprovada; BIOS de psxrecomp/generated): nada e gerado aqui, e o disco do jogo nao e lido. Os objetos ficam no disco da distro
# (gravar milhares de arquivos em /mnt e lento); so o resultado vai para build-linux/ na raiz do projeto.
#
#   wsl -d plusalpha-build -u root -- bash <projeto>/PlusAlphaProject/tools/build_linux.sh [opcoes]
#
#   --from DIR        build do Windows com generated/ e static-overlays/ (padrao: build-auto-* mais recente)
#   --release         sem ferramentas de diagnostico, como a versao publica (padrao: com a porta de debug)
#   --configure-only  so configura
#   --jobs N          compilacoes simultaneas (padrao 8)
set -Eeuo pipefail

PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
REPO="$(cd "$PROJECT/.." && pwd -P)"
FRAMEWORK="$REPO/psxrecomp"
FROM="" RELEASE=0 CONFIGURE_ONLY=0 JOBS=8
while (($#)); do
    case "$1" in
        --from) FROM="${2:?}"; shift 2 ;;
        --release) RELEASE=1; shift ;;
        --configure-only) CONFIGURE_ONLY=1; shift ;;
        --jobs) JOBS="${2:?}"; shift 2 ;;
        *) echo "Opcao desconhecida: $1" >&2; exit 2 ;;
    esac
done
[[ "$(uname -s)-$(uname -m)" == Linux-x86_64 ]] || { echo 'Rode no Linux x86_64 (WSL).' >&2; exit 1; }
if [[ -z "$FROM" ]]; then
    while IFS= read -r dir; do      # so serve a que tem os dois conjuntos de fontes gerados
        if [[ -f "$dir/generated/SLUS_005.48_dispatch.c" && -f "$dir/static-overlays/AOT_STATIC_AUDIT.json" ]]; then
            FROM="$dir"; break
        fi
    done < <(ls -dt "$PROJECT"/build-auto-*/ 2>/dev/null || true)
fi
FROM="$(cd "${FROM:?Nenhuma build-auto-* com generated/ e static-overlays/; informe --from}" && pwd -P)"
for f in generated/SLUS_005.48_dispatch.c static-overlays/AOT_STATIC_AUDIT.json; do
    [[ -f "$FROM/$f" ]] || { echo "Falta $FROM/$f" >&2; exit 1; }
done

if ((RELEASE)); then KIND=release TOOLS=OFF; else KIND=diag TOOLS=ON; fi
BUILD="${PLUSALPHA_LINUX_BUILD_ROOT:-$HOME/plusalpha}/$KIND"
OUT="$REPO/build-linux/$KIND"
mkdir -p "$BUILD"
echo "Fontes gerados: $FROM"
echo "Build: $BUILD (diagnostico $TOOLS)"

# LEGACY liga na libGL.so.1, que toda area de trabalho tem. O padrao (GLVND) liga na libOpenGL.so.0, que falta em
# instalacoes comuns do Debian e do Ubuntu, e o jogo nem abre.
cmake -S "$PROJECT" -B "$BUILD" -G Ninja \
    -DOpenGL_GL_PREFERENCE=LEGACY \
    -DCMAKE_BUILD_TYPE=Release -DPSX_DEBUG_TOOLS=$TOOLS -DPSX_SETUP_WIZARD=OFF \
    -DBUILD_DECOUPLED_LAUNCHER=OFF -DPSX_NETPLAY=ON -DPSX_RECOMP_UI=ON -DRNET_ENABLE_ICE=ON \
    -DPSX_SDL_BACKEND=SDL3 -DPSX_GAME_VERSION="$(tr -d '[:space:]' <"$PROJECT/VERSION")" \
    -DPSX_GENERATED_DIR="$FROM/generated" -DPSX_STATIC_OVERLAY_DIR="$FROM/static-overlays" -DPSX_OVERLAY_SOURCE=aot \
    -DPSXRECOMP_BIOS_STEMS=SCPH1001 -DPSXRECOMP_BIOS_STEM=SCPH1001 \
    -DPSXRECOMP_BIOS_PROFILE="$FRAMEWORK/bios/SCPH1001.toml" \
    -DPSXRECOMP_SKIP_BIOS_STALE_CHECK=OFF -DPSXRECOMP_BIOS_STALE_FATAL=ON
((CONFIGURE_ONLY)) && exit 0
cmake --build "$BUILD" --target psx-runtime --parallel "$JOBS"

# So o que o jogo precisa para rodar; nada de configuracao, save, BIOS ou disco.
mkdir -p "$OUT"
for item in exPlusAlpha exPlusAlpha.execution.json game.toml sfexp.png psx_game_version.txt assets mods; do
    if [[ -e "$BUILD/$item" ]]; then cp -ru "$BUILD/$item" "$OUT/"; fi
done
echo "Pronto: $OUT/exPlusAlpha"
