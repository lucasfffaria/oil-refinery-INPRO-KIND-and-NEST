#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
m5_kind.py -- Module 5: integrated assessment in the KIND format (MAVT), with sensitivity analyses.

Reads the results of M1-M4 and of M4b (steam cost with NEST; values below, with the source of
each), builds the performance table of the five alternatives, computes the value functions and the multi-attribute value
exactly as the IAEA KIND-ET spreadsheet does, runs the sensitivity analyses and fills
a copy of the official spreadsheet (fill_kindet.py) without changing the template.

Usage: python m5_kind.py            (needs numpy, matplotlib and iapws)
Outputs in results/: summary_m5.md, m5_performance_table.csv, m5_mav.csv, m5_co2_weight_sensitivity.csv,
m5_simplex.csv, m5_montecarlo.csv, m5_co2_breakeven_by_price.csv, figures/M5_*.png, and
KIND-ET_SMR_refinery.xlsx in the module folder.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

try:
    from iapws import IAPWS97
except ImportError:
    sys.exit("Package iapws is missing. Run:  python -m pip install iapws   (RUN_M5.bat does this)")

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
FIG = RES / "figures"

# ------------------------------------------------------------------ alternatives
ALTS = ["BWRX-300 reference", "BWRX-300 reinforced", "NuScale (IHX)", "Xe-100", "Gas-fired boilers"]
ALT_LONG = [
    "NES-1: BWRX-300 with PST, reference shielding (light TB, PST 60/60 cm)",
    "NES-2: BWRX-300 with PST, reinforced shielding (TB 90 cm + roof 30 cm, PST 90/120 cm)",
    "NES-3: NuScale US460, process steam via IHX",
    "NES-4: Xe-100 with back-pressure turbine",
    "NES-5: natural-gas-fired boilers inside the refinery (current practice, no nuclear)",
]
SMR = [0, 1, 2, 3]
GAS = 4

# ------------------------------------------------------------------ reference service
FLOW = 100.0                        # kg/s of process steam (M4)
HOURS = 8760 * 0.93
# Split of the process steam by pressure level at Barrancabermeja (Enciso and Morales, 2026)
SPLIT = {"150 psi": 0.51, "400 psi": 0.33, "600 psi": 0.16}
# Header states (El-Emam et al., 2026: HP 2.7-4 MPa with 100-200 C of superheat;
# MP 0.96-1.2 MPa; LP 0.1-0.27 MPa). 150 psi ~ 1.1 MPa; 400 psi ~ 2.9 MPa; 600 psi = HP header of M4.
HEADER_STATE = {"150 psi": dict(P=1.1, T=None), "400 psi": dict(P=2.9, T=None),
                "600 psi": dict(P=4.0, T=350.0)}
H_FW, ETA_BOILER = 440.0, 0.90      # as in M4
EF_GAS = 56.1                       # kg CO2/GJ of natural gas (IPCC 2006, vol. 2, table 2.2)
# Levels served directly, without supplementary firing or compression (M4):
SERVED = {0: ["150 psi", "400 psi"], 1: ["150 psi", "400 psi"], 2: ["150 psi"],
          3: ["150 psi", "400 psi", "600 psi"], 4: ["150 psi", "400 psi", "600 psi"]}

# ------------------------------------------------------------------ results of the modules
D_MIN_M3 = (1.337, 2.369, 3.245)    # km, LPG sphere explosion (M3): min, reference, max
DMAX_M4 = {0: 16.17, 1: 16.17, 2: 12.17, 3: 11.65, 4: 11.65}   # km, 100 kg/s, gas at US$12 (M4)
DMAX_M4_HIGH = 24.91                # km, largest d_max of M4 at 100 kg/s (BWRX-300, gas at US$20)
# Levelized cost of the heat delivered to the refinery (M4b: NEST 5.2, 2026 US$, 8 % real discount rate):
# generation by the power credit (LUEC x electricity forgone) + equipment + line at 2.4 km,
# in US$/GJ of delivered heat (NEST_steam_cost/results/m4b_summary.json, key kind_C1).
C1_SMR = {0: 14.937, 1: 14.937, 2: 13.575, 3: 15.950}          # NES-2 gets the shielding cost below
C1_SMR_INL_ADV = {0: 11.004, 1: 11.004, 2: 10.062, 3: 12.146}  # INL costs, advanced case
C1_SMR_INL_CONS = {0: 19.483, 1: 19.483, 2: 17.635, 3: 20.347}  # INL costs, conservative case
C1_NUSCALE_COMP = 18.021            # NuScale with compressor and heater (6.9 MPa, 500 C)
# Gas-fired boiler (efficiency 0.90), by gas price (US$/MMBtu) and CO2 price (US$/t)
C1_GAS = {(5, 0): 5.846, (5, 50): 8.962, (5, 100): 12.079, (12, 0): 13.218, (12, 50): 16.334,
          (12, 100): 19.451, (20, 0): 21.643, (20, 50): 24.759, (20, 100): 27.876}
