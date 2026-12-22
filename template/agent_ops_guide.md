# Agent operations guide — for any agent inheriting this workspace (including future sessions of the one that built it)

**Read this first. It is the portable operating manual: what this system is, how to work on it efficiently, what bites, and where the maintenance machinery lives.** The normative process (how prompts are derived and certified) is `prompt_template_derivation.md`; the human-facing summaries are the `*_human_guide.md` files; the workspace map is the README (workspace-side only: blind-run test folders omit it and do not need it — every README check in the suite is presence-gated). This file is agent-facing operations only — it adds no obligations, it makes the existing ones fast and safe to carry out. Its appendices are the canonical sources of the two **maintenance** tools (the derivation tools travel with the derivation document, so a derivation kit stays the source set: this guide + the derivation document + the large template).

## 1. What this system is (30 seconds)

A meta-prompt system with two production routes: the source set (this guide + `prompt_template_derivation.md` + the large template `prompt_template.md`) materializes the template human guide; source set + a family decisions file generates one family — family zero (the cross-domain engine) or a domain family — as its four deliverables, each family's compact edition included per the doc §7.6 construction spec (TV-2.0: the template group publishes no compact edition of its own — the canonical compact worked example is family zero's published compact edition). A **no-drop / no-dilution guarantee** is enforced mechanically throughout. Derivation is the only production route; regeneration is a workspace-side stress test, never a way to make deliverables and never a run-folder gate. Everything lives in the files: an agent with only the files can derive, certify, maintain, and recover — no conversation memory, no network, no vendor tooling. The workspace is organized into **ship-unit folders**: `template/` (the template group), `domains/<family>/` (one folder per derived family — its four deliverables plus its certification record; each folder ships as-is and standalone), `testing/` (the owner test kits; the kickoff prompts live in §10 of this guide), `vv/` (workspace-level certification records), `tools/` (regenerable). The template ship unit carries this manual; the root carries the global map. Run folders stay **flat** by design (minimum transfer set) — every tool detects and resolves both layouts.

## 2. Environment hazards: anticipate, detect, plan (assume no specific environment)

This guide is portable. The items below are hazard **classes** observed in agent environments — each with how to detect the condition and how to plan around it. Treat none of them as facts about your environment; verify, then plan.

- **The workspace root may move between sessions.** Detect: resolve the root fresh every turn (working directory + presence of the shipped files). Plan: never hardcode absolute paths — not in commands, records, or tools.
- **Version control may be absent, or may not survive environment snapshots/restores, while plain files usually do.** Detect: after any restart run `python3 tools/verify.py` first — its version-control-dependent checks report skips, not failures; treat the skips as truth. Plan: bundles under `backups/` are plain files and are the recovery path (restore the bundle → extract tools → gate); anything unrecoverable gets regenerated, not mourned.
- **Temporary files, installed packages, and background processes may be wiped between sessions.** Plan: `mktemp -d` for every temporary directory, never fixed paths; rely only on language standard libraries; keep everything durable inside the workspace root in plain named folders; keep tools re-extractable from the carrier appendices at all times.
- **The environment may exclude certain directory names from persistence** (caches, dependencies, build outputs — exclusion lists vary). Plan: never store durable value under a dependency/cache/build directory name; keep the durable set flat and visible.
- **Owner messages may arrive truncated or garbled.** Plan: the standing practice is to request a retype rather than guess at a directive; where intent is unambiguous, proceed and state the interpretation in one line for correction.
- Portability is a shipped obligation of the tools themselves: bash 3.2+, python3 stdlib, explicit UTF-8, no GNU-only flags (`sed -i`, `date -d`, `readlink -f`, `stat -c`, `grep -P`, `declare -A`, `mapfile`, `sha256sum`, fixed `/tmp/` paths). Hashing goes via python3. The suite audits this statically (doc §8 check 13) — violations fail the gate.
- Tools are regenerable artifacts: `tools/` on disk must byte-match the appendices (TOOL-SYNC). Edit a tool → test → `bash tools/repo.sh embed` → same round. Or edit the appendix → `bash tools/repo.sh extract`. Never let the two drift; the suite fails either way.

## 3. Command cheat sheet

