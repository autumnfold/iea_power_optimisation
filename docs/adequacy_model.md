# Adequacy model: specification and function map

Implementation plan approved by the owner on 2026-11-06, with eight clarifications (D24 in `PROJECT_STATE.md`). The check protocol behind it is `docs/check_protocol_v6.md` (frozen, D20). This file states **what the code computes**. It contains no proofs. Where a property is claimed (for example that water-filling is optimal), the claim is checked numerically by the tests listed in section 10. A proof for the report is the owner's to write (D5).

## 1. Scope: what this model is and is not

This is a **simplified, deterministic, domestic adequacy assessment**. For each month it asks whether French domestic supply could have met French demand, half-hour by half-hour, if France had been a closed system (D20).

It does **not** model:
- unit commitment, minimum stable generation or ramping;
- operating reserves or margins;
- internal transmission constraints;
- interconnector availability (exchanges are excluded from every scenario);
- the probability of outages. The model is deterministic and gives no loss-of-load expectation, so any comparison with France's 3-hours-per-year standard is an analogy only.

The Shapley shares decompose the change in **modelled** unmet energy and peak shortfall between modelled 2019 (A1) and modelled 2022 (A4). They are not estimates of real-world causes (v6, section 1).

## 2. Data and notation

Source: éCO2mix national definitive data, ODRÉ CSV export, one file per year (`src/adequacy/data.py`). The files are only read; the clock-change treatment (section 2.1) is applied in the loader. Each retained row is one measured half-hour, $\Delta t = 0.5$ h. Power is in MW and energy in MWh, and outputs are in GW and GWh. Months and days are Paris local calendar months and days.

| Symbol | Column | Driver |
|---|---|---|
| $C_t$ | `consommation` | D |
| $W_t$, $S_t$ | `eolien`, `solaire` | D |
| $R_t$ | `hydraulique_fil_eau_eclusee` (run-of-river and pondage) | D |
| $B_t$ | `bioenergies` | D |
| $\ell^{\text{obs}}_t$ | `hydraulique_lacs` (lakes) | D, through the monthly budget |
| $g^{\text{obs}}_t$ | `hydraulique_step_turbinage` (pumped-storage generation) | D |
| $p_t = -$`pompage` $\ge 0$ | pumping (`pompage` $\le 0$ is checked on load) | D |
| $G^{\text{nuc}}_t$, $G^{\text{gas}}_t$, $G^{\text{coal}}_t$, $G^{\text{oil}}_t$ | `nucleaire`, `gaz`, `charbon`, `fioul` | A, only through the availability cases |
| $X_t$ | `ech_physiques`: net physical imports, import-positive | none: comparison only |

The loader stops, rather than repairing, if:
- a required column is missing;
- a half-hour measurement is missing (it is never dropped silently);
- a quarter-hour row holds a value;
- a timestamp disagrees with its Paris label;
- `pompage` > 0;
- the measurements do not cover the exact UTC grid (section 2.1).

### 2.1 Clock changes (D26)

**How the files are laid out.**
- **RTE's format has a fixed number of rows per day.** The éCO2mix specification (V2, October 2012) gives each day 96 quarter-hour rows ("Quelle que soit la nature des informations publiées, le format du fichier est invariant"). Definitive data fill only the half-hours, so every local day has 48 labels (`date`, `heure`). A real spring clock-change day has 46 half-hours and an autumn one has 50, so neither fits.
- **Spring.** The labels 02:00 and 02:30 do not exist in Paris time. ODRÉ stamps them (`date_heure`) at the 03:00 and 03:30 instants, which already have their own rows. In the owner's files (checked 2026-11-07) all four such rows copy a genuine row of the same night:
  - 2022: 02:00 and 02:30 copy 03:00 and 03:30;
  - 2019: 02:00 copies 03:00, but 02:30 copies **01:30**, so it differs from the 03:30 row that shares its instant.

  RTE's own 2011 and 2012 daily files fill the missing hour with copies in the same way. An independent project reports the same ODRÉ pattern for 2023–2025.
- **Autumn.** The repeated hour (labels 02:00 and 02:30) is given once, so two real half-hours of the 25-hour day have no row. ODRÉ stamps the two rows as the second (winter-time) pass. Which pass was actually measured is not documented.

