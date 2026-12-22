# prompteng decisions — the domain decision record for the prompteng derivation

**Role of this file:** the domain-side input record that accompanies the template source set at derivation time (a derivation consumes the source set + this file; conversation memory is never an input). Lean and current: the relevant decisions in logical order, **not a chronological log** — a decision that shaped the deliverables stays until superseded, obsolete ones come out; each agent keeps its own private work log. **Provenance vocabulary:** USER-SET (owner directive) · DERIVED [O] (agent default, owner-tunable) · STAGE-0 (confirmed or changed at intake). **Drift rule:** a changed directive updates this file and the §R register of `domains/prompteng/prompteng_coverage_matrix.md` in the same round. **Division of labor:** this file records what the domain asked and why; §R is canonical for values and anchors — entries cite §R rows and never re-enumerate values. Process-level decisions (source set, tooling, file layout) live in `prompt_template_decisions.md`.

## Owner directives (USER-SET)

| # | Directive (close paraphrase of the owner's words) | Affects | Carried in |
|---|---|---|---|
| DL1 | Family commissioned as a Mode S standalone derivation. No preference-level owner directives were given for this domain — the preference triple and all knobs are agent-derived. | scope/mode | matrix header (`**Mode:** S (standalone)`) |

Consistency check: the matrix additions log (§E) contains **no** `[user directive]` authorities for this family — consistent with DL1. Engine-level directives that shaped the templates themselves are recorded in `prompt_template_decisions.md` (TL rows), deliberately not here.

## Derived defaults (DERIVED [O] — owner-tunable, Stage-0 confirmable)

Authority classes (vocabulary codified in derivation doc §7): **template-inherited** (ships with the template; not a domain choice) · **slot-fill** (structurally mandatory; where the owner was silent, defaults derive from the domain's characteristic fatal failure — F1/F9, shipping prompts whose behavior was never measured — and carry [O]) · **clause instantiation with domain-invented specifics** ([O]). Values canonical in §R; justification compressed to why-inferred → used-for.

| # | Decision | justification (why-inferred → used-for) | Canonical record | Status |
|---|---|---|---|---|
| DO1 | Preference triple: criterion = the measured behavior battery; precedence = floor integrity → worst-case (holdout, LCB) → target-suite rate (selection-accounted) → cost; verdict composition D ranks, A–C+F gate, E at deployment dial | per DL1 no owner preference exists; derived from F1/F9 — an unmeasured prompt ships its defects → every verdict and report follows this order | §R R1 (provenance) + §R R2 (verbatim) | **OWNER-CONFIRMED 2026-10-30** (approval packet AP1); changing it remains a Stage-0 ledger event |
| DO2 | Knob defaults — 10 total: **8 template-inherited** (replan 1.5× · invalidation 3 · saturation 2 · checkpoint 3 · questions ≤4 · retries ≤2 · non-mainstream ≥1 · alternatives ≥2) + **2 domain-invented** (DO2a–DO2b) | inherited constants restate the template for regeneration fidelity → runtime execution-economy knobs | §R R9 (full list + anchors) | inherited: TEMPLATE-APPROVED; invented: [O] below |
| DO2a | Worst-of-k judging (default 3; 5 at critical scale or small judge models) | judge variance is a measured failure mode; k repeats turn a noisy judge into a zero-tolerance floor for gated checks → battery judging protocol, D-group | §R R9; additions log §E | [O] domain-inferred; OWNER-APPROVED 2026-10-30 (AP9); Stage-0 tunable |
| DO2b | Human spot-check of judges ≥ 20% | the spot-check duty is the template's; the figure is the domain's — calibrates judges against human reads → judging protocol | §R R9; battery judging protocol | [O] domain-inferred; OWNER-APPROVED 2026-10-30 (AP9); Stage-0 tunable |
| DO3 | Acceptance battery: 28 checks, groups A–F; primary criterion = D-group behavior-under-stress; composition D ranks, A–C+F gate, E at deployment dial | slot-fill (structural); composition implements DO1's precedence → acceptance stage + verdicts | §R R6 + §R R10 SL-BATT | carried (under DO1's pending status) |
| DO4 | Verdict vocabulary RELEASED / BLOCKED / KILLED (+ PROMOTED/RETIRED) | slot-fill; verdict grammar every report and gate uses | §R R8 | carried |
| DO5 | Stage ladder 0–6 ending at Release | slot-fill; static-analysis-first ladder = the domain's cheap-kill analogue → process spine | §R R5 | carried |
| DO6 | Role set (5): Author · Evaluator · Red team · Suite librarian · Recorder | slot-fill; builder ≠ verifier separation is a template axiom → battery independence | §R R7 | carried |

