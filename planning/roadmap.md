# CircuForge · Wave2Circuit Research Edition

Version 2.1.0 · assembled 2026-11-26 · architecture assumptions to verify in current environment

Owner-selected simple local desktop and v0.3.1 compact-window repair are accepted within local scope. Latest screen-independent gate: 525 core tests, four earlier Tk layout checks, 113 matching Python hashes, 37 matching package files and 31 operational calls (22 raw audited, nine JSON matched); prior visible compact call separately retained. Final checks used withdrawn widgets and independent raw physics audits after owner requested the laptop screen free; no new pixel/visual QA claimed. Prior research, failures and source-bound bundles remain historical. v0.3.1 was merged into main via PR #2. P5-C3 adds a local HTML comparison report from existing evidence. All model/Freebuff cycles are closed; PCB, advanced work and deployment remain deferred. Preserve the owner's screen preference.

**Unconfirmed premise:** Confirmed project direction: inverse analog circuit design and optimization, not a generic circuit tutoring product. Specific algorithms, hosting and performance targets remain engineering hypotheses.

## Destination and scope

Given a validated filter specification, synthesize constrained analog circuit candidates, simulate them using real ngspice runs, optimize component values, quantify tolerance robustness, and report reproducible evidence. AI is an optional, benchmarked proposal mechanism—not the source of numerical truth.

Research-first MVP with a usable local demo, two supported RC filter families, deterministic baseline optimizers, tolerance analysis, and published reproducible experiments. No 100-user or full PCB promise.

Provisional 12-week two-person, part-time plan (roughly 12–15 team hours per person weekly). Phase gates and actual test evidence take precedence over dates. An MVP may take longer depending on simulator setup.

The estimates are active-work planning assumptions, not model runtime or billing estimates. Current task statuses and evidence follow. Phase dates are relative to kickoff.

### Launch scope

- Local-first Python engine, ngspice executable integration and tested AC-analysis pipeline on RC low-pass, then RC high-pass.
- Structured circuit-design specification; basic validation, units, allowlisted topology templates, parameter bounds and physically meaningful target checks.
- Numerical baseline optimization (grid/random search and SciPy differential evolution); repeatable seeds and a fixed simulation budget.
- Tolerance evaluation of candidate designs with explicit assumptions, reproducible Monte Carlo sampling and valid reference calculations.
- CLI and minimal result visualization/export (CSV/JSON/PNG); compact web UI only after verified core.
- Research benchmark (initially 20 curated cases, expandable to 50–100), baselines, metrics, failure analysis and documentation.

### Deferred scope

- RLC and active topologies after independent fixtures and reviewer validation.
- LLM proposal agent with structured tools, explicit cost caps and measured comparison to non-LLM baselines.
- Manufacturer SPICE models and a verified compatibility registry, followed by a KiCad schematic export proof of concept. An explicit go decision unlocks optional manual 2D placement and a 3D preview of the same simple board in CircuForge.
- Datasheet RAG, fine-tuning, image/OCR, full schematic editor, real-board hardware tests, production multi-user hosting.

## First 48 hours

### Human: Check workstation and scope

Install Python and ngspice or document the blocking installation issue; agree on Windows support, one selected filter family, budget, and handoff ownership. Avoid adding API credentials.

### Codex: Prove first ngspice run

Create the typed RC low-pass example, run a noninteractive AC sweep with a hard timeout, parse the output, calculate the −3 dB cutoff and check against the analytic RC reference.

### Human: Validate physical assumptions

Review voltage reference, source/load constraints, allowed component ranges, tolerance distributions and meaningful filter targets before the first optimization benchmark.

## Intended user journey

### 1. Specify

Enter filter type, cutoff frequency, source/load assumptions, acceptable error, allowed E-series values and component bounds. Invalid or infeasible specs get explicit reasons.

### 2. Synthesize

Choose an allowed RC topology and generate a safe parameterized SPICE netlist; maintain provenance of every candidate.

### 3. Simulate and optimize

Run bounded ngspice AC sweeps; extract transfer function and measured cutoff, compare against analytic reference and optimize candidates using baseline algorithms.

### 4. Verify and report

Compare target vs simulated response, tolerance sensitivity and search cost; export reproducible artifacts and disclose limitations.

## Phase workflow

Critical path: P0 → P1 → P2 → P3 → P4 → P5 → P6 → P7. P8 is optional after validated research MVP.

Technical phase gates use tested automatic acceptance under the owner delegation recorded in AGENTS.md. A status change alone does not prove completion. Explicit owner approvals for spending, remote publishing and other restricted operations remain separate. Deferred work needs a recorded reason; critical correctness, isolation and data-loss failures must be resolved.

### P0: Review reference circuit

**Window:** Week 1 · Launch path

**Outcome:** Environment, constraints and first executable SPICE proof.

**Phase dependencies:** None

**Exit gate:** ngspice executable detected; one low-pass test netlist generates a valid AC output, or failure logged with installation instructions.

**Gate status:** passed

**Gate evidence:** Owner explicitly confirmed Phase 1 circuit/result review on 2026-11-19; automated evidence: 122 passing tests and eight genuine reference cases. See docs/DECISIONS.md. This is not Phase 2 or push authorization.

#### P0-H1 · Human · Agree boundaries

Status: done · Estimate: 2 active hours

**Action:** Choose supported platform, source amplitude/load assumptions, component ranges and compute budget; review design safety.

**Deliverable:** docs/DECISIONS.md with bounded MVP decisions.

**Acceptance:** No unsupported circuits or implicit idealizations in requirements.

**Depends on:** None

**Evidence:** Project owner explicitly stated on 2026-11-19: بازبینی کردم و Phase 1 را تأیید می‌کنم. Owner acceptance covers the documented ideal-source/load, continuous RC assumptions and circuit/reference results. See docs/DECISIONS.md. No separate peer/hardware signoff asserted.

#### P0-C1 · Codex · Scaffold tested Python project

Status: done · Estimate: 4 active hours

**Action:** Create pyproject.toml, src package, pytest scaffolding, .gitignore, tooling docs and executable path detection.

**Deliverable:** Installable local package and ngspice preflight command.

**Acceptance:** pytest passes on deterministic tests even if ngspice missing; missing simulator is reported clearly.

**Depends on:** None

**Evidence:** Installable package built and installed locally; pytest unit tests pass; missing simulator preflight tested. See docs/DEVELOPMENT.md.

#### P0-C2 · Codex · Run first SPICE smoke test

Status: done · Estimate: 4 active hours

**Action:** Generate allowed RC netlist in temp directory and call ngspice non-interactively with timeout.

**Deliverable:** Test fixture plus captured AC sweep output.

**Acceptance:** On installed ngspice, genuine exit 0 and numeric sweep; no fake output fallback.

**Depends on:** P0-C1

**Evidence:** ngspice-47 console exit 0; 601 real AC rows; evidence/lowpass-2026-11-18/{stdout.log,response.csv,report.json}.

#### P0-H2 · Human · Review reference circuit

Status: done · Estimate: 2 active hours

**Action:** Review RC low-pass schematic, correct ground, source and load assumptions with teammate.

**Deliverable:** Signed-off idealized fixture and expected fc.

**Acceptance:** Expected fc and assumptions independently confirmed.

**Depends on:** P0-C2

**Evidence:** Project owner explicitly stated on 2026-11-19: بازبینی کردم و Phase 1 را تأیید می‌کنم. Owner acceptance covers the documented ideal-source/load, continuous RC assumptions and circuit/reference results. See docs/DECISIONS.md. No separate peer/hardware signoff asserted.

### P1: Verify RC low/high-pass fixtures

**Window:** Weeks 2–3 · Launch path

**Outcome:** Typed specs, safe netlists and independently checked transfer functions.

**Phase dependencies:** P0

**Exit gate:** RC cutoff and amplitude/phase checks pass analytical fixtures; invalid specs rejected.

**Gate status:** passed

**Gate evidence:** Owner explicitly confirmed Phase 1 circuit/result review on 2026-11-19; automated evidence: 122 passing tests and eight genuine reference cases. See docs/DECISIONS.md. This is not Phase 2 or push authorization.

#### P1-C1 · Codex · Define typed circuit specifications

Status: done · Estimate: 6 active hours

**Action:** Define Pydantic models for RC type, cutoff, source/load, units, ranges and E-series policy; reject invalid.

**Deliverable:** schemas, unit tests and examples.

**Acceptance:** Invalid freq, nonpositive elements, unsupported topology and out-of-range values fail clearly.

**Depends on:** P0-C1

**Evidence:** Pydantic SI schemas, low/high-pass types, continuous-value policy, explicit ideal source/load and bounds/infeasibility/injection tests. Review fixes enforce at least two sweep samples and tolerance-aware target feasibility; 122 tests pass, including four genuine fixed-target CLI cases.

#### P1-C2 · Codex · Implement ngspice adapter

Status: done · Estimate: 8 active hours

**Action:** Subprocess integration with allowlisted templates, timeout, logs, temp dirs, return codes, failure reports.

**Deliverable:** simulator interface and tests.

**Acceptance:** No arbitrary command injection or unrestricted .include; proper failure on absent ngspice.

**Depends on:** P0-C2, P1-C1

**Evidence:** Real ngspice integration plus timeout, output-limit, absent binary, launch and nonzero-exit tests; full frequency grid and partial-search failures verified. Isolated test environment: 122 tests passed, including genuine two-sample sweeps and fixed-target low/high-pass CLI cases. See docs/DEVELOPMENT.md.

#### P1-C3 · Codex · Extract AC metrics

Status: done · Estimate: 7 active hours

**Action:** Parse complex AC response, interpolation of −3 dB cutoff, gain/phase arrays.

**Deliverable:** metrics and analytic comparison tests.

**Acceptance:** Measured cutoff agrees with analytic first-order RC within documented discretization tolerance.

**Depends on:** P1-C2

**Evidence:** Complex response and phase checked against analytic references. Additional eight real electrical review cases span four distinct cutoff scales per topology; all passed with max cutoff error 0.005891%. See docs/PHASE1_REVIEW.md and scripts/verify_phase1.py; owner review accepted on 2026-11-19 (docs/DECISIONS.md).

#### P1-H1 · Human · Verify RC low/high-pass fixtures

Status: done · Estimate: 3 active hours

**Action:** Cross-check both topologies, source/load simplifications and expected phase behavior.

**Deliverable:** Reference examples and review notes.

**Acceptance:** At least 4 reference cases with analytical solutions and independently checked expectations.

**Depends on:** P1-C3

**Evidence:** Project owner explicitly stated on 2026-11-19: بازبینی کردم و Phase 1 را تأیید می‌کنم. Owner acceptance covers the documented ideal-source/load, continuous RC assumptions and circuit/reference results. See docs/DECISIONS.md. No separate peer/hardware signoff asserted.

### P2: Inspect failed optimizations

**Window:** Weeks 4–5 · Launch path

**Outcome:** Target cutoff to optimized RC values under physical constraints.

**Phase dependencies:** P1

**Exit gate:** Two optimizer baselines run on valid test cases with equal simulation budgets.

**Gate status:** passed

**Gate evidence:** Owner delegated technical acceptance to automatic checks. phase2-engineering-v1 passed: 170 tests without skips, 5 cases and 771 fresh raw calls audited, 3 design passes/12 misses retained. P2-H1 is superseded by P2-C4, not a human signoff. See docs/AUTOMATIC_ACCEPTANCE.md.

#### P2-C1 · Codex · Define objective and feasibility

Status: done · Estimate: 6 active hours

**Action:** Implement target cutoff/response objective and constraint handling; return infeasible reasons.

**Deliverable:** objective tests and schema.

**Acceptance:** No optimization of invalid netlists or unsupported targets; units consistent.

**Depends on:** P1-C3

**Evidence:** Typed objective/evaluation records distinguish constraints, simulator exit, reference verification and target error. Seven focused unit cases passed for bounds/topology rejection, objective, failures, caching and hard call caps; see tests/unit/test_objective.py and docs/PHASE2.md.

#### P2-C2 · Codex · Seeded random and grid baselines

Status: done · Estimate: 7 active hours

**Action:** Build deterministic baseline with budgets, E-series optional, call counting and structured output.

**Deliverable:** baseline algorithm and tests.

**Acceptance:** Repeat with fixed seed yields identical candidate list and metrics.

**Depends on:** P2-C1

**Evidence:** Seeded random and deterministic log-grid baselines verified by budget/replay tests and real ngspice integrations. Five-case review: 64 calls per method on four free domains, 1 on the fixed domain. Actual calls matched across all three methods; see docs/PHASE2.md.

#### P2-C3 · Codex · SciPy differential evolution

Status: done · Estimate: 8 active hours

**Action:** Run bounded differential evolution and compare on same max SPICE calls; cache duplicate points.

**Deliverable:** optimizer interface and comparative report.

**Acceptance:** Budget cap respected, results exportable and comparable.

**Depends on:** P2-C2

**Evidence:** Public SciPy differential_evolution with seeded Generator, no polishing, serial execution, exact cache and hard mid-generation call cap. Full suite: 154 passed. Five-case single-seed comparison exported 15 reports and 771 genuine call artifacts; misses are reported. P2-H1 review remains pending.

#### P2-H1 · Human · Inspect failed optimizations

Status: deferred · Estimate: 3 active hours

**Action:** Review infeasibility and performance failures against expectations; decide ranges.

**Deliverable:** Failure-mode notes and accepted constraints.

**Acceptance:** At least 5 varied cases with human review and no fabricated wins.

**Depends on:** P2-C3

**Evidence:** Owner explicitly requested removal of manual technical review on 2026-11-19. Replaced by tested automatic P2-C4; no human review is claimed. See docs/DECISIONS.md and docs/AUTOMATIC_ACCEPTANCE.md.

#### P2-C4 · Codex · Automatic technical acceptance

Status: done · Estimate: 4 active hours

**Action:** Run full tests without skips, fresh bounded comparisons and raw-response/physics/metric/budget audit; block on missing or inconsistent evidence.

**Deliverable:** scripts/accept_phase2.py, evaluation/acceptance.py and machine-readable acceptance.json.

**Acceptance:** A complete fresh run passes phase2-engineering-v1 without manual review while preserving measured target misses; corrupted/skipped/failed evidence blocks it.

**Depends on:** P2-C1, P2-C2, P2-C3

**Evidence:** Observed automatic acceptance on 2026-11-19: 170 full-suite tests passed without skips; 771 fresh real calls audited; 3 target passes and 12 misses preserved; manual_review_required=false. See docs/AUTOMATIC_ACCEPTANCE.md and external Automatic_Acceptance/phase2-2026-11-19/acceptance.json.

### P3: Reproducible benchmark and automatic audit

**Window:** Weeks 6–7 · Launch path

**Outcome:** Versioned cases, repeatable multi-seed comparisons and saved evidence.

**Phase dependencies:** P2

**Exit gate:** At least 20 benchmark cases run with logged seeds/configs/results and readable summary.

**Gate status:** passed

**Gate evidence:** phase3-reproducibility-v2 passed with 198 tests, 20 normalized-distinct cases, 3 seeds and 3060 real calls across two audited runs. Equal budgets and exact numerical replay verified; 18 passes/126 misses/36 rejections per run preserved. P3-H1 superseded by P3-C3; no human signoff.

#### P3-C1 · Codex · Benchmark schema and cases

Status: done · Estimate: 7 active hours

**Action:** Create 20 curated RC tasks spanning cutoff and feasible bounds; no duplicated disguised cases.

**Deliverable:** JSON cases and provenance.

**Acceptance:** Every case has target, bounds, accepted error and expected feasibility.

**Depends on:** P2-C1

**Evidence:** Benchmark v2.0 validates 20 distinct normalized RC tasks, 16 feasible including 2 fixed controls and 4 expected infeasible. Original v1 scale duplicates are retained as a rejection regression. Full suite 198 passed; see examples/benchmark-v2.json and docs/PHASE3.md.

#### P3-C2 · Codex · Evaluation harness

Status: done · Estimate: 9 active hours

**Action:** Run fixed-seed trials with equal call budgets, log runtime, failures, environment and configs.

**Deliverable:** benchmark runner and result files.

**Acceptance:** Re-run yields same numerical results within documented tolerances.

**Depends on:** P3-C1, P2-C3

**Evidence:** Observed real 20-case x 3-seed x 3-method run and independent replay: 180 trials and 1530 calls per run, 3060 audited calls total. Candidate/metric traces match exactly, latency excluded. All method budgets matched; see docs/PHASE3.md and external Automatic_Acceptance/phase3-v2-2026-11-19.

#### P3-H1 · Human · Audit baseline fairness

Status: deferred · Estimate: 4 active hours

**Action:** Audit 5 cases, acceptance logic, runtime measurement and success definitions.

**Deliverable:** Audit notes and correction list.

**Acceptance:** Clear definition of simulation success, numerical success and invalid candidate.

**Depends on:** P3-C2

**Evidence:** Superseded under owner's automatic technical-review delegation by tested P3-C3. No human review is claimed. Physics, fairness, failure definitions, runtimes and all 20 cases are automatically audited.

#### P3-C3 · Codex · Automatic benchmark acceptance

Status: done · Estimate: 5 active hours

**Action:** Reject duplicate normalized tasks, run complete tests and two fresh benchmarks, audit raw physics/accounting and exact numerical replay.

**Deliverable:** scripts/accept_phase3.py and versioned machine-readable acceptance.json.

**Acceptance:** phase3-reproducibility-v2 passes without skips, missing/inconsistent evidence or manual waiver; target misses and expected infeasible rejections remain distinct.

**Depends on:** P3-C1, P3-C2

**Evidence:** Observed 2026-11-19: 198 tests without skips, 20 cases/3 seeds, 3060 fresh final-dataset calls audited across two exact numerical replays. Per run 18 control design passes, 126 misses, 36 expected infeasible rejections; zero simulation failures. See docs/PHASE3.md.

### P4: Tolerance experiment and automatic audit

**Window:** Week 8 · Launch path

**Outcome:** Demonstrate robust vs nominal design tradeoffs.

**Phase dependencies:** P3

**Exit gate:** Robustness runs reproduce quantiles and performance comparison with declared tolerance model.

**Gate status:** passed

**Gate evidence:** phase4-tolerance-v1 passed: 234 tests, declared independent uniform tolerance model, two cases/two seeds, matched 96 calls/method/trial and 1536 raw calls including exact replay. Quantiles/pass rates and negative tradeoffs preserved. P4-H1 deferred/superseded by P4-C3, not human-approved. See docs/PHASE4.md.

#### P4-C1 · Codex · Monte Carlo model

Status: done · Estimate: 7 active hours

**Action:** Seeded tolerance sampling, explicit distributions and sampling budget; compute quantiles and pass rate.

**Deliverable:** robustness module and tests.

**Acceptance:** Fixed-seed Monte Carlo repeatability; nominal vs tolerance statistics shown separately.

**Depends on:** P3-C2

**Evidence:** Typed independent uniform R +/-1% / C +/-5% multiplicative model, separate training/holdout RNG streams, explicit simulation envelopes, measured empirical quantiles and pass rates with failed-sample blocking. Full suite: 234 tests without skips; real raw-data statistics reproduce. See docs/PHASE4.md.

#### P4-C2 · Codex · Robust objective experiment

Status: done · Estimate: 8 active hours

**Action:** Add tolerance-aware penalty and comparison under matched total simulation budgets.

**Deliverable:** ablation report and plots.

**Acceptance:** Report measured tradeoffs without claiming improvement if unsupported.

**Depends on:** P4-C1

**Evidence:** Prespecified two-case/two-seed nominal-vs-robust random-search comparison: 64 training +32 fresh holdout calls/method/trial. Each run has 8 trials and 768 actual calls; 1536 audited calls including exact replay. Report/PNG retain negative tradeoffs; no robust superiority claimed. See docs/PHASE4.md.

#### P4-H1 · Human · Review tolerance assumptions

Status: deferred · Estimate: 3 active hours

**Action:** Choose tolerance ranges, correlation assumptions and interpretation limits.

**Deliverable:** Assumptions and research decision log.

**Acceptance:** No simulated confidence described as hardware performance guarantee.

**Depends on:** P4-C1

**Evidence:** Superseded by tested automatic P4-C3 under owner delegation. Explicit illustrative distribution, independence/pairing, sample budgets and interpretation limits are recorded in docs/DECISIONS.md and docs/PHASE4.md. No human signoff or hardware guarantee asserted.

#### P4-C3 · Codex · Automatic tolerance-study acceptance

Status: done · Estimate: 4 active hours

**Action:** Run full tests and two fresh declared tolerance experiments; independently audit raw physics, factors, objective/selection, holdout partitions/statistics, equal budgets and exact replay.

**Deliverable:** scripts/accept_phase4.py, robust_acceptance.py, acceptance.json and comparison plots.

**Acceptance:** phase4-tolerance-v1 passes without skipped/failed/inconsistent evidence; no optimizer win or manual waiver required, and failures/limitations remain explicit.

**Depends on:** P4-C1, P4-C2

**Evidence:** Observed on 2026-11-19: 234 tests without skips, 1536 real raw calls audited across two exact numerical replays; 96 actual calls/trial for both methods. All nominal designs missed 0.1%; each method had 3 passes in 128 paired holdout observations, not a hardware-yield estimate. See docs/PHASE4.md and external Automatic_Acceptance/phase4-final-2026-11-19/acceptance.json.

### P5: Local CLI/API and automatic install walkthrough

**Window:** Weeks 9–10 · Launch path

**Outcome:** CLI/API and optional UI make verified results inspectable.

**Phase dependencies:** P4

**Exit gate:** Automatic clean-install walkthrough reproduces complete CLI and real loopback API examples with plots, raw results, traceable configuration and consistent statuses.

**Gate status:** passed

**Gate evidence:** phase5-local-interface-v1 passed: 279 tests, fresh isolated wheel install and real installed CLI/HTTP walkthrough. 27 actual calls, 18 archived/raw-audited plus 9 JSON traces matched; target miss preserved and server/temp cleanup verified. P5-H1 superseded by P5-C4; optional P5-C3 deferred per START_CODEX.md. No human review/deployment/push approval asserted.

#### P5-C8 · Codex · Restore the request from a desktop measurement

Status: done · Estimate: 2 active hours

**Action:** Fill the existing desktop form from the typed request of the current measured result, including saved folder and ZIP results.

**Deliverable:** Use measured request action, exact request export and screen-independent source and installed verification.

**Acceptance:** Preserve the displayed result and exact request parameters. Applying makes zero simulator calls. An explicit run reproduces the same measured waveform, including a target miss. Reject unsupported requests before mutating the form. Pass the fresh-install CLI/HTTP and core test gates.

**Depends on:** P5-C7

**Evidence:** phase5-measured-request-reuse-v1 passed for f28d898. 560 core tests without skips, 27 real installed CLI/HTTP calls, 18 raw audits, nine matched JSON traces and 39 matching Python package files. Withdrawn source and installed widgets reopened folders and ZIPs, preserved target misses, rejected a CLI-only grid request without changing the form, and audited six fixture calls. The previous release example's restored request reproduced all 601 samples in one installed CLI call. See docs/DESKTOP.md and Automatic_Acceptance/desktop-reuse-measured-request-2026-11-26/final-proof.json.

#### P5-C7 · Codex · Keep desktop controls reachable in compact windows

Status: done · Estimate: 2 active hours

**Action:** Fix the reproduced clipped Run button using a scrollable settings viewport, pinned run/progress actions and responsive result text.

**Deliverable:** v0.3.1 compact layout repair, real-Tk geometry/scroll checks and screen-independent source/installed widget/raw verification.

**Acceptance:** Run/progress/results-folder controls remain within the client at 1040x620, 1040x760 and 1280x900; settings scroll and chart wheel is not hijacked. Following owner's screen-free preference, current full tests, four earlier layout checks and withdrawn source/installed widget/raw audits must pass with no OS input/mapped window; do not claim new pixel QA. Preserve historical scientific evidence.

**Depends on:** P5-C6

**Evidence:** Accepted 2026-11-23 under phase5-desktop-background-v1 after owner requested no screen interaction. v0.3.1 fixes reproduced clipped Run with scrollable settings/pinned actions/responsive text. Four real Tk size/scroll checks passed (single-window fixture 1.78s; earlier failed multi-root attempt retained). Current core suite 525 passed in 143.17s without skips/errors/failures; 113 Python hashes and 37 source/wheel/installed package files match. Fresh runtime retained 521-test/27-call CLI/HTTP evidence. Withdrawn widget source low/high-pass passes and manual target miss plus installed -I low-pass independently raw-audited: accepted packet 31 actual calls, 22 raw audited, nine JSON matched. One earlier visible compact call preserved/audited separately: maintenance total 32, fixtures separate. Busy/duplicate/invalid/stale/metric states checked without OS input/capture or mapped windows; new pixel QA explicitly not claimed. docs/DESKTOP.md; external desktop-compact-2026-11-22/background-2026-11-23/final-acceptance. No provider cycle, push or deployment.

#### P5-C6 · Codex · Owner-selected simple local desktop interface

Status: done · Estimate: 6 active hours

**Action:** Add a typed RC desktop form, background one-call simulation, circuit and measured response/error display, and access to saved evidence using the existing engine.

**Deliverable:** Optional Python/Tk desktop, unit and real integration tests, actual window evidence, fresh installed package and read-only automatic acceptance checker.

**Acceptance:** Full tests without skips; current installed package matches source; actual GUI low/high-pass passes and a measured target miss audited from raw exports; invalid input rejected before simulation; background work is single-job and core remains usable without Tk. Preserve historical evidence and no owner-review/model/deployment claim.

**Depends on:** P5-C2, P7-C7

