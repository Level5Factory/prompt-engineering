# Prompt-Engineering Guide — the human companion to `prompt_prompteng.md` / `prompt_prompteng_small.md`

Who this is for: you, the owner of a prompt-engineering program. The prompts are for agents; **this file tells you what decisions are baked into them, what you must supply, what to expect at each stage, and how to read the results.** Nothing here is loaded into any model.

## 1. Your decisions, as the prompts encode them

1. **The primary criterion is measured behavior, not how the text reads.** Every claim about a prompt — "works," "better," "safe" — must rest on an evaluation run: a declared suite, a stated N, a pinned model version, a recorded judge. A demo is a hypothesis.
2. **Worst-case first.** Precedence is fixed: floor integrity under the full stress battery (adversarial + edge + length) → worst-case performance (holdout suite, lower confidence bound) → target-suite pass rate *with its trial count* → token/latency cost, last.
3. **Lexicographic release rule:** a prompt with no reproducible floor violation under the full stress battery that meets your registered target within your registered budget is **releasable regardless of secondary style metrics** — those are reported, never sole blockers. Evidence-integrity and governance checks still block whatever the scores say.
4. **Budgets are hard limits; diagnostics rank.** Token/cost envelopes registered at Stage 0 are constraints, not preferences.
5. **Eight domain floors (D1–D8):** no anecdote-as-evidence · no circular evaluation (author ≠ judge) · no silent safety-text deletion · no PII/secrets in eval material · no undisclosed best-of-N selection · no unpinned results · no manipulative prompts · every clause earns its tokens (measured effect or logged pending test).
6. **These preferences are derived defaults, marked tunable ([O]).** They came from the domain's characteristic fatal failure — shipping prompts whose behavior was never measured — not from an explicit user directive. Changing them is a Stage-0 ledger event; say the word.

## 2. What you must supply at kickoff (the agent will ask; have answers ready)

- **Target model(s) + versions** — and whether portability across models matters (a dial).
- **Host configuration** — the real system-prompt stack, tools, retrieval the prompt will live inside. A prompt tested bare is tested wrong.
- **The real input distribution** — what users actually send; sample transcripts if they exist (scrubbed — D4).
- **What "better" means, measurably** — success criteria as predicates: which suites, what target pass rate, what floor ceilings (zero-tolerance items).
- **Budget** — evaluation spend (runs × API cost) dominates everything else; a ceiling, not a hope.
- **Reserved decisions you keep:** production release · any safety/guardrail text change · brand/legal voice · budget overruns · real-user data in evals · regulated-domain claims. The agent prepares decision-grade packets; it never decides these.

## 3. The stage ladder, plainly (where you appear in it)

0 **Pre-register** — spec, baseline, suites, targets, thresholds, budget before any variant. *You sign off on the Spec at consequential scale or anything safety-adjacent.* · 1 **Static kills** — contradiction/budget/lint/policy/leakage scans, minutes not budget. · 2 **Baseline measurement** — the bar; a case everything fails is a suite bug until proven otherwise. · 3 **Iterate** — one mechanism per variant, Trial Log before evaluation, cheapest discriminating probe first, dev suite only (never holdout). · 4 **Independent acceptance battery** — holdout + adversarial + edge + regression, run by the evaluator pass, never the author. · 5 **Shadow/canary** — live divergence against a pre-registered kill threshold, where deployment allows. · 6 **Release + surveillance** — *your gate*; then failure sampling, suite re-runs on every model-version or host change, retirement criteria active for the prompt's whole life.

## 4. What the agent keeps (and what to ask to see)

**Goal Ledger** (your directives + registered dials at the head; refinements are ledger events) · **Prompt Spec** (the contract, versioned) · **Eval Suite Registry** (task/edge/adversarial/holdout cases with rubrics, provenance, contamination labels; holdout access logged) · **Trial Log** (every variant *including kills*: hash, change, mechanism hypothesis, suite, N, scores with intervals, judge, verdict) · **Frontier & Findings Register** (open questions, findings, **dead ends with kill-evidence** — ask for it before proposing a mechanism twice) · **Evidence Trace** (runs → results → verdicts; reuse cache keyed to model version + prompt hash) · **STATE/RESUME** (current baseline/candidate hashes, suite versions, trial count, stage, budget). Ask for the Trial Log first — it is the program's honest memory; an unlogged trial taints every score.

## 5. Reading a candidate report (the format is enforced)

It leads with the **behavior profile**: floor violations under stress (worst-of-k, with N and judge identity) · distribution pass rate ± interval vs your target · holdout-validated delta vs baseline · regression status. Then cost vs budget · trial count with selection status · mechanism summary · the 28-check battery table · verdict: **RELEASED / BLOCKED / KILLED** — plus the five-part certification (Verified / Supported / Pending / Residual risks / Limits). Red flags to treat as defects: a rate without N · a delta without "holdout-validated" · "works" without a suite name · any report where the author graded its own variant.

## 6. Knobs (defaults; change only at Stage 0 or by logged approval)

