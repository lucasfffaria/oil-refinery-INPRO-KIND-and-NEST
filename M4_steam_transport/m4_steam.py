#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
m4_steam.py -- Module 4: steam transport from the SMR to the refinery (v2, 1 November 2026).

For each steam source (BWRX-300 via PST, NuScale via IHX, Xe-100 with back-pressure
turbine), each mass flow and each commercial pipe size, marches along the line
(100 m steps) with IAPWS-IF97 properties:
  - friction pressure drop (Darcy-Weisbach, Swamee-Jain friction factor,
    roughness 0.045 mm), +20 % for bends, valves and expansion loops;
  - heat loss through the insulation (mineral wool, 150 mm) and external convection,
    +15 % for supports, flanges and valves;
  - condensate formed (saturated steam) and remaining superheat.
A line serves a refinery header up to the distance at which the pressure falls below
the header pressure + 0.1 MPa, the temperature falls below the header minimum or the
velocity exceeds the limit (35 m/s saturated, 50 m/s superheated) at any point of the line.
At each distance it chooses the pipe size with the lowest levelized cost (US$/t of steam):
line annuity (+ condensate return) + O&M + value of the energy lost.
  - physical maximum distance: not even the pipe size that reaches farthest serves the header;
  - economic maximum distance: the cost exceeds 10 % of the steam value (cost of the natural
    gas that a boiler would burn to make the same steam).

Usage: python m4_steam.py        (requires numpy, matplotlib and iapws)
Outputs in results/: m4_line_profiles.csv, m4_costs.csv, m4_dmax.csv, summary_m4.md,
figures/M4_transport_cost.png and figures/M4_window.png.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

try:
    from iapws import IAPWS97
except ImportError:
    sys.exit("The iapws package is missing. Run:  python -m pip install iapws   (RUN_M4.bat does this)")

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
FIG = RES / "figures"

# ------------------------------------------------------------------ steam sources
# Origin of each number: README.md, section "References".
TSAT_BWR_SEC = 260.0          # C; saturated secondary steam of the PST (BWRX-300 process heat: 100-260 C)
NUSCALE_P, NUSCALE_H = 2.3, 2952.0   # MPa, kJ/kg; process steam at the IHX outlet ("point 2", WP-177424)
XE_P_IN, XE_T_IN = 16.5, 565.0       # MPa, C; steam from the Xe-100 steam generator
XE_P_OUT, XE_ETA = 5.0, 0.85         # MPa; back-pressure turbine exhaust; isentropic efficiency
NUSCALE_COMP = (6.9, 500.0)          # MPa, C; IHX steam compressed and heated ("point 3", WP-177424)

# Refinery headers: minimum delivery pressure (MPa) and minimum temperature (C)
# "HP + superheater": the line carries saturated steam at >= 4.1 MPa and a gas-fired (or
# electric) superheater at the refinery brings it to 350 C; the value credited to the nuclear
# steam is only that of the saturated part (about 89 % of the enthalpy of HP steam).
HEADERS = {
    "HP (4.0 MPa, >= 350 C)": dict(P=4.0, Tmin=350.0),
    "HP + superheater at the refinery": dict(P=4.0, Tmin=None),
    "MP (1.0 MPa)": dict(P=1.0, Tmin=None),
    "LP (0.3 MPa)": dict(P=0.3, Tmin=None),
}
S_BWR, S_NUS, S_NUC, S_XE = ("BWRX-300 via PST", "NuScale via IHX",
                             "NuScale + compression (WP-177424)", "Xe-100 + back-pressure turbine")
H_AP, H_APS, H_MP, H_BP = list(HEADERS)
# combinations computed (NuScale with compression only makes sense for the HP header)
COMBOS = {S_BWR: [H_AP, H_APS, H_MP, H_BP], S_NUS: [H_AP, H_APS, H_MP, H_BP],
          S_NUC: [H_AP], S_XE: [H_AP, H_MP, H_BP]}
FLOWS = [50.0, 100.0, 200.0]          # kg/s (180, 360 and 720 t/h)
MARGIN = 0.1                          # MPa of margin at the delivery valve
VMAX_SAT, VMAX_SUP = 35.0, 50.0       # m/s, checked along the whole line
# nominal sizes (mm) and outside diameters (m), ASME B36.10
OD = {200: 0.2191, 250: 0.2731, 300: 0.3239, 350: 0.3556, 400: 0.4064, 450: 0.4572,
      500: 0.5080, 600: 0.6096, 700: 0.7112, 800: 0.8128, 900: 0.9144, 1000: 1.0160,
      1200: 1.2192}