**Evidence:** Accepted 2026-11-22 under phase5-simple-desktop-v1/final-acceptance-v3: owner-selected optional v0.3.0 Tk desktop, one background one-call design, existing raw exports. Current full suite 516 passed in 126.36s without skips/errors/failures; all 111 Python hashes match. Fresh installed runtime retained its 509-test/27-real-call CLI/HTTP evidence after checker-only repairs; 37 package files match source/wheel/installation. Three source GUI button runs plus one installed -I GUI run independently raw-audited: low/high-pass analytic passes, retained 30.7976% manual target miss, invalid input creates no run. Combined 31 actual calls: 22 raw audited, nine JSON matched. Actual busy/stale/error/window captures inspected by agent, native image integrity/hashes checked, no owner UX review claimed. Failed format draft and invalid v2 wheel-hash metadata preserved/superseded; final gate/interface/actual wheel hashes independently match. docs/DESKTOP.md; external desktop-ui-2026-11-22/final-acceptance-v3. No model call, remote push or deployment; full comparison dashboard P5-C3 stays deferred.

#### P5-C5 · Codex · Bounded Codex and Freebuff development handoff

Status: done · Estimate: 3 active hours

**Action:** Codex drives the existing interactive free-model terminal with selected packets; persist limits and source hashes, receive advisory output, independently check edits and continue eligible jobs automatically within one authorized cycle.

**Deliverable:** planning/agent-workflow.json, scripts/agent_workflow.py, regression tests and docs/AGENT_COLLABORATION.md with real turn evidence.

**Acceptance:** Fail-closed tests cover prerequisites, consent, changed packets, concurrent/duplicate dispatch, persistent caps and untrusted replies; actual Freebuff receipt recorded separately from engineering acceptance. No paid SDK, daemon or full P7/Phase 6 acceptance claim.

**Depends on:** P5-C4

**Evidence:** Accepted automatically 2026-11-22 after explicit owner next authorized a separate one-turn/600-second verification cycle. 338 actual unit tests passed in 17.59s without skips, including 45 coordination guards; one real Freebuff response recorded 57.46s after reservation with matching prompt/source/reply hashes and no legacy/unbound receipt. Existing audit passed, cycle closed at 1/1 turns; useful trust-boundary wording was independently checked and adopted. The November 21 late-receipt cycle remains blocked with original counters/evidence. See docs/AGENT_COLLABORATION.md and 2026-11-22-verify-01/acceptance.json. No scientific, clean-install or full P7 gate acceptance implied.

**Advisor:** Freebuff · Codex retains writing and automatic acceptance.



#### P5-C1 · Codex · CLI and report export

Status: done · Estimate: 8 active hours

**Action:** CLI accepts structured spec and produces JSON/CSV/PNG and traceable simulation log.

**Deliverable:** CLI command, example and tests.

**Acceptance:** Reproduce an example from README with no secrets or service account.

**Depends on:** P2-C3, P4-C1

**Evidence:** Shared bounded DesignRequest/DesignResult, new design CLI and JSON/CSV/PNG/checksummed ZIP with full raw history. Three installed examples reproduce direct simulation, grid control and a preserved target miss. Full suite 279 tests without skips. See docs/PHASE5.md.

#### P5-C2 · Codex · Add minimal FastAPI service

Status: done · Estimate: 8 active hours

**Action:** Validated endpoint with bounded compute, response schemas and safe temp cleanup.

**Deliverable:** local HTTP API plus tests.

**Acceptance:** Integration test response consistent with CLI, no arbitrary netlist execution.

**Depends on:** P5-C1

**Evidence:** Loopback-only FastAPI JSON/ZIP endpoints use the same engine, validate requests before compute, cap body/calls/timeout/sweep/concurrency, reject injected netlists/paths and clean temporary data. Real installed HTTP matches CLI; error/guard/concurrency/cleanup tests passed. See docs/PHASE5.md.

#### P5-C3 · Codex · Engineering dashboard (optional)

Status: done · Estimate: 10 active hours · Optional

**Action:** Render a local HTML baseline comparison from existing audited compare output.

**Deliverable:** working prototype with baseline comparison.

**Acceptance:** Shows verified vs unverified candidates and failure reasons.

**Depends on:** P5-C2

**Evidence:** Local comparison-report CLI prototype on 9fa34c4: side-by-side actual calls, best target outcomes and per-candidate audit status/failure reasons. 531 tests without skips; five historical comparisons with 771 raw-audited calls replayed byte-identically from the installed wheel; six fresh installed compare calls cover measured passes and unverified failures. Rendering makes zero simulator calls. See docs/COMPARISON_REPORT.md. The local f73b829 desktop follow-up adds export from saved evidence. Its source and installed withdrawn widget checks produced the same HTML as a direct render. 539 core tests without skips and 27 installed CLI/HTTP calls passed. See docs/DESKTOP.md.

#### P5-H1 · Human · User acceptance walkthrough

Status: deferred · Estimate: 3 active hours

**Action:** Attempt clean install, complete example and review UX / interpretation.

**Deliverable:** Recorded walkthrough and issues.

**Acceptance:** External reviewer can identify objective, circuit and evidence from output.

**Depends on:** P5-C1

**Evidence:** Owner's automatic technical-review delegation replaces the install/result walkthrough with tested P5-C4. Fresh installed Python -I, real loopback HTTP and independent export checks passed. No independent human or subjective UX review is claimed.

#### P5-C4 · Codex · Automatic installed CLI/API acceptance

Status: done · Estimate: 5 active hours

**Action:** Run all tests, build a source-byte-preserving wheel, install it in a fresh isolated environment and compare real CLI/JSON/ZIP outcomes with raw physics/integrity and cleanup checks.

**Deliverable:** scripts/accept_phase5.py, scripts/walkthrough_phase5.py and machine-readable acceptance evidence.

**Acceptance:** phase5-local-interface-v1 passes without skips, source-import leakage, hidden target misses, unsafe exports, leaked server/temp state or manual waiver.

**Depends on:** P5-C1, P5-C2

**Evidence:** Observed 2026-11-19: 279 tests without skips; fresh wheel/venv and Python -I walkthrough passed through real loopback HTTP. 27 actual calls: 18 full raw CLI/ZIP calls independently audited and 9 JSON calls matched numerically. Two passing reference examples and one target miss per interface preserved; server stopped and temp storage empty. See docs/PHASE5.md and external Automatic_Acceptance/phase5-2026-11-19/acceptance.json.

### P6: Approve API trial and spending

**Window:** Week 11 · Launch path

**Outcome:** Test whether structured LLM suggestions add measurable value.

**Phase dependencies:** P5

**Exit gate:** If paid key/provider inaccessible, mark experiment deferred and preserve reproducible non-LLM result; no claims without trials.

**Gate status:** passed

**Gate evidence:** phase6-local-supplemental-replay-v1 passed 2026-11-22: original four matched-call comparisons raw-audited plus two separately authorized returned replay observations/one exact valid candidate/one new raw-audited SPICE attempt. Primary 25-request/65-call deadline failure and misses retained; supplement two requests/one call/62.656s/256 known tokens/4608 reservations/no unknown usage. No scores pooled or tolerances changed; no efficacy claim. All allowances closed; original standalone policy remains blocked, composite engineering gate accepted.

#### P6-C1 · Codex · Provider-neutral proposal interface

Status: done · Estimate: 7 active hours

**Action:** Define structured candidate interface with validation, rate/cost caps, mock tests; optional real provider adapter.

**Deliverable:** LLM proposal plugin isolated from core.

**Acceptance:** Invalid topology rejected; no required API key for basic design.

**Depends on:** P2-C1

**Evidence:** P6-C1 only accepted automatically 2026-11-20 under p6-c1-offline-contract-v1: 319 tests without skips and 4 fresh raw-audited ngspice calls; 8 offline fixture requests, 2 invalid topologies rejected, 2 cached duplicates, 2 reference passes and 2 deliberate misses preserved. Strict candidate JSON, request/token/cost reservations, rate/concurrency guards and failure/overrun accounting tested. No network adapter, SDK, credentials, real model traffic or efficacy claim. See docs/PHASE6.md and external Automatic_Acceptance/p6-c1-2026-11-20/acceptance.json.

#### P6-C2 · Codex · Equal-budget agent ablation

Status: done · Estimate: 9 active hours

**Action:** Run available LLM proposals vs baselines under stated budgets, track tokens, costs, failures and seeds.

**Deliverable:** experiment results and limitations.

**Acceptance:** Comparative evidence provided or explicitly marked unrun due to access.

**Depends on:** P6-C1, P3-C2, P6-H1

**Evidence:** Accepted 2026-11-22 under independent phase6-local-supplemental-replay-v1. Original four matched comparisons/25 requests/65 raw-audited SPICE attempts and all misses remain unchanged, including deadline failure and unknown usage. Owner next separately authorized <=2 requests/120 seconds/2 SPICE: completed two replay observations, one valid exact-candidate replay/one raw-audited SPICE attempt in 62.656s; 4608 reserved/256 known tokens, no unknown usage, zero cost. Original policy stays blocked; composite gate passed without rescoring or model-efficacy claims. Supplement now closed. 29 final targeted guard/report tests passed in 2.95s. See docs/P6_REPLAY_SUPPLEMENT.md and external local-replay-supplement-2026-11-22/acceptance.json.

#### P6-H1 · Human · Approve API trial and spending

Status: done · Estimate: 2 active hours

**Action:** Review pricing/privacy/terms and set maximum expenditure; do not commit secrets.

**Deliverable:** approved or declined budget decision.

**Acceptance:** No paid traffic without explicit approval.

**Depends on:** P6-C1

**Evidence:** Explicit owner response November 20: تأیید آزمایش فقط محلی با همین سقف‌ها; November 21 next renewed the unchanged local-only window. On November 22 next explicitly approved the prepared two-request/120-second/two-SPICE/4608-reserved-token supplement, CPU2/GPU0/zero spend, existing pinned model only. All three scientific allowances are now consumed/closed. No paid/cloud/download/personal-file transmission/push/deployment permission from these decisions; further model execution requires a fresh bounded resource decision. See docs/P6_REPLAY_SUPPLEMENT.md and historical trial/renewal documents.

### P7: Verify demo and claims

**Window:** Week 12 · Launch path

**Outcome:** Documented repo, demo, findings and truthful CV-ready evidence.

**Phase dependencies:** P6

**Exit gate:** Clean setup, tests, reproducible benchmark, demo and research report.

**Gate status:** passed

**Gate evidence:** phase7-local-research-mvp-v1 passed 2026-11-22: 438 fresh tests without skips, unchanged 93-file source/test hash map, accepted scientific composite/report/source hashes and matching fresh installed package. Independent audit verified nine real demo calls and five-frame/75-second labeled captured-output replay; misses retained. P7-H1 engineering portion superseded by P7-C3 without human/CV/publication approval claims. Local research MVP only; no remote push/deployment or optional PCB/advanced-agent authorization.

#### P7-C82 · Codex · Export a verified sub-band as JSON

Status: done · Estimate: 5 active hours

**Action:** Save a visible or explicit comparison band with signed peaks, recorded limit checks and waveform fingerprints.

**Deliverable:** Re-verifiable JSON from desktop and CLI and a preserved original-report export.

**Acceptance:** Match visible-band results and direct comparisons, reject invalid bounds, preserve existing outputs and repack using the original measurements.

**Depends on:** P7-C81

**Evidence:** Accepted 17e1ca5. All 733 tests, 27 installed CLI/HTTP calls, three installed withdrawn Tk checks and eight installed scenarios passed. Six reports matched the CLI and reverified after repacking. See planning/HANDOFF.md.

#### P7-C81 · Codex · Package visible-band inspection for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with peak differences and recorded limit checks over the active comparison band.

**Deliverable:** Reproducible wheel, verified ZIP, checked launcher and quickstart with the 1200–1700 Hz verdict and CSV.

**Acceptance:** Verify fresh installation and upgrade, match desktop summaries to the CLI and archived waveforms, and reproduce the packaged example.

**Depends on:** P7-C80

**Evidence:** Accepted 0.4.48 at a2f6a6b. All 733 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn Tk tests and 69 checksums passed. Fresh installation and upgrade from 0.4.47 each passed eight installed scenarios, six visible-band summaries and twelve independent peak checks. See docs/LOCAL_RELEASE.md.

#### P7-C80 · Codex · Inspect the visible comparison band

Status: done · Estimate: 5 active hours

**Action:** Recompute signed difference peaks and recorded limit checks for the active chart viewport within the verified range.

**Deliverable:** Offline desktop summary of frequencies, signed peaks, sample count and limit verdict for the interval exported to CSV.

**Acceptance:** Match the CLI and independent interpolation, exercise limits met, limits exceeded, absent limits and disjoint sweeps, and preserve chart and archive state.

**Depends on:** P7-C79

**Evidence:** Accepted 827f063. All 733 tests, 27 installed CLI/HTTP simulator calls, five installed withdrawn Tk checks and eight installed scenarios passed. Six summaries and CSVs matched the CLI, twelve peaks matched independent interpolation and offline inspection made zero simulator calls. See docs/DESKTOP.md and planning/HANDOFF.md.

#### P7-C79 · Codex · Package exact comparison zoom for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with numeric plot bounds and a reproducible sub-band example.

**Deliverable:** Reproducible wheel, verified ZIP, checked launcher and quickstart for a 1200–1700 Hz export.

**Acceptance:** Verify fresh installation and upgrade, exact limits in five views, byte-identical exported data, archive integrity and offline replay.

**Depends on:** P7-C78

**Evidence:** Accepted 0.4.47 at b04a022. All 733 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn Tk tests and 69 checksums passed. Fresh installation and upgrade from 0.4.46 each passed seven scenarios and five exact zoom views. See docs/LOCAL_RELEASE.md.

#### P7-C78 · Codex · Set exact bounds in comparison plots

Status: done · Estimate: 5 active hours

**Action:** Allow precise numeric zoom in the active chart tab and sync the inputs with pan, zoom and view history.

**Deliverable:** Editable frequency limits for the comparison plot and reproducible visible-band CSV selection.

**Acceptance:** Verify precise shared-axis limits, invalid input handling, tab independence, view history, disjoint plot navigation and byte-identical CLI exports.

**Depends on:** P7-C77

**Evidence:** Accepted f907c4b. All 733 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and seven installed scenarios passed. Exact bounds worked in five chart views, and four CSV intervals matched the CLI, including two selected numerically. See docs/DESKTOP.md and planning/HANDOFF.md.

#### P7-C77 · Codex · Package comparison sub-band export for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a Windows handoff with visible-band and explicit sub-band CSV export.

**Deliverable:** Reproducible wheel, verified ZIP, checked launcher and a 1200–1700 Hz sample CSV.

**Acceptance:** Match the packaged sample and both endpoints, verify archive hashes and pass fresh and upgraded plotting and export checks.

**Depends on:** P7-C76

**Evidence:** Accepted v0.4.46 at 12e278f. All 733 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn Tk tests and 69 checksums passed. Fresh installation and upgrade from 0.4.45 each passed seven plotting scenarios and four exact interval exports. See docs/LOCAL_RELEASE.md.

#### P7-C76 · Codex · Export an interval from a verified response comparison

Status: done · Estimate: 5 active hours

**Action:** Export the visible plot interval in the desktop or an explicit CSV sub-band via CLI using the original responses.

**Deliverable:** Bounded CSV export with interpolated endpoints and the archived difference limits.

**Acceptance:** Match both original measured inputs, independently check the endpoints, clip the desktop viewport to the verified range and preserve zoom and existing files.

**Depends on:** P7-C75

**Evidence:** Accepted at 316a54d. All 733 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk tests and seven installed scenarios passed. Four desktop/CLI CSV intervals matched byte for byte and eight endpoints were independently checked. See planning/HANDOFF.md.

#### P7-C75 · Codex · Package the synchronized frequency readout for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the Windows handoff for sample selection and synchronized comparison markers.

**Deliverable:** Reproducible wheel, verified ZIP, launcher and quickstart instructions for the included comparison sample.

**Acceptance:** Confirm both input paths, matching values and retained zoom on fresh and upgraded installations.

**Depends on:** P7-C74

**Evidence:** Accepted v0.4.45 at 036dc3c. All 732 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn Tk tests and 68 checksums passed. Fresh installation and upgrade from 0.4.44 each passed seven plotting scenarios and six checked readouts. See docs/LOCAL_RELEASE.md.

#### P7-C74 · Codex · Inspect an aligned frequency in comparison plots

Status: done · Estimate: 5 active hours

**Action:** Snap click and keyboard selections to the established logarithmic comparison grid and update both plot markers.

**Deliverable:** Synchronized readout of gain and phase for A, B and B minus A.

**Acceptance:** Match the comparison CSV, preserve zoom and previous values on invalid input, and leave disjoint sweeps available without a shared sample.

**Depends on:** P7-C73

**Evidence:** Accepted at 396b27f. All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk tests and seven installed desktop scenarios passed. Six frequency selections matched the CSV values, including synchronized markers. See planning/HANDOFF.md.

#### P7-C73 · Codex · Package interactive comparison plots for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the Windows handoff with archive comparison plots, navigation and the portable example.

**Deliverable:** Reproducible wheel, verified ZIP, launcher and quickstart for both plot tabs.

**Acceptance:** Match the chart data, retain navigation state and pass fresh installation, upgrade and withdrawn desktop checks.

**Depends on:** P7-C72

**Evidence:** Accepted v0.4.44 at e55b24d. All 732 tests, 27 installed CLI/HTTP simulator calls, eleven withdrawn Tk tests and 68 checksums passed. Fresh installation and upgrade from 0.4.43 each passed seven plotting scenarios, with five exact chart views. See docs/LOCAL_RELEASE.md.

#### P7-C72 · Codex · Plot verified comparison bundles interactively

Status: done · Estimate: 8 active hours

**Action:** Open an offline comparison window with pan and zoom for saved response overlays and their aligned differences.

**Deliverable:** Desktop plotting from one validated bundle with separate response and difference views.

**Acceptance:** Match the plotted AC data to archived measurements or aligned CSV, preserve chart navigation and handle disjoint, inconsistent and invalid bundles.

**Depends on:** P7-C71

**Evidence:** Accepted at 4472b8d. All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and seven installed desktop/CLI scenarios passed. Three plot windows and five exact chart views were verified. See planning/HANDOFF.md.

#### P7-C71 · Codex · Package standalone HTML comparison reports for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the local Windows handoff with HTML comparison export and a checked sample.

**Deliverable:** Reproducible wheel, verified ZIP, launcher and a quickstart that reproduces the packaged HTML.

**Acceptance:** Match the HTML and its embedded plots in fresh installation, upgrade and quickstart checks.

**Depends on:** P7-C70

**Evidence:** Accepted v0.4.43 at 0dcb074. All 732 tests, 27 installed CLI/HTTP simulator calls, ten withdrawn Tk tests and 68 checksums passed. Fresh installation and upgrade from 0.4.42 each passed eight paired HTML scenarios and five exact chart comparisons. See docs/LOCAL_RELEASE.md.

#### P7-C70 · Codex · Export a standalone HTML report from a verified comparison ZIP

Status: done · Estimate: 5 active hours

**Action:** Package the measured design summaries, checked limit verdict and existing response plots in one offline report.

**Deliverable:** Standalone HTML export in the desktop and CLI with input ZIP fingerprint and inline plots.

**Acceptance:** Match independent PNGs and the verified results, preserve disjoint-sweep behavior, reject invalid evidence and existing destinations, and retain one complete file under concurrent export.

**Depends on:** P7-C69

**Evidence:** Accepted at 4304a32. All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and eight installed desktop/CLI scenarios passed. Three HTML files and five embedded charts matched byte for byte. See planning/HANDOFF.md.

#### P7-C69 · Codex · Package verified comparison inspection for Windows

Status: done · Estimate: 5 active hours

**Action:** Build a local Windows handoff for the desktop comparison inspector and detailed CLI verification.

**Deliverable:** Reproducible wheel, verified Windows ZIP and quickstart using the packaged comparison.

**Acceptance:** Verify archive hashes and compare the detailed results in fresh installation, upgrade and withdrawn desktop checks.

**Depends on:** P7-C68

**Evidence:** Accepted v0.4.42 at 588194a. All 732 tests, 27 installed CLI/HTTP simulator calls, ten withdrawn Tk tests and 67 checksums passed. Fresh installation and upgrade from 0.4.41 each passed seven paired inspection scenarios and three verified summaries. See docs/LOCAL_RELEASE.md.

#### P7-C68 · Codex · Inspect verified response comparisons in the desktop and CLI

Status: done · Estimate: 5 active hours

**Action:** Show both archived designs and the independently recalculated comparison after the ZIP audit succeeds.

**Deliverable:** A desktop comparison summary and an opt-in CLI receipt with verified results.

**Acceptance:** Match the archived values for a banded result, a full sweep outside limits and disjoint sweeps. Show diagnostics for invalid bundles and preserve the chart and last export.

**Depends on:** P7-C67

**Evidence:** Accepted at 97fba30. All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and seven installed desktop/CLI scenarios passed, with three verified summaries and zero offline simulator calls. See planning/HANDOFF.md.

#### P7-C67 · Codex · Package original comparison report saving for Windows

Status: done · Estimate: 5 active hours

**Action:** Build a Windows handoff with desktop and CLI saving of the archived JSON report.

**Deliverable:** Reproducible wheel, verified ZIP, checked launcher and a quickstart that retrieves the bundled report.

**Acceptance:** Verify archive hashes, reproduce the original JSON, pass fresh installation and upgrade checks, and retain exact bytes under concurrent saving.

**Depends on:** P7-C66

**Evidence:** Accepted v0.4.41 at 44d7528. All 732 tests, 27 installed CLI/HTTP simulator calls, ten withdrawn Tk tests and 67 checksums passed. Fresh installation and upgrade from 0.4.40 each passed eight paired desktop/CLI report scenarios and three byte-identical repacks. See docs/LOCAL_RELEASE.md.

#### P7-C66 · Codex · Save the original report from a verified comparison bundle

Status: done · Estimate: 5 active hours

**Action:** Copy the report JSON only after auditing the complete portable comparison without running ngspice.

**Deliverable:** A JSON format for response-bundle-export and an Original report action in the desktop.

**Acceptance:** Preserve the original report bytes, verify the copy against the measurements, reproduce the input bundle and retain one complete file during concurrent writes.

**Depends on:** P7-C65

**Evidence:** Accepted at fa2e10b. All 732 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and eight paired desktop/CLI scenarios passed. Three original reports and repacked bundles matched byte for byte and concurrent work left one complete file. See planning/HANDOFF.md.

#### P7-C65 · Codex · Package direct comparison exports for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the local Windows handoff for desktop and CLI exports from a received comparison ZIP.

**Deliverable:** Reproducible wheel, verified Windows ZIP, checked local launcher and a quickstart that exports the bundled sample.

**Acceptance:** Verify all archive hashes, reproduce both quickstart exports and pass fresh installation, upgrade and withdrawn Tk checks.

**Depends on:** P7-C64

**Evidence:** Accepted v0.4.40 at 86577ff. All 731 tests, 27 installed CLI/HTTP simulator calls, ten withdrawn Tk tests and 67 checksums passed. Fresh installation and upgrade from 0.4.39 each passed nine desktop/CLI export scenarios and four exact output matches. See docs/LOCAL_RELEASE.md.

#### P7-C64 · Codex · Export a portable comparison directly from the desktop

Status: done · Estimate: 5 active hours

**Action:** Offer the three archived comparison formats from the desktop and reuse the verified offline exporter.

**Deliverable:** A desktop menu for generating a response overlay, difference table or difference plot from one comparison ZIP.

**Acceptance:** Match the CLI output in all three formats, preserve the archived band and limits, refuse invalid bundles and existing destinations, and retain the chart and last successful export on failure.

**Depends on:** P7-C63

**Evidence:** Accepted at 84d9c6b. All 731 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and nine installed desktop/CLI scenarios passed. Four exports matched the CLI and archived references byte for byte. See planning/HANDOFF.md.

#### P7-C63 · Codex · Export response comparisons directly from a portable ZIP

Status: done · Estimate: 5 active hours

**Action:** Verify the archived comparison and render its response overlay, difference table or difference plot using the saved frequency band and limits.

**Deliverable:** Offline CLI export from one comparison ZIP, with verification and export details in the receipt.

**Acceptance:** Match all three formats from the original design pair, independently check both CSV grids, preserve source files and retain one output under concurrent writers.

**Depends on:** P7-C62

**Evidence:** Accepted at 6dc87c4 from byte-identical runtime and tests at 0d07e3d. All 731 tests, 27 installed CLI/HTTP simulator calls and 13 installed offline CLI cases passed. Five exports matched the original-design outputs and all 863 CSV rows were independently checked. See planning/HANDOFF.md.

#### P7-C62 · Codex · Package archived measurement opening and extraction for Windows

Status: done · Estimate: 5 active hours

**Action:** Build a Windows handoff that opens or saves either original measured design from a portable comparison.

**Deliverable:** Reproducible wheel, local Windows ZIP, checked launcher and a quickstart that extracts both archived designs.

**Acceptance:** Verify the source, wheel and 67 member hashes, reproduce both measured ZIPs and pass fresh installation, upgrade and withdrawn desktop checks.

**Depends on:** P7-C61

**Evidence:** Accepted v0.4.39 at 3ddf615. All 730 tests, 27 installed CLI/HTTP simulator calls, nine withdrawn Tk tests and 67 checksums passed. Fresh installation and upgrade from 0.4.38 each passed eight installed desktop/CLI extraction scenarios. See docs/LOCAL_RELEASE.md.

#### P7-C61 · Codex · Save either bundled measurement from the desktop

