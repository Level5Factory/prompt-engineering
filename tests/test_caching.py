"""What a model has read before has to come again byte for byte, or it cannot be read from the cache."""

import json
import shutil
from pathlib import Path

import pytest

from prompteng.cli import main
from prompteng.config import find
from prompteng.session import Session

PLAYBOOK = Path(__file__).parent.parent / "examples" / "playbook"


@pytest.fixture
def parts(project, capsys):
    """The parts of the text for a message, as a program gets them."""
    shutil.copy(PLAYBOOK / "playbook.md", project)
    (project / "prompteng.toml").write_text((PLAYBOOK / "prompteng.toml").read_text())
    main(["split", "playbook.md"])

    def run(message, *options):
        capsys.readouterr()
        assert main(["prepend", message, "--json", *options]) == 0
        answer = json.loads(capsys.readouterr().out)
        parts = answer["parts"]
        assert list(parts) == ["always", "context", "message"] and "".join(parts.values()) == answer["text"]
        return parts

    return run


def test_only_the_last_part_changes_with_the_message(parts):
    build = "-c", "stage=build", "-c", "role=builder"
    first, second = parts("a test fails, and the API is down", *build), parts("Add the refund button.", *build)
    assert first["always"] == second["always"] and first["context"] == second["context"]
    assert "Context: stage=build role=builder\n" in first["context"] and "</prompt>" in first["context"]
    assert first["message"].endswith("</prompts>\n\na test fails, and the API is down")
    assert first["message"] != second["message"].replace("Add the refund button.", "a test fails, and the API is down")


def test_what_always_applies_is_the_same_in_every_context(parts):
    build, review = parts("Go on.", "-c", "stage=build"), parts("Go on.", "-c", "stage=review", "-c", "role=reviewer")
    assert build["always"] == review["always"] == parts("Go on.")["always"] and "</prompt>" in build["always"]
    assert build["context"] != review["context"]
    # What the caller asks for by name comes after it, also when that would apply anyway.
    named = parts("Go on.", "-c", "stage=build", "--use", "playbook/in-every-step", "--use", "playbook/reviewing")
    assert named["always"] == build["always"] and named["context"] == build["context"]


def test_without_any_prompt_the_message_stays_alone(project, capsys):
    main(["split", "handbook.md"])
    capsys.readouterr()
    main(["prepend", "good morning", "--json"])
    assert json.loads(capsys.readouterr().out)["parts"] == {"always": "", "context": "", "message": "good morning"}


def test_every_session_in_a_folder_starts_with_the_same_text(project, monkeypatch, capsys):
    from prompteng.claude_code import answer

    main(["split", "handbook.md", "--max", "400"])

    def start(name, inside):
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", inside)
        payload = {"hook_event_name": "SessionStart", "source": "startup", "session_id": name, "cwd": str(project)}
        return answer(json.dumps(payload))["hookSpecificOutput"]["additionalContext"]

    text = start("s1", "s1")
    assert text == start("s2", "s2") and "s1" not in text
    # The command in it still counts for the session that it is run in, which is now the second one.
    command = text.split("run `prompteng ")[1].split("`")[0].replace("ID", "handbook/tone")
    assert main(command.split()) == 0
    assert [entry["id"] for entry in Session(find(project), "s2").in_force] == ["handbook/tone"]
    assert not Session(find(project), "s1").in_force
    # Where Claude Code does not name the session, or names the one around it, the text does.
    assert "show ID --session s3`" in start("s3", "") and "show ID --session s3`" in start("s3", "s1")
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert main(["show", "handbook/tone", "--here"]) == 2 and "--session" in capsys.readouterr().err
