import json
import os
import re
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# A stand-in for the verifier. It keeps the last event it was sent, and finds one planted
# fault: the word that WORDS maps to a decision, anywhere in the text or the action.
VERIFIER = """
import json, sys, time
event = json.load(sys.stdin)
json.dump(event, open("event.json", "w"))
WORDS = {"rm -rf": "deny", "deploy": "ask", "maybe": "warn"}
held = json.dumps([event.get("text"), event.get("tool")])
if "crash" in held: sys.exit("planted crash")
if "sleep" in held: time.sleep(5)
if "babble" in held: print("not json"); sys.exit()
decision = next((WORDS[word] for word in WORDS if word in held), "allow")
findings = [] if decision == "allow" else [{"rule": "planted", "why": "the word is there", "fix": "leave it out"}]
print(json.dumps({"decision": decision, "findings": findings}))
"""


@pytest.fixture(autouse=True)
def no_agent_around():
    """No variable of an agent that runs the tests reaches one, and none that a hook sets reaches the next."""
    with patch.dict(os.environ):
        for name in [name for name in os.environ if re.search("PLUGIN_ROOT|SESSION_ID|PROMPTENG", name)]:
            del os.environ[name]
        yield


@pytest.fixture
def in_claude_code(monkeypatch):
    """By this variable a hook knows that Claude Code runs it."""
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s1")


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project folder with its own settings, prompts and stand-in verifier."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(root)
    (root / "verifier.py").write_text(VERIFIER)
    handbook = Path(__file__).parent.parent / "examples" / "handbook.md"
    (root / "handbook.md").write_text(handbook.read_text(encoding="utf-8"), encoding="utf-8")
    settings(root)
    return root


def settings(root: Path, unavailable: str = "allow", timeout: float = 2.0, verifier: bool = True) -> None:
    text = 'library = "prompts"\n'
    if verifier:
        command = json.dumps([sys.executable, "verifier.py"])
        text += f'[verifier]\ncommand = {command}\ntimeout = {timeout}\nunavailable = "{unavailable}"\n'
    (root / "prompteng.toml").write_text(text)


def sent(root: Path) -> dict:
    """The last event the stand-in verifier was given."""
    return json.loads((root / "event.json").read_text())
