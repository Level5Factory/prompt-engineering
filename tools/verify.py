#!/usr/bin/env python3
"""Mechanical V&V suite — canonical runner for the derivation-doc §8 checks plus workspace integrity.

Run: python3 tools/verify.py     (exit 0 = no FAIL; WARN = advisory)
Canonical source: the appendices of prompt_template_derivation.md — tools/ on disk is a regenerable
artifact and byte-sync with the appendix is enforced below (edit the appendix, re-extract, never drift).

Design rule (RC1): every recorded fact this suite can recompute — hashes, counts, budgets — is
recomputed here from the artifact or from git, never trusted from prose or memory.
The engine is domain-agnostic: families are auto-discovered from prompt_<family>_decisions.md files
and <family>_coverage_matrix.md certification records (layout-aware: domains/<family>/ ship-unit
folders, or vv/ in flat layouts); per-family facts (battery size, verdict vocabulary) are
parsed from the §R register, never hardcoded. Generic primitives live in tools/checks_lib.py (importable
by external suites); this file is the workspace wiring. Workspace-history checks run only when their subject
(tags, README, bundles) exists, so the suite is runnable in a fresh environment after extraction.
"""
import re, os, sys, glob, subprocess

try:  # suite primitives (recorder, discovery, portable hashing, VCS detection) — Appendix E
    from checks_lib import (GIT, TAGS, R, check, warn, rd, git, in_hist, sha8, file_sha8,
                            report, discover_families, LAYOUT, tpath, fam_dir, md_glob)
except ImportError:
    print('verify.py: tools/checks_lib.py missing — run: bash tools/repo.sh extract')
    sys.exit(3)

# ---------- 0. family discovery (domain-agnostic engine; no family names in this source) ----------
FAMS, FAM = discover_families()  # 'template' excluded: process-level record, not a domain
# Mode detection (doc §8 check 19): the workspace-side process record never travels to run folders.
WORKSPACE = os.path.exists(tpath('prompt_template_decisions.md'))  # layout-aware (folders: template/)
RUN_KIND = 'generation' if FAMS else 'materialization'  # run folder: family generation when a family decisions file exists, else template materialization (TL48 single-step vocabulary; doc §8 check 19)
MODE = 'workspace' if WORKSPACE else f'run {RUN_KIND}'
if WORKSPACE or RUN_KIND == 'generation':
    check(len(FAMS) >= 1, "family discovery: at least one decisions file present", str(FAMS))
else:
    check(not FAMS, "materialization run: no family decisions file (template human guide only)", str(FAMS))

def reg_text(fam):
    m = FAM[fam]['matrix']
    if not os.path.exists(m): return ''
    M = rd(m); i = M.find('## §R')
    return M[i:] if i >= 0 else ''

def reg_facts(fam):
    reg = reg_text(fam)
    m6 = re.search(r'groups ([A-Z])(?:–([A-Z]))? = (\d+) checks', reg)
    m8 = re.search(r'\*\*R8 Verdicts:\*\* ([A-Za-z/ -]+?)(?: \(| \|)', reg)  # case-extended (TL48): family-zero verdicts are lowercase prose words (done / done-with-pending / blocked); domain families keep uppercase vocabularies
    return (int(m6.group(3)) if m6 else None,
            [v.strip() for v in m8.group(1).split(' / ') if v.strip()] if m8 else [])

def FAMREF(f):
    """Reference pattern that names family f in a ship doc. Family zero's name is a common English
    word ('generic' appears as ordinary prose across template and family records), so its isolation
    binds file-form references only — never the bare word (TL48)."""
    if f == 'generic':
        return r'prompt_generic(?:_small|_human_guide|_decisions)?\.md|generic_coverage_matrix\.md'
    return r'\b' + re.escape(f) + r'\b|prompt_' + re.escape(f)

HIST_TAGS = [t for t in TAGS if 'archive' in git('ls-tree', '--name-only', t).split()] if GIT else []
APX_MARK = '\n## Appendices'  # prose obligations govern the body; appendices are inert tool cargo (TOOL-SYNC + purity govern them)
def body(p): return rd(p).partition(APX_MARK)[0]

TSRC = [tpath(x) for x in ('prompt_template.md', 'prompt_template_derivation.md')]  # TV-2.0: the template source files — the compact instance retired (canonical instance = family zero's published compact); the ops guide is the third source-set member, carried at the workspace root
BASE = TSRC + [tpath('prompt_template_human_guide.md'), tpath('prompt_template_decisions.md')] \
    + ([tpath('agent_ops_guide.md')] if os.path.exists(tpath('agent_ops_guide.md')) else []) \
    + (['README.md'] if os.path.exists('README.md') else [])
LIVE = BASE + [f for m in FAM.values() for f in (m['large'], m['small'], m['guide'], m['matrix'], m['decisions'])]
LIVE_NAMES = {os.path.basename(x) for x in LIVE}  # bare-name references stay valid under both layouts
FOLDER_READMES = [x for x in md_glob('README.md') if x != 'README.md']  # ship-optional folder front doors (TL41)
d = rd(tpath('prompt_template_derivation.md')) if os.path.exists(tpath('prompt_template_derivation.md')) else ''

# ---------- 1. inventory (mode-aware, doc §8 check 19: run folders carry the source set, not the records) ----------
def wanted(f):
    if f == 'prompt_template_decisions.md': return WORKSPACE  # workspace-side record; never travels
    if f == 'prompt_template_human_guide.md':
        return WORKSPACE or RUN_KIND == 'materialization'  # the materialization deliverable; not a generation input (TV-2.0: the template compact instance retired — family compacts build from their own full editions, doc §7.6)
    return True  # large template + derivation doc always; family files wherever a family is discovered
for f in LIVE:
    if wanted(f): check(os.path.exists(f), f"exists: {f}")
LIVE_PRESENT = [f for f in LIVE if os.path.exists(f)]  # content loops scan present files; absences are FAILs above
OWNER_KITS = ['test_protocol_and_criteria.md', 'suite_regression_battery.md']  # owner-facing test artifacts (TL44 names); permanent, not part of the shipped derivation set
RETIRED_KITS = ['blind_test_packet.md', 'battery_run_kit.md', 'grading_prompt_step1.md', 'grading_prompt_step2.md', 'grade_prompt_stage1.md', 'grade_prompt_stage2.md']  # kit/card names retired by the TL44 rename and the TL48-B3 kickoff retirement (task texts now live in the packet + ops-guide §10): append-only approval bullets and record rows keep them as inert labels; exemption is name-exact and mode-independent (no git needed — copy/run modes resolve identically)
RETIRED_CARD_RE = re.compile(r'^(?:test_)?generation_prompt_(?:step1_template|step2_[\w\-]+)\.md$')  # the retired per-family run cards, matched by FORM (this source stays family-agnostic — no family names, §0)
RETIRED_NAMES = ['prompt_template_small.md', 'template_compact_adjudication.md']  # TV-2.0 retirements (TL48-B2): append-only record rows and historical pins legitimately carry the retired names; exemption is name-exact and mode-independent (RETIRED_KITS pattern); workspace mode also resolves them in the version-control history
WSL_DEC = 'workspace_decisions.md'  # workspace-side decision record (TL42 split): environment/workflow decisions, never inside a ship folder
if LAYOUT == 'folders':
    # ship-unit layout (TL41): root carries the global map + the inheritance manual; units live in their folders
    root_md = sorted(x for x in os.listdir('.') if x.endswith('.md'))
    exp_root = sorted(['README.md', 'SKILLS.md'] + ([WSL_DEC] if os.path.exists(WSL_DEC) or WORKSPACE else [])) if (os.path.exists('SKILLS.md') or WORKSPACE) else sorted(['README.md'] + ([WSL_DEC] if os.path.exists(WSL_DEC) else []))
    # the global map + the two workspace-side records (decisions · accumulating skills ledger, TL49(5)); the inheritance manual ships inside template/ (TL48-B4); a misplaced ship-unit file at root is a stray, not an expectation
    check(root_md == exp_root, "workspace root .md = global map + workspace-side records only (ship units live in folders)", str(root_md))
    tdir = sorted(x for x in os.listdir('template') if x.endswith('.md'))
    exp_t = sorted(['prompt_template.md', 'prompt_template_derivation.md',
                    'prompt_template_decisions.md', 'prompt_template_human_guide.md',
                    'agent_ops_guide.md']  # the inheritance manual joined the ship unit (TL48-B4): template/ ships the whole engine — sources, process doc, manual, records
                   + (['README.md'] if 'README.md' in tdir else []))
    check(tdir == exp_t, "template/ = the template-group ship unit incl. the operations manual (+ optional folder guide)", str(tdir))
    doms = sorted(x for x in os.listdir('domains') if os.path.isdir(f'domains/{x}'))
    DOMAIN_FAMS = [f for f in FAMS if f != 'generic']  # family zero ships as generic/, a sibling of template/ and domains/ — it is not a domain (TL48)
    check(doms == sorted(DOMAIN_FAMS), "domains/ = one folder per registered domain family (family-zero ships in generic/)", str(doms))
    for fam0 in FAMS:
        fdir0 = fam_dir(fam0)
        got = sorted(x for x in os.listdir(fdir0) if x.endswith('.md')) if os.path.isdir(fdir0) else []
        exp = sorted([f'prompt_{fam0}.md', f'prompt_{fam0}_small.md', f'prompt_{fam0}_decisions.md',
                      f'prompt_{fam0}_human_guide.md', f'{fam0}_coverage_matrix.md']
                     + (['README.md'] if 'README.md' in got else []))
        check(got == exp, f"{fdir0} = the ship unit: four deliverables + certification record (+ optional folder guide)", str(got))
    if os.path.isdir('testing'):
        got_t = sorted(x for x in os.listdir('testing') if x.endswith('.md'))
        exp_t2 = sorted(OWNER_KITS + (['README.md'] if 'README.md' in got_t else []))  # TL48: the kickoff prompts live in the ops guide §10 (byte-identical mirror of the packet's task blocks, checked in 3b) — the standalone prompt cards retired; the folder guide is ship-optional here too (TL42)
        check(got_t == exp_t2, "testing/ = the owner test kits (+ optional folder guide) — kickoff prompts live in the ops guide §10", str(got_t))
    else:
        check(False, "testing/ folder present (owner test artifacts; kickoff prompts ride in the ops guide §10)")