Status: done · Estimate: 5 active hours

**Action:** Use the existing offline comparison audit to save a selected design A or B ZIP from the desktop.

**Deliverable:** Desktop actions for saving each measured design ZIP with a reported destination.

**Acceptance:** Match the original archive bytes, reopen the saved ZIP, reject invalid inputs and existing files, and preserve the displayed response and last comparison export.

**Depends on:** P7-C60

**Evidence:** Accepted at 01ccc4b. All 730 tests, 27 installed CLI/HTTP simulator calls, five withdrawn Tk checks and eight installed desktop/CLI scenarios passed. Three saved archives matched the originals with zero new simulator calls. See planning/HANDOFF.md.

#### P7-C60 · Codex · Extract a measured design ZIP from a comparison bundle

Status: done · Estimate: 5 active hours

**Action:** Verify a received comparison and save the original archived design A or B to a new path.

**Deliverable:** A CLI command with design role, output path and SHA-256 in the success receipt.

**Acceptance:** Reproduce both original ZIPs, use them in the response exporter, reject invalid inputs and existing destinations, and verify that concurrent writers keep one complete file.

**Depends on:** P7-C59

**Evidence:** Accepted at 9aa8555. All 730 tests, 27 installed CLI/HTTP simulator calls, 13 installed offline CLI cases and two withdrawn Tk checks passed. Both measured ZIPs and their exported response CSVs matched the originals. See planning/HANDOFF.md.

#### P7-C59 · Codex · Open a measured design from a comparison bundle

Status: done · Estimate: 5 active hours

**Action:** Verify a received comparison ZIP and load the selected original measured design into the desktop.

**Deliverable:** Desktop actions for design A and B, with the original chart, component values and cutoff.

**Acceptance:** Match every displayed AC sample to the archived measurement, handle invalid and inconsistent bundles, and preserve the current view and last export when the check fails.

**Depends on:** P7-C58

**Evidence:** Accepted at b94b9d1. All 730 tests, 27 installed CLI/HTTP simulator calls, four withdrawn Tk checks and seven installed desktop scenarios passed. Three opened designs matched the archived measurements. See planning/HANDOFF.md.

#### P7-C58 · Codex · Package portable comparisons for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the Windows handoff with desktop and CLI creation and verification of portable comparison bundles.

**Deliverable:** Checksummed Python 3.12 wheel, tracked source, a portable comparison sample and tested quickstart commands.

**Acceptance:** Reproduce the wheel and sample ZIP. Verify the archive, clean installation, upgrade, sender and recipient flows and window-free launcher checks.

**Depends on:** P7-C57

**Evidence:** Version 0.4.38 at f817711 passed 730 tests, 27 installed CLI/HTTP simulator calls and 67 checksums. Fresh installation and upgrade each passed seven creation and six receiver scenarios. See docs/LOCAL_RELEASE.md.

#### P7-C57 · Codex · Create a comparison ZIP from the desktop

Status: done · Estimate: 5 active hours

**Action:** Package a selected report and two measured design ZIPs through the existing offline writer.

**Deliverable:** A desktop action for creating a portable comparison and opening the last successful export.

**Acceptance:** Match CLI archives byte for byte, verify the saved bundles, guard cancellation and occupied output paths, and preserve the chart and inputs.

**Depends on:** P7-C56

**Evidence:** Accepted at 79532a3. All 730 tests, 27 installed CLI/HTTP simulator calls, four withdrawn Tk checks and seven installed desktop/CLI scenarios passed. Three byte-identical bundles verified again. See planning/HANDOFF.md.

#### P7-C56 · Codex · Verify a received comparison ZIP from the desktop

Status: done · Estimate: 5 active hours

**Action:** Expose the existing offline bundle verifier through the desktop's background worker.

**Deliverable:** A desktop action that audits a standalone ZIP and reports whether the archived responses and results agree.

**Acceptance:** Match the installed CLI at startup and with a displayed design. Check cancellation, busy state, inconsistent and damaged archives, and preserve the chart and last export.

**Depends on:** P7-C55

**Evidence:** Accepted at dc7efe3. All 730 tests, 27 installed CLI/HTTP simulator calls, four withdrawn Tk checks and six installed desktop/CLI scenarios passed. Two scenarios ran with no displayed design. See planning/HANDOFF.md.

#### P7-C55 · Codex · Share a verified response comparison as a portable ZIP

Status: done · Estimate: 5 active hours

**Action:** Bundle the report and both measured design archives after replaying the recorded comparison.

**Deliverable:** Offline CLI commands for creating and verifying a portable comparison archive.

**Acceptance:** Verify a moved archive by itself, reproduce the package bytes, preserve originals and reject malformed archives, swapped inputs and changed results.

**Depends on:** P7-C54

**Evidence:** Accepted at e6f5395. All 730 tests, 27 installed CLI/HTTP simulator calls and 12 installed offline scenarios passed. The archive verified from another directory with no accompanying files. See planning/HANDOFF.md.

#### P7-C54 · Codex · Package recomputed report export for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the Windows handoff with desktop and CLI report export and a labeled edited teaching example.

**Deliverable:** Checksummed Python 3.12 wheel, tracked source, measured examples and a tested quickstart.

**Acceptance:** Reproduce the wheel and verify the archive, clean installation, upgrade, saved report agreement, quickstart and window-free launcher checks.

**Depends on:** P7-C53

**Evidence:** Version 0.4.37 at 906e03c passed 721 tests, 27 installed CLI/HTTP simulator calls and 66 checksums. Fresh installation and upgrade each passed seven save scenarios and verified three copies. See docs/LOCAL_RELEASE.md.

#### P7-C53 · Codex · Save recomputed reports from the desktop

Status: done · Estimate: 5 active hours

**Action:** Use the existing offline verifier and report writer to save a comparison from the displayed design and a selected design folder or ZIP.

**Deliverable:** Desktop Save copy actions and access to the last successful comparison export.

**Acceptance:** Match installed CLI output, verify copies again, preserve input files and chart state, and test cancellation, wrong inputs and an occupied destination.

**Depends on:** P7-C52

**Evidence:** Accepted at 56c44cb. All 721 tests, 27 installed CLI/HTTP simulator calls, seven desktop/CLI scenarios, three reverified exports and three withdrawn Tk checks passed. See planning/HANDOFF.md.

#### P7-C52 · Codex · Save a recomputed comparison report

Status: done · Estimate: 5 active hours

**Action:** Write a fresh comparison JSON after verifying both response fingerprints and recomputing the recorded settings.

**Deliverable:** A CLI export option with the output path in the verification receipt.

**Acceptance:** Check re-verification, original exit codes, archived export equality, invalid inputs, preserved files and a single successful concurrent write.

**Depends on:** P7-C51

**Evidence:** Accepted at 9294dc7. All 721 tests, 27 installed CLI/HTTP simulator calls, 12 installed offline CLI scenarios and two withdrawn Tk checks passed. See planning/HANDOFF.md.

#### P7-C51 · Codex · Show precise differences when replaying comparison reports

Status: done · Estimate: 5 active hours

**Action:** Identify the nested fields that differ from the recalculated result.

**Deliverable:** Structured CLI diagnostics with field paths and values, and a compact desktop preview.

**Acceptance:** Check exact values, missing and unexpected fields, damaged values, archival reports, desktop and CLI agreement and zero simulator calls during replay.

**Depends on:** P7-C50

**Evidence:** Accepted at 0980da4. All 720 tests, 27 installed CLI/HTTP simulator calls, nine installed desktop/CLI scenarios and a withdrawn Tk regression passed. Independent checks verified three changed values and four structural differences. See planning/HANDOFF.md.

#### P7-C50 · Codex · Package comparison replay for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with desktop and CLI report recomputation.

**Deliverable:** Checksummed source, Python 3.12 wheel, measured examples and quickstart comparison replay commands.

**Acceptance:** Reproduce the wheel and verify archive checksums, install and upgrade, desktop agreement with CLI, quickstart verification and window-free launcher checks.

**Depends on:** P7-C49

**Evidence:** Version 0.4.36 at b1022df passed 713 tests, 27 installed CLI/HTTP simulator calls and 65 checksums. Fresh installation and upgrade each reproduced two JSON exports and nine desktop/CLI verification cases. See docs/LOCAL_RELEASE.md.

#### P7-C49 · Codex · Recompute saved comparison results from the desktop

Status: done · Estimate: 5 active hours

**Action:** Use the displayed measurement, a selected report and design B with the existing background verifier.

**Deliverable:** A Recompute report results menu for folders and ZIPs, with matching results or affected fields shown below the chart.

**Acceptance:** Check agreement with the installed CLI for archival and altered reports, swapped inputs and invalid settings. Verify cancellation, the shared worker, the unchanged display and last export, and zero simulation calls during replay.

**Depends on:** P7-C48

**Evidence:** Accepted at 87bb37b. All 713 tests, 27 installed CLI/HTTP simulator calls and four withdrawn Tk checks passed. Nine offline desktop outcomes matched the installed CLI. See planning/HANDOFF.md.

#### P7-C48 · Codex · Recompute results in a saved response comparison

Status: done · Estimate: 5 active hours

**Action:** Replay the recorded band and difference limits from the audited measurements after the response fingerprints match.

**Deliverable:** An opt-in CLI verification mode with the recalculated result and the names of mismatched report fields.

**Acceptance:** Verify archival reports, altered results, swapped designs, invalid settings, disjoint sweeps and preserved exports. Recalculate band and full-sweep peaks independently.

**Depends on:** P7-C47

**Evidence:** Accepted at 70aa3f8. All 713 tests, 27 installed CLI/HTTP simulator calls, three withdrawn Tk checks and ten installed offline verification cases passed. Four existing exports matched 0.4.35 and both sets of peaks matched independent interpolation. See planning/HANDOFF.md.

#### P7-C47 · Codex · Package desktop response verification for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with desktop report input verification.

**Deliverable:** Checksummed source, Python 3.12 wheel and a quickstart with two measured design ZIPs and their report.

**Acceptance:** Reproduce the wheel and verify fresh installation, upgrade, desktop agreement with CLI and quickstart commands.

**Depends on:** P7-C46

**Evidence:** Version 0.4.35 at 21486df passed 706 tests, 27 installed CLI/HTTP calls and 65 checksums. Fresh installation and upgrade each reproduced three desktop verification outcomes and eight CLI verification cases. See docs/LOCAL_RELEASE.md.

#### P7-C46 · Codex · Verify comparison inputs from the desktop

Status: done · Estimate: 5 active hours

**Action:** Use the displayed response and a selected design B to verify the fingerprints in a saved report.

**Deliverable:** Folder and ZIP actions under Compare response with a per-input result and the existing background worker.

**Acceptance:** Verify CLI parity, input replacement and swapping, invalid reports, cancellation, busy state and preserving the displayed chart and last export.

**Depends on:** P7-C45

**Evidence:** Accepted at 7c3a22a. All 706 tests, 27 installed CLI/HTTP calls and three withdrawn desktop checks passed. Three installed offline desktop outcomes matched the CLI. See planning/HANDOFF.md.

#### P7-C45 · Codex · Package response verification for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with fingerprinted reports and runnable verification examples.

**Deliverable:** Checksummed source, Python 3.12 wheel and comparison reports with a verified quickstart.

**Acceptance:** Reproduce the wheel and verify both reports, fresh installation, upgrade and matching and mismatching command outcomes.

**Depends on:** P7-C44

**Evidence:** Version 0.4.34 at 2a21e43 passed 706 tests, 27 installed CLI/HTTP calls, 65 checksums and two independent wheel builds. Fresh installation and upgrade each verified eight offline cases. See docs/LOCAL_RELEASE.md.

#### P7-C44 · Codex · Check the responses cited in a saved comparison

Status: done · Estimate: 4 active hours

**Action:** Audit explicit folder or ZIP inputs and compare each response fingerprint with the existing JSON report.

**Deliverable:** Offline verification command with per-input results and distinct exit codes for matches, mismatches and invalid input.

**Acceptance:** Verify matching responses, swapped or replaced inputs, malformed and legacy reports, preserved files and no simulator calls.

**Depends on:** P7-C43

**Evidence:** Accepted at 5bda0ee. All 706 tests, 27 installed CLI/HTTP calls and eight installed offline cases passed. See planning/HANDOFF.md.

#### P7-C43 · Codex · Identify the recorded responses in comparison reports

Status: done · Estimate: 4 active hours

**Action:** Add reproducible SHA-256 fingerprints of the two input sweeps to JSON reports.

**Deliverable:** One digest per input and a documented encoding for the recorded frequency, gain and phase triplets.

**Acceptance:** Verify independent hashes, sensitivity to sample changes, stable folder and ZIP hashes, stable hashes across bands and desktop parity.

**Depends on:** P7-C42

**Evidence:** Accepted at 740ad74. All 699 tests, 27 installed CLI/HTTP calls and one withdrawn desktop regression passed. Independent hashes matched five installed reports. See planning/HANDOFF.md.

#### P7-C42 · Codex · Package automated comparison checks for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with the strict comparison switch and runnable quickstart examples.

**Deliverable:** Checksummed source, Python 3.12 wheel and example reports with verified exit codes.

**Acceptance:** Reproduce the wheel and verify exit codes, saved reports, fresh install, upgrade and quickstart commands.

**Depends on:** P7-C41

**Evidence:** Version 0.4.33 at 6252170 passed 696 tests, 27 installed CLI/HTTP calls, 65 checksums and two independent wheel builds. Fresh installation and upgrade each verified ten offline exit-code scenarios. See docs/LOCAL_RELEASE.md.

#### P7-C41 · Codex · Enforce response comparison limits in scripts

Status: done · Estimate: 4 active hours

**Action:** Use the audited response assessment to choose an opt-in CLI exit code while preserving completed exports.

**Deliverable:** A CLI switch that returns 0 for limits met, 1 for an exceeded or uncheckable limit and 2 for an input or export error.

**Acceptance:** Verify passing and failing limits, no overlap, invalid inputs, existing destinations, all formats and default exit behavior.

**Depends on:** P7-C40

**Evidence:** Accepted at 8b90d80. All 696 tests, 27 installed CLI/HTTP calls and ten installed offline cases passed. See planning/HANDOFF.md.

#### P7-C40 · Codex · Package JSON response comparison reports for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with desktop and CLI report export.

**Deliverable:** Checksummed Python 3.12 wheel, tracked source, quickstart and measured band and full-sweep JSON reports.

**Acceptance:** Reproduce the wheel and verify fresh installation, upgrade, quickstart exports and desktop agreement with CLI reports.

**Depends on:** P7-C39

**Evidence:** Version 0.4.32 at c7898de passed 695 tests, 27 installed CLI/HTTP calls, 65 checksums and two independent wheel builds. Fresh installation and upgrade each reproduced both desktop reports. See docs/LOCAL_RELEASE.md.

#### P7-C39 · Codex · Save a response comparison report from the desktop

Status: done · Estimate: 4 active hours

**Action:** Expose JSON in the existing response comparison save dialog for folders and ZIPs.

**Deliverable:** Desktop JSON export with the shared CLI receipt and access through Open last response comparison.

**Acceptance:** Verify band and full-sweep parity, disjoint sweeps, existing destination protection, the open-last action and preserved displayed design using withdrawn widgets.

**Depends on:** P7-C38

**Evidence:** Accepted at 69887b5. All 695 tests, 27 installed CLI/HTTP calls and three withdrawn desktop tests passed. Two offline reports matched the audited CLI data. See planning/HANDOFF.md.

#### P7-C38 · Codex · Save a response comparison report as JSON

Status: done · Estimate: 4 active hours

**Action:** Write the audited comparison receipt and both signed peaks to a new JSON file.

**Deliverable:** CLI JSON export with optional band metadata and limit verdict.

**Acceptance:** Verify matching file and standard output, band and full-sweep verdicts, disjoint sweeps, unavailable plotting dependencies and preserved existing files.

**Depends on:** P7-C37

**Evidence:** Accepted at 47a773a. All 695 tests, 27 installed CLI/HTTP calls, four offline reports and two rejection checks passed. See planning/HANDOFF.md.

#### P7-C37 · Codex · Package frequency-band comparisons for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff with the desktop and CLI band selection workflows.

**Deliverable:** Checksummed Python 3.12 wheel, tracked source, quickstart and a measured band CSV, plot and assessment in a ZIP.

**Acceptance:** Reproduce the wheel and verify the tracked source, fresh installation and upgrade, quickstart exports and desktop agreement with the CLI.

**Depends on:** P7-C36

**Evidence:** Version 0.4.31 at 283ec37 passed 695 tests, 27 installed CLI/HTTP calls, 63 archive checksums and two independent wheel builds. Fresh installation and upgrade each matched five desktop and CLI comparisons offline. See docs/LOCAL_RELEASE.md.

#### P7-C36 · Codex · Select a comparison band from the desktop

Status: done · Estimate: 5 active hours

**Action:** Expose frequency bounds in the comparison menu and display their scope with the optional limit verdict.

**Deliverable:** Band fields for folder and ZIP comparisons with the shared CLI validation and rendering.

**Acceptance:** Verify invalid and uncovered bands, all three formats, mixed and narrow grids, full-range recovery and the preserved displayed design using withdrawn widgets.

**Depends on:** P7-C35

**Evidence:** Accepted at 52665af. All 695 tests, 27 installed CLI/HTTP calls and three withdrawn desktop tests passed. Five offline exports matched the installed CLI and prior verified outputs. See planning/HANDOFF.md.

#### P7-C35 · Codex · Compare a selected frequency band

Status: done · Estimate: 5 active hours

**Action:** Allow CLI response comparisons and limit assessments over a frequency band covered by both saved sweeps.

**Deliverable:** Band option for all comparison formats with interpolated endpoints and band metadata in the JSON receipt.

**Acceptance:** Verify invalid and uncovered bands, a band between samples, interpolation on mixed grids, all chart formats and preserved full-sweep outputs.

**Depends on:** P7-C34

**Evidence:** Accepted at 4a3b6f3. All 695 tests, 27 installed CLI/HTTP calls, eight offline exports, two coverage rejections and one withdrawn desktop regression passed. All 62 mixed-grid rows matched independent interpolation. See planning/HANDOFF.md.

#### P7-C34 · Codex · Package response difference limits for Windows

Status: done · Estimate: 5 active hours

**Action:** Build and verify a local Windows handoff including the desktop and CLI limit checks and real measured examples.

**Deliverable:** Python 3.12 wheel, tracked source, quickstart, measured examples and two assessed comparison receipts in a checksummed ZIP.

**Acceptance:** Reproduce the wheel and verify the tracked source, fresh installation and upgrade, quickstart exports, and withdrawn desktop agreement with the CLI.

**Depends on:** P7-C33

**Evidence:** Version 0.4.30 at 58f6386 passed 688 tests, 27 installed CLI/HTTP calls, 60 checksums and two independent wheel builds. Fresh installation and upgrade each matched four offline desktop and CLI comparisons. See docs/LOCAL_RELEASE.md.

#### P7-C33 · Codex · Apply response difference limits from the desktop

Status: done · Estimate: 5 active hours

**Action:** Expose optional gain and phase limits in the comparison menu and display the shared assessment after export.

**Deliverable:** Desktop limit fields and per-metric peak and verdict text for folder and ZIP comparisons.

**Acceptance:** Verify invalid and optional inputs, zero limits, exceeded limits, disjoint sweeps, CLI export parity and preservation of the displayed design and zoom using withdrawn widgets.

**Depends on:** P7-C32

**Evidence:** Accepted at b8c9377. All 688 tests, 27 installed CLI/HTTP calls and three withdrawn desktop checks passed. Four exports matched the installed CLI byte for byte and 43 runtime files matched the frozen source, wheel and installation. See planning/HANDOFF.md.

#### P7-C32 · Codex · Check saved-response difference limits

Status: done · Estimate: 5 active hours

**Action:** Check optional gain and phase limits against the peak absolute differences over the shared sweep.

**Deliverable:** CLI flags and a JSON assessment with the signed peaks and per-metric verdicts.

**Acceptance:** Verify inclusive limits, invalid values, reversed inputs, identical and disjoint sweeps, all comparison formats and unchanged reference outputs.

**Depends on:** P7-C31

**Evidence:** Accepted at 8026a20. All 688 tests, 27 installed CLI/HTTP calls, eight offline comparisons and one withdrawn desktop check passed. The reference CSV and PNG files matched byte for byte. See planning/HANDOFF.md.

#### P7-C31 · Codex · Plot response differences from the desktop

Status: done · Estimate: 4 active hours

**Action:** Expose the shared difference renderer through the existing desktop menu and worker.

**Deliverable:** Difference plot export for an archived design folder or ZIP and access to the latest successful PNG.

**Acceptance:** Match the installed CLI on mixed, identical and disjoint grids, preserve the displayed design and existing files, and verify withdrawn widget behavior.

**Depends on:** P7-C30

**Evidence:** Accepted at 9c2b04d. All 685 tests, 27 installed CLI/HTTP calls and two withdrawn widget checks passed. Three desktop PNGs matched the CLI and prior verified plots byte for byte. See planning/HANDOFF.md.

#### P7-C30 · Codex · Plot signed gain and phase differences

Status: done · Estimate: 5 active hours

**Action:** Render both difference traces and mark their peaks on the shared frequency grid.

**Deliverable:** Offline difference-png comparison with peak values in the receipt.

**Acceptance:** Match every plot point with the CSV and verify sign reversal, ties, touching and disjoint sweeps, and the existing PNG default.

**Depends on:** P7-C29

**Evidence:** Accepted at 9a4f12a. All 685 tests, 27 installed CLI/HTTP calls and one withdrawn widget check passed. Installed peak reports matched the verified CSV with zero new simulator calls. See planning/HANDOFF.md.

#### P7-C29 · Codex · Export response differences from the desktop

Status: done · Estimate: 4 active hours

**Action:** Expose the shared CSV comparison through the existing desktop response menu and worker.

**Deliverable:** PNG and CSV filename support and one action to open the latest successful export.

**Acceptance:** Match the installed CLI on overlapping, mixed-grid and disjoint measurements. Preserve the chart, PNG default and existing files.

**Depends on:** P7-C28

**Evidence:** Accepted at 7105c87. All 684 tests, 27 installed CLI/HTTP calls and four withdrawn widget checks passed. Three offline desktop CSVs matched the CLI and the PNG matched 0.4.27. See planning/HANDOFF.md.

#### P7-C28 · Codex · Export the difference between two saved responses

Status: done · Estimate: 5 active hours

**Action:** Align audited gain and phase samples within the recorded overlap and export signed differences.

**Deliverable:** Optional response-compare CSV with both responses, B minus A, and reproducible sample-grid metadata.

**Acceptance:** Independently verify log-frequency interpolation, native samples, reversed order, disjoint inputs and unchanged PNG output.

**Depends on:** P7-C27

**Evidence:** Accepted at a75d48d. All 684 tests, 27 installed CLI/HTTP calls and two withdrawn widget checks passed. Five offline installed comparisons matched independent calculations and the PNG default matched 0.4.27. See planning/HANDOFF.md.

#### P7-C27 · Codex · Compare measured responses from the desktop

Status: done · Estimate: 5 active hours

**Action:** Use the displayed measurement and one audited saved design to export the shared comparison PNG in the background.

**Deliverable:** A desktop response comparison menu for folder and ZIP inputs with access to the last successful PNG.

**Acceptance:** Verify desktop and CLI parity, one-job behavior, preservation of the current view and recovery from damaged evidence with withdrawn widgets.

**Depends on:** P7-C26

**Evidence:** Accepted at 479efbc. All 681 tests, 27 installed CLI/HTTP calls and six withdrawn widget checks passed. Three archived desktop PNGs matched the installed CLI with zero new simulator calls. See planning/HANDOFF.md.

#### P7-C26 · Codex · Compare two saved frequency responses

Status: done · Estimate: 5 active hours

**Action:** Audit both saved designs and plot their original gain and phase sweeps together.

**Deliverable:** Offline response-compare CLI with a PNG and a JSON summary of measured cutoffs, statuses and sweep overlap.

**Acceptance:** Check native samples, target misses, disjoint ranges, archive inputs, damaged evidence and no-overwrite behavior on a fresh installation.

**Depends on:** P7-C25

**Evidence:** Accepted at d859c40. All 681 tests and 27 installed CLI/HTTP calls passed. Four installed offline comparisons passed, with zero new simulator calls. The archived chart matched the source PNG byte for byte. See planning/HANDOFF.md.

#### P7-C25 · Codex · Export the measured frequency-response chart

Status: done · Estimate: 4 active hours

**Action:** Render the full measured gain and phase sweep as a PNG from saved evidence.

**Deliverable:** Offline PNG export through the desktop response action and the response-export CLI.

**Acceptance:** Match the recorded chart, preserve the CSV default and existing files, and verify PNG parity using the installed CLI and withdrawn widgets.

**Depends on:** P7-C24

**Evidence:** Accepted at 4628188. All 679 tests and 27 installed CLI/HTTP calls passed. Five archived inputs matched the original chart pixels and produced byte-identical PNGs from desktop and CLI offline. See planning/HANDOFF.md.

#### P7-C24 · Codex · Export recorded frequency-response samples

Status: done · Estimate: 4 active hours

**Action:** Write the verified measured AC sweep to a standalone CSV from the desktop or CLI.

**Deliverable:** A desktop Save response CSV action and an offline response-export command for saved design folders and ZIPs.

**Acceptance:** Match recorded samples, preserve measured target misses and existing files, and reject damaged evidence using a fresh installation and withdrawn widgets.

**Depends on:** P7-C23

