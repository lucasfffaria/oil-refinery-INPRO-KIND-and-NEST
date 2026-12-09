#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
m4b_steam_cost_nest.py -- levelized cost of the process steam delivered to the refinery, with NEST 5.2
(INPRO/IAEA). All costs in 2026 US$, real discount rate of 8 % per year.

NEST computes the levelized unit electricity cost (LUEC) of a plant. Here it is used in three roles:
  1. LUEC of each SMR (BWRX-300, NuScale US460, Xe-100) -> NEST case "REDUC_SMR_LUEC";
  2. levelized cost of the heat of a gas-fired boiler (NEST plant type FPP in thermal mode: the "power" is
     the thermal power of the boiler and the efficiency is that of the boiler; the result is in US$ per MWh of heat);
  3. levelized cost of the equipment that makes the clean steam (PST, IHX or back-pressure turbine): type FPP
     without fuel and with efficiency 1. Items 2 and 3 form the NEST case "REDUC_heat_cost".
The cost of the SMR steam comes from the power-credit method: the electricity that the plant no longer
generates per tonne of steam, times the LUEC (Bafana et al., 2026). The equipment and the 2.4 km steam
line (M4) are added to it. The additional shielding of NES-2 is accounted for in M5.

Steps:
  a) builds the two NEST cases in nest_cases/ (the same files that the "Define Case" page saves);
  b) runs NEST's own engine (NestCalculation.class.php, unmodified) through nest_cli.php;
  c) runs the uncertainty analysis with the same function as NEST's Analysis page (getLUECAnalysis, 500 samples);
  d) computes the steam cost and the break-even gas and CO2 prices, and writes results/.

