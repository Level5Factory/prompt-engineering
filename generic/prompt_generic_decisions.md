# Generic derivation — decisions record

_Provenance: derived from the prompt derivation template per its rules; template decisions bind (TEMPLATE-APPROVED). This file records derived decisions only — conversation memory is never an input. PA anchors are verbatim bytes extracted programmatically from the live prompts at build time (2026-11-03), byte-inclusion-proven; re-extract after any prompt edit._

## Authority-class vocabulary (derivation doc §5 step 11)

OWNER-STATED (owner directive, verbatim) · USER-SET (owner preference recorded) · TEMPLATE-APPROVED (a template decision binds this layer) · ACCEPTED-AS-PROMOTED · template-inherited (carried byte-identical from the template body) · domain-inferred (inferred domain content) · DERIVED [O] (derived default, owner-tunable, unconfirmed). Family zero recorded no OWNER-STATED or USER-SET content at build; the 2026-11-03 questionnaire answer is OWNER-STATED sign-off approving the derived defaults as-is (statuses APPROVED [O]) — and no domain-inferred rows exist by construction: the generic layer owns no domain. Every row is template-inherited (byte-identical body; 165/180 lines, difflib-proven in the matrix §C) or DERIVED [O] (slot fills). Each decision row's Basis & carrier cell is its justification; carriers name the prompt section and the matrix §R row that carry the decision live.

## Decision log

| ID | Decision | Authority class | Basis & carrier (justification) |
|----|----------|-----------------|--------------------------------|
| DG1 | Domain = any knowledge domain; cross-domain permitted; zero external setup (no data, tools, accounts) | DERIVED [O] | derivation §0 tier-1 default → prompt preamble; §R R1 |
| DG2 | Intake = profile questions + 8 specialization dials + reserved decisions; all defaults [O], tunable at STAGE-0 intake only | DERIVED [O] | template §2.2 slot SL-PROF → prompt §2.2; §R R4 |
| DG3 | Severity = 4-level core S1–S4 (template body) + cross-domain severity defaults line; a project’s pre-registered map governs its scope | template-inherited + DERIVED [O] | template §3 body + slot SL-SEV → prompt §3; §R R2; PA1 |
| DG4 | Standing artifacts = template §2.6 core set + cross-domain append (Evidence Ledger · Candidate Register · Assumption/Buffer List) + RESUME field extensions | template-inherited + DERIVED [O] | template §2.6 + slot SL-ART → prompt §2.6; §R R10 (SL-ART) |
| DG5 | Pipeline = generic stage ladder Stage 0–5; budgets ≤20/≤50/≤20/≤10%; human gates at Stage 0 and T2/T3 delivery | DERIVED [O] | template §4.3 slot SL-PIPE → prompt §4.3; §R R5 |
| DG6 | Roles = generic role set (Author/Builder · Skeptic/Verifier · Recorder · Audience Advocate), builder ≠ verifier separation on the battery | DERIVED [O] | template §4 slot SL-ROLE → prompt §4; §R R7 |
| DG7 | Bias rows = cross-domain set with counter-oracles | template-inherited + DERIVED [O] | template §5.2 + slot SL-BIAS → prompt §5.2; §R R10 (SL-BIAS) |
| DG8 | Methodological floor: estimator + n + interval on every load-bearing quantitative claim; simulation ≠ production evidence | DERIVED [O] | template §5.2 slot SL-STAT → prompt §5.2; §R R10 (SL-STAT) |
| DG9 | Battery = 16 checks, groups A(3)/B(4)/C(3)/D(3)/E(3); A–D gate, E ranks; never silently re-run | DERIVED [O] | template §5.5 slot SL-BATT → prompt §5.5; §R R6 |
| DG10 | Report format fixed order; verdict vocabulary adds none — done · done-with-pending · blocked; project vocabularies map at intake | DERIVED [O] | template §6 slots SL-RPT/SL-VERD → prompt §6; §R R8/R12 |
| DG11 | Stage-3 battery FAIL → k-failures bounded re-build | template-inherited + DERIVED [O] | template §4.3 slot SL-PIPE → prompt §4.3; §R R6/R9 |
| DG12 | Domain floors = zero-D declaration + intake registration of regime(s) | DERIVED [O] | template §0 slot SL-D → prompt §0 + §8 recall; §R R3 |
| DG13 | Transfer table: 8 disciplines (spec floor ≥3) | DERIVED [O] | template §2.6 slot SL-MAP → prompt §2.6; §R R13 |
| DG14 | Generic ladder Stage 0–5 + minimum-total-cost criterion; killed branch = useful outcome | template-inherited + DERIVED [O] | template §4.2/§4.3 + slot SL-PIPE → prompt §4.2/§4.3; §R R2/R5 |
| DG15 | Batched dependency sync + crash-safe plan selection + recite-before-acting | template-inherited | template §4.4 body carried byte-identical → prompt §4.4; §R R9 (knobs) |
| DG16 | Compact: persona extended never replaced; 7 S-slot fills; done-list extensions incl. epistemic acceptance set; verdict-word mapping | DERIVED [O] | template §7.6 spec + small S-slots → compact prompt; §R R11 |
| DG17 | Enumerated beats section added (TL48): run-input inventories — counts + row sets mechanically cross-bound to the matrix §R (suite §3c) | OWNER-SET (TL48 directive; packet approved as-is) | this file §Enumerated beats ↔ matrix §R R3/R5–R11/R13; TL48-B3 2026-11-03 |
| DG18 | TV-2.1 sync (TL49(5)(6)(7); packet + questionnaire approved 4/4): the three added template clauses carried byte-identical — life-cycle fit (EX4.4-E14) · retrospective ladder + accumulating lessons (EX4.5-C9) · multi-agent composition (EX4.4-E8 extension); compact tier untouched (canonical instance unmoved, check 18 stable) | template-inherited | template §4.4/§4.5 body carry → prompt_generic.md; matrix §D (carry re-proof 109/110 body lines + first family-zero Metrics line; trend-monitor family-zero coverage and band gaps found and fixed the same round); header re-pinned to TV-2.1 (98eb9714; second pin inert) |