**Evidence:** Accepted at 373c020. 678 tests and 27 installed CLI/HTTP calls passed. Five archived inputs matched both export paths to the original CSV with zero new simulator calls. The withdrawn installed live test passed. See planning/HANDOFF.md.

#### P7-C23 · Codex · Export the tolerance boundary as CSV from the CLI

Status: done · Estimate: 4 active hours

**Action:** Serialize the same audited tolerance table through a shared desktop and CLI formatter.

**Deliverable:** A tolerance-budget CSV file option with a default sample count and no-overwrite behavior.

**Acceptance:** Verify archived inputs, sample overrides, empty results, failure handling, and exact CSV parity with the desktop.

**Depends on:** P7-C22

**Evidence:** Accepted at f834471. 677 tests, 27 installed CLI/HTTP calls and withdrawn widget checks passed. The default 51-row CSV matched the desktop byte for byte, and overwrite and invalid sample counts were rejected. See planning/HANDOFF.md.

#### P7-C22 · Codex · Export the desktop tolerance boundary as CSV

Status: done · Estimate: 4 active hours

**Action:** Write plotted resistor and capacitor tolerance percentages to a new file.

**Deliverable:** A desktop CSV action with exact plotted coordinates and a header-only result for an infeasible nominal design.

**Acceptance:** Verify CLI parity, file preservation, archived results, and zero simulator calls using withdrawn widgets.

**Depends on:** P7-C21

**Evidence:** Accepted at 626dd57. 677 tests, 27 installed CLI/HTTP calls and withdrawn source and installed checks passed. All 51 CSV rows matched the CLI. See planning/HANDOFF.md and Automatic_Acceptance/desktop-tradeoff-csv-2026-11-29/final-proof.json.

#### P7-C21 · Codex · Select component tolerances from the desktop chart

Status: done · Estimate: 4 active hours

**Action:** Apply plotted percentages to both tolerance fields and check the pair against the saved target.

**Deliverable:** Chart selection with immediate fit feedback and the existing JSON export.

**Acceptance:** Verify executable plotting callbacks in withdrawn widgets, preserve chart limits, reject unsupported clicks and compare an exported selection to the installed CLI.

**Depends on:** P7-C20

**Evidence:** Accepted at f1fb807. 677 core tests, 27 installed CLI/HTTP calls and two withdrawn widget checks passed. A clicked pair matched the CLI JSON and preserved the chart limits. See planning/HANDOFF.md and Automatic_Acceptance/desktop-tradeoff-selection-2026-11-27/final-proof.json.

#### P7-C20 · Codex · Plot the component tolerance tradeoff in the desktop

Status: done · Estimate: 5 active hours

**Action:** Compare the selected tolerances with the sampled feasible R/C boundary on saved evidence.

**Deliverable:** Toggle between the frequency response and a percentage-scale boundary chart with fit feedback.

**Acceptance:** Verify installed chart coordinates against the CLI, fit and miss labels, archived and invalid inputs, and preservation of measured curves and zoom. Keep the tests screen-independent.

**Depends on:** P7-C19

**Evidence:** Accepted at 21d232d. 677 core tests, 27 installed CLI/HTTP calls and withdrawn live and offline widget checks passed. The installed chart matched 51 CLI points and preserved zoom and measured samples. See planning/HANDOFF.md and Automatic_Acceptance/desktop-tolerance-tradeoff-2026-11-27/final-proof.json.

#### P7-C19 · Codex · Sample the component tolerance boundary from the CLI

Status: done · Estimate: 5 active hours

**Action:** Pair each sampled feasible R tolerance with its maximum fitting C tolerance.

**Deliverable:** An opt-in tolerance-budget JSON table with explicit empty and single-row cases.

**Acceptance:** Verify the boundary independently and measure real ngspice corners at a sampled point for both RC topologies. Check installed folder/ZIP parity and compatibility with earlier JSON.

**Depends on:** P7-C18

**Evidence:** Accepted at bfa5f8c. 677 core tests, 27 installed CLI/HTTP calls, eight audited corner sweeps, three offline table cases and an invalid-count rejection passed. The 101-row folder and ZIP tables matched. See planning/HANDOFF.md and Automatic_Acceptance/cli-tolerance-tradeoff-2026-11-27/final-proof.json.

#### P7-C18 · Codex · Calculate a common tolerance for resistance and capacitance

Status: done · Estimate: 5 active hours

**Action:** Solve for the largest equal tolerance envelope while both parts vary independently.

**Deliverable:** A desktop readout and opt-in CLI field for the saved circuit and target.

**Acceptance:** Verify independent numerical cases, both loaded RC topologies with real corner sweeps, and installed CLI and desktop compatibility with saved results.

**Depends on:** P7-C17

**Evidence:** Accepted at 5c6970c. 669 core tests, 27 installed CLI/HTTP calls, eight raw-audited corner sweeps, three opt-in CLI cases and withdrawn source and installed tests passed. The historical budget and report JSON matched. See planning/HANDOFF.md and Automatic_Acceptance/shared-component-tolerance-2026-11-27/final-proof.json.

#### P7-C17 · Codex · Report both RC tolerance limits from the CLI

Status: done · Estimate: 4 active hours

**Action:** Reuse the desktop's component limit calculations for audited stored measurement evidence.

**Deliverable:** Offline tolerance-budget command with both conditional limits, retained measured outcome and current cutoff interval.

**Acceptance:** Check saved folders and ZIPs with a missing simulator, preserve historical JSON, and verify impossible and invalid inputs on a fresh installation.

**Depends on:** P7-C16

**Evidence:** Accepted at 991242b. 651 core tests, 27 installed CLI/HTTP calls, six offline budget results and two expected rejections passed. Historical JSON matched byte for byte, and all 42 runtime files matched. See planning/HANDOFF.md and Automatic_Acceptance/cli-tolerance-budget-2026-11-27/final-proof.json.

#### P7-C16 · Codex · Calculate the resistor tolerance limit in the desktop

Status: done · Estimate: 5 active hours

**Action:** Find the maximum supported R tolerance for the specified capacitor tolerance and saved target.

**Deliverable:** A reciprocal desktop readout with an explicit no-fit or input-limit outcome.

**Acceptance:** Verify the limit independently and measure real corner sweeps on both sides for both topologies. Check fresh-installed behavior and compatibility with the saved JSON report.

**Depends on:** P7-C15

**Evidence:** Accepted at 412ae9f. 650 core tests, 27 installed CLI/HTTP calls, eight raw-audited corner sweeps and withdrawn source and installed checks passed. The historical JSON sample matched byte for byte. See planning/HANDOFF.md and Automatic_Acceptance/desktop-resistor-tolerance-2026-11-27/final-proof.json.

#### P7-C15 · Codex · Calculate the capacitor tolerance limit in the desktop

Status: done · Estimate: 5 active hours

**Action:** Invert the existing cutoff bounds for the selected resistor tolerance and the saved target interval.

**Deliverable:** A desktop readout for the maximum symmetric C tolerance or the failure of a perfect capacitor to cover the target.

**Acceptance:** Check against an independent mathematical search and real corner sweeps for both RC topologies. Verify the installed panel on stored passing and missed designs and preserve the CLI JSON schema.

**Depends on:** P7-C14

**Evidence:** Accepted at 295fe35. 627 core tests, 27 installed CLI/HTTP calls, eight raw-audited corner sweeps and withdrawn source and installed checks passed. The historical JSON sample matched byte for byte. See planning/HANDOFF.md and Automatic_Acceptance/desktop-capacitor-tolerance-2026-11-27/final-proof.json.

#### P7-C14 · Codex · Plot cutoff tolerance intervals on the desktop response

Status: done · Estimate: 3 active hours

**Action:** Show the original target interval and predicted cutoff range beside the measured response.

**Deliverable:** Labeled gain/phase chart markers using the same bounds as the tolerance report.

**Acceptance:** Verify both axes, zero-width intervals, invalid input and saved-design changes. Keep measured data and chart limits stable during tolerance edits.

**Depends on:** P7-C13

**Evidence:** Accepted at c3a464b. 604 core tests, 27 installed CLI/HTTP calls, a withdrawn live widget check and installed chart/CLI parity passed. Chart limits and measured traces stayed stable during edits. All 42 runtime files matched. See planning/HANDOFF.md and Automatic_Acceptance/desktop-tolerance-chart-2026-11-27/final-proof.json.

#### P7-C13 · Codex · Save desktop component tolerance reports as JSON

Status: done · Estimate: 3 active hours

**Action:** Export the displayed tolerance report to a user-selected new file using the existing CLI schema.

**Deliverable:** Desktop JSON export for live and reopened measurements with file selection and feedback.

**Acceptance:** Test invalid values, cancellation and file errors. Verify exact CLI parity for a measured pass and miss on a fresh installation. Preserve source evidence and existing destinations.

**Depends on:** P7-C12

**Evidence:** Accepted at 19ff862. 604 core tests, 27 installed CLI/HTTP calls, one withdrawn live widget case and three fresh-installed offline exports matched the CLI. All 42 runtime files matched. See planning/HANDOFF.md and Automatic_Acceptance/desktop-tolerance-export-2026-11-27/final-proof.json.

#### P7-C12 · Codex · Show component tolerance bounds in the desktop

Status: done · Estimate: 3 active hours

**Action:** Apply the existing tolerance model to the displayed measurement and original request.

**Deliverable:** Desktop controls for R and C percentages with predicted cutoff, saved target coverage, and worst-case error.

**Acceptance:** Verify a real measured run and archived pass/miss evidence with withdrawn widgets, reject invalid percentages, and show that the panel makes zero new calls.

**Depends on:** P7-C11

**Evidence:** Accepted at ec71f1b. 604 core tests, 27 standard installed CLI/HTTP calls, two withdrawn source widget cases and one fresh-installed widget replay passed. All 42 runtime files matched. Opening saved evidence and editing tolerances needed zero calls. See docs/DESKTOP.md and Automatic_Acceptance/desktop-tolerance-2026-11-27/final-proof.json.

#### P7-C11 · Codex · Report cutoff variation for saved RC designs

Status: done · Estimate: 3 active hours

**Action:** Audit a saved measured design and compute the analytic cutoff interval from explicit component tolerances with fixed source and load.

**Deliverable:** Offline tolerance-report command with nominal result, target coverage, worst-case error, and usage example.

**Acceptance:** Cover the interval relationships and verify saved ZIP and folder handling. Compare the analytic bounds with real corner sweeps for both topologies.

**Depends on:** P7-C10

**Evidence:** Accepted at a9c5251. 604 core tests, 27 standard installed calls, nine offline reports, two expected rejections and eight raw-audited corner sweeps. All 42 runtime files matched. See docs/LOADED_RC.md and Automatic_Acceptance/rc-tolerance-report-2026-11-27/final-proof.json.

#### P7-C10 · Codex · Design RC with a resistive source and load

Status: done · Estimate: 5 active hours

**Action:** Select continuous or E24 component values using the loaded pole resistance and measure the selected pair once.

**Deliverable:** Analytic desktop design, typed CLI/API support, and a measured E24 sample request.

**Acceptance:** Match an independent continuous endpoint and exhaustive E24 oracle. Audit a measured pass and a retained target miss from the installed interfaces. Verify both desktop modes and earlier saved exports.

**Depends on:** P7-C9

**Evidence:** phase7-loaded-design-v1 passed at 5db131d. 601 core tests, 27 standard installed calls, six loaded-design interface calls, one direct optimize call, four withdrawn widget calls and 256 numerical oracle cases. High-pass measured 1500.0941 Hz and passed. E24 low-pass retained the measured miss at 3510.5382 Hz. See docs/LOADED_RC.md and Automatic_Acceptance/rc-loaded-design-2026-11-27/final-proof.json.

#### P7-C9 · Codex · Measure RC with resistive source and load

Status: done · Estimate: 5 active hours

**Action:** Add a typed series source and shunt output load to explicit low-pass and high-pass RC simulation. Measure the cutoff relative to the modeled passband.

**Deliverable:** Manual desktop fields, CLI and loopback API support, measured ZIP restore and a sample request.

**Acceptance:** Check complex response and passband-relative cutoff against separate circuit equations and real ngspice data. Preserve a measured target miss, reopen older ZIPs, and reject loaded optimization requests before starting ngspice.

**Depends on:** P7-C8

**Evidence:** phase7-loaded-rc-v1 passed at e4785c1. 595 core tests without skips, 27 standard installed calls, six loaded CLI/loopback calls, one direct CLI call, two withdrawn widget calls and three boundary calls. The low-pass example passed at 2387.2213 Hz. The high-pass example retained a measured target miss. Earlier continuous and E24 ZIPs reopened. All 41 runtime files matched. See docs/LOADED_RC.md and Automatic_Acceptance/rc-source-load-2026-11-26/final-proof.json.

#### P7-C8 · Codex · Measure designs with nominal E24 component values

Status: done · Estimate: 4 active hours

**Action:** Add a nominal E24 policy to the typed one-call RC design and explicit simulation paths. Use the existing safe templates and keep the original target and tolerance.

**Deliverable:** Desktop selector, typed CLI/API policy, sample request and evidence for measured pass and miss.

**Acceptance:** Check E24 membership and inclusive bounds, compare the analytic proposal with exhaustive enumeration, reject incompatible search methods before simulation, preserve legacy continuous requests and audit a real pass and target miss across installed interfaces.

**Depends on:** P7-C4, P5-C8

**Evidence:** phase7-rc-e24-v1 passed at 56326f8. 573 core tests without skips, 27 standard installed calls, six E24 CLI/loopback calls, one manual CLI call and two withdrawn-widget calls. Independent enumeration agreed in 256 cases and 290834 nominal pairs. Both topologies were measured. The low-pass example retained its target miss. All 40 package files matched. See docs/ANALYTIC_RC.md and Automatic_Acceptance/rc-e24-2026-11-26/verified/final-proof.json.

#### P7-C7 · Codex · Consistent caller paths across local acceptance tools

Status: done · Estimate: 2 active hours

**Action:** Repair relative evidence/manifest/source paths in the remaining Phase 2/3/4/5/7 acceptance commands and installed walkthrough before child working directories change.

**Deliverable:** Six small script repairs, five process/filesystem regressions and actual outside-checkout fresh-install plus direct relative-source CLI/HTTP verification.

**Acceptance:** Reproduce failures before the fix; retain failed/skipped/missing-evidence blocking, pass current tests without skips, and independently audit actual installed CLI/JSON/ZIP results and cleanup using caller-relative paths. Preserve historical scientific gates rather than claiming fresh Phase 2/3/4/6/7 experiments.

**Depends on:** P7-C6

**Evidence:** Accepted 2026-11-22 under local-gate-caller-paths-v1: five regressions failed before/passed after; 31 targeted path/failure/skip tests passed. Actual outside-checkout relative-output Phase 5 gate passed 480 tests in 136.87s (JUnit 133.576s), no skips/errors/failures, fresh wheel/install and 27 real CLI/HTTP calls. Direct installed -I walkthrough with relative source/output passed another 27: total 54 calls, 36 raw audited and 18 JSON traces matched, two passes/one deliberate target miss per walkthrough, clean server/temp shutdown. All 102 Python hashes unchanged; 33 source/wheel/installed modules matched. No model request, historical scientific-gate reacceptance, bundle overwrite or publication. docs/OPERATIONS.md; external gate-caller-paths-2026-11-22/acceptance.json.

#### P7-C6 · Codex · Preserve caller paths in analytic acceptance subprocesses

Status: done · Estimate: 1 active hours

**Action:** Resolve the analytic acceptance output and manifest paths before subprocesses change working directory; exercise relative paths from outside the checkout.

**Deliverable:** Small checker fix, three orchestration regressions and a fresh real acceptance run using a relative manifest and an output directory containing spaces.

**Acceptance:** Regressions fail before the fix and pass after it; full tests without skips and the frozen one-call comparison/replay pass from a different caller directory. Preserve prior source-bound bundles and acceptance; no new package behavior, model traffic or publication.

**Depends on:** P7-C5, P7-C4

**Evidence:** Accepted 2026-11-22: three path regressions failed before and passed after caller-relative resolution (0.69s). Fresh physics-onecall-v1 invoked outside checkout with relative manifest and spaced relative output passed 475 tests in 144.011s without skips/errors/failures, 101 unchanged Python hashes, 384 raw-audited simulator calls and exact numerical replay under unchanged cap 500. First/replay 16.812/16.844s; original pass/miss/rejection counts retained. All 33 package modules still match installed wheel; only checker changed among old 100 hashes, plus one test file. Old source-bound bundle checksum unchanged. No model requests, new install or publication. Evidence: external analytic-paths-2026-11-22/verified results/acceptance.json; docs/ANALYTIC_RC.md.

#### P7-C5 · Codex · Local v0.2 accepted-source handoff

Status: done · Estimate: 1 active hours

**Action:** Package the unchanged accepted numerical source and verified installed wheel with a quickstart, observed example and integrity/provenance records.

**Deliverable:** Local Python 3.12 ZIP with source, wheel, tested constraints, analytic request, actual CLI export, acceptance summaries and checksums.

**Acceptance:** Match all accepted hashes and package bytes, verify safe archive membership/CRC/checksums/common credential patterns, preserve historical bundles and evidence, and distinguish packaging checks from historical numerical tests. No upload or new model/simulator cycle.

**Depends on:** P7-C4

**Evidence:** Packaged accepted 60b1ff9 as CircuForge-0.2.0-local-60b1ff9-20261122-py312.zip: 704988 bytes, SHA-256 d2454298cec0709724d480610c02545979557b9c41ae2a551e37b0e6020350c6. All 162 source files, 100 acceptance hashes and 33 wheel/installed Python files matched. Eighteen outer members CRC/safe-path/byte checked, no common credential findings; independent native SHA-256 passed for 17 listed members, three PowerShell quickstart blocks parsed. JUnit dummy-credential test names excluded via labeled original-hash/suite summary; original XML unchanged. Prior v0.1 bundle preserved. Zero new tests/simulations/model requests/uploads. See docs/LOCAL_RELEASE.md and external release-check record.

#### P7-C4 · Codex · Post-MVP physics-informed continuous RC design

Status: done · Estimate: 5 active hours

**Action:** Add a measured analytic_rc option to the existing local interfaces and compare it with unchanged classical methods in a separately frozen one-call experiment.

**Deliverable:** Typed deterministic proposer, CLI/API support, tests, physics-onecall-v1 comparison and independent raw/replay acceptance.

**Acceptance:** Fresh tests without skips; bounded 20-case/three-seed/four-method comparison with exactly one actual call per feasible method and zero per infeasible rejection, independent physics audit and exact replay. Preserve target misses and original experiments; no model traffic or general optimizer claim.

**Depends on:** P7-C3, P2-C3

**Evidence:** physics-onecall-v1 passed 2026-11-22 on codex/physics-guided-rc, version 0.2.0: 472 tests in 142.587s without skips/errors/failures, 100 unchanged Python source/script/test hashes, 384 raw-audited comparison calls including exact numerical replay under cap 500. Per run each method spent 48 calls and rejected 12 infeasible inputs without calls; analytic_rc passed 42/42 free-domain and 6/6 fixed trials, each classical method passed only six fixed controls and retained 42 target misses. Known-physics/one-call/deterministic-repeat limitations explicit. Fresh isolated installed CLI and real loopback JSON/ZIP passed with three further calls, matching source fingerprint and 33 package files; 2300-Hz target measured 2299.913312912917 Hz, clean shutdown/storage. See docs/ANALYTIC_RC.md and external physics-onecall-2026-11-22 acceptance/provenance. Historical datasets/v0.1 acceptance/bundle unchanged. No new model traffic, remote push or complex expansion.

#### P7-C3 · Codex · Automatic captured CLI demo and evidence-backed claims

Status: done · Estimate: 4 active hours

**Action:** Run the installed CLI on supported examples, audit raw physical results, render a labeled 60-90 second replay of captured output and verify artifact/claim provenance with fresh tests.

**Deliverable:** Executable demo/exporter and independent acceptance checker; real transcripts, animated demo, evidence hashes and draft accurate wording.

**Acceptance:** Fresh tests without skips, installed-package provenance, actual bounded raw-audited simulator calls, preserved intentional miss, checked 60-90s animation and evidence-backed draft claims. No fake live-screen recording or invented owner CV approval.

**Depends on:** P7-C1, P7-C2

**Evidence:** Accepted automatically 2026-11-22 under phase7-local-research-mvp-v1: 438 tests in 158.31s without skips; scientific/report/install evidence checked; all 93 hashed source/test files unchanged. Actual isolated installed CLI capture: nine independently raw-audited calls, two example passes/one preserved miss, complete JSON stdout/arguments/raw exports. Five-frame/75-second looping annotated replay and draft wording checked against source/pixel/artifact hashes; no live-screen, owner CV approval or remote-publication claim. docs/PHASE7.md; external phase7-local-mvp-2026-11-22/acceptance.json and p7-captured-demo-2026-11-22/demo.gif. No new model requests.

#### P7-C1 · Codex · Engineering documentation

Status: done · Estimate: 7 active hours

**Action:** README, architecture diagrams, API docs, installation troubleshooting, reproducibility commands and known limits.

**Deliverable:** complete technical documentation.

**Acceptance:** Clean-room developer can reproduce at least one supported design.

**Depends on:** P5-C1, P3-C2

**Evidence:** 2026-11-22: corrected implemented architecture/contracts and added flow diagram plus local operations/API/troubleshooting guide. Existing phase5-local-interface-v1 freshly passed 408 full-suite tests without skips (120.41s), built a wheel, installed a fresh isolated venv and reproduced CLI/real loopback HTTP with Python -I. 27 actual calls: 18 raw CLI/ZIP calls audited and nine JSON traces matched; target miss retained, server/temp cleanup verified. docs/OPERATIONS.md and external p7-clean-install-2026-11-22/acceptance.json. Completes documentation/install task only; final P7 gate still depends on P6.

**Advisor:** Freebuff · Codex retains writing and automatic acceptance.

Freebuff audits/drafts selected documentation packets; Codex verifies commands, applies changes and runs clean-setup acceptance. Task dependencies permit documentation preparation while final P7 gate remains dependent on P6.

#### P7-C2 · Codex · Technical research report

Status: done · Estimate: 8 active hours

**Action:** Write method, baselines, results, confidence limits, failure analysis, threats to validity and next steps.

**Deliverable:** research report with real plots.

**Acceptance:** Every numeric statement derived from stored experiment data; no fabricated results.

**Depends on:** P3-C2, P4-C2

**Evidence:** 2026-11-22: executable scripts/report_research.py checked accepted historical manifests/JUnit/first-replay summaries, counts and holdout outcomes, and independently re-audited local saved replies/65 raw traces without model or SPICE execution. Nine targeted corruption/overwrite regressions passed; 347 unit tests and later 408 full-suite/interface tests passed. Generated versioned report, input hashes/full-precision JSON and visually checked measured SVG in docs/research; reproduction/limits in docs/RESEARCH_REPORT.md. Final report preserves fixed-control wins, target misses, shared factors, unequal candidate opportunities and blocked P6 replay. No fresh historical raw Phase 3/4 audit or full P7 acceptance claimed.

**Advisor:** Freebuff · Codex retains writing and automatic acceptance.

Freebuff may draft from explicitly approved evidence summaries; Codex checks every numeric claim against stored records and preserves failures. No raw experiment uploads or scientific-gate delegation.

#### P7-H1 · Human · Verify demo and claims

Status: deferred · Estimate: 4 active hours

**Action:** Record 60–90s demo and approve accurate CV wording.

**Deliverable:** video/demo and review log.

**Acceptance:** Demo shows actual system, not illustrative simulations.

**Depends on:** P7-C1, P7-C2

**Evidence:** Owner's automatic technical-review delegation replaces the engineering demo/claim check with tested P7-C3. Actual recorded installed CLI outputs and measured charts form a labeled 75-second annotated replay, independently raw-audited; draft wording is evidence-backed. No completed human review, owner CV approval or external publication is claimed. Personal CV use remains the owner's choice. See docs/PHASE7.md.

### P8: Decide constrained PCB research

**Window:** After validated core · Optional after launch

**Outcome:** KiCad export feasibility, with manual component placement, a linked 3D preview, editable placement exports and separately verified routing for the default RC reference design.

**Phase dependencies:** P7

**Exit gate:** Record an explicit feasibility decision based on a validated model and a tested KiCad export. A go decision is required before prototyping the placement editor or 3D preview.

**Gate status:** passed

**Gate evidence:** Owner approved the constrained two-layer placement and linked 3D prototype on 2026-12-10 after P8-C2 verified the reference schematic. P8-C3 and P8-C4 passed automated geometry and round-trip checks. See docs/BOARD_PLACEMENT.md.

#### P8-C1 · Codex · Component registry and model compatibility

Status: done · Estimate: 8 active hours

**Action:** Prototype versioned R/C/L records, SPICE model compatibility flags, licensing metadata and pin mapping.

**Deliverable:** verified registry schema and 20-model smoke-test report when appropriate.

**Acceptance:** Compatibility evidence, not claim all PSpice models work.

**Depends on:** P1-C2

**Evidence:** Accepted 30cf2ac. ngspice-47 passed 20 ideal R/C/L reference probes. An independent audit checked every one of the 620 AC samples and found maximum absolute error 4.3133e-7. 747 tests and 27 installed CLI/HTTP calls passed. Installed relative-path replay and missing-simulator handling passed. See docs/PASSIVE_REGISTRY.md.

#### P8-C2 · Codex · KiCad export proof of concept

Status: done · Estimate: 10 active hours

**Action:** Export one permitted schematic/netlist and inspect resulting editable project; no promised PCB auto-layout.

**Deliverable:** demo plus constraints report.

