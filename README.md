# Oil refinery co-location of an SMR — INPRO KIND and NEST: supplementary material

Supplementary material of the manuscript

> **How close to an oil refinery can a small modular reactor supply process steam? N-16 dose, refinery
> hazards, steam transport and steam cost assessed with the INPRO KIND and NEST tools**
> Lucas Faria da Silva — Universidade Federal do Rio de Janeiro (UFRJ) and Universidade Federal
> Fluminense (UFF), Brazil. Manuscript in preparation.

Repository: https://github.com/lucasfffaria/oil-refinery-INPRO-KIND-and-NEST

This repository holds the inputs, scripts, raw simulation outputs and result tables needed to audit and
reproduce the main results of the manuscript: every number in Tables 2–8 and in Figs. 4 and 7–12 can be
traced to a file here.

Everything is in English except the records of the MCNP campaign — the comments inside the input decks
(`M1_M2_N16_dose_MCNP/decks/`, `runs/prod/*/*.i`), which MCNP echoes in its outputs, and the campaign log
(`runs/campaign_log.txt`).

## 1. Contents

```
.
├── README.md, requirements.txt
├── M1_M2_N16_dose_MCNP/     M1 photon transport (MCNP6.3) and M2 N-16 source term
│   ├── README.md
│   ├── RUN_ALL.bat          Windows launcher of the MCNP campaign
│   ├── PLOT_GEOMETRY.bat    opens the MCNP geometry plotter on the reference deck
│   ├── tools/               deck generator, source term, campaign driver, post-processing, checks
│   ├── decks/               29 production decks, 17 geometry-test decks, case_list.json
│   ├── runs/prod/<case>/    production runs: deck as run, MCTAL, full output, console, DONE
│   ├── runs/campaign_log.txt
│   └── results/             inventories, response functions, annual doses, distances, figures/
├── M3_refinery_hazards/     M3 refinery hazards (vapor-cloud explosion, BLEVE fireball, H2S)
├── M4_steam_transport/      M4 steam transport and maximum distance
├── NEST_steam_cost/         cost of the delivered steam with the INPRO NEST 5.2 engine
└── M5_KIND/                 M5 KIND multi-attribute assessment and filled KIND-ET spreadsheet
```

Each module folder has its script(s), a `README.md` with the module details (assumptions and their
sources, outputs) and a `results/` folder with the outputs used in the manuscript; all but M3 also have a
Windows launcher (`.bat`). The diagnostic figures in each `results/figures/` are written by the module scripts.

## 2. Correspondence with the manuscript

| Manuscript | Content | Files |
|---|---|---|
| Sec. 2.1, Table 1 | steam sources and refinery headers | constants at the top of `M4_steam_transport/m4_steam.py` |
| Sec. 2.2, Eq. (1), Table 2, Figs. 4a and 7a | N-16 inventory of the steam cycle (M2) | `M1_M2_N16_dose_MCNP/tools/source_term.py` → `results/inventories.csv` |
| Sec. 2.3, Figs. 5–6 | MCNP6.3 geometry, materials, sources and detectors | `M1_M2_N16_dose_MCNP/tools/generate_decks.py` → `decks/` |
| Sec. 2.3, verification | open-air point source against the analytical field; geometry check | case `V1_open_point`, `results/summary.md`, `results/figures/V1_verification.png`; `tools/check_geometry.py` |
| Sec. 2.3, Eq. (2); Sec. 3.1; Figs. 7b, 8; Table 3 | response functions, annual dose, distances to dose criteria | `runs/prod/*/*.m` → `tools/postprocess.py` → `results/response_functions.csv`, `dose_scenarios.csv`, `dmin_table.csv`, `summary.md` |
| Fig. 4b | shares of inventory and dose by component | Eq. (2) per component: `inventories.csv` × `response_functions.csv` |
| Sec. 2.4, Eq. (3); Sec. 3.2; Table 4; Fig. 9 | refinery hazard distances (Fig. 9 adds the N-16 distances of `dmin_table.csv`) | `M3_refinery_hazards/m3_hazards.py` → `M3_refinery_hazards/results/` |
| Sec. 2.5; Sec. 3.3; Table 5; Fig. 10 | steam transport and d<sub>max</sub> (from the M3 reference stand-off) | `M4_steam_transport/m4_steam.py` → `M4_steam_transport/results/` |
| Sec. 2.6, Eq. (4); Sec. 3.4; Table 6; Fig. 11 | levelized cost of the delivered steam (NEST) | `NEST_steam_cost/` → `NEST_steam_cost/results/` |
| Sec. 2.7, Eq. (5); Sec. 3.5; Tables 7–8; Fig. 12 | KIND assessment and sensitivity | `M5_KIND/m5_kind.py` → `M5_KIND/results/`, `KIND-ET_SMR_refinery.xlsx` |
| Figs. 1–3 | conceptual figures | built from the values in the files above |

