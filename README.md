# Street Fighter EX Plus Alpha Recomp

[![Listed on PlayPorted](https://playported.com/badge.svg)](https://playported.com/ports/227-street-fighter-ex-plus-alpha/)
[![Verified developer on RecompStore](https://recompstore.com/assets/press/verified-dark.svg)](https://recompstore.com/dev/guimaraf)

**[Download v0.5.0 for Windows x64 or Linux x86_64](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.5.0)** — requires your own SCPH1001.BIN BIOS and supported game disc.

Independent static/hybrid port of **Street Fighter EX Plus Alpha** for PlayStation, dedicated exclusively to the North American edition `SLUS-00548`.

The repository contains only source code, configuration, and discovery data necessary to generate the port. It does not contain BIOS, game images, extracted executables, saves, or code generated from these files.

## Version 0.5.0

- **Hayate** joins offline Versus, brought from Street Fighter EX2 Plus with his own model, sword, moves and voice. Hold **Select** on Hokuto.
- **Blanka** also arrives from EX2 Plus, with his Electricity, rolling attacks and supers. Hold **Select** on C. Jack.
- **Kairi X2**, the white-haired Kairi of EX2 Plus, joins as a separate fighter, with his own moves, teleport and voice. Hold **Select** on Kairi.
- The Versus select screen now shows the **portrait and name** of the added fighters while you hold **Select**.
- The pause menu's **Command List** now shows the moves of the added fighters: Sagat, Evil Sakura, Hayate, Blanka and Kairi X2.
- **Sagat's victory sounds** are fixed, and his Tiger Shot and Tiger Cannon have their launch sound.
- Sagat's **high Tiger Shot** no longer flies over Sakura's Hadouken, and **Evil Sakura** growls while she charges her Shakunetsu Hadouken.
- **Evil Sakura** can now combo standing light punch into standing light kick, then Shouoken, and go from a medium or heavy Shouoken into Haru-Ichiban with 214 + K.
- Sagat's **Tiger Storm** (level 3 super) now lifts the opponent with the ball before the final throw, as in EX2 Plus.
- **Sagat's damage** now matches EX2 Plus; he was too strong before.
- New **Character Patches** in the launcher's **Mods** tab: optional new moves for **Ryu**, **Guile**, **C. Jack**, **Chun-Li** and **Pullum** in offline Versus, such as Ryu's Shin Shoryuken and C. Jack's Home Run King. Each fighter has its own switch.

Sagat, Hayate, Blanka, Kairi X2 and the new moves need your own EX2 Plus (USA) disc image. The new content is off by default; turn on **Extra Characters** and **Character Patches** in the launcher's **Mods** tab. See the [version 0.5.0 release notes](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.5.0).

## Version 0.4.0

- **Sagat** joins offline Versus, brought from Street Fighter EX2 Plus with his own model, moves and voice. He needs your own EX2 Plus (USA) disc image.
- **Evil Sakura**, a darker Sakura with a purple Hadouken, Akuma's teleport and the Shakunetsu Hadouken.
- **C. Jack Skin 3: Seu Madruga**, a new skin for his third costume.
- **Random Stages** for offline Versus.
- The optional PGXP Precision mod no longer opens thin cracks in the fighters' models.
- OBS Display Capture now works in borderless fullscreen, and fullscreen can use the game's 59.94 Hz refresh rate.

The new content is off by default. Turn it on in the launcher's **Mods** tab or in the game's settings in RecompLauncher. To pick a new fighter, hold **Select** on Ryu (Sagat) or Sakura (Evil Sakura) in offline Versus and confirm. Online matches always use the original game. See the [version 0.4.0 release notes](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.4.0).

## ModelView Ex Plus

**ModelView Ex Plus** is a portable 3D viewer for the fighters of **Street Fighter EX Plus Alpha**, including **Sagat**, **Evil Sakura**, **Hayate**, **Blanka** and **Kairi X2**. It is a separate companion tool: the game does not need it.

- View 31 fighters in their three costumes, in solid or wireframe mode.
- Play their animations and named moves, with speed and frame-by-frame controls.
- Edit color palettes, compare them with the original and save them as presets.
- Preview your own textures on the model and save images with a transparent background.
- Use the interface in English or Brazilian Portuguese.

**How to use:**

1. Download [`ModelView-Ex-Plus-20261231.zip`](https://github.com/guimaraf/plusalpha-recomp/releases/download/v0.5.0/ModelView-Ex-Plus-20261231.zip) and extract it to a writable folder.
2. Run `ModelView Ex Plus.bat`.
3. Select your own Street Fighter EX Plus Alpha (USA) disc image (`.cue` or `.bin`). The Street Fighter EX2 Plus (USA) disc is optional and only needed for Sagat, Hayate, Blanka and Kairi X2.

It requires Windows 10 or 11 with Microsoft Edge or Google Chrome. Nothing is installed, and no game files are included.

## ModelView Ex2 Plus

[![ModelView Ex2 Plus showing Ryu performing a Hadou-Ken, with the fighter list, palettes and texture](docs/images/modelview-ex2-plus.png)](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.2.53)

**ModelView Ex2 Plus** is a portable 3D viewer for the fighters of **Street Fighter EX2 Plus**. It is a separate companion tool: it does not need this port, and it does not change the game.

- View 30 fighter entries (including alternate versions) in their different costumes, in solid or wireframe mode.
- Play their animations, including named moves such as specials and supers, with speed and frame-by-frame controls.
- Edit color palettes, compare them with the original and save them as presets.
- Export textures as PNG and import your own to preview them on the model.
- Save images with a transparent background at 1×, 2× or 4× size.
- Use the interface in English or Brazilian Portuguese.

**How to use:**

1. Download [`ModelView-Ex2-Plus-20261231.zip`](https://github.com/guimaraf/plusalpha-recomp/releases/download/v0.5.0/ModelView-Ex2-Plus-20261231.zip) and extract it to a writable folder.
2. Run `ModelView Ex2 Plus.bat`.
3. Select your own Street Fighter EX2 Plus (USA) disc image (`.cue` or `.bin`). It is only needed for the first import.

It requires Windows 10 or 11 with Microsoft Edge or Google Chrome. Nothing is installed, and no game files are included.

## Version 0.2.53

Version 0.2.53 adds a RecompLauncher SDK profile for disc selection, display settings, and default save backups. It repackages the tested 0.2.51 Windows x64 executable, whose internal version remains 0.2.51; no game code was rebuilt. Easy Setup and gameplay through RecompLauncher have not yet been tested.

## Version 0.2.52

Version 0.2.52 republishes the tested 0.2.51 Windows x64 build under an `exPlusAlpha-` filename compatible with the RecompLauncher catalog. The executable and its internal version remain 0.2.51; no game code was rebuilt for this release.

## Version 0.2.51

This Windows x64 release removes the generic HD Texture Packs option from the launcher. Its ZIP filename identifies Windows and x64 for compatible release launchers.

## Version 0.2.5

Version 0.2.5 removes the OpenBIOS selection from the launcher when the project requires its retail BIOS. Select your own **SCPH1001.BIN** in the launcher. See the [version 0.2.5 release notes](PlusAlphaProject/.archive/RELEASE_NOTES_v0.2.5.md).

## Current features

- **Offline gameplay and online Versus:** a dedicated launcher for the USA edition `SLUS-00548`, with online lobby support and rollback synchronization.
- **Player names on the HUD:** online display names appear on the appropriate player side; offline player names can also be configured.
- **Optional player bars:** show or hide the nameplates and score boxes using the launcher option. They appear only during Versus gameplay, staying hidden in other modes and selection screens.
- **Compact nameplates:** up to eight display characters per name, with separate yellow win counters beside the bars.
- **Cumulative match scoreboard:** each completed match adds one point to its winner. If P1 wins and then P2 wins, the score becomes **1–1**. Rematches and character changes preserve the totals.
- **Session score resets:** returning to mode selection, starting a new session, successfully loading a manual save state, or disconnecting clears the counters. The scoreboard state participates in rollback snapshots to prevent duplicate awards during resimulation.
- **Software and OpenGL rendering**, with an SDL3-based Windows release.
- **Enhancement and presentation resources:** the source configuration includes 8 MB RAM, CD speed, fast loading, PGXP, and bezel options. The previous 0.2.5 package also includes HD Texture Packs; version 0.2.51 excludes it. Included options are not necessarily enabled by default.
- **Pinned framework and UI submodules** to record the source revisions used by the port.

The maintainer has tested offline gameplay and online matches, including online names, counters, Versus-only HUD visibility, reset on return to mode selection, and synchronized play. This is an alpha release; testing continues across network conditions and gameplay scenarios.

## Download and play

The **[v0.5.0 release](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.5.0)** provides a portable Windows x64 package and a Linux x86_64 AppImage.

### Windows (x64)

1. Download and extract `exPlusAlpha-v0.5.0-Windows-x64.zip` into a writable folder.
2. Run `exPlusAlpha.exe` and select your own supported USA disc image and **SCPH1001.BIN** BIOS in the launcher.
3. For online play, both players should use the same release and matching supported game content.

### Linux (x86_64)

> **Not tested on a real Linux computer.** The Linux version was tested only in a virtual machine (WSL, inside Windows), where it ran without problems. On real hardware you may find problems with the video card, sound, controllers, full screen or online play. If you do, please [report them](https://github.com/guimaraf/plusalpha-recomp/issues) with your distribution, video card and controller.

1. Download `exPlusAlpha-v0.5.0-Linux-x86_64.AppImage`. It needs glibc 2.38 or newer, such as Ubuntu 24.04, Linux Mint 22, Debian 13 or Fedora 39.
2. Allow it to run: `chmod +x exPlusAlpha-v0.5.0-Linux-x86_64.AppImage`.
3. Open it and select your own disc image and BIOS in the launcher. If it mentions FUSE, start it with `--appimage-extract-and-run`.

Settings, memory cards and save states are kept in `~/.local/share/ex-plus-alpha`. More help is in [`README-LINUX.txt`](PlusAlphaProject/packaging/linux/README-LINUX.txt).

### Package contents

The Windows package includes the runtime/launcher, required non-system DLLs, UI assets and fonts, bundled mod resources, license notices, and an integrity manifest. Diagnostic tools, build tools, personal settings, and saves are excluded. **Python, CMake, and MSYS2 are not required to play.** Game images and BIOS files are not included.

A SHA-256 checksum is provided beside each download. See the **[v0.5.0 release notes](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.5.0)** for the new content, the **[v0.4.0 release notes](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.4.0)** for Sagat and Evil Sakura, the **[v0.2.53 release notes](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.2.53)** for the RecompLauncher integration, the **[v0.2.52 release notes](https://github.com/guimaraf/plusalpha-recomp/releases/tag/v0.2.52)** for the repackaging details, the **[v0.2.51 release notes](PlusAlphaProject/.archive/RELEASE_NOTES_v0.2.51.md)** for the latest game package change, the **[v0.2.5 notes](PlusAlphaProject/.archive/RELEASE_NOTES_v0.2.5.md)** for the BIOS selection change, and the **[v0.2.4-alpha notes](PlusAlphaProject/.archive/RELEASE_NOTES_v0.2.4-alpha.md)** for earlier scoreboard details.

The project is also [listed on PlayPorted](https://playported.com/ports/227-street-fighter-ex-plus-alpha/).

## Structure

- `PlusAlphaProject/`: configuration, seeds, and game-specific tools;
- `psxrecomp/`: framework, runtime, and networking dependencies imported as submodules;
- `recomp-ui/`: launcher and in-game interface imported as a submodule;
- `PlusAlphaProject/disc-a/`: reserved folder for the user's image;
- `PlusAlphaProject/local/`: locally extracted executable;
- `PlusAlphaProject/generated-online/`: locally generated C code for the current online build;
- `PlusAlphaProject/dist/`: locally packaged releases (not source files).

## Cloning

Clone including all submodules:

```bash
git clone --recurse-submodules https://github.com/guimaraf/plusalpha-recomp.git
cd plusalpha-recomp
```

If the repository was already cloned without recursion:

```bash
git submodule update --init --recursive
```

Local setup instructions are in [`PlusAlphaProject/BUILD_LOCAL.md`](PlusAlphaProject/BUILD_LOCAL.md). For the current online/SDL3 build workflow, see [`PlusAlphaProject/ONLINE.md`](PlusAlphaProject/ONLINE.md) and `PlusAlphaProject/tools/build_online.ps1`. To build and package a fresh release locally, follow [`PlusAlphaProject/RELEASE.md`](PlusAlphaProject/RELEASE.md). Older S1-309 scripts belong to the previous workflow.

## Protected Files

You must provide your own SCPH-1001 BIOS and your own image of the USA edition `SLUS-00548`. Accepted hashes are documented in [`PlusAlphaProject/BIOS.md`](PlusAlphaProject/BIOS.md) and [`PlusAlphaProject/DISC.md`](PlusAlphaProject/DISC.md).

Do not open issues asking for BIOS, ROM, BIN/CUE, ISO, or extracted executables.

## Framework and Attributions

The framework is located at [`guimaraf/psxrecomp-plusalpha`](https://github.com/guimaraf/psxrecomp-plusalpha) and maintains its PolyForm Noncommercial 1.0.0 license and third-party attributions in the submodule itself.
