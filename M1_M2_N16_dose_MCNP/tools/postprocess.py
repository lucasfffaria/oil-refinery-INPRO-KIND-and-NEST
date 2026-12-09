#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
postprocess.py
==============
Reads the MCTAL files of the campaign, builds the response functions (dose
per unit N-16 activity in each component), combines them with the inventory
model (source_term.py) and computes the annual dose at the refinery receptors
and the minimum co-location distance for several dose criteria.

Outputs in results/:
  response_functions.csv   uSv/h per GBq of N-16, by case and receptor
  inventories.csv          GBq by component x scenario
  dose_scenarios.csv       annual dose by receptor x scenario x design
  dmin_table.csv           minimum distance by criterion
  summary.md               human-readable summary
  figures/*.png            diagnostic figures
Usage: python tools/postprocess.py
(if the production run of a case does not exist, the pilot run is used and
flagged in summary.md)
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mctal_reader import read_mctal, detector_results, detector_spectra  # noqa
from source_term import Params, inventories, CHEMISTRY, C0_RANGE   # noqa

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = RES / "figures"

CF = 0.93                      # capacity factor
OCC = {"full": 8760.0, "worker": 2000.0}           # h/a
CRITERIA = [1.0, 0.3, 0.1, 0.01]                   # mSv/a
F_COG = [0.0, 0.2, 0.4, 0.6]
TURB_CFG = {  # label -> cases by component
    "Rv00": dict(HP="T_HP_Rv00", MSR="T_MSR_Rv00", MSL="T_MSL_Rv00",
                 LP="T_LP_roofL"),
    "Rv30": dict(HP="T_HP_Rv30", MSR="T_MSR_Rv30", MSL="T_MSL_Rv30",
                 LP="T_LP_roofL"),
    "Rv60": dict(HP="T_HP_Rv60", MSR="T_MSR_Rv60", MSL="T_MSL_Rv60",
                 LP="T_LP_roofL"),
    "Rv90": dict(HP="T_HP_Rv90", MSR="T_MSR_Rv90", MSL="T_MSL_Rv90",
                 LP="T_LP_roofL"),
    "Rv00+TBroof30": dict(HP="T_HP_Rv00_roofH", MSR="T_MSR_Rv00_roofH",
                          MSL="T_MSL_Rv00", LP="T_LP_roofH"),
    # Sensitivity of the LP turbine (dominant term).  In "TB90" the
    # cavity sources use the reference TB (conservative).
    "Rv60+LP0.30": dict(HP="T_HP_Rv60", MSR="T_MSR_Rv60", MSL="T_MSL_Rv60",
                        LP="T_LP_rho030"),
    "Rv60+TB90+TBroof30": dict(HP="T_HP_Rv60", MSR="T_MSR_Rv60",
                               MSL="T_MSL_Rv60", LP="T_LP_TB90_roofH"),
}
PST_CFG = {"Rp30/Wp60": "P_PST_Rp30_Wp60", "Rp60/Wp60": "P_PST_Rp60_Wp60",
           "Rp90/Wp60": "P_PST_Rp90_Wp60", "Rp60/Wp30": "P_PST_Rp60_Wp30",
           "Rp60/Wp90": "P_PST_Rp60_Wp90", "Rp90/Wp120": "P_PST_Rp90_Wp120",
           "Rp120/Wp120": "P_PST_Rp120_Wp120",
           "Rp60/Wp60 rho0.65": "P_PST_rho065"}
# (variant, reference, description) -> sensitivity table in summary.md
SENS = [("T_HP_Rv60", "T_HP_Rv00", "HP: N-16 cavity roof 60 cm (ref. no roof)"),
        ("T_MSR_Rv60", "T_MSR_Rv00", "MSR: N-16 cavity roof 60 cm (ref. no roof)"),
        ("T_MSL_Rv60", "T_MSL_Rv00", "MSL: N-16 cavity roof 60 cm (ref. no roof)"),
        ("T_LP_roofH", "T_LP_roofL", "LP: TB roof of 30 cm concrete"),
        ("T_LP_rho030", "T_LP_roofL", "LP: interior 0.30 g/cm3 (ref. 0.102)"),
        ("T_LP_TB90_roofH", "T_LP_roofL",
         "LP: TB walls 90 cm + roof 30 cm"),
        ("P_PST_Rp30_Wp60", "P_PST_Rp60_Wp60", "PST: roof 30 cm (ref. 60)"),
        ("P_PST_Rp90_Wp60", "P_PST_Rp60_Wp60", "PST: roof 90 cm (ref. 60)"),
        ("P_PST_Rp60_Wp30", "P_PST_Rp60_Wp60", "PST: walls 30 cm (ref. 60)"),
        ("P_PST_Rp60_Wp90", "P_PST_Rp60_Wp60", "PST: walls 90 cm (ref. 60)"),
        ("P_PST_Rp120_Wp120", "P_PST_Rp60_Wp60",
         "PST: roof and walls 120 cm"),
        ("P_PST_rho065", "P_PST_Rp60_Wp60",
         "PST: tube bundle 0.65 g/cm3 (ref. 1.30)")]
SENS_AT = ["Y+0100", "Y+0300", "Y+0500"]


def load_responses(meta, allow_pilot):
    k = meta["photons_per_decay"] * 1e9 * 3600.0 * 1e-6   # -> uSv/h per GBq
    resp, spectra, info = {}, {}, {}
    for c in meta["cases"]:
        name = c["case"]
        src = None
        for stage in ("prod", "simple", "pilot"):
            f = ROOT / "runs" / stage / name / f"{name}.m"
            if f.is_file() and (stage != "pilot" or allow_pilot):
                src = (stage, f)
                break
        if not src:
            continue
        m = read_mctal(src[1])
        info[name] = dict(stage=src[0], nps=m["nps"])
        if name.startswith("V1"):
            phi, ephi, phiu, ephiu = detector_results(m, 5)
            h, eh, hu, ehu = detector_results(m, 15)
            resp[name] = dict(phi=phi, ephi=ephi, phiu=phiu, ephiu=ephiu,
                              h=h, eh=eh, hu=hu, ehu=ehu)
            continue
        tot, etot, unc, eunc = detector_results(m, 5)
        resp[name] = dict(R=tot * k, E=etot, Ru=unc * k, Eu=eunc)
        if 15 in m["tallies"]:
            spectra[name] = detector_spectra(m, 15)
    return resp, spectra, info


def dmin_along(d, dose, limit):
    """Smallest distance beyond which the dose stays <= limit (log-log)."""
    d, dose = np.asarray(d, float), np.asarray(dose, float)
    if np.all(dose <= limit):
        return 0.0, "<%g" % d[0]
    if dose[-1] > limit:
        return float("inf"), ">%g" % d[-1]
    idx = np.where(dose > limit)[0][-1]
    x0, x1 = math.log(d[idx]), math.log(d[idx + 1])
    y0, y1 = math.log(dose[idx]), math.log(max(dose[idx + 1], 1e-300))
    x = x0 + (math.log(limit) - y0) * (x1 - x0) / (y1 - y0)
    v = math.exp(x)
    return v, "%.0f" % v


def main():
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    meta = json.loads((ROOT / "decks" / "case_list.json").read_text())
    RES.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    resp, spectra, info = load_responses(meta, True)
    if not resp:
        print("No MCTAL file found in runs/. Run the campaign first.")
        return 1
    recs = meta["receptors"]
    lines = sorted(set(r["line"] for r in recs), key=lambda s: s)
    idx = {ln: [i for i, r in enumerate(recs) if r["line"] == ln]
           for ln in lines}
    used_pilot = [n for n, v in info.items() if v["stage"] == "pilot"]

    # ------------------------------------------------ response functions
    with open(RES / "response_functions.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "stage", "nps", "receptor", "line", "d_m",
                    "d_from_TB_wall_m", "x_cm", "y_cm", "z_cm",
                    "uSv_h_per_GBq", "rel_err", "uncollided_uSv_h_per_GBq",
                    "rel_err_unc"])
        for name, r in resp.items():
            if name.startswith("V1"):
                continue
            for i, rc in enumerate(recs):
                w.writerow([name, info[name]["stage"], info[name]["nps"],
                            rc["label"], rc["line"], rc["d_m"],
                            "%.1f" % rc["d_from_TB_wall_m"], rc["x"], rc["y"],
                            rc["z"], "%.5e" % r["R"][i], "%.4f" % r["E"][i],
                            "%.5e" % r["Ru"][i], "%.4f" % r["Eu"][i]])

    # ------------------------------------------------ inventories
    inv_rows = []
    for chem, mult in CHEMISTRY.items():
        for c0n, c0 in C0_RANGE.items():
            p = Params(c0_ref_MBq_g=c0, chem_mult=mult)
            for f in F_COG:
                inv = inventories(p, f)
                inv_rows.append(dict(chem=chem, c0=c0n, f_cog=f,
                                     **{k: v / 1e9 for k, v in inv.items()}))
    with open(RES / "inventories.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(inv_rows[0].keys()))
        w.writeheader()
        w.writerows(inv_rows)

    # ------------------------------------------------ dose by scenario
    def total_rate(tcfg, pcfg, inv):
        """uSv/h at each receptor (sum of components) + relative error."""
        rate = np.zeros(len(recs))
        var = np.zeros(len(recs))
        missing = []
        for comp, case in TURB_CFG[tcfg].items():
            if case not in resp:
                missing.append(case)
                continue
            contrib = inv[comp] / 1e9 * resp[case]["R"]
            rate += contrib
            var += (contrib * resp[case]["E"]) ** 2
        if inv["PST"] > 0:
            case = PST_CFG[pcfg]
            if case in resp:
                contrib = inv["PST"] / 1e9 * resp[case]["R"]
                rate += contrib
                var += (contrib * resp[case]["E"]) ** 2
            else:
                missing.append(case)
        relerr = np.sqrt(var) / np.where(rate > 0, rate, 1)
        return rate, relerr, missing

    dose_rows, dmin_rows = [], []
    for tcfg in TURB_CFG:
        for pcfg in PST_CFG:
            for chem, mult in CHEMISTRY.items():
                for c0n, c0 in C0_RANGE.items():
                    p = Params(c0_ref_MBq_g=c0, chem_mult=mult)
                    for f in F_COG:
                        inv = inventories(p, f)
                        rate, rerr, miss = total_rate(tcfg, pcfg, inv)
                        if miss:
                            continue
                        for occn, hours in OCC.items():
                            ann = rate * hours * CF / 1000.0   # mSv/a
                            for i, rc in enumerate(recs):
                                dose_rows.append([tcfg, pcfg, chem, c0n, f,
                                                  occn, rc["label"],
                                                  rc["line"], rc["d_m"],
                                                  "%.4e" % rate[i],
                                                  "%.4e" % ann[i],
                                                  "%.3f" % rerr[i]])
                            for ln in ("+y", "-y", "+x"):
                                ii = idx.get(ln, [])
                                if not ii:
                                    continue
                                d = [recs[i]["d_m"] for i in ii]
                                for lim in CRITERIA:
                                    v, txt = dmin_along(d, ann[ii], lim)
                                    dmin_rows.append([tcfg, pcfg, chem, c0n,
                                                      f, occn, ln, lim, txt,
                                                      v])
    with open(RES / "dose_scenarios.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["turbine_cfg", "pst_cfg", "chem", "c0", "f_cog",
                    "occupancy", "receptor", "line", "d_m", "uSv_h",
                    "mSv_per_year", "rel_err"])
        w.writerows(dose_rows)
    with open(RES / "dmin_table.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["turbine_cfg", "pst_cfg", "chem", "c0", "f_cog",
                    "occupancy", "line", "criterion_mSv_a", "dmin_m_text",
                    "dmin_m"])
        w.writerows(dmin_rows)

    make_figures(meta, resp, spectra, info, recs, idx, total_rate)
    write_summary(meta, resp, info, dmin_rows, used_pilot)
    print("Results in", RES)
    return 0


# ======================================================================
def make_figures(meta, resp, spectra, info, recs, idx, total_rate):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not available: figures not generated")
        return
    plt.rcParams.update({"font.size": 9, "axes.grid": True,
                         "grid.alpha": 0.3, "figure.dpi": 150})
    iy = idx.get("+y", [])
    d_y = np.array([recs[i]["d_m"] for i in iy])

    # Fig R1: response functions by component (reference design)
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    base = [("HP turbine", "T_HP_Rv60"), ("MSR", "T_MSR_Rv60"),
            ("MSL (main steam lines)", "T_MSL_Rv60"),
            ("LP turbine + crossaround", "T_LP_roofL"),
            ("PST (Rp60/Wp60)", "P_PST_Rp60_Wp60")]
    for lab, case in base:
        if case in resp:
            r = resp[case]
            ax.errorbar(d_y, r["R"][iy], yerr=r["R"][iy] * r["E"][iy],
                        marker="o", ms=3, capsize=2, label=lab)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("distance from the PST building face, refinery side (m)")
    ax.set_ylabel("H*(10) (uSv/h per GBq of N-16)")
    ax.set_title("Response functions (N-16 cavity Rv=60 cm, Wv=90 cm)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "R1_response_by_component.png")
    plt.close(fig)

    # Fig R2: effect of the cavity roof (HP and MSR) and of the PST roof
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
    for comp, ax in zip(("HP", "MSR"), axs):
        for rv in ("Rv00", "Rv30", "Rv60", "Rv90", "Rv00_roofH"):
            case = f"T_{comp}_{rv}"
            if case in resp:
                lab = rv.replace("_roofH", " + TB roof 30 cm")
                ax.plot(d_y, resp[case]["R"][iy], marker="o", ms=3, label=lab)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{comp} source")
        ax.set_xlabel("distance (m)")
        ax.legend(fontsize=7)
    axs[0].set_ylabel("uSv/h per GBq")
    fig.tight_layout()
    fig.savefig(FIG / "R2_vault_ceiling_effect.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    for lab, case in PST_CFG.items():
        if case in resp:
            ax.plot(d_y, resp[case]["R"][iy], marker="o", ms=3, label=lab)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("distance (m)")
    ax.set_ylabel("uSv/h per GBq")
    ax.set_title("PST: effect of the building roof (Rp) and walls (Wp)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "R3_pst_building_effect.png")
    plt.close(fig)

    # Fig R4: model sensitivity (LP turbine and PST)
    groups = [("LP turbine (dominant term)",
               [("ref.: TB 30 cm, light roof, 0.102 g/cm3", "T_LP_roofL"),
                ("roof 30 cm concrete", "T_LP_roofH"),
                ("interior 0.30 g/cm3", "T_LP_rho030"),
                ("walls 90 cm + roof 30 cm", "T_LP_TB90_roofH")]),
              ("PST (Rp60/Wp60)",
               [("ref.: tube bundle 1.30 g/cm3", "P_PST_Rp60_Wp60"),
                ("tube bundle 0.65 g/cm3", "P_PST_rho065")])]
    if sum(c in resp for _, g in groups for _, c in g) > 2:
        fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.8), sharey=True)
        for ax, (title, members) in zip(axs, groups):
            for lab, case in members:
                if case in resp:
                    r = resp[case]
                    ax.errorbar(d_y, r["R"][iy], yerr=r["R"][iy] * r["E"][iy],
                                marker="o", ms=3, capsize=2, label=lab)
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_title(title)
            ax.set_xlabel("distance (m)")
            ax.legend(fontsize=7)
        axs[0].set_ylabel("uSv/h per GBq")
        fig.tight_layout()
        fig.savefig(FIG / "R4_model_sensitivity.png")
        plt.close(fig)

    # Fig S1: inventories vs cogeneration fraction
    p = Params()
    comps = ["MSL", "HP", "MSR", "LP", "PST"]
    invs = [inventories(p, f) for f in F_COG]
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    bottom = np.zeros(len(F_COG))
    for c in comps:
        vals = np.array([iv[c] / 1e12 for iv in invs])
        ax.bar([str(f) for f in F_COG], vals, bottom=bottom, label=c)
        bottom += vals
    ax.set_xlabel("fraction of main steam sent to the PST")
    ax.set_ylabel("N-16 activity (TBq)")
    ax.set_title("N-16 inventory above operating floor (NWC, c0 = 0.9 MBq/g)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "S1_inventory_vs_cogeneration.png")
    plt.close(fig)

    # Fig D1: annual dose vs distance for each f_cog (reference design)
    if all(c in resp for c in TURB_CFG["Rv60"].values()) and \
            PST_CFG["Rp60/Wp60"] in resp:
        fig, ax = plt.subplots(figsize=(6.4, 4.4))
        for f in F_COG:
            band = []
            for c0n in ("low", "central", "high"):
                pp = Params(c0_ref_MBq_g=C0_RANGE[c0n])
                rate, _, _ = total_rate("Rv60", "Rp60/Wp60", inventories(pp, f))
                band.append(rate[iy] * OCC["full"] * CF / 1000.0)
            ln, = ax.plot(d_y, band[1], marker="o", ms=3,
                          label=f"f_cog = {f:.1f}")
            ax.fill_between(d_y, band[0], band[2], alpha=0.15,
                            color=ln.get_color())
        for lim in CRITERIA:
            ax.axhline(lim, ls="--", lw=0.8, color="k")
            ax.text(d_y[-1], lim * 1.08, f"{lim} mSv/a", ha="right", fontsize=7)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("distance from the PST building face (m)")
        ax.set_ylabel("annual dose H*(10) (mSv/a), full occupancy")
        ax.set_title("N-16 cavity Rv60/Wv90, PST Rp60/Wp60, NWC (band: c0)")
        ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(FIG / "D1_annual_dose_vs_distance.png")
        plt.close(fig)

    # Fig D2: minimum distance vs cogeneration fraction, by PST building
    if all(c in resp for c in TURB_CFG["Rv60"].values()):
        fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.8), sharey=True)
        for ax, lim in zip(axs, (0.3, 0.1)):
            for pc in ("Rp30/Wp60", "Rp60/Wp60", "Rp90/Wp60", "Rp90/Wp120",
                       "Rp120/Wp120"):
                if PST_CFG[pc] not in resp:
                    continue
                ys = []
                for f in F_COG:
                    rate, _, _ = total_rate("Rv60", pc,
                                            inventories(Params(), f))
                    ann = rate[iy] * OCC["full"] * CF / 1000.0
                    v, _ = dmin_along(d_y, ann, lim)
                    ys.append(v if np.isfinite(v) else np.nan)
                ax.plot(F_COG, ys, marker="s", label=pc)
            ax.set_title(f"criterion {lim} mSv/a (full occupancy, NWC)")
            ax.set_xlabel("cogeneration fraction")
            ax.legend(fontsize=7)
        axs[0].set_ylabel("minimum distance (m)")
        fig.tight_layout()
        fig.savefig(FIG / "D2_dmin_vs_cogeneration.png")
        plt.close(fig)

    # Fig SP: spectra on the +y line (PST and HP, reference design)
    for case in ("P_PST_Rp60_Wp60", "T_HP_Rv60", "T_HP_Rv00"):
        if case not in spectra:
            continue
        eb, v, e = spectra[case]
        if v.shape[1] < 2:
            continue
        edges = np.concatenate([[0.0], eb])
        widths = np.diff(edges)
        fig, ax = plt.subplots(figsize=(6, 3.8))
        for j, sr in enumerate(meta["spectra_receptors"]):
            flux = v[j, :len(widths)] / widths
            norm = flux / max(v[j, -1], 1e-300)
            ax.step(edges[1:], norm, where="pre", label=f"{sr['d_m']:,} m")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("energy (MeV)")
        ax.set_ylabel("fluence per MeV / total fluence")
        ax.set_title(f"Spectrum at the receptors (+y): {case}")
        ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(FIG / f"SP_{case}.png")
        plt.close(fig)

    # Fig V1: open-field verification
    v1 = v1_table(resp)
    if v1:
        ds = v1["d"]
        fig, axs = plt.subplots(1, 2, figsize=(9.4, 3.7))
        axs[0].plot(ds, v1["phi_ratio"], "o-", label="fluence")
        axs[0].plot(ds, v1["h_ratio"], "s-", label="H*(10) dose")
        axs[0].axhline(1, color="k", lw=0.8)
        axs[0].set_xscale("log")
        axs[0].set_xlabel("horizontal distance (m)")
        axs[0].set_ylabel("MCNP uncollided / analytical")
        axs[0].set_title("Verification: uncollided component")
        axs[0].legend(fontsize=7, title="ratio of", title_fontsize=7)
        axs[0].text(0.02, 0.97, "MCNP 'uncollided' includes low-energy\n"
                    "secondary photons (bremsstrahlung, annihilation):\n"
                    "they add to the fluence, hardly to the dose",
                    transform=axs[0].transAxes, va="top", fontsize=6.5)
        axs[1].plot(v1["muR"], v1["phi_buildup"], "o-", label="fluence")
        axs[1].plot(v1["muR"], v1["h_buildup"], "s-", label="H*(10) dose")
        axs[1].set_xlabel("optical path mu*R (mfp)")
        axs[1].set_ylabel("total / uncollided (buildup)")
        axs[1].set_title("Buildup in air + ground reflection")
        axs[1].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(FIG / "V1_verification.png")
        plt.close(fig)


H_6129 = 17.87   # H*(10)/Phi (pSv cm2) at 6.129 MeV, ICRP-74 (log-log 6-8 MeV)
MU_AIR_6129 = 0.02499 * 0.001205   # 1/cm, dry air (NIST XCOM, interp.)


def v1_table(resp):
    """Compares case V1 with the analytical uncollided solution."""
    if "V1_open_point" not in resp:
        return None
    r = resp["V1_open_point"]
    d = np.array([25, 50, 100, 200, 300, 500, 700, 1000, 1500.0])
    R = np.sqrt((d * 100.0) ** 2 + 1400.0 ** 2)
    ana = np.exp(-MU_AIR_6129 * R) / (4 * math.pi * R ** 2)
    n = min(len(d), len(r["phiu"]))
    d, R, ana = d[:n], R[:n], ana[:n]
    return dict(d=d, muR=MU_AIR_6129 * R,
                phi_ratio=r["phiu"][:n] / ana,
                h_ratio=r["hu"][:n] / (H_6129 * ana),
                h_ratio_err=r["ehu"][:n],
                phi_buildup=r["phi"][:n] / r["phiu"][:n],
                h_buildup=r["h"][:n] / r["hu"][:n])


def thousands(v):
    """Integer, or text such as '>1500', with comma thousands separators
    (human-readable summary); any other value is returned as text."""
    s = str(v)
    head = s.rstrip("0123456789")
    if head not in ("", "<", ">") or len(head) == len(s):
        return s
    return head + "{:,}".format(int(s[len(head):]))


def write_summary(meta, resp, info, dmin_rows, used_pilot):
    L = ["# N-16 campaign summary (generated automatically)", ""]
    if used_pilot:
        L += ["**WARNING:** the cases below used only the PILOT run (few "
              "histories): " + ", ".join(used_pilot), ""]
    L += ["## Cases and histories", "", "| case | stage | NPS |",
          "|---|---|---|"]
    for n, v in info.items():
        L.append(f"| {n} | {v['stage']} | {thousands(v['nps'])} |")
    v1 = v1_table(resp)
    if v1:
        L += ["", "## V1 verification (6.129 MeV point source, open field)", "",
              "| d (m) | uncollided/analytical: fluence "
              "| uncollided/analytical: H*(10) dose "
              "| dose buildup (total/uncollided) |", "|---|---|---|---|"]
        for i, dd in enumerate(v1["d"]):
            L.append("| %s | %.3f | %.3f +- %.3f | %.2f |"
                     % (format(dd, ",.0f"), v1["phi_ratio"][i],
                        v1["h_ratio"][i],
                        v1["h_ratio"][i] * v1["h_ratio_err"][i],
                        v1["h_buildup"][i]))
        L += ["", "The MCNP 'uncollided' component includes low-energy "
              "secondary photons born without a collision; hence the "
              "fluence ratio exceeds 1 while the dose ratio stays close "
              "to 1."]
    L += ["", "## Response functions (uSv/h per GBq), +y line", ""]
    recs = meta["receptors"]
    iy = [i for i, r in enumerate(recs) if r["line"] == "+y"]
    hdr = "| case | " + " | ".join(f"{recs[i]['d_m']:,} m" for i in iy) + " |"
    L += [hdr, "|---" * (len(iy) + 1) + "|"]
    for n, r in resp.items():
        if n.startswith("V1"):
            continue
        cells = " | ".join("%.2e (%.0f%%)" % (r["R"][i], 100 * r["E"][i])
                           for i in iy)
        L.append(f"| {n} | {cells} |")
    L += ["", "## Minimum distance (m), +y line, NWC, central c0, "
          "full occupancy", "",
          "| turbine | PST | f_cog | 1 mSv/a | 0.3 mSv/a | 0.1 mSv/a | "
          "0.01 mSv/a |", "|---|---|---|---|---|---|---|"]
    tab = {}
    for row in dmin_rows:
        tcfg, pcfg, chem, c0n, f, occ, ln, lim, txt, v = row
        if chem == "NWC" and c0n == "central" and occ == "full" \
                and ln == "+y":
            tab.setdefault((tcfg, pcfg, f), {})[lim] = thousands(txt)
    for (tcfg, pcfg, f), dd in tab.items():
        # at f = 0 the PST holds no N-16: only the row of the reference PST
        if pcfg != "Rp60/Wp60" and (f == 0 or tcfg != "Rv60"):
            continue
        L.append(f"| {tcfg} | {pcfg} | {f} | " +
                 " | ".join(dd.get(l, "-") for l in CRITERIA) + " |")
    if any(k[0] == "Rv60+TB90+TBroof30" for k in tab):
        L += ["", "Note: in `Rv60+TB90+TBroof30` only the LP turbine was "
              "recomputed with the heavier TB (walls 90 cm + roof 30 cm); "
              "HP, MSR and MSL use the reference TB (conservative)."]
    labels = [r["label"] for r in recs]
    rows = []
    for var, ref, desc in SENS:
        if var not in resp or ref not in resp:
            continue
        cells = []
        for lab in SENS_AT:
            i = labels.index(lab)
            a, b = resp[var], resp[ref]
            ratio = a["R"][i] / b["R"][i] if b["R"][i] > 0 else float("nan")
            err = ratio * math.hypot(a["E"][i], b["E"][i])
            cells.append("%.2f +- %.2f" % (ratio, err))
        flag = " (pilot)" if info[var]["stage"] == "pilot" or \
            info[ref]["stage"] == "pilot" else ""
        rows.append(f"| {desc}{flag} | " + " | ".join(cells) + " |")
    if rows:
        L += ["", "## Sensitivity: ratio variant / reference (+y line)",
              "", "| variant | " + " | ".join(
                  thousands(lab.replace("Y+0", "").replace("Y+", "")) + " m"
                  for lab in SENS_AT) + " |",
              "|---" * (len(SENS_AT) + 1) + "|"] + rows
    (RES / "summary.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
