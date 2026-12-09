# Module 4 — steam transport from the SMR to the refinery

`m4_steam.py` computes how far a steam line can carry the steam of an SMR to the headers of a
refinery the size of REDUC, and what this costs per tonne of steam. Together with M1 (N-16 dose,
`M1_M2_N16_dose_MCNP/`) and M3 (refinery hazards, `M3_refinery_hazards/`), it gives the
**co-location window**: the SMR must be far enough from the refinery (d_min, M1 and M3) and close
enough for the steam to arrive in the required conditions and at an acceptable price (d_max, M4).
It does not use MCNP.

## How to run (one click)

Double-click **`RUN_M4.bat`**. It finds Python (Anaconda/Miniconda, like the `RUN_ALL.bat` of M1),
installs the `iapws` package if it is missing (internet needed only the first time) and runs the
model (30 s to 2 min). From the Anaconda prompt: `python m4_steam.py`.

Outputs in `results/`:

- `summary_m4.md` — tables of d_max, sensitivity to the line cost and cost at 2.4 and 3.2 km;
- `m4_dmax.csv` — physical, economic and effective d_max for each source, header, mass flow,
  gas price and line cost;
- `m4_costs.csv` — lowest-cost design at 14 distances (DN, pressure, temperature, steam quality,
  maximum velocity, heat loss, investment, US$/t);
- `m4_line_profiles.csv` — profiles along each line (every 1 km);
- `figures/M4_transport_cost.png` — cost × distance (BWRX-300 → 1.0 MPa header);
- `figures/M4_window.png` — co-location window (M1 + M3 + M4) at 100 kg/s.

## What it computes

1. **Line (physics):** marches along the line in 100 m steps with IAPWS-IF97 properties:
   friction pressure drop (Darcy-Weisbach, Swamee-Jain factor, roughness 0.045 mm,
   +20 % for bends, valves and expansion loops), heat loss through the insulation (150 mm of
   mineral wool, external h of 10 W/m²K, +15 % for supports and flanges), condensation or
   loss of superheat. Pipe sizes DN200 to DN1200 (ASME B36.10), wall thickness by Barlow.
2. **Header service:** the line serves the header as long as, along the whole route, the
   pressure stays above the header pressure + 0.1 MPa, the temperature above the header minimum
   and the velocity below 35 m/s (saturated) or 50 m/s (superheated).
3. **Levelized cost (US$/t of steam):** annuity of the line and of the condensate return line
   (+30 %), O&M of 1.5 %/a, WACC 8 %, 30 years, 93 % availability, plus the value of the energy
   lost. At each distance the lowest-cost pipe size is used.
4. **Maximum distances:** *physical* — not even the pipe size that reaches farthest serves the
   header; *economic* — the cost exceeds **10 % of the steam value**, defined as the cost of the
   natural gas that a boiler (η = 90 %, feedwater at 105 °C) would burn to make the same steam.
   d_max is the smaller of the two.

## Steam sources and headers (assumptions, editable at the top of the script)

| Source | Steam at the line inlet | Basis |
|---|---|---|
| BWRX-300 via PST | 4.69 MPa, saturated (260 °C) | reactor at 7.2 MPa (Tsat 288 °C); PST with ΔT ≈ 28 K; BWRX-300 process heat at 100–260 °C |
| NuScale via IHX | 2.30 MPa, 274 °C (h = 2,952 kJ/kg) | module steam at 3.28 MPa/283 °C; IHX "point 2" in WP-177424 |
| NuScale + compression | 6.90 MPa, 500 °C | "point 3" of WP-177424 (compressor + heater; 13.9 % of the enthalpy) |
| Xe-100 + back-pressure turbine | 5.0 MPa, 387 °C | steam-generator steam at 16.5 MPa/565 °C, turbine with η = 0.85 |

Headers: **HP** 4.0 MPa with ≥ 350 °C; **HP + superheater** (the line carries saturated steam
at ≥ 4.1 MPa and a superheater at the refinery brings it to 350 °C; only the saturated part, ~89 %
of the enthalpy, is credited to the SMR); **MP** 1.0 MPa; **LP** 0.3 MPa. Mass flows of 50, 100 and
200 kg/s (180, 360 and 720 t/h). Usual refinery ranges: HP 2.7–4 MPa with 100–200 °C of
superheat, MP 0.96–1.2 MPa, LP 0.1–0.27 MPa (El-Emam et al., 2026). At the Barrancabermeja
refinery, process steam is split into 51 % at 150 psi, 33 % at 400 psi and 16 % at
600 psi (Enciso and Morales, 2026).

Economics: line at **US$3,500/m for DN600** (proportional to the diameter; +30 % for alloy steel
above 370 °C), sensitivity range US$2,000–5,000/m — the only cost-per-meter reference found is
that of buried hot-water networks in the USA, US$800–1,500/ft (≈ US$2,600–4,900/m; POWER, 2022).
Natural gas at **US$5, 12 and 20/MMBtu**: potential price of the Brazilian federal government's
gas, its current price and the average price paid by industry.

