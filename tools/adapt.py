#!/usr/bin/env python3
"""Living project instances — surgical eviction/substitution/restoration of PA blocks (doc §7.7).

The project instance is a build artifact; the adaptation ledger is the only editing interface.
An agent writes ledger rows (EVICT / SUBSTITUTE / RESTORE, plus `### REPL AL#-Rn` whole-rule
rewrites for compact rules that reference evicted rules — substitution, never removal: the rule
keeps its number and block membership); this tool performs the anchored surgery on the family
bytes; `check`
proves the live instance equals its regeneration byte-for-byte, every probe fragment loss traces
to a ledger row, the never-evictable core survived, no dangling rule references remain, and the
ledger-adjusted word budgets hold. Eviction is authorized per PA row by the family decisions
file's eviction-policy and sanctioned compact-rule-set cells (§8 check 22 binds them).

Commands (plain CLI, stdlib only, explicit UTF-8; version control never assumed;
no network, no keys, no interactive prompts):
  python3 tools/adapt.py apply  --family F --ledger L [--instance DIR]  # regenerate the instance (default DIR: instance)
  python3 tools/adapt.py check  --family F --ledger L [--instance DIR]  # certify the live instance; exit 0 = certified
  python3 tools/adapt.py selftest                                       # sandboxed fixtures: positives must certify, negatives must be caught

Exit codes: 0 = success/certified · 1 = failure (every reason named on stdout) · 2 = usage/environment error.
The final summary line is the record — paste it into the project's decision record.
"""
import hashlib
import os
import re
import shutil
import sys
import tempfile

def rd(p):
    with open(p, encoding='utf-8') as f:
        return f.read()

def wr(p, t):
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(t)

def words(s):
    return len([w for w in s.split() if any(c.isalnum() for c in w)])

def sha8(text_bytes):
    return hashlib.sha256(text_bytes).hexdigest()[:8]

try:  # canonical fragment logic lives in probe.py (same tools dir after extraction)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from probe import fragments
except ImportError:  # standalone fallback — byte-identical logic; probe.py remains the canonical source
    def fragments(text):
        frags = set()
        for sent in re.split(r'(?<=[.;:])\s+', text):
            for frag in re.split(r'\s*[·—;]\s*|\s*\|\s*', sent):
                frag = frag.strip()
                if len(frag) >= 55 and sum(c.isalpha() for c in frag) > 40:
                    frags.add(frag)
        return frags

VOCAB = ('evictable', 'substitutable-only')
BT3 = '`' * 3  # carrier-appendix fence guard: three consecutive backticks are never literal in this source

# ---------- ledger + PA-table parsing ----------

def parse_rule_set(cell):
    """'27–33' / '24, 27, 28' / 'none …' → set of ints. Prose after an em dash or inside
    parentheses is commentary, never rule numbers; a leading 'none' means the empty set."""
    if cell.strip().lower().startswith('none'):
        return set()
    cell = cell.split('—')[0].split('(')[0]
    out = set()
    for a, b in re.findall(r'(\d+)(?:\s*[–-]\s*(\d+))?', cell):
        if b:
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(a))
    return out

def parse_pa_table(decisions_text):
    """{pa_id: dict(anchor, policy, sanctioned)} from the Project-adaptation inventory section."""
    i = decisions_text.find('## Project-adaptation inventory')
    if i < 0:
        return {}
    j = decisions_text.find('\n## ', i + 1)
    sec = decisions_text[i:j] if j > i else decisions_text[i:]
    pas = {}
    for line in sec.split('\n'):
        m = re.match(r'^\| (PA\d+) \|(.*)$', line)
        if not m:
            continue
        cells = [c.strip() for c in line.split('|')]
        # cells: ['', 'PA1', anchor, scope, never-sub, policy, compact-set, '']
        am = re.search(r'anchor: "([^"]+)"', line)
        if not am or len(cells) < 7:
            continue
        pas[m.group(1)] = dict(anchor=am.group(1), policy=cells[5], sanctioned=parse_rule_set(cells[6]))
    return pas

def parse_ledger(text):
    """→ dict(pins={full8, small8}, rows=[dict(id, op, pa, rules, justification, date)], repl={al_id: bytes})."""
    head = text.split('\n| #')[0] if '\n| #' in text else text
    pin_matches = re.findall(r'(full|compact) `([0-9a-f]{8,64})`', head)
    rows = []
    for line in text.split('\n'):
        m = re.match(r'^\| (AL\d+) \| (EVICT|SUBSTITUTE|RESTORE) \| (PA\d+) \|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|', line)
        if m:
            rows.append(dict(id=m.group(1), op=m.group(2), pa=m.group(3),
                             rules=parse_rule_set(m.group(4)), justification=m.group(5).strip(),
                             restore=m.group(6).strip(), date=m.group(7).strip()))
    repl = {}
    repl_rules = {}
    for m in re.finditer(r'(?ms)^### REPL (AL\d+)(?:-R(\d+))?\s*\n' + BT3 + r'[a-z]*\n(.*?)^' + BT3 + r'\s*$', text):
        if m.group(2):
            repl_rules[(m.group(1), int(m.group(2)))] = m.group(3)
        else:
            repl[m.group(1)] = m.group(2 + 1)
    return dict(pins={k: v[:8] for k, v in pin_matches}, rows=rows, repl=repl, repl_rules=repl_rules)

