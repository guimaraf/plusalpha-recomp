#!/usr/bin/env python3
"""Receita das folhas de golpes (Command List da pausa) dos lutadores extras.

A folha nao e um sprite: o jogo guarda uma lista por id de lutador (tabela 0x801B7CCC) e monta a tela na hora, com o titulo
(tabela 0x801B6AAC) e os nomes em texto e os comandos em icones comuns a todos (tabela 0x801B7D34: u, v, largura, altura).
Cada linha tem 16 bytes: tipo, ate 11 icones terminados em 0xFF e o ponteiro do nome.

Para dar a folha a um lutador novo basta acrescentar um bloco em FIGHTERS, rodar `header` e ligar o lutador em
command_list.c (cl_fighter). O passo a passo esta em docs/FOLHA_DE_GOLPES.md. O plugin e
extra_mods/extra_characters/command_list/command_list.c.

Uso:
  python command_list_recipe.py check             confere as folhas e, com o executavel, os icones
  python command_list_recipe.py show              mostra as folhas em texto
  python command_list_recipe.py header [saida.h]  gera command_list_recipe.h
"""
import argparse
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PROJECT = TOOLS_DIR.parent
HEADER = PROJECT / "extra_mods" / "extra_characters" / "command_list" / "command_list_recipe.h"
EXE = PROJECT / "local" / "SLUS_005.48"
EXE_LOAD, EXE_HEADER = 0x80101000, 0x800
LISTS, ICONS = 0x801B7CCC, 0x801B7D34

MOVE, SPECIAL, SUPER = "golpe", "especial", "super"      # faixa azul, verde e vermelha
KINDS = {SPECIAL: 0, SUPER: 1, MOVE: 2}

# palavra do comando -> (codigo do icone, largura em pixels). Direcoes no teclado numerico, olhando para a direita.
WORDS = {
    "P": (0x00, 16), "K": (0x01, 16), "L": (0x02, 16), "M": (0x03, 16), "H": (0x04, 16), "+": (0x05, 16),
    "214": (0x06, 16), "236": (0x07, 16), "421": (0x08, 16), "623": (0x09, 16), "23": (0x0B, 15),
    "4": (0x0C, 16), "6": (0x0D, 16), "8": (0x0E, 16), "2": (0x0F, 16), "(": (0x10, 16), ")": (0x11, 16),
    "or": (0x12, 32), "air": (0x13, 64), "63214": (0x14, 16), "41236": (0x15, 16), "360": (0x16, 16),
    "3": (0x1B, 16), "64": (0x1E, 16), "airthrow": (0x21, 64), "multiple": (0x22, 80),
    "press": (0x26, 40), "charge": (0x27, 48), "rapidly": (0x2A, 48), "lv3": (0x28, 64),
}
MAX_ICONS = 11                 # o desenho le no maximo 11 icones por linha
MAX_WIDTH = 216                # largura util da caixa, em pixels
MIN_ROWS = 4                   # a tela sempre desenha 4 linhas
MAX_NAME = MAX_WIDTH // 8      # fonte de 8 pixels
MAX_TITLE = MAX_WIDTH // 18    # fonte grande de 18 pixels
ROOM = 512                     # area da pilha que o plugin usa durante o desenho

