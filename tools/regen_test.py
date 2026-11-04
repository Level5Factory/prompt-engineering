#!/usr/bin/env python3
"""Regeneration-conformance test (derivation-doc §5 protocol, §7 register spec).

Question this answers: are the live deliverables REGENERABLE from the source set (large template +
this doc's process) + the family decisions file + the certification matrix's §R register?
Workspace-side stress test only (doc §5): runs neither produce nor consume registers — in a run
folder this tool prints SKIPPED and exits 0.
Mechanical guarantees enforced here:
  1. Matrix opens with §0 and carries §R with rows R1..R13.
  2. Every §R anchor string appears verbatim in the file it claims (anchor(L)/anchor(S), multi-anchor rows).
  3. Two-way agreement: D-floors, stage ladder, roles, battery groups+count, compact rule blocks,
     every "(default N)" knob in the large prompt ↔ §R, and R13 domain-table row inventories
     (transfer map / bias taxonomy / oracle claims): every registered row set matches a live table
     (anchor = header prefix) and every live domain table is registered.
  4. Slot coverage: every SL-* id of prompt_template.md and every canonical S-* id (doc §7.6 item 4)
     appears in §R (a slot fill not in the register = REGISTER-GAP).
  5. Clean-generation skeleton diff (owner doctrine TL34: regeneration on a decisions update is a
     production route — the same decision log must yield output equivalent to a clean generation).
     Checks 1–4 bind CONTENT both ways; this binds SHAPE/ORDER: the ordered skeleton of every live
     deliverable (compact section-block order + rule-number sequence + S-slot placement order per
     the construction spec; full-edition N-rule and D-floor order) must equal the skeleton
     reconstructed from the register + spec — the drift a fresh generator could introduce silently.
Gap classification: REGISTER-GAP (§R incomplete/stale) · LIVE-DEFECT (prompt violates register/doc).
Convergence = zero gaps. Exit 0 when converged.
"""
import re, sys, os, glob

FOLDERS = os.path.isdir('template') and os.path.isdir('domains')  # TL41 ship-unit layout; run folders stay flat
def tpath(n): return f'template/{n}' if FOLDERS else n
def fdir(f): return f'domains/{f}/' if FOLDERS else ''
def mdglob(pat):
    hits = sorted(glob.glob(pat))
    if FOLDERS:
        hits += sorted(glob.glob(f'template/{pat}')) + sorted(glob.glob(f'domains/*/{pat}'))
    return hits

def rd(p): return open(p, encoding='utf-8').read()
gaps = []
def gap(kind, fam, msg): gaps.append(f"{kind} [{fam}]: {msg}")

# Mode gate (doc §5 stress-test protocol, §8 check 19): regeneration is a workspace-side stress
# test — a run folder (no workspace-side process record) gets an honest SKIPPED, never a CONVERGED.
if not os.path.exists(tpath('prompt_template_decisions.md')):
    print('regen_test: SKIPPED (run folder — regeneration is a workspace-side stress test)')
    sys.exit(0)

# Family discovery (domain-agnostic engine; no family names in this source):
# every <family>_coverage_matrix.md defines a family; its prompt pair must exist.
FAM = {}
_mglobs = sorted(glob.glob('vv/*_coverage_matrix.md')) + (sorted(glob.glob('domains/*/*_coverage_matrix.md')) if FOLDERS else [])
for mp in _mglobs:
    fam = os.path.basename(mp)[:-len('_coverage_matrix.md')]
    Lp, Sp = f'{fdir(fam)}prompt_{fam}.md', f'{fdir(fam)}prompt_{fam}_small.md'
    if os.path.exists(Lp) and os.path.exists(Sp):
        FAM[fam] = dict(L=Lp, S=Sp, M=mp)
    else:
        gap('REGISTER-GAP', fam, f'matrix {mp} present but prompt pair missing ({Lp} / {Sp})')
for dp in mdglob('prompt_*_decisions.md'):
    fam = os.path.basename(dp)[len('prompt_'):-len('_decisions.md')]
    if fam == 'template': continue  # process-level record; no matrix by design
    if fam not in FAM and os.path.exists(f'{fdir(fam)}{fam}_coverage_matrix.md') is False and os.path.exists(f'vv/{fam}_coverage_matrix.md') is False:
        gap('REGISTER-GAP', fam, 'decisions file present but no coverage matrix — derivation incomplete')

for tf in (tpath('prompt_template.md'), tpath('prompt_template_derivation.md')):
    if not os.path.exists(tf):
        print(f"gap [discovery]: source file missing: {tf}")
        print(f"regen_test: 1 gaps -> NOT CONVERGED"); sys.exit(1)
TL, DOC = rd(tpath('prompt_template.md')), rd(tpath('prompt_template_derivation.md'))
SL_IDS = re.findall(r'<!-- SLOT (SL-[A-Z]+)', TL)