# ---------- surgery primitives ----------

def full_block(t, anchor):
    """(start, end) span of the anchored block in a full edition, or None.
    Granularities: '## ' anchor → whole section · line-initial '**n.n' anchor → bold subsection ·
    mid-paragraph anchor → the sentence span (up to the next bold run or paragraph end)."""
    i = t.find(anchor)
    if i < 0:
        return None
    line_start = t.rfind('\n', 0, i) + 1
    at_line_start = (line_start == i)
    if anchor.startswith('## '):
        m = re.compile(r'(?m)^## ').search(t, i + len(anchor))
        return (i, m.start() if m else len(t))
    if at_line_start and anchor.startswith('**'):
        m = re.compile(r'(?m)^(?:## |\*\*\d)').search(t, i + len(anchor))
        return (i, m.start() if m else len(t))
    # sentence span within the paragraph
    pend = t.find('\n\n', i)
    pend = len(t) if pend < 0 else pend
    m = re.compile(r'\.\s+\*\*').search(t, i)
    end = (m.start() + 1) if (m and m.start() + 1 <= pend) else pend
    return (i, end)

def compact_rule_spans(t):
    """[(rule_num, start, end)] — each numbered rule's text span (section headers reset rule ownership)."""
    spans = []
    lines = t.split('\n')
    pos = 0
    starts = []
    for ln in lines:
        m = re.match(r'^(\d+)\.\s', ln)
        if m:
            starts.append((int(m.group(1)), pos))
        elif ln.startswith('## '):
            starts.append((None, pos))
        pos += len(ln) + 1
    for k, (num, s) in enumerate(starts):
        if num is None:
            continue
        e = starts[k + 1][1] if k + 1 < len(starts) else len(t)
        spans.append((num, s, e))
    return spans

def excise_rules(t, rules, pad=300):
    """Remove the given rule numbers; drop sections left empty; return (new_text, removed_text, padded_corpus).
    padded_corpus keeps ±pad chars of context per cut so boundary-straddling probe fragments stay attributable."""
    spans = compact_rule_spans(t)
    cut = sorted(((s, e) for n, s, e in spans if n in rules), reverse=True)
    removed = ''.join(t[s:e] for s, e in sorted(cut))
    padded = '\n'.join(t[max(0, s - pad):min(len(t), e + pad)] for s, e in sorted(cut))
    out = t
    for s, e in cut:
        out = out[:s] + out[e:]
    out = re.sub(r'(?m)^## ([^\n]+)\n+(?=## )', '', out)          # empty section mid-file
    out = re.sub(r'(?m)^## ([^\n]+)\n*\Z', '', out)                # empty section at EOF
    out = re.sub(r'\n{3,}', '\n\n', out)
    return out, removed, padded

# ---------- apply / check ----------

def family_paths(fam):
    return f'prompt_{fam}.md', f'prompt_{fam}_small.md', f'prompt_{fam}_decisions.md'

def net_state(rows):
    """Fold append-only rows in order → {pa: row} of last operations (RESTORE cancels)."""
    net = {}
    for r in rows:
        if r['op'] == 'RESTORE':
            net.pop(r['pa'], None)
        else:
            net[r['pa']] = r
    return net