GAS_REF = (12, 0)                   # US$12/MMBtu, no carbon price (Brazilian ETS, SBCE, only after 2030)
C1_DOM = (C1_GAS[(5, 0)], C1_GAS[(20, 100)])   # domain: from the cheapest to the most expensive gas steam
Q_GJ_T = {0: 2.3567, 1: 2.3567, 2: 2.5122, 3: 2.7237}           # GJ delivered per t of SMR steam
CONCRETE_USD_M3 = 1500.0            # US$/m3 of installed reinforced concrete (assumption; range 800-3,000)
CONCRETE_RANGE = (800.0, 3000.0)
ANNUITY = 0.08 * 1.08 ** 30 / (1.08 ** 30 - 1) + 0.015   # as in M4 (WACC 8 %, 30 years, O&M 1.5 %)
N16_01 = {0: 0.349, 1: 0.083, 2: 0.0, 3: 0.0, 4: 0.0}           # km, 0.1 mSv/a, f = 0.4 (M1)
BARRIERS = {0: 1, 1: 1, 2: 2, 3: 1, 4: 2}   # gas: no radioactive source -> best value (2)
MATURITY = {0: 4, 1: 4, 2: 3, 3: 3, 4: 5}   # 5 in operation, 4 under construction, 3 design approved
                                            # or construction permit under review


def extra_concrete_t():
    """Extra concrete of NES-2 over NES-1 (geometry of the M1 decks), in tonnes."""
    rho = 2.30
    tb_x, tb_y, tb_h = 70.0, 35.0, 28.0
    walls = lambda tw: (tb_x * tb_y - (tb_x - 2 * tw) * (tb_y - 2 * tw)) * tb_h
    tb = walls(0.90) - walls(0.30) + tb_x * tb_y * 0.30          # walls + concrete roof
    cav = (24.0, 12.0, 10.0)
    pst = lambda wp, rp: (cav[0] + 2 * wp) * (cav[1] + 2 * wp) * (cav[2] + rp) - cav[0] * cav[1] * cav[2]
    return (tb + pst(1.20, 0.90) - pst(0.60, 0.60)) * rho


def shielding_cost_usd_t(usd_m3=CONCRETE_USD_M3):
    """Annuity of the extra NES-2 concrete per tonne of steam (reference service)."""
    steam_t = FLOW * 3600 * HOURS / 1000.0
    return extra_concrete_t() / 2.30 * usd_m3 * ANNUITY / steam_t


def header_fuel_kj_per_kg():
    out = {}
    for k, st in HEADER_STATE.items():
        h = IAPWS97(P=st["P"], x=1).h if st["T"] is None else IAPWS97(P=st["P"], T=st["T"] + 273.15).h
        out[k] = (h - H_FW) / ETA_BOILER
    return out


def c1_value(a, usd_m3=CONCRETE_USD_M3, smr=None, gas=GAS_REF):
    """Indicator C.1 (US$/GJ): cost of the delivered heat; NES-2 adds the annuity of the extra shielding."""
    if a == GAS:
        return C1_GAS[gas]
    v = (smr or C1_SMR)[a]
    if a == 1:
        v += shielding_cost_usd_t(usd_m3) / Q_GJ_T[1]
    return v


