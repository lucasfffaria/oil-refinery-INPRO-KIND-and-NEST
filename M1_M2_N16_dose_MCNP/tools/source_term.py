#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
source_term.py
==============
N-16 inventory model of the steam-cycle components of a BWR SMR (direct
cycle) operating in cogeneration, with part of the main steam diverted to a
"process steam transformer" (PST) that generates clean steam for the
refinery.

Central assumption (steady-state balance, plug flow):
  - N-16 activity concentration in the steam at the vessel (RPV) outlet:
        c0 [Bq/g] = c0_ref * chem_mult
  - a component i receives the mass flow m_i [g/s] with age t_i [s] (transit
    time from the RPV) and holds the fluid for a residence time tau_i:
        A_i = m_i * c0 * exp(-lam t_i) * (1 - exp(-lam tau_i)) / lam
    (for tau_i >> 1/lam = 10.3 s the component becomes a "sink": all the N-16
     that enters decays inside it -> the case of the PST, where the steam
     condenses and the condensate is held up).

Reference values (BWRX-300; to be checked/updated against the manuscript):
  P = 870 MWt (GE Vernova, BWRX-300 General Description, Rev. J, 2026);
  steam mass flow ~488 kg/s (h_g(7.2 MPa) ~2771 kJ/kg; feedwater
  ~230 C, h ~990 kJ/kg).
  c0_ref (normal water chemistry, NWC): 0.9 MBq/g (range 0.5-1.5).  Anchors:
  ABWR DCD Tab. 12.2-8: 0.89 MBq/g in the steam entering the RCIC turbine
  (x6 with HWC); J.A. FitzPatrick: ~40 uCi/g = 1.48 MBq/g at the RPV nozzles
  (Vargo et al., Health Phys. 60(6), 1991).
  Water chemistry multipliers: NWC 1; OLNC/low H2 ~1.5; HWC ~5 (ABWR: x6).
"""
import math
from dataclasses import dataclass, field, asdict

LAM = math.log(2.0) / 7.13          # 1/s


@dataclass
class Params:
    P_MWt: float = 870.0
    m_steam_kg_s: float = 488.0
    c0_ref_MBq_g: float = 0.9          # NWC, RPV outlet
    chem_mult: float = 1.0             # 1 (NWC), 1.5 (OLNC), 5 (HWC)
    t_rpv_to_tb_s: float = 1.5         # RPV -> TB inlet
    t_rpv_to_pst_s: float = 2.0        # RPV -> PST inlet
    msl_tb_mass_kg: float = 116.0      # steam in the 2 MSLs inside the TB
    hp_steam_mass_kg: float = 230.0    # steam in the HP turbine steam path
    tau_msr_s: float = 2.5             # residence time in the MSRs
    tau_lp_s: float = 1.2              # crossaround + LP turbine
    tau_pst_s: float = 60.0            # hold-up in the PST (condensate)
    notes: dict = field(default_factory=dict)


def activity(m_g_s, c0_Bq_g, t_in, tau):
    """Activity [Bq] held in a component."""
    if m_g_s <= 0 or tau <= 0:
        return 0.0
    return m_g_s * c0_Bq_g * math.exp(-LAM * t_in) * \
        (1.0 - math.exp(-LAM * tau)) / LAM


def inventories(p: Params, f_cog: float):
    """N-16 activity [Bq] per component for the cogeneration fraction f_cog
    (fraction of the main steam sent to the PST)."""
    c0 = p.c0_ref_MBq_g * 1e6 * p.chem_mult            # Bq/g
    m_tot = p.m_steam_kg_s * 1e3                         # g/s
    m_tb = (1.0 - f_cog) * m_tot
    m_pst = f_cog * m_tot
    out = {}
    # main-steam lines inside the TB (turbine mass flow)
    tau_msl = (p.msl_tb_mass_kg * 1e3 / m_tb) if m_tb > 0 else 0.0
    out["MSL"] = activity(m_tb, c0, p.t_rpv_to_tb_s, tau_msl)
    t = p.t_rpv_to_tb_s + tau_msl
    tau_hp = (p.hp_steam_mass_kg * 1e3 / m_tb) if m_tb > 0 else 0.0
    out["HP"] = activity(m_tb, c0, t, tau_hp)
    t += tau_hp
    out["MSR"] = activity(m_tb, c0, t, p.tau_msr_s)
    t += p.tau_msr_s
    out["LP"] = activity(m_tb, c0, t, p.tau_lp_s)
    out["PST"] = activity(m_pst, c0, p.t_rpv_to_pst_s, p.tau_pst_s)
    return out


CHEMISTRY = {"NWC": 1.0, "OLNC": 1.5, "HWC": 5.0}
C0_RANGE = {"low": 0.5, "central": 0.9, "high": 1.5}


if __name__ == "__main__":
    p = Params()
    print("lambda = %.4f 1/s ; mean life = %.2f s" % (LAM, 1 / LAM))
    for f in (0.0, 0.2, 0.4, 0.6):
        inv = inventories(p, f)
        tot_tb = sum(v for k, v in inv.items() if k != "PST")
        print(f"f_cog={f:.1f}: " + "  ".join(f"{k}={v/1e9:8,.1f} GBq"
                                            for k, v in inv.items())
              + f"   | TB above operating floor = {tot_tb/1e9:,.0f} GBq")