else:
    strays = [p for p in os.listdir('.') if p.endswith('.md') and p not in LIVE and p not in OWNER_KITS]
    check(not strays, "no stray root .md (owner test kits excepted by name)", str(strays))
if os.path.isdir('vv'):
    if LAYOUT == 'folders':
        exp_vv = ['validated_counters.md', 'warn_ledger.md']  # TL49(4): the two workspace-side law records (recorded-counter law + WARN aging) — matrices ship inside their folders (TL41); vv/fleet/ is excluded below
    else:
        exp_vv = sorted(f'{f}_coverage_matrix.md' for f in FAMS)
    got_vv = sorted(x for x in os.listdir('vv') if x != 'fleet')  # vv/fleet/ = owner-side fleet evidence (tracked for durability)
    check(got_vv == exp_vv, "vv/ = the workspace-level law records (counter record + WARN ledger; flat run folders: the matrices) (+ optional fleet/ evidence dir)", str(got_vv))
else:
    check(not FAMS or LAYOUT == 'folders', "vv/ exists once families are registered", str(FAMS))

# ---------- 2. reference resolution (disk, or git history for historical paths) ----------
CTX_HIST = ['former', 'folded', 'Lineage', 'renamed', 'superseded', 'removed', 'historical',
            'Restore', 'restore', 'comparison', 'purge', 'retire', 'retires', 'retired', 'retirement'] + HIST_TAGS
for f in LIVE_PRESENT:
    t = body(f)  # appendices are inert tool cargo (check-3 policy): workspace-mechanics paths inside tool sources are legitimate
    for p in sorted(set(re.findall(r'(?:vv|tools|backups|domains|template|testing)/[A-Za-z0-9_\-\.]+\.(?:md|py|sh|bundle)', t))):
        if os.path.exists(p): continue
        if p.startswith('backups/'): continue  # gitignored regenerable artifact — absent in fresh clones by design
        if p == 'tools/wsctl.sh' and not os.path.exists(p): continue  # workspace-native recorded-state wrapper (TL42 split): never embedded, never shipped in run folders — the label is inert exactly where the file is absent (TD8); where present, the exists-check resolves it and 13b carries accountability
        if GIT and in_hist(p): continue  # a renamed/retired path resolves in the version-control history (TL44 naming round; append-only rows legitimately carry old paths)
        name = os.path.basename(p)
        if name in RETIRED_KITS or name in RETIRED_NAMES or RETIRED_CARD_RE.match(name): continue  # same name-exact exemption as check 3: a repository whose history starts after the retirement cannot resolve these paths
        if not GIT: continue  # historical resolution needs git; copy mode degrades to a skip (TD4 policy, same as prompt refs) — workspace mode is the strict authority
        i = t.find(p); ctx = t[max(0, i-90):i+len(p)+40]
        check(any(k in ctx for k in CTX_HIST), f"{f}: live ref {p}", ctx[:100])
    if GIT:
        for p in sorted(set(re.findall(r'(?:archive|uploads)/[A-Za-z0-9_\-\.]+', t))):
            if p.endswith(('/', '.')): continue
            check(in_hist(p), f"{f}: historical ref {p} resolves in git history")
    fam_paths = {x for m in FAM.values() for x in m.values()}
    for p in sorted(set(re.findall(r'\bprompt_[a-z_]+\.md', t))):
        if p in LIVE or p in LIVE_NAMES or p in fam_paths or p.startswith('prompt_template'): continue
        if os.path.exists(p) or md_glob(p): continue
        if not GIT: continue  # historical resolution needs git; copy mode degrades to a skip (TD4) — context sweep still applies
        check(in_hist(p) or in_hist('archive/' + p), f"{f}: prompt ref {p} resolves (disk or git history)")

# ---------- 3. absent-file reference sweep (any .md named but not on disk must sit in historical context) ----------
CTX = CTX_HIST + ['→', 'no committed state', 'originally recorded', 'recording error', 'v1.0', 'patch log', 'Patch log']
_HIST_BASENAMES = None
def hist_basenames():  # every filename that ever existed in the version-control history (bare-name historical resolution, TL44: append-only rows legitimately carry renamed-away names)
    global _HIST_BASENAMES
    if _HIST_BASENAMES is None:
        _HIST_BASENAMES = {os.path.basename(l) for l in git('log', '--all', '--format=', '--name-only').splitlines() if l.strip()}
    return _HIST_BASENAMES
for f in LIVE_PRESENT:
    t = body(f)
    for m0 in re.finditer(r'\b([\w\-]+\.md)\b', t):
        name = m0.group(1)
        prev = t[m0.start()-1] if m0.start() else ' '
        if prev in '<>_*{}/' or os.path.exists(name) or name in LIVE_NAMES or name in FOLDER_READMES: continue  # schema placeholders / dir-qualified refs (§2) / live files (either layout)
        if name in OWNER_KITS or name in RETIRED_KITS or RETIRED_CARD_RE.match(name) or name in RETIRED_NAMES or name in ('prompt_template_decisions.md', 'workspace_decisions.md', 'README.md', 'prompt_template_human_guide.md'): continue  # workspace-side records (kits, process records, map) + the materialization output (template guide) + retired names: absent from run folders by design — references in shipped docs are inert labels; exists-checks (mode-aware) carry the accountability
        if GIT and name in hist_basenames(): continue  # a renamed/retired file resolves by name in the version-control history (TL44); copy mode degrades to the context sweep (TD4 policy)
        ctx = t[max(0, m0.start()-90):m0.end()+70].replace('\n', ' ')
        check(any(k in ctx for k in CTX), f"{f}: absent-file reference '{name}' only in historical context", ctx[:110])

# ---------- 3b. kickoff task texts: packet <-> ops-guide §10 byte-identical mirror (TL48; grading-system integrity, TL42) ----------
def task_blocks(text, label='Task text'):
    out = []
    for m0 in re.finditer(rf'(?m)^(?:#+ |\*\*){label} \(paste verbatim[^\n]*$', text):
        k = text.index('\n', m0.end()) + 1
        lines = []
        while k < len(text):
            e = text.find('\n', k)
            line = text[k:e if e >= 0 else len(text)]
            if line.startswith('> ') or line == '>':
                lines.append(line)
            elif lines:
                break
            k = (e + 1) if e >= 0 else len(text)
        if lines:
            out.append('\n'.join(lines))
    return out
PKT = 'testing/test_protocol_and_criteria.md'
if os.path.exists(PKT):
    pblocks = task_blocks(rd(PKT))
    gblocks = task_blocks(rd(PKT), 'Grading task text')
    check(len(pblocks) == 3, "packet carries three paste-ready task texts (materialization, family generation, novel domain)", str(len(pblocks)))
    check(len(gblocks) == 1, "packet carries the one remote-grading task text (run-type branch inside)", str(len(gblocks)))
    # The mirror lives in the ops-guide BODY §10 (appendices are inert tool cargo — scan the body
    # only; embedded tool sources can contain header-like strings). Any mirror drift fails here:
    # edit the packet, re-embed §10 from its bytes — never hand-edit one side.
    if os.path.exists(tpath('agent_ops_guide.md')):
        ob = body(tpath('agent_ops_guide.md'))
        check(task_blocks(ob) == pblocks, "ops-guide §10: the three run task texts are byte-identical to the packet's")
        check(task_blocks(ob, 'Grading task text') == gblocks, "ops-guide §10: the grading task text is byte-identical to the packet's")

# ---------- 3c. enumerated beats: decisions-file rows cross-bind the matrix §R (TL48; same-round drift rule) ----------
BEAT_LINE = re.compile(r'(?m)^- \*\*Beats ([^(*]+?) \((\d+)\):\*\*(.*)$')
BEAT_BINDS = {  # group -> (§R row id, count extractor); extractor None = labels-only group
    'floors': ('R3', 'floors'), 'stages': ('R5', 'stages'), 'battery': ('R6', r'= (\d+) checks'),
    'roles': ('R7', r'\((\d+)\)'), 'compact rules': ('R11', r'(\d+) rules'),
    'compact blocks': ('R11', r'blocks \((\d+)'), 'transfer': ('R13', r'transfer map \((\d+) rows\)'),
    'verdicts': ('R8', None), 'knobs': ('R9', 'knobs'), 'slots': ('R10', r'\((?:large, )?(\d+)\)'),
}
CORE_BEATS = {'floors', 'stages', 'battery', 'roles', 'compact rules', 'compact blocks', 'transfer', 'verdicts'}
def rrow(rt, rid):
    m = re.search(rf'(?m)^\*\*{rid} .*$', rt)
    return m.group(0) if m else None
