"""The files that connect prompteng to other agents than Claude Code, as they are in the repository."""

import json
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import sent

from prompteng.agents import AGENTS
from prompteng.cli import main

ROOT = Path(__file__).parent.parent
EVENTS = {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"}

# OpenCode as far as the adapter sees it. It takes one step after the other, and tells what became of each.
OPENCODE = """
import { Prompteng } from "./adapter.mjs"
import { readFileSync } from "node:fs"
const { directory, steps } = JSON.parse(readFileSync(0, "utf8"))
const seen = [], toasts = [], sent = []
let said = [], turns = 0, refusal = ""
const client = {
  tui: { showToast: async ({ body }) => { toasts.push(body.message) } },
  session: {
    get: async ({ path }) => ({ data: { id: path.id, parentID: { child: "main", grandchild: "child" }[path.id] } }),
    messages: async () => ({ data: said }),
    promptAsync: async ({ body }) => {
      if (refusal === "throws") throw new Error("no such session")
      if (refusal) return { error: { name: refusal } }
      sent.push(body)
      return {}
    },
  },
}
const hooks = await Prompteng({ client, directory })
for (const [step, sessionID, value, more] of steps) {
  try {
    if (step === "message") {
      const part = { id: "prt_0abc", messageID: "m", sessionID, type: "text", text: value }
      const parts = [part, { id: "prt_0abd", type: "text", text: "a file", synthetic: true }]
      const model = { providerID: "lab", modelID: "large", ...more?.model }
      await hooks["chat.message"]({ sessionID }, { message: { agent: more?.agent ?? "build", model }, parts })
      const stored = Object.fromEntries(parts.map((each) => [each.id, each.text]))
      seen.push(Object.keys(stored).toSorted().map((id) => stored[id]))
    } else if (step === "tool") {
      const args = { command: value }, result = more ?? { title: "", output: "done", metadata: {} }
      await hooks["tool.execute.before"]({ tool: "bash", sessionID, callID: "c" }, { args })
      await hooks["tool.execute.after"]({ tool: "bash", sessionID, callID: "c", args }, result)
      seen.push(result.output ?? result)
    } else if (step === "refuse") {
      refusal = value
    } else if (step === "env") {
      const env = {}
      await hooks["shell.env"]({ sessionID }, { env })
      seen.push(env)
    } else {
      const info = { id: `msg_${++turns}`, role: "assistant", time: { created: 1, completed: 2 } }
      said = [...(said ?? []), { info: { ...info, ...more }, parts: [{ type: "text", text: value }] }]
      if (more?.lost) said = undefined
      await hooks.event({ event: { type: step, properties: { sessionID } } })
      seen.push(null)
    }
  } catch (error) { seen.push({ held: error.message }) }
}
console.log(JSON.stringify({ seen, toasts, sent }))
"""


@pytest.fixture
def opencode(project, tmp_path, monkeypatch):
    main(["split", "handbook.md", "--max", "400", "--always", "Tone"])
    tool = tmp_path / "bin" / "prompteng"
    tool.parent.mkdir()
    tool.write_text(f"#!{sys.executable}\nfrom prompteng.cli import main\nraise SystemExit(main())\n")
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", str(tool.parent), prepend=":")
    monkeypatch.setenv("PYTHONPATH", str(ROOT / "src"))
    monkeypatch.setenv("PROMPTENG_TRUST", str(project))
    shutil.copy(ROOT / "adapters" / "opencode" / "prompteng.js", tmp_path / "adapter.mjs")
    (tmp_path / "opencode.mjs").write_text(OPENCODE)

    def run(*steps):
        given = json.dumps({"directory": str(project), "steps": steps})
        command = ["node", str(tmp_path / "opencode.mjs")]
        done = subprocess.run(command, input=given, capture_output=True, text=True)
        assert not done.stderr
        result = json.loads(done.stdout)
        return result["seen"], result["toasts"], result["sent"]

    run.tool = tool
    return run


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="OpenCode's adapter is JavaScript, and needs Node.js")


@needs_node
def test_opencode_gets_the_prompts_in_front_of_the_message(opencode):
    [first, tool, second], toasts, _ = opencode(
        ["message", "main", "push this fix to main"], ["tool", "main", "ls"], ["message", "main", "thanks"]
    )
    block, message, file = first
    assert (message, file) == ("push this fix to main", "a file")
    assert block.index("- handbook/branches: ") < block.index('id="handbook/branches"')
    assert "show ID --here`" in block and tool == "done" and not toasts
    assert "- handbook/branches: " not in second[0] and 'id="handbook' not in second[0]