**Policy, applied in `data.load_year`.**
1. **Rows whose Paris label does not exist are removed.** They are not measurements. Each one is listed, with the genuine rows it is identical to and the row that shares its instant.
2. **Rows whose label is repeated in Paris time but appear once are kept unchanged,** values and timestamps, and flagged `dst_pass_uncertain`. Their pass is an explicit uncertainty.
3. **The half-hours of the repeated hour that have no row are listed as missing.** They are not imputed.
4. **The remaining measurements must equal the exact UTC grid of the Paris year** (17,520 instants for 2019 and 2022). There is one tolerance: one missing instant inside the repeated autumn hour for each repeated label that appears once. Any other gap, duplicate, off-grid timestamp or label/timestamp disagreement stops the load.

Downstream:
- the half-hourly availability check (section 7) leaves out the flagged rows;
- the monthly model is not affected by their timestamp, because it does not depend on the order of half-hours within a month.

**Autumn pass: hypothesis withdrawn, ambiguity not resolved (D29).** A hypothesis that the 2019 02:00 row is the first pass (00:00 UTC) was proposed from series continuity on 2026-11-07. It was withdrawn on 2026-11-27 for lack of evidence. RTE's hourly French load on ENTSO-E (UTC; downloaded by the owner on 2026-11-27) gives the following:
- **2019:** like éCO2mix, it has **no value for 00:00–01:00 UTC** that night, and one for 01:00–02:00 UTC. So RTE's own UTC data place that night's single repeated hour at the second pass, as the published timestamp does.
- **2022:** it has both passes. The missing half-hours in éCO2mix come from éCO2mix's 48-rows-per-day format.
- **The values cannot decide the pass.** ENTSO-E's French load runs 0.7–3.8 GW below éCO2mix consumption at those hours, with an offset that changes from hour to hour, and it is hourly. Neither reading fits clearly.

This **does not prove** that the second-pass placement is physically correct. **The published timestamps are kept, the rows stay flagged `dst_pass_uncertain`, and the question is closed for now** as not resolvable with the public data at hand. It does not affect the results: the monthly model does not depend on the order of half-hours, and the flagged rows are left out of the half-hourly availability check.

**Audit.** `load_year` returns, with the data, an audit listing every removed row, flagged row and missing half-hour. `run` writes it to `data_audit.csv`.

**Before-and-after comparison.** `python -m src.adequacy.compare_dst` (the same options as `run`) runs everything twice:
- once with the spring rows kept, as published (`load_year(..., apply_dst_policy=False)`, which exists for this comparison only);
- once under the policy.

It writes `dst_comparison.csv` with absolute and relative differences for:
- annual energies and monthly hydro budgets;
- $U$, $P$ and hours short per scenario;
- $U$ per month;
- the Shapley table.

## 3. Driver D: net demand and hydro

**Net demand** (`inputs.demand_side`):

$$N^{\text{base}}_t = C_t - W_t - S_t - R_t - B_t - (g^{\text{obs}}_t - p_t), \qquad N^{\text{flex}}_t = C_t - W_t - S_t - R_t - B_t + p_t.$$

- **Baseline (D19):** the observed net pumped-storage profile is part of net demand.
- **Flexible:** historical pumped-storage generation $g^{\text{obs}}_t$ is **not** subtracted. It is replaced by a decision variable (section 5). Observed pumping stays as load at its observed times. Hence $N^{\text{flex}}_t = N^{\text{base}}_t + g^{\text{obs}}_t$, and nothing is counted twice.

**Monthly budgets** (`inputs.monthly_budgets`): $E^{L}_m = \Delta t \sum_{t \in m} \ell^{\text{obs}}_t$ (lakes) and $E^{T}_m = \Delta t \sum_{t \in m} g^{\text{obs}}_t$ (pumped-storage generation). Water cannot move between months.

**Hydro power limits** $K^{L}$ (lakes) and $K^{T}$ (pumped-storage generation) (`inputs.hydro_capacity`):
- installed capacity, when it is sourced for both years in `inputs/capacities.csv`, taken from the driver-D year (v6, section 2);
- otherwise the highest observed output over both years, the same value in each year. This is an **observed-output proxy: a lower bound on the installed capacity, not the installed capacity.** Every output carries this label.

## 4. Driver A: conventional availability (nuclear and fossil, grouped, D16)

Driver A gives a constant $K_m$ (MW) for each month. Its contribution must not be read as the effect of nuclear availability alone.

### 4.1 Reconstructed availability (ENTSO-E, when available)

