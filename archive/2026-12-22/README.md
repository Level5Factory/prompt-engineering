# System 2 Reasoning & Verification Engine — workspace map

Start here. **The files are the system:** copying them moves everything that is needed
(files-first — see below); version control, where present, is an optional enhancement layer, never
a dependency. The working tree carries only live files; superseded generations and audits are not
on disk and are never an input to any derivation — every input lives in the files listed here.
The workspace is organized into **ship-unit folders**: each folder ships as-is, standalone,
without any other folder. Run folders stay flat by design (the minimum transfer set); every tool
detects and resolves both layouts.

## Layout

```
README.md                  ← this map (workspace-side; never travels to a run)
SKILLS.md                  ← the accumulating lessons record (workspace-side; the retrospective ladder feeds it)
template/                  ← the template ship unit (generic engine + process document + operations manual + records)
generic/                   ← family-zero ship unit (deploy-as-is cross-domain engine + records)
domains/quant/             ← quant ship unit (four deliverables + certification record)
domains/prompteng/         ← prompt-engineering ship unit (same shape)
testing/                   ← owner-side test artifacts: protocol + criteria (the paste-ready task texts; kickoff prompts live in the ops guide §10), the regression-battery kit, and staging/ (generated: generation_<family> · results · grading_<family>)
vv/                        ← workspace-level law records (validated-state counters · WARN ledger) + fleet/ evidence
tools/                     ← regenerable tooling (canonical sources live in the carrier appendices)
backups/                   ← optional disaster-recovery bundle (gitignored regenerable artifact)
```

Each ship-unit folder carries its own self-contained folder guide (`README.md` inside the folder):
human + agent facing, ship-optional — the minimum run set never includes it, and the staging
command copies it inside a staged folder only on its explicit `--with-readme` flag.

## Naming scheme

- `prompt_<family>*` — agent-loadable prompt text. Family: **`template`** (the generic engine,
  source of every derivation), **`quant`** (the trading derivation), or **`prompteng`** (the
  prompt-engineering derivation). Bare name = full edition; `_small` = compact edition for small
  models (deployed with code-level guardrails).
- `*_human_guide.md` — human-only companion. "Human" means: never loaded into any agent.
- `prompt_template_derivation.md` — the process document that ships with the templates. It carries
  no `human` tag because it is read by whoever performs a derivation — person or agent.
- `<family>_coverage_matrix.md` — the certification record per derivation (matrix + battery
  scenarios + comparisons + certifications). It travels with its family: inside the family's
  ship-unit folder here, under `vv/` in a flat run folder. No `prompt_` prefix: that prefix marks
  a prompt family's reading material; VV records are process artifacts, family-named.