### Finding the values of Table 3 in `dmin_table.csv`

Filter `line = +y`, `occupancy = full`, `chem = NWC`, `c0 = central` and `f_cog = 0.4`, then:

| Row of Table 3 | `turbine_cfg` | `pst_cfg` | change |
|---|---|---|---|
| Reference shielding | `Rv60` | `Rp60/Wp60` | — |
| refinery workers | `Rv60` | `Rp60/Wp60` | `occupancy = worker` |
| f = 0 / f = 0.6 | `Rv60` | `Rp60/Wp60` | `f_cog = 0.0 / 0.6` |
| c<sub>0</sub> = 0.5 / 1.5 MBq/g | `Rv60` | `Rp60/Wp60` | `c0 = low / high` |
| OLNC / HWC chemistry | `Rv60` | `Rp60/Wp60` | `chem = OLNC / HWC` |
| open N-16 cavity | `Rv00` | `Rp60/Wp60` | — |
| PST building walls 30 cm | `Rv60` | `Rp60/Wp30` | — |
| Heavier PST building | `Rv60` | `Rp90/Wp120` | — |
| Heavier TB | `Rv60+TB90+TBroof30` | `Rp60/Wp60` | — |
| Both (NES-2) | `Rv60+TB90+TBroof30` | `Rp90/Wp120` | — |

The dose criterion is `criterion_mSv_a` and the distance is `dmin_m` (`dmin_m_text` is rounded; "<25" lies
below the first receptor). Example: reference shielding, 0.1 mSv/a → 349 m. The −y and +x directions
quoted in Section 3.1 use `line = -y` and `+x`.

## 3. Modules

### 3.1 M1 and M2 — N-16 dose with MCNP6.3 (`M1_M2_N16_dose_MCNP/`)

| File | Purpose |
|---|---|
| `tools/generate_decks.py` | writes all decks and `decks/case_list.json` (case metadata, receptor coordinates, photons per decay) from the parameters at the top of the file |
| `tools/source_term.py` | M2: N-16 activity held by each steam component (Eq. 1) for each water chemistry, c<sub>0</sub> and cogeneration fraction *f* |
| `tools/run_campaign.py` | runs the campaign: geometry tests (VOID decks), pilots, production runs with the number of histories chosen for 5 % relative error at the +y receptors at 100–500 m (at least 2 × 10⁷), then post-processing; skips cases that have a `DONE` file and appends to `runs/campaign_log.txt` |
| `tools/mctal_reader.py` | reads MCTAL files |
| `tools/postprocess.py` | response functions (µSv h⁻¹ GBq⁻¹) from the MCTALs, annual doses (Eq. 2; capacity factor 0.93; 8,760 or 2,000 h/a) and distances to 1, 0.3, 0.1 and 0.01 mSv/a (log–log interpolation) |
| `tools/check_geometry.py` | independent geometry check: evaluates every cell on dense random grids and reports gaps and overlaps |
| `tools/plot_model.py` | draws plan and section views of a deck by evaluating its cells on a grid (`results/figures/M1_geometry.png`) |
| `RUN_ALL.bat`, `PLOT_GEOMETRY.bat` | Windows launchers of the campaign and of the MCNP geometry plotter |

Cases (one N-16 source component per deck; the names encode the shielding variant):

