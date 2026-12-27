"""Testes de tools/sagat_voice_recipe.py: as vozes do Sagat (voz dos normais, tabela das chamadas do alpha e auditoria).

As partes puras montam o bloco, simulam o gancho dos normais e conferem a tabela; as conferencias com o disco precisam de
disc-a e disc-ex2 e sao puladas sem eles."""
import re
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS / "model_view2"), str(TOOLS), str(HERE)]

import mips_sim  # noqa: E402
import sagat_voice_recipe as V  # noqa: E402
import ex2_to_alpha as T  # noqa: E402

HAVE_DISCS = T.DISC_A.is_file() and T.DISC_E.is_file()
FIGHTER = 0x801D4EA0


def run_hook(rec, state, frame, side_bit=0):
    """Executa o bloco como o jogo o faria no `lbu v0,0x1517(s0)` de HOOK_SITE; devolve (chamadas de voz, v0 no fim)."""
    sim = mips_sim.Sim()
    sim.load(rec.base, struct.pack(f"<{len(rec.code)}I", *rec.code))
    # onde o jogo continuaria: o epilogo recarrega ra (o bloco chama a funcao de voz, que o sobrescreve) e retorna
    sim.load(V.HOOK_RETURN + rec.d, struct.pack("<IIII", 0x3C1FFFFF, 0x37FFFFF0, 0x03E00008, 0))
    sim.load(FIGHTER, bytes(0x1600))
    sim.poke(FIGHTER + 2, 1, 0x0C)
    sim.poke(FIGHTER + 0x70, 2, side_bit)
    sim.poke(FIGHTER + 0x1517, 1, state)
    sim.poke(FIGHTER + 0x1DA, 2, frame & 0xFFFF)
    calls = []

    def voice(s):
        calls.append((s.r[4], s.r[5], s.r[6], s.r[7]))
        return 0
    sim.stubs[V.F_VOICE] = voice
    sim.r[16] = FIGHTER
    sim.call(rec.labels["voice_hook"])
    return calls, sim.r[2], sim.r[16]


def run_win(rec, which, frame, side_bit=0, spoken=0):
    """Executa win_leg (estados 1/2), win_a (3/4) ou win_b (5) com o quadro dado; devolve (chamadas de voz, ticks, +6 no fim)."""
    sim = mips_sim.Sim()
    sim.load(rec.base, struct.pack(f"<{len(rec.code)}I", *rec.code))
    back = {"a": V.WIN_A_RETURN, "b": V.WIN_B_RETURN, "leg": V.WIN_END}[which] + rec.d
    sim.load(back, struct.pack("<IIII", 0x3C1FFFFF, 0x37FFFFF0, 0x03E00008, 0))
    sim.load(FIGHTER, bytes(0x1600))
    sim.poke(FIGHTER + 2, 1, 0x0C)
    sim.poke(FIGHTER + 0x70, 2, side_bit)
    sim.poke(FIGHTER + 0x1DA, 2, frame & 0xFFFF)
    sim.poke(FIGHTER + 6, 1, spoken)
    calls, ticks = [], []

    def voice(s):
        calls.append((s.r[4], s.r[5], s.r[6], s.r[7]))
        return 0

    def tick(s):
        ticks.append(s.r[4])
        return 0
    sim.stubs[V.F_VOICE] = voice
    sim.stubs[V.F_ANIM_TICK] = tick
    sim.r[16] = FIGHTER
    sim.r[4] = FIGHTER          # o `move a0,s0` do atraso do `j` de win_b
    sim.call(rec.labels["win_" + which])
    return calls, ticks, sim.rb(FIGHTER + 6)


