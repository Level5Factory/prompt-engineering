# Quant Guide — the human companion to `prompt_quant.md` / `prompt_quant_small.md`

Who this is for: you. The prompts are for agents; **this file tells you what decisions are inside them, what you must supply, what to expect at each stage, and how to read what the agent hands back.** Nothing here is loaded into any model. Use `prompt_quant.md` with strong models; `prompt_quant_small.md` (same rules, plain wording) with small ones plus code-level guardrails.

## 1. Your decisions, as the prompts encode them

1. **Drawdown is the risk that matters** — sizable or prolonged. Every strategy is judged against drawdown limits you register in advance (max depth, max duration, capital floor, deleverage trigger).
2. **Ruin = breaching those limits**, and the primary test is **Monte Carlo simulation**: thousands of simulated market paths (block-resampled, fat-tailed, parameter-uncertain, adversarially worsened) estimating P(ruin) and the drawdown depth/duration distributions, with error bars. Backtests are inputs and diagnostics, never the verdict; simulation outranks backtesting.
3. **Metric precedence, fixed:** risk of ruin → Calmar/MAR → Omega & Kappa Three → Sortino → Sharpe (least trusted). Volatility/benchmark numbers are informational.
4. **Lexicographic acceptance:** a strategy that stays inside your limits under the entire extreme-case suite *and* meets your registered return target is acceptable whatever the intermediate ratios say — but data-integrity, out-of-sample validity, overfitting, and cost checks gate regardless. Ratios rank diagnostics; they never excuse dishonest inputs.
5. **Nothing touches real money without your explicit, per-action approval.** Pilots carry an automatic kill-switch you authorize once at gate time.
6. **Every test is logged, including kills** — the trial count feeds the statistical corrections; hidden trials are an integrity fault, not a shortcut.

## 2. What you must supply at kickoff (the agent will ask; have answers ready)

- **Dials:** frequency/horizon · asset class · long-only/long-short/neutral · capacity target · execution access (simulation-only / sandbox / live-gated).
- **Drawdown limits:** max depth %, max duration (days/months under water).
- **Ruin definition:** capital floor (fraction of peak), margin/deleverage triggers if leveraged.
- **Return target:** net of costs, over what horizon (this is the "high rate of return" bar of rule 4 above).
- **Data inventory & access, compute budget,** and whether the program improves existing strategies or discovers new ones.
All of these are pre-registered at Stage 0 and **cannot be moved later without your logged approval** — that protection is rule D6 inside the prompt.

## 3. The stage ladder, plainly (where you appear in it)

0 **Pre-register** — story, falsification thresholds, ruin definition, simulation protocol, legal screen. No data touched before this exists. · 1 **Cheap kills** — data availability, cost floor (kills if realistic costs plausibly eat ~half the gross edge), capacity, statistical power, analytic ruin pre-filter. · 2 **In-sample build** — training split only; every variant logged. · 3 **Validation battery** — 31 checks run by a pass independent of the builder; verdicts KILLED / BLOCKED / GRADUATED. · 4 **Paper trading** — sandbox, conservative fills, live-vs-simulated-envelope divergence tracked with a pre-registered kill threshold. · 5 **Pilot — your gate** — you receive a decision packet (evidence, uncertainty, micro-size plan, kill-switch, loss limits, monitoring, retire criteria); you decide. · 6 **Scale & surveillance** — capacity/decay monitoring, periodic ruin-suite reruns on live data; drift beyond the validated envelope trips the pre-authorized kill-switch.

## 4. What the agent keeps (and what to ask to see)

Goal Ledger (your directives + requirements) · Frontier & Findings Register (open questions, findings, **dead ends with kill-evidence**, surprises) · Evidence Trace · RESUME block (interruption recovery) · Data Ledger (sources, licenses, as-of dates, cleaning log) · **Trial & Experiment Registry** (every test incl. kills — ask for the running count; it feeds every deflated statistic) · Strategy Candidate File (mechanism story, full parameters, battery results, **ruin profile**, stage, kill criteria). In multi-agent setups eight roles exist (Lead, Data Steward, Strategist, Skeptic/Auditor, ML, Microstructure/Execution, Risk, Ops/Compliance) with mandatory builder/auditor separation; single-agent runs collapse them into separate passes — the separation never disappears.

## 5. Reading a candidate report (the format is enforced)

It leads with the **ruin profile**: P(ruin) ± error bars, drawdown depth/duration distributions vs your limits, worst simulated paths. Then return vs your target, then ratios in your precedence order, mechanism story, battery verdict table with evidence pointers, and the five-part certification (Verified / Supported / Pending / Residual risks / Limits). **Red flags to reject on sight:** any performance number without cost status, trial count, and in/out-of-sample label · a request to move a threshold or limit ("it barely failed") · a smooth equity curve with recovery/martingale sizing or unhedged premium selling · "the backtest is excellent, let's go live" · simulation claims without error bars or path counts.

## 6. Knobs (defaults; change only at Stage 0 or by logged approval)

