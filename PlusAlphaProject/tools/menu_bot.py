#!/usr/bin/env python3
"""Robo autonomo dos menus de memory card: percorre cada tela com cartoes de teste diferentes.

Cada cenario e uma sessao nova, com cartoes criados na pasta de evidencia:
  salvo      slot 1 com a copia do card AllUnlock, slot 2 formatado e vazio
  slot2      o contrario: save so no slot 2
  ausente    nenhum cartao (arquivo de 0 byte: o runtime trata o slot como vazio)
  sem_formato  os dois cartoes zerados
  cheio      os dois com os 15 blocos ocupados por outro jogo
  vazio      os dois formatados e sem save

Em Option > Memory Card, testa DATA LOAD e DATA SAVE nos dois slots, com Nao e depois Sim. A linha
AUTO SAVE existe nos textos do MC_M.OVL, mas o menu desta versao so desenha e aceita as duas primeiras.
Mesmas garantias de overlay_sweep.py: monitor 1, janela oculta, so input e savestate, saves/ intacto.

  python menu_bot.py --build-dir build-auto-f30b --out <pasta nova> [--cards ausente,cheio]
"""
import argparse
import json
import sys
import time
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import auto_session as AS  # noqa: E402
import bloco_b_collector as BC  # noqa: E402
import overlay_native as ON  # noqa: E402
import overlay_sweep as SW  # noqa: E402

CARD_SIZE, FRAME = 0x20000, 0x80
SLOT_MC = 2


def _frame(head):
    """Quadro de 128 bytes com o XOR dos 127 primeiros no ultimo."""
    b = bytearray(FRAME)
    b[:len(head)] = head
    x = 0
    for v in b[:FRAME - 1]:
        x ^= v
    b[FRAME - 1] = x
    return bytes(b)


def formatted_card(used=0):
    """Cartao formatado com `used` blocos ocupados por saves de um bloco de outro jogo (ficticio)."""
    if not 0 <= used <= 15:
        raise ValueError("o cartao tem 15 blocos")
    out = bytearray(b"\xff" * CARD_SIZE)
    out[0:FRAME] = _frame(b"MC")
    for i in range(1, 16):
        if i <= used:
            head = bytes([0x51, 0, 0, 0]) + (0x2000).to_bytes(4, "little") + b"\xff\xff" + b"BATESTE-%05dTEST%02d\0" % (i, i)
        else:
            head = bytes([0xA0, 0, 0, 0, 0, 0, 0, 0, 0xFF, 0xFF])
        out[i * FRAME:(i + 1) * FRAME] = _frame(head)
    for i in range(16, 36):                     # setores defeituosos: nenhum
        out[i * FRAME:(i + 1) * FRAME] = _frame(b"\xff\xff\xff\xff\0\0\0\0\xff\xff")
    out[63 * FRAME:64 * FRAME] = _frame(b"MC")
    return bytes(out)


def scenario_cards(name, saved):
    """-> (bytes do slot 1, bytes do slot 2)."""
    empty = formatted_card()
    return {"salvo": (saved, empty), "slot2": (empty, saved), "ausente": (b"", b""),
            "sem_formato": (bytes(CARD_SIZE),) * 2, "cheio": (formatted_card(15),) * 2,
            "vazio": (empty, empty)}[name]


SCENARIOS = ("salvo", "slot2", "ausente", "sem_formato", "cheio", "vazio")


def walks():
    """Caminhos a partir do menu Memory Card: (nome, [(botao, espera)]). Nao antes de Sim, para o
    cartao so mudar no fim."""
    out = []
    for item in range(2):                       # 0 = DATA LOAD, 1 = DATA SAVE
        for slot in (0, 1):
            for ans in ("nao", "sim"):
                st = [("down", 20)] * item + [("cross", 160), ("right", 20), ("left", 20)] + [("right", 20)] * slot + [("cross", 330)]
                st += [("right", 20), ("left", 20)] + ([("right", 20)] if ans == "nao" else [])  # move o cursor nos dois sentidos
                st += [("cross", 420), ("cross", 260), ("cross", 260)]
                st += [("triangle", 120), ("circle", 120), ("start", 200)]
                out.append((f"i{item}_s{slot + 1}_{ans}", st))
    return sorted(out, key=lambda w: w[0].endswith("sim"))


class MenuBot(SW.Sweep):
    def open_memory_card(self, cards, monitor):
        mc = self.out / "memcard"
        mc.mkdir(parents=True, exist_ok=True)
        for i, data in enumerate(cards, 1):
            (mc / f"card{i}.mcd").write_bytes(data)
        self.s.launch(monitor)
        ON.check_runtime(self.cmd, self.em)
        self.cmd("turbo", enabled=1)
        while self.s.frame() < 3500:
            time.sleep(0.2)
        self.cmd("turbo", enabled=0)
        self.sample("abertura")
        for _ in range(8):                      # sem cartao valido a abertura pergunta antes do menu
            if self.u8(BC.ADDR_SCENE) == 7:
                break
            self.tap("start", w=120)
            self.shot(f"abertura_{_}")
            if self.u8(BC.ADDR_SCENE) != 7:
                self.tap("cross", w=200)
        if self.u8(BC.ADDR_SCENE) != 7:
            raise RuntimeError("Mode Select nao alcancado")
        for b in ("down", "down", "down", "right"):
            self.tap(b)
        self.tap("cross", w=400)
        self.tap("down")
        self.tap("down")
        self.tap("cross", w=240)
        self.shot("memory_card")
        self.s.savestate("save", SLOT_MC)
        self.sample("memory_card")

    def walk(self, name, steps):
        self.s.savestate("load", SLOT_MC)
        self.wait(10)
        for k, (b, w) in enumerate(steps):
            self.tap(b, w=w)
            if b == "cross":
                self.shot(f"{name}_{k:02d}")
        self.sample(name)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--cards", default=",".join(SCENARIOS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=AS.DEFAULT_PORT)
    args = ap.parse_args(argv)
    names = args.cards.split(",")
    if set(names) - set(SCENARIOS):
        ap.error(f"cenarios: {SCENARIOS}")
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error(f"evidencia existente preservada: {out}")
    monitor = AS.pick_monitor1(AS.Win().monitors())
    before = BC.preflight_saves()
    saved = Path(BC.CARD_SRC).read_bytes()
    failed = []
    for name in names:
        folder = out / name
        folder.mkdir(parents=True, exist_ok=True)
        bot = MenuBot(AS.resolve_build_dir(args.build_dir), folder, args.port)
        err = None
        try:
            bot.open_memory_card(scenario_cards(name, saved), monitor)
            bot.cmd("turbo", enabled=1)
            for walk_name, steps in walks():
                bot.walk(walk_name, steps)
        except Exception as exc:  # noqa: BLE001
            err = repr(exc)
            failed.append(name)
            print(f"ERRO {name}: {err}", file=sys.stderr, flush=True)
            if bot.s.proc and bot.s.proc.poll() is None:
                bot.shot("erro")
        finally:
            try:
                data = bot.save(err)
                obs = {f: f"{v['naturais_observadas']}/{v['naturais_total']}" for f, v in
                       data["nativo"]["arquivos"].items() if f.startswith("OVL3/") and v["naturais_observadas"]}
                print(f"{name}: {json.dumps(obs)} interpretados={len(bot.interp)}", flush=True)
            finally:
                bot.s.shutdown()
    if BC.preflight_saves() != before:
        print("ERRO: saves/ mudou durante a sessao", file=sys.stderr)
        return 2
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