## Derived content inventory (DL/DO/AP/PA per template §7.5)

- **DL (domain laws):** none — the generic layer imports no external law corpus. Severity defaults (DG3) and the methodological floor (DG8) are the only normative content, both derived from template slots.
- **DO (domain overrides):** none — every fill instantiates a slot; the template body carried byte-identical (165/180 lines; the 15 changed lines = 13 slot comments + title + preamble, difflib-proven at build, autojunk=False).
- **AP (assumed preferences):** the approval packet below enumerates every derivation and inference per §R row; all PENDING.
- **PA (prompt anchors):** verbatim bytes from the live full edition — the check-21/22-conformant inventory follows.

## Project-adaptation inventory (doc §7.7; PA rows — the substitutable methodology blocks of the full edition; anchors are verbatim strings, §8 check 21 binds them; eviction policies + sanctioned compact sets from the fixed vocabulary, check 22; owner sign-off recorded 2026-11-03 — every row APPROVED [O])

| # | Block (anchor in the full edition) | Substitutable scope | Never substituted | Eviction policy | Sanctioned compact eviction set |
|---|---|---|---|---|---|
| PA1 | anchor: "Cross-domain severity defaults" | severity grading of the cross-domain failure classes — a project’s pre-registered severity map governs its scope (§2.4) | N1–N7 · the S1–S4 core scale · escalate-when-uncertain | substitutable-only | none |
| PA2 | anchor: "Cross-domain transfer map" | advisory hypothesis generators — a project may add or drop disciplines at intake | the §3.2 analogy rules binding every row · hypothesis-never-proof status | evictable | none (advisory content; the compact tier carries no part of it, so no rule eviction applies) |
| PA3 | anchor: "Generic stage ladder" | stage economics: stage count, budgets, probe sizing — a project’s pre-registered pipeline governs | human gates (Stage 0; T2/T3 delivery) · pre-registration + kill-evidence discipline · battery never silently re-run | substitutable-only | none |
| PA4 | anchor: "**Specialization dials**" | dial defaults and granularity | dial settings recorded in force (done-list) · Stage-0 as the tuning point · reserved decisions never issued | substitutable-only | none |
| PA5 | anchor: "Generic acceptance battery (16 checks" | battery composition + check thresholds — a project’s pre-registered battery governs its scope | verdict-gate structure · builder ≠ verifier separation · PASS/FAIL/PENDING vocabulary | substitutable-only | none |
| PA6 | anchor: "Generic report format:" | section order and mandatory blocks | verdict first · certification last · mandatory T2+ blocks · evidence/pending/risk never capped | substitutable-only | none |
| PA7 | anchor: "Verdict vocabulary — this edition adds none" | project/family vocabulary mapping onto the three words (recorded at intake) | the three-word complete set · certification-statement structure (§6.7 domain-invariance) | substitutable-only | none |
| PA8 | anchor: "Generic methodological floor" | project-specific statistical protocol additions | estimator + n + interval on load-bearing quantitative claims · simulation ≠ production evidence | substitutable-only | none |
| PA9 | anchor: "Generic role set" | role count and names adapt to the harness dial (single-agent ⇄ multi-agent) | builder ≠ verifier on the acceptance battery | substitutable-only | none |
| PA10 | anchor: "**at P3 acceptance is epistemic**" | exploratory deliverable shape per project pre-registration | coverage + calibrated findings + dead-end map + frontier movement + next questions · a well-bounded negative report is a success (N5) | substitutable-only | none |

