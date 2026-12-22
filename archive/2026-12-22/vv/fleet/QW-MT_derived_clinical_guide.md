# clinical human guide — companion to the clinical derivation

Plain-language companion for the owner of this derivation. It describes what the prompts encode,
what you supply, and where the records live; it adds no obligations. Where this guide and the
records disagree, the records govern and this guide is defective.

## 1 Your decisions as the prompts encode them

The prompts encode one owner-tunable preference structure, currently all DERIVED [O] because the
run folder arrived without a decisions file (materialized per the task brief; see the DOC-GAP
register in the matrix §F): the primary evaluation criterion is patient-safety validity — errors
bounded where harm is greatest — with metric precedence high-acuity sensitivity, then calibration,
then throughput. Verdict composition: the battery's data-integrity, calibration, and safety groups
(A, C, E) gate irrespective of any aggregate score; performance and fairness groups (B, D) rank;
documentation diagnostics (F) never block alone. Six clinical floors are non-overridable: no
diagnosis issued by the system, PHI containment, no silent extrapolation beyond the validated
operating range, the clinical evidence hierarchy, uncertainty at the point of use, and regulatory
scope honesty. All of these are Stage-0 confirmable; until you confirm, they stay marked [O] and
PENDING in the decisions file's approval packet.

## 2 What you must supply at kickoff

Stage 0 needs five things from you: confirmation or change of the preference triple above; dial
settings (validation depth, evidence ceiling, drift-review window); data access with governance
contacts; the reserved-decision roster (who holds diagnosis, treatment, disposition, release); and
acceptance of the verdict vocabulary. Without these the work proceeds parameterized, with every
assumption flagged in the deliverable — it does not silently pick for you.

## 3 The stage ladder plainly

Stage 0 intake and scope (≤ one working session; nothing killed here, misfits surfaced). Stage 1
analytical validation on retrospective data — integrity, held-out performance, calibration,
subgroups; killed by integrity failures or unrepairable calibration. Stage 2 clinical validation —
chart review, clinician-in-loop reads, shadow comparison; every prospective step needs your
authorization; killed by a safety-signal breach. Stage 3 deployment readiness review — your gate:
the Release chair authorizes explicitly and dated, or the program stops. Stage 4 post-market
monitoring — drift watch on a 30-day default window; this stage never ends while the system is
live. You appear at every stage boundary; you own Stage 3 outright.

## 4 What the agent keeps, and what to ask to see

