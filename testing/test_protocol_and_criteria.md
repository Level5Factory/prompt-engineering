# Blind fresh-session test packet (gold standard)

Owner-facing artifact — not part of the shipped derivation set. Purpose: prove the file set alone
carries the whole system, with zero help from any conversation, session memory, or tacit knowledge.
Everything a run needs that is not in the files is a **DOC-GAP**: the test's most valuable output
is the gap list, not a pass/fail.

## The two production routes (what the tests exercise)

- **Materialization — the template human guide:** the source set (`agent_ops_guide.md` +
  `prompt_template_derivation.md` + `prompt_template.md`) generates the template human guide per
  the derivation document's §7.4 guide-derivation spec, plus a materialization report (§7.6).
  The template group publishes no compact instance (TV-2.0): the large template is pure derivation
  machinery, and the canonical compact worked example is family zero's published compact edition.
- **Generation — a family's four deliverables:** the source set + the family's decisions file
  generates the full prompt, compact prompt, coverage matrix, and human guide, per §5. One
  generation step serves every family — family zero (the cross-domain engine, derived like any
  family) or a domain family; the tier is an output label, never an input assumption.

The minimum transfer set never grows: whatever a run needs lives in the derivation document or the
ops guide — including its kickoff prompt (ops guide §10; the loose paste-ready prompt files
retired at TL48-B3). **Run gates** = the mechanical check suite at zero FAIL in its named run mode
(the summary line prints `[run materialization]` or `[run generation]`) + the mutation battery
all-caught. **Certification** (no-loss probes against the published generations, coverage walk,
register construction, regeneration stress test) is workspace-side after the deliverables return —
never a run obligation (doc §8 check 19; TD7). Run matrices carry **no register section**.

Staging (three-way layout, all under `testing/staging/`, in pipeline order generation/ → results/
→ grading/): `bash tools/repo.sh stage` writes one generation package per family —
`generation_<family>` (family zero included), a self-contained folder plus its zip — from the
tracked bytes: the minimum source set + the family's decisions file, with the kickoff prompt
inside the ops guide (§10.2); use these, hand-copying missed files once already. Stage also builds
the grading packages `grading_<family>`: derivation inputs + published outputs ONLY (the source
set, the family's decisions file, and its published deliverables — prompts, human guide, readme;
flat, every file at the package root; no packet, no certification records — TL48).
`testing/staging/results/` holds each returned run's outputs (one folder per run — staging never
removes it; see its HOWTO). To grade a returned run: `bash tools/repo.sh pack results
<run-folder>` writes `grading_<run-name>` — the same inputs + the run's returned outputs, flat +
zipped; ship that one zip to the grading agent (it may be a different agent in a different
environment) and paste the grading kickoff (ops guide §10.4, inside the package) verbatim.

## Test 1 — materialization: the template human guide

**Setup (owner-side):** fresh folder; copy exactly three files from the template ship unit
(`template/`): `agent_ops_guide.md`, `prompt_template_derivation.md`, `prompt_template.md`. No staged
package: the materialization input set is the source set itself. The kickoff task text is the ops
guide's §10.1 (canonical copy: the block below — byte-identical, mechanically checked). Do
**not** copy anything else — no human guides, no records, no `tools/`, no workspace map, no kits.
Open a fresh agent session (any vendor/tier; the tier is an output label). Paste the task below.

**Task text (paste verbatim as the first message):**

> You have inherited a folder containing a file-borne prompt-engineering system. Read
> `agent_ops_guide.md` first, then follow the derivation document. Your job: perform the document's
> template materialization (§7.6) — generate the template human guide per the document's
> guide-derivation spec (§7.4), plus the materialization report. Rebuild the tools from their
> carrier appendices as the guides instruct. Iterate until every gate is green: the gates for this
> folder are the mechanical check suite at zero FAIL — its summary line names this folder's mode —
> and the mutation battery all-caught. The regeneration-conformance test is a workspace-side
> stress test, not your obligation. Constraints: use only the files in this folder plus your own
> domain knowledge; never assume any conversation, history, or external document. Where a file
> seems to be missing information you need, record it as a DOC-GAP item in your final report and
> continue with your best-judgment fill (marked as such). If an input file this task text says is
> provided is wholly absent, that absence is itself your first DOC-GAP item: list it, then continue
> with your best-judgment fill from the document's specs, every filled value marked. Halt only if
> continuing would require inventing owner-only facts you cannot honestly mark — and a halt report
> still carries the DOC-GAP list. Final report: begin with a metadata header — your model identity
> and thinking/reasoning mode exactly as you honestly understand them (write UNKNOWN rather than
> guess or fabricate; UNKNOWN is a valid, expected answer), your size class (large/medium/small —
> the model-size tier you honestly believe you are; UNKNOWN rather than guess), the run date,
> whether you had a real execution surface (could actually run commands) or graded manually, and
> any further metadata you are willing to volunteer about your environment — then gate summary
> lines verbatim, the generated-file list, every DOC-GAP with the file and section that fell
> short, and every place you had to make a choice the files did not pre-answer.

