#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_decks.py
=================
Generates the MCNP6.3 inputs (MODE P) of the co-location study of an SMR (BWR,
direct cycle) next to a refinery: direct + skyshine N-16 dose from the turbine
building (TB) and from the "process steam transformer" (PST, the reboiler that
separates the nuclear steam from the steam delivered to the refinery).

Outputs (relative to the package folder):
  decks/prod/<case>.i      -> production cases (N-16 source, F5/F15 tallies)
  decks/geotest/G_<var>.i  -> geometry tests (VOID + volumetric source)
  decks/case_list.json     -> metadata of each case (read by the campaign
                              script and by the post-processing)

MCNP units: cm, MeV, g/cm3.  F5 result with DE/DF (ICRP-74 H*(10)
in pSv.cm2): pSv per SOURCE PHOTON.  To convert to dose per N-16 decay,
multiply by PHOTONS_PER_DECAY (sum of the intensities below).

The comment cards, cell and material descriptions and FC cards written into
the decks are in Portuguese; they are kept exactly as in the decks that were
run.

Usage:  python tools/generate_decks.py            (generates everything)
        python tools/generate_decks.py --nps 5e8  (changes the default NPS)
"""
import argparse
import json
import math
from pathlib import Path

# --------------------------------------------------------------------------
# Nuclear and dosimetry data
# --------------------------------------------------------------------------
# Gamma lines of the N-16 beta decay (ENSDF, NNDC; T1/2 = 7.13 s).
# Absolute intensity per decay.
N16_LINES = [
    (6.12863, 0.670),
    (7.11515, 0.049),
    (2.74150, 0.0082),
    (2.82220, 0.0013),
    (1.75490, 0.00121),
    (8.86930, 0.00076),
    (1.95470, 0.00038),
    (6.91550, 0.00038),
]
PHOTONS_PER_DECAY = sum(p for _, p in N16_LINES)   # ~0.7312
N16_HALF_LIFE_S = 7.13

# ICRP-74 (1996), photons: H*(10)/Phi in pSv.cm2
ICRP74_E = [0.010, 0.015, 0.020, 0.030, 0.040, 0.050, 0.060, 0.080, 0.100,
            0.150, 0.200, 0.300, 0.400, 0.500, 0.600, 0.800, 1.000, 1.500,
            2.000, 3.000, 4.000, 5.000, 6.000, 8.000, 10.00]
ICRP74_H = [0.061, 0.83, 1.05, 0.81, 0.64, 0.55, 0.51, 0.53, 0.61,
            0.89, 1.20, 1.80, 2.38, 2.93, 3.44, 4.38, 5.20, 6.90,
            8.60, 11.1, 13.4, 15.5, 17.6, 21.6, 25.6]

# Energy bins of the spectra (F15), MeV (upper bounds)
SPEC_BINS = [0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60, 0.80,
             1.00, 1.25, 1.50, 2.00, 2.50, 3.00, 4.00, 5.00, 6.00, 6.20,
             7.00, 7.20, 9.00]

# --------------------------------------------------------------------------
# Materials (mass fractions; elemental ZAIDs -> photoatomic tables)
# --------------------------------------------------------------------------
MATERIALS = {
    1: ("Ar seco, nivel do mar (PNNL-15870)",
        [(6000, 0.000124), (7000, 0.755268), (8000, 0.231781),
         (18000, 0.012827)]),
    2: ("Concreto comum NIST, 2.30 g/cm3 (PNNL-15870)",
        [(1000, 0.022100), (6000, 0.002484), (8000, 0.574930),
         (11000, 0.015208), (12000, 0.001266), (13000, 0.019953),
         (14000, 0.304627), (19000, 0.010045), (20000, 0.042951),
         (26000, 0.006435)]),
    3: ("Solo generico, 1.60 g/cm3",
        [(1000, 0.010), (8000, 0.510), (11000, 0.010), (12000, 0.012),
         (13000, 0.070), (14000, 0.300), (19000, 0.020), (20000, 0.030),
         (26000, 0.038)]),
    4: ("Aco carbono", [(26000, 0.985), (6000, 0.005), (25000, 0.010)]),
    5: ("Interior turbina AP homogeneizado (Fe + vapor)",
        [(26000, 0.9816), (1000, 0.00206), (8000, 0.01634)]),
    6: ("Interior MSR / turbina BP homogeneizado (Fe + vapor)",
        [(26000, 0.98039), (1000, 0.00219), (8000, 0.01742)]),
    7: ("Gerador homogeneizado (aco)", [(26000, 0.985), (6000, 0.005),
                                        (25000, 0.010)]),
    8: ("Feixe tubular do PST homogeneizado (Fe + agua/vapor)",
        [(26000, 0.76), (1000, 0.02686), (8000, 0.21314)]),
    9: ("Agua / vapor (H2O)", [(1000, 0.111894), (8000, 0.888106)]),
    10: ("Interior turbina BP homogeneizado (Fe + vapor)",
         [(26000, 0.98039), (1000, 0.00219), (8000, 0.01742)]),
}
RHO = {"air": 0.001205, "concrete": 2.30, "soil": 1.60, "steel": 7.85,
       "hp_mix": 0.815, "msr_mix": 0.255, "lp_mix": 0.102,
       "pst_mix": 1.30, "ms_steam": 0.037, "generator": 3.0}

# --------------------------------------------------------------------------
# Reference geometry (cm).  Origin: center of the turbine building (TB) at
# ground level; x = turbine-generator axis; +y = refinery side.
# --------------------------------------------------------------------------
G = {
    "world_r": 250000.0, "world_ztop": 150000.0, "soil_zbot": -100.0,
    # Turbine building (envelope)
    "tb_x": (-3500.0, 3500.0), "tb_y": (-1750.0, 1750.0), "tb_h": 2800.0,
    "tb_wall": 30.0,
    "roof_L": 1.0,     # light roof: 1 cm of steel (metal sheeting)
    "roof_H": 30.0,    # heavy roof: 30 cm of concrete
    "slab_z": (1200.0, 1300.0),             # operating floor (concrete)
    # Shielded N-16 cavity (HP turbine + MSRs + steam lines)
    "cav_x": (-3300.0, -900.0), "cav_y": (-1000.0, 1000.0),
    "cav_z": (1300.0, 2100.0),
    # HP turbine (x axis)
    "hp_x": (-2500.0, -1700.0), "hp_yc": 0.0, "hp_zc": 1650.0,
    "hp_r_rotor": 50.0, "hp_r_in": 135.0, "hp_r_out": 150.0,
    # MSRs (2 vessels)
    "msr_x": (-3100.0, -1500.0), "msr_yc": 650.0, "msr_zc": 1650.0,
    "msr_r_in": 156.0, "msr_r_out": 160.0,
    # Main-steam lines inside the TB (2 pipes, ID 50 cm)
    "msl_x": (-3300.0, -2500.0), "msl_yc": 320.0, "msl_zc": 1450.0,
    "msl_r_in": 25.0, "msl_r_out": 28.5,
    # LP turbine (+ crossaround), outside the cavity
    "lp_x": (200.0, 2200.0), "lp_yc": 0.0, "lp_zc": 1650.0,
    "lp_r_in": 276.0, "lp_r_out": 280.0,
    # Generator (passive shielding)
    "gen_x": (2400.0, 3200.0), "gen_r": 160.0,
    # PST building (+y side, between the TB and the refinery)
    "pstb_x": (-1200.0, 1200.0), "pstb_y": (2500.0, 3700.0),
    "pstb_z": (0.0, 1000.0),
    "pst_x": (-900.0, 900.0), "pst_yc": 3100.0, "pst_zc": 380.0,
    "pst_r_in": 174.0, "pst_r_out": 180.0,
}

# Receptors (F5 point detectors).  Distances in meters.
Y_REF_PLUS = 3850.0      # beyond the outermost PST building face (+y), cm
D_PLUS = [25, 50, 75, 100, 150, 200, 300, 400, 500, 700, 1000, 1500]
D_SIDE = [25, 50, 100, 200, 300, 500, 700, 1000]
D_ELEV = [100, 200, 300, 500]
Z_REC = 100.0            # 1 m above ground
Z_ELEV = 3000.0          # 30 m (refinery tower platforms)
R0_DET = 50.0            # detector exclusion radius (cm)
D_SPEC = [50, 100, 200, 500, 1000]


def receptor_list():
    """Receptor list: (label, line, d_m, x, y, z, d_TB_m, d_PSTB_m)."""
    tb_x1, tb_y0, tb_y1 = G["tb_x"][1], G["tb_y"][0], G["tb_y"][1]
    recs = []
    for d in D_PLUS:
        y = Y_REF_PLUS + 100.0 * d
        recs.append(("Y+%04d" % d, "+y", d, 0.0, y, Z_REC,
                     (y - tb_y1) / 100.0, float(d)))
    for d in D_SIDE:
        y = tb_y0 - 100.0 * d
        recs.append(("Y-%04d" % d, "-y", d, 0.0, y, Z_REC, float(d), None))
    for d in D_SIDE:
        x = tb_x1 + 100.0 * d
        recs.append(("X+%04d" % d, "+x", d, x, 0.0, Z_REC, float(d), None))
    for d in D_ELEV:
        y = Y_REF_PLUS + 100.0 * d
        recs.append(("E+%04d" % d, "+y@30m", d, 0.0, y, Z_ELEV,
                     (y - tb_y1) / 100.0, float(d)))
    return recs


def spec_receptors():
    return [("S+%04d" % d, d, 0.0, Y_REF_PLUS + 100.0 * d, Z_REC)
            for d in D_SPEC]


# --------------------------------------------------------------------------
# CSG geometry builder (planes + cylinders, no duplicate surfaces)
# --------------------------------------------------------------------------
def fnum(v):
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.4f" % v).rstrip("0").rstrip(".")


class Geo:
    def __init__(self):
        self.surfs = {}
        self.order = []
        self.cells = []

    def s(self, kind, *vals):
        key = (kind,) + tuple(round(float(v), 4) for v in vals)
        if key not in self.surfs:
            sid = len(self.order) + 1
            self.surfs[key] = sid
            self.order.append((sid, kind + " " + " ".join(fnum(v) for v in vals)))
        return self.surfs[key]

    # solids = lists of signed integers (surface sense)
    def box(self, x, y, z):
        return [+self.s("PX", x[0]), -self.s("PX", x[1]),
                +self.s("PY", y[0]), -self.s("PY", y[1]),
                +self.s("PZ", z[0]), -self.s("PZ", z[1])]

    def cylx(self, x, yc, zc, r):
        return [-self.s("C/X", yc, zc, r),
                +self.s("PX", x[0]), -self.s("PX", x[1])]

    @staticmethod
    def ins(solid):
        return " ".join(str(v) for v in solid)

    @staticmethod
    def comp(solid):
        return "(" + ":".join(str(-v) for v in solid) + ")"

    def cell(self, cid, mat, rho, expr, comment, imp=1):
        self.cells.append((cid, mat, rho, expr, imp, comment))


def wrap(text, first_indent="", cont_indent="     ", width=78):
    words = text.split()
    lines, cur = [], first_indent
    for w in words:
        if len(cur) + len(w) + 1 > width and cur.strip():
            lines.append(cur.rstrip())
            cur = cont_indent
        cur += w + " "
    if cur.strip():
        lines.append(cur.rstrip())
    return lines


# --------------------------------------------------------------------------
# Plant geometry (TB + cavity + PSTB) and geometry of the verification case
# --------------------------------------------------------------------------
def build_plant(var):
    """var: dict with Rv, Wv (cavity), roof ('L'|'H'), Rp, Wp (PST building).
    Optional keys (sensitivity cases): tbw (TB wall, cm),
    lp_rho (density of the LP turbine interior), pst_rho (PST tube bundle)."""
    g = Geo()
    Rv, Wv, Rp, Wp = var["Rv"], var["Wv"], var["Rp"], var["Wp"]
    t_roof = G["roof_L"] if var["roof"] == "L" else G["roof_H"]
    roof_mat, roof_rho = (4, RHO["steel"]) if var["roof"] == "L" \
        else (2, RHO["concrete"])

    R, ztop, zbot = G["world_r"], G["world_ztop"], G["soil_zbot"]
    cz = g.s("CZ", R)
    p_zbot, p_z0, p_ztop = g.s("PZ", zbot), g.s("PZ", 0.0), g.s("PZ", ztop)

    tbx, tby, H = G["tb_x"], G["tb_y"], G["tb_h"]
    tw = var.get("tbw", G["tb_wall"])
    TB_outer = g.box(tbx, tby, (0.0, H + t_roof))
    TB_wallbox = g.box(tbx, tby, (0.0, H))
    TB_roof = g.box(tbx, tby, (H, H + t_roof))
    inx, iny = (tbx[0] + tw, tbx[1] - tw), (tby[0] + tw, tby[1] - tw)
    TB_inner = g.box(inx, iny, (0.0, H))
    s0, s1 = G["slab_z"]
    LowHall = g.box(inx, iny, (0.0, s0))
    Slab = g.box(inx, iny, (s0, s1))
    UpHall = g.box(inx, iny, (s1, H))

    cx, cy, cz_ = G["cav_x"], G["cav_y"], G["cav_z"]
    VaultOuter = g.box((cx[0] - Wv, cx[1] + Wv), (cy[0] - Wv, cy[1] + Wv),
                       (cz_[0], cz_[1] + Rv))
    Cavity = g.box(cx, cy, cz_)

    HP_out = g.cylx(G["hp_x"], G["hp_yc"], G["hp_zc"], G["hp_r_out"])
    HP_in = g.cylx(G["hp_x"], G["hp_yc"], G["hp_zc"], G["hp_r_in"])
    HP_rot = g.cylx(G["hp_x"], G["hp_yc"], G["hp_zc"], G["hp_r_rotor"])
    MSR = []
    for sgn in (+1, -1):
        yc = sgn * G["msr_yc"]
        MSR.append((g.cylx(G["msr_x"], yc, G["msr_zc"], G["msr_r_out"]),
                    g.cylx(G["msr_x"], yc, G["msr_zc"], G["msr_r_in"])))
    MSL = []
    for sgn in (+1, -1):
        yc = sgn * G["msl_yc"]
        MSL.append((g.cylx(G["msl_x"], yc, G["msl_zc"], G["msl_r_out"]),
                    g.cylx(G["msl_x"], yc, G["msl_zc"], G["msl_r_in"])))
    LP_out = g.cylx(G["lp_x"], G["lp_yc"], G["lp_zc"], G["lp_r_out"])
    LP_in = g.cylx(G["lp_x"], G["lp_yc"], G["lp_zc"], G["lp_r_in"])
    GEN = g.cylx(G["gen_x"], 0.0, G["lp_zc"], G["gen_r"])

    px, py, pz = G["pstb_x"], G["pstb_y"], G["pstb_z"]
    PSTB_outer = g.box((px[0] - Wp, px[1] + Wp), (py[0] - Wp, py[1] + Wp),
                       (pz[0], pz[1] + Rp))
    PSTB_cav = g.box(px, py, pz)
    PST_out = g.cylx(G["pst_x"], G["pst_yc"], G["pst_zc"], G["pst_r_out"])
    PST_in = g.cylx(G["pst_x"], G["pst_yc"], G["pst_zc"], G["pst_r_in"])

    I, C = g.ins, g.comp
    # World
    g.cell(1, 3, RHO["soil"], f"-{cz} {p_zbot} -{p_z0}", "solo (z de -1 a 0 m)")
    g.cell(2, 1, RHO["air"],
           f"-{cz} {p_z0} -{p_ztop} {C(TB_outer)} {C(PSTB_outer)}",
           "ar externo (receptores aqui)")
    g.cell(3, 0, None, f"{cz}:-{p_zbot}:{p_ztop}", "fora do mundo", imp=0)
    # Turbine building
    g.cell(10, 2, RHO["concrete"], f"{I(TB_wallbox)} {C(TB_inner)}",
           "paredes da TB (%s cm concreto)" % fnum(tw))
    g.cell(11, roof_mat, roof_rho, I(TB_roof),
           "cobertura da TB (%s)" % ("1 cm aco" if var["roof"] == "L"
                                     else "30 cm concreto"))
    g.cell(12, 1, RHO["air"], I(LowHall), "TB inferior (ar)")
    g.cell(13, 2, RHO["concrete"], I(Slab), "piso de operacao (1 m concreto)")
    g.cell(14, 1, RHO["air"],
           f"{I(UpHall)} {C(VaultOuter)} {C(LP_out)} {C(GEN)}",
           "salao da turbina (ar)")
    g.cell(20, 2, RHO["concrete"], f"{I(VaultOuter)} {C(Cavity)}",
           "blindagem da cavidade N-16 (paredes Wv, teto Rv)")
    g.cell(21, 1, RHO["air"],
           f"{I(Cavity)} {C(HP_out)} {C(MSR[0][0])} {C(MSR[1][0])} "
           f"{C(MSL[0][0])} {C(MSL[1][0])}", "ar da cavidade")
    g.cell(30, 4, RHO["steel"], f"{I(HP_out)} {C(HP_in)}", "carcaca turbina AP")
    g.cell(31, 5, RHO["hp_mix"], f"{I(HP_in)} {C(HP_rot)}",
           "FONTE: caminho de vapor da turbina AP")
    g.cell(32, 4, RHO["steel"], I(HP_rot), "rotor turbina AP")
    g.cell(40, 4, RHO["steel"], f"{I(MSR[0][0])} {C(MSR[0][1])}", "casco MSR 1")
    g.cell(41, 4, RHO["steel"], f"{I(MSR[1][0])} {C(MSR[1][1])}", "casco MSR 2")
    g.cell(42, 6, RHO["msr_mix"], f"({I(MSR[0][1])}):({I(MSR[1][1])})",
           "FONTE: interior dos 2 MSR")
    g.cell(50, 4, RHO["steel"], f"{I(MSL[0][0])} {C(MSL[0][1])}", "parede MSL 1")
    g.cell(51, 4, RHO["steel"], f"{I(MSL[1][0])} {C(MSL[1][1])}", "parede MSL 2")
    g.cell(52, 9, RHO["ms_steam"], f"({I(MSL[0][1])}):({I(MSL[1][1])})",
           "FONTE: vapor nas 2 linhas principais")
    g.cell(60, 4, RHO["steel"], f"{I(LP_out)} {C(LP_in)}", "carcaca turbina BP")
    g.cell(61, 10, var.get("lp_rho", RHO["lp_mix"]), I(LP_in),
           "FONTE: interior turbina BP")
    g.cell(62, 7, RHO["generator"], I(GEN), "gerador (homogeneizado)")
    # PST building
    g.cell(70, 2, RHO["concrete"], f"{I(PSTB_outer)} {C(PSTB_cav)}",
           "blindagem do predio do PST (paredes Wp, teto Rp)")
    g.cell(71, 1, RHO["air"], f"{I(PSTB_cav)} {C(PST_out)}", "ar do predio PST")
    g.cell(72, 4, RHO["steel"], f"{I(PST_out)} {C(PST_in)}", "casco do PST")
    g.cell(73, 8, var.get("pst_rho", RHO["pst_mix"]), I(PST_in),
           "FONTE: feixe tubular do PST (vapor nuclear condensando)")
    return g


def build_open_field():
    g = Geo()
    R, ztop, zbot = G["world_r"], G["world_ztop"], G["soil_zbot"]
    cz = g.s("CZ", R)
    p_zbot, p_z0, p_ztop = g.s("PZ", zbot), g.s("PZ", 0.0), g.s("PZ", ztop)
    g.cell(1, 3, RHO["soil"], f"-{cz} {p_zbot} -{p_z0}", "solo")
    g.cell(2, 1, RHO["air"], f"-{cz} {p_z0} -{p_ztop}", "ar (campo aberto)")
    g.cell(3, 0, None, f"{cz}:-{p_zbot}:{p_ztop}", "fora do mundo", imp=0)
    return g


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------
def erg_cards(dist=3):
    e = " ".join("%.5f" % e for e, _ in N16_LINES)
    p = " ".join("%.5f" % p for _, p in N16_LINES)
    return [f"SI{dist} L {e}", f"SP{dist} D {p}"]


def source_cards(kind):
    """SDEF/SI/SP cards of each component (uniform volumetric source)."""
    c = []
    if kind == "HP":
        c += [f"SDEF PAR=2 ERG=D3 POS={fnum(G['hp_x'][0])} 0 {fnum(G['hp_zc'])}"
              " AXS=1 0 0 RAD=D1 EXT=D2 CEL=31",
              f"SI1 {fnum(G['hp_r_rotor'])} {fnum(G['hp_r_in'])}", "SP1 -21 1",
              f"SI2 0 {fnum(G['hp_x'][1] - G['hp_x'][0])}", "SP2 0 1"]
    elif kind == "MSR":
        x0, yc, zc = G["msr_x"][0], G["msr_yc"], G["msr_zc"]
        c += ["SDEF PAR=2 ERG=D3 POS=D4 AXS=1 0 0 RAD=D1 EXT=D2 CEL=42",
              f"SI1 0 {fnum(G['msr_r_in'])}", "SP1 -21 1",
              f"SI2 0 {fnum(G['msr_x'][1] - x0)}", "SP2 0 1",
              f"SI4 L {fnum(x0)} {fnum(yc)} {fnum(zc)} "
              f"{fnum(x0)} {fnum(-yc)} {fnum(zc)}", "SP4 D 1 1"]
    elif kind == "MSL":
        x0, yc, zc = G["msl_x"][0], G["msl_yc"], G["msl_zc"]
        c += ["SDEF PAR=2 ERG=D3 POS=D4 AXS=1 0 0 RAD=D1 EXT=D2 CEL=52",
              f"SI1 0 {fnum(G['msl_r_in'])}", "SP1 -21 1",
              f"SI2 0 {fnum(G['msl_x'][1] - x0)}", "SP2 0 1",
              f"SI4 L {fnum(x0)} {fnum(yc)} {fnum(zc)} "
              f"{fnum(x0)} {fnum(-yc)} {fnum(zc)}", "SP4 D 1 1"]
    elif kind == "LP":
        c += [f"SDEF PAR=2 ERG=D3 POS={fnum(G['lp_x'][0])} 0 {fnum(G['lp_zc'])}"
              " AXS=1 0 0 RAD=D1 EXT=D2 CEL=61",
              f"SI1 0 {fnum(G['lp_r_in'])}", "SP1 -21 1",
              f"SI2 0 {fnum(G['lp_x'][1] - G['lp_x'][0])}", "SP2 0 1"]
    elif kind == "PST":
        c += [f"SDEF PAR=2 ERG=D3 POS={fnum(G['pst_x'][0])} "
              f"{fnum(G['pst_yc'])} {fnum(G['pst_zc'])}"
              " AXS=1 0 0 RAD=D1 EXT=D2 CEL=73",
              f"SI1 0 {fnum(G['pst_r_in'])}", "SP1 -21 1",
              f"SI2 0 {fnum(G['pst_x'][1] - G['pst_x'][0])}", "SP2 0 1"]
    else:
        raise ValueError(kind)
    c += erg_cards(3)
    return c


# --------------------------------------------------------------------------
# Tallies
# --------------------------------------------------------------------------
def det_tally_cards(recs, specs):
    out = []
    pts = []
    for r in recs:
        pts.append(f"{fnum(r[3])} {fnum(r[4])} {fnum(r[5])} {fnum(R0_DET)}")
    out += wrap("F5:P " + "  ".join(pts))
    out.append("FC5 H*(10) pSv por foton-fonte (ICRP-74); ver case_list.json")
    out += wrap("DE5 LOG " + " ".join("%.3f" % e for e in ICRP74_E))
    out += wrap("DF5 LOG " + " ".join("%.3g" % h for h in ICRP74_H))
    if specs:
        pts = [f"{fnum(s[2])} {fnum(s[3])} {fnum(s[4])} {fnum(R0_DET)}"
               for s in specs]
        out += wrap("F15:P " + "  ".join(pts))
        out.append("FC15 espectro de fluencia [1/cm2 por foton-fonte], linha +y")
        out += wrap("E15 " + " ".join("%.2f" % e for e in SPEC_BINS))
    return out


def materials_cards():
    out = []
    for mid, (name, comp) in MATERIALS.items():
        out.append(f"c  M{mid}: {name}")
        out += wrap(f"M{mid} " + " ".join(f"{z} -{w:.6f}" for z, w in comp))
    return out


# --------------------------------------------------------------------------
# Deck assembly
# --------------------------------------------------------------------------
def cell_lines(g):
    out = []
    for cid, mat, rho, expr, imp, comm in g.cells:
        out.append(f"c  {comm}")
        head = f"{cid} {mat} -{rho:.6g} " if mat else f"{cid} 0 "
        out += wrap(head + expr + f" imp:p={imp}")
    return out


def surface_lines(g):
    return [f"{sid} {card}" for sid, card in g.order]


def deck_text(title, header_comments, g, data_cards):
    lines = [title[:78]]
    lines += ["c " + h for h in header_comments]
    lines += ["c ================== CELULAS =================="]
    lines += cell_lines(g)
    lines += [""]
    lines += surface_lines(g)
    lines += [""]
    lines += data_cards
    lines += [""]
    for ln in lines:
        if len(ln) > 80:
            raise RuntimeError("line > 80 columns: " + ln)
    return "\r\n".join(lines) + "\r\n"


VARIANTS = {
    # name: Rv (cavity roof), Wv (cavity walls), TB roof, Rp, Wp (PSTB)
    "base":     dict(Rv=60, Wv=90,  roof="L", Rp=60, Wp=60),
    "Rv00":     dict(Rv=0,  Wv=90,  roof="L", Rp=60, Wp=60),
    "Rv30":     dict(Rv=30, Wv=90,  roof="L", Rp=60, Wp=60),
    "Rv90":     dict(Rv=90, Wv=90,  roof="L", Rp=60, Wp=60),
    "Wv60":     dict(Rv=60, Wv=60,  roof="L", Rp=60, Wp=60),
    "Wv120":    dict(Rv=60, Wv=120, roof="L", Rp=60, Wp=60),
    "Rv60roofH": dict(Rv=60, Wv=90, roof="H", Rp=60, Wp=60),
    "Rv00roofH": dict(Rv=0, Wv=90,  roof="H", Rp=60, Wp=60),
    "Rp30":     dict(Rv=60, Wv=90,  roof="L", Rp=30, Wp=60),
    "Rp90":     dict(Rv=60, Wv=90,  roof="L", Rp=90, Wp=60),
    "Wp30":     dict(Rv=60, Wv=90,  roof="L", Rp=60, Wp=30),
    "Wp90":     dict(Rv=60, Wv=90,  roof="L", Rp=60, Wp=90),
    "Rp90Wp120":  dict(Rv=60, Wv=90, roof="L", Rp=90, Wp=120),
    "Rp120Wp120": dict(Rv=60, Wv=90, roof="L", Rp=120, Wp=120),
    # model sensitivity (LP turbine dominates; PST is the 2nd term)
    "LPrho030":  dict(Rv=60, Wv=90, roof="L", Rp=60, Wp=60, lp_rho=0.30),
    "TB90roofH": dict(Rv=60, Wv=90, roof="H", Rp=60, Wp=60, tbw=90),
    "PSTrho065": dict(Rv=60, Wv=90, roof="L", Rp=60, Wp=60, pst_rho=0.65),
}

CASES = [
    # (case name, source component, geometry variant)
    ("T_HP_Rv00", "HP", "Rv00"), ("T_HP_Rv30", "HP", "Rv30"),
    ("T_HP_Rv60", "HP", "base"), ("T_HP_Rv90", "HP", "Rv90"),
    ("T_MSR_Rv00", "MSR", "Rv00"), ("T_MSR_Rv30", "MSR", "Rv30"),
    ("T_MSR_Rv60", "MSR", "base"), ("T_MSR_Rv90", "MSR", "Rv90"),
    ("T_MSL_Rv00", "MSL", "Rv00"), ("T_MSL_Rv30", "MSL", "Rv30"),
    ("T_MSL_Rv60", "MSL", "base"), ("T_MSL_Rv90", "MSL", "Rv90"),
    ("T_HP_Rv60_Wv60", "HP", "Wv60"), ("T_HP_Rv60_Wv120", "HP", "Wv120"),
    ("T_HP_Rv00_roofH", "HP", "Rv00roofH"),
    ("T_MSR_Rv00_roofH", "MSR", "Rv00roofH"),
    ("T_LP_roofL", "LP", "base"), ("T_LP_roofH", "LP", "Rv60roofH"),
    ("P_PST_Rp30_Wp60", "PST", "Rp30"), ("P_PST_Rp60_Wp60", "PST", "base"),
    ("P_PST_Rp90_Wp60", "PST", "Rp90"), ("P_PST_Rp60_Wp30", "PST", "Wp30"),
    ("P_PST_Rp60_Wp90", "PST", "Wp90"),
    ("P_PST_Rp90_Wp120", "PST", "Rp90Wp120"),
    ("P_PST_Rp120_Wp120", "PST", "Rp120Wp120"),
    # sensitivity (run last)
    ("T_LP_rho030", "LP", "LPrho030"),
    ("T_LP_TB90_roofH", "LP", "TB90roofH"),
    ("P_PST_rho065", "PST", "PSTrho065"),
]


def common_header(var):
    return [
        "Estudo: co-localizacao SMR (BWR ciclo direto) + refinaria -- N-16",
        "Geometria generica representativa (nao e um projeto real).",
        "Unidades: cm, MeV, g/cm3.  Origem: centro da TB no nivel do solo.",
        "x = eixo do turbogerador, +y = lado da refinaria, z = vertical.",
        "Cavidade N-16: teto Rv=%s cm, paredes Wv=%s cm (concreto)."
        % (var["Rv"], var["Wv"]),
        "Cobertura TB: %s.  Predio PST: teto Rp=%s cm, paredes Wp=%s cm."
        % ("1 cm aco" if var["roof"] == "L" else "30 cm concreto",
           var["Rp"], var["Wp"]),
    ] + sens_header(var) + [
        "Gerado por tools/generate_decks.py -- edite la, nao aqui.",
    ]


def sens_header(var):
    out = []
    if "tbw" in var:
        out.append("SENSIBILIDADE: paredes da TB com %s cm de concreto "
                   "(ref. %s cm)." % (fnum(var["tbw"]), fnum(G["tb_wall"])))
    if "lp_rho" in var:
        out.append("SENSIBILIDADE: interior da turbina BP %.2f g/cm3 "
                   "(ref. %.3f)." % (var["lp_rho"], RHO["lp_mix"]))
    if "pst_rho" in var:
        out.append("SENSIBILIDADE: feixe do PST %.2f g/cm3 (ref. %.2f)."
                   % (var["pst_rho"], RHO["pst_mix"]))
    return out


def make_prod_deck(case, kind, varname, nps):
    var = VARIANTS[varname]
    g = build_plant(var)
    recs = receptor_list()
    data = ["MODE P"]
    data += materials_cards()
    data += ["c ---------------- fonte: N-16 (ENSDF), uniforme no volume -----"]
    data += source_cards(kind)
    data += ["c ---------------- tallies -------------------------------------"]
    data += det_tally_cards(recs, spec_receptors())
    data += ["CUT:P J 0.02",
             "RAND GEN=2",
             f"NPS {nps:.4g}".replace("+", ""),
             "PRDMP 2J 1 1"]
    hdr = common_header(var) + [
        "CASO %s: fonte = %s (N-16 %.4f fotons/decaimento)."
        % (case, kind, PHOTONS_PER_DECAY),
        "F5 = H*(10) em pSv por foton-fonte.  Rodar com: tasks 20",
    ]
    title = f"{case} | N-16 {kind} | Rv{var['Rv']} Wv{var['Wv']} " \
            f"roof{var['roof']} Rp{var['Rp']} Wp{var['Wp']}"
    return deck_text(title, hdr, g, data)


def make_open_field_deck(nps):
    g = build_open_field()
    ds = [25, 50, 100, 200, 300, 500, 700, 1000, 1500]
    pts = [f"0 {fnum(100.0 * d)} {fnum(Z_REC)} {fnum(R0_DET)}" for d in ds]
    data = ["MODE P"] + materials_cards()
    data += ["c fonte pontual isotropica monoenergetica 6.12863 MeV a 15 m",
             "SDEF PAR=2 ERG=6.12863 POS=0 0 1500"]
    data += wrap("F5:P " + "  ".join(pts))
    data += ["FC5 fluencia [1/cm2 por foton-fonte]; d=2 -> nao colidida"]
    data += wrap("F15:P " + "  ".join(pts))
    data += ["FC15 H*(10) [pSv por foton-fonte]"]
    data += wrap("DE15 LOG " + " ".join("%.3f" % e for e in ICRP74_E))
    data += wrap("DF15 LOG " + " ".join("%.3g" % h for h in ICRP74_H))
    data += ["CUT:P J 0.02", "RAND GEN=2",
             f"NPS {nps:.4g}".replace("+", ""), "PRDMP 2J 1 1"]
    hdr = ["VERIFICACAO: fonte pontual em campo aberto (ar + solo).",
           "Compare a componente nao colidida do F5 com exp(-mu R)/(4 pi R^2).",
           "Rodar com: tasks 20"]
    return deck_text("V1_open_point | 6.129 MeV point source, open field",
                     hdr, g, data)


def make_geotest_deck(varname):
    var = VARIANTS[varname]
    g = build_plant(var)
    data = ["MODE P", "VOID"] + materials_cards()
    data += ["c fonte volumetrica isotropica cobrindo todos os predios",
             "SDEF PAR=2 ERG=1 X=D1 Y=D2 Z=D3",
             "SI1 -4500 4500", "SP1 0 1",
             "SI2 -2500 5000", "SP2 0 1",
             "SI3 -90 3500", "SP3 0 1",
             "F1:P 1", "NPS 2000000", "PRDMP 2J 1 1"]
    hdr = common_header(var) + [
        "TESTE DE GEOMETRIA: VOID + fonte cobrindo a usina. Nenhuma",
        "particula pode ser perdida (procure 'lost' no output)."]
    return deck_text(f"G_{varname} | geometry test (VOID)", hdr, g, data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--nps", type=float, default=3e8,
                    help="default NPS written into the production decks")
    a = ap.parse_args()
    root = Path(a.root)
    (root / "decks" / "prod").mkdir(parents=True, exist_ok=True)
    (root / "decks" / "geotest").mkdir(parents=True, exist_ok=True)

    meta = {"photons_per_decay": PHOTONS_PER_DECAY,
            "n16_half_life_s": N16_HALF_LIFE_S,
            "n16_lines": N16_LINES,
            "receptors": [dict(label=r[0], line=r[1], d_m=r[2], x=r[3],
                               y=r[4], z=r[5], d_from_TB_wall_m=r[6])
                          for r in receptor_list()],
            "spectra_receptors": [dict(label=s[0], d_m=s[1], x=s[2], y=s[3],
                                       z=s[4]) for s in spec_receptors()],
            "spec_bins_MeV": SPEC_BINS,
            "variants": VARIANTS, "geometry_cm": G, "cases": []}

    for case, kind, varname in CASES:
        txt = make_prod_deck(case, kind, varname, a.nps)
        (root / "decks" / "prod" / f"{case}.i").write_bytes(txt.encode("ascii"))
        meta["cases"].append(dict(case=case, kind=kind, variant=varname,
                                  type="prod", **VARIANTS[varname]))
    txt = make_open_field_deck(a.nps)
    (root / "decks" / "prod" / "V1_open_point.i").write_bytes(txt.encode("ascii"))
    meta["cases"].insert(0, dict(case="V1_open_point", kind="POINT",
                                 variant="open", type="verif"))
    for varname in VARIANTS:
        txt = make_geotest_deck(varname)
        (root / "decks" / "geotest" / f"G_{varname}.i").write_bytes(
            txt.encode("ascii"))
    meta["geotests"] = ["G_" + v for v in VARIANTS]
    (root / "decks" / "case_list.json").write_text(
        json.dumps(meta, indent=1), encoding="utf-8")
    print("decks generated:", len(CASES) + 1, "production,", len(VARIANTS),
          "geometry tests;", "photons/decay = %.5f" % PHOTONS_PER_DECAY)


if __name__ == "__main__":
    main()