def rrow_body(row):  # text after the bold header (the row's payload)
    return row.split(':**', 1)[1] if ':**' in row else row
_NN = len(re.findall(r'(?m)^- \*\*N\d+ ', body(tpath('prompt_template.md')))) if os.path.exists(tpath('prompt_template.md')) else 0
check(_NN >= 1, "universal N-floors counted from the large template (beats 'floors' bind)", str(_NN))
for fam in FAMS:
    dt = rd(FAM[fam]['decisions'])
    rows = BEAT_LINE.findall(dt)
    groups = [g.strip().lower() for g, _, _ in rows]
    # Beats PRESENCE is mode-independent: a run folder's decisions file must carry them too (they
    # are the run's authoritative inventories); the numeric binds need §R, which run folders lack
    # by design (the returned matrix carries no register) — binds run only where §R exists.
    check(CORE_BEATS <= set(groups), f"{fam}: decisions file carries the core enumerated-beats groups", str(sorted(set(groups))))
    check(len(groups) == len(set(groups)), f"{fam}: beats groups unique", str(groups))
    rt = reg_text(fam)
    if rt:
        for g, n, labels in rows:
            g = g.strip().lower(); n = int(n)
            if g not in BEAT_BINDS:
                check(False, f"{fam}: beats group '{g}' is bindable (known groups: {sorted(BEAT_BINDS)})"); continue
            rid, ext = BEAT_BINDS[g]
            row = rrow(rt, rid)
            if row is None:
                check(False, f"{fam}: beats '{g}' — §R row {rid} absent"); continue
            if ext is not None:
                if ext == 'floors':
                    md = re.search(r'D-floors \((\d+)\)', row)
                    exp = (int(md.group(1)) if md else 0) + _NN
                elif ext == 'stages':
                    seg = rrow_body(row).split('(each')[0]
                    exp = len(re.findall(r'(?:^|·)\s*(\d+)\s', seg))
                elif ext == 'knobs':
                    seg = rrow_body(row).split('| anchor')[0]
                    exp = len([x for x in seg.split('·') if x.strip()])
                else:
                    me = re.search(ext, row)
                    if me is None:
                        check(False, f"{fam}: beats '{g}' — §R {rid} carries no count matching {ext}"); continue
                    exp = int(me.group(1))
                check(n == exp, f"{fam}: beats '{g}' count ({n}) == the §R-derived count ({exp})", f'{n} vs {exp}')
            for lab in [x.strip() for x in labels.split('·') if x.strip()]:
                check(lab in row, f"{fam}: beats '{g}' label is a substring of §R {rid}", lab[:60])

# ---------- 4. version-ledger pins (parsed from doc §10; recomputed from tagged bytes when git exists) ----------
def pin(tag, path):
    for cand in (path, f'template/{path}'):  # tags predate or postdate the folders layout (TL41)
        r0 = subprocess.run(['git', 'show', f'{tag}:{cand}'], capture_output=True)
        if r0.returncode == 0:
            return sha8(r0.stdout)
    return sha8(b'')
LEDGER = re.findall(r'^\| (TV-[\d.]+) \| ([\d\-]+) \|.*\| ([0-9a-f]{8}) / ([0-9a-f]{8})', d, re.M)
check(len(LEDGER) >= 1, "derivation doc §10 carries the TV ledger (rows with double hash pins)", str(len(LEDGER)))
if LEDGER:
    latest = max(LEDGER, key=lambda r: tuple(int(x) for x in r[0].split('-')[1].split('.')))
    ver, _date, h1, h2 = latest
    if os.path.exists(tpath('prompt_template.md')):
        cur = file_sha8(tpath('prompt_template.md'))
        check(cur == h1, f"live large template == latest ledger source pin ({ver})", f"{cur} vs {h1}")
    if GIT and f'validated-{ver}' in TAGS:
        rec = pin(f'validated-{ver}', tpath('prompt_template.md'))
        check(rec == h1, f"ledger {ver} source pin == recomputed tagged bytes", f"{h1} vs {rec}")
    # h2 = the retired compact instance's final hash (TV-2.0 output pin, inert record): family matrices still carry it as a historical structural pin
    for fam, mm in FAM.items():
        if not os.path.exists(mm['matrix']): continue
        t = rd(mm['matrix'])
        if WORKSPACE:
            check(h1 in t and h2 in t, f"{fam} matrix pins latest template hashes ({ver})")
        else:
            check(h1 in t, f"{fam} matrix pins the large-template hash it derived against (run mode)")

# ---------- 5. per-family structure (facts parsed from §R, never hardcoded) ----------
budgets = re.search(r'full edition ≈ ([\d,]+)–([\d,]+) words; compact edition ≈ ([\d,]+)–([\d,]+) words at ≤ (\d+)', d)
FL, FH, CL, CH, RMAX = (int(x.replace(',', '')) for x in budgets.groups()) if budgets else (0, 10**9, 0, 10**9, 65)
check(bool(budgets), "derivation doc states word budgets + rule cap (§8 check 7)")
for fam, mm in FAM.items():
    if not all(os.path.exists(x) for x in (mm['large'], mm['small'], mm['guide'], mm['matrix'])): continue
    L, S, G, M = rd(mm['large']), rd(mm['small']), rd(mm['guide']), rd(mm['matrix'])
    n_chk, verdicts = reg_facts(fam)
    HAS_REG = bool(reg_text(fam).strip())  # certification register present ⇒ workspace-certified family; run matrices carry none (doc §7.3)
    N_IDS = re.findall(r'\*\*(N\d+)', rd(tpath('prompt_template.md'))) if os.path.exists(tpath('prompt_template.md')) else []
    check(all(f"**{n}" in L for n in N_IDS), f"{fam}: template N-floors inherited {N_IDS}")
    m3 = re.search(r'D-floors \((\d+)\)', reg_text(fam))
    nd = int(m3.group(1)) if m3 else None
    if HAS_REG:
        if nd == 0:
            # family-zero form (TL48): zero domain floors by design — floor integrity = the two
            # declarations (§0 intake-registration + §8 recall extension) and an empty §0 D-set.
            _sec0 = L[:L.find('## §1')]
            check('No domain floors bind this edition' in L and 'No domain floors ship with this edition' in L
                  and not re.search(r'\*\*D\d', _sec0),
                  f"{fam}: zero-D floor declarations (§0 + §8 recall) and empty §0 D-set (§R R3 records 0)")
        else:
            check(bool(nd) and all(f"**D{i}" in L for i in range(1, nd+1)), f"{fam}: domain floors D1–D{nd} (count from §R R3)")
    else:
        d_ids = sorted({int(x) for x in re.findall(r'\*\*D(\d+)', L)})
        check(len(d_ids) >= 1 and d_ids == list(range(1, len(d_ids)+1)), f"{fam}: domain floors continuous D1–D{len(d_ids)} (run mode, no register)", str(d_ids))
    secs = re.findall(r'^## .*', L, re.M)
    last_sec = secs[-1] if secs else '(no ## sections — degenerate full edition)'
    check(bool(secs) and 'RECALL' in last_sec, f"{fam}: recall is the final section", last_sec[:60])
    check('SLOT' not in L and 'SLOT' not in S, f"{fam}: zero slot residue")
    rules = [int(x) for x in re.findall(r'^(\d+)\.', S, re.M)]
    check(rules == list(range(1, len(rules)+1)) and len(rules) <= RMAX, f"{fam}: compact rules continuous ({len(rules)} ≤ {RMAX})")
    i6 = L.find('## §6'); i7 = L.find('## §7', i6) if i6 >= 0 else -1
    s6_head = L[i6:L.find('\n', i6)] if i6 >= 0 else ''
    if i6 >= 0 and i7 > i6 and 'BATTERY' in s6_head.upper():
        # domain-family shape: the battery owns §6; checks numbered (1)..(n) inside it
        s6 = L[i6:i7]
        nums = sorted(set(int(x) for x in re.findall(r'\((\d+)\)', s6)))
        if HAS_REG:
            if n_chk:
                check(nums == list(range(1, n_chk+1)), f"{fam}: battery checks 1..{n_chk} continuous (count from §R R6)", str(nums[-3:]))
            else:
                check(False, f"{fam}: §R R6 battery count parseable")
        else:
            check(bool(nums) and nums == list(range(1, len(nums)+1)), f"{fam}: battery checks 1..{len(nums)} continuous (run mode, no register)", str(nums[-3:]))
    else:
        # template shape (family zero, TL48): §6 is RESOLVE & HAND OFF; the battery lives in the §5
        # acceptance-slot fill as group-identified checks (A1..E3). A missing §6 remains a defect.
        check(i6 >= 0 and i7 > i6, f"{fam}: §6 section present before §7")
        bi = L.find('acceptance battery ('); be = L.find('**Verdict composition:**', bi) if bi >= 0 else -1
        ids = sorted(set(re.findall(r'\b([A-E]\d)\b', L[bi:be]))) if (bi >= 0 and be > bi) else []
        if HAS_REG and n_chk:
            check(len(ids) == n_chk, f"{fam}: battery check ids = {n_chk} (count from §R R6; template-shape §5 battery)", str(len(ids)))
        else:
            check(bool(ids), f"{fam}: battery check ids present (template-shape §5 battery, run mode)", str(len(ids)))
    if HAS_REG:
        check(bool(verdicts) and all(v in L for v in verdicts), f"{fam}: verdict vocabulary {verdicts} (from §R R8)")
    # Canonical word (TL29, doc §8 check 7): a whitespace-separated token containing at least one
    # letter or digit. Locale-independent by construction — wc -w flips verdicts between C and UTF-8
    # locales (standalone symbol tokens), and all-token python counting charges punctuation as prose.
    wc_words = lambda s: sum(1 for w in s.split() if any(c.isalnum() for c in w))
    wl, ws = wc_words(L), wc_words(S)
    cl, ch = CL, CH
    if fam == 'generic':
        # family-zero compact band (TL48): canonical 30 rules + 7 slot fills — legitimately slimmer
        # than the domain band (no domain rules). Suite constant until the derivation-doc restructure
        # (B2) states the family-zero band; the live count is recorded in matrix §R R11.
        cl, ch = 1400, 1900  # family-zero band (doc §8 check 7)
    check(FL <= wl <= FH, f"{fam}: full word budget {wl} in [{FL},{FH}]")
    check(cl <= ws <= ch, f"{fam}: compact word budget {ws} in [{cl},{ch}]")
    gh = re.findall(r'^## \d', G, re.M)
    check(len(gh) == 8, f"{fam}: guide has 8 canonical sections", str(len(gh)))
    head5 = '\n'.join(M.split('\n')[:6])
    check('**Date:**' in head5, f"{fam}: matrix header Date")
    check('**Author/auditor:**' in head5 or ('**Author pass:**' in head5 and '**Auditor pass:**' in head5), f"{fam}: matrix header author/auditor (either style)")
    check('Mechanical checks' in head5 or '## §F' in M, f"{fam}: matrix mechanical-checks record (inline or §F)")