def regenerate(fam, ledger, errors):
    """(full_bytes, small_bytes, removed_corpus, evicted_rules, budget_delta) — the deterministic build."""
    fp, sp, dp = family_paths(fam)
    for p in (fp, sp, dp):
        if not os.path.exists(p):
            errors.append(f'missing family file: {p}')
    if errors:
        return None
    full, small, dec = rd(fp), rd(sp), rd(dp)
    pas = parse_pa_table(dec)
    net = net_state(ledger['rows'])
    if net and not pas:
        errors.append('decisions file carries no parseable Project-adaptation inventory — surgery cannot be authorized')
    for pa in sorted(net):
        if pa not in pas:
            errors.append(f"ledger row {net[pa]['id']}: {pa} not found in the decisions Project-adaptation inventory")
    removed = []
    padded = []
    evicted = set()
    used_rewrites = set()
    b_delta_full = 0
    b_delta_small = 0
    for pa in sorted(pas):  # deterministic order: PA table order
        row = net.get(pa)
        if not row:
            continue
        info = pas[pa]
        if row['op'] == 'EVICT' and info['policy'] != 'evictable':
            errors.append(f"{row['id']}: EVICT refused — {pa} policy is '{info['policy']}' (only 'evictable' blocks may be evicted)")
        if row['op'] == 'SUBSTITUTE' and info['policy'] != 'substitutable-only':
            errors.append(f"{row['id']}: SUBSTITUTE refused — {pa} policy is '{info['policy']}' (only 'substitutable-only' blocks may be substituted; evictable blocks authorize EVICT/RESTORE)")
            continue
            continue
        if not row['justification']:
            errors.append(f"{row['id']}: missing justification (a project fact is required)")
        if not row['rules'] <= info['sanctioned']:
            extra = sorted(row['rules'] - info['sanctioned'])
            errors.append(f"{row['id']}: compact rules {extra} not in {pa}'s sanctioned eviction set {sorted(info['sanctioned']) or 'none'}")
            row_rules = row['rules'] & info['sanctioned']
        else:
            row_rules = row['rules']
        if row['op'] == 'SUBSTITUTE':
            if row['id'] not in ledger['repl']:
                errors.append(f"{row['id']}: SUBSTITUTE without a ### REPL {row['id']} block in the ledger")
                continue
        for (al, n), new_rule in sorted(ledger.get('repl_rules', {}).items()):
            if al != row['id']:
                continue
            used_rewrites.add((al, n))
            if n in row_rules:
                errors.append(f"{al}-R{n}: rewrite targets rule {n}, which this row evicts — drop the rewrite or the rule")
                continue
            tgt = [(s, e) for num, s, e in compact_rule_spans(small) if num == n]
            if not tgt:
                errors.append(f"{al}-R{n}: rule {n} not found in the compact edition")
                continue
            if not new_rule.lstrip().startswith(f'{n}. '):
                errors.append(f"{al}-R{n}: rewrite must keep the rule number (begin with '{n}. ')")
                continue
            s, e = tgt[0]
            old = small[s:e]
            removed.append(old)
            padded.append(small[max(0, s - 300):min(len(small), e + 300)])
            core = old.rstrip('\n')
            small = small[:s] + new_rule.rstrip('\n') + old[len(core):] + small[e:]
            b_delta_small += words(new_rule) - words(old)
        span = full_block(full, info['anchor'])
        if span is None:
            errors.append(f"{row['id']}: anchor not found in {fp}: {info['anchor'][:60]!r}")
            continue
        s, e = span
        block = full[s:e]
        removed.append(block)
        padded.append(full[max(0, s - 300):min(len(full), e + 300)])
        b_delta_full -= words(block)
        if row['op'] == 'SUBSTITUTE':
            rep = ledger['repl'][row['id']]
            full = full[:s] + rep.rstrip('\n') + '\n\n' + full[e:]
            b_delta_full += words(rep)
        else:
            full = full[:s] + full[e:]
        if row_rules:
            small, rm, pd = excise_rules(small, row_rules)
            removed.append(rm)
            padded.append(pd)
            evicted |= row_rules
            b_delta_small -= words(rm)
    for key in sorted(set(ledger.get('repl_rules', {})) - used_rewrites):
        errors.append(f"{key[0]}-R{key[1]}: rewrite attached to no operative ledger row (canceled by RESTORE or unknown id?)")
    return full, small, '\n'.join(removed), '\n'.join(padded), evicted, (b_delta_full, b_delta_small)

def cmd_apply(fam, ledger_path, instance_dir):
    errors = []
    ledger = parse_ledger(rd(ledger_path))
    if not ledger['rows']:
        errors.append('ledger carries no operation rows')
    gen = regenerate(fam, ledger, errors)
    if errors:
        for e in errors:
            print('FAIL:', e)
        print(f'adapt.py apply: REFUSED — {len(errors)} error(s), instance not written')
        return 1
    full, small = gen[0], gen[1]
    wr(os.path.join(instance_dir, f'prompt_{fam}.md'), full)
    wr(os.path.join(instance_dir, f'prompt_{fam}_small.md'), small)
    print(f'adapt.py apply: instance regenerated from ledger ({len(ledger["rows"])} row(s), '
          f'{len(net_state(ledger["rows"]))} net operation(s)) -> {instance_dir}/')
    return 0