def check_m4b():
    """Checks the values above against the M4b summary, if the NEST_steam_cost folder is alongside."""
    import json
    f = ROOT.parent / "NEST_steam_cost" / "results" / "m4b_summary.json"
    if not f.exists():
        return "M4b: summary not found (values hard-coded in the script)"
    k = json.loads(f.read_text(encoding="utf-8"))["kind_C1"]
    names = {0: "BWRX300", 2: "NuScale", 3: "Xe100"}
    diffs = [abs(C1_SMR[a] - k["smr"][n]) for a, n in names.items()]
    diffs += [abs(C1_GAS[GAS_REF] - k["gas_ref"]), abs(C1_DOM[0] - k["dom_lo"]), abs(C1_DOM[1] - k["dom_hi"])]
    if max(diffs) > 0.002:
        print("WARNING: the C.1 values differ from the M4b summary; update the C1_* constants.")
        return "M4b: values DIFFER from the summary"
    return "M4b: values checked against %s" % f.name


def co2_avoided():
    fuel = header_fuel_kj_per_kg()
    steam_kg = FLOW * 3600 * HOURS
    total = sum(SPLIT[k] * fuel[k] for k in SPLIT)               # kJ per kg of steam
    res = {}
    for a in range(5):
        if a == GAS:
            res[a] = 0.0
            continue
        share = sum(SPLIT[k] * fuel[k] for k in SERVED[a])
        res[a] = share * steam_kg / 1e6 * EF_GAS / 1e9            # kJ->GJ, kg->Mt
    return res, total * steam_kg / 1e6 * EF_GAS / 1e9


# ------------------------------------------------------------------ indicators
def build_indicators():
    co2, co2_all = co2_avoided()
    conc = extra_concrete_t()
    shield = shielding_cost_usd_t()
    cov = {a: 100.0 * sum(SPLIT[k] for k in SERVED[a]) for a in range(5)}
    dmin = {a: (0.0 if a == GAS else D_MIN_M3[1]) for a in range(5)}
    window = {a: DMAX_M4[a] - dmin[a] for a in range(5)}
    ind = [
        dict(obj="Performance", area="Non-electric applications", abbr="D.1",
             title="Steam served without supplementary firing (% of demand)", unit="%",
             goal="max", dom="global", lo=0.0, hi=100.0, vals=[cov[a] for a in range(5)],
             src="M4 + Barrancabermeja split by header"),
        dict(obj="Performance", area="Site infrastructure", abbr="D.2",
             title="Minimum distance from the refinery (km)", unit="km",
             goal="min", dom="global", lo=0.0, hi=D_MIN_M3[2], vals=[dmin[a] for a in range(5)],
             src="M1–M3 (domain: up to the largest M3 stand-off distance)"),
        dict(obj="Performance", area="Site infrastructure", abbr="D.3",
             title="Window width, dmax - dmin (km)", unit="km",
             goal="max", dom="global", lo=0.0, hi=25.0, vals=[round(window[a], 2) for a in range(5)],
             src="M1–M4 (100 kg/s, gas at US$12; gas-fired boilers with the d_max of the Xe-100 steam)"),
        dict(obj="Cost", area="Economics", abbr="C.1",
             title="Levelized cost of the delivered heat (US$/GJ)",
             unit="US$/GJ", goal="min", dom="global", lo=round(C1_DOM[0], 3), hi=round(C1_DOM[1], 3),
             vals=[round(c1_value(a), 3) for a in range(5)],
             src="M4b with NEST 5.2 (power credit + equipment + line; NES-2 + shielding at "
                 "US$1,500/m³; gas: boiler at US$12/MMBtu, no CO2 price; domain: gas steam from US$5 with no CO2 price "
                 "to US$20 with US$100/t)"),
        dict(obj="Acceptability", area="Environment", abbr="A.1",
             title="Distance to 0.1 mSv/a of N-16 (km)", unit="km",
             goal="min", dom="global", lo=0.0, hi=D_MIN_M3[1], vals=[N16_01[a] for a in range(5)],
             src="M1 + M2 (f = 0.4, NWC, full occupancy; domain: up to the M3 stand-off distance)"),
        dict(obj="Acceptability", area="Environment", abbr="A.2",
             title="CO2 avoided (Mt/a)", unit="Mt/a",
             goal="max", dom="global", lo=0.0, hi=round(co2_all, 4),
             vals=[round(co2[a], 4) for a in range(5)], src="Energy balance (gas-fired boiler, η = 0.90)"),
        dict(obj="Acceptability", area="Safety", abbr="A.3",
             title="Barriers between reactor coolant and refinery steam", unit="n",
             goal="max", dom="global", lo=1.0, hi=2.0, vals=[float(BARRIERS[a]) for a in range(5)],
             src="Design (gas: no radioactive source, best value)"),
        dict(obj="Acceptability", area="Maturity", abbr="A.4",
             title="Design and licensing stage (1-5)", unit="1–5",
             goal="max", dom="global", lo=1.0, hi=5.0, vals=[float(MATURITY[a]) for a in range(5)],
             src="Status in Oct. 2026 (see README)"),
    ]
    return ind, dict(co2_all=co2_all, concrete_t=conc, shield_usd_t=shield)


