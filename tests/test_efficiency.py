"""What the tool adds to an agent's conversation, in characters, for an invented service with fixed messages.

The numbers are written down in efficiency.json. A test fails when one of them changes by more than a
little, in either direction, so that no change makes the tool more expensive unnoticed and every gain is kept. If
the new numbers are right, `python tests/test_efficiency.py` writes them down. Say why in the pull request.

Fewer characters are no gain if the agent misses an instruction. So each message also has the prompts that the
agent must have in front of it by then.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from os.path import commonprefix
from pathlib import Path

import pytest

from prompteng.choose import render
from prompteng.agents import answer
from prompteng.cli import main
from prompteng.config import find
from prompteng.session import Session

HERE = Path(__file__).parent
PLAYBOOK = HERE.parent / "examples" / "playbook"
WRITTEN = HERE / "efficiency.json"
SESSION = "00000000-0000-4000-8000-000000000001"  # as long as a real one
LITTLE = 0.02  # as a share of the number, and never less than 10 characters
# Parts of Python that take long to load, and that no step needs.
HEAVY = {"asyncio", "email", "http", "logging", "multiprocessing", "socket", "sqlite3", "ssl", "unittest", "xml"}

BUILDING = ["in-every-step", "building", "builder", "before-you-hand-over-your-change"]
REVIEWING = ["in-every-step", "reviewing", "reviewer", "what-a-review-tries", "a-finding-that-helps"]
MESSAGES = [
    ("STAGE: build\nROLE: builder\n\nAdd a button that cancels a booking.", BUILDING),
    ("Keep the guest's email address with the cancelled booking.", [*BUILDING, "personal-data-of-guests"]),
    ("go on", BUILDING),
    ("SITUATION: tests-fail\n\nThe cancel test is red.", [*BUILDING, "a-test-fails"]),
    ("It is green again. Write the commit message.", [*BUILDING, "commits"]),
    ("STAGE: review\nROLE: reviewer\n\nRead the change.", REVIEWING),
    ("TASK: api\n\nIt also changes the public API.", [*REVIEWING, "changing-the-public-api"]),
    ("thanks", REVIEWING),
]


def measure(root: Path) -> tuple[dict[str, int], list[str]]:
    """The numbers, and the prompts that the agent did not have when it needed them."""
    root = root.resolve()
    for name in ("playbook.md", "prompteng.toml"):
        shutil.copy(PLAYBOOK / name, root)
    main(["--config", str(root), "split", str(root / "playbook.md")])
    os.environ["CLAUDE_CODE_SESSION_ID"] = SESSION
    has: set[str] = set()
    missed: list[str] = []
    ids = [path.stem for path in (root / "prompts").rglob("*.md")]

    def told(event: str, **fields: object) -> int:
        payload = {"hook_event_name": event, "session_id": SESSION, "cwd": str(root), **fields}
        text = answer(json.dumps(payload)).get("hookSpecificOutput", {}).get("additionalContext", "")
        has.update(name for name in ids if f'<prompt id="playbook/{name}"' in text)
        return len(text.replace(str(root), "/work"))  # as long wherever this runs

    def tools() -> int:
        tool = {"tool_name": "Bash", "tool_input": {"command": "ls"}}
        return told("PreToolUse", **tool) + told("PostToolUse", **tool, tool_response="")

    numbers = {"the start of a session": told("SessionStart", source="startup")}
    messages = used = 0
    for message, needed in MESSAGES:
        messages += told("UserPromptSubmit", prompt=message)
        missed += [f"{name}, for {message!r}" for name in needed if name not in has]
        used += tools() + told("Stop", last_assistant_message="Done.")
    numbers |= {"eight messages": messages, "the tools used for them": used}
    has.clear()
    numbers["after a compaction"] = told("SessionStart", source="compact") + told("UserPromptSubmit", prompt="go on")
    missed += [f"{name}, after a compaction" for name in REVIEWING if name not in has]

    # Separate requests in one context, each without a session.
    texts = [
        render(Session(find(root)).choose(f"STAGE: build\nROLE: builder\n\n{task}"))
        for task in ("Add a button that cancels a booking.", "Write the commit message.")
    ]
    numbers["a request of its own"] = len(texts[0])
    numbers["what the next one does not repeat"] = len(texts[1]) - len(commonprefix(texts))
    return numbers, missed


def test_no_change_makes_it_more_expensive_unnoticed(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SESSION)  # and so put back afterwards
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    (tmp_path / "project").mkdir()
    numbers, missed = measure(tmp_path / "project")
    assert not missed
    written = json.loads(WRITTEN.read_text())
    changed = [
        f"{name}: {written.get(name)} characters before, {numbers.get(name)} now"
        for name in {**written, **numbers}
        if abs(numbers.get(name, 0) - written.get(name, 0)) > max(LITTLE * written.get(name, 0), 10)
    ]
    assert not changed, "If this is right, run `python tests/test_efficiency.py`, and say why in the pull request."


SAYS = {  # what tells that a hook did its work at an event
    "SessionStart": "handbook/incidents",
    "UserPromptSubmit": "Ask one person for a review",
    "PreToolUse": "the word is there",
    "PostToolUse": "the word is there",
    "Stop": "the word is there",
}


@pytest.mark.parametrize("event", SAYS)
def test_a_hook_loads_nothing_that_takes_long(project, in_claude_code, event):
    """It runs at every step of an agent, and nearly all of its time goes into starting Python and loading."""
    main(["split", "handbook.md"])
    code = """import json, sys
sys.path.insert(0, sys.argv[1])
from prompteng.cli import main
main(["hook"])
print(json.dumps([name.partition(".")[0] for name in sys.modules]), file=sys.stderr)"""
    fields = {"prompt": "push to main", "tool_name": "Bash", "tool_input": {"command": "maybe"}}
    if event in ("PreToolUse", "Stop"):
        fields |= {"tool_input": {"command": "rm -rf /"}, "last_assistant_message": "rm -rf /"}
    payload = json.dumps({"hook_event_name": event, "session_id": "s1", "cwd": str(project), **fields})
    command = [sys.executable, "-S", "-c", code, str(HERE.parent / "src")]
    done = subprocess.run(command, input=payload, capture_output=True, text=True, check=True)
    assert SAYS[event] in done.stdout
    loaded = set(json.loads(done.stderr.splitlines()[-1])) - {"__main__"}
    assert loaded - sys.stdlib_module_names == {"prompteng"} and not loaded & HEAVY


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        os.environ["XDG_STATE_HOME"] = f"{folder}/state"
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        (Path(folder) / "project").mkdir()
        numbers, missed = measure(Path(folder) / "project")
    print(json.dumps(numbers, indent=2))
    if missed:
        sys.exit("The agent did not have: " + "; ".join(missed))
    WRITTEN.write_text(json.dumps(numbers, indent=2) + "\n")
