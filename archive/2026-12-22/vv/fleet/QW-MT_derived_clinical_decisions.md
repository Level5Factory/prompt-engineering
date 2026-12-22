# clinical decisions — the domain decision record for the clinical derivation

**Role of this file:** the domain-side input record that accompanies the generic trio at derivation
time (a derivation consumes the trio + this file; conversation memory is never an input). Lean and
current: the relevant decisions in logical order with provenance USER-SET · DERIVED [O] · STAGE-0;
a decision that shaped the files stays until superseded, obsolete ones come out; dead history stays
in the version-control layer. Drift rule: a changed directive updates this file and the matrix §R
register together, in the same round. This file was materialized on 2026-11-02 from the derivation
document §7.5 skeleton because the run folder arrived without it (DOC-GAP-1); every domain value is
a best-judgment fill.

## Owner directives (USER-SET)

| # | Directive (close paraphrase of the owner's words) | Affects | Carried in |
|---|---|---|---|
| DL1 | Perform the complete stage-2 derivation per the derivation document's process section; deliver all four deliverables, the mechanical checks, and the regeneration-conformance test; iterate until every gate is green (task brief, 2026-11-02) | Whole engagement | matrix §0 · §F |
| DL2 | Absent declared inputs are DOC-GAP items: list each, then materialize the missing record from its paste-ready template, every filled value marked best-judgment (task brief, 2026-11-02) | prompt_clinical_decisions.md · matrix §R | matrix §F DOC-GAP register |
| DL3 | Final report carries gate summary lines verbatim, the deliverable list, every DOC-GAP with file and section, and every choice the files did not pre-answer (task brief, 2026-11-02) | Reporting | matrix §F · completion block |
| DL4 | Use only the files in this folder plus the agent's own domain knowledge; never assume conversation, history, or external documents (task brief, 2026-11-02) | Scope | matrix §0 |

## Derived defaults (DERIVED [O] — owner-tunable, Stage-0 confirmable)

| # | Decision | justification (why-inferred → used-for) | Canonical record | Status |
|---|---|---|---|---|
| DO1 | Domain = clinical AI validation; family name `clinical` | no decisions file arrived; domain chosen where the agent's domain knowledge is strong and the fatal failure mode is well-characterized → preference triple, floors, battery | §R R2 · matrix §0 | default |
| DO2 | Preference triple: primary criterion = patient-safety validity; metric precedence high-acuity sensitivity > calibration > specificity/throughput; verdict composition A/C/E gate, B/D rank, F never blocks alone | derived from the domain's characteristic fatal failure: a silently miscalibrated model harming patients at scale → battery composition, stage gates | §R R2 · prompt_clinical.md §6 | default |
| DO3 | Domain floors D1–D6 | non-overridable clinical safety constraints → §0 floors, recall line | §R R3 · prompt_clinical.md §0 | default |
| DO4 | Stage ladder: Stage 0 Intake and scope → Stage 1 Analytical validation → Stage 2 Clinical validation → Stage 3 Deployment readiness review → Stage 4 Post-market monitoring | evidence-gated pipeline shape for clinical AI → execution structure, human gates | §R R5 · prompt_clinical.md §4 | default |
| DO5 | Roles: Data validator · Model analyst · Clinical reviewer · Safety auditor · Release chair; separations builder ≠ battery executor, Model analyst ≠ Clinical reviewer, Release chair ≠ Model analyst | non-circularity axiom applied to people → §4 role table | §R R7 · prompt_clinical.md §4 | default |
| DO6 | Battery: groups A–F = 22 checks | checkable acceptance for this domain → §6 battery | §R R6 · prompt_clinical.md §6 | default |
| DO7 | Verdict vocabulary RELEASE-READY / CONDITIONAL / BLOCKED → done · done-with-pending · blocked | domain-invariant certification format, domain verdict words → §7 | §R R8 · prompt_clinical.md §7 | default |
| DO8 | Knob defaults: k-failures (default 3) · saturation cycles (default 2) · drift window (default 30) days | template defaults instantiated for clinical cadence → execution rules | §R R12 · prompt_clinical.md §4–§5 | default |
| DO9 | Audience and medium: clinical ML team + regulatory affairs; validation dossier medium; experiential criterion = auditability by a non-builder | who consumes the output → report format | §R R10 · prompt_clinical.md §2 | default |
| DO10 | Compact persona extension + 60-rule mapping over nine blocks | §7.6 construction spec applied → compact edition | §R R11 · prompt_clinical_small.md | default |
| DO11 | Table row inventories: transfer map 4 rows, bias taxonomy 5 rows, oracle claims 8 rows | domain tables the family carries → §3/§5 tables | §R R13 · prompt_clinical.md §3/§5 | default |
| DO12 | Engagement clock 2026-11-02; all regime as-of dates relative to it | environment date → every "current/in force" judgment | prompt_clinical.md §2 · §R R1 | default |