The input is a half-hourly series per technology (`inputs.load_availability`). It is matched to éCO2mix rows on the same UTC half-hour (`inputs.align_availability`). Technologies are summed **first**: $a_t = a^{\text{nuc}}_t + a^{\text{gas}}_t + a^{\text{coal}}_t + a^{\text{oil}}_t$. Then (`inputs.aggregate_availability`):

- **Baseline, monthly mean:** $K_m = \dfrac{1}{|m|} \sum_{t \in m} a_t$.
- **Sensitivity, lowest daily mean:** $K^{\text{low}}_m = \min_{d \in m} \dfrac{1}{|d|} \sum_{t \in d} a_t$.
  - $d$ runs over the local calendar days of month $m$.
  - $|d|$ is the number of half-hours present on day $d$ (46 or 50 on clock-change days).
  - Summing per-technology minima instead would give a value at or below this one, combining days that may never have coincided (v6, section 4.1).
- **Sensitivity, half-hourly:** $K_t = a_t$. This applies to **A1 and A4 only**, because a 2022 half-hour cannot be paired with a 2019 one. Comparing it with the monthly-mean result measures the effect of monthly aggregation.

**The reconstruction** (v6, section 6; `python -m src.adequacy.entsoe_availability --year Y`) builds this series from the downloaded files. The rules R1–R5 were approved by the owner on 2026-11-30 (D30). Each step below notes what the 2019 and 2022 sample showed.

1. **Unit list.** The production units and their net capacity $P_u$ for year $Y$ come from the installed capacity per unit (A71). The file for year $Y$ also holds year $Y-1$, so the period starting on 1 January (Paris) is selected. Outage events for units not in the list are ignored and counted in the audit (2022 sample: Cordemais 3 oil, a closed unit).
   - **R3 (approved for diagnostic runs only):** the file has **no commissioning or decommissioning dates**, so a listed unit counts for the whole year.
   - The audit lists the units this rule may get wrong, to investigate before any final result: units new in $Y$, units gone since $Y-1$, capacity changes, and units listed at 0 MW. In the 2022 sample, four gas units are new, including Landivisiau, which RTE dates from 2022-03-31. Every output is therefore labelled *diagnostic*.
2. **Cleaning.** For each event (`mRID`), only the highest `revisionNumber` is kept. If that revision is cancelled (A09) or withdrawn (A13), the event is dropped. The monthly pages overlap, so identical copies are merged; two different copies of the same revision stop the run. Some 2019 records (SPEM pointe, a unit not in the 2019 list) give no production type, unit name or nominal power. The type and name are optional, because the unit list decides the technology for every record; the audit counts incomplete records (`incomplete_records`). A generation-unit record of a **listed** unit without a nominal power stops the run, because no default for $P_g$ would be safe. A document that cannot be read stops the run with its file and document named.
3. **Availability per production unit, on a 1-minute grid.** Each event gives a step curve $\text{avail}_e(t)$ (curveType A03: a point holds until the next one).
   - Outages are reported per **generation unit** $g$ (A80) or per production unit (A77), but capacities per **production unit** $u$. A production unit can contain several generation units: DK6 has two gas turbines and two steam turbines.
   - **R1 (approved):** v6 step 3 applied to $u$ would set all of DK6 to zero when one 167 MW turbine trips. Instead, each generation unit has a shortfall $s_g(t) = \max_{e} \max(0,\ P_g - \text{avail}_e(t))$ over its active events, with $P_g$ the event's nominal power. Then
     $$a_u(t) = \operatorname{clip}_{[0, P_u]}\Big(\min\big(P_u - \textstyle\sum_g s_g(t),\ \min_{e \in A77(u)} \text{avail}_e(t)\big)\Big).$$
   - Within one machine, the largest shortfall applies, because overlapping reports describe the same machine. Across machines, shortfalls add up. For a single machine with $P_g = P_u$, this equals v6 step 3.
   - The audit lists every unit whose nominal powers differ from $P_u$ by more than 1 MW. In the 2019 sample, Emile Huchet 6 is listed at 0 MW but reported at 595 MW. This is **unresolved and not corrected**.
