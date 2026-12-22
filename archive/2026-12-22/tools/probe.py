#!/usr/bin/env python3
"""No-loss obligation probe between two generations of a document (derivation-doc §5 stress-test protocol).

Every obligation fragment (>=55 chars, alpha-heavy) auto-extracted from OLD must appear verbatim in NEW,
or match one of the --adj adjudication substrings (an intended, recorded replacement), or — with
--intended — lie inside a line region the edit actually touched (diff-region auto-adjudication for
whole-line rewrite rounds: every miss must intersect a replaced/deleted line of the OLD text, so
losses in untouched regions still FAIL; line-level difflib, standard library).
Compound obligations fragment on '·', '—', ';' and sentence ends — so a dropped HALF of a compound
digest fails the probe (RC2: whole-clause probes passed both S12 dilutions).

Sensitivity limit (declared): fragments shorter than 55 chars are NOT probed — short intended edits are
governed by the delta list and tools/verify.py structure checks, not discovered here. The probe is the
no-loss guarantee for obligation text; the delta list is the no-surprise guarantee for changes.

With --map FILE (workspace-side certification of a compression transform, e.g. large template ->
published compact instance): FILE is a markdown record whose table rows start with a `## ` section
heading of OLD and carry that section's recorded disposition. A miss whose every source section has
a recorded row is adjudicated by the map (per-fragment accountability through recorded rows;
obligation-level binding stays with the mechanical checks the rows cite). Unmapped sections and
section-boundary fragments stay unadjudicated findings unless individually --adj'd in the record.

Usage: python3 tools/probe.py OLD NEW [--adj "substring" ...] [--intended] [--map FILE]
Exit 0 = no unadjudicated loss.
"""
import re, sys

def fragments(text):
    frags = set()
    for sent in re.split(r'(?<=[.;:])\s+', text):
        for frag in re.split(r'\s*[·—;]\s*|\s*\|\s*', sent):
            frag = frag.strip()
            if len(frag) >= 55 and sum(c.isalpha() for c in frag) > 40:
                frags.add(frag)
    return frags

def sectioned(text):
    """(heading, body) pairs; heading = a '## ' line of text, '(preamble)' before the first."""
    parts = re.split(r'(?m)^(##[^\n]*)$', text)
    out = []
    if parts[0].strip():
        out.append(('(preamble)', parts[0]))
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out

def load_map(path):
    """Recorded section dispositions: {section heading -> disposition cell}."""
    rows = {}
    for line in open(path, encoding='utf-8'):
        m = re.match(r'\|\s*((?:## |\(preamble\))[^|]+?)\s*\|\s*([^|]*)\|', line)
        if m:
            rows[m.group(1).strip()] = m.group(2).strip()
    return rows

def main():
    args = sys.argv[1:]
    adj, pos = [], []
    intended = False
    mapfile = None
    i = 0
    while i < len(args):
        if args[i] == '--adj': adj.append(args[i+1]); i += 2
        elif args[i] == '--intended': intended = True; i += 1
        elif args[i] == '--map': mapfile = args[i+1]; i += 2
        else: pos.append(args[i]); i += 1
    old, new = rd(pos[0]), rd(pos[1])
    frags = fragments(old)
    misses = [x for x in sorted(frags) if x not in new]
    unadj = [m for m in misses if not any(a in m for a in adj)]
    nmap = 0
    mapsecs = {}
    if mapfile:
        rows = load_map(mapfile)
        fragsec = {}
        for head, body in sectioned(old):
            for f in fragments(body):
                fragsec.setdefault(f, set()).add(head)
        still = []
        for m in unadj:
            secs = fragsec.get(m)
            if secs and all(s in rows for s in secs):
                nmap += 1
                for s in secs:
                    mapsecs[s] = mapsecs.get(s, 0) + 1
            else:
                still.append(m)
        unmapped = sorted({s for m in unadj for s in (fragsec.get(m) or ()) if s not in rows})
        if unmapped:
            print('MAP GAP: sections with misses but no recorded disposition:', *unmapped, sep='\n  ')
        unadj = still
    nreg = 0
    if intended and unadj:
        import bisect, difflib
        OL, NL = old.split('\n'), new.split('\n')
        sm = difflib.SequenceMatcher(None, OL, NL, autojunk=False)
        changed = set()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ('replace', 'delete'): changed.update(range(i1, i2))
            elif tag == 'insert': changed.update({max(i1 - 1, 0), i1})  # fragments adjacent to an insertion lose their continuation
        offs = [0]
        for l in OL: offs.append(offs[-1] + len(l) + 1)
        still = []
        for m in unadj:
            k = old.find(m)
            l0 = bisect.bisect_right(offs, k) - 1
            l1 = bisect.bisect_right(offs, k + len(m)) - 1
            if any(ln in changed for ln in range(l0, l1 + 1)): nreg += 1
            else: still.append(m)
        unadj = still
    for m in unadj: print("UNADJUDICATED LOSS:", m[:160])
    if len(misses) - len(unadj) <= 40:
        for m in misses:
            if m not in unadj: print("adjudicated:", m[:100])
    else:
        print(f"adjudicated: {len(misses) - len(unadj)} miss(es) (per-miss listing suppressed above 40)")
    if nmap:
        print(f"(--map: {nmap} miss(es) adjudicated by recorded section dispositions)")
        for s in sorted(mapsecs): print(f"  {mapsecs[s]:3d}  {s}")
    if nreg: print(f"(--intended: {nreg} miss(es) auto-adjudicated inside edit regions)")
    print(f"probe: {len(frags)} fragments, {len(misses)} misses, {len(unadj)} unadjudicated -> {'PASS' if not unadj else 'FAIL'}")
    sys.exit(1 if unadj else 0)

def rd(p):
    if p.startswith('git:'):  # git:TAG:path — probe a historical generation (opportunistic: needs a version-control layer)
        import subprocess
        try:
            return subprocess.run(['git','show',p[4:]], capture_output=True, text=True, check=True).stdout
        except (FileNotFoundError, subprocess.CalledProcessError) as e:
            sys.exit(f"probe.py: cannot read '{p}' — 'git:' references need a version-control layer; use plain file paths where none exists ({e})")
    return open(p, encoding='utf-8').read()

if __name__ == '__main__': main()
