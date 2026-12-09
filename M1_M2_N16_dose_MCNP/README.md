# Modules 1 and 2 — N-16 dose of a cogeneration BWR SMR next to a refinery (MCNP6.3)

Simulation package of modules M1 and M2 of the manuscript (the N-16 side of the SMR–refinery co-location
window). M2 (`tools/source_term.py`) computes the N-16 inventory of the steam cycle of a direct-cycle BWR SMR
(reference BWRX-300); M1 transports its photons with MCNP6.3 and gives the H\*(10) dose (direct + skyshine) at the
refinery receptors as a function of distance and shielding. The model includes the **process steam transformer
(PST)**, the reboiler that separates the nuclear steam from the steam delivered to the refinery, which is a new
N-16 source specific to cogeneration.

## Use in the manuscript

| Manuscript | Content | Files |
|---|---|---|
| Sec. 2.2, Eq. (1), Table 2, Figs. 4a and 7a | N-16 inventory of the steam cycle (M2) | `tools/source_term.py` → `results/inventories.csv` |
| Sec. 2.3, Figs. 5–6 | MCNP6.3 geometry, materials, sources and detectors (M1) | `tools/generate_decks.py` → `decks/`; `tools/plot_model.py` draws the plans and sections of the model in the same way as Fig. 6 |
| Sec. 2.3, verification | open-field point source against the analytical solution; geometry check | case `V1_open_point` → `results/summary.md`, `results/figures/V1_verification.png`; `tools/check_geometry.py` |
| Sec. 2.3, Eq. (2); Sec. 3.1; Figs. 7b and 8; Table 3 | response functions, annual doses, distances to the dose criteria | `runs/prod/*/*.m` → `tools/postprocess.py` → `results/` |

The distances of Table 3 are the rows of `results/dmin_table.csv` with `line = +y`, `occupancy = full`,
`chem = NWC`, `c0 = central` and `f_cog = 0.4` (the repository README gives the `turbine_cfg` and `pst_cfg` of
each row).

## Contents

```
M1_M2_N16_dose_MCNP/
├── README.md
├── RUN_ALL.bat             one-click launcher of the campaign (Windows)
├── PLOT_GEOMETRY.bat       opens the MCNP interactive plotter on the reference deck
├── tools/                  Python scripts (table below)
├── decks/prod/             29 production decks (28 N-16 cases + V1_open_point)
├── decks/geotest/          17 geometry-test decks (VOID), one per geometry variant
├── decks/case_list.json    case metadata, receptor coordinates, photons per decay
├── runs/prod/<case>/       production runs as run: deck, MCTAL, output, console, DONE
├── runs/campaign_log.txt   campaign log
└── results/                tables, summary.md and figures/
```

| File | Purpose |
|---|---|
| `tools/generate_decks.py` | writes the MCNP6.3 decks (`MODE P`) and `decks/case_list.json` from the geometry, materials, N-16 lines, ICRP-74 coefficients, receptors and cases defined at the top of the file; `--nps` sets the NPS written in the decks (default 3×10⁸) |
| `tools/source_term.py` | M2: N-16 activity held by each steam component for each water chemistry, c<sub>0</sub> and cogeneration fraction; run alone, it prints the inventories |
| `tools/run_campaign.py` | campaign driver called by `RUN_ALL.bat`: geometry tests, pilot and production runs, post-processing (options below) |
| `tools/mctal_reader.py` | reads MCTAL files (point-detector totals, uncollided parts and spectra); run alone, it lists the tallies of a MCTAL file |
| `tools/postprocess.py` | reads the MCTAL files and writes `results/`: response functions, inventories, annual doses, minimum distances, `summary.md` and figures |
| `tools/check_geometry.py` | independent geometry check without MCNP: samples points and verifies that each point of the world lies in exactly one cell (no gap, no overlap), that the sampled source points fall in the source cell and that the detectors lie in the outside air |
| `tools/plot_model.py` | plans and sections drawn by evaluating the cells of a deck on a grid, as the MCNP plotter does (default deck `decks/prod/P_PST_Rp60_Wp60.i`; output `results/figures/M1_geometry.png`) |
| `PLOT_GEOMETRY.bat` | copies `decks/prod/T_HP_Rv60.i` to `runs/plot/` and opens it in the MCNP interactive plotter; suggested plotter commands are listed in the file |