Usage:  python m4b_steam_cost_nest.py      (on Windows: RUN_NEST.bat, which uses the PHP bundled with NEST)
Requires: Python with numpy and iapws; PHP 7.4 or newer.
Optional environment variables: NEST_PROJECT (NEST project folder) and PHP (PHP executable).
Without NEST_PROJECT, NEST is searched for in ../../Ferramentas_IAEA/NEST and in ../NEST. NEST is IAEA software
and is not redistributed with this material.
"""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

try:
    from iapws import IAPWS97
except ImportError:
    sys.exit("Package iapws is missing:  python -m pip install iapws")

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
CASES = ROOT / "nest_cases"
CASE_SMR = "REDUC_SMR_LUEC"
CASE_HEAT = "REDUC_heat_cost"


def find_nest_project():
    env = os.environ.get("NEST_PROJECT")
    cands = [Path(env)] if env else []
    cands += [ROOT.parents[1] / "Ferramentas_IAEA" / "NEST" / "app-5.2.0" / "resources" / "app" / "project",
              ROOT.parent / "NEST" / "app-5.2.0" / "resources" / "app" / "project"]
    for c in cands:
        if (c / "Api" / "Classes" / "NestCalculation.class.php").exists():
            return c
    sys.exit("NEST project folder not found (set NEST_PROJECT).")


def find_php(project):
    env = os.environ.get("PHP")
    if env:
        return env
    bundled = project.parent / "php" / "win32" / "php-7.4.7" / "php.exe"
    if bundled.exists():
        return str(bundled)
    exe = shutil.which("php")
    if exe:
        return exe
    sys.exit("PHP not found (set the PHP variable or run RUN_NEST.bat).")


# ======================================================================== monetary basis
# US consumer price index (CPI-U, BLS, 1982-84 = 100): annual averages of 2021, 2022 and 2024 and the
# January-September 2026 average (latest data published: 14 Oct 2026).
CPI_U = {2021: 270.970, 2022: 292.655, 2024: 313.689, 2026: 332.243}
ESC21 = CPI_U[2026] / CPI_U[2021]
ESC22 = CPI_U[2026] / CPI_U[2022]
ESC24 = CPI_U[2026] / CPI_U[2024]
EUR_USD_2024 = 1.082           # 2024 average (ECB)

# ======================================================================== input data
MMBTU_GJ = 1.055056            # GJ per MMBtu
LB_U3O8_KGU = 0.453592 * 0.848  # kg of U in 1 lb of U3O8
H_FW = 440.0                   # kJ/kg, condensate returned by the refinery (105 °C), as in M4/M5
EF_GAS = 0.0561                # t CO2/GJ of natural gas (IPCC 2006), as in M5

# SMR costs: INL meta-analysis (Abou-Jaoude et al., 2024, Table A-1, 300 MWe SMR, 2022 US$):
# advanced, moderate (reference) and conservative cases. The OCC already includes contingency, owner's
# costs and decommissioning, so CC, CO and OD are set to zero.
INL = {"advanced": dict(OCC=5500.0, OMF=118.0, OMV=2.2, CT=43.0),
       "moderate": dict(OCC=8000.0, OMF=136.0, OMV=2.6, CT=55.0),
       "conservative": dict(OCC=10000.0, OMF=216.0, OMV=2.8, CT=71.0)}


def inl(case):
    c = INL[case]
    return dict(OCC=c["OCC"] * ESC22, OMF=c["OMF"] * ESC22, OMV=c["OMV"] * ESC22, CT=c["CT"] / 12.0)


SMR_COMMON = dict(r=0.08,          # real discount rate (EPE, PDE 2034 cost parameters: 8 % per year)
                  Lf=0.93, LT=60,  # capacity factor (INL) and lifetime (NREL ATB 2024)
                  CC=0.0, CO=0.0, OD=0.0, rd=0.08, bf=0.0, rbf=0.08, tax=0.0, PUES=0.0)

# Fuel cycle at the spot prices of 30 June 2026 (TradeTech/UxC average): U3O8 US$85.00/lb and conversion
# US$64.50/kgU (Cameco, Q2 2026 report, table "Industry prices at quarter end"); SWU US$200 (Urenco,
# H1 2026 results, 13 Aug 2026). The long-term prices (U3O8 US$95.50/lb; conversion US$55.50/kgU) lie
# within the ±30 % range. LWR fabrication: US$300/kg (WNA, Sep 2021 prices), escalated to 2026. Lead
# times t1-t4: values of the NEST demonstration case.
U3O8_USD_LB, CONV_USD_KGU, SWU_USD = 85.00, 64.50, 200.0
FUEL_PRICES = dict(SC1=round(U3O8_USD_LB / LB_U3O8_KGU, 1), SC2=CONV_USD_KGU, SC3=SWU_USD)
FUEL_RANGE = 0.30              # ±30 % on the three prices in the uncertainty analysis
LEAD = dict(t1=1.5, t2=1.0, t3=0.75, t4=0.5)
SC4_LWR = round(300.0 * ESC21, 0)


def backend(q_mwd_kg, eta):
    """Back-end cost of the fuel cycle (US$/kgHM) equivalent to 1 mill/kWh (fee of the US Nuclear Waste
    Policy Act); in NEST, LUFC_SF = SF / (24 Q eta)."""
    return round(24.0 * q_mwd_kg * eta, 1)


# Both LWRs get the same fuel cycle (BWRX-300: mean enrichment of 3.81 %, Sun and Kurosaki, 2025;
# burnup of 45 MWd/kg, WNA); NEST type "PWR" = once-through UOX cycle in an LWR.
PLANTS = {
    "BWRX300": dict(type="PWR", NEP=300000.0, eta=300.0 / 870.0, Q=45.0,
                    fuel=dict(Ep1=0.025, Ep2=0.035, Ere=0.0381, ET=0.0025, delta=34.0, SC4=SC4_LWR)),
    "NuScale": dict(type="PWR", NEP=462000.0, eta=77.0 / 250.0, Q=45.0,
                    fuel=dict(Ep1=0.025, Ep2=0.035, Ere=0.0381, ET=0.0025, delta=34.0, SC4=SC4_LWR)),
    "Xe100": dict(type="HTR", NEP=320000.0, eta=80.0 / 200.0, Q=163.0,
                  fuel=dict(Ep1=0.155, Ep2=0.155, Ere=0.155, ET=0.0025, delta=106.0, SC4=None)),
}
LABEL = {"BWRX300": "BWRX-300 (PST)", "NuScale": "NuScale US460 (IHX)", "Xe100": "Xe-100 (back-pressure turbine)"}
# Xe-100 fuel (TRISO, HALEU at 15.5 %; burnup of 163 MWd/kg, Bachmann et al., 2021): cost of
# 12 US$/MWh thermal (range 10-16; Novotný et al., 2025) = 30 US$/MWh electric at 40 % (range 25-40).
# The fabrication cost SC4 is calibrated to this and absorbs the TRISO fabrication and the HALEU premium.
# The vendor value used by Vanatta et al. (2023), 13 US$/MWh(e) at 2020 prices, is below the cost of
# the enriched uranium alone at 2026 prices (see the summary).
XE_FUEL_REF, XE_FUEL_RANGE, XE_FUEL_VENDOR = 30.0, (25.0, 40.0), 13.0

# Gas-fired boiler and steam equipment (Saleh and Skoda, 2026: 50 €/kWt, 1.9 €/kWt/year, 1 €/MWh; high
# range of Hallermeyer et al., 2026: 400 €/kW, 4 €/kW/year, 3 €/MWh; 2024 €). Efficiency 0.90 (M4).
EUR = EUR_USD_2024 * ESC24
BOILER = dict(OCC=50 * EUR, OMF=1.9 * EUR, OMV=1.0 * EUR, LT=30, CT=1.0)
BOILER_HIGH = dict(OCC=400 * EUR, OMF=4.0 * EUR, OMV=3.0 * EUR, LT=30, CT=1.0)
ETA_BOILER = 0.90
GAS_PRICES = (5.0, 12.0, 20.0)          # US$/MMBtu (M4)
CO2_PRICES = (0.0, 50.0, 100.0)         # US$/t CO2 (the Brazilian market, SBCE, will only have a price after 2030)
GAS_REF, CO2_REF = 12.0, 0.0

# Steam split by header (Barrancabermeja) and headers served (M5)
SPLIT = {"150 psi": 0.51, "400 psi": 0.33, "600 psi": 0.16}
HEADER_STATE = {"150 psi": (1.1, None), "400 psi": (2.9, None), "600 psi": (4.0, 350.0)}
SERVED = {"BWRX300": ["150 psi", "400 psi"], "NuScale": ["150 psi"],
          "Xe100": ["150 psi", "400 psi", "600 psi"]}
# Steam line of 2.4 km at 100 kg/s, gas at US$12 (M4), in US$ per tonne of SMR steam
LINE_USD_T = {"BWRX300": 0.37, "NuScale": 0.44, "Xe100": 0.50, "NuScale_comp": 0.48}
LINE_TRI = (2000.0 / 3500.0, 1.0, 5000.0 / 3500.0)   # line cost from US$2,000 to 5,000/m (M4)
ELOST_RANGE = 0.10                     # ±10 % on the electricity forgone (thermodynamic approximation)
N_SAMPLES = 500                        # limit of NEST's Analysis page
SEED = 20261102


# ======================================================================== thermodynamics
def steam_states():
    """Delivered heat and electricity forgone (kJ per kg of steam) of each source."""
    out = {}
    # BWRX-300: the PST makes saturated steam at 4.69 MPa with the main steam (M4); this heat would
    # otherwise generate electricity at the net efficiency of the plant.
    h = IAPWS97(P=4.69, x=1).h
    q = h - H_FW
    out["BWRX300"] = dict(state="4.69 MPa, saturated", h=h, q=q, e_lost=q * PLANTS["BWRX300"]["eta"])
    # NuScale: the IHX makes steam at 2.30 MPa and 274 °C (WP-177424; M4)
    h = IAPWS97(P=2.30, T=274.0 + 273.15).h
    q = h - H_FW
    out["NuScale"] = dict(state="2.30 MPa, 274 °C", h=h, q=q, e_lost=q * PLANTS["NuScale"]["eta"])
    # Xe-100: steam at 16.5 MPa and 565 °C passes through a back-pressure turbine (eta 0.85) down to 5.0 MPa;
    # the turbine returns part of the electricity (generator 0.98).
    m = IAPWS97(P=16.5, T=565.0 + 273.15)
    hs = IAPWS97(P=5.0, s=m.s).h
    h = m.h - 0.85 * (m.h - hs)
    w_bp = 0.98 * (m.h - h)
    q_reac = m.h - H_FW
    out["Xe100"] = dict(state="5.0 MPa, %.0f °C" % (IAPWS97(P=5.0, h=h).T - 273.15), h=h, q=h - H_FW,
                        e_lost=q_reac * PLANTS["Xe100"]["eta"] - w_bp, w_bp=w_bp, q_reactor=q_reac)
    # M5 variant: NuScale with a compressor and an electric heater up to 6.9 MPa and 500 °C ("point 3" of
    # WP-177424, in which they supply 13.9 % of the enthalpy); the electricity consumed adds to the forgone one.
    h1 = out["NuScale"]["h"]
    h2 = IAPWS97(P=6.9, T=500.0 + 273.15).h
    out["NuScale_comp"] = dict(state="6.9 MPa, 500 °C", h=h2, q=h2 - H_FW, w_comp=h2 - h1,
                               e_lost=(h1 - H_FW) * PLANTS["NuScale"]["eta"] + (h2 - h1))
    return out


def header_heat():
    """Heat (kJ/kg) to make the steam of each header from the condensate."""
    out = {}
    for k, (p, t) in HEADER_STATE.items():
        h = IAPWS97(P=p, x=1).h if t is None else IAPWS97(P=p, T=t + 273.15).h
        out[k] = h - H_FW
    return out


# ======================================================================== NEST cases
def plant_id(i, name):
    return "Reactor_0" if i == 0 else "Reactor_" + hashlib.md5(name.encode()).hexdigest()[:5]


def build_case(project, rows, casename, description=""):
    """Builds the case as NEST's "Define Case" page does (NestCase::createCaseStudy) and writes the values."""
    cfg = json.loads((project / "App" / "ConfigFiles" / "basic.json").read_text(encoding="utf-8"))
    settings = json.loads((project / "App" / "ConfigFiles" / "inputSettings.json").read_text(encoding="utf-8"))
    reactors = [dict(id=plant_id(i, name), name=name, type=row["type"])
                for i, (name, row) in enumerate(rows.items())]
    gen = {"general": {"casename": casename, "description": description, "Version": "5.0",
                       "reactors": reactors},
           "configCalc": {"cis_a": True, "cis_hy": False, "cis_q": False, "cis_m": False, "cis_d": False,
                          "cis_i": False, "bf_s": True, "bf_d": False, "dc_s": True, "dc_d": False}}
    basic = []
    for i, item in enumerate(cfg):
        row = dict(item)
        for r in reactors:
            row[r["name"]] = settings[i][r["type"]]
            val = rows[r["name"]]["vals"].get(item["var"])
            if val is not None:
                row[r["name"]] = str(round(float(val), 6))
        basic.append(row)
    nci, nbf = [], []
    for r in reactors:
        nci += [{"1": -1, "2": -2, "item": "Period" + r["name"], "id": r["id"]},
                {"1": 0, "2": 0, "item": r["name"], "id": r["id"]}]
        nbf += [{"0": 30, "1": 35, "item": "Period" + r["name"], "id": r["id"]},
                {"0": 0, "1": 0, "item": r["name"], "id": r["id"]}]
    d = CASES / casename
    d.mkdir(parents=True, exist_ok=True)
    for fn, obj in (("genData.json", gen), ("basic.json", basic), ("nci.json", nci), ("nbf.json", nbf)):
        (d / fn).write_text(json.dumps(obj, indent=4, ensure_ascii=False), encoding="utf-8")
    return d


