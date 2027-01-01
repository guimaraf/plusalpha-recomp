# Build Linux (x86_64)

Roteiro das versões Linux: compilar, empacotar em AppImage, testar e o que o jogador precisa ter.

Tudo roda numa distro WSL só do projeto, a `plusalpha-build` (Ubuntu 24.04). O disco virtual fica em `build-linux/wsl/`, na raiz do
projeto e fora do Git. As ferramentas ficam nesse disco: nada é instalado no Ubuntu pessoal nem no Windows.

> **Estado (2026-12-31):** o AppImage entrou na release 0.5.0, com o aviso de que só foi testado em máquina virtual (WSL). Ele abre o
> launcher e o jogo, em Software e OpenGL, no Ubuntu 24.04 e num Debian 13 só com as bibliotecas de vídeo, e com o EX2 e os mods ligados.
> Falta testar num Linux de verdade: placa de vídeo, som, controle, tela cheia, tempo de jogo e online.

## Nova versão em 4 passos

`<proj>` é a pasta do projeto vista pelo WSL: `/mnt/f/GitRevised/alphaplus/plusalpha-recomp`.

1. **Windows primeiro.** Tenha uma `build-auto-*` aprovada com `generated/` e `static-overlays/` (as feitas com `--reuse-build` ou `--seeds`).
   O C do jogo vem dela, e o da BIOS vem de `psxrecomp/generated/`. No Linux nada é gerado.
2. **Compile a release:**

   ```powershell
   wsl -d plusalpha-build -u root -- bash <proj>/PlusAlphaProject/tools/build_linux.sh --release --jobs 12
   ```

3. **Monte o AppImage:**

   ```powershell
   wsl -d plusalpha-build -u root -- bash <proj>/PlusAlphaProject/tools/package_linux.sh --label teste1
   ```

   Sai em `build-linux/pacote/exPlusAlpha-v<versão>-Linux-x86_64-teste1/`, com o AppImage, o `.sha256` e o `README-LINUX.txt` para o
   jogador. Sem `--label`, o nome fica sem sufixo, para a versão pública. Um pacote existente nunca é substituído.
4. **Teste** com a lista do fim deste guia. Publicar é um passo à parte, só com aprovação do usuário.

> **Antes de mandar a alguém:** o pacote leva todos os mods da última build de release da distro, inclusive personagens e patches ainda não anunciados.

### Opções do `build_linux.sh`

| Opção | Efeito |
|---|---|
| (nenhuma) | Build de diagnóstico, com a porta de debug: `build-linux/diag/` |
| `--release` | Sem ferramentas de diagnóstico: `build-linux/release/` |
| `--from DIR` | Usa os fontes gerados de outra build |
| `--configure-only` | Só configura |
| `--jobs N` | Compilações simultâneas (padrão 8) |

Os objetos ficam em `/root/plusalpha/`, dentro da distro, e a build seguinte só recompila o que mudou. A primeira configuração baixa o SDL3 e
o primeiro pacote baixa as ferramentas de AppImage; as duas etapas precisam de internet.

## O que o jogador precisa ter

| Item | Requisito |
|---|---|
| Processador | Intel ou AMD de 64 bits (x86_64) |
| Sistema | glibc 2.38 ou mais nova: Ubuntu 24.04 e Debian 13 (testados); pela glibc, também Linux Mint 22, Fedora 39 e Arch atualizado |
| Área de trabalho | X11 ou Wayland. OpenGL é opcional: o renderizador Software também funciona |
| Disco | A própria imagem do jogo, USA (SLUS-00548), `.cue` com `.bin` |
| BIOS | A própria `SCPH1001.BIN` |
| Opcional | Disco do EX2 Plus, USA (SLUS-01105), para Sagat, Hayate e Blanka |
| Opcional | GNOME Keyring ou KWallet, para contar o tempo de jogo |
| Opcional | `zenity` ou `kdialog`, para a janela de arquivos do sistema |

O AppImage leva libsecret, GLib, libsodium, libgcrypt e dependências. Estas vêm do sistema, e uma área de trabalho comum já as tem: `libGL`,
`libX11`, `libfreetype`, `libharfbuzz`, `libstdc++`, `libz` e `libgpg-error`. O texto que vai para o jogador é
`packaging/linux/README-LINUX.txt`, em inglês e português; mantenha-o igual a esta tabela.

## Como o AppImage funciona

O AppImage é somente leitura, e o jogo grava tudo ao lado do programa. Por isso o `packaging/linux/AppRun` usa uma pasta do jogador:

- **Pasta:** `$XDG_DATA_HOME/ex-plus-alpha`, por padrão `~/.local/share/ex-plus-alpha`. `EXPLUSALPHA_HOME` escolhe outra, que precisa
  estar vazia ou já ser do jogo. Dentro dela: `config`, `saves`, `logs`, `bios`, `ex1`, `ex2` e `mods`
  (ver `psxrecomp/docs/PLAYER_FILES.md`).