# 5t. clean-generation contract (TV-2.0/TL48-B2: the §7.6 spec in the derivation doc IS the generator
# contract — items 2 + 4 parsed literally; the canonical compact instance is family zero's published compact)
i4 = re.search(r'(?m)^4\. \*\*Slots:\*\* [^(]*\(([^)]*)\)', DOC)
S_SPEC = re.findall(r'S-[A-Z]+', i4.group(1)) if i4 else []
if S_SPEC != ['S-D', 'S-STATE', 'S-EX', 'S-SPEC', 'S-EXEC', 'S-EXPLORE', 'S-FINISH']:
    gap('LIVE-DEFECT', 'template', f"doc §7.6 item-4 slot placement order not literal/complete: {S_SPEC}")
i2 = re.search(r'(?m)^2\. \*\*Section skeleton \(fixed order\):\*\* ([^\n]+)', DOC)
SKELETON = re.findall(r'\*([^*]+)\*', i2.group(1))[:6] if i2 else []
if SKELETON != ['Rules that always apply', 'Starting a non-trivial task', 'Doing the work',
                'Exploring an open question', 'Finishing', 'When rules conflict']:
    gap('LIVE-DEFECT', 'template', f"doc §7.6 item-2 section skeleton not literal/complete: {SKELETON}")
sinv = re.search(r'\*\*Small-template inventory:\*\* ([^\n]+)', DOC)
SINV_N = len(re.findall(r'\bS\d+[ \-]', sinv.group(1))) if sinv else 0
if SINV_N < 7:
    gap('LIVE-DEFECT', 'template', f"doc §2 compact inventory missing/unparseable ({SINV_N} ids)")
S_IDS = S_SPEC  # the canonical S-slot id set every family §R must register (slot coverage, step 4 below)
FZ = FAM.get('generic')
if FZ and os.path.exists(FZ['S']):
    TS = rd(FZ['S'])
    if '<!-- SLOT S-' in TS:
        gap('LIVE-DEFECT', 'generic', "canonical instance carries slot residue (a filled Mode-S deliverable must not)")
    t_nums = [int(x) for x in re.findall(r'(?m)^(\d+)\.', TS)]
    if t_nums != list(range(1, len(t_nums) + 1)):
        gap('LIVE-DEFECT', 'generic', f"canonical instance rule-number sequence not contiguous 1..{len(t_nums)}")
    if len(t_nums) != SINV_N:
        gap('LIVE-DEFECT', 'generic', f"canonical instance {len(t_nums)} rules != §2 inventory {SINV_N}")
    t_blocks = re.findall(r'^## (.+)$', TS, re.M)
    if t_blocks[:6] != SKELETON or len(t_blocks) < 7:
        gap('LIVE-DEFECT', 'generic', f"canonical instance section skeleton {t_blocks[:6]} != §7.6 fixed 6 + appended section(s)")