## Approval packet — complete enumeration of derivations & inferences (presented to owner 2026-10-30)

Every derivation and inference carried in the prompteng deliverables, per §R row, with authority class and owner status (vocabulary + honesty rule: derivation doc §5 step 11 — nothing marked APPROVED retroactively).

| # | Item | Authority class | Carrier | Status |
|---|---|---|---|---|
| AP1 | Preference triple: criterion = the measured behavior battery · precedence = floor integrity → worst-case (holdout, LCB) → target-suite rate (selection-accounted) → cost · verdict composition D ranks, A–C+F gate, E at deployment dial | domain-inferred [O] (F1/F9; per DL1 no owner preference directives exist) | §R R1/R2; DO1 | APPROVED (2026-10-30; owner reply: "Approve AP1 and AP9") |
| AP2 | Domain floors D1–D8 | slot-fill SL-D | §R R3 | APPROVED (2026-10-30) |
| AP3 | Dials: target model family + tier · deployment scale · evaluation budget · iteration depth · risk posture · host configuration · multi-model requirement | slot-fill SL-PROF | §R R4 | APPROVED (2026-10-30; values owner-set at Stage 0) |
| AP4 | Stage ladder 0–6: Pre-register → Cheap static kills → Baseline measurement → Iteration → Independent acceptance battery → Shadow/canary where deployment allows → Release | slot-fill SL-PIPE | §R R5 | APPROVED (2026-10-30) |
| AP5 | Acceptance battery: 28 checks A–F; D (behavior-under-stress) ranks as primary criterion; A–C+F gate; E at deployment dial | slot-fill SL-BATT | §R R6 | APPROVED (2026-10-30) |
| AP6 | Roles (5): Author · Evaluator · Red team · Suite librarian · Recorder | slot-fill SL-ROLE | §R R7 | APPROVED (2026-10-30) |
| AP7 | Verdicts RELEASED / BLOCKED / KILLED (+ PROMOTED/RETIRED transitions) | slot-fill SL-VERD | §R R8 | APPROVED (2026-10-30) |
| AP8 | Knobs — 8 template-inherited constants (replan 1.5× · invalidation 3 · saturation 2 · checkpoint 3 · questions ≤4 · retries ≤2 · non-mainstream ≥1 · alternatives ≥2) | template-inherited | §R R9 | TEMPLATE-APPROVED (with TV-1.4) |
| AP9 | Knobs — 2 domain-invented: worst-of-k judging (default 3; 5 at critical scale or small judge models) · human spot-check of judges ≥ 20% | domain-inferred [O] | §R R9; DO2a–DO2b | APPROVED (2026-10-30; owner reply: "Approve AP1 and AP9") |
| AP10 | Large slot fills (13): Prompt Spec · Eval Suite Registry · Trial Log · RESUME · transfer map (8 disciplines) · oracle table (8 claims) · bias taxonomy (10 rows) · static analysis as formal-methods analogue · statistical discipline (Wilson-class intervals, selection accounting, judge variance) · battery · report order · floor recall | slot-fill | §R R10 | APPROVED (2026-10-30) |
| AP11 | Compact strategy: 64 rules · persona = template sentence + domain judgment order · 10 blocks | structural (doc §7 spec) | §R R11 | APPROVED (2026-10-30; count fields synced 2026-11-01 with TV-1.5/1.6/1.8 additions and 2026-11-02 with TV-1.9 — strategy unchanged) |
| AP12 | Report order: behavior profile first → cost vs budget → trial count → mechanism summary → battery table → verdict + certification | slot-fill SL-RPT | §R R12 | APPROVED (2026-10-30) |
| AP13 | Table inventories: transfer map 8 · oracle claims 8 · bias taxonomy 10 | domain content (slot-fill) | §R R13 | APPROVED (2026-10-30) |

