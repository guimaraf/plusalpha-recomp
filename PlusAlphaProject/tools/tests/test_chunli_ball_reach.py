"""Gancho do raio da bola nova da Chun-Li (extra_mods/character_patches/chunli_ball_reach.h): sitio declarado em game.toml,
palavra conferida no executavel do disco (pula sem o disco) e o C compilado com o gcc do PATH contra uma memoria falsa (pula
sem compilador)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HEADER = PROJECT / "extra_mods" / "character_patches" / "chunli_ball_reach.h"
TMP = PROJECT.parent / ".tmp" / "claude" / "goku_reach"

HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>

struct CPUState { uint32_t gpr[32]; };

#define BALLS    0x801DF158u
#define FIGHTERS 0x801D4EA0u
static uint8_t g_balls[0x4310], g_fighters[0x2A50];
static int g_stray, g_writes, fails;

static uint8_t* at(uint32_t a) {
    static uint8_t none;
    if (a - BALLS < sizeof g_balls) return &g_balls[a - BALLS];
    if (a - FIGHTERS < sizeof g_fighters) return &g_fighters[a - FIGHTERS];
    ++g_stray;
    none = 0;
    return &none;
}
static uint8_t psx_mod_read_byte(uint32_t a) { return *at(a); }
static uint16_t psx_mod_read_half(uint32_t a) { return (uint16_t)(*at(a) | (*at(a + 1) << 8)); }
static uint32_t psx_mod_read_word(uint32_t a) { return psx_mod_read_half(a) | ((uint32_t)psx_mod_read_half(a + 2) << 16); }
void psx_mod_write_byte(uint32_t a, uint8_t v);
void psx_mod_write_half(uint32_t a, uint16_t v);
void psx_mod_write_word(uint32_t a, uint32_t v);
void psx_mod_write_byte(uint32_t a, uint8_t v) { (void)a; (void)v; ++g_writes; }
void psx_mod_write_half(uint32_t a, uint16_t v) { (void)a; (void)v; ++g_writes; }
void psx_mod_write_word(uint32_t a, uint32_t v) { (void)a; (void)v; ++g_writes; }

#include "chunli_ball_reach.h"

#define CHECK(c) do { if (!(c)) { printf("FALHA linha %d: %s\n", __LINE__, #c); ++fails; } } while (0)

static void put(uint32_t a, uint32_t v, uint32_t n) { for (uint32_t i = 0; i < n; ++i) *at(a + i) = (uint8_t)(v >> (8 * i)); }

/* a live level 3 ball at `obj`, thrown by fighter `owner` (a Chun-Li) */
static void make(uint32_t obj, uint32_t owner, uint16_t radius) {
    memset(g_balls, 0, sizeof g_balls);
    memset(g_fighters, 0, sizeof g_fighters);
    put(obj, 2, 1);
    put(obj + 2, 4, 1);
    put(obj + 0x10BF, 2, 1);
    put(obj + 0x10C0, 0xFF, 1);
    put(obj + 0xEC0, radius, 2);
    put(obj + 0x10B4, FIGHTERS + owner * 0x1528u, 4);
    put(FIGHTERS + 2, 0x0E, 1);
    put(FIGHTERS + 0x1528u + 2, 0x0E, 1);
}

/* runs the hook with s3 = obj and returns a2; no register but a2 and no memory may change */
static uint32_t run(uint32_t obj) {
    static uint8_t balls[sizeof g_balls], fighters[sizeof g_fighters];
    struct CPUState cpu, before;
    for (uint32_t i = 0; i < 32; ++i) cpu.gpr[i] = 0x1000u + i;
    cpu.gpr[19] = obj;
    cpu.gpr[6] = 0xFF;
    before = cpu;
    memcpy(balls, g_balls, sizeof g_balls);
    memcpy(fighters, g_fighters, sizeof g_fighters);
    chunli_ball_reach(&cpu, CBR_SITE);
    const uint32_t a2 = cpu.gpr[6];
    cpu.gpr[6] = before.gpr[6];
    CHECK(memcmp(&cpu, &before, sizeof cpu) == 0);
    CHECK(memcmp(balls, g_balls, sizeof g_balls) == 0 && memcmp(fighters, g_fighters, sizeof g_fighters) == 0);
    CHECK(g_writes == 0);
    return a2;
}

int main(void) {
    for (uint32_t side = 0; side < 2; ++side) {
        for (uint32_t k = 0; k < 2; ++k) {
            const uint32_t obj = BALLS + side * 0x2188u + k * 0x10C4u;
            for (uint32_t owner = 0; owner < 2; ++owner) {
                make(obj, owner, 512);
                CHECK(run(obj) == 512);
            }
            make(obj, side, 0x1234);                    /* all 16 bits */
            CHECK(run(obj) == 0x1234);
            make(obj, side, 40);                        /* shrunk below the byte */
            CHECK(run(obj) == 40);
            make(obj, side, 512); put(obj, 0, 1);                       CHECK(run(obj) == 0xFF); /* inactive */
            make(obj, side, 512); put(obj + 2, 0x0E, 1);                CHECK(run(obj) == 0xFF); /* other type */
            make(obj, side, 512); put(obj + 0x10BF, 0, 1);              CHECK(run(obj) == 0xFF); /* plain Kiko-Sho */
            make(obj, side, 512); put(obj + 0x10BF, 1, 1);              CHECK(run(obj) == 0xFF);
            make(obj, side, 512); put(FIGHTERS + side * 0x1528u + 2, 0x0C, 1); CHECK(run(obj) == 0xFF); /* owner is not Chun-Li */
            make(obj, side, 512); put(obj + 0x10B4, 0, 4);              CHECK(run(obj) == 0xFF); /* no owner */
            make(obj, side, 512); put(obj + 0x10B4, FIGHTERS + 4, 4);   CHECK(run(obj) == 0xFF); /* not a fighter */
            make(obj, side, 512); put(obj + 0x10B4, FIGHTERS + 2u * 0x1528u, 4); CHECK(run(obj) == 0xFF);
            CHECK(g_stray == 0);
        }
    }
    /* s3 outside the four slots: nothing is even read, whatever the bytes there look like */
    static const uint32_t outside[] = {0, BALLS - 0x10C4u, BALLS - 1u, BALLS + 1u, BALLS + 4u, BALLS + 0x10C3u,
                                       BALLS + 2u * 0x10C4u, BALLS + 0x2188u - 4u, BALLS + 2u * 0x2188u,
                                       BALLS + 2u * 0x2188u + 0x10C4u, FIGHTERS, 0xFFFFFFFFu};
    for (uint32_t i = 0; i < sizeof outside / sizeof outside[0]; ++i) {
        make(BALLS, 0, 512);
        g_stray = 0;
        CHECK(run(outside[i]) == 0xFF);
        CHECK(g_stray == 0);
    }
    printf(fails ? "FALHOU: %d\n" : "OK\n", fails);
    return fails != 0;
}
"""