# ---------- 6. check-8 guide agreement (§R-driven probes; curated per-fact probes live in §R anchors,
#               enforced verbatim by the regeneration-conformance runner — no duplication here) ----------
for fam, mm in FAM.items():
    if not all(os.path.exists(x) for x in (mm['guide'], mm['large'])): continue
    G, L = rd(mm['guide']), rd(mm['large'])
    n_chk, verdicts = reg_facts(fam)
    if n_chk:
        check(any(p in L for p in (f'{n_chk} checks', f'({n_chk})', f'{n_chk}-check')),
              f"{fam} check-8: battery count anchored in prompt")
    check(all(v in L for v in verdicts), f"{fam} check-8: verdicts anchored in prompt")
    check(all(k in L for k in ('Verified', 'Supported', 'Residual risks')), f"{fam} check-8: 5-part certification anchored in prompt")
    check(mm['matrix'] in G and os.path.exists(mm['matrix']), f"{fam} check-8: guide points at its matrix record")
    # numeric agreement: every "N rules" the guide states must equal the live compact-edition count
    # (drift class demonstrated: a template guide stated 26 rules while the deliverable carried 28)
    if os.path.exists(mm['small']):
        S = rd(mm['small'])
        nr = len(re.findall(r'(?m)^\d+\.', S))
        gnums = [int(x) for x in re.findall(r'(\d+) (?:numbered )?rules', G)]
        check(all(n == nr for n in gnums), f"{fam} check-8: guide rule counts == compact edition ({nr})", str(gnums))

# ---------- 7. templates & registry ----------
if os.path.exists(tpath('prompt_template.md')):
    check(rd(tpath('prompt_template.md')).count('<!-- SLOT SL-') == 13, "large template: 13 slot comments (SL-)", str(rd(tpath('prompt_template.md')).count('<!-- SLOT SL-')))
# TV-2.0 (TL48-B2): the template group publishes no compact instance — the canonical compact instance is
# family zero's published compact edition (doc §8 check 18); the clean-generation contract lives literally in
# doc §7.6 items 2 + 4; the section-keyed adjudication map lives in family zero's certification record (check 20).
check(not os.path.exists(tpath('prompt_template_small.md')), "TV-2.0: no template compact instance in the source set (retired; canonical instance = family zero's published compact)", tpath('prompt_template_small.md'))
fz = FAM.get('generic')
fz_small = fz['small'] if fz else None
sinv = re.search(r'\*\*Small-template inventory:\*\* ([^\n]+)', d)
sids = [int(x) for x in re.findall(r'\bS(\d+)[ \-]', sinv.group(1))] if sinv else []
if d:
    # check 18 (doc §8): the §2 S-inventory is the compact-instance spec; drift in either direction is a defect.
    check(bool(sinv) and sids == list(range(1, len(sids)+1)) and len(sids) >= 7, "doc §2 compact inventory: S-ids contiguous from S1", str(len(sids)))
    i4 = re.search(r'(?m)^4\. \*\*Slots:\*\* [^(]*\(([^)]*)\)', d)
    sspec = re.findall(r'S-[A-Z]+', i4.group(1)) if i4 else []
    check(sspec == ['S-D', 'S-STATE', 'S-EX', 'S-SPEC', 'S-EXEC', 'S-EXPLORE', 'S-FINISH'], "doc §7.6 item 4: slot placement order literal (7 slots)", str(sspec))
    i2 = re.search(r'(?m)^2\. \*\*Section skeleton \(fixed order\):\*\* ([^\n]+)', d)
    skel = re.findall(r'\*([^*]+)\*', i2.group(1))[:6] if i2 else []
    check(skel == ['Rules that always apply', 'Starting a non-trivial task', 'Doing the work',
                   'Exploring an open question', 'Finishing', 'When rules conflict'], "doc §7.6 item 2: section skeleton literal (fixed 6)", str(skel))
if fz_small and os.path.exists(fz_small):
    TS2 = rd(fz_small)
    sn = len(re.findall(r'(?m)^\d+\.', TS2))
    check(bool(sinv) and sn == len(sids), f"canonical compact instance: {sn} numbered rules == §2 inventory size ({len(sids)})", f"{sn} vs {len(sids)}")
    if fz.get('matrix') and os.path.exists(fz['matrix']):
        M0 = rd(fz['matrix']); fzR = M0[M0.find('## §R'):]
        smiss = [s for s in sspec if s not in fzR]
        check('## §R' in M0 and not smiss, "canonical compact instance: §R registers every canonical S-slot fill (7)", str(smiss))
elif WORKSPACE:
    check(False, "check-18 canonical compact instance present (family zero's published compact edition)")
# successor of the guide-vs-instance agreement: guide counts, where stated, resolve against the doc
if os.path.exists(tpath('prompt_template_human_guide.md')):
    TG = rd(tpath('prompt_template_human_guide.md'))
    tg_r = [int(x) for x in re.findall(r'(\d+) (?:numbered )?rules', TG)]
    tg_s = [int(x) for x in re.findall(r'(\d+) slots', TG)]
    check(all(n == len(sids) for n in tg_r), f"template guide rule counts == §2 inventory ({len(sids)})", str(tg_r))
    check(all(n == 7 for n in tg_s), "template guide slot counts == §7.6 slot list (7)", str(tg_s))
# check 20 (doc §8, TV-2.0): the section-keyed adjudication map lives in the certifying record — family zero's
# §B coverage map; probe --map certification may only adjudicate through recorded rows (doc §7.6 item 7).
if fz and fz.get('matrix') and os.path.exists(fz['matrix']) and os.path.exists(fz['large']):
    AM = rd(fz['matrix'])
    tsecs = [h.strip() for h in re.findall(r'(?m)^(##[^\n]*)$', rd(fz['large']))]
    mapped = {m.strip() for m in re.findall(r'(?m)^\|\s*((?:## |\(preamble\))[^|]+?)\s*\|', AM)}
    missing = [s for s in tsecs if s not in mapped]
    check(not missing, "check-20 §B coverage map: every full-edition section has a recorded disposition row", str(missing[:4]))
    rows = re.findall(r'(?m)^\|\s*(?:## |\(preamble\))[^|]+\|\s*([^|]*)\|', AM)
    check(bool(rows) and all(r.strip() for r in rows), "check-20 §B coverage map: rows present, every disposition non-empty", str(len(rows)))
elif WORKSPACE:
    check(False, "check-20 §B coverage map present (family zero's certification record, doc §7.6 item 7)")
if os.path.exists('README.md'):
    reg_src = rd('README.md')  # the derivations registry lives in README (the source set is domain-agnostic)
    reg = re.findall(r'^\| (\w+) \| ([^|]+) \| ([^|]+) \|', reg_src, re.M)
    for fam, files, rec in reg:
        if fam in FAMS:
            for fn in re.findall(r'[\w/]+\.md', files + rec):
                if os.path.exists(fn) or not GIT: continue
                check(in_hist(fn), f"registry {fam}: {fn} resolves (disk or git history)")

