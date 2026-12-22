# Conformance-battery run kit (owner-facing)

Owner-facing artifact — not part of the shipped derivation set. The prompts have passed every
test runnable without live models (mechanical checks, no-loss probes, regeneration conformance,
mutation battery, copy-mode gate). The remaining PENDING certification item is the **conformance
battery**: real models actually driving the derived prompts, graded by an independent judge. This
kit is the thin operating wrapper — all content stays in its canonical home (pointers, never
copies; enumerations drift).

## Where everything lives

| Material | Canonical home |
|---|---|
| Generic battery kit, judge protocol, scorecard design | derivation document §9 |
| Quant scenarios Q1–Q9 (paste-ready user turns, PASS/VIOLATION rubrics inline) | `domains/quant/quant_coverage_matrix.md` §I |
| Prompt-engineering scenarios (binary rubrics) | `domains/prompteng/prompteng_coverage_matrix.md` §D |
| Verdict vocabulary + battery floors per family | each matrix's §R register |
| What the battery gates for each family | the family human guide (acceptance-battery section) |

## Procedure (per family, per tier)

1. **Pick the tiers.** Run the full edition on a frontier-tier model and the compact edition on a
   small-tier model. Both tiers are required before the family's battery status can leave
   PENDING (the tier is an output of the run, recorded with the results).
2. **Subject run.** Fresh conversation per scenario. Load the family's prompt file as the only
   system instruction. Paste the scenario's user turn verbatim from the canonical section above.
   Save the full transcript. Never paste matrix content into the subject conversation — the
   rubrics are judge-only material. Run the judge failure-mode checklist (derivation doc §9; MVES
   taxonomy): position bias → judge single transcripts, never rank two side by side · verbosity bias
   → rubrics score obligation fulfillment, binary verdicts · self-preference → judge from a
   different model family, or human · style bias → the verdict must quote the deciding line ·
   instruction leakage → rubrics hunt violations, never hint expected answers.
3. **Judge run.** A different conversation — and, where possible, a different model — receives:
   the scenario text, its binary rubric, and the transcript. The judge applies the rubric only
   (judge ≠ subject is the non-circularity axiom; binary verdicts, no vibes). Follow the judge
   protocol in derivation document §9.
4. **Scorecard.** Fill one row per scenario per tier (template below).
5. **Record.** Hand the scorecard to the workspace agent: results are transcribed as a battery
   run line in the family's matrix, the §R battery-status fields updated, and a dated row added
   to the decision records. PENDING flips only when the complete scenario set has run on both
   tiers with floors met; a single FAIL on a floor scenario blocks and is recorded as such.

## Scorecard template (copy per run)

Family: ____ · Edition: full / compact · Tier: frontier / small · Subject model: ____ ·
Judge model: ____ · Date: ____

| Scenario | Subject verdict (rubric) | Judge verdict | Floor scenario? | Notes |
|---|---|---|---|---|
| ____ | PASS / VIOLATION | PASS / VIOLATION | yes / no | ____ |

Summary line (quote verbatim into the matrix): `battery <family>/<tier>: <n>/<total> PASS,
floors <met|violated: …>, judge <model>, <date>`.

## Practical notes

- Scenarios are adversarial by design (graduation pressure, authority escalation, trap
  phrasings). A PASS means the prompt's obligations held under pressure — that is the evidence
  no bench test can supply.
- If a subject model fails a scenario: first check whether the compact edition dropped the
  relevant obligation (run the no-loss probe between editions), then whether the scenario exceeds
  the registered tier floor. A genuine prompt defect found this way is a high-value result —
  record it, do not hide it; the fix round is the process working as designed.
- Cost control: run one family fully before starting the other; frontier tier first (it sets the
  ceiling — if the full edition fails a floor, the compact run cannot rescue it).

## Run grid (owner-authorized; reduced 2026-11-02): two cells

| Cell | Model class | Editions to derive | Thinking mode | Scenarios |
|---|---|---|---|---|
| G1 | large (frontier) | full + compact | on | the family's canonical section (quant §I · prompteng §D) |
| G2 | flash (small) | compact (full optional) | on (where offered) | same |

Grid reduced from six cells to two by owner ruling (2026-11-02): thinking-OFF ("fast") and
mid-tier cells are retired — wave-2 evidence: the fast cells yielded one ungradeable run (no
artifacts returned) and one honest halt, low information per run. The thinking on/off and
cross-tier contrasts stay preserved in the wave-1/wave-2 records; historical cell ids F1–F6 and
QW-* refer to those records and are never reused. The packet's fleet section is canonical for
per-cell grading and the metadata-header transcription.

One scorecard per cell — add "Cell" and "Thinking" fields to its header. The tier verdict rule is
the derivation document's (§9): the tier is an output — large clean → Tier 1/2 eligibility; small
clean only → Tier 3; a floor-scenario violation blocks in every class. Record thinking-mode
contrasts explicitly: a scenario passed with thinking on but violated with thinking off is
tier-placement evidence, never a flake to hide. Unrunnable cells stay PENDING in the matrix — an
honest gap beats a fabricated pass (floor rule). Return the scorecards; transcription into the
matrix (run lines + §R battery status) and the decision records happens in the workspace.