def define(name):
    return int(re.search(rf"#define {name} (0x[0-9A-Fa-f]+)u", HEADER.read_text(encoding="utf-8")).group(1), 16)


class BallReach(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "sem gcc")
    def test_header_logic_against_a_fake_memory(self):
        TMP.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(TMP)) as tmp:
            src, exe = Path(tmp) / "t.c", Path(tmp) / "t.exe"
            src.write_text(HARNESS, encoding="ascii")
            env = dict(os.environ, TMP=tmp, TEMP=tmp, TMPDIR=tmp)      # gcc's own temporaries stay here too
            subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(HEADER.parent), str(src), "-o", str(exe)],
                           check=True, env=env)
            out = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "OK"), out.stdout)

    def test_site_declared_once_in_game_toml(self):
        self.assertEqual(define("CBR_SITE"), 0x801222B0)
        toml = (PROJECT / "game.toml").read_text(encoding="utf-8")
        sites = re.search(r"^mod_instruction_sites = \[(.*?)\]", toml, re.M).group(1)
        self.assertEqual(sites.count('"0x801222B0"'), 1)

    def test_word_matches_the_alpha_executable(self):
        sys.path[:0] = [str(HERE.parent)]
        import chunli_patch_recipe as R
        try:
            exe_a = R.C.read_disc(R.C.DISC_A, R.C.EXE_A)
        except (OSError, SystemExit):
            self.skipTest("sem os discos")

        def word(addr):
            o = addr - 0x80101000 + 0x800
            return int.from_bytes(exe_a[o:o + 4], "little")
        self.assertEqual(define("CBR_WORD"), 0x0C000000 | (0x80121338 >> 2 & 0x03FFFFFF))   # jal 0x80121338
        self.assertEqual(word(0x801222B0), define("CBR_WORD"))
        self.assertEqual(word(0x801222A8), 0x926610C0)                                      # lbu a2,0x10C0(s3)
        self.assertEqual(word(0x801222B4), 0x02B12821)                                      # delay slot: addu a1,s5,s1


if __name__ == "__main__":
    unittest.main()
