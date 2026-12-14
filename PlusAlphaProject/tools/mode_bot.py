#!/usr/bin/env python3
"""Robo autonomo dos modos que nao sao luta: Option Plus, TIPS, ranking, filmes e Expert.

Partes (--parts):
  options  codigos do Mode Select que liberam o Option Plus, as cinco linhas, as 15 TIPS, as paginas do
           ranking com rolagem ate os limites e a opcao de som em mono
  movies   Ending Collection com o som em mono e em estereo
  expert   inicia uma licao de cada tipo de desafio (LESSONS) e joga alguns segundos em cada uma

Mesmas garantias de overlay_sweep.py: monitor 1, janela oculta, so input e savestate, saves/ intacto
(a sessao usa uma copia do card AllUnlock).

  python mode_bot.py --build-dir build-auto-f30b --out <pasta nova> [--parts options,movies,expert]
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
import overlay_moves as OM  # noqa: E402
import overlay_sweep as SW  # noqa: E402

PARTS = ("options", "movies", "expert")
ADDR_OPTIONS = 0x801E98BC       # palavra de opcoes: bit 16 = estereo, 30 = Option Plus, 31 = todas as linhas
ADDR_ROW = 0x80043008           # linha marcada no menu aberto pelo OPTS.OVL
ADDR_LESSON = 0x801E3471        # licao atual do Expert, de 0 a 15
ADDR_ROW_EXPERT, ROW_OF_CHAR = 0x801D1FC0, 0x801B8254   # linha na grade do Expert; id -> linha
ADDR_PASSED = 0x801E95D8        # 19 meias-palavras: um bit por teste aprovado
# Tabelas 0x801B68D8 e 0x801B68EC do EXE, com o cursor em Option
CODE_PLUS = ("select", "down", "down", "down", "right", "right", "down", "select")
CODE_ALL_ROWS = ("select",) + ("right",) * 6 + ("select",)
SLOT_OPTION, SLOT_EXPERT = 2, 7

# Uma licao de cada tipo (1o byte do registro em QUES.PAC, 0x800E5180 + linha*256 + licao*16).
# Os tipos 15 e 23 nao existem em nenhuma licao.
LESSONS = [(0x01, (1, 5, 7, 9, 10, 13, 14)), (0x0F, (2, 6, 10, 12, 15)), (0x08, (14, 15)), (0x07, (10, 16)),
           (0x02, (5, 15)), (0x14, (4,)), (0x18, (3, 14)), (0x0E, (9,)), (0x00, (16,)), (0x03, (9,))]


class ModeBot(SW.Sweep):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.lessons, self._rows = [], None

    def save(self, erro=None):
        data = super().save(erro)
        data.update(ferramenta="mode_bot.py", licoes=self.lessons)
        data.pop("personagens", None)
        (self.out / "resumo.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        return data

    def options_word(self):
        return self.s.read_ram(ADDR_OPTIONS, 4)[0]

    def to_mode_select(self):
        """Do menu Option para o Mode Select, com o cursor em Option."""
        self.tap("start", w=300)
        if self.u8(BC.ADDR_SCENE) != 7:
            raise RuntimeError("Mode Select nao alcancado depois do Option")
        self.s.savestate("save", SW.SLOT_MENU)

    def reload(self, slot, w=40):
        self.cmd("clear_input")
        self.s.savestate("load", slot)
        self.wait(w)

    # -- Option
    def unlock_option_plus(self):
        for name, code, bit in (("plus", CODE_PLUS, 30), ("linhas", CODE_ALL_ROWS, 31)):
            for b in code:
                self.tap(b, f=4, w=12)
            self.wait(40)
            if not self.options_word() >> bit & 1:
                raise RuntimeError(f"codigo '{name}' do Option Plus nao foi aceito")
        self.shot("codigos")
        self.sample("codigos")
        self.s.savestate("save", SW.SLOT_MENU)

    def open_option(self, row):
        """Abre a linha `row` do menu Option (0 Game, 1 Sound, 2 Card, 3 Ending, 4 Ranking, 5 Button)."""
        self.reload(SLOT_OPTION)
        for _ in range(row):
            self.tap("down")
        self.tap("cross", w=300)

    def part_options(self):
        self.unlock_option_plus()
        self.tap("r2", port=2)                                      # sem o controle 2, Training Partner fica apagada
        self.tap("cross", w=400)
        self.s.savestate("save", SLOT_OPTION)
        self.open_option(0)
        for _ in range(8):
            self.tap("down")
        self.tap("cross", w=300)
        self.shot("plus")
        seen = []
        for _ in range(6):
            row = self.u8(ADDR_ROW)
            seen.append(row)
            if row == 5:                                            # TIPS
                break
            for k in range(8):
                self.tap("right" if k < 4 else "left", w=16)
            self.shot(f"plus_linha{row}")
            self.tap("down")
        self.sample("option plus")
        if seen != [0, 1, 2, 3, 4, 5]:
            raise RuntimeError(f"Option Plus: linhas percorridas {seen}")
        self.tap("cross", w=60)
        for k in range(16):
            self.shot(f"tip_{k:02d}")
            self.tap("right", w=30)
        for _ in range(3):
            self.tap("left", w=30)
        self.tap("triangle", w=60)
        self.sample("tips")
        self.tap("start", w=300)
        self.sample("saida do option plus")
        self.open_option(4)
        for page in range(10):
            self.tap("down", f=200, w=20)
            self.shot(f"ranking_{page}")
            self.tap("up", f=200, w=20)
            self.tap("right", w=60)
            self.sample(f"ranking {page}")
        for _ in range(10):
            self.tap("left", w=60)
        for page in (0, 1, 7, 8):                                   # sair de cada tipo de pagina
            self.open_option(4)
            for _ in range(page):
                self.tap("right", w=60)
            self.tap("start", w=300)
        self.sample("ranking")
        self.open_option(1)
        self.tap("right")
        self.shot("som")
        self.tap("left")
        self.tap("left")
        for _ in range(3):
            self.tap("down")
        self.tap("cross", w=200)                                    # BGM Test: toca e para
        self.tap("triangle", w=60)
        self.sample("som")

    # -- filmes
    def part_movies(self):
        for stereo in (0, 1):
            self.reload(SLOT_OPTION)
            if (self.options_word() >> 16 & 1) != stereo:
                self.tap("down")
                self.tap("cross", w=300)
                self.tap("right")
                if (self.options_word() >> 16 & 1) != stereo:
                    raise RuntimeError("a opcao Sound nao mudou")
                self.tap("start", w=300)
                self.tap("down")
                self.tap("down")
            else:
                for _ in range(3):
                    self.tap("down")
            self.tap("cross", w=300)
            for col in range(2):
                self.tap("cross", w=700)
                self.shot(f"filme_{'estereo' if stereo else 'mono'}_{col}")
                self.tap("start", w=200)
                self.tap("right")
                self.sample(f"filme {stereo} {col}")

    # -- Expert
    def expert_row(self, cid):
        """Linha do personagem na grade do Expert (tabela 0x801B8254 do EXE); versoes do mesmo lutador dividem a linha."""
        if self._rows is None:
            exe = self.iso.read_file("SLUS_005.48")
            base = int.from_bytes(exe[0x18:0x1C], "little")
            o = 0x800 + ROW_OF_CHAR - base
            self._rows = list(exe[o:o + 0x1A])
        return self._rows[cid]

    def open_expert_grid(self):
        self.cmd("turbo", enabled=0)
        self.reload(SW.SLOT_MENU)
        self.tap("up")                                              # Option -> Practice
        self.tap("cross", w=300)
        self.tap("down")
        self.tap("cross", w=600)                                    # Expert
        self.shot("grade")
        self.s.savestate("save", SLOT_EXPERT)

    def enter_lesson(self, cid, number):
        """Grade de 19 personagens x 16 licoes: cima/baixo muda a linha, esquerda/direita a licao."""
        self.cmd("turbo", enabled=0)
        self.reload(SLOT_EXPERT, 20)
        for addr, want, button in ((ADDR_ROW_EXPERT, self.expert_row(cid), "down"), (ADDR_LESSON, number - 1, "right")):
            for _ in range(20):
                if self.u8(addr) == want:
                    break
                self.tap(button, w=14)
            if self.u8(addr) != want:
                raise RuntimeError(f"grade do Expert: 0x{addr:08X} parou em {self.u8(addr)}, esperado {want}")
        self.cmd("turbo", enabled=1)
        for _ in range(4):
            self.tap("cross", w=240)
            if self.u8(BC.ADDR_SCENE) == 1:
                break
        self.wait(200)
        got = self.u8(BC.ADDR_P1_ID)
        if self.u8(BC.ADDR_SCENE) != 1 or self.expert_row(got) != self.expert_row(cid) or self.u8(ADDR_LESSON) != number - 1:
            raise RuntimeError(f"Expert: veio id 0x{got:02X}, licao {self.u8(ADDR_LESSON) + 1}, cena {self.u8(BC.ADDR_SCENE)}")

    def seen_quest(self):
        return self.tracker.summary()["arquivos"].get("OVL3/QUES.PAC", {}).get("naturais_observadas", 0)

    def play_lesson(self, cid, number, acts, seconds):
        """Todas as acoes do personagem, ate o tempo acabar. Pular cobre as licoes com cronometro."""
        mark = f"PL{cid:02X} licao {number}"
        before = self.seen_quest()
        limit = time.time() + seconds
        idle = SW.IDLE
        jump = ([(8, [], 6), (5, [], 4)], 60)
        self.play(jump, idle)
        self.play(idle, jump)
        for a in acts:
            if time.time() > limit:
                break
            self.play(a, idle)
        self.sample(mark)
        self.lessons.append({"personagem": f"PL{cid:02X}", "licao": number, "quest_novas": self.seen_quest() - before,
                             "licao_final": self.u8(ADDR_LESSON) + 1})
        print(f"  {mark}: {self.lessons[-1]}", flush=True)

    def part_expert(self, seconds=45):
        self._expert(seconds)
        bad = [f"{r['personagem']}/{r['licao']}" for r in self.lessons if "erro" in r]
        if bad:
            raise RuntimeError(f"Expert: falhou em {', '.join(bad)}")

    def _expert(self, seconds):
        passed = sum(bin(self.s.read_ram(ADDR_PASSED + 2 * k, 2)[0]).count("1") for k in range(19))
        print(f"testes aprovados no card: {passed} de 304", flush=True)
        self.open_expert_grid()
        for cid, numbers in LESSONS:
            data = self.iso.read_file(f"OVL/PL{cid:02X}_1.OVL")
            cmds = [m["comando"] for m in OM.moves(data) if m["comando"]]
            acts = SW.character_actions(cmds, short=True)
            near = [([(6, [], 40)] + s, w) for s, w in acts]
            for n in numbers:
                try:
                    self.enter_lesson(cid, n)
                    self.shot(f"PL{cid:02X}_licao{n:02d}")
                    self.play_lesson(cid, n, near + acts, seconds)
                except RuntimeError as exc:
                    self.shot(f"PL{cid:02X}_licao{n:02d}_falhou")
                    self.lessons.append({"personagem": f"PL{cid:02X}", "licao": n, "erro": str(exc)})
                    print(f"  PL{cid:02X} licao {n}: {exc}", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--parts", default=",".join(PARTS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=AS.DEFAULT_PORT)
    args = ap.parse_args(argv)
    parts = args.parts.split(",")
    if set(parts) - set(PARTS):
        ap.error(f"partes: {PARTS}")
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error(f"evidencia existente preservada: {out}")
    out.mkdir(parents=True, exist_ok=True)
    monitor = AS.pick_monitor1(AS.Win().monitors())
    before = BC.preflight_saves()
    bot = ModeBot(AS.resolve_build_dir(args.build_dir), out, args.port)
    errors = []
    try:
        bot.start(monitor)
        bot.to_mode_select()
        bot.cmd("turbo", enabled=1)
        for p in parts:
            try:
                getattr(bot, f"part_{p}")()
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{p}: {exc!r}")
                print(f"ERRO {p}: {exc!r}", file=sys.stderr, flush=True)
                if bot.s.proc and bot.s.proc.poll() is None:
                    bot.shot(f"erro_{p}")
    finally:
        try:
            data = bot.save("; ".join(errors) or None)
            obs = {f: f"{v['naturais_observadas']}/{v['naturais_total']}" for f, v in
                   data["nativo"]["arquivos"].items() if f.startswith("OVL3/") and v["naturais_observadas"]}
            print(f"{json.dumps(obs)} interpretados={len(bot.interp)} erros={errors}", flush=True)
        finally:
            bot.s.shutdown()
    if BC.preflight_saves() != before:
        print("ERRO: saves/ mudou durante a sessao", file=sys.stderr)
        return 2
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
