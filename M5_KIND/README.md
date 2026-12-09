# Module 5 — integrated assessment in the KIND format (KIND-ET)

`m5_kind.py` combines the results of M1–M4 and the steam cost computed with NEST (folder
`NEST_steam_cost`) in a multi-attribute comparison (MAVT) in the format of the IAEA KIND project,
runs the sensitivity analyses and fills a copy of the official KIND-ET spreadsheet with the data of
the manuscript (`KIND-ET_SMR_refinery.xlsx`). The empty official spreadsheet (IAEA) is neither
modified nor redistributed with this material.

## How to run

Double-click **`RUN_M5.bat`**: it finds Python, installs `iapws` if it is missing and runs the model
(a few seconds). From an Anaconda prompt: `python m5_kind.py`. The new spreadsheet is generated from
the empty IAEA KIND-ET spreadsheet: set the variable `KINDET_TEMPLATE` to its path or copy it into
this folder as `KIND-ET_limpa.xlsx` (or `template.xlsx`). Without the empty spreadsheet, `m5_kind.py` performs all the calculations
and only skips filling the spreadsheet.

Open `KIND-ET_SMR_refinery.xlsx` in Excel: Excel recalculates everything on opening (the workbook is
flagged for full recalculation on load). The delivered copy already contains the calculated values;
if you run the `.bat` again, the regenerated spreadsheet shows its numbers only after being opened in
Excel.

## What was filled in the spreadsheet (only the input cells of the template)

| Sheet | Content |
|---|---|
| Performance table | names of the 5 alternatives (row 1); 8 indicators (rows 2–9) × 5 alternatives; MIN/MAX of the global domains; rows 10–16 marked "–" (unused) |
| Weighting factors | equal weights at each level of the tree (KIND default) |
| Single-attr. value functions | goal (min/max), linear shape, local or global domain |
| Ranking results | titles and formulas of the scores by objective (rows 4–6) and by area (rows 8–13), as the template asks |
| Weights sensitivity | "climate priority" case: objectives 0.25/0.25/0.50; Acceptability areas Environment 2/3, Safety 1/6, Maturity 1/6; Environment indicators A.1/A.2 0.1/0.9 (final weight of CO2 avoided = 0.30) |
| Value function sensitivity | all value functions exponential with exponent −2 (concave) |

The formulas and charts of the template are intact. `fill_kindet.py` does this by editing the cell XML
(opening and saving with openpyxl would delete the charts). The delivered copy also stores, in the
formula cells and chart caches, the values of a copy recalculated in LibreOffice, for viewers that do
not recalculate; this is not needed in Excel, which recalculates on opening.

## Alternatives

| Alternative | Label in the outputs | Description |
|---|---|---|
| NES-1 | BWRX-300 reference | BWRX-300 with PST, reference shielding (light TB; PST building roof/walls 60/60 cm) |
| NES-2 | BWRX-300 reinforced | BWRX-300 with PST, reinforced shielding (TB walls 90 cm + 30 cm concrete roof; PST building roof/walls 90/120 cm) |
| NES-3 | NuScale (IHX) | NuScale US460, process steam via IHX |
| NES-4 | Xe-100 | Xe-100 with back-pressure turbine |
| NES-5 | Gas-fired boilers | natural-gas-fired boilers inside the refinery: the non-nuclear reference, like the "No Nuke" case of the CENESO studies |

Common service: 100 kg/s of process steam split as at Barrancabermeja (51 % at 150 psi, 33 % at
400 psi, 16 % at 600 psi); SMRs at the M3 reference stand-off distance (2.37 km).

## Indicators (values in `results/summary_m5.md`)

