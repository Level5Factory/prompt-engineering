# Template ship unit — folder guide (human + agent facing)

This folder is the template ship unit of the System 2 Reasoning & Verification Engine: the
generic prompt-derivation engine. It **ships as-is, standalone** — the folder carries the whole
engine: sources, process document, operations manual, and records. A run folder is built from the
subset of these files that the task text names (the source set + the family decisions file);
nothing else in the workspace is needed to use this folder. This guide itself is
ship-optional: the minimum run set never includes it, and it travels inside a staged folder only
on the explicit readme flag of the staging command.

## Files (roles are exclusive; each file is self-contained for its role)

| File | Role |
|---|---|
| `prompt_template.md` | Generic derivation template, full edition — the source of every derivation; never deployed standalone. |
| `prompt_template_derivation.md` | The normative process document: clause inventory, slots, modes, no-drop/no-dilution tests, coverage matrix, mechanical checks, version ledger, stress-test protocol. Its appendices carry the canonical sources of the derivation tools — extractable anywhere, so the folder ships its own machinery. |
| `agent_ops_guide.md` | The portable operations manual and workspace-inheritance guide; carrier of the maintenance-tool appendices (A `repo.sh`, B `mutation_test.py`, C `prose_scan.py`); its §10 carries the kickoff task texts (byte-identical mirror of the test-protocol blocks, mechanically checked). |
| `prompt_template_decisions.md` | Process-level decision record: owner directives (TL rows), derived process defaults (TD rows), approval state (the single home of approval truth), and the agent-optimized decision log. |
| `prompt_template_human_guide.md` | Plain-language human companion — never loaded into any agent. |

## Agent entry points (in order)

1. `agent_ops_guide.md` (this folder's manual; travels into run folders): the portable operations
   manual and carrier of the maintenance tools.
2. `prompt_template_derivation.md` — read end to end; it is the process.
3. Materialization = the document's §7.6 (produce the template human guide from the large
   template + document; family compact editions follow the same section's construction spec).
   Family generation = §5 with a family decisions file as the sole domain-side input;
   conversation memory is never an input.
4. Gates: rebuild `tools/` from the carrier appendices (recipes inside), then run the mechanical
   check suite until zero FAIL in the folder's named mode; its summary line is the record to
   quote. The mutation battery and regeneration test follow the operations manual's round.

## Conventions this folder lives by

- The template group is domain-agnostic: no family name appears anywhere in these files, and the
  suite enforces that mechanically.
- Process changes are recorded in the decisions file (dated rows, approval state) in the same
  round they land in the carriers — records and sources never drift apart.
- Reference policy for the human documents here: template documents only — no family file, no
  workspace map.
- Inventory evolution (the §2 S-inventory behind every compact edition) runs through the
  process document's inventory-delta protocol: every inventory entry cites its authorizing
  decision, and the delta is reportable between any two recorded states.