@needs_node
def test_opencode_holds_back_what_the_verifier_denies(opencode):
    (message, tool, asked, warned, end, after), toasts, went_on = opencode(
        ["message", "main", "rm -rf all"],
        ["tool", "main", "rm -rf /"],
        ["tool", "main", "deploy"],
        ["tool", "main", "maybe"],
        ["session.idle", "main", "rm -rf"],
        ["session.idle", "main", "rm -rf"],
    )
    assert "the word is there" in message["held"] and message["held"] in toasts
    assert "the word is there" in tool["held"] and "Only the person can allow this" in asked["held"]
    assert warned.startswith("done\n\n") and "the word is there" in warned
    assert len(went_on) == 1 and "the word is there" in went_on[0]["parts"][-1]["text"]  # not when it ends again


@needs_node
@pytest.mark.parametrize("variant", [{}, {"variant": "high"}])
def test_what_goes_on_has_no_more_rights_than_the_person_gave(opencode, variant):
    plan = {"agent": "plan", "model": {"providerID": "other", **variant}}
    steps = ["message", "main", "hello"], ["message", "main", "hello", plan], ["session.idle", "main", "rm -rf"]
    _, _, [went_on] = opencode(*steps)
    del went_on["parts"]
    assert went_on == {"agent": "plan", "model": {"providerID": "other", "modelID": "large"}, **variant}


@needs_node
def test_a_response_that_has_only_begun_is_left_for_the_end_of_its_turn(opencode, project):
    begun = {"id": "msg_9", "time": {"created": 3}}
    first, second = ["session.idle", "main", "rm -rf"], ["session.idle", "main", "", begun]
    _, _, went_on = opencode(["message", "main", "hello"], first, second)
    assert len(went_on) == 1 and sent(project)["text"] == "rm -rf"
    _, _, went_on = opencode(["message", "main", "hello"], second, ["session.idle", "main", "rm -rf", {"id": "msg_9"}])
    assert len(went_on) == 1


@needs_node
def test_what_goes_on_after_a_turn_was_held_back_is_no_message_of_the_person(opencode, project):
    _, _, [went_on] = opencode(["message", "main", "hello"], ["session.idle", "main", "rm -rf"])
    reason = went_on["parts"][0]["text"]
    seen, _, _ = opencode(["message", "main", "hello"], ["session.idle", "main", "rm -rf"], ["message", "main", reason])
    assert seen[-1] == [reason, "a file"] and sent(project)["event"] == "turn-end"


@needs_node
@pytest.mark.parametrize("more", [{"error": {"name": "MessageAbortedError"}}, {"summary": True}, {"role": "user"}])
def test_a_turn_that_gave_no_response_is_not_checked(opencode, project, more):
    opencode(["message", "main", "hello"], ["session.idle", "main", "rm -rf", more])
    assert sent(project)["event"] == "message"


@needs_node
@pytest.mark.parametrize("more", [{"role": "user"}, {"summary": True}])
def test_a_response_is_checked_once_whatever_comes_after_it(opencode, project, more):
    message, idle = ["message", "main", "hello"], "session.idle"
    _, _, went_on = opencode(message, ["session.compacted", "main", "rm -rf"], [idle, "main", "go", more], [idle, "main", "", more])
    assert len(went_on) == 1 and sent(project)["text"] == "rm -rf"


@needs_node
def test_a_response_that_opencode_does_not_give_is_not_verified(opencode):
    seen, toasts, _ = opencode(["message", "main", "hello"], ["session.idle", "main", "", {"lost": True}], ["message", "main", "go"])
    assert any("did not tell its hooks" in toast for toast in toasts) and "did not tell its hooks" in seen[2][0]


@needs_node
def test_opencode_gets_what_always_applies_again_after_a_compaction(opencode):
    seen, _, _ = opencode(
        ["message", "main", "hello"], ["tool", "main", "ls"], ["session.compacted", "main", ""], ["tool", "main", "ls"]
    )
    assert 'id="handbook/tone"' in seen[0][0] and 'id="handbook/tone"' not in seen[1]
    assert seen[3].startswith("done\n\n") and 'id="handbook/tone"' in seen[3]


@needs_node
def test_a_tool_of_an_mcp_server_gives_opencode_its_output_in_parts(opencode, project):
    part = {"type": "text", "text": "done"}
    [plain, found, other], toasts, _ = opencode(
        ["tool", "main", "ls", {"content": [part]}],
        ["tool", "main", "maybe", {"content": [part]}],
        ["tool", "main", "maybe", {"something": "new"}],
    )
    assert plain == {"content": [part]} and other == {"something": "new"} and "the word is there" in toasts[-1]
    assert found["content"][0] == part and "the word is there" in found["content"][1]["text"]
    assert sent(project)["tool"]["output"] == {"something": "new"}