def run_nest(php, project, casename, action, payload=None):
    cmd = [php, str(ROOT / "nest_cli.php"), str(project), str(CASES), casename, action]
    tmp = None
    if payload is not None:
        tmp = RES / ("_nest_%s.json" % action)
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        cmd.append(str(tmp))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if tmp is not None:
        tmp.unlink()
    if proc.returncode != 0 or not proc.stdout.strip():
        sys.exit("NEST failed (%s, %s):\n%s" % (casename, action, proc.stderr or proc.stdout))
    return json.loads(proc.stdout)


def smr_vals(name, xe_sc4, cost="moderate", **over):
    p = PLANTS[name]
    vals = dict(SMR_COMMON)
    vals.update(inl(cost))
    vals.update(NEP=p["NEP"], eta=p["eta"], Q=p["Q"], SF=backend(p["Q"], p["eta"]))
    vals.update(FUEL_PRICES)
    vals.update(LEAD)
    vals.update(l1=0.0, l2=0.0, l3=0.0, l4=0.0)
    f = dict(p["fuel"])
    if f["SC4"] is None:
        f["SC4"] = xe_sc4
    vals.update(f)
    vals.update(over)
    return vals


def boiler_vals(gas_usd_mmbtu, co2_usd_t, b=BOILER, eta=ETA_BOILER):
    fs = gas_usd_mmbtu / MMBTU_GJ + co2_usd_t * EF_GAS
    return dict(r=0.08, NEP=100000.0, CT=b["CT"], LT=b["LT"], Lf=0.93, eta=eta, OCC=b["OCC"], CC=0.0,
                CO=0.0, OD=0.0, rd=0.08, bf=0.0, rbf=0.08, OMF=b["OMF"], OMV=b["OMV"], tax=0.0, PUES=0.0,
                FP=fs, rfe=0.0)


