# quant decisions — the domain decision record for the quant derivation

**Role of this file:** the domain-side input record that accompanies the template source set at derivation time (a derivation consumes the source set + this file; conversation memory is never an input). Lean and current: the relevant decisions in logical order, **not a chronological log** — a decision that shaped the deliverables stays until superseded, obsolete ones come out; each agent keeps its own private work log. **Provenance vocabulary:** USER-SET (owner directive) · DERIVED [O] (agent default, owner-tunable) · STAGE-0 (confirmed or changed at intake). **Drift rule:** a changed directive updates this file and the §R register of `domains/quant/quant_coverage_matrix.md` in the same round. **Division of labor:** this file records what the domain asked and why; §R is canonical for values and anchors — entries cite §R rows and never re-enumerate values. Process-level decisions (source set, tooling, file layout) live in `prompt_template_decisions.md`.

## Owner directives (USER-SET)

Completeness cross-checked against the matrix additions log (every `[user directive: …]` authority maps to an entry below) and §R R1–R13.

| # | Directive (close paraphrase of the owner's words) | Affects | Carried in |
|---|---|---|---|
| DL1 | Downside risk matters only via sizable/prolonged drawdown. | risk objective, epistemic stance, D-floor framing | matrix additions log; §R R1; D-floors §R R3 |
| DL2 | Primary evaluation criterion: Monte Carlo simulations extensively evaluating ruin cases. | verdict composition, battery structure | §R R6 (primary criterion = E-group MC ruin suite) + §R R10 SL-VERD; prompt §5.3 |
| DL3 | Prefer simulation over backtesting. | stage-ladder emphasis, evidence standards | §R R1 (simulation-first); stage ladder §R R5 |
| DL4 | Metric precedence fixed: ruin > Calmar/MAR > Omega & Kappa Three > Sortino > Sharpe. | ratio reporting order, verdict composition | §R R1; prompt anchor "**Metric precedence is user-set and fixed:**" |
| DL5 | Lexicographic acceptance: no loss beyond registered limits in extreme cases + high return ⇒ acceptable regardless of other ratios — validity gates still block. | verdict rule | §R R1 / R8; prompt §0 lexicographic rule |
| DL6 | Consolidated large + small prompts delivered as one family pair. | deliverable set | `prompt_quant.md` + `prompt_quant_small.md` |
| DL7 | Return target enters at Stage-0 pre-registration. | intake, stage 0 | prompt §0 verbatim: "Limits, ruin definition, MC protocol, and the return target are user-owned choices pre-registered per project at Stage 0 — never invented by the agent."; §R R5 |
| DL8 | Risk limits are user-owned (the agent proposes, the owner sets). | profile intake, limits | same verbatim carrier as DL7; §R R4 (dials set at intake) |
| DL9 | Self-containment adjudication (2026-11-01): §5.4 method-name citations (author–year labels; substance fully inline; no external locators) are inert labels, not external references — kept as-is. | §5.4 hygiene | prompt_quant.md §5.4; template decisions TL12 sweep |

## Derived defaults (DERIVED [O] — owner-tunable, Stage-0 confirmable)