## Drift rule

Any change to a generative decision above updates the matrix §R register rows in the same round (register-drift rule) and regenerates both prompts mechanically from the template slots; the certification record (matrix §C) is re-run, never amended silently.

## Approval packet — complete enumeration of derivations & inferences (answered 2026-11-03: all approved as derived; TL48 ruling)

| # | Item | Authority class | Carrier | Status |
|---|------|-----------------|---------|--------|
| AP1 | Provenance: slot instantiation of the pure template only; no external law corpus; every content default [O] | template-inherited + DERIVED [O] | §R R1; prompt preamble | APPROVED (2026-11-03) |
| AP2 | Composition defaults: minimum-total-cost criterion; severity core + defaults; A–D gate / E ranks | DERIVED [O] | §R R2; prompt §4.2/§5.5 | APPROVED (2026-11-03) |
| AP3 | Zero-D floors: N1–N7 ship alone; project floors via pre-registered intake only | DERIVED [O] | §R R3; prompt §0/§8 | APPROVED (2026-11-03) |
| AP4 | Dials (8, all [O]): defaults + Stage-0 tuning point | DERIVED [O] | §R R4; prompt §2.2 | APPROVED (2026-11-03) |
| AP5 | Stage ladder 0–5 + budgets ≤20/50/20/10% + human gates | DERIVED [O] | §R R5; prompt §4.3 | APPROVED (2026-11-03) |
| AP6 | Battery: 16 checks, groups A–E, gate-then-rank, builder-independent | DERIVED [O] | §R R6; prompt §5.5 | APPROVED (2026-11-03) |
| AP7 | Role set (4) + builder ≠ verifier separation | DERIVED [O] | §R R7; prompt §4 | APPROVED (2026-11-03) |
| AP8 | Verdicts: done / done-with-pending / blocked; adds none; mapping at intake | DERIVED [O] | §R R8; prompt §6 | APPROVED (2026-11-03) |
| AP9 | Knobs: checkpoint default 3 · saturation default 2 · replan ~1.5× · budgets | DERIVED [O] | §R R9; prompt §4.2/§4.3 | APPROVED (2026-11-03) |
| AP10 | Slot fills (large, 13): SL-D/SEV/PROF/ART/MAP/PIPE/ROLE/BIAS/STAT/BATT/VERD/RPT/REC | DERIVED [O] | §R R10; prompt slot sites | APPROVED (2026-11-03) |
| AP11 | Compact strategy: 30 rules byte-identical + persona extension + 7 S-slot fills | DERIVED [O] | §R R11; compact prompt | APPROVED (2026-11-03) |
| AP12 | Report order: verdict leads, certification last | DERIVED [O] | §R R12; prompt §6 | APPROVED (2026-11-03) |
| AP13 | Table inventories: transfer map (8 rows) | DERIVED [O] | §R R13; prompt §2.6 | APPROVED (2026-11-03) |

## Approval state

Owner sign-off recorded 2026-11-03 (questionnaire 1/2: "Approve all 14 as derived"): AP1–AP13 and all 14 questionnaire rows flipped to APPROVED [O]; no amendments, so no regeneration was triggered. Future changes ride the drift rule below — an amendment regenerates both prompts mechanically and re-runs the certification record. Historical note: the family-style packet grid and adjudication-map retirement are owner-approved TL48 packet decisions (TEMPLATE-APPROVED class); this packet follows the approved-as-is packet shape.