def analysis(php, project, rows):
    """Runs arbitrary rows with the function of NEST's Analysis page: {name: (type, values)}."""
    rdet, avars, nci, nbf = {}, {}, {}, {}
    for sname, (typ, v) in rows.items():
        rdet[sname] = typ
        for k, val in v.items():
            avars.setdefault(k, {})[sname] = float(val)
        nci["Period" + sname] = {"1": -1, "2": -2}
        nci[sname] = {"1": 0, "2": 0}
        nbf["Period" + sname] = {"0": 30, "1": 35}
        nbf[sname] = {"0": 0, "1": 0}
    res = run_nest(php, project, CASE_SMR, "analysis", dict(rDetails=rdet, aVars=avars, nciVars=nci, nbfVars=nbf))
    return {k: res[k]["LUEC"] for k in rows}


# ======================================================================== calculation
def main():
    RES.mkdir(exist_ok=True)
    project = find_nest_project()
    php = find_php(project)
    st = steam_states()
    hh = header_heat()
    dh_mix = sum(SPLIT[k] * hh[k] for k in SPLIT)                       # kJ/kg, whole demand

    # --- calibration of the TRISO fabrication cost (SC4) to the reference fuel cost of the Xe-100
    def xe_lufc(sc4):
        build_case(project, {"Xe100": dict(type="HTR", vals=smr_vals("Xe100", sc4))}, "_calib")
        return run_nest(php, project, "_calib", "luec")["Xe100"]["LUFC"]
    f0, f1 = xe_lufc(0.0), xe_lufc(10000.0)
    slope = (f1 - f0) / 10000.0
    sc4_ref = (XE_FUEL_REF - f0) / slope
    sc4_lo, sc4_hi = [(v - f0) / slope for v in XE_FUEL_RANGE]
    shutil.rmtree(CASES / "_calib", ignore_errors=True)
    # cost of the enriched uranium alone + back end (no fabrication) of the Xe-100, at 2026 prices
    xe_front = f0

    # --- NEST case 1: LUEC of the SMRs in the three INL cost cases
    smr_rows = {}
    for name, p in PLANTS.items():
        smr_rows[name] = dict(type=p["type"], vals=smr_vals(name, sc4_ref))
        for cost, tag in (("advanced", "INLadvanced"), ("conservative", "INLconservative")):
            smr_rows["%s_%s" % (name, tag)] = dict(type=p["type"], vals=smr_vals(name, sc4_ref, cost))
    build_case(project, smr_rows, CASE_SMR,
               "LUEC of the SMR candidates for cogeneration at REDUC (2026 US$, 8 % real discount rate). INL "
               "(2024) costs in the moderate (reference), advanced and conservative cases. Generated by m4b_steam_cost_nest.py.")
    warn_smr = run_nest(php, project, CASE_SMR, "warnings")
    luec = run_nest(php, project, CASE_SMR, "luec")
    sd = run_nest(php, project, CASE_SMR, "sd")

    # --- NEST case 2: heat of gas-fired boilers and steam equipment (FPP in thermal mode)
    heat_rows = {}
    for g in GAS_PRICES:
        for c in CO2_PRICES:
            heat_rows["Gas%g_CO2_%g" % (g, c)] = dict(type="FPP", vals=boiler_vals(g, c))
    heat_rows["Gas12_expensive_boiler"] = dict(type="FPP", vals=boiler_vals(12.0, 0.0, b=BOILER_HIGH))
    heat_rows["Steam_equip"] = dict(type="FPP", vals=boiler_vals(0.0, 0.0, eta=1.0))
    heat_rows["Steam_equip_expensive"] = dict(type="FPP", vals=boiler_vals(0.0, 0.0, b=BOILER_HIGH, eta=1.0))
    build_case(project, heat_rows, CASE_HEAT,
               "Levelized cost of heat (US$/MWh(th), 2026 US$, 8 % real discount rate): gas-fired boilers "
               "(FPP type with thermal power and thermal efficiency) and the equipment that makes the clean steam "
               "of the SMRs (FPP without fuel, efficiency 1). Generated by m4b_steam_cost_nest.py.")
    warn_heat = run_nest(php, project, CASE_HEAT, "warnings")
    heat = run_nest(php, project, CASE_HEAT, "luec")
    H = {k: heat[k]["LUEC"] for k in heat_rows}                          # US$/MWh of heat

    # cost of the gas heat as a function of the gas and CO2 prices (linear, checked against NEST)
    a5, a12 = H["Gas5_CO2_0"], H["Gas12_CO2_0"]
    gslope = (a12 - a5) / 7.0                                          # US$/MWh(t) per US$/MMBtu
    gbase = a5 - 5.0 * gslope
    cslope = 3.6 * EF_GAS / ETA_BOILER                                  # US$/MWh(t) per US$/t CO2
    gas_heat = lambda g, c=0.0: gbase + gslope * g + cslope * c
    lin_err = max(abs(gas_heat(g, c) - H["Gas%g_CO2_%g" % (g, c)]) for g in GAS_PRICES for c in CO2_PRICES)
    assert lin_err < 1e-6, lin_err

    eq_mwh, eq_hi_mwh = H["Steam_equip"], H["Steam_equip_expensive"]
    boiler_delta = H["Gas12_expensive_boiler"] - H["Gas12_CO2_0"]       # US$/MWh(t), capital and O&M

    def steam_cost(name, L, e_scale=1.0, eq=None, line_scale=1.0):
        """US$ per tonne of SMR steam: generation (LUEC x electricity forgone) + equipment + line."""
        s = st[name]
        gen = L * s["e_lost"] / 3600.0 * e_scale
        equip = (eq_mwh if eq is None else eq) * s["q"] / 3600.0
        line = LINE_USD_T[name] * line_scale
        return gen, equip, line, gen + equip + line

    def per_gj(name, usd_t):
        return usd_t / (st[name]["q"] / 1000.0)

    def breakeven_gas(name, usd_t, c=0.0, boiler_extra=0.0):
        return (usd_t * 3600.0 / st[name]["q"] - gbase - cslope * c - boiler_extra) / gslope

    def breakeven_co2(name, usd_t, g=GAS_REF):
        return (usd_t * 3600.0 / st[name]["q"] - gbase - gslope * g) / cslope

    # --- deterministic sensitivities (separate rows in NEST's Analysis function)
    sens_rows = {}
    for name, p in PLANTS.items():
        for tag, over in (("r5", dict(r=0.05)), ("r10", dict(r=0.10)), ("LT30", dict(LT=30)),
                          ("Lf85", dict(Lf=0.85)), ("OCC5k", dict(OCC=5000.0)), ("OCC20k", dict(OCC=20000.0))):
            sens_rows["%s_%s" % (name, tag)] = (p["type"], smr_vals(name, sc4_ref, **over))
    sens = analysis(php, project, sens_rows)

    # --- uncertainty (function of NEST's Analysis page; 500 samples per SMR)
    rng = np.random.default_rng(SEED)
    samples = {}
    for name, p in PLANTS.items():
        rows, draws = {}, []
        lo, mo, hi = inl("advanced"), inl("moderate"), inl("conservative")
        for i in range(N_SAMPLES):
            v = smr_vals(name, sc4_ref)
            for k in ("OCC", "OMF", "OMV", "CT"):
                v[k] = float(rng.triangular(lo[k], mo[k], hi[k]))
            for k in ("SC1", "SC2", "SC3"):
                v[k] = float(FUEL_PRICES[k] * rng.uniform(1 - FUEL_RANGE, 1 + FUEL_RANGE))
            if name == "Xe100":
                v["SC4"] = float(rng.triangular(sc4_lo, sc4_ref, sc4_hi))
            rows["%s_s%03d" % (name, i)] = (p["type"], v)
            draws.append(v)
        res = analysis(php, project, rows)
        lu = np.array([res["%s_s%03d" % (name, i)] for i in range(N_SAMPLES)])
        e_s = rng.uniform(1 - ELOST_RANGE, 1 + ELOST_RANGE, N_SAMPLES)
        # the cost of the equipment that makes the steam (PST, IHX or turbine) and that of the gas-fired boiler
        # vary together between the low and high values (u = 0 to 1): both are steam-generating equipment
        u_s = rng.uniform(0.0, 1.0, N_SAMPLES)
        eq_s = eq_mwh + u_s * (eq_hi_mwh - eq_mwh)
        line_s = rng.triangular(*LINE_TRI, N_SAMPLES)
        tot_s = np.array([steam_cost(name, L, e, q, ls)[3] for L, e, q, ls in zip(lu, e_s, eq_s, line_s)])
        samples[name] = dict(draws=draws, luec=lu, total=tot_s, boiler_extra=u_s * boiler_delta)

    pct = lambda x: [float(np.percentile(x, 5)), float(np.percentile(x, 50)), float(np.percentile(x, 95))]
    smr = {}
    for name in PLANTS:
        L = luec[name]
        gen, equip, line, tot = steam_cost(name, L["LUEC"])
        q_gj = st[name]["q"] / 1000.0
        ts = samples[name]["total"]
        # LUEC is linear in the OCC: OCC at which the SMR steam equals the gas steam (US$12 and US$20, no CO2)
        l5, l20 = sens["%s_OCC5k" % name], sens["%s_OCC20k" % name]
        k_occ = (l20 - l5) / 15000.0
        l0 = l5 - 5000.0 * k_occ

        def occ_match(g, c=0.0):
            target_t = gas_heat(g, c) * st[name]["q"] / 3600.0
            need_luec = (target_t - equip - line) / (st[name]["e_lost"] / 3600.0)
            return (need_luec - l0) / k_occ
        sens_t = {}
        for tag in ("r5", "r10", "LT30", "Lf85"):
            sens_t[tag] = steam_cost(name, sens["%s_%s" % (name, tag)])[3]
        for tag in ("INLadvanced", "INLconservative"):
            sens_t[tag] = steam_cost(name, luec["%s_%s" % (name, tag)]["LUEC"])[3]
        smr[name] = dict(
            label=LABEL[name], steam=st[name]["state"], q_gj_t=q_gj, served=SERVED[name],
            LUEC=L["LUEC"], LUAC=L["LUAC"], LUOM=L["LUOM"], LUFC=L["LUFC"],
            LUEC_p5_p50_p95=pct(samples[name]["luec"]),
            LUEC_INLadvanced=luec[name + "_INLadvanced"]["LUEC"],
            LUEC_INLconservative=luec[name + "_INLconservative"]["LUEC"],
            e_lost_mwh_t=st[name]["e_lost"] / 3600.0, e_lost_per_heat=st[name]["e_lost"] / st[name]["q"],
            gen_usd_t=gen, equip_usd_t=equip, line_usd_t=line, total_usd_t=tot,
            gen_capital_usd_t=gen * L["LUAC"] / L["LUEC"], gen_om_usd_t=gen * L["LUOM"] / L["LUEC"],
            gen_fuel_usd_t=gen * L["LUFC"] / L["LUEC"],
            total_p5_p50_p95=pct(ts), usd_gj=per_gj(name, tot), usd_gj_p5_p50_p95=pct(ts / q_gj),
            breakeven_gas=breakeven_gas(name, tot),
            breakeven_gas_p5_p50_p95=pct(breakeven_gas(name, ts, boiler_extra=samples[name]["boiler_extra"])),
            breakeven_co2_at_gas12=breakeven_co2(name, tot),
            p_cheaper_than_gas={("%g" % g): float(np.mean(ts / q_gj < (gas_heat(g) + samples[name]["boiler_extra"]) / 3.6))
                                for g in GAS_PRICES},
            p_cheaper_than_gas12_co2={("%g" % c): float(np.mean(ts / q_gj < (gas_heat(12.0, c) + samples[name]["boiler_extra"]) / 3.6))
                                      for c in CO2_PRICES},
            occ_match_gas={("%g" % g): occ_match(g) for g in GAS_PRICES},
            occ_match_gas12_co2_50=occ_match(12.0, 50.0),
            sens_total_usd_t=sens_t, sens_usd_gj={k: per_gj(name, v) for k, v in sens_t.items()},
            sens_breakeven_gas={k: breakeven_gas(name, v) for k, v in sens_t.items()},
            nest_sd=sd.get(name))
    comp = steam_cost("NuScale_comp", luec["NuScale"]["LUEC"])
    nuscale_comp = dict(steam=st["NuScale_comp"]["state"], q_gj_t=st["NuScale_comp"]["q"] / 1000.0,
                        w_comp_kj_kg=st["NuScale_comp"]["w_comp"],
                        w_comp_share=st["NuScale_comp"]["w_comp"] / st["NuScale_comp"]["h"],
                        e_lost_mwh_t=st["NuScale_comp"]["e_lost"] / 3600.0, total_usd_t=comp[3],
                        usd_gj=per_gj("NuScale_comp", comp[3]),
                        breakeven_gas=breakeven_gas("NuScale_comp", comp[3]))
    gas = {}
    for g in GAS_PRICES:
        for c in CO2_PRICES:
            hcost = H["Gas%g_CO2_%g" % (g, c)]
            gas["%g_%g" % (g, c)] = dict(usd_mwh_th=hcost, usd_gj=hcost / 3.6, usd_t_mix=hcost * dh_mix / 3600.0)
    gas_hi = H["Gas12_expensive_boiler"]

    # --- KIND (C.1): cost of the delivered heat (US$/GJ) and global domain
    kind = dict(unit="US$/GJ", smr={n: smr[n]["usd_gj"] for n in PLANTS},
                gas_ref=gas["%g_%g" % (GAS_REF, CO2_REF)]["usd_gj"],
                dom_lo=gas["5_0"]["usd_gj"], dom_hi=gas["20_100"]["usd_gj"],
                gas_variants={k: v["usd_gj"] for k, v in gas.items()},
                smr_INLadvanced={n: smr[n]["sens_usd_gj"]["INLadvanced"] for n in PLANTS},
                smr_INLconservative={n: smr[n]["sens_usd_gj"]["INLconservative"] for n in PLANTS},
                nuscale_comp=nuscale_comp["usd_gj"],
                q_gj_t={n: st[n]["q"] / 1000.0 for n in PLANTS})

    summary = dict(
        dollar_basis=dict(CPI_U=CPI_U, esc_2022=ESC22, esc_2024=ESC24, esc_2021=ESC21, eur_usd_2024=EUR_USD_2024),
        inl_2026=dict((k, inl(k)) for k in INL), fuel_prices=FUEL_PRICES, sc4_lwr=SC4_LWR,
        backend_SF={n: backend(PLANTS[n]["Q"], PLANTS[n]["eta"]) for n in PLANTS},
        xe_fuel=dict(ref=XE_FUEL_REF, range=XE_FUEL_RANGE, vendor_2020=XE_FUEL_VENDOR,
                     haleu_only_lufc=xe_front, sc4_ref=sc4_ref, sc4_range=(sc4_lo, sc4_hi)),
        boiler=dict(low=BOILER, high=BOILER_HIGH, eta=ETA_BOILER),
        gas_heat_model=dict(base=gbase, per_usd_mmbtu=gslope, per_usd_tco2=cslope),
        equip_usd_mwh=(eq_mwh, eq_hi_mwh), gas12_high_boiler_usd_gj=gas_hi / 3.6,
        dh_mix=dh_mix, header_heat=hh, steam_states=st, smr=smr, nuscale_comp=nuscale_comp, gas=gas,
        kind_C1=kind,
        nest_warnings=dict(smr=warn_smr, heat=warn_heat),
        nest_luec_smr={k: luec[k] for k in smr_rows}, nest_luec_heat={k: heat[k] for k in heat_rows},
        nest_sensitivity_rows=sens)
    (RES / "m4b_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=float),
                                         encoding="utf-8")

    # --- tables
    with open(RES / "m4b_steam_cost.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["source", "steam", "delivered heat GJ/t", "LUEC US$/MWh", "LUAC", "LUOM", "LUFC",
                     "electricity forgone MWh/t", "electricity forgone US$/t", "equipment US$/t", "line US$/t",
                     "total US$/t", "P5", "P95", "US$/GJ", "break-even gas US$/MMBtu", "P5", "P95",
                     "break-even CO2 with gas at US$12 (US$/t)"])
        for n, s in smr.items():
            wr.writerow([s["label"], s["steam"], "%.4f" % s["q_gj_t"]] +
                        ["%.3f" % s[k] for k in ("LUEC", "LUAC", "LUOM", "LUFC", "e_lost_mwh_t", "gen_usd_t",
                                                 "equip_usd_t", "line_usd_t", "total_usd_t")] +
                        ["%.3f" % s["total_p5_p50_p95"][0], "%.3f" % s["total_p5_p50_p95"][2],
                         "%.3f" % s["usd_gj"], "%.3f" % s["breakeven_gas"],
                         "%.3f" % s["breakeven_gas_p5_p50_p95"][0], "%.3f" % s["breakeven_gas_p5_p50_p95"][2],
                         "%.1f" % s["breakeven_co2_at_gas12"]])
        for k, v in gas.items():
            g, c = k.split("_")
            wr.writerow(["gas-fired boiler, US$%s/MMBtu, CO2 US$%s/t" % (g, c), "headers (mean %.0f kJ/kg)" % dh_mix,
                         "%.4f" % (dh_mix / 1000.0), "%.3f (US$/MWh(th))" % v["usd_mwh_th"]] + [""] * 7 +
                         ["%.3f" % v["usd_t_mix"], "", "", "%.3f" % v["usd_gj"]])
    with open(RES / "m4b_LUEC_samples.csv", "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        keys = ["OCC", "OMF", "OMV", "CT", "SC1", "SC2", "SC3", "SC4"]
        wr.writerow(["source"] + keys + ["LUEC (NEST)", "steam US$/t"])
        for n in PLANTS:
            for v, lu, t in zip(samples[n]["draws"], samples[n]["luec"], samples[n]["total"]):
                wr.writerow([n] + ["%.5g" % v[k] for k in keys] + ["%.3f" % lu, "%.3f" % t])

    # --- readable summary
    L = ["# M4b — process steam cost with NEST 5.2 (generated by m4b_steam_cost_nest.py)", "",
         "Calculation engine: NestCalculation.class.php of NEST 5.2 (unmodified), called by nest_cli.php. "
         "NEST cases in nest_cases/%s and nest_cases/%s (they open in the NEST interface)." % (CASE_SMR, CASE_HEAT), "",
         "Basis: 2026 US$ (CPI-U: x%.4f from 2022, x%.4f from 2024), 8 %% real discount rate, capacity factor "
         "0.93, lifetime of 60 years (SMR) and 30 years (boiler)." % (ESC22, ESC24), "",
         "## LUEC of the SMRs (US$/MWh)", "",
         "| SMR | LUAC | LUOM | LUFC | LUEC | P5–P95 (500 samples) | INL advanced | INL conservative |",
         "|---|---|---|---|---|---|---|---|"]
    for n, s in smr.items():
        L.append("| %s | %.1f | %.1f | %.1f | %.1f | %.0f–%.0f | %.1f | %.1f |" % (
            s["label"], s["LUAC"], s["LUOM"], s["LUFC"], s["LUEC"], s["LUEC_p5_p50_p95"][0],
            s["LUEC_p5_p50_p95"][2], s["LUEC_INLadvanced"], s["LUEC_INLconservative"]))
    L += ["", "Xe-100 fuel: the enriched uranium alone at 15.5 %% (with the back end) costs %.1f US$/MWh(e) at "
          "2026 prices, above the vendor's %.0f US$/MWh(e) (2020 prices). TRISO fabrication calibrated "
          "to %.0f US$/MWh(e): %s US$/kgU (range %s–%s)." % (xe_front, XE_FUEL_VENDOR, XE_FUEL_REF,
                                                             format(sc4_ref, ",.0f"), format(sc4_lo, ",.0f"),
                                                             format(sc4_hi, ",.0f")), "",
          "## Cost of the delivered steam", "",
          "| Source | Steam | Delivered heat (GJ/t) | Electricity forgone (MWh/t) | Electricity forgone (US$/t) | "
          "Equipment (US$/t) | Line (US$/t) | Total (US$/t) | P5–P95 | US$/GJ | Break-even gas (US$/MMBtu) | "
          "Break-even CO2 with gas at US$12 (US$/t) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n, s in smr.items():
        L.append("| %s | %s | %.3f | %.3f | %.2f | %.2f | %.2f | %.2f | %.1f–%.1f | %.2f | %.1f (%.1f–%.1f) | %.0f |" % (
            s["label"], s["steam"], s["q_gj_t"], s["e_lost_mwh_t"], s["gen_usd_t"], s["equip_usd_t"],
            s["line_usd_t"], s["total_usd_t"], s["total_p5_p50_p95"][0], s["total_p5_p50_p95"][2], s["usd_gj"],
            s["breakeven_gas"], s["breakeven_gas_p5_p50_p95"][0], s["breakeven_gas_p5_p50_p95"][2],
            s["breakeven_co2_at_gas12"]))
    L += ["", "NuScale with compression (6.9 MPa, 500 °C; compressor and heater = %.1f %% of the enthalpy): %.3f MWh/t "
          "of electricity, %.2f US$/t, %.2f US$/GJ, break-even gas %.1f US$/MMBtu." % (
              100 * nuscale_comp["w_comp_share"], nuscale_comp["e_lost_mwh_t"], nuscale_comp["total_usd_t"],
              nuscale_comp["usd_gj"], nuscale_comp["breakeven_gas"])]
    L += ["", "Probability that the SMR heat is cheaper than the heat of the gas-fired boiler (no CO2 price):", ""]
    for n, s in smr.items():
        L.append("- %s: " % s["label"] + "; ".join("gas at US$%s: %.0f %%" % (g, 100 * p)
                                                     for g, p in s["p_cheaper_than_gas"].items()))
    L += ["", "OCC (2026 US$/kWe) at which the SMR steam breaks even with the gas-fired steam:", ""]
    for n, s in smr.items():
        L.append("- %s: " % s["label"] + "; ".join("gas at US$%s: %s" % (g, format(v, ",.0f")) for g, v in s["occ_match_gas"].items())
                 + "; gas at US$12 with CO2 at US$50: %s" % format(s["occ_match_gas12_co2_50"], ",.0f"))
    L += ["", "Sensitivities (steam cost in US$/t; break-even gas in US$/MMBtu):", "",
          "| Source | Reference | r = 5 % | r = 10 % | lifetime 30 years | Lf 0.85 | INL advanced | INL conservative |",
          "|---|---|---|---|---|---|---|---|"]
    for n, s in smr.items():
        cells = ["%.1f (%.1f)" % (s["sens_total_usd_t"][k], s["sens_breakeven_gas"][k])
                 for k in ("r5", "r10", "LT30", "Lf85", "INLadvanced", "INLconservative")]
        L.append("| %s | %.1f (%.1f) | " % (s["label"], s["total_usd_t"], s["breakeven_gas"]) + " | ".join(cells) + " |")
    L += ["", "Gas-fired boiler heat (US$/GJ; US$/t of the mean header steam, %s kJ/kg):" % format(dh_mix, ",.0f"), ""]
    for k, v in gas.items():
        g, c = k.split("_")
        L.append("- gas US$%s/MMBtu, CO2 US$%s/t: %.2f US$/GJ; %.2f US$/t" % (g, c, v["usd_gj"], v["usd_t_mix"]))
    L += ["", "High-cost boiler (gas at US$12): %.2f US$/GJ. Steam equipment: %.2f–%.2f US$/MWh(th)."
          % (gas_hi / 3.6, eq_mwh, eq_hi_mwh),
          "", "KIND C.1 (US$/GJ): " + "; ".join("%s %.3f" % (n, v) for n, v in kind["smr"].items())
          + "; gas %.3f; domain %.3f–%.3f." % (kind["gas_ref"], kind["dom_lo"], kind["dom_hi"]),
          "", "NEST input check (validateInputs; True = no warnings): SMR %s; heat %s." % (warn_smr, warn_heat)]
    (RES / "summary_m4b.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    return summary


if __name__ == "__main__":
    main()