# equal weights at each level (KIND default): objective, area, indicator
OBJ_W = {"Performance": 1 / 3, "Cost": 1 / 3, "Acceptability": 1 / 3}
# "climate priority" case of the weights-sensitivity sheet of KIND-ET
WS_CASE = dict(obj_w={"Performance": 0.25, "Cost": 0.25, "Acceptability": 0.5},
               area_w={"Environment": 2 / 3, "Safety": 1 / 6, "Maturity": 1 / 6},
               ind_w={"A.1": 0.1, "A.2": 0.9})


def level_weights(ind, obj_w=None, area_w=None, ind_w=None):
    """Weights (B, D, F) per row, equal at each level unless given."""
    obj_w = obj_w or OBJ_W
    areas = {}
    for i in ind:
        areas.setdefault(i["obj"], [])
        if i["area"] not in areas[i["obj"]]:
            areas[i["obj"]].append(i["area"])
    rows = []
    for i in ind:
        n_area = len(areas[i["obj"]])
        n_ind = sum(1 for j in ind if j["area"] == i["area"])
        b = obj_w[i["obj"]]
        d = (area_w or {}).get(i["area"], 1.0 / n_area)
        f = (ind_w or {}).get(i["abbr"], 1.0 / n_ind)
        rows.append((b, d, f))
    return rows


def vf(x, lo, hi, goal, form="lin", p=1.0):
    """Value function of the KIND-ET spreadsheet (not truncated outside the domain)."""
    if hi - lo == 0:
        return 0.0
    if goal == "max":
        z = (x - lo) / (hi - lo)
    else:
        z = (hi - x) / (hi - lo)
    if form == "exp":
        return (1 - math.exp(p * z)) / (1 - math.exp(p))
    return z


def values(ind, form="lin", p=1.0, dom_override=None):
    V = np.zeros((len(ind), 5))
    for k, i in enumerate(ind):
        dom = dom_override or i["dom"]
        lo, hi = (min(i["vals"]), max(i["vals"])) if dom == "local" else (i["lo"], i["hi"])
        for a in range(5):
            V[k, a] = vf(i["vals"][a], lo, hi, i["goal"], form, p)
    return V


def mav(ind, V, w_rows):
    w = np.array([b * d * f for b, d, f in w_rows])
    return w @ V, w


def ranks(scores):
    order = np.argsort(-np.asarray(scores), kind="stable")
    r = np.empty(len(scores), int)
    r[order] = np.arange(1, len(scores) + 1)
    return r


def fmt(v, nd=2):
    return f"{v:,.{nd}f}"