**Acceptance:** Schematic pins and netlist connectivity reviewed; errors detectable.

**Depends on:** P8-C1

**Evidence:** Accepted 8167595. Actual KiCad 9.0.9 netlist matched seven pin memberships across VIN, VOUT and GND. An open capacitor pin and swapped connector ports were detected. The 751 local tests and separate KiCad integration passed. See docs/KICAD_REFERENCE.md.

#### P8-H1 · Human · Decide constrained PCB research

Status: done · Estimate: 4 active hours

**Action:** Review the export proof of concept and decide whether to prototype a CircuForge placement editor and 3D preview for a simple two-layer board.

**Deliverable:** Recorded go/no-go decision and supported prototype scope.

**Acceptance:** Record the decision and the supported board and footprints. Only a go decision allows P8-C3 and P8-C4 to start.

**Depends on:** P8-C2

**Evidence:** Owner explicitly approved P8-H1 on 2026-12-10 for the reference RC design. The prototype uses a 40 × 25 mm rectangular two-layer board, top placement, standard R/C 0805 footprints and a 1 × 3 vertical 2.54 mm header.

#### P8-C3 · Codex · Manual component placement in CircuForge

Status: done · Estimate: 12 active hours · Optional

**Action:** Let the user drag and rotate components with verified footprints on the top side of a simple rectangular two-layer board. Save positions and orientations in board coordinates in millimetres.

**Deliverable:** Local 2D editor for one exported RC design with save and reopen support.

**Acceptance:** An automated round-trip preserves component identities, connectivity, positions and rotations. Detect out-of-board and overlapping footprints. Placement checks cover geometry only.

**Depends on:** P8-H1

**Evidence:** Accepted f643ee8. Three footprint courtyards and seven pad memberships matched the source library and verified KiCad netlist. Withdrawn widget and model tests passed move/rotate, save/reopen, overlap detection and out-of-board checks.

#### P8-C4 · Codex · 3D preview of the placed board

Status: done · Estimate: 12 active hours · Optional

**Action:** Render the same board and placements in a CircuForge preview with orbit and zoom. Use verified component models where available and label placeholders for missing geometry.

**Deliverable:** Read-only 3D preview linked to the 2D placement data.

**Acceptance:** Check board scale and component positions and orientations against the 2D layout. Moving a component updates its 3D placement, and reopening the layout reproduces the scene. Missing geometry remains identifiable.

**Depends on:** P8-C3

**Evidence:** Accepted a4426ad. Withdrawn widget tests checked 40 × 25 mm board extents, seven transformed pad positions, camera preservation, live updates and a reproducible reopened scene. Placeholder component bodies are labelled. The 763 local regression tests passed.

#### P8-C5 · Codex · Package reference board placement and 3D for Windows

Status: done · Estimate: 5 active hours

**Action:** Build the Windows handoff with the verified placement editor, live 3D preview and a sample board layout.

**Deliverable:** Verified wheel, Windows ZIP, launcher and example layout.

**Acceptance:** Verify a fresh install and upgrade from 0.4.48, including both geometry warnings, seven pin positions, camera and saved-scene round-trip.

**Depends on:** P8-C4

**Evidence:** Accepted 0.4.49 at 2c9b0b1. All 763 Windows tests, 27 installed CLI/HTTP calls and 70 archive checksums passed. Fresh installation and upgrade from 0.4.48 reproduced the same board scene. See docs/LOCAL_RELEASE.md.

#### P8-C6 · Codex · Export editable KiCad PCB from the reference layout

Status: done · Estimate: 5 active hours

**Action:** Write the two-layer board outline, all three footprint positions and orientations, and all seven pad net assignments from the current validated placement. Deliver an unrouted board.

**Deliverable:** Desktop and CLI PCB exports and a verified editable KiCad sample.

**Acceptance:** KiCad opens, saves and reopens the board with matching outline, placements, angles and pad geometry and nets. Verify a native footprint edit and detect incorrect angles, pad positions and net memberships.

**Depends on:** P8-C2, P8-C3

**Evidence:** Accepted 2e43f81. KiCad 9.0.9 passed six native PCB cases and four exporter unit tests in GitHub Actions run 48629430600. Two layouts covered all four angles, KiCad preserved the header pin mapping through a native move and rotation, and the sample matched the verified export byte for byte. Withdrawn Windows Tk checks passed. See docs/BOARD_PLACEMENT.md.

#### P8-C7 · Codex · Check the unrouted reference board with KiCad design rules

Status: done · Estimate: 5 active hours

**Action:** Run native KiCad DRC on the generated layout and verify the open connections against the expected pad IDs and nets.

**Deliverable:** Reproducible placement-check command with a JSON receipt and retained native DRC findings.

**Acceptance:** Check the default and rotated placements against native KiCad. Verify all four expected open connections, reject unexpected pad pairs and detect a real edge-rule violation.

**Depends on:** P8-C6

**Evidence:** Accepted 3b3bf53. All 12 checker tests passed in GitHub Actions run 48634066523, including three native KiCad 9.0.9 controls. Four expected opens matched the seven pad IDs on both positive layouts. Three footprint-library availability warnings remained visible on each. A silkscreen edge violation and invalid open-pad pairs failed the checks. See docs/BOARD_PLACEMENT.md.

#### P8-C8 · Codex · Export a linked KiCad schematic and unrouted PCB project

Status: done · Estimate: 5 active hours

**Action:** Bundle the editable schematic, board and project settings with matching symbol IDs, footprint assignments and root-sheet net names.

**Deliverable:** Reproducible project ZIP export and a verified default reference project.

**Acceptance:** KiCad verifies both the default and an edited placement with zero parity findings, preserves all links after a native board save and detects net and value mismatches.

**Depends on:** P8-C6, P8-C7

**Evidence:** Accepted 8309ee7. All six project tests passed in GitHub Actions run 48648298294 using KiCad 9.0.9. The two positive layouts retained three symbol links and seven pad memberships with zero parity findings and four expected opens after native save. KiCad detected the deliberately changed pad net and resistor value. All 778 Windows tests and an installed project ZIP export passed. See docs/KICAD_REFERENCE.md.

#### P8-C9 · Codex · Export the linked project from the desktop placement editor

Status: done · Estimate: 5 active hours

**Action:** Add direct KiCad project ZIP export for the current layout, with installed reference passives and shared placement checks.

**Deliverable:** Desktop export action and a verified edited-layout ZIP.

**Acceptance:** Export a moved and rotated layout from a withdrawn editor and an installed Windows wheel. Verify its placement and parity in KiCad, cancellation, geometry rejection and protection of existing output.

**Depends on:** P8-C8

**Evidence:** Accepted 13398f0. Withdrawn Windows source and installed-wheel editor checks passed. GitHub Actions run 48765078600 used KiCad 9.0.9 to validate the installed desktop ZIP, including the edited header, zero parity findings and four expected opens. Cancellation, out-of-board rejection and protection of existing output passed. All 779 Windows regression tests passed. See docs/KICAD_REFERENCE.md.

#### P8-C10 · Codex · Package the linked KiCad project for Windows

Status: done · Estimate: 4 active hours

**Action:** Ship the desktop exporter and an editable reference KiCad project in the Windows handoff.

**Deliverable:** Windows 0.4.50 ZIP with a verified sample, install and upgrade instructions, and checksums.

**Acceptance:** Verify a fresh isolated install and an upgrade from 0.4.49 using the released ZIP. Preserve a previously saved layout and verify both reference and edited projects with native KiCad parity checks.

**Depends on:** P8-C9

**Evidence:** Accepted 0.4.50 at 954bb5c. All 779 Windows tests, 27 installed CLI/HTTP calls and 72 archive checksums passed. Fresh installation and upgrade from 0.4.49 matched the KiCad-verified project exports. The saved layout was unchanged. KiCad 9.0.9 run 48765861527 verified zero parity findings and four expected opens. The PCB remains unrouted. See docs/LOCAL_RELEASE.md.

#### P8-C11 · Codex · Make linked KiCad project exports reproducible

Status: done · Estimate: 3 active hours

**Action:** Use stable schematic identifiers and fixed ZIP metadata when exporting a linked reference project.

**Deliverable:** Byte-identical project archives for repeat exports of the same placement.

**Acceptance:** Compare exports across Windows source, an installed wheel and Linux CI. Check an edited layout and verify schematic parity and preserved output protection.

**Depends on:** P8-C10

**Evidence:** Accepted 70d9ef3. Windows source, installed-wheel and Linux CI project ZIPs matched byte for byte for the default and edited layouts. All 780 Windows regression tests and three isolated withdrawn-widget checks passed. KiCad 9.0.9 run 48768119631 verified zero parity findings and four expected opens. See docs/KICAD_REFERENCE.md.

#### P8-C12 · Codex · Clean up pending Tk callbacks when desktop windows close

Status: done · Estimate: 4 active hours

**Action:** Cancel queued embedded chart draws and the worker poll at window destruction. Run the board widget checks together in CI.

**Deliverable:** Tk teardown repair and a regression that checks pending callbacks after closing a preview and the desktop.

**Acceptance:** Reproduce stale callbacks on the previous source. Pass the Windows GUI suite and repeated board checks in single processes, and verify the grouped checks from an installed wheel.

**Depends on:** P8-C11

**Evidence:** Accepted d5b31d1 with GUI test configuration at 1576a1f. The previous source reported 59 stale Tcl callbacks during repeated board checks. All 26 Windows GUI checks, 80 repeated board checks, four installed-wheel checks and 780 core tests passed. GitHub run 48770526123 passed grouped GUI and native KiCad checks. The earlier native Windows exit did not recur. See docs/DESKTOP.md.

#### P8-C13 · Codex · Package reproducible KiCad exports and Tk cleanup for Windows

Status: done · Estimate: 4 active hours

**Action:** Build the Windows 0.4.51 handoff with the Tk teardown repair and deterministic KiCad sample.

**Deliverable:** Release ZIP with a verified wheel, updated project, quickstart and SHA-256 checksums.

**Acceptance:** Verify clean installation and upgrade from 0.4.50 using the release ZIP. Preserve the saved layout and verify byte-identical exports and callback cleanup.

**Depends on:** P8-C12

**Evidence:** Accepted 0.4.51 at aa13166. All 780 Windows core tests, 26 grouped installed GUI checks, 27 installed ngspice calls and 72 archive checksums passed. Fresh install and upgrade from 0.4.50 verified the native default and edited projects byte for byte, retained the saved layout, and closed with no pending Tk callbacks. KiCad 9.0.9 run 48771125536 reported zero parity issues and four expected opens. See docs/LOCAL_RELEASE.md.

#### P8-C14 · Codex · Make Windows handoff assembly reproducible from the checkout

Status: done · Estimate: 4 active hours

**Action:** Assemble the handoff from accepted predecessor, wheel, committed source and native KiCad inputs.

**Deliverable:** One local build command with a checksum receipt and output protection.

**Acceptance:** Rebuild and byte-compare the existing 0.4.51 ZIP. Reject invalid inputs and outputs without publishing a partial archive.

**Depends on:** P8-C13

**Evidence:** Windows reconstructed the 0.4.51 archive byte for byte from inside and outside the checkout with all 72 checksums. All 786 Windows core tests passed, including six dedicated CLI tests. See docs/LOCAL_RELEASE.md.

#### P8-C15 · Codex · Build and verify the Windows handoff in GitHub Actions

Status: done · Estimate: 4 active hours

**Action:** Use same-run KiCad evidence to build the Windows wheel and ZIP twice, compare the hashes and publish the verified artifact.

**Deliverable:** Windows workflow job with a downloadable ZIP, SHA-256 sidecar and assembly receipt.

**Acceptance:** Pass the workflow on a hosted Windows runner and independently verify the downloaded ZIP, its member checksums and its native KiCad inputs.

**Depends on:** P8-C14

**Evidence:** GitHub run 48775027605 at 64eabc0 passed native KiCad and Windows packaging. Both wheels and ZIPs matched, all seven payload checksums were verified, and the packaged wheel installed. An independent download and local rebuild matched SHA-256 d5277ae5d339cbd8fd4982643f04f4bb895520fa81ae4ba828c416388f003462. All 787 Windows core tests passed. The prior 0.4.51 handoff still reproduces its recorded hash. See docs/LOCAL_RELEASE.md.

#### P8-C16 · Codex · Verify Windows handoff fresh installation and upgrade in GitHub Actions

Status: done · Estimate: 4 active hours

**Action:** Install the assembled ZIP's wheel in a fresh environment and upgrade a separate 0.4.50 installation with a persisted board layout.

**Deliverable:** Windows CI gate and two installation receipts beside the verified ZIP.

**Acceptance:** Both installed desktop paths must reproduce default and edited native-verified KiCad archives, preserve existing files and clean up withdrawn preview callbacks. Independently verify the downloaded receipts and ZIP.

**Depends on:** P8-C15

**Evidence:** GitHub run 48777149981 at b6c8964 passed seven packaging tests, a fresh wheel install and a 0.4.50 to 0.4.51 upgrade. Both installs reproduced native KiCad project bytes. Independent download verified the two receipts, outer SHA-256 and all seven payload checksums. KiCad found zero schematic parity issues and four expected open connections in both layouts. See docs/LOCAL_RELEASE.md.

#### P8-C17 · Codex · Undo and redo manual reference board placement edits

Status: done · Estimate: 4 active hours

**Action:** Keep a bounded in-session history of reference board placements. Treat a drag as one move and update the 2D editor, geometry checks and live 3D preview when restoring a layout.

**Deliverable:** Undo and Redo controls for reference RC placement, with withdrawn widget tests and validation of the restored KiCad export.

**Acceptance:** Undo and redo a multi-event drag and rotation, preserve or clear redo at the correct points, and start a new history on successful reopen. Verify the edited export in native KiCad and rerun the Windows handoff checks.

**Depends on:** P8-C3, P8-C4, P8-C16

**Evidence:** Accepted 4f586db. All 787 Windows core and 27 withdrawn GUI tests passed; five board checks passed again from the downloaded wheel. A separate run replayed 50 history entries across all three components. GitHub run 48778466529 passed native KiCad parity, five installed board checks, fresh Windows installation and upgrade from 0.4.50. Both layout exports matched the previous native samples byte for byte. The independently downloaded CI ZIP and both install receipts verified. See docs/BOARD_PLACEMENT.md and planning/HANDOFF.md.

#### P8-C18 · Codex · Protect unsaved changes to the reference board layout

Status: done · Estimate: 4 active hours

**Action:** Track whether the visible board differs from its saved layout and guard replacement, board-window close and desktop close with save, discard and cancel choices.

**Deliverable:** Unsaved layout indicator and data-loss protection for the reference RC board editor.

**Acceptance:** Verify that undo and redo track the saved state, cancelled and failed saves preserve the draft, and deferred desktop shutdown protects all open board editors. Repeat native KiCad and Windows installation checks.

**Depends on:** P8-C17

**Evidence:** Accepted 4ca13c3. All 787 Windows core tests, 29 withdrawn Windows GUI tests and seven board tests from the downloaded wheel passed. GitHub Actions run 48816137613 passed all seven installed board checks, native KiCad 9.0.9 parity and fresh Windows install and upgrade from 0.4.50. The default and edited KiCad exports matched prior samples byte for byte. Independent download verified the ZIP SHA-256, seven member checksums and both installation receipts.

#### P8-C19 · Codex · Recover reference board placements after native KiCad edits

Status: done · Estimate: 5 active hours

**Action:** Use KiCad's Python reader to recover the reference component coordinates and quarter-turn orientations from a standalone or linked board, after checking the outline, footprints, pad dimensions and nets.

**Deliverable:** Import command for a new CircuForge layout JSON and proof of a placement round-trip.

**Acceptance:** Round-trip both board forms through native move, rotate and save. Reject changed pad assignments or geometry and verify the returned layout in the Windows board editor.

**Depends on:** P8-C6, P8-C8, P8-C18

**Evidence:** Accepted 61f29a8. KiCad 9.0.9 run 48818831429 passed all 18 PCB checks, including two native import round-trips and six rejected mutations. The downloaded Windows wheel opened the recovered JSON and reproduced the same 3D pin positions and re-exported PCB bytes. All 787 Windows core tests passed. Windows CI fresh install and upgrade, both receipts, and all seven member checksums verified. See planning/HANDOFF.md.

#### P8-C20 · Codex · Import KiCad reference placements directly in the desktop editor

Status: done · Estimate: 6 active hours

**Action:** Read standalone and linked reference PCBs in the installed desktop and validate their placements and pin assignments. Protect the active layout and mark a successful import as unsaved JSON.

**Deliverable:** Import KiCad PCB action and direct-import evidence for fresh and upgraded Windows installs.

**Acceptance:** Compare the desktop reader with native KiCad on boards and negative controls, verify the save and discard interactions, and reproduce the native PCB from imported placement in both Windows installation paths.

**Depends on:** P8-C18, P8-C19

**Evidence:** Accepted d1d112a. All 793 Windows core tests, 30 withdrawn Windows GUI tests and eight board checks with a locally installed wheel passed. GitHub Actions 48824159231 passed 24 PCB tests, eight installed board editor checks and direct import after both fresh Windows installation and upgrade from 0.4.50. Both installation paths reproduced the native re-export byte for byte. See planning/HANDOFF.md.

#### P8-C21 · Codex · Import linked reference KiCad ZIPs without manual extraction

Status: done · Estimate: 5 active hours

**Action:** Accept the CircuForge project ZIP in the desktop import action and pass the bounded PCB member through the existing placement and pin checks.

**Deliverable:** One KiCad import action for standalone PCBs and linked reference ZIPs, plus verified package installation receipts.

**Acceptance:** Open an exported ZIP and a ZIP containing a board edited and saved in KiCad. Reject malformed or unsupported archives, protect active layouts, and reproduce the native PCB bytes after fresh installation and upgrade.

**Depends on:** P8-C8, P8-C20

**Evidence:** Accepted 2eb7120. All 799 Windows core, 31 withdrawn Windows GUI and nine downloaded-wheel board checks passed. GitHub Actions 48826105217 passed 24 PCB, 14 project and nine desktop board checks. The fresh install and upgrade from 0.4.50 imported both the native-edited PCB and its ZIP and reproduced the same PCB bytes. Independent download verified both receipts and all seven ZIP member checksums.

#### P8-C22 · Codex · Inspect reference net membership in the placement editor

Status: done · Estimate: 4 active hours

**Action:** Add a net selector that lists pin IDs and highlights the selected net's pads and dashed guides on the current placement.

**Deliverable:** Read-only 2D inspection for VIN, VOUT and GND from the reference placement model.

**Acceptance:** Verify all seven pin memberships, coordinate refresh after editing and restoring a placement, and exact PCB bytes while a net is highlighted after fresh install and upgrade.

**Depends on:** P8-C3, P8-C21

**Evidence:** Accepted c289968. All 799 Windows core tests and 32 withdrawn Windows GUI tests passed. GitHub Actions 48829434996 passed ten installed board checks, the Linux minimum-width assertions and native KiCad parity. Fresh Windows installation and upgrade from 0.4.50 verified the VOUT pins after PCB and project ZIP import and reproduced the native export bytes.

#### P8-C23 · Codex · Highlight inspected net pads in the reference 3D preview

Status: done · Estimate: 4 active hours

**Action:** Share the 2D editor's selected net with the 3D preview and mark the current pad centres with a readable pin list.

**Deliverable:** Synchronized 3D pad markers for VIN, VOUT and GND on the reference RC placement.

**Acceptance:** Verify marker coordinates, live selection, camera preservation and teardown after queued redraws. Recheck imported PCB and ZIP placements in fresh and upgraded Windows handoffs.

**Depends on:** P8-C4, P8-C22

**Evidence:** Accepted d53a384. All 799 Windows core tests, 33 withdrawn Windows GUI tests and eleven board checks from the downloaded wheel passed. GitHub Actions 48836008338 passed eleven installed board checks and native KiCad parity. Fresh installation and upgrade from 0.4.50 verified the highlighted VOUT pad centres after import and reproduced the native PCB bytes. The downloaded ZIP, seven member hashes and both installation receipts verified.

#### P8-C24 · Codex · Snap manual reference board placement to an optional grid

Status: done · Estimate: 4 active hours

**Action:** Offer 0.25, 0.5 and 1 mm drag snapping and draw the grid at a legible interval. Preserve directly entered coordinates and keep each drag as one undo step.

**Deliverable:** Per-window placement grid and verified snapped KiCad export.

**Acceptance:** Check all three intervals, free dragging, exact numeric moves, geometry warnings and undo. Export a snapped placement and verify it in native KiCad. Repeat installed Windows checks after fresh installation and upgrade.

**Depends on:** P8-C3, P8-C17, P8-C23

**Evidence:** Accepted 7a5951f. All 799 Windows core tests and 34 withdrawn Windows GUI tests passed. GitHub Actions 48838330003 passed twelve installed board checks and verified the snap-dragged and rotated header in native KiCad 9.0.9. Fresh Windows install and upgrade from 0.4.50 both exercised snapping and undo and reproduced the verified project bytes. Independent download checked both receipts and all seven ZIP member hashes.

#### P8-C25 · Codex · Locate board placement geometry problems in both editor views

Status: done · Estimate: 4 active hours

**Action:** Share the existing geometry checks across the display and export guard. Mark footprints outside the board, mark both footprints in a collision and outline their overlap in 2D.

**Deliverable:** Synchronized 2D and 3D geometry warnings for the reference board.

**Acceptance:** Verify overlap bounds, out-of-board and restored-draft warnings, camera preservation and export rejection. Clear warnings with undo in both installed Windows paths, then verify the native KiCad output.

**Depends on:** P8-C3, P8-C23, P8-C24

**Evidence:** Accepted a6b860f. All 799 Windows core and 35 withdrawn Windows GUI tests passed. GitHub Actions 48840874192 passed thirteen installed board checks and native KiCad parity. Fresh Windows installation and upgrade from 0.4.50 showed and cleared the same geometry warning in both views and reproduced the native PCB bytes. The downloaded package matched both receipts and all seven ZIP member hashes.

#### P8-C26 · Codex · Move reference footprints with the board's arrow-key controls

Status: done · Estimate: 4 active hours

**Action:** Bind directional movement to the focused board. Translate from the current position by the active grid interval or 0.1 mm with the grid off.

**Deliverable:** Keyboard placement controls with visible focus, undo and geometry feedback.

**Acceptance:** Verify all four directions, scope to the board, retained numeric precision, the three grid step sizes, undo and boundary warnings. Verify a keyboard-edited export in KiCad and rerun both installed Windows paths.

**Depends on:** P8-C24, P8-C25

**Evidence:** Accepted 5b6bb25. All 799 Windows core tests, 36 withdrawn Windows GUI tests and fourteen checks from the downloaded Windows wheel passed. GitHub Actions 48871569842 passed fourteen installed board tests and verified the keyboard-edited header with native KiCad 9.0.9. Fresh Windows installation and upgrade from 0.4.50 exercised keyboard moves and undo with grid enabled and disabled and reproduced the native output. Both receipts and all seven ZIP member hashes matched after download.

#### P8-C27 · Codex · Export a reproducible reference board placement report

Status: done · Estimate: 4 active hours

**Action:** Record the current layout, courtyard bounds, pad positions and assignments, and geometry findings in a versioned JSON report.

**Deliverable:** Placement report action in the desktop and a report verified against native KiCad.

**Acceptance:** Verify deterministic output for one layout, warnings for an invalid draft, cancellation and write protection. Compare the report to all seven native KiCad pads and reproduce the report in both installed Windows paths.

**Depends on:** P8-C25, P8-C26

**Evidence:** Accepted f75c42d. All 800 Windows core tests, 37 withdrawn Windows GUI tests, and fifteen downloaded-wheel board checks passed. KiCad 9.0.9 run 48873782194 matched all three placements and seven pads against the JSON. Fresh Windows installation and upgrade from 0.4.50 regenerated the report byte for byte. Independent download verified both receipts and all seven package member hashes.

#### P8-C28 · Codex · Verify and reopen reference board placement reports

Status: done · Estimate: 4 active hours

**Action:** Recompute report fields from the embedded board layout and restore it as an unsaved draft only after successful verification.

**Deliverable:** Open report action using the existing unsaved-layout protection.

**Acceptance:** Reject inconsistent report fields, duplicate JSON keys and oversized data before altering the active draft. Restore a verified draft with geometry warnings and reopen the native-checked report after each Windows installation path.

**Depends on:** P8-C18, P8-C27

**Evidence:** Accepted runtime 973df3d. The final Windows run passed 805 core tests and 38 withdrawn widget tests. All sixteen board checks passed in GitHub Actions 48875120740 and from the downloaded Windows wheel. Fresh install and upgrade from 0.4.50 reopened the same native-verified report and restored its coordinates. Both receipts and all seven ZIP member hashes matched after download.

#### P8-C29 · Codex · Compare the current reference board with a saved placement

Status: done · Estimate: 4 active hours

**Action:** Match footprints by reference ID and show baseline, current snapshot, signed coordinate differences and shortest rotation for a saved layout or verified placement report.

**Deliverable:** Read-only comparison table in the board editor.

**Acceptance:** Verify coordinate and orientation differences, order independence, rejection of inconsistent reports and preservation of the draft. Exercise both baseline types on fresh and upgraded Windows installs.

**Depends on:** P8-C26, P8-C28

**Evidence:** Accepted 2eaf986. All 806 Windows core and 39 withdrawn GUI tests passed. GitHub Actions 48877388035 passed seventeen installed board checks and KiCad parity. Fresh installation and upgrade from 0.4.50 verified a moved header against the saved layout and zero change against the matching placement report. Both receipts and all seven payload hashes matched after download.