4. **Half-hourly aggregation.**
   - **R4 (approved):** units are summed by technology: B14 nuclear, B04 gas, B05 coal, B06 oil. Every other listed production type is left out, and its capacity is reported in the audit (`excluded_production_types_mw`). This includes B20 "other": CYCOFOS TV2, 62 MW, in the 2019 list.
   - **R5 (approved):** each CSV row carries `ts_utc` and `interval_end_utc`, both written in UTC with a trailing `Z`. It holds the mean over $[\texttt{ts\_utc}, \texttt{interval\_end\_utc})$, a 30-minute interval. The convention of the éCO2mix half-hours themselves has not been checked.
5. **Units below the list threshold and fossil coverage** (v6 step 5).
   - The per-unit list covers only part of ENTSO-E's per-type fossil capacity. In the sample, gas is 57–58% covered. Listed coal in 2022 is 2,350 MW against a per-type 1,816 MW. The audit reports this per technology (`unresolved.capacity_coverage`) and corrects nothing.
   - A top-up $f \times (\text{aggregate capacity} - \sum_{\text{listed}} P_u)$ is added only with `--small-units-capacities` (sourced) and `--small-units-factor` $f$. A negative remainder stops the run. **$f$ is not chosen** and has no default (`ASSUMPTIONS.md`).
   - Without a top-up, the output is `listed_units_availability_<Y>.csv`, whose fossil columns are named `gaz_listed_units` and so on. `run.py` cannot read it, which keeps diagnostics out of the adequacy results. Only a run with a sourced top-up writes `availability_<Y>.csv` in the `run.py` format.
6. **Declared modulation (R2, approved).**
   - Some December 2022 nuclear records state that the outage is for "modulation supply ... depending on economic conditions". v6 step 6 had assumed modulation is absent from the data.
   - The main series is **reported operational availability**: every reported outage is subtracted, declared modulation included.
   - `--exclude-declared-modulation` gives the sensitivity without events whose reason text contains "modulation". It is still **not technical availability**: undeclared economic shutdowns (for example short planned shutdowns at Christmas, reason B19) and externally caused limits stay in.
   - Each audit states its definition and also carries the other variant's coefficients (`other_r2_variant`).

**Comparison with EDF's Kd.**
- Kd counts only technical unavailability. It is the available energy over installed capacity times 8,760 hours. Load limitations from causes external to the unit, or internal but unrelated to its equipment or operation, are not counted (EDF open data, "Disponibilité du parc nucléaire d'EDF SA", data.gouv.fr).
- Our `reported_availability_coefficient` is also an energy ratio over the calendar year. The closest variant is the one excluding declared modulation. It should still sit **below** Kd wherever undeclared economic or external limits were reported as outages, and **above** it where deratings below the reporting threshold are missing. A gap between the two is therefore expected; its sign and size are what the comparison shows.

**Coverage.** The audit reports, per outage dataset and Paris month:
- the pages on disk;
- whether paging ended with the API's "no data" answer;
- manifest files missing on disk;
- the number of events active in each month and technology.

A month that is not confirmed complete, or that has no events, is a coverage question before it is a result.

**Exploratory nuclear validation** (`python -m src.adequacy.nuclear_validation --y2019 FILE --y2022 FILE`) is **kept apart from the adequacy results** until fossil coverage is defensible. It reads only the nuclear column of each reconstruction variant and compares it, half-hour by half-hour, with éCO2mix nuclear generation. Rows whose autumn pass is uncertain are left out. It reports:
- violations: how often generation exceeds availability, how much energy that is, and the largest excess;
- the distribution of the margin (availability minus generation);
- a monthly table;
- the largest violations;
- generated over available energy;
- the reconstruction's definitions and coverage.

It has **no pass/fail threshold**. Thresholds are set after the coverage has been inspected.

**How the validation is read (D31, 2026-12-05).** Generation above availability is a physical inconsistency, and its size in December (the month that carries unmet energy) is a provisional diagnostic benchmark, as is the comparison with Kd. Neither proves the reconstruction valid. Availability well above generation, even by several GW at every hour of a month, is **not** a failure: availability can legitimately exceed generation (economic dispatch, fuel management). It is a trigger for investigation, and telling missing outage records apart from undispatched capacity needs per-reactor generation (ENTSO-E A73) or independent outage records.

The raw ENTSO-E files are downloaded, unchanged, by `python -m src.adequacy.entsoe_download` into the gitignored `data/entsoe/`, with a manifest per dataset and year. It covers load, installed capacity per type and per unit, and outages of generation and production units. The token is read only from `ENTSOE_API_KEY` and never printed or stored. The module docstring has the details.

### 4.2 Generation-based sensitivity cases (fallback)

