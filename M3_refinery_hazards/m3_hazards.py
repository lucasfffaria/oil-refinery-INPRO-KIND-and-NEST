#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
m3_hazards.py -- Module 3: refinery hazards for the SMR (stand-off distances).

Computes, for representative scenarios of a refinery the size of REDUC:
  1. Explosion (blast wave): minimum stand-off distance R_min = Z * W^(1/3) for
     an incident overpressure of 6.9 kPa (1 psi), with the method of US NRC
     RG 1.91 Rev. 2 (2013): E = alpha * dHc * m_F ; W = E / dH_TNT ;
     Z = 18 m/kg^(1/3).  Yields alpha from Table 1 of the RG: 5 % (class I),
     10 % (class II), 15 % (class III, unknown class and BLEVE).
     Also the stand-off distance for higher design levels (blast-resistant
     structure), from the Kinney-Graham curve (surface burst, 2W),
     calibrated so that 6.9 kPa falls at Z = 18.
  2. LPG sphere BLEVE: fireball (HSE/Roberts correlations:
     D = 5.8 M^(1/3); t = 0.45 M^(1/3) if M < 37 t, otherwise 2.6 M^(1/6)),
     surface emissive power 350 kW/m2 (range 250-400), view factor of a
     sphere, transmissivity 2.02 (Pw x)^(-0.09); distances to 5 and
     12.5 kW/m2.  Fragments: 80-90 % within 4 fireball radii
     (Birk, 1995).
  3. Toxic (H2S): continuous ground-level Gaussian plume, Briggs sigmas
     (rural), distance to the IDLH (100 ppm), stability F/1.5 m/s and
     D/4 m/s.  Screening criteria of RG 1.78 Rev. 1.

