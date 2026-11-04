#!/usr/bin/env bash
# Workspace version-control wrapper — WORKSPACE-NATIVE tooling (TL42 split).
# This file is deliberately NOT embedded in any carrier appendix: it integrates the universal
# tooling with THIS environment's version-control layer and has no shipping value elsewhere.
# Its canonical source is this file on disk (tracked like every workspace file). If it is ever
# lost, recreate an equivalent from the pattern documented in the agent operations guide §9
# (Integrating with your environment) — every universal operation lives in tools/repo.sh and
# the python tools, which DO ship inside the carrier appendices.
# Portability: bash 3.2+, python3, POSIX utilities only. Scratch is contained: temporary
# directories are created under .scratch/ inside the workspace root (never outside the tree).
# Operations are independent steps (TL14); backup composes two.
# Usage:
#   bash tools/wsctl.sh commit "<message>"   — commit -A with the workspace identity, then auto-refresh the DR bundle
#   bash tools/wsctl.sh tag <name> [--adj "intended-change substring" ...]
#                                            — tag the current HEAD (recorded-state ceremony); the gated prose-trend
#                                              scan runs first and REFUSES the tag while any degeneration finding stays
#                                              unadjudicated (derivation-doc §8a promotion gate; --adj passes through)
#   bash tools/wsctl.sh counters             — refresh the validated-state counter record (vv/) from live doc §8 —
#                                            ceremony step BEFORE the final commit, so the recorded state carries it
#   bash tools/wsctl.sh pin <tag> <file>     — first 8 hex of SHA-256 of the tagged bytes (hashed via python3)
#   bash tools/wsctl.sh bundle               — create+verify the DR bundle in backups/ and prove it restores
#   bash tools/wsctl.sh clonegate            — zero-context portability proof: fresh clone → extract → gate inside
#   bash tools/wsctl.sh probes <tag> [--adj … | --intended] — corpus-wide no-loss probes vs a recorded tag (rename-aware)
#   bash tools/wsctl.sh invdiff <tag>        — §2 S-inventory authorized-change report vs a recorded tag (exit 1 = unauthorized delta)
#   bash tools/wsctl.sh backup               — bundle + clonegate (composite; backups/ is optional DR)
set -euo pipefail

have_git() { command -v git >/dev/null 2>&1 && git rev-parse --show-toplevel >/dev/null 2>&1; }
if have_git; then cd "$(git rev-parse --show-toplevel)"; fi
need_git() { have_git || { echo "wsctl.sh: '$1' needs a version-control layer; none present — nothing done." >&2; exit 3; }; }
hash8() { python3 -c 'import hashlib,sys;sys.stdout.write(hashlib.sha256(sys.stdin.buffer.read()).hexdigest()[:8]+"\n")'; }
ID=(-c user.name="$(basename "$PWD") workspace" -c user.email="workspace@localhost")
BUNDLE="backups/$(basename "$PWD").bundle"  # optional on-demand DR artifact; backups/ is gitignored

SCRATCH="$PWD/.scratch"
mkdir -p "$SCRATCH" 2>/dev/null || SCRATCH="${TMPDIR:-/tmp}"  # read-only root: fall back to the system temp area (the header contract) — the manifest follows the fallback, so cleanup works there too
TMPMANIFEST="$SCRATCH/.manifest.$$"  # per-run manifest instead of a TMPDIRS variable: registration must survive command substitution — callers do T=$(newtmp), and a variable assignment inside it dies with the subshell (that was the residue bug: every trap cleaned an empty list, so even normal exits left their dirs)
cleanup() { if [ -s "$TMPMANIFEST" ]; then rm -rf $(cat "$TMPMANIFEST"); fi; rm -f "$TMPMANIFEST"; }
trap cleanup EXIT
trap 'cleanup; exit 130' INT   # signal cleanup (owner-approved hardening): killed runs must not leave stale scratch dirs; SIGKILL bypasses every trap, so .scratch/ contents stay disposable by design (sweeping the whole folder is always safe)
trap 'cleanup; exit 143' TERM
newtmp() {  # contained scratch: inside the workspace tree, never outside it
  _t="$(mktemp -d "$SCRATCH/wsctl.XXXXXX" 2>/dev/null)" || _t="$(mktemp -d)"
  printf '%s\n' "$_t" >> "$TMPMANIFEST"; echo "$_t"
}