These are **alternative assumptions, not bounds** on available capacity (`inputs.generation_based_availability`):

| | Fossil = $\sum_k \max_t G^{k}_t$ over the year (`fos_obsmax`) | Fossil = installed capacity, when sourced (`fos_installed`) |
|---|---|---|
| Nuclear = monthly mean of $G^{\text{nuc}}_t$ (`nuc_mean`) | case 1 | case 3 |
| Nuclear = monthly maximum of $G^{\text{nuc}}_t$ (`nuc_max`) | case 2 | case 4 |

Why these are not bounds:
- generation can sit below availability (modulation, export-driven operation, especially in 2019);
- a monthly maximum is reached in one half-hour only;
- the fossil value $\sum_k \max_t G^{k}_t$ sums maxima that may occur at different times.

Installed capacity is a physical ceiling for fossil, but the case as a whole is not an upper bound, because its nuclear part is not. The spread of results across cases is a **sensitivity range**, not a confidence interval.

The aggregation variants of section 4.1 do **not** apply to these cases. The lowest daily mean of observed nuclear *generation* would mostly reflect weekend and holiday modulation, not availability.

### 4.3 Frozen-fossil diagnostic (v6, section 2)

For each generation-based case, the four scenarios are rerun with fossil availability held at its 2019 value, then at its 2022 value, under baseline pumped storage. The report shows how much $\varphi_A$ moves. This is a diagnostic, not an attribution.

## 5. Allocation of flexible hydro, month by month

**Deficit before flexible hydro:** $D_t = \max(0,\ N_t - K)$, with $K = K_m$ (or $K_t$ in the half-hourly variant).

### 5.1 Baseline: water-filling of lake energy (`allocation.water_fill`)

Define, for month $m$,

$$F_m(\theta) = \Delta t \sum_{t \in m} \min\big(K^{L},\ \max(0,\ D_t - \theta)\big).$$

$F_m$ is continuous and non-increasing in $\theta$, with $F_m(\max_t D_t) = 0$.

- If $F_m(0) \le E^{L}_m$, the budget does not bind and $\theta_m = 0$.
- Otherwise $\theta_m = \min\{\theta \ge 0 : F_m(\theta) \le E^{L}_m\}$. By continuity $F_m(\theta_m) = E^{L}_m$: the whole budget is used. It is computed by bisection on $[0, \max_t D_t]$, with the invariant $F_m(\text{lo}) > E^{L}_m \ge F_m(\text{hi})$, for 100 halvings. Returning "hi" guarantees that the budget is respected.

Then:
- lake output $\ell_t = \min\big(K^{L}, \max(0, D_t - \theta_m)\big)$;
- shortfall $s_t = D_t - \ell_t$;
- monthly unmet energy $U_m = \Delta t \sum_{t \in m} s_t$;
- monthly peak $P_m = \max_{t \in m} s_t$.

**Claim checked by the tests:** this single allocation attains both the minimum unmet energy and the minimum peak shortfall of the month, as computed by two independent LPs (section 5.2).

### 5.2 Flexible pumped storage, and the reference LP (`allocation.min_shortfall_lp`)

Resources $r$ with power limit $K_r$ and energy budget $E_r$: lakes $(K^{L}, E^{L}_m)$ and pumped-storage generation $(K^{T}, E^{T}_m)$. The deficit uses $N^{\text{flex}}$.

$$\sum_r x_{r,t} + s_t = D_t, \qquad 0 \le x_{r,t} \le K_r, \qquad s_t \ge 0, \qquad \Delta t \sum_{t \in m} x_{r,t} \le E_r.$$

- **Energy objective:** $\min \Delta t \sum_t s_t$.
- **Peak objective:** $\min z$ subject to $s_t \le z$.

The equality with $s_t \ge 0$ also forbids supplying more than the deficit. With two resources, $U$ and $P$ come from **separate** LPs, and a single dispatch need not achieve both. The solver is HiGHS, through `scipy.optimize.linprog`.

**Optimistic assumptions of the flexible variant:**
1. pumped-storage generation does not depend on when the water was pumped;
2. there is no reservoir size and no state of charge within the month;
3. perfect foresight within the month;
4. the monthly generation budget equals observed generation.

**One pessimistic element:** pumping stays at its observed times, even in half-hours where the counterfactual is short.

**Property checked by the tests:** when $K^{T}$ is at least the observed maximum generation, the flexible variant can reproduce the baseline, so its $U$ and $P$ are never larger.