| Objective | Area | Indicator | Goal | Value-function domain |
|---|---|---|---|---|
| Performance | Non-electric applications | D.1 Steam served without supplementary firing (% of demand) | max | 0–100 % |
| Performance | Site infrastructure | D.2 Minimum distance from the refinery (km) | min | 0–3.245 km (largest M3 stand-off distance) |
| Performance | Site infrastructure | D.3 Window width, dmax - dmin (km) | max | 0–25 km (largest d_max of M4) |
| Cost | Economics | C.1 Levelized cost of the delivered heat (US$/GJ), computed with NEST | min | 5.85–27.88 US$/GJ (gas steam from US$5/MMBtu without a carbon price to US$20/MMBtu with US$100/t CO2) |
| Acceptability | Environment | A.1 Distance to 0.1 mSv/a of N-16 (km) | min | 0–2.37 km (M3 stand-off distance) |
| Acceptability | Environment | A.2 CO2 avoided (Mt/a) | max | 0–0.438 Mt/a (all the steam) |
| Acceptability | Safety | A.3 Barriers between reactor coolant and refinery steam | max | 1–2 |
| Acceptability | Maturity | A.4 Design and licensing stage (1-5) | max | 1–5 |

The domains are global and anchored to physical limits from the previous modules, so that a small
difference (0.1 US$/GJ, for example) does not become a difference from 0 to 1, as it would with the
default local domain. The case "all domains local" is in the sensitivity analysis.

Conventions and assumptions: the gas-fired boilers get d_min = 0, no N-16 and the best barrier value
(there is no radioactive source); their C.1 is the cost of gas-boiler steam at US$12/MMBtu without a
carbon price; their window uses the d_max of the superheated Xe-100 steam. A.2 assumes a gas-fired
boiler with η = 0.90 and 56.1 kg CO2/GJ (IPCC 2006 default value). The extra concrete of NES-2
(4,800 m³, 11,040 t, from the geometry of the M1 decks) enters C.1 at US$1,500/m³ installed
(assumption; tested from US$800 to 3,000/m³), annualized as the M4 steam line: 0.255 US$/t of steam,
or 0.11 US$/GJ. The C.1 values of the SMRs (generation valued by the power credit + equipment + line
at 2.4 km) come from `NEST_steam_cost/results/m4b_summary.json`; `m5_kind.py` checks the values
hard-coded in the script against this file when the `NEST_steam_cost` folder is alongside (last line
of `summary_m5.md`).

Maturity (status in October 2026; scale: 5 in operation, 4 under construction, 3 design approved or
construction permit under review):

| Alternative | A.4 | Status |
|---|---|---|
| Gas-fired boilers | 5 | in operation |
| BWRX-300 (NES-1, NES-2) | 4 | under construction at Darlington since April 2026; TVA construction permit for Clinch River on 29 September 2026 |
| Xe-100 | 3 | Long Mott construction permit application under review, final safety evaluation expected in November 2026 |
| NuScale US460 | 3 | standard design approval in May 2025, no construction application |

Indicator considered but not used: "overpressure margin at the chosen distance" (all nuclear
alternatives sit at the same d_min, so the indicator does not discriminate).

Sensitivity analyses (sections S1–S5 of `m5_kind.py`): S1, weight of CO2 avoided from 0 to 100 % in
steps of 0.5 % (other weights rescaled), with the break-even weight of each SMR against gas, also for
other gas and carbon prices; S2, the 231 objective-weight combinations of the simplex with step 0.05;
S3, 20,000 random weight sets, Dirichlet(1) at each level of the tree (seed 20261101); S4,
exponential value functions (p = −2 and +2) and all domains local; S5, data variants (gas and carbon
prices, INL cost cases of the SMRs, NuScale with compression, Xe-100 with a construction permit, gas
with 1 barrier, concrete cost, SMR structures designed for 20.7 kPa).

## Results (equal weights)

Gas-fired boilers 0.788; NuScale (IHX) 0.606; BWRX-300 reinforced 0.585; BWRX-300 reference 0.581;
Xe-100 0.567. Gas ranks first in all 231 combinations of objective weights and in 92 % of 20,000
random weight sets. The SMRs overtake gas when CO2 avoided weighs 22.7 % (Xe-100), 24.2 % (BWRX-300
reinforced), 24.6 % (BWRX-300 reference) or 30.8 % (NuScale) of the total; with gas at US$20/MMBtu
this weight falls to 13.5–14.9 %, and with CO2 at US$100/t to 16.2–19.7 %; with gas at US$5/MMBtu it
rises to 29–41 %. In cost, SMR steam is 3–21 % more expensive than gas steam at US$12/MMBtu, so C.1
hardly separates the alternatives. There is no robust winner among the SMRs (NuScale is the first
SMR in 49 % of the draws, Xe-100 in 24 %, BWRX-300 reinforced in 17 % and BWRX-300 reference in
11 %). The extra shielding costs less than 1 % of the steam cost and leaves BWRX-300 reinforced
practically tied with the reference (ahead in 63 % of the draws, because A.1 rewards the shorter
N-16 distance, which has no effect at the 2.37 km stand-off distance from the refinery).