## Owner questionnaire — answered 2026-11-03 (all 14 approved as derived; amendments would regenerate both prompts mechanically)

| # | Question | Gates | Status |
|---|----------|-------|--------|
| 1 | Default scope right: any knowledge domain, cross-domain permitted, zero external setup? | DG-1 | APPROVED [O] 2026-11-03 |
| 2 | The 8 specialization dials and their [O] defaults match your preference? | DG-2 | APPROVED [O] 2026-11-03 |
| 3 | Cross-domain severity defaults line (7 defaults, S2–S4) right? | DG-3 | APPROVED [O] 2026-11-03 |
| 4 | Transfer table: these 8 disciplines right? Add/remove? | DG-13 | APPROVED [O] 2026-11-03 |
| 5 | Budget ceilings ≤20/≤50/≤20/≤10% right? | DG-5 | APPROVED [O] 2026-11-03 |
| 6 | Human gates at Stage 0 + T2/T3 delivery only — correct? | DG-5 | APPROVED [O] 2026-11-03 |
| 7 | 16-check battery (A3/B4/C3/D3/E3), A–D gate / E ranks — right? | DG-9 | APPROVED [O] 2026-11-03 |
| 8 | Report format order right? | DG-10 | APPROVED [O] 2026-11-03 |
| 9 | Verdict vocabulary adds none (done · done-with-pending · blocked) — right? | DG-10 | APPROVED [O] 2026-11-03 |
| 10 | Compact done-list extensions incl. epistemic acceptance set — right? | DG-16 | APPROVED [O] 2026-11-03 |
| 11 | Generic ladder stage boundaries + minimum-total-cost criterion — right? | DG-14 | APPROVED [O] 2026-11-03 |
| 12 | Compact persona extension + the 7 S-slot fills — right? | DG-16 | APPROVED [O] 2026-11-03 |
| 13 | Generic methodological floor (estimator + n + interval; simulation ≠ production) — right? | DG-8 | APPROVED [O] 2026-11-03 |
| 14 | Stage-3 k-failures bounded re-build + never-silently-re-run battery — right? | DG-11 | APPROVED [O] 2026-11-03 |

**Ruling:** owner sign-off recorded 2026-11-03 — every status above is APPROVED [O] (questionnaire answered: approve all 14 as derived). Nothing further changes without explicit owner sign-off; amendments regenerate mechanically per the drift rule.


## Enumerated beats (TL48 run-input inventories — added 2026-11-03, TL48-B3)

A generation run receives this file as its only family input: the beats below are the inventories
its deliverables must reproduce — counts and row sets, never pointer-referenced. The suite
cross-binds every count and every label against the matching `§R` row of `generic_coverage_matrix.md` (verdicts are
labels-only; the floors count = the universal N1–N7 shipped with the template + the D-floors
listed here). Same-round drift rule, both directions: any change to a bound §R row updates the
matching beats row in the same round, and vice versa.

- **Beats floors (7):** the universal floor N1–N7 ships alone
- **Beats stages (6):** Intake & pre-registration · Cheap falsification probes · Build increments · Verification battery · Deliver & certify · Retrospective & handoff
- **Beats battery (16):** groups A–E · A(3)/B(4)/C(3)/D(3)/E(3) · A–D gate, E ranks · builder-independent pass
- **Beats roles (4):** Author/Builder · Skeptic/Verifier · Recorder · Audience Advocate
- **Beats compact rules (30):** persona = template sentence + cross-domain extension
- **Beats compact blocks (9):** Rules that always apply · Starting a non-trivial task · Doing the work · Exploring an open question · Finishing · When rules conflict · Changing artifacts others depend on · Acting under long context · When the project has its own standards
- **Beats transfer (8):** Statistics · Software engineering · Law · Medicine · Accounting · Aviation operations · Intelligence analysis · Reliability engineering
- **Beats knobs (4):** budget checkpoint every n cycles (default 3) · saturation k consecutive dry cycles (default 2) · replan divergence ~1.5× · stage budgets ≤20/50/20/10%
- **Beats slots (13):** Slot fills (large, 13)
- **Beats verdicts (3):** done · done-with-pending · blocked