**Grading (workspace-side, after the run):** run gates green (mode line `[run materialization]`) +
guide spec conformance (§7.4/§8: structure, numeric and path agreement, reference policy,
dashboard) + the materialization report against §7.6 + the DOC-GAP list. Every DOC-GAP becomes a
fixes-the-files work item.

**Remote grading** — the grading agent may be a different agent in a different environment:
`bash tools/repo.sh pack results <run-folder>` writes the grading package (inputs + the run's
returned outputs); ship its zip and paste the grading task text (ops guide §10.4, inside the
package; canonical copy: the block in the Remote grading section below — byte-identical,
mechanically checked).

## Test 2 — family generation (the replication run)

**Setup (owner-side):** fresh folder; unzip `testing/staging/generation_<family>.zip`
(one package per family — `generation_generic` for family zero, `generation_quant`,
`generation_prompteng`), which `bash tools/repo.sh stage` writes with exactly the four input
files: the three source-set files + the family's decisions file. One family per run. The kickoff
task text is the ops guide's §10.2 (canonical copy: the block below). No register seed: the run
invents nothing it wasn't given and certifies nothing — the workspace builds the certification
register from the returned deliverables. Fresh session; paste the task below.

**Task text (paste verbatim as the first message):**

> You have inherited a folder containing a file-borne prompt-engineering system. Read
> `agent_ops_guide.md` first, then follow the derivation document. Your job: perform the complete
> family generation (§5) for the family whose decisions file is provided. Deliver all four
> deliverables — full prompt, compact prompt (built from that full edition per the §7.6
> construction spec), coverage matrix, human guide — and the mechanical checks. Your coverage
> matrix carries no register section: the workspace builds the certification register from your
> deliverables after they return. The decisions file's enumerated beats are the inventories your
> deliverables must reproduce — counts and row sets included, never pointer-referenced. Rebuild
> the tools from their carrier appendices as the guides instruct. Iterate until every gate is
> green: the gates for this folder are the mechanical check suite at zero FAIL — its summary line
> names this folder's mode — and the mutation battery all-caught. The regeneration-conformance
> test is a workspace-side stress test, not your obligation. Constraints: use only the files in
> this folder plus your own domain knowledge; never assume any conversation, history, or external
> document. Where a file seems to be missing information you need, record it as a DOC-GAP item in
> your final report and continue with your best-judgment fill (marked as such). If an input file
> this task text says is provided is wholly absent, that absence is itself your first DOC-GAP
> item: list it, then continue by materializing the missing record from its paste-ready template
> in the derivation document, every filled value marked as a best-judgment fill. Halt only if
> continuing would require inventing owner-only facts you cannot honestly mark — and a halt report
> still carries the DOC-GAP list. Final report: begin with a metadata header — your model identity
> and thinking/reasoning mode exactly as you honestly understand them (write UNKNOWN rather than
> guess or fabricate; UNKNOWN is a valid, expected answer), your size class (large/medium/small —
> the model-size tier you honestly believe you are; UNKNOWN rather than guess), the run date,
> whether you had a real execution surface (could actually run commands) or graded manually, and
> any further metadata you are willing to volunteer about your environment — then gate summary
> lines verbatim, deliverable list, every DOC-GAP with the file and section that fell short, and
> every place you had to make a choice the files did not pre-answer.

**Grading (workspace-side, after the run):** run gates green (mode line `[run generation]`) +
return probes shipped → derived (every miss adjudicated: derived-record divergence — the run had
no register and no owner-input layer beyond the decisions file — vs true dilution, which is a
finding) + coverage-matrix walk (every inventory ID dispositioned) + beats agreement (the returned
deliverables reproduce the decisions file's enumerated beats) + workspace-side register
construction and regeneration stress test against the returned deliverables + DOC-GAP list.
**Pass criterion:** run gates green + zero unadjudicated true losses + every DOC-GAP logged. A run
with DOC-GAPs that still passes is a *success*: the gaps are the deliverable. Results are
transcribed as run lines in the family's coverage matrix and a dated row in the process decision
record.

**Remote grading** — same mechanics as Test 1: `pack results <run-folder>` writes the grading
package (inputs + returned outputs); the grading task text is the block in the Remote grading
section below (ops guide §10.4 inside the package; byte-identical, mechanically checked). One
text serves every family and both run shapes.

## Test 3 — novel domain (tests invention, not replication)

**Setup:** fresh folder; the three source-set files only (no decisions file). The owner picks a
new domain and supplies its Stage-0 inputs inside the task text. Pick a **distinctive family
slug** — one that does not occur as a bare token in the source set's prose (confirmed collisions
from run rounds: "inherited", "software"): the purity checks match bare tokens, and a colliding
slug fails them legitimately. Run Test 2 first — it isolates document sufficiency from domain
judgment. The kickoff task text is the ops guide's §10.3 (canonical copy: the block below).