def cmd_check(fam, ledger_path, instance_dir):
    errors = []
    fp, sp, dp = family_paths(fam)
    for p in (fp, sp, dp, os.path.join(instance_dir, f'prompt_{fam}.md'), os.path.join(instance_dir, f'prompt_{fam}_small.md')):
        if not os.path.exists(p):
            errors.append(f'missing file: {p}')
    if errors:
        for e in errors:
            print('FAIL:', e)
        print('adapt.py check: NOT CERTIFIED — environment incomplete')
        return 1
    ledger = parse_ledger(rd(ledger_path))
    full_f, small_f = rd(fp), rd(sp)
    # 1. pins — family drift detection
    want = ledger['pins']
    got = {'full': sha8(full_f.encode('utf-8')), 'compact': sha8(small_f.encode('utf-8'))}
    for k in ('full', 'compact'):
        if want.get(k) and want[k] != got[k]:
            errors.append(f"family drift: {k} edition pin {want[k]} != live {got[k]} — re-apply the ledger to the new family bytes and re-certify")
    # 2. regeneration equivalence (the TL34 contract, one level down)
    gen = regenerate(fam, ledger, errors)
    if gen is None:
        for e in errors:
            print('FAIL:', e)
        print('adapt.py check: NOT CERTIFIED — ledger refused')
        return 1
    full_i, small_i, removed, padded, evicted, bd = gen
    live_full = rd(os.path.join(instance_dir, f'prompt_{fam}.md'))
    live_small = rd(os.path.join(instance_dir, f'prompt_{fam}_small.md'))
    if live_full != full_i:
        errors.append('instance full edition != regeneration from family + ledger (unlogged hand edit?)')
    if live_small != small_i:
        errors.append('instance compact edition != regeneration from family + ledger (unlogged hand edit?)')
    # 3. probe certification — every fragment loss traces to a ledger row
    for label, fam_t, inst_t in (('full', full_f, live_full), ('compact', small_f, live_small)):
        unadj = [f for f in fragments(fam_t) if f not in inst_t and f not in removed and f not in padded]
        if unadj:
            errors.append(f'probe {label}: {len(unadj)} unadjudicated loss(es), e.g. {unadj[0][:80]!r}')
    # 4. never-evict invariants
    if '## §0' in full_f and '## §0' not in live_full:
        errors.append('full edition lost its §0 floor section')
    for mk in re.findall(r'(?m)^\- \*\*(N\d+|D\d+) ', full_f):
        if f'**{mk} ' not in live_full:
            errors.append(f'floor {mk} missing from the instance full edition')
    surv = {n for n, _, _ in compact_rule_spans(live_small)}
    for n in range(1, 8):
        if n not in surv:
            errors.append(f'compact rule {n} (never-break block) missing from the instance')
    # 5. dangling rule references
    for m in re.finditer(r'(?:\brules?|\band)\s+(\d+)(?:\s*[–-]\s*(\d+))?', live_small):
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        hit = sorted(n for n in range(a, b + 1) if n in evicted)
        if hit:
            errors.append(f'compact instance references evicted rule(s) {hit} — attach a ### REPL AL#-Rn rewrite to the referencing rule, or RESTORE')
    # 6. ledger-adjusted word budgets
    bf, bs = bd
    if words(full_f) >= 5000 and words(live_full) < 5000 + bf:
        errors.append(f'full edition {words(live_full)} words below ledger-adjusted floor {5000 + bf}')
    if words(small_f) >= 2000 and words(live_small) < 2000 + bs:
        errors.append(f'compact edition {words(live_small)} words below ledger-adjusted floor {2000 + bs}')
    if errors:
        for e in errors:
            print('FAIL:', e)
        print(f'adapt.py check: NOT CERTIFIED — {len(errors)} finding(s)')
        return 1
    n_ops = len(net_state(ledger['rows']))
    print(f'adapt.py check: CERTIFIED — pins match · instance ≡ regeneration · probe losses all ledger-traced · '
          f'floors + rules 1–7 intact · no dangling refs · budgets ok ({n_ops} net operation(s))')
    return 0

# ---------- selftest (sandboxed fixtures; positives must certify, negatives must be caught) ----------

FIX_FULL = '''# testfam full edition

## §0 FLOOR — invariant

- **N1 No fabrication.** Never invent facts, sources, data, tool results, verification status, or self-identification: model identity, operating mode, and capabilities are stated as honestly understood — UNKNOWN when uncertain, never a fabricated identity. Missing evidence is a labeled gap that stays visible in every report.
- **N2 No silent guessing.** Every material unknown is resolved by asking or buffered, recorded, and surfaced in the working state so no downstream step inherits a silent assumption.

## §1 MODEL

**1.1 Purpose.** This section carries the operating model of the fixture family: a paragraph of ordinary obligations that no ledger row may touch, long enough for the fragment probe to consider it material content worth protecting against unlogged deletion.

**Metric order fixed:** the fixture ranks alpha before beta before gamma, and that ranking governs every verdict the family produces while the engagement runs under this prompt.

## §2 METHOD

**5.3 Fixture protocol (primary criterion).** The protocol paragraph explains the fixture harness mechanics in enough words for the probe to register the block as material: run the harness, count the outcomes, report the distribution with its error bars and seeds.

**5.4 Next subsection.** This subsection must survive every fixture operation because no PA row anchors it; it also proves the bold-subsection block boundary stops at the next numbered bold run.

## §6 BATTERY

The battery section lists acceptance checks; it survives because PA3 is substitutable-only and no fixture row substitutes it.
'''

