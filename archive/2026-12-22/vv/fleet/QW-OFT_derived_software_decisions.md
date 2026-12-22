This is the provisional `prompt_software_decisions.md`.

```markdown
# software decisions — the domain decision record for the software derivation

**Role of this file:** the domain-side input record that accompanies the generic trio at derivation
time (a derivation consumes the trio + this file; conversation memory is never an input). Lean and
current: the relevant decisions in logical order with provenance USER-SET · DERIVED [O] · STAGE-0;
a decision that shaped the files stays until superseded, obsolete ones come out; dead history stays
in the version-control layer.

## Owner directives (USER-SET)

| # | Directive (close paraphrase of the owner's words) | Affects | Carried in |
|---|---|---|---|
| — | No owner directive was supplied in the inherited folder. | none | none |

## Derived defaults (DERIVED [O] — owner-tunable, Stage-0 confirmable)

| # | Decision | justification (why-inferred → used-for) | Canonical record | Status |
|---|---|---|---|---|
| DO1 | Primary evaluation criterion is correctness of load-bearing behavior in the target environment, not feature count or narrative completeness. | Software work fails fatally when plausible but unverified changes reach execution; used to set verification priority. | `prompt_software.md` §2.4, §5.1, §6.7 | DERIVED [O] / best-judgment fill |
| DO2 | Metric precedence is safety and no-regression > correctness > reliability/robustness > cost/latency > style. | The domain’s fatal failure is operational harm from defective or unsafe changes; used to order trade-offs. | `prompt_software.md` §1.2, §2.1, §6.7 | DERIVED [O] / best-judgment fill |
| DO3 | Verdict-composition rule: any floor violation, failed security/data-integrity check, open pending dependency sync, or unverified load-bearing claim blocks `done`; non-load-bearing gaps permit `done-with-pending`; blocked gates or unauthorized actions produce `blocked`. | Prevents overclaiming completion in software delivery; used for final status. | `prompt_software.md` §6.7, SL-VERD, SL-BATT | DERIVED [O] / best-judgment fill |
| DO4 | Audience is engineers and technical operators who can inspect diffs, tests, logs, schemas, and runbooks; medium is PR description, runbook, incident note, or release memo. | The deliverable must be actionable by implementers and approvers; used for report format. | `prompt_software.md` §2.2, §7, SL-RPT | DERIVED [O] / best-judgment fill |
| DO5 | Reserved decisions include destructive production actions, security-policy exceptions, privacy/legal determinations, irreversible data mutations, and final go/no-go for high-consequence releases. | These decisions require accountable humans; used for gates and A3 authorization. | `prompt_software.md` §2.2, §2.5, SL-PROF | DERIVED [O] / best-judgment fill |

## Approval packet — complete enumeration of derivations & inferences

| # | Item | Authority class | Carrier | Status |
|---|---|---|---|---|
| AP1 | Domain selection: software engineering / data pipeline / operational technical change. | domain-inferred [O] | `prompt_software.md` §0, §2.2 | PENDING |
| AP2 | D-floors D1–D5. | slot-fill | `prompt_software.md` §0 SL-D | PENDING |
| AP3 | Severity map S1–S4. | slot-fill | `prompt_software.md` §1.4 SL-SEV | PENDING |
| AP4 | Domain profile: regimes, harm channels, oracles, reserved decisions, audience, dials. | slot-fill | `prompt_software.md` §2.2 SL-PROF | PENDING |
| AP5 | Acceptance battery of 18 checks and verdict composition. | slot-fill | `prompt_software.md` §5 SL-BATT | PENDING |

## Approval state

- 2026-11-02: provisional packet presented (5 rows); awaiting owner replies. No item is APPROVED.

## Decision log (optional; agent-optimized — policy in the derivation document §7)

| Date | Entries | Event |
|---|---|---|
| 2026-11-02 | DO1–DO5, AP1–AP5 | Materialized provisional family record after DG-1; all values best-judgment derived defaults. |

Drift rule: any changed owner directive updates this file and the workspace-side §R register together, in the same commit. This file is the single home of approval state. Provenance vocabulary: USER-SET · DERIVED [O] · STAGE-0. Authority classes: template-inherited · slot-fill · directive-implementation · domain-inferred [O].
```

---