| Group | Cases | What varies |
|---|---|---|
| Verification | `V1_open_point` | isotropic 6.129 MeV point source in open air |
| HP turbine | `T_HP_Rv00/30/60/90`, `T_HP_Rv60_Wv60`, `T_HP_Rv60_Wv120`, `T_HP_Rv00_roofH` | N-16 cavity roof `Rv` and walls `Wv` (cm); `roofH`: turbine-building roof of 30 cm concrete |
| Moisture separator reheaters | `T_MSR_Rv00/30/60/90`, `T_MSR_Rv00_roofH` | as above |
| Main-steam lines | `T_MSL_Rv00/30/60/90` | as above |
| LP turbines | `T_LP_roofL`, `T_LP_roofH`, `T_LP_rho030`, `T_LP_TB90_roofH` | light roof (`roofL`, 1 cm steel) or 30 cm concrete; interior density 0.30 g/cm³ (reference 0.102); TB walls 90 cm with 30 cm concrete roof |
| Process steam transformer | `P_PST_Rp30_Wp60`, `P_PST_Rp60_Wp60`, `P_PST_Rp90_Wp60`, `P_PST_Rp60_Wp30`, `P_PST_Rp60_Wp90`, `P_PST_Rp90_Wp120`, `P_PST_Rp120_Wp120`, `P_PST_rho065` | PST building roof `Rp` and walls `Wp` (cm); tube-bundle density 0.65 g/cm³ (reference 1.30) |

Reference shielding: turbine-building walls 30 cm with the light roof, N-16 cavity roof 60 cm and walls
90 cm, PST building roof and walls 60 cm. In the result tables, `turbine_cfg` combines the cases of the
turbine-side sources (`Rv00`…`Rv90`; `Rv00+TBroof30` = concrete TB roof; `Rv60+LP0.30` = LP interior
0.30 g/cm³; `Rv60+TB90+TBroof30` = heavier TB, in which only the LP turbines were recomputed) and
`pst_cfg` gives the PST building.

Model: photon transport only (`MODE P`); N-16 gamma lines from ENSDF (0.7312 photons per decay), sampled
uniformly in the fluid volume of the component; 32 point detectors (F5) with the ICRP-74 H\*(10)
conversion coefficients (DE5/DF5): 12 on the refinery side (`Y+0025`…`Y+1500`, 25–1,500 m from the
outer face of the PST building, 1 m above ground), 8 on −y and 8 on +x (`Y-…`, `X+…`, 25–1,000 m from
the turbine-building wall) and 4 at 30 m height on the +y line (`E+0100`…`E+0500`); photon spectra (F15)
at five +y points; photon cut-off 20 keV; `RAND GEN=2` with the default seed; elemental photoatomic data
from the default MCNP6.3 `xsdir`.

Run records: `runs/prod/<case>/` holds the deck as run (`<case>.i`, identical to `decks/prod/<case>.i`
except for the `NPS` card), the MCTAL (`<case>.m`), the full output (`<case>.o`, including the ten
statistical checks of each tally), the console log and `DONE` (histories and wall time). The 29
production runs total about 24 h of wall time with 20 threads. `runs/campaign_log.txt` records the
geometry tests (no lost particles), the pilots, the choice of the number of histories and the merge of
two concurrent campaigns that used the same decks and seed (for each case, the run with more histories
was kept).

Results (`results/`): `inventories.csv`, `response_functions.csv`, `dose_scenarios.csv`,
`dmin_table.csv`, `summary.md` (histories per case, V1 verification, response-function tables,
shielding sensitivity) and diagnostic figures: `D1`–`D2` (dose and distance), `R1`–`R4` (response
functions and shielding effects), `S1` (inventory), `SP_*` (spectra), `V1_verification`, `M1_geometry`.

### 3.2 M3 — refinery hazards (`M3_refinery_hazards/`)

`m3_hazards.py` computes the stand-off distances of Table 4: vapor-cloud explosions by the TNT-equivalence
method of NRC Regulatory Guide 1.91 Rev. 2 (yields 5, 10 and 15 %; 6.9 kPa at Z = 18 m kg⁻¹ᐟ³;
Kinney–Graham scaling for hardened structures); BLEVE fireball (HSE/Roberts correlations, surface
emissive power 350 kW/m², range 250–400) to 37.5, 12.5 and 5 kW/m², and fragments; H2S Gaussian plume
(Briggs rural coefficients; stability F with 1.5 m/s and D with 4 m/s) to the IDLH of 100 ppm. All
assumptions (LPG density 540 kg/m³, 85 % fill, ΔH<sub>c</sub> = 46 MJ/kg, flash fraction 0.27, spheres
of 3,180 and 8,180 m³, process clouds of 1, 10 and 30 t) are constants at the top of the script.
Outputs: `summary_m3.md`, `m3_scenarios.csv`, `m3_blast_curve.csv`, `figures/M3_explosion_standoff.png`.
The reference stand-off of 2.37 km is the row of `m3_scenarios.csv` with `scenario` = "LPG sphere 3,180
m3 (20,000 bbl, D = 18.2 m)", `assumption` = "cloud = whole inventory" and `yield` = "class III/BLEVE (15 %)".

