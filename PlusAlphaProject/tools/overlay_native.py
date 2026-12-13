#!/usr/bin/env python3
"""Execucao NATIVA de entradas de overlay, por arquivo do disco (somente leitura).

Fonte: comando TCP `overlay_static_entries` (hits cumulativos de despachos nativos por endereco de
entrada) + `<build>/static-overlays/AOT_STATIC_AUDIT.json` (entrada -> arquivos que a ocupam).
O mesmo endereco pode ter varios ocupantes (um por personagem, por exemplo); a atribuicao a um
arquivo so conta quando e provada:
  unica     - so um arquivo do audit tem aquela entrada;
  residente - entre os candidatos, so um estava residente na regiao (no poll anterior ou no atual);
  ambigua   - qualquer outro caso: guardada a parte, nao conta como observada.

Nem toda entrada compilada passa pelo despachante no fluxo normal. As NATURAIS (inicio de funcao e
retorno de chamada) passam sempre que o codigo roda; as demais sao lideres de bloco internos, que so
viram entrada quando uma interrupcao ou fatia de tempo corta a funcao ali. Por isso o percentual que
mede execucao e o das naturais. A separacao e heuristica (olha a instrucao anterior), entao pode
sobrar alguma natural que o jogo nunca chama. Zero hits nao prova que o codigo nunca rodou.

CLI:
  python overlay_native.py merge --audit AOT_STATIC_AUDIT.json --out soma.json [--missing falta.json]
                                 resumo.json|pasta ...
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

P2_DELTA = 0x49A00           # codigo do P2 = codigo do P1 relocado (0x80043000 -> 0x8008CA00)
QUERY_LO, QUERY_HI = 0x80018800, 0x80101000   # faixa de overlays (REGIONS do coletor)
QUERY_LIMIT = 1024           # maximo do comando
# mesmas regioes do coletor (bloco_b_collector.REGIONS); um teste confere a igualdade
REGIONS = [("BONUS", 0x80018800, 0x80020800), ("OPTS", 0x80020800, 0x80043000),
           ("PL_1", 0x80043000, 0x8008CA00), ("PL_2", 0x8008CA00, 0x800D6400),
           ("MODES", 0x800D6400, 0x80101000)]
SCHEMA = "overlay_native v1"
PL_RE = re.compile(r"^(OVL|OVL2)/PL([0-9A-F]{2})_([12])\.OVL$")


class OverlayNativeError(RuntimeError):
    pass


def norm_addr(a):
    """Endereco fisico ou KSEG0 -> virtual 0x8xxxxxxx."""
    return 0x80000000 | (int(a) & 0x1FFFFFFF)


def parse_hex(x):
    return int(x, 16) if isinstance(x, str) else int(x)


def hx(a):
    return f"0x{a:08X}"


def region_of(addr):
    a = norm_addr(addr)
    for name, lo, hi in REGIONS:
        if lo <= a < hi:
            return name
    return None


def normalize_recipe(name):
    """'057-OVL3/MOV.OVL@800E76A0+1664' -> 'OVL3/MOV.OVL'."""
    return re.sub(r"^\d+-", "", name).split("@")[0]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ mapa entrada <-> arquivo

class EntryMap:
    def __init__(self, variants, files=(), sha256=None):
        """variants: [{"entry": "0x...", "matched_recipe": "NNN-OVL/..."}]; files: nomes extras
        (arquivos exigidos pelo audit que nao tem variante)."""
        self.sha256 = sha256
        self.n_variants = 0
        fe = {normalize_recipe(f): set() for f in files}
        for v in variants:
            f = normalize_recipe(v["matched_recipe"])
            fe.setdefault(f, set()).add(norm_addr(parse_hex(v["entry"])))
            self.n_variants += 1
        self.file_entries = fe
        self.aliases = {}               # arquivo sem variantes -> arquivo com o mesmo codigo
        self.natural = {}               # arquivo -> entradas naturais (vazio sem os bytes do disco)
        ef = {}
        for f, es in fe.items():
            for e in es:
                ef.setdefault(e, set()).add(f)
        self.entry_files = {e: frozenset(s) for e, s in ef.items()}

    @classmethod
    def load(cls, path):
        path = Path(path)
        d = json.loads(path.read_text(encoding="utf-8"))
        files = [normalize_recipe(c["name"]) for c in d.get("image_coverage", [])]
        files += [normalize_recipe(x) for x in d.get("required_images", [])]
        return cls(d["variants"], files, sha256_file(path))

    @property
    def files(self):
        return sorted(self.file_entries)

    @property
    def n_entries(self):
        return len(self.entry_files)

    def files_of(self, addr):
        return self.entry_files.get(norm_addr(addr), frozenset())

    def canon(self, f):
        """O audit publica uma variante so para arquivos de codigo identico (PL10 e PL11, por
        exemplo, so diferem nos dados): o arquivo sem variantes conta no que as tem."""
        return self.aliases.get(f, f)

    def entries_of(self, f):
        return self.file_entries.get(self.canon(f), set())

    def natural_of(self, f):
        return self.natural.get(self.canon(f))

    def characters(self):
        """{'PL0C': (arq_P1, arq_P2)} para os pares presentes."""
        out = {}
        for f in self.file_entries:
            if f in self.aliases:
                continue
            m = PL_RE.match(f)
            if m and m.group(3) == "1":
                f2 = f"OVL2/PL{m.group(2)}_2.OVL"
                if f2 in self.file_entries:
                    out[f"PL{m.group(2)}"] = (f, f2)
        return dict(sorted(out.items()))

    def pair_report(self):
        """Confere P2 == P1 + 0x49A00 por personagem. -> (unidos, divergentes)."""
        ok, bad = {}, {}
        for ch, (f1, f2) in self.characters().items():
            e1 = {a + P2_DELTA for a in self.file_entries[f1]}
            e2 = self.file_entries[f2]
            if e1 == e2:
                ok[ch] = (f1, f2)
            else:
                bad[ch] = {"arquivos": [f1, f2], "so_no_P1_relocado": len(e1 - e2),
                           "so_no_P2": len(e2 - e1)}
        return ok, bad


# ------------------------------------------------------------------ arquivo residente pela RAM

PROBE_LEN = 64
JR_RA = 0x03E00008


def natural_entries(entries, base, data, code):
    """Entradas que o fluxo normal despacha: retorno de jal/jalr e inicio de funcao (comeco da
    faixa de codigo, ou logo depois de `jr ra` + delay slot, com padding zero no meio)."""
    def w(a):
        o = a - base
        return struct.unpack_from("<I", data, o)[0] if 0 <= o <= len(data) - 4 else None

    starts = {lo for lo, _ in code}
    lo0 = min(starts)
    out = set()
    for e in entries:
        i = w(e - 8)
        if e in starts:
            out.add(e)
        elif i is not None and (i >> 26 == 3 or (i >> 26 == 0 and i & 0x3F == 9)):
            out.add(e)
        else:
            p = e - 8
            while p > lo0 and w(p) != JR_RA and w(p + 4) == 0:
                p -= 4
            if w(p) == JR_RA:
                out.add(e)
    return out


class ResidentProbe:
    """Identifica o arquivo residente comparando trechos de CODIGO da RAM com o disco. Vale tambem
    depois de um savestate, que troca a RAM sem passar pelo log do CD.

    images: {arquivo: (base_ram, bytes do disco)}; code: {arquivo: [(lo, hi), ...]} em RAM."""

    def __init__(self, em, images, code):
        self.probes = {}                # endereco -> {bytes: {arquivos}}
        self.unresolved = []
        self.region = {}
        by_region = {}
        for f in images:
            if code.get(f):
                reg = region_of(code[f][0][0])
                self.region[f] = reg
                by_region.setdefault(reg, []).append(f)

        def at(f, a):
            base, data = images[f]
            o = a - base
            return data[o:o + PROBE_LEN] if 0 <= o <= len(data) - PROBE_LEN else None

        for files in by_region.values():
            groups = {}
            for f in sorted(files):
                sig = tuple((lo, hi, images[f][1][lo - images[f][0]:hi - images[f][0]])
                            for lo, hi in code[f])
                groups.setdefault(sig, []).append(f)
            heads = []
            for fs in groups.values():
                head = next((f for f in fs if em.file_entries.get(f)), fs[0])
                heads.append(head)
                for f in fs:
                    if f != head and not em.file_entries.get(f):
                        em.aliases[f] = head
            for f in heads:
                em.natural[f] = natural_entries(em.file_entries.get(f, ()), *images[f], code[f])

                def unique(a):
                    k = at(f, a)
                    return (k is not None and any(k) and
                            any(lo <= a and a + PROBE_LEN <= hi for lo, hi in code[f]) and
                            all(at(g, a) != k for g in heads if g != f))
                cands = [a for a in sorted(self.probes) if unique(a)]
                a = cands[0] if cands else next(
                    (x for lo, hi in code[f] for x in range(lo, hi - PROBE_LEN + 1, 0x40) if unique(x)), None)
                if a is None:
                    self.unresolved.append(f)
                    continue
                self.probes.setdefault(a, {}).setdefault(at(f, a), set()).add(f)

    def residents(self, read):
        """read(addr, n) -> bytes. Devolve regiao -> conjunto de arquivos presentes na RAM."""
        out = {}
        for a, keys in self.probes.items():
            for f in keys.get(read(a, PROBE_LEN), ()):
                out.setdefault(self.region[f], set()).add(f)
        return out


def load_bases(profile):
    """Perfil AOT (aot/overlays.json) -> {arquivo: endereco de RAM do inicio do arquivo}."""
    out = {}
    for im in json.loads(Path(profile).read_text(encoding="utf-8"))["images"]:
        if im["method"] == "fixed_address_files":
            out.update({f: int(im["load_addr"], 16) for f in im["files"]})
        elif im["method"] == "fixed_address_extents":
            out.update({e["file"]: int(e["base"], 16) for e in im["extents"]})
    return out


def load_code_ranges(code_map):
    """coverage/overlay_code_map.json -> {arquivo: [(lo, hi), ...]} em KSEG0."""
    d = json.loads(Path(code_map).read_text(encoding="utf-8"))["files"]
    return {f: [(norm_addr(int(lo, 16)), norm_addr(int(hi, 16))) for lo, hi in v["ranges"]]
            for f, v in d.items()}


# ------------------------------------------------------------------ consulta ao jogo

def check_runtime(send, em):
    """Recusa um jogo de outra build: os enderecos coincidem em parte e a atribuicao sairia errada."""
    r = send("overlay_static_entries", addr_lo=hx(QUERY_LO), addr_hi=hx(QUERY_HI), limit=0)
    if not isinstance(r, dict) or not r.get("ok"):
        raise OverlayNativeError(f"overlay_static_entries falhou: {r}")
    got = (int(r.get("entries", -1)), int(r.get("range_variants", -1)))
    if got != (em.n_entries, em.n_variants):
        raise OverlayNativeError(f"o jogo aberto nao e da build do audit: entradas/variantes {got}, "
                                 f"esperado {(em.n_entries, em.n_variants)}")


def query_hits(send, lo=QUERY_LO, hi=QUERY_HI, limit=QUERY_LIMIT):
    """{addr: hits} de todas as entradas com hits em [lo, hi). send(cmd, **kw) -> dict.
    Divide a faixa ao meio enquanto range_hit_entries exceder o que o comando devolve; a
    resposta nunca e truncada em silencio (erro se nao for possivel completar)."""
    r = send("overlay_static_entries", addr_lo=hx(lo), addr_hi=hx(hi), limit=limit)
    if not isinstance(r, dict) or not r.get("ok"):
        err = r.get("error") if isinstance(r, dict) else r
        raise OverlayNativeError(f"overlay_static_entries falhou: {err}")
    top = r.get("top") or []
    n = int(r.get("range_hit_entries", len(top)))
    if len(top) >= n:
        return {norm_addr(parse_hex(e["addr"])): int(e["hits"]) for e in top}
    mid = ((lo + hi) // 2) & ~3
    if hi - lo <= 4 or not (lo < mid < hi):
        raise OverlayNativeError(
            f"resposta incompleta em [{hx(lo)},{hx(hi)}): {len(top)} de {n} entradas")
    out = query_hits(send, lo, mid, limit)
    out.update(query_hits(send, mid, hi, limit))
    return out


# ------------------------------------------------------------------ resumo (compartilhado com merge)

def _pct(obs, total):
    return round(100.0 * obs / total, 2) if total else None


def build_summary(em, state, amb, marks, sem_arquivo, sha256):
    """state: {arquivo: {"obs": set(int), "hits": int, "atrib": {tipo: hits}}}."""
    arquivos, tot_obs, tot_hits = {}, 0, 0
    atrib_total = {"unica": 0, "residente": 0, "ambigua": 0}
    for f in em.files:
        if f in em.aliases:
            continue                    # contado no arquivo de codigo identico
        st = state.get(f, {"obs": set(), "hits": 0, "atrib": {}})
        total = len(em.entries_of(f))
        obs = sorted(st["obs"])
        nat = em.natural_of(f)
        arquivos[f] = {"entradas_total": total, "entradas_observadas": len(obs),
                       "percentual": _pct(len(obs), total), "hits": st["hits"],
                       "atribuicao": dict(sorted(st["atrib"].items())),
                       "naturais_total": len(nat) if nat is not None else None,
                       "naturais_observadas": len(nat & st["obs"]) if nat is not None else None,
                       "observadas": [hx(a) for a in obs]}
        tot_obs += len(obs)
        tot_hits += st["hits"]
        for k, v in st["atrib"].items():
            atrib_total[k] = atrib_total.get(k, 0) + v
    amb_hits = sum(v["hits"] for v in amb.values())
    atrib_total["ambigua"] = amb_hits
    unidos, divergentes = em.pair_report()
    pers = {}
    for ch, (f1, f2) in unidos.items():
        o = state.get(f1, {}).get("obs", set()) | {a - P2_DELTA for a in state.get(f2, {}).get("obs", set())}
        total = len(em.entries_of(f1))
        h = state.get(f1, {}).get("hits", 0) + state.get(f2, {}).get("hits", 0)
        nat = em.natural_of(f1)
        pers[ch] = {"arquivos": [f1, f2], "entradas_total": total, "entradas_observadas": len(o),
                    "naturais_total": len(nat) if nat is not None else None,
                    "naturais_observadas": len(nat & o) if nat is not None else None,
                    "percentual": _pct(len(o), total), "hits": h,
                    "observadas_p1": [hx(a) for a in sorted(o)]}
    return {
        "schema": SCHEMA, "audit_sha256": sha256,
        "audit": {"arquivos": len(em.files), "entradas": em.n_entries, "variantes": em.n_variants},
        "entradas_observadas_total": tot_obs, "hits_total": tot_hits,
        "atribuicao_total": atrib_total,
        "codigo_identico": dict(sorted(em.aliases.items())),
        "arquivos": arquivos, "personagens": pers,
        "personagens_nao_unidos": divergentes,
        "ambiguas": {"entradas": len(amb), "hits": amb_hits,
                     "lista": [{"addr": hx(a), "regiao": v["regiao"], "hits": v["hits"],
                                "candidatos": v["candidatos"]} for a, v in sorted(amb.items())]},
        "sem_arquivo": dict(sem_arquivo),
        "por_marca": {m: dict(sorted(d.items())) for m, d in marks.items()},
    }


# ------------------------------------------------------------------ rastreador

class NativeTracker:
    def __init__(self, entry_map):
        self.em = entry_map
        self.prev_hits = {}
        self.prev_res = None            # regiao -> frozenset; None antes do primeiro poll
        self.state = {}                 # arquivo -> {"obs", "hits", "atrib"}
        self.amb = {}                   # addr -> {"regiao","hits","candidatos"}
        self.marks = {}                 # marca -> {arquivo: entradas novas}
        self.sem_arquivo = {"entradas": 0, "hits": 0}
        self._sem = set()
        self.polls = 0

    def _st(self, f):
        return self.state.setdefault(f, {"obs": set(), "hits": 0, "atrib": {}})

    def progress(self, f):
        """(observadas, total) do arquivo."""
        return len(self.state.get(self.em.canon(f), {}).get("obs", ())), len(self.em.entries_of(f))

    def observed_total(self):
        return sum(len(s["obs"]) for s in self.state.values())

    def ingest(self, hits, residentes, frame=None, marca=None):
        """hits: {addr: cumulativo}; residentes: {regiao: arquivos}. Devolve os totais do poll."""
        cur_res = {r: frozenset(self.em.canon(f) for f in residentes.get(r, ())) for r, _, _ in REGIONS}
        novas, amb_novas, hits_novos = {}, 0, 0
        for raw, cur in hits.items():
            addr = norm_addr(raw)
            prev = self.prev_hits.get(addr, 0)
            delta = cur - prev if cur >= prev else cur      # contador menor = processo novo
            if delta <= 0:
                continue
            hits_novos += delta
            cands = self.em.files_of(addr)
            if not cands:
                self.sem_arquivo["hits"] += delta
                if addr not in self._sem:
                    self._sem.add(addr)
                    self.sem_arquivo["entradas"] += 1
                continue
            kind, f = None, None
            if len(cands) == 1:
                kind, f = "unica", next(iter(cands))
            elif self.prev_res is not None:
                reg = region_of(addr)
                rel = cands & (self.prev_res.get(reg, frozenset()) | cur_res.get(reg, frozenset()))
                if len(rel) == 1:
                    kind, f = "residente", next(iter(rel))
            if kind is None:
                a = self.amb.setdefault(addr, {"regiao": region_of(addr), "hits": 0,
                                               "candidatos": sorted(cands)})
                if a["hits"] == 0:
                    amb_novas += 1
                a["hits"] += delta
                continue
            st = self._st(f)
            st["hits"] += delta
            st["atrib"][kind] = st["atrib"].get(kind, 0) + delta
            if addr not in st["obs"]:
                st["obs"].add(addr)
                novas[f] = novas.get(f, 0) + 1
                m = self.marks.setdefault(marca or "(sem marca)", {})
                m[f] = m.get(f, 0) + 1
        self.prev_hits = {norm_addr(a): c for a, c in hits.items()}
        self.prev_res = cur_res
        self.polls += 1
        return {"novas": novas, "ambiguas_novas": amb_novas, "hits_novos": hits_novos,
                "observadas_total": self.observed_total(), "frame": frame}

    def summary(self):
        return build_summary(self.em, self.state, self.amb, self.marks, self.sem_arquivo, self.em.sha256)


# ------------------------------------------------------------------ merge de sessoes

def _find_summaries(paths):
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            c = [p / "resumo.json"] if (p / "resumo.json").is_file() else sorted(p.glob("*/resumo.json"))
            out += c
        else:
            out.append(p)
    return out


def merge_summaries(em, summaries, sources=()):
    """Une resumos `nativo` (ou resumo.json do coletor). Recusa audits diferentes."""
    shas = {s.get("audit_sha256") for s in summaries}
    if len(shas) > 1:
        raise OverlayNativeError(f"sha256 do audit difere entre as sessoes: {sorted(map(str, shas))}")
    sha = shas.pop() if shas else em.sha256
    if sha != em.sha256:
        raise OverlayNativeError(f"audit das sessoes ({sha}) difere do --audit ({em.sha256})")
    state, amb, sem = {}, {}, {"entradas": 0, "hits": 0}
    for s in summaries:
        for f, d in s["arquivos"].items():
            st = state.setdefault(f, {"obs": set(), "hits": 0, "atrib": {}})
            st["obs"] |= {parse_hex(x) for x in d["observadas"]}
            st["hits"] += d["hits"]
            for k, v in d.get("atribuicao", {}).items():
                st["atrib"][k] = st["atrib"].get(k, 0) + v
        for a in s.get("ambiguas", {}).get("lista", []):
            addr = parse_hex(a["addr"])
            e = amb.setdefault(addr, {"regiao": a["regiao"], "hits": 0, "candidatos": a["candidatos"]})
            e["hits"] += a["hits"]
        sem["entradas"] = max(sem["entradas"], s.get("sem_arquivo", {}).get("entradas", 0))
        sem["hits"] += s.get("sem_arquivo", {}).get("hits", 0)
    out = build_summary(em, state, amb, {}, sem, sha)
    for s in summaries:
        out["codigo_identico"].update(s.get("codigo_identico", {}))
    out["sessoes"] = [str(x) for x in sources]
    return out


def missing_report(em, merged):
    """Entradas naturais (ou todas, sem os bytes do disco) ainda nao observadas, por arquivo e por personagem (em enderecos do P1)."""
    obs = {f: {parse_hex(x) for x in d["observadas"]} for f, d in merged["arquivos"].items()}
    def want(f):
        nat = em.natural_of(f)
        return em.entries_of(f) if nat is None else nat

    files = {f: [hx(a) for a in sorted(want(f) - obs.get(f, set()))] for f in em.files if f not in em.aliases}
    pers = {}
    for ch, d in merged["personagens"].items():
        o = {parse_hex(x) for x in d["observadas_p1"]}
        pers[ch] = [hx(a) for a in sorted(want(d["arquivos"][0]) - o)]
    return {"audit_sha256": merged["audit_sha256"], "arquivos": files, "personagens": pers}


def format_table(merged):
    """Naturais (o que mede execucao) e, ao lado, todas as entradas compiladas."""
    lines = [f"{'arquivo/personagem':<22}{'naturais':>14}{'%':>8}{'todas':>14}"]

    def row(label, d):
        n, o = d.get("naturais_total"), d.get("naturais_observadas")
        nat = f"{o}/{n}" if n is not None else "-"
        lines.append(f"{label:<22}{nat:>14}{str(_pct(o, n) if n else '-'):>8}"
                     f"{str(d['entradas_observadas']) + '/' + str(d['entradas_total']):>14}")

    for f, d in merged["arquivos"].items():
        if d["entradas_total"] and not PL_RE.match(f):
            row(f, d)
    for ch, d in merged["personagens"].items():
        if d["entradas_total"]:
            row(ch + " (P1+P2)", d)
    for f in merged["personagens_nao_unidos"]:
        lines.append(f"{f}: P1/P2 nao batem com o deslocamento; nao unido")
    a = merged["ambiguas"]
    lines.append(f"ambiguas: {a['entradas']} entradas, {a['hits']} hits (nao contam como observadas)")
    return "\n".join(lines)


def cmd_merge(args):
    em = EntryMap.load(args.audit)
    if not args.no_disc:                # entradas naturais e arquivos de codigo identico vem do disco
        import bloco_b_collector as BC
        BC.build_probe(em, BC.build_iso())
    srcs = _find_summaries(args.inputs)
    if not srcs:
        raise OverlayNativeError("nenhum resumo encontrado")
    sums = []
    for p in srcs:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        d = d.get("nativo", d)
        if "arquivos" not in d:
            raise OverlayNativeError(f"{p}: sem secao `nativo`")
        sums.append(d)
    merged = merge_summaries(em, sums, srcs)
    Path(args.out).write_text(json.dumps(merged, indent=1, ensure_ascii=False), encoding="utf-8")
    if args.missing:
        Path(args.missing).write_text(json.dumps(missing_report(em, merged), indent=1), encoding="utf-8")
    print(format_table(merged))
    print(f"soma de {len(sums)} sessao(oes) -> {args.out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("merge", help="soma resumos de sessoes")
    m.add_argument("--audit", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--missing", help="grava as entradas ainda nao observadas")
    m.add_argument("--no-disc", action="store_true", help="nao le o disco (sem separar as naturais)")
    m.add_argument("inputs", nargs="+", help="resumo.json ou pasta de sessao")
    args = ap.parse_args(argv)
    try:
        return cmd_merge(args)
    except (OverlayNativeError, OSError, ValueError, KeyError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
