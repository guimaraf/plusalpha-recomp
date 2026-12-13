#!/usr/bin/env python3
"""Testes da parte pura de route_battery.py (sem jogo)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import route_battery as RB  # noqa: E402

RUN = {"failed": None, "shutdown": {"exit_code": 0}, "miss_log": [{"miss_total": 0}, {"miss_total": 0}]}
RES = {"pcs_fora_bios_quarentena": {"lista": []}, "polls_com_falha": 1,
       "nativo": {"entradas_observadas_total": 10, "ambiguas": {"entradas": 2}}}


class RouteBatteryTest(unittest.TestCase):
    def row(self, run=RUN, res=RES, rc=0):
        return dict(RB.digest(run, res), rc=rc)

    def test_clean_route_is_approved(self):
        self.assertTrue(RB.approved(self.row()))

    def test_any_defect_rejects(self):
        interp = dict(RES, pcs_fora_bios_quarentena={"lista": [{"arquivo": "OVL3/END.OVL", "pc": "0x800D6500"}]})
        for bad in (self.row(rc=1), self.row(run=dict(RUN, failed={"i": 1})),
                    self.row(run=dict(RUN, miss_log=[{"miss_total": 3}])), self.row(res=interp),
                    self.row(run=dict(RUN, miss_log=[])),   # misses desconhecidos nao aprovam
                    self.row(res={})):                      # sem resumo do coletor nao ha prova
            self.assertFalse(RB.approved(bad))

    def test_collector_misses_fill_the_gap_and_count(self):
        run = dict(RUN, miss_log=[])
        self.assertTrue(RB.approved(dict(RB.digest(run, RES, [0, 0]), rc=0)))
        self.assertFalse(RB.approved(dict(RB.digest(run, RES, [0, 2]), rc=0)))

    def test_route_names(self):
        self.assertIn("boot_to_fight", RB.route_names())
        self.assertTrue(RB.NEEDS_CARD <= set(RB.route_names()))
        with self.assertRaises(ValueError):
            RB.route_names("nao_existe")


if __name__ == "__main__":
    unittest.main()