### 3.3 M4 — steam transport (`M4_steam_transport/`)

`m4_steam.py` marches each steam line in 100 m steps with IAPWS-IF97 properties (Darcy–Weisbach with the
Swamee–Jain friction factor, +20 % for fittings; 150 mm of mineral wool, +15 % for supports), chooses the
cheapest pipe (DN 200–1200) for each length and finds the physical and economic (10 % of the steam value)
maximum distances. It covers 12 combinations of steam source (BWRX-300 via PST, NuScale via IHX, NuScale
with compression, Xe-100 with back-pressure turbine) and refinery header (HP, HP with a superheater at the
refinery, MP, LP) × 3 flows (50, 100, 200 kg/s) × 3 gas prices (US$5, 12, 20/MMBtu) × 3 line costs
(US$2,000, 3,500 and 5,000/m for DN 600; reference 3,500). Outputs: `summary_m4.md`, `m4_dmax.csv`,
`m4_costs.csv`, `m4_line_profiles.csv`, `figures/`.

### 3.4 Cost of the delivered steam with NEST (`NEST_steam_cost/`)

| File | Purpose |
|---|---|
| `m4b_steam_cost_nest.py` | writes the two NEST cases, runs the NEST 5.2 calculation engine, propagates uncertainty with NEST's own Analysis function (500 samples per SMR, seed 20261102) and computes the steam cost by the power-credit method (Eq. 4) and the break-even gas and carbon prices |
| `nest_cli.php` | command-line wrapper around NEST's `NestCalculation.class.php`; no formula is rewritten |
| `nest_cases/REDUC_SMR_LUEC`, `nest_cases/REDUC_heat_cost` | the two cases in the format saved by NEST's "Define Case" page (`genData.json`, `basic.json`, `nci.json`, `nbf.json`); they can be opened in the NEST interface |
| `RUN_NEST.bat` | Windows launcher; uses the PHP 7.4.7 bundled with NEST and copies the two cases into NEST's `Storage\admin` folder so that the interface lists them |
| `results/` | `summary_m4b.md`, `m4b_steam_cost.csv`, `m4b_LUEC_samples.csv` (the 500 samples per SMR), `m4b_summary.json` (all values; read by M5) |

The input data and their sources are listed in `NEST_steam_cost/README.md` and in Section 2.6 of the
manuscript (2026 US$). Values shown by the NEST interface (LUEC, mills/kWh): BWRX300 148.25, NuScale
149.84, Xe100 163.93, Gas12_CO2_0 47.58, Steam_equip 2.09. Engine check: NEST's own `Demo-case 2026-09`
gives NPP 85.511, SMR 97.115, Gas 66.135 and RES 77.326 through `nest_cli.php`, the same numbers as the
NEST Results page.

### 3.5 M5 — KIND assessment (`M5_KIND/`)

| File | Purpose |
|---|---|
| `m5_kind.py` | multi-attribute value (Eq. 5) for the five alternatives with the objective tree of Table 7 (equal weights, linear value functions, global domains) and the sensitivity analyses of Table 8: CO2 weight from 0 to 60 %, 231 objective-weight combinations, 20,000 Dirichlet weight sets (seed 20261101), exponential value functions (p = ±2), local domains and data variants. The C.1 values come from the NEST step; they are constants in the script, checked against `../NEST_steam_cost/results/m4b_summary.json` |
| `fill_kindet.py` | writes the same data into a copy of the official KIND-ET spreadsheet by editing the cell XML, so that formulas and charts are kept |
| `KIND-ET_SMR_refinery.xlsx` | the filled KIND-ET (cross-check of the Python implementation); Excel recalculates on opening. Filled sheets: Performance table, Weighting factors, Single-attr. value functions, Ranking results, Weights sensitivity ("climate priority" case, final CO2 weight 0.30) and Value function sensitivity (p = −2) |
| `results/` | `summary_m5.md`, `m5_performance_table.csv`, `m5_mav.csv`, `m5_co2_weight_sensitivity.csv`, `m5_co2_breakeven_by_price.csv`, `m5_simplex.csv`, `m5_montecarlo.csv`, `figures/` |