# chave (CL_<CHAVE> no cabecalho) -> titulo e linhas (tipo, nome, comando), na ordem da tela. So golpes que existem no port.
FIGHTERS = {
    "sagat": ("SAGAT", [
        (MOVE, "Tiger Fake", "421 + P"),
        (SPECIAL, "Tiger Shot", "236 + P"),
        (SPECIAL, "Ground Tiger Shot", "236 + K"),
        (SPECIAL, "Tiger Blow", "623 + P"),
        (SPECIAL, "Tiger Crush", "623 + K"),
        (SUPER, "Tiger Cannon", "236 236 + P"),
        (SUPER, "Tiger Raid", "214 214 + K"),
        (SUPER, "Tiger Cyclone", "236 236 + K"),
        (SUPER, "Tiger Storm", "236 236 + P P P lv3"),
    ]),
    "esaku": ("EVIL SAKURA", [
        (MOVE, "Teleport", "623 + P P P or K K K"),
        (MOVE, "Teleport", "421 + P P P or K K K"),
        (SPECIAL, "Hado-Ken", "236 + P"),
        (SPECIAL, "Air Hado-Ken", "air 236 + P"),
        (SPECIAL, "Shakunetsu-Hado-Ken", "63214 + P"),
        (SPECIAL, "Shouou-Ken", "623 + P"),
        (SPECIAL, "Shunpu-Kyaku", "214 + K"),
        (SUPER, "Shinku-Hado-Ken", "236 236 + P"),
        (SUPER, "Midare-Sakura", "236 236 + K"),
        (SUPER, "Haru-Ichiban", "214 214 + K"),
        (SUPER, "Shungoku-Satsu", "L P L P 6 L K H P lv3"),
    ]),
    "hayate": ("HAYATE", [
        (MOVE, "Kagura-Houzan (Air Throw)", "air 6 + M P or H P"),
        (MOVE, "Enrakushishou", "6 + H P"),
        (SPECIAL, "Kamaitachi", "236 + P"),
        (SPECIAL, "Oborozuki", "236 + K ( multiple 6 + K )"),
        (SPECIAL, "Hisen-Zan", "623 + P"),
        (SPECIAL, "Shiraha-Tenjin", "421 + P"),
        (SUPER, "Resshin-Kamaitachi", "236 236 + P"),
        (SUPER, "Raizan-Sho", "236 236 + K"),
        (SUPER, "Tsumujikagero-Kyoku", "air 214 214 + P"),
        (SUPER, "Orochi-Fujin", "214 214 + P P P lv3"),
    ]),
    "blanka": ("BLANKA", [
        (MOVE, "Rock Rush", "6 + M P"),
        (MOVE, "Amazon River Run", "3 + H P"),
        (MOVE, "Surprise Forward", "K K K"),
        (MOVE, "Surprise Back", "4 + K K K"),
        (SPECIAL, "Electricity", "press P rapidly"),
        (SPECIAL, "Rolling Attack", "4 charge 6 + P"),
        (SPECIAL, "Vertical Rolling", "2 charge 8 + K"),
        (SPECIAL, "Back Step Rolling", "4 charge 6 + K"),
        (SUPER, "Ground Shave Rolling", "4 charge 6 64 + P"),
        (SUPER, "Beast Hurricane", "air 236 236 + P"),
        (SUPER, "Jungle Beat", "4 charge 6 64 + K"),
        (SUPER, "Super Electricity", "236 236 + K K K lv3"),
    ]),
    "kairi": ("KAIRI X2", [
        (MOVE, "Ryobu", "6 + M K"),
        (MOVE, "Ryujin-Kyaku", "air 2 + M K or H K"),
        (MOVE, "Forward Maku-Shihai", "623 + P P P or K K K"),
        (MOVE, "Backward Maku-Shihai", "421 + P P P or K K K"),
        (SPECIAL, "Shinki-Hatsudou", "236 + P"),
        (SPECIAL, "Maryu-Rekkou", "623 + P"),
        (SPECIAL, "Mouryo-Kasen", "214 + K ( multiple 4 + K )"),
        (SUPER, "Shinki-Hatsudou-Kai", "air 236 236 + P"),
        (SUPER, "Sairou-Kyoushu", "214 214 + P"),
        (SUPER, "Garyu-Messhu", "air 236 236 + K"),
        (SUPER, "Kyouja-Renbu", "L P L P 6 L K H P lv3"),
        (SUPER, "Shouki-Hatsudou", "236 236 + P P P lv3"),
    ]),
}


def icons(command):
    """Codigos dos icones de um comando escrito em palavras; ValueError se nao couber na tela."""
    words = command.split()
    unknown = [w for w in words if w not in WORDS]
    if unknown:
        raise ValueError(f"'{command}': palavra desconhecida {unknown} (use {' '.join(WORDS)})")
    if not 1 <= len(words) <= MAX_ICONS:
        raise ValueError(f"'{command}': {len(words)} icones; a linha aceita de 1 a {MAX_ICONS}")
    width = sum(WORDS[w][1] for w in words)
    if width > MAX_WIDTH:
        raise ValueError(f"'{command}': {width} pixels; cabem {MAX_WIDTH}")
    return bytes(WORDS[w][0] for w in words)


def _ascii(text, limit, what):
    if not text or len(text) > limit or not all(0x20 <= ord(c) < 0x7F and c not in '"\\' for c in text):
        raise ValueError(f"{what} '{text}': de 1 a {limit} caracteres ASCII, sem aspas nem barra invertida")


