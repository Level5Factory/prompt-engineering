# Prompt-engineering domain ship unit — folder guide (human + agent facing)

This folder is the prompt-engineering derivation's ship unit: everything the domain delivers and
everything that certifies it. It **ships as-is, standalone** — it carries all four deliverables
plus the domain's certification record, and each prompt file is per-file self-contained (a user
handed one file needs nothing else). This guide itself is ship-optional: the minimum run set never
includes it, and it travels inside a staged folder only on the explicit readme flag of the staging
command.

## Files

| File | Role |
|---|---|
| `prompt_prompteng.md` | Prompt-engineering derivation prompt, full edition — standalone, self-contained. |
| `prompt_prompteng_small.md` | Compact edition for small models — same floor, deployed with code-level guardrails; built from the full edition by the template process, never hand-edited outside a production route. |
| `prompt_prompteng_decisions.md` | The domain decision record: owner directives (DL rows), derived defaults (DO rows), approval packet (AP rows), approval state, and the project-adaptation inventory. It is the domain-side input to derivation — conversation memory is never an input. |
| `prompteng_coverage_matrix.md` | The certification record: coverage-matrix rows, trap runs, comparison reports, and the certification register (§R) workspace-side. |
| `prompt_prompteng_human_guide.md` | The human companion — what is baked in, what you supply, how to operate it; never loaded into any agent. |

## Where this family comes from

Derived from the template ship unit (the `template/` folder: the generic template plus its process
document) with this folder's decisions file as the only domain input. The process document carries
the derivation route, the regeneration stress-test protocol, and the certification rules; the
operations manual (`agent_ops_guide.md`, shipped inside the template ship unit and placed at the
run-folder root in a run) is the portable entry point for any agent inheriting these files. Re-certification after any change means: mechanical suite green, battery
all-caught, no-loss probes against the previous validated state, and the records in this folder
updated in the same round.

## Conventions this folder lives by

- Reference policy: these files reference this domain's documents and the template documents only
  — never another domain's files.
- The decisions file records what the domain asked and why; the certification register records
  where each decision is carried in the deliverables — enumerations live in the register, never
  duplicated into prose that can drift.
- Project-side adaptation (evictions/substitutions on deployed instances) runs only through the
  adaptation ledger and its adapter tool, bounded by the eviction policies recorded in the
  decisions file — prompt bytes are never edited by hand at project level.