## 4. How to reproduce

### 4.1 Requirements

- Python ≥ 3.10 with numpy, matplotlib and iapws: `pip install -r requirements.txt`.
- To re-run the photon transport only: MCNP6.3 and its data libraries (Los Alamos National Laboratory,
  distributed by RSICC under license).
- For the steam-cost step only: NEST 5.2 (desktop version, IAEA INPRO) with its bundled PHP 7.4.7; any
  PHP ≥ 7.4 works.
- To refill the KIND-ET spreadsheet only: the empty KIND-ET spreadsheet (IAEA).

### 4.2 Commands

Each script writes into its own `results/` folder. Run from the module folder (on Windows the `.bat`
launchers do the same and find an Anaconda/Miniconda Python):

```bash
git clone https://github.com/lucasfffaria/oil-refinery-INPRO-KIND-and-NEST.git
cd oil-refinery-INPRO-KIND-and-NEST
pip install -r requirements.txt

cd M1_M2_N16_dose_MCNP
python tools/postprocess.py            # M1+M2 results from the MCTAL files (no MCNP needed)
python tools/generate_decks.py         # optional: regenerates the 46 decks
python tools/check_geometry.py --all   # optional: geometry check of every deck
cd ..

cd M3_refinery_hazards && python m3_hazards.py && cd ..
cd M4_steam_transport  && python m4_steam.py   && cd ..

cd NEST_steam_cost                     # needs NEST 5.2
NEST_PROJECT=/path/to/nest/resources/app/project PHP=/path/to/php python m4b_steam_cost_nest.py
cd ..

cd M5_KIND                             # optional: KINDET_TEMPLATE=/path/to/empty/KIND-ET.xlsx
python m5_kind.py
cd ..
```

On Windows, use `set NEST_PROJECT=...` in cmd, or set `NEST_APP` (the `resources\app` folder of NEST)
before running `RUN_NEST.bat`. If no empty KIND-ET spreadsheet is found (`KINDET_TEMPLATE`, or a copy
named `KIND-ET_limpa.xlsx` or `template.xlsx` in `M5_KIND/`), `m5_kind.py` performs all calculations and
only skips the spreadsheet. A regenerated spreadsheet shows its numbers once opened in Excel; the
delivered copy also stores the recalculated values, for viewers that do not recalculate.

Running a script overwrites the delivered results; to compare, run it on a copy of the repository.

To re-run the photon transport, rename `runs/prod` and run `RUN_ALL.bat` (edit `MCNP_EXE` and `DATAPATH`
at its top) or `python tools/run_campaign.py --mcnp <path to mcnp6>`. `--help` lists the options;
`--post-only` repeats only the post-processing.

### 4.3 Reproducibility check

Every step above was re-run from a clean copy of this repository (Windows 11; Python 3.14.7 with numpy
2.5.4, matplotlib 3.11.2 and iapws 1.5.5; NEST 5.2 engine with PHP 7.4.7; the empty KIND-ET from the IAEA;
MCNP6.3), and the outputs were compared with the results used in the manuscript:

- `generate_decks.py` regenerated the 46 decks and `case_list.json` identically (line endings aside);
  `run_campaign.py`, run with MCNP6.3, passed the 17 geometry tests (no lost particles), recognized the
  29 production runs and repeated the post-processing;
- every number of the result tables and of the NEST case files was reproduced: identical, or different
  only in the last floating-point digit (relative difference ≤ 10⁻¹⁵ in `dmin_table.csv` and
  `m4b_summary.json`). The single exception is one value of `m5_simplex.csv` that differs in the fourth
  decimal (0.8366 instead of 0.8367; an effect of the library versions), with the same ranking;
- the KIND-ET spreadsheet, refilled and recalculated, holds the same numerical values in all its cells.