do_bundle() {  # independent operation: create+verify the DR bundle, then prove it restores
  need_git bundle
  git gc --quiet
  mkdir -p backups
  git bundle create "$BUNDLE" --all --quiet
  git bundle verify "$BUNDLE" | tail -1
  T="$(newtmp)"
  git clone -q "$BUNDLE" "$T"
  n_tags=$(cd "$T" && git tag | wc -l); n_commits=$(cd "$T" && git log --oneline --all | wc -l)
  echo "bundle OK: $n_commits commits, $n_tags tags, $(du -h "$BUNDLE" | cut -f1)"
}

do_counters() {  # independent operation: write vv/validated_counters.md from live doc §8 (recorded-counter law, derivation doc §8).
  # Fail-closed: a partial parse refuses to write. No version control needed — the record travels with content copies.
  python3 - <<'CNT'
import re, os, sys, datetime
paths = ('template/prompt_template_derivation.md', 'prompt_template_derivation.md')
doc = next((open(p, encoding='utf-8').read() for p in paths if os.path.exists(p)), None)
if doc is None:
    print('counters: derivation doc not resolvable'); sys.exit(2)
mf = re.search(r'Suite-size floor: \u2265 (\d+) \(with version control\) / \u2265 (\d+) \(copy mode\)', doc)
mb = re.search(r'Mutation-battery floor: \u2265 (\d+) mutations', doc)
if not (mf and mb):
    print('counters: doc \u00a78 does not record both suite floors and the battery floor \u2014 refusing to write a partial record (fail-closed)'); sys.exit(1)
today = datetime.date.today().isoformat()
os.makedirs('vv', exist_ok=True)
open('vv/validated_counters.md', 'w', encoding='utf-8').write(
    '# Validated-state counter record (recorded-counter law \u2014 derivation doc \u00a78)\n\n'
    'Written from live doc \u00a78 by the recorded-state wrapper\u2019s counters operation at ceremony close, before the final commit, so the recorded state carries it. '
    'Counters rise only; a lowering requires the inline authorization citation on the \u00a78 record line (the suite enforces both, versus this record and \u2014 where a version-control layer exists \u2014 versus its tagged bytes).\n\n'
    '| counter | value | recorded |\n|---|---|---|\n'
    f'| suite-floor-vcs | {mf.group(1)} | {today} |\n'
    f'| suite-floor-copy | {mf.group(2)} | {today} |\n'
    f'| mutation-battery | {mb.group(1)} | {today} |\n')
print(f'counters recorded: suite-floor-vcs {mf.group(1)} \u00b7 suite-floor-copy {mf.group(2)} \u00b7 mutation-battery {mb.group(1)} \u2192 vv/validated_counters.md')
CNT
}

do_tag() {  # ceremony tag: the gated prose-trend scan runs first (set -e aborts the tag on unadjudicated findings)
  need_git tag
  name="${2:?usage: wsctl.sh tag <name> [--adj \"intended-change substring\" ...]}"
  shift 2
  python3 tools/prose_scan.py --trend --gate "$@"
  git tag "$name" && echo "tagged $name at $(git rev-parse --short HEAD) (trend gate PASS)"
}

do_clonegate() {  # independent operation: fresh clone → tools extracted from the appendices → gate passes inside
  need_git clonegate
  T="$(newtmp)"
  git clone -q . "$T"
  ( cd "$T" \
    && bash tools/repo.sh extract >/dev/null \
    && python3 tools/verify.py >/dev/null \
    && python3 tools/regen_test.py >/dev/null ) \
    && echo "fresh-clone gate: extract + verify + regen_test PASS inside the clone (zero-context portability)"
}

