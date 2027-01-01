Ex Plus Alpha - Linux x86_64

ENGLISH

PLEASE READ: this version has NOT been tested on a real Linux computer. It was tested only in a virtual machine
(Ubuntu 24.04 on WSL, inside Windows), where it ran without problems. On real hardware you may find problems with the
video card, sound, controllers, full screen or online play. If you do, please report it and it will be looked into:
https://github.com/guimaraf/plusalpha-recomp/issues

What you need
- A 64-bit Intel or AMD PC with a recent Linux: glibc 2.38 or newer.
  Should work on: Ubuntu 24.04, Linux Mint 22, Debian 13, Fedora 39, or an up-to-date Arch.
  To check yours, run: ldd --version
- A desktop session (X11 or Wayland). OpenGL is optional: the Software renderer also works.
- Your own disc image of Street Fighter EX Plus Alpha (USA, SLUS-00548), as .cue with its .bin.
- Your own SCPH1001.BIN BIOS.
- Optional: your own Street Fighter EX2 Plus disc image (USA, SLUS-01105), for some extra characters.
The disc images and the BIOS are not included.

How to run
1. Allow the file to run: right click > Properties > Permissions, or
   chmod +x exPlusAlpha*.AppImage
2. Open it. The first time, the launcher asks for your BIOS and disc images and copies them to the
   game folder. You are not asked again. The installed discs need about 1 GB.
3. If it does not open and mentions FUSE, start it like this:
   ./exPlusAlpha*.AppImage --appimage-extract-and-run
4. If the terminal says a library is missing, install it from your distribution. A regular desktop
   should already have them. On Debian and Ubuntu, libgpg-error.so.0 is in the package libgpg-error0.

Good to know
- Everything is in ~/.local/share/ex-plus-alpha: settings in config, memory cards and save states in saves.
  Copy that folder to back them up. A new AppImage keeps using it.
- To use another folder, set EXPLUSALPHA_HOME to the full path of an empty folder.
- The play time counter needs a system keyring (GNOME Keyring or KWallet). Without one the game works,
  but the time is not counted.
- Installing zenity or kdialog gives you your system's file window. Without them the launcher uses its own.

If something goes wrong
Start the game from a terminal and send the ex-plus-alpha.log file it creates, plus your distribution, video card and controller:
   ./exPlusAlpha*.AppImage 2>&1 | tee ex-plus-alpha.log


PORTUGUES

LEIA ANTES: esta versao NAO foi testada num computador com Linux de verdade. Ela foi testada so em maquina virtual
(Ubuntu 24.04 no WSL, dentro do Windows), onde rodou sem problemas. Num computador real pode haver problemas com placa
de video, som, controle, tela cheia ou online. Se acontecer, avise, que o problema sera verificado:
https://github.com/guimaraf/plusalpha-recomp/issues

O que precisa ter
- Um PC Intel ou AMD de 64 bits com um Linux recente: glibc 2.38 ou mais nova.
  Deve funcionar em: Ubuntu 24.04, Linux Mint 22, Debian 13, Fedora 39 ou um Arch atualizado.
  Para conferir o seu, rode: ldd --version
- Uma area de trabalho (X11 ou Wayland). OpenGL e opcional: o modo Software tambem funciona.
- A sua propria imagem de disco do Street Fighter EX Plus Alpha (USA, SLUS-00548), em .cue com o .bin.
- A sua propria BIOS SCPH1001.BIN.
- Opcional: a sua imagem do Street Fighter EX2 Plus (USA, SLUS-01105), para alguns personagens extras.
Os discos e a BIOS nao vem junto.

Como abrir
1. Permita a execucao: botao direito > Propriedades > Permissoes, ou
   chmod +x exPlusAlpha*.AppImage
2. Abra o arquivo. Na primeira vez, o launcher pede a BIOS e as imagens dos discos e copia tudo para a
   pasta do jogo. Ele nao pede de novo. Os discos instalados ocupam cerca de 1 GB.
3. Se nao abrir e aparecer algo sobre FUSE, abra assim:
   ./exPlusAlpha*.AppImage --appimage-extract-and-run
4. Se o terminal disser que falta uma biblioteca, instale pela sua distribuicao. Uma area de trabalho comum
   ja deve trazer todas. No Debian e no Ubuntu, a libgpg-error.so.0 esta no pacote libgpg-error0.

Bom saber
- Tudo fica em ~/.local/share/ex-plus-alpha: configuracoes em config, memory cards e savestates em saves.
  Copie essa pasta para fazer backup. Um AppImage novo continua usando a mesma pasta.
- Para usar outra pasta, defina EXPLUSALPHA_HOME com o caminho completo de uma pasta vazia.
- O contador de tempo de jogo precisa de um chaveiro do sistema (GNOME Keyring ou KWallet). Sem ele o jogo
  funciona, mas o tempo nao e contado.
- Com o zenity ou o kdialog instalado, a janela de escolher arquivo e a do seu sistema. Sem eles, o launcher
  usa uma propria.

Se der problema
Abra pelo terminal e envie o arquivo ex-plus-alpha.log que ele cria, com a sua distribuicao, placa de video e controle:
   ./exPlusAlpha*.AppImage 2>&1 | tee ex-plus-alpha.log