The delivered result files are the outputs of this check; the MCNP production runs were not repeated.

## 5. Software

| Software | Version | Use |
|---|---|---|
| MCNP | 6.3.0 (Windows), data `xsdir_mcnp6.3`, 20 threads (`tasks 20`) | photon transport |
| Python | 3.10 (MCNP campaign) and 3.14; checked with 3.14.7 | all scripts |
| numpy, matplotlib, iapws | see `requirements.txt` | numerics, figures, IAPWS-IF97 |
| NEST | 5.2 (desktop, `app-5.2.0`) with bundled PHP 7.4.7 | levelized costs |
| KIND-ET | IAEA Excel tool (User Instructions, 2017) | MAVT cross-check |

## 6. Data provenance and access restrictions

- No measured, proprietary or personal data were used. All inputs are values published in the
  literature cited in the manuscript, written as constants at the top of each script, with their
  sources in comments, in the module READMEs and in the manuscript.
- The reference refinery is modeled after REDUC, whose hazard inventories are not public: the LPG
  spheres and process-unit clouds are representative values (Section 2.4).
- Third-party software and documents are not redistributed: MCNP6.3 and its data libraries (RSICC
  license), NEST 5.2 and the empty KIND-ET spreadsheet (IAEA INPRO), and the cited publications. The
  filled KIND-ET spreadsheet is provided, as stated in the manuscript.

## 7. Limitations of audit and reproduction

- Without an MCNP6.3 license the transport cannot be re-run. The full outputs and MCTAL files allow
  every tally, its relative error and its statistical checks to be inspected, and every downstream
  result to be regenerated. Re-running with MCNP6.3, the same decks, histories and random-number settings
  should reproduce the tallies; other code builds or data libraries may give differences within the
  statistical uncertainty.
- Pilot runs, geometry-test runs and superseded production runs are not included: they used the same
  seed, so their histories are subsets of those of the production runs. `runs/campaign_log.txt` records
  them.
- Without NEST 5.2 the steam-cost step cannot be re-run; its inputs (`nest_cases/` and the constants of
  the script) and all its outputs can be inspected, and M5 uses the stored values.
- The figures of the manuscript are not regenerated here: they were drawn from the tabulated results
  with separate plotting scripts.
- The model limitations are discussed in Section 4.4 of the manuscript: generic turbine-island geometry,
  N-16 concentration based on ABWR data, representative refinery inventories, screening H2S model,
  generic SMR costs, power-credit approximation of the electricity forgone and default equal KIND
  weights.

## 8. Data dictionary