Cost-kill at ~50% of gross edge · stress overlays 1.5×/2× volatility + fatter tails + crisis oversampling + stressed costs · sizing variants 0.5×/1×/1.5× simulated · MC percentiles reported at 95th/99th · battery ceilings and α pre-registered · exploration: checkpoint every 3 cycles, saturation after 2 dry cycles, hypothesis invalidation after 3 same-class failures · replan at ~1.5× budget divergence.

## 7. Hazards the prompt is built against (one line each)

Look-ahead (future data sneaking into features) · survivorship (dead assets missing) · data snooping/overfitting (trial count → deflated statistics, walk-forward, PBO) · cost blindness (gross-edge illusions) · regime luck (benign-window backtests) · tail understatement (Gaussian comfort) · **simulation complacency** (i.i.d. Monte Carlo that understates ruin — a FAIL-grade method by rule) · backtest–live gap (optimistic fills) · metric gaming · drawdown-history complacency (quiet past ≠ safe future).

## 8. History and document dashboard

Coverage proof, battery scenarios, and the gen-1→gen-2 comparison: `domains/quant/quant_coverage_matrix.md` (§A–§I). Design reasoning is embedded where it is used: the method anchors and their literature citations live in the prompt itself (§5.4), and the certification record (`domains/quant/quant_coverage_matrix.md`) carries the full derivation audit trail. Nothing needed to operate the prompt lives outside the shipped set. Domain decision record (owner directives + derived defaults + approval packet, in logical order — current state only): `prompt_quant_decisions.md`. Its approval packet (AP1–AP14) enumerates every derivation and inference with your approval status. All items carry your dated approvals of 2026-10-30 (AP1/AP2 owner-stated; AP9 template-approved; the rest APPROVED by questionnaire reply). This guide is the only human reading required for the quant program.

### Document dashboard — what is going on across your shipped set (capture layer)

As-of: 2026-11-04. Every material change to any file below refreshes this date and the "recently" column in the same change (drift rule; freshness is mechanically checked — a stale dashboard fails the gate). This guide is your only human-readable document: everything happening anywhere in the file set surfaces here in plain language. 2026-11-04 (TV-2.1 sync): the full edition gained three template-inherited obligations — life-cycle fit, the retrospective ladder with its accumulating lessons record, and multi-agent composition (Register-recorded life-cycle choice; stage-gate sync boundaries); the compact edition is unchanged (matrix §Q). 2026-11-03 (TV-2.0 retirement round): the template group's published compact instance and its adjudication map retired from the template source set — your prompt's pins are unchanged (the large-template bytes are identical; the ledger's second hash is the retired instance's final pin); the template-row update in this guide is that change. 2026-11-02 (ship-unit reorganization): this family's files, including the certification record, moved into the domain folder `domains/quant/` — pure renames; prompt bytes, pins, and register rows are unchanged, and the pointer updates in this guide are that change.

| File | What it is for you | Changes recorded in | Recently |
|---|---|---|---|
| `prompt_quant.md` | your full operating spec (the agent's system prompt) | matrix §A/§R + decisions DL/DO rows | TV-2.1 sync: + §4.4 life-cycle fit · §4.5 retrospective ladder · multi-agent composition (matrix §Q) · TV-1.9 sync: + §2.3 adoption-precedence sentence (a project's own pre-registered criteria govern; defaults go dormant) + N1 self-identification honesty (matrix §P) |
| `prompt_quant_small.md` | compact edition (64 rules) for small models | matrix §B + §R R11 | TV-1.9 sync: + rule 64 (the project's own standards govern matching defaults; new appended block) — matrix §P |
| `domains/quant/quant_coverage_matrix.md` | the certification record (what was proven, when) | its own sections (append-only) | TV-1.9 scoped re-audit (§P); TV-1.8 re-audit (§O); Qwen3.8 wave-2 grading lives in the fleet scorecards; run lines in §F; pins current |
| `prompt_quant_decisions.md` | your decisions as a record (directives, defaults, approvals) | its DL/DO/AP/PA tables + approval state | TL40: PA table gained eviction-policy + sanctioned-compact-set columns (owner-ratified — PA2/PA3 evictable, PA1/PA4/PA5 substitutable-only; doc §7.7 living instances + §8 check 22); dated log bullet · prior: project-adaptation inventory PA1–PA5; AP12 synced to 64 rules · 11 blocks; TL48-B3: enumerated-beats section added (run-input inventories, cross-bound to the matrix §R) |
| `prompt_quant_human_guide.md` | this guide | this dashboard | TL40 sync: dashboard refreshed for this round (decisions + template rows) |
| `prompt_template.md` · `prompt_template_derivation.md` | the template source + process your prompt derives from | derivation-doc §10 ledger (now TV-2.0) + template decisions log | TV-2.0 (TL48-B2): the template compact instance retired — the source set is the large template + derivation doc; this family's pins are unchanged (large-template bytes identical) · TL40: living-instance protocol (§7.7 adaptation ledger + Appendix H adapter) + §8 check 22 |

Superseded history lives in dated record rows inside each file's own record — nothing depends on a version-control layer being present.