## How to run (one click)

Requirements: Python ≥ 3.10 with numpy and matplotlib; MCNP6.3 and its data libraries only to re-run the transport
(`postprocess.py`, `check_geometry.py` and `plot_model.py` do not need MCNP).

1. Double-click **`RUN_ALL.bat`**. It finds MCNP (`mcnp6` on the PATH, `C:\mcnp6\mcnp-6.3.0-Windows\bin\mcnp6.exe`
   or `C:\MCNP630\...`; otherwise edit `MCNP_EXE` at the top of the file), the data libraries (`DATAPATH`) and
   Python (Anaconda/Miniconda).
2. It runs, in this order and without intervention:
   - **Step 0 — geometry tests** (`VOID` decks, seconds each). If any particle is lost, the campaign stops and
     reports it.
   - **Step 1 — pilot run** of each case (2×10⁶ histories): measures the speed and the relative error.
   - **Step 2 — production run**: the NPS is chosen to bring the relative error at the decisive receptors (+y
     line at 100, 200, 300 and 500 m) to **5 %**, with a floor of **2×10⁷ histories** (the same as the cases
     already run) and a cap of **60 min** per case. The cap uses the real speed measured in the cases already
     completed.
   - **Step 3 — post-processing** after each case: `results/` always holds what has already run.
3. Always with `tasks 20`. The campaign can be closed and started again: completed cases are skipped and an
   interrupted case is redone from scratch. Order: first the **cases without a production run** (essential cases
   first), then the **refinements** — completed cases with fewer than 2×10⁷ histories, run again with more (same
   seed: the first histories repeat and the result only improves). The old result leaves `runs/prod` only when the
   new one finishes (it goes to `runs/_substituidos`, the superseded runs). Log in `runs/campaign_log.txt` (at the
   start it shows what is left and the time estimate). While it runs, the script asks Windows not to sleep; pause
   Windows Update before leaving the PC unattended.
4. **Run one campaign at a time on a PC.** Two copies of the folder running the same cases repeat exactly the same
   histories (same seed) and share the CPU. To use two windows, split the cases:
   `python tools/run_campaign.py --only P_PST` in one and `--only T_` in the other.

Without Python, the `.bat` runs the decks in sequence with the fixed NPS written in them (3×10⁸) and leaves the
outputs in `runs/simple/` (`postprocess.py` reads them later).

Cases with a `DONE` file in `runs/prod` are not run again: to repeat the whole transport, rename `runs/prod` first
(or use `--redo`).

Useful commands (Anaconda prompt, in this folder):

```
python tools/postprocess.py                                 # tables, summary.md and figures from the MCTAL files
python tools/run_campaign.py --only P_PST --max-min 90      # PST cases only, longer runs
python tools/run_campaign.py --essential-only               # the 11 essential cases only
python tools/run_campaign.py --no-refine                    # only the cases without a production run
python tools/run_campaign.py --post-only                    # post-processing only (tables and figures)
python tools/check_geometry.py --all                        # independent geometry check of every deck
python tools/check_geometry.py decks/prod/T_HP_Rv60.i       # one deck (--n sets the number of points)
python tools/generate_decks.py                              # regenerates the decks after a parameter change
python tools/plot_model.py                                  # geometry sections read from the deck
python tools/source_term.py                                 # N-16 inventories (M2) for f = 0, 0.2, 0.4 and 0.6
```

`postprocess.py`, `run_campaign.py`, `generate_decks.py` and `plot_model.py` write into this folder (`results/`,
`runs/`, `decks/`) and overwrite the delivered files.

Options of `run_campaign.py` (`--help`):