| File | Columns |
|---|---|
| `M1_M2_N16_dose_MCNP/results/inventories.csv` | `chem` water chemistry (NWC, OLNC, HWC); `c0` N-16 concentration in steam at the reactor outlet (`low`, `central`, `high` = 0.5, 0.9, 1.5 MBq/g); `f_cog` fraction of main steam sent to the PST; `MSL`, `HP`, `MSR`, `LP`, `PST` N-16 activity of each component (GBq) |
| `M1_M2_N16_dose_MCNP/results/response_functions.csv` | `case`, `stage`, `nps` (histories); `receptor` (ID), `line` (`+y`, `-y`, `+x`, `+y@30m`), `d_m` (distance along the line, m: from the outer face of the PST building on +y, from the TB wall on −y and +x), `d_from_TB_wall_m`, `x_cm`, `y_cm`, `z_cm` (detector position); `uSv_h_per_GBq` H\*(10) rate per unit N-16 activity (the response function) and `rel_err` its MCNP relative error; `uncollided_uSv_h_per_GBq`, `rel_err_unc` (uncollided part) |
| `M1_M2_N16_dose_MCNP/results/dose_scenarios.csv` | `turbine_cfg`, `pst_cfg` (shielding configurations, Section 3.1), `chem`, `c0`, `f_cog`, `occupancy` (`full` 8,760 h/a; `worker` 2,000 h/a), `receptor`, `line`, `d_m`; `uSv_h` dose rate, `mSv_per_year` annual dose, `rel_err` relative error |
| `M1_M2_N16_dose_MCNP/results/dmin_table.csv` | the same keys and `criterion_mSv_a` (1, 0.3, 0.1, 0.01); `dmin_m` distance at which the annual dose falls below the criterion (m) and `dmin_m_text` the same, rounded ("<25" below the first receptor) |
| `M3_refinery_hazards/results/m3_scenarios.csv` | `scenario`, `mass_t` (inventory, t), `cloud_mass_t` (t), `assumption` (cloud), `yield` (TNT yield class of RG 1.91), `W_TNT_t` (TNT equivalent, t), `R_6p9kPa_m` (distance to 6.9 kPa, m) |
| `M3_refinery_hazards/results/m3_blast_curve.csv` | `cloud_mass_kg` and the distance to 6.9 kPa (m) for each yield class |
| `M4_steam_transport/results/m4_dmax.csv` | `source`, `header`, `flow_kg_s`, `gas_USD_MMBtu`, `line_cost_DN600_USD_m`; `feasible` (the header can be served), `dmax_physical_km`, `dmax_economic_km`, `dmax_km` (the smaller), `limit` (governing limit), `steam_value_USD_t` |
| `M4_steam_transport/results/m4_costs.csv` | cheapest design for each line length `L_km`: `DN`, `P_delivered_MPa`, `T_delivered_C`, `quality` (steam quality), `v_max_m_s`, `heat_loss_pct`, `capex_MUSD`, `cost_USD_t` (levelized transport cost), `steam_value_USD_t`, `cost_fraction_of_value` |
| `M4_steam_transport/results/m4_line_profiles.csv` | profiles along each line, every 1 km: `DN_mm`, `D_int_m`, `L_km`, `P_MPa`, `T_C`, `quality`, `v_m_s`, `heat_loss_pct` |
| `NEST_steam_cost/results/m4b_steam_cost.csv` | per source: steam conditions, delivered heat (GJ/t), LUEC and its capital, O&M and fuel parts (`LUAC`, `LUOM`, `LUFC`, US$/MWh), electricity forgone (MWh/t and US$/t), equipment and line (US$/t), total (US$/t) with P5–P95, cost of heat (US$/GJ), break-even gas price (US$/MMBtu) with P5–P95 and break-even carbon price with gas at US$12/MMBtu; for the gas-fired boiler rows, the levelized cost of heat (US$/MWh(th)) |
| `NEST_steam_cost/results/m4b_LUEC_samples.csv` | the 500 samples per SMR: `OCC` (overnight cost, US$/kWe), `OMF` and `OMV` (fixed and variable O&M, US$/kW per year and US$/MWh), `CT` (construction time, years), `SC1`–`SC4` (front-end costs entered in NEST: natural uranium, conversion, enrichment, fabrication), `LUEC (NEST)` (US$/MWh), steam cost (US$/t) |
| `NEST_steam_cost/results/m4b_summary.json` | all inputs and results of the step (cost basis, INL costs, fuel prices, boiler and equipment costs, steam states, SMR and gas results, NEST outputs and sensitivity rows); `kind_C1` holds the C.1 values used by M5 |
| `M5_KIND/results/m5_performance_table.csv` | performance table (Table 7): `objective`, `area`, `indicator`, `abbr`, `goal` (max/min), `domain` (global/local), `min`, `max`, one column per alternative, `source` |
| `M5_KIND/results/m5_mav.csv` | `alternative`, `MAV` (multi-attribute value), `rank` and the contributions of `Performance`, `Cost` and `Acceptability` |
| `M5_KIND/results/m5_co2_weight_sensitivity.csv` | `CO2_weight` (final weight of CO2 avoided) and the value of each alternative |
| `M5_KIND/results/m5_co2_breakeven_by_price.csv` | gas price, carbon price, C.1 of gas and, for each SMR, the CO2 weight at which it overtakes gas |
| `M5_KIND/results/m5_simplex.csv` | objective weights (`w_performance`, `w_cost`, `w_acceptability`), the value of each alternative, `best` and `best_SMR` |
| `M5_KIND/results/m5_montecarlo.csv` | `alternative`, probability of ranking first among the five alternatives and among the SMRs, mean rank |

Alternatives in M5: `BWRX-300 reference` (NES-1), `BWRX-300 reinforced` (NES-2), `NuScale (IHX)` (NES-3),
`Xe-100` (NES-4), `Gas-fired boilers` (NES-5).