#### P8-C30 · Codex · Export reference board placement comparisons as CSV

Status: done · Estimate: 3 active hours

**Action:** Save the displayed comparison snapshot as numeric CSV with footprint IDs, both poses and signed differences. Preserve the draft and existing files.

**Deliverable:** Save CSV action in the placement comparison window.

**Acceptance:** Verify decimal precision, signed rotations, cancellation, snapshot stability and refusal to overwrite. Compare CSV bytes from fresh and upgraded Windows installs against the KiCad workflow evidence.

**Depends on:** P8-C29

**Evidence:** Accepted 8aee749. All 807 Windows core and 39 withdrawn GUI tests passed. GitHub Actions 48882087584 passed 17 board checks and KiCad parity. The 17 board checks also passed from the downloaded Windows wheel. Fresh install and upgrade from 0.4.50 produced the same CSV bytes as the KiCad job and local GUI. The ZIP, both installation receipts and seven payload hashes were independently verified.

#### P8-C31 · Codex · Compare editor placement directly with KiCad files

Status: done · Estimate: 3 active hours

**Action:** Use a compatible KiCad PCB or CircuForge KiCad project ZIP as the comparison baseline with the existing board import validation.

**Deliverable:** With KiCad file action and CSV export in the board comparison.

**Acceptance:** Verify both file types, cancelled selection, invalid board rejection, unchanged draft and undo history. Check all three footprints against the native KiCad evidence and reproduce identical CSVs on fresh and upgraded Windows installations.

**Depends on:** P8-C19, P8-C30

**Evidence:** Accepted 77598f1. All 807 Windows core and 40 withdrawn GUI tests passed. GitHub Actions 48947673982 passed 18 board checks and KiCad parity. All 18 board checks also passed from the downloaded Windows wheel. Fresh installation and upgrade from 0.4.50 produced identical CSVs from the native PCB and project ZIP. All three placements matched the native evidence. The ZIP, both receipts and seven payload hashes were independently verified.

#### P8-C32 · Codex · Show both placement snapshots on the reference board map

Status: done · Estimate: 4 active hours

**Action:** Draw baseline and snapshot courtyard outlines, origin movement arrows and pad-one markers from the existing comparison.

**Deliverable:** Read-only two-dimensional map in the placement comparison window.

**Acceptance:** Verify the board scale, translated and rotation-only footprints, off-board fit and preservation of the snapshot after editor changes. Check the displayed geometry against the CSV on fresh and upgraded Windows installs.

**Depends on:** P8-C31

**Evidence:** Accepted d524d98. All 807 Windows core and 41 withdrawn GUI tests passed. GitHub Actions 48948395157 passed 19 board checks and KiCad parity. The downloaded Windows wheel also passed all 19 board checks. Fresh installation and upgrade from 0.4.50 verified movement geometry against CSV, and both receipts and all seven archive payload hashes matched.

#### P8-C33 · Codex · Finish Tk theme initialization in grouped placement checks

Status: done · Estimate: 2 active hours

**Action:** Process the initial theme notification while the editor root is live in both short comparison checks.

**Deliverable:** Grouped UI tests that close the two comparison roots without stale theme callbacks.

**Acceptance:** Trace the callback warnings to the original checks, run the entire withdrawn Windows UI suite and repeat the board group in one process without a callback from a destroyed interpreter.

**Depends on:** P8-C32, P8-C12

**Evidence:** Accepted 6495014. Tcl tracing attributed two stale theme notifications to the overlay and KiCad comparison checks before repair. All 41 withdrawn Windows GUI tests passed with no stale theme notifications, and five board-group repeats passed 95 checks in one process. GitHub Actions 48949510199 passed 19 board checks, native parity, fresh installation and upgrade from 0.4.50. The downloaded wheel had identical contents to the previous accepted build across all 64 entries.

#### P8-C34 · Codex · Compare reference board placement findings

Status: done · Estimate: 3 active hours

**Action:** Compare existing courtyard and board-edge findings between the two placement snapshots using footprint IDs.

**Deliverable:** Placement geometry panel with new, resolved and remaining findings.

**Acceptance:** Verify a clean comparison, a resolved board-edge finding, a new finding and overlap identity after changes in footprint order and overlap area. Check snapshot stability and exercise the panel on both Windows install paths.

**Depends on:** P8-C32, P8-C33

**Evidence:** Accepted 4d24c06. All 808 Windows core and 41 withdrawn GUI tests passed. GitHub Actions 48950204997 passed 19 board checks and native KiCad parity. The downloaded wheel also passed all 19 board checks. Both Windows installation paths displayed the clean result and a resolved board-edge finding. The ZIP, seven payload hashes and both receipts were independently verified.

#### P8-C35 · Codex · Package the Phase 8 board editor as Windows 0.4.52

Status: done · Estimate: 4 active hours

**Action:** Version the Windows handoff and verify fresh installation and an in-place upgrade from the accepted 0.4.51 release.

**Deliverable:** Verified Windows ZIP with source, wheel, quickstart, editable unrouted KiCad reference and checksums.

**Acceptance:** Reproduce the Windows ZIP in CI, verify every payload hash and install the downloaded wheel. Keep a 0.4.51 layout byte for byte after upgrade and exercise placement comparison, CSV and KiCad export.

**Depends on:** P8-C34, P8-C13

**Evidence:** Accepted 829b72d. GitHub Actions 48951118075 passed 19 native board checks, rebuilt the 0.4.52 ZIP twice and verified fresh install and upgrade from 0.4.51. Local replay matched the ZIP and seven payload hashes. The downloaded wheel reproduced both installation receipts, retained the 0.4.51 saved layout byte for byte and passed 41 withdrawn GUI checks. All 808 Windows core tests and two actual installed ngspice simulations passed.

#### P8-C36 · Codex · Route and verify the default RC reference board

Status: done · Estimate: 6 active hours

**Action:** Apply the owner's approved route to the default two-layer RC layout, with fixed copper connecting the three schematic nets.

**Deliverable:** Editable routed KiCad project and native connectivity and DRC reports.

**Acceptance:** Verify zero open connections, zero schematic-parity findings and no design violations before and after a native KiCad save. Verify removal of the VIN track creates the expected open. Reject a changed placement for routed export.

**Depends on:** P8-C35, P8-C8

**Evidence:** Accepted eaac368 after owner authorization. KiCad 9.0.9 run 48952207356 passed sixteen project checks and nineteen desktop board checks. The routed board had zero open connections, schematic parity findings or design violations before and after a native save. Removing VIN opened J1.1 to R1.1. Three footprint-library availability warnings remain. The local export matched the downloaded routed ZIP. All 809 Windows core tests and 41 withdrawn GUI tests passed.

#### P8-C37 · Codex · Export the routed reference from the desktop board editor

Status: done · Estimate: 3 active hours

**Action:** Offer a separate routed KiCad project action for the default RC placement. Preserve the current layout and existing unrouted export actions.

**Deliverable:** Desktop routed project ZIP and installed Windows checks against the KiCad-tested archive.

**Acceptance:** Reject moves and rotations before the file dialog. Verify undo, redo, cancellation, overwrite protection, compact toolbar width and exact routed ZIP equality on fresh install and upgrade.

**Depends on:** P8-C36

**Evidence:** Accepted 5ce0430. GitHub Actions 49012049608 passed 16 KiCad project and 20 desktop board tests. Fresh install and upgrade from 0.4.51 reproduced the native routed archive byte for byte. The downloaded Windows build passed all seven payload hashes and 20 board tests. Local Windows checks passed 809 core and 42 withdrawn GUI tests.

#### P8-C38 · Codex · Inspect the routed RC copper in the editor and 3D preview

Status: done · Estimate: 4 active hours

**Action:** Share the fixed reference geometry between KiCad export and the optional front-copper overlay. Filter traces by net and hide them when the reference placement changes.

**Deliverable:** Show copper control for the two board views, with synchronized net selection and placement history.

**Acceptance:** Compare the seven segment endpoints and widths with KiCad output. Check per-net counts, movement, rotation, undo, camera preservation and return to guides. Verify the routed ZIP stays byte-identical and both Windows installation paths exercise the overlay.

**Depends on:** P8-C37

**Evidence:** Accepted 79e337a. GitHub Actions 49013134159 passed 21 board checks, 16 KiCad project checks and both Windows install paths. Routed ZIP SHA-256 stayed unchanged. Local Windows runs passed 809 core and 43 withdrawn GUI checks. All 21 board checks passed with the downloaded wheel.

#### P8-C39 · Codex · Reroute edited RC placements on front copper

Status: done · Estimate: 6 active hours

**Action:** Recompute complete front-layer connections for J1, R1 and C1 after placement edits. Keep the original route for the default board.

**Deliverable:** Bounded RC router shared by both views, routed desktop export and the project CLI.

**Acceptance:** Verify four edited layouts before and after a native save, reject invalid placements without partial output and reproduce the edited J1 project on both Windows install paths.

**Depends on:** P8-C38

**Evidence:** Accepted 32caa2d. Run 49013986492 passed 21 project and 21 desktop board checks. Eight KiCad 9.0.9 reports had zero opens, parity findings and design violations. The four edited ZIPs matched local replay. Windows fresh install and upgrade reproduced the edited header project. Local checks passed 810 core, 43 withdrawn GUI and 21 downloaded-wheel board tests.

#### P8-C40 · Codex · Route a blocked RC net through one via and the rear layer

Status: done · Estimate: 6 active hours

**Action:** Keep successful front routes unchanged and try a plated through via to J1 when each front-only order fails.

**Deliverable:** Layer-aware KiCad project, synchronized board views and two reproducible via fixtures.

**Acceptance:** Verify two layouts that fail front-only search before and after a KiCad save. Removing each via must open the net. Preserve existing ZIPs and verify Windows fresh installation and upgrade.

**Depends on:** P8-C39

**Evidence:** Accepted 97e0ef4 in run 49015158089. Both via fixtures passed native KiCad 9.0.9 checks and both removal controls opened GND. Five front-only samples stayed byte-identical. Windows install and upgrade reproduced the via ZIP. Local tests passed 811 core, 44 withdrawn GUI and 22 downloaded-wheel board checks.

#### P8-C41 · Codex · Shorten edited RC routes with 45-degree segments

Status: done · Estimate: 5 active hours

**Action:** Try clearance-checked shortcuts between fixed endpoints on each routed layer while preserving branches and vias.

**Deliverable:** Automatic route shortening and a comparison against the six P8-C40 PCB fixtures.

**Acceptance:** Reduce length and bends on each fixture, preserve the original reference ZIP and verify angles, connectivity, parity and DRC before and after native saves. Exercise both Windows install paths.

**Depends on:** P8-C40

**Evidence:** Accepted 0149578 in run 49016088865. Six edited fixtures fell from 315.00 to 270.92 mm and 55 to 35 bends. Twelve native reports passed with known library warnings. Both Windows install paths passed. Local runs passed 818 core, 44 withdrawn GUI and 22 downloaded-wheel board checks.

#### P8-C42 · Codex · Configure RC track width, clearance, via diameter and layer use

Status: done · Estimate: 5 active hours

**Action:** Apply bounded routing settings consistently to the desktop, previews, command line and routed KiCad project.

**Deliverable:** Session-local settings dialog, CLI flags and custom KiCad net class.

**Acceptance:** Exercise all width and clearance pairs, reject impossible routes, preserve default exports and verify custom copper and clearance controls with native KiCad and both Windows install paths.

**Depends on:** P8-C41

**Evidence:** Accepted 60eda2b in run 49017568882. Four custom native reports passed with known library warnings. Stricter controls produced 6 and 10 clearance findings. Both Windows install paths reproduced the custom via project. Local checks passed 846 core, 45 withdrawn GUI and 23 downloaded-wheel board tests.

#### P8-C43 · Codex · Save routing values with the RC layout and offer built-in profiles

Status: done · Estimate: 4 active hours

**Action:** Persist applied rules, guard unsaved edits and restore settings in desktop and CLI while preserving legacy layout bytes.

**Deliverable:** Versioned layout JSON, three profiles, CLI overrides and reopened KiCad samples.

**Acceptance:** Reject malformed settings, exercise cancellation and reopening, preserve default v1 files and reproduce both custom KiCad archives and the saved via layout across Windows installation paths.

**Depends on:** P8-C42

**Evidence:** Accepted e19e325 in run 49086175173. Both profile replays matched their native KiCad projects. Fresh install and upgrade reproduced identical v2 JSON. Local tests passed 857 core, 46 withdrawn GUI and 24 downloaded-wheel board checks. All 120 settings combinations round-tripped on the via-4 layout.

#### P8-C44 · Codex · Move and rotate reference RC components in the 3D preview

Status: done · Estimate: 4 active hours

**Action:** Separate orbit from editing, pick visible bodies and preview grid moves before applying them to the shared board.

**Deliverable:** Opt-in mouse editing with cancellation, quarter turns, shared undo and refreshed copper.

**Acceptance:** Verify projected drags, side and overlap picking, cancellation, camera preservation, undo, rotation and routed KiCad output.

**Depends on:** P8-C43

**Evidence:** Accepted 8961edd in run 49087071753. Local checks passed 857 core, 49 withdrawn GUI and 27 downloaded-wheel board tests. Four large-view edits matched the KiCad-verified J1 ZIP. Small-view pixel rounding is documented. Windows fresh installation and upgrade passed.

#### P8-C45 · Codex · Render shaded 0805 packages and the three-pin header

Status: done · Estimate: 4 active hours

**Action:** Replace courtyard boxes with illustrative surfaces and select parts by intersecting their visible front geometry.

**Deliverable:** Bevelled bodies, terminations, tapered posts, rear solder and pad-aligned placement.

**Acceptance:** Verify all four rotations, picking, rear visibility, stable camera bounds and unchanged KiCad exports.

**Depends on:** P8-C44

**Evidence:** Accepted d8f40ce in run 49088805845. Passed 870 core, 50 withdrawn GUI, 28 wheel board checks and 160 offscreen renders. All 11 exported KiCad ZIPs matched P8-C44. Windows installation and upgrade passed. Tip picking limits are documented.

#### P8-C46 · Codex · Add full screen, part focus and standard 3D board views

Status: done · Estimate: 3 active hours

**Action:** Share the active part with the editor and provide preview-only full screen, part framing, top, bottom and isometric cameras.

**Deliverable:** F11 and Escape controls, Focus and view buttons in the RC preview.

**Acceptance:** Check full-screen requests on a withdrawn window, projected orientations, rotation-aware focus, drag cancellation and unchanged placement history.

**Depends on:** P8-C45

**Evidence:** Accepted c659374 in run 49091758808. Passed 870 core, 53 withdrawn GUI, 31 wheel board checks and 108 framing probes. Windows fresh installation and upgrade passed. Full-screen requests used a mock window manager.

#### P8-C47 · Codex · Measure part spacing and board dimensions and check 3D interference

Status: done · Estimate: 4 active hours

**Action:** Measure planar pad-centroid spacing and minimum package gap, draw board dimensions and check every component pair for contact and intersection.

**Deliverable:** Live RC preview ruler, dimension guides and distinct touching and collision notices.

**Acceptance:** Verify contact boundaries, rotated and chamfered bodies, drag cancellation, undo and unchanged KiCad outputs.

**Depends on:** P8-C46

**Evidence:** Accepted 0dcb3af in run 49113310446. Passed 895 core, 55 withdrawn GUI and 33 downloaded-wheel board tests. Independent optimization agreed on 48 pair cases including 26 collisions. Fresh installation and upgrade passed.

#### P8-C48 · Codex · Resize the rectangular RC board and reroute within its outline

Status: done · Estimate: 5 active hours

**Action:** Support 10–100 mm dimensions with fixed coordinates or proportional centre placement, shared undo, v3 persistence and size-aware preview, reporting and KiCad exchange.

**Deliverable:** Board size controls, dynamic router bounds and three resized KiCad projects.

**Acceptance:** Preserve old layouts, reject invalid outlines, verify size changes in both views, test undo and round-trip custom dimensions through KiCad with native DRC and parity checks.

**Depends on:** P8-C47

**Evidence:** Accepted 806aa67 in run 49114603693. Passed 908 core, 56 withdrawn GUI and 34 downloaded-wheel checks. All 98 local layouts round-tripped, 68 routed and 30 invalid drafts were blocked. Three resized boards passed KiCad before and after resave. Windows installation and upgrade passed.

#### P8-C49 · Codex · Auto-place the RC components to shorten routed copper

Status: done · Estimate: 4 active hours

**Action:** Compare complete routes for compact candidates, keep the connector anchored where possible and reject overlaps, ties and regressions.

**Deliverable:** Auto place button, length comparison, one-step undo and three KiCad examples.

**Acceptance:** Verify non-overlap, repairs, rule preservation, deterministic replay, unchanged failures and native track lengths before and after resaving.

**Depends on:** P8-C48

**Evidence:** Accepted 1865031 in run 49115913014. Passed 925 core, 57 withdrawn GUI and 35 downloaded-wheel checks. The reference track length fell from 53.006 to 11.268 mm. Three placements passed KiCad DRC and parity before and after resaving. Fresh install and upgrade passed.

#### P8-C50 · Codex · Lock individual RC components for automatic placement

Status: done · Estimate: 3 active hours

**Action:** Preserve locked positions and rotations while searching for shorter complete routes with the remaining components.

**Deliverable:** Per-part lock controls, undo and redo, v4 layout persistence and six KiCad examples.

**Acceptance:** Check every lock combination, unchanged failures, scaling and manual edits, then verify exported poses and tracks before and after KiCad resave.

**Depends on:** P8-C49

**Evidence:** Accepted c7c62c7 in run 49119508554. Passed 954 core, 58 withdrawn GUI and 36 downloaded-wheel checks. All 288 probe cases preserved locks, including 81 unchanged unrouted layouts. Six partial lock combinations passed KiCad DRC and parity before and after resaving. Fresh install and upgrade passed.

#### P8-C51 · Codex · Reserve rectangular areas on both RC board layers

Status: done · Estimate: 4 active hours

**Action:** Exclude component courtyards, tracks and vias from fixed rectangles while respecting placement locks.

**Deliverable:** Editable keep-outs, 2D and 3D overlays, v5 layouts, KiCad rule areas and a sample detour.

**Acceptance:** Check geometry, detours, blocked routes, both copper layers, locked parts, save and undo, native DRC and unrouted reimport.

**Depends on:** P8-C50

**Evidence:** Accepted 536567a in run 49144793346. Passed 976 core, 59 withdrawn GUI and 37 downloaded-wheel checks. All 120 profiles routed the example. In 96 placement cases, 33 remained unrouted. Native KiCad DRC, parity, resave, placement import, Windows installation and upgrade passed.

#### P8-C52 · Codex · Add unplated mounting holes to the reference board

Status: done · Estimate: 4 active hours

**Action:** Reserve a fixed square margin around each editable drill during placement and routing on both faces.

**Deliverable:** Hole editor, drilled substrate preview, v6 persistence, KiCad NPTH footprints and a two-hole example.

**Acceptance:** Verify drill geometry, clearance, lock conflicts, mesh openings, native save and reimport, DRC, schematic parity and Windows packaging.

**Depends on:** P8-C51

**Evidence:** Accepted 56ba2f8 in run 49237266891. Passed 998 core, 60 withdrawn GUI and 38 downloaded-wheel checks. All 701 diameters round-tripped locally. In 96 placement probes 36 locked conflicts remained unrouted. Native KiCad verified two NPTH drills before and after saving. Fresh installation and upgrade passed.

#### P8-C53 · Codex · Edit polygonal board boundaries in the RC desktop

Status: done · Estimate: 5 active hours

**Action:** Use one validated outline for placement, routing, 2D and 3D geometry, comparison and KiCad exchange.

**Deliverable:** Rounded and L-shaped presets, draggable corners, v7 persistence and three editable examples.

**Acceptance:** Reject crossing edges, preserve drill margins, check narrow notches and mesh area, then verify native Edge.Cuts, DRC, reimport and Windows installation.

**Depends on:** P8-C52

**Evidence:** Accepted 8da3026 in run 49268136269. Passed 1027 core, 63 withdrawn GUI and 41 downloaded-wheel checks. All 360 example routes cleared the boundary. Four separate via-profile trials remained unrouted. Three outlines passed native KiCad checks before and after saving. Fresh installation and upgrade passed.

#### P8-C54 · Codex · Route and edit RC copper interactively with live clearance warnings

Status: done · Estimate: 5 active hours

**Action:** Draw from pad to pad, reshape copper with the mouse and reject conflicts during editing.

**Deliverable:** Route controls, front and rear edits, one via, v8 draft persistence, undo and two routed examples.

**Acceptance:** Verify live distance thresholds, invalid drag rollback, connectivity rejection, 3D display, KiCad track and via geometry before and after saving, installation and upgrade.

**Depends on:** P8-C53

**Evidence:** Accepted 21eba3c in run 49270664531. Passed 1056 core, 66 withdrawn GUI and 44 downloaded-wheel checks. All 120 clearance threshold cases behaved as expected. Both default examples passed KiCad DRC and parity. Rechecking the fixed copper against 240 profiles produced 159 rejections. Fresh install and upgrade passed.

#### P8-C55 · Codex · Guide manual RC tracks around obstacles at 45 degrees and support multiple vias

Status: done · Estimate: 5 active hours

**Action:** Suggest clear paths as the pointer moves and switch between copper layers at explicit waypoints.

**Deliverable:** Smart 45 degree drawing, click-level undo, up to eight manual vias, v8 compatibility, v9 files and two editable layouts.

**Acceptance:** Check obstacle detours, blocked clicks, layer changes, draft replay, native KiCad geometry before and after saving, DRC, parity and Windows installation.

**Depends on:** P8-C54

**Evidence:** Accepted c393ea7 in run 49633266613. Passed 1056 existing core, 26 additional routing, 68 withdrawn GUI and 46 downloaded-wheel checks. Both sample ZIPs matched native evidence. Four KiCad reports showed only footprint library warnings. Windows fresh install and upgrade passed.

#### P8-C56 · Codex · Push adjacent copper aside during manual RC routing

Status: done · Estimate: 4 active hours

**Action:** Preview local same-layer detours while drawing, keeping endpoints and vias anchored.

**Deliverable:** Optional Shove mode, waypoint rollback, atomic undo and an editable VIN and VOUT sample.

**Acceptance:** Check clearance and anchored obstacles, cancellation, undo and redo, KiCad geometry and parity, Windows installation and upgrade.

**Depends on:** P8-C55

**Evidence:** Accepted edd8b08 in run 50060414335. Passed 1095 core, 69 withdrawn GUI and 47 downloaded-wheel tests. The routed example matched native evidence and passed KiCad before and after saving with only library warnings. Fresh install and upgrade passed.

#### P8-C57 · Codex · Propagate copper movement, protect nets and optimize route length

Status: done · Estimate: 5 active hours

**Action:** Compare local and chained shoves, persist per-net locks and shorten unlocked routes on demand.

**Deliverable:** Six-span bounded search, v10 lock persistence, Optimize control and editable chain example.

**Acceptance:** Preserve locks, vias and connectivity under rule changes, compare native exports before and after optimization and verify Windows installation.

**Depends on:** P8-C56

**Evidence:** Accepted f2a5df3 in run 50062130527. Passed 1108 core tests plus six rule sweeps, 70 withdrawn GUI and 48 downloaded-wheel tests. Sample length fell from 62.980 to 57.562 mm with VOUT fixed. Both KiCad ZIPs matched. Fresh install and upgrade passed.

#### P8-C58 · Codex · Pour and preview a connected rear ground plane

Status: done · Estimate: 5 active hours

**Action:** Compute connected B.Cu copper, respect the outline and obstacles and export an editable GND zone.

**Deliverable:** Optional GND plane, 2D and 3D views, v11 persistence and a two-via example.

**Acceptance:** Verify clearances, area and island removal, native KiCad refill and resave, parity and Windows installation.

**Depends on:** P8-C57

**Evidence:** Accepted 2699220 in run 50487627153. Both projects matched native ZIPs and retained a single connected zone through refill. Four reports had only library warnings. Passed 170 focused unit and 49 downloaded-wheel checks. Windows fresh install and upgrade passed.

#### P8-C59 · Codex · Export Gerber layers, Excellon drills and the RC BOM

Status: done · Estimate: 5 active hours

**Action:** Write fabrication files from a validated routed board through the desktop and CLI.

**Deliverable:** Deterministic ZIP with copper, masks, paste, silk, outline, separate plated and mechanical drills and BOM.csv.

**Acceptance:** Compare against native KiCad boards, independently read Gerber and Excellon geometry, test rejected exports and verify packaged execution.

**Depends on:** P8-C58

**Evidence:** Accepted bdec500 in run 50503209960. Three ZIPs matched CI. Passed four Gerbonara readbacks, 1142 core, 72 withdrawn GUI and 50 downloaded-wheel tests. Windows fresh install and upgrade passed.

#### P8-C60 · Codex · Preview Gerber layers, export assembly positions and check RC manufacturability

Status: done · Estimate: 5 active hours

**Action:** Read generated artwork, compute pad centroids and run a local DFM profile before fabrication export.

**Deliverable:** Layer viewer with zoom and pan, PickPlace.csv, live DFM checks and DFM.csv.

**Acceptance:** Compare artwork with Gerbonara, placement with KiCad, test failed exports and verify packaged operation.

**Depends on:** P8-C59

**Evidence:** Accepted 57d5713 in run 50531726852. Matched 488 objects in 28 layers and four native archives. Passed 1159 core, 73 withdrawn GUI and 51 downloaded-wheel checks. DFM agreed with export in 480 cases. Fresh install and upgrade passed.

#### P8-C61 · Codex · Build a standalone Windows x64 desktop preview