- `prompt_<family>_decisions.md` — the domain-side input record (the family's decision log): owner
  directives (USER-SET, dated), derived defaults ([O], with confirmation status), approval state,
  the **approval packet**, and the project-adaptation inventory. It is the complete enumeration of
  every derivation and inference with authority class and owner status (derivation doc §5 step 11).
  **Template group + this file = a derivation's complete input set**; conversation memory is never
  an input.
- `prompt_template_decisions.md` — the process-level decision record for the template group itself
  (owner directives as TL rows, derived process defaults as TD rows, approval state, agent-optimized
  log). Sibling of the family decisions files; same lean current-state format. Carries only the
  ship-value entries (TL42 split): environment/workflow decisions live in `workspace_decisions.md`.
- `workspace_decisions.md` — the workspace-side sister record (never shipped, never in run folders):
  environment-specific decisions — native tooling, backups, staging logistics. Shares the one TL/TD
  series with the template record; the suite resolves ids across the union.
- `SKILLS.md` — the accumulating lessons record (owner-named, TL49(5); workspace-side, never
  shipped): one row per transferable skill, each naming the defect class that taught it and the
  guard that keeps the class from recurring silently. The retrospective ladder feeds it — small
  retros stay in the round logs, medium retros distil rows here, epic retros re-audit the file.
- The paste-ready kickoff prompts — three run task texts (materialization, family generation,
  novel domain) + the one remote-grading text — live in `testing/test_protocol_and_criteria.md`
  and mirror byte-identically into `agent_ops_guide.md` §10 (mechanically checked; the standalone
  prompt cards retired with TL48). Every generation package carries the ops guide, so every
  package stays self-contained: unzip, open §10, paste.
- `README.md` — a map: this global one (workspace-side), and one optional folder guide per ship
  unit (self-contained, ships only on request).

## Files

| Path | What it is |
|---|---|
| `template/prompt_template.md` | Generic derivation template, full edition — never deployed standalone |
| `template/prompt_template_derivation.md` | The process: clause inventory, slots, modes, no-dilution tests, coverage matrix, conformance battery (§9, paste-ready), version ledger, stress-test protocol (§5), living-instance protocol (§7.7), inventory-delta protocol (§7.8) |
| `template/prompt_template_human_guide.md` | Plain-language companion to the templates |
| `template/prompt_template_decisions.md` | Process-level decision record for the template group: owner directives (TL1–TL49), derived process defaults (TD1–TD10), approval state, and the agent-optimized decision log. Ship-value split (TL42): the environment side lives in the root `workspace_decisions.md` — one series, union resolution |
| `template/README.md` | Template folder guide (human + agent facing; ship-optional) |
| `generic/prompt_generic.md` | Family-zero engine, full edition — deploy as-is in any knowledge domain (mechanical slot instantiation of the template; zero external setup) |
| `generic/prompt_generic_small.md` | Its compact edition: 30 rules + 7 cross-domain slot fills — the canonical compact worked example (the derivation doc's §2 inventory rendered per its §7.6 construction spec) |
| `generic/prompt_generic_human_guide.md` | Its human companion (optional; the prompts work standalone) |
| `generic/prompt_generic_decisions.md` | Its decisions record: DG log, project-adaptation inventory, approval packet — owner questionnaire returned 2026-11-03: all defaults APPROVED [O] |
| `generic/generic_coverage_matrix.md` | Its certification record (§A slot mapping · §B compression adjudication · §C proofs · §I battery G1–G6 · §R register) |
| `generic/README.md` | Family-zero folder guide (ship-optional) |
| `domains/quant/prompt_quant.md` | Quant trading research prompt, full edition (gen-2) — standalone, self-contained |
| `domains/quant/prompt_quant_small.md` | Its compact edition: 62 rules, same floor, for small models + harness |
| `domains/quant/prompt_quant_human_guide.md` | Its human companion: what is baked in, what you supply, how to operate it |
| `domains/quant/prompt_quant_decisions.md` | Its domain decision record (lean, logical order, current state): owner directives (DL1–DL9), derived defaults with justification (DO1–DO6), approval packet (AP1–AP14, all approved 2026-10-30), approval state, project-adaptation inventory (PA1–PA5) |
| `domains/quant/quant_coverage_matrix.md` | Its certification record (§A–§I incl. Q1–Q9 battery scenarios + §R register) |
| `domains/quant/README.md` | Quant folder guide (ship-optional) |
| `domains/prompteng/prompt_prompteng.md` | Prompt-engineering derivation, full edition (gen-2) — standalone, self-contained |
| `domains/prompteng/prompt_prompteng_small.md` | Its compact edition: 62 rules, same floor |
| `domains/prompteng/prompt_prompteng_human_guide.md` | Its human companion |
| `domains/prompteng/prompt_prompteng_decisions.md` | Its domain decision record (lean, logical order, current state): Mode-S commission (DL1), derived defaults with justification (DO1 owner-confirmed 2026-10-30, DO2–DO6), approval packet (AP1–AP13, all approved 2026-10-30), approval state, project-adaptation inventory (PA1–PA5) |
| `domains/prompteng/prompteng_coverage_matrix.md` | Its certification record (incl. P-traps, gen-2 record §G, §R register) |
| `domains/prompteng/README.md` | Prompt-engineering folder guide (ship-optional) |
| `template/agent_ops_guide.md` | Portable operations manual for inheriting agents (ships inside the template ship unit; at the run-folder root in a run — TL48-B4): environment hazard classes, batched round playbook, ceremony quick-reference, pitfall catalogue, efficiency doctrine, inheritance checklist, §9 integration contract (the universal / workspace-native tool split); maintenance-tool appendices (A `repo.sh`, B `mutation_test.py`, C `prose_scan.py`) |
| `workspace_decisions.md` | Workspace-side decision record (TL42 ship-value split): environment/workflow decisions — native tooling, backups, staging logistics. Never shipped; shares the one TL/TD series with the template-group record |
| `testing/test_protocol_and_criteria.md` | Owner-facing test artifact (not part of the shipped set): the blind fresh-session protocol + grading criteria — the gold standard. Test 1 materialization + Test 2 family generation + Test 3 novel domain + the fleet variant; setup, task texts (byte-identical with ops-guide §10), grading, pass criteria |
| `testing/suite_regression_battery.md` | Owner-facing test artifact (not part of the shipped set): live-model conformance-battery wrapper — pointers to the canonical scenarios and judge protocol, run procedure, scorecard template |
| `vv/fleet/` | Owner-side fleet-run evidence (scorecards, derived bytes, transcripts) — tracked for durability |
| `tools/` | Ships with the repo; canonical sources embedded in their carrier appendices — derivation doc A/B/C/E/H, agent ops guide A/B/C (TOOL-SYNC byte-check). `verify.py` (mechanical checks §8 incl. hash-pin recomputation, family auto-discovery, dual-layout folder inventories, TOOL-SYNC) · `checks_lib.py` (importable check-suite primitives + layout resolution) · `probe.py` (no-loss obligation probes between generations) · `regen_test.py` (regeneration conformance blueprint vs live files) · `adapt.py` (living-instance adapter — ledger-driven project-side eviction/substitution/restoration with mechanical certification, derivation doc §7.7/Appendix H) · `mutation_test.py` (scripted mutation battery — the suite must catch every injected defect) · `prose_scan.py` (advisory prose metrics for rewrite rounds — long-sentence load, duplication clusters, budget position) · `repo.sh` (extract/embed/gate/copygate/stage/pack — universal: zero version-control code, mechanically checked) · `wsctl.sh` (workspace-native recorded-state wrapper: commit/tag/pin/bundle/clonegate/probes/invdiff/backup — deliberately never embedded; travels with whole-workspace copies; ops-guide §9 carries the recreation contract) |

The **source set** = `template/agent_ops_guide.md` + `template/prompt_template_derivation.md` +
`template/prompt_template.md` — the whole template ship unit: everything a run needs to derive, check, and certify a prompt for a
new domain (a generation run adds the family decisions file). The compact editions and the human guides are
generated outputs; the workspace-side records never travel to a run.

**Moving the system to another environment:** ship units travel as-is — `template/` for the engine,
`domains/<family>/` for one derived family (standalone: it needs no other domain folder), this map
and the process records optional. A blind run package takes the
minimum source set plus the family decisions file, and nothing else — the kickoff prompts ride
inside via the packed ops guide §10; `bash tools/repo.sh stage` writes those self-contained
folders and their zips (`--with-readme` adds the folder guides inside). Tools travel inside the carrier documents' appendices and re-extract anywhere.

## Performing a derivation (any frontier-level agent, zero prior context)

The process is entirely file-borne — nothing it needs lives in any session or head. Read
`template/prompt_template_derivation.md` end to end, then follow its §5 derivation procedure for
the new domain: §1–§2 clause classes + inventory → §3 slots → §4 modes → §5 build route → §6
no-drop/no-dilution tests → §7 coverage matrix incl. the §R register → §8 mechanical checks → §9
conformance battery → §11 acceptance checklist. Owner directives and domain nuances enter only
through the family's decisions file (`prompt_<family>_decisions.md`) — for a new domain it starts
empty (schema header only) and fills at intake; conversation memory is never an input. At
delivery, present the decisions file's approval packet — the complete enumeration of derivations
and inferences with owner status — and record dated owner replies in its approval-state section.
The tooling ships in `tools/` and, canonically, inside the derivation doc (appendices A–C, E, and
H, with the vendor-neutral interface contract: plain CLI, python3 + bash, no network, version
control optional). In a copy-only environment the doc's extraction recipe bootstraps `tools/` from
the doc alone. Process-level decisions live in `template/prompt_template_decisions.md`. Register
every domain decision in the matrix §R as you go; `bash tools/repo.sh gate` (verify + regeneration
stress test + adapter selftest) must pass before treating any material change as validated — in
any environment. **Derivation is the only production route; regeneration is its stress test** —
`tools/regen_test.py` proves the files alone suffice for an agent with no prior context, and every
gap it finds improves the process. A new family gets its own folder under `domains/` the moment it
is registered: the folder inventories are mechanical checks, and inventory/option evolution runs
through the derivation doc's inventory-delta protocol (§7.8) with the tag-to-tag delta report
(`bash tools/wsctl.sh invdiff <tag>`).

## Derivations registry & lineage (workspace-side; the template source set itself is domain-agnostic)

**Active derivations registry** (moved here from the derivation doc — the portable source set must
reference no derived family):

| Domain | Deliverables | Matrix | Pinned TV |
|---|---|---|---|
| generic | generic/prompt_generic.md + generic/prompt_generic_small.md (family-zero cross-domain engine, certified 2026-11-03; its compact edition is the canonical compact worked example) | generic/generic_coverage_matrix.md (§C proofs · §R register) | TV-1.9 |
| quant | domains/quant/prompt_quant.md + domains/quant/prompt_quant_small.md (gen-2, promoted 2026-10-30 after stress-test regeneration; gen-1 superseded by gen-2) | domains/quant/quant_coverage_matrix.md (§G–§I) | TV-1.4 |
| prompteng | domains/prompteng/prompt_prompteng.md + domains/prompteng/prompt_prompteng_small.md (gen-2, promoted 2026-10-30 after stress-test regeneration; gen-1 superseded by gen-2) | domains/prompteng/prompteng_coverage_matrix.md (§G) | TV-1.4 |

**TV-1.4 family rename map:** quant_guide.md → prompt_quant_human_guide.md · quant_prompt_large.md
→ prompt_quant.md · quant_prompt_small.md → prompt_quant_small.md (template-file renames are in
the TV-1.4 ledger row, derivation doc §10). The ship-unit reorganization was a pure rename round at
the workspace level: every deliverable's bytes and pins stand; the version-control layer's rename
detection plus intended-edit probes certify the identity of the moved files.

**Trio purity (enforced by `tools/verify.py`):** the three template files' prose references no
derived family, record store, or prior generation. Forbidden body tokens include the family names,
record-store and workspace paths (`archive/`, `uploads/`, `backups/`), workspace-history markers
(discovered dynamically), and generation labels (`gen-1/2`). The derivation doc's tool appendices
(inert cargo — the canonical tool sources) carry no family/domain tokens either. Tool names/paths
are legitimate there because the kit must ship its own machinery. **Fresh-agent stress test:** copy
the three template files into an empty directory; a derivation must be possible from those files
alone (plus an initially empty `prompt_<family>_decisions.md` filled at intake, the agent's own
domain knowledge, and the owner's Stage-0 inputs). Prior derivations are outputs of the process,
never inputs to a new one — anything in the workspace that could nudge a fresh deriver stays out
of the kit.

## Files & versioning (files-first)

**The files are the system.** The primary mode of transfer is copy-and-paste: copying the content
files listed in the map above moves a fully operable system into any environment — no
version-control directory, no network, nothing to install beyond python3 + bash. It runs on Linux,
macOS, Windows (WSL or any bash shell), or BSD (install bash from packages). The tools use bash
3.2+ and the python3 standard library only, explicit UTF-8 I/O, no GNU-only flags, and hashing via
python3 rather than platform utilities. Everything normative lives in the files: the process, the
templates, the derived prompts, the decisions, the records, and the canonical tool sources
(derivation-doc appendices; the extraction recipe bootstraps `tools/` from the doc alone).
Integrity is checkable in a plain copy: recorded hash pins (doc §10 ledger + matrix headers)
verify manually with the portable one-liner
`python3 -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()[:8])" <file>`.
Every content check runs without a version-control layer. History-, tag-, and bundle-dependent
checks skip by design (template decision TD4). Proven: a copy with no version-control directory
and no `tools/` bootstraps from the documents alone and passes the full gate in its copy mode.
What a copy loses is only dead history — never an input to any derivation.

**Versioning without dependencies:** validated states are identified by recorded hash pins — the TV
ledger (`template/prompt_template_derivation.md` §10) and the family matrix headers pin the exact
template bytes each derivation was certified against. A pin is the first 8 hex digits of a file's
SHA-256; anyone, anywhere, recomputes it with the python3 one-liner above. Where the file set
additionally lives inside a version-control layer, the repo tooling (`bash tools/repo.sh`,
self-documented) adds full change history, validated-state tags, pin recomputation from tagged
bytes, the inventory-delta report, and a disaster-recovery bundle that refreshes automatically at
every commit. The shipped set depends on none of them.

**Layers that keep versions honest:** 1. **Recorded pins** — ledger and matrix hashes: which
template state each derivation was certified against, never from working memory (works everywhere,
files only). 2. **The mechanical suite** — recomputes every recorded fact it can from the artifacts
themselves and enforces pins, byte-sync, cross-references, folder inventories, and completeness
(`python3 tools/verify.py`, derivation-doc §8).

**The rule:** a file that differs from its last validated state is *unvalidated* until re-checked
(`python3 tools/verify.py` runs the mechanical suite; the conformance battery is derivation-doc
§9). The recorded pins identify the last validated state — in any environment.
"# prompt-engineering" 