### 5.3 Metrics (`allocation.shortfall_metrics`)

Annual $U = \sum_m U_m$ and annual $P = \max_m P_m$ (D17). **Hours short** counts the half-hours with $s_t > 10^{-3}$ MW, times $\Delta t$.

Hours short is **not an optimised metric**. Under water-filling, every deficit half-hour of a month whose budget binds keeps some shortfall, while other allocations with the same $U$ can have fewer short hours. It is reported for description only.

## 6. Scenarios and attribution (`scenarios`, `shapley`)

| Scenario | Driver D year | Driver A year |
|---|---|---|
| A1 | 2019 | 2019 (modelled 2019) |
| A2 | 2022 | 2019 |
| A3 | 2019 | 2022 |
| A4 | 2022 | 2022 (modelled 2022) |

All driver-D inputs ($N_t$, $E^{L}_m$, $E^{T}_m$, hydro power limits) come from the driver-D year, and $K_m$ from the driver-A year. Because $K_m$ is constant within the month, only the distribution of $N_t$ within each month matters, so cross-year scenarios are well defined.

For each metric $v \in \{U, P\}$, with $v_{ij}$ the value at (D year $i$, A year $j$):

$$\varphi_D = \tfrac12\big[(v_{22,19} - v_{19,19}) + (v_{22,22} - v_{19,22})\big], \qquad \varphi_A = \tfrac12\big[(v_{19,22} - v_{19,19}) + (v_{22,22} - v_{22,19})\big],$$

$$I = v_{22,22} - v_{22,19} - v_{19,22} + v_{19,19}, \qquad \varphi_D + \varphi_A = v_{22,22} - v_{19,19}.$$

The interaction $I$ is reported explicitly, and each share equals its solo effect plus $I/2$.

- $U$ is a sum over months, so its attribution is also given by month, and the monthly shares add up to the annual ones.
- $P$ is a maximum over the year and has no monthly decomposition.

## 7. Checks (`checks`)

Physical consistency (D20):
1. **Balance closure** per year: $C_t - \sum_k G^{k}_t - \text{pompage}_t - X_t$ (mean, mean absolute, maximum absolute, annual TWh).
2. **Completeness:** the exact-grid validation and the audit of section 2.1, rows per month, and whether both years have the same number of rows in each month.
3. **Availability at least observed generation**, on the **raw half-hourly** reconstructed series, matched on the same UTC interval, before any aggregation, for nuclear and each fossil technology. It reports violating half-hours, violation energy and the largest violation. Rows flagged `dst_pass_uncertain` are left out and counted, because their interval is not established. This checks the reconstruction, not the monthly model. It is not run on the generation-based cases, where it would be true or false by construction.
4. **Hydro power limits at least observed output**, for $K^{L}$ and $K^{T}$. For the observed-output proxy this holds by construction.
5. **Aggregation effect** (reconstructed availability only): A1 and A4 with half-hourly $K_t$, compared with the monthly mean.

**Test B** (v6, section 8.3; D25): A1, flexible pumped storage, reconstructed availability with monthly-mean aggregation, $U \le 36$ GWh, a pre-registered convention.
- Official Test B is **not evaluated** until reconstructed availability exists.
- On fallback data, the only exploratory diagnostic is the case most favourable to domestic supply:
  - nuclear: monthly maximum of observed generation;
  - fossil: installed capacity once sourced, otherwise the sum of each technology's annual observed maximum.

  It is a sensitivity diagnostic, not a Test B result.
- **In the output** (`checks.official_test_b`, `checks.fallback_diagnostic`):
  - `test_b` holds only the official configuration. Without reconstructed availability, it reads `"status": "not evaluated"`, with no number, and no other case stands in for it.
  - `exploratory_fallback_diagnostic` holds the one diagnostic: modelled 2019 unmet energy for the case above, with the 36 GWh value shown for reference only. It deliberately has no pass/fail field.

## 8. Comparison with observed net imports (`checks.import_comparison`)

