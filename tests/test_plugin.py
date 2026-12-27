"""The Claude Code plugin: its files, and the tool started from a copy with nothing installed."""

import io
import json
import os
import re
import runpy
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from prompteng.cli import main

ROOT = Path(__file__).parent.parent


def run(command, project, **fields):
    payload = {"session_id": "s1", "cwd": str(project), **fields}
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT)}
    done = subprocess.run(["sh", "-c", command], input=json.dumps(payload), capture_output=True, text=True, env=env)
    assert (done.returncode, done.stderr) == (0, "")
    return json.loads(done.stdout) if done.stdout else {}


def test_the_plugin_answers_every_event_and_says_how_to_reach_it_again(project, in_claude_code):
    main(["split", "handbook.md", "--max", "400"])
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
    commands = {event: group["hooks"][0]["command"] for event, [group] in hooks.items()}
    start = run(commands.pop("SessionStart"), project, hook_event_name="SessionStart", source="startup")
    fetch = re.search("run `(python3 .+?)`", start["hookSpecificOutput"]["additionalContext"])[1]
    text = subprocess.run(shlex.split(fetch.replace("ID", "handbook/tone")), capture_output=True, text=True, cwd="/")
    assert text.returncode == 0 and text.stdout
    assert run(commands.pop("PreCompact"), project, hook_event_name="PreCompact") == {}  # that is for Copilot
    fault = {"prompt": "rm -rf", "tool_name": "Bash", "tool_input": "rm -rf", "last_assistant_message": "rm -rf"}
    assert set(commands) == {"UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"}
    for event, command in commands.items():
        assert "planted" in json.dumps(run(command, project, hook_event_name=event, **fault))


def test_an_agent_that_runs_it_by_uvx_is_told_a_command_that_exists(project, tmp_path):
    main(["split", "handbook.md", "--max", "400"])
    tool = tmp_path / "cache" / "bin" / "prompteng"
    tool.parent.mkdir(parents=True)
    tool.write_text(f"#!{sys.executable}\nfrom prompteng.cli import main\nraise SystemExit(main())\n")
    tool.chmod(0o755)
    (project / "prompteng.toml").write_text("limit = 0")
    env = {**os.environ, "UV": "/usr/bin/uv"}
    done = subprocess.run([tool, "prepend", "push to main"], capture_output=True, text=True, env=env)
    fetch = re.search("run `(.+?)`", done.stdout)[1]
    text = subprocess.run(shlex.split(fetch.replace("ID", "handbook/branches")), capture_output=True, text=True)
    assert "Never push to" in text.stdout


def test_the_marketplace_offers_the_plugin_by_its_name():
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    [entry] = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())["plugins"]
    assert (entry["name"], entry["source"]) == (plugin["name"], "./")


@pytest.mark.parametrize("event, says", [("SessionStart", "3.9"), ("PreToolUse", "")])
def test_an_older_python_is_told_once_and_stops_nothing(monkeypatch, capsys, event, says):
    monkeypatch.setattr(sys, "version_info", (3, 9, 6, "final", 0))
    monkeypatch.setattr(sys, "argv", ["src", "hook"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"hook_event_name": event})))
    runpy.run_path(str(ROOT / "src"), run_name="__main__")
    assert says in capsys.readouterr().out