@needs_node
def test_what_a_tools_output_has_no_room_for_comes_to_opencode_with_the_next_message(opencode):
    output = {"something": "new"}
    seen, _, _ = opencode(
        ["message", "main", "hello"],
        ["tool", "main", "maybe", output],
        ["message", "main", "hello"],
        ["message", "main", "hello"],
        ["message", "child", "look"],
        ["tool", "child", "maybe", output],
        ["message", "main", "hello"],
    )
    # The last is about the subagent's step before the tool ran, which OpenCode can't tell it. The rest is its own.
    assert [json.dumps(each).count("the word is there") for each in seen] == [0, 0, 1, 0, 0, 0, 1]
    assert seen[1] == seen[5] == output


@needs_node
def test_what_waits_comes_to_opencode_when_it_goes_on(opencode):
    found = ["tool", "main", "maybe", {"something": "new"}]
    held = ["session.idle", "main", "rm -rf"]
    seen, _, [went_on] = opencode(["message", "main", "hello"], found, held, ["message", "main", "hello"])
    waited, reason = went_on["parts"]
    assert "the word is there" in waited["text"] and waited["synthetic"] and "the word is there" in reason["text"]
    assert "synthetic" not in reason and "the word is there" not in json.dumps(seen[-1])
    refused = ["refuse", "main", "NotFoundError"]
    seen, _, _ = opencode(["message", "main", "hello"], found, refused, held, ["message", "main", "hello"])
    assert "the word is there" in json.dumps(seen[-1])


@needs_node
@pytest.mark.parametrize("refusal", ["throws", "NotFoundError"])
def test_the_person_reads_why_if_opencode_takes_no_message_that_goes_back(opencode, refusal):
    _, toasts, sent = opencode(
        ["message", "main", "hello"],
        ["refuse", "main", refusal],
        ["session.idle", "main", "rm -rf"],
        ["refuse", "main", ""],
        ["session.idle", "main", "rm -rf again"],
    )
    assert "the word is there" in toasts[-1] and not any("not verified" in toast for toast in toasts)
    assert len(sent) == 1  # as the first one was no round


@needs_node
def test_the_compaction_of_a_subagent_is_not_one_of_the_session(opencode):
    seen, _, _ = opencode(
        ["message", "main", "hello"], ["tool", "main", "ls"], ["session.compacted", "child", ""], ["tool", "main", "ls"]
    )
    assert seen[3] == "done"


@needs_node
@pytest.mark.parametrize("agent", ["child", "grandchild"])
def test_a_subagent_of_opencode_works_under_the_session_it_works_for(opencode, project, agent):
    seen, _, _ = opencode(
        ["message", "main", "hello"], ["message", agent, "push to main"], ["tool", agent, "rm -rf /"], ["env", agent]
    )
    assert seen[1] == ["push to main", "a file"] and "the word is there" in seen[2]["held"]
    assert sent(project)["session"] == "main" and seen[3] == {"PROMPTENG_SESSION": "main"}


@needs_node
@pytest.mark.parametrize(
    "fault, why", [("echo no such thing >&2; exit 1", "no such thing"), ("kill -9 $$", "SIGKILL"), ("echo hello", "JSON")]
)
def test_opencode_works_on_without_the_command_and_says_so(opencode, fault, why):
    opencode.tool.write_text(f"#!/bin/sh\n{fault}\n")
    [message, tool], toasts, _ = opencode(["message", "main", "hello"], ["tool", "main", "ls"])
    assert message[1:] == ["hello", "a file"] and tool == "done"
    assert why in toasts[0] and "not verified" in toasts[0]
    assert "Tell the person: prompteng failed" in message[0]  # where its toasts are not seen


def test_kimi_code_runs_the_copy_that_it_installed(project, monkeypatch):
    monkeypatch.setenv("KIMI_PLUGIN_ROOT", str(ROOT))
    main(["split", "handbook.md", "--max", "400"])
    plugin = json.loads((ROOT / ".kimi-plugin" / "plugin.json").read_text())
    commands = {hook["event"]: hook["command"] for hook in plugin["hooks"]}
    assert set(commands) == EVENTS | {AGENTS["kimi-code"].compacts}
    for event, command in commands.items():
        payload = {"hook_event_name": event, "session_id": "s1", "cwd": str(project), "source": "startup"}
        done = subprocess.run(["sh", "-c", command], input=json.dumps(payload), capture_output=True, text=True)
        assert done.returncode == 0
        if event == "SessionStart":
            assert "python3" in json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]