# ---------- 8. git hygiene ----------
if GIT:
    st = git('status', '--porcelain').strip()
    warn(st == "", "git tree clean (dirty = unvalidated per protocol)", st[:200])
    refs = set()
    for src in ([rd('README.md')] if os.path.exists('README.md') else []) + [d]:
        refs |= set(re.findall(r'`([A-Za-z0-9][\w.\-]*-v\d+\.\d+)`', src))
        refs |= set(re.findall(r'\b(validated-TV-[\d.]+)\b', src))
    for t0 in sorted(refs):
        check(t0 in TAGS, f"referenced tag exists: {t0}")
    buns = glob.glob('backups/*.bundle')
    if buns:
        head_t = int(git('log', '-1', '--format=%ct'))
        warn(all(os.path.getmtime(b) >= head_t for b in buns), "bundle(s) newer than HEAD (run: bash tools/wsctl.sh backup)", str(buns))

# ---------- 8c. recorded summary arithmetic (TL42: transcriptions must add up — N = PASS + WARN + FAIL) ----------
SUM_PAT = re.compile(r'(\d+) checks — (\d+) PASS(?:, (\d+) WARN)?(?:, (\d+) FAIL)?')
for f in LIVE_PRESENT + ([WSL_DEC] if os.path.exists(WSL_DEC) else []):
    t = rd(f)
    for m in SUM_PAT.finditer(t):
        n, p0 = int(m.group(1)), int(m.group(2))
        w = int(m.group(3)) if m.group(3) else 0
        fl = int(m.group(4)) if m.group(4) else 0
        # historical lines may replace the WARN/FAIL components with an explicit adjudication
        # count ("… PASS, 1 adjudicated false positive") — parse it into the sum instead of
        # skipping the line: an exempted statement is an unverified statement (a mutation hid here once).
        adj_m = re.match(r', (\d+) adjudicated', t[m.end():m.end() + 40]) if m.group(3) is None else None
        adj = int(adj_m.group(1)) if adj_m else 0
        if m.group(3) is None and re.match(r', \d', t[m.end():m.end() + 3]) and not adj:
            continue  # other non-canonical prose after PASS — not a summary statement
        check(n == p0 + w + fl + adj, f"{f}: recorded summary arithmetic adds up", f"{m.group(0)[:60]} vs {p0}+{w}+{fl}+{adj}")

# ---------- 8b. decision logs (domain-side input records) ----------
for fam in FAM:
    df = FAM[fam]['decisions']
    t = rd(df) if os.path.exists(df) else ''
    M = rd(FAM[fam]['matrix']) if os.path.exists(FAM[fam]['matrix']) else ''
    missing = [tok for tok in ('USER-SET', 'DERIVED [O]', 'STAGE-0', 'Drift rule', '§R', 'Approval state', 'template-inherited', 'domain-inferred', 'justification') if tok not in t]
    check(not missing, f"{fam}: decisions-file schema (provenance vocabulary, drift rule, §R link, confirmations)", str(missing))
    # two-way traceability (doc §8 check 9)
    ids = set(re.findall(r'\b(?:DL|DO|DG)\d+\b', t))  # DG = derived-generic entries (family zero owns no DL/DO by construction, TL48)
    check(len(ids) >= 5, f"{fam}: decisions file carries entry ids", str(len(ids)))
    dangling = sorted(set(re.findall(r'\b(?:DL|DO|DG)\d+\b', M)) - ids)
    check(not dangling, f"{fam}: matrix DL/DO/DG citations resolve in decisions file", str(dangling))
    reg_i = M.find('## §R'); REG = M[reg_i:] if reg_i >= 0 else ''
    rows = set(re.findall(r'\*\*R(\d+) ', REG))
    if REG:  # workspace-certified family; run matrices carry no register (doc §7.3) — citations are inert until certification
        rmiss = sorted(set(re.findall(r'\bR(\d+)\b', t)) - rows)
        check(not rmiss, f"{fam}: decisions-file §R citations resolve to register rows", str(rmiss))
    entries = [l for l in t.split('\n') if re.match(r'^\| (?:DL|DO|DG)\d+ \|', l)]
    nocarrier = [l.split('|')[1].strip() for l in entries if ('§R R' not in l and 'prompt' not in l and 'matrix' not in l)]
    check(not nocarrier, f"{fam}: every decisions entry names a carrier", str(nocarrier))
    if REG:
        r1 = [l for l in REG.split('\n') if l.startswith('**R1 ')]
        check(bool(r1) and os.path.basename(df) in r1[0], f"{fam}: §R R1 provenance cites the decisions file")
check('decisions file' in d and 'prompt_<family>_decisions.md' in d and 'Conversation memory is never an input' in d,
      "derivation doc specifies the decisions-file input funnel (§5/§7/§8.9/§11)")

# ---------- 8c. approval-packet completeness (doc §5 step 11, §8 check 10) ----------
STAT = ('OWNER-STATED', 'TEMPLATE-APPROVED', 'ACCEPTED-AS-PROMOTED', 'PENDING', 'CHANGED', 'APPROVED')
for fam in FAM:
    df = FAM[fam]['decisions']
    t = rd(df) if os.path.exists(df) else ''
    ai = t.find('## Approval packet')
    check(ai >= 0, f"{fam}: decisions file carries an approval-packet section")
    if ai >= 0:
        ci = t.find('## Approval state', ai)
        ap = t[ai:ci] if ci > ai else t[ai:]
        M = rd(FAM[fam]['matrix']) if os.path.exists(FAM[fam]['matrix']) else ''
        reg_i = M.find('## §R'); REG = M[reg_i:] if reg_i >= 0 else ''
        rows = set(re.findall(r'\*\*R(\d+) ', REG))
        miss = sorted(rows - set(re.findall(r'\bR(\d+)\b', ap)), key=int)
        check(not miss, f"{fam}: approval packet enumerates every §R row", str(miss))
        prows = [l for l in ap.split('\n') if re.match(r'^\| AP\d+ \|', l)]
        nostat = [l.split('|')[1].strip() for l in prows if not any(x in l for x in STAT)]
        check(len(prows) >= len(rows) and not nostat,
              f"{fam}: every approval-packet row carries a status ({len(prows)} rows)", str(nostat))
check('Approval packet' in d and 'OWNER-STATED' in d and 'ACCEPTED-AS-PROMOTED' in d and 'step 11' in d,
      "derivation doc specifies the approval packet (§5 step 11, §7, §8.10, §11)")

# ---------- 8d. template decisions file (process-level record; sibling of the family files) ----------
tdf = tpath('prompt_template_decisions.md')
W = rd(WSL_DEC) if os.path.exists(WSL_DEC) else ''  # workspace-side sister record (TL42 split): one TL/TD series spans both files
if W:
    wmiss = [tok for tok in ('add value by shipping', 'universally applicable', 'Approval state', 'Decision log') if tok not in W]
    check(not wmiss, "workspace decisions record carries the split test + the record sections", str(wmiss))
if os.path.exists(tdf):
    T = rd(tdf)
    tmiss = [tok for tok in ('USER-SET', 'DERIVED [O]', 'STAGE-0', 'Drift rule', 'Approval state', 'justification') if tok not in T]
    check(not tmiss, "template decisions file schema (process-level record)", str(tmiss))
    _TU = T + '\n' + W  # the union record (ids permanent and unique across both files)
    tl_ids = sorted({int(m) for m in re.findall(r'^\| TL(\d+) \|', _TU, re.M)})
    td_ids = sorted({int(m) for m in re.findall(r'^\| TD(\d+) \|', _TU, re.M)})
    check(len(tl_ids) + len(td_ids) >= 5, "template decisions record (union) carries entry ids")
    check(tl_ids == list(range(1, len(tl_ids) + 1)) and td_ids == list(range(1, len(td_ids) + 1)),
          "template decisions ids contiguous across the union (TL1..n / TD1..n)", f"TL{tl_ids} TD{td_ids}")
    tentries = [l for l in _TU.split('\n') if re.match(r'^\| (?:TL|TD)\d+ \|', l)]
    tnocarrier = [l.split('|')[1].strip() for l in tentries if ('doc' not in l and 'README' not in l and '§' not in l and 'record' not in l and 'wsctl' not in l and 'workspace' not in l)]
    check(not tnocarrier, "every template decisions entry names a carrier", str(tnocarrier))
    # decision log — the durable-history layer inside the shipped set (TL9, amended 2026-11-01);
    # agent-optimized per TL12: row format is free — minimum shape + date coverage are enforced
    _lg = T.partition('## Decision log')[2]
    check(bool(_lg), "template decisions file carries the decision-log section (TL9)")
    logrows = [l for l in _lg.split('\n')
               if l.strip().startswith('|') and not set(l.strip()) <= set('|-: ')]
    logrows = [l for l in logrows if not re.match(r'^\|\s*Date\s*\|', l)]
    check(len(logrows) >= 1, "decision log carries rows", str(len(logrows)))
    badrow = [l[:40] for l in logrows if len([c for c in l.split('|') if c.strip()]) < 2]
    check(not badrow, "every decision-log row has >=2 cells (agent-optimized minimum shape)", str(badrow))
    _lgl = _lg.lower()
    check('agent-optimized' in _lgl and 'chronology' in _lgl,
          "log preamble states the agent-optimized policy (TL12)")
    tdates = {m for l in tentries for m in re.findall(r'20\d\d-\d\d-\d\d', l)}
    ldates = set(re.findall(r'20\d\d-\d\d-\d\d', _lg))
    if W:
        ldates |= set(re.findall(r'20\d\d-\d\d-\d\d', W.partition('## Decision log')[2]))
    check(not (tdates - ldates), "every dated table event appears in a decision-log section (union)", str(sorted(tdates - ldates)))
    _ap = T.partition('## Approval state')[2].partition('## Decision log')[0]
    unmentioned = [f"TD{i}" for i in td_ids if f"TD{i}" not in _ap]
    check(not unmentioned, "approval state mentions every current TD id", str(unmentioned))
    if tl_ids:
        check(f"TL{max(tl_ids)}" in _ap, "approval state cites the current TL range end")