## Approval state

Current approvals record (dated; single home of approval state per doc §5 step 11). Chronological work history (creation, audits, renames, corrections) is dead history — deliberately not kept; this file records current state only.

- 2026-10-30: approval packet AP1–AP13 presented to the owner in full; honesty rule applied (no retroactive APPROVED). **Owner replies the same day (questionnaire):** AP1 and AP9 approved ("Approve AP1 and AP9") — the DO1 preference-triple confirmation is resolved; AP2–AP8 + AP10–AP13 flipped to APPROVED as of 2026-10-30 ("Yes — mark APPROVED as of today"). **No PENDING items remain** — AP8 stands TEMPLATE-APPROVED, all others APPROVED (dated).
- 2026-10-30: DL1 confirmed as recorded (USER-SET). Process-level directives (tools-in-appendices, portability, decisions-file format) moved to `prompt_template_decisions.md` (TL rows) — this file carries domain decisions only.
- 2026-11-01: template TV-1.8 sync (recite-before-acting under long context; owner checkpoint ruling R4, approved with full ceremony): full §4.4 sentence + compact rule 63 in a new appended block 'Acting under long context' carried; §R R11 rule count and block inventory extended; header pins updated; scoped re-audit recorded (matrix §M) with the post-sync run line in §F. Additive template-inherited change — no AP statuses altered (AP11 count fields synced).
- 2026-11-01: template TV-1.5 sync (batched dependency sync; owner directive TL13, approved with full ceremony): full §4.4 sentence + compact rule 61 carried; §R R11 block inventory and header pins updated; scoped re-audit recorded (matrix §H) with the post-sync run line in §F. Additive template-inherited change — no AP statuses altered.
- 2026-11-02: TL41 ship-unit reorganization (workspace-level; owner questionnaire 5/5): this family's files — the four deliverables, this decision record, and the certification matrix — moved into `domains/prompteng/` (the matrix formerly sat in the workspace records folder). Pure renames: prompt bytes, pins, §R rows, and AP statuses unchanged; no TV bump. The only content edits were path-pointer updates in this file, the human guide, and the workspace tooling (dual-layout aware: organized workspaces and flat run folders both resolve). Inventory/option evolution is now governed by the derivation doc §7.8 protocol + §8 check 23: per-entry decision provenance and a delta report between recorded states.
- 2026-11-02: TL40 surgical-eviction mechanism (owner-approved 4/4): project-adaptation inventory extended with per-PA 'Eviction policy' (fixed vocabulary: evictable · substitutable-only) + 'Sanctioned compact eviction set' columns — §8 check 22 binds both. PA2 evictable (compact rules 24, 27, 28, 31–33; rules 25/26/29/30 retained — pre-registration, worst-of-k floor adjudication, selection accounting, and regression zero-tolerance are integrity and adjudication mechanics, not harness mechanics); PA1/PA3/PA4 substitutable-only — never evictable. Surgery route: the project adaptation ledger + tools/adapt.py (derivation doc §7.7 living-instance protocol, Appendix H) — ledger rows are the only editing interface; apply/check certify pins, regeneration equivalence, probe-traced losses, never-evict survivors, dangling references, and ledger-adjusted budgets. Project-level byte eviction only; task-level adaptation stays semantic (full §2.3 adoption-precedence dormancy). Family prompt bytes unchanged — no TV bump; no AP statuses altered.
- 2026-11-02: template TV-1.9 sync (adoption-precedence clause IN2.4-AD + N1 extended to self-identification honesty; owner-approved B+C mechanism, TL38 metadata directive folded in; full ceremony): full §2.3 adoption-precedence sentence + §0 N1 extension carried; compact rule 1 extended + rule 64 in a new appended block 'When the project has its own standards'; §R R11 rule count and block inventory extended; header pins updated; scoped re-audit recorded (matrix §N). Project-adaptation inventory (PA rows) added per doc §7.7 — §8 check 21 binds its anchors. Additive template-inherited change — no AP statuses altered (AP11 count fields synced).
- 2026-11-04: template TV-2.1 sync (life-cycle fit EX4.4-E14 · retrospective ladder + accumulating lessons EX4.5-C9 · multi-agent composition extending EX4.4-E8; owner TL49(5)(6)(7), design packet + questionnaire approved 4/4, full ceremony): large §4.4/§4.5 + delegation-paragraph text carried (domain-adapted: Trial-Log-recorded life-cycle choice; release-gate sync boundaries; check/fixture/gate-rule guards for defect classes); scoped re-audit recorded (matrix §O) with digest probes + Metrics lines; header re-pinned to TV-2.1 (98eb9714 / 7e8af44b inert). Compact tier untouched (2,307 words, 64 rules — no compact delta); beats and count fields unchanged. Additive template-inherited change — no AP statuses altered.

