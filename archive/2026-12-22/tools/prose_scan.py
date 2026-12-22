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
