#!/usr/bin/env python3
"""Check-suite primitives — the importable half of the verification tooling (doc §8; Appendix E).

Environment wiring lives here; domain checks live in consumers. `tools/verify.py` is the
workspace suite built on these primitives; agents in other environments can import them to
build their own suites over their own file sets (TL14 modularization) without copying wiring.

Provides: version-control detection that never crashes when the binary is absent · a check
recorder (check/warn/report) with the house summary format · explicit-UTF-8 file reads ·
portable hashing (SHA-256 via python3, never platform utilities) · file-pattern family
discovery · history membership probing.

Portability: python3 standard library only; no network; no fixed paths; version control is
detected and used opportunistically, never assumed. This module is a library, not a CLI.
"""
import os
import re
import glob
import hashlib
import subprocess

def detect_root():
    """True only when the CURRENT directory is itself the version-control repository root.

    Never raises: an absent binary (OSError) or a non-repository directory both degrade to
    False, and every consumer treats False as 'content-only mode' (history checks skip).
    An ancestor repository (a sandbox or files-only copy living inside a tracked tree's
    scratch folder) is environment leakage, not this file set's history: contained copies
    stay in content mode, which is what the copy-mode proofs require. No chdir: the tools'
    contract is to run at the workspace root, and silent directory jumps hide mislaunches."""
    try:
        r = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return os.path.realpath(r.stdout.strip()) == os.path.realpath(os.path.abspath(os.curdir))
    except OSError:
        pass
    return False

GIT = detect_root()

def git(*a):
    """Run a version-control command, return stdout ('' when version control is absent)."""
    if not GIT:
        return ''
    try:
        return subprocess.run(['git'] + list(a), capture_output=True, text=True).stdout
    except OSError:
        return ''

TAGS = git('tag').split()

def rd(p):
    return open(p, encoding='utf-8').read()

def sha8(b):
    return hashlib.sha256(b).hexdigest()[:8]

def file_sha8(path):
    return sha8(open(path, 'rb').read())

# ---- check recorder (house summary format: "<tool>: N checks — P PASS, W WARN, F FAIL") ----
R = []

def check(cond, name, detail=""):
    R.append(("PASS" if cond else "FAIL", name, detail))

def warn(cond, name, detail=""):
    R.append(("PASS" if cond else "WARN", name, detail))

def report(tool="checks", suffix=""):
    """Print non-PASS lines + the summary line (suffix names the suite mode); return the FAIL count (callers map it to exit codes)."""
    w = f = 0
    for s, n, det in R:
        if s != "PASS":
            print(f"{s}: {n}" + (f" :: {det}" if det else ""))
            w += s == "WARN"
            f += s == "FAIL"
    print(f"\n{tool}: {len(R)} checks — {len(R)-w-f} PASS, {w} WARN, {f} FAIL{suffix}")
    return f

def layout():
    """'folders' = reorganized ship-unit workspace (template/ + domains/); 'flat' = run folder or legacy root.
    Run folders are always flat by design (minimum transfer set); tools resolve both."""
    return 'folders' if (os.path.isdir('template') and os.path.isdir('domains')) else 'flat'

LAYOUT = layout()

def tpath(name):
    """Path of a template-group file under the active layout (prompt_template* + the ops guide,
    which joined the template ship unit at TL48-B4)."""
    return f'template/{name}' if (LAYOUT == 'folders' and (name.startswith('prompt_template') or name == 'agent_ops_guide.md')) else name

def fam_dir(fam):
    """Directory prefix of a family's files under the active layout ('' when flat).
    'generic' is the family-zero sibling layer (TL48): its ship unit is generic/, a peer of
    template/ and domains/ — never inside domains/ (it is not a domain)."""
    if LAYOUT != 'folders':
        return ''
    return 'generic/' if fam == 'generic' else f'domains/{fam}/'

def matrix_path(fam):
    """Certification-matrix path: ships inside the domain folder (folders layout) or lives in vv/ (flat)."""
    return f'{fam_dir(fam)}{fam}_coverage_matrix.md' if LAYOUT == 'folders' else f'vv/{fam}_coverage_matrix.md'

def md_glob(pattern):
    """Glob a file-name pattern across every layout location (flat root + template/ + generic/ + domains/*/)."""
    return (sorted(glob.glob(pattern)) + sorted(glob.glob(f'template/{pattern}'))
            + sorted(glob.glob(f'generic/{pattern}')) + sorted(glob.glob(f'domains/*/{pattern}')))

def discover_families(decisions_glob='prompt_*_decisions.md', exclude=('template',)):
    """Discover derived families from their decisions files; return (names, path-map).

    Domain-agnostic: naming convention in, per-family file paths out. 'template' is excluded
    by default — it is the process-level record, not a domain."""
    fams = sorted(f for f in (os.path.basename(p)[len('prompt_'):-len('_decisions.md')]
                              for p in md_glob(decisions_glob)) if f not in exclude)
    fam = {f: dict(large=f'{fam_dir(f)}prompt_{f}.md', small=f'{fam_dir(f)}prompt_{f}_small.md',
                   guide=f'{fam_dir(f)}prompt_{f}_human_guide.md', matrix=matrix_path(f),
                   decisions=f'{fam_dir(f)}prompt_{f}_decisions.md') for f in fams}
    return fams, fam

def in_hist(path):
    """True when `path` exists at HEAD or any recorded tag (False without version control)."""
    if not GIT:
        return False
    for t in ['HEAD'] + TAGS:
        try:
            if subprocess.run(['git', 'cat-file', '-e', f'{t}:{path}'], capture_output=True).returncode == 0:
                return True
        except OSError:
            return False
    return False
