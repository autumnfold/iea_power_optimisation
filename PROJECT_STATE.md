# PROJECT_STATE.md

> Canonical source of truth for project status, decisions, open questions, and change history. Last reconciled: 2026-12-06 (PR #18 merged; RTE winter 2022–23 analysis read at overview level with a preliminary, assisted record; second institutional source cut under D28).
> Evidence labels matter: distinguish local verification, Git history, reports from Browser Claude, and unresolved claims.
> **Working protocol:** follow the role-specific instructions in Section 12 before starting work.

---

## 1. Goal

Land a summer internship at the **International Energy Agency (IEA, Paris)** next summer (summer 2027), by producing a serious, rigorous, **finished**, public project that shows quantitative modelling skill and clear writing. The project does not need to be a new contribution to research (D13).

**Application facts (IEA official internship page, checked 2026-09-29 according to the recorded search; re-check before applying):**
- Be enrolled in a full-time degree programme for the duration of the internship in a field or discipline related to the work of the IEA.
- Excellent command of English and/or French; strong drafting and communication skills; minimum internship length one month.
- Applications are year-round via the OECD internship platform. Apply at least 3 months before the desired start date. Select IEA as one of the 3 areas of interest. The "Message to hiring manager" field works as the cover letter: state interest in the IEA, the type of role and the area of work.
- At least one individual IEA posting (third-party posting dated 2023, reported by Browser Claude on 2026-10-14) required Master's/PhD enrolment. Do not generalise this to every internship: **check the education-level requirement of every posting before applying.**
- **Target: application submitted by ~Feb 1, 2027. Hard planning deadline: Feb 15, 2027.**
- To do: ask the Paris-Saclay department about the *convention de stage* process.

## 2. Owner profile

- L2 Mathematics, Université Paris-Saclay (France).
- Very good in Python; comfortable in C++; learning LaTeX; loves math and CS.
- Environment: Windows + WSL Ubuntu, VS Code, GitHub account (knows Git), LM Studio with DeepSeek R1 and Qwen Coder. A recent DeepSeek Harness (`dsh`) is available but currently unused; whether to drop it is undecided.
- Still building experience with professional project tooling (CI, repo structure, agent workflows). Wants to become as professional as possible.
- **Working style:** wants demanding, direct coaching. Do not go easy. Strong pushes, hard gates, blunt critique.
- **Hardest parts so far (owner, 2026-11-01):** reading research papers, and the amount of new mathematics to learn. Plan around this: prefer readable institutional reports over academic papers, and reuse mathematics already done.

## 3. The project

**Research question (owner, 2026-11-06):** *Why did France's domestic electricity supply struggle to meet demand in 2022 compared with 2019, and to what extent can the change be attributed to conventional generation availability versus demand and resource conditions?*

**Working title:** to be chosen by the owner. *Proposed (Browser Claude):* "Domestic electricity adequacy in France, 2019 vs 2022: an exact two-driver attribution".

**History:**
- The original hybrid project was rescoped on 2026-11-01 (D12) to a 3-driver attribution of variable cost.
- On 2026-11-06, the first adequacy check showed that a closed French system cannot meet all 2022 demand in some hours. A closed-system cost attribution would therefore depend on pricing unmet energy, and no defensible price exists. The owner made domestic adequacy the primary objective (D15) and moved cost attribution to a secondary objective (D21).
- Superseded designs are kept in Git history and in `docs/check_protocol_v6.md`.

### Method

**Direction approved by owner, 2026-11-06. Implementation plan approved by owner on 2026-11-06 with eight clarifications (D24). Specification and function map: `docs/adequacy_model.md`.**

0. **Scope (D24):** a simplified, deterministic, domestic adequacy assessment. It does not model unit commitment, ramping, operating reserves, internal transmission, interconnector availability, or outage probabilities.
1. **Closed system (D20):** only domestic generation serves French demand. International exchanges are excluded from all scenarios. Observed exchanges are used only for validation and for comparison with the implied import requirement (D18).
2. **Net demand, 30-minute step (driver D):**
   $$N_t = C_t - W_t - S_t - R_t - B_t - H^{\text{PS}}_t$$
   - $R_t$ is run-of-river and daily pondage;
   - $B_t$ is bioenergy;
   - $H^{\text{PS}}_t$ is the **observed net pumped-storage profile** (`hydraulique_step_turbinage` + `pompage`, where `pompage` ≤ 0), which is the baseline (D19).
3. **Lakes (driver D):** the monthly observed energy budget, dispatched flexibly within each month up to the lake capacity. This is a proxy for available monthly energy, with no shifting between months (see `docs/check_protocol_v6.md`, section 5.2).
4. **Conventional generation availability (driver A):** nuclear plus fossil available capacity, per month. The two are **grouped**, and their combined contribution must **not** be read as the isolated effect of nuclear availability (D16).
5. **Monthly load-duration curves.** Reconstructed availability is summed across technologies at each half-hour, then aggregated: the monthly mean is the baseline, and the lowest daily mean (local calendar days) is a sensitivity. A half-hourly variant applies to A1 and A4 only. The physical-consistency check runs on the raw half-hourly series, before aggregation. Fallback: generation-based **sensitivity cases, not bounds** (D24).
6. **Metrics (D17):** annual unmet energy (GWh/TWh) and peak shortfall (MW/GW). 2019 is **not** assumed to have zero unmet energy before the results are checked.
7. **Two drivers, four scenarios** (2019/2022 × 2019/2022), with an exact two-player Shapley attribution. The interaction term is reported explicitly.
8. **Imports (D18):** the model estimates the **domestic adequacy gap and the implied import requirement under its assumptions**. It does not establish how much of France's historical imports were strictly necessary for security rather than economic reasons. The primary comparison is with observed **net** imports (`ech_physiques`, half-hourly), for A1 and A4 (D24).
9. **Pumped storage (D19):** the observed net profile is the baseline. In the flexible sensitivity, historical pumped-storage generation is **replaced** by a decision variable with the observed monthly budget, placed jointly with lake water, and observed pumping stays at its observed times. The limitations of both are documented in `docs/adequacy_model.md`, section 5.2.
10. **Checks (D20):** physical-consistency checks (balance closure; availability at least observed generation; hydro capacities at least observed output) replace the chronological Test A. Test B (the 36 GWh tolerance for modelled 2019) applies exactly as pre-registered in `docs/check_protocol_v6.md`, section 8.3.
11. **Secondary objective (D21):** variable-cost attribution, to be started only after the adequacy results are judged robust and defensible.
12. **Deliverable:** a **two-page research note** plus the repository. A longer report is optional.

### Mathematics

**Already done:** LP formulation, KKT, duality, convexity of the value function, the two-driver Shapley example with its interaction term (owner's write-up v3, Oct 6). The toy-model results are asserted by the repository tests.

**New, deliberately small:**
- the load-duration curve;
- placing a limited monthly energy budget against the highest deficits (water-filling);
- the two-player Shapley value applied to adequacy metrics.

The cost LP of the secondary objective reuses the existing toy model.

### Contribution
A clear, reproducible answer to a concrete, policy-relevant question (electricity security, the role of interconnection), from a model the owner can fully explain and defend. Novelty is **not** required (D13). Never overclaim in the application or the note.

## 4. Data sources (verify licence terms for each)

- **RTE éCO2mix, national consolidated and definitive data** (ODRÉ / data.gouv.fr): <https://odre.opendatasoft.com/explore/dataset/eco2mix-national-cons-def/>. Licence Ouverte / Open Licence 2.0 (data.gouv.fr page, read by Browser Claude 2026-11-01).
  - **Check 1 results** (owner's run of `check_eco2mix.py`, 2026-11-06; JSON read by Browser Claude):
    - 30-minute step, 17,520 rows per year, no missing values. *Corrected 2026-11-07 (D26):* each year's 17,520 rows include 2 spring rows with non-existent Paris labels that copy genuine rows, and lack 2 real half-hours of the autumn repeated hour. That is why the count looked complete;
    - `pompage` ≤ 0 (−4,036 to −3 MW); `ech_physiques` is import-positive;
    - the balance $C_t = \sum_k P_{k,t} + \text{pompage}_t + \text{ech}_t$ closes with mean absolute residual 0.7 MW (2019) and 66 MW (2022, unresolved).
  - Annual generation totals match RTE within about 0.5 TWh.
  - Consumption is about 2.5 TWh below RTE's totals in both years. Trade differs by 1.7–2.8 TWh. *Hypotheses:* perimeter (Corsica), and physical vs commercial exchanges.
- **Conventional availability:** an ENTSO-E unit-unavailability reconstruction (method in `docs/check_protocol_v6.md`, section 6), **time-boxed to 2 sessions**. Fallback: generation-based sensitivity cases (D24). Nuclear is the monthly mean or the monthly maximum of observed generation. Fossil is the sum of each technology's annual maximum observed output, or sourced installed capacity. These are alternative assumptions, **not bounds** on available capacity.
- **Installed capacities, 2019 and 2022:** lakes, pumped storage (pumping and generating), fossil by technology. Source: RTE annual reports ("parc installé") or ENTSO-E installed capacity by production type. Owner task.
- **Secondary objective only:**
  - World Bank Pink Sheet monthly prices (natural gas Europe, coal, Brent), CC BY 4.0;
  - carbon price source TBD;
  - USD→EUR source TBD;
  - technology costs and efficiencies in `ASSUMPTIONS.md`.

## 5. Decisions

| # | Decision | Status / evidence |
|---|---|---|
| D1 | ~~Hybrid project: dispatch, attribution, and LMDI benchmark~~ → single question: merit-order LP with 3-driver Shapley attribution, 2019 vs 2022 | Narrowed by owner, 2026-11-01 (D12). LMDI benchmark dropped. Primary question replaced on 2026-11-06 (D15). |
| D2 | ~~Unit commitment (MILP) is a stretch~~ → not built; listed as future work | Superseded by D12, 2026-11-01 |
| D3 | Minimal AI tooling: one terminal coding agent, chat as reviewer/red team, local models as junior helpers; no multi-agent orchestration | Decided by owner |
| D4 | Agents work on feature branches; owner performs all Git merges (see D10 for the 2026-11-01 exception on commits/pushes) | Decided by owner |
| D5 | Owner derives mathematics by hand first; AI may explain, hint, check reasoning, and locate errors, but must not write report derivations/proofs | Decided by owner |
| D6 | ~~Interconnection: net imports enter as a fixed observed profile inside residual demand~~; price-taking neighbours (option B) dropped | Resolved by owner 2026-11-01; **superseded by D20 (2026-11-06):** closed system, exchanges excluded from all scenarios |
| D7 | Claude Code is the primary implementation tool; local rules and deny patterns are configured | Deny patterns are configured in `.claude/settings.json`. Commit `6c2a483` added the history-writing deny rules (`merge`, `rebase`, `reset`, `revert`, `cherry-pick`, `tag`, `branch -d`/`-D`) and the updated `CLAUDE.md`; it was merged through PR #4 at `ef72b3c` (verified in local Git history by Claude Code, 2026-10-14). `dsh` is currently unused; dropping it is undecided. |
| D8 | ~~Degenerate hours: report one-sided demand-cost derivatives~~ | Superseded by D12, 2026-11-01: the project attributes costs, not prices |
| D9 | Explicit nonnegativity constraints in the toy model so lower-bound multipliers are available for KKT tests | Implemented in `src/dispatch.py`; tests assert the lower-bound multiplier. Revisit when scaling the model. |
| D10 | Role split: owner decides and merges; Claude Code implements/tests and maintains status; Browser Claude advises/reviews | Decided by owner, 2026-10-14. **Amended by owner, 2026-11-01:** Browser Claude is authorised to make repository changes; it commits and pushes to a feature branch and opens a PR, and never merges. |
| D11 | No separate `DECISIONS.md`; this file is the canonical status and decision record | Decided by owner |
| D12 | **Rescope:** load-duration-curve merit-order model, 3 drivers ($2^3 = 8$ runs), one year pair (2019→2022), sensitivity analysis instead of bootstrap, 8–10 page report | Approved by owner, 2026-11-01. **Partly superseded on 2026-11-06:** the 3-driver cost attribution becomes the secondary objective (D21); the primary question is adequacy (D15); the deliverable becomes a two-page note. |
| D13 | Novelty is not required; the contribution is a clear, correct, finished answer to a real question. The literature-based novelty gate is removed. | Approved by owner, 2026-11-01 |
| D14 | Working rule: no task longer than about 2 hours; each ends with a commit. A task untouched for 3 days is cut smaller and reported to Browser Claude, not postponed. | Approved by owner, 2026-11-01 |
| D15 | **Primary objective: domestic electricity adequacy**, with the research question of Section 3 | Decided by owner, 2026-11-06 |
| D16 | Two drivers: D = demand and resource conditions (consumption, wind, solar, run-of-river, bioenergy, pumped-storage profile, lake budgets); A = conventional generation availability (nuclear and fossil, **grouped**). A's contribution must not be interpreted as the isolated effect of nuclear availability. | Decided by owner, 2026-11-06 |
| D17 | Metrics: annual unmet energy and peak shortfall; 2019 is not assumed to be zero before checking | Decided by owner, 2026-11-06 |
| D18 | Wording on imports: the model estimates the domestic adequacy gap and the implied import requirement under its assumptions; it does not establish how much of historical imports were strictly necessary for security | Decided by owner, 2026-11-06 |
| D19 | Pumped storage: the observed net profile is the baseline; flexible generation is an adequacy sensitivity; both representations' limitations are documented | Decided by owner, 2026-11-06 |
| D20 | **Methodology basis:** closed system (scope B2); net demand definition; monthly load-duration curves; hydro separation; ENTSO-E reconstruction approach; Test B 36 GWh pre-registered (approved by owner through methodology notes v1–v6, 2026-11-06). **v6 is frozen** as `docs/check_protocol_v6.md`. Its section 8.1 (chronological LP, storage envelope, two-stage Test A) and the $r_m$ diagnostic are **removed from the core protocol**; Test A is replaced by physical-consistency checks. No further revisions unless an implementation or data issue requires one. | Decided by owner, 2026-11-06 |
| D21 | Variable-cost attribution is a **secondary objective**, not abandoned; it starts only after the adequacy results are judged robust | Decided by owner, 2026-11-06 |
| D22 | Literature reduced to four institutional sources, including RTE's winter 2022–23 security-of-supply analysis | Decided by owner, 2026-11-06 |
| D23 | Browser Claude leads the adequacy pipeline and its tests, on a feature branch through a PR; the owner runs it on the real data, reviews every line and merges | Decided by owner, 2026-11-06 (extends D10) |
| D24 | **Adequacy implementation plan approved** with eight clarifications: (1) fallback availability cases are sensitivity cases, and their spread is a sensitivity range, not bounds or a confidence interval; (2) monthly mean is the baseline, lowest daily mean and half-hourly are sensitivities, and the raw half-hourly availability check is kept separate from the monthly model; (3) hydro power limits use installed capacity when sourced, otherwise the observed-output proxy, labelled a lower bound; (4) the flexible pumped-storage variant replaces historical generation with a decision variable and keeps observed pumping; (5) observed net imports are the primary import comparison; (6) the model is described as a simplified domestic adequacy assessment; (7) θ is defined by the monthly budget equation, and the unmet-energy and peak claims are tested against independent LPs, with the Oct 6 Shapley example kept as a regression test; (8) the architecture is approved, implemented on a separate branch through a PR. Specification: `docs/adequacy_model.md`. | Decided by owner, 2026-11-06 |
| D25 | **LP solver and Test B.** (1) SciPy's HiGHS interface (`scipy.optimize.linprog`) is approved for the adequacy LPs. (2) Official Test B stays as pre-registered: A1, flexible pumped storage, reconstructed (ENTSO-E) monthly-mean availability, 36 GWh. (3) It is not evaluated until reconstructed availability exists. (4) The exploratory fallback diagnostic is the case most favourable to domestic supply (nuclear: monthly maximum of observed generation; fossil: installed capacity if sourced, otherwise the sum of each technology's annual observed maximum). It is a sensitivity diagnostic, never a Test B result. | Decided by owner, 2026-11-07 |
| D26 | **Clock-change (DST) policy**, applied in the loader, with the source CSVs unchanged (`docs/adequacy_model.md`, section 2.1). (1) Rows whose Paris label does not exist (the spring 02:00 and 02:30) are removed and listed. (2) Repeated autumn labels given once are kept with their measurements and timestamps unchanged, and flagged `dst_pass_uncertain`. The hypothesis that 2019's 02:00 row is the first pass is recorded, not treated as established (*withdrawn 2026-11-27, D29*). (3) The missing half-hours of the repeated hour are listed, not imputed. (4) Exact UTC grid validation: any other gap, duplicate or missing measurement stops the load. (5) A before-and-after comparison is reported in full (absolute and relative differences), and its impact is not assumed. (6) The 2022 balance residual stays open, and no measured value is modified to close the balance. Includes regression tests for both transitions, unexpected records and the 2019 spring case. | Decided by owner, 2026-11-07 |
| D28 | **Exam-proof schedule approved.** Exams are in the week of 14 Dec. Nov 24–Dec 6: headline result (capacities by Nov 29; ENTSO-E feasibility with a go/no-go on Dec 2; two sources read; rerun; preliminary result frozen). Dec 7–18: project paused for revision and exams, with nothing asked of the owner. Dec 19–Jan 10: two-page note and figure. Jan 10–Feb 1: outreach and applications. The cost layer (D21) only if the note is finished by Jan 10. **If anything slips, it is cut, not moved into Dec 7–18.** | Decided by owner, 2026-11-27 |
| D29 | **Autumn repeated hour: hypothesis withdrawn, ambiguity not resolved.** The hypothesis that the 2019 02:00 row is the first pass is withdrawn for insufficient evidence. Withdrawing it is not a proof that the second-pass placement is physically correct. The published timestamps are retained, the rows stay flagged `dst_pass_uncertain`, the uncertainty stays documented (`docs/adequacy_model.md`, section 2.1; the audit's `pass_note`), and the investigation is closed for now. Partly supersedes D26 (2). | Decided by owner, 2026-11-27 |
| D30 | **ENTSO-E availability reconstruction: rules and validation.** (1) **R1 approved:** outages are combined per generation unit (largest shortfall within one machine, shortfalls added across machines, production-unit events still cap the unit), rather than treating one turbine outage as a plant outage; tests cover single-turbine equivalence with v6, several turbines, and overlapping reports. (2) **R2 approved:** declared modulation stays in the main series, which measures *reported operational availability*; the exclusion is a sensitivity. Operational and technical availability are kept distinct, especially against EDF's Kd. (3) **R3 approved for diagnostic runs only:** with no commissioning or decommissioning dates in the unit list, a listed unit counts for the whole year; missing dates are flagged, and known exceptions such as Landivisiau are investigated before any final result. (4) **R4 approved:** only nuclear, gas, coal and oil enter; exclusions are documented. (5) **R5 approved:** half-hour interval means with explicit UTC alignment. (6) The Emile Huchet 6, coal-capacity and gas-coverage discrepancies are kept, unresolved, in the audit; nothing is silently corrected and no unsupported gas top-up factor is chosen. (7) **Dec 2 go/no-go:** examine nuclear availability against observed generation, compare the annual coefficient with EDF's Kd under compatible definitions, and inspect data coverage *before* setting numerical thresholds. (8) Exploratory nuclear validation is kept separate from full adequacy results until fossil-capacity coverage is defensible. (9) The PR is authorised for commit, push and opening; it is not merged automatically. | Decided by owner, 2026-11-30 |
| D31 | **ENTSO-E go/no-go (due Dec 2, decided Dec 5) and the December 6 freeze.** (1) **2022: conditional go for further validation.** The reconstruction appears promising but is not yet fully validated for final adequacy attribution. (2) **2019: go for further investigation; no-go as a validated adequacy input** until the large September–December availability–generation gap is explained. Genuine unused availability is distinguished from overestimated availability: the large minimum gap is compatible with missing outage records but does not prove the reconstruction wrong, and sustained economic dispatch or fuel-management decisions remain possible. (3) **Criteria:** the December generation-above-availability magnitude and the Kd comparison are accepted as **provisional diagnostic benchmarks, not proof of validity**. A monthly minimum availability–generation gap above 1 GW is **not** an automatic physical-consistency failure, because availability can legitimately exceed generation; it triggers further investigation. (4) **December 6 freeze:** neither reconstructed ENTSO-E series enters the main adequacy results. The existing proxy-based sensitivity cases are retained (section 11, 2026-11-26), with their limitations clearly stated (section 11, 2026-12-05). (5) **After the exams (owner's proposed priority):** per-reactor generation (ENTSO-E A73) and independent historical availability and outage records, to distinguish missing restrictions from genuine undispatched capacity. | Decided by owner, 2026-12-05 |
| D32 | **Late capacities and the per-reactor investigation.** (1) **No last-minute adequacy rerun.** The December 6 freeze preserves the November 26 proxy-based results. If the sourced capacities are completed by December 6, they are recorded as additional inputs but not incorporated into the frozen results; they are used in a later rerun, after the capacity discrepancies and assumptions have been checked. (2) **The two-page research note comes first** (Dec 19–Jan 10). The unresolved September–December 2019 availability gap is documented in it as an explicit limitation, together with the proposed ENTSO-E A73 reactor-level investigation. (3) **The A73 investigation is scheduled after the first research note**, subject to the January internship priorities, and must not expand indefinitely or delay the note. Resolves the two questions left open by D31. | Decided by owner, 2026-12-05 |
| D33 | **Installed capacities: source and geographic scope.** (1) The RTE/ODRÉ series "Parc national annuel de production par filière" (MW at 31 December) is the preferred, consistent source for the fossil capacities of both years. It replaces the owner's first mix of RTE's Bilan électrique 2019 and a Neoen publication for 2022. (2) Final figures must match the geographic scope of the mainland-France adequacy model: éCO2mix's national production data exclude Corsica (confirmed from RTE by the owner), whereas the national ODRÉ series includes it. The unadjusted national fossil figures are therefore not entered. (3) The Corsican installation-level investigation is deferred until after the exams, because RTE's 2019 installation register carries an EDF SEI data-quality warning and may not settle the 2019 discrepancy. (4) Lake (reservoir-hydro) capacities stay blank until after the exams. (5) Until then, the existing capacity figures are not modified, nothing is committed to `inputs/capacities.csv`, and the model is not rerun. | Decided by owner, 2026-12-05 and 2026-12-06 |
| D27 | **Priorities after the first real-data run.** (1) Research priorities, in order: verified installed capacities by Nov 29; ENTSO-E availability feasibility and reconstruction; RTE's winter 2022–23 analysis, especially its December findings; re-evaluating the counterfactuals once the improved inputs exist. (2) The Test B output is restricted to the official pre-registered configuration, with the exploratory fallback diagnostic kept separately and clearly labelled (implements D25; PR #11). (3) Any sensitivity to the 2022 balance residual (about 66 MW) is a **hypothetical perturbation, not an established correction**, in a PR of its own. | Decided by owner, 2026-11-26 |

**Open decisions and questions**
- *Resolved 2026-11-27 (D28):* the exam-proof schedule.
- *Resolved 2026-12-05 (D31):* the ENTSO-E go/no-go (due Dec 2): 2022 conditional go for further validation; 2019 go for investigation, no-go as a validated adequacy input; neither series enters the December 6 freeze.
- *Resolved 2026-11-30 (D30):* the reconstruction rules R1–R5 proposed by Browser Claude the same day (R1, R2, R4, R5 approved; R3 approved for diagnostic runs only).
- **Open after D30 (ENTSO-E reconstruction):**
  - **Emile Huchet 6 (coal):** listed at **0 MW for 2019** in ENTSO-E's per-unit list, but reported with a nominal power of 595 MW in its January 2019 outage records. Unresolved; part of the owner's capacity task;
  - **coal 2022:** listed units 2,350 MW against ENTSO-E's per-type 1,816 MW, so v6 step 5's remainder is negative and the code refuses it. Unresolved;
  - **gas coverage:** listed units cover about 57–58% of ENTSO-E's per-type gas capacity in both years. The small-unit availability factor is not chosen, and no top-up is applied until it is sourced (D30 (6));
  - **R3 exceptions to investigate before final results:** units new in the 2022 list (sample: Landivisiau, CPCU Cogevitry, CPCU Saint-Ouen, SPEM pointe) and any others the full-data audits flag;
  - *resolved 2026-12-05 (D31 (3)):* the Dec 2 thresholds. Provisional diagnostic benchmarks, not proof of validity; a large minimum gap triggers investigation, not failure.
- **Open after D31:**
  - **the September–December 2019 gap:** a floor of 5–12 GW of reconstructed nuclear availability unused at all hours (section 11). Missing or understated outage records, or sustained economic dispatch and fuel management? To be tested with per-reactor generation (ENTSO-E A73) and independent historical availability records (D31 (5)), after the first research note (D32 (3)); documented as an explicit limitation in the note (D32 (2));
  - **what would make the 2022 reconstruction final** (D31 (1)): not yet defined; to decide once the per-reactor comparison exists;
  - *resolved 2026-12-05 (D32 (1)):* the freeze and late capacities. No last-minute rerun; capacities completed by Dec 6 are recorded as additional inputs and used in a later rerun, after the capacity discrepancies and assumptions are checked;
  - *resolved 2026-12-05 (D32 (2), (3)):* where the per-reactor work sits. After the first research note, subject to the January internship priorities, without delaying the note; the 2019 gap is an explicit limitation in the note.
- **Open after D33 (installed capacities; deferred until after the exams):**
  - **mainland fossil capacities are not finalised.** The national ODRÉ values include Corsica, which must be excluded before entry (D33 (2));
  - **Corsica 2022:** the regional ODRÉ fossil capacity of 369 MW matches the EDF SEI fleet identified in its 2022 adequacy report (Lucciana diesel 112 MW, Vazzio diesel 132 MW, Lucciana combustion turbines 1–4 105 MW, Vazzio combustion turbine 20 MW). Two questions remain open:
    - *reference date:* EDF SEI's table is at 31 December 2021, the ODRÉ value at 31 December 2022;
    - *fuel classification:* EDF SEI's report names diesel engines and combustion turbines but not their fuel. Heavy fuel oil for Vazzio comes from the CNDP report on the Ricanto project, and fuel oil for the turbines only from a parliamentary question. The register's own fuel classification has not been checked. So assigning all 369 MW to oil is not yet established;
  - **Corsica 2019:** the regional ODRÉ fossil capacity of 489 MW is 120 MW above the identified fleet. Unexplained;
  - **national versus regional ODRÉ, 2022:** the sum of the regional fossil capacities exceeds the national value by 38.086 MW (2019: −0.124 MW). Unresolved. It is an unexplained inconsistency between two RTE products, **not** a statistical uncertainty bound;
  - **RTE's installation register at 31 December 2019** carries an explicit warning in its metadata that EDF SEI's figures had not yet incorporated installation changes made during 2018 and 2019 (reported by owner). It may therefore not settle the 2019 Corsican discrepancy;
  - **lakes:** blank (D33 (4)). Candidate values disagree by about 2 GW depending on classification (section 11), and the model keeps the observed-output proxy, a lower bound;
  - **pumped storage:** whether the owner's source (RTE, "Parc installé des STEP") gives turbine or pumping capacity, and at which date, is unverified;
  - **evidence noted for the ENTSO-E open items** (inference, not established): RTE's coal totals add up only if Emile Huchet 6 was in service in 2019 (ENTSO-E lists it at 0 MW) and if Provence 5 was not counted in 2022 (ENTSO-E's unit list still includes it).
- *Resolved 2026-11-07 (D25):* the Test B configuration. The *Proposed* recommendation that a fallback case serve as Test B was rejected.
- *Choices proposed by Browser Claude on 2026-11-07 within the approved plan:*
  - *approved (D25):* LPs solved with `scipy.optimize.linprog(method="highs")` rather than Pyomo; this adds a `scipy` pin;
  - *rejected and superseded (D26):* duplicate timestamps kept and reported. The spring duplicates are copies, not distinct observations;
  - *still to be confirmed or rejected:*
    - "hours short" reported but labelled as not optimised (it depends on the allocation rule);
    - the frozen-fossil diagnostic (v6, section 2) included for the generation-based cases under baseline pumped storage;
    - lowest-daily-mean and half-hourly aggregation applied only to reconstructed availability;
    - gross imports not reported;
    - the research figure deferred to a follow-up PR, after the first real-data results are reviewed.
- *Resolved for the preliminary result (D31 (4)):* the availability source is the fallback (generation-based) sensitivity cases. The ENTSO-E reconstruction remains under investigation (D31 (1), (2)).
- *Resolved 2026-11-06 (D24):* the adequacy implementation plan; lake capacity (installed value when sourced, otherwise the observed-output proxy, labelled a lower bound).
- *Proposed (Browser Claude, 2026-11-06), owner to decide:*
  - broaden internship targets beyond the IEA (for example EDF Lab Paris-Saclay, RTE R&D, Paris-Saclay or CentraleSupélec labs, analysis organisations such as Ember);
  - check the IEA's current education-level requirements;
  - ask one Paris-Saclay optimisation or operations-research lecturer to review the work once.
- Secondary objective only: technology grouping, carbon and exchange-rate sources, treatment of unmet energy in a cost attribution.
- *Resolved 2026-11-06:* one load-duration curve per month (D20); the nuclear availability source follows D20 (ENTSO-E or fallback).
- *Resolved 2026-11-24:* November examination dates. Exams are in the week of 14 Dec (reported by owner).
- Ask the Paris-Saclay department about the *convention de stage* process.
- Check the enrolment-level requirement for every IEA posting before applying.
- `dsh`: decide whether to retain or remove it; do not silently treat it as dropped.
- *Resolved 2026-11-01 (D12):* year pairs (2019→2022 only); driver list (3 drivers); Nov 29 interconnection gate (option B dropped).

Repository: `https://github.com/autumnfold/iea_power_optimisation`. GitHub username changed from `jiuyueqiuu` to `autumnfold`, **reported by owner on 2026-10-29**; new URL verified by Claude Code via clone on 2026-10-29. Local Git history contains the PR #2, PR #3, and PR #4 merge commits. Repository visibility: **public, reported by owner on 2026-09-29**.

## 6. Timeline (rebuilt 2026-11-06 after D15; revised 2026-11-27 for the exams, D28)

| By | Deliverable | Notes |
|---|---|---|
| Sep 29–Oct 13 | Repository, CI, three-generator dispatch/KKT model and tests | Done (PR #2, #3) |
| Nov 6 | Check 1 (balance, sign conventions, first adequacy brackets); methodology notes v1–v6; direction change (D15) | Done |
| **Nov 7–22** | Installed capacities found; ENTSO-E attempt (≤ 2 sessions) or fallback; adequacy pipeline PR (Browser Claude) reviewed and run on real data; 2 of the 4 institutional sources read | Exams may fall here |
| **Nov 24–Dec 6** | **Headline result:** capacities (Nov 29); ENTSO-E feasibility (Nov 30, Dec 1–2; go/no-go Dec 2); RTE's winter analysis; rerun; preliminary result frozen | D28 |
| **Dec 7–18** | **Paused: revision and exams** (week of 14 Dec). Nothing asked of the owner | D28 |
| Dec 19–Jan 10 | Two-page research note and figure (Browser Claude drafts the figure); README. The September–December 2019 availability gap is an explicit limitation, with the proposed A73 investigation | D28, D32; holidays |
| Jan 10–Feb 1 | Outreach and applications | Hard planning deadline Feb 15 |
| *After the first note* | ENTSO-E A73 reactor-level investigation of the September–December 2019 gap, subject to the January internship priorities; it must not expand indefinitely | D31 (5), D32 (3) |
| *Conditional* | Secondary objective (cost layer), **only if** the note is finished by Jan 10 | D21, D28 |

**Rule (D28):** if anything slips, it is cut, not moved into Dec 7–18.

*Status on 2026-12-05:* the ENTSO-E go/no-go was decided on Dec 5, three days late (D31). The preliminary result is frozen on Dec 6 with the existing proxy-based cases (D31 (4)); no last-minute rerun, even if the capacities arrive on Dec 6 (D32 (1)). *Update 2026-12-06:* the capacities were not finalised (D33), so they are not part of the preliminary result (D28, D32). RTE's winter 2022–23 analysis was read at overview level only, with a preliminary, assisted record (section 11). The second institutional source was not completed by Dec 6 and is cut from the preliminary deliverable under D28 (confirmed by owner, 2026-12-06). At 19:16 on Dec 5, the sourced capacities were unfinished and the RTE reading was not confirmed (reported by owner); under D28, whatever is not done on Dec 6 is cut from the preliminary result, not moved into Dec 7–18.

*Status on 2026-11-26:* of the Nov 7–22 deliverables, the pipeline PR is done and has been run on the real data (Nov 26). The installed capacities, the ENTSO-E attempt and the reading are overdue. The schedule was revised and approved on 2026-11-27 (D28).

**History:** the Oct 22 gate was moved to Oct 25, then Nov 1 (owner); on Nov 1 the owner rescoped (D12); on Nov 6 the owner changed the primary objective (D15).

**If a step slips:** apply D14 first. Cut order: the secondary objective (cost layer) → availability sensitivity reduced to the fallback brackets → never the two-page note.

## 7. Repo standards

- Work inside the WSL filesystem (`~/projects`), not `/mnt/c`.
- Tracked layout (verified by Browser Claude on 2026-11-06 at `80a8a44`): `.claude/settings.json`, `.github/workflows/ci.yml`, `.gitignore`, `CLAUDE.md`, `PROJECT_STATE.md`, `pytest.ini`, `requirements.txt`, `docs/literature.md`, `docs/data_feasibility.md`, `src/`, `tests/`. The direction PR (#8) adds `docs/check_protocol_v6.md` (frozen, D20). The pipeline PR adds `src/adequacy/`, `tests/conftest.py`, `tests/test_adequacy_*.py`, `docs/adequacy_model.md`, `ASSUMPTIONS.md` and `inputs/capacities.csv` (a template to fill, with a source for every value).
- `check_eco2mix.py` (check 1) lives outside the repository. Its loading and sign-convention logic is absorbed, with tests, into `src/adequacy/data.py` (pipeline PR).
- `README.md` and `report/` are still missing. Create them when their purposes are reached. `ASSUMPTIONS.md` is created by the pipeline PR. `DECISIONS.md` is intentionally not used.
- `data/` must remain untracked and must never be modified by an agent without explicit owner direction. Pipeline outputs go to `results/`, which is gitignored.
- Dependency pins in `requirements.txt` after the pipeline PR: `numpy==2.5.3`, `pandas==3.0.5`, `pyomo==6.8.0`, `highspy==1.7.2`, `pytest==9.1.1`, `ruff==0.1.6` (0.17.8 once the tooling patches below are merged), `scipy==1.18.1`. The CI workflow installs this file, then runs `ruff check .` and `pytest` on Python 3.12.
- Recorded local verification on 2026-10-14: Ruff 0.1.6 (the pinned CI version) passed; `.venv/bin/pytest` reported 8 passed; `git diff --check` passed. The locally installed Ruff 0.16.9 reports an import-formatting finding that does not reproduce under Ruff 0.1.6. Keep the version distinction explicit; do not claim that the two Ruff versions behave identically.
- **Tooling base layer (proposed 2026-12-19 by Browser Claude as three commits on `env/base-layer-v1`, pushed and opened as a PR at the owner's request under D10; takes effect only when the owner merges it):**
  1. *Lint:* Ruff pinned at 0.17.8 and configured in `ruff.toml`, which gives the reason for each rule family and each ignored rule. Findings fixed: import order, `datetime.UTC`, nine composite test assertions split, three `pytest.raises(ValueError)` given a `match`, and two `match` patterns made raw (one of them, `.gitignore`, was matching any character in place of the dot).
  2. *Format:* the code base formatted with `ruff format` (line length 100; no change in behaviour); CI runs `ruff format --check .` after `ruff check .`.
  3. *Guardrails:* `.claude/settings.json` denies agent edits under `data/` (`Edit(/data/**)`) and runs `.claude/hooks/ruff_after_edit.py` after every Claude Code `Edit` or `Write` of a Python file: safe fixes and formatting are applied, and findings Ruff cannot fix go back to Claude (hook exit code 2). `tests/test_repo_guards.py` fails if a `noqa` or `type: ignore` comment appears, checks that the deny rule and the hook stay registered, and tests the hook on fixable, unfixable and non-Python files.
  - *Verified by Browser Claude* in its own clone, starting from `78fc5d1`: `ruff check .` and `ruff format --check .` pass under Ruff 0.17.8; `pytest` reports 138 passed after the lint and format commits and 143 after the guardrails commit; `git diff --check` passes. The format commit leaves the syntax tree of all 28 Python files unchanged. CI on the PR: see section 11 once it has run.
- `.venv/` is not in the current `git ls-files` output; no tracked virtual environment was found.
- **Git merges are owner-only.** Claude Code must not commit, push, merge, rebase, reset, revert, cherry-pick, tag, or rewrite Git history, even if asked to do so in a task-level instruction. **Exception (owner, 2026-11-01, D10):** Browser Claude may commit and push to a feature branch and open a PR; it never merges and never rewrites history.
- Agents must not switch branches or discard working-tree changes without explicit owner approval.
- Inspection commands include `git status`, `git diff`, `git log`, `git show`, and branch-listing commands. `git fetch` is allowed without separate approval to refresh remote-tracking references; it can update those references but does not itself commit, push, merge, or rewrite Git history.
- Start task branches from an up-to-date `main` when the owner has confirmed the relevant refs; never assume a feature branch's ancestry or contents based only on its name.
- Never commit secrets, tokens, `.env`, or data whose licence does not permit redistribution.
- Any code or behaviour change needs appropriate tests. Run the pinned Ruff check and pytest when applicable; report actual output honestly.
- Explain every non-obvious line so the owner can defend the implementation in an interview.
- `PROJECT_STATE.md` is the canonical project status and decision document. Browser Claude reads it from the synced repository; do not maintain a separate competing copy.

## 8. AI-use rules

1. The owner derives mathematical arguments by hand first. AI may explain concepts, provide hints, check the owner's reasoning, and locate errors; AI must not write derivations or proofs intended for the owner's report.
2. Tests should arise from mathematical reasoning and independent expected behaviour, not merely duplicate the implementation under test.
3. Any line the owner cannot explain does not merge.
4. Keep an honest record of how AI was used, and be ready to explain it in an interview.
5. Local models (R1 distills, Qwen Coder) are junior helpers: verify everything, especially proofs.
6. Browser Claude may find and suggest sources; the owner reads the sections cited in the report.

## 9. Reading list (since 2026-11-06, D22)

Four institutional sources; links and reading method in `docs/literature.md`:
1. RTE, *Bilan électrique 2022*;
2. RTE, *Perspectives pour le système électrique pour l'automne et l'hiver 2022-2023* (September 2022), with its updates and the *Bilan de l'hiver 2022-2023* (March 2023);
3. IEA, *Electricity Market Report 2023*;
4. CRE, wholesale-market monitoring report for 2022.

*Optional method references:* Molnar (Shapley values); Kirschen & Strbac (merit order, load-duration curves); Ambec & Crampes (TSE). *Background only:* Boyd & Vandenberghe ch. 5; Wolsey; Ang (LMDI); Wood, Wollenberg & Sheblé.

## 10. Unverified / to check

- **Data:**
  - the 66 MW systematic balance residual in 2022 (candidate: a battery column not read). **Still open (D26):** no measured value is modified to close the balance;
  - *resolved 2026-11-07 (D26):* the 2 duplicate timestamps per year are spring rows with non-existent Paris labels that copy genuine rows. The owner verified this read-only on the real files: 2022 copies 03:00 and 03:30; 2019 copies 03:00 and **01:30**;
  - **autumn repeated hour: still unresolved; investigation closed for now (D29):**
    - which pass the two retained rows measure is undocumented, and it is not established by the data;
    - *withdrawn 2026-11-27:* the hypothesis that 2019's 02:00 row is the first pass. RTE's hourly UTC load on ENTSO-E has no value for 00:00–01:00 UTC on 27 Oct 2019, consistent with the published (second-pass) timestamp. This does not prove the placement is physically correct;
    - ENTSO-E's French load runs 0.7–3.8 GW below éCO2mix consumption at those hours and is hourly, so it cannot decide the pass from values; in 2022 it has both passes;
    - no effect on the results (monthly model order-free; flagged rows left out of the half-hourly check);
  - *reported by a third-party project, unconfirmed:* ODRÉ's national half-hours may sit 7–20 minutes late. This is irrelevant at monthly resolution, and no action is taken;
  - the ~2.5 TWh consumption gap and the trade gap against RTE (hypotheses only);
  - availability data: ENTSO-E RESTful API access granted on 2026-11-27 (reported by owner, Transparency Platform email). Token tested by the owner with two downloads of actual total load (valid documents). Outage fields examined on the owner's sample (January 2019 and December 2022 outage files, both unit lists; 2026-11-30, section 11); thresholds still taken from v6, licence not yet examined. The per-unit list is not strictly "100 MW or more" (85 MW oil units appear). Economic modulation **does** appear in some outage records, contrary to v6 section 6 step 6 (kept in the main series as *reported operational availability*, D30 (2)). The half-hour labelling convention of éCO2mix has not been checked against the reconstruction's $[t, t + 30\ \text{min})$ (R5). **ENTSO-E and éCO2mix define French load differently** (0.7–3.8 GW apart at night), so cross-source checks may fail for definitional reasons;
  - installed capacities: **not finalised** (D33). `inputs/capacities.csv` on `main` at `2a08e0a` is still an empty template (verified by Browser Claude, 2026-12-06). The owner has a local, uncommitted table (section 11); its fossil values are to be replaced by mainland values from the ODRÉ series once Corsica is excluded. Open items in section 5, after D33;
  - curtailment assumed negligible (not verified).
- **Literature:** RTE's winter 2022–23 analysis read at **overview level only** (2026-12-06), with a preliminary record that the owner reconstructed from a discussion with another AI assistant, not from independent notes. Not a detailed technical reading. The owner has not independently verified its figures or page references; Browser Claude's partial check is in section 11. The technical sections, the December figures and the exact pages are for the research note after the exams. The second institutional source is cut from the preliminary deliverable (D28).
- **IEA applications:** re-check current official eligibility guidance and the education-level requirement for each posting; ask Paris-Saclay about the *convention de stage* process.
- **GitHub CI:** before 2026-11-06, GitHub Actions status was reported by the owner only. Browser Claude now reads it through the GitHub API (PR #8: section 11). PR #9's CI result (pipeline) is recorded in section 11.
- **KKT write-up:** v3 exists as PDFs shared in chat (Oct 6); it is not in the repository. Small fixes for the appendix (Jan): "mathematically necessary" → conditional uniqueness; convexity-proof feasibility clause; $(\lambda, -\bar\mu)$ sign convention; slope vs shadow price.
- **Repository hygiene:** `README.md` and `report/` are missing (`ASSUMPTIONS.md` is added by the pipeline PR). Dependency pins exist in `requirements.txt`; a migration to `pyproject.toml` has not been performed.
- *Resolved 2026-11-24:* November examination dates. The week of 14 Dec (reported by owner).
- **Adequacy pipeline (implemented on `feat/adequacy-pipeline`, 2026-11-07):**
  - run on the real éCO2mix files by the owner on 2026-11-26, after PR #10 (section 11). Browser Claude still cannot reach the data sites;
  - `tests/test_three_generator.py` (Pyomo) could not be run in Browser Claude's sandbox (PyPI blocked). It passed in CI on `c89328b`, where the new pins also installed and the pinned Ruff 0.1.6 passed (section 11);
  - the ENTSO-E reconstruction and the exploratory nuclear validation are merged (PR #15, #16) and were run by the owner on the full 2019 and 2022 data on 2026-12-05 (section 11). Not validated for adequacy use (D31): the September–December 2019 gap is unexplained; the R3 exceptions (units without commissioning dates, such as Landivisiau) are not yet investigated; fossil coverage is not defensible;
  - the Kd comparison: our coefficient measures *reported* availability, not technical availability. Observed on 2026-12-05: 2019 **above** Kd (76.5% and 76.8% against 74.0%), 2022 **below** (54.4% and 54.8% against 58.1%). Why the sign changes is not established; the September–December 2019 floor is one candidate (section 11). A provisional benchmark only (D31 (3));
  - the half-hour convention (R5): the owner's shift test (2026-12-05) shows that alignment is not the main cause of the generation-above-availability excesses. Shifting availability by +30 min trims edge effects (2022: half-hours above 500 MW from 17 to 8). The éCO2mix labelling convention itself is still unchecked;
  - installed capacities are not sourced, so the lake and pumped-storage power limits use the observed-output proxy, and the installed-fossil cases do not run.
- **Clock-change policy (D26), implemented locally on `fix/dst-loading`, 2026-11-07:**
  - *resolved:* merged as PR #10 (`a911009`). On the real files, the stricter loader accepted both years (quarter-hour rows empty; every regular label agrees with its timestamp), as reported by owner from the comparison run (2026-11-07) and the full run (2026-11-26);
  - *resolved:* before-and-after comparison run on real data by the owner on 2026-11-07 (section 11);
  - *in review:* restricting the `test_b` output (D25, D27) is PR #11.
- **Adequacy results:** the first brackets (check 1) used pessimistic fossil capacity and a fixed or unconstrained hydro treatment; they are exploratory, not results.
- **First real-data results (2026-11-26) are preliminary,** not headline results; they are the frozen preliminary result from 2026-12-06 (D31 (4); section 11):
  - availability is a generation-based stand-in (two sensitivity cases), not reconstructed availability;
  - the hydro power limits are observed-output proxies (lower bounds);
  - the installed-fossil cases do not run yet;
  - official Test B is not evaluated.
- **Peak shortfall under monthly-constant availability:** the availability share of P is 8.17 GW in three of the four combinations. Browser Claude traced this to a numerical coincidence, not a bug and not robustness: P is set by single November and December half-hours, so it largely restates the November–December availability assumption. U is the more informative metric.
- **Monthly-mean nuclear case:** in this case, 167 GWh of modelled 2022 shortfall exceeds observed net imports at the same half-hours (4 GWh in the monthly-maximum case). Evidence that this case is too pessimistic, but it depends on the water-filling timing rule.
- **2022 balance residual, rough bound on its effect:** at most about 0.1 GW times the hours short, so up to about 90 GWh (about 4%) in the monthly-mean case and about 36 GWh (about 10%) in the monthly-maximum case for A4. Not computed; a sensitivity PR (D27) would compute it.
- **Test design:** `tests/test_three_generator.py::test_raw_pyomo_duals` builds a separate Pyomo model rather than exercising `solve_dispatch()`; it tests raw solver dual signs, but does not independently test the production function's dual extraction. Improve this when scaling the model.
- **Branch cleanup:** on 2026-10-14, after `git fetch origin`, with `main` and `origin/main` both at `ef72b3c` (verified by Claude Code):
  - `git branch -r --merged origin/main` listed `origin/chore/claude-code-config`, `origin/chore/workflow`, `origin/main`, and `origin/model/three-generator-kkt`.
  - `git branch --merged main` listed `chore/workflow`, `docs/state-pr4`, `main`, and `model/three-generator-kkt`. `docs/state-pr4` appears because it pointed at the same commit as `main` when listed.
  - There is no local `chore/claude-code-config` branch.
  - These listings only show merge status. The owner decides any branch deletion.
- **Numerical results from the write-up:** results not asserted by repository tests (including any Shapley split, first-order total, or convexity-gap figure) remain unverified until reproduced from code or independently checked calculations.
- **CI/tooling follow-up:** align local and pinned Ruff versions or document the reason for using the pinned version. Do not infer a CI result from local tests. *Addressed by the 2026-12-19 tooling patches (section 7) once merged: CI and the owner's `.venv` then pin the same Ruff.*
- **Tooling guardrails (2026-12-19), unverified:** the edit hook has not yet run in a live Claude Code session on the owner's machine (test: ask Claude Code to add an unused import to a file in `src/`); whether `Edit(/data/**)` stops every route into `data/` (Claude Code's documentation says shell commands can still change protected files; only its sandbox limits that); the CI result of the PR.
- **Local Git remote after the username change:** the owner's local `origin` may still point to `jiuyueqiuu/iea_power_optimisation`. GitHub redirects renamed accounts' repositories for now, but the owner should run `git remote set-url origin https://github.com/autumnfold/iea_power_optimisation`. Not verified.
- *Superseded on 2026-11-01 (D12, D13):* research novelty check; weather-data checks; one-sided derivatives at degenerate demand points; LMDI and bootstrap results; pre-registration of price-based validation metrics.
- *Superseded on 2026-11-06 (D20):* the chronological Test A, the storage envelope and the $r_m$ diagnostic (`docs/check_protocol_v6.md`, section 8.1).

## 11. Current status

Evidence labels:
- **Verified locally:** observed directly in dated WSL command output or a recorded command result.
- **Verified in Git history:** supported by locally available commit history.
- **Asserted by test code:** the source contains an assertion for the result; this is distinct from a recorded test run.
- **Verified by Browser Claude:** observed by Browser Claude in its own clone of the public repository, with the date.
- **Reported by owner:** stated by the owner in chat.
- **Unverified:** evidence is not currently available.

**RTE's winter 2022–23 analysis: overview-level reading, 2026-12-06**
- **Status (reported by owner):** an overview-level reading with a **preliminary, assisted record**. The owner reconstructed the record from a discussion with another AI assistant, not from independent notes. It is not a completed detailed technical reading, and the owner has **not** independently verified its figures or page references.
- **Sources discussed (owner):** RTE, *Perspectives pour le système électrique pour l'automne et l'hiver 2022-2023* (September 2022); RTE, press release on the winter 2022–23 review (March 2023).
- **The owner's preliminary record:**
  1. *Causes of tightness:* reduced nuclear availability, cold-weather demand and constrained hydro were the main adverse factors; lower consumption and imports helped. No explicit ranking by RTE has been verified;
  2. *Figures, unverified as quoted:* nuclear availability about 15 GW below normal in summer 2022; an intermediate forecast of about 45 GW for January 2023; a weather-adjusted demand reduction of about 20 TWh (9%) over October–February; import capability up to about 15 GW; no emergency rotating cuts were needed. Exact December figures, time periods and page references are still to be verified;
  3. *Quantification:* RTE ran scenario and counterfactual analyses; no decomposition directly comparable to our two-driver Shapley attribution has been identified;
  4. *Comparison with our model:* qualitative agreement that reduced nuclear availability raised supply pressure and lower consumption offset part of it, and our December concentration is consistent with the period of concern. But our domestic adequacy model excludes imports, while RTE's assessment covers the interconnected system, so RTE's observed outcomes are not directly comparable to our modelled unmet energy;
  5. *Unchecked:* the technical scenario assumptions, observed December nuclear availability, the detailed December risk calculations, exact source pages, and whether RTE gives any further quantitative attribution.
- **Partial check by Browser Claude (2026-12-06; press reports and RTE material reachable from the sandbox; the September 2022 report itself could not be opened):**
  - *found in sources:* a weather-adjusted consumption reduction of about 9%, compared with the 2014–2019 average, for the winter 2022–23 (AFP and press reports of RTE's March 2023 review; RTE's own press release on the 2022 electricity review gives 9% for the fourth quarter of 2022); about 20 TWh, with the weather accounting for about a quarter of the gross fall (a secondary report of RTE's review and RTE's review presentation); no power cuts during the winter; RTE's review presentation states that actual nuclear availability matched its central forecast and that exchanges ran without restriction;
  - *also reported, not in the owner's record:* RTE estimated that the consumption reduction avoided twelve red Ecowatt signals;
  - *not checked:* the 15 GW summer shortfall, the 45 GW January forecast, the 15 GW import capability, and every December-specific figure.

**Installed capacities: sources, scope and Corsica, 2026-12-05 to 2026-12-06**
- **Verified by Browser Claude (GitHub API and Git history):** PR #17 merged on 2026-12-05 (`2a08e0a`); CI on `2a08e0a` (push): success. PR #18 (this block and D33) merged on 2026-12-06 (`36e6b05`); CI on `36e6b05` (push): success.
- **Reported by owner (chat, not committed):**
  - a local table in `inputs/capacities.csv`, uncommitted on the owner's machine (MW):
    - gas, coal, oil: 12,191 / 2,997 / 3,401 (2019, RTE Bilan électrique 2019) and 13,074 / 1,816 / 2,762 (2022, a Neoen publication reproducing RTE data);
    - pumped-storage generation: 5,048.996 (2019) and 5,053.4125 (2022), from RTE's "Parc installé des STEP";
    - lakes: blank;
  - the national ODRÉ series (MW at 31 December), as downloaded on 2026-12-05:

    | Year | Gas | Coal | Oil | Hydro (total) |
    |---|---:|---:|---:|---:|
    | 2018 | 11,925.96 | 2,978.004 | 3,204.789 | 25,555.1215 |
    | 2019 | 11,970.887 | 2,978.004 | 3,156.233 | 25,705.4475 |
    | 2021 | 12,611.00834 | 1,818.004 | 3,175.34 | 25,665.999 |
    | 2022 | 12,651.92289 | 1,810.503 | 2,998.488 | 25,680.14859 |

    The fossil values use a decimal comma in the download. `load_capacities` calls `float()`, so a decimal point must be used on entry;
  - the regional ODRÉ check: regional fossil totals 18,105 MW (2019) and 17,499 MW (2022) against national totals of 18,105.124 and 17,460.914 MW; Corsica 489 MW (2019) and 369 MW (2022). Regional hydro totals closely match the national ones;
  - éCO2mix's national production data exclude Corsica (confirmed from RTE);
  - the metadata warning on RTE's installation register at 31 December 2019 (section 5).
- **Read by Browser Claude (web sources and the owner's ENTSO-E sample):**
  - ENTSO-E installed capacity per type, read from the owner's sample (start-of-year values, MW):

    | Year | Gas | Coal | Oil | Pumped storage | Run-of-river and poundage | Water reservoir |
    |---|---:|---:|---:|---:|---:|---:|
    | 2019 | 11,952 | 3,966 | 3,271 | 5,023 | 10,955 | 8,279 |
    | 2022 | 13,074.11 | 1,815.81 | 2,761.79 | 5,049.96 | 11,834.14 | 8,785.22 |

    The owner's 2022 fossil figures equal ENTSO-E's 2022 values to the megawatt;
  - a secondary compilation of RTE statistics (energethique.com) gives year-end 2019 values equal to the owner's (12,191 / 2,997 / 3,401). Its 2022 file gives 13,074 / 1,816 / 2,462. Its 2022 gas and coal equal ENTSO-E's values, so it is not a clean year-end source;
  - EDF SEI's adequacy report for Corsica (Bilan prévisionnel 2022) gives the fleet at 31 December 2021 that adds up to 369 MW (section 5);
  - candidate lake capacities: ENTSO-E's "water reservoir" (8,279 MW in 2019 and 8,785 MW in 2022, start of year; the 0.5 GW rise is probably reclassification, since total hydro is nearly flat in the ODRÉ series); a compilation of RTE monthly statistics (lakes 9.6 GW, pumped-storage turbines 4.2 GW, the same values in 2022 and 2024, so not year-specific); an older ministry split (lakes 10.3 GW, pumped storage 4.6 GW).
- **Model compatibility (analysis by Browser Claude):**
  - fossil enters the model as one total. Depending on the source, the 2019→2022 change in installed fossil capacity ranges from −0.64 GW (national ODRÉ, Corsica included) to −1.54 GW (ENTSO-E). In the installed-fossil case the whole change counts toward the availability driver;
  - hydro power limits follow the demand-and-resource year (`scenarios.py`), so a reclassification between years would be credited to that driver. One source and one definition should serve both years;
  - installed lake capacity is an upper bound: observed lake output never exceeded 6.9 GW in either year;
  - the installed-fossil case treats all installed capacity as available, an optimistic bound;
  - the frozen preliminary result was computed with an empty capacity file (`a911009`); a later rerun with sourced capacities will not reproduce it, as intended (D32 (1)).

**Nuclear validation, go/no-go and the December 6 freeze, 2026-12-05**
- **Verified by Browser Claude (GitHub API and Git history):**
  - PR #16 (`fix/entsoe-optional-psrtype`, head `167ab62`) opened on 2026-12-05 with owner authorisation; CI on `167ab62` (push and pull request): success;
  - PR #16 merged on 2026-12-05 (`ef93913`); CI on `ef93913` (push): success.
- **Reported by owner (terminal output and files attached in chat, 2026-12-05; not committed):**
  - the 2019 reconstruction, both variants, ran to the end, with no download-coverage warning. Every month of both years is confirmed complete in the validation report;
  - the nuclear validation compared 17,516 half-hours per year (2 left out as `dst_pass_uncertain`; none without availability):

    | Year | Coefficient, operational | Coefficient, excluding declared modulation | EDF Kd | Half-hours with generation above availability | Excess energy | Largest excess |
    |---|---|---|---|---|---|---|
    | 2019 | 76.5% | 76.8% | 74.0% | 795 (773 excluding declared modulation) | 254.3 GWh | 2,387 MW |
    | 2022 | 54.4% | 54.8% | 58.1% | 798 | 74.6 GWh | 920 MW |

  - by month: in 2019, excesses only from February to May (April: 398 half-hours, 139.6 GWh) and none from June to December; in 2022, January (649 half-hours, 65.2 GWh) and December (93 half-hours, 5.7 GWh, at most 550 MW);
  - shift test (availability moved by −60 to +60 min): 2019 stays at 793–806 half-hours and 252–266 GWh; 2022 at 789–860 half-hours and 71–96 GWh. Alignment is not the main cause;
  - minimum monthly gap (availability minus generation): 2019 October 5.5 GW, November 9.1 GW, December 5.0 GW; 2022 November 0.7 GW, December −0.55 GW;
  - daily diagnostic, September–December 2019: the minimum gap builds from about 2 GW (early September) to 11–12 GW (late October). It stays near 10.5 GW at every hour, weekends included, in mid-November (November 12–20: daily minimum 10.4–11.0 GW, daily mean 10.6–11.3 GW). It declines to 5.0 GW by December 31. It does not jump when the strikes start on December 5 (8.4 then 7.9 GW). Availability falls by about 2.4 GW between November 10 and 12 (Cruas earthquake of November 11) while the gap barely moves.
- **Analysis by Browser Claude** (arithmetic on the owner's outputs; interpretations, not established):
  - the Kd gaps in energy: 2019 about +13.7 TWh (+15.5 TWh excluding declared modulation); 2022 about −17.6 TWh (excluding declared modulation) to −20.0 TWh (listed nuclear capacity 63.13 GW and 61.37 GW, times 8,760 h). The excess energies (0.25 and 0.07 TWh) are under 2% of either;
  - the October–December 2019 monthly minimum gaps, times their hours, add up to about 14.3 TWh, close to the 2019 Kd gap. Suggestive, not proof;
  - December mean nuclear availability from 2019 to 2022: 53.4 → 39.1 GW in the reconstruction (−14.3 GW), 44.3 → 37.5 GW in mean generation (−6.8 GW). Generation is 83% of reconstructed availability in December 2019 and 96% in December 2022, so a generation-based proxy is biased differently in the two years;
  - the daily pattern argues against the December strikes and ordinary load-following as the main cause, and the records do follow the Cruas outage. The floor builds gradually rather than in reactor-sized steps. Remaining explanations: missing or understated outage records spread over several reactors, or sustained economic dispatch or fuel management (D31 (2));
  - context (web sources read by Browser Claude): EDF's press release on the 2019 output outlook (Cruas inspections after the November 11 earthquake, restart planned for the first half of December); a press report of strike load reductions on December 17, 2019 (5,600–6,000 MW), which operators carry out only when the grid has margin.
- **Decisions:** D31 (section 5).
- **December 6 freeze (D31 (4)):**
  - **frozen preliminary result:** the four generation-based cases of "First real-data results, 2026-11-26" (run on `a911009`), unchanged; no ENTSO-E series;
  - **limitations stated with it:**
    - availability is a generation-based stand-in (monthly-mean or monthly-maximum nuclear output; fossil as the sum of observed maxima), not reconstructed availability, and the reconstruction suggests the stand-in's bias differs between 2019 and 2022;
    - the magnitude is not robust: the 2019→2022 change ranges from 0.10 to 2.31 TWh;
    - the lake and pumped-storage power limits are observed-output proxies (lower bounds), and the installed-fossil cases are not run;
    - official Test B is not evaluated (D25);
    - the 2022 balance residual (−66 MW mean) is unexplained;
    - which pass the autumn repeated hour measures is unresolved (D29), with no effect at monthly resolution;
    - the comparison with imports does not show how much import was necessary;
  - **status at the time of writing (2026-12-05, reported by owner):** sourced capacities unfinished; RTE reading not confirmed. What is not done on Dec 6 is cut from the preliminary result (D28);
  - **no last-minute rerun (D32 (1)):** capacities completed by Dec 6 are recorded as additional inputs only. The frozen numbers stay those of 2026-11-26 until a later rerun, after the capacity discrepancies and assumptions are checked;
  - **in the note (D32 (2)):** the September–December 2019 gap is stated as an explicit limitation, with the proposed A73 investigation.

**Reconstruction on the full downloads, 2026-12-05**
- **Verified by Browser Claude (GitHub API and Git history):** PR #15 merged on 2026-12-05 (`9f98bfa`); CI on `9f98bfa` (push): success. CI on the PR head `7f5d540` (push and pull request): success.
- **Reported by owner (terminal output pasted in chat, 2026-12-05):**
  - 2022, both variants, ran to the end. Nuclear reported availability coefficient **0.544** (operational) and **0.548** (excluding declared modulation), against EDF's Kd of 58.1% (section 11, 2026-11-30). Below Kd, as `docs/adequacy_model.md` section 4.1 expects; the 0.4-point modulation effect explains little of the 3.3-point gap. No download-coverage warning was printed;
  - 2019, both variants, stopped: `missing field 'production_RegisteredResource.pSRType.psrType' in <TimeSeries>`. The January 2019 sample had no such record; the owner's read-only check found **8 TimeSeries**, all active (April 2, June 2, September 3, December 1, generation-unit outages), each missing the unit name, production type and nominal power. The two shown belong to production unit `17W100P100P0335E` (generation unit `17W100P100P0336C`): SPEM pointe, a 45 MW gas unit **absent from the 2019 unit list** and new in the 2022 one (Browser Claude, from the sample's unit lists). The owner's second check (2026-12-05) shows all 8 are copies of **5 events of SPEM pointe** (April 15–25, June 3–5, September 8–13, September 23–24, December 17), none of them for a unit in the 2019 list; with the fix they are ignored and reported under step 1.
- **Fix implemented (Browser Claude, branch `fix/entsoe-optional-psrtype` from `9f98bfa`, separate worktree):** the production type and unit name are optional, because the technology comes from the unit list anyway (v6 section 6 step 1); incomplete records are counted in the audit (`incomplete_records`); a listed generation unit without a nominal power stops the run, naming the event and unit (no default for $P_g$ is safe); an unreadable document stops the run with its file and document named. 4 new tests.
- **Verified locally (Browser Claude's sandbox, 2026-12-05):** `python3 -m pytest -q --ignore=tests/test_three_generator.py`: 131 passed; `ruff check --select E4,E7,E9,F .`: passed; the sample's nuclear monthly means are unchanged (January 2019 58,441 MW; December 2022 39,102 MW).
- *Since run (see above):* the nuclear validation for both years, and 2019 after the fix (PR #16).
- **Owner answers, 2026-12-05:** fix PR authorised (commit, push, open; no merge); sourced capacities by Dec 6; RTE's winter 2022–23 analysis read by Dec 6.

**ENTSO-E downloads and availability reconstruction, 2026-11-30**
- **Verified by Browser Claude (Git history and GitHub API):** PR #13 merged on 2026-11-30 (`25677da`); PR #14 merged on 2026-11-30 (`a6c2f11`). CI push run on `a6c2f11`: completed, success.
- **Reported by owner:** the downloader ran against the real API for 2019 and 2022 (folder listing shared in chat); a sample was attached in chat (not committed): all manifests, the January 2019 and December 2022 outage files of both kinds, and both years' installed-capacity files.
- **Read by Browser Claude from the sample (2026-11-30):**
  - no token in any manifest;
  - the pages overlap: January 2019 generation-unit outages hold 636 documents but 340 distinct events, each with a single revision; cancelled (A09) documents are common (438 of 636 in January 2019, 87 of 704 in December 2022); every curve is A03 at PT1M, in MW;
  - outage records join the unit list on the production-unit identifier (not the generation-unit one), with no production-type mismatches. Nuclear: one machine per unit, listed capacity = per-type total (63,130 MW in 2019, 61,370 MW in 2022);
  - fossil units in the list cover only part of ENTSO-E's per-type capacity: gas 6,781 of 11,952 MW (2019) and 7,523 of 13,074 MW (2022); oil 1,640 of 3,271 and 2,762 MW; coal 2,335 of 3,966 MW (2019) and 2,350 MW against 1,816 MW (2022, more listed than the total);
  - findings behind the Proposed rules R1–R5 (section 5).
- **Implemented (Browser Claude, branch `feat/entsoe-availability` from `a6c2f11`, in a separate worktree of Browser Claude's clone):**
  - `src/adequacy/entsoe_availability.py`: parsing, cleaning, reconstruction (R1–R5), the audit of unresolved discrepancies and download coverage, the optional sourced top-up, and the command line. Without a top-up it writes `listed_units_availability_<Y>.csv`, which `run.py` cannot read (D30 (8));
  - `src/adequacy/nuclear_validation.py`: the exploratory nuclear validation, separate from `run.py`, with no thresholds;
  - `tests/test_entsoe_availability.py` (41 tests) and `tests/test_nuclear_validation.py` (5 tests), on synthetic data;
  - `docs/adequacy_model.md` section 4.1 and `ASSUMPTIONS.md`;
  - committed (`86a90ae`, verified in Git history) and pushed with owner authorisation (D30 (9)); **PR #15** opened on 2026-11-30 (verified by Browser Claude through the GitHub API). *Merged 2026-12-05 (`9f98bfa`), see above.* This record was added in a follow-up commit on the same branch.
- **Reference values for the Kd comparison (read by Browser Claude on 2026-11-30 from EDF open data, "Disponibilité du parc nucléaire d'EDF SA", field `coefficient_de_disponibilite`):** Kd 74.0% in 2019 and 58.1% in 2022. The dataset defines Kd as technical availability only (D30 (2)).
- **Verified locally (Browser Claude's sandbox, 2026-11-30):**
  - `python3 -m pytest -q --ignore=tests/test_three_generator.py`: 112 passed before D30, then **127 passed** after it (Pyomo is not installable: PyPI is blocked in the sandbox);
  - `ruff check --select E4,E7,E9,F .` (Ruff 0.16.9; CI's pinned 0.1.6 is not installable here): all checks passed. The newer Ruff's full rule set flags import order in three files this change does not touch (`src/adequacy/run.py`, `src/dispatch.py`, `tests/test_adequacy_checks.py`); the two new files pass it;
  - on the sample (monthly means of listed units): January 2019 nuclear 58.44 GW, gas 6.68 GW, coal 0.58 GW (Cordemais strike, Provence 5 failures), oil 1.57 GW; December 2022 nuclear 39.10 GW (39.44 GW without declared modulation), gas 6.56 GW, coal 1.49 GW, oil 1.54 GW. Daily nuclear means in December 2022 range from 32.4 GW (Dec 31) to 42.1 GW (Dec 14–17). These are not results: only two months of outages were in the sample, and no éCO2mix comparison was possible;
  - the sample audits flag, as intended: coal 2022 `UNRESOLVED` (listed above per-type); gas covered at 57% (2019) and 58% (2022); Emile Huchet 6 at 0 MW with a 595 MW nominal (2019); four gas units new in the 2022 list, including Landivisiau; B20 (62 MW) excluded in 2019; and the ten months missing from the sample as not confirmed complete.

**Schedule, ENTSO-E access and the autumn hour, 2026-11-27**
- **Verified by Browser Claude (GitHub API):**
  - PR #12 merged (`d9cda96`);
  - PR #11 merged on 2026-11-27 (`2258eab`). CI succeeded on its head `aec821f` (pull_request and push runs) and on `main` at `2258eab` (push run).
- **Reported by owner:**
  - the schedule was approved (D28);
  - ENTSO-E RESTful API access was granted on 2026-11-27;
  - actual total load (A65/A16, France) was downloaded for 22:00–04:00 UTC on 26–27 Oct 2019 and 29–30 Oct 2022, and the files were attached in chat (not committed).
- **Read by Browser Claude from those files:**
  - 2019 has hourly values except 00:00–01:00 UTC;
  - 2022 has all six hours;
  - the outcome is D29 (hypothesis withdrawn, ambiguity not resolved).
- **ENTSO-E raw download script:** PR #13 (`feat/entsoe-download`, `2e22b18`), opened by Browser Claude on 2026-11-27 with owner authorisation. *Merged 2026-11-30 (`25677da`), see below.*
  - Local: 81 passed (Pyomo tests excluded); `ruff check --select E4,E7,E9,F .` passed.
  - Not yet run against the real API: ENTSO-E is not reachable from Browser Claude's sandbox.

**First real-data results, 2026-11-26**
- **Verified by Browser Claude (GitHub API, 2026-11-24/26):**
  - PR #10 merged on 2026-11-24 (merge commit `a911009` on `origin/main`); GitHub Actions push run on `a911009`: success;
  - `inputs/capacities.csv` on `main` is still an empty template.
- **Reported by owner, 2026-11-07:** the before-and-after clock-change comparison on the real files. 30 of 332 quantities changed:
  - consumption −47.5 GWh (2019) and −46.1 GWh (2022), relative −0.010%;
  - only the March budgets changed: lakes −0.60 and −0.56 GWh; pumped-storage generation −0.04 and −1.86 GWh;
  - peak shortfall P and hours short unchanged everywhere;
  - unmet energy U changed by at most −0.10 GWh (≤ 0.004% annual), only in the monthly-mean nuclear case, through the March mean of observed nuclear output;
  - Shapley shares moved by at most 0.07 GWh.
- **Reported by owner, 2026-11-26:** `python -m src.adequacy.run` on `a911009` with the real 2019 and 2022 files. `adequacy_results.json`, `scenarios.csv`, `shapley.csv` and `data_audit.csv` were attached in chat (not committed).
- **Verified by Browser Claude from those outputs, 2026-11-26** (internal consistency, not correctness):
  - the Shapley identities (efficiency, total = A4 − A1, the interaction formula, monthly shares adding to annual) hold to within 5e-13;
  - the CSVs match the JSON to rounding;
  - flexible ≤ baseline, and the monthly-maximum case ≤ the monthly-mean case, in every scenario;
  - the clock-change audit matches the owner's read-only findings of 2026-11-07.
- **Data checks:**
  - 17,518 rows per year (March 1,486; October 1,488);
  - balance residual: 2019 mean −0.04 MW (max 4 MW); 2022 mean −66.25 MW (max 107 MW; −0.58 TWh), **open**;
  - hydro power limits are observed-output proxies: lakes 6,900 MW, pumped-storage generation 4,293 MW. Both are reached in 2022.

*Preliminary results* (unmet energy U, GWh; generation-based availability cases; fossil = sum of each technology's observed maximum):

| Nuclear availability | Pumped storage | A1 | A2 | A3 | A4 | Change (A4 − A1) | Demand-and-resource share | Availability share | Interaction |
|---|---|---|---|---|---|---|---|---|---|
| monthly mean | baseline | 84.2 | 59.3 | 4,110.9 | 2,393.3 | 2,309.1 | −871.2 | 3,180.4 | −1,692.7 |
| monthly mean | flexible | 23.5 | 20.5 | 3,593.3 | 1,938.3 | 1,914.8 | −829.0 | 2,743.8 | −1,652.0 |
| monthly maximum | baseline | 2.1 | 0.0 | 739.2 | 379.8 | 377.7 | −180.7 | 558.5 | −357.4 |
| monthly maximum | flexible | 0.1 | 0.0 | 336.7 | 101.4 | 101.4 | −117.7 | 219.0 | −235.2 |

- **Consistent in all four combinations:**
  - U rises from 2019 to 2022;
  - the availability share is positive and larger than the total change;
  - the demand-and-resource share is negative over the year, but positive in December (+34 to +873 GWh);
  - 81–95% of the change falls in December;
  - the interaction is −0.73 to −2.3 times the total change;
  - with 2022 availability, 2022 demand and resource conditions lower U by 42–70% compared with 2019 conditions. With 2019 availability the same change moves U by at most 25 GWh.
- **Not robust:** the magnitude. The change ranges from 0.10 to 2.31 TWh, and 2022 U from 0.10 to 2.39 TWh.
- **Official Test B: not evaluated (D25).** The exploratory diagnostic (monthly-maximum nuclear, observed-maximum fossil, flexible, A1) gives 0.076 GWh, against the 36 GWh reference. It is not a Test B result.
- **Imports (D18 wording):**
  - the modelled 2022 domestic gap (A4: 0.10–2.39 TWh) is about 1–16% of the 14.8 TWh of 2022 net imports;
  - peak net import 14.6 GW, against a modelled peak shortfall of 6.4–12.2 GW.
  - This does not show how much import was necessary.
- **Frozen-fossil diagnostic:** in this stand-in, fossil availability rose by 0.47 GW from 2019 to 2022. Freezing it therefore raises the availability share slightly, so the share is driven by the nuclear statistic in these cases. Installed capacities (coal closures between 2019 and 2022) may reverse the fossil sign.
- **Test B reporting:** PR #11 (`fix/test-b-reporting`, `aec821f`) was opened by Browser Claude on 2026-11-26 with owner authorisation. Local result: 69 passed (Pyomo tests excluded). *Merged 2026-11-27 (`2258eab`); CI success (see above).*

**Clock-change policy, Browser Claude, 2026-11-07** (own clone)
- `main` and `origin/main` at `a01974a` (`Merge pull request #9`) after `git fetch`. This confirms the owner's report that PRs #8 and #9 were merged.
- **Implemented locally** on branch `fix/dst-loading`, created from `a01974a`. Commit, push and a PR against `main` were authorised by the owner on 2026-11-07 (no merge). The commit hash, PR number and CI result are reported in chat and recorded at the next reconciliation, because a file cannot contain its own commit hash.
- **Verified locally** (Python 3.13.18):
  - `python -m pytest -q --ignore=tests/test_three_generator.py`: 67 passed, including the new DST tests;
  - `ruff check --select E4,E7,E9,F .`: all checks passed;
  - plain `ruff check .` (0.16.9): only the known `I001` in `src/dispatch.py`.
- **Reported by owner, 2026-11-07:** read-only checks of the real files around both clock changes (2019 and 2022). Their findings are recorded in section 10 and in D26.

**Verified by Browser Claude on 2026-11-07** (own clone; GitHub API through `gh api`)
- PR #8 (`docs/adequacy-direction`, head `137ea6c`): open, not merged, mergeable state "clean"; GitHub Actions `ci` run on `137ea6c` completed with conclusion **success**. `origin/main` still at `80a8a44`.
- Adequacy pipeline **implemented locally** on branch `feat/adequacy-pipeline`, created from `docs/adequacy-direction` because it needs PR #8's `PROJECT_STATE.md` and `docs/check_protocol_v6.md`.
- **Verified locally** (Python 3.13.18, pandas 3.0.5, NumPy 2.5.3, SciPy 1.18.1):
  - `python -m pytest -q --ignore=tests/test_three_generator.py`: 53 passed. This covers all adequacy tests and the smoke test.
  - Plain `python -m pytest -q`: collection error in `tests/test_three_generator.py` (`ModuleNotFoundError: No module named 'pyomo'`), a sandbox limitation, not a code change.
  - `ruff check --select E4,E7,E9,F .` (the default rule set of the pinned Ruff 0.1.6, run with Ruff 0.16.9): all checks passed.
  - Plain `ruff check .` with Ruff 0.16.9: only the known `I001` in `src/dispatch.py` (section 7), which does not reproduce under 0.1.6.
- A full-year synthetic run (two random balanced years of 17,520 half-hours) of `python -m src.adequacy.run` completed in about 4 seconds and wrote the four output files. This was a timing and plumbing check only, not a result.
- **Committed** `c89328b` on `feat/adequacy-pipeline`. **Pushed:** `origin/feat/adequacy-pipeline` at `c89328b` after `git fetch`. **PR #9** opened against `main`, open and not merged.
- **CI on `c89328b`** (GitHub Actions `ci`, push run 42309678474 and pull_request run 42309724729): both concluded **success**. The pull_request job log shows `numpy-2.5.3`, `pandas-3.0.5`, `scipy-1.18.1`, `pyomo-6.8.0`, `highspy-1.7.2` and `ruff-0.1.6` installed; `ruff check .` passed; and pytest reported `60 passed` (the 53 adequacy and smoke tests plus the 7 Pyomo tests). The workflow pins Python 3.12.
- This CI record was added in a follow-up documentation commit on the same branch.

**Reported by owner on 2026-11-06**
- Approved the adequacy implementation plan with eight clarifications (D24).
- Ran `check_eco2mix.py` on the éCO2mix national definitive data for 2019 and 2022 and supplied `eco2mix_checks.json`.
- Approved, through methodology notes v1–v6, the closed-system basis and the check protocol (D20); then the direction change to domestic adequacy (D15–D23).

**Check 1 results** (from the owner's JSON, read by Browser Claude on 2026-11-06)
- Sign conventions and balance closure: see Section 4.
- Net demand (with net hydro subtracted) and 2019 net exports, as computed: 361.8 TWh net demand and a net export of 58.5 TWh in 2019; 341.0 TWh net demand and a net import of 14.8 TWh in 2022.
- Exploratory adequacy brackets (fossil capacity = highest observed output, so pessimistic):
  - 2022 unmet energy between 0.11 and 2.6 TWh (peak 7.1–12.2 GW);
  - 2019 unmet energy between 0.004 and 0.43 TWh (peak 1.8–7.0 GW).
  - These are not results: capacities and the hydro treatment were provisional.

**Reported by owner on 2026-11-01**
- The original project was too big and too hard; the owner approved the rescope (D12), dropped the novelty requirement (D13) and adopted the 2-hour task rule (D14).
- The hardest parts were reading papers and the amount of new mathematics.
- The owner authorised Browser Claude to make repository changes (D10 amendment).

**Verified by Browser Claude on 2026-11-01** (after `git fetch origin`)
- `origin/main` at `1b70363` (`Merge pull request #6 from autumnfold/docs/github-username`).
- No commits on any branch between `e6592e3` (PR #5, Oct 15) and `9a560bf` (Oct 29, username change).

**Verified locally on 2026-10-14**
- After activating `.venv`, `pytest` collected 8 tests; all 8 passed in 0.52 seconds.
- `ruff check .` passed using pinned Ruff 0.1.6. Ruff 0.16.9 previously reported an `I001` import-formatting finding that did not reproduce under the pinned version.
- `python3 -m json.tool .claude/settings.json` succeeded.
- `git diff --check` produced no output.
- `CLAUDE.md` was verified to end with a newline.

**Asserted by source and test code inspected on 2026-10-14**
- `src/dispatch.py` explicitly negates the raw duals for both upper and lower capacity constraints and checks that the solver termination condition is optimal before loading the solution.
- The baseline test asserts total cost 2000, dispatch `(100, 20, 0)`, `lambda = 50`, `mu_max[G1] = 40`, `mu_min[G3] = 50`, and strong duality.
- Probe A asserts that the returned lambda lies in `[10, 50]` and that HiGHS currently returns the left endpoint, 10.
- Probe B asserts total cost 2400 at G1 capacity 90; Probe C asserts 4100 at capacity 60; the infeasibility test expects an exception when G1 capacity is 10.
- The Shapley-corner test asserts costs 2000, 2500, 3200, and 4200 for the four combinations shown in that test.
- `test_raw_pyomo_duals` separately constructs a model to assert raw dual signs; it does not test extraction through `solve_dispatch()`.

**Verified in local Git history**
- PR #2 merge commit: `bffcef8` (`Merge pull request #2 from jiuyueqiuu/chore/claude-code-config`).
- PR #3 merge commit: `b57fbf2` (`Merge pull request #3 from jiuyueqiuu/model/three-generator-kkt`).
- PR #3 merge changes include `PROJECT_STATE.md`, `requirements.txt`, `src/dispatch.py`, and `tests/test_three_generator.py`.
- Historical (before PR #4): in the earlier reconciliation, `HEAD`, `main`, and `origin/main` were reported at `b57fbf2`.
- PR #4 merge commit: `ef72b3c` (`Merge pull request #4 from jiuyueqiuu/chore/workflow`), with parents `b57fbf2` and `6c2a483`; it changed exactly `.claude/settings.json`, `CLAUDE.md`, and `PROJECT_STATE.md` (verified by Claude Code on 2026-10-14).
- PR #5 merge commit: `e6592e3` (Oct 15); PR #6 merge commit: `1b70363` (Oct 29) (verified by Browser Claude, 2026-11-01).

**Open deliverables**

| Deliverable | Owner | Due |
|---|---|---|
| ~~Approve (or amend) the adequacy implementation plan~~ | Owner | Done 2026-11-06 (D24) |
| Adequacy pipeline and tests, PR | Browser Claude | PR #9 opened 2026-11-07; CI success on `c89328b` |
| ~~Merge PR #8 and PR #9~~ | Owner | Done 2026-11-07 (reported by owner; `a01974a` on `origin/main`, verified by Browser Claude) |
| ~~Decide the Test B configuration for fallback data~~ | Owner | Done 2026-11-07 (D25) |
| ~~Clock-change policy (D26): review and merge PR #10~~ | Owner | Done 2026-11-24 (`a911009`) |
| ~~Run the clock-change comparison and the full pipeline on the real files~~ | Owner | Done 2026-11-07 and 2026-11-26 |
| ~~Restrict the `test_b` output to the official configuration and the one exploratory diagnostic (D25, D27)~~ | Browser Claude, then owner review | Done: PR #11 merged 2026-11-27 (`2258eab`) |
| 2022 balance-residual sensitivity, as a hypothetical perturbation, in its own PR (D27) | Browser Claude | When the owner authorises it |
| ~~Approve or amend the exam-proof schedule~~ | Owner | Done 2026-11-27 (D28) |
| ~~Review PR #13 (ENTSO-E raw download script) and merge it~~ | Owner | Done 2026-11-30 (`25677da`) |
| Installed capacities (lakes, pumped storage, fossil by technology; 2019, 2022), entered in `inputs/capacities.csv` with sources | Owner | Nov 29 (D27). **Not finalised by the Dec 6 freeze**, so not in the preliminary result (D28, D32). Source and scope decided (D33); entry deferred until after the exams |
| Mainland fossil capacities: exclude Corsica from the national ODRÉ values (2019: the unexplained 120 MW; 2022: reference date and fuel classification); explain the 2022 national/regional inconsistency of 38 MW; lakes from a register-based classification; check the pumped-storage definition and date (D33) | Owner (Browser Claude assists) | After the exams |
| ~~ENTSO-E feasibility (≤ 2 sessions): downloads, parser and reconstruction~~ | Owner (downloads), Browser Claude (code) | Done: downloads reported by owner; reconstruction merged (PR #15, #16); go/no-go decided 2026-12-05, three days late (D31) |
| ~~Decide the reconstruction rules R1–R5 and authorise the PR~~ | Owner | Done 2026-11-30 (D30) |
| ~~Review PR #15 and #16; run the reconstruction and the nuclear validation on the full data~~ | Owner | Done 2026-12-05 (merged `9f98bfa`, `ef93913`; runs reported by owner) |
| ~~Inspect coverage and the nuclear validation, compare with Kd, then set the go/no-go criteria~~ | Both | Done 2026-12-05 (D31 (3): provisional benchmarks) |
| 2 of the 4 institutional sources read and recorded, starting with RTE's winter 2022–23 analysis and its December findings (D27) | Owner | Dec 6 (D28). *Partly done:* RTE's analysis read at overview level with a preliminary, assisted record (section 11). The second source was not completed and is **cut** from the preliminary deliverable (D28; confirmed by owner, 2026-12-06). Technical reading of RTE's December sections: when preparing the research note after the exams |
| Re-evaluate the counterfactuals with the improved inputs (D27) | Both | After the capacities and the ENTSO-E decision |
| ~~Freeze the preliminary result~~ | Owner | Decided 2026-12-05 (D31 (4)); takes effect Dec 6: the 2026-11-26 proxy-based cases, with stated limitations |
| Research figure (follow-up PR) | Browser Claude drafts, owner reviews | Dec 19–Jan 10 (D28) |
| Per-reactor generation (ENTSO-E A73): extend the downloader and compare each reactor's output with its declared outages, September–December 2019 first (D31 (5)) | Browser Claude (code), owner (runs) | After the first research note, subject to the January internship priorities; bounded so it does not delay the note (D32 (3)) |
| Independent historical nuclear availability and outage records for 2019, to set against the reconstruction (D31 (5)) | Owner | After the first research note (D32 (3)) |
| Two-page research note, with the September–December 2019 availability gap and the proposed A73 investigation as an explicit limitation (D32 (2)) | Owner (Browser Claude reviews) | Jan 10 |
| ~~November exam dates~~ | Owner | Done 2026-11-24 (week of 14 Dec) |

*Superseded on 2026-11-06:* the Nov 7 data-check deliverable (done through check 1), the Nov 15 five-source literature target (replaced by D22), and the cost-model milestones of D12 (moved to the secondary objective, D21).

**Current blockers:** the preliminary results span a factor of about 20 in magnitude. The reconstruction cannot narrow the 2019 side until the September–December 2019 gap is explained (D31); the installed capacities are unfinished.

## 12. Session protocol and roles

### Owner
- Makes project, scope, deadline, and methodology decisions.
- Derives mathematical arguments and proofs intended for the report.
- Performs all merges, and all other Git writes except the Browser Claude branch/PR exception (D10).
- Confirms proposed dates and unresolved choices. Reviews diffs before deciding whether to apply changes. Reports each PR number and CI status to Browser Claude, and reports any moved deadline before the date.
- Keeps tasks to about 2 hours, each ending in a commit; reports any task untouched for 3 days (D14).

### Claude Code
- Reads this file before each task and briefly states current status and the next concrete action.
- Implements and tests approved code/documentation changes on a feature branch; does not perform Git writes.
- Must not switch branches or discard changes without explicit owner approval.
- At the end of a meaningful task, updates Sections 10 (unverified items), 11 (status/deliverables), and 13 (change log) itself, using dated evidence. It must not silently change project decisions in Sections 1, 3, 5, or 6; propose material changes for owner confirmation.
- Gives a concise handoff in chat: changed files, exact checks and results, unverified items, and owner decisions needed.
- Never claims to have inspected a live repository, machine, CI run, or browser state unless evidence was supplied. Ask for raw terminal output or logs when needed.

### Browser Claude
- Advises, researches, reviews pull requests, and audits this file against the repository.
- Since 2026-11-01 (D10 amendment): may commit and push to a feature branch and open a PR when the owner asks; never merges, never rewrites history, never pushes to `main`.
- Since 2026-11-06 (D23): leads the adequacy pipeline and its tests; takes a more active role in shaping the project, and brings any change of project direction to the owner for decision.
- Finds readable sources for the owner (Section 2: paper reading is the hardest part).
- Does not maintain a separate canonical status copy.
- Distinguishes observed GitHub evidence from statements reported by the owner or another assistant.

### Shared rules
- The owner derives mathematical arguments by hand first. AI may explain concepts, provide hints, check the owner's reasoning, and locate errors; AI must not write derivations or proofs intended for the owner's report.
- Agents may not merge, rebase, reset, revert, cherry-pick, tag, rewrite Git history, or delete branches. Only Browser Claude may commit and push, and only to a feature branch (D10).
- Distinguish local implementation, local verification, commits, remote pushes, merges, and CI results. Identify whether each fact was verified locally, observed in Git history, asserted by supplied tests, or reported by the owner/Browser Claude.
- Ask the owner about priorities, deadlines, project direction, and genuinely ambiguous decisions. Record proposals as **Proposed** rather than silently deciding.
- Keep this file canonical. Do not create duplicate project-status or decision logs. `ASSUMPTIONS.md` is reserved for numerical assumptions and their sources.

## 13. Change log

- 2026-09-29: initial project-state document; initial repository, scope, and timeline recorded.
- 2026-10-14: reconciliation prepared from local repository evidence and the Browser Claude update supplied by the owner. KKT implementation and merge history are recorded separately from remaining owner learning deliverables. Previously recorded local checks: pinned Ruff 0.1.6 passed, 8 tests passed, and `git diff --check` passed. GitHub Actions status, novelty, data licences, and full-year implementation remain unverified; public visibility was reported by the owner on 2026-09-29.
- 2026-10-14: workflow reconciliation: recorded role split (D10), owner-only Git history writes, owner-authored mathematical derivations, D6 pending owner confirmation, the value-function subgradient correction, evidence labels, the `test_raw_pyomo_duals` testing limitation, and the `dsh` decision as open. October 15 remains proposed; the Oct 17 placeholder was removed.
- 2026-10-14: recorded the PR #4 merge (`ef72b3c`, second parent `6c2a483`; it changed `.claude/settings.json`, `CLAUDE.md`, and `PROJECT_STATE.md`), verified in local Git history by Claude Code after `git fetch origin`. Removed the obsolete claims that `.claude/settings.json` and `CLAUDE.md` were modified and uncommitted. Updated the D7 evidence and the branch-cleanup listings. The GitHub Actions result for PR #4 remains unverified.
- 2026-10-29: recorded the GitHub username change from `jiuyueqiuu` to `autumnfold` (reported by owner). Updated the repository URL in section 5 and verified the new URL by cloning (Claude Code). The PR #2–#4 merge records in section 11 keep their original commit messages, which still name `jiuyueqiuu`. The owner's local remote update is recorded as unverified in section 10.
- 2026-10-22 and 2026-10-25 (recorded retrospectively on 2026-11-01): the owner moved the Oct 22 gate to Oct 25, then to Nov 1.
- 2026-11-01 (Browser Claude, owner-authorised): **rescope.** D12 (load-duration-curve merit-order model, 3 drivers, 2019→2022, sensitivity analysis, 8–10 page report), D13 (novelty not required), D14 (2-hour task rule); D1 narrowed; D2 and D8 superseded; D6 resolved; D10 amended (Browser Claude may push branches and open PRs). Rewrote Sections 1, 3, 4, 6, 9, 10, 11 accordingly; added `docs/literature.md` and `docs/data_feasibility.md`; updated the project description in `CLAUDE.md`.
- 2026-11-06 (Browser Claude, owner-authorised): **direction change to domestic adequacy.** Recorded check 1 results; D15 (adequacy primary), D16 (two drivers, nuclear and fossil grouped), D17 (metrics), D18 (import wording), D19 (pumped storage), D20 (methodology basis, v6 frozen, section 8.1 removed from the core), D21 (cost attribution secondary), D22 (four institutional sources), D23 (Browser Claude leads the pipeline). D1, D6 and D12 annotated as partly superseded. Rewrote Sections 3, 4, 6, 9 and the open deliverables; updated 10 and 11; added `docs/check_protocol_v6.md`; updated the source list in `docs/literature.md`. The adequacy implementation plan is recorded as Proposed.
- 2026-11-07 (Browser Claude, owner-authorised under D23): **adequacy pipeline.** Recorded D24 (implementation plan approved with eight clarifications). Added `src/adequacy/` (data, inputs, allocation, scenarios, shapley, checks, run), 53 synthetic-data tests, `docs/adequacy_model.md` (specification and function map), `ASSUMPTIONS.md`, `inputs/capacities.csv` (a template), `numpy`, `pandas` and `scipy` pins, and `results/` in `.gitignore`. Updated Sections 3, 4, 5 (D24; the open Test B question; Browser Claude's choices recorded as Proposed), 7, 10 and 11 (PR #8 CI result read through the GitHub API; local test and Ruff results; new deliverables). No real-data result exists yet. Committed `c89328b`, pushed, PR #9; a follow-up commit records the CI success of `c89328b` (60 passed, pinned Ruff passed).
- 2026-11-07 (Browser Claude, owner-authorised): **Test B decisions and clock-change policy.** Recorded D25 (SciPy HiGHS approved; official Test B unchanged and not evaluated until reconstructed availability exists; one exploratory fallback diagnostic) and D26 (clock-change policy, with the owner's six requirements). In Section 5, the open Test B question is resolved, and the "keep duplicates" choice is recorded as rejected. Section 4 corrects check 1's "17,520 rows, complete". Sections 10 and 11 record the resolved duplicates, the autumn uncertainty and the 2019 02:00 hypothesis (not established), the residual kept open, the local verification of the `fix/dst-loading` branch, and new deliverables, including ENTSO-E UTC load for the two autumn nights. Code: `src/adequacy/data.py` (policy, exact-grid validation, audit), `src/adequacy/compare_dst.py` (new), `run.py` (`data_audit.csv`, refactored into `load_inputs` and `analyse`), and `checks.py` (flagged rows left out of the availability check). Tests: `tests/test_adequacy_dst.py` (new); `conftest.py`, `test_adequacy_data.py` and `test_adequacy_run.py` rewritten around full synthetic years in the ODRÉ layout. Docs: `docs/adequacy_model.md` (section 2.1; Test B text per D25). Committed on `fix/dst-loading` with owner authorisation; PR against `main`, not merged.
- 2026-11-26 (Browser Claude, owner-authorised): **first real-data results recorded.** PR #10 merge (`a911009`) and its CI; the owner's clock-change comparison (2026-11-07) and full pipeline run (2026-11-26); Browser Claude's consistency checks of the outputs; preliminary scenario and Shapley results (December concentration, large interaction, magnitude not robust); outstanding limitations in section 10 (availability stand-ins, hydro proxies, open 2022 residual, peak-metric coincidence). Added D27 (priorities; Test B reporting; residual as a hypothetical perturbation in its own PR). Section 5 gains the exam-proof schedule and the Dec 2 ENTSO-E go/no-go, both Proposed. Exam dates resolved. Deliverables updated (capacities due Nov 29; PR #11 opened). No code changes in this commit.
- 2026-11-27 (Browser Claude, owner-authorised): **schedule approved (D28); autumn-pass hypothesis withdrawn (D29).** Recorded the PR #11 and #12 merges, ENTSO-E API access and the owner's two autumn-night load downloads. Recorded the D29 reasoning: RTE's 2019 ENTSO-E data lack 00:00–01:00 UTC, consistent with the published timestamps; this is not a proof; the timestamps are kept and the question closed. Section 6 rebuilt to D28. ENTSO-E go/no-go reframed as feasibility. PR #13 recorded. Same commit: `src/adequacy/data.py` replaces the audit's `hypothesis` field with `pass_note`, recording the withdrawal and the remaining uncertainty for 2019 02:00 (no data change). `tests/test_adequacy_dst.py` and `docs/adequacy_model.md` section 2.1 were updated accordingly.
- 2026-11-30 (Browser Claude, owner-authorised for the PR, D30): **ENTSO-E feasibility work.** Recorded the PR #13 and #14 merges (`25677da`, `a6c2f11`) and the CI success on `a6c2f11`, the owner's downloads and sample, and what the sample shows (overlapping pages, cancelled revisions, the production-unit join, partial fossil coverage, the coal capacity conflict, declared modulation). Added the reconstruction (`src/adequacy/entsoe_availability.py`), its tests, `docs/adequacy_model.md` section 4.1 and two `ASSUMPTIONS.md` rows plus two settings. Proposed rules R1–R5, then the owner's decision D30 the same evening: R1–R5 decided, discrepancies kept in the audit, nuclear validation kept apart from adequacy (`src/adequacy/nuclear_validation.py`, tests), run.py-format output only with a sourced top-up, Kd reference values recorded. Open items listed in section 5. Installed capacities marked overdue.
- 2026-12-05 (Browser Claude, owner-authorised; PR #16, merged as `ef93913`): recorded the PR #15 merge (`9f98bfa`) and CI results, the owner's 2022 reconstruction coefficients (0.544 and 0.548 against Kd 58.1%) and the 2019 failure (8 incomplete records, all 5 events of SPEM pointe, a unit not in the 2019 list); added the fix for incomplete records, with tests. The Dec 2 go/no-go row is marked slipped.
- 2026-12-05 (Browser Claude, owner-authorised documentation-only PR, not merged at the time of writing): **go/no-go and the December 6 freeze (D31).** Recorded the PR #16 merge (`ef93913`) and its CI results; the owner's full-data reconstruction and nuclear-validation results (coefficients against Kd, excesses by month, the shift test, the September–December 2019 daily diagnostic) and Browser Claude's analysis of them; decision D31; the frozen preliminary result and its limitations; open questions (the 2019 gap, the 2022 conditions for a final go, late capacities and the freeze, scheduling of the per-reactor check). Capacities and the RTE reading recorded as unfinished as of Dec 5. Updated the same evening with D32 (no last-minute rerun; note first, with the 2019 gap as a limitation; the A73 investigation after the note), which resolves the two questions D31 left open.
- 2026-12-06 (Browser Claude, owner-authorised documentation-only PR, not merged at the time of writing; no capacity values entered, per D33 (5)): recorded the PR #17 merge (`2a08e0a`) and its CI result; decision D33 (installed-capacity source and geographic scope); the capacity evidence (the owner's local table, the national and regional ODRÉ values, ENTSO-E's per-type values, the Corsican fleet); open items: mainland fossil values not finalised, Corsica 2022 reference date and fuel classification, the unexplained 120 MW in Corsica 2019, the unresolved 38 MW national/regional inconsistency in 2022 (not an uncertainty bound), the EDF SEI warning on the 2019 register, lakes blank, the pumped-storage definition; capacities marked as not part of the preliminary result.
- 2026-12-06 (Browser Claude, owner-authorised documentation-only PR, not merged at the time of writing): recorded the PR #18 merge (`36e6b05`) and CI; RTE's winter 2022–23 analysis as an overview-level reading with a preliminary record assisted by another AI tool, not independently verified by the owner, with Browser Claude's partial check against the sources it could reach; the second institutional source cut from the preliminary deliverable under D28 (confirmed by owner).
- 2026-12-19 (Browser Claude, requested by the owner as hands-on work for the AI-literacy project; three commits pushed to `env/base-layer-v1` and a PR opened at the owner's request under D10; not merged): **tooling base layer.** Three commits move rules from prose into checks: a current, configured Ruff with its findings fixed; the code base formatted, with formatting checked in CI; Claude Code guardrails (no edits under `data/`, a lint-and-format hook after every edit, a test that forbids `noqa` and `type: ignore`). Details and verification in section 7; unverified items in section 10. No project decision, data file or modelling code changed in behaviour.