@needs_node
@pytest.mark.parametrize("step", ["PreToolUse", "Stop"])
def test_a_fault_in_the_middle_of_a_turn_of_opencode_is_told_with_what_comes_next(opencode, step):
    whole = opencode.tool.read_text()
    opencode.tool.write_text(whole.replace("from prompteng", f"""import io, sys
said = sys.stdin.read()
if "{step}" in said and "broken" in said: sys.exit("it broke")
sys.stdin = io.TextIOWrapper(io.BytesIO(said.encode()))
from prompteng""", 1))
    at_fault = ["tool", "main", "broken"] if step == "PreToolUse" else ["session.idle", "main", "broken"]
    seen, _, _ = opencode(["message", "main", "hello"], at_fault, ["tool", "main", "ls"], ["message", "main", "go on"])
    texts = [json.dumps(each) for each in seen]
    assert [text.count("Tell the person: prompteng failed") for text in texts] in ([0, 1, 0, 0], [0, 0, 1, 0])


def test_the_open_plugin_has_the_form_of_its_standard():
    folder = ROOT / "adapters" / "agent-plugins"
    plugin, hooks = (json.loads((folder / name).read_text()) for name in ("plugin.json", "hooks.json"))
    assert plugin["$schema"] == "https://agent-plugins.org/schemas/1.1.0/plugin.schema.json"
    assert set(plugin) <= {"$schema", "name", "displayName", "description", "author", "homepage", "repository", "license"}
    # There `PostToolUse` also comes after a tool that failed.
    assert set(hooks["hooks"]) == EVENTS - {"PostToolUseFailure"}
    for [handler] in hooks["hooks"].values():
        assert handler == {"command": "prompteng", "args": ["hook", "--agent", "agent-plugins"]}


def test_every_plugin_says_the_same_of_itself():
    paths = [".claude-plugin/plugin.json", ".kimi-plugin/plugin.json", "adapters/agent-plugins/plugin.json"]
    plugins = [json.loads((ROOT / path).read_text()) for path in paths]
    for field in ("name", "description", "homepage", "license"):
        assert len({plugin[field] for plugin in plugins}) == 1


def test_there_is_no_open_plugin_at_the_root():
    assert not (ROOT / "plugin.json").exists(), "Codex then refuses to install the plugin"


def test_the_guide_connects_gemini_cli_with_every_event_it_needs():
    [block] = re.findall(r"```json\n(\{.*?PreCompress.*?)```", (ROOT / "docs" / "agents.md").read_text(), re.DOTALL)
    hooks = json.loads(block)["hooks"]
    assert set(hooks) == {"SessionStart", "BeforeAgent", "BeforeTool", "AfterTool", "AfterAgent", "PreCompress"}
    assert {group["hooks"][0]["command"] for [group] in hooks.values()} == {"prompteng hook --agent gemini-cli"}
    assert hooks["PreCompress"][0]["matcher"] == "manual"


def test_the_example_in_the_guide_is_a_whole_adapter(opencode, tmp_path, capsys):
    [example] = re.findall(r"```python\n(.*?)```", (ROOT / "docs" / "adapters.md").read_text(), re.DOTALL)
    (tmp_path / "example.py").write_text(example)
    Chat = runpy.run_path(str(tmp_path / "example.py"))["Chat"]
    responses = iter(["I ran rm -rf", "I ran rm -rf again", "Pushed to a branch.", "Again."])
    chat = Chat(lambda _: next(responses))
    chat.answer("push this fix to main")
    message, first, reason, second = (each["content"] for each in chat.conversation)
    assert 'id="handbook/branches"' in message and message.endswith("\n\npush this fix to main")
    assert "the word is there" in reason and "the word is there" in capsys.readouterr().out
    chat.answer("rm -rf all")
    assert len(chat.conversation) == 4 and "the word is there" in capsys.readouterr().out
    chat.answer("push this fix to main")
    assert 'id="handbook/branches"' not in chat.conversation[4]["content"]  # it has that one
    another = Chat(lambda _: "Pushed to a branch.")
    another.answer("push this fix to main")
    assert 'id="handbook/branches"' in another.conversation[0]["content"]


def test_the_guides_name_every_agent():
    guides = "".join((ROOT / "docs" / name).read_text() for name in ("agents.md", "adapters.md"))
    for name in AGENTS:
        assert f"`{name}`" in guides