| Option | Default | Meaning |
|---|---|---|
| `--mcnp` | `MCNP_EXE` environment variable, else `mcnp6` on the PATH or the usual install folders | MCNP executable |
| `--tasks` | 20 | MCNP threads |
| `--target-err` | 0.05 | target relative error at the decisive receptors |
| `--min-nps` | 2e7 | floor on the histories of a production run |
| `--max-min` | 60 | cap on the wall time of a production run (min) |
| `--min-min` | 5 | floor on the wall time of a production run (min) |
| `--target-min` | 15 | wall time per case when no pilot error is available (min) |
| `--pilot-nps` | 2e6 | histories of the pilot runs |
| `--safety` | 1.3 | factor on the NPS estimated from the pilot error |
| `--only` | `*` | case filter (glob; `P_PST` selects every case whose name starts with it) |
| `--essential-only` | — | only the 11 essential cases |
| `--skip-geotest` | — | skips the geometry tests |
| `--redo` | — | runs the geometry tests and the selected cases again, even if completed |
| `--no-refine` | — | does not rerun completed cases below the NPS floor |
| `--post-only` | — | post-processing only (no MCNP needed) |
| `--keep-runtpe` | — | keeps the RUNTPE files (`.r`), deleted by default |

## What each case computes

Each deck has **one source** (one component) and 32 F5 point detectors with the ICRP-74 DE/DF. The result is the
dose per source photon; the post-processing converts it to **µSv/h per GBq of N-16** (×0.7312 photons per decay)
and only then multiplies it by the N-16 inventory of each component (`tools/source_term.py`). The uncertainty of
the source term (water chemistry, transit times, cogeneration fraction) is thus kept apart from the transport and
can be swept without running MCNP again.

| Group | Cases | What varies |
|---|---|---|
| Verification | `V1_open_point` | 6.129 MeV point source in open field (uncollided result compared with the analytical solution) |
| HP turbine | `T_HP_Rv00/30/60/90`, `T_HP_Rv60_Wv60/120`, `T_HP_Rv00_roofH` | roof and walls of the N-16 cavity; TB roof |
| MSR | `T_MSR_Rv00/30/60/90`, `T_MSR_Rv00_roofH` | same |
| Main steam lines | `T_MSL_Rv00/30/60/90` | same |
| LP turbine | `T_LP_roofL`, `T_LP_roofH` | light TB roof (1 cm steel) or 30 cm of concrete |
| PST | `P_PST_Rp30/60/90_Wp60`, `P_PST_Rp60_Wp30/90`, `P_PST_Rp90_Wp120`, `P_PST_Rp120_Wp120` | roof (Rp) and walls (Wp) of the PST building |
| Sensitivity | `T_LP_rho030` | LP turbine interior at 0.30 g/cm³ (ref. 0.102): self-shielding of the dominant term |
| | `T_LP_TB90_roofH` | LP turbine with TB walls of 90 cm + roof of 30 cm (heavier TB) |
| | `P_PST_rho065` | PST tube bundle at 0.65 g/cm³ (ref. 1.30): self-shielding of the PST |

Rv, Wv (N-16 cavity roof and walls) and Rp, Wp (PST building roof and walls) are concrete thicknesses in cm
(`Rv00`: cavity without roof). Reference shielding (`T_*_Rv60`, `T_LP_roofL`, `P_PST_Rp60_Wp60`): TB walls 30 cm
with the light roof, N-16 cavity roof 60 cm and walls 90 cm, PST building roof and walls 60 cm.

Essential cases (run first): `V1`, `T_HP_Rv00/60`, `T_MSR_Rv00/60`, `T_MSL_Rv60`, `T_LP_roofL`,
`P_PST_Rp60_Wp60`, `P_PST_Rp30_Wp60`, `P_PST_Rp90_Wp120`, `P_PST_Rp120_Wp120`.