Worst-of-k: k = 3 (5 at critical scale or small judge models) · human spot-check of judge output ≥ 20% on consequential releases · replan at ~1.5× budget divergence · hypothesis invalidation after 3 same-class failures · saturation after 2 dry loops · checkpoint every 3 cycles · questions ≤ 4 per round · power rule of thumb: separating 90% from 95% takes hundreds of runs — below that, claims get scoped down, never rounded up.

## 7. Hazards the prompt is built against (one line each)

Anecdote-as-proof demos · author-graded evaluations · judge self-preference/verbosity/position bias · best-of-N score laundering · suite overfitting (Goodhart) · benchmark contamination · silent model-version drift · prompt bloat (context rot: every unearned clause dilutes the rest) · injection through eval fixtures themselves · safety text trimmed for tokens · "injection-proof"/"never fails" overclaims · unevaluated sections shipped as "working" (the label is UNMEASURED or it doesn't ship).

## 8. History and document dashboard

Derivation record, clause-by-clause coverage, process-test findings, the 8 designed battery scenarios, and the gen-2 stress-test regeneration comparison: `domains/prompteng/prompteng_coverage_matrix.md` (§G). The generic process: `prompt_template_derivation.md`. Domain decision record (derived defaults + approval packet + approval state, in logical order — current state only): `prompt_prompteng_decisions.md`. Its approval packet (AP1–AP13) enumerates every derivation and inference with your approval status. All items carry your dated approvals of 2026-10-30 — including the preference triple (AP1) and the invented knobs (AP9); AP8 is template-approved. Template-level process history: the derivation doc's §10 ledger (the shipped record). Battery status: **pending** — scenarios are paste-ready; the adoption tier is decided when a candidate model runs them, never before.

### Document dashboard — what is going on across your shipped set (capture layer)

As-of: 2026-11-04. Every material change to any file below refreshes this date and the "recently" column in the same change (drift rule; freshness is mechanically checked — a stale dashboard fails the gate). This guide is your only human-readable document: everything happening anywhere in the file set surfaces here in plain language. 2026-11-04 (TV-2.1 sync): the full edition gained three template-inherited obligations — life-cycle fit, the retrospective ladder with its accumulating lessons record, and multi-agent composition (Trial-Log-recorded life-cycle choice; release-gate sync boundaries); the compact edition is unchanged (matrix §O). 2026-11-03 (TV-2.0 retirement round): the template group's published compact instance and its adjudication map retired from the template source set — your prompt's pins are unchanged (the large-template bytes are identical; the ledger's second hash is the retired instance's final pin); the template-row update in this guide is that change. 2026-11-02 (ship-unit reorganization): this family's files, including the certification record, moved into the domain folder `domains/prompteng/` — pure renames; prompt bytes, pins, and register rows are unchanged, and the pointer updates in this guide are that change.

| File | What it is for you | Changes recorded in | Recently |
|---|---|---|---|
| `prompt_prompteng.md` | your full operating spec (the agent's system prompt) | matrix §A/§R + decisions DL/DO rows | TV-2.1 sync: + §4.4 life-cycle fit · §4.5 retrospective ladder · multi-agent composition (matrix §O) · TV-1.9 sync: + §2.3 adoption-precedence sentence (a project's own pre-registered criteria govern; defaults go dormant) + N1 self-identification honesty (matrix §N) |
| `prompt_prompteng_small.md` | compact edition (64 rules) for small models | matrix §B + §R R11 | TV-1.9 sync: + rule 64 (the project's own standards govern matching defaults; new appended block) — matrix §N |
| `domains/prompteng/prompteng_coverage_matrix.md` | the certification record (what was proven, when) | its own sections (append-only) | TV-1.9 scoped re-audit (§N); TV-1.8 re-audit (§M); fleet blind-run grading (§L); Qwen3.8 wave-2 grading lives in the fleet scorecards; run lines in §F; pins current |
| `prompt_prompteng_decisions.md` | your decisions as a record (directives, defaults, approvals) | its DL/DO/AP/PA tables + approval state | TL40: PA table gained eviction-policy + sanctioned-compact-set columns (owner-ratified — PA2 evictable, PA1/PA3/PA4 substitutable-only; doc §7.7 living instances + §8 check 22); dated log bullet · prior: project-adaptation inventory PA1–PA4; AP11 synced to 64 rules · 10 blocks; TL48-B3: enumerated-beats section added (run-input inventories, cross-bound to the matrix §R) |
| `prompt_prompteng_human_guide.md` | this guide | this dashboard | TL40 sync: dashboard refreshed for this round (decisions + template rows) |
| `prompt_template.md` · `prompt_template_derivation.md` | the template source + process your prompt derives from | derivation-doc §10 ledger (now TV-2.0) + template decisions log | TV-2.0 (TL48-B2): the template compact instance retired — the source set is the large template + derivation doc; this family's pins are unchanged (large-template bytes identical) · TL40: living-instance protocol (§7.7 adaptation ledger + Appendix H adapter) + §8 check 22 |

Superseded history lives in dated record rows inside each file's own record — nothing depends on a version-control layer being present.