- **Atualização:** quando o pacote muda (`package-id.txt`), o AppRun copia de novo só os arquivos do jogo. Os do jogador não são tocados.
- **Sem FUSE:** `./exPlusAlpha*.AppImage --appimage-extract-and-run`.

| Arquivo | Papel |
|---|---|
| `tools/build_linux.sh` | Compila |
| `tools/package_linux.sh` | Confere a build, junta os arquivos e as licenças e chama o empacotador do motor |
| `packaging/linux/` | Iniciador, atalho, ícone e leia-me do jogador |
| `psxrecomp/tools/package_appimage.sh` | Empacotador do motor, com as ferramentas fixadas por sha256 |

## Teste antes de entregar

- [ ] `sha256sum -c` no `.sha256` e nenhum disco, BIOS, save ou configuração dentro do pacote (o script já recusa).
- [ ] Abrir com um usuário comum, com e sem `--appimage-extract-and-run`.
- [ ] Abrir numa distro limpa, sem os pacotes de desenvolvimento. A `plusalpha-build` tem um Debian 13 em `/root/debian13` para isso (como recriar: abaixo).
      Foi assim que apareceu a falta da `libOpenGL.so.0`, que a distro de build escondia.
- [ ] Launcher: disco verificado, BIOS aceita, abas Settings e Mods.
- [ ] Mudar uma tecla e um botão do controle no launcher, clicar em PLAY e conferir no jogo; fechar, abrir e conferir de novo.
- [ ] Abrir por cima de uma versão anterior: saves e configurações continuam.
- [ ] Num Linux de verdade: placa de vídeo em OpenGL, som, controle, salvar e carregar, tela cheia, tempo de jogo.
- [ ] Online entre Windows e Linux, com uma partida inteira, antes de anunciar que funciona.

## Problemas já resolvidos

- **`libOpenGL.so.0` ausente:** o padrão do CMake liga nessa biblioteca, que falta em instalações comuns. O script usa
  `-DOpenGL_GL_PREFERENCE=LEGACY`, que liga na `libGL.so.1`.
- **linuxdeploy aborta com "Permission denied" em `/mnt/c`:** o WSL põe as pastas do Windows no PATH. O `package_linux.sh` usa um PATH só do Linux.
- **Pasta temporária some no meio:** o systemd limpa `/tmp` quando o WSL liga a distro. O empacotamento usa `/root/plusalpha/`.
- **Teclas mudadas no launcher não valiam no jogo:** o runtime procurava o `keybinds.ini` ao lado do programa, e não na pasta do jogador.
  Corrigido no `psxrecomp` (`init_keybinds` em `main.cpp`).
- **Aviso `pw.conf ... can't load config client.conf`:** inofensivo. Aparece onde há a biblioteca do PipeWire, mas não a configuração
  dele, como na distro de build. No teste pelo WSL o jogo teve som mesmo assim.
- **Pelo WSL, abertura lenta (cerca de 30 s):** só com o disco do EX2 ligado e lido de `/mnt`. Num disco Linux o jogo abre em 2 a 3 s.
- **Build de diagnóstico encerra com `starvation_watchdog`:** com o EX2 ligado, a primeira abertura pode passar de 4 s sem resposta. Teste com
  `PSX_STARVATION_TIMEOUT_US=0`. A build de release não tem essa trava.
- **Relógio do WSL anda para trás:** a máquina virtual corrige a hora várias vezes por minuto (`Time jumped backwards` no `journalctl`). Em
  31/12, uma pausa de mais de 15 s da build de diagnóstico caiu no mesmo minuto de uma correção e não se repetiu em 190 golpes. A causa
  não foi provada; se alguém relatar pausas num Linux de verdade, comece pelas esperas com `CLOCK_REALTIME` (`render_thread.c` e SDL).
- **`libgpg-error.so.0` ausente:** só em sistemas mínimos. Ela fica fora do AppImage de propósito, porque a cópia conflita com a do sistema;
  no Debian e no Ubuntu, o pacote é `libgpg-error0`.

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
  libdbus-1-dev libibus-1.0-dev libusb-1.0-0-dev libvulkan-dev glslc xvfb file patchelf
```

O Debian de teste, também como root. Ele tem só as bibliotecas que uma área de trabalho traz:

```sh
apt-get install -y --no-install-recommends debootstrap debian-archive-keyring imagemagick
debootstrap --variant=minbase --include=libgl1,libegl1,libgl1-mesa-dri,libfreetype6,libharfbuzz0b,libx11-6,libxext6,libxcursor1,libxi6,libxrandr2,libxss1,libxkbcommon0,libfontconfig1,libgpg-error0 \
  trixie /root/debian13 http://deb.debian.org/debian
```

## Apagar

O comando abaixo apaga a distro, as ferramentas, o Debian de teste e o disco virtual. O que está em `build-linux/diag`,
`build-linux/release` e `build-linux/pacote` fica; se não quiser mais, apague essas pastas à mão.

```powershell
wsl --unregister plusalpha-build
```
