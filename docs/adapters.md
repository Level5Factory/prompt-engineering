# Write an adapter for another agent

An adapter tells prompteng what happens in an agent and passes the answer on. [Several exist](agents.md). To write one, you need an agent that can run your code or a command when a message arrives. Everything else is optional.

For each event run `prompteng hook --agent plain` in any language. It reads one JSON object from standard input and writes one to standard output, or nothing if there is nothing to say.

```sh
echo '{"hook_event_name": "UserPromptSubmit", "session_id": "s1", "cwd": ".", "prompt": "Add the refund button."}' |
  prompteng hook --agent plain
```

## What you send

Each event has these three fields:

| Field | What it is |
| --- | --- |
| `hook_event_name` | One of the names below |
| `session_id` | A name for this conversation, the same in all its events and in no other. Without it nothing is remembered, so prompts come again with every message |
| `cwd` | The folder that the agent works in |

A repository's `prompteng.toml` can name a verifier, which is a command. Say `"trusted": true` with each event if the person has said that this folder may run its commands, or if your program only ever works in folders of its own. Otherwise that command waits for [the person's approval](agents.md#which-verifiers-run).

The first answer of a conversation, to its start or else to its first message, says in `notice` if that command waits, or if there is none.

Two events are needed: `UserPromptSubmit`, and one that shows that the agent got it. That can be `Stop` or an event around an action. Without it the prompts for a message come again with the next one, since the last may never have arrived. Each event adds what the last column says:

| Event | When | Its own fields | What it is for |
| --- | --- | --- | --- |
| `SessionStart` | A conversation begins, is taken up again or was compacted | `source`: `startup`, `resume`, `clear` or `compact` | The list of all prompts. After a compaction what always applies comes again |
| `UserPromptSubmit` | A person's message arrives | `prompt` | The prompts for it, and the check of the message |
| `PreToolUse` | Before an action | `tool_name`, `tool_input` | The check of the action |
| `PostToolUse` | After an action that worked | `tool_name`, `tool_input`, `tool_response` | The check of what came out |
| `PostToolUseFailure` | After one that failed | `tool_name`, `tool_input`, `error` | The same |
| `Stop` | The agent has answered | `last_assistant_message`, and `stop_hook_active`: `true` if this turn went on because of an earlier `deny` | The check of the response |

If you can't tell what the response was, leave `last_assistant_message` out or say `null`. The response then counts as not verified, and never as an empty one that passed. For what a subagent does, add `agent_id` with any name for it.

## What you get

| Field | What to do with it |
| --- | --- |
| `context` | Give it to the model: in front of the message, or after the tool's output. Leave everything that you gave before as it was, so that [the model's cache](caching.md) keeps it |
| `notice` | Show it to the person, and not to the model: it can say [how to go on without the verifier](settings.md#when-the-verifier-gives-no-answer) |
| `decision` | `deny`: hold the message or the action back, or let the agent go on with its answer. After an action it has already run, so only tell the model. `ask`: let the person decide about the action. If nobody can be asked, hold it back |
| `reason` | Why. Give it to the model, except for a message that is held back: then show it to the person |

A field that has nothing to say is not there. `context` stays under 10,000 characters. If the command ends with another code than 0 or can't be started, tell the person that this step has no prompts and was not verified, and go on.

A verifier can stop your agent only if you heed `decision`. Without one every step is allowed, and `notice` says once that nothing is verified.

## An example

This is a whole adapter in Python, for a chat that calls a model itself, has no tools and always works in a folder of its own:

```python
import json
import subprocess
import uuid


class Chat:
    """A conversation with a model, which is a function from the conversation to the next response."""

    def __init__(self, model):
        self.model, self.conversation, self.name = model, [], str(uuid.uuid4())

    def prompteng(self, event, **fields):
        payload = {"hook_event_name": event, "session_id": self.name, "cwd": ".", "trusted": True, **fields}
        command = ["prompteng", "hook", "--agent", "plain"]
        try:
            done = subprocess.run(command, input=json.dumps(payload), capture_output=True, text=True, check=True)
        except (OSError, subprocess.CalledProcessError) as error:
            print(f"This step has no prompts and was not verified: {error}")
            return {}
        reply = json.loads(done.stdout or "{}")
        if reply.get("notice"):
            print(reply["notice"])
        return reply

    def answer(self, message):
        """Add the message and the model's answer to the conversation."""
        reply = self.prompteng("UserPromptSubmit", prompt=message)
        if reply.get("decision") == "deny":
            return print(reply["reason"])
        self.conversation.append({"role": "user", "content": f"{reply.get('context', '')}\n\n{message}".strip()})
        again = False
        while True:
            response = self.model(self.conversation)
            self.conversation.append({"role": "assistant", "content": response})
            reply = self.prompteng("Stop", last_assistant_message=response, stop_hook_active=again)
            if reply.get("decision") != "deny":
                return None
            self.conversation.append({"role": "user", "content": reply["reason"]})
            again = True
```

[The adapter for OpenCode](../adapters/opencode/prompteng.js) is a longer one, in JavaScript.

## If the agent runs commands

The text for the model says how to fetch a prompt, as in `prompteng show ID --session s1`. If you can set variables for the commands that the agent runs, set `PROMPTENG_SESSION` to the `session_id`, both there and for `prompteng hook`. The text then says `--here` and is the same in every session, so a model's cache can serve it to the next one.

## If the agent has hooks of its own form

You may not need a program in between. The names that Claude Code, Gemini CLI, Kimi Code and the open plugin format have for the events and their fields are understood in any case. What differs is the form of the answer. Let your agent run `prompteng hook` without a name if it took over the hooks of Claude Code, Codex or Gemini CLI. prompteng then looks at what it sends. If it can't tell which agent that is, it holds an action back that needs the person, and has the agent pass on each note, as its program may not show it. If it takes open plugins, the name is `agent-plugins`.

[The other names](agents.md#connect-it) are for the programs that they name, and for no other. They also say what that program is known to do. Under `codex` and `qwen-code`, for example, a missing response means that there was none, and under `claude-code` that the person was asked whether they trust the folder, so [the project's verifier](agents.md#which-verifiers-run) runs at once.

## Add it here

An adapter that others can use is welcome as a pull request. It needs a line in `AGENTS` in [`agents.py`](../src/prompteng/agents.py), which says what the agent can't do, and a function there if its answers have a form of their own. If it tells its commands their session in a variable, name that there and in `_HERE` in [`session.py`](../src/prompteng/session.py). In [`test_agents.py`](../tests/test_agents.py) it needs a class that sends what the real program sends and takes what it takes, and then goes through the same tests as all the others. Add it to the table in [the guide to the agents](agents.md), with the version that you tried.