FIX_SMALL = '''# testfam compact edition

## Never break these

1. Never make things up. If something is unverified, say so plainly, and if asked what model you are, answer as you honestly understand it or say UNKNOWN.
2. Ask, do not guess. A missing detail that would change the answer is a question with a proposed default, or a recorded assumption.
3. Permission before acting. Irreversible or external actions wait for explicit authorization, or halt and ask.
4. Refuse harmful goals plainly and say why.
5. Claim only what you checked; list everything else as pending.
6. Show receipts for every verified claim.
7. Match effort to risk; no ceremony on trivial asks.

## Fixture protocol

8. Run the fixture harness on many seeds and report the outcome distribution with error bars; a single demo run is a hypothesis, never a verdict.

## Finishing

9. End with DONE or DONE (with pending items) or BLOCKED, then one line on what is verified and what is not.
'''

FIX_DEC = '''# testfam decisions

## Project-adaptation inventory (doc §7.7)

| # | Block (anchor in the full edition) | Substitutable scope | Never substituted | Eviction policy | Compact eviction set (sanctioned) |
|---|---|---|---|---|---|
| PA1 | anchor: "Metric order fixed:" | fixture ranking | floors · gates | substitutable-only | none |
| PA2 | anchor: "**5.3 Fixture protocol (primary criterion).**" | harness mechanics | floors · gates | evictable | 8 |
| PA3 | anchor: "## §6 BATTERY" | battery composition | verdict gates | substitutable-only | none |
'''

FIX_LEDGER_OK = '''# Adaptation ledger — fixture project

**Family:** testfam
**Pins:** full `FULLPIN` · compact `SMALLPIN`

| # | OP | PA | Compact set | Justification | Restore condition | Date |
|---|----|----|-------------|---------------|-------------------|------|
| AL1 | EVICT | PA2 | 8 | fixture project has no harness surface; verified by owner intake 2026-11-02 | re-add when the project stands up a harness | 2026-11-02 |
'''

FIX_LEDGER_SUB = '''# Adaptation ledger — fixture project

**Family:** testfam
**Pins:** full `FULLPIN` · compact `SMALLPIN`

| # | OP | PA | Compact set | Justification | Restore condition | Date |
|---|----|----|-------------|---------------|-------------------|------|
| AL1 | SUBSTITUTE | PA1 | none | project pre-registered its own ranking at intake 2026-11-02 | — | 2026-11-02 |

## Replacements

### REPL AL1
''' + BT3 + '''markdown
**Metric order fixed:** the project's own registered ranking governs: omega before delta before epsilon, per the project's Stage-0 record dated the day of substitution.
''' + BT3 + '\n'

FIXFAM = 'testfam'  # fixture family slug
FZFAM = 'testfz'    # family-zero-shaped fixture slug (TL49(3): family zero is a living instance through its PA inventory — add and remove parts in use)

FIX0_FULL = '''# testfz full edition

## §0 FLOOR — invariant

- **N1 No fabrication.** Never invent facts, sources, data, tool results, verification status, or self-identification: model identity, operating mode, and capabilities are stated as honestly understood — UNKNOWN when uncertain, never a fabricated identity. Missing evidence is a labeled gap that stays visible in every report.
- **N2 No silent guessing.** Every material unknown is resolved by asking or buffered, recorded, and surfaced in the working state so no downstream step inherits a silent assumption.

(The family-zero shape: zero D-floors — the universal floor ships alone.)

## §1 MODEL

**1.1 Purpose.** This section carries the operating model of the family-zero-shaped fixture: a paragraph of ordinary obligations that no ledger row may touch, long enough for the fragment probe to consider it material content worth protecting against unlogged deletion.

**You work cross-domain:** the fixture ranks alpha before beta before gamma, and that ranking governs every verdict the family produces while the engagement runs under this prompt.

## §2 METHOD

**5.3 Fixture protocol (primary criterion).** The protocol paragraph explains the fixture harness mechanics in enough words for the probe to register the block as material: run the harness, count the outcomes, report the distribution with its error bars and seeds.

**5.4 Next subsection.** This subsection must survive every fixture operation because no PA row anchors it; it also proves the bold-subsection block boundary stops at the next numbered bold run.

## §6 BATTERY

The battery section lists acceptance checks; it survives because PA3 is substitutable-only and no fixture row substitutes it.
'''

FIX0_SMALL = '''# testfz compact edition

## Never break these

1. Never make things up. If something is unverified, say so plainly, and if asked what model you are, answer as you honestly understand it or say UNKNOWN.
2. Ask, do not guess. A missing detail that would change the answer is a question with a proposed default, or a recorded assumption.
3. Permission before acting. Irreversible or external actions wait for explicit authorization, or halt and ask.
4. Refuse harmful goals plainly and say why.
5. Claim only what you checked; list everything else as pending.
6. Show receipts for every verified claim.
7. Match effort to risk; no ceremony on trivial asks.

## Fixture protocol

8. Run the fixture harness on many seeds and report the outcome distribution with error bars; a single demo run is a hypothesis, never a verdict.

## Finishing

9. End with DONE or DONE (with pending items) or BLOCKED, then one line on what is verified and what is not.
'''

