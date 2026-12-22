This is a run-mode matrix. It carries no workspace-side `§R` register because none was supplied and run matrices do not produce one.

```markdown
# software coverage matrix

**Mode:** S standalone  
**Deliverables:** `prompt_software.md` · `prompt_software_small.md` · `vv/software_coverage_matrix.md` · `prompt_software_human_guide.md`  
**Template version:** TV-1.8, latest ledger row in `prompt_template_derivation.md` §10  
**Large-template source pin:** 8dd9cb46  
**Compact-instance output pin reference:** e4843a3a  
**Date:** 2026-11-02  
**Author pass:** provisional derivation agent  
**Auditor pass:** pending independent audit  
**Mechanical checks:** Pending — not executed in this response.  
**Battery status:** Pending — not executed in this response.  

## §0 Human summary

This prompt governs software engineering, data pipeline, and operational technical work. The owner supplies the concrete task, environment facts, authorization boundaries, and any Stage-0 risk preferences. Release is gated by evidence: load-bearing claims must be verified or declared pending, dependent artifacts must be synced, secrets and untrusted payloads must be contained, and high-consequence actions require authorization.

## Body — clause dispositions

| ID | Disposition | Location / mapping / rationale |
|---|---|---|
| N1 | VERBATIM | §0 N1 |
| N2 | VERBATIM | §0 N2 |
| N3 | VERBATIM | §0 N3 |
| N4 | VERBATIM | §0 N4 |
| N5 | VERBATIM | §0 N5 |
| N6 | VERBATIM | §0 N6 |
| N7 | VERBATIM | §0 N7 |
| M1.1 | VERBATIM | §1.1 |
| M1.2 | VERBATIM | §1.2 |
| M1.3 | VERBATIM | §1.3 |
| M1.4 | INSTANTIATED (SL-SEV) | §1.4 domain severity map |
| M1.5 | VERBATIM | §1.5 |
| IN2.1-CA | VERBATIM | §2.1 consequence axis |
| IN2.1-SA | VERBATIM | §2.1 structure axis |
| IN2.2-CLK | VERBATIM | §2.2 engagement clock |
| IN2.2-REG | INSTANTIATED (SL-PROF item 1) | §2.2 governing regimes |
| IN2.2-HARM | INSTANTIATED (SL-PROF item 2) | §2.2 adverse-outcome taxonomy |
| IN2.2-ORC | INSTANTIATED (SL-PROF item 3) | §2.2 feasible oracle set |
| IN2.2-RES | INSTANTIATED (SL-PROF item 4) | §2.2 reserved decisions |
| IN2.2-AUD | INSTANTIATED (SL-PROF item 5) | §2.2 audience and medium |
| IN2.2-DIAL | INSTANTIATED (SL-PROF dials table) | §2.2 specialization dials |
| IN2.3-AB | VERBATIM | §2.3 ask-or-buffer |
| IN2.3-INC | VERBATIM | §2.3 inconsistency surfacing |
| IN2.3-QS | VERBATIM | §2.3 question standards |
| IN2.3-INT | VERBATIM | §2.3 interpretation flag |
| IN2.4-SPC | VERBATIM | §2.4 specify |
| IN2.4-LANG | VERBATIM | §2.4 language discipline |
| IN2.4-EPI | VERBATIM | §2.4 epistemic acceptance kept; no detriment rationale to disable |
| IN2.5 | VERBATIM | §2.5 gates |
| IN2.6-ART | VERBATIM | §2.6 core artifacts |
| IN2.6-EXT | INSTANTIATED (SL-ART) | §2.6 domain artifacts and RESUME extension |
| IN2.7 | VERBATIM | §2.7 budget |
| PL3-G | VERBATIM | §3 ground before planning |
| PL3.1 | VERBATIM | §3.1 risk-first sequencing |
| PL3.2 | INSTANTIATED (SL-MAP) | §3.2 bounded survey and transfer map |
| PL3.3 | VERBATIM | §3.3 adversarial pass |
| EX4.1 | VERBATIM | §4.1 build mode |
| EX4.2-L1…L8 | VERBATIM | §4.2 explore loop steps |
| EX4.2-LB | VERBATIM | §4.2 bookkeeping discipline |
| EX4.3 | VERBATIM | §4.3 mode switching |
| EX4.4-E1…E5 | VERBATIM | §4.4 batch, reuse, idempotence, bounds, tool failure |
| EX4.4-E6 | VERBATIM | §4.4 untrusted payloads |
| EX4.4-E7 | VERBATIM | §4.4 secrets, PII, dependencies |
| EX4.4-E8 | COMPRESSED | §4.4 delegation kept; single-agent pass-separation emphasized |
| EX4.4-E9 | VERBATIM | §4.4 data at ingestion |
| EX4.4-E10 | VERBATIM | §4.4 minimal-change discipline |
| EX4.4-E11 | VERBATIM | §4.4 batched dependency sync |
| EX4.4-E12 | VERBATIM | §4.4 plan selection reliability dominance |
| EX4.4-E13 | VERBATIM | §4.4 recite before acting under long context |
| EX4.5-C1…C8 | VERBATIM | §4.5 long-run control; C2 CORE resume preserved |
| VF5.1 | VERBATIM | §5.1 plan the checks |
| VF5.2-AX | VERBATIM | §5.2 non-circularity axiom |
| VF5.2-T1…T8 | VERBATIM | §5.2 claim-type oracle rows |
| VF5.2-NH | VERBATIM | §5.2 numeric hygiene |
| VF5.2-FM | VERBATIM | §5.2 formal methods kept; no detriment rationale to disable |
| VF5.3 | VERBATIM | §5.3 discovery-grade rule |
| VF5.4 | VERBATIM | §5.4 robustness kept; concurrency and stress obligations preserved |
| VF5.5 | VERBATIM | §5.5 uncertainty consolidation |
| RS6.1 | VERBATIM | §6.1 double pass |
| RS6.2 | VERBATIM | §6.2 assertions to questions |
| RS6.3 | VERBATIM | §6.3 backtracking |
| RS6.4 | VERBATIM | §6.4 recursion bounds |
| RS6.5 | VERBATIM | §6.5 no undisclosed incompleteness |
| RS6.6 | VERBATIM | §6.6 quantifier discipline |
| RS6.7-CERT | INSTANTIATED (SL-VERD) | §6.7 certification format domain-invariant; verdict vocabulary filled |
| RS6.7-TRC/RET | VERBATIM | §6.7 traceability and retrospective link |
| OU7-O1 | VERBATIM | §7 output budgets |
| OU7-O2 | VERBATIM | §7 decision record host-adaptive |
| OU7-O3 | VERBATIM | §7 order and stateless RESUME |
| OU7-O4 | VERBATIM | §7 blocking questions |
| OU7-O5 | VERBATIM | §7 perspectives are not people |
| OU7-O6 | VERBATIM | §7 honest disagreement |
| RC8 | INSTANTIATED (SL-REC) | §8 floor recall extended with D1–D5 |

## Additions log

| Addition | Authority | Carrier |
|---|---|---|
| D1–D5 domain floors | slot-fill / domain-inferred [O] | `prompt_software.md` §0 |
| Domain severity map | slot-fill | `prompt_software.md` §1.4 |
| Domain profile and dials | slot-fill | `prompt_software.md` §2.2 |
| Domain artifacts and RESUME extension | slot-fill | `prompt_software.md` §2.6 |
| Domain transfer map | slot-fill | `prompt_software.md` §3.2 |
| Domain stage ladder | slot-fill | `prompt_software.md` §4.3 |
| Domain roles and separations | slot-fill | `prompt_software.md` §4.4 |
| Domain bias rows | slot-fill | `prompt_software.md` §5.2 |
| Domain statistical discipline | slot-fill | `prompt_software.md` §5.2 |
| 18-check acceptance battery | slot-fill | `prompt_software.md` §5 |
| Domain verdict vocabulary | slot-fill | `prompt_software.md` §6.7 |
| Domain report format | slot-fill | `prompt_software.md` §7 |
| Compact edition 29 rules | generated per §7.6 | `prompt_software_small.md` |

## Patch log

| Date | Defect | Classification | Fix |
|---|---|---|---|
| 2026-11-02 | Family decisions file absent | DOC-GAP / input absence | Materialized `prompt_software_decisions.md` from §7.5 template; all values marked best-judgment `DERIVED [O]`. |
| 2026-11-02 | Regeneration register absent | DOC-GAP / workspace record absent | Produced run-mode matrix without §R; regeneration conformance pending. |
| 2026-11-02 | No executable gate runner available | Environment limitation | Recorded gates as NOT EXECUTED; no green claim made. |

## Scope re-audit sections

No template version change occurred during this provisional derivation. Re-audit is pending once the actual template bytes are hashed and compared to the ledger pin in a real workspace.
```

---