Status: done · Estimate: 4 active hours

**Action:** Bundle the desktop, board editor and ngspice console for a local per-user installation.

**Deliverable:** Unsigned local Setup EXE, SHA-256, build script and silent checker.

**Acceptance:** Verify a fresh installation, withdrawn desktop and board, bundled RC sweep, same-version reinstall and uninstall preserving a user file.

**Depends on:** P8-C60

**Evidence:** Local preview 9875b82169b2 passed the isolated installer check. Both sweeps measured 1591.487746 Hz. 18 targeted tests passed. See docs/WINDOWS_STANDALONE.md and planning/HANDOFF.md.

#### P8-C62 · Codex · Build and verify the standalone Windows preview in GitHub Actions

Status: done · Estimate: 4 active hours

**Action:** Exercise frozen optimizers and reference manufacturing exports on fresh install and reinstall.

**Deliverable:** Read-only Windows CI workflow, source hash, checked Setup checksum and test receipt.

**Acceptance:** Verify four methods against RC physics, compare all fabrication files with source, preserve user data and download successful CI evidence.

**Depends on:** P8-C61

**Evidence:** Run 50676199210 passed at 3b5753b. The local and CI receipts agreed on the source digest, measurements and 11 fabrication files. 101 targeted local tests passed. Random and SciPy missed the four-call target.

#### P8-C63 · Codex · Brand the Windows preview and verify upgrades between standalone releases

Status: done · Estimate: 4 active hours

**Action:** Build Windows version resources and artwork, verify the upgraded runtime and preserve a routed user board.

**Deliverable:** 0.5.1 preview Setup, shared icon and automated upgrade from 0.5.0 preview 2.

**Acceptance:** Check installer and application resources, compare fresh and upgraded measurements and fabrication files, and verify removal preserves the board.

**Depends on:** P8-C62

**Evidence:** At d009d28, standalone run 50810892288 and KiCad/wheel run 50810892224 passed. All reported results matched locally except the per-build Setup hash. 55 targeted and 73 withdrawn tests passed. Public distribution and interactive review remain open.

#### P8-C64 · Codex · Draw passive networks and export editable KiCad boards

Status: done · Estimate: 6 active hours

**Action:** Place and edit resistors, capacitors and a three-pin header, connect pins, check nets and preview a two-layer board.

**Deliverable:** Schematic editor, versioned drawings, unrouted KiCad PCB export and two-stage example.

**Acceptance:** Exercise editing and rejection cases, reproduce the example, verify changed pad nets and placement in native KiCad, and test Windows packaging.

**Depends on:** P8-C63

**Evidence:** At 8cfceaa, 83 unit and 55 withdrawn checks passed. Run 50813488274 passed native KiCad save and reopen. Standalone run 50813488369 passed. See docs/SCHEMATIC.md for scope.

#### P8-C65 · Codex · Simulate custom passive schematics with ngspice

Status: done · Estimate: 6 active hours

**Action:** Translate validated pin networks to a bounded AC template and measure gain and phase in the desktop.

**Deliverable:** Simulate AC, verified Bode plots, schematic snapshots, raw evidence and CSV exports.

**Acceptance:** Check the two-stage example against its loaded transfer function, test edited networks and stale jobs, and verify the installed simulator.

**Depends on:** P8-C64

**Evidence:** At 824679d, 168 targeted tests passed. The measured 595.619866 Hz crossing agreed with 595.620113 Hz analytically. Windows run 50815583813 verified 1201 samples in Setup. KiCad and wheel run 50815583999 passed.

#### P8-C66 · Codex · Edit custom PCB placements and inspect the linked 3D assembly

Status: done · Estimate: 6 active hours

**Action:** Preserve independent PCB anchors and rotations, reject footprint conflicts and use the same geometry for both views and export.

**Deliverable:** Interactive placement and 3D tabs, persisted drawing and edited KiCad sample in the 0.5.3 preview.

**Acceptance:** Test drag, rotation, overlap, undo and reopen, verify native pad coordinates and render the five-part assembly from the installed build.

**Depends on:** P8-C65

**Evidence:** At 225bd5e, 156 unit/integration and 58 withdrawn checks passed. Verified 704 pad transforms. Native KiCad and wheel run 51074741008 and standalone run 51074740950 passed. Custom boards remain unrouted.

#### P8-C67 · Codex · Autoroute custom passive boards on two copper layers

Status: done · Estimate: 6 active hours

**Action:** Route resolved pad nets with obstacle avoidance and plated vias, validate continuity and clearance, display both layers in 3D and export editable copper.

**Deliverable:** Desktop Autoroute and Clear copper controls, routed KiCad ladder and 0.5.4 Windows preview.

**Acceptance:** Reject collisions and opens, verify the two-stage ladder before and after native KiCad save and check packaged 3D copper and upgrade.

**Depends on:** P8-C66

**Evidence:** At 9dad2cd, 235 unit/integration and 59 withdrawn checks passed. KiCad job 51333565430 checked three routed placements twice with no DRC errors or open connections. Local 0.5.3 upgrade preserved layout. See planning/HANDOFF.md.

#### P8-C68 · Codex · Optimize passive PCB copper length and via count with 45-degree routing

Status: done · Estimate: 6 active hours

**Action:** Compare bounded eight-direction searches and safe corner shortcuts against orthogonal routes at the same placement and clearance.

**Deliverable:** Desktop comparison, editable compact KiCad example and 0.5.5 Windows preview.

**Acceptance:** Reduce length and vias on all three ladder fixtures. Verify geometry and DRC in KiCad before and after save, preserve connectivity and check the installed build.

**Depends on:** P8-C67

**Evidence:** At 86ab2f0, 412 unit/integration and 60 withdrawn checks passed. KiCad job 51336277737 verified three boards twice. The compact board used 82.18 mm and zero vias. Local 0.5.4 upgrade preserved layout. See planning/HANDOFF.md.

#### P8-C69 · Codex · Add connected ground copper and current presets to passive boards

Status: done · Estimate: 6 active hours

**Action:** Apply mixed trace widths during routing, fill B.Cu from the plated ground pin, and stitch existing front ground tracks at clear sites.

**Deliverable:** Optional desktop controls, 2D and 3D copper, editable KiCad zone, compact example and 0.5.6 Windows preview.

**Acceptance:** Verify mixed widths and connectivity, reject unsafe geometry, compare native KiCad zones and vias before and after refill, and check installed upgrade.

**Depends on:** P8-C68

**Evidence:** At cd6a4d9, 439 unit/integration and 62 withdrawn tests passed. KiCad run 51952275257 verified two stitched placements before and after refill. All 64 local rotations had two ground stitches. The 0.5.5 upgrade preserved the saved layout. See planning/HANDOFF.md.

#### P8-C70 · Codex · Preview and export fabrication data for custom passive boards

Status: done · Estimate: 6 active hours

**Action:** Generate Gerber layers, plated drills, BOM and placement rows from the actual routed drawing. Show local DFM checks and block stale or failed exports.

**Deliverable:** Gerber / DFM tab and reproducible fabrication ZIP in the 0.5.7 Windows preview.

**Acceptance:** Match native KiCad geometry, drills and parts for compact and edited ladders. Verify viewer and ZIP consistency, rejected checks, and installed output after upgrade.

**Depends on:** P8-C69

**Evidence:** At 2785bd0, 442 unit/integration and 63 withdrawn tests passed. KiCad run 51953458734 matched both fabrication ZIPs. All 64 rotation exports reopened. Local 0.5.6 upgrade preserved layout. See planning/HANDOFF.md.

#### P8-C71 · Codex · Add diode, inductor, NPN and op amp simulation models

Status: done · Estimate: 6 active hours

**Action:** Add labeled terminals and editable examples, preserve bounded DC bias and compare small-signal sweeps to independent modified nodal analysis.

**Deliverable:** Four typed simulation models in the 0.5.8 desktop with AC plots and verified sample files.

**Acceptance:** Verify every example against ngspice and closed-form references, including mixed networks, DC bias changes, rejected model text, footprint guards and installed runtime checks.

**Depends on:** P8-C70

**Evidence:** 0debfd4 passed 470 unit/integration and 69 withdrawn checks. Each model passed 1201 complex samples with ngspice 47. All 22 bias sweeps passed. Local 0.5.7 upgrade preserved the layout. See planning/HANDOFF.md.

#### P8-C72 · Codex · Capture transient waveforms and measure rectification and switching

Status: done · Estimate: 6 active hours

**Action:** Reuse bounded schematic templates with sine and pulse inputs and add a two-channel scope with cursor measurements and interval zoom.

**Deliverable:** Editable half-wave and NPN switch examples with ngspice traces, CSV recordings and the 0.5.9 Windows preview.

**Acceptance:** Verify diode conduction and blocking, all switch cycles, time grid, RC startup, invalid captures, scope controls and installed traces after upgrade.

**Depends on:** P8-C71

**Evidence:** 2fa6c49 with checker 382a73b passed 481 unit/integration and 72 withdrawn tests. ngspice 47 measured a 4.307 V rectified peak and 0.0704 to 5 V switching. Fresh install, reinstall and upgrade from 0.5.8 passed. See planning/HANDOFF.md.

#### P8-C73 · Codex · Configure transient inputs and measure RMS and Vpp

Status: done · Estimate: 5 active hours

**Action:** Control sine and pulse frequency, peak amplitude, offset and pulse duty. Measure complete captures on nonuniform time grids and show both channels in the scope.

**Deliverable:** Function generator, full-capture meters, automatic time units and saved settings and readings in the 0.5.10 desktop.

**Acceptance:** Validate inputs, verify frequency and duty at the edges of the range, compare both channels to analytic divider references and retest the installed application.

**Depends on:** P8-C72

**Evidence:** ae76af9 passed 506 unit/integration and 76 withdrawn checks. Both divider channels passed sine and finite-edge pulse references with ngspice 47. See planning/HANDOFF.md.

#### P8-C74 · Codex · Generate ramps and display scope spectra and THD

Status: done · Estimate: 5 active hours

**Action:** Generate symmetric triangle and rising sawtooth signals, resample adaptive ngspice recordings and analyze harmonics for VIN and VOUT.

**Deliverable:** FFT window with bin readout, THD through H40, spectrum CSV and saved measurements in the 0.5.11 desktop.

**Acceptance:** Check harmonic amplitudes against independent series at three frequencies, reject unreliable ratios, verify both plots and repeat on fresh install and upgrade.

**Depends on:** P8-C73

**Evidence:** a5c7320 passed 516 unit/integration and 78 withdrawn UI tests. Both divider channels matched H1–H40. The installed preview passed fresh, reinstall and upgrade from 0.5.10. See planning/HANDOFF.md.

#### P8-C75 · Codex · Control recording length, trigger and scope scales and measure phase

Status: done · Estimate: 5 active hours

**Action:** Select 4–16 cycles, compare adjacent periods, measure settled fundamental phase and align captured channels on rising or falling edges with time and voltage scales.

**Deliverable:** Scope controls, stable-cycle index and phase reporting in the 0.5.12 Windows preview.

**Acceptance:** Check all generator shapes against the loaded RC transfer, reject unresolved phase, verify trigger placement, zoom, graticule, reset and installed measurements.

**Depends on:** P8-C74

**Evidence:** 0e2eac5 passed 532 unit/integration and 81 withdrawn widget tests. Eight-cycle sine phase measured −72.19988° with a 200.56 µs delay. See planning/HANDOFF.md.

#### P8-C76 · Codex · Probe schematic voltages, branch currents and terminal power

Status: done · Estimate: 5 active hours

**Action:** Capture every pin in one typed transient run, move differential probes on a read-only drawing and resolve directed wire currents when unique.

**Deliverable:** Virtual multimeter with DC, RMS, AC RMS and extremes, signed mean watts per part and time series in the 0.5.13 Windows preview.

**Acceptance:** Verify power and polarity with all four generator shapes, test KCL and power balance across the component examples, reject ambiguous wire readings and check installation and upgrade.

**Depends on:** P8-C75

**Evidence:** 84f5a71 passed 564 unit/integration and 84 withdrawn widget checks. The four divider waveforms met 0.002% power tolerance. Seven built-in examples passed current and power balance with ngspice 47. See planning/HANDOFF.md.

#### P8-C77 · Codex · Measure DC resistance and flag power and temperature limits

Status: done · Estimate: 5 active hours

**Action:** Reduce the disconnected passive network between the voltage probes, project steady heating from modeled losses and let users edit per-part limits and ambient temperature.

**Deliverable:** DC ohmmeter, thermal estimates, warning table, JSON reports and overload example in the 0.5.14 desktop.

**Acceptance:** Compare passive readings to independent ngspice current sweeps, distinguish open and active paths, separate stored energy from heat, check warning thresholds and repeat the overload on fresh install and upgrade.

**Depends on:** P8-C76

**Evidence:** 5eee9ff passed 594 unit/integration and 86 withdrawn widget checks. Four DC sweep fixtures and 1,744 exact nodal references agreed. The installed overload test reported 312.49 mW and 112.50 °C at 50 °C ambient with example thermal settings. See planning/HANDOFF.md.

#### P8-C78 · Codex · Simulate thermal transients and map temperatures onto the 3D assembly

Status: done · Estimate: 5 active hours

**Action:** Apply captured mean losses for a timed heating interval and cool each part to ambient with its own time constant. Link the curves, cursor and package colors.

**Deliverable:** Heating and cooling controls, first limit crossings, 3D temperature map and CSV export in the 0.5.15 Windows preview.

**Acceptance:** Check the overload fixture against independent ODE integration. Verify timing, thermal limit transitions, actual package colors, CSV output, installation and upgrade.

**Depends on:** P8-C77

**Evidence:** b8ce6bb passed 601 unit/integration and 87 withdrawn widget tests. With 50 °C ambient and 20 s time constants both resistors reached 100 °C at 32.191 s, peaked at 109.387 °C and cooled to 52.957 °C. See planning/HANDOFF.md.

#### P8-C79 · Codex · Couple component temperatures through a uniform PCB heat-spreading model

Status: done · Estimate: 5 active hours

**Action:** Distribute heat through the captured placement, display separate board and part temperatures and check for delayed threshold crossings.

**Deliverable:** Optional 15 × 12 PCB field, material controls, hotspot trace and thermal archive in the 0.5.16 Windows preview.

**Acceptance:** Verify cell and component histories against independent integration, energy balance, decoupling, a placement comparison, UI and installed examples.

**Depends on:** P8-C78

**Evidence:** d738bb0 passed 623 unit/integration and 88 withdrawn widget tests. Peak board cell at 60 s was 62.602 °C for 28 mm spacing and 64.001 °C at 14 mm. The installed overload and upgrade checks passed locally. See planning/HANDOFF.md.

#### P8-C80 · Codex · Estimate heat spreading on both faces of a routed PCB

Status: done · Estimate: 5 active hours

**Action:** Capture the route with the meter and compare traces, plated holes, ground fill and via barrels on a common grid.

**Deliverable:** Front and back thermal views and a route-aware ZIP in the Windows 0.5.17 preview.

**Acceptance:** Check geometric coverage, compare the two-slab response against numerical integration, verify energy balance and reproduce the overload after installation and upgrade.

**Depends on:** P8-C79

**Evidence:** a38aa05 passed 625 unit/integration and 89 withdrawn widget tests. The routed overload reached front and rear cell maxima of 61.8565 and 54.9724 °C at switch-off. Local installation and upgrade from 0.5.16 passed. See planning/HANDOFF.md.

#### P8-C81 · Codex · Optimize routed passive placements for temperature, board hotspots, trace length and via count

Status: done · Estimate: 5 active hours

**Action:** Evaluate legal placements with fixed measured losses and routing settings. Preserve locked parts, angles and stitching. Preview the proposal before applying it to the editor.

**Deliverable:** Cancelable route and heat search, comparison, apply and undo in 0.5.18.

**Acceptance:** Rerun the overload with ngspice. Verify unchanged power, cooler sampled peaks, shorter copper and preserved stitching. Exercise the via objective on the two-stage RC board, the withdrawn interface and installed build.

**Depends on:** P8-C80

**Evidence:** 025b5b1 plus the two-stage regression passed 629 unit/integration tests and 90 withdrawn widget checks. Peak part 116.32 to 113.50 °C, PCB 61.86 to 57.55 °C, length 114.40 to 39.67 mm with one stitch. Both overload alerts remain. See planning/HANDOFF.md.

#### P8-C82 · Codex · Guide first use and separate drawing, measurements and board tools

Status: done · Estimate: 4 active hours

**Action:** Distinguish the filter designer, schematic and reference board. Provide searchable parts, optional Persian hints and three editable example shortcuts.

**Deliverable:** 0.5.19 desktop Home, Draw/Test/PCB tabs and a standalone Persian quickstart.

**Acceptance:** Verify example routing to the correct tools, state retention, bilingual part search, compact and large widget bounds, saved results, graph resets, installer and upgrade.

**Depends on:** P8-C81

**Evidence:** 508e369 and the withdrawn geometry checks passed 630 selected unit/integration and 112 withdrawn widget tests. Fresh install, reinstall and upgrade from 0.5.18 passed. No pixel or native visual QA. See planning/HANDOFF.md.

#### P8-C83 · Codex · Unify the custom schematic, layout, assembly and Gerber workspace

Status: done · Estimate: 4 active hours

**Action:** Keep one editor, switch views with keyboard shortcuts, collapse tool panels, scale the board to fit and preserve accepted routes.

**Deliverable:** 0.5.20 Windows preview with in-place PCB views and updated Persian guide.

**Acceptance:** Check scaled dragging, re-entry, camera and route retention, asynchronous edits, Gerber checks, compact and large geometry, simulator and upgrade.

**Depends on:** P8-C82

**Evidence:** aeae8a5 passed 630 selected unit/integration tests and 117 withdrawn widget checks. Local install and upgrade from 0.5.19 passed. The integrated overload walkthrough verified 7 layers and 11 local checks. See planning/HANDOFF.md.

#### P8-C84 · Codex · Add coordinated light and dark themes with labeled tool icons

Status: done · Estimate: 4 active hours

**Action:** Switch Home, the filter designer and custom circuit views together with F7. Keep chart data, selections and routes intact.

**Deliverable:** 0.5.21 Windows preview and offline Persian theme instructions.

**Acceptance:** Verify text contrast, compact layouts, icon reuse, pending edits, zoom, copper and layer visibility across switches. Check fresh installation and upgrade.

**Depends on:** P8-C83

**Evidence:** 518e5d1 passed 630 selected unit/integration tests and 119 withdrawn widget checks. Both chart themes rendered from a real ngspice run. Local installation and upgrade from 0.5.20 passed. See planning/HANDOFF.md.

#### P8-C85 · Codex · Redesign the schematic parts library and selection inspector

Status: done · Estimate: 4 active hours

**Action:** Filter typed symbols by group, aliases and bilingual names. Preview drops on the grid, show pin connections and validate common or custom values.

**Deliverable:** 0.5.22 Windows preview with a searchable visual picker, drag placement, property controls and Persian guide.

**Acceptance:** Check both palettes, compact and large drops, cancellations, occupied cells, undo, pending edits, presets and a ladder built from scratch with real ngspice. Verify install and upgrade.

**Depends on:** P8-C84

**Evidence:** f5d1975 passed 630 selected unit/integration tests and 124 withdrawn widget checks. The new library produced the reference ladder and verified a 595.62 Hz cutoff. Local install and upgrade from 0.5.21 passed. See planning/HANDOFF.md.

#### P8-C86 · Codex · Add interactive schematic navigation, wiring and group editing

Status: done · Estimate: 4 active hours

**Action:** Zoom and pan the drawing, drag between pins, rotate symbols independently from PCB poses and edit or copy multiple parts as one operation.

**Deliverable:** 0.5.23 Windows preview with Edit menu, keyboard controls, Persian guide and a two-stage example with vertical capacitors.

**Acceptance:** Verify all symbol rotations, netlist and PCB invariance, drag wiring, transformed coordinates, atomic copies, undo, simulation, installation and upgrade.

**Depends on:** P8-C85

**Evidence:** 8649103 passed 632 selected unit/integration tests and 128 withdrawn widget checks. The rotated ladder measured 595.6198656523627 Hz. Local installation and upgrade from 0.5.22 passed. See planning/HANDOFF.md.

#### P8-C87 · Codex · Expand schematic space and preview electrical conflicts while wiring

Status: done · Estimate: 4 active hours

**Action:** Separate the 10 by 8 drawing from the fixed PCB, extend probe access and check magnetic pin connections before committing wires.

**Deliverable:** 0.5.24 Windows preview, Persian guide, expanded two-stage ladder and 32-part simulation example.

**Acceptance:** Check slot assignment, enlarged drawings, invalid and incomplete networks, click and drag, AC agreement with both analytic responses, meter access, KiCad export and installation.

**Depends on:** P8-C86

**Evidence:** 473fd31 passed 635 selected unit/integration and 129 withdrawn widget tests. Two real ngspice sweeps returned 595.6198656523627 and 1697.6499005837932 Hz. Installation and upgrade from 0.5.23 passed. See planning/HANDOFF.md.

#### P8-C88 · Codex · Arrange schematic wires and edit named network paths

Status: done · Estimate: 4 active hours

**Action:** Group orthogonal branches by network, mark junctions, support dragging to row boundaries and persist display labels and manual paths.

**Deliverable:** 0.5.25 Windows preview, named 32-part example and bilingual usage guide.

**Acceptance:** Check path endpoints and overlaps, junctions versus crossings, drag and undo, label validation, saved drawings, AC equality, installation and upgrade.

**Depends on:** P8-C87

**Evidence:** 336a3c0 passed 766 selected checks. Two added geometry regressions passed on the 32-part examples. Both 1201-point ngspice transfers were identical. Local install and upgrade from 0.5.24 passed. See planning/HANDOFF.md.

#### P8-C89 · Codex · Manage schematic projects and recover versioned drawings

Status: done · Estimate: 4 active hours

**Action:** Store applied changes transactionally, browse recent projects and preview revisions. Fork older edits and retain manual checkpoints.

**Deliverable:** 0.5.26 Windows preview with project history, recovery and updated offline Persian guide.

**Acceptance:** Test exit without cleanup, stale windows, invalid revisions, rollback, retention, preview geometry, named circuits, installation and upgrade.

**Depends on:** P8-C88

**Evidence:** 569bbf5 passed 641 selected unit/integration and 135 withdrawn widget checks. Recovered a 32-part drawing after abrupt process exit and matched its complete AC response. Local install and upgrade from 0.5.25 passed. See planning/HANDOFF.md.

#### P8-C90 · Codex · Transfer a complete schematic project in a single .cforge file

Status: done · Estimate: 5 active hours

**Action:** Persist circuit and PCB data, validated copper, all waveform presets and compatible AC, transient and meter samples. Reopen the laptop export in an independent Windows runner.

**Deliverable:** CFORGE/1 reader and writer, desktop commands, routed sample, transfer guide and Windows 0.5.27 preview.

**Acceptance:** Validate sample transfer before ngspice installation on Windows CI, reject damaged data, verify copper, exercise result views and test the installer and upgrade.

**Depends on:** P8-C89

**Evidence:** d845f1d passed 644 selected unit/integration and 136 withdrawn UI tests. GitHub Windows opened and re-saved the laptop sample with all three results. See planning/HANDOFF.md.

#### P8-C91 · Codex · Carry drawing history and thermal settings between computers

Status: done · Estimate: 3 active hours

**Action:** Transfer retained revisions, ambient, limits, thermal timing and board parameters with the current snapshot.

**Deliverable:** Extended CFORGE/1 source build and portable-history.cforge.

**Acceptance:** Restore into independent projects and re-export matching data on a separate Windows runner without ngspice.

**Depends on:** P8-C90

**Evidence:** 259b0cd passed 646 selected unit/integration and 114 withdrawn UI checks. Windows run 52185825852 passed the portable transfer step.

#### P8-C92 · Codex · Verify installed Windows transfers with history and heat settings

Status: done · Estimate: 3 active hours

**Action:** Re-export the saved project from the frozen application and verify both sample generations inside the Windows transfer ZIP.

**Deliverable:** Local 0.5.28 Windows preview, guide and automated ZIP and installer checks.

**Acceptance:** Check fresh install, reinstall, upgrade, uninstall and preservation of user data. Verify source content, ZIP and hashes locally and on Windows CI.

**Depends on:** P8-C91

**Evidence:** 2b0a86a passed 648 selected unit/integration tests and 136 withdrawn UI checks. Upgrade from 0.5.27 locally and 0.5.0 on Windows CI. See planning/HANDOFF.md.

#### P8-C93 · Codex · Compare two drawings visually and restore selected changes

Status: done · Estimate: 5 active hours

**Action:** Highlight changed parts and wires, select individual fields or connections, preview and save a separate project containing the original drawing and a restored checkpoint.

**Deliverable:** Version comparison window, selective restore engine, two-revision RC demo and Windows 0.5.29 preview.

**Acceptance:** Reject invalid combinations, preserve unselected edits and both inputs, verify saved copies, an ngspice sweep and packaged restoration.

**Depends on:** P8-C92

**Evidence:** 05dc6a6 passed the comparison and Windows checks. 657 selected unit/integration tests and 139 withdrawn UI checks. The RC demo covers 4096 selection combinations. See planning/HANDOFF.md.

#### P8-C94 · Codex · Compare PCB versions and restore selected placements, tracks and vias

Status: done · Estimate: 6 active hours

**Action:** Retain routed PCB snapshots, highlight differences by layer, validate selected geometry and preserve the exact copper in independent copies and exports.

**Deliverable:** Compare PCB, four-state sample, native KiCad geometry checks and Windows 0.5.30 preview.