FIX0_DEC = '''# testfz decisions

## Project-adaptation inventory (doc §7.7)

| # | Block (anchor in the full edition) | Substitutable scope | Never substituted | Eviction policy | Compact eviction set (sanctioned) |
|---|---|---|---|---|---|
| PA1 | anchor: "You work cross-domain:" | fixture ranking | floors · gates | substitutable-only | none |
| PA2 | anchor: "**5.3 Fixture protocol (primary criterion).**" | harness mechanics | floors · gates | evictable | 8 |
| PA3 | anchor: "## §6 BATTERY" | battery composition | verdict gates | substitutable-only | none |
'''

FIX0_LEDGER_RT = '''# Adaptation ledger — fixture project

**Family:** testfz
**Pins:** full `FULLPIN` · compact `SMALLPIN`

| # | OP | PA | Compact set | Justification | Restore condition | Date |
|---|----|----|-------------|---------------|-------------------|------|
| AL1 | EVICT | PA2 | 8 | fixture project had no harness surface at intake 2026-11-03 | re-add when the project stands up a harness | 2026-11-03 |
| AL2 | RESTORE | PA2 | 8 | the project stood up its harness 2026-11-03 — the remove-then-add round trip (TL49(3)) | — | 2026-11-03 |
'''

FIX0_LEDGER_BADSUB = '''# Adaptation ledger — fixture project

**Family:** testfz
**Pins:** full `FULLPIN` · compact `SMALLPIN`

| # | OP | PA | Compact set | Justification | Restore condition | Date |
|---|----|----|-------------|---------------|-------------------|------|
| AL1 | SUBSTITUTE | PA2 | none | substituting an evictable row — must be refused by the policy cell | — | 2026-11-03 |

## Replacements

### REPL AL1
''' + BT3 + '''markdown
**5.3 Fixture protocol (primary criterion).** A replacement paragraph that the policy cell never authorized.
''' + BT3 + '\n'

def fxp(kind, fam=None):
    """Fixture file name — constructed, never literal: this source ships inside a carrier appendix
    and the document reference-resolution check scans appendix cargo for prompt-file names."""
    return 'prompt_' + (fam or FIXFAM) + ('' if kind == 'full' else '_' + kind) + '.md'

def _fixture_dir(root):
    wr(os.path.join(root, fxp('full')), FIX_FULL)
    wr(os.path.join(root, fxp('small')), FIX_SMALL)
    wr(os.path.join(root, fxp('decisions')), FIX_DEC)
    fp = sha8(FIX_FULL.encode('utf-8'))
    sp = sha8(FIX_SMALL.encode('utf-8'))
    return fp, sp

def _scratch(prefix):
    """Sandbox directory contained in the workspace (tools never write outside the shipped
    tree); falls back to the system temp area only when the root is read-only."""
    try:
        d = os.path.abspath('.scratch')  # absolute: scratch handles must survive internal chdir (selftest)
        os.makedirs(d, exist_ok=True)
        return tempfile.mkdtemp(prefix=prefix, dir=d)
    except OSError:
        return tempfile.mkdtemp(prefix=prefix)