Outputs in results/: m3_scenarios.csv, m3_blast_curve.csv, summary_m3.md,
figures/M3_*.png.   Usage: python m3_hazards.py
"""
import csv
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
FIG = RES / "figures"

# ------------------------------------------------------------------ data
DHC_LPG = 46.0e6          # J/kg, lower heating value (propane 46.35; butane 45.7)
DH_TNT = 4.42e6           # J/kg, TNT heat of detonation used in RG 1.91 Rev. 2
Z_1PSI = 18.0             # m/kg^(1/3), RG 1.91 (1 psi = 6.9 kPa)
P0 = 101325.0             # Pa
YIELDS = {"class I (5 %)": 0.05, "class II (10 %)": 0.10,
          "class III/BLEVE (15 %)": 0.15}
RHO_LPG = 540.0           # kg/m3, liquid LPG (propane/butane mixture) at ~25 C
FILL = 0.85               # maximum fill of LPG spheres
FLASH = 0.27              # adiabatic flash fraction of the mixture at 25 C (estimate)

SEP = 350e3               # W/m2 (range 250-400 kW/m2)
T_AMB, RH = 25.0, 0.75    # C, relative humidity (Baixada Fluminense)
PSAT_25 = 3170.0          # Pa, vapor pressure of water at 25 C

IDLH_H2S = 100e-6 * 34.08e-3 / 0.024465   # kg/m3 (100 ppm at 25 C) = 1.39e-4


def sphere_mass(volume_m3):
    return volume_m3 * FILL * RHO_LPG


# ------------------------------------------------------------- explosion
def tnt_mass(m_flam, alpha):
    return alpha * DHC_LPG * m_flam / DH_TNT


def r_min(m_flam, alpha, z=Z_1PSI):
    return z * tnt_mass(m_flam, alpha) ** (1.0 / 3.0)


def kinney_graham(z_free):
    """Incident overpressure / P0 (spherical free-air burst, Z in
    m/kg^(1/3))."""
    a = 808.0 * (1.0 + (z_free / 4.5) ** 2)
    b = math.sqrt((1 + (z_free / 0.048) ** 2) * (1 + (z_free / 0.32) ** 2) *
                  (1 + (z_free / 1.35) ** 2))
    return a / b


def z_for_overpressure(p_pa):
    """Z (m/kg^(1/3), charge W at the surface) for the overpressure p, from the
    Kinney-Graham curve (2W) calibrated to give Z = 18 at 6.9 kPa."""
    def zsurf(p):
        lo, hi = 0.5, 200.0
        for _ in range(200):
            mid = math.sqrt(lo * hi)
            pf = kinney_graham(mid / 2 ** (1 / 3)) * P0
            if pf > p:
                lo = mid
            else:
                hi = mid
        return math.sqrt(lo * hi)
    return zsurf(p_pa) * Z_1PSI / zsurf(6895.0)


# ------------------------------------------------------- fireball
def fireball(m):
    d = 5.8 * m ** (1 / 3)
    t = 0.45 * m ** (1 / 3) if m < 37000 else 2.6 * m ** (1 / 6)
    return d, t


def flux_at(L, m, sep=SEP):
    d, _ = fireball(m)
    r = d / 2
    h = r                              # center at a height of one radius (HSE)
    x = math.hypot(L, h)
    pw = RH * PSAT_25
    tau = min(1.0, 2.02 * (pw * max(x - r, 1.0)) ** -0.09)
    return sep * (r / x) ** 2 * tau


def dist_for_flux(m, q, sep=SEP):
    lo, hi = 1.0, 50000.0
    if flux_at(lo, m, sep) < q:
        return 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if flux_at(mid, m, sep) > q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --------------------------------------------------------------- toxic
def briggs(x, stab):
    if stab == "F":
        sy = 0.04 * x / math.sqrt(1 + 0.0001 * x)
        sz = 0.016 * x / (1 + 0.0003 * x)
    elif stab == "D":
        sy = 0.08 * x / math.sqrt(1 + 0.0001 * x)
        sz = 0.06 * x / math.sqrt(1 + 0.0015 * x)
    else:
        raise ValueError(stab)
    return sy, sz


def plume_conc(x, q, u, stab):
    sy, sz = briggs(x, stab)
    return q / (math.pi * sy * sz * u)


def dist_to_conc(q, u, stab, c):
    lo, hi = 1.0, 100000.0
    if plume_conc(hi, q, u, stab) > c:
        return float("inf")
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if plume_conc(mid, q, u, stab) > c:
            lo = mid
        else:
            hi = mid
    return math.sqrt(lo * hi)


# ----------------------------------------------------------- scenarios
def main():
    RES.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    spheres = {"LPG sphere 3,180 m3 (20,000 bbl, D = 18.2 m)": 3180.0,
               "LPG sphere 8,180 m3 (D = 25 m, 1972 accident report)": 8180.0}
    rows = []
    for name, vol in spheres.items():
        m = sphere_mass(vol)
        for frac, tag in ((2 * FLASH, "cloud = 2 x flash"), (1.0, "cloud = whole inventory")):
            for yname, a in YIELDS.items():
                rows.append({"scenario": name, "mass_t": m / 1e3, "cloud_mass_t": m * frac / 1e3,
                             "assumption": tag, "yield": yname,
                             "W_TNT_t": tnt_mass(m * frac, a) / 1e3,
                             "R_6p9kPa_m": r_min(m * frac, a)})
    for mf in (1e3, 1e4, 3e4):
        for yname, a in YIELDS.items():
            rows.append({"scenario": f"process-unit VCE ({mf/1e3:.0f} t in the cloud)",
                         "mass_t": mf / 1e3, "cloud_mass_t": mf / 1e3, "assumption": "cloud mass",
                         "yield": yname, "W_TNT_t": tnt_mass(mf, a) / 1e3,
                         "R_6p9kPa_m": r_min(mf, a)})
    with open(RES / "m3_scenarios.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})

    # R_min vs. mass curve
    masses = np.logspace(2, 7, 51)
    with open(RES / "m3_blast_curve.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["cloud_mass_kg"] + [f"R_m_{k}" for k in YIELDS])
        for m in masses:
            w.writerow([f"{m:.4g}"] + [f"{r_min(m, a):.1f}" for a in YIELDS.values()])

    # blast-resistant design: stand-off distance vs. design level
    design = [6.9e3, 13.8e3, 20.7e3, 34.5e3, 69e3]
    zs = {p: z_for_overpressure(p) for p in design}

    # fireball and fragments
    fb = []
    for name, vol in spheres.items():
        m = sphere_mass(vol)
        d, t = fireball(m)
        fb.append(dict(scenario=name, mass_t=m / 1e3, D_m=d, duration_s=t,
                       L5_m=dist_for_flux(m, 5e3), L12_m=dist_for_flux(m, 12.5e3),
                       L37_m=dist_for_flux(m, 37.5e3),
                       L5_SEP250=dist_for_flux(m, 5e3, 250e3),
                       L5_SEP400=dist_for_flux(m, 5e3, 400e3),
                       frag_4r_m=4 * d / 2))

    # toxic
    tox = []
    for q in (0.5, 1.0, 2.0, 5.0):
        tox.append(dict(Q_kg_s=q,
                        F15=dist_to_conc(q, 1.5, "F", IDLH_H2S),
                        D4=dist_to_conc(q, 4.0, "D", IDLH_H2S)))

    # ------------------------------------------------------ summary
    L = ["# Module 3 -- refinery hazards (generated by m3_hazards.py)", "",
         "## Explosion: stand-off distance to 6.9 kPa (RG 1.91 Rev. 2, Z = 18 m/kg^1/3)", "",
         "| scenario | cloud assumption | cloud mass (t) | yield | W TNT (t) | R_min (m) |",
         "|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['scenario']} | {r['assumption']} | {r['cloud_mass_t']:,.0f} | {r['yield']} | "
                 f"{r['W_TNT_t']:,.0f} | {r['R_6p9kPa_m']:,.0f} |")
    L += ["", "## Structures designed for a higher overpressure (factor on the R_min for 6.9 kPa)", "",
          "| design level (kPa) | Z (m/kg^1/3) | R / R(6.9 kPa) |", "|---|---|---|"]
    for p, z in zs.items():
        L.append(f"| {p/1e3:.1f} | {z:.1f} | {z/Z_1PSI:.2f} |")
    L += ["", "## LPG sphere BLEVE: fireball and fragments", "",
          "| scenario | mass (t) | D (m) | duration (s) | 37.5 kW/m2 (m) | 12.5 kW/m2 (m) | "
          "5 kW/m2 (m) [SEP 250-400] | 80-90 % of the fragments (m) |", "|---|---|---|---|---|---|---|---|"]
    for f in fb:
        L.append(f"| {f['scenario']} | {f['mass_t']:,.0f} | {f['D_m']:,.0f} | {f['duration_s']:.0f} | "
                 f"{f['L37_m']:,.0f} | {f['L12_m']:,.0f} | {f['L5_m']:,.0f} [{f['L5_SEP250']:,.0f}-"
                 f"{f['L5_SEP400']:,.0f}] | {f['frag_4r_m']:,.0f} |")
    L += ["", "## H2S: distance to the IDLH (100 ppm), ground-level Gaussian plume", "",
          "| release rate (kg/s) | stability F, 1.5 m/s (m) | stability D, 4 m/s (m) |", "|---|---|---|"]
    for t in tox:
        L.append(f"| {t['Q_kg_s']:.1f} | {t['F15']:,.0f} | {t['D4']:,.0f} |")
    (RES / "summary_m3.md").write_text("\n".join(L), encoding="utf-8")

    # ------------------------------------------------------ figure
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        for (yname, a), ls in zip(YIELDS.items(), (":", "--", "-")):
            ax.plot(masses / 1e3, [r_min(m, a) / 1e3 for m in masses], ls, color="k",
                    lw=1.2, label=f"yield {yname}")
        for name, vol in spheres.items():
            m = sphere_mass(vol)
            ax.axvline(m / 1e3, color="tab:red", lw=0.8, alpha=0.6)
            ax.text(m / 1e3 * 1.05, 0.15, name.split(" (")[0], rotation=90, fontsize=7,
                    color="tab:red")
        ax.axhspan(0.11, 0.35, color="tab:blue", alpha=0.15,
                   label="N-16 radiological distance (M1)")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("flammable mass in the cloud (t)")
        ax.set_ylabel("stand-off distance to 6.9 kPa (km)")
        ax.set_title("RG 1.91 Rev. 2: stand-off distance vs. hydrocarbon mass")
        ax.legend(fontsize=7)
        ax.grid(True, which="both", alpha=0.3)
        fig.tight_layout()
        fig.savefig(FIG / "M3_explosion_standoff.png", dpi=150)
        plt.close(fig)
    except ImportError:
        pass
    print((RES / "summary_m3.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