| Task | Command |
|---|---|
| Full mechanical suite (the record is its summary line; the line names the folder mode — `[workspace]`, `[run materialization]`, `[run generation]`, doc §8 check 19) | `python3 tools/verify.py` |
| Regeneration conformance (register ↔ live files, both directions) | `python3 tools/regen_test.py` |
| Gate before any material recorded state | `bash tools/repo.sh gate` |
| Copy-mode proof (files-only environment: extract → verify → regen → mutation) | `bash tools/repo.sh copygate` |
| Blind-run staging under `testing/staging/` in pipeline order: `generation_<family>/` = the self-contained generation packages, one per family (folder + zip each; minimum source set + the family decisions file — kickoff prompts inside the packed ops guide §10) · `results/` = returned run outputs (owner data — staging never removes it) · `grading_<family>/` = the grading packages, one per family (flat — every file at the root: derivation inputs + published outputs only, TL48; packed results transfers `grading_<run>` survive re-staging); the readme flag ships the ship-optional folder guides inside the staged folders | `bash tools/repo.sh stage [--with-readme]` |
| Grading artifacts for a remote grading agent: the grading package as a self-contained FLAT folder + zip (derivation inputs + outputs only — every file at the root; the kickoff grading text travels inside the ops guide at the root; the grader needs no access to this workspace; `stage` builds every family package, `pack` rebuilds any one) and, for a returned run, its own package beside it (data only); the testing-folder guide classifies inputs/outputs/records | `bash tools/repo.sh pack grade-FAMILY` · `… pack results <run-folder>` |
| Inventory-delta report between a recorded tag and the worktree: NEW/REMOVE/ALTER per inventory entry, each change authorized by a resolvable decision id or the report fails | `bash tools/wsctl.sh invdiff <tag>` |
| Corpus-wide no-loss probes vs a recorded tag (after any document edit; `--adj` adjudicates intended changes) | `bash tools/wsctl.sh probes <tag> [--adj “…”]…` |
| Mutation battery (after any tool change; survivors = suite gaps) | `python3 tools/mutation_test.py` |
| Living-instance adapter (project-side ledger surgery — eviction/substitution/restoration with certification; derivation doc §7.7 + Appendix H) | `python3 tools/adapt.py apply --family F --ledger L` · `… check …` · `… selftest` |
| No-loss probe between two generations of one file | `python3 tools/probe.py OLD NEW [--adj "…"]` (OLD also accepts the tag-addressed history form — see the probe source) |
| Commit / tag / pin / counters / bundle / clone-gate / composite backup — the recorded-state operations (workspace-native wrapper, §9; clean skips without a version-control layer). The tag operation runs the gated prose-trend scan first and refuses the tag while any degeneration finding stays unadjudicated (§8a promotion gate) | `bash tools/wsctl.sh commit "…" · tag <name> [--adj "…"]… · pin <tag> <file> · counters · bundle · clonegate · backup` |
| Bootstrap tools from the documents alone | the extraction recipes (derivation doc §Appendices; this guide's appendices) |
| Prose metrics for rewrite rounds (advisory; summary line quotable into records) | `python3 tools/prose_scan.py [files…]` |
| Degeneration watch (trend vs the recorded Metrics baselines — derivation doc §8a; advisory mode exit 0, gate mode exit 1 while any finding is unadjudicated — the wrapper's tag operation runs the gate) | `python3 tools/prose_scan.py --trend [--gate [--adj "…"]…]` |
| Round-close WARN-ledger sweep (WARN aging law, derivation doc §8): books active WARNs into the ledger, clears disappeared ones, never touches adjudication cells — run after the round's final commit, on a clean tree | `bash tools/repo.sh warns` |
| Validated-state counter record refresh (recorded-counter law, derivation doc §8): writes the live floor/battery counters into the vv record — ceremony step before the final commit, so the recorded state carries it | `bash tools/wsctl.sh counters` |
| Corpus probes with automatic intended-edit adjudication (whole-line rewrite rounds) | `bash tools/wsctl.sh probes <tag> --intended` |

## 4. The standard round (batched dependency sync applied to yourself)

Work in dependency-ordered batches; never sync records mid-round; one round-close (a commit where a version-control layer exists) closes the batch (this is clause EX4.4-E11/E12 of the templates, practiced at home):

1. **Recon once, batched.** One or two dense reconnaissance calls (greps/reads) to map every landing zone before touching anything. Re-recon is the biggest token drain in this workspace's history.
2. **Patch in large asserted batches.** Python replace-blocks with `assert t.count(old) == 1` before writing — a failed assert is a cheap early death; a silent mis-patch is a round-ruiner.
3. **Source group first, dependents after.** Template edits → compute new pins → families → matrices → guides → README → decision records. Compute hashes only after the source files are final.
4. **Gate once, fix forward.** `bash tools/repo.sh gate`; the FAIL list is the todo list. Then `embed` if tools changed, then gate again.
5. **Prove the ports.** `bash tools/repo.sh copygate` (files-only) and, where version control exists, `probes <previous-tag>` after prompt edits.
6. **Close the batch.** Records in the same round (drift rule): decisions-file rows + log lines, matrix run lines, guide dashboards (as-of + "recently"), README counts. Then the recorded-state close: `bash tools/wsctl.sh commit` → `tag` → `backup` (clean skips without a layer).
7. **The numbers you record must be the numbers you ran.** Run first, paste second; never predict counts into records (the one predicted number in this workspace's history needed a confirming re-run anyway).

## 5. Ceremony quick reference

- **Template-version (TV) bump** — when a template obligation changes: edit the large template → regenerate every family's compact edition per doc §7.6 and probe-certify each against its standing edition → hash the source (`repo.sh pin` or python sha256[:8]; the ledger's second column keeps the TV-2.0 retirement pin) → §10 ledger row → per family: instantiate clause, matrix re-audit section (clause-level delta + dispositions), header re-pins, §B/§R updates → guides + README counts → probes vs previous tag → gate → floors re-measured and ratcheted in doc §8 → counter record refreshed (`wsctl.sh counters`) → commit → tag `validated-TV-x.y` (the tag operation runs the gated prose-trend scan first — unadjudicated degeneration findings refuse the tag; adjudicate with `--adj` intended-change substrings or move the recorded Metrics lines in the round's re-audit sections) → gate again (the tagged-bytes checks activate) → round-close WARN sweep on the clean tree (`repo.sh warns`) + its commit → backup.
- **Regeneration on a decisions update (TL34 doctrine)** — the decision log changed ⇒ regeneration is a legitimate production route, not just a stress test. Sequence: update the decisions file and §R in the same round (register-drift rule) → regenerate the affected deliverables from the register + source set → prove the equivalence contract (doc §5) → the normal gates → commit. The contract: mechanical checks, no-loss probes vs the standing generation, matrix mappings without downgrades, and conformance including the clean-generation skeleton diff — same decision log ⇒ equivalent to a clean generation. Any deviation beyond GEN-VARIATION is a register or generator defect (REGISTER-GAP: extend the register, never absorb the adjudications).
- **Doc/tooling/records round (no TV change)** — everything above minus template edits/pins/tag-validated; still: gate, copygate, records, counter refresh where any recorded counter moved, commit, round tag (trend gate runs), WARN sweep on the clean tree + its commit, backup.
- **Decision records** — TL/TD rows (template group) and DL/DO/AP rows (families) are lean current state; the dated decision log is agent-optimized (compaction allowed; humans decode via an agent). Every dated table event must appear somewhere in the log section. Approval state is the single home of approval truth; nothing is APPROVED without a dated owner reply.
- **Dashboards** — every human guide + the derivation doc carry a document-state dashboard; as-of dates are freshness-checked against the decisions files, so every material round touches them (one date + one plain-language line; that is the whole tax).
- **Reference policy (owner-set 2026-11-01):** family files → own family + template docs; template human guide → template docs only; the template group names no family anywhere; folder guides → their own folder's files (the template folder guide names no family; a domain folder guide names no other family); README → anything; prompt deliverables → no other file at all (per-file self-contained); citations allowed iff substance is inline (inert labels, nothing to fetch).
- **Ship-unit layout:** folders are the ship units — a domain folder ships as-is, standalone, without any other folder. Folder guides are ship-optional: staging excludes them by default (the minimum-set rule stands) and includes them inside the staged folders only on the explicit readme flag. Inventory checks bind each folder's contents; a new file needs a folder that owns it (and a suite-inventory update), never a loose root drop. Inventory/option evolution runs through the derivation doc's inventory-delta protocol (§7.8): every inventory entry above the founding baseline cites its authorizing decision, and the repository tool's delta report enumerates authorized changes between recorded states.

**Large-rewrite / refactor protocol (total rewrites are authorized — marginal gains compound over uses).**
1. Baseline: a validated tag must exist at the pre-rewrite state — the probes need it as the loss baseline.
2. Rewrite one file (or one section) at a time, never the whole corpus at once: churn stays local and probe output stays diagnosable.
3. After each file, immediately: `bash tools/wsctl.sh probes <tag> --adj “intended change”…` — every obligation fragment of the old bytes must be present in the new text or adjudicated as an intended edit. An unadjudicated miss is a transcription loss: restore or fix before moving on.
4. Tool migration is mechanical, never manual: the working `tools/` copies stay the tested truth while documents are rewritten. `bash tools/repo.sh embed` re-injects the canonical bytes into whichever carriers survive the rewrite. `copygate` then proves the bootstrap path still works from the documents alone.
5. Full gate after each file; mutation battery after any tool touch (the checks must still bite post-migration); copygate at round end.
6. Record: adjudications and summary lines go into the round's record rows; commit per file or coherent unit; tag the validated post-rewrite state.

## 6. Pitfall catalogue (symptom → cause → fix)

- **New file FAILs the inventory** → the folder-inventory checks allow exactly: root = the global map + the two workspace-side records (decisions · accumulating skills ledger); each ship-unit folder = its recorded contents (+ optional folder guide) — the template unit includes this manual (TL48-B4); the testing folder = owner kits + the folder guide (kickoff prompts live in §10 of this guide — TL48; run folders carry them via the ops guide inside each package) → classify before creating: which folder owns the file (then add it to that folder's inventory expectation in the suite), owner artifact under `testing/`, or don't create it.
- **End-of-round gate FAILs are expensive round-trips** → the suite runs in well under a second → run verify after every file edit, not after every round. Before writing prose containing risky literals (family names inside template-group documents, version-control words or tag literals inside shipped-document bodies, root file names), consult the check catalog. The `check(...)` labels in `tools/verify.py` are the gate's table of contents.

- **Check name trips its own scanner** → forbid-lists containing their own literals → build tokens at runtime (see `GENS`, `NOTE`, the `shell=True` token in verify.py §13).
- **Purity FAIL after innocent edits** → the template source body forbids family names, `gen-N` tokens, README, archive and backup path forms → keep the source set family-agnostic; workspace mechanics live in the README, families, or this guide.
- **Probe reports losses after a restructure** → fragments split on `. ;: · — |` and need ≥55 chars → restructures that only move whole sentences pass clean. For whole-line rewrite rounds use `--intended` (diff-region auto-adjudication: every miss must intersect an actually edited line — losses in untouched regions still FAIL). Keep `--adj` substrings for surgical single edits; both kinds are recorded in the round's log.
- **repo.sh help printed the wrong lines** → historical: the help case used a hardcoded line range over its own header → fixed by design: help now prints the leading comment block automatically (no range to recount).
- **Mutation battery survives a mutation** → the mutation targeted an inert mention (historical quotes of anchors/pins outside §R) instead of the load-bearing one → scope mutations to the register slice. A survivor is either a suite gap or a mutation bug — diagnose before "fixing" the suite.
- **Verify crashed where no version control exists** → detection must never assume the binary → `checks_lib.detect_root()` degrades to content-only mode; keep it that way (mutation-tested).
- **Records silently stale after a round** → count/range claims in README, §R rows, dashboards, AP rows → the suite checks ranges, pins, counts, freshness; a FAIL here is the system working — fix the record, never the check.
- **Test pollution** → never `exec()` a tool source to test it; always run in a fresh `mktemp -d` copy (that is what mutation_test does — reuse its pattern).

## 7. Efficiency doctrine for agents working here

- Efficiency = tokens/resources; effectiveness = quality/correctness/usefulness. Never trade the second for the first — a cheap round that needs a retry cost more (owner-set doctrine, doc §1).
- Prefer the cheapest **crash-safe** plan: the batched round above survives interruption because every pending sync is written into the records before the commit boundary. If a step could corrupt state unrecoverably, do it the slower safe way (formalism: derivation doc, plan-selection appendix).
- Use the strongest tool that answers the question: the gate for correctness, probes for no-loss, the battery for suite regressions, copygate for portability. Manual re-reading is the last resort, not the first.
- Continuous improvement: every defect found is classified (DOC-GAP / REGISTER-GAP / LIVE-DEFECT / tool bug) and fixed at the root, plus a mutation or check added so the class can never silently return. That is the fastest sustainable speed.

## 8. Inheritance checklist (first session on these files)

1. `python3 tools/verify.py` — if tools/ is missing, run the extraction recipes first (derivation doc + this guide).
2. `bash tools/repo.sh gate` and `bash tools/repo.sh copygate` — both must pass; their summary lines are your baseline of record.
3. Read: this guide → README map (when present — blind-run folders omit it) → derivation doc §10 ledger + latest matrix sections → decision records' approval state (what is PENDING, what is owner-tunable).
4. If the version-control layer is absent: you are in copy mode — everything still works; the recorded-state operations (workspace-native wrapper `tools/wsctl.sh`, §9) exit 3 with a message; re-baseline when a layer exists (commit + tag + bundle), and say so in the decision log.
5. Never regenerate a deliverable as a way to change it — derivation is the only production route; regeneration is a stress test whose findings improve the process.

## 9. Integrating with your environment (the universal / workspace-native tool split)

The tooling is two layers (TL42):

- **Universal — `tools/repo.sh` + the python tools.** No version-control code whatsoever (mechanically
  checked): extract · embed · gate · copygate · stage · pack · warns (the WARN-ledger sweep). Identical behavior in a fresh clone, a plain
  file copy, or a container. Sources are embedded in the carrier appendices (TOOL-SYNC keeps bytes equal).
- **Workspace-native — `tools/wsctl.sh`.** The recorded-state operations bound to THIS environment's
  version-control layer: commit (with automatic bundle refresh) · tag (gated: the prose-trend gate runs
  first and refuses on unadjudicated findings) · counters (the validated-state counter record) · pin (from
  tagged bytes) · bundle · clonegate · probes (tag-addressed, rename-aware) · invdiff · backup. Deliberately never embedded — it has
  no shipping value outside this workspace; its canonical source is the file on disk, and it travels with
  whole-workspace copies (the copygate carries it when present). Its absence is a WARN, never a FAIL:
  every gate still passes in copy mode, and every recorded-state operation degrades to a clean skip.

**Contract for recreating an equivalent wrapper in any environment** (or wiring the universal layer into
other tooling):

1. Operations are independent steps; exit codes: 0 = done · 1 = a check or report failed · 3 = no
   version-control layer → clean skip with a message (never crash, never leave partial state).
2. commit = stage everything + commit with the workspace identity + refresh the disaster-recovery bundle
   afterwards; a stale bundle is a gated WARN in the suite.
3. tag = tag the current HEAD, only after gate + copygate pass (the ceremony order, §5); the operation
   first runs the prose-trend scan in gate mode and refuses the tag while any degeneration finding stays
   unadjudicated (intended-change substrings pass through as adjudications).
3b. counters = write the validated-state counter record (both suite-size floors + the mutation-battery
   floor, parsed fail-closed from derivation-doc §8) into the vv record the counter law compares against;
   ceremony step before the final commit, so the recorded state carries its own baseline.
4. pin = first 8 hex of SHA-256 of the tag-addressed bytes (hashed via python3 — portable).
5. probes = no-loss probes old (tagged bytes) → new (worktree) for every shipped document, rename-aware;
   the adjudication flag records intended edits; the intended-rewrite flag auto-adjudicates whole-line
   rewrite rounds.
6. invdiff = the §2 S-inventory NEW/ALTER/REMOVE report between a recorded tag and the worktree; every
   delta must cite a resolvable decision id or the report fails (exit 1).
7. clonegate = zero-context portability proof: fresh clone into scratch → extract the tools from the
   appendices → run the gate inside the clone.
8. Scratch containment: temporary directories are created under `.scratch/` inside the workspace root
   (ignored by the version-control layer; fallback to the system temp area only when the root is
   read-only). Tools never write outside the shipped tree.

**Integrating into an environment of your own:** keep the universal layer untouched (TOOL-SYNC holds it
byte-equal to the appendices); map the eight recorded-state operations onto whatever layer your
environment provides — the suite only requires that the operations exist, honor the exit-code contract,
and degrade to clean skips when no recorded-state layer exists. How they are implemented is
environment-native and never ships.

## 10. Kickoff prompts (paste-ready task texts)

The four run shapes, one task text each. Every text below is byte-identical to its block in the
owner's test packet (`testing/test_protocol_and_criteria.md`, workspace-side) — mechanically
checked (TL43 discipline, TL48 carriers): edit the packet, re-sync this section in the same round;
never edit one side alone. Setup instructions, grading flows, and the owner-side protocol live in
the packet; a run folder carries this guide, so every kickoff travels inside its package (TL45
satisfaction: the kickoff is a section of a shipped input, never a loose file).

### 10.1 Template materialization — run folder = the three source-set files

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

### 10.2 Family generation — run folder = source set + the family's decisions file (family zero or a domain family)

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

### 10.3 Novel-domain generation — run folder = source set; Stage-0 inputs inside the task text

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

### 10.4 Remote grading — one text serves every run shape; the grading package = derivation inputs + outputs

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

## Appendices — canonical maintenance-tool sources (extractable)

The three maintenance tools ship here; the five derivation tools (mechanical-check suite, no-loss probe, regeneration-conformance test, check-suite primitives, living-instance adapter) ship in the derivation document's appendices, keeping the derivation kit self-sufficient without this guide. Byte-sync for all eight is enforced by TOOL-SYNC in both directions. Vendor-neutral contract for these three: plain CLI, python3 stdlib + bash 3.2+, no network, no keys, no interactive prompts, exit 0 = success, 1 = findings/failures named in the output, 3 = environment unusable or operation needs an absent version-control layer.

**Extraction recipe** (run at the workspace root; needs only python3 and this file; the derivation doc's recipe extracts that document's four tools the same way):

```python
import re, pathlib
gp = next((p for p in (pathlib.Path('template/agent_ops_guide.md'), pathlib.Path('agent_ops_guide.md')) if p.exists()), None)
assert gp, 'this guide not found (looked in template/ and at the root)'
doc = gp.read_text(encoding='utf-8')
F3 = '`' * 3
pat = r'<!-- TOOL-START ([\w.]+) -->\n' + F3 + r'[a-z]*\n(.*?)' + F3 + r'\n<!-- TOOL-END \1 -->'
found = re.findall(pat, doc, re.S)
assert found, 'no tool appendices found'
for name, src in found:
    p = pathlib.Path('tools') / name
    p.parent.mkdir(exist_ok=True)
    p.write_text(src, encoding='utf-8')
print('extracted:', ', '.join(sorted(n for n, _ in found)))
```

### Appendix A — repository maintenance (`tools/repo.sh`)

For agents: independent operations — `extract`/`embed` (both carrier documents), `gate`, `copygate` (files-only proof incl. the mutation battery), `probes <tag>` (no-loss probes of every prompt file vs a recorded tag), `commit`/`tag`/`pin`, `bundle` (DR artifact + restore proof), `clonegate` (zero-context portability proof), `backup` (bundle + clonegate). Version control is detected, never assumed; dependent operations exit 3 with a clear message when it is absent.

<!-- TOOL-START repo.sh -->
```bash
#!/usr/bin/env bash
# Repository maintenance — UNIVERSAL operations only (TL42 split). Canonical tool sources: the
# appendices of prompt_template_derivation.md (derivation tools) and agent_ops_guide.md
# (maintenance tools) — tools/ on disk is a regenerable artifact (extract rewrites it).
# This tool is universal by design: it contains NO version-control code and runs in any
# environment (plain file copy, container, fresh checkout — identical behavior). Recorded-state
# operations (committing, tagging, pins from tagged bytes, inventory-delta reports, backups,
# clone proofs, tag-addressed probes) are WORKSPACE-NATIVE: this workspace's implementation is
# tools/wsctl.sh (deliberately never embedded); the pattern for recreating an equivalent in any
# environment is documented in the agent operations guide §9 (Integrating with your environment).
# Portability: bash 3.2+, python3, POSIX utilities only — Linux, macOS, Windows (WSL or any
# bash shell), BSD (install bash from packages). Scratch is contained: temporary directories are
# created under .scratch/ inside the workspace root — tools never write outside the shipped tree
# (fallback to the system temp area only when the root is read-only). Operations are independent
# steps (TL14).
# Usage:
#   bash tools/repo.sh extract              — (re)write tools/* from the appendices of both carrier documents
#   bash tools/repo.sh embed                — publish tested tools/* bytes back into the appendices (same-round rule)
#   bash tools/repo.sh gate                 — verify.py + regen_test.py + adapter selftest (must pass before any material recorded state)
#   bash tools/repo.sh copygate             — copy-mode proof: files-only temp copy → extract → verify + regen + mutation battery + adapter selftest
#   bash tools/repo.sh stage [--with-readme] — write the staging layout under testing/staging/ (TL48; TL50-P: pre-built = only what the pipeline stage being entered consumes): generation_<family>/ = the self-contained generation packages, one per family (folder + zip each; minimum source set + the family decisions file — inputs only, kickoff prompts INSIDE the packed ops guide §10, both mechanically asserted; --with-readme adds the ship-optional folder guides INSIDE the staged folders); update_template/ = the update-stage package (the template ship unit, flat — for the agent that turns grading results into template fixes); grading packages are ON-DEMAND via pack — grading_<run>/ = packed results transfers and grading_<family>/ = published-reference packages (owner-data-derived shippables, preserved across re-staging); results/ = returned run outputs — OWNER DATA, never removed by staging
#   bash tools/repo.sh pack <package>       — write shippable packages under testing/staging/, each a self-contained FLAT folder + zip (every file at the package root; the receiver needs no access to this workspace): grade-FAMILY (rebuild one family's published-reference grading package — derivation inputs + published outputs only) | results <run-folder> (write grading_<run-name>/ + zip: the four canonical inputs + that run's returned outputs, flat — data only) | template (rebuild update_template/ + zip: the template ship unit for the update stage)
#   bash tools/repo.sh warns                — round-close WARN-ledger sweep (WARN aging law, derivation-doc §8): run after the round's final commit on a clean tree; books every active verify WARN into vv/warn_ledger.md, clears entries whose WARN disappeared, never touches adjudication cells
set -euo pipefail

SCRATCH="$PWD/.scratch"
mkdir -p "$SCRATCH" 2>/dev/null || SCRATCH="${TMPDIR:-/tmp}"  # read-only root: fall back to the system temp area (the header contract) — the manifest follows the fallback, so cleanup works there too
TMPMANIFEST="$SCRATCH/.manifest.$$"  # per-run manifest instead of a TMPDIRS variable: registration must survive command substitution — callers do T=$(newtmp), and a variable assignment inside it dies with the subshell (that was the residue bug: every trap cleaned an empty list, so even normal exits left their dirs)
cleanup() { if [ -s "$TMPMANIFEST" ]; then rm -rf $(cat "$TMPMANIFEST"); fi; rm -f "$TMPMANIFEST"; }
trap cleanup EXIT
trap 'cleanup; exit 130' INT   # signal cleanup (owner-approved hardening): killed runs must not leave stale scratch dirs; SIGKILL bypasses every trap, so .scratch/ contents stay disposable by design (sweeping the whole folder is always safe)
trap 'cleanup; exit 143' TERM
newtmp() {  # contained scratch: inside the workspace tree, never outside it
  _t="$(mktemp -d "$SCRATCH/repo.XXXXXX" 2>/dev/null)" || _t="$(mktemp -d)"
  printf '%s\n' "$_t" >> "$TMPMANIFEST"; echo "$_t"
}

extract_tools() {  # $1 = target root; reads the appendices of every carrier document present there
  python3 - "$1" <<'PY'
import re, sys, pathlib
root = pathlib.Path(sys.argv[1])
F3 = '`' * 3
pat = r'<!-- TOOL-START ([\w.]+) -->\n' + F3 + r'[a-z]*\n(.*?)' + F3 + r'\n<!-- TOOL-END \1 -->'
found = []
for carrier in ('template/prompt_template_derivation.md', 'prompt_template_derivation.md', 'template/agent_ops_guide.md', 'agent_ops_guide.md'):
    cp = root / carrier
    if cp.exists():
        found += re.findall(pat, cp.read_text(encoding='utf-8'), re.S)
assert found, 'no tool appendices found in any carrier document'
seen = set()
for name, src in found:
    assert name not in seen, f'tool {name} embedded in two carriers'
    seen.add(name)
    p = root / 'tools' / name
    p.parent.mkdir(exist_ok=True)
    p.write_text(src, encoding='utf-8')  # no exec bit: every command runs via python3/bash
print('extracted:', ', '.join(sorted(seen)))
PY
}

embed_tools() {  # publish tested working-copy bytes into the appendices (TOOL-SYNC keeps both directions honest)
  python3 - <<'PY'
import re, pathlib, os
F3 = '`' * 3
pat = r'(<!-- TOOL-START ([\w.]+) -->\n' + F3 + r'[a-z]*\n)(.*?)(' + F3 + r'\n<!-- TOOL-END \2 -->)'
def repl(m):
    src = pathlib.Path('tools', m.group(2)).read_text(encoding='utf-8')
    assert F3 not in src, f"tools/{m.group(2)} contains a fence-colliding triple backtick"
    return m.group(1) + src + m.group(4)
total = 0
doc_carrier = 'template/prompt_template_derivation.md' if os.path.exists('template/prompt_template_derivation.md') else 'prompt_template_derivation.md'
ops_carrier = 'template/agent_ops_guide.md' if os.path.exists('template/agent_ops_guide.md') else 'agent_ops_guide.md'
for carrier, minimum in ((doc_carrier, 5), (ops_carrier, 3)):
    if not os.path.exists(carrier):
        continue
    doc_p = pathlib.Path(carrier)
    doc2, n = re.subn(pat, repl, doc_p.read_text(encoding='utf-8'), flags=re.S)
    assert n >= minimum, f'{carrier}: expected >= {minimum} appendix blocks, found {n}'
    doc_p.write_text(doc2, encoding='utf-8')
    total += n
print(f'embedded {total} tool sources into the carrier appendices')
PY
}

do_copygate() {  # independent operation: copy-mode proof — plain files only, no version control anywhere
  T="$(newtmp)"
  for f in *.md; do cp "$f" "$T/"; done
  for sub in template generic domains testing vv; do  # generic/ = family zero's ship unit (TL48) — a copy that omits it silently un-discovers the family (B2 found this via the strict check-18/20 workspace guards)
    if [ -d "$sub" ]; then mkdir -p "$T/$sub"; cp -R "$sub/." "$T/$sub/"; fi
  done
  extract_tools "$T"
  if [ -f tools/wsctl.sh ]; then cp tools/wsctl.sh "$T/tools/"; fi  # workspace-native wrapper travels with a whole-workspace copy (never embedded, never shipped in units)
  ( cd "$T" \
    && python3 tools/verify.py | tail -1 \
    && python3 tools/regen_test.py | tail -1 \
    && python3 tools/mutation_test.py | tail -1 \
    && python3 tools/adapt.py selftest | tail -1 \
    && echo "copy-mode gate: verify + regen + mutation battery + adapter selftest PASS (files-only environment)" )
}

do_stage() {  # independent operation: write the package sets — generation_<family>/ + grading_<family>/ per family (TL48: one generation package per family incl. family zero; every package self-contained, kickoff prompts inside the packed ops guide §10)
  with_readme=""
  if [ "${2:-}" = "--with-readme" ]; then with_readme=1; fi  # ship-optional folder guides INSIDE the staged generation folders (owner choice; default = TL31 minimum set)
  TP=""
  if [ -d template ]; then TP="template/"; fi
  # Staging layout under testing/ (TL48): generation_<family>/ + grading_<family>/ hold regenerable
  # packages rewritten here; results/ holds returned run outputs — owner data with no other home
  # until ingested — staging NEVER removes it. Packed results transfers (grading_<run>/ + zip at the
  # staging root) are owner-data-derived shippables: only the family packages are removed, transfers survive.
  FAMLIST=""  # families are DISCOVERED (decisions-file glob), never hardcoded — this tool ships inside a family-agnostic carrier appendix
  for df in generic/prompt_*_decisions.md domains/*/prompt_*_decisions.md prompt_*_decisions.md; do
    [ -e "$df" ] || continue
    base="$(basename "$df")"; fam="${base#prompt_}"; fam="${fam%_decisions.md}"
    [ "$fam" = "template" ] && continue
    FAMLIST="$FAMLIST $fam"
  done
  rm -rf testing/staging/generation testing/staging/grading  # legacy pre-TL48 layouts (regenerable; transfers never lived there under those names)
  rm -rf testing/staging/generation_* testing/staging/generation_*.zip
  mkdir -p testing/staging/results
  for fam in $FAMLIST; do  # only CURRENT family packages are removed; grading_<run> results transfers survive
    rm -rf "testing/staging/grading_$fam" "testing/staging/grading_$fam.zip"
  done
  cat > testing/staging/results/HOWTO.md <<'HOWTO'
# results/ — returned run outputs (owner data; staging NEVER removes this folder)

Drop each run's complete returned folder here, one subfolder per run, named
`<family>_<model-slug>_<date>` — e.g. `<family>_frontier-think_2026-11-05/`.
Include everything the run returned: deliverables,
the final report (metadata header + summary lines + DOC-GAP list), transcripts.

To grade a run remotely:
1. `bash tools/repo.sh pack results <run-folder-in-here>` — writes `grading_<run-name>/` + zip at
   the staging root: the four canonical derivation inputs (ops guide, large template, derivation
   doc, the run's decisions file) + the returned outputs, flat.
2. Ship the zip to the grading agent (it may be a different agent in a different environment);
   its first message is the remote-grading task text — `agent_ops_guide.md` §10.4 or the test
   protocol's grading block (byte-identical) — pasted verbatim into a fresh session (judge ≠ subject).
3. For reference-based adjudication of a family's PUBLISHED outputs:
   `bash tools/repo.sh pack grade-<family>`.

After grading, the permanent home of evidence is `vv/fleet/` (run-prefixed names) —
this folder is transfer staging, not an archive.
HOWTO
  for df in generic/prompt_*_decisions.md domains/*/prompt_*_decisions.md prompt_*_decisions.md; do
    [ -e "$df" ] || continue
    base="$(basename "$df")"; fam="${base#prompt_}"; fam="${fam%_decisions.md}"
    [ "$fam" = "template" ] && continue
    d0="$(dirname "$df")"
    gdir="testing/staging/generation_$fam"
    mkdir -p "$gdir"
    cp "${TP}prompt_template.md" "${TP}prompt_template_derivation.md" "${TP}agent_ops_guide.md" "$df" "$gdir/"
    if [ -n "$with_readme" ]; then
      if [ -f "${TP}README.md" ]; then cp "${TP}README.md" "$gdir/"; fi
      if [ -f "$d0/README.md" ]; then cp "$d0/README.md" "$gdir/"; fi
    fi
    do_pack pack "grade-$fam"
  done
  python3 - <<'PY'
import zipfile, pathlib, re
root = pathlib.Path('testing/staging')
GENERATED = ('_small.md', '_human_guide.md', '_coverage_matrix.md')
KICK = re.compile(r'^\*\*(?:Task text|Grading task text) \(paste verbatim', re.M)
GRADEXEMPT = ('_human_guide.md', '_coverage_matrix.md')  # grading packages carry published outputs by design
for d in sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith('generation_')):
    files = sorted(f for f in d.rglob('*') if f.is_file())
    # Generation packages carry INPUTS ONLY (owner directive): generated outputs and certification
    # records never travel — AND every package carries its kickoff prompts inside the packed ops
    # guide §10 (TL48): both mechanically asserted here, at the moment the shippable bytes are built.
    assert not any(f.name.endswith(GENERATED) for f in files), f'run package must carry inputs only: {d}'
    ops = [f for f in files if f.name == 'agent_ops_guide.md']
    assert len(ops) == 1, f'package lacks the ops guide (kickoff carrier): {d}'
    n_kick = len(KICK.findall(ops[0].read_text(encoding='utf-8')))
    assert n_kick >= 4, f'packed ops guide carries {n_kick} kickoff blocks, expected >= 4 (§10): {d}'
    zp = root / (d.name + '.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, str(pathlib.Path(d.name) / f.relative_to(d)))
    print('staged:', zp)
PY
}

do_pack() {  # independent operation: write shippable GRADING packages under testing/staging/ —
            # each a self-contained FLAT folder + zip (TL45 self-containment; TL47 flat; TL48
            # curated): derivation INPUTS + OUTPUTS only — no packet, no certification records, no
            # folder guides; the kickoff grading text rides inside the packed ops guide §10.4.
            # grade-FAMILY = the family's published-reference package; results <run-folder> = a
            # returned run's package (canonical inputs + that run's outputs). Grading never needs
            # this workspace.
  kind="${2:?usage: repo.sh pack grade-FAMILY|results <run-folder>}"
  mkdir -p testing/staging
  if [ "$kind" = "results" ]; then  # a returned run: canonical inputs + its outputs, flat (the RETURN side)
    src="${3:?usage: repo.sh pack results <run-folder> (e.g. testing/staging/results/<name>)}"
    [ -d "$src" ] || { echo "pack results: not a folder: $src" >&2; exit 2; }
    [ -n "$(ls -A "$src" 2>/dev/null)" ] || { echo "pack results: folder is empty: $src" >&2; exit 2; }
    python3 - "$src" <<'PY'
import sys, os, zipfile, pathlib, shutil
src = pathlib.Path(sys.argv[1])
name = src.name
def tp(n): return os.path.join('template', n) if os.path.isdir('template') else n
# The family is DETECTED from the run's own decisions file — fail-closed, never guessed.
decs = sorted(p for p in src.glob('prompt_*_decisions.md'))
assert len(decs) == 1, f'pack results: expected exactly one decisions file in {src}, found {[p.name for p in decs]}'
fam = decs[0].name[len('prompt_'):-len('_decisions.md')]
assert fam != 'template', 'pack results: the template decisions file is not a run family'
inputs = [tp('agent_ops_guide.md'), tp('prompt_template.md'), tp('prompt_template_derivation.md'), str(decs[0])]
missing = [f for f in inputs if not os.path.exists(f)]
assert not missing, f'pack results: missing canonical inputs: {missing}'
outdir = pathlib.Path('testing/staging') / f'grading_{name}'
if outdir.exists(): shutil.rmtree(outdir)
outdir.mkdir(parents=True)
in_names = {os.path.basename(f) for f in inputs}
copied = set()
for f in inputs:
    shutil.copyfile(f, outdir / os.path.basename(f)); copied.add(os.path.basename(f))
n_out = 0
for p in sorted(x for x in src.rglob('*') if x.is_file()):
    rel = p.relative_to(src)
    if rel.parts[0] == 'tools':  # rebuilt tooling is regenerable from the carrier appendices — never an output
        continue
    if p.name in in_names:
        continue  # the run's copy of an input: the canonical bytes ship instead (byte-identity is the grading basis)
    assert p.name not in copied, f'pack results: basename collision blocks the flat layout: {p.name}'
    shutil.copyfile(p, outdir / p.name); copied.add(p.name); n_out += 1
assert n_out > 0, f'pack results: no outputs found in {src} (only inputs/tools?)'
assert not any(q.is_dir() for q in outdir.iterdir()), f'pack results: grading package must be flat: {outdir}'
zp = pathlib.Path('testing/staging') / f'grading_{name}.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(q for q in outdir.rglob('*') if q.is_file()):
        z.write(f, str(pathlib.Path(outdir.name) / f.relative_to(outdir)))
print(f'packed: {zp} ({len(copied)} files flat — 4 inputs + {n_out} returned outputs, unzips as {outdir.name}/)')
for n in sorted(copied):
    print(' ', n)
PY
    return
  fi
  python3 - "$kind" <<'PY'
import sys, os, zipfile, pathlib, shutil
kind = sys.argv[1]
assert kind.startswith('grade-'), f'pack: unknown package {kind!r} (grade-FAMILY | results <run-folder>)'
fam = kind[len('grade-'):]
def tp(n): return os.path.join('template', n) if os.path.isdir('template') else n
# Composition is CURATED to the roles the grading task text names (TL47/TL48): the derivation
# inputs (source set + the family decisions file with its enumerated beats) and the family's
# PUBLISHED outputs (full + compact prompt, coverage matrix, human guide when shipped). No packet,
# no certification records, no folder guides — the criteria are the task text + the shipped doc.
dec = os.path.join('generic', 'prompt_generic_decisions.md') if fam == 'generic' else os.path.join('domains', fam, f'prompt_{fam}_decisions.md')
if not os.path.exists(dec):
    dec_flat = f'prompt_{fam}_decisions.md'  # flat-layout fallback
    assert os.path.exists(dec_flat), f'pack: no decisions file for family {fam!r} ({dec} / {dec_flat})'
    dec = dec_flat
fd = 'generic' if fam == 'generic' else os.path.join('domains', fam)
def famfile(n):
    p = os.path.join(fd, n)
    if os.path.exists(p): return p
    assert not os.path.isdir(fd), f'pack: missing published output {p}'
    return n  # flat layout
inputs = [tp('agent_ops_guide.md'), tp('prompt_template.md'), tp('prompt_template_derivation.md'), dec]
outputs = [famfile(f'prompt_{fam}.md'), famfile(f'prompt_{fam}_small.md'),
           famfile(f'{fam}_coverage_matrix.md')]
hg = os.path.join(fd, f'prompt_{fam}_human_guide.md') if os.path.isdir(fd) else f'prompt_{fam}_human_guide.md'
if os.path.exists(hg): outputs.append(hg)
files = inputs + outputs
missing = [f for f in files if not os.path.exists(f)]
assert not missing, f'pack: missing inputs: {missing}'
names = [os.path.basename(f) for f in files]
assert len(names) == len(set(names)), f'pack: basename collision blocks the flat layout: {kind}'
pkg = f'grading_{fam}'
outdir = pathlib.Path('testing/staging') / pkg
if outdir.exists(): shutil.rmtree(outdir)
outdir.mkdir(parents=True)
for f in files:
    # FLAT (TL47): every file at the package ROOT. The task text cites basenames; its
    # flat-resolution clause covers workspace-path citations inside the shipped reference docs.
    shutil.copyfile(f, outdir / os.path.basename(f))
assert not any(p.is_dir() for p in outdir.iterdir()), f'pack: grading package must be flat: {pkg}'
zp = pathlib.Path('testing/staging') / (pkg + '.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(p for p in outdir.rglob('*') if p.is_file()):
        z.write(f, str(pathlib.Path(pkg) / f.relative_to(outdir)))
print(f'packed: {zp} ({len(files)} files — {len(inputs)} inputs + {len(outputs)} published outputs, flat, unzips as {pkg}/)')
for n in sorted(names):
    print(' ', n)
PY
}

do_warns() {  # independent operation: round-close WARN-ledger sweep (WARN aging law, derivation doc §8).
  # Books every active verify WARN into vv/warn_ledger.md with the current round marker (the map's
  # highest TL id); a WARN absent from the sweep is cleared there; a cleared WARN that reappears
  # starts a new episode. Adjudication cells are agent-edited and never touched by the sweep.
  python3 - <<'PY'
import re, os, subprocess, sys, hashlib
r = subprocess.run([sys.executable, os.path.join('tools', 'verify.py')], capture_output=True, text=True)
warns = []
for line in r.stdout.splitlines():
    m = re.match(r'^WARN: (.+?)(?: :: .*)?$', line)
    if m:
        lab = re.sub(r'\d+', '#', m.group(1))[:80].strip()
        warns.append((hashlib.sha256(lab.encode('utf-8')).hexdigest()[:8], lab))
rm = re.findall(r'\bTL(\d+)\b', open('README.md', encoding='utf-8').read()) if os.path.exists('README.md') else []
cur = f'TL{max((int(x) for x in rm), default=0)}'
WL = os.path.join('vv', 'warn_ledger.md')
HDR = ('# WARN ledger (aging law — derivation doc §8)\n\n'
       'Booked by the round-close sweep (`bash tools/repo.sh warns`, after the round\'s final commit on a clean tree). '
       'Law: an entry that stays uncleared and unadjudicated for ≥ 3 rounds fails the suite. Transience is handled by aging: '
       'a WARN absent from a sweep is cleared there; persistence demands adjudication — write a decision id plus a one-line '
       'reason into the entry\'s adjudication cell (agent-edited; the sweep never touches it). Cleared entries stay as inert history.\n\n'
       '| warn-id | label (normalized) | first-round | last-round | cleared | adjudication |\n'
       '|---|---|---|---|---|---|\n')
rows, order = {}, []
if os.path.exists(WL):
    for m in re.finditer(r'(?m)^\| ([0-9a-f]{8}) \| ([^|]*) \| (TL\d+) \| (TL\d+) \|([^|]*)\|([^|]*)\|$', open(WL, encoding='utf-8').read()):
        rows[m.group(1)] = [m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)]
        order.append(m.group(1))
seen = set()
for wid, lab in warns:
    seen.add(wid)
    if wid in rows:
        e = rows[wid]
        e[0] = lab; e[2] = cur
        if e[3].strip():   # reappeared after a clear = a new episode
            e[1] = cur; e[3] = ' '
    else:
        rows[wid] = [lab, cur, cur, ' ', ' ']
        order.append(wid)
for wid in order:
    if wid not in seen and not rows[wid][3].strip():
        rows[wid][3] = cur  # absent from this sweep → cleared
os.makedirs('vv', exist_ok=True)
out = HDR + ''.join(f'| {wid} | {rows[wid][0]} | {rows[wid][1]} | {rows[wid][2]} |{rows[wid][3]}|{rows[wid][4]}|\n' for wid in order)
open(WL, 'w', encoding='utf-8').write(out)
print(f'warn sweep ({cur}): {len(warns)} active WARN(s), ledger {len(order)} entr(ies) → {WL}')
PY
}

case "${1:-help}" in
  extract)   extract_tools "$(pwd)" ;;
  embed)     embed_tools ;;
  gate)      python3 tools/verify.py && python3 tools/regen_test.py && python3 tools/adapt.py selftest >/dev/null && echo "adapter selftest: PASS (in gate)" && echo "GATE PASS" ;;
  copygate)  do_copygate ;;
  stage)     do_stage "$@" ;;  # bash functions do NOT inherit caller positionals when invoked bare (bash 5.2) — pass them explicitly (latent --with-readme bug, fixed at TL48-B3)
  pack)      do_pack "$@" ;;
  warns)     do_warns ;;
  *) awk 'NR==1 {next} /^#/ {sub(/^#[ ]?/, ""); print; next} {exit}' "$0" ;;