Authority classes (vocabulary codified in derivation doc §7): **template-inherited** (ships with the template; not a domain choice) · **slot-fill** (structurally mandatory; where the owner was silent, defaults derive from the domain's characteristic fatal failure — backtest overfitting and ruin blindness — and carry [O]) · **directive-implementation with domain-invented specifics** ([O]). Values canonical in §R; justification compressed to why-inferred → used-for.

| # | Decision | justification (why-inferred → used-for) | Canonical record | Status |
|---|---|---|---|---|
| DO1 | Knob defaults — 12 total: **8 template-inherited** (checkpoint 3 · saturation 2 · k-failures 3 · replan 1.5× · questions ≤4 · retries ≤2 · alternatives ≥2 · candidates ≥3 = template ≥2 tightened, permitted by strictness monotonicity) + **4 domain-invented** (DO1a–DO1c, DO2) | inherited constants restate the template for regeneration fidelity → runtime execution-economy knobs | §R R9 (full list + anchors) | inherited: TEMPLATE-APPROVED; invented: [O] below |
| DO1a | MC percentiles (95th/99th) | DL2 needs a quantified ruin profile; percentiles make "extensively" measurable → every MC run, report lead | §R R9; prompt §5.3 rules 6/8 | [O] domain-inferred; OWNER-APPROVED 2026-10-30 (AP10); Stage-0 tunable |
| DO1b | Stress overlays (vol 1.5×/2×, fattened tails, crisis-block oversampling, cost/liquidity endogeneity) | implements DL2 "extensively": ruin arises from stressed regimes → E-group suite composition | §R R9; prompt §5.3 rule 4 | [O] domain-inferred; OWNER-APPROVED 2026-10-30 (AP10); Stage-0 tunable |
| DO1c | Cost-kill floor (~half the gross) | cheap early kill: an edge realistic costs plausibly eat is dead before simulation → battery A-group | §R R9; battery A | [O] domain-inferred; OWNER-APPROVED 2026-10-30 (AP10); Stage-0 tunable |
| DO2 | Position sizing + variants (0.5×, 1.5×) as ruin stress | a positive edge overbetted still ruins via drawdown (DL1); omitting sizing would leave the primary criterion a systematic false-negative class → sizing variants enter every MC run → ruin profile → battery E → verdict | §R R9 "sizing variants"; prompt §5.3 suite rule 5 | [O] domain-inferred; OWNER-APPROVED 2026-10-30 (AP10); Stage-0 tunable |
| DO3 | Kill battery: 31 checks, groups A–G; composition E ranks, A–D+G gate regardless, F at execution dial | slot-fill (structural); composition implements DL2 primacy → validation stage + verdicts | §R R6 + §R R10 SL-BATT | carried |
| DO4 | Verdict vocabulary KILLED / BLOCKED / GRADUATED (+ PROMOTED/RETIRED) mapped onto done / done-with-pending / blocked | slot-fill; verdict grammar every report and gate uses | §R R8 + §R R10 SL-VERD | carried |
| DO5 | Stage ladder 0–6 (Pre-register → Scale & surveillance) | slot-fill; shaped by DL3 (simulation-first) and DL7/DL8 (Stage-0 ownership) → process spine | §R R5 | carried |
| DO6 | Role set (8) and separations | slot-fill; builder ≠ verifier separation is a template axiom → battery independence, report roles | §R R7 | carried |

## Approval packet — complete enumeration of derivations & inferences (presented to owner 2026-10-30)

Every derivation and inference carried in the quant deliverables, per §R row, with authority class and owner status (vocabulary + honesty rule: derivation doc §5 step 11 — nothing marked APPROVED retroactively).

| # | Item | Authority class | Carrier | Status |
|---|---|---|---|---|
| AP1 | Preference triple: criterion = extensive MC ruin simulation (sizable/prolonged drawdown the only downside that matters) · precedence ruin > Calmar/MAR > Omega & Kappa Three > Sortino > Sharpe · lexicographic acceptance, validity gates still block | directive-implementation (DL1–DL5) | §R R1/R2 | OWNER-STATED (conversation 2026-10) |
| AP2 | Consolidated full+compact delivery · return target at Stage-0 pre-registration · user-owned limits/ruin-definitions/MC protocols | directive (DL6–DL8) | §R R1/R4/R5; prompt §0 | OWNER-STATED (conversation 2026-10) |
| AP3 | Domain floors D1–D8 | slot-fill SL-D (shaped by DL1/DL2) | §R R3 | APPROVED (2026-10-30) |
| AP4 | Dials: frequency/horizon · asset class · directionality · capacity target · execution access (sim-only / sandbox / live-gated) | slot-fill SL-PROF | §R R4 | APPROVED (2026-10-30; values owner-set per Stage 0, DL8) |
| AP5 | Stage ladder 0–6: Pre-register → Cheap kill probes → In-sample development → Validation battery → Paper trading → Pilot → Scale & surveillance | slot-fill SL-PIPE | §R R5 | APPROVED (2026-10-30) |
| AP6 | Kill battery: 31 checks A–G; E (MC ruin) ranks as primary criterion; A–D+G gate regardless; F at execution dial | slot-fill SL-BATT + DL2 | §R R6 | APPROVED (2026-10-30) |
| AP7 | Roles (8): Research Lead · Data Steward · Strategist · Skeptic/Backtest Auditor · ML Specialist · Microstructure & Execution · Risk & Portfolio · Ops & Compliance Gatekeeper | slot-fill SL-ROLE | §R R7 | APPROVED (2026-10-30) |
| AP8 | Verdicts KILLED / BLOCKED / GRADUATED (+ PROMOTED/RETIRED transitions) | slot-fill SL-VERD | §R R8 | APPROVED (2026-10-30) |
| AP9 | Knobs — 8 template-inherited constants (checkpoint 3 · saturation 2 · k-failures 3 · replan 1.5× · questions ≤4 · retries ≤2 · alternatives ≥2 · candidates ≥3 = template ≥2 tightened) | template-inherited | §R R9 | TEMPLATE-APPROVED (with TV-1.4) |
| AP10 | Knobs — 4 domain-invented: MC percentiles 95th/99th · stress overlays (vol 1.5×/2×, fattened tails, crisis blocks, cost endogeneity) · cost-kill ~half the gross · sizing variants 0.5×/1.5× | domain-inferred [O] | §R R9; DO1a–DO1c, DO2 | APPROVED (2026-10-30; owner reply: "Approve all four as-is") |
| AP11 | Large slot fills (13): profile · severity map · artifacts (Data Ledger, Trial & Experiment Registry, Strategy Candidate File) · transfer map · stage pipeline · roles · bias taxonomy · statistical discipline (PBO/CSCV, DSR, Lo, White, Hansen, HLZ, Keating–Shadwick anchors) · battery · oracles + MC suite · report order · floor recall | slot-fill | §R R10 | APPROVED (2026-10-30) |
| AP12 | Compact strategy: 64 rules · persona = template sentence + domain judgment order · 11 blocks | structural (doc §7 spec) | §R R11 | APPROVED (2026-10-30; count fields synced 2026-11-01 with TV-1.5/1.6/1.8 additions and 2026-11-02 with TV-1.9 — strategy unchanged) |
| AP13 | Report order: ruin profile first → return vs target → ratios in precedence order → mechanism story → battery verdict table → certification | slot-fill SL-RPT + DL1/DL2 | §R R12 | APPROVED (2026-10-30) |
| AP14 | Table inventories: transfer map 12 disciplines · bias taxonomy 13 rows | domain content (slot-fill) | §R R13 | APPROVED (2026-10-30) |

## Approval state

Current approvals record (dated; single home of approval state per doc §5 step 11). Chronological work history (creation, audits, renames, corrections) is dead history — deliberately not kept; this file records current state only.

- 2026-10-30: approval packet AP1–AP14 presented to the owner in full; honesty rule applied (no retroactive APPROVED). **Owner replies the same day (questionnaire):** AP10 approved as-is ("Approve all four as-is"); AP3–AP8 + AP11–AP14 flipped to APPROVED as of 2026-10-30 ("Yes — mark APPROVED as of today"). **No PENDING items remain** — AP1/AP2 stand OWNER-STATED, AP9 TEMPLATE-APPROVED, all others APPROVED (dated).
- 2026-10-30: DL1–DL8 confirmed as recorded (USER-SET). Process-level directives (tools-in-appendices, portability, decisions-file format) moved to `prompt_template_decisions.md` (TL rows) — this file carries domain decisions only.
- 2026-11-01: template TV-1.8 sync (recite-before-acting under long context; owner checkpoint ruling R4, approved with full ceremony): large §4.4 sentence + compact rule 63 in a new appended block 'Acting under long context' carried; §R R11 rule count and block inventory extended; header pins updated; scoped re-audit recorded (matrix §O). Additive template-inherited change — no AP statuses altered (AP12 count fields synced).
- 2026-11-01: template TV-1.5 sync (batched dependency sync; owner directive TL13, approved with full ceremony): large §4.4 sentence + compact rule 61 carried; §R R11 block inventory and header pins updated; scoped re-audit recorded (matrix §J). Additive template-inherited change — no AP statuses altered. DL9 adjudication recorded (citations kept).
- 2026-11-02: TL41 ship-unit reorganization (workspace-level; owner questionnaire 5/5): this family's files — the four deliverables, this decision record, and the certification matrix — moved into `domains/quant/` (the matrix formerly sat in the workspace records folder). Pure renames: prompt bytes, pins, §R rows, and AP statuses unchanged; no TV bump. The only content edits were path-pointer updates in this file, the human guide, and the workspace tooling (dual-layout aware: organized workspaces and flat run folders both resolve). Inventory/option evolution is now governed by the derivation doc §7.8 protocol + §8 check 23: per-entry decision provenance and a delta report between recorded states.
- 2026-11-02: TL40 surgical-eviction mechanism (owner-approved 4/4): project-adaptation inventory extended with per-PA 'Eviction policy' (fixed vocabulary: evictable · substitutable-only) + 'Sanctioned compact eviction set' columns — §8 check 22 binds both. PA2 evictable (compact rules 27–33: the Monte Carlo harness mechanics); PA3 evictable at the full tier (its compact footprint sits inside PA2's sanctioned rules); PA1/PA4/PA5 substitutable-only — never evictable. Surgery route: the project adaptation ledger + tools/adapt.py (derivation doc §7.7 living-instance protocol, Appendix H) — ledger rows are the only editing interface; apply/check certify pins, regeneration equivalence, probe-traced losses, never-evict survivors, dangling references, and ledger-adjusted budgets. Project-level byte eviction only; task-level adaptation stays semantic (full §2.3 adoption-precedence dormancy). Family prompt bytes unchanged — no TV bump; no AP statuses altered.
- 2026-11-02: template TV-1.9 sync (adoption-precedence clause IN2.4-AD + N1 extended to self-identification honesty; owner-approved B+C mechanism, TL38 metadata directive folded in; full ceremony): full §2.3 adoption-precedence sentence + §0 N1 extension carried; compact rule 1 extended + rule 64 in a new appended block 'When the project has its own standards'; §R R11 rule count and block inventory extended; header pins updated; scoped re-audit recorded (matrix §P). Project-adaptation inventory (PA rows) added per doc §7.7 — §8 check 21 binds its anchors. Additive template-inherited change — no AP statuses altered (AP12 count fields synced).
- 2026-11-04: template TV-2.1 sync (life-cycle fit EX4.4-E14 · retrospective ladder + accumulating lessons EX4.5-C9 · multi-agent composition extending EX4.4-E8; owner TL49(5)(6)(7), design packet + questionnaire approved 4/4, full ceremony): large §4.4/§4.5 + roles-section text carried (domain-adapted: Register-recorded life-cycle choice; stage-gate sync boundaries; Stage-gate rules as defect-class guards); scoped re-audit recorded (matrix §Q) with digest probes + Metrics lines; header re-pinned to TV-2.1 (98eb9714; second pin inert). Compact tier untouched — the budget stands at its ceiling (2,796/2,800), rationale in the TV-2.1 ledger row; beats and AP count fields unchanged. Additive template-inherited change — no AP statuses altered.

## Project-adaptation inventory (doc §7.7; PA rows — the substitutable methodology blocks of the full edition; anchors are verbatim strings, §8 check 21 binds them; eviction policies + sanctioned compact sets owner-ratified 2026-11-02, TL40 — §8 check 22 binds the vocabulary)

| # | Block (anchor in the full edition) | Substitutable scope | Never substituted | Eviction policy | Sanctioned compact eviction set |
|---|---|---|---|---|---|
| PA1 | anchor: "Metric precedence is user-set and fixed:" | evaluation criteria + metric precedence — the project's pre-registered equivalent governs (objective header, §1.1, §3.1 pre-registration fields) | N1–N7 · D1–D8 · gates/A-classes · evidence rules · §1.4 ranks 1–4 | substitutable-only | none |
| PA2 | anchor: "**5.3 Monte Carlo ruin suite (primary evaluation criterion).**" | simulation/MC protocol — a project harness governs where pre-registered | the PA1 guard · D5 evidence fields · interval/error-bar discipline | evictable | 27–33 |
| PA3 | anchor: "Simulation over backtesting:" | primary-evidence routing between simulation and backtest | the PA1 guard · a registered project primary-evidence rule replaces this routing explicitly, never by silence | evictable | none — its compact footprint sits inside PA2's sanctioned rules |
| PA4 | anchor: "## §6 KILL BATTERY" | battery composition + check thresholds | verdict-gate structure · auditor/builder separation (§4.6) · PASS/FAIL/PENDING vocabulary | substitutable-only | none |
| PA5 | anchor: "## §4 RESEARCH LOOP & STAGE LADDER" | stage economics (stage count, budgets, kill-probe sizing) | human gates at capital-touching stages · pre-registration + kill-evidence discipline | substitutable-only | none |


## Enumerated beats (TL48 run-input inventories — added 2026-11-03, TL48-B3)

A generation run receives this file as its only family input: the beats below are the inventories
its deliverables must reproduce — counts and row sets, never pointer-referenced. The suite
cross-binds every count and every label against the matching `§R` row of `quant_coverage_matrix.md` (verdicts are
labels-only; the floors count = the universal N1–N7 shipped with the template + the D-floors
listed here). Same-round drift rule, both directions: any change to a bound §R row updates the
matching beats row in the same round, and vice versa.

- **Beats floors (15):** No manipulation-dependent strategies · No live orders without human authorization · Point-in-time or it didn't happen · No unregistered trials · No naked performance numbers · No silent threshold movement · Data licenses and ToS respected · No graduation on backtest alone
- **Beats stages (7):** Pre-register · Cheap kill probes · In-sample development · Validation battery · Paper trading · Pilot · Scale & surveillance
- **Beats battery (31):** groups A–G · E-group MC ruin suite · auditor-pass-run
- **Beats roles (8):** Research Lead · Data Steward · Strategist · Skeptic / Backtest Auditor · ML Specialist · Microstructure & Execution · Risk & Portfolio · Ops & Compliance Gatekeeper
- **Beats compact rules (64):** persona = template sentence + domain judgment order
- **Beats compact blocks (11):** Never break these · Before any research · How to search for ideas · Judge by simulated ruin (the main criterion) · The stage ladder (never skip a stage) · The validation battery (Stage 3) · Trading-specific rules that never bend · Reporting and honesty · Changing artifacts others depend on · Acting under long context · When the project has its own standards
- **Beats transfer (12):** Statistics / econometrics · Machine learning · Signal processing · Market microstructure · Behavioral finance · Game theory / adaptive markets · Optimization / OR · Risk management · Statistical physics / econophysics · Computer systems engineering · Decision science / preregistration culture · Actuarial / ruin theory
- **Beats verdicts (3):** KILLED · BLOCKED · GRADUATED
