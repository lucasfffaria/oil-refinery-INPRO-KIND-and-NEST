#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mctal_reader.py -- minimal, robust reader of MCTAL files (MCNP5/6).

read_mctal(path) -> dict(nps=..., title=..., tallies={num: Tally})
Tally.vals / Tally.errs : numpy arrays with axes (f, d, u, s, m, c, e, t)
Tally.bins              : dict with the bin limits of each axis in the file
Tally.nbins             : dict with the number of bins (0 in the file -> 1)

For point detectors (F5) the d axis has 2 bins: [0] total, [1] uncollided
("direct"), unless the F5 card has the ND option.
"""
import re
from pathlib import Path

import numpy as np

AXES = ["f", "d", "u", "s", "m", "c", "e", "t"]
_num = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


class Tally:
    def __init__(self, num):
        self.num = num
        self.nbins = {}
        self.flags = {}
        self.bins = {}
        self.vals = None
        self.errs = None
        self.tfc = []

    def shape(self):
        return tuple(max(1, self.nbins.get(a, 0)) for a in AXES)

    def __repr__(self):
        return f"<Tally {self.num} shape={self.shape()}>"


def _floats(tokens):
    out = []
    for t in tokens:
        try:
            out.append(float(t))
        except ValueError:
            # formats such as 1.234-100 (exponent without 'E')
            m = re.match(r"^([+-]?\d*\.?\d+)([+-]\d+)$", t)
            if m:
                out.append(float(m.group(1)) * 10 ** int(m.group(2)))
            else:
                raise
    return out


def read_mctal(path):
    lines = Path(path).read_text(errors="replace").splitlines()
    head = lines[0].split()
    nps = None
    for tok in reversed(head[:-1]):
        if tok.isdigit():
            nps = int(tok)
            break
    try:
        nps = int(head[-2])
    except (ValueError, IndexError):
        pass
    out = dict(nps=nps, title=lines[1].strip() if len(lines) > 1 else "",
               tallies={})
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        if ln.startswith("tally"):
            t = Tally(int(ln.split()[1]))
            i += 1
            # skip the particle list / FC comments up to the 'f' line
            while i < n and not re.match(r"^f\s+\d+", lines[i]):
                i += 1
            # axes
            for ax in AXES:
                m = re.match(r"^(%s)([tc]?)\s+(\d+)\s*(.*)$" % ax, lines[i])
                if not m:
                    raise ValueError(f"MCTAL: axis '{ax}' expected at line "
                                     f"{i + 1}: {lines[i]!r}")
                t.flags[ax] = m.group(2)
                t.nbins[ax] = int(m.group(3))
                vals = m.group(4).split()
                i += 1
                # continuation lines with numbers (bin lists)
                while i < n:
                    nxt = lines[i]
                    first = nxt.split()[0] if nxt.split() else ""
                    if (re.match(r"^[a-z]", nxt) or not first):
                        break
                    vals += nxt.split()
                    i += 1
                t.bins[ax] = _floats(vals) if vals else []
            # values
            assert lines[i].startswith("vals"), lines[i]
            i += 1
            data = []
            while i < n and not lines[i].startswith("tfc"):
                data += lines[i].split()
                i += 1
            arr = np.array(_floats(data))
            vals, errs = arr[0::2], arr[1::2]
            shp = t.shape()
            if vals.size != int(np.prod(shp)):
                raise ValueError(f"tally {t.num}: {vals.size} values, "
                                 f"expected {np.prod(shp)} for {shp}")
            t.vals = vals.reshape(shp)
            t.errs = errs.reshape(shp)
            # tfc
            if i < n and lines[i].startswith("tfc"):
                ntfc = int(lines[i].split()[1])
                i += 1
                for _ in range(ntfc):
                    if i < n:
                        t.tfc.append(_floats(lines[i].split()))
                        i += 1
            out["tallies"][t.num] = t
        else:
            i += 1
    return out


def detector_results(mctal, tnum):
    """For a detector tally without energy bins: returns (total, err,
    uncollided, err_unc) as arrays of shape (n_detectors,)."""
    t = mctal["tallies"][tnum]
    v = t.vals.reshape(t.shape()[0], t.shape()[1], -1)[:, :, -1]
    e = t.errs.reshape(t.shape()[0], t.shape()[1], -1)[:, :, -1]
    tot, etot = v[:, 0], e[:, 0]
    if v.shape[1] > 1:
        unc, eunc = v[:, 1], e[:, 1]
    else:
        unc = np.full_like(tot, np.nan)
        eunc = np.full_like(tot, np.nan)
    return tot, etot, unc, eunc


def detector_spectra(mctal, tnum):
    """For a detector tally with energy bins: (ebins, vals, errs) with
    vals.shape = (n_detectors, n_ebins) of the total component (d=0)."""
    t = mctal["tallies"][tnum]
    shp = t.shape()
    v = t.vals.reshape(shp[0], shp[1], -1, shp[6], shp[7])[:, 0, -1, :, -1]
    e = t.errs.reshape(shp[0], shp[1], -1, shp[6], shp[7])[:, 0, -1, :, -1]
    return np.array(t.bins.get("e", [])), v, e


if __name__ == "__main__":
    import sys
    m = read_mctal(sys.argv[1])
    print("nps =", m["nps"])
    for k, t in m["tallies"].items():
        print(k, t, {a: t.nbins[a] for a in AXES})