class Pure(unittest.TestCase):
    def test_both_sides_assemble_inside_the_free_tail(self):
        for side in (0, 1):
            rec = V.Recipe(side)
            self.assertEqual(rec.base, V.AREA + side * V.SIDE_DELTA)
            self.assertLessEqual(4 * len(rec.code), V.DATA_OFF)
            self.assertLessEqual(rec.end, V.PAC_BASE[side])
            self.assertGreaterEqual(rec.base, V.OVL_BASE[side] + 0x9800)       # depois do ultimo setor lido do overlay
            self.assertEqual(rec.data, rec.base + V.DATA_OFF)
        self.assertGreaterEqual(V.DATA_BYTES, V.LINES_OFF + 4 * V.LINES_MAX)
        self.assertEqual(V.SILENT, 19)
        self.assertLess(V.SILENT, V.LINES_MAX)                                  # a linha muda cabe depois das 19 do EX2

    def test_side_two_differs_only_where_an_overlay_address_is_an_operand(self):
        a, b = V.Recipe(0), V.Recipe(1)
        self.assertEqual(len(a.code), len(b.code))
        diff = [i for i, (x, y) in enumerate(zip(a.code, b.code)) if x != y]
        self.assertTrue(diff)
        for i in diff:
            self.assertEqual(a.code[i] >> 26, 2, hex(a.code[i]))                # so os `j` internos e a volta
        for (xa, na, oa), (xb, nb, ob) in zip(a.patches, b.patches):
            self.assertEqual((xb, nb, ob), (xa + V.SIDE_DELTA, na + (V.SIDE_DELTA >> 2), oa))   # `j`: alvo em palavras; a original e a mesma

    def test_patches_and_guards_are_ryus_stock_words(self):
        rec = V.Recipe(0)
        self.assertEqual([a for a, _n, _o in rec.patches], [V.HOOK_SITE, V.WIN_A_SITE, V.WIN_B_SITE, *V.WIN_LEG_SITES])
        for (_a, new, _o), label in zip(rec.patches, ("voice_hook", "win_a", "win_b", "win_leg", "win_leg")):
            self.assertEqual(new, 0x08000000 | (rec.labels[label] >> 2 & 0x03FFFFFF))
        self.assertEqual([o for _a, _n, o in rec.patches], [0x92021517, 0x860301DA, 0x0C045863, 0x8E02139C, 0x8E02139C])   # lbu ; lh ; jal ; lw ; lw
        self.assertEqual(rec.guards, list(V.HOOK_GUARDS + V.WIN_GUARDS))

    def test_apply_is_idempotent_and_touches_only_the_block_and_the_one_word(self):
        for side in (0, 1):
            rec = V.Recipe(side)
            span = V.PAC_BASE[side] - V.OVL_BASE[side]
            image = bytearray(b"\xA5" * span)
            for addr, want in rec.guards:
                struct.pack_into("<I", image, addr - V.OVL_BASE[side], want)
            for addr, _new, old in rec.patches:
                struct.pack_into("<I", image, addr - V.OVL_BASE[side], old)
            mem = V.ES.Mem()
            mem.map(V.OVL_BASE[side], bytes(image))
            rec.apply(mem)
            once = mem.read(V.OVL_BASE[side], span)
            rec.apply(mem)
            self.assertEqual(once, mem.read(V.OVL_BASE[side], span))
            changed = {i for i in range(span) if once[i] != image[i]}
            ok = set(range(rec.base - V.OVL_BASE[side], rec.base + 4 * len(rec.code) - V.OVL_BASE[side]))
            for addr, _new, _old in rec.patches:
                ok |= {addr - V.OVL_BASE[side] + k for k in range(4)}
            self.assertLessEqual(changed, ok)

    def test_guard_refuses_a_foreign_word(self):
        rec = V.Recipe(0)
        span = V.PAC_BASE[0] - V.OVL_BASE[0]
        image = bytearray(span)
        struct.pack_into("<I", image, rec.patches[0][0] - V.OVL_BASE[0], 0x92021517)
        struct.pack_into("<I", image, V.HOOK_GUARDS[1][0] - V.OVL_BASE[0], 0x12345678)
        mem = V.ES.Mem()
        mem.map(V.OVL_BASE[0], bytes(image))
        with self.assertRaises(ValueError):
            rec.apply(mem)

    def test_standing_hp_hk_and_jumping_mk_speak_at_the_ex2_frames(self):
        for side in (0, 1):
            rec = V.Recipe(side)
            for state, frame, want in ((2, 6, V.VOICE_HI), (5, 6, V.VOICE_HI), (16, 3, V.VOICE_AIR)):
                calls, v0, s0 = run_hook(rec, state, frame, side_bit=side)
                self.assertEqual(calls, [(0x0C, side, want, 0)], (state, frame))
                self.assertEqual((v0, s0), (state, FIGHTER))                     # v0 volta a ser o estado; s0 intacto

    def test_every_other_state_or_frame_is_silent(self):
        rec = V.Recipe(0)
        for state in range(0, 19):
            for frame in (-1, 0, 2, 3, 5, 6, 7, 20):
                calls, v0, _s0 = run_hook(rec, state, frame)
                want = 1 if (state in V.STATES_HI and frame == V.FRAME_HI) or (state == V.STATE_AIR and frame == V.FRAME_AIR) else 0
                self.assertEqual(len(calls), want, (state, frame))
                self.assertEqual(v0, state)

    def test_each_win_pose_speaks_once_at_the_ex2_frame(self):
        for side in (0, 1):
            rec = V.Recipe(side)
            for which, at, code in (("leg", 0x1A, V.SV_ROUND), ("a", 0x3C, V.SV_FIGHT), ("b", 0x3C, V.SV_FIGHT)):
                spoken, heard = 0, []
                for frame in range(-1, 0xA7):                # a pose inteira (167 quadros) uma vez: exatamente 1 voz
                    calls, ticks, spoken = run_win(rec, which, frame, side_bit=side, spoken=spoken if which == "leg" else 0)
                    heard += [(frame, c) for c in calls]
                    self.assertEqual(len(ticks), 1 if which == "b" else 0)
                self.assertEqual(heard, [(at, (0x0C, side, code, 0))], which)

    def test_the_leg_pose_does_not_repeat_the_line_when_it_loops(self):
        calls, _ticks, spoken = run_win(V.Recipe(0), "leg", V.WIN_LEG_FRAME, spoken=1)
        self.assertEqual((calls, spoken), ([], 1))

    def test_win_a_comes_back_after_ryus_two_gesture_sounds(self):
        # os `jal` do som 0x0A estao em 0x80048558 e 0x80048570: a pose do Sagat repete e tocava os dois a cada volta
        self.assertLess(V.WIN_A_SITE, 0x80048558)
        self.assertGreater(V.WIN_A_RETURN, 0x80048570)

    def test_every_win_call_of_the_alpha_is_silent(self):
        win = [(ra, i, o) for ra, i, o, _w in V.REMAP if V.OVL_WIN_FN[0] < ra <= V.OVL_WIN_FN[1]]
        self.assertEqual(len(win), 9)
        self.assertTrue(all(o == V.SILENT for _ra, _i, o in win), win)

    def test_remap_table_is_consistent(self):
        keys = [(ra, i) for ra, i, _o, _w in V.REMAP]
        self.assertEqual(len(keys), len(set(keys)))
        for ra, i, out, _why in V.REMAP:
            self.assertEqual(ra % 4, 0)
            self.assertTrue(out in (V.SV_ROUND, V.SV_FIGHT) or 0 <= out <= V.SILENT, hex(out))
            self.assertLess(i, 0x20)
            self.assertFalse(any(lo <= ra < hi for lo, hi in V.OWN_RANGES), hex(ra))      # as do Sagat passam sem mudar
        sites = {ra - 8 for ra, _i, _o, _w in V.REMAP}
        self.assertFalse(sites & set(V.DEAD_OVERLAY) or sites & set(V.DEAD_EXE))
        self.assertEqual(len(V.DEAD_OVERLAY) + len({ra for ra, _i, _o, _w in V.REMAP if ra < 0x80100000}) +
                         len(V.DEAD_EXE) + len({ra for ra, _i, _o, _w in V.REMAP if ra >= 0x80100000}), 23 + 5 - 0)
        self.assertEqual(set(V.WIN_ROUND), {0, 1, 3})
        self.assertEqual(set(V.WIN_FIGHT), {1, 2, 3, 4, 5})

    def test_recipe_voice_indices_are_the_ex2_table(self):
        self.assertEqual(V.TR.VOICES, {"VOICE_GRAB": 0xA, "VOICE_THROW": 9, "VOICE_KNEE": 0xB})
        self.assertEqual(V.SP.VOICES, {"VOICE_SHOT": 4, "VOICE_BLOW": 0, "VOICE_CRUSH": 2, "VOICE_FAKE": 0xE})
        self.assertEqual(V.SU.VOICES, {"VOICE_GB": 0xC, "VOICE_CANNON": 5, "VOICE_RAID": 6, "VOICE_CYCLONE": 4})
        for table in (V.TR.VOICES, V.SP.VOICES, V.SU.VOICES):
            self.assertTrue(all(0 <= v < V.SILENT for v in table.values()))      # nenhum cai na linha muda


