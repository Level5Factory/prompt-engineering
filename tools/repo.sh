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