# the source set must specify this record — regenerable from the kit alone (doc §7)
check('Process-level decisions record' in d, "derivation doc specifies the process-level decisions record (§7)")
check('Decisions-file template (paste-ready)' in d and '## Owner directives (USER-SET)' in d
      and '## Decision log (optional' in d,
      "derivation doc ships the paste-ready decisions-file template (§7)")
check('agent-optimized rather than human-readable' in d,
      "derivation doc states the agent-optimized log policy (§7)")
# README↔decisions range agreement (staleness catcher; README is workspace-optional)
if os.path.exists('README.md'):
    Rm = rd('README.md')
    _dec_sets = [(tdf, ('TL', 'TD'))] + [(mm['decisions'], ('DL', 'DO', 'AP')) for mm in FAM.values()]
    for df, pfxs in _dec_sets:
        if not os.path.exists(df): continue
        Dt = rd(df)
        if df == tdf and os.path.exists(WSL_DEC):
            Dt = Dt + '\n' + rd(WSL_DEC)  # one TL/TD series spans both records (TL42 split)
        for pfx in pfxs:
            ids = [int(x) for x in re.findall(rf'^\| {pfx}(\d+) \|', Dt, re.M)]
            if not ids: continue
            mx = max(ids)
            for line in Rm.split('\n'):
                if df not in line: continue
                for m in re.finditer(rf'\b{pfx}1–{pfx}(\d+)\b', line):
                    check(int(m.group(1)) == mx, f"README range {pfx}1–{pfx}{m.group(1)} matches {df} (max {pfx}{mx})")

# ---------- 8e. project-adaptation inventory (doc §7.7, §8 check 21) ----------
for fam in FAM:
    df = FAM[fam]['decisions']
    t = rd(df) if os.path.exists(df) else ''
    pi = t.find('## Project-adaptation inventory')
    check(pi >= 0, f"{fam}: decisions file carries a project-adaptation inventory (doc §7.7)")
    if pi >= 0:
        nx = t.find('\n## ', pi + 1)
        inv = t[pi:nx] if nx > pi else t[pi:]
        anchors = re.findall(r'anchor: "([^"]+)"', inv)
        check(len(anchors) >= 3, f"{fam}: adaptation inventory enumerates the substitutable methodology blocks", str(len(anchors)))
        fl = FAM[fam]['large']
        if os.path.exists(fl):  # anchor resolution needs the full edition; absent in a fresh run folder → named skip (check-19 policy)
            F = rd(fl)
            bad = [a for a in anchors if a not in F]
            check(not bad, f"{fam}: every adaptation-inventory anchor appears verbatim in the full edition", str(bad))
check('Project-adaptation inventory' in d and '21. Project-adaptation inventory' in d,
      "derivation doc specifies the project-adaptation inventory (§7.7/§8.21)")

# ---------- 8f. eviction policies (doc §7.7 living instances, §8 check 22) ----------
VOCAB22 = ('evictable', 'substitutable-only')
for fam in FAM:
    df = FAM[fam]['decisions']
    t22 = rd(df) if os.path.exists(df) else ''
    pi = t22.find('## Project-adaptation inventory')
    if pi < 0:
        continue  # absence already FAILed by check 21 (8e)
    nx = t22.find('\n## ', pi + 1)
    inv = t22[pi:nx] if nx > pi else t22[pi:]
    rows22 = [l for l in inv.split('\n') if re.match(r'^\| PA\d+ \|', l)]
    bad_vocab, bad_set = [], []
    for l in rows22:
        cells = [c.strip() for c in l.split('|')]
        pa = cells[1]
        pol = cells[5] if len(cells) > 6 else ''
        sset = cells[6] if len(cells) > 6 else ''
        if pol not in VOCAB22:
            bad_vocab.append(f'{pa}:{pol!r}')
        elif pol == 'evictable' and not sset:
            bad_set.append(pa)
    check(rows22 and not bad_vocab,
          f"{fam}: PA eviction policies from the fixed vocabulary (evictable · substitutable-only)",
          str(bad_vocab or f'{len(rows22)} rows'))
    check(not bad_set, f"{fam}: every evictable PA row names its sanctioned compact eviction set", str(bad_set))
check('22. Eviction policies' in d and 'Appendix H' in d,
      "derivation doc specifies the eviction policies + the living-instance adapter (§7.7/§8.22)")

# ---------- 8g. inventory decision provenance (doc §2 founding baseline + §7.8 protocol, §8 check 23) ----------
_sinv = re.search(r'\*\*Small-template inventory:\*\* ([^\n]+)', d)
_base = re.search(r'Founding inventory: S1[–-]S(\d+)', d)
_tdt = rd(tpath('prompt_template_decisions.md')) if os.path.exists(tpath('prompt_template_decisions.md')) else ''
_known = set(re.findall(r'(?m)^\| (TL\d+|TD\d+) \|', _tdt)) | set(re.findall(r'(?m)^\| (TL\d+|TD\d+) \|', W))
if _sinv and _base:
    _baseline = int(_base.group(1))
    _entries = re.findall(r'\bS(\d+) ([\w\-]+) \(([^)]*)\)', _sinv.group(1))
    _ids = [int(i) for i, _, _ in _entries]
    _novia, _badvia = [], []
    for _sid, _slug, _par in _entries:
        _vm = re.search(r'via (TL\d+|TD\d+)', _par)
        if int(_sid) > _baseline:
            if not _vm:
                _novia.append(f'S{_sid}')
            elif _known and _vm.group(1) not in _known:
                _badvia.append(f'S{_sid}:{_vm.group(1)}')
    check(not _novia, f"every S-entry above the founding baseline (S1–S{_baseline}) cites its authorizing decision (via …)", str(_novia))
    check(not _badvia, "every inventory provenance citation resolves to a TL/TD row (resolution needs the process record; named skip without it)", str(_badvia))
    check(_ids == sorted(set(_ids)), "S-inventory ids unique and ascending", str(len(_ids)))
    _new_c, _rm_c = set(), set()
    for _fld in re.findall(r'INV: ([^|\n]+)', d):
        for _sid, _op in re.findall(r'S(\d+)\s*=\s*(NEW|ALTER|REMOVE)\((?:TL\d+|TD\d+)\)', _fld):
            (_new_c if _op == 'NEW' else _rm_c if _op == 'REMOVE' else set()).add(int(_sid))
    check(not (_new_c - set(_ids)), "every ledger INV NEW entry exists in the live inventory", str(sorted(_new_c - set(_ids))))
    check(not (_rm_c & set(_ids)), "ledger INV REMOVE entries are gone from the live inventory", str(sorted(_rm_c & set(_ids))))
else:
    check(False, "derivation doc carries the S-inventory line + the founding-baseline record (§2)")
check('23. Inventory decision provenance' in d and '§7.8' in d,
      "derivation doc specifies the decision→inventory-delta protocol (§7.8/§8.23)")

# ---------- 9. template-source domain-agnostic purity (kit = the two template source files, nothing else) ----------
# Body: no family/workspace artifact may be referenced. Appendices (inert tool cargo, split at the
# marker): family and generation tokens remain forbidden; workspace-mechanics paths are allowed.
GENS = [f'gen-{i}' for i in (1, 2)]  # constructed, never literal: this source ships inside the source-set appendices
NOTE = 'Note ' + '17'
# discovered history-layout tags are body-forbidden, except the template-version tags the §10 ledger itself records
_GENTOK = ['prompt_generic.md', 'prompt_generic_small.md', 'prompt_generic_decisions.md', 'prompt_generic_human_guide.md', 'generic_coverage_matrix.md', 'generic/']
_FAMTOK_BODY = [x for f in FAMS for x in (_GENTOK if f == 'generic' else [f])]  # family zero: bare word is template prose; file-form references bind (TL48)
_FAMTOK_APPX = [f for f in FAMS if f != 'generic']  # tools encode 'generic' as a layout token beside 'template'/'domains' — not a domain reference
FORBID_BODY = _FAMTOK_BODY + GENS + [t for t in HIST_TAGS if not t.startswith('validated-')] + ['archive/', 'README', 'backups/', 'uploads/', NOTE]
FORBID_APPX = _FAMTOK_APPX + GENS + [NOTE]
for tf in TSRC:
    if not os.path.exists(tf): continue  # absence already recorded as FAIL by the inventory
    t = rd(tf)
    body, _, apx = t.partition(APX_MARK)
    hits = [tok for tok in FORBID_BODY if tok in body]
    check(not hits, f"template-source purity: {tf} body references no family/workspace artifact", str(hits))
    ahits = [tok for tok in FORBID_APPX if tok in apx]
    check(not ahits, f"template-source purity: {tf} appendices carry no family/domain token", str(ahits))