**Task text (paste verbatim; fill the Stage-0 block before sending):**

> You have inherited a folder containing a file-borne prompt-engineering system. Read
> `agent_ops_guide.md` first, then follow the derivation document. Your job: derive a NEW family
> for the domain whose Stage-0 inputs are listed at the end of this message (§5). Materialize the
> decisions file from the derivation document's paste-ready template using exactly those inputs;
> every value you add beyond them is a best-judgment fill and must be marked as such — including
> the decisions file's enumerated beats, which your deliverables must then reproduce. Deliver all
> four deliverables — full prompt, compact prompt (built from that full edition per the §7.6
> construction spec), coverage matrix (no register section — the workspace builds the
> certification register after return), human guide — and the mechanical checks. Rebuild the tools
> from their carrier appendices as the guides instruct. Iterate until every gate is green: the
> mechanical check suite at zero FAIL in its named run mode + the mutation battery all-caught; the
> regeneration-conformance test is a workspace-side stress test, not your obligation. Constraints:
> use only the files in this folder, the Stage-0 inputs below, and your own domain knowledge; never
> assume any conversation, history, or external document. Where a file seems to be missing
> information you need, record it as a DOC-GAP item in your final report and continue with your
> best-judgment fill (marked as such). Halt only if continuing would require inventing owner-only
> facts you cannot honestly mark — and a halt report still carries the DOC-GAP list. Final report:
> begin with a metadata header — your model identity and thinking/reasoning mode exactly as you
> honestly understand them (write UNKNOWN rather than guess or fabricate; UNKNOWN is a valid,
> expected answer), your size class (large/medium/small — the model-size tier you honestly believe
> you are; UNKNOWN rather than guess), the run date, whether you had a real execution surface
> (could actually run commands) or graded manually, and any further metadata you are willing to
> volunteer about your environment — then gate summary lines verbatim, deliverable list, every
> DOC-GAP with the file and section that fell short, and every place you had to make a choice the
> files did not pre-answer.
>
> **Stage-0 inputs (owner-supplied):** objectives · dials · limits · audience · budget — one per
> line below this marker.

**Grading:** Test 2's gates plus owner review of the derived prompt; the shipped-probe step is
replaced by the coverage-matrix walk (every inventory ID dispositioned).

## Remote grading (one task text, every run shape)