## Main results (gas at US$12/MMBtu, line at US$3,500/m)

- **Direct HP header:** infeasible for the LWRs (BWRX-300 via PST and NuScale via IHX) — the steam
  is saturated or only slightly superheated. Feasible with the Xe-100 (d_max 8–17 km, physical limit
  12–27 km due to the loss of superheat) and with NuScale with compression (9.5–19 km).
  The BWRX-300 reaches the HP header with a superheater at the refinery (9.7–20 km).
- **MP and LP headers:** d_max of 8–24 km depending on source and mass flow; with gas at US$5, it
  falls to 4–11 km; with gas at US$20, it rises to 12–34 km.
- **Near the M3 stand-off distance (2.4–3.2 km):** cost of 0.3–1.1 US$/t (1–3 % of the steam
  value), heat loss of 0.1–0.7 % and a pressure drop that still delivers the steam at
  1.6–5.9 MPa.
- Transport does not close the window: with the reference line, d_max (≥ 4 km even with gas at
  US$5) stays above the d_min of M3 (1.3–3.2 km). Only in the most unfavorable corner (gas at US$5,
  line at US$5,000/m and 50 kg/s) does d_max fall to 3.3–3.9 km and touch the maximum d_min;
  hardening the SMR structures to 20.7 kPa (d_min ≈ 1.1 km, M3) reopens the window. What
  discriminates between the technologies is the **steam conditions** (the HP header), not the
  distance.

## Limitations

- Steam-line cost without a primary reference (range tested in the sensitivity analysis).
- No cost of the PST/IHX, of condensate pumps or of intermediate stations.
- Constant mass flow (no part load or start-up); no thermal transient.
- The steam value ignores carbon pricing (which would increase d_max).
- The M1 and M3 stand-off distances enter only the window figure (constants at the top of the
  script).

## References

- GE Vernova Hitachi, *BWRX-300 General Description*, Rev. J (Jun. 2026) — 870 MWt, 7.2 MPa.
  https://www.gevernova.com/content/dam/gevernova-nuclear/global/en_us/documents/carbon-free-power/005N9751-BWRX-300-General-Description.pdf
- Sun and Kurosaki, *Technical Overview of Recent Developments in Small Modular Reactors in the
  United States*, arXiv:2504.02599 (2025) — BWRX-300 process heat at 100–260 °C;
  Xe-100 steam at 565 °C and 16.5 MPa. https://arxiv.org/abs/2504.02599
- NuScale, *Assessment of NuScale Steam Production Rates for Industrial Applications*,
  WP-177424 (16 Dec. 2024).
  https://www.nuscalepower.com/hubfs/Website/Files/Technical%20Publications/process-heat-white-paper.pdf
- El-Emam et al., *Decarbonizing petrochemical refineries using integration with small
  modular reactors*, Case Studies in Thermal Engineering 79 (2026) 107765.
- Enciso and Morales, *Thermodynamic integration of HTGR nuclear heat into the Barrancabermeja
  Refinery*, Applied Thermal Engineering 299 (2026) 131179.
- Oliker, *District Heating Supply from Nuclear Power Plants: Technical and Economic
  Aspects*, POWER (Mar. 2022) — cost of hot-water networks per foot.
  https://www.powermag.com/district-heating-supply-from-nuclear-power-plants-technical-and-economic-aspects/
- *District Heating Supply from Nuclear Power Plants*, POWER (Feb. 2022) — Gösgen (Switzerland):
  process steam since 1979 through a line of ~1.6 km, up to ~19 kg/s, ~45 MWt.
  https://www.powermag.com/district-heating-supply-from-nuclear-power-plants/
- Agência Brasil (3 Apr. 2025), CNI study — gas for industry at ~US$20/MMBtu.
  https://agenciabrasil.ebc.com.br/economia/noticia/2025-04/gas-natural-para-industria-e-um-dos-mais-caros-do-mundo-diz-cni/
- Cenário Energia (14 Sep. 2026) — federal government gas from ~US$12 to ~US$5/MMBtu.
  https://cenarioenergia.com.br/2026/09/14/gas-da-uniao-pode-cair-mais-de-50-mas-infraestrutura-limita-abertura-do-mercado/
- Water properties: IAPWS-IF97, Python package `iapws`.

## Versions

- **1 November 2026, v2** — velocity limits checked along the whole line; actual outside
  diameters; fitting factors (+20 % on the pressure drop, +15 % on the heat loss); alloy steel
  above 370 °C; physical d_max with 100 m resolution and interpolated economic d_max;
  gas at US$5/12/20; sensitivity to the line cost; NuScale + compression source and HP header
  with superheater; co-location window figure; `RUN_M4.bat`.