DN = sorted(OD)
L_MAX, DX = 40000.0, 100.0            # m
FITTINGS = 1.20                       # pressure drop +20 % (bends, valves, expansion loops)
HL_FACTOR = 1.15                      # heat loss +15 % (supports, flanges, valves)

# insulation and ambient
T_AMB = 25.0
T_INS = 0.15                          # m of mineral wool
H_OUT = 10.0                          # W/m2K (outside air with wind)
ROUGH = 0.045e-3                      # m (commercial carbon steel)
S_ALLOW = 118.0                       # MPa, allowable stress (A106 B up to ~350 C; P11/P22 above)

# economics
C600_REF = 3500.0       # US$/m installed for DN600 (range 2,000-5,000; see README.md)
C600_SENS = (2000.0, 5000.0)
B_EXP = 1.0             # cost ~ diameter^B_EXP
ALLOY_T, ALLOY_FACTOR = 370.0, 1.3    # above 370 C the line is alloy steel (P11/P22): +30 %
RETURN_FACTOR = 1.3     # condensate return line (+30 %)
WACC, LIFE, OM = 0.08, 30, 0.015
HOURS = 8760 * 0.93
GAS = (5.0, 12.0, 20.0)   # US$/MMBtu: cheap gas (market opening), reference, industry average
GAS_REF = 12.0
ETA_BOILER = 0.90
H_FW = 440.0            # kJ/kg, feedwater at 105 C
THRESHOLD = 0.10        # transport cost / steam value

# minimum stand-off distances from the other modules (km), used only in the window figure
M3_LPG = (1.34, 2.37, 3.25)      # LPG sphere explosion, RG 1.91: minimum, reference, maximum
M3_HARDEN_20KPA = 0.45           # stand-off factor if the structures withstand 20.7 kPa
M1_N16 = (0.11, 0.40)            # N-16 dose (BWR only): worker 0.3 mSv/a ... public 0.1 mSv/a
REPORT_KM = [0.5, 1, 2, 2.4, 3, 3.2, 5, 7.5, 10, 15, 20, 25, 30, 40]


def crf(i, n):
    return i * (1 + i) ** n / ((1 + i) ** n - 1)


def wall_and_id(dn, p_mpa):
    od = OD[dn]
    t = p_mpa * 1.1 * od / (2 * S_ALLOW) + 0.0015 + 0.002      # Barlow + corrosion + tolerance
    return od, od - 2 * t


def pipe_cost(od, c600, alloy):
    return c600 * (od / OD[600]) ** B_EXP * (ALLOY_FACTOR if alloy else 1.0)


def k_ins(t_mean):
    return 0.035 + 0.00012 * t_mean


def source_states():
    """Steam state at the outlet of each source: (P MPa, h kJ/kg, T C, superheated?)."""
    out = {}
    st = IAPWS97(T=TSAT_BWR_SEC + 273.15, x=1)
    out[S_BWR] = (st.P, st.h)
    out[S_NUS] = (NUSCALE_P, NUSCALE_H)
    out[S_NUC] = (NUSCALE_COMP[0], IAPWS97(P=NUSCALE_COMP[0], T=NUSCALE_COMP[1] + 273.15).h)
    s_in = IAPWS97(P=XE_P_IN, T=XE_T_IN + 273.15)
    s_is = IAPWS97(P=XE_P_OUT, s=s_in.s)
    out[S_XE] = (XE_P_OUT, s_in.h - XE_ETA * (s_in.h - s_is.h))
    res = {}
    for k, (p, h) in out.items():
        s = IAPWS97(P=p, h=h)
        tsat = IAPWS97(P=p, x=1).T
        res[k] = (p, h, s.T - 273.15, s.T > tsat + 5.0)
    return res


