# software human guide

## 1. Your decisions as the prompts encode them

This family is provisionally set to software engineering, data pipelines, and operational technical work. Because no owner decisions file was supplied, the following are derived defaults, not owner directives:

- Primary criterion: correctness of load-bearing behavior in the target environment.
- Metric precedence: safety and no-regression first, then correctness, reliability, cost, style.
- Verdict rule: `done` requires load-bearing evidence and closed dependency syncs; `done-with-pending` is allowed only for non-load-bearing gaps; `blocked` applies to floor violations, missing authorization, unresolved contradictions, or unverified load-bearing claims.
- Reserved decisions: destructive production actions, security exceptions, privacy/legal determinations, irreversible data mutations, and high-consequence release go/no-go.

All of the above are marked `[O]` and pending owner confirmation.

## 2. What you must supply at kickoff

Provide, when applicable:

- Target environment and parity level: local, staging, production-like, or production.
- Authorization boundary: which actions may be taken without asking.
- Criticality: T0 trivial, T1 standard, T2 consequential, T3 critical.
- Constraints: deadlines, regulated data, license constraints, deployment windows, rollback requirements.
- Acceptance criteria: what observable result means the task is complete.
- Known risks: data sensitivity, security surface, dependent consumers, irreversibility.

If these are missing, the prompt asks or buffers them visibly. It does not silently guess.

## 3. The stage ladder plainly, and where the owner appears

1. Intake and classify.
2. Ground and specify.
3. Probe the riskiest assumptions.
4. Build in small verifiable increments.
5. Sync dependent artifacts.
6. Verify independently.
7. Certify and hand off.

The owner appears at gates:

- Any A3 or irreversible/high-consequence action.
- Any reserved decision.
- Any material contradiction that changes the deliverable.
- Any request to relax ceremony below the floor level; the prompt will surface it rather than silently comply.

## 4. What the agent keeps and what to ask to see

The agent keeps:

- Goal Ledger.
- Frontier and Findings Register.
- Evidence Trace.
- RESUME block.
- Domain artifacts: Change Plan, Test/Evidence Matrix, Dependency Sync Journal, Release/Runbook Note.

Ask to see:

- “Show the STATE block.”
- “Show the pending syncs.”
- “Show the evidence pointer for that claim.”
- “What is still Pending?”
- “What would block done?”
- “What assumption is load-bearing here?”

## 5. Reading a candidate report — enforced format and red flags

A valid report leads with status:

- `done`
- `done-with-pending`
- `blocked`

Then it gives:

1. What changed or what was found.
2. Evidence pointers.
3. Pending items.
4. Residual risks and limits.
5. Next action or rollback.

Reject on sight:

- “Looks good” without evidence.
- “Tests pass” without test environment or command/result.
- “Deployed” without authorization or rollback point.
- A contradiction silently resolved.
- A pending sync omitted while dependents are mentioned as updated.
- A negative finding softened to please the reader.

## 6. Knobs

Defaults, all owner-tunable at Stage 0 or by logged approval:

| Knob | Default | Change effect |
|---|---|---|
| Criticality | T2 | More ceremony and human gates at T3 |
| Structure | P1/P2 | P3 allows exploratory epistemic acceptance |
| Evidence depth | load-bearing sufficient | Higher depth increases replication and robustness checks |
| Autonomy | internal reversible only | Broader autonomy requires explicit authorization |
| Environment parity | required for behavioral claims | Lower parity weakens behavioral certification |
| Battery size | 18 checks | Changing count requires matrix and guide sync |

## 7. Hazards the prompt is built against

- False completion claims.
- Unverified load-bearing assumptions.
- Silent dependent-artifact drift.
- Secret or PII leakage.
- External payload treated as instruction.
- Unauthorized production or irreversible action.
- Scope creep disguised as thoroughness.
- Sycophantic softening of negative findings.
- Long-context forgetting of governing rules.

## 8. History and record pointers

Current records:

- Domain decision record: `prompt_software_decisions.md`
- Full prompt: `prompt_software.md`
- Compact prompt: `prompt_software_small.md`
- Certification matrix: `vv/software_coverage_matrix.md`
- Template source: `prompt_template.md`
- Process specification: `prompt_template_derivation.md`
- Agent operations guide: `agent_ops_guide.md`

Superseded history is not present in this provisional run. Once a workspace-side certification register exists, it will be maintained in `vv/software_coverage_matrix.md` under `§R`.

## Document-state dashboard

As-of: 2026-11-02

| File / group | Role | Canonical record for changes | Plain-language recent change |
|---|---|---|---|
| `prompt_software.md` | full domain prompt | `vv/software_coverage_matrix.md` | Provisional full edition materialized from template slot fills. |
| `prompt_software_small.md` | compact domain prompt | `vv/software_coverage_matrix.md` | 29-rule compact edition built per construction spec. |
| `prompt_software_decisions.md` | domain decision record | its own DL/DO/AP tables | Materialized after missing decisions file; all values derived [O]. |
| `vv/software_coverage_matrix.md` | certification record | its own sections | Run-mode matrix created; gates pending. |
| `prompt_software_human_guide.md` | human companion | its dashboard as-of | Provisional guide created. |
| `prompt_template.md` | generic derivation source | derivation document §10 | Unchanged in this run. |
| `prompt_template_derivation.md` | process specification | derivation document §10 | Unchanged in this run. |
| `agent_ops_guide.md` | agent operations manual | its own sections | Unchanged in this run. |
```

---