def guest_size(title, rows):
    """Bytes que a folha ocupa na RAM: dois ponteiros, as linhas com o fim, os nomes, o nome vazio e o titulo."""
    return 8 + 16 * (len(rows) + 1) + sum(len(n) + 1 for _, n, _ in rows) + 1 + len(title) + 1


def validate(fighters=None):
    for key, (title, rows) in (FIGHTERS if fighters is None else fighters).items():
        if not key.isidentifier() or key != key.lower():
            raise ValueError(f"chave '{key}' invalida")
        _ascii(title, MAX_TITLE, f"{key}: titulo")
        if len(rows) < MIN_ROWS:
            raise ValueError(f"{key}: {len(rows)} linhas; a tela desenha {MIN_ROWS}")
        for kind, name, command in rows:
            if kind not in KINDS:
                raise ValueError(f"{key}/{name}: tipo '{kind}' desconhecido")
            _ascii(name, MAX_NAME, f"{key}: nome")
            try:
                icons(command)
            except ValueError as e:
                raise ValueError(f"{key}/{name}: {e}") from None
        if guest_size(title, rows) > ROOM:
            raise ValueError(f"{key}: {guest_size(title, rows)} bytes; cabem {ROOM}")


def exe_at(exe, addr, fmt):
    return struct.unpack_from("<" + fmt, exe, addr - EXE_LOAD + EXE_HEADER)


def check_exe(exe):
    """As larguras de WORDS sao as da tabela de icones do jogo."""
    for word, (code, width) in WORDS.items():
        real = abs(exe_at(exe, ICONS + 8 * code, "4h")[2])
        if real != width:
            raise ValueError(f"icone '{word}' (0x{code:02X}): largura {real} no jogo, {width} aqui")


def emit_header():
    validate()
    out = ["/* Gerado por tools/command_list_recipe.py: nao editar. */",
           "/* Folhas de golpes (Command List) dos lutadores extras. Texto nosso; sem bytes do jogo. */",
           "#ifndef COMMAND_LIST_RECIPE_H", "#define COMMAND_LIST_RECIPE_H", "", "#include <stdint.h>", "",
           f"#define CL_MAX_ICONS {MAX_ICONS}", f"#define CL_ROOM_BYTES {ROOM}", f"#define CL_COUNT {len(FIGHTERS)}", "",
           "enum { " + ", ".join(f"CL_{k.upper()}" for k in FIGHTERS) + " };", "",
           "/* kind: 0 especial (verde), 1 super (vermelho), 2 golpe unico (azul); icons termina em 0xFF quando sobra lugar. */",
           "typedef struct { uint8_t kind; uint8_t icons[CL_MAX_ICONS]; const char* name; } ClRow;",
           "typedef struct { const char* title; const ClRow* rows; uint32_t count; } ClFighter;", ""]
    for key, (_, rows) in FIGHTERS.items():
        out.append(f"static const ClRow cl_{key}[] = {{")
        for kind, name, command in rows:
            body = icons(command).ljust(MAX_ICONS, b"\xff")
            out.append(f"    {{{KINDS[kind]}, {{{', '.join(f'0x{b:02X}' for b in body)}}}, \"{name}\"}}, /* {command} */")
        out += ["};", ""]
    out.append("static const ClFighter cl_fighters[CL_COUNT] = {")
    out += [f"    {{\"{title}\", cl_{key}, {len(rows)}}}," for key, (title, rows) in FIGHTERS.items()]
    out += ["};", "", "#endif", ""]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("show")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(HEADER))
    args = ap.parse_args(argv)
    try:
        validate()
        if args.cmd == "header":
            Path(args.out).write_text(emit_header(), encoding="utf-8", newline="\n")
            print(f"gerado {args.out}")
            return 0
        for key, (title, rows) in FIGHTERS.items():
            print(f"{title} (CL_{key.upper()}): {len(rows)} linhas, {guest_size(title, rows)} de {ROOM} bytes")
            if args.cmd == "show":
                for kind, name, command in rows:
                    print(f"  {kind:8} {name:{MAX_NAME}} {command}")
        if args.cmd == "check":
            if EXE.is_file():
                check_exe(EXE.read_bytes())
                print("icones conferidos com o executavel")
            else:
                print("executavel ausente: icones nao conferidos")
            if not HEADER.is_file() or HEADER.read_text(encoding="utf-8") != emit_header():
                raise ValueError("command_list_recipe.h desatualizado: rode `header`")
            print("folhas conferidas: OK")
    except ValueError as e:
        print(f"FALHA: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