def march(p0, h0, mdot, did, od):
    """Marches along the line; returns arrays per step: L (m), P (MPa), T (C), h, quality, cumulative heat loss (W), v (m/s)."""
    area = math.pi * did ** 2 / 4
    p, h, q_acc = p0, h0, 0.0
    rows = []
    n = int(L_MAX / DX)
    for i in range(n + 1):
        st = IAPWS97(P=p, h=h)
        t = st.T - 273.15
        x = st.x if st.x is not None else 1.0
        rho = st.rho
        v = mdot / (rho * area)
        rows.append((i * DX, p, t, h, x, q_acc, v))
        if i == n:
            break
        mu = st.mu if st.mu else 1.8e-5
        re = rho * v * did / mu
        f = 0.25 / (math.log10(ROUGH / (3.7 * did) + 5.74 / re ** 0.9)) ** 2
        dp = FITTINGS * f * DX / did * rho * v ** 2 / 2 / 1e6
        tm = (t + T_AMB) / 2
        r_ins = math.log((od / 2 + T_INS) / (od / 2)) / (2 * math.pi * k_ins(tm))
        r_out = 1 / (H_OUT * 2 * math.pi * (od / 2 + T_INS))
        q = HL_FACTOR * (t - T_AMB) / (r_ins + r_out) * DX
        q_acc += q
        p = p - dp
        h = h - q / mdot / 1000.0
        if p < 0.15:
            break
    return np.array(rows)


def limit_index(prof, hd, vmax):
    """Last index (100 m step) at which the line still serves the header; -1 if not even at the outlet."""
    p, t, v = prof[:, 1], prof[:, 2], prof[:, 6]
    ok = (p >= hd["P"] + MARGIN) & (v <= vmax)
    if hd["Tmin"] is not None:
        ok &= t >= hd["Tmin"]
    if not ok[0]:
        return -1
    bad = np.flatnonzero(~ok)
    return (len(ok) - 1) if len(bad) == 0 else int(bad[0] - 1)


def steam_value(header, gas):
    hp = header["P"]
    if header["Tmin"]:
        hs = IAPWS97(P=hp, T=header["Tmin"] + 273.15).h
    else:
        hs = IAPWS97(P=hp, x=1).h
    gj_per_t = (hs - H_FW) / ETA_BOILER / 1000.0
    return gj_per_t * gas / 1.055     # US$/t (1 MMBtu = 1.055 GJ)


def br(v, nd=2):
    return f"{v:,.{nd}f}"


def fmt_km(v):
    return ">40" if v is None else (f"{v:.0f}" if v >= 10 else br(v, 1))


