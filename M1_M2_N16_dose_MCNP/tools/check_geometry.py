#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_geometry.py
=================
Independent checker (no MCNP) of the CSG geometry of the generated decks.
Reads the cells and surfaces of the MCNP deck (types PX, PY, PZ, C/X, CZ),
samples random points and checks that each point of the world belongs to
EXACTLY one cell (no overlap and no gap).  It also checks that:
  - the points sampled from the source (SDEF) fall in the declared CEL cell;
  - the F5/F15 detectors are in the outside air (cell 2).

Usage: python tools/check_geometry.py decks/prod/T_HP_Rv60.i [--n 400000]
       python tools/check_geometry.py --all
Requires numpy.
"""
import argparse
import re
import sys
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------- reading
def logical_lines(block):
    """Joins continuation lines (>=5 leading spaces), strips '$' comments."""
    out = []
    for raw in block:
        line = raw.split("$")[0].rstrip()
        if not line.strip():
            continue
        if re.match(r"^\s{0,4}[cC](\s|$)", line):
            continue
        if line.startswith("     ") and out:
            out[-1] += " " + line.strip()
        else:
            out.append(line.strip())
    return out


def read_deck(path):
    text = Path(path).read_text(encoding="ascii", errors="replace")
    lines = text.replace("\r\n", "\n").split("\n")
    blocks, cur = [], []
    for ln in lines[1:]:
        if ln.strip() == "":
            blocks.append(cur)
            cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    cells_raw, surfs_raw, data_raw = blocks[0], blocks[1], blocks[2]
    return logical_lines(cells_raw), logical_lines(surfs_raw), \
        logical_lines(data_raw)


def parse_surfaces(lines):
    surfs = {}
    for ln in lines:
        t = ln.split()
        sid = int(t[0])
        kind = t[1].upper()
        vals = [float(v) for v in t[2:]]
        surfs[sid] = (kind, vals)
    return surfs


def surf_value(kind, v, x, y, z):
    if kind == "PX":
        return x - v[0]
    if kind == "PY":
        return y - v[0]
    if kind == "PZ":
        return z - v[0]
    if kind == "C/X":
        return (y - v[0]) ** 2 + (z - v[1]) ** 2 - v[2] ** 2
    if kind == "C/Y":
        return (x - v[0]) ** 2 + (z - v[1]) ** 2 - v[2] ** 2
    if kind == "C/Z":
        return (x - v[0]) ** 2 + (y - v[1]) ** 2 - v[2] ** 2
    if kind == "CZ":
        return x ** 2 + y ** 2 - v[0] ** 2
    if kind == "CX":
        return y ** 2 + z ** 2 - v[0] ** 2
    if kind == "SO":
        return x ** 2 + y ** 2 + z ** 2 - v[0] ** 2
    raise ValueError("unsupported surface: " + kind)


def tokenize(expr):
    return re.findall(r"\(|\)|:|[+-]?\d+", expr)


class Parser:
    """Grammar: expr := term (':' term)* ; term := factor+ ;
    factor := '(' expr ')' | signed integer."""

    def __init__(self, tokens):
        self.t, self.i = tokens, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def expr(self):
        node = ("and", [self.term()])
        terms = [node]
        while self.peek() == ":":
            self.i += 1
            terms.append(("and", [self.term()]))
        return ("or", terms) if len(terms) > 1 else node

    def term(self):
        facs = []
        while self.peek() not in (None, ":", ")"):
            facs.append(self.factor())
        return ("and", facs)

    def factor(self):
        tok = self.peek()
        if tok == "(":
            self.i += 1
            node = self.expr()
            assert self.peek() == ")", "unbalanced parenthesis"
            self.i += 1
            return node
        self.i += 1
        return ("s", int(tok))


def evaluate(node, sv):
    kind = node[0]
    if kind == "s":
        s = node[1]
        return sv[abs(s)] > 0 if s > 0 else sv[abs(s)] < 0
    if kind == "and":
        out = None
        for n in node[1]:
            r = evaluate(n, sv)
            out = r if out is None else (out & r)
        return out
    if kind == "or":
        out = None
        for n in node[1]:
            r = evaluate(n, sv)
            out = r if out is None else (out | r)
        return out
    raise ValueError(kind)


def parse_cells(lines):
    cells = {}
    for ln in lines:
        t = ln.split()
        cid = int(t[0])
        if t[1] == "0":
            rest = t[2:]
            mat, rho = 0, None
        else:
            mat, rho = int(t[1]), float(t[2])
            rest = t[3:]
        geo = []
        params = []
        for tok in rest:
            if "=" in tok or tok.lower().startswith("imp"):
                params.append(tok)
            else:
                geo.append(tok)
        expr = " ".join(geo)
        tree = Parser(tokenize(expr)).expr()
        imp = 1
        for p in params:
            if p.lower().startswith("imp"):
                imp = float(p.split("=")[1])
        cells[cid] = dict(mat=mat, rho=rho, expr=expr, tree=tree, imp=imp)
    return cells


# ---------------------------------------------------------------- tests
def membership(cells, surfs, x, y, z):
    sv = {sid: surf_value(k, v, x, y, z) for sid, (k, v) in surfs.items()}
    return {cid: evaluate(c["tree"], sv) for cid, c in cells.items()}


def check_points(cells, surfs, pts, label):
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    m = membership(cells, surfs, x, y, z)
    count = np.zeros(len(x), dtype=int)
    for cid in m:
        count += m[cid].astype(int)
    n_gap = int((count == 0).sum())
    n_ovl = int((count > 1).sum())
    ok = n_gap == 0 and n_ovl == 0
    msg = f"  [{label}] {len(x):,} points: gaps={n_gap:,}, overlaps={n_ovl:,}"
    if not ok:
        bad = np.where(count != 1)[0][:5]
        for b in bad:
            inside = [cid for cid in m if m[cid][b]]
            msg += f"\n     e.g. ({x[b]:.1f},{y[b]:.1f},{z[b]:.1f}) in {inside}"
    return ok, msg


def sample_box(rng, n, lo, hi):
    lo, hi = np.array(lo, float), np.array(hi, float)
    return lo + (hi - lo) * rng.random((n, 3))


def surface_jitter_points(rng, surfs, n_per, span):
    """Points within +-0.01 cm of each plane, inside the box 'span'."""
    pts = []
    (x0, x1), (y0, y1), (z0, z1) = span
    for sid, (k, v) in surfs.items():
        if k not in ("PX", "PY", "PZ"):
            continue
        p = sample_box(rng, n_per, (x0, y0, z0), (x1, y1, z1))
        idx = {"PX": 0, "PY": 1, "PZ": 2}[k]
        for eps in (-0.01, 0.01):
            q = p.copy()
            q[:, idx] = v[0] + eps
            pts.append(q)
    return np.vstack(pts)


def parse_sdef(data_lines):
    sd = {}
    dists = {}
    for ln in data_lines:
        u = ln.upper()
        if u.startswith("SDEF"):
            for tok in re.findall(r"(\w+)=([^=]+?)(?=\s+\w+=|$)", ln[4:]):
                sd[tok[0].upper()] = tok[1].strip()
        m = re.match(r"^(SI|SP)(\d+)\s+(.*)$", ln, re.I)
        if m:
            dists.setdefault(int(m.group(2)), {})[m.group(1).upper()] = \
                m.group(3).split()
    return sd, dists


def sample_sdef(rng, sd, dists, n):
    """Samples points of cylindrical sources (POS/AXS/RAD/EXT) as MCNP does."""
    if "RAD" not in sd or "AXS" not in sd:
        return None
    def dist_vals(key):
        num = int(sd[key].strip().upper().lstrip("D"))
        return dists[num]
    rad = [float(v) for v in dist_vals("RAD")["SI"]]
    ext = [float(v) for v in dist_vals("EXT")["SI"]]
    if sd["POS"].upper().startswith("D"):
        si = dist_vals("POS")["SI"]
        vals = [float(v) for v in si[1:]]
        poss = np.array(vals).reshape(-1, 3)
    else:
        poss = np.array([[float(v) for v in sd["POS"].split()]])
    axs = np.array([float(v) for v in sd["AXS"].split()])
    assert np.allclose(axs, [1, 0, 0]), "the checker only handles AXS=1 0 0"
    k = rng.integers(0, len(poss), n)
    r = np.sqrt(rng.uniform(rad[0] ** 2, rad[1] ** 2, n))
    th = rng.uniform(0, 2 * np.pi, n)
    e = rng.uniform(ext[0], ext[1], n)
    p = poss[k].copy()
    p[:, 0] += e
    p[:, 1] += r * np.cos(th)
    p[:, 2] += r * np.sin(th)
    return p


def parse_detectors(data_lines):
    dets = []
    for ln in data_lines:
        m = re.match(r"^F(\d*5):P\s+(.*)$", ln, re.I)
        if m:
            v = [float(t) for t in m.group(2).split()]
            for i in range(0, len(v), 4):
                dets.append((int(m.group(1)), v[i], v[i + 1], v[i + 2]))
    return dets


def check_deck(path, n=400000, seed=1):
    rng = np.random.default_rng(seed)
    cl, sl, dl = read_deck(path)
    surfs = parse_surfaces(sl)
    cells = parse_cells(cl)
    ok_all = True
    print(f"== {Path(path).name}: {len(cells)} cells, {len(surfs)} surfaces")
    regions = [
        ("plant", (-3700, -2000, -120), (3700, 4000, 3000), n),
        ("cavity", (-3500, -1200, 1250), (-700, 1200, 2250), n // 2),
        ("PST building", (-1400, 2300, -50), (1400, 3900, 1200), n // 4),
        ("world", (-250000, -250000, -100), (250000, 250000, 150000), n // 4),
    ]
    for label, lo, hi, nn in regions:
        pts = sample_box(rng, nn, lo, hi)
        if label == "world":   # keep only the points inside the world cylinder
            pts = pts[pts[:, 0] ** 2 + pts[:, 1] ** 2 < 249999.0 ** 2]
        ok, msg = check_points(cells, surfs, pts, label)
        ok_all &= ok
        print(msg)
    pts = surface_jitter_points(rng, surfs, 3000,
                                ((-3700, 3700), (-2000, 4000), (-90, 3000)))
    ok, msg = check_points(cells, surfs, pts, "near the planes")
    ok_all &= ok
    print(msg)

    sd, dists = parse_sdef(dl)
    if "CEL" in sd and "RAD" in sd:
        p = sample_sdef(rng, sd, dists, 50000)
        cel = int(sd["CEL"])
        m = membership(cells, surfs, p[:, 0], p[:, 1], p[:, 2])
        frac = m[cel].mean()
        print(f"  [source] {len(p):,} points sampled; fraction inside cell "
              f"CEL={cel}: {frac:.4f}")
        ok_all &= frac > 0.999
    dets = parse_detectors(dl)
    if dets:
        x = np.array([d[1] for d in dets])
        y = np.array([d[2] for d in dets])
        z = np.array([d[3] for d in dets])
        m = membership(cells, surfs, x, y, z)
        in_air = m[2].all()
        print(f"  [detectors] {len(dets)} points; all in the outside air "
              f"(cell 2): {bool(in_air)}")
        ok_all &= bool(in_air)
    print("  RESULT:", "OK" if ok_all else "*** PROBLEM ***")
    return ok_all


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decks", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--n", type=int, default=400000)
    a = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    decks = a.decks
    if a.all:
        decks = sorted(str(p) for p in (root / "decks").rglob("*.i"))
    bad = [d for d in decks if not check_deck(d, a.n)]
    print("\nDecks with problems:", bad if bad else "none")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