class RealDiscs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not HAVE_DISCS:
            raise unittest.SkipTest("precisa de disc-a e disc-ex2")
        cls.files = V.load_files()

    def test_check_passes(self):
        self.assertTrue(V.check(self.files))

    def test_committed_header_is_current(self):
        header = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_voice_recipe.h").read_text(encoding="utf-8")
        self.assertEqual(header, V.emit_header(self.files))

    def test_header_has_numbers_and_recipe_words_only(self):
        text = V.emit_header(self.files)
        self.assertEqual(len(re.findall(r"static const uint32_t sv_block_side", text)), 2)
        self.assertNotIn("PLSND", text)                                          # nenhum nome nem byte do EX2
        self.assertIn("sv_remap", text)

    def test_guard_words_are_ryus_stock_on_both_sides(self):
        for side in (0, 1):
            mem = V.TR.stock_mem(side, self.files)
            rec = V.Recipe(side)
            for addr, want in rec.guards:
                self.assertEqual(mem.r32(addr), want)
            self.assertEqual(mem.r32(rec.patches[0][0]), rec.patches[0][2])

    def test_block_does_not_overlap_the_other_recipes(self):
        seen = 0
        for name, tag in (("sagat_throw_recipe.h", "SG"), ("sagat_special_recipe.h", "SP"), ("sagat_super_recipe.h", "SU")):
            text = (TOOLS.parent / "extra_mods" / "extra_characters" / "sagat" / name).read_text(encoding="utf-8")
            for side in (1, 2):
                d = V.SIDE_DELTA * (side - 1)
                for m in re.finditer(rf"{tag}_BLOCK2?_BASE_SIDE{side} 0x([0-9A-F]+)u\s*\nstatic const uint32_t \w+\[(\d+)\]",
                                     text):
                    lo = int(m.group(1), 16)
                    hi = lo + 4 * int(m.group(2))
                    if lo >= V.TR.AREA + d:                                   # os blocos da janela livre (nao o bloco 2 das supers)
                        seen += 1
                        self.assertLessEqual(hi, V.AREA + d, name)
        self.assertEqual(seen, 6)


if __name__ == "__main__":
    unittest.main()
