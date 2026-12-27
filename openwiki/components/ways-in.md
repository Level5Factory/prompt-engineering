---
id: components-ways-in
type: component
title: The ways in
description: How Claude Code, MCP and the command line each use a session, and what differs between them.
tags: [claude-code, mcp, cli, settings]
links:
  - rel: depends-on
    to: concepts-sessions-and-checks
  - rel: references
    to: concepts-several-projects
verified:
  - by: openwiki/0.11.0
    at: 2026-12-27T13:46:18.504Z
sources:
  - id: openwiki-source-59054acd3a7eb26a27ec7487
    resource: repo://hooks/hooks.json
  - id: openwiki-source-7b03123e4d02208b6f41c96e
    resource: repo://src/__main__.py
  - id: openwiki-source-56b4c6e672393cae11af4903
    resource: repo://src/prompteng/claude_code.py
  - id: openwiki-source-fc592d0a73fc791f08d87038
    resource: repo://src/prompteng/cli.py
  - id: openwiki-source-dfc5d115d6cb5041b19cc931
    resource: repo://src/prompteng/config.py
  - id: openwiki-source-69eba376af75057717f60ec8
    resource: repo://src/prompteng/mcp_server.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
  - id: openwiki-source-4b949de210c3d3bf75b535d6
    resource: repo://src/prompteng/workspace.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T21:39:45.405Z" }
---

# The ways in

All three use the same [`Session`](../concepts/sessions-and-checks.md). They differ in who calls them and in what they can enforce:

| | Claude Code | MCP | Command line |
| --- | --- | --- | --- |
| Who calls it | Claude Code, at each event | The agent, if it does | A person, a script or an agent |
| What is remembered | In a file, for each session and project | In the process, for each `agent` | In a file with `--session`, else nothing |
| A `deny` | Holds back a message or an action, and a response once | Is only told to the agent, beside the prompts | Gives the exit code 1. `prepend` does not print the message then, except with `--json` |

## Claude Code

`prompteng hook` reads one event as JSON and answers in JSON. `hooks/hooks.json` runs it for six events:

| Event | What it does |
| --- | --- |
| `SessionStart` | Lists the prompts that a message has to bring in, and the values of each context. A new or cleared session begins anew, and a resumed one keeps what it had. After a compaction, what applies whatever the message says is given again at once |
| `UserPromptSubmit` | Puts the prompts beside the message, because a hook cannot change what was typed. A `deny` blocks the message. An `ask` or a `warn` does not: the agent is told of it behind the prompts, and with an `ask` also to confirm it with the person first |
| `PreToolUse` | Holds the action for `ask` and `deny`. An `allow` or a `warn` makes no decision, so the usual permissions still apply. The agent is told of a `warn` |
| `PostToolUse`, `PostToolUseFailure` | Tell the agent what the verifier found. The action has run, so nothing is held back. Above several projects they also bring the prompts that waited for the agent to work there |
| `Stop` | Sends a response back for `ask` and `deny`. If the event says with `stop_hook_active` that a hook has done so already, the turn ends and the person is told. A `warn` goes to the person only |

**Size.** Claude Code replaces a text of more than 10,000 characters by a preview. So the hook gives at most 8,500 characters of prompts and 1,200 of findings, even if `budget` is larger. After a compaction, up to 1,500 of the 8,500 are kept for the list of prompts. So a prompt can be left out there that fits with a message.

**Above several projects.** The hook can also run in a folder that holds several projects, as cloud sessions do. Then each of them answers, and the hook makes one answer out of theirs. [Several projects in one session](../concepts/several-projects.md) says how.

### When `deny` holds

An error in the hook is shown to the person, and the agent goes on. What the verifier had found by then still holds. With `unavailable = "deny"` the step is held back instead, as if the verifier had denied it. At `SessionStart` and after an action nothing can be held back, so there it is only told.

Two more cases are treated in the same way:

- **`prompteng.toml` has a mistake.** If it said `unavailable = "deny"` when it could last be read in this session, that still holds. Otherwise `config.py` looks in its plain text for a line that sets something to `deny`, or that gives `unavailable` another value than `allow`. So a slip does not turn `deny` into `allow`.
- **The verifier goes missing**, for example because another branch has no `prompteng.toml`. `Workspace` keeps which projects had one in this session, and with which `unavailable`. That goes for a verifier that nobody approved too, if its settings say `"deny"`. With `"deny"` every step is held back. With `"allow"` the person is told with each message and at the end of each turn, and the agent is asked to pass it on. Both end when the settings are back, or when the session is ended and resumed, which is told then. A `/clear` ends them too, but nobody is told that there was a verifier, which is a known fault. Claude Code gives a cleared session another name, so the hook cannot tell which session it was before.