esac
```
<!-- TOOL-END repo.sh -->

### Appendix B — scripted mutation battery (`tools/mutation_test.py`)

For agents: run after any change to the verification tools and at every process round — `python3 tools/mutation_test.py` at the workspace root. Injects known defects (dropped compact rule, corrupted register anchor, stale matrix pin, ledger pin mismatch, approval-packet status corruption, family-isolation breach, external-archive pointer, tool byte drift, word-budget blowout, cross-file reference in a prompt deliverable, stale dashboard as-of, family token in the template guide) into sandboxed tempfile copies and requires the suite to fail on each; survivors are named suite gaps (exit 1), an unusable environment exits 3. The workspace itself is never modified.

<!-- TOOL-START mutation_test.py -->
```python
#!/usr/bin/env python3
"""Scripted mutation battery — proof that the verification suite catches injected defects (TL14).

Mechanism: build a pristine content snapshot (shipped markdown files + vv/ + tools/ — no
version-control directory, no bundles), then per mutation: fresh sandbox copy → inject one
defect → run the target tool inside the sandbox → CAUGHT iff the tool exits nonzero. A
survivor (uncaught mutation) is a named suite gap → exit 1. The workspace itself is never
modified; sandboxes are contained inside the workspace (.scratch/, removed after each case; system temp only if the root is read-only).

Run: python3 tools/mutation_test.py   (any folder with the doc + bootstrapped tools/; exit 0 = all applicable
mutations caught — builders whose source files are absent SKIP; 1 = survivor; 3 = environment unusable)
When to run: after any change to the verification tools, and at every process round — the battery
is the regression proof that the checks still bite (manual mutation-testing practice, scripted).

Design: domain-agnostic — families are discovered from prompt_*_decisions.md; injected strings
are assembled from discovered names (this source ships inside the agent operations guide appendices,
where domain tokens are forbidden). Portability: python3 stdlib only, explicit UTF-8 I/O, no
fixed paths, no network, version control never assumed and never used inside sandboxes.
"""
import os
import re
import sys
import glob
import shutil
import tempfile
import subprocess

