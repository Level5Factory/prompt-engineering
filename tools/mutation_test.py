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