**Receptors** (1 m above ground unless noted): +y line (refinery side) from 25 to 1,500 m from the face of the PST
building (`Y+0025`…`Y+1500`); −y and +x lines, 8 distances from 25 to 1,000 m from the TB wall (`Y-…`, `X+…`);
4 receptors at 30 m height (platforms of refinery towers) on the +y line (`E+0100`…`E+0500`). Spectra (F15) at
5 points of the +y line (50, 100, 200, 500 and 1,000 m).

## Physical model (summary)

- Generic representative geometry (not an actual design): turbine building (TB) 70 × 35 × 28 m with walls of
  30 cm of concrete; shielded N-16 cavity with the HP turbine, 2 MSRs and 2 main steam lines; LP turbine and
  generator in the turbine hall; PST building (24 × 12 × 10 m inside) on the refinery side.
- Source: N-16 gamma lines (ENSDF; 6.129 MeV 67 %, 7.115 MeV 4.9 % ...), uniform in the fluid volume of each
  component. Beta bremsstrahlung and N-17 neglected.
- Materials: NIST concrete 2.30 g/cm³, dry air 1.205 mg/cm³, soil 1.6 g/cm³, homogenized interiors (Fe + steam).
  World: cylinder of 2.5 km radius and 1.5 km height.
- Default photoatomic data of the local `xsdir` (elemental ZAIDs, no suffix); photon cut-off 20 keV;
  `RAND GEN=2` with the default seed.
- N-16 source term (M2): steady-state plug flow from the reactor vessel. A component that receives the mass flow m
  at an age t and holds it for a residence time τ contains A = m c<sub>0</sub> exp(−λt) [1 − exp(−λτ)] / λ
  (half-life 7.13 s). A fraction f of the main steam goes to the PST and 1 − f to the turbine. Reference values
  (BWRX-300, constants at the top of `source_term.py` with their sources): 870 MWt and 488 kg/s of steam;
  c<sub>0</sub> = 0.9 MBq/g with normal water chemistry (NWC; range 0.5–1.5 MBq/g, anchored on the ABWR DCD and on
  measurements at J.A. FitzPatrick), multiplied by 1.5 for OLNC and by 5 for HWC; transit time of 1.5 s to the TB
  and 2.0 s to the PST; 116 kg of steam in the main steam lines inside the TB and 230 kg in the HP turbine;
  residence of 2.5 s in the MSRs, 1.2 s in the crossaround and LP turbine, and 60 s in the PST, where the steam
  condenses and practically all the N-16 that enters decays.

## Results (`results/`, written by `postprocess.py`)

| File | Content |
|---|---|
| `response_functions.csv` | H\*(10) rate per unit N-16 activity (µSv/h per GBq) of each case at each receptor, with its relative error, and the uncollided part |
| `inventories.csv` | N-16 activity (GBq) of MSL, HP, MSR, LP and PST for each water chemistry (`NWC`, `OLNC`, `HWC`), c<sub>0</sub> (`low`, `central`, `high` = 0.5, 0.9, 1.5 MBq/g) and `f_cog` (0, 0.2, 0.4, 0.6) |
| `dose_scenarios.csv` | dose rate (µSv/h) and annual dose (mSv/a; capacity factor 0.93) at each receptor for every `turbine_cfg` × `pst_cfg` × chemistry × c<sub>0</sub> × `f_cog` × `occupancy` (`full`, 8,760 h/a; `worker`, 2,000 h/a) |
| `dmin_table.csv` | distance (m) along each line (+y, −y, +x) beyond which the annual dose stays below 1, 0.3, 0.1 and 0.01 mSv/a (log–log interpolation between receptors); in `dmin_m_text`, "<25" lies below the first receptor and ">1500" or ">1000" beyond the last (`dmin_m` = 0 or inf) |
| `summary.md` | histories per case, V1 verification, response functions on the +y line, minimum distances (NWC, central c<sub>0</sub>, full occupancy) and shielding sensitivity ratios |
| `figures/` | `R1`–`R4` (response functions and shielding effects), `S1` (inventory), `D1` (annual dose versus distance), `D2` (minimum distance versus f), `SP_*` (spectra), `V1_verification`; `M1_geometry` is written by `plot_model.py` |

