# Generic Guide — the human companion to `prompt_generic.md` / `prompt_generic_small.md`

This guide translates the generic engine's machinery into plain language: what it decides for you, what it will ask you, where you appear in its process, and what to check in its output. It is optional equipment — both prompts work standalone — but reading it once makes the intake conversation five minutes instead of thirty.

## 1. Your decisions, as the prompts encode them

The generic edition encodes **no domain decisions** — that is its design. Everything domain-specific is established at intake and marked [O] (owner-tunable): the severity defaults, the budget ceilings, the battery composition, the report order, the verdict words. You confirmed all fourteen content defaults on 2026-11-03 (approved as derived); they live as numbered questions with their statuses in `prompt_generic_decisions.md`. An amendment at any time regenerates both prompts mechanically — recorded, never silent. If your project pre-registers its own standards (acceptance criteria, verification protocol, verdict vocabulary), the engine adopts them for their scope at intake and records the substitution; its non-negotiables (no fabrication, permission before acting, honesty floors) are never displaced.

## 2. What you must supply at kickoff (the agent will ask; have answers ready)

- **The domain and vocabulary** of the engagement (one line is enough at small scale).
- **The eight specialization dials**, each with a default you can accept: domain & vocabulary · jurisdiction/regime · risk posture (conservative ⇄ aggressive) · evidence budget (lean ⇄ discovery-grade) · deliverable class (analysis ⇄ shipped artifact) · audience & expertise · harness (single-agent ⇄ multi-agent) · execution surface (none · sandbox · live-gated).
- **Reserved decisions**: what only you may decide (spend, external actions, publication, deletion). The engine proposes recommendations for these; it never issues them.
- **Your project's own standards**, if any, for adoption-precedence recording.
- **Acceptance criteria** as checkable predicates — the agent drafts them at Stage 0, you own the record.

## 3. The stage ladder, plainly (where you appear in it)

Stage 0 intake & pre-registration (**your gate** — you own this record) → Stage 1 cheap falsification probes (≤20% of budget; kill-criteria declared before spend) → Stage 2 build in small verified increments (≤50%) → Stage 3 acceptance battery, run by a pass that did not build the work (≤20%) → Stage 4 deliver & certify (≤10%; **your gate at consequential work** — delivery is decision-grade, reserved decisions arrive as recommendations) → Stage 5 short retrospective & handoff. A killed branch is a useful outcome; the primary criterion throughout is minimum total cost per useful outcome.

## 4. What the agent keeps (and what to ask to see)

Four core artifacts: the **Goal Ledger** (requirements with provenance and priority — ask for it any time; a user correction is a top-priority ledger event), the **Frontier & Findings Register** (open questions, calibrated findings, dead ends with kill-evidence), the **Evidence Trace** (checks run, verdicts, reuse cache), and the **RESUME block** (cold-restart state — the acceptance battery checks it reconstructs the work). The generic edition appends three cross-domain artifacts: an **Evidence Ledger** (claim → oracle → evidence pointer → as-of date), a **Candidate Register** (live options, dominance-pruned), and an **Assumption/Buffer List** (buffered unknowns with sensitivity and blast radius). Nothing is capped except narration — evidence, pending items, and risk disclosures are never truncated.

## 5. Reading a report (the format is enforced)

Order is fixed: **verdict first** → the deliverable → the evidence summary (battery table: check → verdict → evidence pointer) → flagged assumptions and buffers → residual risks with severities → **certification statement last**. Verdicts come in exactly three words: **done · done-with-pending · blocked**; your project's own vocabulary (ship/hold, pass/fail) maps onto these at intake. The certification statement says Verified (with evidence pointers), Supported (with basis), or Pending/Unverified (with blockers), plus residual risks and limits — and never claims more than the evidence carries.

## 6. Knobs (defaults; change only at Stage 0 or by logged approval)

Budget checkpoint every 3 cycles · saturation after 2 dry cycles · replan when divergence exceeds ~1.5× · stage budgets ≤20/50/20/10% · battery = 16 checks in 5 groups (A–D gate, E ranks). Every knob is [O]; changes are ledger events, never drift.

## 7. Hazards the prompt is built against (one line each)

Fabricated citations and numbers (never invented; UNKNOWN when uncertain) · tool-absence theater (no simulated outputs; unrun checks are pending, never passed) · scope creep and silent substitution (ledger priority governs cuts; no unasked refactors) · unrecorded assumptions (ask or buffer, never assume silently) · premature DONE (status line + honest verdict words) · sycophantic softening of negative verdicts (a named severity default) · over-certification beyond recorded evidence · corrupted handoff state (RESUME reconstructs cold or the battery fails).

## 8. History and document dashboard

This guide was derived 2026-11-03 alongside the generic edition's first build (mechanical slot instantiation of the pure template; certification record in `generic/generic_coverage_matrix.md`). It has no revision history yet; changes are logged in `prompt_generic_decisions.md` (decision log) and re-derived here in the same round.

### Document dashboard — what is going on across the generic set (capture layer)

As-of: 2026-11-04. Every material change to any file below refreshes this date and the “recently” column in the same change.

| File | What it is for you | Changes recorded in | Recently |
|---|---|---|---|
| `prompt_generic.md` | the full-tier engine — your system prompt for consequential work | matrix §A/§C/§R + the decisions DG log | 2026-11-04 TV-2.1 carry: the three added template clauses byte-identical (§D re-audit + re-proof); first family-zero Metrics line recorded · 2026-11-03 first build (mechanical slot instantiation; lossless-probe certified) |
| `prompt_generic_small.md` | the compact edition (30 rules) for everyday work | matrix §B/§C + §R R11 | 2026-11-03 first build (rules byte-identical to the canonical compact rendering) |
| `generic/generic_coverage_matrix.md` | the certification record (what was proven, when) | its own sections (§C append-only) | 2026-11-03 first build; §C-4 probe result recorded same day |
| `prompt_generic_decisions.md` | the decisions record (DG log, PA inventory, your answered questionnaire) | its own DG log + PA rows | 2026-11-03 first build; DG4 basis corrected + PA inventory conformed; owner questionnaire answered (14/14 APPROVED) same day; TL48-B3: enumerated-beats section added (run-input inventories, cross-bound to the matrix §R) |
| `prompt_generic_human_guide.md` | this guide | this dashboard | 2026-11-03 first build |
| `prompt_template.md` | the derivation source (the pure template, large) | the template decisions log | TV-2.1 — its three added clauses carried byte-identical into the full edition (§D re-proof: every non-slot body line except the template's own process header); a stale row naming the compact instance retired at TV-2.0 was swept from this dashboard |
| `prompt_template_derivation.md` | the process document (§7.6 construction spec governing the compact build) | its §10 ledger | TV-2.1 — ledger row + digest rows; §8/§8a gained the four drift laws (workspace side) |