## Outputs in `results/`

| File | Content |
|---|---|
| `summary_m5.md` | all the tables |
| `m5_performance_table.csv` | performance table: `objective`, `area`, `indicator`, `abbr`, `goal`, `domain` (global or local), `min` and `max` of the domain, value of each alternative, `source` |
| `m5_mav.csv` | `alternative`, `MAV` (multi-attribute value), `rank`, contributions of `Performance`, `Cost` and `Acceptability` |
| `m5_co2_weight_sensitivity.csv` | `CO2_weight` (final weight of CO2 avoided, 0–1) and the MAV of each alternative |
| `m5_co2_breakeven_by_price.csv` | break-even CO2 weight by gas and carbon price: gas price (US$/MMBtu), carbon price (US$/t), C.1 of gas (US$/GJ) and the CO2 weight at which each SMR overtakes gas |
| `m5_simplex.csv` | objective weights `w_performance`, `w_cost`, `w_acceptability`, MAV of each alternative, `best` and `best_SMR` |
| `m5_montecarlo.csv` | `alternative`, `P(first of 5)`, `P(first among SMRs)`, `mean rank` (20,000 draws) |
| `figures/M5_ranking.png` | MAV by objective, equal weights |
| `figures/M5_co2_weight.png` | MAV versus the weight of CO2 avoided, with the break-even points |

The filled spreadsheet `KIND-ET_SMR_refinery.xlsx` is written in the module folder.

## Limitations

- The SMR costs are generic (INL meta-analysis), not vendor data; the risk of gas-price volatility is
  not included (only price scenarios).
- D.1 and A.2 move together among the SMRs (the one that serves more headers avoids more CO2).
- The maturity scale and the barrier convention for gas are judgments; variants were tested.

## Sources

- IAEA, KIND-ET and its User Instructions (2017); NG-T-3.20 (2019); TECDOC-2027 (CENESO) — IAEA
  documents, not redistributed with this material.
- ANS Nuclear News, 5 June 2026 — Darlington BWRX-300.
  https://www.ans.org/news/2026-06-05/article-8047/north-american-construction-is-back-smaller-and-faster-at-opgs-darlington/
- ANS Nuclear News, 29 September 2026 — Clinch River construction permit.
  https://www.ans.org/news/2026-09-29/article-8445/tva-receives-construction-permit-for-clinch-river/
- US NRC, news release 26-054 (18 May 2026) and the Long Mott project page.
  https://www.nrc.gov/sites/default/files/cdn/doc-collection-news/2026/26-054.pdf ·
  https://www.nrc.gov/reactors/new-reactors/advanced/who-were-working-with/applicant-projects/long-mott
- US NRC, news release 25-033 (29 May 2025) — standard design approval of the NuScale US460.
  https://www.nrc.gov/cdn/doc-collection-news/2025/25-033.pdf
- The Motley Fool, 7 October 2026 — no construction application with the US460.
  https://www.fool.com/investing/2026/10/07/regulators-cleared-a-small-modular-reactor-for-construction-it-isn-t-a-nuscale-design/
- M1–M4 of this work (folders `M1_M2_N16_dose_MCNP`, `M3_refinery_hazards`, `M4_steam_transport`) and
  the steam cost with NEST 5.2 (folder `NEST_steam_cost`, sources in its `README.md`).

## Version history

- **2 November 2026, v2** — C.1 becomes the levelized cost of the delivered heat (US$/GJ), computed
  with the NEST 5.2 engine; new variants of gas price, carbon price and SMR costs (INL); break-even CO2
  weight by price scenario.
