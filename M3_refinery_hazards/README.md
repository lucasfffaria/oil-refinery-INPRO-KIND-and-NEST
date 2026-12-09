# Module 3 — refinery hazards for the SMR

`m3_hazards.py` computes the stand-off distances between the hazard sources of a refinery the size of
REDUC and the safety structures of the SMR. It runs in seconds (`python m3_hazards.py`) and writes
`results/summary_m3.md`, `results/m3_scenarios.csv`, `results/m3_blast_curve.csv` and
`results/figures/M3_explosion_standoff.png`. It does not use MCNP.

## What it computes

- **Explosion (blast wave):** stand-off distance to an incident overpressure of 6.9 kPa (1 psi)
  by US NRC RG 1.91 Rev. 2 (2013): E = α·ΔHc·m, W = E/ΔH_TNT (4.42 MJ/kg), R = 18·W^1/3 m.
  Yields α from Table 1 of the RG: 5 % (class I), 10 % (class II) and 15 % (class III,
  unknown class and BLEVE). Also the reduction factor of the stand-off distance when the structures
  are designed for higher overpressures (Kinney-Graham curve, surface burst,
  calibrated at 6.9 kPa → 18 m/kg^1/3; approximate).
- **LPG sphere BLEVE:** fireball by the HSE/Roberts correlations (D = 5.8·M^1/3;
  t = 0.45·M^1/3 below 37 t and 2.6·M^1/6 above), surface emissive power of 350 kW/m² (range
  250–400), transmissivity 2.02·(Pw·x)^-0.09; distances to 5, 12.5 and 37.5 kW/m².
  Fragments: 80–90 % fall within 4 fireball radii (Birk, 1995).
- **Toxic (H2S):** continuous ground-level Gaussian plume, Briggs dispersion (rural),
  distance to the IDLH of 100 ppm, for stability F with 1.5 m/s and D with 4 m/s.

## Assumptions (all editable at the top of the script)

Liquid LPG at 540 kg/m³, spheres 85 % full, ΔHc = 46 MJ/kg, flash fraction
0.27 (cloud between 2× the flash and the whole inventory). Spheres of 3,180 m³ (20,000 bbl) and of
8,180 m³ (25 m diameter, the size reported for the 1972 REDUC accident). Process-unit VCE
with 1, 10 and 30 t of hydrocarbon in the cloud. The actual REDUC inventories are not
public; the values above are reference values and should be replaced if the refinery's risk
analysis study becomes available.