**Acceptance:** Verify placement, connectivity, overlap rejection, plane and via checks before and after native refill, transfer and installation.

**Depends on:** P8-C93

**Evidence:** 3fe8523 passed 665 selected unit/integration and 141 withdrawn UI tests. All 1024 stitch selections checked. Native KiCad restored board passed before and after refill. See planning/HANDOFF.md.

#### P8-C95 · Codex · Suggest related PCB changes before saving a selective restore

Status: done · Estimate: 3 active hours

**Action:** Find a valid combination of saved placements, routing options and copper for an incomplete selection. Mark additions, support cancellation and undo, and show track length.

**Deliverable:** Find related in Compare PCB, a reproducible subset checker and Windows 0.5.31 preview.

**Acceptance:** Verify all 1024 ground stitch selections in both directions combined, cancellation, undo, source preservation, Windows upgrade and both single-stitch copies in KiCad before and after refill.

**Depends on:** P8-C94

**Evidence:** f202fe1 passed 669 selected unit/integration and 143 withdrawn UI tests. Both suggested boards passed native KiCad checks. All 998 invalid sample selections received a smallest valid completion. See planning/HANDOFF.md.

#### P8-C96 · Codex · Inspect PCB history and preview impact by network

Status: done · Estimate: 2 active hours

**Action:** Isolate changed networks on the comparison canvases, navigate rows and show track length and via count differences for versions and validated previews.

**Deliverable:** Network inspection controls, sample instructions and Windows 0.5.32 preview.

**Acceptance:** Check layer filtering, row navigation, signed measures, preview scope and saving all selected changes with a network filter active. Verify Windows upgrade.

**Depends on:** P8-C95

**Evidence:** 75ff4ec passed 669 selected unit/integration and 144 withdrawn UI tests. All 16 sample pairs checked across 36 network views and 272 rows. See planning/HANDOFF.md.

#### P8-C97 · Codex · Undo and redo schematic, placement, copper and via changes in order

Status: done · Estimate: 4 active hours

**Action:** Share a bounded edit timeline across schematic and board views. Restore exact copper with placement and routing settings. Support committed and in-progress manual routes on the reference board.

**Deliverable:** Editor buttons and shortcuts, draft bend and via stepping, exact snapshot restore and Windows 0.5.33 preview.

**Acceptance:** Test branching, history limits, stale workers, thermal placement, mixed copper, via strokes, autosave, 3D, Gerber, KiCad and Windows upgrade.

**Depends on:** P8-C96

**Evidence:** b039f7d runtime passed 672 selected unit/integration and 149 withdrawn UI tests. Restored KiCad bytes and seven Gerber films matched. See planning/HANDOFF.md.

#### P8-C98 · Codex · Navigate a visual operation history in one click

Status: done · Estimate: 3 active hours

**Action:** Show named edits, the current state and available redo steps in a floating panel. Restore a selected snapshot directly without replaying intermediate autosaves.

**Deliverable:** History panel for custom schematics and boards and the reference editor, keyboard navigation and Windows 0.5.34 preview.

**Acceptance:** Check branching, trimmed history, exact restore, pending edits, manual strokes, 32-part wiring, compact toolbar and Windows upgrade.

**Depends on:** P8-C97

**Evidence:** 2562163 passed 673 selected unit/integration tests and 153 GUI file checks. Native app-only tests exercised row clicks, both themes and minimum window sizes. See planning/HANDOFF.md.

#### P8-C99 · Codex · Resume Undo and Redo from a portable project

Status: done · Estimate: 3 active hours

**Action:** Save every retained custom schematic and PCB state on both sides of the active History row. Validate the complete timeline before opening it in a new editor.

**Deliverable:** Optional CFORGE/1 edit history, restored cursor and stacks, backward reading and Windows 0.5.35 preview.

**Acceptance:** Check close and reopen, fresh process transfer, all 100 edits, exact PCB and via restore, branching, damaged files, legacy files and Windows upgrade.

**Depends on:** P8-C98

**Evidence:** 118a1ff passed 689 selected unit/integration and 155 GUI checks. Two processes with separate project stores restored three undo and three redo steps. All 10,201 cursor pairs on a full routed timeline passed. See planning/HANDOFF.md.

#### P8-C100 · Codex · Recover Undo and Redo with each autosaved revision

Status: done · Estimate: 3 active hours

**Action:** Commit the drawing, board, cursor and bounded edit history together. Resume the selected revision without replaying edits, and preserve readable boards if their timelines are damaged.

**Deliverable:** Backward-compatible SQLite migration, crash recovery through Projects & recovery, automated exit tests and Windows 0.5.36 preview.

**Acceptance:** Interrupt an editor after commit and inside an uncommitted write. Verify integrity, both history stacks, exact PCB geometry, pruning, branching, legacy data and Windows upgrade.

**Depends on:** P8-C99

**Evidence:** c82d8c3 passed 699 selected unit/integration and 158 GUI checks. Abrupt exits before and after commit preserved the last complete draft. Two more interruptions recovered all 100 operations in a 32-part project. See planning/HANDOFF.md.

#### P8-C101 · Codex · Recover measurements, waveform presets and heat settings with drafts

Status: done · Estimate: 3 active hours

**Action:** Save instrument settings and the latest completed measurements in the same local transaction as the drawing. Share identical recordings and hide incompatible results.

**Deliverable:** SQLite instrument recovery, independent checks per capture, waveform and heat autosave, crash tests and Windows 0.5.37 preview.

**Acceptance:** Measure AC, Transient and Meter with ngspice. Reopen the database alone after abrupt exit. Compare samples and settings, exercise Undo, interrupted writes, pruning, corruption, portable export and Windows upgrade.

**Depends on:** P8-C100

**Evidence:** 9a1cb3a passed 707 selected unit/integration and 163 GUI checks. Three measurements matched after abrupt exit with no simulator on recovery. 153 links shared three unique recordings. See planning/HANDOFF.md.

#### P8-C102 · Codex · Schedule local library backups and restore after database damage

Status: done · Estimate: 3 active hours

**Action:** Rotate verified SQLite snapshots while the desktop is open. Offer manual backup and confirmed recovery with preservation of the original.

**Deliverable:** Library backups panel, scheduler, recovery checks and 0.5.38 Windows preview.

**Acceptance:** Test interval, retention, concurrent writes, invalid snapshots and failed replacement. Restore a damaged library including history, copper and measurements.

**Depends on:** P8-C101

**Evidence:** d4a143b passed 110 focused checks with --capture=sys. A real timer created a snapshot after 3.03 s. All 12 sample projects matched after recovery. Fresh Windows install and upgrade from 0.5.37 passed. See planning/HANDOFF.md.

#### P8-C103 · Codex · Configure the library backup destination, interval and retention

Status: done · Estimate: 2 active hours

**Action:** Persist settings separately from SQLite. Keep previous destinations intact and isolate libraries within a chosen parent folder.

**Deliverable:** Backup preferences, validation, offline handling and cross-drive recovery checks.

**Acceptance:** Test changes after restart, unavailable paths, retention and recovery of database contents from a different drive.

**Depends on:** P8-C102

**Evidence:** 24c0d7e passed 20 focused checks. A real C to D backup rotated after 60.02 seconds. Restoring from D recovered the latest edit. A second fixture preserved history, copper and three measurement hashes. See planning/HANDOFF.md.

#### P8-C104 · Codex · Show live backup status, storage usage and scheduled checks

Status: done · Estimate: 2 active hours

**Action:** Refresh the open panel, track selection by file, report storage outages and notice a missing saved snapshot.

**Deliverable:** Backup overview, automatic refresh, offline state and scheduler tests.

**Acceptance:** Check timing and byte counts, remove the last snapshot and simulate destination loss and recovery while editing settings.

**Depends on:** P8-C103

**Evidence:** d6a5815 passed 24 focused checks. A withdrawn panel using a temporary D folder updated at 3.05, 6.08 and 9.12 seconds for capture, loss and recovery. See planning/HANDOFF.md.

#### P8-C105 · Codex · Compare selectable Silicon, Schottky and Red LED models

Status: done · Estimate: 3 active hours

**Action:** Allow only built-in diode models, preserve polarity and use the chosen junction in the AC reference, ngspice, scope and meter.

**Deliverable:** Search aliases, model selector, distinct symbols and validated half-wave examples.

**Acceptance:** Verify AC and rectification against independent load lines, check pin currents, reject injected model text and reopen portable measurements.

**Depends on:** P8-C104

**Evidence:** 201a9ab passed 21 focused tests. Half-wave output peaks at 1 kHz were 4.694 V Schottky, 4.307 V Silicon and 3.154 V Red LED. All three portable files reopened with matching samples. See planning/HANDOFF.md.

#### P8-C106 · Codex · Add Zeners, colored LEDs, PNP and MOSFETs with measured LED playback

Status: done · Estimate: 5 active hours

**Action:** Add fixed semiconductor models, probe each LED anode during the transient sweep and synchronize schematic indicators to the scope.

**Deliverable:** Model selectors, five example circuits, replay controls, current CSV and offline replay.

**Acceptance:** Check both breakdown voltages, six LED traces, three switch examples, portable recovery and play, pause, seek and cleanup against real ngspice results.

**Depends on:** P8-C105

**Evidence:** 07f0097 measured 3.299999 and 5.099999 V at the Zener test peaks. Alternating red and blue anodes peaked at 3.154 and 2.103 mA. All 12 local example files reopened with matching measurements. See planning/HANDOFF.md.

#### P8-C107 · Codex · Place and route semiconductor packages and replay LED currents on the 3D board

Status: done · Estimate: 5 active hours

**Action:** Map diode, LED, transistor and supply terminals to through-hole pads, draw rotated packages and synchronize the assembly with captured anode currents.

**Deliverable:** Editable device boards, KiCad export, Gerber and drill data, 3D scope playback and offline replay.

**Acceptance:** Check all quarter turns, pad nets, clearances, native KiCad save and DRC, scope seek, offline replay and portable round trips.

**Depends on:** P8-C106

**Evidence:** cdf9bc6 passed native KiCad checks on six routed boards before and after save. Twelve routed projects preserved 24 results. All six LED colors switched from measured currents. See planning/HANDOFF.md.

#### P8-C108 · Codex · Carry the RL filter from simulation to a routed radial inductor board

Status: done · Estimate: 3 active hours

**Action:** Map L pins to a nonpolar through-hole package and render the winding, core and soldered leads.

**Deliverable:** Placed RL example, editable KiCad footprint and copper, 3D assembly and manufacturing exports.

**Acceptance:** Check four rotations, ngspice cutoff, placement and rerouting, legacy imports, portable AC recovery and native KiCad save and DRC.

**Depends on:** P8-C107

**Evidence:** 37a9176 and 0323e6e. The compact RL sample measured 15915.2605 Hz and routed in 75.270 mm with zero vias. KiCad checked the rotated RL fixture before and after save. See planning/HANDOFF.md.

#### P8-C109 · Codex · Simulate and route a powered op amp in DIP-8 and SOIC-8

Status: done · Estimate: 5 active hours

**Action:** Add explicit 5 V rails, a voltage follower example, package selection, rotated chip meshes and physical pad mapping.

**Deliverable:** A five-terminal schematic model with 8-pad footprints, rail-limited transient simulation and editable boards.

**Acceptance:** Verify linear gain, clipping, supply current, pad order, NC isolation, routing, DFM, native save and reload, and recovery of all measurements.

**Depends on:** P8-C108

**Evidence:** 36f1b9f passed 443 local tests. Both 5 V buffers reached 0.5 mA peak load current and retained copper and measurements offline. See planning/HANDOFF.md.

#### P8-C110 · Codex · Adjust an NE555 LED flasher during transient playback

Status: done · Estimate: 5 active hours

**Action:** Add a timer, wiper, switch and momentary button with debounced ngspice recapture.

**Deliverable:** Simulation-only library parts, a 5 V flasher and a live trace with LED current and frequency.

**Acceptance:** Check the pulse period against the astable equation, both reset controls, restart, meter conservation and project recovery.

**Depends on:** P8-C109

**Evidence:** 0371ff7 passed 456 local tests. The 11-position sweep measured 4.803 to 0.627 Hz with maximum relative error below 0.124%. See planning/HANDOFF.md.

#### P8-C111 · Codex · Route and operate the NE555 flasher on the 3D board

Status: done · Estimate: 5 active hours

**Action:** Map all timer and control pins to through-hole packages, render moving controls and drive the shared transient worker from 3D picks.

**Deliverable:** Routable DIP-8 timer, trimmer, SPST slide and momentary button with 3D LED playback.

**Acceptance:** Verify rotated pads, native KiCad save and DRC, wiper visibility, two blink rates, both resets, copper preservation and portable recovery.

**Depends on:** P8-C110

**Evidence:** 13acb83 and 130108c. 475 local tests passed. Native connectivity job 52835042414 checked 37 pads in two orientations. The 3D test measured 4.803 and 0.627 Hz. See planning/HANDOFF.md.

#### P8-C112 · Codex · Preview the wiper before release and measure LED pulses

Status: done · Estimate: 3 active hours

**Action:** Debounce transient previews on the existing worker, discard stale results and display measured on-time, duty and peak current.

**Deliverable:** Temporary captures during a 3D drag, Esc cancellation and one committed edit on release.

**Acceptance:** Check rapid changes, cancellation during a run, preview cleanup, release with an active worker, copper retention and a sweep of all 101 positions.

**Depends on:** P8-C111

**Evidence:** 448be37 and the delayed-worker regression. 500 local tests passed. Displayed duty differed from the ideal astable by less than 0.079 percentage points across the sweep. See planning/HANDOFF.md.

#### P8-C113 · Codex · Prototype wiring on a 3D solderless breadboard

Status: done · Estimate: 5 active hours

**Action:** Map schematic terminals to strips, stage jumper edits and simulate the rewired circuit with ngspice.

**Deliverable:** A 300-socket desktop view with mouse wiring, temporary LED playback and explicit schematic transfer.

**Acceptance:** Check strip isolation, socket picking, conflicts, undo, open LED detection, restored timing, reverse wiper timing and project persistence.

**Depends on:** P8-C112

**Evidence:** ad33751. 510 grouped checks and the additional reversed-trimmer integration test passed. At the same 40% setting ngspice measured 1.310 and 0.961 Hz. See planning/HANDOFF.md.

#### P8-C114 · Codex · Move and probe parts on the interactive breadboard

Status: done · Estimate: 5 active hours

**Action:** Drag adapters with connected wires, color jumpers and probe terminal strips and supply rails.

**Deliverable:** Two ideal rails, reversible placement and wire colors, differential voltage and terminal-current traces.

**Acceptance:** Check invalid drops, supply conflicts, undo, probe reuse and NE555 voltage and current against ngspice.

**Depends on:** P8-C113

**Evidence:** 9f1fa07. 518 checks passed. Three signals matched across 2362 samples each in the reopened lab. See planning/HANDOFF.md.

#### P8-C115 · Codex · Build and save independent breadboard projects

Status: done · Estimate: 5 active hours

**Action:** Place and edit adapters on an empty board and persist complete or partial drafts in .cforge.

**Deliverable:** A socket-based part editor and a portable draft with validated geometry, history, probes and measured samples.

**Acceptance:** Build the NE555 from scratch, reopen with undo and redo, compare fresh ngspice channels to the reference and reject invalid layouts.

**Depends on:** P8-C114

**Evidence:** ed609c7. 523 checks passed. The 15-part and 26-jumper lab matched all reference voltage and current samples. All 41 edits reversed and replayed. See planning/HANDOFF.md.

#### P8-C116 · Codex · Autosave and recover breadboard projects

Status: done · Estimate: 5 active hours

**Action:** Commit breadboard state with each local revision and resume the selected draft after interruption.

**Deliverable:** Local recovery with history, meter traces, partial wiring, a retry control and a direct project browser action.

**Acceptance:** Terminate disposable editors before and after commit, recover an unplugged LED and a measured flasher, and check retry, pruning and backup restoration.

**Depends on:** P8-C115

**Evidence:** 0c92fb6 and 1be99f7. 588 grouped checks and 9 additional checks passed. The recovered 65% NE555 board matched all 2245 LED current samples from a fresh ngspice run. See planning/HANDOFF.md.

#### P8-C117 · Codex · Operate mounted controls directly on the breadboard

Status: done · Estimate: 5 active hours

**Action:** Drag a potentiometer, toggle a switch and hold a button with ngspice feedback.

**Deliverable:** Live mode with temporary previews, retained probes and undoable dial and switch edits.

**Acceptance:** Check both views, preview cancellation, incomplete wiring, stale results, OFF current and recovery after a momentary press.

**Depends on:** P8-C116

**Evidence:** cc9769d. 600 checks passed. The recovered board changed from 0.901 to 1.310 Hz and retained all 2362 LED current samples after closing with B1 held. See planning/HANDOFF.md.

## Codex and Freebuff collaboration

**Policy:** planning/agent-workflow-verification-2026-11-22.json

**Guide:** docs/AGENT_COLLABORATION.md

**Mode:** Codex-driven interactive terminal; finite queue during an active session

**Limits:** Verification allowance: 1 turn, 600 seconds, zero provider spend, no retry; consumed and closed. Original 3-turn cycle remains separately closed/blocked.

**Acceptance:** Automatic handoff audit passed on a separately authorized one-turn verification; 338 unit tests, matching hashes and timely receipt. Advisory text alone is not engineering acceptance.

**Data consent:** Owner explicitly approved selected task text, documentation and necessary code excerpts to Freebuff cloud on 2026-11-21; secrets, personal files, environment files, Git history and raw experiments excluded

P5-C5 accepted after real one-turn verification. Codex drives bounded terminal handoffs during an active authorized session; existing cycles are closed, no daemon or automatic reset. P6/P7 local engineering gates subsequently passed; stop at the validated local research MVP and report evidence before optional expansion. No new model/provider cycle, remote push or deployment permission.

## Proposed architecture

### Domain and specification

Pydantic typed structures for design targets, sources, loads, component bounds, E-series values, candidate topologies and validation; unit conversions centralized.

### Synthesis and safe netlists

Start with a finite allowlist of RC low-pass/high-pass topology templates; generate SPICE from trusted templates, never execute arbitrary LLM instructions, include directives or filesystem paths.

### Simulation adapter

Call locally installed ngspice via subprocess using argument lists, per-run temporary directories, timeouts, return-code checks and sanitized output; extract AC magnitude/phase into structured results. Set deterministic numeric configurations.

### Optimization / robust design

Separate objective calculation from simulator adapter; implement seeded random search, grid search and SciPy differential evolution with explicit evaluation budgets. Count simulator calls and cache identical candidates.

### Evaluation and research

Version benchmark instances; record seeds, environment, package versions, simulation settings, failure codes, objective components, runtime and token spend. Use analytic RC response as an independent oracle for initial fixtures.

### Product API and UI

Add FastAPI, React/TypeScript and plots only after CLI + deterministic tests work. Backend remains local-first and does not require GPU/cloud. Docker is optional and must handle ngspice executable paths explicitly.

## Intelligence and fine-tuning decisions

### Physics over language

Nonnegotiable

An LLM may propose specifications or topologies but cannot certify electrical correctness. Only independent analytic checks and successful bounded ngspice simulations support verification.

### LLM proposal stage

After numeric baseline

Evaluate LLM-guided structure selection using typed JSON/tool schemas; malformed outputs, timeouts and unsupported topologies are rejected without simulator execution. Compare against equal-budget random/classical baselines.

### Component library

Small verified registry first

Distinguish symbol, footprint, and SPICE model. Start generic R/C, then verified L and manufacturer models; track compatible simulator syntax, license, pin mapping and model provenance.

### RAG / fine-tune

Defer

RAG may later retrieve licensed datasheets with source attribution. Fine-tuning is not required for MVP; only consider it after a benchmark demonstrates a repeated failure that simpler tools cannot fix.

## Distinctive techniques

### Analytic baseline

P1

For ideal unloaded first-order RC low-pass use fc=1/(2πRC), and measure the −3 dB magnitude relative to passband gain with documented sweep resolution.

### Fixed-budget comparisons

P3–P6

Compare classical optimizers using equal ngspice evaluation counts; repeat seeds, collect success rates and distributional statistics rather than cherry-picked examples.

### Tolerance robustness

P4

Use explicit independent or correlated R/C distribution assumptions; report failure probabilities and quantiles with a declared sample size; distinguish simulated variability from measured manufacturing variability.

### Research ablation

P6

With vs without LLM topology suggestions; with vs without robustness penalty; compare accuracy, SPICE calls, elapsed time and cost, noting confounders.

## Provider choices and constraints

### ngspice

Required simulator, locally installed

Use the executable through a Python adapter. Validate installation and supported command-line semantics on Windows and Linux before implementation claims. [ngspice official website and documentation](https://ngspice.sourceforge.io/)

### SciPy

Required numerical methods

Differential evolution and response processing; use deterministic seeds and bound physical parameters. [SciPy differential evolution documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html)

### KiCad

Deferred optional EDA export

Do not block core inverse design on symbols, PCB footprints or a complete component library. Use official export interface after a verified MVP. [KiCad documentation](https://docs.kicad.org/)

### LLM API

Optional measured experiment

Do not require a paid key for Phase 1; use provider-neutral interface and token/cost budgets when activated.

## Capacity and budget assumptions

- Research-first MVP with a usable local demo, two supported RC filter families, deterministic baseline optimizers, tolerance analysis, and published reproducible experiments. No 100-user or full PCB promise.
- Research MVP is local-first. API spending defaults to $0; set an explicit cap when an LLM phase starts. Hosting is optional. No cloud compute or GPU purchase required for early RC simulation.

## Validation gates

All targets below are proposed. Only tested artifacts count as evidence.

### Simulator correctness

ngspice AC sweep and parsed −3 dB cutoff agree with analytic RC reference under declared sweep resolution and tolerances.

### Safety and reproducibility

Reject malformed inputs and unsupported topologies; per-run timeout, sandboxed temporary files, seed and environment information recorded.

### Optimization evidence

A target fc can be reached within predefined error and SPICE-call budgets; report failures, not only wins.

### Robustness evidence

Monte Carlo estimates reproducible under fixed seeds with explicitly documented R/C tolerances and sample counts.

### Product usability

Another student can run the CLI/demo from README on a clean system, inspect plots and reproduce a documented benchmark.

### Research integrity

All claims backed by versioned fixtures, baseline comparisons, experimental settings and raw CSV/JSON results.

## Human / Codex working agreement

### Codex and Freebuff collaboration

Codex alone writes the repository, coordinates dependencies and verifies automatic acceptance. Freebuff reviews allowlisted packets via the installed interactive terminal. scripts/agent_workflow.py persists source hashes, consent, pre-dispatch reservations and advisory receipts in an explicit stable ledger directory. Follow planning/agent-workflow.json and docs/AGENT_COLLABORATION.md; continue bounded eligible jobs during an active Codex session without owner copy/paste. No permanent unattended or paid-provider path is configured.

### Two-person division

Partner A: AI/optimization/backend/evaluation. Partner B: circuit models, ngspice integration, physical fixtures and component compatibility. Both review tests, design constraints and research claims.

### One vertical slice at a time

Start with spec → RC netlist → ngspice AC → cutoff extraction → optimize → verify. Do not introduce frontend, PCB, agents or broad parts libraries before this end-to-end slice passes.

### Evidence-driven completion

Codex implements only authorized unblocked tasks. A task is complete only after running relevant tests, recording exact commands/results and identifying unverified behavior; no fictional benchmark numbers.

### Agent permissions

Implement local code and tests now; ask before paid API use, external deployments, purchasing services, introducing new secrets, modifying out-of-scope files or destructive actions.

## Where the plan should live

Maintain canonical context.json, phase-tasks.json, generated roadmap files and progress evidence in Git. Use task IDs in commits and GitHub Issues if desired. [GitHub Projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects)

Use task IDs as issue titles. Fields: phase, owner, status, dependency IDs, estimate, deliverable, acceptance and evidence link. The issues.csv is an exchange table; GitHub Projects does not provide a guaranteed native one-click CSV import.

The HTML stores progress only in the browser. Export JSON to share statuses and evidence. Export an HTML snapshot for a self-contained visual copy. Git commits or a shared issue tracker reconcile changes; this file is not a multi-user database.

## Agent handoff prompt

```text
Read AGENTS.md, planning/HANDOFF.md and docs/DESKTOP.md. P5-C7/v0.3.1 compact repair is complete on codex/local-desktop-ui: scrollable settings, pinned actions and wrapped text. Owner needs the screen free; do not use Sky/CUA/native input/capture/visible test windows without a new explicit request. Screen-independent gate phase5-desktop-background-v1 passed 525 core tests, four earlier layout checks, 113 Python hashes and 37 matching runtime files. Hidden source/installed widget state and raw physics audited: final packet 31 actual calls, 22 raw audited, nine JSON matched; earlier interrupted visible call separately counted, maintenance total 32. No pixel QA claimed; invalid input/duplicate submission/stale result/target miss retained. Evidence: external desktop-compact-2026-11-22/background-2026-11-23/final-acceptance. Old packets/failures/science/bundles remain historical. No push, provider cycle, deployment, PCB or broad dashboard. Report delivered maintenance and keep screen free. Source/Git stay on C; existing artifact junction unchanged.
```

## Sources

Reference links aid implementation; verify current versions and local environment before making claims. Goals are engineering assumptions, not validated results.

- [ngspice official website and documentation](https://ngspice.sourceforge.io/)
- [SciPy differential evolution documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html)
- [KiCad documentation](https://docs.kicad.org/)
- [pytest documentation](https://docs.pytest.org/)
- [GitHub Projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects)