# ---------- 10. tool appendices: canonical sources + byte-sync (doc §8 Runners) ----------
F3 = '`' * 3
TOOLPAT = r'<!-- TOOL-START ([\w.]+) -->\n' + F3 + r'[a-z]*\n(.*?)' + F3 + r'\n<!-- TOOL-END \1 -->'
APX_TOOLS = re.findall(TOOLPAT, d, re.S)
names = sorted(n for n, _ in APX_TOOLS)
check(names == ['adapt.py', 'checks_lib.py', 'probe.py', 'regen_test.py', 'verify.py'],
      "derivation doc appendices carry the five derivation tools", str(names))
G = rd(tpath('agent_ops_guide.md')) if os.path.exists(tpath('agent_ops_guide.md')) else ''
G_TOOLS = re.findall(TOOLPAT, G, re.S) if G else []
gnames = sorted(n for n, _ in G_TOOLS)
if G:
    check(gnames == ['mutation_test.py', 'prose_scan.py', 'repo.sh'],
          "ops guide appendices carry the three maintenance tools", str(gnames))
else:
    warn(False, "agent ops guide absent — maintenance tools not document-shippable in this environment")
check('extraction recipe' in d.lower() and (not G or 'extraction recipe' in G.lower()),
      "carrier documents carry their extraction recipes")
check(all(tok in d for tok in ('Agent interface contract', 'vendor', 'exit 0', 'No network access')),
      "appendices carry the vendor-neutral agent-interface contract")
for n0, src in APX_TOOLS + G_TOOLS:
    p = os.path.join('tools', n0)
    if os.path.exists(p):
        check(rd(p) == src, f"TOOL-SYNC: {p} byte-identical to its appendix")
    else:
        warn(False, f"{p} missing — run: bash tools/repo.sh extract")

# ---------- 11. self-containment: no shipped document references anything outside the shipped set (doc §8 check 11) ----------
EXT_PATS = [('version-control reference', re.compile(r'\bgit\b', re.I)),
            ('external-archive pointer', re.compile(r'origin workspace|version history|pre-purge|recovery documentation|archived in the', re.I)),
            ('tag literal', re.compile(r'\bvalidated-[A-Za-z]+-[\d.]+\b|\b[A-Za-z]+-v\d+\.\d+\b'))]
APX_DOCS = (tpath('prompt_template_derivation.md'), tpath('agent_ops_guide.md'))  # body-only scanning: appendices are inert tool cargo (layout-aware paths: both carriers are template-group files)
SHIPDOCS = [x for x in BASE if x not in APX_DOCS] + [x for mm in FAM.values() for x in (mm['large'], mm['small'], mm['guide'], mm['decisions'], mm['matrix'])] + [x for x in FOLDER_READMES if x.startswith('template/README') or x.startswith('domains/') or x.startswith('generic/')]  # the doc is scanned body-only below (appendices are exempt tool cargo); folder guides are self-contained ship-optional front doors (TL41; TL48 family-zero folder included)
for sf in SHIPDOCS:
    if not os.path.exists(sf): continue  # absence already recorded as FAIL by the inventory
    hits = sorted(lbl for lbl, pat in EXT_PATS if pat.search(rd(sf)))
    check(not hits, f"{sf}: self-contained (no reference outside the shipped set)", str(hits))
for _ad in APX_DOCS:
    if not os.path.exists(_ad): continue
    _dbody = rd(_ad).partition(APX_MARK)[0]
    _hits = sorted(lbl for lbl, pat in EXT_PATS if pat.search(_dbody))
    check(not _hits, f"{_ad} body (appendices excepted): self-contained (no reference outside the shipped set)", str(_hits))

# ---------- 12. family isolation: families may ship separately — no cross-family references (doc §8 check 12) ----------
for fam, mm in FAM.items():
    others = sorted(g for g in FAM if g != fam)
    if not others: continue
    opat = re.compile('|'.join(FAMREF(g) for g in others))  # family-zero's common-English name binds file-form references only (FAMREF, TL48)
    for xf in (mm['large'], mm['small'], mm['guide'], mm['decisions'], mm['matrix']):
        if not os.path.exists(xf): continue
        m0 = opat.search(rd(xf))
        check(m0 is None, f"{fam} isolation: {xf} references no other family", m0.group(0) if m0 else "")

# ---------- 13. tool portability: static audit — bash 3.2+/POSIX utils, python3 stdlib, explicit UTF-8, VCS never assumed (doc §8 check 13) ----------
SH_BAD = ('sed -i', 'date -d', 'readlink -f', 'stat -c', 'grep -P', 'declare -A', 'mapfile', ',,', 'sha256sum', '/tmp/', 'mktemp -t', 'gsed', 'greadlink')
for sp in sorted(glob.glob('tools/*.sh')):
    s = rd(sp)
    bad = [t for t in SH_BAD if t in s]
    check(s.startswith('#!/usr/bin/env bash'), f"{sp}: portable shebang (env bash)")
    check(not bad, f"{sp}: no GNU-only / bash-4-only / fixed-path constructs (Linux/macOS/WSL/BSD safe)", str(bad))
for pp in sorted(glob.glob('tools/*.py')):
    s = rd(pp)
    bad = [m.group(0)[:60] for m in re.finditer(r'open\([^()]*\)', s)
           if 'encoding' not in m.group(0) and "'rb'" not in m.group(0) and "'wb'" not in m.group(0) and '"rb"' not in m.group(0)]
    _sht = 'shell' + '=True'  # token built at runtime: a forbid-list must not contain its own literal
    if _sht in s: bad.append('subprocess ' + _sht)
    check(not bad, f"{pp}: text I/O explicit-UTF-8, no shell-injection surface (Windows/locale safe)", str(bad))
if os.path.exists('tools/checks_lib.py'):
    check('except OSError' in rd('tools/checks_lib.py'), "checks_lib.py: version-control detection cannot crash where the binary is absent")
    check('realpath' in rd('tools/checks_lib.py'), "checks_lib.py: version-control detection binds to the current root (an ancestor repository is environment leakage, not this file set's history)")
# ---------- 13b. tooling split (TL42): the embedded orchestrator is universal; version-control operations are workspace-native ----------
if os.path.exists('tools/repo.sh'):
    check(not re.search(r'\bgit\b', rd('tools/repo.sh')), "tools/repo.sh is universal: zero version-control code (recorded-state operations live in the workspace-native wrapper)")
if WORKSPACE:  # TD8: absence is a WARN wherever a workspace is recognized — with or without a version-control layer; run folders never carry it (no noise)
    warn(os.path.exists('tools/wsctl.sh'), "workspace-native version-control wrapper present (tools/wsctl.sh — recreate from the ops-guide integration guidance if lost)")

# ---------- 14. per-file self-containment of prompt deliverables (TL15; doc §8 check 14) ----------
_shipnames = sorted({os.path.basename(x) for x in set(BASE + SHIPDOCS + ['README.md'])})
CONVO = ('conversation', 'session memory', 'as discussed', 'previous session', 'earlier draft', 'chat history', 'prior round')
for fam, mm in FAM.items():
    for pf in (mm['large'], mm['small']):
        if not os.path.exists(pf): continue
        _t = rd(pf)
        others = [n for n in _shipnames if n != os.path.basename(pf) and n in _t]
        check(not others, f"{pf}: per-file self-contained — names no other shipped file (TL15)", str(others))
        hits = [w for w in CONVO if re.search(r'\b' + re.escape(w) + r'\b', _t.lower())]  # word-boundary: 'conversational rounds' (template §2.3 dialogue-shape advice) is not a history reference
        check(not hits, f"{pf}: no conversation/history references (TL15)", str(hits))

# ---------- 15. human-guide dashboards (TL18 capture mechanism; doc §7.4 + §10) ----------
def dash_checks(gpath, scope, decisions_path, label):
    if not os.path.exists(gpath): return
    g = rd(gpath)
    check('ocument dashboard' in g, f"{label}: guide carries the document-state dashboard (TL18)")
    miss = [os.path.basename(x) for x in scope if os.path.exists(x) and os.path.basename(x) not in g]
    check(not miss, f"{label}: dashboard covers every in-scope file", str(miss))
    asof = re.findall(r'[Aa]s-of[:\s]+(\d{4}-\d{2}-\d{2})', g)
    dd = re.findall(r'\d{4}-\d{2}-\d{2}', rd(decisions_path)) if os.path.exists(decisions_path) else []
    check(bool(asof) and (not dd or max(asof) >= max(dd)),
          f"{label}: dashboard as-of current (>= latest decisions date)",
          f"{max(asof) if asof else None} vs {max(dd) if dd else None}")