def main():
    RES.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    a_fac = crf(WACC, LIFE) + OM
    n = int(L_MAX / DX)
    km = np.arange(n + 1) * DX / 1000.0
    src = source_states()

    lines = {}
    for sname, (p0, h0, t0, sup) in src.items():
        for m in FLOWS:
            for dn in DN:
                od, did = wall_and_id(dn, p0)
                lines[(sname, m, dn)] = (od, did, march(p0, h0, m, did, od))

    with open(RES / "m4_line_profiles.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "flow_kg_s", "DN_mm", "D_int_m", "L_km", "P_MPa", "T_C", "quality",
                    "v_m_s", "heat_loss_pct"])
        for (sname, m, dn), (od, did, prof) in lines.items():
            h0 = prof[0, 3]
            for row in prof[::10]:
                L, p, t, h, x, q, v = row
                w.writerow([sname, f"{m:.0f}", dn, f"{did:.3f}", f"{L/1e3:.1f}", f"{p:.3f}",
                            f"{t:.1f}", f"{x:.4f}", f"{v:.1f}", f"{100 * q / (m * h0 * 1e3):.3f}"])

    # ------------------------------------------------ design by distance
    dmax_rows, cost_rows = [], []
    curves = {}                      # (source, header, flow, gas, c600) -> minimum cost per km
    for sname, (p0, h0, t0, sup) in src.items():
        vmax = VMAX_SUP if sup else VMAX_SAT
        alloy = t0 > ALLOY_T
        for hname in COMBOS[sname]:
            hd = HEADERS[hname]
            for m in FLOWS:
                steam_t = m * 3600 * HOURS / 1000.0
                lim = {dn: limit_index(lines[(sname, m, dn)][2], hd, vmax) for dn in DN}
                best_lim = max(lim.values())
                feasible = best_lim >= 1
                phys = None if best_lim >= n else (best_lim * DX / 1000.0 if feasible else 0.0)
                for c600 in (C600_REF,) + C600_SENS:
                    capk, lossk = {}, {}
                    for dn in DN:
                        od, did, prof = lines[(sname, m, dn)]
                        cap = np.full(n + 1, np.inf)
                        loss = np.full(n + 1, np.inf)
                        if lim[dn] >= 1:
                            j = lim[dn] + 1
                            cap[:j] = pipe_cost(od, c600, alloy) * RETURN_FACTOR * km[:j] * 1000 * a_fac / steam_t
                            loss[:j] = prof[:j, 5] / (m * prof[0, 3] * 1e3)
                        capk[dn], lossk[dn] = cap, loss
                    for gas in GAS:
                        val = steam_value(hd, gas)
                        tot = np.vstack([capk[dn] + lossk[dn] * val for dn in DN])
                        tot[:, 0] = np.inf                       # L = 0 is not a design
                        imin = np.argmin(tot, axis=0)
                        cmin = tot[imin, np.arange(n + 1)]
                        curves[(sname, hname, m, gas, c600)] = cmin
                        econ = None
                        if feasible:
                            thr = THRESHOLD * val
                            over = np.flatnonzero((cmin[1:] > thr) & np.isfinite(cmin[1:])) + 1
                            if len(over):
                                k = over[0]
                                if k > 1 and np.isfinite(cmin[k - 1]):
                                    econ = km[k - 1] + (thr - cmin[k - 1]) / (cmin[k] - cmin[k - 1]) * (km[k] - km[k - 1])
                                else:
                                    econ = km[k]
                        if not feasible:
                            dmax, limite = 0.0, "infeasible"
                        elif econ is None and phys is None:
                            dmax, limite = None, ">40 km"
                        elif econ is not None and (phys is None or econ <= phys):
                            dmax, limite = econ, "economic"
                        else:
                            dmax, limite = phys, "physical"
                        dmax_rows.append(dict(source=sname, header=hname, flow_kg_s=m, gas_USD_MMBtu=gas,
                                              line_cost_DN600_USD_m=c600, feasible=feasible,
                                              dmax_physical_km=phys, dmax_economic_km=econ, dmax_km=dmax,
                                              limit=limite, steam_value_USD_t=val))
                        if c600 != C600_REF:
                            continue
                        for Lkm in REPORT_KM:
                            i = int(round(Lkm * 1000 / DX))
                            if not np.isfinite(cmin[i]):
                                continue
                            dn = DN[imin[i]]
                            od, did, prof = lines[(sname, m, dn)]
                            L, p, t, h, x, q, v = prof[i]
                            vmx = prof[: i + 1, 6].max()
                            capex = pipe_cost(od, c600, alloy) * RETURN_FACTOR * L
                            cost_rows.append(dict(source=sname, header=hname, flow_kg_s=m, gas_USD_MMBtu=gas,
                                                  L_km=Lkm, DN=dn, P_delivered_MPa=p, T_delivered_C=t, quality=x,
                                                  v_max_m_s=vmx, heat_loss_pct=100 * q / (m * prof[0, 3] * 1e3),
                                                  capex_MUSD=capex / 1e6, cost_USD_t=cmin[i],
                                                  steam_value_USD_t=val, cost_fraction_of_value=cmin[i] / val))

    def wcsv(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            for r in rows:
                w.writerow({k: ("" if v is None else (f"{v:.4g}" if isinstance(v, float) else v))
                            for k, v in r.items()})
    wcsv(RES / "m4_dmax.csv", dmax_rows)
    wcsv(RES / "m4_costs.csv", cost_rows)

    def get(sname, hname, m, gas, c600=C600_REF):
        return [r for r in dmax_rows if r["source"] == sname and r["header"] == hname and r["flow_kg_s"] == m
                and r["gas_USD_MMBtu"] == gas and r["line_cost_DN600_USD_m"] == c600][0]

    # ------------------------------------------------ summary
    L = ["# Module 4 -- steam transport (generated by m4_steam.py v2)", "",
         "Sources (steam state at the line inlet):", ""]
    for k, (p, h, t, sup) in src.items():
        L.append(f"- {k}: {br(p)} MPa, {t:.0f} C, h = {h:,.0f} kJ/kg ({'superheated' if sup else 'saturated'})")
    L += ["", f"Line: US${C600_REF:,.0f}/m for DN600 (proportional to the diameter; alloy steel +30 % above "
          f"{ALLOY_T:.0f} C), condensate return x{br(RETURN_FACTOR, 1)}; annuity {br(100*a_fac, 1)} %/a "
          f"(WACC {100*WACC:.0f} %, {LIFE} years, O&M {br(100*OM, 1)} %); {HOURS:,.0f} h/a; "
          f"gas at US${GAS[0]:.0f} / {GAS[1]:.0f} / {GAS[2]:.0f} per MMBtu; economic limit = "
          f"{100*THRESHOLD:.0f} % of the steam value. 'HP + superheater': the line carries saturated steam "
          f"at >= 4.1 MPa and a superheater at the refinery brings it to 350 C; the credited value is only that "
          f"of the saturated part.",
          "", "## Maximum distance (km), reference line cost", "",
          "d_max = the smaller of the economic and the physical distance, for gas at US$5 / 12 / 20 per MMBtu. "
          "'>40' = not reached within 40 km; 'infeasible' = header not served even at the source outlet.", "",
          "| source | header | flow (kg/s) | steam value (US$/t) | d_max (gas 5 / 12 / 20) | physical d_max | limit (gas 12) |",
          "|---|---|---|---|---|---|---|"]
    for sname in src:
        for hname in COMBOS[sname]:
            for m in FLOWS:
                rr = [get(sname, hname, m, g) for g in GAS]
                if not rr[0]["feasible"]:
                    L.append(f"| {sname} | {hname} | {m:.0f} | - | - | - | infeasible |")
                    continue
                L.append(f"| {sname} | {hname} | {m:.0f} | {rr[0]['steam_value_USD_t']:.0f}-"
                         f"{rr[2]['steam_value_USD_t']:.0f} | "
                         + " / ".join(fmt_km(r["dmax_km"]) for r in rr)
                         + f" | {fmt_km(rr[0]['dmax_physical_km'])} | {rr[1]['limit']} |")
    L += ["", "## Sensitivity to the line cost (gas at US$12/MMBtu)", "",
          "| source | header | flow (kg/s) | US$2,000/m | US$3,500/m | US$5,000/m |", "|---|---|---|---|---|---|"]
    for sname in src:
        for hname in COMBOS[sname]:
            if hname == H_BP:
                continue
            for m in FLOWS:
                rr = [get(sname, hname, m, GAS_REF, c) for c in (C600_SENS[0], C600_REF, C600_SENS[1])]
                if not rr[0]["feasible"]:
                    continue
                L.append(f"| {sname} | {hname} | {m:.0f} | " + " | ".join(fmt_km(r["dmax_km"]) for r in rr) + " |")
    for Lkm in (2.4, 3.2):
        L += ["", f"## Transport cost at {br(Lkm, 1)} km "
              f"({'reference' if Lkm == 2.4 else 'maximum'} stand-off distance from the LPG sphere, M3), gas at US$12/MMBtu", "",
              "LP header: practically the same as MP (omitted).", "",
              "| source | header | flow (kg/s) | DN | cost (US$/t) | % of value | heat loss (%) | delivered P (MPa) | delivered T (C) |",
              "|---|---|---|---|---|---|---|---|---|"]
        for r in cost_rows:
            if r["L_km"] == Lkm and r["gas_USD_MMBtu"] == GAS_REF and r["header"] != H_BP:
                L.append(f"| {r['source']} | {r['header']} | {r['flow_kg_s']:.0f} | {r['DN']} | "
                         f"{br(r['cost_USD_t'])} | {br(100*r['cost_fraction_of_value'], 1)} | {br(r['heat_loss_pct'])} | "
                         f"{br(r['P_delivered_MPa'])} | {r['T_delivered_C']:.0f} |")
    (RES / "summary_m4.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # ------------------------------------------------ figures
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Patch
        from matplotlib.lines import Line2D
    except ImportError:
        print("matplotlib not found: figures not generated")
        print((RES / "summary_m4.md").read_text(encoding="utf-8"))
        return

    # (a) cost vs. distance, BWRX-300 -> MP header
    fig, ax = plt.subplots(figsize=(6.8, 4.3))
    for m, ls in zip(FLOWS, (":", "--", "-")):
        c = curves[(S_BWR, H_MP, m, GAS_REF, C600_REF)]
        ok = np.isfinite(c)
        ax.plot(km[ok][1:], c[ok][1:], ls, color="k", lw=1.2, label=f"{m:.0f} kg/s ({m*3.6:.0f} t/h)")
    for gas, col in zip(GAS, ("tab:green", "tab:blue", "tab:red")):
        v = THRESHOLD * steam_value(HEADERS[H_MP], gas)
        ax.axhline(v, color=col, lw=0.8)
        ax.text(39.5, v * 1.03, f"10 % of the steam value, gas at US${gas:.0f}/MMBtu", fontsize=7,
                color=col, ha="right", va="bottom")
    ax.axvspan(M3_LPG[0], M3_LPG[2], color="tab:orange", alpha=0.18, label="LPG sphere stand-off distance (M3)")
    ax.set_xlim(0, 40)
    ax.set_ylim(0, 1.15 * THRESHOLD * steam_value(HEADERS[H_MP], GAS[-1]))
    ax.set_xlabel("line length (km)")
    ax.set_ylabel("transport cost (US$/t of steam)")
    ax.set_title("BWRX-300 via PST -> 1.0 MPa header (losses valued with gas at US$12/MMBtu)", fontsize=9)
    ax.legend(fontsize=7, loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "M4_transport_cost.png", dpi=150)
    plt.close(fig)

    # (b) co-location window at 100 kg/s
    rows = [(S_BWR, H_MP, "BWRX-300 via PST\nMP/LP header"),
            (S_BWR, H_APS, "BWRX-300 via PST\nHP + superheater"),
            (S_NUS, H_MP, "NuScale via IHX\nMP/LP header"),
            (S_NUC, H_AP, "NuScale + compression\nHP header (>= 350 C)"),
            (S_XE, H_MP, "Xe-100 + back-pressure turbine\nMP/LP header"),
            (S_XE, H_AP, "Xe-100 + back-pressure turbine\nHP header (>= 350 C)")]
    fig, ax = plt.subplots(figsize=(7.6, 4.9))
    for i, (sname, hname, lab) in enumerate(rows):
        y = len(rows) - 1 - i
        rr = [get(sname, hname, 100.0, g) for g in GAS]
        if not rr[0]["feasible"]:
            ax.text(0.3, y, "infeasible", va="center", fontsize=7.5, color="0.35")
            continue
        dl = [60.0 if r["dmax_km"] is None else r["dmax_km"] for r in rr]
        ax.barh(y, M3_LPG[2] - M3_LPG[0], left=M3_LPG[0], height=0.5, color="tab:orange", alpha=0.25, lw=0)
        ax.barh(y, dl[1] - M3_LPG[1], left=M3_LPG[1], height=0.5, color="tab:blue", alpha=0.85, lw=0)
        ax.plot([dl[0], dl[2]], [y, y], color="k", lw=1)
        for d in (dl[0], dl[2]):
            ax.plot([d, d], [y - 0.15, y + 0.15], color="k", lw=1)
        ax.plot([M3_LPG[1] * M3_HARDEN_20KPA], [y], marker="|", color="tab:orange", ms=12, mew=2)
        if sname == S_BWR:
            ax.plot(M1_N16, [y, y], color="tab:purple", lw=4, solid_capstyle="butt")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[2] for r in rows][::-1], fontsize=7.5)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xscale("log")
    ax.set_xlim(0.05, 60)
    ax.set_xticks([0.1, 0.3, 1, 3, 10, 30])
    ax.set_xticklabels(["0.1", "0.3", "1", "3", "10", "30"])
    ax.set_xlabel("distance from the SMR (km)")
    ax.set_title("Co-location window (100 kg/s): from d_min (M1, M3) to d_max (M4)\n"
                 "Direct HP with BWRX-300 or NuScale via IHX: infeasible (steam does not reach 350 C)", fontsize=8.5)
    ax.legend(handles=[Patch(color="tab:purple", label="N-16 (M1, BWR only)"),
                       Patch(color="tab:orange", alpha=0.25, label="LPG sphere (M3), 1.3-3.2 km"),
                       Line2D([], [], marker="|", color="tab:orange", ls="none", ms=10, mew=2,
                              label="same, structures for 20.7 kPa (1.1 km)"),
                       Patch(color="tab:blue", label="window: 2.4 km to d_max with gas at US$12"),
                       Line2D([], [], color="k", label="d_max with gas at US$5 and 20")],
              fontsize=6.8, loc="upper center", bbox_to_anchor=(0.45, -0.16), ncol=3, frameon=False)
    ax.grid(axis="x", alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(FIG / "M4_window.png", dpi=150)
    plt.close(fig)
    print((RES / "summary_m4.md").read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()
