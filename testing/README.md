# testing/ — folder guide (human + agent facing; ship-optional, workspace-side)

Everything the owner needs to run the blind tests and to ship grading to a remote agent.
This guide never travels into a run folder (the staging command ships only the family folder
guides, and only on its explicit readme flag); the grading packages never carry folder guides —
their composition is curated to what the grading task text names.

## What is in here, classified

| File | Class | Role |
|---|---|---|
| `test_protocol_and_criteria.md` | **input** (owner kit) | The test protocol: setup per test, the paste-ready task texts (three run texts + the one remote-grading text), the fleet, results-ingest, pass criteria. Its task blocks mirror byte-identically into `agent_ops_guide.md` §10 (mechanically checked — edit the protocol, re-stage; never hand-edit a mirror). |
| `suite_regression_battery.md` | **input** (owner kit) | The live-model conformance battery for tool changes: canonical scenarios, judge protocol, scorecard template. |

The standalone prompt cards retired with TL48: the kickoff texts live in the protocol and ride
into every package inside the ops guide (§10).

**Outputs** (generated, never in this folder's tracked set) — `testing/staging/` carries:
**`generation_<family>/`** = the generation packages, one per family (generic, quant,
prompteng), each a self-contained folder + zip: the minimum source set + that family's decisions
file, kickoff prompts inside the packed ops guide §10 (`bash tools/repo.sh stage
[--with-readme]`); **`results/`** = each returned run's outputs, one folder per run (owner data —
staging never removes it; its HOWTO carries the naming convention); **`grading_<family>/`** =
the grading packages for a remote grading agent, who needs no access to this workspace: one per
family — `stage` builds them all, `bash tools/repo.sh pack grade-<family>` rebuilds any one —
each a self-contained FLAT folder + zip holding the derivation inputs + outputs only (TL48):
large template, family decisions file, ops guide, derivation doc, the published large + compact
prompts, the human guide when shipped, the family folder guide when present; and
**`grading_<run>/`** = a returned run's own package — `… pack results <run-folder>` writes the
four canonical inputs + that run's returned outputs flat beside them (data only; the transfers
survive re-staging). **Records** (where results go, not here): run evidence → `vv/fleet/`;
grading summary lines → the family coverage matrices and the decision logs; protocol changes →
the process decision record.

## The run + grading flow

1. **Stage.** `bash tools/repo.sh stage` — writes the three `generation_<family>/` packages and
   the three `grading_<family>/` packages (folder + zip each). Generation packages are
   inputs-only and carry their kickoff prompts inside the ops guide (mechanically asserted).
2. **Run (owner).** Pick the task text for the run type — protocol §"Task texts" or ops-guide
   §10 (byte-identical): §10.1 materialization, §10.2 family generation (the decisions file
   names the family), §10.3 novel domain. Paste it into a blind agent session with the package.
   The agent must print the identifying metadata: model identity · thinking-model yes/no ·
   size class (large/medium/small) · run date · execution surface · anything else honestly
   volunteered — UNKNOWN rather than guess.
3. **Return.** Drop the run's complete returned folder into `testing/staging/results/`, named
   `<family>_<model-slug>_<date>` (the folder's HOWTO carries the convention; staging never
   removes anything from `results/`).
4. **Grade.** Either locally (the protocol's grading criteria + the workspace's mechanical
   checks in the run folder's own mode), or remotely — the grading agent may be a different
   agent in a different environment: `bash tools/repo.sh pack results <run-folder>` writes
   `grading_<run>/` + zip (the four canonical inputs + the returned outputs, flat). Ship the zip
   to the grading session and paste the remote-grading text (protocol or ops-guide §10.4)
   verbatim (judge ≠ subject: never the session that produced the run). For reference-based
   adjudication of a family's published outputs, `bash tools/repo.sh pack grade-<family>`
   rebuilds that family's package. The grader returns summary lines and a verdict; those lines
   are the record.
5. **Record.** Store the returned evidence under `vv/fleet/` (run-prefixed names); paste summary
   lines into the family matrices; log the round in the decision record. Every DOC-GAP the
   grading returns becomes a fixes-the-files work item.

## Standing rules

- The task texts are byte-identical between the protocol and ops-guide §10 — a mirror that
  drifts fails the suite.
- Protocol and battery kit carry no register and no workspace internals; whatever a run needs
  lives in the derivation document or the operations guide (the shipped source set).
- Grading packages carry inputs + outputs only: no approval packet, no certification records —
  the criteria text and the shipped derivation doc are the grader's whole rulebook.
- This environment cannot spawn sub-agents or call models: the owner runs, the workspace grades
  mechanically (the honesty floor). Fleet grid and scorecards: see the protocol.
