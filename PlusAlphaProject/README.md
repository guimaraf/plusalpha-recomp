# Street Fighter EX Plus Alpha Recomp

This directory contains the configuration and tools for the USA edition (`SLUS-00548`) of Street Fighter EX Plus Alpha. The current project version is recorded in `PlusAlphaProject/VERSION`.

## Playing

Run `exPlusAlpha.exe` from a build or distribution and select your own supported game disc image and **SCPH1001.BIN** BIOS in the launcher. Neither file is distributed with the project. Saves and settings are created locally.

The OpenBIOS selection has been removed from this project’s launcher.

### Optional local controls and widescreen

In the launcher's **Mods** page, open **Street Fighter EX Plus Alpha enhancements**
and enable **Local enhancements**. Each setting starts off. The built-in mod
manager saves your choices with the game. If you enable the feature from an
in-game Mods page, restart once to load it. Its individual switches can then
be applied live on hosts with the in-game Mods page.

| Setting | In local play |
| --- | --- |
| Right-stick specials and supers (Player 1) | Flick the right stick and return it to the center before the next move. Forward and back follow the opponent. All 26 fighter variants have assignments. Air moves, throws and supers retain their usual requirements. Ken uses a light Hadouken forward and a heavy Shoryuken up. The K.O. replay records the accepted moves. |
| Click right stick to pause | Press R3 to pause the picture and audio. Press R3 again to resume. This works independently of right-stick moves. |
| 16:9 arenas and menus | Extends the scenery with tiles from the original stage map and adjusts the menus for widescreen. Fighters keep their proportions and prerecorded movies keep their 4:3 framing. Turning this off restores the previous presentation setting. |

To run the enhancement tests from the repository root using synthetic inputs:

```sh
cmake -S PlusAlphaProject/enhancements/tests -B build-sfex-tests
cmake --build build-sfex-tests
ctest --test-dir build-sfex-tests --output-on-failure
```

## Building and distribution

See [RELEASE.md](RELEASE.md) for the Windows release build and packaging workflow. See the [repository README](../README.md) for project information and the latest published release.