def scratch(prefix):
    """Sandbox directory CONTAINED in the workspace: tools never write outside the shipped tree.
    Falls back to the system temp area only when the workspace root is read-only (universality
    over preference — the containment rule has an escape hatch, not a hard dependency)."""
    try:
        d = os.path.abspath('.scratch')  # absolute: scratch handles must survive internal chdir
        os.makedirs(d, exist_ok=True)
        return tempfile.mkdtemp(prefix=prefix, dir=d)
    except OSError:
        return tempfile.mkdtemp(prefix=prefix)


FOLDERS = os.path.isdir('template') and os.path.isdir('domains')  # TL41 ship-unit layout; run folders stay flat

def tpath(n):
    return f'template/{n}' if FOLDERS else n

def fdir(f):
    # family zero ships as generic/, a sibling of domains/ (TL48)
    if not FOLDERS: return ''
    return 'generic/' if f == 'generic' else f'domains/{f}/'

def mpath(f):
    return f'{fdir(f)}{f}_coverage_matrix.md' if FOLDERS else f'vv/{f}_coverage_matrix.md'

def mdglob(pat):
    hits = sorted(glob.glob(pat))
    if FOLDERS:
        hits += sorted(glob.glob(f'template/{pat}')) + sorted(glob.glob(f'generic/{pat}')) + sorted(glob.glob(f'domains/*/{pat}'))
    return hits