Above several projects, a verifier that nobody approved is [a third case](../concepts/several-projects.md#whose-verifier-runs).

**Who is told what.** When the verifier is gone or not approved and a step is held back for that, the agent and the person both learn why. Only of a blocked message the agent hears nothing, because Claude Code shows its reason to the person alone. How to go on without the checks, or how to approve them, is kept apart from that in `way`, and only the person gets it: in `systemMessage`, or in the reason of the blocked message. The agent is told to stop and to say why. An agent that is told a way around a refusal may take it, so keep it that way in a new text.

In these cases `unavailable = "deny"` does not hold. They are known faults:

- `prompteng.toml` is there, but could not be opened since the session began. The person is told at every step, and the agent goes on.
- The error comes before the projects are found, for example because the event is not JSON. The same happens then.
- `python3` is older than 3.11, see [The plugin](#the-plugin). The person is told only when the session starts.
- `prompteng.toml` had a mistake since the session began, and disappears. If the hold rested only on the text with the mistake, it then ends with the file, and nobody is told. Until then every tool of the agent is held back, also one that would delete the file.
- `prompteng.toml` disappears, and the file of the `Workspace` could not be written since the verifier was first seen. Nothing then says that there was one, because that is noted only in this file.
- A `/clear` after the verifier has gone missing, as said above. It is the same whether `prompteng.toml` has disappeared or only names no verifier any more.
- A `/clear` while `prompteng.toml` has a mistake, if its plain text has no line of the kind named above, which sets something to `deny` or gives `unavailable` another value than `allow`. The person is still told of the mistake at every step.

### The plugin

The plugin is a copy of this repository and runs its folder `src/`, without installing anything. `src/__main__.py` is the only file that has to run on a Python older than 3.11. There it says at each `SessionStart` that nothing is added or verified, and it is silent at every other event. Nothing is held back there, even with `unavailable = "deny"`, because the settings are read with `tomllib`, which came with 3.11. When the agent is told how to read a prompt, it gets the command that fits how the tool was started: from a copy, by `uvx` or installed.

## MCP

One process can serve an agent and its subagents, each under its own name in `agent`. It keeps nothing on disk.

The process cannot see when a new conversation begins. So every call gives the texts again, unless the agent says with `kept` that it still has them. `prepend_prompts` returns the prompts without the message, because the agent has that already, and leaves out every other field that is empty.

`start` begins the session anew. A context name that the settings do not have and an unknown prompt id are refused before that, so that such a slip forgets nothing. The agent is told why. `_telling` makes a `ToolError` of the errors that this tool raises itself and of those of a file that cannot be read, because the SDK hides the text of any other error. So a new tool needs `@_telling` too.

## The command line

It ends with 0 if all is well, with 1 for `ask` or `deny` and for prompts that are missing or out of date with `--check`, and with 2 for an error. `hook` is different: its answer says what happened, and the exit code is 0. Only a wrong option ends it with 2, such as `--config` after `hook` and not before it.

`show -c` with `--session` moves an agent to another stage or role between two messages. It prints what applies there, with what still waits from an earlier message, and asks no verifier. `show ID` with `--session` puts that prompt in force.

`prepend --start` begins the session anew. As over MCP, an unknown context name or prompt id is refused before that.

`show --here` means the session of Claude Code that the command runs in. Claude Code gives the name of it to each command in `CLAUDE_CODE_SESSION_ID`, and without that `--here` is refused. The hook writes `--here` into the texts for the agent when it finds the same name there as in the event. So these texts are the same in every session, and a model can read them from its cache.

## Settings

The command line and MCP use the nearest `prompteng.toml` from the current folder upwards. The hook begins at `CLAUDE_PROJECT_DIR`, or else at the `cwd` of the event. `--config` names another file or folder. Without a file the defaults hold, and `prompts/` in the folder is the library. A folder with prompts of its own and no settings is a project of its own if `--config` names it, or if the hook finds it below the session's folder. A `prompteng.toml` further up then counts only if its `library` names these prompts, but a mistake in it still stops this project. The hook reads the settings at each event, and the MCP server only once, when it starts. An unknown setting is an error, and so is `unavailable = "deny"` without a command. The settings under `[message]` say [which words of a message count](../concepts/choosing.md#which-words-count).