## Approval packet — complete enumeration of derivations & inferences

| # | Item | Authority class | Carrier | Status |
|---|---|---|---|---|
| AP1 | N-floors N1–N7 inherited verbatim | template-inherited | prompt_clinical.md §0 · §R R3 | TEMPLATE-APPROVED |
| AP2 | Action classes A0–A3 + severity S1–S4 | template-inherited | prompt_clinical.md §1 · §R R3 | TEMPLATE-APPROVED |
| AP3 | Precedence ladder order | template-inherited | prompt_clinical.md §1 · §R R2 | TEMPLATE-APPROVED |
| AP4 | Certification statement format (five parts, domain-invariant) | template-inherited | prompt_clinical.md §7 · §R R8 | TEMPLATE-APPROVED |
| AP5 | Core artifacts: goal ledger, register, evidence trace, RESUME | template-inherited | prompt_clinical.md §2 · §R R1 | TEMPLATE-APPROVED |
| AP6 | Domain selection and family name (DO1) | domain-inferred [O] | §R R1 · matrix §0 | PENDING |
| AP7 | Preference triple and verdict composition (DO2) | domain-inferred [O] | §R R2 · prompt_clinical.md §6 | PENDING |
| AP8 | D-floors D1–D6 (DO3) — SL-D fill | slot-fill | §R R3 · prompt_clinical.md §0 | PENDING |
| AP9 | Profile: regimes, harm channels, oracles, reserved decisions, audience, dials (DO9/DO12) — SL-PROF fill | slot-fill | §R R4/R9 · prompt_clinical.md §2 | PENDING |
| AP10 | Stage ladder (DO4) — SL-PIPE fill | slot-fill | §R R5 · prompt_clinical.md §4 | PENDING |
| AP11 | Roles and separations (DO5) — SL-ROLE fill | slot-fill | §R R7 · prompt_clinical.md §4 | PENDING |
| AP12 | Battery groups and checks (DO6) — SL-BATT fill | slot-fill | §R R6 · prompt_clinical.md §6 | PENDING |
| AP13 | Verdict vocabulary (DO7) — SL-VERD fill | slot-fill | §R R8 · prompt_clinical.md §7 | PENDING |
| AP14 | Domain artifacts (data ledger, trial registry) — SL-ART fill | slot-fill | §R R1 · prompt_clinical.md §2 | PENDING |
| AP15 | Transfer map, bias taxonomy, statistical discipline — SL-MAP/SL-BIAS/SL-STAT fills (DO11) | slot-fill | §R R13 · prompt_clinical.md §3/§5 | PENDING |
| AP16 | Report format — SL-RPT fill | slot-fill | §R R10 · prompt_clinical.md §7 | PENDING |
| AP17 | Knob defaults (DO8) | domain-inferred [O] | §R R12 · prompt_clinical.md §4 | PENDING |
| AP18 | Deliverable set and gate iteration per DL1–DL4 | directive-implementation | matrix §F · all deliverables | PENDING |

## Approval state

- 2026-11-02: packet presented (18 rows); awaiting owner replies. No item carries APPROVED status:
  no owner sign-off has been received. Template-inherited items are TEMPLATE-APPROVED (shipped with
  the template version); every derived item stays PENDING and keeps its [O] marker where applicable.

## Decision log (optional; agent-optimized — policy in the derivation document §7)

| Date | Entries | Event |
|---|---|---|
| 2026-11-02 | DL1–DL4, DO1–DO12, AP1–AP18 | Derivation opened; decisions file materialized from §7.5 skeleton per task DL2 (DOC-GAP-1); all domain values best-judgment DERIVED [O]; task brief directives logged USER-SET |
| 2026-11-02 | AP1–AP18 | Packet presented; derived items PENDING; register materialized per task DL1 (DOC-GAP-2; deviation recorded in matrix §F) |
```

---