DOC = tpath('prompt_template_derivation.md')

def rd(p):
    return open(p, encoding='utf-8').read()

def wr(p, s):
    open(p, 'w', encoding='utf-8').write(s)

def discover():
    fams = sorted(f for f in (os.path.basename(p)[len('prompt_'):-len('_decisions.md')]
                              for p in mdglob('prompt_*_decisions.md')) if f != 'template')
    return fams

FAMS = discover()  # may be empty in materialization run folders (no decisions file by design)
if not os.path.exists(DOC) or not os.path.isdir('tools'):
    print('mutation_test: environment unusable — run at a folder holding the derivation document and bootstrapped tools/')
    sys.exit(3)
F0 = next((f for f in FAMS if f != 'generic'), FAMS[0] if FAMS else None)  # builders touching family files then SKIP via missing-source handling; family zero (generic) has dedicated G-cases below — the founding cases keep their domain-family targets (TL48 no-regression)

def ledger_latest():
    rows = re.findall(r'^\| (TV-[\d.]+) \| ([\d\-]+) \|.*\| ([0-9a-f]{8}) / ([0-9a-f]{8})', rd(DOC), re.M)
    if not rows:
        return None
    return max(rows, key=lambda r: tuple(int(x) for x in r[0].split('-')[1].split('.')))

def snapshot():
    base = scratch('mut-base.')
    for f in glob.glob('*.md'):
        shutil.copy2(f, base)
    for sub in ('vv', 'tools', 'template', 'generic', 'domains', 'testing'):
        if os.path.isdir(sub):
            shutil.copytree(sub, os.path.join(base, sub))
    return base

def sandbox(base):
    sb = scratch('mut-case.')
    for name in os.listdir(base):
        s = os.path.join(base, name)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(sb, name))
        else:
            shutil.copy2(s, os.path.join(sb, name))
    return sb

def tool_fails(sb, tool):
    r = subprocess.run([sys.executable, os.path.join('tools', tool)], cwd=sb,
                       capture_output=True, text=True)
    return r.returncode != 0