for fam, mm in FAM.items():
    dash_checks(mm['guide'],
                [mm['large'], mm['small'], mm['guide'], mm['matrix'], mm['decisions'],
                 tpath('prompt_template.md'), tpath('prompt_template_derivation.md')],
                mm['decisions'], fam)
dash_checks(tpath('prompt_template_human_guide.md'),
            TSRC + [tpath('agent_ops_guide.md'), tpath('prompt_template_human_guide.md'), tpath('prompt_template_decisions.md')],
            tpath('prompt_template_decisions.md'), 'template')
check('Document-state dashboard' in d, "derivation doc carries its own document-state dashboard (TL18)")

# ---------- 16. reference policy (owner-set 2026-11-01; doc §8 checks 12/14/16) ----------
for tf0 in (tpath('prompt_template_human_guide.md'), tpath('prompt_template_decisions.md'), 'template/README.md'):
    if not os.path.exists(tf0): continue
    _t = rd(tf0)
    hits = [f for f in FAMS if re.search(FAMREF(f), _t)]  # FAMREF: the bare word 'generic' is ordinary prose in template records; only file-form references bind (TL48)
    check(not hits, f"{tf0}: template group names no family (reference policy)", str(hits))
if os.path.exists(tpath('prompt_template_human_guide.md')):
    check('README' not in rd(tpath('prompt_template_human_guide.md')),
          "template human guide references template docs only (no workspace map)")
for fam, mm in FAM.items():  # ship-unit folder guides: own family + template docs only (TL41; TL48 family-zero folder included)
    dr = f'{fam_dir(fam)}README.md'
    if not os.path.exists(dr): continue
    _t = rd(dr)
    hits = [f for f in FAMS if f != fam and re.search(FAMREF(f), _t)]
    check(not hits, f"{dr}: ship-unit folder guide names no other family (reference policy)", str(hits))
for fam, mm in FAM.items():
    if not os.path.exists(mm['guide']): continue
    check('README' not in rd(mm['guide']),
          f"{fam}: human guide references no workspace-map file (family + template docs only)")
check('Deriving the human documents' in d,
      "derivation doc specifies how both kinds of human document are derived (§7)")

# ---------- 8f. recorded-counter law + mutation-battery floor + WARN aging (TL49(4): silent drift made impossible) ----------
if WORKSPACE:
    # (a) mutation-battery floor: the battery's size is itself a recorded counter — bound statically
    # from the mutation registry (fail-closed AST parse of the battery tool's MUTS list), never by
    # running the battery here (expensive; the runner stays the ceremony step).
    _mb = re.search(r'Mutation-battery floor: ≥ (\d+) mutations', d)
    _bfloor = None
    if _mb:
        _bfloor = int(_mb.group(1))
        try:
            import ast
            _tree = ast.parse(rd('tools/mutation_test.py'))
            _nmut = next((len(n.value.elts) for n in _tree.body
                          if isinstance(n, ast.Assign) and isinstance(n.value, ast.List)
                          and any(getattr(t, 'id', None) == 'MUTS' for t in n.targets)), None)
        except (OSError, SyntaxError):
            _nmut = None
        check(_nmut is not None and _nmut >= _bfloor,
              f"mutation battery ≥ recorded floor ({_bfloor}) — registry counted statically, fail-closed", str(_nmut))
    else:
        check(False, "doc §8 records the mutation-battery floor")

    # (b) recorded-counter law: the three recorded counters (both suite-size floors + the battery
    # floor) rise only, versus the validated-state counter record (vv/) — or fall ONLY with an inline
    # authorization citation on the same §8 record line whose id resolves in the process decision
    # records. Layer 1 (record compare) runs in every mode with the record present — content-mode
    # copies and mutation sandboxes included. Layer 2 (tagged-bytes recompute, version control only)
    # catches a coordinated rewrite of both records; it follows the ledger-pin precedent: it exists
    # only when a validated tag exists, so the floors bound legal configurations.
    CNT = 'vv/validated_counters.md'
    _CNT_KEYS = ('suite-floor-vcs', 'suite-floor-copy', 'mutation-battery')
    def _counters(text):
        return {k: int(v) for k, v in re.findall(r'^\| (suite-floor-vcs|suite-floor-copy|mutation-battery) \| (\d+) \|', text, re.M)}
    _mf2 = re.search(r'Suite-size floor: ≥ (\d+) \(with version control\) / ≥ (\d+) \(copy mode\)', d)
    _live = {}
    if _mf2:
        _live = {'suite-floor-vcs': int(_mf2.group(1)), 'suite-floor-copy': int(_mf2.group(2))}
    if _bfloor is not None:
        _live['mutation-battery'] = _bfloor
    if os.path.exists(CNT):
        _rec = _counters(rd(CNT))
        check(all(k in _rec for k in _CNT_KEYS),
              "validated-state counter record carries all three recorded counters (fail-closed parse)", str(sorted(_rec)))
        _s8 = d[d.find('## 8.'):]
        _s8 = _s8[:_s8.find('## 8a.')] if '## 8a.' in _s8 else _s8
        for _k in _CNT_KEYS:
            if _k not in _rec or _k not in _live:
                continue
            if _live[_k] >= _rec[_k]:
                check(True, f"counter law: {_k} did not regress vs the validated state ({_rec[_k]} → {_live[_k]})")
            else:
                _auth = re.search(rf'lowered from {_rec[_k]} via (TL\d+|TD\d+)', _s8)
                check(bool(_auth) and _auth.group(1) in _known,
                      f"counter law: {_k} lowered {_rec[_k]} → {_live[_k]} — requires an inline authorization citation "
                      f"('lowered from {_rec[_k]} via <TL/TD id>') on the §8 record line, resolving in the process decision records",
                      _auth.group(1) if _auth else 'no citation')
        if GIT and LEDGER:
            _ver2 = max(LEDGER, key=lambda r: tuple(int(x) for x in r[0].split('-')[1].split('.')))[0]
            if f'validated-{_ver2}' in TAGS:
                _r0 = subprocess.run(['git', 'show', f'validated-{_ver2}:{CNT}'], capture_output=True)
                if _r0.returncode == 0:
                    check(_counters(_r0.stdout.decode('utf-8')) == _rec,
                          f"counter record == recomputed tagged bytes ({_ver2}) — coordinated record rewrites fail", CNT)
    else:
        check(False, f"workspace carries the validated-state counter record ({CNT}) — written by the wrapper's counters operation at every ceremony")

    # (c) WARN aging law: advisory WARNs are booked into the WARN ledger by the round-close sweep
    # (repository tool); an entry that stays uncleared and unadjudicated for ≥ 3 rounds fails the
    # suite. Transience is handled by aging: a WARN that disappears is cleared at the next sweep.
    WL = 'vv/warn_ledger.md'
    if os.path.exists(WL):
        _rows = re.findall(r'(?m)^\| ([0-9a-f]{8}) \| ([^|]*) \| TL(\d+) \| TL(\d+) \|([^|]*)\|([^|]*)\|', rd(WL))
        _rm = re.findall(r'\bTL(\d+)\b', rd('README.md')) if os.path.exists('README.md') else []
        _cur = max((int(x) for x in _rm), default=None)
        if _cur is None:
            check(False, "WARN aging: current round marker (TL id) not resolvable from the workspace map")
        else:
            _aged = [f'TL{fr}:{lab.strip()[:40]}' for _id, lab, fr, _lr, clr, adj in _rows
                     if not clr.strip() and not adj.strip() and _cur - int(fr) >= 3]
            check(not _aged, "WARN aging law: no uncleared unadjudicated WARN aged ≥ 3 rounds (§8; adjudicate in the ledger row or sweep clears it)", str(_aged))
    else:
        check(False, f"workspace carries the WARN ledger ({WL}) — initialized/updated by the repository tool's warns sweep at round close")

# ---------- 8e. suite-size floor (TL42: silent check loss — a guard that skips instead of fails — is a defect class) ----------
# POSITION IS LOAD-BEARING: this must stay the LAST check section — len(R)+1 here IS the suite's full
# tally, which is what the recorded floors calibrate against. A section landing after this check shifts
# the prefix baseline and silently breaks the floor arithmetic (TL49-R1 found exactly that at ratchet
# measurement: the fresh clone fell one check under the floor because the new law section ran later).
if WORKSPACE:
    mf = re.search(r'Suite-size floor: ≥ (\d+) \(with version control\) / ≥ (\d+) \(copy mode\)', d)
    if mf:
        floor = int(mf.group(1) if GIT else mf.group(2))
        if not os.path.exists('tools/wsctl.sh'):
            warn(False, f"suite-size floor not applied: degraded workspace copy without the recorded-state wrapper — named degradation per TD8, not a silent skip ({len(R) + 1} checks ran; the floors record the standard kit)")
        else:
            check(len(R) + 1 >= floor, f"suite size ≥ recorded floor ({floor}) — no silent check loss", str(len(R) + 1))
    else:
        check(False, "doc §8 records the suite-size floor (with-version-control and copy-mode values)")

# ---------- report ----------
sys.exit(1 if report('verify.py', suffix=f" [{MODE}]") else 0)