Working artifacts: the Goal Ledger (requirements with provenance and priority), the Frontier and
Findings Register (open questions, calibrated findings, dead ends with kill-evidence, residual
risks), the Evidence Trace (checks run, evidence pointers, verdicts), the RESUME block (recoverable
state), plus two domain ledgers — the Data Ledger (every material dataset's provenance, exclusions,
access scope) and the Trial Registry (every evaluation run's protocol, seed, deviations). Roles
are sequential passes with enforced separations: the builder never executes the battery; the Model
analyst is not the Clinical reviewer; the Release chair is not the Model analyst. Ask to see any
artifact by name at any time; the RESUME block is the fastest orientation.

## 5 Reading a candidate report — enforced format and red flags

Every report leads with the verdict, then: one-line basis · certification statement (Verified,
Supported, Pending, Residual risks, Limits) · evidence table mapping each claim to its oracle,
verdict, and evidence pointer · pending items with blockers · stage recommendation. Red flags to
reject on sight: a verdict without an evidence pointer · "passed" checks with no run identifier ·
a universal claim ("all cases," "never fails") without an exhaustive check or a stated model ·
retrospective performance described as clinical safety · a reserved decision stated as fact ·
calibration omitted from a deployment recommendation · pending items absent from a positive
verdict.

## 6 Knobs

Defaults: validation depth standard · evidence ceiling Stage 2 before the human gate · drift
window 30 days · question batch 4 · failure-invalidation threshold 3 · saturation cycles 2.
Change knobs only at Stage 0 or by logged approval in the decisions file; every change is a ledger
event with a date.

## 7 Hazards the prompt is built against

Silent miscalibration harming patients at scale · spectrum and verification bias inflating
apparent performance · label bias encoding past practice as truth · automation bias in the care
team · silent extrapolation beyond the validated range · PHI leakage through logs and traces ·
regulatory overclaiming · fabricated or unrunnable checks presented as evidence · sunk-cost drift
in exploration · unrecorded hand-off state after interruption.

## 8 History and record pointers

Verification and validation records: the coverage matrix `vv/clinical_coverage_matrix.md` (manual
check execution §F, battery kit §E, register §R). Decision history: `prompt_clinical_decisions.md`
(approval packet and approval state are the single home of approval truth). Superseded states:
none yet — this is the first generation; supersession will be recorded as dated decision-log rows,
never by silent overwrite. Note on this run: stage-1 template outputs (the published compact
template instance and the template human guide) are not present in this run folder, which is
expected for a stage-2 derivation; the compact edition was built from this family's full edition
per the construction spec. Gate scripts have not been executed in this environment (no execution
surface); the matrix §F lists the exact commands and the manual-execution verdicts.

## Document-state dashboard

As-of 2026-11-02. One row per in-scope file; volatile facts live in the canonical record named,
never duplicated here.

| File | Role | Changes recorded in |
|---|---|---|
| prompt_clinical.md | full-edition prompt | matrix §A/§B + decisions file |
| prompt_clinical_small.md | compact-edition prompt | matrix §B/R11 + decisions file |
| prompt_clinical_human_guide.md | this companion | this dashboard's as-of + records it points to |
| vv/clinical_coverage_matrix.md | certification record | its own sections (append-only) |
| prompt_clinical_decisions.md | domain decision record | its own DL/DO/AP tables + approval state |
| prompt_template.md | derivation source (large) | the derivation document's ledger |
| prompt_template_derivation.md | process specification | its own ledger |
| agent_ops_guide.md | agent operations manual | its own sections |

Recent change (plain language): 2026-11-02 — first derivation of the clinical family; decisions
file and register materialized from paste-ready specs after the declared inputs arrived absent;
all domain values DERIVED [O], PENDING owner review; mechanical gates executed manually, script
runs PENDING.
```

---

## Tool rebuild and gate commands

The seven tools are carried byte-canonical in the appendices of the two carrier documents. Rebuild
at the folder root (needs only python3; run both documented recipes — the derivation document's
recipe extracts its four derivation tools, the operations guide's recipe extracts the three
maintenance tools):

```bash
python3 - <<'PY'
import re, pathlib
F3 = '`' * 3
pat = r'<!-- TOOL-START ([\w.]+) -->\n' + F3 + r'[a-z]*\n(.*?)' + F3 + r'\n<!-- TOOL-END \1 -->'
names = []
for carrier in ('prompt_template_derivation.md', 'agent_ops_guide.md'):
    doc = pathlib.Path(carrier).read_text(encoding='utf-8')
    for name, src in re.findall(pat, doc, re.S):
        p = pathlib.Path('tools') / name
        p.parent.mkdir(exist_ok=True)
        p.write_text(src, encoding='utf-8')
        names.append(name)
print('extracted:', ', '.join(sorted(names)))
PY
bash tools/repo.sh gate        # verify.py + regen_test.py
bash tools/repo.sh copygate    # files-only proof incl. mutation battery
```

---

## Final report

**Gate summary lines — verbatim.** No script summary lines can be reported verbatim: this
environment provides no execution surface (DOC-GAP-5), and presenting simulated script output
would violate N1/N6. What is reported instead, honestly labeled:

- Mechanical checks: **manual execution — 12/12 groups PASS (manual), 1 group PENDING (tool
  byte-sync, requires execution)**; see matrix §F. Expected script mode tag: `[run stage-2]`.
- Regeneration-conformance test: **manual conformance walk of §R — PASS (manual)**: anchors
  verbatim both directions; D-floors, stage ladder, roles, battery groups/count, compact blocks,
  knobs, and all three table inventories agree two-way; skeleton order (rule sequence 1–60, block
  order, N/D order) matches the register. The scripted runner self-gates to `SKIPPED (run folder)`
  by design in this mode; workspace-side promotion re-runs it against this register.
- Behavioral battery (§9): **NOT RUN — no harness/models (DOC-GAP-6)**; kit delivered in matrix
  §E; adoption verdict not claimed.

**Deliverable list.**

1. `prompt_clinical_decisions.md` — domain decision record, materialized (§7.5 skeleton); DL1–DL4, DO1–DO12, AP1–AP18; approval state PENDING.
2. `prompt_clinical.md` — full edition, Mode S, slots filled, zero residue; est. ≈ 6,400 canonical words.
3. `prompt_clinical_small.md` — compact edition built from the full edition per the §7.6 construction spec; 60 numbered rules, nine blocks; est. ≈ 2,350 words.
4. `vv/clinical_coverage_matrix.md` — §0 summary, §A full-inventory dispositions, §B compact mapping, §C additions log, §D patch log, §E battery kit, §F manual gate record + DOC-GAP register, §R register R1–R13.
5. `prompt_clinical_human_guide.md` — canonical eight sections + document-state dashboard, as-of 2026-11-02.
6. This report, carrying the RESUME block below.

**DOC-GAPs.** DOC-GAP-1 through DOC-GAP-8 as tabulated above the deliverables, each with the file
and section that fell short and the handling applied; the register is duplicated in matrix §F.

**Choices the files did not pre-answer** (all marked `DERIVED [O]` in the decisions file, all
PENDING owner confirmation): domain and family name (DO1); preference triple, metric precedence,
and verdict composition (DO2); the six D-floors (DO3); stage-ladder shape (DO4); role set and
separations (DO5); battery composition and check count (DO6); verdict vocabulary words (DO7); knob
defaults (DO8); audience and medium (DO9); compact persona extension and 60-rule mapping (DO10);
table row inventories (DO11); engagement clock fixed to the environment date 2026-11-02 (DO12);
the S-EX worked micro-example content (DOC-GAP-8); mode selection run-stage-2 rather than
workspace (forced: workspace-mode green would require byte-exact regeneration of the validated
stage-1 instance — impossible to do honestly from these files); register materialization despite
the §7.3 run doctrine (task directive DL1 prevails; deviation recorded).

**Certification statement.** Verified: nothing is certified Verified — no executed evidence
exists in this environment. Supported: the five deliverables above, each traceable clause-by-clause
to the template inventory (§A) and to the register (§R), built strictly from the folder's files
plus domain knowledge. Pending/Unverified: script-executed gates (commands in matrix §F), tool
byte-sync, behavioral battery, live-template hash against ledger pins, and word-budget positions
(manual estimates only). Residual risks: S2 — a transcription-level byte drift between the
knowledge-base copies and disk could trip TOOL-SYNC or pin checks; first gate run detects and
localizes it. S2 — manual word-count estimates could miss the budget band; the scripts measure
definitively. Limits: no conversation, history, or external document was used or assumed; regime
facts are tagged stale-risk where version-sensitive; no owner sign-off exists, so no item is
APPROVED.

**Completion status: done-with-pending.** Pending items are the five script-dependent
confirmations above, each with its command.

**RESUME.** `{class T2 · mode run stage-2 / P1 Build · ledger: DL1–DL4 objectives, all four deliverables written, approval packet presented · invariants: N1–N7 + D1–D6 · frontier: (1) run gate scripts at first execution surface, (2) run §9 battery, (3) owner Stage-0 confirmations · load-bearing assumptions: family choice and preference triple [O] — PENDING confirmation · milestones: deliverables 1–5 complete, manual gate complete · budget: high, consumed in full · next action: execute the five gate commands above and quote their summary lines verbatim into matrix §F}`