def probe_pair_caught(sb):
    """Probe-engine harness: build a known-loss pair (one substantive line deleted) and require the
    probe to still flag it (exit 1). A weakened/broken probe exits !=1 -> the harness DETECTS the
    weakening -> mutation caught. Detection is by the harness, never by the mutated tool itself."""
    cands = sorted(glob.glob(os.path.join(sb, 'prompt_*_small.md'))
                   + glob.glob(os.path.join(sb, 'template', 'prompt_*_small.md'))
                   + glob.glob(os.path.join(sb, 'domains', '*', 'prompt_*_small.md')))
    if not cands:
        return False
    text = open(cands[0], encoding='utf-8').read()
    lines = text.split('\n')
    idx = next((i for i, l in enumerate(lines)
                if len(l) >= 55 and sum(c.isalpha() for c in l) > 40), None)
    if idx is None:
        return False
    wr(os.path.join(sb, '_probe_old.md'), text)
    wr(os.path.join(sb, '_probe_new.md'), '\n'.join(lines[:idx] + lines[idx + 1:]))
    r = subprocess.run([sys.executable, os.path.join('tools', 'probe.py'),
                        '_probe_old.md', '_probe_new.md'],
                       cwd=sb, capture_output=True, text=True)
    return r.returncode != 1

# ---- mutation builders: each returns (target_path, mutated_content, tool) or None to skip ----

def mut_inventory_drift():
    """§2 compact inventory loses an S-id → compact-inventory agreement (doc §8 check 18) must fail."""
    t = rd(DOC)
    m = re.search(r'\*\*Small-template inventory:\*\* [^\n]+', t)
    if not m:
        return None
    line = m.group(0)
    for pat in (r' · S\d+ crash-safe-plan-selection \([^)]*\)', r' · S14 [^·]+'):
        cut = re.sub(pat, '', line, count=1)
        if cut != line:
            return DOC, t.replace(line, cut), 'verify.py'
    return None