`turbine_cfg` combines the cases of the turbine-side sources: `Rv00`, `Rv30`, `Rv60`, `Rv90` (N-16 cavity roof,
light TB roof); `Rv00+TBroof30` (cavity without roof, TB roof of 30 cm concrete); `Rv60+LP0.30` (LP turbine
interior at 0.30 g/cm³); `Rv60+TB90+TBroof30` (heavier TB, walls 90 cm + roof 30 cm: only the LP turbine was
recomputed, while HP, MSR and MSL keep the reference TB, which is conservative). `pst_cfg` gives the PST building
(`Rp60/Wp60` etc.; `Rp60/Wp60 rho0.65`: tube bundle at 0.65 g/cm³); at f = 0 the PST holds no N-16.

## Run records included in this material

`runs/prod/<case>/` holds, for each of the 29 cases, the deck actually run (`.i`, identical to the one in
`decks/prod` except for the NPS), the MCTAL (`.m`, read by `postprocess.py`), the full MCNP output (`.o`, with the
10 statistical checks of the tallies), the console (`.console.txt`) and the `DONE` marker (`nps=` histories and
`wall_s=` wall time in seconds; in `T_HP_Rv00` and `T_HP_Rv60` also `fonte=MCNP_N16_coloc_v2`, the campaign the run
came from). `runs/campaign_log.txt` is the record of the campaign (geometry tests, pilots, NPS chosen for each case
and merge of the campaigns). The pilots, the geometry tests and the superseded runs are not included: they use the
same seed and their histories are subsets of those of the production runs. To redo only the tables and figures
from the MCTAL files (without MCNP): `python tools/postprocess.py`.

These records are in Portuguese: the titles and comment cards of the decks
(written by `generate_decks.py`, kept unchanged so that the decks regenerate identically), the MCNP outputs that
echo them, and the lines of `runs/campaign_log.txt` written up to 31 October 2026 (`PILOTO` pilot, `PRODUCAO`
production, `REFINO` refinement, `MESCLA` merge, `erro`/`alvo` error/target, `piso`/`teto` floor/cap, `historias`
histories; the paths refer to the original folder `MCNP_N16_coloc`). Lines added by later runs of
`run_campaign.py` are in English.

## Versions

- **31 October 2026, v3.1** — merge of the two campaigns of 30–31 October (`MCNP_N16_coloc`, script v2, and
  `MCNP_N16_coloc_v2`, script v3, which ran at the same time on the same PC). Since the decks and the seed are the
  same, the histories are identical (pilots checked bit for bit) and the runs cannot be added: for each case the
  run with more histories was kept. From `_v2` came `T_HP_Rv00`, `T_HP_Rv60`, `T_LP_roofH` and 6 PST cases; the
  superseded runs (fewer histories, same seed) are not part of this material. New: refinements (cases below
  2×10⁷ histories) and real speed measured only in the current session.
- **31 October 2026, v3** — skips the 18 completed cases and redoes the interrupted
  `T_LP_roofH`; NPS driven by the precision (5 % error at the decisive receptors), floor of 2×10⁷ histories and
  cap of 60 min corrected by the measured real speed; essential cases first; post-processing after each case;
  Windows does not sleep while the campaign runs; RUNTPE of the pilots deleted (saves ~250 MB); 3 new sensitivity
  cases (LP turbine and PST) at the end of the queue; figure R4 and sensitivity table in `summary.md`. The decks of
  the 26 original cases did not change (byte for byte).
- **30 October 2026, v2** — the geometry test uses an F1 tally (the F4 required the volume of the turbine hall,
  which MCNP does not compute, and stopped with a fatal error); generator and LP turbine interior with their own
  materials (no warning about a material with two densities); `RAND GEN=2` in the production decks (63-bit
  generator, long period for high NPS); the campaign stops if the first pilot fails and warns at the start if
  numpy/matplotlib are missing.