def main():
    RES.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    ind, extra = build_indicators()
    rows_w = level_weights(ind)
    V = values(ind)
    score, w = mav(ind, V, rows_w)
    objs = list(OBJ_W)
    contrib = {o: sum(w[k] * V[k] for k, i in enumerate(ind) if i["obj"] == o) for o in objs}
    k_co2 = [i["abbr"] for i in ind].index("A.2")

    # ---------------- performance table and reference result
    with open(RES / "m5_performance_table.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["objective", "area", "indicator", "abbr", "goal", "domain", "min", "max"] + ALTS + ["source"])
        for i in ind:
            wr.writerow([i["obj"], i["area"], i["title"], i["abbr"], i["goal"], i["dom"],
                         "" if i["lo"] is None else i["lo"], "" if i["hi"] is None else i["hi"]]
                        + i["vals"] + [i["src"]])
    with open(RES / "m5_mav.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["alternative", "MAV", "rank"] + objs)
        rk = ranks(score)
        for a in range(5):
            wr.writerow([ALTS[a], f"{score[a]:.4f}", rk[a]] + [f"{contrib[o][a]:.4f}" for o in objs])

    # ---------------- S1: weight of CO2 avoided (other weights rescaled)
    w0 = w[k_co2]
    grid = np.round(np.arange(0, 1.0001, 0.005), 3)
    sens = []
    for wc in grid:
        ww = w * (1 - wc) / (1 - w0)
        ww[k_co2] = wc
        sens.append(ww @ V)
    sens = np.array(sens)
    with open(RES / "m5_co2_weight_sensitivity.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["CO2_weight"] + ALTS)
        for wc, s in zip(grid, sens):
            wr.writerow([wc] + [f"{x:.4f}" for x in s])
    # analytical break-even point of each SMR with gas: V(w) = (1-w)*R + w*v_co2
    R = (score - w0 * V[k_co2]) / (1 - w0)
    breakeven = {}
    for a in SMR:
        num = R[GAS] - R[a]
        den = (V[k_co2, a] - R[a]) - (V[k_co2, GAS] - R[GAS])
        breakeven[a] = num / den if den > 0 else float("nan")

    # break-even CO2 weight in each gas and carbon price scenario (only C.1 of NES-5 changes)
    def co2_breakeven(ind2):
        V2 = values(ind2)
        s2, w2 = mav(ind2, V2, level_weights(ind2))
        R2 = (s2 - w2[k_co2] * V2[k_co2]) / (1 - w2[k_co2])
        out = {}
        for a in SMR:
            num = R2[GAS] - R2[a]
            den = (V2[k_co2, a] - R2[a]) - (V2[k_co2, GAS] - R2[GAS])
            out[a] = max(0.0, num / den) if den > 0 else float("nan")
        return out
    k_c1 = [i["abbr"] for i in ind].index("C.1")
    price_be = {}
    for gc in [(5, 0), (12, 0), (20, 0), (12, 50), (12, 100)]:
        ind2 = [dict(i, vals=list(i["vals"])) for i in ind]
        ind2[k_c1]["vals"][GAS] = round(c1_value(GAS, gas=gc), 3)
        price_be[gc] = co2_breakeven(ind2)
    with open(RES / "m5_co2_breakeven_by_price.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["gas US$/MMBtu", "CO2 US$/t", "C.1 of gas (US$/GJ)"] + [ALTS[a] for a in SMR])
        for (g, c), be in price_be.items():
            wr.writerow([g, c, f"{c1_value(GAS, gas=(g, c)):.3f}"] + [f"{be[a]:.4f}" for a in SMR])

    # ---------------- S2: objective weights on the simplex (step 0.05)
    simplex = []
    step = 0.05
    n = int(round(1 / step))
    win_all, win_smr = {}, {}
    for i_ in range(n + 1):
        for j_ in range(n + 1 - i_):
            wd, wcst = i_ * step, j_ * step
            wa = 1 - wd - wcst
            rw = level_weights(ind, obj_w={"Performance": wd, "Cost": wcst, "Acceptability": wa})
            s, _ = mav(ind, V, rw)
            best = int(np.argmax(s))
            best_smr = SMR[int(np.argmax(s[SMR]))]
            simplex.append([round(wd, 2), round(wcst, 2), round(wa, 2)] + [round(x, 4) for x in s]
                           + [ALTS[best], ALTS[best_smr]])
            win_all[best] = win_all.get(best, 0) + 1
            win_smr[best_smr] = win_smr.get(best_smr, 0) + 1
    with open(RES / "m5_simplex.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["w_performance", "w_cost", "w_acceptability"] + ALTS + ["best", "best_SMR"])
        wr.writerows(simplex)
    n_simplex = len(simplex)

    # ---------------- S3: Monte Carlo on the weights (Dirichlet(1) at each level)
    rng = np.random.default_rng(20261101)
    areas_by_obj, inds_by_area = {}, {}
    for k, i in enumerate(ind):
        areas_by_obj.setdefault(i["obj"], [])
        if i["area"] not in areas_by_obj[i["obj"]]:
            areas_by_obj[i["obj"]].append(i["area"])
        inds_by_area.setdefault(i["area"], []).append(k)
    NMC = 20000
    first_all = np.zeros(5)
    first_smr = np.zeros(5)
    rank_sum = np.zeros(5)
    reinf_wins = 0
    for _ in range(NMC):
        ow = rng.dirichlet(np.ones(len(objs)))
        wv = np.zeros(len(ind))
        for oi, o in enumerate(objs):
            aw = rng.dirichlet(np.ones(len(areas_by_obj[o])))
            for ai, ar in enumerate(areas_by_obj[o]):
                iw = rng.dirichlet(np.ones(len(inds_by_area[ar])))
                for ii, k in enumerate(inds_by_area[ar]):
                    wv[k] = ow[oi] * aw[ai] * iw[ii]
        s = wv @ V
        first_all[int(np.argmax(s))] += 1
        first_smr[SMR[int(np.argmax(s[SMR]))]] += 1
        rank_sum += ranks(s)
        reinf_wins += int(s[1] > s[0])
    with open(RES / "m5_montecarlo.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["alternative", "P(first of 5)", "P(first among SMRs)", "mean rank"])
        for a in range(5):
            wr.writerow([ALTS[a], f"{first_all[a]/NMC:.3f}", f"{first_smr[a]/NMC:.3f}" if a in SMR else "",
                         f"{rank_sum[a]/NMC:.2f}"])

    # ---------------- S4: shape of the value functions and domain
    vf_cases = {"linear (reference)": values(ind), "exponential p = -2 (concave)": values(ind, "exp", -2.0),
                "exponential p = +2 (convex)": values(ind, "exp", 2.0),
                "all domains local": values(ind, dom_override="local")}
    vf_res = {k: mav(ind, v, rows_w)[0] for k, v in vf_cases.items()}

    # ---------------- S5: data variants
    def variant(changes):
        ind2 = [dict(i, vals=list(i["vals"])) for i in ind]
        for abbr, a, val in changes:
            k = [i["abbr"] for i in ind2].index(abbr)
            ind2[k]["vals"][a] = val
        co2_hi = max(ind2[k_co2]["hi"], max(ind2[k_co2]["vals"]))
        ind2[k_co2]["hi"] = co2_hi
        return mav(ind2, values(ind2), level_weights(ind2))[0]
    co2, co2_all = co2_avoided()
    variants = {
        "Gas at US$5/MMBtu": variant([("C.1", GAS, round(c1_value(GAS, gas=(5, 0)), 3))]),
        "Gas at US$20/MMBtu": variant([("C.1", GAS, round(c1_value(GAS, gas=(20, 0)), 3))]),
        "CO2 at US$50/t (gas at US$12)": variant([("C.1", GAS, round(c1_value(GAS, gas=(12, 50)), 3))]),
        "CO2 at US$100/t (gas at US$12)": variant([("C.1", GAS, round(c1_value(GAS, gas=(12, 100)), 3))]),
        "SMR costs: INL advanced case": variant(
            [("C.1", a, round(c1_value(a, smr=C1_SMR_INL_ADV), 3)) for a in SMR]),
        "SMR costs: INL conservative case": variant(
            [("C.1", a, round(c1_value(a, smr=C1_SMR_INL_CONS), 3)) for a in SMR]),
        "NuScale with compression (WP-177424): serves 100 %": variant(
            [("D.1", 2, 100.0), ("A.2", 2, round(co2_all, 4)), ("C.1", 2, C1_NUSCALE_COMP),
             ("D.3", 2, round(12.86 - D_MIN_M3[1], 2))]),
        "Xe-100 with construction permit (maturity 4)": variant([("A.4", 3, 4.0)]),
        "Gas with 1 barrier (worst value instead of best)": variant([("A.3", 4, 1.0)]),
        "Concrete at US$800/m³": variant([("C.1", 1, round(c1_value(1, CONCRETE_RANGE[0]), 3))]),
        "Concrete at US$3,000/m³": variant([("C.1", 1, round(c1_value(1, CONCRETE_RANGE[1]), 3))]),
        "SMR structures designed for 20.7 kPa (d_min 1.07 km)": variant(
            [("D.2", a, 1.07) for a in SMR] + [("D.3", a, round(DMAX_M4[a] - 1.07, 2)) for a in SMR]),
    }

    # ---------------- summary
    L = ["# Module 5 — assessment in the KIND format (generated by m5_kind.py)", "",
         "Alternatives: " + "; ".join(ALT_LONG) + ".", "",
         f"Reference service: {FLOW:.0f} kg/s of process steam, split as at Barrancabermeja "
         f"(51 % at 150 psi, 33 % at 400 psi, 16 % at 600 psi); SMRs at the M3 reference stand-off distance "
         f"({fmt(D_MIN_M3[1])} km). Equal weights at each level of the tree (KIND default).", "",
         "## Performance table", "",
         "| Objective | Area | Indicator | Goal | Domain | " + " | ".join(ALTS) + " | Source |",
         "|" + "---|" * (6 + len(ALTS))]
    for i in ind:
        dom = "local" if i["dom"] == "local" else f"{fmt(i['lo'], 3)}–{fmt(i['hi'], 3)}"
        vals = " | ".join(f"{x:,g}" for x in i["vals"])
        L.append(f"| {i['obj']} | {i['area']} | {i['abbr']} {i['title']} | {i['goal']} | {dom} | {vals} | {i['src']} |")
    L += ["", "## Reference result (MAV) and contribution of each objective", "",
          "| Alternative | MAV | Rank | " + " | ".join(objs) + " |", "|---|---|---|---|---|---|"]
    rk = ranks(score)
    for a in np.argsort(-score):
        L.append(f"| {ALTS[a]} | {fmt(score[a], 3)} | {rk[a]} | " + " | ".join(fmt(contrib[o][a], 3) for o in objs) + " |")
    L += ["", f"Final weights: " + "; ".join(f"{i['abbr']} {fmt(w[k], 3)}" for k, i in enumerate(ind)) + ".",
          "", "## Sensitivity to the weight of CO2 avoided (other weights rescaled)", "",
          f"Reference CO2 weight: {fmt(w0, 3)}. CO2 weight above which each SMR overtakes the gas-fired boilers:", ""]
    for a in SMR:
        L.append(f"- {ALTS[a]}: {fmt(100 * breakeven[a], 1)} %")
    L += ["", "Break-even CO2 weight in other price scenarios (only the C.1 of gas changes):", "",
          "| Gas (US$/MMBtu) | CO2 (US$/t) | C.1 of gas (US$/GJ) | " + " | ".join(ALTS[a] for a in SMR) + " |",
          "|---|---|---|" + "---|" * len(SMR)]
    for (g, c), be in price_be.items():
        L.append(f"| {g} | {c} | {fmt(c1_value(GAS, gas=(g, c)), 2)} | "
                 + " | ".join(f"{fmt(100 * be[a], 1)} %" for a in SMR) + " |")
    L += ["", "## Objective weights (simplex, step 0.05)", "",
          f"{n_simplex} combinations. First among the 5 alternatives: "
          + "; ".join(f"{ALTS[a]} {100*c/n_simplex:.0f} %" for a, c in sorted(win_all.items(), key=lambda t: -t[1]))
          + ". First among the SMRs: "
          + "; ".join(f"{ALTS[a]} {100*c/n_simplex:.0f} %" for a, c in sorted(win_smr.items(), key=lambda t: -t[1])) + ".",
          "", f"## Random weights (Monte Carlo, {NMC:,} Dirichlet draws at each level)", "",
          "| Alternative | P(first of 5) | P(first among SMRs) | Mean rank |", "|---|---|---|---|"]
    for a in range(5):
        L.append(f"| {ALTS[a]} | {fmt(first_all[a]/NMC, 3)} | "
                 + (fmt(first_smr[a]/NMC, 3) if a in SMR else "–") + f" | {fmt(rank_sum[a]/NMC, 2)} |")
    ws_s, ws_w = mav(ind, V, level_weights(ind, **WS_CASE))
    L += ["", "## Case of the KIND-ET weights-sensitivity sheet: climate priority", "",
          "Objectives: " + ", ".join(f"{o} {fmt(v, 3)}" for o, v in WS_CASE["obj_w"].items())
          + "; areas of Acceptability: " + ", ".join(f"{o} {fmt(v, 3)}" for o, v in WS_CASE["area_w"].items())
          + "; Environment: " + ", ".join(f"{o} {fmt(v, 2)}" for o, v in WS_CASE["ind_w"].items())
          + f" (final CO2 weight {fmt(ws_w[k_co2], 3)}).", "",
          "| " + " | ".join(ALTS) + " |", "|" + "---|" * 5,
          "| " + " | ".join(f"{fmt(x, 3)} ({r})" for x, r in zip(ws_s, ranks(ws_s))) + " |"]
    L += ["", f"BWRX-300 reinforced above BWRX-300 reference in {fmt(100 * reinf_wins / NMC, 1)} % of the draws."]
    L += ["", "## Value functions and domain", "", "| Case | " + " | ".join(ALTS) + " |", "|" + "---|" * 6]
    for k, s in vf_res.items():
        L.append(f"| {k} | " + " | ".join(f"{fmt(x, 3)} ({r})" for x, r in zip(s, ranks(s))) + " |")
    L += ["", "## Data variants (equal weights)", "", "| Variant | " + " | ".join(ALTS) + " |", "|" + "---|" * 6]
    for k, s in variants.items():
        L.append(f"| {k} | " + " | ".join(f"{fmt(x, 3)} ({r})" for x, r in zip(s, ranks(s))) + " |")
    L += ["", f"Extra concrete of NES-2: {extra['concrete_t']:,.0f} t ({extra['concrete_t']/2.30:,.0f} m³), "
          f"{fmt(extra['shield_usd_t'], 3)} US$/t of steam ({fmt(extra['shield_usd_t'] / Q_GJ_T[1], 3)} US$/GJ) "
          f"with concrete at US${CONCRETE_USD_M3:,.0f}/m³. CO2 of all the steam: {fmt(extra['co2_all'], 3)} Mt/a.",
          "", check_m4b(), ""]
    (RES / "summary_m5.md").write_text("\n".join(L), encoding="utf-8")

    # ---------------- figures
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7.0, 3.8))
        order = list(np.argsort(score))
        left = np.zeros(5)
        cols = {"Performance": "#4C72B0", "Cost": "#8C8C8C", "Acceptability": "#55A868"}
        for o in objs:
            ax.barh([ALTS[a] for a in order], [contrib[o][a] for a in order], left=[left[a] for a in order],
                    color=cols[o], label=o, height=0.6)
            for a in range(5):
                left[a] += contrib[o][a]
        for y, a in enumerate(order):
            ax.text(score[a] + 0.01, y, fmt(score[a], 2), va="center", fontsize=8)
        ax.set_xlim(0, 1)
        ax.set_xlabel("multi-attribute value (MAV), equal weights")
        ax.legend(fontsize=7, loc="lower right")
        ax.set_title("M5 — KIND: multi-attribute value by objective", fontsize=9)
        fig.tight_layout()
        fig.savefig(FIG / "M5_ranking.png", dpi=150)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(7.0, 4.0))
        for a, ls in zip(range(5), ("-", "--", "-.", ":", "-")):
            ax.plot(grid * 100, sens[:, a], ls, color="k" if a != GAS else "tab:red", lw=1.3, label=ALTS[a])
        ax.axvline(w0 * 100, color="0.5", lw=0.8)
        ax.text(w0 * 100 + 0.5, 0.05, "reference weight", fontsize=7, color="0.4")
        for a in SMR:
            if not math.isnan(breakeven[a]):
                ax.plot(breakeven[a] * 100, (1 - breakeven[a]) * R[GAS] + breakeven[a] * V[k_co2, GAS], "o", ms=4, color="tab:red")
        ax.set_xlim(0, 60)
        ax.set_ylim(0, 1)
        ax.set_xlabel("weight of CO2 avoided (%)")
        ax.set_ylabel("multi-attribute value")
        ax.legend(fontsize=7)
        ax.grid(alpha=0.3)
        ax.set_title("M5 — sensitivity to the weight of CO2 avoided", fontsize=9)
        fig.tight_layout()
        fig.savefig(FIG / "M5_co2_weight.png", dpi=150)
        plt.close(fig)
    except ImportError:
        print("matplotlib missing: figures not generated")

    # ---------------- KIND-ET spreadsheet
    try:
        from fill_kindet import fill
        ws_case = WS_CASE
        out = fill(ROOT, ind, ALTS, rows_w, level_weights(ind, **ws_case), vf_exp_power=-2.0)
        print("Spreadsheet:", out)
    except Exception as e:      # the analysis remains valid without the spreadsheet
        print("KIND-ET spreadsheet not filled:", e)
    print((RES / "summary_m5.md").read_text(encoding="utf-8"))
    return dict(ind=ind, V=V, w=w, score=score, contrib=contrib, breakeven=breakeven, price_be=price_be,
                variants=variants, vf_res=vf_res, first_all=first_all / NMC, first_smr=first_smr / NMC,
                rank_mean=rank_sum / NMC, reinf_wins=reinf_wins / NMC, win_all=win_all, win_smr=win_smr,
                n_simplex=n_simplex, ws=ws_s)


if __name__ == "__main__":
    main()
