# Process steam cost with NEST 5.2 (INPRO/IAEA)

This folder computes the levelized cost of the steam that each SMR delivers to the refinery and compares
it with steam from gas-fired boilers. The economic calculation is done by **NEST 5.2's own calculation
engine** (`NestCalculation.class.php`, from the NEST installation), without any modification. NEST is IAEA
software and is not redistributed with this material (see "Locating NEST" below). The results feed KIND
indicator C.1 (folder `M5_KIND`) and Sections 2.6 and 3.4 of the manuscript (Eq. 4, Table 6, Fig. 11).

## How to run (one click)

Double-click **`RUN_NEST.bat`**. It:

1. finds NEST (the `resources\app` folder of the installation) and uses the **PHP 7.4.7 bundled with NEST**;
2. finds Python (Anaconda) and installs `iapws` and `numpy` if they are missing;
3. runs `m4b_steam_cost_nest.py` (a few seconds);
4. copies the two cases into the `project\Storage\admin` folder of NEST, so that they appear on the NEST
   start page. This copy is required by the NEST interface (it only lists cases stored there); the
   official version of the cases is the one in `nest_cases/`, which is the one used in the calculation.

From an Anaconda prompt: `python m4b_steam_cost_nest.py` (with the variables `NEST_PROJECT` and `PHP`
pointing to the `project` folder and to the `php.exe` of NEST, if they are not in the default location).

### Locating NEST

Set `NEST_APP` (the `resources\app` folder of the NEST installation, for `RUN_NEST.bat`) or `NEST_PROJECT`
and `PHP` (for the Python script).

## Viewing the cases in the NEST interface

Open `nest.exe` (NEST folder), choose the case and go to **Results**:

| Case | Rows (plants) | What the LUEC means |
|---|---|---|
| `REDUC_SMR_LUEC` | `BWRX300`, `NuScale`, `Xe100` (INL moderate costs) and the variants `_INLadvanced` and `_INLconservative` | cost of the SMR electricity, US$/MWh (= mills/kWh) |
| `REDUC_heat_cost` | `Gas5_CO2_0` … `Gas20_CO2_100` (gas at US$5/12/20 per MMBtu, CO2 at 0/50/100 US$/t), `Gas12_expensive_boiler`, `Steam_equip`, `Steam_equip_expensive` | cost of **heat**, US$/MWh(th) (see below) |

Values that the interface should show (LUEC, mills/kWh): BWRX300 148.25; NuScale 149.84; Xe100 163.93;
Gas12_CO2_0 47.58; Steam_equip 2.09. Engine check: NEST's demonstration case `Demo-case 2026-09` gives
NPP 85.511; SMR 97.115; Gas 66.135; RES 77.326 through `nest_cli.php`, the same numbers as the NEST
Results page for that case.

## How NEST was used for steam

NEST computes the levelized cost of **electricity** (LUEC = capital + O&M + fuel). For steam, two
adaptations were made, both of input data only:

- **Gas-fired boiler:** FPP type with the **thermal** power and efficiency (efficiency 0.90). The "LUEC"
  is then in US$ per MWh of heat. The same approach is used for the equipment that makes the clean steam
  of the SMR (PST, IHX or back-pressure turbine): FPP without fuel and with efficiency 1.
- **SMR:** the steam cost comes from the electricity that the plant no longer generates (power credit, as
  in Bafana et al., 2026):
  steam cost = LUEC × electricity forgone per tonne + equipment + line (M4).
  Electricity forgone: BWRX-300 0.226 MWh/t; NuScale 0.215; Xe-100 0.252 (heat × efficiency; for the
  Xe-100, minus the work of the back-pressure turbine, 306 kJ/kg). Range ±10 %.

The costs were compared per GJ of heat delivered above the condensate (440 kJ/kg), because each source
delivers steam at a different condition.

## Input data (2026 US$; full sources in the manuscript)