For A1 against 2019 and A4 against 2022, baseline pumped storage. $X_t$ is already net: imports minus exports, half-hourly.
- $U$ against annual net imports $\Delta t \sum_t X_t$, and against $\Delta t \sum_t \max(0, X_t)$, which is **net imports summed over net-importing half-hours. It is not gross imports.** Gross imports would need flows by border and are not reported.
- $P$ against peak net imports $\max_t X_t$.
- **Time-matched comparison**, over half-hours with $s_t > 0$:
  - the share of those half-hours with net imports;
  - net imports during them;
  - shortfall above observed net imports, $\Delta t \sum_t \max\big(0, s_t - \max(0, X_t)\big)$;
  - net imports at the half-hour of peak shortfall.

  The timing comes from the water-filling allocation, which is one optimal allocation among many, and the output says so.

Wording (D18): the model estimates the domestic adequacy gap and the implied import requirement under its assumptions. Nothing here shows how much of the historical imports was strictly necessary for security.

## 9. Running it and outputs

```bash
python -m src.adequacy.run --y2019 data/eco2mix_2019.csv --y2022 data/eco2mix_2022.csv
```

Optional arguments: `--capacities inputs/capacities.csv` (the default path), `--availability-2019 FILE --availability-2022 FILE` (columns `ts_utc, nucleaire, gaz, charbon, fioul`, in MW) and `--out results` (the default folder, gitignored).

| File | Content |
|---|---|
| `adequacy_results.json` | everything: data summary and monthly budgets, hydro power limits with their basis, checks, every case × pumped-storage variant × scenario, Shapley tables (annual and monthly), Test B, import comparison, frozen-fossil diagnostic, sensitivity ranges |
| `scenarios.csv` | case, pumped-storage variant, scenario, $U$ (GWh), $P$ (GW), hours short |
| `monthly_unmet.csv` | the same by month (input for the figure) |
| `shapley.csv` | $\varphi_D$, $\varphi_A$, $I$ and total for $U$ and $P$, per case and variant |
| `data_audit.csv` | every removed, flagged or missing observation under the clock-change policy (section 2.1) |
| `dst_comparison.csv` | written by `python -m src.adequacy.compare_dst`: every quantity before and after the policy, with absolute and relative differences |

## 10. Function map and what the tests establish

| Equation or rule | Function | Main tests |
|---|---|---|
| Loading, conventions, local months | `data.load_year`, `data.completeness` | `test_adequacy_data.py` |
| Clock-change policy, exact grid, audit | `data.load_year`, `data.audit_rows` | `test_adequacy_dst.py`: spring copies removed (2022 case and the 2019 case where 02:30 copies 01:30); autumn rows kept unchanged and flagged, gap listed, withdrawn-hypothesis note recorded only for 2019 02:00; unexpected gap, extra gap in the repeated hour, duplicate, label/timestamp disagreement, missing measurement and quarter-hour value all rejected; source file unchanged |
| Before and after the policy | `compare_dst.run_comparison` | the change in consumption and lake budget equals the removed rows' energy; only the March budgets change |
| $N^{\text{base}}$, $N^{\text{flex}}$, $p_t$ | `inputs.demand_side` | baseline net demand = nuclear + fossil + lakes + net imports on balanced data; $N^{\text{flex}} - N^{\text{base}} = g^{\text{obs}}$ |
| $E^{L}_m$, $E^{T}_m$ | `inputs.monthly_budgets` | MW → MWh by hand |
| $K_m$ cases, aggregation | `inputs.generation_based_availability`, `inputs.aggregate_availability` | total-first lowest daily mean; days with 46 half-hours |
| $K^{L}$, $K^{T}$ | `inputs.hydro_capacity` | proxy over both years, labelled a lower bound |
| $\theta_m$, $\ell_t$ | `allocation.water_fill` | two hand examples; constraints; $F_m(\theta_m) = E^{L}_m$; closed-form $U$; **$U$ and $P$ equal two independent LP optima** |
| Joint LP | `allocation.min_shortfall_lp` | equals the maximum-flow closed form (v6, section 7.1); reduces to water-filling without pumped storage |
| Scenario assembly | `scenarios.run_four_scenarios` | each scenario uses the right years; budgets and limits follow the driver-D year; no water moves between months; flexible is never worse than the baseline |
| Shapley | `shapley.shapley_two_players` | **owner's Oct 6 example: 2000/2500/3200/4200 → $\varphi_D$ = 750, $\varphi_A$ = 1450**; efficiency; solo effect + $I/2$; dummy; symmetry; monthly shares add up to the annual ones |
| Checks, Test B, imports | `checks.*` | small known inputs |
| End to end | `run.run` | synthetic full years in the ODRÉ layout, with and without capacities and reconstructed availability |

All tests use synthetic data. No real data is used in CI.