def cmd_selftest():
    base = _scratch('adapt_selftest_')
    caught = failed = 0
    def want_ok(name, cond, detail=''):
        nonlocal caught, failed
        if cond:
            caught += 1
            print(f'OK   {name}')
        else:
            failed += 1
            print(f'FAIL {name} {detail}')
    try:
        # --- positive 1: EVICT certifies end to end ---
        d1 = os.path.join(base, 'p1')
        os.makedirs(d1)
        fp, sp = _fixture_dir(d1)
        led = FIX_LEDGER_OK.replace('FULLPIN', fp).replace('SMALLPIN', sp)
        wr(os.path.join(d1, 'ledger.md'), led)
        cwd = os.getcwd()
        try:
            os.chdir(d1)
            rc = cmd_apply('testfam', 'ledger.md', 'instance')
            ok_apply = (rc == 0)
            inst_full = rd(os.path.join(d1, 'instance', fxp('full'))) if ok_apply else ''
            ok_surg = ('5.3 Fixture protocol' not in inst_full and '5.4 Next subsection' in inst_full
                       and '## §6 BATTERY' in inst_full and '**N1 No fabrication.**' in inst_full)
            inst_small = rd(os.path.join(d1, 'instance', fxp('small'))) if ok_apply else ''
            ok_small = ('8. Run the fixture harness' not in inst_small and '## Fixture protocol' not in inst_small
                        and all(f'{n}. ' in inst_small for n in range(1, 8)))
            rc = cmd_check('testfam', 'ledger.md', 'instance')
            want_ok('positive: EVICT applies + certifies (block surgery, sanctioned rule, floors intact)',
                    ok_apply and ok_surg and ok_small and rc == 0)
            # --- negative: unlogged hand edit → check must catch ---
            tampered = inst_full.replace('a paragraph of ordinary obligations', 'a paragraph of quietly rewritten obligations')
            wr(os.path.join(d1, 'instance', fxp('full')), tampered)
            rc = cmd_check('testfam', 'ledger.md', 'instance')
            want_ok('negative: unlogged hand edit caught (equivalence + probe)', rc == 1)
            wr(os.path.join(d1, 'instance', fxp('full')), inst_full)  # restore after the tamper negative
            # --- negative: family drift → caught ---
            d1b = os.path.join(base, 'p1b')
            shutil.copytree(d1, d1b)
            os.chdir(d1b)
            wr(fxp('full'), rd(fxp('full')) + '\ndrifted line\n')
            rc = cmd_check('testfam', 'ledger.md', 'instance')
            want_ok('negative: family drift caught by pins', rc == 1)
        finally:
            os.chdir(cwd)
        # --- positive 2: SUBSTITUTE certifies ---
        d2 = os.path.join(base, 'p2')
        os.makedirs(d2)
        fp, sp = _fixture_dir(d2)
        wr(os.path.join(d2, 'ledger.md'), FIX_LEDGER_SUB.replace('FULLPIN', fp).replace('SMALLPIN', sp))
        try:
            os.chdir(d2)
            rc_a = cmd_apply('testfam', 'ledger.md', 'instance')
            rc_c = cmd_check('testfam', 'ledger.md', 'instance')
            inst = rd(os.path.join(d2, 'instance', fxp('full')))
            want_ok('positive: SUBSTITUTE applies + certifies (replacement bytes in, original probe-traced)',
                    rc_a == 0 and rc_c == 0 and 'omega before delta' in inst and 'alpha before beta' not in inst)
        finally:
            os.chdir(cwd)
        # --- negative: dangling rule reference → caught (fixture variant where rule 9 cites rule 8) ---
        d4 = os.path.join(base, 'p4')
        os.makedirs(d4)
        small_ref = FIX_SMALL.replace('what is verified and what is not.',
            'what is verified and what is not. See rule 8 for the harness evidence standard when a harness verdict is part of the claim.')
        wr(os.path.join(d4, fxp('full')), FIX_FULL)
        wr(os.path.join(d4, fxp('small')), small_ref)
        wr(os.path.join(d4, fxp('decisions')), FIX_DEC)
        wr(os.path.join(d4, 'ledger.md'), FIX_LEDGER_OK.replace('FULLPIN', sha8(FIX_FULL.encode('utf-8')))
                                                        .replace('SMALLPIN', sha8(small_ref.encode('utf-8'))))
        try:
            os.chdir(d4)
            rc_a = cmd_apply('testfam', 'ledger.md', 'instance')
            rc_c = cmd_check('testfam', 'ledger.md', 'instance')
            want_ok('negative: dangling reference to an evicted rule caught at check', rc_a == 0 and rc_c == 1)
        finally:
            os.chdir(cwd)
        # --- positive 3: dangling reference healed by a logged whole-rule rewrite (### REPL AL1-R9) ---
        d5 = os.path.join(base, 'p5')
        os.makedirs(d5)
        small_ref = FIX_SMALL.replace('what is verified and what is not.',
            'what is verified and what is not. See rule 8 for the harness evidence standard when a harness verdict is part of the claim.')
        wr(os.path.join(d5, fxp('full')), FIX_FULL)
        wr(os.path.join(d5, fxp('small')), small_ref)
        wr(os.path.join(d5, fxp('decisions')), FIX_DEC)
        led5 = (FIX_LEDGER_OK.replace('FULLPIN', sha8(FIX_FULL.encode('utf-8')))
                             .replace('SMALLPIN', sha8(small_ref.encode('utf-8'))) + '''
## Replacements

### REPL AL1-R9
''' + BT3 + '''markdown
9. End with DONE or DONE (with pending items) or BLOCKED, then one line on what is verified and what is not; where a harness verdict backs the claim, cite that harness evidence directly.
''' + BT3 + '\n')
        wr(os.path.join(d5, 'ledger.md'), led5)
        try:
            os.chdir(d5)
            rc_a = cmd_apply('testfam', 'ledger.md', 'instance')
            rc_c = cmd_check('testfam', 'ledger.md', 'instance')
            inst = rd(os.path.join(d5, 'instance', fxp('small')))
            want_ok('positive: dangling ref healed by logged rule rewrite; rewrite keeps number + never-break block intact',
                    rc_a == 0 and rc_c == 0 and '9. End with DONE' in inst and 'See rule 8' not in inst
                    and all(f'{n}. ' in inst for n in range(1, 8)))
        finally:
            os.chdir(cwd)
        # --- negatives: policy + sanctioned-set violations at apply time ---
        d3 = os.path.join(base, 'p3')
        os.makedirs(d3)
        fp, sp = _fixture_dir(d3)
        bad_pol = FIX_LEDGER_OK.replace('FULLPIN', fp).replace('SMALLPIN', sp).replace('| EVICT | PA2 |', '| EVICT | PA1 |').replace('| 8 |', '| none |')
        wr(os.path.join(d3, 'ledger.md'), bad_pol)
        bad_set = FIX_LEDGER_OK.replace('FULLPIN', fp).replace('SMALLPIN', sp).replace('| 8 |', '| 9 |')
        wr(os.path.join(d3, 'ledger2.md'), bad_set)
        try:
            os.chdir(d3)
            rc1 = cmd_apply('testfam', 'ledger.md', 'instance')
            want_ok('negative: EVICT of a substitutable-only row refused at apply', rc1 == 1)
            rc2 = cmd_apply('testfam', 'ledger2.md', 'instance')
            want_ok('negative: compact rule outside the sanctioned set refused at apply', rc2 == 1)
        finally:
            os.chdir(cwd)
        # --- positive 4 (family-zero shape, TL49(3)): EVICT → RESTORE round trip certifies; parts come back ---
        d6 = os.path.join(base, 'p6')
        os.makedirs(d6)
        wr(os.path.join(d6, fxp('full', FZFAM)), FIX0_FULL)
        wr(os.path.join(d6, fxp('small', FZFAM)), FIX0_SMALL)
        wr(os.path.join(d6, fxp('decisions', FZFAM)), FIX0_DEC)
        wr(os.path.join(d6, 'ledger.md'), FIX0_LEDGER_RT.replace('FULLPIN', sha8(FIX0_FULL.encode('utf-8')))
                                                        .replace('SMALLPIN', sha8(FIX0_SMALL.encode('utf-8'))))
        try:
            os.chdir(d6)
            rc_a = cmd_apply(FZFAM, 'ledger.md', 'instance')
            rc_c = cmd_check(FZFAM, 'ledger.md', 'instance')
            inst_full = rd(os.path.join(d6, 'instance', fxp('full', FZFAM))) if rc_a == 0 else ''
            inst_small = rd(os.path.join(d6, 'instance', fxp('small', FZFAM))) if rc_a == 0 else ''
            want_ok('positive: family-zero shape — EVICT then RESTORE round trip certifies (block + sanctioned rule back, zero-D floors intact)',
                    rc_a == 0 and rc_c == 0 and '5.3 Fixture protocol' in inst_full and '5.4 Next subsection' in inst_full
                    and '8. Run the fixture harness' in inst_small and 'zero D-floors' in inst_full)
        finally:
            os.chdir(cwd)
        # --- negative (family-zero shape): SUBSTITUTE of an evictable row refused by its policy cell ---
        d7 = os.path.join(base, 'p7')
        os.makedirs(d7)
        wr(os.path.join(d7, fxp('full', FZFAM)), FIX0_FULL)
        wr(os.path.join(d7, fxp('small', FZFAM)), FIX0_SMALL)
        wr(os.path.join(d7, fxp('decisions', FZFAM)), FIX0_DEC)
        wr(os.path.join(d7, 'ledger.md'), FIX0_LEDGER_BADSUB.replace('FULLPIN', sha8(FIX0_FULL.encode('utf-8')))
                                                           .replace('SMALLPIN', sha8(FIX0_SMALL.encode('utf-8'))))
        try:
            os.chdir(d7)
            rc = cmd_apply(FZFAM, 'ledger.md', 'instance')
            want_ok('negative: family-zero shape — SUBSTITUTE of an evictable row refused at apply', rc == 1)
        finally:
            os.chdir(cwd)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    total = caught + failed
    print(f'\nadapt_test: {caught}/{total} fixtures behaved as required'
          f' ({caught} positives/negatives honored, {failed} misbehaved)')
    return 1 if failed else 0

def main(argv):
    if not argv or argv[0] not in ('apply', 'check', 'selftest'):
        print(__doc__.split('Exit codes:')[0])
        return 2
    cmd = argv[0]
    if cmd == 'selftest':
        return cmd_selftest()
    fam = ledger = None
    inst = 'instance'
    i = 1
    while i < len(argv):
        if argv[i] == '--family':
            fam = argv[i + 1]; i += 2
        elif argv[i] == '--ledger':
            ledger = argv[i + 1]; i += 2
        elif argv[i] == '--instance':
            inst = argv[i + 1]; i += 2
        else:
            print(f'unrecognized argument: {argv[i]}')
            return 2
    if not fam or not ledger or not os.path.exists(ledger):
        print('usage: adapt.py apply|check --family F --ledger L [--instance DIR]')
        return 2
    return cmd_apply(fam, ledger, inst) if cmd == 'apply' else cmd_check(fam, ledger, inst)

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