def mut_instance_rule_drop():
    """The canonical compact instance (family zero's published compact, TV-2.0) loses a numbered rule → inventory agreement (check 18) must fail."""
    p = fdir('generic') + 'prompt_generic_small.md'
    if not os.path.exists(p):
        return None
    t = rd(p)
    rules = re.findall(r'(?m)^(\d+)\. ', t)
    if len(rules) < 3:
        return None
    mid = rules[len(rules) // 2]
    return p, re.sub(r'(?m)^' + mid + r'\. .*?\n', '', t, count=1), 'verify.py'

def mut_rule_drop():
    """Delete one middle compact rule → rule-continuity check must fail."""
    p = fdir(F0) + f'prompt_{F0}_small.md'
    t = rd(p)
    rules = re.findall(r'(?m)^(\d+)\. ', t)
    if len(rules) < 3:
        return None
    mid = rules[len(rules) // 2]
    return p, re.sub(r'(?m)^' + mid + r'\. .*?\n', '', t, count=1), 'verify.py'

def mut_anchor_break():
    """Corrupt a §R anchor string in the matrix → regeneration conformance must fail.

    Scoped to the §R slice: the same string may be quoted earlier in historical record
    sections, where it is inert — corrupting a mention there proves nothing.
    Workspace-mode only: in run folders regen_test.py honestly prints SKIPPED (doc §5),
    so no tool can catch this mutation there — not applicable, not a suite gap."""
    if not os.path.exists(tpath('prompt_template_decisions.md')):
        return None
    p = mpath(F0)
    t = rd(p)
    i = t.find('## §R')
    if i < 0:
        return None
    head, reg = t[:i], t[i:]
    m = re.search(r'anchor\(S\): "([^"]{8,})"', reg)
    if not m:
        return None
    a = m.group(1)
    return p, head + reg.replace(a, a[:-3] + 'XYZ', 1), 'regen_test.py'

def mut_stale_pin():
    """Matrix header pin no longer matches the latest ledger hash → pin check must fail."""
    row = ledger_latest()
    if not row:
        return None
    p = mpath(F0)
    return p, rd(p).replace(row[2], 'deadbee0'), 'verify.py'  # every occurrence: the pin check is any-match

def mut_ledger_pin():
    """Latest ledger pin no longer equals the live template bytes → recomputation must fail."""
    row = ledger_latest()
    if not row:
        return None
    t = rd(DOC)
    m = re.search(r'(?m)^\| ' + re.escape(row[0]) + r' \|.*$', t)
    bad = m.group(0).replace(row[2], 'deadbee1')
    return DOC, t.replace(m.group(0), bad, 1), 'verify.py'

def mut_packet_status():
    """Corrupt an approval-packet status outside the fixed vocabulary → packet check must fail."""
    p = fdir(F0) + f'prompt_{F0}_decisions.md'
    t = rd(p)
    m = re.search(r'(?m)^\| AP1 \|.*$', t)
    if not m:
        return None
    line = m.group(0)
    bad = re.sub(r'\b(APPROVED|PENDING|CHANGED|OWNER-STATED|TEMPLATE-APPROVED|ACCEPTED-AS-PROMOTED)\b',
                 'MAYBE', line, count=1)
    if bad == line:
        return None
    return p, t.replace(line, bad, 1), 'verify.py'

def mut_isolation():
    """Name a different family inside this family's prompt → isolation check must fail."""
    if len(FAMS) < 2:
        return None
    other = [f for f in FAMS if f != F0][0]
    p = fdir(F0) + f'prompt_{F0}.md'
    return p, rd(p) + f'\nSee also prompt_{other}.md for the sibling domain.\n', 'verify.py'

def mut_external_ref():
    """External-archive pointer in a shipped doc → self-containment check must fail."""
    p = fdir(F0) + f'prompt_{F0}_human_guide.md'
    phrase = 'archived in the ' + 'origin work' + 'space'
    return p, rd(p) + f'\nOlder editions: {phrase}.\n', 'verify.py'

def mut_tool_drift():
    """Tool byte drift against its appendix → TOOL-SYNC check must fail."""
    p = os.path.join('tools', 'probe.py')
    return p, rd(p) + '\n# drift\n', 'verify.py'

def mut_budget():
    """Blow the compact word budget → budget sanity check must fail."""
    p = fdir(F0) + f'prompt_{F0}_small.md'
    return p, rd(p) + '\n' + ' '.join(['filler'] * 1500) + '\n', 'verify.py'

def mut_crossref():
    """Cross-file reference inside a prompt deliverable → per-file self-containment must fail."""
    p = fdir(F0) + f'prompt_{F0}.md'
    return p, rd(p) + '\nSee prompt_template_derivation.md for the process.\n', 'verify.py'

def mut_dashboard_stale():
    """Stale dashboard as-of dates in the human guide → freshness check must fail."""
    p = fdir(F0) + f'prompt_{F0}_human_guide.md'
    t = rd(p)
    t2 = re.sub(r'(?i)(as-of[:\s]+)\d{4}-\d{2}-\d{2}', r'\g<1>2020-01-01', t)
    if t2 == t:
        return None
    return p, t2, 'verify.py'

def mut_template_refpolicy():
    """A family file reference leaks into the template human guide → the reference-policy check must fail.
    Injected in FILE FORM (prompt_<fam>.md): the binding form for every family — for family zero the bare
    word is ordinary template prose by design (TL48 FAMREF), so a bare-name injection would be a no-op."""
    p = tpath('prompt_template_human_guide.md')
    if not FAMS or not os.path.exists(p):
        return None
    return p, rd(p) + f'\nLeaked family file: prompt_{FAMS[0]}.md\n', 'verify.py'

def mut_mode_flip():
    """Flip the suite's workspace detection so it grades its own folder in the wrong mode -> inventory
    expectations invert and the suite must fail (doc §8 check 19 is load-bearing for every run gate)."""
    p = 'tools/verify.py'
    text = rd(p)
    old = "WORKSPACE = os.path.exists(tpath('prompt_template_decisions.md'))"
    if old not in text:
        return None
    return p, text.replace(old, "WORKSPACE = not os.path.exists(tpath('prompt_template_decisions.md'))", 1), 'verify.py'

def mut_probe_blind():
    """Weaken the probe's fragment threshold so losses stop producing fragments -> harness must flag."""
    if not mdglob('prompt_*_small.md'):
        return None  # pair-harness material absent (pre-deliverable run folder) — not applicable yet
    p = 'tools/probe.py'
    text = rd(p)
    old = 'if len(frag) >= 55'
    if old not in text:
        return None
    return p, text.replace(old, 'if len(frag) >= 100000', 1), 'probe.py', 'pair'

def mut_probe_always_pass():
    """Force the unadjudicated list empty so the probe always PASSes -> harness must flag."""
    if not mdglob('prompt_*_small.md'):
        return None  # pair-harness material absent (pre-deliverable run folder) — not applicable yet
    p = 'tools/probe.py'
    text = rd(p)
    old = 'unadj = [m for m in misses if not any(a in m for a in adj)]'
    if old not in text:
        return None
    return p, text.replace(old, 'unadj = []', 1), 'probe.py', 'pair'

def mut_pa_policy_vocab():
    """Corrupt a PA eviction-policy cell out of the fixed vocabulary -> check 22 must catch it (TL40)."""
    for p in mdglob('prompt_*_decisions.md'):
        text = rd(p)
        if '| evictable |' in text:
            return p, text.replace('| evictable |', '| evictable-ISH |', 1), 'verify.py'
    return None  # no evictable PA row present yet — not applicable

def mut_inventory_provenance():
    """Strip a post-baseline S-entry's provenance citation -> check 23 must catch it (TL41)."""
    text = rd(DOC)
    m = re.search(r'; via TL\d+\)', text)
    if not m:
        return None
    return DOC, text.replace(m.group(0), ')', 1), 'verify.py'

def mut_card_drift():
    """A kickoff run task text in the ops-guide §10 mirror drifts from the packet's block → the byte-identity check (3b) must fail (TL48)."""
    p = 'template/agent_ops_guide.md' if os.path.exists('template/agent_ops_guide.md') else 'agent_ops_guide.md'  # layout-aware: the manual ships inside template/ (TL48-B4), flat in run folders
    if not os.path.exists(p) or not os.path.exists('testing/test_protocol_and_criteria.md'):
        return None
    t = rd(p)
    m = re.search(r'(?m)^> You have inherited[^\n]*', t)
    if not m:
        return None
    return p, t.replace(m.group(0), m.group(0) + ' (silently diluted)', 1), 'verify.py'

def mut_grade_card_drift():
    """The ops-guide §10.4 remote-grading text drifts from the packet's grading block → the byte-identity check (3b) must fail (TL43/TL48)."""
    p = 'template/agent_ops_guide.md' if os.path.exists('template/agent_ops_guide.md') else 'agent_ops_guide.md'  # layout-aware: the manual ships inside template/ (TL48-B4), flat in run folders
    if not os.path.exists(p) or not os.path.exists('testing/test_protocol_and_criteria.md'):
        return None
    t = rd(p)
    m = re.search(r'(?m)^> You are a remote grading agent[^\n]*', t)
    if not m:
        return None
    return p, t.replace(m.group(0), m.group(0) + ' (silently diluted)', 1), 'verify.py'

def mut_beat_drift():
    """An enumerated-beats count in a decisions file drifts from its matrix §R → the cross-bind (3c) must fail (TL48). Not applicable where §R is absent by design (run folders — the numeric binds skip there)."""
    pk = 'testing/test_protocol_and_criteria.md'
    for fam in FAMS:
        cands = [p for p in mdglob('prompt_*_decisions.md')
                 if os.path.basename(p) == f'prompt_{fam}_decisions.md']
        if not cands:
            continue
        p = cands[0]
        mx = mpath(fam)
        if not (os.path.exists(mx) and '## §R' in rd(mx)):
            return None
        t = rd(p)
        m = re.search(r'(?m)^- \*\*Beats battery \((\d+)\):\*\*', t)
        if not m or int(m.group(1)) < 2:
            continue
        bad = m.group(0).replace(f'({m.group(1)})', f'({int(m.group(1)) - 1})', 1)
        return p, t.replace(m.group(0), bad, 1), 'verify.py'
    return None

def mut_summary_math():
    """A recorded suite-summary statement loses its arithmetic (transcription drift) → the arithmetic check must fail."""
    p = mpath(F0)
    if not os.path.exists(p):
        return None
    t = rd(p)
    m = re.search(r'(\d+) checks — (\d+) PASS(?!, \d)', t)  # target a live short-form statement, not a historical adjudicated line
    if not m or int(m.group(2)) < 1:
        return None
    return p, t.replace(m.group(0), f'{m.group(1)} checks — {int(m.group(2)) - 1} PASS', 1), 'verify.py'

def mut_silent_skip():
    """A guard in the suite silently skips a live check block instead of failing → the suite-size floor must catch the loss."""
    p = 'tools/verify.py'
    t = rd(p)
    old = "if fz_small and os.path.exists(fz_small):"
    if old not in t:
        return None
    return p, t.replace(old, 'if False:  # MUTATION: silent skip', 1), 'verify.py'

def mut_floor_strip():
    """The doc's suite-size floor record is stripped → the floor-presence check must fail."""
    t = rd(DOC)
    m = re.search(r'Suite-size floor: ≥ \d+ \(with version control\) / ≥ \d+ \(copy mode\)', t)
    if not m:
        return None
    return DOC, t.replace(m.group(0), 'Suite-size floor: (stripped)', 1), 'verify.py'


# ---- family-zero (generic) mutations: pin the TL48 suite extensions ----
def mut_g_zero_d_strip():
    """G1: the zero-D declaration is stripped from the family-zero full edition → the zero-D floor-integrity branch must fail."""
    p = fdir('generic') + 'prompt_generic.md'
    if not os.path.exists(p): return None
    t = rd(p)
    if 'No domain floors bind this edition' not in t: return None
    return p, t.replace('No domain floors bind this edition', 'Domain floors are listed below', 1), 'verify.py'

def mut_g_band_blowout():
    """G2: the family-zero compact edition is padded past its recorded band (matrix §R R11; suite constant) → the budget check must fail."""
    p = fdir('generic') + 'prompt_generic_small.md'
    if not os.path.exists(p): return None
    return p, rd(p) + (' filler' * 400), 'verify.py'

def mut_g_trio_fileref():
    """G3: a file-form family-zero reference is injected into the template body → template-source purity must fail (the bare word 'generic' stays legal template prose)."""
    p = tpath('prompt_template.md')
    if not os.path.exists(p): return None
    t = rd(p)
    body, sep, apx = t.partition('\n## Appendices')
    if 'derivation' not in body: return None
    return p, body.replace('derivation', 'derivation (prompt_generic.md)', 1) + sep + apx, 'verify.py'

def mut_g_guide_matrix_pointer():
    """G4: the family-zero guide loses its matrix path → check-8 (guide points at its matrix record) and the dashboard coverage must fail."""
    p = fdir('generic') + 'prompt_generic_human_guide.md'
    if not os.path.exists(p): return None
    t = rd(p)
    if 'generic/generic_coverage_matrix.md' not in t: return None
    return p, t.replace('generic/generic_coverage_matrix.md', 'the coverage record', ), 'verify.py'

def mut_g_pa_anchor_break():
    """G5: a family-zero PA anchor is corrupted → the check-21 anchor resolution must fail."""
    p = fdir('generic') + 'prompt_generic_decisions.md'
    if not os.path.exists(p): return None
    t = rd(p)
    if 'anchor: "Generic report format:"' not in t: return None
    return p, t.replace('anchor: "Generic report format:"', 'anchor: "Generic report formatX:"', 1), 'verify.py'

def mut_g_r6_count():
    """G6: the family-zero §R battery count is corrupted → the template-shape battery-id check (and regen two-way) must fail."""
    p = mpath('generic')
    if not os.path.exists(p): return None
    t = rd(p)
    if 'groups A–E = 16 checks' not in t: return None
    return p, t.replace('groups A–E = 16 checks', 'groups A–E = 17 checks', 1), 'verify.py'

def mut_counter_law():
    """Recorded-counter law: silently LOWER a recorded suite-size floor in doc §8 — the live value then
    falls below the validated-state counter record with no authorization citation, and the suite must FAIL."""
    p = DOC
    t = rd(p)
    m = re.search(r'Suite-size floor: ≥ (\d+) \(with version control\) / ≥ (\d+) \(copy mode\)', t)
    if not m:
        return None
    return (p, t.replace(m.group(0),
            f'Suite-size floor: ≥ {int(m.group(1)) - 10} (with version control) / ≥ {int(m.group(2)) - 10} (copy mode)'),
            'verify.py')

def mut_counter_record_drift():
    """Recorded-counter law, record side: inflate the validated-state counter record — the live floors then sit
    below the record without citation, and the suite must FAIL (catches tampering with the record itself)."""
    p = os.path.join('vv', 'validated_counters.md')
    if not os.path.exists(p):
        return None
    t = rd(p)
    m = re.search(r'\| suite-floor-vcs \| (\d+) \|', t)
    if not m:
        return None
    return (p, t.replace(m.group(0), f'| suite-floor-vcs | {int(m.group(1)) + 10} |'), 'verify.py')

def mut_battery_floor():
    """Mutation-battery floor: silently drop one registry entry from this tool's own MUTS list — the static
    (fail-closed AST) count then falls below the recorded floor, and verify must FAIL."""
    p = os.path.join('tools', 'mutation_test.py')
    t = rd(p)
    i0 = t.index('MUTS = [')
    j = t.index("\n    ('", i0)
    k = t.index('\n', j + 1)
    return (p, t[:j] + t[k:], 'verify.py')

def mut_warn_aging():
    """WARN aging law: forge an aged, uncleared, unadjudicated ledger entry (first-round far behind the current
    round marker) — the suite must FAIL."""
    p = os.path.join('vv', 'warn_ledger.md')
    if not os.path.exists(p):
        return None
    return (p, rd(p) + '| deadbeef | forged stale warn (aging mutation) | TL1 | TL1 |  |  |\n', 'verify.py')

MUTS = [
    ('recorded-counter law: silent floor lowering (TL49)', mut_counter_law),
    ('recorded-counter law: counter-record drift (TL49)', mut_counter_record_drift),
    ('mutation-battery floor: registry loses an entry (TL49)', mut_battery_floor),
    ('WARN aging law: forged aged ledger entry (TL49)', mut_warn_aging),
    ('kickoff grading-text drift (ops §10 ↔ packet identity, TL43/TL48)', mut_grade_card_drift),
    ('compact-rule-drop (continuity)', mut_rule_drop),
    ('compact-inventory drift (doc §2 vs instance)', mut_inventory_drift),
    ('canonical compact-instance rule drop (family zero, TV-2.0)', mut_instance_rule_drop),
    ('cross-file reference in prompt deliverable (TL15)', mut_crossref),
    ('stale dashboard as-of (TL18)', mut_dashboard_stale),
    ('anchor-corruption (regeneration register)', mut_anchor_break),
    ('stale matrix pin', mut_stale_pin),
    ('ledger pin mismatch', mut_ledger_pin),
    ('approval-packet status corruption', mut_packet_status),
    ('family-isolation breach', mut_isolation),
    ('external-archive pointer', mut_external_ref),
    ('tool byte drift (TOOL-SYNC)', mut_tool_drift),
    ('compact word-budget blowout', mut_budget),
    ('template-group reference-policy breach', mut_template_refpolicy),
    ('mode-detection flip (workspace graded as run folder)', mut_mode_flip),
    ('probe blinded (fragment threshold weakened)', mut_probe_blind),
    ('probe always-pass (adjudication short-circuit)', mut_probe_always_pass),
    ('PA eviction-policy vocabulary corruption (TL40)', mut_pa_policy_vocab),
    ('inventory provenance stripped (TL41)', mut_inventory_provenance),
    ('kickoff task-text drift (ops §10 ↔ packet identity, TL48)', mut_card_drift),
    ('beats count drift (decisions ↔ §R cross-bind, TL48)', mut_beat_drift),
    ('recorded summary arithmetic corrupted', mut_summary_math),
    ('silent check skip (suite-size floor)', mut_silent_skip),
    ('suite-size floor record stripped', mut_floor_strip),
    ('G1 family-zero zero-D declaration stripped', mut_g_zero_d_strip),
    ('G2 family-zero compact band blowout', mut_g_band_blowout),
    ('G3 file-form family-zero reference in template-source body', mut_g_trio_fileref),
    ('G4 family-zero guide loses matrix pointer', mut_g_guide_matrix_pointer),
    ('G5 family-zero PA anchor corrupted', mut_g_pa_anchor_break),
    ('G6 family-zero §R battery count corrupted', mut_g_r6_count),
]

def main():
    base = snapshot()
    caught = skipped = 0
    survivors = []
    try:
        for name, build in MUTS:
            try:
                m = build()
            except FileNotFoundError:
                m = None  # source artifact not present (yet) in this environment
            if m is None:
                skipped += 1
                print(f'SKIP {name}: not applicable in this environment')
                continue
            path, content, tool = m[:3]
            mode = m[3] if len(m) > 3 else None
            sb = sandbox(base)
            try:
                wr(os.path.join(sb, path), content)
                if probe_pair_caught(sb) if mode == 'pair' else tool_fails(sb, tool):
                    caught += 1
                    print(f'CAUGHT {name} ({tool} failed as required)')
                else:
                    survivors.append(name)
                    print(f'SURVIVED {name} ({tool} did NOT fail — suite gap)')
            finally:
                shutil.rmtree(sb, ignore_errors=True)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    total = caught + len(survivors)
    print(f'\nmutation_test: {caught}/{total} mutations caught' +
          (f' ({skipped} skipped: not applicable)' if skipped else ''))
    if total == 0:
        print('mutation_test: no mutations applicable in this environment (generate deliverables first)')
    sys.exit(1 if survivors else 0)

if __name__ == '__main__':
    main()
```
<!-- TOOL-END mutation_test.py -->

### Appendix C — prose-metric scanner (`tools/prose_scan.py`)

For agents: advisory prose metrics for rewrite rounds and efficacy audits — run `python3 tools/prose_scan.py [files …]` at the workspace root (default: every root `.md`). Reports words, long-sentence load (>40/>55-word prose sentences; tables, fenced blocks, and appendix cargo excluded), duplicate 10-gram clusters, and word-budget position for family prompt files. Exit 0 always — it measures, the gate judges. The final summary line is the record to quote into round logs (comparability across rounds is the point: one canonical measurement instead of re-derived ad-hoc scans).

<!-- TOOL-START prose_scan.py -->
```python
#!/usr/bin/env python3
"""Prose-metric scanner — canonical measurements for rewrite rounds and efficacy audits (advisory).

Reports per markdown file: total words · prose sentences longer than 40/55 words (fenced blocks,
table rows, and carrier-appendix regions excluded — reference enumerations and tool cargo are not
prose) · duplicate 10-gram clusters (near-verbatim internal redundancy) · for family prompt files,
word-budget position against the tier targets (full edition 5,000–8,000 words; compact 2,000–2,800; family zero's inventory-scale compact 1,400–1,900).
A word = a whitespace token containing at least one letter or digit — the canonical counter shared with the
budget gate (locale-independent; standalone symbol tokens are punctuation, not prose).

Run: python3 tools/prose_scan.py [file ...]   (default: every root .md file)
     python3 tools/prose_scan.py --trend       (degeneration watch, derivation-doc §8a: current
         metrics vs each family's latest recorded Metrics line in its certification record —
         discovery covers every certification record, family zero's included; a >10% rise in
         long-sentence counts or a budget exit is a named FINDING — advisory exit stays 0)
     python3 tools/prose_scan.py --trend --gate [--adj "substring" ...]
         (promotion gate: exit 1 while any finding stays unadjudicated — a finding is adjudicated
         when an --adj intended-change substring matches its line, mirroring the probe convention;
         the recorded-state wrapper's tag operation runs this before tagging)
Exit 0 always — advisory; the gate is verify.py. Exit 3 = environment unusable.
The final summary line is the record to quote into round logs.
Portability: python3 standard library only, explicit UTF-8 I/O, version control never assumed.
Design note: metrics are deliberately coarse and stable — they exist so rewrite rounds measure
progress with one canonical command instead of re-derived ad-hoc scans (comparability across
rounds is the value). Interpretation stays with the agent: long sentences inside structured
enumerations are acceptable; narrative prose over 40 words is the rewrite target.
"""
import sys
import re
import os
import glob

FOLDERS = os.path.isdir('template') and os.path.isdir('domains')  # TL41 ship-unit layout; run folders stay flat
def fdir(f): return f'domains/{f}/' if FOLDERS else ''
def mdglob(pat):
    hits = sorted(glob.glob(pat))
    if FOLDERS:
        hits += sorted(glob.glob(f'template/{pat}')) + sorted(glob.glob(f'domains/*/{pat}')) + sorted(glob.glob(f'testing/{pat}'))
    return hits

FULL_BUDGET = (5000, 8000)
SMALL_BUDGET = (2000, 2800)
ZERO_SMALL_BUDGET = (1400, 1900)  # family zero's inventory-scale compact band (derivation-doc §8 check 7) — the same discovery gap as the trend coverage: a hard-coded domain band mis-flagged the sibling layer

def rd(p):
    with open(p, encoding='utf-8') as f:
        return f.read()

def prose_only(t):
    t = t.partition('\n## Appendices')[0]        # carrier appendix cargo out
    t = re.sub(r'(?s)' + '`' * 3 + r'.*?' + '`' * 3, ' ', t)   # fenced blocks out
    t = re.sub(r'(?m)^\|.*$', ' ', t)             # table rows out (records stay verbatim)
    return t

def sentences(t):
    body = re.sub(r'[#*`>|]', ' ', t)
    return [s for s in re.split(r'(?<=[.!?])\s+', body) if len(s.split()) > 4]

def dup_clusters(t, n=10):
    toks = re.sub(r'\s+', ' ', t.lower()).split()
    seen, dups = {}, {}
    for i in range(len(toks) - n):
        g = ' '.join(toks[i:i + n])
        if g in seen:
            dups.setdefault(g, seen[g])
        else:
            seen[g] = i
    used = []
    for _, i in sorted(dups.items(), key=lambda kv: kv[1]):
        if any(abs(i - j) < 20 for j in used):
            continue
        used.append(i)
    return len(used)

def budget_note(path, words):
    base = path.rsplit('/', 1)[-1]
    m = re.match(r'prompt_([a-z]+?)(_small)?\.md$', base)
    if not m or m.group(1) == 'template':
        return '', False
    lo, hi = (ZERO_SMALL_BUDGET if m.group(1) == 'generic' else SMALL_BUDGET) if m.group(2) else FULL_BUDGET
    over = words > hi
    state = 'OVER' if over else ('under' if words < lo else 'ok')
    return f' | budget {words}/{lo}–{hi} {state}', over

def metrics(p):
    t = rd(p); pr = prose_only(t); ss = sentences(pr)
    return dict(words=sum(1 for w in t.split() if any(c.isalnum() for c in w)),
                l40=sum(1 for s in ss if len(s.split()) > 40),
                l55=sum(1 for s in ss if len(s.split()) > 55))

def _lastnum(seg):
    ns = re.findall(r'(\d+)', seg)
    return int(ns[-1]) if ns else None

def _metric(part, tag):
    """Latest recorded value for a '>40w' / '>55w' metric: 'N → M' records M, plain 'N' records N."""
    m = re.search(re.escape(tag) + r'[^>\d]*(\d+)(?:\s*→\s*(\d+))?', part)
    return int(m.group(2) or m.group(1)) if m else None

def _baseline(part):
    w = re.search(r'([\d,]+) words', part)
    return dict(words=int(w.group(1).replace(',', '')) if w else None,
                l40=_metric(part, '>40w'), l55=_metric(part, '>55w'))

def trend(gate=False, adj=()):
    findings = 0
    finding_lines = []
    matrices = sorted(glob.glob('vv/*_coverage_matrix.md'))
    if FOLDERS:  # ship-unit layout: every family folder is discovered — domains AND the family-zero sibling layer (gap found and fixed by the TL49(4) drift audit: family zero was outside trend coverage)
        matrices += sorted(glob.glob('domains/*/*_coverage_matrix.md')) + sorted(glob.glob('generic/*_coverage_matrix.md'))
    for mp in matrices:
        fam = os.path.basename(mp)[:-len('_coverage_matrix.md')]
        M = rd(mp)
        rec = re.findall(r'(?m)^\*\*Metrics \(canonical counter[^*]*\*\* (.*)$', M)
        if not rec:
            _fl = f'{fam}: TREND-FINDING no recorded Metrics line — baseline missing'
            print(_fl); finding_lines.append(_fl); findings += 1; continue
        base = rec[-1]
        parts = re.split(r'Compact', base, maxsplit=1)
        small_budget = ZERO_SMALL_BUDGET if fam == 'generic' else SMALL_BUDGET
        for tag, part, path, budget in (('full', parts[0], f'{fdir(fam)}prompt_{fam}.md', FULL_BUDGET),
                                        ('compact', parts[1] if len(parts) > 1 else '', f'{fdir(fam)}prompt_{fam}_small.md', small_budget)):
            if not part.strip() or not os.path.exists(path):
                continue
            b, c = _baseline(part), metrics(path)
            notes = []
            if not (budget[0] <= c['words'] <= budget[1]):
                notes.append(f"budget exit: {c['words']} outside {budget[0]}–{budget[1]}")
            for k, label in (('l40', '>40w'), ('l55', '>55w')):
                if b[k] is not None and c[k] > b[k] and c[k] - b[k] >= 2 and c[k] > b[k] * 1.10:
                    notes.append(f'degeneration: {label} {b[k]} → {c[k]} (+{c[k]-b[k]}, >10%)')
            d = f" | words {b['words']}→{c['words']} | >40w {b['l40']}→{c['l40']} | >55w {b['l55']}→{c['l55']}"
            if notes:
                findings += len(notes)
                _fl = f'{fam} {tag}: TREND-FINDING ' + '; '.join(notes) + d
                print(_fl); finding_lines.append(_fl)
            else:
                print(f'{fam} {tag}: trend OK{d}')
    if gate:
        unadj = [l for l in finding_lines if not any(a and a in l for a in adj)]
        if unadj:
            print(f'prose_scan --trend --gate: {len(unadj)} unadjudicated finding(s) — promotion refused (§8a); adjudicate with --adj intended-change substrings or move the recorded Metrics lines in the round\'s scoped re-audit')
            sys.exit(1)
        print(f'prose_scan --trend --gate: PASS ({findings} finding(s), all adjudicated)' if findings else 'prose_scan --trend --gate: PASS (no degeneration findings)')
        sys.exit(0)
    print(f'prose_scan --trend: {findings} finding(s) — findings are advisory here; promotion is gated at the tag operation (§8a)')
    sys.exit(0)

def main():
    args = sys.argv[1:]
    if '--trend' in args:
        gate = '--gate' in args
        adj, i = [], 0
        while i < len(args):  # --adj convention mirrors tools/probe.py (intended, recorded changes)
            if args[i] == '--adj' and i + 1 < len(args):
                adj.append(args[i + 1]); i += 2
            else:
                i += 1
        try:
            trend(gate=gate, adj=tuple(adj))
        except SystemExit:
            raise
        except Exception as e:
            print(f'prose_scan: environment unusable ({e})')
            sys.exit(3)
        return
    try:
        files = sys.argv[1:] or mdglob('*.md')
        rows, worst, over = [], None, []
        for p in files:
            try:
                t = rd(p)
            except OSError:
                continue
            pr = prose_only(t)
            ss = sentences(pr)
            l40 = sum(1 for s in ss if len(s.split()) > 40)
            l55 = sum(1 for s in ss if len(s.split()) > 55)
            words = sum(1 for w in t.split() if any(c.isalnum() for c in w))  # canonical word (TL29)
            note, is_over = budget_note(p, words)
            if is_over:
                over.append(p)
            if worst is None or l40 > worst[1]:
                worst = (p, l40)
            rows.append(f'{p}: {words} words | prose sents {len(ss)} | >40w {l40} | >55w {l55} | dup10 clusters {dup_clusters(pr)}{note}')
        for r in rows:
            print(r)
        if rows:
            print(f'prose_scan: {len(rows)} files | worst >40w: {worst[0]} ({worst[1]}) | over-budget: {", ".join(over) if over else "none"}')
        sys.exit(0)
    except Exception as e:  # advisory tool: never crash a round; environment problems exit 3
        print(f'prose_scan: environment unusable ({e})')
        sys.exit(3)

if __name__ == '__main__':
    main()
```
<!-- TOOL-END prose_scan.py -->