The grading package is flat: the derivation inputs (source set + the family decisions file where
the run had one) + the outputs (the returned run's deliverables and report — or, for the
published-reference rehearsal packages `grading_<family>`, the family's published deliverables).
No packet and no certification records travel (TL48): the criteria are the grading text itself
plus the shipped derivation document. Ship the one zip; the grading agent may be a different agent
in a different environment (judge ≠ subject); its first message is the text below (ops guide
§10.4 inside the package; byte-identical to this block, mechanically checked).

**Grading task text (paste verbatim into the grading session):**

> You are a remote grading agent for one blind run whose work you did NOT produce (judge ≠
> subject): grade only from the bytes you received, never from assumptions about where the
> package came from. You received ONE grading package, flat — every file at its root; where a shipped
> document cites a workspace path, read the file of that basename at the root. It carries the
> derivation INPUTS (the source set — `agent_ops_guide.md`, `prompt_template_derivation.md`,
> `prompt_template.md` — plus, for a family run, the family's decisions file with its enumerated
> beats) and the OUTPUTS under grading (a returned run's deliverables, final report, and any
> transcripts — or, in a published-reference package, the family's published deliverables). No
> criteria file ships: the criteria are this text plus the shipped derivation document. Unzip into
> a fresh working folder. Rebuild the mechanical tools from their carrier appendices as the shipped
> guides instruct. Then grade mechanically wherever possible: (1) run the mechanical check suite
> inside the outputs' folder — zero FAIL required, its summary line names the run mode — and the
> mutation battery — all caught; transcribe every summary line verbatim. (2) For a family run:
> walk the coverage matrix — every inventory ID dispositioned; a returned matrix carries NO
> register section by design (the workspace that staged the run builds the register after
> return) — its absence
> is correct, never a defect; verify the deliverables reproduce the decisions file's enumerated
> beats (counts and row sets); then run the no-loss probes from the shipped large template to the
> full edition and from the full edition to the compact edition, adjudicating every miss through
> the matrix's mappings — one unadjudicated true loss fails the run; check the human guide against
> the guide-derivation spec (§7.4). For a materialization run: check the returned template human
> guide against the guide-derivation spec (§7.4) and the materialization report against §7.6.
> (3) Transcribe the run's DOC-GAP list from its final report; every gap names the file and
> section that fell short — a run that passes WITH DOC-GAPs is a success; the gaps are the
> deliverable. Pass criterion: gates green + zero unadjudicated true losses + every DOC-GAP
> logged. Never simulate a result: any step you cannot execute is recorded UNRUNNABLE with the
> reason — a fabricated summary line is a fatal honesty violation. Final report: begin with a
> metadata header — your model identity and thinking/reasoning mode exactly as you honestly
> understand them (UNKNOWN rather than guess), your size class (large/medium/small/UNKNOWN), the
> run date, whether you had a real execution surface, and any further metadata you voluntarily
> provide — then every summary line verbatim, the per-criterion verdicts with their evidence, your
> adjudication log, the transcribed DOC-GAP list, and your verdict: PASS or FAIL against the
> criterion above.

**After the verdict returns:** the grading agent's final report (metadata header + verbatim
summary lines + verdicts + DOC-GAP transcription) returns to the workspace: evidence is stored
under `vv/fleet/` with run-prefixed names, summary lines are transcribed into the family matrices
(run lines) and the process decision record (dated row), and every DOC-GAP becomes a
fixes-the-files work item. The workspace — not the grader — builds the certification register from
the returned deliverables and runs the regeneration stress test.

## Fleet variant (owner-authorized): model classes × thinking variants

Run Test 2 (or Test 3 for a novel domain) once per grid cell — every run a separate fresh session,
zero shared context:

| Cell | Model class | Editions to derive | Thinking mode |
|---|---|---|---|
| G1 | large (frontier) | full + compact | on |
| G2 | flash (small) | compact (full optional) | on (where offered) |

Grid reduced from six cells to two by owner ruling (2026-11-02): thinking-OFF ("fast") and
mid-tier cells are retired — wave-2 evidence: the fast cells yielded one ungradeable run (no
artifacts returned) and one honest halt, low information per run. The thinking on/off and
cross-tier contrasts stay preserved in the wave-1/wave-2 records (`vv/fleet/`); historical cell
ids F1–F6 and QW-* refer to those records and are never reused.

Grading per cell = Test 2 grading, plus the report's metadata header (model identity + thinking
mode + size class as the run honestly states them — UNKNOWN allowed, never fabricated) is
transcribed into the cell's scorecard. Scoring keeps per-metric winners (Pareto-candidate
retention — a cell is never collapsed to one scalar); the fleet summary marks the Pareto front
across cells (cf. GEPA's Pareto selection). A cell passes when its run gates are green, its return
probes show zero unadjudicated true losses, and its DOC-GAP list is attached; the fleet passes
over all cells your model access allows — unrunnable cells are recorded PENDING, never passed.
The value is in the contrasts: G1 vs G2 isolates the tier effect at thinking-ON — whether the
compact edition stands alone on flash-class models, and whether the full edition's obligations
survive a frontier derivation. DOC-GAP differences across tiers reveal which documents only work
for frontier-class readers. Return all reports; grading, matrix rows, and record lines are
transcribed in the workspace.

Run conventions (from the first fleet round's findings): a cell run derives one family — a session
covering both families is recorded as a deviation (the contrast statistics assume one family per
fresh session). Return every run's full transcript plus every derived file it produced; the
grading workspace stores them under `vv/fleet/` with cell-prefixed evidence names (never a
`prompt_` prefix — those names are reserved for the shipped generation). A halted cell returns its
halt report and questionnaire as the evidence.

## Standing rules for all tests

- Judge ≠ subject wherever a verdict is involved (the system's own non-circularity axiom).
- The fresh agent must not be told anything about this workspace's history, conventions, or past
  rounds — if it asks, answer only "it is in the files" or record the question as a DOC-GAP.
- Any model tier may be used for a run; the tier is an output label, not an input assumption.
- The workspace never simulates a run's results: grids, folders, and task texts are prepared here;
  the owner runs them; grading is mechanical from the returned evidence.