for fam, f in FAM.items():
    L, S, M = rd(f['L']), rd(f['S']), rd(f['M'])
    reg_i = M.find('## §R')
    if not M.split('\n## ')[1 if M.startswith('## ') else 0:]:
        pass
    # 1. §0 first section, §R present with R1..R12
    first_sec = re.search(r'^## .*', M, re.M)
    if not first_sec or '§0' not in first_sec.group(0):
        gap('LIVE-DEFECT', fam, "matrix does not open with §0 human summary")
    if reg_i < 0:
        gap('REGISTER-GAP', fam, "no §R regeneration register"); continue
    R = M[reg_i:]
    for n in range(1, 14):
        if f"**R{n} " not in R: gap('REGISTER-GAP', fam, f"§R missing R{n}")

    # 2. anchors verbatim
    for side, quotes in re.findall(r'anchor\(([LS])\): ((?:"[^"]+"(?:, )?)+)', R):
        doc = L if side == 'L' else S
        for q in re.findall(r'"([^"]+)"', quotes):
            if q not in doc: gap('REGISTER-GAP', fam, f"anchor({side}) not verbatim in {'large' if side=='L' else 'small'}: {q[:70]}")

    # 3a. D-floors two-way (family-zero zero-D form, TL48: R3 registers (0) and the prompt §0 must carry none)
    sec0 = L[:L.index('## §1')]
    pd = [x.strip() for x in re.findall(r'\*\*(D\d[^.*—]+)', sec0)]
    m3n = re.search(r'\*\*R3 D-floors \((\d+)\):', R)
    if m3n and int(m3n.group(1)) == 0:
        if pd: gap('REGISTER-GAP', fam, f"§R registers D-floors (0) but prompt §0 carries {len(pd)}")
    else:
        m3 = re.search(r'\*\*R3 D-floors \(\d+\):\*\* (.*?)\. \(each', R, re.S)
        rd_names = [x.strip() for x in m3.group(1).split(' · ')] if m3 else []
        if sorted(pd) != sorted(rd_names): gap('REGISTER-GAP', fam, f"D-floors mismatch: prompt {len(pd)} vs §R {len(rd_names)} :: {set(pd) ^ set(rd_names)}")

    # 3b. stages two-way
    ps = sorted(f"{n} {nm.strip()}" for n, nm in re.findall(r'\*\*Stage (\d) — ([^:*(]+)', L))
    m5 = re.search(r'\*\*R5 Stage ladder:\*\* (.*?)\. \(each', R, re.S)
    rs = sorted(x.strip().rstrip('.') for x in m5.group(1).split(' · ')) if m5 else []
    ps_n = sorted(x.rstrip('.') for x in ps)  # trailing periods are formatting, not identity (TL48: family-zero stage names end '.**')
    if ps_n != rs: gap('REGISTER-GAP', fam, f"stage ladder mismatch :: prompt-only {set(ps_n)-set(rs)} :: R-only {set(rs)-set(ps_n)}")

    # 3c. roles two-way (region-scoped extraction; family-zero template shape, TL48: no §4.6 table —
    # the roles are the bolded names of the 'Generic role set' line in the §4 slot fill)
    if '**4.6' in L:
        i46, i5 = L.index('**4.6'), L.index('## §5')
        pr = set(x.strip() for x in re.findall(r'\| \*\*([A-Za-z][^*|]*?)\*\*(?: \(|\s*\|)', L[i46:i5]))
    else:
        _rl = next((l for l in L.split('\n') if 'Generic role set' in l), '')
        pr = set(x.strip() for x in re.findall(r'\*\*([A-Za-z][A-Za-z/ ]*?)\*\*(?: —| \()', _rl))
        if not pr: gap('REGISTER-GAP', fam, "roles unextractable: no §4.6 table and no 'Generic role set' line")
    m7 = re.search(r'\*\*R7 Roles \(\d+\):\*\* (.*?)\. \|', R, re.S)
    rr = set(x.strip() for x in m7.group(1).split(' · ')) if m7 else set()
    if pr != rr: gap('REGISTER-GAP', fam, f"roles mismatch :: prompt-only {pr-rr} :: R-only {rr-pr}")

    # 3d. battery groups + count two-way (family-zero template shape, TL48: the battery is the §5
    # acceptance-slot fill — group-identified checks A1..E3 between the battery header and the verdict composition)
    _s6i = L.index('## §6'); _s6head = L[_s6i:L.index('\n', _s6i)]
    if 'BATTERY' in _s6head.upper():
        s6 = L[_s6i:L.index('## §7', _s6i)]
        pg = sorted(set(re.findall(r'\*\*([A-G])[\.:\s]', s6)))
        pn = max(int(x) for x in re.findall(r'\((\d+)\)', s6))
    else:
        _bi = L.index('acceptance battery ('); _be = L.index('**Verdict composition:**', _bi)
        _ids = sorted(set(re.findall(r'\b([A-E])(\d)\b', L[_bi:_be])))
        pg = sorted(set(g for g, _ in _ids)); pn = len(_ids)
    m6 = re.search(r'groups ([A-Z])(?:–([A-Z]))? = (\d+) checks', R)
    if not m6: gap('REGISTER-GAP', fam, "R6 battery line unparseable")
    else:
        rg = [chr(c) for c in range(ord(m6.group(1)), ord(m6.group(2) or m6.group(1)) + 1)]
        if sorted(rg) != pg or int(m6.group(3)) != pn:
            gap('REGISTER-GAP', fam, f"battery mismatch: prompt groups {pg} count {pn} vs §R {rg} count {m6.group(3)}")

    # 3e. knobs two-way: every (default N) in prompt appears in §R text
    for n in set(re.findall(r'\(default (\d+)', L)):
        if f"default {n}" not in R and f"(default {n}" not in R:
            gap('REGISTER-GAP', fam, f"prompt knob (default {n}) not registered in §R")

    # 3f. compact rule blocks two-way
    pb = re.findall(r'^## (.+)$', S, re.M)
    m11 = re.search(r'blocks \(\d+, delimiter ·\): ([^;]+);', R)
    rb = [x.strip() for x in m11.group(1).split(' · ')] if m11 else []
    if sorted(pb) != sorted(rb): gap('REGISTER-GAP', fam, f"compact blocks mismatch :: prompt-only {set(pb)-set(rb)} :: R-only {set(rb)-set(pb)}")

    # 3g. R13 table inventories two-way (live domain tables ↔ §R)
    m13 = re.search(r'\*\*R13 Table inventories:\*\* (.*)', R)
    reg = []
    if m13:
        for name, cnt, rows_s, anch in re.findall(r'([A-Za-z][\w ]*?) \((\d+) rows\): ([^|]+) \| anchor\(L\): `([^`]+)`', m13.group(1)):
            reg.append((name.strip(), int(cnt), [x.strip() for x in rows_s.split(' · ')], anch))
            if anch not in L: gap('REGISTER-GAP', fam, f"R13 anchor not verbatim in large prompt: {anch[:60]}")
    live = []
    for m in re.finditer(r'^(\| (?:Discipline|Bias|Claim) \|[^\n]*)$', L, re.M):
        rows = []
        for ln in L[m.end():].splitlines()[2:]:  # skip separator, then table body
            if not ln.startswith('|'): break
            rows.append(ln.split('|')[1].strip().strip('"').strip().replace('**', '').strip())
        live.append((m.group(1), rows))
    used = set()
    for name, cnt, rrows, anch in reg:
        hit = next((i for i, (hdr, _) in enumerate(live) if i not in used and hdr.startswith(anch)), None)
        if hit is None:
            gap('REGISTER-GAP', fam, f"R13 {name}: no live table matches anchor {anch[:50]}")
        else:
            used.add(hit)
            rows = live[hit][1]
            if cnt != len(rows) or sorted(rrows) != sorted(rows):
                gap('REGISTER-GAP', fam, f"R13 {name} mismatch: registered {cnt} rows vs live {len(rows)} :: {set(rrows) ^ set(rows)}")
    for i, (hdr, _) in enumerate(live):
        if i not in used:
            gap('REGISTER-GAP', fam, f"live domain table not registered in R13: {hdr[:60]}")

    # 5. clean-generation skeleton diff (TL34 doctrine: same decisions ⇒ same skeleton as a clean generation)
    m11n = re.search(r'(\d+) rules', R)
    nums = [int(x) for x in re.findall(r'(?m)^(\d+)\.', S)]
    if m11n and nums != list(range(1, int(m11n.group(1)) + 1)):
        gap('LIVE-DEFECT', fam, f"compact rule-number sequence not 1..{m11n.group(1)} (registered count) — shape drift")
    if m11:
        rb_ordered = [x.strip() for x in m11.group(1).split(' · ')]
        pb_ordered = re.findall(r'^## (.+)$', S, re.M)
        if pb_ordered != rb_ordered:
            gap('LIVE-DEFECT', fam, f"compact section-block ORDER != registered order :: live {pb_ordered[:3]}... vs §R {rb_ordered[:3]}...")
    sec0 = L[:L.index('## §1')]
    n_order = re.findall(r'\*\*(N\d)', sec0)
    if n_order != sorted(n_order, key=lambda x: int(x[1:])) or n_order != [f'N{i}' for i in range(1, len(n_order) + 1)]:
        gap('LIVE-DEFECT', fam, f"full-edition N-rule order {n_order} not contiguous N1..N{len(n_order)}")
    d_order = [x.strip() for x in re.findall(r'\*\*(D\d)', sec0)]
    if d_order != [f'D{i}' for i in range(1, len(d_order) + 1)]:
        gap('LIVE-DEFECT', fam, f"full-edition D-floor order {d_order} not contiguous D1..D{len(d_order)}")
    m8 = re.search(r'\*\*R8 Verdicts:\*\* ([A-Za-z/ -]+?)(?: \(| \|)', R)
    if m8:
        rv = [x.strip() for x in m8.group(1).split('/') if x.strip()]
        joined = ' / '.join(rv)
        if joined not in L and ' · '.join(rv) not in L and all(v in L for v in rv):  # the middle-dot vocabulary line is itself the recorded order (TL48: first-occurrence offsets are unreliable for lowercase prose verdicts)
            offs = [L.index(v) for v in rv]
            if offs != sorted(offs):
                gap('LIVE-DEFECT', fam, f"verdict vocabulary order in the full edition != registered order {rv}")

    # 4. slot coverage
    for sl in SL_IDS:
        if sl not in R: gap('REGISTER-GAP', fam, f"slot {sl} has no §R entry")
    for s in S_IDS:
        if s not in R: gap('REGISTER-GAP', fam, f"small slot {s} has no §R entry")

    # 3h. verdict vocabulary presence in prompt
    m8 = re.search(r'\*\*R8 Verdicts:\*\* ([A-Za-z/ -]+?)(?: \(|\ \|)', R)
    if m8:
        for v in m8.group(1).split(' / '):
            v = v.strip()
            if v and v not in L: gap('REGISTER-GAP', fam, f"verdict {v} not in prompt")

for g in gaps: print(g)
print(f"regen_test: {len(gaps)} gaps -> {'CONVERGED (source set + decisions + §R regeneration-complete)' if not gaps else 'NOT CONVERGED'}")
sys.exit(1 if gaps else 0)