do_invdiff() {  # independent operation: §2 S-inventory authorized-change report vs a recorded tag (doc §7.8)
  need_git invdiff
  tag="${2:?usage: wsctl.sh invdiff <tag>}"
  python3 - "$tag" <<'PY'
import os, re, subprocess, sys
tag = sys.argv[1]
DOC_PATHS = ('template/prompt_template_derivation.md', 'prompt_template_derivation.md')
def doc_at(ref):
    for p in DOC_PATHS:
        r = subprocess.run(['git', 'show', f'{ref}:{p}'], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode('utf-8')
    return None
def doc_live():
    for p in DOC_PATHS:
        if os.path.exists(p):
            return open(p, encoding='utf-8').read()
    return None
def entries(text):
    m = re.search(r'\*\*Small-template inventory:\*\* ([^\n]+)', text)
    return {int(i): (slug, par) for i, slug, par in re.findall(r'\bS(\d+) ([\w\-]+) \(([^)]*)\)', m.group(1))} if m else {}
old, new = doc_at(tag), doc_live()
if old is None or new is None:
    print(f'invdiff: derivation doc not resolvable at {tag} or in the worktree'); sys.exit(2)
oe, ne = entries(old), entries(new)
inv = {}
for fld in re.findall(r'INV: ([^|\n]+)', new):
    for sid, op, cit in re.findall(r'S(\d+)\s*=\s*(NEW|ALTER|REMOVE)\((TL\d+|TD\d+)\)', fld):
        inv[int(sid)] = (op, cit)
bad, lines = [], []
for sid in sorted(set(ne) - set(oe)):
    m = re.search(r'via (TL\d+|TD\d+)', ne[sid][1])
    auth = m.group(1) if m else (inv[sid][1] if sid in inv and inv[sid][0] == 'NEW' else None)
    lines.append(f'S{sid} NEW {ne[sid][0]} — ' + (f'authorized by {auth}' if auth else 'UNAUTHORIZED'))
    if not auth: bad.append(f'S{sid} NEW without authorization')
for sid in sorted(set(oe) - set(ne)):
    ok = sid in inv and inv[sid][0] == 'REMOVE'
    lines.append(f'S{sid} REMOVE ({oe[sid][0]}) — ' + (f'authorized by {inv[sid][1]}' if ok else 'UNAUTHORIZED'))
    if not ok: bad.append(f'S{sid} REMOVE without INV citation')
for sid in sorted(set(oe) & set(ne)):
    if oe[sid] != ne[sid]:
        ok = sid in inv and inv[sid][0] == 'ALTER'
        lines.append(f'S{sid} ALTER ({oe[sid][0]}) — ' + (f'authorized by {inv[sid][1]}' if ok else 'UNAUTHORIZED (no INV field)'))
        if not ok: bad.append(f'S{sid} ALTER without INV citation')
for l in lines: print(' ', l)
if bad:
    print(f'invdiff vs {tag}: {len(lines)} change(s), {len(bad)} UNAUTHORIZED — ' + '; '.join(bad)); sys.exit(1)
print(f'invdiff vs {tag}: {len(lines)} change(s), all authorized')
PY
}

do_probes() {  # corpus-wide no-loss probes vs a recorded tag; --adj/--intended flags pass through to every probe
  need_git probes
  tag="${2:?usage: wsctl.sh probes <tag> [--adj \"intended-change substring\"]...}"
  shift 2
  ADJ=("$@")
  status=0
  for f in $(git ls-files '*.md'); do
    [ -f "$f" ] || continue
    # baseline lookup is rename-aware (TL41 ship-unit layout): a moved file probes against its pre-move
    # path at the tag — candidates = worktree path, then the flat-layout equivalents (folder stripped;
    # family matrices also under vv/). Pure renames then probe byte-identical; nothing skips silently.
    base=""
    cands="$f"
    case "$f" in
      template/*|testing/*) cands="$f ${f#*/}" ;;
      domains/*/*)
        b="${f#domains/*/}"; cands="$f $b"
        case "$b" in *_coverage_matrix.md) cands="$f $b vv/$b" ;; esac
        ;;
    esac
    for c in $cands; do
      if git cat-file -e "${tag}:${c}" 2>/dev/null; then base="$c"; break; fi
    done
    if [ -z "$base" ]; then
      echo "== $f: new since $tag (no baseline; skipped)"
      continue
    fi
    if [ "$base" != "$f" ]; then echo "== $f (vs $tag:$base — moved)"; else echo "== $f (vs $tag)"; fi
    python3 tools/probe.py "git:${tag}:${base}" "$f" ${ADJ[@]+"${ADJ[@]}"} | tail -1 || status=1
  done
  if [ "$status" = 0 ]; then echo "probes vs ${tag}: ALL PASS"; else echo "probes vs ${tag}: UNADJUDICATED LOSSES (see above)"; fi
  return "$status"
}

case "${1:-help}" in
  commit)    need_git commit; [ "${2:-}" = "-m" ] && shift; git add -A && git "${ID[@]}" commit -m "$2" && git log --oneline -1 && do_bundle ;;  # TL41: the DR bundle auto-refreshes on every commit
  tag)       do_tag "$@" ;;
  pin)       need_git pin; git show "$2:$3" | hash8 ;;
  counters)  do_counters ;;
  bundle)    do_bundle ;;
  clonegate) do_clonegate ;;
  probes)    do_probes "$@" ;;
  invdiff)   do_invdiff "$@" ;;
  backup)    do_bundle; do_clonegate
             echo "NOTE: backups/ is optional (regenerate any time); tools/ ships with the repo, byte-synced with the carrier appendices (TOOL-SYNC) — except this wrapper, which is workspace-native by design." ;;
  *) awk 'NR==1 {next} /^#/ {sub(/^#[ ]?/, ""); print; next} {exit}' "$0" ;;
esac