| Item | Value | Source |
|---|---|---|
| SMR costs (OCC; fixed O&M; variable O&M; construction time) | 8,000 US$/kWe (5,500–10,000); 136 (118–216) US$/kW·year; 2.6 (2.2–2.8) US$/MWh; 55 (43–71) months — 2022 US$, ×1.1353 | INL/RPT-24-77048 (2024), 300 MWe SMR |
| Discount rate | 8 % per year, real | EPE/MME, cost parameters of the PDE 2034 |
| Capacity factor; lifetime | 0.93; 60 years | INL; NREL ATB 2024 |
| U3O8; conversion; SWU | 85.00 US$/lb; 64.50 US$/kgU; 200 US$/SWU (spot, 30 June 2026) | Cameco, Q2 2026; Urenco, H1 2026 |
| LWR fabrication; back end | 300 US$/kgU (2021, escalated to 368); 1 US$/MWh | WNA; Nuclear Waste Policy Act fee |
| LWR fuel | 3.81 % (BWRX-300), 45 MWd/kg; NuScale uses the same | Sun and Kurosaki (2025); WNA |
| Xe-100 fuel | HALEU 15.5 %, 163 MWd/kg; total cost calibrated to 12 US$/MWh(th) (10–16) | Bachmann et al. (2021); Novotný et al. (2025) |
| Gas-fired boiler | 50 €/kWt; 1.9 €/kWt·year; 1 €/MWh; efficiency 0.90; 30 years (expensive: 400 €/kW; 4; 3) | Saleh and Skoda (2026); Hallermeyer et al. (2026) |
| Gas; CO2 | 5/12/20 US$/MMBtu (M4); 0/50/100 US$/t (no carbon price in Brazil until ~2031) | M4; IETA (2026) |
| Currency escalation | CPI-U (BLS): 2022→2026 ×1.1353; 2024→2026 ×1.0591; 2024 € = 1.082 US$ | BLS; ECB |

The vendor value for the Xe-100 fuel used by Vanatta et al. (2023), 13 US$/MWh(e) at 2020 prices, was not
used: at 2026 prices the uranium enriched to 15.5 % alone already costs 16 US$/MWh(e) in NEST. The
calibrated TRISO fabrication comes out at ~15,500 US$/kgU (range 10,000–26,500).

## Reference results (gas at US$12/MMBtu, no CO2 price)

| | BWRX-300 (PST) | NuScale (IHX) | Xe-100 (back-pressure turbine) |
|---|---|---|---|
| LUEC (US$/MWh) | 148.3 | 149.8 | 163.9 |
| Steam (US$/t) | 35.2 | 34.1 | 43.4 |
| Delivered heat (US$/GJ), P5–P95 | 14.9 (13.6–18.7) | 13.6 (12.3–17.1) | 16.0 (14.7–20.2) |
| Break-even gas price (US$/MMBtu) | 13.6 | 12.3 | 14.6 |
| Break-even CO2 price with gas at US$12 (US$/t) | 28 | 6 | 44 |

Steam from gas-fired boilers: 5.8 / 13.2 / 21.6 US$/GJ with gas at US$5 / 12 / 20 per MMBtu; each
US$10/t of CO2 adds 0.62 US$/GJ. Full tables in `results/summary_m4b.md`.

## Uncertainty and sensitivity

The uncertainty analysis uses the same function as NEST's **Analysis** page (`getLUECAnalysis`), with 500
samples per SMR (the limit of that page): triangular distributions over the three INL cases (OCC, O&M and
construction time), ±30 % on the uranium, conversion and SWU prices, the Xe-100 fuel range, ±10 % on the
electricity forgone, a line cost from US$2,000 to 5,000/m, and the costs of the steam equipment and of
the boiler varying together. One-parameter cases: discount rate of 5 % and 10 %, lifetime of 30 years and
capacity factor of 0.85.

## Files

- `m4b_steam_cost_nest.py` — builds the cases, runs NEST, computes the steam cost and writes `results/`.
- `nest_cli.php` — calls NEST's `NestCalculation.class.php` from the command line (actions `luec`, `sd`,
  `fom`, `lufc`, `warnings` and `analysis`). It rewrites no formula; it only converts empty text into
  zero, as NEST's PHP 7.4 already does.
- `nest_cases/REDUC_SMR_LUEC` and `nest_cases/REDUC_heat_cost` — the cases, in the format of the
  "Define Case" page (`genData.json`, `basic.json`, `nci.json`, `nbf.json`).
- `results/summary_m4b.md` (summary), `m4b_steam_cost.csv`, `m4b_LUEC_samples.csv` (500 samples per
  SMR) and `m4b_summary.json` (all values; read by M5).
- The demonstration case `Demo-case 2026-09`, used in the engine check, comes with NEST itself
  (folder `project\Storage\admin`).

## Limitations

Generic SMR costs (not vendor costs); a first-of-a-kind (FOAK) plant would cost more. The electricity
forgone is approximated from the plant efficiency, not from a cycle heat balance. NEST was used for the
arithmetic of the levelized cost; it has no heat model of its own.

## Versions

- **2 November 2026, v1** — first version (NEST 5.2 engine; 2026 US$; fuel prices of 30 June 2026).
