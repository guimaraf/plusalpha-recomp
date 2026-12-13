#!/usr/bin/env python3
"""Robo autonomo: joga Arcade, Survival, Time Attack ou Team Battle ate o fim e registra a cobertura.

Serve para chegar sozinho as telas que exigem VENCER lutas: endings, creditos, ranking e entrada de
nome. Usa DIFFICULTY 1, DAMAGE maximo e 1 round contra a CPU. No comeco de cada luta salva um estado;
se perder, volta a ele com outra sequencia de golpes. Fora da luta espera a tela correr e confirma de
tempos em tempos, para que endings e creditos rodem inteiros.

Mesmas garantias de overlay_sweep.py: monitor 1, janela oculta, copia do card, so input e savestate.

  python arcade_bot.py --build-dir build-auto-f30b --mode arcade --chars 0C,0D --out <pasta nova>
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
import overlay_sweep as SW  # noqa: E402

# passos no Mode Select a partir do cursor em Option (linha 4, coluna 2)
MODE_NAV = {"arcade": ["up", "up", "up", "left"], "team": ["up", "up", "left"], "time": ["up", "up"],
            "survival": ["up", "left"]}
SLOT_ROUND = 4
FLAG_DECIDED, FLAG_WINNER_P2 = 0x400, 0x10
ADDR_X1 = 0x801D4EB2           # posicao horizontal no mundo (s16 alto de um 16.16); P2 = +0x1528
ADDR_X2 = ADDR_X1 + 0x1528


class Bot(SW.Sweep):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.runs = []

    def flags(self):
        return self.s.read_ram(SW.ADDR_FLAGS, 4)[0]

    def route1(self, steps, face):
        self.cmd("input_route_stop")
        self.cmd("input_route_clear")
        for d, b, n in steps:
            self.cmd("input_route_append", buttons=SW.word(d, b, face), frames=n)
        self.cmd("input_route_start")
        self.wait(sum(n for _, _, n in steps))

    def act(self):
        """Uma acao conforme a distancia, sempre virado para o adversario; termina defendendo."""
        x1, x2 = (BC.AS.le_value(self.s.read_ram(a, 2)[1], 2) for a in (ADDR_X1, ADDR_X2))
        x1, x2 = (x - 0x10000 if x & 0x8000 else x for x in (x1, x2))
        face, dist, r = (1 if x1 <= x2 else -1), abs(x2 - x1), self.rng.random()
        guard = [(1, [], self.rng.randint(24, 36))]
        if dist > 260:          # de longe: magia em ritmo constante, defendendo entre uma e outra
            steps = (SW.motion((2, 3, 6, 2, 3, 6), ["HP"], 2) + [(5, [], 60)] if r < .12 else
                     SW.motion((2, 3, 6), [self.rng.choice(("LP", "LP", "MP"))]) + [(5, [], 30)]) + guard
        elif dist > 150:
            steps = (SW.motion((2, 3, 6), ["LP"]) + [(5, [], 30)] if r < .5 else [(2, ["HK"], 4), (2, [], 16)]) + guard
        else:
            steps = (SW.motion((6, 2, 3), ["HP"]) + [(5, [], 34)] if r < .5 else
                     [(6, ["HP"], 4), (5, [], 20)] if r < .75 else [(2, ["HK"], 4), (2, [], 16)]) + guard
        self.route1(steps, face)

    def fight(self, mark, retries, seconds):
        """Joga a luta atual. -> 'venceu', 'perdeu' ou 'saiu' (a cena mudou sozinha)."""
        self.s.savestate("save", SLOT_ROUND)
        for attempt in range(retries + 1):
            t0 = time.time()
            while time.time() - t0 < seconds:
                fl = self.flags()
                if self.u8(BC.ADDR_SCENE) != 1:
                    return "saiu", attempt
                if fl & FLAG_DECIDED:
                    if not fl & FLAG_WINNER_P2:
                        return "venceu", attempt
                    break
                self.act()
            self.sample(mark)
            if attempt < retries:
                self.s.savestate("load", SLOT_ROUND)
                self.wait(6)
        return "perdeu", retries

    def enter(self, mode, cid):
        self.cmd("turbo", enabled=0)
        self.cmd("clear_input")
        self.s.savestate("load", SW.SLOT_MENU)
        self.wait(40)
        for b in MODE_NAV[mode]:
            self.tap(b)
        self.shot(f"{mode}_{cid:02X}_menu")
        self.tap("cross", w=400)
        picks = [cid] if mode != "team" else [cid, 0x0D, 0x0E, 0x10, 0x09]
        home = SW.P1_HOME
        for c in picks:
            self.pick(home, SW.CELLS[c], False, 1)
            self.wait(40)
            home = SW.CELLS[c] if mode == "team" else home

    def play_mode(self, mode, cid, minutes, retries):
        """Joga ate voltar ao Mode Select ou ao titulo. Devolve o registro da partida."""
        mark = f"{mode} PL{cid:02X}"
        rec = {"modo": mode, "personagem": f"PL{cid:02X}", "lutas": [], "cenas": [], "residentes": [], "fim": "tempo"}
        self.runs.append(rec)
        self.enter(mode, cid)
        self.cmd("turbo", enabled=1)
        limit = time.time() + minutes * 60
        last_tap = self.s.frame()
        seen, shots, left_menu = None, 0, False
        while time.time() < limit:
            scene = self.u8(BC.ADDR_SCENE)
            if scene != seen:
                rec["cenas"].append([scene, self.s.frame()])
                seen = scene
                if shots < 80:
                    self.shot(f"{mode}_{cid:02X}_{shots:02d}_cena{scene}")
                    shots += 1
            res = self.probe.residents(lambda a, n: BC.read_bytes(self.port, a, n))
            for f in sorted(res.get("MODES", ())):
                if f not in rec["residentes"]:
                    rec["residentes"].append(f)
                    print(f"  {mark}: {f} residente (cena {scene})", flush=True)
                    self.shot(f"{mode}_{cid:02X}_{f.split('/')[-1].split('.')[0]}")
            if scene == 1 and not self.flags() & FLAG_DECIDED:
                left_menu = True
                self.wait(200)
                r, n = self.fight(mark, retries, 150)
                rec["lutas"].append({"p2": f"PL{self.u8(BC.ADDR_P2_ID):02X}", "resultado": r, "repeticoes": n})
                print(f"  {mark} luta {len(rec['lutas'])}: {rec['lutas'][-1]}", flush=True)
                last_tap = self.s.frame()
                continue
            if scene == 7 and left_menu:
                rec["fim"] = "mode_select"
                break
            self.sample(mark)
            self.wait(60)
            if self.s.frame() - last_tap > 900:         # deixa a tela correr 15 s antes de confirmar
                if shots < 80:
                    self.shot(f"{mode}_{cid:02X}_{shots:02d}_cena{scene}_espera")
                    shots += 1
                self.tap("cross", w=30)
                last_tap = self.s.frame()
        self.cmd("turbo", enabled=0)
        return rec

    def save(self, erro=None):
        data = super().save(erro)
        data.update(ferramenta="arcade_bot.py", partidas=self.runs)
        data.pop("personagens", None)
        (self.out / "resumo.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        return data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--mode", choices=sorted(MODE_NAV), default="arcade")
    ap.add_argument("--chars", default="0C")
    ap.add_argument("--minutes", type=float, default=25, help="limite por partida")
    ap.add_argument("--retries", type=int, default=6, help="repeticoes por luta perdida")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--port", type=int, default=AS.DEFAULT_PORT)
    args = ap.parse_args(argv)
    ids = SW.parse_chars(args.chars)
    if any(c in SW.EXTRAS for c in ids):
        ap.error("os extras 0A, 0B e 11 so existem no Versus 2P")
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error(f"evidencia existente preservada: {out}")
    out.mkdir(parents=True, exist_ok=True)
    monitor = AS.pick_monitor1(AS.Win().monitors())
    before = BC.preflight_saves()
    bot = Bot(AS.resolve_build_dir(args.build_dir), out, args.port, args.seed)
    err = None
    try:
        bot.start(monitor)
        bot.game_option([(0, "left", 8), (1, "right", 8), (3, "left", 5)])
        for cid in ids:
            rec = bot.play_mode(args.mode, cid, args.minutes, args.retries)
            print(f"{args.mode} PL{cid:02X} {BC.char_name(cid)}: {len(rec['lutas'])} lutas, fim={rec['fim']}, "
                  f"overlays={rec['residentes']}", flush=True)
            bot.save()
    except Exception as exc:  # noqa: BLE001
        err = repr(exc)
        print(f"ERRO: {err}", file=sys.stderr)
    finally:
        try:
            bot.save(err)
        finally:
            bot.s.shutdown()
    if BC.preflight_saves() != before:
        print("ERRO: saves/ mudou durante a sessao", file=sys.stderr)
        return 2
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
