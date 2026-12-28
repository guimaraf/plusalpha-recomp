# Build Linux (x86_64)

A build roda numa distro WSL só dela, a `plusalpha-build` (Ubuntu 24.04). O disco virtual fica em `build-linux/wsl/`, na raiz do
projeto e fora do Git. As ferramentas ficam nesse disco: nada é instalado no Ubuntu pessoal nem no Windows.

> **Estado (2026-12-28):** compila e roda numa tela virtual (Xvfb) dentro do WSL. Falta testar num Linux de verdade: placa de vídeo, som,
> controle, saves, tempo de jogo e online. Ainda não há empacotamento para distribuir.

## Compilar

Pré-requisito: uma build do Windows aprovada (`build-auto-*`) com as pastas `generated/` e `static-overlays/`, que são as feitas com
`--reuse-build` ou `--seeds`. O script usa a mais recente que tenha as duas. O C da BIOS vem de `psxrecomp/generated/`. No Linux nada é
gerado. A primeira configuração baixa o SDL3 e por isso precisa de internet.

```powershell
wsl -d plusalpha-build -u root -- bash /mnt/f/GitRevised/alphaplus/plusalpha-recomp/PlusAlphaProject/tools/build_linux.sh
```

| Opção | Efeito |
|---|---|
| `--release` | Sem ferramentas de diagnóstico, como a versão pública |
| `--from DIR` | Usa os fontes gerados de outra build |
| `--configure-only` | Só configura |
| `--jobs N` | Compilações simultâneas (padrão 8) |

O resultado sai em `build-linux/diag/` ou `build-linux/release/`. Os objetos ficam em `/root/plusalpha/`, dentro da distro.

## Recriar a distro

```powershell
wsl --install Ubuntu-24.04 --name plusalpha-build --location <projeto>\build-linux\wsl --no-launch
```

Depois, como root dentro dela:

```sh
apt-get update && apt-get install -y --no-install-recommends build-essential cmake ninja-build pkg-config python3 git ca-certificates \
  libsodium-dev libsecret-1-dev libfreetype-dev libharfbuzz-dev zlib1g-dev libgl1-mesa-dev libegl1-mesa-dev libgles2-mesa-dev \
  libdrm-dev libgbm-dev libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxfixes-dev libxi-dev libxss-dev libxtst-dev \
  libxkbcommon-dev libwayland-dev wayland-protocols libdecor-0-dev libasound2-dev libpulse-dev libpipewire-0.3-dev libudev-dev \
  libdbus-1-dev libibus-1.0-dev libusb-1.0-0-dev libvulkan-dev glslc xvfb
```

## Apagar

O comando abaixo apaga a distro, as ferramentas e o disco virtual dela. Os jogos prontos em `build-linux/diag` e `build-linux/release`
ficam; se não quiser mais, apague essas pastas à mão.

```powershell
wsl --unregister plusalpha-build
```

## Limites conhecidos

- O executável depende das bibliotecas do sistema e exige glibc 2.38 ou mais nova (o Ubuntu 24.04 tem a 2.39). Um AppImage leva as bibliotecas, mas
  não a glibc.
- O tempo de jogo usa o Secret Service (GNOME Keyring, KWallet). Sem ele, o jogo funciona, mas não conta o tempo.