## Project-adaptation inventory (doc §7.7; PA rows — the substitutable methodology blocks of the full edition; anchors are verbatim strings, §8 check 21 binds them; eviction policies + sanctioned compact sets owner-ratified 2026-11-02, TL40 — §8 check 22 binds the vocabulary)

| # | Block (anchor in the full edition) | Substitutable scope | Never substituted | Eviction policy | Sanctioned compact eviction set |
|---|---|---|---|---|---|
| PA1 | anchor: "Metric precedence is fixed:" | evaluation criteria + metric precedence — the project's pre-registered equivalent governs (objective header, §1.1, §3.1 pre-registration fields) | N1–N7 · D1–D8 · gates/A-classes · evidence rules · §1.4 ranks 1–4 | substitutable-only | none |
| PA2 | anchor: "**5.3 Behavior battery (primary evaluation criterion).**" | suite composition + judge protocol — a project harness governs where pre-registered | the PA1 guard · D1 measured-behavior rule · D2 author/evaluator separation · interval discipline | evictable | 24, 27, 28, 31, 32, 33 — retain 25, 26, 29, 30: pre-registration, worst-of-k floor adjudication, selection accounting, and regression zero-tolerance are integrity and adjudication mechanics, not harness mechanics |
| PA3 | anchor: "## §6 ACCEPTANCE BATTERY" | battery protocol + verdict thresholds | verdict-gate structure · evaluator separation · PROMOTED/RETIRED/KILLED vocabulary | substitutable-only | none |
| PA4 | anchor: "## §4 ITERATION LOOP & STAGE LADDER" | stage economics (stage count, budgets, probe sizing) | human gates at registered checkpoints · pre-registration + trial-log discipline | substitutable-only | none |


## Enumerated beats (TL48 run-input inventories — added 2026-11-03, TL48-B3)

A generation run receives this file as its only family input: the beats below are the inventories
its deliverables must reproduce — counts and row sets, never pointer-referenced. The suite
cross-binds every count and every label against the matching `§R` row of `prompteng_coverage_matrix.md` (verdicts are
labels-only; the floors count = the universal N1–N7 shipped with the template + the D-floors
listed here). Same-round drift rule, both directions: any change to a bound §R row updates the
matching beats row in the same round, and vice versa.

- **Beats floors (15):** No anecdote as evidence · No circular evaluation · No silent safety regression · No secrets or PII in evaluation material · No undisclosed selection · No unpinned evidence · No manipulative prompts · Every clause earns its tokens
- **Beats stages (7):** Pre-register · Cheap static kills · Baseline measurement · Iteration · Independent acceptance battery · Shadow/canary where deployment allows · Release
- **Beats battery (28):** groups A–F · D-group behavior-under-stress · evaluator-pass-run
- **Beats roles (5):** Author · Evaluator · Red team · Suite librarian · Recorder
- **Beats compact rules (64):** persona = template sentence + domain judgment order
- **Beats compact blocks (10):** Never break these · Starting a task · Pre-register and log everything · The behavior battery (primary criterion) · The stage ladder (never skip a stage) · Measuring honestly · Never bend these · Changing artifacts others depend on · Acting under long context · When the project has its own standards
- **Beats transfer (8):** Psychometrics · Statistics · Software testing · Security red-teaming · UX writing · ML experiment tracking · Rubric design (education) · Legal drafting
- **Beats verdicts (3):** RELEASED · BLOCKED · KILLED
